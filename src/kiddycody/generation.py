"""Single execution gateway; policy precedes every mock submission and retry."""

from . import domain as d
from .assets import AssetStore
from .config import Settings
from .costs import CostController
from .errors import PolicyError, ProviderError
from .persistence import Database, revised
from .providers import MockProvider, Provider
from .workspace import Workspace

OUTPUT_FOLDERS = {d.Modality.TEXT: "scripts", d.Modality.IMAGE: "generated/images",
                  d.Modality.VIDEO: "generated/videos", d.Modality.VOICE: "audio/voiceovers",
                  d.Modality.MUSIC: "audio/music", d.Modality.SOUND_EFFECT: "audio/sound_effects"}


class GenerationService:
    def __init__(self, db: Database, settings: Settings, workspace: Workspace):
        self.db, self.settings, self.workspace = db, settings, workspace
        self.costs = CostController(db, settings)
        self.assets = AssetStore(db, workspace)

    def run(self, request: d.GenerationRequest, provider: Provider,
            retry: d.RetryPolicy | None = None) -> d.GenerationResult:
        # Do not trust is_mock declared by arbitrary adapters. No live adapter is executable.
        if type(provider) is not MockProvider:
            raise PolicyError("Only the built-in offline MockProvider is executable in Phase 1")
        if request.provider_id != provider.descriptor.id or request.model_id != provider.model.id:
            raise PolicyError("Request/provider/model mismatch")
        retry = retry or d.RetryPolicy()
        with self.db.transaction() as connection:
            if not any(p.id == provider.descriptor.id for p in self.db.list(d.AIProvider, connection=connection)):
                self.db.save(provider.descriptor, connection)
            if not any(m.id == provider.model.id for m in self.db.list(d.AIModel, connection=connection)):
                self.db.save(provider.model, connection)
        prior = [a for a in self.db.list(d.GenerationAttempt, request.project_id) if a.request_id == request.id]
        if len(prior) >= retry.max_attempts:
            raise PolicyError("Request has exhausted its attempt limit")
        for number in range(len(prior) + 1, retry.max_attempts + 1):
            # Validate reference ownership before submitting; reserve saves the request atomically.
            attempt = self.costs.reserve(request, provider.estimate(request), number, trusted_mock=True)
            try:
                job_id = provider.submit(request, idempotency_key=attempt.id)
                attempt = revised(attempt, status=d.WorkflowStatus.RUNNING, job_id=job_id)
                self.db.save(attempt)
                for _ in range(retry.max_polls):
                    snapshot = provider.poll(job_id)
                    if snapshot.job_id != job_id:
                        raise ProviderError("Provider returned a mismatched job")
                    if snapshot.status in {d.WorkflowStatus.SUCCEEDED, d.WorkflowStatus.FAILED, d.WorkflowStatus.CANCELLED}:
                        break
                else:
                    # Do not free funds when a job may still be active.
                    raise PolicyError("Job remains active; reservation retained for reconciliation")
                if snapshot.status != d.WorkflowStatus.SUCCEEDED:
                    self.costs.settle(attempt.id, snapshot.actual_cost_micros, snapshot.status)
                    return self.db.save(d.GenerationResult(project_id=request.project_id, request_id=request.id,
                                                           attempt_id=attempt.id, status=snapshot.status))
                if snapshot.content is None:
                    raise ProviderError("Provider completed without an artifact")
            except ProviderError as exc:
                # Only the known built-in mock gets zero-cost failed accounting.
                self.costs.settle(attempt.id, 0, d.WorkflowStatus.FAILED, "Mock provider failure")
                result = self.db.save(d.GenerationResult(project_id=request.project_id, request_id=request.id,
                                                         attempt_id=attempt.id, status=d.WorkflowStatus.FAILED))
                self.db.save(d.KnowledgeEntry(project_id=request.project_id, category="failed_attempt",
                                              content="Offline mock attempt failed", related_id=attempt.id))
                if exc.retryable and number < retry.max_attempts:
                    continue
                return result
            # Settle before file registration: a disk failure must never erase incurred cost.
            self.costs.settle(attempt.id, snapshot.actual_cost_micros, d.WorkflowStatus.SUCCEEDED)
            relative = f"{OUTPUT_FOLDERS[request.modality]}/{attempt.id}.mock.json"
            self.workspace.write(request.project_id, relative, snapshot.content)
            asset = self.assets.register(request.project_id, relative, request.modality,
                                         scene_id=request.scene_id, attempt_id=attempt.id)
            result = self.db.save(d.GenerationResult(project_id=request.project_id, request_id=request.id,
                                                     attempt_id=attempt.id, status=d.WorkflowStatus.SUCCEEDED,
                                                     asset_ids=[asset.id]))
            self.db.save(d.KnowledgeEntry(project_id=request.project_id, category="successful_prompt",
                                          content=f"Mock-only observation: {request.prompt}", related_id=attempt.id))
            return result
        raise PolicyError("No generation attempts available")
