"""Provider-neutral dispatch policies exercised without a running Hub."""

from dataclasses import replace

import pytest
from fake_jobs import Fake
from fake_jobs import request_job as request_job

from gradient_gym.artifacts.layout import locate
from gradient_gym.execution.providers import catalogs
from gradient_gym.execution.providers.contracts import JobRef, Status
from gradient_gym.pipeline.quotes import review
from gradient_gym.pipeline.remote import submit_remote, sync


class HourlyBackend:
    """Alternate implementation for the same preset, without SDK job objects."""

    def __init__(self, inventory):
        self.inventory = inventory
        self.phase = "idle"
        self.attempts = []
        self.cancels = 0

    def catalog(self):
        return self.inventory

    def account(self):
        return self.inventory.account

    def submit(self, plan):
        self.attempts.append(JobRef(plan["account"], plan["key"], "allocation"))
        self.phase = "active"
        raise TimeoutError("Response lost")

    def find(self, account, key):
        return self.attempts

    def status(self, account, job_id):
        return Status(
            self.attempts[0], {"active": "RUNNING", "freed": "CANCELED"}[self.phase], 17
        )

    def logs(self, ref):
        return []

    def cancel(self, ref):
        assert ref == self.attempts[0]
        self.cancels += 1


def test_alternate_backend_reconnect(tmp_path, request_job):
    sdk = Fake()
    services = sdk.services
    inventory = services.discovery.catalog()
    offer = inventory.offers[0]
    offer.unit = "hour"
    offer.increment_seconds = 3600
    backend = HourlyBackend(inventory)
    api = replace(services, discovery=backend, jobs=backend)
    result = catalogs(
        {"broken": lambda: 1 / 0, "alternate": lambda: backend.catalog().model_dump()}
    )
    assert "error" in result["broken"]
    assert result["alternate"]["offers"][0]["hourly"] == 2.4
    request_job.stage = "probe"
    plan, archive = review(api, tmp_path, request_job)
    assert plan["exposure"] == 2.4
    assert review(api, tmp_path, request_job) == (plan, archive)
    assert not sdk.writes and not backend.attempts
    offer.increment_seconds = 60
    with pytest.raises(ValueError, match="Review again"):
        submit_remote(api, tmp_path, request_job, plan["approval"])
    offer.increment_seconds = 3600
    key = submit_remote(api, tmp_path, request_job, plan["approval"])
    path = locate(key, tmp_path)
    assert sync(api, path, True)["cancel_pending"]
    assert not sync(api, path)["released"]
    backend.phase = "freed"
    assert sync(api, path)["released"]
    assert len(backend.attempts) == backend.cancels == 1
    assert not sdk.jobs


def test_read_only_or_expired_catalog(tmp_path, request_job):
    api = Fake().services
    with pytest.raises(ValueError, match="paid job controls"):
        review(api.discovery, tmp_path, request_job)
    inventory = api.discovery.catalog()
    inventory.offers[0].expires = 0
    with pytest.raises(ValueError, match="available priced"):
        review(replace(api, discovery=HourlyBackend(inventory)), tmp_path, request_job)


@pytest.mark.parametrize(
    ("unit", "rate", "seconds"),
    [("hour", 3.6, 3600), ("minute", 0.06, 60), ("second", 0.001, 1)],
)
def test_billing_units(unit, rate, seconds):
    sdk = Fake()
    sdk.machine.unit_label = unit
    sdk.machine.unit_cost_usd = rate
    offer = sdk.services.discovery.catalog().offers[0]
    assert offer.hourly == 3.6
    assert offer.increment_seconds == seconds
