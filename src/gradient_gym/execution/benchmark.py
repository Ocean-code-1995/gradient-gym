"""Single-turn Python generation. Never execute answers in the GPU worker."""

import gc
import json
from collections.abc import Callable
from pathlib import Path

from gradient_gym.artifacts.manifest import fingerprint
from gradient_gym.artifacts.storage import Row, digest
from gradient_gym.evaluation.scoring import select_tests
from gradient_gym.evaluation.seeds import attempt_seed

PROMPT = "Return only Python source code, without Markdown or explanation.\n{question}\nExample test: {example}"
REVISION = "4bb6404fdc6cacfda99d4ac4205087b89d32030c"


def tasks(count: int) -> list[Row]:
    """Read the same pinned public questions on the coordinator and worker."""
    from datasets import load_dataset

    from gradient_gym.data.loaders.mbpp import MBPP

    data = load_dataset(MBPP, "full", revision=REVISION, split="test", token=False)
    selected = sorted(data, key=lambda x: x["task_id"])[:count]
    if len({x["task_id"] for x in selected}) != count:
        raise ValueError("Incomplete test split")
    return [
        {k: x[k] for k in ("task_id", "text", "test_list", "test_setup_code")}
        for x in selected
    ]


def schedule(protocol: Row, reuse: bool) -> list[tuple[str, int, int]]:
    """Order both roles identically with zero-based paired attempts."""
    return [
        (role, i, a)
        for role in (["sft"] if reuse else ["base", "sft"])
        for i in protocol["ids"]
        for a in range(protocol["attempts"])
    ]


def generate(
    plan: Row,
    paths: dict[str, Path],
    device: str,
    progress: Callable[[str, int, int], None],
) -> Row:
    """Load one pinned model at a time and return only completion tokens as text."""
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer

    design = plan["design"]
    p = design["protocol"]
    questions = tasks(len(p["ids"]))
    if digest(questions) != p["tasks"]:
        raise ValueError("Dataset changed")
    answers = []
    total = len(questions) * p["attempts"]
    for role, key in [("base", "reference"), ("sft", "candidate")]:
        if role == "base" and design["reuse"]:
            continue
        progress(role, 0, total)
        path = paths[role]
        for filename, expected in design[key].get("files", {}).items():
            if (
                Path(filename).name != filename
                or fingerprint(path / filename) != expected
            ):
                raise ValueError("Checkpoint changed")
        if (path / "adapter_config.json").exists() or not list(
            path.glob("*.safetensors")
        ):
            raise ValueError("Require standalone safetensors weights")
        tok = AutoTokenizer.from_pretrained(
            path, local_files_only=True, trust_remote_code=False
        )
        model = (
            AutoModelForCausalLM.from_pretrained(
                path,
                local_files_only=True,
                trust_remote_code=False,
                use_safetensors=True,
                dtype=torch.bfloat16 if device.startswith("cuda") else torch.float16,
            )
            .to(device)
            .eval()
        )
        if (
            model.config.model_type != "qwen3"
            or model.device.type != device.split(":")[0]
        ):
            raise ValueError("Unexpected model or GPU")
        done = 0
        for q in questions:
            text = PROMPT.format(question=q["text"], example=select_tests(q).example)
            prompt = tok.apply_chat_template(
                [{"role": "user", "content": text}],
                tokenize=False,
                add_generation_prompt=True,
                enable_thinking=False,
            )
            inputs = tok(prompt, return_tensors="pt", add_special_tokens=False).to(
                device
            )
            for a in range(p["attempts"]):
                torch.manual_seed(attempt_seed(p["seed"], q["task_id"], a))
                with torch.inference_mode():
                    tokens = model.generate(**inputs, **p["generation"])
                answers.append(
                    tok.decode(
                        tokens[0, inputs.input_ids.shape[-1] :],
                        skip_special_tokens=True,
                    )
                )
                done += 1
                progress(role, done, total)
        del model, tok
        gc.collect()
        if device.startswith("cuda"):
            torch.cuda.empty_cache()
    return {
        "version": 1,
        "key": plan["key"],
        "design": digest(design),
        "answers": answers,
        "device": device,
    }


def main() -> None:
    """Run from read-only Jobs model mounts, without Hub credentials."""
    import torch

    from .launch import publish

    if not torch.cuda.is_available():
        raise RuntimeError("Expected CUDA")
    publish(
        generate(
            json.loads(Path("job.json").read_text()),
            {"base": Path("/models/base"), "sft": Path("/models/sft")},
            "cuda:0",
            lambda role, i, n: print(f"GG_BENCH {role} {i} {n}", flush=True),
        )
    )


if __name__ == "__main__":
    main()
