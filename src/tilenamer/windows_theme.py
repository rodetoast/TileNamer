"""Synchronize native Windows captions with the application theme."""
import ctypes
import sys

from PySide6.QtCore import QEvent, QObject, QTimer
from PySide6.QtWidgets import QWidget


class WindowsCaptionTheme(QObject):
    def __init__(self, app):
        super().__init__(app)
        self.app = app
        self.dark = False
        self.set_attribute = None
        self.refresh = QTimer(self, singleShot=True)
        self.refresh.timeout.connect(self._apply_visible)
        if sys.platform == "win32" and app.platformName() == "windows":
            try:
                self.set_attribute = ctypes.windll.dwmapi.DwmSetWindowAttribute
                self.set_attribute.argtypes = (
                    ctypes.c_void_p, ctypes.c_uint, ctypes.c_void_p, ctypes.c_uint,
                )
                self.set_attribute.restype = ctypes.c_long
                app.installEventFilter(self)
            except (AttributeError, OSError):
                pass

    def apply(self, widget):
        if self.set_attribute is None or not widget.isWindow() or widget.windowHandle() is None:
            return
        value = ctypes.c_int(self.dark)
        try:
            handle = int(widget.winId())
            for attribute in (20, 19):
                if self.set_attribute(handle, attribute, ctypes.byref(value), ctypes.sizeof(value)) == 0:
                    return
        except OSError:
            pass

    def sync(self, dark):
        self.dark = dark
        if self.set_attribute is not None:
            self._apply_visible()
            # Qt may update its native window attributes after a palette change.
            self.refresh.start(0)

    def _apply_visible(self):
        for widget in self.app.topLevelWidgets():
            if widget.isVisible():
                self.apply(widget)

    def eventFilter(self, watched, event):  # noqa: N802
        if event.type() == QEvent.Type.Show and isinstance(watched, QWidget):
            if watched.isWindow():
                self.apply(watched)
                self.refresh.start(0)
        return False
