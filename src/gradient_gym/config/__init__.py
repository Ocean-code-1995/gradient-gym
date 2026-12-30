import os


def child_environment() -> dict[str, str]:
    """Keep coordinator and upload credentials out of unrelated subprocesses."""
    excluded = {"HF_TOKEN", "GG_HF_MODEL_TOKEN", "GG_UPLOAD", "HUGGING_FACE_HUB_TOKEN"}
    return {k: v for k, v in os.environ.items() if k not in excluded} | {
        "HF_HUB_DISABLE_IMPLICIT_TOKEN": "1"
    }
