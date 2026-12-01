"""Small shared widgets: matplotlib canvas, metric tiles, status banner, worker threads."""
from __future__ import annotations

import traceback
from typing import Callable, Optional

from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg, NavigationToolbar2QT
from matplotlib.figure import Figure
from PySide6 import QtCore, QtGui, QtWidgets

from .. import theme


class PlotWidget(QtWidgets.QWidget):
    """A matplotlib figure inside Qt, optionally with the zoom/pan/save toolbar."""

    def __init__(self, figure: Optional[Figure] = None, toolbar: bool = False, parent=None):
        super().__init__(parent)
        self.lay = QtWidgets.QVBoxLayout(self)
        self.lay.setContentsMargins(0, 0, 0, 0)
        self.lay.setSpacing(0)
        self.canvas: Optional[FigureCanvasQTAgg] = None
        self.toolbar: Optional[NavigationToolbar2QT] = None
        self._want_toolbar = toolbar
        self.set_figure(figure or Figure(figsize=(5, 3.5), layout="constrained"))

    @property
    def figure(self) -> Figure:
        return self.canvas.figure

    def set_figure(self, fig: Figure) -> None:
        if self.toolbar is not None and self.canvas is not None:
            # The toolbar registers its mouse handlers in the *figure's* callback
            # registry; if they are not removed, a figure shown again in a new canvas
            # keeps calling the deleted toolbar on every mouse move.
            for cid in ("_id_press", "_id_release", "_id_drag"):
                if getattr(self.toolbar, cid, None) is not None:
                    self.canvas.mpl_disconnect(getattr(self.toolbar, cid))
        for w in (self.toolbar, self.canvas):
            if w is not None:
                self.lay.removeWidget(w)
                w.setParent(None)
                w.deleteLater()
        self.canvas = FigureCanvasQTAgg(fig)
        self.canvas.setSizePolicy(QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Expanding)
        self.toolbar = NavigationToolbar2QT(self.canvas, self) if self._want_toolbar else None
        if self.toolbar is not None:
            self.toolbar.setIconSize(QtCore.QSize(18, 18))
            self.lay.addWidget(self.toolbar)
        self.lay.addWidget(self.canvas)
        self.canvas.draw_idle()

    def draw(self) -> None:
        self.canvas.draw_idle()


class Metric(QtWidgets.QFrame):
    """A labelled number tile."""

    def __init__(self, label: str, value: str = "—", parent=None):
        super().__init__(parent)
        self.setObjectName("metric")
        lay = QtWidgets.QVBoxLayout(self)
        lay.setContentsMargins(10, 7, 10, 7)
        lay.setSpacing(1)
        self.value = QtWidgets.QLabel(value)
        self.value.setObjectName("metricValue")
        self.label = QtWidgets.QLabel(label)
        self.label.setObjectName("metricLabel")
        lay.addWidget(self.value)
        lay.addWidget(self.label)

    def set(self, text: str, color: Optional[str] = None, tip: str = "") -> None:
        self.value.setText(text)
        self.value.setStyleSheet(f"color: {color};" if color else "")
        self.setToolTip(tip)


class Banner(QtWidgets.QFrame):
    """Coloured one-line status message."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("banner")
        lay = QtWidgets.QHBoxLayout(self)
        lay.setContentsMargins(12, 8, 12, 8)
        self.title = QtWidgets.QLabel()
        self.title.setStyleSheet("font-weight: 700;")
        self.text = QtWidgets.QLabel()
        self.text.setWordWrap(True)
        lay.addWidget(self.title)
        lay.addWidget(self.text, 1)
        self.hide()

    def show_message(self, title: str, text: str, color: str) -> None:
        bg = QtGui.QColor(color)
        bg.setAlpha(28)
        self.setStyleSheet(f"QFrame#banner {{ background: rgba({bg.red()},{bg.green()},{bg.blue()},0.11);"
                           f" border: 1px solid {color}; }} QLabel {{ color: {theme.INK}; }}")
        self.title.setText(title)
        self.title.setStyleSheet(f"font-weight: 700; color: {color};")
        self.text.setText(text)
        self.show()


def button(text: str, role: str = "", tip: str = "") -> QtWidgets.QPushButton:
    b = QtWidgets.QPushButton(text)
    if role:
        b.setProperty("role", role)
    if tip:
        b.setToolTip(tip)
    b.setCursor(QtCore.Qt.PointingHandCursor)
    return b


def h2(text: str) -> QtWidgets.QLabel:
    lab = QtWidgets.QLabel(text)
    lab.setObjectName("h2")
    return lab


def muted(text: str) -> QtWidgets.QLabel:
    lab = QtWidgets.QLabel(text)
    lab.setObjectName("muted")
    lab.setWordWrap(True)
    return lab


# ------------------------------------------------------------- background work
class _Signals(QtCore.QObject):
    done = QtCore.Signal(object)
    failed = QtCore.Signal(str)
    progress = QtCore.Signal(object)


class Task(QtCore.QRunnable):
    """Run fn(*args, progress=emit) in the thread pool; results come back as signals
    on the GUI thread. Keep a reference to the Task while it runs."""

    def __init__(self, fn: Callable, *args, with_progress: bool = False, **kw):
        super().__init__()
        self.fn, self.args, self.kw = fn, args, kw
        self.with_progress = with_progress
        self.signals = _Signals()
        self.setAutoDelete(False)

    def run(self):
        try:
            if self.with_progress:
                res = self.fn(*self.args, progress=self._progress, **self.kw)
            else:
                res = self.fn(*self.args, **self.kw)
        except Exception as e:  # noqa: BLE001 - shown in the UI
            self._emit(self.signals.failed, f"{type(e).__name__}: {e}\n\n{traceback.format_exc(limit=3)}")
            return
        self._emit(self.signals.done, res)

    def _progress(self, v):
        self._emit(self.signals.progress, v)

    @staticmethod
    def _emit(sig, value):
        try:
            sig.emit(value)
        except RuntimeError:          # the application is closing: nobody is listening any more
            pass


_RUNNING: set = set()       # tasks stay referenced until they finish (their signals must outlive them)


def run_task(task: Task) -> Task:
    _RUNNING.add(task)
    release = lambda *_: _RUNNING.discard(task)
    task.signals.done.connect(release)
    task.signals.failed.connect(release)
    QtCore.QThreadPool.globalInstance().start(task)
    return task
