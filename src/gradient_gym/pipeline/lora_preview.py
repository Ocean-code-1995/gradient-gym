"""Preview adapters against local, pinned model headers only."""

from pathlib import Path

from gradient_gym.artifacts.storage import Row
from gradient_gym.config.models.lora import LoRA
from gradient_gym.config.models.recipe import Recipe
from gradient_gym.model_analysis.spectrum import Scan, inventory
from gradient_gym.models.library import source
from gradient_gym.selection.lora import resolve


def require_review(root: Path, recipe: Recipe) -> None:
    """Revalidate immutable selection evidence before training."""
    policy = recipe.training.selection
    if policy.strategy != "lora":
        return
    if not policy.fingerprint:
        raise ValueError(
            "Apply LoRA placement or copy the lora-preview fingerprint into training.selection.fingerprint"
        )
    try:
        preview(
            root, Scan(model=recipe.model.name, revision=recipe.model.revision), policy
        )
    except OSError as exc:
        raise ValueError("Download the reviewed model revision first") from exc


def preview(root: Path, scan: Scan, policy: LoRA) -> Row:
    """Use managed or cached weights; never fetch or allocate an accelerator."""
    from huggingface_hub import snapshot_download

    folder = source(scan.model, scan.revision, root)
    if folder == scan.model:
        folder = snapshot_download(
            scan.model, revision=scan.revision, local_files_only=True
        )
    rows, _ = inventory(Path(folder))
    return resolve(scan.model, scan.revision, rows, policy)
