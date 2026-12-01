"""Offline sample planning for foundation exercises, not creative AI."""

from . import domain as d


def mock_plan(project: d.Project):
    brief = d.CreativeBrief(project_id=project.id, objective="Demonstrate an offline production workflow",
                            audience="Studio developers", tone="Friendly", constraints=["No real generation"])
    script = d.ProductionScript(project_id=project.id, brief_id=brief.id,
                                title="A little discovery", body="A curious character finds a colorful garden and shares it.")
    character = d.Character(project_id=project.id, name="Cody", description="Curious fictional explorer")
    environment = d.Environment(project_id=project.id, name="Garden", description="A colorful imaginary garden")
    scenes = [d.Scene(project_id=project.id, script_id=script.id, sequence=index,
                       description=description, duration_seconds=5, character_ids=[character.id],
                       environment_id=environment.id)
              for index, description in enumerate(["Cody discovers the garden", "Cody shares the discovery"], 1)]
    storyboard = d.Storyboard(project_id=project.id, script_id=script.id, scene_ids=[s.id for s in scenes])
    return brief, script, character, environment, scenes, storyboard
