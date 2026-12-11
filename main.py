from __future__ import annotations

import sys
import json
from pathlib import Path

from PySide6.QtWidgets import QApplication

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

from tilenamer.ui import MainWindow  # noqa: E402
from tilenamer.resources import application_icon, set_windows_app_user_model_id  # noqa: E402
from tilenamer.diagnostics import diagnostic_report, record_event, start_local_log  # noqa: E402


def main() -> int:
    if "--diagnostics" in sys.argv[1:]:
        report = diagnostic_report(ROOT)
        print(json.dumps(report, ensure_ascii=True, indent=2))
        return 0 if (report["rules"]["status"] == report["guides"]["status"] == "ok"
                     and report["icon"] == "located") else 1
    if "--version" in sys.argv[1:]:
        from tilenamer import __version__
        print(__version__)
        return 0
    if "--check" in sys.argv[1:]:
        from tilenamer import __version__

        print(f"TileNamer v{__version__}: import/dependency check OK")
        return 0
    set_windows_app_user_model_id()
    app = QApplication(sys.argv)
    start_local_log()
    app.aboutToQuit.connect(lambda: record_event("shutdown", "finished"))
    icon = application_icon(ROOT)
    if not icon.isNull():
        app.setWindowIcon(icon)
    window = MainWindow(ROOT)
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
