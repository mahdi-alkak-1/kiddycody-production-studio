"""Media file registration; large content remains outside the database."""

import hashlib
from uuid import UUID

from .domain import MediaAsset, Modality
from .persistence import Database
from .workspace import Workspace


class AssetStore:
    def __init__(self, db: Database, workspace: Workspace):
        self.db, self.workspace = db, workspace

    def register(self, project_id: UUID, relative_path: str, modality: Modality,
                 *, scene_id: UUID | None = None, attempt_id: UUID | None = None,
                 mime_type: str = "application/json") -> MediaAsset:
        path = self.workspace.resolve(project_id, relative_path)
        digest = hashlib.sha256()
        with path.open("rb") as stream:
            while chunk := stream.read(1024 * 1024):
                digest.update(chunk)
        return self.db.save(MediaAsset(project_id=project_id, relative_path=relative_path,
                                       modality=modality, scene_id=scene_id, attempt_id=attempt_id,
                                       mime_type=mime_type, size_bytes=path.stat().st_size,
                                       sha256=digest.hexdigest()))
