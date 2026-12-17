"""The window's look: one stylesheet, one palette, glyph icons."""

from __future__ import annotations

from functools import lru_cache

from PySide6.QtCore import QByteArray, QSize, Qt
from PySide6.QtGui import QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

from .. import glyphs
from ..paths import bundled

INK = '#1f2a24'
MUTED = '#5f6b64'
ACCENT = '#2f6f4f'
ACCENT_SOFT = '#e3efe8'
HOVER = '#f0f3f0'
SURFACE = '#ffffff'
PAGE = '#f4f5f3'
SIDEBAR = '#e9ece8'
LINE = '#d8ddd8'
DANGER = '#a32626'
WARN_BG = '#fff6e0'

CHEVRON = bundled('gui', 'chevron.svg').as_posix()

STYLESHEET = f"""
* {{ font-size: 10.5pt; }}
QMainWindow, QDialog, QMessageBox, QWidget#page {{ background: {PAGE}; color: {INK}; }}
QWidget#sidebar {{ background: {SIDEBAR}; border-right: 1px solid {LINE}; }}
QLabel {{ color: {INK}; }}
QLabel[role="title"] {{ font-size: 17pt; font-weight: 600; }}
QLabel[role="subtitle"] {{ color: {MUTED}; font-size: 10.5pt; }}
QLabel[role="section"] {{ font-weight: 600; font-size: 11.5pt; qproperty-indent: 0; padding-top: 8px; }}
QLabel[role="hint"] {{ color: {MUTED}; font-size: 9.5pt; }}
QLabel[role="business"] {{ font-weight: 600; font-size: 12pt; }}
QLabel[role="group"] {{ color: {MUTED}; font-size: 8.5pt; font-weight: 600; padding: 12px 12px 3px 12px; }}
QLabel[role="badge"] {{ background: {ACCENT_SOFT}; color: {ACCENT}; border-radius: 8px; padding: 1px 8px; font-size: 9pt; }}
QLabel[role="draft"] {{ background: #f0e7d0; color: #7a5b12; border-radius: 8px; padding: 1px 8px; font-size: 9pt; }}
QFrame[role="card"] {{ background: {SURFACE}; border: 1px solid {LINE}; border-radius: 10px; }}
QFrame[role="tile"] {{ background: {SURFACE}; border: 1px solid {LINE}; border-radius: 8px; }}
QFrame[role="notice"] {{ background: {WARN_BG}; border: 1px solid #ecd9a6; border-radius: 8px; }}
QPushButton {{ background: {SURFACE}; border: 1px solid {LINE}; border-radius: 7px; padding: 6px 14px; color: {INK}; }}
QPushButton:hover {{ border-color: {ACCENT}; }}
QPushButton:disabled {{ color: #a0a8a3; }}
QPushButton[role="primary"] {{ background: {ACCENT}; color: white; border-color: {ACCENT}; font-weight: 600; }}
QPushButton[role="primary"]:hover {{ background: #285f44; }}
QPushButton[role="danger"] {{ color: {DANGER}; }}
QPushButton[role="nav"] {{ text-align: left; border: none; background: transparent; padding: 8px 12px; border-radius: 7px; }}
QPushButton[role="nav"]:hover {{ background: #dfe4de; }}
QPushButton[role="nav"]:checked {{ background: {SURFACE}; color: {ACCENT}; font-weight: 600; }}
QPushButton[role="tab"] {{ border: none; background: transparent; color: {MUTED}; padding: 5px 12px; border-radius: 6px; }}
QPushButton[role="tab"]:checked {{ background: {ACCENT_SOFT}; color: {ACCENT}; font-weight: 600; }}
QPushButton[role="link"]:disabled {{ color: {MUTED}; }}
QPushButton[role="link"] {{ border: none; background: transparent; color: {ACCENT}; padding: 2px; text-align: left; }}
QPushButton[role="tool"] {{ padding: 4px 6px; border-radius: 6px; }}
QLineEdit, QPlainTextEdit, QTextEdit, QComboBox, QSpinBox, QDoubleSpinBox, QDateEdit, QDateTimeEdit {{
    background: {SURFACE}; border: 1px solid {LINE}; border-radius: 6px; padding: 5px 7px; selection-background-color: {ACCENT_SOFT}; selection-color: {INK}; }}
QLineEdit:focus, QPlainTextEdit:focus, QTextEdit:focus, QComboBox:focus {{ border-color: {ACCENT}; }}
QComboBox::drop-down, QDateTimeEdit::drop-down {{ border: none; width: 24px; }}
QComboBox::down-arrow, QDateTimeEdit::down-arrow {{ image: url("{CHEVRON}"); width: 12px; height: 12px; }}
QListWidget {{ background: {SURFACE}; border: 1px solid {LINE}; border-radius: 8px; padding: 4px; outline: none; }}
QListWidget::item {{ padding: 8px 8px; border-radius: 6px; color: {INK}; }}
QListWidget::item:selected {{ background: {ACCENT_SOFT}; color: {INK}; }}
QListWidget::item:hover {{ background: #f0f3f0; }}
QTreeWidget {{ background: {SURFACE}; border: 1px solid {LINE}; border-radius: 8px; padding: 4px; outline: none; }}
QTreeWidget::item {{ padding: 5px 4px; border-radius: 6px; color: {INK}; }}
QTreeWidget::item:selected {{ background: {ACCENT_SOFT}; color: {INK}; }}
QTreeWidget::item:hover {{ background: #f0f3f0; }}
QTreeView::branch:selected, QTreeView::branch:hover {{ background: {SURFACE}; }}
QTreeWidget[role="files"] {{ selection-background-color: transparent; }}
QTreeWidget[role="files"]::branch:selected, QTreeWidget[role="files"]::branch:hover {{ background: transparent; }}
QTreeWidget[role="files"]::item, QTreeWidget[role="files"]::item:selected, QTreeWidget[role="files"]::item:hover {{ background: transparent; }}
QCheckBox {{ spacing: 8px; }}
QMenuBar {{ background: {PAGE}; border-bottom: 1px solid {LINE}; padding: 2px 4px; }}
QMenuBar::item {{ padding: 5px 10px; border-radius: 5px; background: transparent; color: {INK}; }}
QMenuBar::item:selected {{ background: {ACCENT_SOFT}; }}
QMenu {{ background: {SURFACE}; border: 1px solid {LINE}; padding: 4px; }}
QMenu::item {{ padding: 6px 28px 6px 10px; border-radius: 5px; color: {INK}; }}
QMenu::item:selected {{ background: {ACCENT_SOFT}; }}
QMenu::item:disabled {{ color: #a0a8a3; }}
QMenu::separator {{ height: 1px; background: {LINE}; margin: 4px 6px; }}
QScrollArea {{ border: none; background: transparent; }}
QScrollArea > QWidget > QWidget {{ background: transparent; }}
QTabWidget::pane {{ border: none; }}
QToolTip {{ background: {INK}; color: white; border: none; padding: 4px 8px; }}
QSplitter::handle {{ background: transparent; }}
QAbstractSpinBox {{ qproperty-buttonSymbols: NoButtons; }}
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: #c4cbc5; border-radius: 4px; min-height: 30px; }}
QScrollBar::handle:vertical:hover {{ background: #a9b2ab; }}
QScrollBar:horizontal {{ background: transparent; height: 10px; margin: 2px; }}
QScrollBar::handle:horizontal {{ background: #c4cbc5; border-radius: 4px; min-width: 30px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ width: 0; height: 0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}
QHeaderView::section {{ background: {PAGE}; border: none; border-bottom: 1px solid {LINE}; padding: 6px 8px; font-weight: 600; text-align: left; }}
QTableWidget {{ background: {SURFACE}; border: 1px solid {LINE}; border-radius: 8px; gridline-color: {LINE}; selection-background-color: {ACCENT_SOFT}; selection-color: {INK}; }}
QTableWidget::item {{ padding: 3px 8px; }}
"""


@lru_cache(maxsize=None)
def icon(name: str, color: str = INK, size: int = 20) -> QIcon:
    return svg_icon(glyphs.svg(name), color, size)


def svg_icon(data: str, color: str = INK, size: int = 20) -> QIcon:
    if not data:
        return QIcon()
    data = data.replace('currentColor', color)
    renderer = QSvgRenderer(QByteArray(data.encode()))
    ic = QIcon()
    for scale in (1, 2):
        pm = QPixmap(QSize(size * scale, size * scale))
        pm.fill(Qt.transparent)
        painter = QPainter(pm)
        renderer.render(painter)
        painter.end()
        pm.setDevicePixelRatio(scale)
        ic.addPixmap(pm)
    return ic


def start(argv: list[str], name: str, app_id: str = ''):
    """The application object, with this look."""
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance() or QApplication(argv)
    app.setApplicationName(name)
    app.setApplicationDisplayName(name)
    if app_id:
        app.setDesktopFileName(app_id)
    app.setStyle('Fusion')
    app.setPalette(palette())
    app.setStyleSheet(STYLESHEET)
    return app


def palette():
    """Light whatever the desktop uses, since the stylesheet is."""
    from PySide6.QtGui import QColor, QPalette

    p = QPalette()
    for role, value in (
        (QPalette.Window, PAGE), (QPalette.WindowText, INK), (QPalette.Base, SURFACE), (QPalette.AlternateBase, PAGE), (QPalette.Text, INK),
        (QPalette.Button, SURFACE), (QPalette.ButtonText, INK), (QPalette.Highlight, ACCENT), (QPalette.HighlightedText, '#ffffff'),
        (QPalette.ToolTipBase, INK), (QPalette.ToolTipText, '#ffffff'), (QPalette.PlaceholderText, '#8a948e'), (QPalette.Link, ACCENT),
    ):
        p.setColor(role, QColor(value))
    return p
