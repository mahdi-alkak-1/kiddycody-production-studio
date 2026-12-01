import json
import os
import subprocess
import sys

import pytest

from kiddycody import domain as d
from kiddycody.cli import main
from kiddycody.errors import PersistenceError, PolicyError
from kiddycody.knowledge import KnowledgeStore
from kiddycody.persistence import TABLES, revised
from kiddycody.quality import review_asset


def test_end_to_end_all_records_and_knowledge_approval(studio):
    project = studio.run_mock("End to end", 5_000_000)
    assert project.status == d.WorkflowStatus.SUCCEEDED
    assert len(studio.db.list(d.Scene, project.id)) == 2
    for kind in (d.MediaAsset, d.GenerationAttempt, d.GenerationResult, d.ProductionCost, d.QualityReview):
        assert len(studio.db.list(kind, project.id)) == 12
    assert all(r.passed for r in studio.db.list(d.QualityReview, project.id))
    assert [p.stage for p in studio.db.list(d.WorkflowProgress, project.id)] == ["created", "planning", "generation", "integrity_review", "complete"]
    budget = studio.generation.costs.summary(project.id)
    assert (budget["spent_micros"], budget["remaining_micros"], budget["reserved_micros"]) == (1_200_000, 3_800_000, 0)
    manifest = json.loads(studio.workspace.resolve(project.id, "exports/mock-manifest.json").read_text())
    assert manifest["simulated"] and not manifest["real_media"]
    assert len(manifest["asset_ids"]) == 12
    knowledge = KnowledgeStore(studio.db)
    assert knowledge.search() == []
    entry = knowledge.search(approved_only=False)[0]
    approved = knowledge.approve(entry.id, "Test human", "Reviewed offline example")
    assert approved.source == "automatic"  # Provenance survives approval.
    assert knowledge.search() == [approved]
    for kind in TABLES:
        records = studio.db.list(kind)
        assert records, kind
        for record in records:
            assert kind.model_validate_json(record.model_dump_json()) == record
    # Independent second workflow reuses provider/model catalog without timestamp conflicts.
    second = studio.run_mock("Another project", 5_000_000)
    assert second.id != project.id
    assert len(studio.db.list(d.AIProvider)) == 1


def test_failed_workflow_records_progress(studio):
    with pytest.raises(PolicyError, match="budget"):
        studio.run_mock("Insufficient", 0)
    project = studio.db.list(d.Project)[0]
    assert project.status == d.WorkflowStatus.FAILED
    assert studio.db.list(d.WorkflowProgress, project.id)[-1].stage == "failed"
    assert studio.db.list(d.GenerationAttempt, project.id) == []


def test_knowledge_cannot_use_unrelated_approval(studio):
    project = studio.create_project("Knowledge", 0)
    first = studio.db.save(d.KnowledgeEntry(project_id=project.id, category="lesson", content="One"))
    second = studio.db.save(d.KnowledgeEntry(project_id=project.id, category="lesson", content="Two"))
    approved = KnowledgeStore(studio.db).approve(first.id, "Human")
    with pytest.raises(PersistenceError, match="immutable"):
        studio.db.save(revised(approved, content="Unreviewed replacement"))
    with pytest.raises(PersistenceError, match="matching"):
        studio.db.save(revised(second, approval_id=approved.approval_id))
    approval = studio.db.get(d.HumanApproval, approved.approval_id)
    with pytest.raises(PersistenceError, match="append-only"):
        studio.db.save(revised(approval, decision="rejected"))


def test_integrity_review_detects_tampering(studio):
    project = studio.run_mock("Integrity", 5_000_000)
    asset = studio.db.list(d.MediaAsset, project.id)[0]
    studio.workspace.resolve(project.id, asset.relative_path).write_bytes(b"corrupted test fixture")
    assert not review_asset(asset, studio.workspace).passed


def test_cli_commands(tmp_path, capsys, monkeypatch):
    for key in list(os.environ):
        if key.startswith("KIDDYCODY_"):
            monkeypatch.delenv(key)
    root = ["--root", str(tmp_path)]
    assert main(root + ["status"]) == 0
    assert not json.loads(capsys.readouterr().out)["live_providers_executable"]
    assert main(root + ["project-list"]) == 2
    assert "db-init" in capsys.readouterr().err
    assert main(root + ["db-init"]) == 0
    capsys.readouterr()
    assert main(root + ["project-create", "CLI demo", "--budget", "2.50"]) == 0
    project = json.loads(capsys.readouterr().out)
    assert main(root + ["project-list"]) == 0
    assert json.loads(capsys.readouterr().out)[0]["id"] == project["id"]
    assert main(root + ["project-show", project["id"]]) == 0
    assert json.loads(capsys.readouterr().out)["name"] == "CLI demo"
    assert main(root + ["budget", project["id"]]) == 0
    assert json.loads(capsys.readouterr().out)["remaining_micros"] == 2_500_000
    assert main(root + ["mock-run", "--budget", "2"]) == 0
    assert json.loads(capsys.readouterr().out)["status"] == "succeeded"
    assert main(root + ["project-create", "Bad", "--budget", "nan"]) == 2
    assert "Error:" in capsys.readouterr().err


def test_cli_module_entrypoint(tmp_path):
    result = subprocess.run([sys.executable, "-m", "kiddycody", "--help"], capture_output=True, text=True)
    assert result.returncode == 0
    assert "mock-run" in result.stdout
    result = subprocess.run([sys.executable, "-m", "kiddycody", "--root", str(tmp_path), "project-show", "bad-id"], capture_output=True, text=True)
    assert result.returncode == 2
    assert "invalid UUID" in result.stderr
