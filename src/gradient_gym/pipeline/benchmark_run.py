"""Route local generation and private Jobs receipts through one scoring worker."""

import time
from pathlib import Path

from gradient_gym.artifacts import scoring_receipts as cache
from gradient_gym.artifacts.layout import component, file, identity, locate
from gradient_gym.artifacts.storage import Row, digest, emit, read, redact, save
from gradient_gym.artifacts.writer import ExperimentWriter
from gradient_gym.config.models.execution import Execution
from gradient_gym.execution.benchmark import generate
from gradient_gym.execution.cancellation import check_cancel
from gradient_gym.execution.devices import select_device
from gradient_gym.execution.providers.contracts import Services

from .benchmark_design import design, local_path
from .benchmark_scoring import finalize, validate
from .processes import launch
from .quotes import Request


def hardware() -> str:
    """Reject CPU-only hosts before allocating a run."""
    try:
        import torch

        device = select_device(Execution(), torch)
        return f"{device}|{torch.cuda.get_device_name(device) if device.type == 'cuda' else torch.backends.mps.get_name() if hasattr(torch.backends.mps, 'get_name') else 'Apple MPS'}|{torch.__version__}"
    except (ImportError, RuntimeError) as exc:
        raise ValueError(
            "Local evaluation needs the training extra and an available GPU"
        ) from exc


def review_local(root: Path, req: Request) -> Row:
    """Review a standalone paired comparison without submitting compute."""
    if (
        req.stage != "evaluation"
        or not req.benchmark
        or not 0 <= time.time() - req.issued < 300
        or req.recipe.execution != Execution()
        or req.recipe.artifacts.output_dir
        or redact(req.model_dump()) != req.model_dump()
    ):
        raise ValueError("Invalid or expired local evaluation")
    d = design(root, req.benchmark, req.profile, req.source, hardware())
    return {
        "key": req.key,
        "design": d,
        "expires": req.issued + 300,
        "approval": digest([str(root.resolve()), req.model_dump(), d]),
    }


def start_local(root: Path, req: Request, approval: str) -> str:
    """Reserve one run per matching approval, including transport retries."""
    try:
        path = locate(req.key, root)
    except FileNotFoundError:
        pass
    else:
        prior = read(component(path, "benchmark.json"))
        if prior["approval"] != approval or prior["request"] != digest(
            req.model_dump()
        ):
            raise ValueError("Key conflict")
        return req.key
    plan = review_local(root, req)
    if plan["approval"] != approval:
        raise ValueError("Inputs changed; review again")
    exp = req.recipe.experiment
    writer = ExperimentWriter(
        exp.name,
        exp.run_name or "evaluation",
        root_dir=root,
        key=req.key,
        seed=req.benchmark.seed if req.benchmark else exp.seed,
        tags=exp.tags,
        parent_run=req.source,
    )
    writer.start()
    try:
        writer.log_config(req.recipe.model_dump())
        save(
            writer.path / "request.json",
            {
                "action": "evaluation",
                "recipe": req.recipe.model_dump(),
                "profile": req.profile,
                "source": req.source,
            },
        )
        save(
            writer.path / "benchmark.json",
            {**plan, "request": digest(req.model_dump())},
        )
        save(file(writer.path, "pid.json"), launch(writer.path, root, req.key))
    except Exception:
        writer.finish("failed", error="Unable to start local benchmark")
        raise
    return req.key


def stage_remote(path: Path, plan: Row, data: Row, api: Services) -> None:
    """Hand off verified answers via private scratch, never the experiment inventory."""
    validate(plan, data)
    with cache.claim(path.parents[3], identity(path)) as folder:
        cache.retain(folder, data, time.time() + cache.TTL)
        plan.update(scoring=True, receipt_digest=digest(data))
        from .remote_submission import _persist_intent

        _persist_intent(path, plan)
        owner = plan.get("staging_owner")
        plan["cleanup"] = "inspect manually"
        if (
            isinstance(owner, str)
            and owner.startswith("Gradient Gym staging ")
            and plan["bucket"]
            == api.transfers.destination(plan["account"], identity(path))
        ):
            try:
                plan["cleanup"] = api.transfers.cleanup(plan["bucket"], owner)
            except Exception:
                pass
        save(path / "remote.json", plan)
    try:
        save(file(path, "pid.json"), launch(path, path.parents[3], identity(path)))
    except OSError as exc:
        raise ValueError("Could not start sandbox scoring") from exc


def execute_benchmark(path: Path) -> None:
    """Run locally after approval or score a completed Jobs generation."""
    writer = ExperimentWriter.attach(path)

    try:
        root = path.parents[3]
        check_cancel(path)
        remote = component(path, "remote.json").exists()
        plan = read(component(path, "remote.json" if remote else "benchmark.json"))
        if not remote and not plan.get("replay_of"):
            d = plan["design"]
            if hardware() != d["protocol"]["hardware"]:
                raise ValueError("GPU changed")
            paths = {
                role: local_path(root, d[name])
                for role, name in [("base", "reference"), ("sft", "candidate")]
                if role != "base" or not d["reuse"]
            }

            def progress(role: str, i: int, n: int) -> None:
                check_cancel(path)
                emit(path, role, step=i, total=n, device=d["device"])

            data = generate(plan, paths, d["device"], progress)
            validate(plan, data)
            with cache.claim(root, plan["key"]) as folder:
                cache.retain(folder, data, time.time() + cache.TTL)
                plan["receipt_digest"] = digest(data)
                save(path / "benchmark.json", plan)
        with cache.claim(root, plan["key"]) as folder:
            data = cache.answers(folder, plan["receipt_digest"])
            finalize(path, plan, data, folder)
            writer.finish("succeeded", device=data["device"])
            cache.remove(folder, "scored")
    except InterruptedError:
        writer.finish("cancelled")
    except Exception as exc:
        writer.finish(
            "failed",
            error=f"Benchmark generation or isolated scoring failed ({type(exc).__name__}). Check model files, GPU and Docker.",
        )
