"""Fail-closed authorization and atomic cost reservations.

Phase 1 has no live-provider execution path, even when configuration is enabled.
This is an application boundary, not a sandbox against hostile Python code.
"""

from decimal import Decimal, InvalidOperation
from uuid import UUID

from . import domain as d
from .config import Settings
from .errors import PolicyError
from .persistence import Database, revised

ACTIVE = {d.WorkflowStatus.QUEUED, d.WorkflowStatus.RUNNING}


def parse_money(value: str) -> int:
    try:
        amount = Decimal(value) * 1_000_000
        if not amount.is_finite() or amount < 0 or amount != amount.to_integral_value() or amount > 9_000_000_000_000_000:
            raise ValueError
        return int(amount)
    except (InvalidOperation, ValueError) as exc:
        raise PolicyError("Money must be nonnegative, finite, with at most six decimal places") from exc


class CostController:
    def __init__(self, db: Database, settings: Settings):
        self.db, self.settings = db, settings

    def summary(self, project_id: UUID, connection=None) -> dict:
        if connection is None:
            with self.db.transaction() as connection:
                return self.summary(project_id, connection)
        project = self.db.get(d.Project, project_id, connection)
        expenses = self.db.list(d.ProductionCost, project_id, connection)
        attempts = self.db.list(d.GenerationAttempt, project_id, connection)
        spent = sum(cost.amount_micros for cost in expenses)
        reserved = sum(attempt.reserved_micros for attempt in attempts if attempt.status in ACTIVE)
        providers, models = {}, {}
        for cost in expenses:
            for groups, identifier in ((providers, cost.provider_id), (models, cost.model_id)):
                groups[str(identifier)] = groups.get(str(identifier), 0) + cost.amount_micros
        return {"project_id": str(project_id), "currency": project.currency,
                "budget_micros": project.budget_micros, "spent_micros": spent,
                "reserved_micros": reserved, "remaining_micros": project.budget_micros - spent - reserved,
                "by_provider": providers, "by_model": models, "simulated": True}

    def reserve(self, request: d.GenerationRequest, estimate: int | None, attempt_number: int,
                *, trusted_mock: bool) -> d.GenerationAttempt:
        if not trusted_mock:
            if not self.settings.paid_operations:
                raise PolicyError("Paid operations are disabled")
            raise PolicyError("Live providers are unavailable in Phase 1; explicit paid authorization is not implemented")
        if estimate is None:
            raise PolicyError("Unknown generation cost cannot be authorized")
        if isinstance(estimate, bool) or not isinstance(estimate, int) or estimate < 0:
            raise PolicyError("Provider estimate must be nonnegative integer micro-units")
        with self.db.transaction() as connection:
            project = self.db.get(d.Project, request.project_id, connection)
            if request.currency != project.currency:
                raise PolicyError("Request currency differs from project currency")
            if self.summary(project.id, connection)["remaining_micros"] < estimate:
                raise PolicyError("Project budget exceeded; generation was not submitted")
            existing = [a for a in self.db.list(d.GenerationAttempt, project.id, connection) if a.request_id == request.id]
            if any(a.status in ACTIVE or a.status == d.WorkflowStatus.SUCCEEDED for a in existing):
                raise PolicyError("Request already active or completed; duplicate generation rejected")
            if attempt_number != len(existing) + 1:
                raise PolicyError("Invalid attempt sequence")
            request = revised(request, estimated_cost_micros=estimate)
            self.db.save(request, connection)
            attempt = d.GenerationAttempt(project_id=project.id, request_id=request.id,
                                           provider_id=request.provider_id, model_id=request.model_id,
                                           attempt_number=attempt_number, reserved_micros=estimate)
            return self.db.save(attempt, connection)

    def settle(self, attempt_id: UUID, actual: int | None, status: d.WorkflowStatus,
               error: str | None = None):
        if status not in {d.WorkflowStatus.SUCCEEDED, d.WorkflowStatus.FAILED, d.WorkflowStatus.CANCELLED}:
            raise PolicyError("Settlement requires a terminal job status")
        if actual is None or isinstance(actual, bool) or not isinstance(actual, int) or actual < 0:
            raise PolicyError("Unknown/invalid actual cost; reservation retained for reconciliation")
        with self.db.transaction() as connection:
            attempt = self.db.get(d.GenerationAttempt, attempt_id, connection)
            if attempt.status not in ACTIVE:
                raise PolicyError("Attempt already settled")
            project = self.db.get(d.Project, attempt.project_id, connection)
            expense = d.ProductionCost(project_id=project.id, attempt_id=attempt.id,
                                       provider_id=attempt.provider_id, model_id=attempt.model_id,
                                       amount_micros=actual, currency=project.currency)
            self.db.save(expense, connection)
            attempt = revised(attempt, actual_cost_micros=actual, status=status, error=error)
            self.db.save(attempt, connection)
            # Actual overruns are recorded truthfully. Negative remaining funds block new work.
            self.db.save(d.KnowledgeEntry(project_id=project.id, category="expense", related_id=expense.id,
                                          content=f"Simulated expense: {actual} micro-{project.currency}"), connection)
            return attempt
