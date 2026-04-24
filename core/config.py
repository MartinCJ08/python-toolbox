"""Configuration helpers shared across toolbox scripts."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

PROJECT_ROOT = Path(__file__).resolve().parents[1]
_TRUE_VALUES = {"1", "true", "t", "yes", "y", "on"}
_FALSE_VALUES = {"0", "false", "f", "no", "n", "off"}


def _strip_quotes(value: str) -> str:
    if len(value) >= 2 and value[0] == value[-1] and value[0] in {"'", '"'}:
        return value[1:-1]
    return value


def _parse_dotenv_value(raw_value: str) -> str:
    """Parse a .env value, supporting quoted values and inline comments."""
    value = raw_value.strip()
    if not value:
        return ""

    if value[0] in {"'", '"'}:
        return _strip_quotes(value)

    # Keep unquoted values and strip trailing inline comments.
    if " #" in value:
        value = value.split(" #", 1)[0].rstrip()
    return value


def load_dotenv(path: str | Path = ".env", *, override: bool = False) -> dict[str, str]:
    """Load environment variables from a .env file into ``os.environ``."""
    env_path = Path(path)
    if not env_path.is_absolute():
        env_path = PROJECT_ROOT / env_path

    loaded: dict[str, str] = {}
    if not env_path.exists():
        return loaded

    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[len("export ") :].strip()
        if "=" not in line:
            continue

        key, raw_value = line.split("=", 1)
        key = key.strip()
        if not key:
            continue

        value = _parse_dotenv_value(raw_value)
        loaded[key] = value
        if override or key not in os.environ:
            os.environ[key] = value

    return loaded


def parse_bool(value: str) -> bool:
    """Convert common string boolean values into a bool."""
    normalized = value.strip().lower()
    if normalized in _TRUE_VALUES:
        return True
    if normalized in _FALSE_VALUES:
        return False
    raise ValueError(f"Cannot parse bool from '{value}'.")


def get_env(
    key: str,
    default: Any = None,
    *,
    cast: type | Callable[[str], Any] | None = None,
    required: bool = False,
) -> Any:
    """Read an environment variable with optional type casting."""
    value = os.getenv(key)
    if value is None:
        if required and default is None:
            raise KeyError(f"Missing required environment variable: {key}")
        return default

    if cast is None:
        return value

    if cast is bool:
        return parse_bool(value)
    if cast is Path:
        return Path(value).expanduser()
    return cast(value)


@dataclass(frozen=True)
class Settings:
    """Application runtime settings."""

    project_name: str
    environment: str
    debug: bool
    log_level: str
    log_file: Path | None
    project_root: Path

    def to_dict(self) -> dict[str, Any]:
        return {
            "project_name": self.project_name,
            "environment": self.environment,
            "debug": self.debug,
            "log_level": self.log_level,
            "log_file": str(self.log_file) if self.log_file else None,
            "project_root": str(self.project_root),
        }


def load_settings(env_file: str | Path | None = ".env") -> Settings:
    """Build and return typed settings from environment variables."""
    if env_file:
        load_dotenv(env_file)

    project_name = str(get_env("PROJECT_NAME", "python-toolbox"))
    environment = str(get_env("APP_ENV", get_env("ENV", "development")))
    debug_raw = get_env("DEBUG", None)
    if debug_raw is None:
        debug = False
    else:
        try:
            debug = parse_bool(str(debug_raw))
        except ValueError:
            debug = False
    log_level = str(get_env("LOG_LEVEL", "DEBUG" if debug else "INFO")).upper()
    log_file_value = get_env("LOG_FILE", None)
    log_file: Path | None = None
    if log_file_value:
        log_file = Path(str(log_file_value)).expanduser()
        if not log_file.is_absolute():
            log_file = PROJECT_ROOT / log_file

    return Settings(
        project_name=project_name,
        environment=environment,
        debug=debug,
        log_level=log_level,
        log_file=log_file,
        project_root=PROJECT_ROOT,
    )
