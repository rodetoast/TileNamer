from __future__ import annotations

import argparse
import json
import os
import sys
from tempfile import TemporaryDirectory
from pathlib import Path

from PySide6.QtWidgets import QApplication

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

from tilenamer.ui import MainWindow  # noqa: E402
from tilenamer.resources import application_icon, set_windows_app_user_model_id  # noqa: E402
from tilenamer.diagnostics import diagnostic_report, record_event, start_local_log  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="TileNamer")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--diagnostics", action="store_true")
    mode.add_argument("--version", action="store_true")
    mode.add_argument("--check", action="store_true")
    mode.add_argument("--debug-command", action="append", metavar="COMMAND")
    parser.add_argument("--debug", action="store_true", help="Enable detailed local operation logs")
    parser.add_argument("--debug-console", action="store_true", help="Open the developer console")
    options = parser.parse_args()
    if options.diagnostics:
        report = diagnostic_report(ROOT)
        print(json.dumps(report, ensure_ascii=True, indent=2))
        return 0 if (report["rules"]["status"] == report["guides"]["status"] == "ok"
                     and report["icon"] == "located") else 1
    if options.version:
        from tilenamer import __version__
        print(__version__)
        return 0
    if options.check:
        from tilenamer import __version__

        print(f"TileNamer v{__version__}: import/dependency check OK")
        return 0
    if options.debug_command:
        return _run_debug_commands(options.debug_command, options.debug)
    set_windows_app_user_model_id()
    app = QApplication(sys.argv[:1])
    start_local_log(options.debug)
    app.aboutToQuit.connect(lambda: record_event("shutdown", "finished"))
    icon = application_icon(ROOT)
    if not icon.isNull():
        app.setWindowIcon(icon)
    window = MainWindow(ROOT)
    window.show()
    if options.debug_console:
        window.show_debug_console()
    return app.exec()


def _run_debug_commands(commands: list[str], debug: bool) -> int:
    from PySide6.QtCore import QSettings
    from tilenamer.debug_console import run_command
    from tilenamer.diagnostics import set_debug_logging
    from tilenamer.preferences import Preferences

    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    app = QApplication(sys.argv[:1])
    if debug:
        start_local_log(debug=True)
    else:
        set_debug_logging(False)
    with TemporaryDirectory(prefix="tilenamer-debug-") as folder:
        settings = QSettings(str(Path(folder) / "settings.ini"), QSettings.Format.IniFormat)
        window = MainWindow(ROOT, preferences=Preferences(settings))
        window.show()
        app.processEvents()
        failed = False
        for command in commands:
            result = run_command(window, command)
            print(json.dumps(result, ensure_ascii=True), flush=True)
            if not result["ok"]:
                failed = True
                break
        window.hide()
        if window.placement_preview_window:
            window.placement_preview_window.hide()
        settings.sync()
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
