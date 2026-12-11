import json
import logging
from pathlib import Path

from tilenamer import diagnostics
from tilenamer.image_loader import AsepriteLoadError


def test_read_only_report_distinguishes_located_host_and_missing_resources(tmp_path, monkeypatch):
    monkeypatch.setattr(diagnostics, "find_aseprite", lambda: tmp_path / "private" / "Aseprite.exe")
    assert diagnostics.diagnostic_report(tmp_path) == {
        "app_id": "tilenamer", "version": diagnostics.__version__, "pyside": diagnostics.qt_version,
        "rules": {"status": "invalid_or_unavailable"},
        "guides": {"status": "unavailable", "count": 0},
        "icon": "unavailable", "aseprite": "located_not_run",
    }
    assert not list(tmp_path.iterdir())
    root = Path(__file__).resolve().parents[1]
    report = diagnostics.diagnostic_report(root)
    assert report["rules"] == {"status": "ok", "count": 43}
    assert report["guides"] == {"status": "ok", "count": 49}


def test_log_writes_safe_error_fields_without_input_paths(tmp_path, monkeypatch):
    logger = logging.Logger("isolated")
    monkeypatch.setattr(diagnostics, "_logger", logger)
    monkeypatch.setattr(diagnostics, "log_directory", lambda: tmp_path)
    diagnostics.start_local_log()
    diagnostics.record_event("export", "rejected", count=0,
                             error=PermissionError(13, "private detail", "employee/source.aseprite"))
    for handler in logger.handlers:
        handler.close()
    content = (tmp_path / "events.jsonl").read_text(encoding="utf-8")
    startup, failure = map(json.loads, content.splitlines())
    assert startup["operation"] == "startup"
    assert failure["errno"] == 13 and failure["count"] == 0
    assert "employee" not in content and "private detail" not in content


def test_debug_aseprite_log_includes_process_facts_without_raw_output(tmp_path, monkeypatch):
    logger = logging.Logger("isolated")
    monkeypatch.setattr(diagnostics, "_logger", logger)
    monkeypatch.setattr(diagnostics, "_debug_enabled", False)
    monkeypatch.setattr(diagnostics, "log_directory", lambda: tmp_path)
    try:
        diagnostics.start_local_log()
        error = AsepriteLoadError(
            "LUA_FAILED", "failed", "try again", stage="layers_failed", returncode=1,
            stderr="employee/source.aseprite", script_error="private layer label",
        )
        diagnostics.record_event("source_load", "failed", error=error)
        diagnostics.set_debug_logging(True)
        diagnostics.record_event("source_load", "failed", error=error)
    finally:
        for handler in logger.handlers:
            handler.close()
    content = (tmp_path / "events.jsonl").read_text(encoding="utf-8")
    _, normal, debug = map(json.loads, content.splitlines())
    assert normal["aseprite"] == {"code": "LUA_FAILED", "stage": "layers_failed"}
    assert debug["aseprite"]["returncode"] == 1
    assert debug["aseprite"]["stderr_present"] is True
    assert "employee" not in content and "private layer" not in content
