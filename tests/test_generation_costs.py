from concurrent.futures import ThreadPoolExecutor

import pytest

from kiddycody import domain as d
from kiddycody.config import load_settings
from kiddycody.costs import CostController
from kiddycody.errors import PersistenceError, PolicyError, ProviderError
from kiddycody.providers import MockProvider
from kiddycody.providers import JobSnapshot
from kiddycody.persistence import revised


def prepare(studio, budget=1_000_000):
    project = studio.create_project("Generation", budget)
    provider = MockProvider()
    studio.db.save(provider.descriptor)
    studio.db.save(provider.model)
    request = d.GenerationRequest(project_id=project.id, provider_id=provider.descriptor.id,
                                   model_id=provider.model.id, modality=d.Modality.IMAGE, prompt="Example")
    return project, provider, request


def test_mock_job_lifecycle_and_idempotency(studio):
    _, provider, request = prepare(studio)
    job = provider.submit(request, idempotency_key=request.id)
    assert provider.submit(request, idempotency_key=request.id) == job
    assert provider.poll(job).status == d.WorkflowStatus.RUNNING
    snapshot = provider.poll(job)
    assert snapshot.status == d.WorkflowStatus.SUCCEEDED
    assert snapshot.actual_cost_micros == 100_000
    assert b'"simulated": true' in snapshot.content
    with pytest.raises(ProviderError):
        provider.poll("unknown")


@pytest.mark.parametrize("modality", list(d.Modality))
def test_all_mock_modalities(studio, modality):
    project, provider, request = prepare(studio)
    request = d.GenerationRequest(**{**request.model_dump(), "modality": modality})
    result = studio.generation.run(request, provider)
    assert result.status == d.WorkflowStatus.SUCCEEDED
    asset = studio.db.get(d.MediaAsset, result.asset_ids[0])
    assert asset.modality == modality and asset.simulated
    assert asset.mime_type == "application/json"
    assert studio.workspace.resolve(project.id, asset.relative_path).is_file()
    summary = studio.generation.costs.summary(project.id)
    assert summary["spent_micros"] == 100_000
    assert summary["reserved_micros"] == 0
    assert summary["remaining_micros"] == 900_000
    assert summary["by_provider"][str(provider.descriptor.id)] == 100_000
    assert summary["by_model"][str(provider.model.id)] == 100_000


def test_insufficient_budget_never_submits(studio, monkeypatch):
    project, provider, request = prepare(studio, budget=99_999)
    def prohibited(*args, **kwargs):
        pytest.fail("Provider must not submit over budget")
    monkeypatch.setattr(provider, "submit", prohibited)
    with pytest.raises(PolicyError, match="budget"):
        studio.generation.run(request, provider)
    assert studio.db.list(d.GenerationAttempt, project.id) == []


@pytest.mark.parametrize("estimate", [None, -1, True, 1.5])
def test_invalid_estimate_rejected(studio, estimate):
    _, _, request = prepare(studio)
    with pytest.raises(PolicyError):
        studio.generation.costs.reserve(request, estimate, 1, trusted_mock=True)


@pytest.mark.parametrize("enabled", [False, True])
def test_paid_and_live_operations_blocked(studio, enabled):
    project, provider, request = prepare(studio)
    settings = load_settings(studio.settings.root, {"KIDDYCODY_PAID_OPERATIONS": str(enabled)})
    costs = CostController(studio.db, settings)
    with pytest.raises(PolicyError, match="disabled|Phase 1"):
        costs.reserve(request, 0, 1, trusted_mock=False)
    class Impostor(MockProvider):
        pass
    with pytest.raises(PolicyError, match="built-in"):
        studio.generation.run(request, Impostor())
    assert studio.db.list(d.GenerationAttempt, project.id) == []


def test_retries_record_failures_without_charges(studio):
    project, provider, request = prepare(studio)
    request = d.GenerationRequest(**{**request.model_dump(), "parameters": {"simulate_failure": True}})
    result = studio.generation.run(request, provider, d.RetryPolicy(max_attempts=3))
    assert result.status == d.WorkflowStatus.FAILED
    attempts = studio.db.list(d.GenerationAttempt, project.id)
    assert len(attempts) == 3
    assert [a.attempt_number for a in attempts] == [1, 2, 3]
    assert all(a.status == d.WorkflowStatus.FAILED for a in attempts)
    assert len(studio.db.list(d.ProductionCost, project.id)) == 3
    assert studio.generation.costs.summary(project.id)["spent_micros"] == 0
    assert studio.generation.costs.summary(project.id)["reserved_micros"] == 0
    assert len([k for k in studio.db.list(d.KnowledgeEntry, project.id) if k.category == "failed_attempt"]) == 3
    with pytest.raises(PolicyError, match="limit"):
        studio.generation.run(request, provider, d.RetryPolicy(max_attempts=3))


def test_duplicate_request_rejected(studio):
    project, provider, request = prepare(studio)
    studio.generation.run(request, provider)
    with pytest.raises(PolicyError):
        studio.generation.run(request, provider, d.RetryPolicy(max_attempts=3))
    assert len(studio.db.list(d.ProductionCost, project.id)) == 1


def test_concurrent_reservations_cannot_overspend(studio):
    project, _, request = prepare(studio, budget=100_000)
    other = d.GenerationRequest(project_id=project.id, provider_id=request.provider_id,
                                model_id=request.model_id, modality=request.modality, prompt="Other")
    def reserve(item):
        try:
            studio.generation.costs.reserve(item, 100_000, 1, trusted_mock=True)
            return True
        except PolicyError:
            return False
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(reserve, [request, other]))
    assert sorted(results) == [False, True]
    assert studio.generation.costs.summary(project.id)["reserved_micros"] == 100_000


def test_unknown_actual_retains_reservation(studio):
    project, _, request = prepare(studio)
    attempt = studio.generation.costs.reserve(request, 100_000, 1, trusted_mock=True)
    with pytest.raises(PolicyError, match="reservation retained"):
        studio.generation.costs.settle(attempt.id, None, d.WorkflowStatus.SUCCEEDED)
    assert studio.generation.costs.summary(project.id)["reserved_micros"] == 100_000


def test_actual_overrun_is_recorded_and_blocks_next_operation(studio):
    project, _, request = prepare(studio, budget=100_000)
    attempt = studio.generation.costs.reserve(request, 100_000, 1, trusted_mock=True)
    studio.generation.costs.settle(attempt.id, 200_000, d.WorkflowStatus.SUCCEEDED)
    assert studio.generation.costs.summary(project.id)["remaining_micros"] == -100_000
    other = d.GenerationRequest(project_id=project.id, provider_id=request.provider_id,
                                model_id=request.model_id, modality=request.modality, prompt="Other")
    with pytest.raises(PolicyError, match="budget"):
        studio.generation.costs.reserve(other, 0, 1, trusted_mock=True)
    with pytest.raises(PolicyError, match="settled"):
        studio.generation.costs.settle(attempt.id, 0, d.WorkflowStatus.SUCCEEDED)


def test_currency_mismatch(studio):
    _, _, request = prepare(studio)
    request = d.GenerationRequest(**{**request.model_dump(), "currency": "EUR"})
    with pytest.raises(PolicyError, match="currency"):
        studio.generation.costs.reserve(request, 100_000, 1, trusted_mock=True)


def test_cross_project_reference_prevents_submission(studio):
    first, provider, request = prepare(studio)
    result = studio.generation.run(request, provider)
    second = studio.create_project("Second", 1_000_000)
    unsafe = d.GenerationRequest(project_id=second.id, provider_id=request.provider_id,
                                 model_id=request.model_id, modality=request.modality, prompt="Unsafe",
                                 reference_asset_ids=result.asset_ids)
    with pytest.raises(PersistenceError, match="Cross-project"):
        studio.generation.run(unsafe, provider)
    assert len(provider._jobs) == 1
    assert studio.generation.costs.summary(second.id)["reserved_micros"] == 0


def test_unfinished_job_retains_budget(studio, monkeypatch):
    project, provider, request = prepare(studio)
    monkeypatch.setattr(provider, "poll", lambda job: JobSnapshot(job, d.WorkflowStatus.RUNNING))
    with pytest.raises(PolicyError, match="reservation retained"):
        studio.generation.run(request, provider)
    assert studio.generation.costs.summary(project.id)["reserved_micros"] == 100_000
    assert studio.db.list(d.GenerationAttempt, project.id)[0].status == d.WorkflowStatus.RUNNING


def test_disk_failure_preserves_expense(studio, monkeypatch):
    project, provider, request = prepare(studio)
    def failed_write(*args, **kwargs):
        raise OSError("Simulated full disk")
    monkeypatch.setattr(studio.workspace, "write", failed_write)
    with pytest.raises(OSError):
        studio.generation.run(request, provider)
    assert studio.generation.costs.summary(project.id)["spent_micros"] == 100_000
    assert studio.generation.costs.summary(project.id)["reserved_micros"] == 0
    assert studio.db.list(d.MediaAsset, project.id) == []


def test_asset_relationship_consistency(studio):
    _, provider, request = prepare(studio)
    result = studio.generation.run(request, provider)
    asset = studio.db.get(d.MediaAsset, result.asset_ids[0])
    with pytest.raises(PersistenceError, match="modality"):
        studio.db.save(revised(asset, modality=d.Modality.VIDEO))
    attempt = studio.db.get(d.GenerationAttempt, result.attempt_id)
    with pytest.raises(PersistenceError, match="transition"):
        studio.db.save(revised(attempt, status=d.WorkflowStatus.RUNNING, actual_cost_micros=None))
