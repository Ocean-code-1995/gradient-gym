"""Offline crash injection for the paid coordinator. No actual Jobs access."""

from pathlib import Path
from unittest.mock import Mock

import pytest
from fake_jobs import Fake
from fake_jobs import request_job as request_job

from gradient_gym.artifacts.layout import locate
from gradient_gym.artifacts.manifest import load_manifest
from gradient_gym.artifacts.storage import Row, read, save
from gradient_gym.pipeline import remote_submission
from gradient_gym.pipeline.quotes import Request, review
from gradient_gym.pipeline.remote import submit_remote, sync


class Crash(BaseException):
    """Simulate abrupt process exit rather than a handled provider error."""


@pytest.fixture
def approved(tmp_path: Path, request_job: Request) -> tuple[Fake, str]:
    api = Fake()
    plan, _ = review(api.services, tmp_path, request_job)
    return api, plan["approval"]


@pytest.mark.parametrize("field", ["profile", "stage", "issued", "recipe", "source"])
def test_replay_binds_original_payload(
    tmp_path: Path, request_job: Request, approved: tuple[Fake, str], field: str
) -> None:
    api, approval = approved
    key = submit_remote(api.services, tmp_path, request_job, approval)
    assert submit_remote(api.services, tmp_path, request_job, approval) == key
    changed = request_job.model_copy(deep=True)
    if field == "recipe":
        changed.recipe.model.revision = "a" * 40  # identical resolved revision
    else:
        setattr(
            changed,
            field,
            {
                "profile": "development",
                "stage": "probe",
                "issued": 0,
                "source": "a" * 32,
            }[field],
        )
    with pytest.raises(ValueError, match="already used"):
        submit_remote(api.services, tmp_path, changed, approval)
    assert len(api.jobs) == 1 and len(api.writes) == 2


@pytest.mark.parametrize("point", ["staging", "marked", "accepted", "saved"])
def test_crash_at_dispatch_boundary(
    tmp_path: Path,
    request_job: Request,
    approved: tuple[Fake, str],
    monkeypatch: pytest.MonkeyPatch,
    point: str,
) -> None:
    api, approval = approved
    real = remote_submission.save

    def inject(path: Path, value: Row) -> None:
        if path.name == "remote.json":
            if point == "staging" and value["state"] == "submission uncertain":
                raise Crash
            if point == "accepted" and value["state"] == "submitted":
                raise Crash
        real(path, value)
        if path.name == "remote.json" and (
            (point == "marked" and value["state"] == "submission uncertain")
            or (point == "saved" and value["state"] == "submitted")
        ):
            raise Crash

    with monkeypatch.context() as patch:
        patch.setattr(remote_submission, "save", inject)
        with pytest.raises(Crash):
            submit_remote(api.services, tmp_path, request_job, approval)
    path = locate(request_job.key, tmp_path)
    assert (
        submit_remote(api.services, tmp_path, request_job, approval) == request_job.key
    )
    if point == "staging":
        assert sync(api.services, path)["cleanup"] == "removed"
        assert load_manifest(path).status == "failed"
        assert api.writes[-1] == ("delete", "tester/gg-" + request_job.key)
    elif point == "marked":
        with pytest.raises(ValueError, match="Uncertain"):
            sync(api.services, path)
        assert load_manifest(path).status == "running"
        assert len(api.writes) == 2
    else:
        assert sync(api.services, path)["job_id"] == "0"
        assert not sync(api.services, path)["released"]
    assert len(api.jobs) == int(point in ("accepted", "saved"))


@pytest.mark.parametrize(
    "case", ["account", "owner", "multiple", "none", "inspect", "label"]
)
def test_ambiguous_identity_cannot_cancel(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    request_job: Request,
    approved: tuple[Fake, str],
    case: str,
) -> None:
    api, approval = approved
    api.lost = True
    path = locate(
        submit_remote(api.services, tmp_path, request_job, approval), tmp_path
    )
    if case == "account":
        monkeypatch.setattr(api, "whoami", lambda: {"name": "other"})
    elif case == "owner":
        api.jobs[0].owner.name = "other"
    elif case == "multiple":
        api.jobs.append(api.jobs[0])
    elif case == "none":
        api.jobs.clear()
    elif case == "label":
        api.jobs[0].labels = {}
    else:
        monkeypatch.setattr(
            api,
            "inspect_job",
            lambda **kw: Mock(
                id="different", owner=api.jobs[0].owner, labels=api.jobs[0].labels
            ),
        )
    with pytest.raises(ValueError):
        sync(api.services, path, cancel=True)
    assert "cancel" not in api.writes and read(path / "remote.json")["job_id"] is None
    assert load_manifest(path).status == "running"


@pytest.mark.parametrize("failure", ["lookup", "cancel"])
def test_pending_cancel_survives_disconnect(
    tmp_path: Path,
    request_job: Request,
    approved: tuple[Fake, str],
    monkeypatch: pytest.MonkeyPatch,
    failure: str,
) -> None:
    api, approval = approved
    api.lost = True
    path = locate(
        submit_remote(api.services, tmp_path, request_job, approval), tmp_path
    )
    with monkeypatch.context() as patch:
        patch.setattr(
            api,
            "list_jobs" if failure == "lookup" else "cancel_job",
            Mock(side_effect=TimeoutError),
        )
        with pytest.raises(TimeoutError):
            sync(api.services, path, cancel=True)
    assert read(path / "remote.json")["cancel_pending"]
    assert sync(api.services, path)["cancel_pending"]
    assert not sync(api.services, path, cancel=True)["released"]
    assert api.writes.count("cancel") == 1 and len(api.jobs) == 1
    api.jobs[0].status.stage = "CANCELED"
    assert sync(api.services, path)["released"]
    assert load_manifest(path).status == "cancelled"


@pytest.mark.parametrize("case", ["expired", "cleanup crash", "foreign", "unknown"])
def test_staging_cleanup(
    tmp_path: Path,
    request_job: Request,
    approved: tuple[Fake, str],
    monkeypatch: pytest.MonkeyPatch,
    case: str,
) -> None:
    api, approval = approved

    def upload(*args: object, **kwargs: object) -> None:
        if case == "expired":
            monkeypatch.setattr(
                remote_submission, "time", Mock(time=lambda: request_job.issued + 300)
            )
            return
        if case == "foreign":
            api.description = "not this attempt"
        raise TimeoutError

    monkeypatch.setattr(api, "batch_bucket_files", upload)
    if case == "unknown":
        monkeypatch.setattr(api, "delete_bucket", Mock(side_effect=TimeoutError))
    if case == "cleanup crash":
        with monkeypatch.context() as patch:
            patch.setattr(api, "delete_bucket", Mock(side_effect=Crash))
            with pytest.raises(Crash):
                submit_remote(api.services, tmp_path, request_job, approval)
    else:
        submit_remote(api.services, tmp_path, request_job, approval)
    path = locate(request_job.key, tmp_path)
    plan = sync(api.services, path)
    assert plan["cleanup"] == (
        "inspect manually" if case in ("foreign", "unknown") else "removed"
    )
    assert not api.jobs and load_manifest(path).status == "failed"
    if case == "foreign":
        assert api.writes == [plan["bucket"]]


@pytest.mark.parametrize("damage", ["missing", "truncated", "empty", "unmarked"])
def test_unknown_state_never_means_safe_to_clean(
    tmp_path: Path, request_job: Request, approved: tuple[Fake, str], damage: str
) -> None:
    api, approval = approved
    path = locate(
        submit_remote(api.services, tmp_path, request_job, approval), tmp_path
    )
    target = path / "remote.json"
    if damage == "missing":
        target.unlink()
    elif damage == "truncated":
        target.write_text("{")
    elif damage == "empty":
        save(target, {})
    else:
        plan = read(target)
        del plan["dispatch_attempted"]
        plan.update(state="staging", job_id=None)
        save(target, plan)
    with pytest.raises(ValueError, match="inspect Jobs"):
        sync(api.services, path, cancel=True)
    assert len(api.writes) == 2 and len(api.jobs) == 1
    assert load_manifest(path).status == "running"


def test_cancel_with_missing_remote_state(
    tmp_path: Path, request_job: Request, approved: tuple[Fake, str]
) -> None:
    from gradient_gym.pipeline.history import cancel

    api, approval = approved
    path = locate(
        submit_remote(api.services, tmp_path, request_job, approval), tmp_path
    )
    (path / "remote.json").unlink()
    with pytest.raises(ValueError, match="inspect Jobs"):
        cancel(path)
    assert not (path / "cancel").exists()


def test_resume_terminal_publication(
    tmp_path: Path,
    request_job: Request,
    approved: tuple[Fake, str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from gradient_gym.artifacts import writer

    api, approval = approved
    path = locate(
        submit_remote(api.services, tmp_path, request_job, approval), tmp_path
    )
    api.jobs[0].status.stage = "CANCELED"
    with monkeypatch.context() as patch:
        patch.setattr(writer, "export", Mock(side_effect=Crash))
        with pytest.raises(Crash):
            sync(api.services, path)
    monkeypatch.setattr(
        api, "inspect_job", Mock(side_effect=AssertionError("already terminal"))
    )
    assert sync(api.services, path)["released"]
    assert load_manifest(path).status == "cancelled"
    assert len(api.jobs) == 1
