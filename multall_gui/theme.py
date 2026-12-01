"""Visual style: one light theme, tuned for long sessions with forms and plots.

Colours are defined once here and reused by the Qt stylesheet and the embedded
matplotlib figures, so plots and widgets look like one application.
"""
from __future__ import annotations

from PySide6 import QtGui, QtWidgets

ACCENT = "#1f6feb"          # primary actions, selection, progress
ACCENT_DARK = "#1a5fcc"
INK = "#1f2328"             # main text
MUTED = "#59636e"           # secondary text
LINE = "#d1d9e0"            # borders
PANEL = "#f6f8fa"           # side panels / cards
BG = "#ffffff"
OK = "#1a7f37"
WARN = "#9a6700"
ERR = "#cf222e"
INFO = "#0969da"

STATUS_COLORS = {
    "converged": OK, "stable": OK, "not_converged": WARN, "stopped": WARN,
    "failed": ERR, "running": ACCENT, "queued": MUTED, "cancelled": WARN, "done": OK,
}

# series colours for plots (residuals, mass flow, efficiency…)
SERIES = ["#1f6feb", "#cf222e", "#1a7f37", "#8250df", "#bc4c00", "#0a7ea4"]

from pathlib import Path as _P
import tempfile as _tf

# Arrow icons are drawn as PNG at start-up (no SVG plugin needed, which some PySide6
# builds such as Anaconda's do not load).
ASSETS = (_P(_tf.gettempdir()) / "multall_studio_icons").as_posix()

FONT_FAMILIES = ["Segoe UI", "Inter", "Helvetica Neue", "Arial", "DejaVu Sans"]

QSS = f"""
QWidget {{ color: {INK}; font-size: 10pt; }}
QMainWindow, QDialog {{ background: {BG}; }}
QToolTip {{ background: {INK}; color: white; border: none; padding: 6px; }}

QTabWidget::pane {{ border: 1px solid {LINE}; border-radius: 6px; top: -1px; background: {BG}; }}
QTabBar::tab {{ padding: 7px 14px; border: 1px solid transparent; border-bottom: none;
               color: {MUTED}; margin-right: 2px; }}
QTabBar::tab:selected {{ color: {INK}; background: {BG}; border-color: {LINE};
                        border-top-left-radius: 6px; border-top-right-radius: 6px; font-weight: 600; }}
QTabBar::tab:hover:!selected {{ color: {INK}; }}

QGroupBox {{ border: 1px solid {LINE}; border-radius: 6px; margin-top: 14px; padding: 10px 8px 8px 8px;
            font-weight: 600; }}
QGroupBox::title {{ subcontrol-origin: margin; left: 10px; padding: 0 4px; color: {MUTED}; }}

QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox, QPlainTextEdit {{
    border: 1px solid {LINE}; border-radius: 5px; padding: 3px 6px; background: {BG};
    selection-background-color: {ACCENT}; }}
QLineEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus, QComboBox:focus {{ border-color: {ACCENT}; }}
QSpinBox[issue="error"], QDoubleSpinBox[issue="error"], QComboBox[issue="error"], QLineEdit[issue="error"]
    {{ border: 1.5px solid {ERR}; background: #fff5f5; }}
QSpinBox[issue="warning"], QDoubleSpinBox[issue="warning"], QComboBox[issue="warning"], QLineEdit[issue="warning"]
    {{ border: 1.5px solid {WARN}; background: #fff8e6; }}
QSpinBox[issue="info"], QDoubleSpinBox[issue="info"], QLineEdit[issue="info"]
    {{ border: 1.5px solid {INFO}; }}

QAbstractSpinBox {{ padding-right: 18px; }}
QAbstractSpinBox::up-button, QAbstractSpinBox::down-button {{
    subcontrol-origin: border; width: 16px; border-left: 1px solid {LINE}; background: {PANEL}; }}
QAbstractSpinBox::up-button {{ subcontrol-position: top right; border-top-right-radius: 5px; }}
QAbstractSpinBox::down-button {{ subcontrol-position: bottom right; border-bottom-right-radius: 5px;
                                 border-top: 1px solid {LINE}; }}
QAbstractSpinBox::up-button:hover, QAbstractSpinBox::down-button:hover {{ background: #e7ecf0; }}
QAbstractSpinBox::up-arrow {{ image: url({ASSETS}/up_59636e.png); width: 10px; height: 8px; }}
QAbstractSpinBox::down-arrow {{ image: url({ASSETS}/down_59636e.png); width: 10px; height: 8px; }}
QAbstractSpinBox::up-arrow:disabled {{ image: url({ASSETS}/up_c3cad1.png); }}
QAbstractSpinBox::down-arrow:disabled {{ image: url({ASSETS}/down_c3cad1.png); }}
QComboBox {{ padding-right: 22px; }}
QComboBox::drop-down {{ subcontrol-origin: padding; subcontrol-position: top right; width: 20px;
    border-left: 1px solid {LINE}; border-top-right-radius: 5px; border-bottom-right-radius: 5px; }}
QComboBox::down-arrow {{ image: url({ASSETS}/down_59636e.png); width: 10px; height: 8px; }}
QComboBox::down-arrow:disabled {{ image: url({ASSETS}/down_c3cad1.png); }}
QComboBox QAbstractItemView {{ border: 1px solid {LINE}; selection-background-color: #ddf4ff;
    selection-color: {INK}; outline: 0; }}

QPushButton {{ border: 1px solid {LINE}; border-radius: 6px; padding: 6px 14px; background: {PANEL}; }}
QPushButton:hover {{ background: #eef1f4; }}
QPushButton:pressed {{ background: #e3e8ec; }}
QPushButton:disabled {{ color: #9aa4ae; background: #f3f4f6; }}
QPushButton[role="primary"] {{ background: {ACCENT}; color: white; border-color: {ACCENT}; font-weight: 600; }}
QPushButton[role="primary"]:hover {{ background: {ACCENT_DARK}; }}
QPushButton[role="primary"]:disabled {{ background: #9dbcf2; border-color: #9dbcf2; }}
QPushButton[role="danger"] {{ color: {ERR}; border-color: #f0b4b8; background: #fff5f5; }}
QPushButton[role="danger"]:hover {{ background: #ffe9ea; }}
QPushButton[role="link"] {{ border: none; background: transparent; color: {ACCENT}; padding: 2px 4px; text-align: left; }}
QPushButton[role="link"]:hover {{ text-decoration: underline; }}

QProgressBar {{ border: 1px solid {LINE}; border-radius: 5px; background: {PANEL}; height: 14px; text-align: center; }}
QProgressBar::chunk {{ background: {ACCENT}; border-radius: 4px; }}

QHeaderView::section {{ background: {PANEL}; border: none; border-bottom: 1px solid {LINE};
                       padding: 4px 6px; color: {MUTED}; font-weight: 600; }}
QTableWidget, QTableView, QListWidget {{ border: 1px solid {LINE}; border-radius: 6px; gridline-color: #eaeef2;
                                        selection-background-color: #ddf4ff; selection-color: {INK}; }}
QListWidget::item {{ padding: 5px 6px; }}
QScrollArea {{ border: none; }}
QSplitter::handle {{ background: {LINE}; }}
QStatusBar {{ color: {MUTED}; }}

QToolBar#modebar {{ background: {PANEL}; border: none; border-bottom: 1px solid {LINE}; spacing: 2px;
                    padding: 3px 8px; }}
QToolBar#modebar QToolButton {{ padding: 5px 14px; border: 1px solid transparent; border-radius: 6px;
                                color: {MUTED}; font-weight: 600; }}
QToolBar#modebar QToolButton:hover {{ background: #eaeef2; color: {INK}; }}
QToolBar#modebar QToolButton:checked {{ background: {BG}; border-color: {LINE}; color: {ACCENT}; }}
QFrame#card {{ background: {BG}; border: 1px solid {LINE}; border-radius: 8px; }}
QFrame#card:hover {{ border-color: {ACCENT}; }}
QFrame#metric {{ background: {PANEL}; border: 1px solid {LINE}; border-radius: 6px; }}
QLabel#metricValue {{ font-size: 15pt; font-weight: 600; }}
QLabel#metricLabel {{ color: {MUTED}; font-size: 8.5pt; }}
QLabel#h1 {{ font-size: 20pt; font-weight: 700; }}
QLabel#h2 {{ font-size: 12.5pt; font-weight: 600; }}
QLabel#muted {{ color: {MUTED}; }}
QFrame#banner {{ border-radius: 6px; padding: 2px; }}
"""


def _make_icons() -> None:
    from PySide6 import QtCore
    d = _P(ASSETS)
    d.mkdir(parents=True, exist_ok=True)
    for name, up in (("up", True), ("down", False)):
        for col in ("59636e", "c3cad1"):
            img = QtGui.QImage(20, 16, QtGui.QImage.Format_ARGB32)
            img.fill(QtCore.Qt.transparent)
            p = QtGui.QPainter(img)
            p.setRenderHint(QtGui.QPainter.Antialiasing)
            pen = QtGui.QPen(QtGui.QColor("#" + col), 3.0)
            pen.setCapStyle(QtCore.Qt.RoundCap)
            pen.setJoinStyle(QtCore.Qt.RoundJoin)
            p.setPen(pen)
            pts = [(3, 12), (10, 4), (17, 12)] if up else [(3, 4), (10, 12), (17, 4)]
            p.drawPolyline([QtCore.QPointF(x, y) for x, y in pts])
            p.end()
            img.save(str(d / f"{name}_{col}.png"))


def apply(app: QtWidgets.QApplication) -> None:
    from PySide6 import QtCore
    QtCore.QLocale.setDefault(QtCore.QLocale.c())      # always a decimal point, no thousands separator
    _make_icons()
    app.setStyle("Fusion")
    pal = app.palette()
    for role, col in ((QtGui.QPalette.Window, BG), (QtGui.QPalette.Base, BG),
                      (QtGui.QPalette.AlternateBase, PANEL), (QtGui.QPalette.Text, INK),
                      (QtGui.QPalette.WindowText, INK), (QtGui.QPalette.Button, PANEL),
                      (QtGui.QPalette.ButtonText, INK), (QtGui.QPalette.Highlight, ACCENT),
                      (QtGui.QPalette.HighlightedText, "#ffffff")):
        pal.setColor(role, QtGui.QColor(col))
    app.setPalette(pal)
    f = QtGui.QFont()
    f.setFamilies(FONT_FAMILIES)
    f.setPointSizeF(10)
    app.setFont(f)
    app.setStyleSheet(QSS)
    mpl_style()


def mpl_style() -> None:
    import matplotlib
    from matplotlib import font_manager
    have = {f.name for f in font_manager.fontManager.ttflist}
    fam = [f for f in ("Segoe UI", "Inter", "Arial") if f in have] + ["DejaVu Sans"]
    matplotlib.rcParams.update({
        "font.family": fam,
        "font.size": 9,
        "axes.edgecolor": LINE, "axes.labelcolor": INK, "axes.titlesize": 10,
        "axes.titleweight": "bold", "axes.prop_cycle": matplotlib.cycler(color=SERIES),
        "axes.spines.top": False, "axes.spines.right": False,
        "xtick.color": MUTED, "ytick.color": MUTED, "grid.color": "#eaeef2",
        "axes.grid": True, "figure.facecolor": BG, "axes.facecolor": BG,
        "legend.frameon": False, "legend.fontsize": 8,
    })


def repolish(w: QtWidgets.QWidget) -> None:
    """Re-apply the stylesheet after changing a dynamic property (issue, role)."""
    w.style().unpolish(w)
    w.style().polish(w)
    w.update()
