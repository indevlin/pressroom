"""The window's look: one stylesheet, one palette, glyph icons."""

from __future__ import annotations

from functools import lru_cache

from PySide6.QtCore import QByteArray, QSize, Qt
from PySide6.QtGui import QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

from .. import glyphs
from ..paths import bundled

LIGHT = dict(
    INK='#1f2a24', MUTED='#5f6b64', ACCENT='#2f6f4f', ACCENT_SOFT='#e3efe8', HOVER='#f0f3f0', SURFACE='#ffffff', PAGE='#f4f5f3',
    SIDEBAR='#e9ece8', LINE='#d8ddd8', DANGER='#a32626', WARN_BG='#fff6e0', ON_ACCENT='#ffffff', ACCENT_HOVER='#285f44',
    DRAFT_BG='#f0e7d0', DRAFT_INK='#7a5b12', NOTICE_LINE='#ecd9a6', DISABLED='#a0a8a3', NAV_HOVER='#dfe4de',
    SCROLL='#c4cbc5', SCROLL_HOVER='#a9b2ab', PLACEHOLDER='#8a948e', TIP_INK='#ffffff', FRAME='#9aa39d', WELL='#fafbfa',
)
#: Cutaway's dark colours, so the three applications look alike after dark.
DARK = dict(
    INK='#e9eeec', MUTED='#a9b8b4', ACCENT='#f5a43a', ACCENT_SOFT='#54431f', HOVER='#283331', SURFACE='#232c2b', PAGE='#1d2423',
    SIDEBAR='#161c1b', LINE='#3a4947', DANGER='#ff8f80', WARN_BG='#3a3020', ON_ACCENT='#17201f', ACCENT_HOVER='#ffb65a',
    DRAFT_BG='#4a3d1c', DRAFT_INK='#f5c97a', NOTICE_LINE='#6b5a2e', DISABLED='#6b7a76', NAV_HOVER='#2f3b39',
    SCROLL='#4b5c59', SCROLL_HOVER='#62756f', PLACEHOLDER='#7d8d89', TIP_INK='#1d2423', FRAME='#5d6d69', WELL='#1a2120',
)
THEMES = {'light': LIGHT, 'dark': DARK}
SCHEME = 'light'
globals().update(LIGHT)

CHEVRON = bundled('gui', 'chevron.svg').as_posix()

def sheet() -> str:
    return f"""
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
QLabel[role="draft"] {{ background: {DRAFT_BG}; color: {DRAFT_INK}; border-radius: 8px; padding: 1px 8px; font-size: 9pt; }}
QFrame[role="card"] {{ background: {SURFACE}; border: 1px solid {LINE}; border-radius: 10px; }}
QFrame[role="tile"] {{ background: {SURFACE}; border: 1px solid {LINE}; border-radius: 8px; }}
QFrame[role="notice"] {{ background: {WARN_BG}; border: 1px solid {NOTICE_LINE}; border-radius: 8px; }}
QPushButton {{ background: {SURFACE}; border: 1px solid {LINE}; border-radius: 7px; padding: 6px 14px; color: {INK}; }}
QPushButton:hover {{ border-color: {ACCENT}; }}
QPushButton:disabled {{ color: {DISABLED}; }}
QPushButton[role="primary"] {{ background: {ACCENT}; color: white; border-color: {ACCENT}; font-weight: 600; }}
QPushButton[role="primary"]:hover {{ background: {ACCENT_HOVER}; }}
QPushButton[role="danger"] {{ color: {DANGER}; }}
QPushButton[role="nav"] {{ text-align: left; border: none; background: transparent; padding: 8px 12px; border-radius: 7px; }}
QPushButton[role="nav"]:hover {{ background: {NAV_HOVER}; }}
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
QListWidget::item:hover {{ background: {HOVER}; }}
QTreeWidget {{ background: {SURFACE}; border: 1px solid {LINE}; border-radius: 8px; padding: 4px; outline: none; }}
QTreeWidget::item {{ padding: 5px 4px; border-radius: 6px; color: {INK}; }}
QTreeWidget::item:selected {{ background: {ACCENT_SOFT}; color: {INK}; }}
QTreeWidget::item:hover {{ background: {HOVER}; }}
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
QMenu::item:disabled {{ color: {DISABLED}; }}
QMenu::separator {{ height: 1px; background: {LINE}; margin: 4px 6px; }}
QScrollArea {{ border: none; background: transparent; }}
QScrollArea > QWidget > QWidget {{ background: transparent; }}
QTabWidget::pane {{ border: none; }}
QToolTip {{ background: {INK}; color: white; border: none; padding: 4px 8px; }}
QSplitter::handle {{ background: transparent; }}
QAbstractSpinBox {{ qproperty-buttonSymbols: NoButtons; }}
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: {SCROLL}; border-radius: 4px; min-height: 30px; }}
QScrollBar::handle:vertical:hover {{ background: {SCROLL_HOVER}; }}
QScrollBar:horizontal {{ background: transparent; height: 10px; margin: 2px; }}
QScrollBar::handle:horizontal {{ background: {SCROLL}; border-radius: 4px; min-width: 30px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ width: 0; height: 0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}
QHeaderView::section {{ background: {PAGE}; border: none; border-bottom: 1px solid {LINE}; padding: 6px 8px; font-weight: 600; text-align: left; }}
QTableWidget {{ background: {SURFACE}; border: 1px solid {LINE}; border-radius: 8px; gridline-color: {LINE}; selection-background-color: {ACCENT_SOFT}; selection-color: {INK}; }}
QTableWidget::item {{ padding: 3px 8px; }}
"""


STYLESHEET = sheet()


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


def apply(scheme: str) -> None:
    """Make ``scheme`` (light or dark) the colours every module reads from here."""
    global SCHEME, STYLESHEET
    SCHEME = scheme if scheme in THEMES else 'light'
    globals().update(THEMES[SCHEME])
    STYLESHEET = sheet()
    icon.cache_clear()


def chosen(org: str, name: str, env: str) -> str:
    """system, light or dark: $<APP>_THEME, then the choice saved from the View menu."""
    import os

    from PySide6.QtCore import QSettings

    given = os.environ.get(f'{env}_THEME', '').strip().lower()
    if given in ('system', 'light', 'dark'):
        return given
    value = str(QSettings(org, name).value('theme', 'system')).lower()
    return value if value in ('system', 'light', 'dark') else 'system'


def remember(org: str, name: str, choice: str) -> None:
    from PySide6.QtCore import QSettings

    QSettings(org, name).setValue('theme', choice)


def resolve(choice: str, app=None) -> str:
    """``system`` becomes what the desktop uses, or light when it says nothing."""
    if choice in THEMES:
        return choice
    try:
        from PySide6.QtCore import Qt
        from PySide6.QtWidgets import QApplication

        hints = (app or QApplication.instance()).styleHints()
        return 'dark' if hints.colorScheme() == Qt.ColorScheme.Dark else 'light'
    except Exception:
        return 'light'


def start(argv: list[str], name: str, app_id: str = '', org: str = 'Indevlin', env: str = ''):
    """The application object, with this look. Call it before importing the window, which reads the colours as it loads."""
    from PySide6.QtWidgets import QApplication

    first = QApplication.instance() is None
    app = QApplication.instance() or QApplication(argv)
    if first:
        apply(resolve(chosen(org, name, env or name.upper()), app))
    app.setApplicationName(name)
    app.setApplicationDisplayName(name)
    if app_id:
        app.setDesktopFileName(app_id)
    app.setStyle('Fusion')
    from .. import debuglog

    debuglog.watch_window(app)
    app.setPalette(palette())
    app.setStyleSheet(STYLESHEET)
    return app


def palette():
    """The palette that goes with the stylesheet, light or dark."""
    from PySide6.QtGui import QColor, QPalette

    p = QPalette()
    for role, value in (
        (QPalette.Window, PAGE), (QPalette.WindowText, INK), (QPalette.Base, SURFACE), (QPalette.AlternateBase, PAGE), (QPalette.Text, INK),
        (QPalette.Button, SURFACE), (QPalette.ButtonText, INK), (QPalette.Highlight, ACCENT), (QPalette.HighlightedText, ON_ACCENT),
        (QPalette.ToolTipBase, INK), (QPalette.ToolTipText, TIP_INK), (QPalette.PlaceholderText, PLACEHOLDER), (QPalette.Link, ACCENT),
    ):
        p.setColor(role, QColor(value))
    return p
