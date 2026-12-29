from pathlib import Path

import pytest

from gradient_gym.artifacts.storage import save
from gradient_gym.model_analysis.spectrum import Scan, reopen, scan_snapshot, score

torch = pytest.importorskip("torch")


def test_reference() -> None:
    # Reference S=[10,2,1,1], IQR=3.25 - 1; only 10 is above threshold.
    assert score(torch.diag(torch.tensor([10.0, 2.0, 1.0, 1.0]))) == pytest.approx(0.25)
    assert score(torch.eye(2, 3)) == pytest.approx(2.0)
    with pytest.raises(ValueError):
        score(torch.zeros(2, 3))


def test_shards(tmp_path: Path) -> None:
    from safetensors.torch import save_file

    save(
        tmp_path / "config.json",
        {"model_type": "qwen3", "num_hidden_layers": 1, "tie_word_embeddings": True},
    )
    mapping = {}
    for kind, names in [("mlp", ["gate", "up", "down"]), ("self_attn", list("qkvo"))]:
        weights = {
            f"model.layers.0.{kind}.{k}_proj.weight": torch.eye(2) for k in names
        }
        if kind == "mlp":
            weights["model.embed_tokens.weight"] = torch.eye(2)
        file = kind + ".safetensors"
        save_file(weights, tmp_path / file)
        mapping.update(dict.fromkeys(weights, file))
    save(tmp_path / "model.safetensors.index.json", {"weight_map": mapping})
    req = Scan(revision="a" * 40)

    def stop(i: int, total: int) -> None:
        raise InterruptedError

    with pytest.raises(InterruptedError):
        scan_snapshot(tmp_path, req, tmp_path, stop)
    result = scan_snapshot(tmp_path, req, tmp_path)
    assert len(result["modules"]) == 8
    assert scan_snapshot(tmp_path, req, tmp_path, stop) == result
    result["modules"].clear()
    save(tmp_path / "analyses" / (result["id"] + ".json"), result)
    with pytest.raises(ValueError, match="Damaged"):
        reopen(tmp_path, result["id"])
    (tmp_path / "mlp.safetensors").unlink()
    with pytest.raises(FileNotFoundError):
        scan_snapshot(tmp_path, req, tmp_path)
