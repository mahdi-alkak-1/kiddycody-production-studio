"""SQLite repository: one typed table per record, validated JSON and relationships.

Connections are short lived. BEGIN IMMEDIATE serializes budget reservations.
No destructive migrations or media blobs; unsupported newer schemas fail closed.
"""

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from uuid import UUID

from pydantic import ValidationError

from . import domain as d
from .errors import PersistenceError

TABLES = {
    d.Project: "projects", d.CreativeBrief: "briefs", d.ProductionScript: "scripts",
    d.Character: "characters", d.Environment: "environments", d.Scene: "scenes",
    d.Storyboard: "storyboards", d.MediaAsset: "assets", d.AIProvider: "providers",
    d.AIModel: "models", d.GenerationRequest: "requests", d.GenerationAttempt: "attempts",
    d.GenerationResult: "results", d.ProductionCost: "expenses", d.QualityReview: "reviews",
    d.HumanApproval: "approvals", d.WorkflowProgress: "workflow", d.KnowledgeEntry: "knowledge",
}
LINKS = {"brief_id": d.CreativeBrief, "script_id": d.ProductionScript,
         "scene_id": d.Scene, "scene_ids": d.Scene, "character_ids": d.Character,
         "environment_id": d.Environment, "reference_asset_ids": d.MediaAsset,
         "provider_id": d.AIProvider, "model_id": d.AIModel,
         "request_id": d.GenerationRequest, "attempt_id": d.GenerationAttempt,
         "asset_id": d.MediaAsset, "asset_ids": d.MediaAsset, "approval_id": d.HumanApproval}
MIGRATION_VERSION = 1


def revised(record: d.Record, **changes):
    """Validate updates (Pydantic model_copy(update=...) intentionally skips validation)."""
    return type(record).model_validate({**record.model_dump(), **changes, "updated_at": d.now()})


class Database:
    def __init__(self, path: Path):
        self.path = path

    def _connect(self):
        try:
            return sqlite3.connect(self.path, timeout=10)
        except sqlite3.Error as exc:
            raise PersistenceError("Cannot open database; check its path and file permissions") from exc

    @contextmanager
    def transaction(self):
        if not self.path.exists():
            raise PersistenceError("Database not initialized; run db-init")
        connection = self._connect()
        connection.row_factory = sqlite3.Row
        try:
            connection.execute("PRAGMA foreign_keys=ON")
            version = connection.execute("PRAGMA user_version").fetchone()[0]
            if version != MIGRATION_VERSION:
                raise PersistenceError("Unsupported database schema; initialize/migrate with a compatible version")
            connection.execute("BEGIN IMMEDIATE")
            yield connection
            connection.commit()
        except sqlite3.Error as exc:
            connection.rollback()
            raise PersistenceError("Database operation failed; check integrity, duplicates and permissions") from exc
        except BaseException:
            connection.rollback()
            raise
        finally:
            connection.close()

    def initialize(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        connection = self._connect()
        try:
            connection.execute("PRAGMA foreign_keys=ON")
            connection.execute("BEGIN IMMEDIATE")
            version = connection.execute("PRAGMA user_version").fetchone()[0]
            if version > MIGRATION_VERSION:
                raise PersistenceError("Database is newer than this application; refusing to modify it")
            if version == 0:
                # Migration 1 is atomic; append migration functions here for later releases.
                existing = connection.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
                if existing:
                    raise PersistenceError("Unversioned nonempty database; refusing to adopt unrelated data")
                for kind, table in TABLES.items():
                    project = ", project_id TEXT NOT NULL REFERENCES projects(id)" if issubclass(kind, d.ProjectRecord) else ""
                    connection.execute(f"CREATE TABLE {table} (id TEXT PRIMARY KEY, payload TEXT NOT NULL CHECK(json_valid(payload)){project})")
                    if project:
                        connection.execute(f"CREATE INDEX {table}_project ON {table}(project_id)")
                connection.execute("CREATE UNIQUE INDEX scene_sequence ON scenes(project_id, json_extract(payload, '$.sequence'))")
                connection.execute("CREATE UNIQUE INDEX expense_attempt ON expenses(json_extract(payload, '$.attempt_id'))")
                connection.execute("CREATE UNIQUE INDEX attempt_number ON attempts(json_extract(payload, '$.request_id'), json_extract(payload, '$.attempt_number'))")
                connection.execute("CREATE UNIQUE INDEX asset_path ON assets(project_id, json_extract(payload, '$.relative_path'))")
                connection.execute("PRAGMA user_version=1")
            connection.commit()
        except sqlite3.Error as exc:
            connection.rollback()
            raise PersistenceError("Database initialization failed") from exc
        finally:
            connection.close()

    def get(self, kind, record_id: UUID, connection=None):
        if connection is None:
            with self.transaction() as connection:
                return self.get(kind, record_id, connection)
        row = connection.execute(f"SELECT payload FROM {TABLES[kind]} WHERE id=?", (str(record_id),)).fetchone()
        if row is None:
            raise PersistenceError(f"{kind.__name__} not found: {record_id}")
        try:
            return kind.model_validate_json(row[0])
        except (ValidationError, ValueError) as exc:
            raise PersistenceError(f"Invalid or unsupported {kind.__name__} record") from exc

    def list(self, kind, project_id: UUID | None = None, connection=None):
        if connection is None:
            with self.transaction() as connection:
                return self.list(kind, project_id, connection)
        query = f"SELECT payload FROM {TABLES[kind]}"
        args = ()
        if project_id is not None:
            if not issubclass(kind, d.ProjectRecord):
                raise PersistenceError("This record type is not scoped to a project")
            query += " WHERE project_id=?"
            args = (str(project_id),)
        query += " ORDER BY rowid"
        try:
            return [kind.model_validate_json(row[0]) for row in connection.execute(query, args)]
        except (ValidationError, ValueError) as exc:
            raise PersistenceError("Stored record validation failed") from exc

    def save(self, record: d.Record, connection=None):
        if connection is None:
            with self.transaction() as connection:
                return self.save(record, connection)
        kind = type(record)
        if kind not in TABLES:
            raise PersistenceError("Unsupported record type")
        # Revalidate nested mutable containers too; never trust model_construct callers.
        record = kind.model_validate(record.model_dump())
        project_id = getattr(record, "project_id", None)
        if project_id:
            self.get(d.Project, project_id, connection)
        for field, target in LINKS.items():
            value = getattr(record, field, None)
            if value is None:
                continue
            for identifier in value if isinstance(value, list) else [value]:
                linked = self.get(target, identifier, connection)
                if project_id and getattr(linked, "project_id", project_id) != project_id:
                    raise PersistenceError("Cross-project relationship rejected")
        if hasattr(record, "model_id"):
            model = self.get(d.AIModel, record.model_id, connection)
            if model.provider_id != record.provider_id:
                raise PersistenceError("Model does not belong to provider")
            if isinstance(record, d.GenerationRequest) and record.modality not in model.modalities:
                raise PersistenceError("Model does not support requested modality")
        if isinstance(record, (d.GenerationAttempt, d.GenerationResult)):
            request = self.get(d.GenerationRequest, record.request_id, connection)
            if isinstance(record, d.GenerationAttempt) and (record.provider_id, record.model_id) != (request.provider_id, request.model_id):
                raise PersistenceError("Attempt does not match request provider/model")
            if isinstance(record, d.GenerationResult):
                attempt = self.get(d.GenerationAttempt, record.attempt_id, connection)
                if attempt.request_id != record.request_id:
                    raise PersistenceError("Result does not match attempt request")
                if attempt.status != record.status:
                    raise PersistenceError("Result does not match terminal attempt status")
                if any(self.get(d.MediaAsset, asset_id, connection).attempt_id != attempt.id for asset_id in record.asset_ids):
                    raise PersistenceError("Result assets do not belong to its attempt")
        if isinstance(record, d.MediaAsset) and record.attempt_id:
            attempt = self.get(d.GenerationAttempt, record.attempt_id, connection)
            request = self.get(d.GenerationRequest, attempt.request_id, connection)
            if record.scene_id != request.scene_id or record.modality != request.modality:
                raise PersistenceError("Asset scene/modality does not match its generation request")
        if isinstance(record, d.Storyboard):
            if any(self.get(d.Scene, identifier, connection).script_id != record.script_id for identifier in record.scene_ids):
                raise PersistenceError("Storyboard scenes do not belong to its script")
        if isinstance(record, d.ProductionCost):
            attempt = self.get(d.GenerationAttempt, record.attempt_id, connection)
            project = self.get(d.Project, project_id, connection)
            if (record.provider_id, record.model_id, record.currency) != (attempt.provider_id, attempt.model_id, project.currency):
                raise PersistenceError("Expense identity or currency mismatch")
        if isinstance(record, d.HumanApproval):
            # A durable target must already exist, in the same project.
            targets = [self.list(k, project_id, connection) for k in TABLES if issubclass(k, d.ProjectRecord) and k is not d.HumanApproval]
            if not any(item.id == record.target_id for group in targets for item in group):
                raise PersistenceError("Approval target must exist in this project")
        if isinstance(record, d.KnowledgeEntry) and record.approval_id:
            approval = self.get(d.HumanApproval, record.approval_id, connection)
            if approval.target_id != record.id or approval.purpose != "knowledge" or approval.decision != "approved":
                raise PersistenceError("Knowledge requires an explicit matching human approval")
        table = TABLES[kind]
        old = connection.execute(f"SELECT payload FROM {table} WHERE id=?", (str(record.id),)).fetchone()
        if old:
            previous = kind.model_validate_json(old[0])
            if isinstance(record, d.Project) and previous.currency != record.currency:
                raise PersistenceError("Project currency is immutable")
            if isinstance(record, (d.ProductionCost, d.HumanApproval)):
                raise PersistenceError("Expenses and approvals are append-only")
            if isinstance(record, d.KnowledgeEntry) and previous.approval_id:
                if any(getattr(previous, field) != getattr(record, field)
                       for field in ("content", "category", "source", "related_id", "approval_id")):
                    raise PersistenceError("Approved knowledge is immutable; create a new observation for revision")
            if isinstance(record, d.GenerationRequest):
                if any(getattr(previous, field) != getattr(record, field)
                       for field in ("prompt", "modality", "parameters", "currency")):
                    raise PersistenceError("Generation request inputs are immutable; create a new request")
            if isinstance(record, d.GenerationAttempt):
                allowed = {d.WorkflowStatus.QUEUED: {d.WorkflowStatus.QUEUED, d.WorkflowStatus.RUNNING,
                                                   d.WorkflowStatus.SUCCEEDED, d.WorkflowStatus.FAILED, d.WorkflowStatus.CANCELLED},
                           d.WorkflowStatus.RUNNING: {d.WorkflowStatus.RUNNING, d.WorkflowStatus.SUCCEEDED,
                                                    d.WorkflowStatus.FAILED, d.WorkflowStatus.CANCELLED}}
                if record.status not in allowed.get(previous.status, set()):
                    raise PersistenceError("Invalid attempt state transition; terminal attempts are immutable")
            immutable = {"created_at", "project_id", *LINKS.keys()}
            if isinstance(record, d.KnowledgeEntry):
                immutable.remove("approval_id")
            if any(getattr(previous, f, None) != getattr(record, f, None) for f in immutable):
                raise PersistenceError("Record ownership and relationships are immutable")
            connection.execute(f"UPDATE {table} SET payload=? WHERE id=?", (record.model_dump_json(), str(record.id)))
        elif project_id:
            connection.execute(f"INSERT INTO {table}(id, payload, project_id) VALUES(?,?,?)",
                               (str(record.id), record.model_dump_json(), str(project_id)))
        else:
            connection.execute(f"INSERT INTO {table}(id, payload) VALUES(?,?)", (str(record.id), record.model_dump_json()))
        return record
