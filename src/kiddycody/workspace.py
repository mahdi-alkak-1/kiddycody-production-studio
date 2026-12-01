"""Project-scoped files with exclusive writes and portable Windows path checks."""

import json
import re
from pathlib import Path, PurePosixPath, PureWindowsPath
from uuid import UUID

from .errors import WorkspaceError

FOLDERS = (
    "briefs", "research", "scripts", "storyboards", "references/characters",
    "references/environments", "generated/images", "generated/videos", "audio/voiceovers",
    "audio/music", "audio/sound_effects", "editing", "exports", "logs",
)


def validate_relative(value: str) -> PurePosixPath:
    windows = PureWindowsPath(value)
    parts = value.split("/")
    reserved = {"CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(1, 10)),
                *(f"LPT{i}" for i in range(1, 10))}
    if (not value or windows.drive or windows.root or "\\" in value
            or any(part in {"", ".", ".."} for part in parts)
            or any(re.search(r'[<>:"|?*\x00-\x1f]', part) for part in parts)
            or any(part.endswith((".", " ")) for part in parts)
            or any(part.split(".")[0].upper() in reserved for part in parts)):
        raise WorkspaceError("Unsafe path; use a relative portable path inside the project")
    return PurePosixPath(value)


class Workspace:
    def __init__(self, root: Path):
        if root.absolute() != root.resolve():
            raise WorkspaceError("Workspace root must not traverse filesystem links")
        self.root = root.resolve()

    def project_path(self, project_id: UUID) -> Path:
        path = self.root / str(UUID(str(project_id)))
        if path.resolve() != path or path.is_symlink():
            raise WorkspaceError("Project workspace escapes storage root")
        return path

    def initialize(self, project_id: UUID) -> Path:
        self.root.mkdir(parents=True, exist_ok=True)
        path = self.project_path(project_id)
        try:
            path.mkdir(exist_ok=False)
            for folder in FOLDERS:
                (path / folder).mkdir(parents=True, exist_ok=True)
            self.write(project_id, "logs/workspace.json",
                       json.dumps({"project_id": str(project_id), "schema_version": 1}).encode())
        except FileExistsError as exc:
            raise WorkspaceError("Workspace already exists; refusing to overwrite") from exc
        return path

    def resolve(self, project_id: UUID, relative: str) -> Path:
        parts = validate_relative(relative).parts
        base = self.project_path(project_id)
        if not base.is_dir():
            raise WorkspaceError("Project workspace does not exist")
        path = base.joinpath(*parts)
        # Resolve junctions/symlinks too; reject even links to another location in the project.
        cursor = base
        for part in parts:
            cursor = cursor / part
            if cursor.is_symlink() or (hasattr(cursor, "is_junction") and cursor.is_junction()):
                raise WorkspaceError("Linked paths are not permitted in production workspaces")
        if not path.resolve().is_relative_to(base.resolve()):
            raise WorkspaceError("Path escapes the project workspace")
        return path

    def write(self, project_id: UUID, relative: str, content: bytes) -> Path:
        path = self.resolve(project_id, relative)
        path.parent.mkdir(parents=True, exist_ok=True)
        # Recheck after parent creation, then refuse to replace an existing file.
        path = self.resolve(project_id, relative)
        try:
            with path.open("xb") as stream:
                stream.write(content)
        except FileExistsError as exc:
            raise WorkspaceError("Asset already exists; refusing to overwrite") from exc
        return path
