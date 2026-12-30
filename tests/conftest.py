"""Keep coordinator tests independent of developer credentials."""

import pytest

from gradient_gym.config import credentials
from gradient_gym.execution.providers.huggingface import hub


@pytest.fixture(autouse=True)
def isolate_credentials(monkeypatch: pytest.MonkeyPatch) -> None:
    """Never consult a real login or checkout dotenv during a test."""
    for name in (
        "HF_TOKEN",
        "GG_HF_MODEL_TOKEN",
        "HUGGING_FACE_HUB_TOKEN",
        "GG_UPLOAD",
    ):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(credentials, "settings", credentials.load_settings)
    monkeypatch.setattr(hub, "get_token", lambda: None)
