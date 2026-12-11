"""Local developer commands shared by the GUI console and source CLI."""
from __future__ import annotations

from dataclasses import asdict
import json
from pathlib import Path

from PySide6.QtCore import QByteArray, QBuffer, QIODevice
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QDialog, QLabel, QLineEdit, QPlainTextEdit, QVBoxLayout,
)

from .diagnostics import debug_logging_enabled, record_event, set_debug_logging
from .history import LayerVisibilityCommand
from .image_loader import AsepriteLoadError
from .placement import available_families, available_patterns


COMMANDS = (
    "help", "status", "load <파일 경로>", "load-project <프로젝트 경로>", "layers", "layer <번호> <on|off>",
    "grid <image|document|layer 번호>", "preview <세트> [패턴]",
    "preview-cell <x> <y>",
    "capture <새 PNG 경로>", "capture-preview <새 PNG 경로>", "log <on|off>",
)


class CommandError(ValueError):
    pass


def _layer(window, number):
    layers = window._flatten_layers()
    if not number.isascii() or not number.isdecimal() or len(number) > 8:
        raise CommandError("layers에서 확인한 레이어 번호를 입력하세요.")
    index = int(number)
    if not 1 <= index <= len(layers):
        raise CommandError("레이어 번호가 범위를 벗어났습니다.")
    return layers[index - 1]


def _path(argument):
    if len(argument) >= 2 and argument[0] == argument[-1] == '"':
        argument = argument[1:-1]
    if not argument:
        raise CommandError("파일 경로를 입력하세요.")
    return Path(argument)


def _capture(widget, argument):
    path = _path(argument)
    if path.suffix.lower() != ".png":
        raise CommandError("새 PNG 경로를 입력하세요.")
    if widget is None or not widget.isVisible():
        raise CommandError("먼저 캡처할 창을 여세요.")
    QApplication.processEvents()
    pixmap = widget.grab()
    data = QByteArray()
    buffer = QBuffer(data)
    if not buffer.open(QIODevice.OpenModeFlag.WriteOnly) or not pixmap.save(buffer, "PNG"):
        raise CommandError("화면을 PNG로 변환할 수 없습니다.")
    buffer.close()
    with path.open("xb") as output:
        output.write(bytes(data))
    return {"size": [pixmap.width(), pixmap.height()]}


def _execute(window, command, argument):
    if command == "help" and not argument:
        return {"commands": COMMANDS}
    if command == "status" and not argument:
        return {
            "image_size": window.source_image.size if window.source_image else None,
            "grid": asdict(window.grid_reference),
            "assignments": sum(1 for _ in window.model.all_assets()),
            "dirty": window.project_dirty,
            "theme": window.preferences.theme,
            "debug_logging": debug_logging_enabled(),
        }
    if command == "log" and argument in ("on", "off"):
        set_debug_logging(argument == "on")
        return {"debug_logging": debug_logging_enabled()}
    if command == "load":
        if window.project_dirty:
            raise CommandError("작업을 먼저 저장한 다음 파일을 여세요.")
        window._load_source(_path(argument), show_error=False)
        return {"image_size": window.source_image.size, "layers": len(window._flatten_layers())}
    if command == "load-project":
        if window.project_dirty:
            raise CommandError("작업을 먼저 저장한 다음 프로젝트를 여세요.")
        window._load_project_path(_path(argument), show_error=False)
        return {"image_size": window.source_image.size,
                "assignments": sum(1 for _ in window.model.all_assets())}
    if command == "layers" and not argument:
        return {"layers": [
            {"number": number, "kind": layer.kind,
             "visible": window.layer_visibility.get(layer.identity, layer.visible)}
            for number, layer in enumerate(window._flatten_layers(), 1)
        ]}
    if command == "layer":
        number, _, state = argument.partition(" ")
        if state.strip() not in ("on", "off"):
            raise CommandError("layer <번호> <on|off>를 입력하세요.")
        layer = _layer(window, number)
        before = dict(window.layer_visibility)
        after = {**before, layer.identity: state.strip() == "on"}
        if before != after:
            if not window._restore_layer_visibility(after, show_error=False, raise_error=True):
                raise CommandError("레이어를 다시 렌더링할 수 없습니다.")
            window.undo_stack.push(LayerVisibilityCommand(
                window, before, after, "레이어 표시 변경", first_redo_applied=True,
            ))
        return {"number": int(number), "visible": window.layer_visibility[layer.identity]}
    if command == "grid":
        mode, _, number = argument.partition(" ")
        identity = _layer(window, number.strip()).identity if mode == "layer" else None
        combo = window.grid_reference_combo
        index = next((value for value in range(combo.count())
                      if combo.itemData(value) == (mode, identity)), -1)
        if mode != "layer" and number:
            index = -1
        if window.source_image is None or index < 0:
            raise CommandError("현재 문서에서 사용할 수 있는 격자 기준을 선택하세요.")
        combo.setCurrentIndex(index)
        if (window.grid_reference.mode, window.grid_reference.layer_identity) != (mode, identity):
            raise CommandError("격자 기준이 변경되지 않았습니다.")
        return {"grid": asdict(window.grid_reference)}
    if command == "preview":
        families = available_families()
        family = next((value for value in families
                       if argument == value or argument.startswith(value + " ")), None)
        if family is None:
            raise CommandError("세트: " + ", ".join(families))
        patterns = available_patterns(family)
        pattern = argument[len(family):].strip() or patterns[0]
        if pattern not in patterns:
            raise CommandError("패턴: " + ", ".join(patterns))
        window.show_placement_preview()
        preview = window.placement_preview_window
        preview.family_combo.setCurrentIndex(preview.family_combo.findData(family))
        preview.pattern_combo.setCurrentIndex(preview.pattern_combo.findData(pattern))
        if preview.refresh_timer.isActive():
            preview.refresh_timer.stop()
            preview.refresh_preview()
        result = preview.canvas.result
        if result is None:
            raise CommandError("배치 미리보기를 보려면 이미지를 먼저 여세요.")
        return {"family": family, "pattern": pattern, "cells": len(result.cells),
                "ready_roles": len(result.ready_roles), "required_roles": len(result.required_roles),
                "registered_roles": preview.canvas.inspection.registered_role_count,
                "placed_cells": preview.canvas.inspection.placed_cell_count,
                "pattern_cells": len(preview.canvas.inspection.roles)}
    if command == "preview-cell":
        parts = argument.split()
        if len(parts) != 2 or not all(value.isascii() and value.isdecimal() and len(value) <= 8
                                     for value in parts):
            raise CommandError("preview-cell <x> <y> 형식으로 0부터 시작하는 좌표를 입력하세요.")
        preview = window.placement_preview_window
        if preview is None or not preview.isVisible():
            raise CommandError("preview 명령으로 먼저 배치 미리보기를 여세요.")
        if preview.refresh_timer.isActive():
            preview.refresh_timer.stop()
            preview.refresh_preview()
        inspection = preview.canvas.inspection
        if inspection is None:
            raise CommandError("먼저 이미지 또는 프로젝트를 여세요.")
        position = int(parts[0]), int(parts[1])
        result = inspection.result
        if position[0] >= result.width or position[1] >= result.height:
            raise CommandError("좌표가 미리보기 범위를 벗어났습니다.")
        return {"family": result.family, "pattern": result.pattern_name, **inspection.at(position)}
    if command == "capture":
        return _capture(window, argument)
    if command == "capture-preview":
        return _capture(window.placement_preview_window, argument)
    raise CommandError("지원하지 않는 명령입니다. help를 입력하세요.")


def run_command(window, line):
    command, _, argument = line.strip().partition(" ")
    name = command if command in {entry.split()[0] for entry in COMMANDS} else "unknown"
    try:
        result = _execute(window, name, argument.strip())
    except Exception as error:
        record_event(f"developer_{name}", "failed", error=error)
        message = str(error) if isinstance(error, (CommandError, AsepriteLoadError)) else type(error).__name__
        details = error.info if isinstance(error, AsepriteLoadError) else {}
        return {"ok": False, "command": name, "error": message, **details}
    record_event(f"developer_{name}", "ok")
    return {"ok": True, "command": name, **result}


class DebugConsole(QDialog):
    def __init__(self, window):
        super().__init__(window)
        self.setWindowTitle("TileNamer 개발자 콘솔")
        self.resize(640, 390)
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("명령 목록은 help로 확인하세요. 작업 경로와 레이어 이름은 결과에 표시하지 않습니다."))
        self.debug = QCheckBox("이 세션에서 상세 로그 기록")
        self.debug.toggled.connect(set_debug_logging)
        layout.addWidget(self.debug)
        self.output = QPlainTextEdit(readOnly=True)
        self.output.setMaximumBlockCount(200)
        layout.addWidget(self.output)
        self.command = QLineEdit(placeholderText="명령 입력 후 Enter")
        self.command.returnPressed.connect(self._run)
        layout.addWidget(self.command)

    def showEvent(self, event):  # noqa: N802
        super().showEvent(event)
        self.debug.setChecked(debug_logging_enabled())
        self.command.setFocus()

    def _run(self):
        line = self.command.text()
        self.command.clear()
        if line.strip():
            result = run_command(self.parentWidget(), line)
            self.output.appendPlainText(json.dumps(result, ensure_ascii=False))
            self.debug.setChecked(debug_logging_enabled())
