"""Logging helpers for scripts and CLI commands."""

from __future__ import annotations

import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path

from core.config import Settings, load_settings

LOG_FORMAT = "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"
DATE_FORMAT = "%Y-%m-%d %H:%M:%S"


def _normalize_level(level: str | int) -> int:
    if isinstance(level, int):
        return level
    maybe_level = getattr(logging, str(level).upper(), None)
    if isinstance(maybe_level, int):
        return maybe_level
    return logging.INFO


def setup_logging(
    *,
    level: str | int = "INFO",
    log_file: str | Path | None = None,
    force: bool = False,
) -> None:
    """Configure root logging with console and optional rotating file output."""
    root_logger = logging.getLogger()
    if root_logger.handlers and not force:
        root_logger.setLevel(_normalize_level(level))
        return

    if force:
        for handler in list(root_logger.handlers):
            root_logger.removeHandler(handler)

    formatter = logging.Formatter(LOG_FORMAT, DATE_FORMAT)

    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)
    root_logger.addHandler(console_handler)

    if log_file:
        file_path = Path(log_file)
        file_path.parent.mkdir(parents=True, exist_ok=True)
        file_handler = RotatingFileHandler(
            file_path,
            maxBytes=1_000_000,
            backupCount=3,
            encoding="utf-8",
        )
        file_handler.setFormatter(formatter)
        root_logger.addHandler(file_handler)

    root_logger.setLevel(_normalize_level(level))


def configure_from_settings(settings: Settings | None = None, *, force: bool = False) -> Settings:
    """Load settings and apply logging configuration from them."""
    runtime_settings = settings or load_settings()
    setup_logging(
        level=runtime_settings.log_level,
        log_file=runtime_settings.log_file,
        force=force,
    )
    return runtime_settings


def get_logger(name: str) -> logging.Logger:
    return logging.getLogger(name)
