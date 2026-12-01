"""Simple relational knowledge, with explicit human review separate from observations."""

from uuid import UUID

from .domain import HumanApproval, KnowledgeEntry
from .persistence import Database, revised


class KnowledgeStore:
    def __init__(self, db: Database):
        self.db = db

    def approve(self, entry_id: UUID, reviewer: str, notes: str = "") -> KnowledgeEntry:
        with self.db.transaction() as connection:
            entry = self.db.get(KnowledgeEntry, entry_id, connection)
            approval = HumanApproval(project_id=entry.project_id, target_id=entry.id,
                                     decision="approved", purpose="knowledge", reviewer=reviewer, notes=notes)
            self.db.save(approval, connection)
            entry = revised(entry, approval_id=approval.id)
            return self.db.save(entry, connection)

    def search(self, *, category: str | None = None, approved_only: bool = True) -> list[KnowledgeEntry]:
        entries = self.db.list(KnowledgeEntry)
        return [entry for entry in entries if (not approved_only or entry.approval_id is not None)
                and (category is None or entry.category == category)]
