"""Draws qBittorrent's own dialogs in this computer's native style, without showing them.

The containers only ever test Linux. qBittorrent looks different on macOS and Windows, where Qt
hands parts of the drawing to the system, so this loads the dialogs qBittorrent ships as .ui files
and wears the theme the way the app does. Run it on the system you want to test.
"""

import json
import os
import re
from collections.abc import Iterator
from pathlib import Path

from PySide6.QtCore import QResource, QSize, Qt
from PySide6.QtGui import QColor, QPalette, QPixmapCache
from PySide6.QtUiTools import QUiLoader
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QDialog,
    QInputDialog,
    QLineEdit,
    QListWidget,
    QMainWindow,
    QMenu,
    QMessageBox,
    QProgressDialog,
    QScrollArea,
    QStackedWidget,
    QTabWidget,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from cutie import sources

SCHEMES = {"dark": Qt.ColorScheme.Dark, "light": Qt.ColorScheme.Light}


def photograph(bundle: Path, line: str, out: Path, scheme: str) -> list[Path]:
    """Every dialog of one release line, on a system in the given colour scheme.

    Each is drawn twice: opened in that scheme, and left open while the system switches to it.
    """
    app = _wear(bundle, scheme)
    try:
        return _draw(app, line, out, scheme)
    finally:  # the next theme has other pictures under the same names
        app.setStyleSheet("")
        QResource.unregisterResource(str(bundle), "/uitheme")
        QPixmapCache.clear()


def _draw(app: QApplication, line: str, out: Path, scheme: str) -> list[Path]:
    out.mkdir(parents=True, exist_ok=True)
    pictures = []
    for name, widget in (*_shipped(line), *_made_in_code()):
        _fill(widget)
        for moment in ("", "-switched"):
            if moment:
                _switch(app, "light" if scheme == "dark" else "dark")
                _switch(app, scheme)
            for page in _pages(widget):
                app.processEvents()
                path = out / f"{name}{page}{moment}.png"
                widget.grab().save(str(path))
                pictures.append(path)
        widget.close()
    return pictures


def _wear(bundle: Path, scheme: str) -> QApplication:
    # Without this, macOS gives the process a Dock icon and moves the keyboard focus to it.
    os.environ["QT_MAC_DISABLE_FOREGROUND_APPLICATION_TRANSFORM"] = "1"
    app = QApplication.instance() or QApplication([])
    app.styleHints().setColorScheme(SCHEMES[scheme])
    if not QResource.registerResource(str(bundle), "/uitheme"):
        raise RuntimeError(f"Qt cannot read {bundle}")
    config = bytes(QResource(":/uitheme/config.json").uncompressedData().data())
    palette = app.palette()
    for key, colour in json.loads(config)["colors"].items():
        # As in UIThemeManager::applyPalette, which leaves windows without focus to the system.
        if match := re.fullmatch(r"Palette\.(\w+?)(Disabled)?", key):
            group = QPalette.ColorGroup.Disabled if match[2] else QPalette.ColorGroup.Active
            palette.setColor(group, QPalette.ColorRole[match[1]], QColor(colour))
    app.setPalette(palette)
    sheet = bytes(QResource(":/uitheme/stylesheet.qss").uncompressedData().data())
    app.setStyleSheet(sheet.decode())
    return app


def _switch(app: QApplication, scheme: str) -> None:
    """The system changes its colour scheme. Restyles as UIThemeManager::onColorSchemeChanged."""
    app.styleHints().setColorScheme(SCHEMES[scheme])
    app.processEvents()
    app.setStyle(app.style().name())
    app.processEvents()


class _Loader(QUiLoader):
    """Makes stand-ins for qBittorrent's own widgets, under their real names."""

    def __init__(self, ui: str) -> None:
        super().__init__()
        self.extends = dict(re.findall(r"<class>(\w+)</class>\s*<extends>(\w+)</extends>", ui))

    def createWidget(self, name: str, parent: QWidget | None = None, object_name: str = ""):
        base = self.extends.get(name)
        if base is None:
            return super().createWidget(name, parent, object_name)
        real = type(super().createWidget(base, None, ""))
        widget = type(name, (real,), {})(parent)
        widget.setObjectName(object_name)
        return widget


def _shipped(line: str) -> Iterator[tuple[str, QWidget]]:
    _, source = sources.qbittorrent(line)
    for ui in sorted((source / "src" / "gui").rglob("*.ui")):
        widget = _Loader(ui.read_text(encoding="utf-8")).load(str(ui))
        if not isinstance(widget, QDialog | QMainWindow):
            widget = _in_window(widget)
        yield ui.stem, widget


def _in_window(part: QWidget) -> QMainWindow:
    """The main window around one of its parts, which paints nothing behind itself."""
    window, centre = QMainWindow(), QWidget()
    centre.setObjectName("centralWidget")
    QVBoxLayout(centre).addWidget(part)
    window.setCentralWidget(centre)
    return window


def _made_in_code() -> Iterator[tuple[str, QWidget]]:
    """The kinds of window qBittorrent builds without a .ui file."""
    for icon in ("Critical", "Information", "Question", "Warning"):
        box = QMessageBox(
            QMessageBox.Icon[icon],
            icon,
            "Are you sure you want to do this?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        box.setInformativeText("It cannot be undone.")
        yield f"message-{icon.lower()}", box
    text = QInputDialog()
    text.setLabelText("New name:")
    text.setTextValue("ubuntu-26.10-desktop-amd64.iso")
    yield "input-text", text
    progress = QProgressDialog("Downloading update...", "Cancel", 0, 100)
    progress.setValue(40)
    yield "progress", progress
    menu = QMenu()
    for label in ("Start", "Stop", "Remove"):
        menu.addAction(label)
    menu.addSeparator()
    for checked in (True, False):
        action = menu.addAction("Download in sequential order")
        action.setCheckable(True)
        action.setChecked(checked)
    menu.addAction("Nothing to preview").setEnabled(False)
    menu.addMenu("Queue").addAction("Move to top")
    yield "menu", menu
    combo = QComboBox()
    combo.addItems(["1 Minute", "5 Minutes", "30 Minutes"])
    combo.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
    combo.show()
    yield "combo", combo


def _fill(widget: QWidget) -> None:
    """Give empty lists something to show, and lay the dialog out at its full height."""
    for tree in widget.findChildren(QTreeWidget):
        for row in range(3):
            tree.addTopLevelItem(QTreeWidgetItem([f"Row {row}"] * tree.columnCount()))
        tree.setCurrentItem(tree.topLevelItem(0))
    for items in widget.findChildren(QListWidget):
        if not items.count():
            items.addItems(["One", "Two", "Three"])
        items.setCurrentRow(0)
    for field in widget.findChildren(QLineEdit)[::2]:
        field.setText("Some text")
    widget.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
    widget.show()
    inner = [area.widget().sizeHint() for area in widget.findChildren(QScrollArea) if area.widget()]
    if inner:
        largest = QSize(max(s.width() for s in inner), max(s.height() for s in inner))
        widget.resize(widget.size().expandedTo(largest + QSize(260, 140)))


def _pages(widget: QWidget) -> Iterator[str]:
    """Turn to each page of the dialog's outermost tabs, or yield once if it has none."""
    books = [*widget.findChildren(QTabWidget), *widget.findChildren(QStackedWidget)]
    books = [b for b in books if b.objectName() != "qt_tabwidget_stackedwidget" and b.count() > 1]
    if not books:
        yield ""
        return
    book = max(books, key=lambda b: b.width() * b.height())
    for index in range(book.count()):
        book.setCurrentIndex(index)
        yield f"-{index + 1}"
