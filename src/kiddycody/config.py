"""Defaults < optional TOML < local .env < process environment.

Relative paths resolve against the explicit project root, never the caller's cwd.
The small .env parser supports KEY=value and quotes, not shell expansion.
"""

import os
import tomllib
from pathlib import Path
from typing import Mapping

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from .errors import ConfigurationError


class Settings(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    root: Path
    data_dir: Path
    currency: str = Field(default="USD", pattern=r"^[A-Z]{3}$")
    paid_operations: bool = False

    @property
    def database_path(self) -> Path:
        return self.data_dir / "studio.sqlite3"

    @property
    def workspace_root(self) -> Path:
        return self.data_dir / "workspaces"


def load_settings(root: Path, environ: Mapping[str, str] | None = None) -> Settings:
    root = root.resolve()
    values = {"data_dir": ".data", "currency": "USD", "paid_operations": False}
    try:
        config = root / "config" / "development.toml"
        if config.exists():
            with config.open("rb") as stream:
                document = tomllib.load(stream)
            if set(document) - {"studio"}:
                raise ConfigurationError("Only [studio] is supported in configuration")
            values.update(document.get("studio", {}))
        local = {}
        env_file = root / ".env"
        if env_file.exists():
            for line in env_file.read_text(encoding="utf-8-sig").splitlines():
                line = line.strip()
                if not line or line.startswith("#"):
                    continue
                key, sep, value = line.partition("=")
                if not sep:
                    raise ConfigurationError("Invalid .env line; expected KEY=value")
                local[key.strip()] = value.strip().strip("\"'")
        environment = dict(local)
        environment.update(os.environ if environ is None else environ)
        names = {"KIDDYCODY_DATA_DIR": "data_dir", "KIDDYCODY_CURRENCY": "currency",
                 "KIDDYCODY_PAID_OPERATIONS": "paid_operations"}
        for key, value in environment.items():
            if key.startswith("KIDDYCODY_") and key not in names:
                raise ConfigurationError("Unknown KIDDYCODY configuration variable")
            if key in names:
                values[names[key]] = value
        data_dir = (root / str(values["data_dir"])).resolve()
        if not data_dir.is_relative_to(root) or data_dir == root:
            raise ConfigurationError("Data directory must be inside the project root")
        relative = data_dir.relative_to(root)
        if relative.parts[0].lower() != ".data":
            raise ConfigurationError("Data directory must be within the Git-ignored .data directory")
        values["data_dir"] = data_dir
        return Settings(root=root, **values)
    except (OSError, ValueError, TypeError, ValidationError) as exc:
        raise ConfigurationError("Invalid local configuration; check paths and value types") from exc
