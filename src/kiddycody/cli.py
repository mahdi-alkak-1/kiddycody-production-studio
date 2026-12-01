"""Windows-friendly argparse CLI; JSON output is reusable by future UI tooling."""

import argparse
import json
import platform
import shutil
import sqlite3
import sys
from pathlib import Path
from uuid import UUID

from pydantic import ValidationError

from . import __version__
from .config import load_settings
from .costs import parse_money
from .domain import Project
from .errors import StudioError
from .studio import Studio


def parser() -> argparse.ArgumentParser:
    cli = argparse.ArgumentParser(description="KiddyCody offline production foundation (Phase 1)")
    cli.add_argument("--root", type=Path, default=Path.cwd(), help="Project root containing config and .data (default: current directory)")
    commands = cli.add_subparsers(dest="command", required=True)
    commands.add_parser("status", help="Show environment, local paths and execution policy")
    commands.add_parser("db-init", help="Initialize or migrate the local SQLite database")
    create = commands.add_parser("project-create", help="Create an isolated production project")
    create.add_argument("name")
    create.add_argument("--budget", default="0", help="Budget in currency units, e.g. 5.00 (default: 0)")
    commands.add_parser("project-list", help="List saved projects")
    for name, help_text in [("project-show", "Show a project by UUID"), ("budget", "Show expenses, reservations and remaining budget")]:
        command = commands.add_parser(name, help=help_text)
        command.add_argument("project_id", type=UUID)
    mock = commands.add_parser("mock-run", help="Create a project and run an offline two-scene workflow; simulated cost 1.20")
    mock.add_argument("--name", default="Mock production")
    mock.add_argument("--budget", default="5.00", help="Simulated project budget (default: 5.00)")
    return cli


def main(argv=None) -> int:
    args = parser().parse_args(argv)
    try:
        settings = load_settings(args.root)
        studio = Studio(settings)
        if args.command == "status":
            output = {"version": __version__, "python": platform.python_version(), "sqlite": sqlite3.sqlite_version,
                      "root": str(settings.root), "database": str(settings.database_path),
                      "database_exists": settings.database_path.is_file(),
                      "paid_operations_configured": settings.paid_operations, "live_providers_executable": False,
                      "tools": {name: bool(shutil.which(name)) for name in ("git", "gh", "ffmpeg", "ffprobe")}}
        elif args.command == "db-init":
            studio.db.initialize()
            output = {"database": str(settings.database_path), "schema_version": 1, "initialized": True}
        elif args.command == "project-create":
            output = studio.create_project(args.name, parse_money(args.budget)).model_dump(mode="json")
        elif args.command == "project-list":
            output = [p.model_dump(mode="json") for p in studio.db.list(Project)]
        elif args.command == "project-show":
            output = studio.db.get(Project, args.project_id).model_dump(mode="json")
        elif args.command == "budget":
            output = studio.generation.costs.summary(args.project_id)
        else:
            output = studio.run_mock(args.name, parse_money(args.budget)).model_dump(mode="json")
        print(json.dumps(output, indent=2))
        return 0
    except StudioError as exc:
        print(f"Error: {exc}", file=sys.stderr)
    except ValidationError:
        print("Error: invalid production data; check required fields and value ranges", file=sys.stderr)
    except (OSError, ValueError):
        print("Error: invalid value or inaccessible local path; check inputs and file permissions", file=sys.stderr)
    return 2
