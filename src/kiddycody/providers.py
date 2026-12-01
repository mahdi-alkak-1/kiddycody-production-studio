"""Provider contract for text, image, video, voice, music and sound effects.

Adapters only supply quotes and job operations. The GenerationService owns policy,
durable attempts, reservations, retries, file storage and cost reconciliation.
"""

import json
from dataclasses import dataclass
from typing import Protocol
from uuid import UUID, uuid4, uuid5, NAMESPACE_URL

from .domain import AIModel, AIProvider, GenerationRequest, Modality, WorkflowStatus
from .errors import ProviderError

MOCK_PROVIDER_ID = uuid5(NAMESPACE_URL, "kiddycody/mock/provider/v1")
MOCK_MODEL_ID = uuid5(NAMESPACE_URL, "kiddycody/mock/model/v1")


@dataclass(frozen=True)
class JobSnapshot:
    job_id: str
    status: WorkflowStatus
    content: bytes | None = None
    actual_cost_micros: int | None = None


class Provider(Protocol):
    descriptor: AIProvider
    model: AIModel

    def estimate(self, request: GenerationRequest) -> int | None: ...
    def submit(self, request: GenerationRequest, *, idempotency_key: UUID) -> str: ...
    def poll(self, job_id: str) -> JobSnapshot: ...


class MockProvider:
    """Deterministic local jobs. Costs are simulated accounting units, never charges."""

    def __init__(self):
        self.descriptor = AIProvider(id=MOCK_PROVIDER_ID, name="local-mock", is_mock=True)
        self.model = AIModel(id=MOCK_MODEL_ID, provider_id=MOCK_PROVIDER_ID, name="mock-all-modalities-v1",
                             modalities=list(Modality), capabilities={"asynchronous_jobs": True, "reference_assets": True},
                             limitations=["JSON placeholders only", "In-memory jobs cannot resume after process exit"])
        self._jobs: dict[str, tuple[GenerationRequest, int]] = {}
        self._keys: dict[UUID, str] = {}

    def estimate(self, request: GenerationRequest) -> int | None:
        return 100_000

    def submit(self, request: GenerationRequest, *, idempotency_key: UUID) -> str:
        if request.provider_id != self.descriptor.id or request.model_id != self.model.id:
            raise ProviderError("Unsupported provider/model")
        if request.modality not in self.model.modalities:
            raise ProviderError("Unsupported modality")
        if idempotency_key in self._keys:
            return self._keys[idempotency_key]
        job_id = str(uuid4())
        self._keys[idempotency_key] = job_id
        self._jobs[job_id] = (request, 0)
        return job_id

    def poll(self, job_id: str) -> JobSnapshot:
        if job_id not in self._jobs:
            raise ProviderError("Unknown mock job")
        request, polls = self._jobs[job_id]
        self._jobs[job_id] = (request, polls + 1)
        if polls == 0:
            return JobSnapshot(job_id, WorkflowStatus.RUNNING)
        if request.parameters.get("simulate_failure"):
            raise ProviderError("Simulated mock failure", retryable=True)
        content = json.dumps({"simulated": True, "modality": request.modality.value,
                              "request_id": str(request.id), "prompt": request.prompt}, indent=2).encode("utf-8")
        return JobSnapshot(job_id, WorkflowStatus.SUCCEEDED, content, 100_000)
