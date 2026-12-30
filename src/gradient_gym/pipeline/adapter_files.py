"""Verify adapter artifacts independently from the standalone checkpoint."""

import re
import tempfile
from pathlib import Path

from gradient_gym.artifacts.manifest import fingerprint
from gradient_gym.artifacts.storage import Row, digest, read
from gradient_gym.execution.providers.contracts import Services

FILES = {"adapter_config.json", "adapter_model.safetensors"}


def check_adapter(plan: Row, metadata: Row) -> Row:
    """Reject missing, stale or inconsistent training evidence."""
    report = metadata["training/adapter.json"]
    selection = plan["recipe"]["training"]["selection"]
    evidence = metadata["training/parameters.json"]
    identity = {
        k: report[k]
        for k in (
            "version",
            "model",
            "revision",
            "shapes",
            "total",
            "trainable",
            "inventory",
            "strategy",
            "rank",
            "alpha",
            "dropout",
            "bias",
        )
    }
    expected = {
        f"base_model.model.{path}.lora_{factor}.default.weight"
        for path in report["shapes"]
        for factor in ("A", "B")
    }
    if (
        not selection.get("fingerprint")
        or digest(identity) != selection["fingerprint"]
        or report["fingerprint"] != selection["fingerprint"]
        or report["trainable"] != evidence.get("trainable_count")
        or sorted(expected) != sorted(evidence.get("trainable", []))
        or not evidence.get("changed_samples")
        or not evidence.get("frozen_checked")
        or set(report["files"]) != FILES
    ):
        raise ValueError("Invalid adapter verification evidence")
    return report


def verify_private(api: Services, plan: Row, report: Row) -> None:
    """Check both private file sets and adapter provenance at one revision."""
    repo, rev = plan["repo"], plan["revision"]
    entries = api.repository.files(repo, rev)
    if (
        set(report["files"]) != FILES
        or set(entries) - {".gitattributes"}
        != set(plan["files"]) | {"adapter/" + n for n in FILES}
        or "adapter_config.json" in plan["files"]
        or "tokenizer.json" not in plan["files"]
    ):
        raise ValueError("Unexpected private adapter layout")
    with tempfile.TemporaryDirectory() as temp:
        for name, expected in report["files"].items():
            key = "adapter/" + name
            if not re.fullmatch("[a-f0-9]{64}", expected):
                raise ValueError("Invalid adapter digest")
            if name.endswith(".safetensors") and entries[key].sha256:
                if entries[key].sha256 != expected:
                    raise ValueError("Adapter weights changed")
                continue
            path = api.repository.download(repo, key, rev, Path(temp))
            if fingerprint(path) != expected:
                raise ValueError("Adapter checksum mismatch")
            if name == "adapter_config.json":
                cfg = read(path)
                if (
                    cfg["base_model_name_or_path"] != report["model"]
                    or cfg["revision"] != report["revision"]
                    or cfg["r"] != report["rank"]
                    or cfg["lora_alpha"] != report["alpha"]
                    or sorted(cfg["target_modules"]) != sorted(report["shapes"])
                ):
                    raise ValueError("Adapter metadata mismatch")
