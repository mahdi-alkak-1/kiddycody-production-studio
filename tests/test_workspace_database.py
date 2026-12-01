import sqlite3
import os
import subprocess
from uuid import uuid4

import pytest

from kiddycody import domain as d
from kiddycody.errors import PersistenceError, WorkspaceError
from kiddycody.persistence import Database, revised
from kiddycody.workspace import FOLDERS, Workspace


def test_project_creation_and_database_reopen(studio):
    project = studio.create_project("Same name", 3_000_000)
    other = studio.create_project("Same name", 3_000_000)
    assert project.id != other.id
    db = Database(studio.settings.database_path)
    db.initialize()
    assert db.get(d.Project, project.id) == project
    for folder in FOLDERS:
        assert (studio.workspace.project_path(project.id) / folder).is_dir()
    assert len(db.list(d.Project)) == 2


def test_exclusive_writes_and_cross_project_isolation(studio):
    first = studio.create_project("First", 0)
    second = studio.create_project("Second", 0)
    studio.workspace.write(first.id, "scripts/story.txt", b"first")
    studio.workspace.write(second.id, "scripts/story.txt", b"second")
    assert studio.workspace.resolve(first.id, "scripts/story.txt").read_bytes() == b"first"
    with pytest.raises(WorkspaceError):
        studio.workspace.write(first.id, "scripts/story.txt", b"overwrite")
    with pytest.raises(WorkspaceError):
        studio.workspace.initialize(first.id)


@pytest.mark.parametrize("path", ["../other", "/etc/passwd", "C:/Windows/x", "C:relative",
                                      "\\\\server\\share", "a/../../b", "a\\b", "a//b", "a/./b",
                                      "a/file:stream", "CON", "NUL.txt", "a/b.", "a/b ", "", "a/\x00"])
def test_unsafe_paths(studio, path):
    project = studio.create_project("Paths", 0)
    with pytest.raises(WorkspaceError):
        studio.workspace.write(project.id, path, b"unsafe")


def test_symlink_escape(studio):
    first = studio.create_project("First", 0)
    second = studio.create_project("Second", 0)
    link = studio.workspace.project_path(first.id) / "external"
    try:
        link.symlink_to(studio.workspace.project_path(second.id), target_is_directory=True)
    except OSError:
        if os.name != "nt":
            raise
        target = studio.workspace.project_path(second.id)
        command = "New-Item -ItemType Junction -Path '" + str(link).replace("'", "''") + "' -Target '" + str(target).replace("'", "''") + "' | Out-Null"
        subprocess.run(["powershell", "-NoProfile", "-Command", command], check=True, capture_output=True)
    with pytest.raises(WorkspaceError):
        studio.workspace.write(first.id, "external/evil.txt", b"no")
    assert not (studio.workspace.project_path(second.id) / "evil.txt").exists()


def test_workspace_root_link_rejected(studio):
    project = studio.create_project("Actual", 0)
    if os.name != "nt":
        return
    alias = studio.settings.data_dir / "alias"
    target = studio.workspace.project_path(project.id)
    command = "New-Item -ItemType Junction -Path '" + str(alias).replace("'", "''") + "' -Target '" + str(target).replace("'", "''") + "' | Out-Null"
    subprocess.run(["powershell", "-NoProfile", "-Command", command], check=True, capture_output=True)
    with pytest.raises(WorkspaceError):
        Workspace(alias)


def test_cross_project_relations_and_missing_parent(studio):
    first = studio.create_project("First", 0)
    second = studio.create_project("Second", 0)
    character = studio.db.save(d.Character(project_id=first.id, name="One", description="Example"))
    with pytest.raises(PersistenceError, match="Cross-project"):
        studio.db.save(d.Scene(project_id=second.id, sequence=1, description="Bad", duration_seconds=1,
                               character_ids=[character.id]))
    with pytest.raises(PersistenceError):
        studio.db.save(d.Scene(project_id=uuid4(), sequence=1, description="Bad", duration_seconds=1))


def test_ownership_is_immutable(studio):
    first = studio.create_project("First", 0)
    second = studio.create_project("Second", 0)
    scene = studio.db.save(d.Scene(project_id=first.id, sequence=1, description="Safe", duration_seconds=1))
    with pytest.raises(PersistenceError, match="immutable"):
        studio.db.save(revised(scene, project_id=second.id))


def test_duplicate_scene_and_transaction_rollback(studio):
    project = studio.create_project("Unique", 0)
    with pytest.raises(PersistenceError):
        with studio.db.transaction() as connection:
            for _ in range(2):
                studio.db.save(d.Scene(project_id=project.id, sequence=1, description="Duplicate", duration_seconds=1), connection)
    assert studio.db.list(d.Scene, project.id) == []


def test_unknown_database_version_is_preserved(tmp_path):
    path = tmp_path / "future.sqlite3"
    with sqlite3.connect(path) as connection:
        connection.execute("PRAGMA user_version=99")
    with pytest.raises(PersistenceError, match="newer"):
        Database(path).initialize()
    with sqlite3.connect(path) as connection:
        assert connection.execute("PRAGMA user_version").fetchone()[0] == 99


def test_unrelated_database_is_preserved(tmp_path):
    path = tmp_path / "unrelated.sqlite3"
    with sqlite3.connect(path) as connection:
        connection.execute("CREATE TABLE personal (name TEXT)")
    with pytest.raises(PersistenceError, match="unversioned|Unversioned"):
        Database(path).initialize()


def test_missing_database(tmp_path):
    with pytest.raises(PersistenceError, match="db-init"):
        Database(tmp_path / "missing.sqlite3").list(d.Project)


def test_database_path_is_directory(tmp_path):
    path = tmp_path / "database.sqlite3"
    path.mkdir()
    with pytest.raises(PersistenceError, match="Cannot open"):
        Database(path).initialize()


def test_project_currency_is_immutable(studio):
    project = studio.create_project("Currency", 100_000)
    with pytest.raises(PersistenceError, match="currency is immutable"):
        studio.db.save(revised(project, currency="EUR"))


def test_corrupt_record_rejected(studio):
    project = studio.create_project("Corruption test", 0)
    with sqlite3.connect(studio.db.path) as connection:
        connection.execute("UPDATE projects SET payload=? WHERE id=?", ('{"schema_version":99}', str(project.id)))
    with pytest.raises(PersistenceError):
        studio.db.get(d.Project, project.id)
