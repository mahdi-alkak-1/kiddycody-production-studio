from datetime import datetime
from uuid import uuid4

import pytest
from pydantic import ValidationError

from kiddycody.config import load_settings
from kiddycody.costs import parse_money
from kiddycody.domain import Project, Scene
from kiddycody.errors import ConfigurationError, PolicyError


def test_config_defaults_and_precedence(tmp_path):
    settings = load_settings(tmp_path, {})
    assert settings.data_dir == tmp_path / ".data"
    assert not settings.paid_operations
    (tmp_path / "config").mkdir()
    (tmp_path / "config/development.toml").write_text('[studio]\ncurrency="EUR"\n')
    (tmp_path / ".env").write_text('KIDDYCODY_CURRENCY="GBP"\nKIDDYCODY_PAID_OPERATIONS=false\n')
    assert load_settings(tmp_path, {}).currency == "GBP"
    assert load_settings(tmp_path, {"KIDDYCODY_CURRENCY": "USD"}).currency == "USD"


@pytest.mark.parametrize("environment", [
    {"KIDDYCODY_PAID_OPERATIONS": "maybe"}, {"KIDDYCODY_CURRENCY": "usd"},
    {"KIDDYCODY_DATA_DIR": "../outside"}, {"KIDDYCODY_DATA_DIR": "."},
    {"KIDDYCODY_DATA_DIR": "src/data"}, {"KIDDYCODY_UNKNOWN": "true"},
])
def test_invalid_config(tmp_path, environment):
    with pytest.raises(ConfigurationError):
        load_settings(tmp_path, environment)


def test_bad_local_config(tmp_path):
    (tmp_path / ".env").write_text("not an assignment")
    with pytest.raises(ConfigurationError):
        load_settings(tmp_path, {})


@pytest.mark.parametrize("changes", [
    {"name": " "}, {"budget_micros": -1}, {"budget_micros": 1.2}, {"budget_micros": True},
    {"currency": "dollars"}, {"schema_version": 2}, {"surprise": "x"},
    {"created_at": datetime(2026, 1, 1)}, {"metadata": {"invalid": object()}},
])
def test_invalid_project(changes):
    with pytest.raises(ValidationError):
        Project.model_validate({"name": "Demo", **changes})


def test_roundtrip_and_unique_ids():
    project = Project(name="Demo", metadata={"custom": {"value": 12}})
    assert Project.model_validate_json(project.model_dump_json()) == project
    assert project.id != Project(name="Demo").id
    assert project.created_at.utcoffset().total_seconds() == 0


@pytest.mark.parametrize("duration", [0, -1, float("nan"), float("inf")])
def test_invalid_scene_duration(duration):
    with pytest.raises(ValidationError):
        Scene(project_id=uuid4(), sequence=1, description="Test", duration_seconds=duration)


@pytest.mark.parametrize("value", ["-1", "nan", "Infinity", "0.0000001", "bad"])
def test_invalid_money(value):
    with pytest.raises(PolicyError):
        parse_money(value)


def test_money_exact():
    assert parse_money("0.000001") == 1
    assert parse_money("1.20") == 1_200_000
