"""Application services reusable by the CLI and a future dashboard."""

import json
from uuid import UUID

from . import domain as d
from .config import Settings
from .creative import mock_plan
from .errors import StudioError
from .generation import GenerationService
from .persistence import Database, revised
from .providers import MockProvider
from .quality import review_asset
from .workspace import Workspace


class Studio:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.db = Database(settings.database_path)
        self.workspace = Workspace(settings.workspace_root)
        self.generation = GenerationService(self.db, settings, self.workspace)

    def create_project(self, name: str, budget_micros: int, description: str = "") -> d.Project:
        project = d.Project(name=name, budget_micros=budget_micros,
                            currency=self.settings.currency, description=description)
        with self.db.transaction() as connection:
            # Files are never deleted on failure; an incomplete folder is retained for diagnosis.
            self.workspace.initialize(project.id)
            self.db.save(project, connection)
            self.db.save(d.WorkflowProgress(project_id=project.id, stage="created", status=d.WorkflowStatus.DRAFT), connection)
        return project

    def progress(self, project_id: UUID, stage: str, status: d.WorkflowStatus, detail: str = ""):
        with self.db.transaction() as connection:
            project = self.db.get(d.Project, project_id, connection)
            self.db.save(revised(project, status=status), connection)
            self.db.save(d.WorkflowProgress(project_id=project_id, stage=stage, status=status, detail=detail), connection)

    def run_mock(self, name: str, budget_micros: int) -> d.Project:
        project = self.create_project(name, budget_micros, "Phase 1 offline mock workflow")
        self.progress(project.id, "planning", d.WorkflowStatus.RUNNING)
        try:
            brief, script, character, environment, scenes, storyboard = mock_plan(project)
            with self.db.transaction() as connection:
                for record in [brief, script, character, environment, *scenes, storyboard]:
                    self.db.save(record, connection)
            for folder, record in [("briefs", brief), ("scripts", script), ("storyboards", storyboard),
                                   ("references/characters", character), ("references/environments", environment)]:
                self.workspace.write(project.id, f"{folder}/{record.id}.json", record.model_dump_json(indent=2).encode())
            self.progress(project.id, "generation", d.WorkflowStatus.RUNNING)
            provider = MockProvider()
            asset_ids = []
            for scene in scenes:
                for modality in d.Modality:
                    request = d.GenerationRequest(project_id=project.id, scene_id=scene.id,
                                                   provider_id=provider.descriptor.id, model_id=provider.model.id,
                                                   modality=modality, prompt=scene.description, currency=project.currency)
                    result = self.generation.run(request, provider)
                    if result.status != d.WorkflowStatus.SUCCEEDED:
                        raise StudioError("Mock generation failed")
                    asset_ids.extend(result.asset_ids)
            self.progress(project.id, "integrity_review", d.WorkflowStatus.RUNNING)
            for asset_id in asset_ids:
                asset = self.db.get(d.MediaAsset, asset_id)
                review = self.db.save(review_asset(asset, self.workspace))
                if not review.passed:
                    raise StudioError("Mock artifact integrity check failed")
            manifest = {"project_id": str(project.id), "simulated": True, "real_media": False,
                        "asset_ids": [str(a) for a in asset_ids],
                        "budget": self.generation.costs.summary(project.id)}
            self.workspace.write(project.id, "exports/mock-manifest.json", json.dumps(manifest, indent=2).encode())
            self.db.save(d.KnowledgeEntry(project_id=project.id, category="workflow",
                                          content="Offline two-scene, six-modality workflow passed file integrity checks"))
            self.progress(project.id, "complete", d.WorkflowStatus.SUCCEEDED,
                          "Mock artifacts only; no video rendered and no human creative approval")
            history = self.db.list(d.WorkflowProgress, project.id)
            self.workspace.write(project.id, "logs/workflow.json",
                                 json.dumps([p.model_dump(mode="json") for p in history], indent=2).encode())
            return self.db.get(d.Project, project.id)
        except Exception:
            self.progress(project.id, "failed", d.WorkflowStatus.FAILED,
                          "Workflow stopped; inspect attempts, reservations and workspace artifacts")
            raise
