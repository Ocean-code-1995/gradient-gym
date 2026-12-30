"""Synthetic private model provisioning: never reach the Hub."""

from pathlib import Path
from unittest.mock import Mock

import httpx
import pytest
from fake_jobs import Fake
from fastapi.testclient import TestClient

from gradient_gym.api.app import build
from gradient_gym.config import child_environment, credentials
from gradient_gym.execution.providers.huggingface import client, hub
from gradient_gym.pipeline.provisioning import Provisioning


def test_settings(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    file = tmp_path / ".env"
    monkeypatch.chdir(tmp_path)
    file.write_text("HF_TOKEN=hf_file\nGG_HF_MODEL_TOKEN=hf_writer\nUNRELATED=ignored")
    assert not credentials.load_settings().writer
    monkeypatch.setenv("HF_TOKEN", "hf_process")
    cfg = credentials.load_settings(file)
    assert cfg.coordinator and cfg.coordinator.get_secret_value() == "hf_process"
    assert cfg.writer and cfg.writer.get_secret_value() == "hf_writer"
    assert cfg.model_dump() == {} and "hf_" not in repr(cfg)
    override = credentials.load_settings(file, HF_TOKEN="hf_override").coordinator
    assert override and override.get_secret_value() == "hf_override"
    monkeypatch.setenv("HF_TOKEN", "")
    assert not credentials.load_settings(file).coordinator
    monkeypatch.setenv("GG_HF_MODEL_TOKEN", "hf_writer")
    monkeypatch.setattr(hub, "get_token", lambda: "hf_writer")
    with pytest.raises(ValueError, match="distinct"):
        hub.writer_token()
    repository = client().repository
    assert isinstance(repository, hub.Hub) and repository.api.token == "hf_writer"
    assert (
        not {"HF_TOKEN", "GG_HF_MODEL_TOKEN", "GG_UPLOAD"} & child_environment().keys()
    )
    for invalid in (" bad", "hf_x ", "hf_placeholder"):
        monkeypatch.setenv("HF_TOKEN", invalid)
        with pytest.raises(ValueError, match="Invalid Hugging Face"):
            client()


def test_credentials(monkeypatch: pytest.MonkeyPatch) -> None:
    api = Mock()
    assert hub.credential_status(api, True)["coordinator"] == "missing"
    monkeypatch.setenv("HF_TOKEN", "hf_control")
    monkeypatch.setenv("GG_HF_MODEL_TOKEN", "hf_writer")
    assert hub.credential_status(api, False)["writer"] == "unchecked"
    api.whoami.assert_not_called()
    api.whoami.side_effect = [{"name": "me"}, {"name": "other"}]
    assert hub.credential_status(api, True)["writer"] == "wrong_account"
    api.whoami.side_effect = TimeoutError("hf_control")
    result = hub.credential_status(api, True)
    assert result["writer"] == "unavailable" and "hf_" not in str(result)


@pytest.mark.parametrize(
    ("code", "state"),
    [
        (200, "ready"),
        (201, "created_unverified"),
        (409, "conflict"),
        (403, "denied"),
        (0, "unknown"),
    ],
)
def test_create_once(
    code: int, state: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake = Fake()
    monkeypatch.setenv("HF_TOKEN", "hf_control")
    monkeypatch.setenv("GG_HF_MODEL_TOKEN", "hf_writer")
    monkeypatch.setattr("gradient_gym.api.jobs.client", lambda: fake.services)
    if code == 201:
        monkeypatch.setattr(
            fake, "model_info", Mock(side_effect=PermissionError("hf_writer"))
        )
    write = Mock(
        return_value=httpx.Response(code or 500),
        side_effect=None if code else TimeoutError("hf_writer"),
    )
    monkeypatch.setattr(httpx, "post", write)
    url = "http://127.0.0.1:8765"
    browser = TestClient(build(8765, tmp_path), base_url=url)
    headers = {"origin": url, "x-gg": browser.get("/api/session").json()["token"]}
    path = "/api/jobs/repositories/"
    body = {"account": "tester", "slug": "demo"}
    assert browser.post(path + "review", json=body).is_error
    review = browser.post(path + "review", json=body, headers=headers).json()
    write.assert_not_called()
    approval = {"repo": "tester/demo", "ticket": review["ticket"]}
    result = browser.post(path + "create", json=approval, headers=headers)
    assert result.json() == {"repo": "tester/demo", "version": 1, "state": state}
    assert (
        browser.post(path + "create", json=approval, headers=headers).status_code == 400
    )
    write.assert_called_once_with(
        "https://huggingface.co/api/repos/create",
        headers={"Authorization": "Bearer hf_writer"},
        json={
            "name": "demo",
            "organization": "tester",
            "type": "model",
            "visibility": "private",
        },
        timeout=15,
        follow_redirects=False,
    )
    assert not fake.jobs and not fake.writes


def test_stale_review(monkeypatch: pytest.MonkeyPatch) -> None:
    api = Mock()
    api.owner.return_value = "me"
    approvals = Provisioning()
    for name in ("org/repo", "bad..slug", "hf_secret", "repo.git", "bad--name"):
        with pytest.raises(ValueError):
            approvals.review(api, "root", name)
    for root, repo in [("root", "me/changed"), ("other", "me/name")]:
        review = approvals.review(api, "root", "name")
        with pytest.raises(ValueError):
            approvals.confirm(api, root, repo, review["ticket"])
    review = approvals.review(api, "root", "name")
    monkeypatch.setattr(
        "gradient_gym.pipeline.provisioning.time", Mock(monotonic=lambda: float("inf"))
    )
    with pytest.raises(ValueError):
        approvals.confirm(api, "root", "me/name", review["ticket"])
    api.create_private.assert_not_called()


def test_inflight_and_changed_account(monkeypatch: pytest.MonkeyPatch) -> None:
    """Reject a racing review, changed owner and tickets from another session."""
    api = Mock()
    api.owner.return_value = "me"
    approvals = Provisioning()
    ticket = approvals.review(api, "root", "demo")["ticket"]
    with pytest.raises(ValueError):
        Provisioning().confirm(api, "root", "me/demo", ticket)
    api.owner.return_value = "other"
    with pytest.raises(ValueError):
        approvals.confirm(api, "root", "me/demo", ticket)
    api.create_private.assert_not_called()
    api.owner.return_value = "me"
    ticket = approvals.review(api, "root", "demo")["ticket"]

    def racing_create(repo: str) -> str:
        with pytest.raises(ValueError, match="busy"):
            approvals.review(api, "root", "demo")
        return "ready"

    api.create_private.side_effect = racing_create
    assert approvals.confirm(api, "root", "me/demo", ticket)["state"] == "ready"
    api.create_private.assert_called_once()


def test_status_endpoint(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Never include SDK errors or token strings in browser responses."""
    monkeypatch.setenv("HF_TOKEN", "hf_control")
    monkeypatch.setenv("GG_HF_MODEL_TOKEN", "hf_writer")
    api = Mock()
    request = httpx.Request("GET", "https://example.invalid")
    api.whoami.side_effect = [
        {"name": "tester"},
        httpx.HTTPStatusError(
            "hf_writer", request=request, response=httpx.Response(403)
        ),
    ]
    monkeypatch.setattr(
        "gradient_gym.execution.providers.huggingface.HfApi", Mock(return_value=api)
    )
    url = "http://127.0.0.1:8765"
    browser = TestClient(build(8765, tmp_path), base_url=url)
    headers = {"origin": url, "x-gg": browser.get("/api/session").json()["token"]}
    path = "/api/jobs/credentials"
    assert browser.post(path, json={}, headers=headers).json()["writer"] == "unchecked"
    api.whoami.assert_not_called()
    assert browser.post(path, json={"check": True}, headers=headers).json() == {
        "version": 1,
        "coordinator": "verified",
        "writer": "denied",
        "account": "tester",
    }
