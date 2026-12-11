from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from PySide6.QtGui import QColor, QFontDatabase, QPalette
from PySide6.QtWidgets import QApplication

from .windows_theme import WindowsCaptionTheme


@dataclass(frozen=True)
class ThemeColors:
    window: str
    panel: str
    field: str
    primary_text: str
    secondary_text: str
    disabled_text: str
    border: str
    button: str
    accent: str
    selection_text: str
    warning: str
    error: str
    fallback: str
    diagnostic_missing: str
    diagnostic_nofit: str
    diagnostic_warning: str
    divider: str
    selected: str
    selection_border: str
    focus: str
    success: str


THEME_COLORS = {
    "light": ThemeColors(
        window="#f4f3f8", panel="#ffffff", field="#eeedf3",
        primary_text="#252238", secondary_text="#565268", disabled_text="#736e84",
        border="#9691a8", button="#ffffff", accent="#7146bd",
        selection_text="#ffffff", warning="#825014", error="#a12d3d",
        fallback="#825014", diagnostic_missing="#a12d3d",
        diagnostic_nofit="#825014", diagnostic_warning="#a12d3d",
        divider="#d0cddd", selected="#e9e1f7", selection_border="#8565c1",
        focus="#7146bd", success="#24684f",
    ),
    "dark": ThemeColors(
        window="#151822", panel="#202432", field="#191c2a",
        primary_text="#f5f3ff", secondary_text="#b7b9cb", disabled_text="#9296ac",
        border="#50566e", button="#202432", accent="#7146bd",
        selection_text="#ffffff", warning="#ffd29b", error="#f09a9a",
        fallback="#ffd29b", diagnostic_missing="#f09a9a",
        diagnostic_nofit="#ffd29b", diagnostic_warning="#f09a9a",
        divider="#393e51", selected="#302743", selection_border="#9f87e4",
        focus="#c5b6ff", success="#8ed4b4",
    ),
}


def colors_for(theme: str) -> ThemeColors:
    return THEME_COLORS["dark" if theme == "dark" else "light"]


def application_palette(theme: str) -> QPalette:
    colors = colors_for(theme)
    palette = QPalette()
    roles = {
        QPalette.ColorRole.Window: colors.window,
        QPalette.ColorRole.WindowText: colors.primary_text,
        QPalette.ColorRole.Base: colors.field,
        QPalette.ColorRole.AlternateBase: colors.panel,
        QPalette.ColorRole.Text: colors.primary_text,
        QPalette.ColorRole.Button: colors.button,
        QPalette.ColorRole.ButtonText: colors.primary_text,
        QPalette.ColorRole.ToolTipBase: colors.field,
        QPalette.ColorRole.ToolTipText: colors.primary_text,
        QPalette.ColorRole.Highlight: colors.selected,
        QPalette.ColorRole.HighlightedText: colors.primary_text,
        QPalette.ColorRole.PlaceholderText: colors.secondary_text,
        QPalette.ColorRole.Link: colors.focus,
    }
    for role, value in roles.items():
        palette.setColor(role, QColor(value))
    for role in (
        QPalette.ColorRole.WindowText,
        QPalette.ColorRole.Text,
        QPalette.ColorRole.ButtonText,
        QPalette.ColorRole.PlaceholderText,
    ):
        palette.setColor(
            QPalette.ColorGroup.Disabled, role, QColor(colors.disabled_text),
        )
    return palette


def auxiliary_stylesheet(theme: str) -> str:
    colors = colors_for(theme)
    return f"""
        QDialog, QMessageBox, QInputDialog {{
            background: {colors.window}; color: {colors.primary_text};
        }}
        QDialog QLabel, QMessageBox QLabel, QInputDialog QLabel,
        QDialog QGroupBox, QDialog QRadioButton, QDialog QCheckBox {{
            color: {colors.primary_text};
        }}
        QDialog QLineEdit, QDialog QComboBox, QDialog QSpinBox,
        QDialog QTextEdit, QDialog QPlainTextEdit, QDialog QTextBrowser,
        QDialog QListView, QDialog QTreeView {{
            color: {colors.primary_text}; background: {colors.field};
            border: 1px solid {colors.border};
        }}
        QDialog QPushButton {{
            color: {colors.primary_text}; background: {colors.button};
            border: 1px solid {colors.border}; border-radius: 4px;
            min-height: 28px; padding: 0 10px;
        }}
        QDialog QPushButton:disabled, QDialog QLineEdit:disabled,
        QDialog QComboBox:disabled, QDialog QSpinBox:disabled {{
            color: {colors.disabled_text};
        }}
        QMenu {{
            color: {colors.primary_text}; background: {colors.panel};
            border: 1px solid {colors.border};
        }}
        QMenu::item:selected {{
            color: {colors.selection_text}; background: {colors.accent};
        }}
        QToolTip {{
            color: {colors.primary_text}; background: {colors.field};
            border: 1px solid {colors.border};
        }}
    """


def apply_application_theme(application: QApplication | None, theme: str) -> None:
    if application is None:
        return
    normalized = "dark" if theme == "dark" else "light"
    if application.property("tilenamerTheme") == normalized:
        return
    application.setPalette(application_palette(normalized))
    application.setStyleSheet(auxiliary_stylesheet(normalized))
    application.setProperty("tilenamerTheme", normalized)
    captions = getattr(application, "tilenamer_captions", None)
    if captions is None:
        captions = application.tilenamer_captions = WindowsCaptionTheme(application)
    captions.sync(normalized == "dark")


def apply_product_font(application: QApplication, root: Path) -> None:
    if application.property("tilenamerFontSet"):
        return
    font_id = QFontDatabase.addApplicationFont(str(root / "fonts" / "PretendardVariable.ttf"))
    shipped = QFontDatabase.applicationFontFamilies(font_id) if font_id >= 0 else []
    available = set(QFontDatabase.families())
    families = [
        name for name in (*shipped, "Segoe UI Variable", "Segoe UI", "Malgun Gothic")
        if name in available
    ]
    font = application.font()
    if families:
        font.setFamilies(families)
    font.setPixelSize(13)
    application.setFont(font)
    application.setProperty("tilenamerFontSet", True)
