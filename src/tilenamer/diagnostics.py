"""Read-only checks and local, privacy-limited operation records."""
from __future__ import annotations

from datetime import datetime, timezone
import json
import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path
from uuid import uuid4

from PySide6 import __version__ as qt_version
from PySide6.QtCore import QStandardPaths

from . import __version__
from .config import load_categories
from .guides import load_guide_registry
from .image_loader import AsepriteLoadError, find_aseprite
from .resources import icon_path


_logger = logging.getLogger("tilenamer.operations")
_logger.propagate = False
_logger.addHandler(logging.NullHandler())
_session = uuid4().hex
_debug_enabled = False


def log_directory() -> Path:
    base = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.GenericDataLocation)
    return Path(base) / "SOUTHPAW GAMES" / "TileNamer" / "diagnostics"


def start_local_log(debug: bool = False) -> None:
    set_debug_logging(debug)
    if any(isinstance(handler, RotatingFileHandler) for handler in _logger.handlers):
        return
    try:
        folder = log_directory()
        if not folder.is_absolute():
            return
        folder.mkdir(parents=True, exist_ok=True)
        handler = RotatingFileHandler(folder / "events.jsonl", maxBytes=128_000,
                                      backupCount=2, encoding="utf-8")
        _logger.addHandler(handler)
        _logger.setLevel(logging.INFO)
    except OSError:
        return
    record_event("startup", "started")


def set_debug_logging(enabled: bool) -> None:
    global _debug_enabled
    _debug_enabled = enabled


def debug_logging_enabled() -> bool:
    return _debug_enabled


def record_event(operation: str, result: str, *, count: int | None = None,
                 error: Exception | None = None) -> None:
    data = {
        "time": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "app_id": "tilenamer", "version": __version__, "session": _session,
        "level": "ERROR" if error else "INFO",
        "operation": operation, "result": result,
    }
    if count is not None:
        data["count"] = count
    if error is not None:
        cause = error.__cause__ or error
        data["error_type"] = type(cause).__name__
        if isinstance(cause, OSError) and cause.errno is not None:
            data["errno"] = cause.errno
        if isinstance(error, AsepriteLoadError):
            data["aseprite"] = {"code": error.info["code"], "stage": error.info["stage"]}
            if _debug_enabled:
                data["aseprite"].update(error.info)
    _logger.info(json.dumps(data, ensure_ascii=True))


def diagnostic_report(root: Path) -> dict:
    try:
        categories = load_categories(root / "tile_names.json")
        rules = {"status": "ok", "count": len(categories)}
    except (OSError, ValueError, TypeError, KeyError):
        rules = {"status": "invalid_or_unavailable"}
    guides_root = next(
        (path for path in (root / "guides", root / "src/tilenamer/assets/guides")
         if path.is_dir()), root / "guides",
    )
    registry = load_guide_registry(guides_root)
    try:
        expected = len(json.loads((guides_root / "manifest.json").read_text(
            encoding="utf-8"))["guides"])
    except (OSError, ValueError, TypeError, KeyError):
        expected = 0
    valid_count = len(registry.assets)
    try:
        host_status = "located_not_run" if find_aseprite() else "not_found"
    except OSError:
        host_status = "unknown"
    return {
        "app_id": "tilenamer", "version": __version__, "pyside": qt_version,
        "rules": rules,
        "guides": {"status": "ok" if expected and valid_count == expected else
                   ("partial" if valid_count else "unavailable"), "count": valid_count},
        "icon": "located" if icon_path(root) else "unavailable",
        "aseprite": host_status,
    }
