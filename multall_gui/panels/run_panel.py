"""Run tab: start / stop / continue the case and watch it converge."""
from __future__ import annotations

import time
from pathlib import Path
from typing import Optional

from PySide6 import QtCore, QtWidgets

from multall_tool.jobs import FINISHED, Job, JobManager
from multall_tool.monitor import CaseMonitor, format_duration
from multall_tool.preview import validate

from .. import diagrams, theme
from ..document import ProjectDocument
from ..widgets.common import Banner, Metric, PlotWidget, button, muted

PHASE_TEXT = {"waiting": "Starting…", "meangen": "Meangen: mean-line design", "stagen": "Stagen: blade geometry and grid",
              "multall": "Multall: solving", "done": "Finished"}


class RunPanel(QtWidgets.QWidget):
    finished = QtCore.Signal(str)        # case dir
    running_changed = QtCore.Signal(bool)

    def __init__(self, doc: ProjectDocument, jobs: JobManager, parent=None):
        super().__init__(parent)
        self.doc = doc
        self.jobs = jobs
        self.job: Optional[Job] = None
        self._last_draw = 0.0
        self._idle_monitor: Optional[CaseMonitor] = None

        lay = QtWidgets.QVBoxLayout(self)
        lay.setContentsMargins(12, 12, 12, 12)
        lay.setSpacing(10)

        bar = QtWidgets.QHBoxLayout()
        self.btn_run = button("▶  Run case", "primary", "Meangen → Stagen → Multall with the current inputs")
        self.btn_stop = button("■  Stop", "danger", "Clean stop: Multall writes its results and stops")
        self.btn_cont = button("Continue", tip="Restart from the last solution (flow_out) for more steps")
        self.cont_steps = QtWidgets.QSpinBox()
        self.cont_steps.setRange(100, 100000)
        self.cont_steps.setSingleStep(500)
        self.cont_steps.setValue(2000)
        self.cont_steps.setSuffix("  steps")
        self.btn_run.clicked.connect(self.run)
        self.btn_stop.clicked.connect(self.stop)
        self.btn_cont.clicked.connect(self.continue_run)
        bar.addWidget(self.btn_run)
        bar.addWidget(self.btn_stop)
        bar.addSpacing(16)
        bar.addWidget(self.btn_cont)
        bar.addWidget(self.cont_steps)
        bar.addStretch(1)
        self.folder = QtWidgets.QLabel()
        self.folder.setObjectName("muted")
        self.folder.setTextInteractionFlags(QtCore.Qt.TextSelectableByMouse)
        bar.addWidget(self.folder)
        lay.addLayout(bar)

        self.banner = Banner()
        lay.addWidget(self.banner)

        self.phase = QtWidgets.QLabel("Idle")
        self.phase.setObjectName("h2")
        lay.addWidget(self.phase)
        self.progress = QtWidgets.QProgressBar()
        self.progress.setRange(0, 1000)
        self.progress.setTextVisible(False)
        lay.addWidget(self.progress)

        grid = QtWidgets.QGridLayout()
        grid.setSpacing(8)
        self.m_step = Metric("Time step")
        self.m_speed = Metric("Speed")
        self.m_left = Metric("Time remaining")
        self.m_eavg = Metric("Average residual EAVG")
        self.m_flow = Metric("Mass flow [kg/s]")
        self.m_eta = Metric("η total-to-total")
        for k, m in enumerate((self.m_step, self.m_speed, self.m_left, self.m_eavg, self.m_flow, self.m_eta)):
            grid.addWidget(m, 0, k)
        lay.addLayout(grid)

        self.plot = PlotWidget(toolbar=True)
        lay.addWidget(self.plot, 1)
        lay.addWidget(muted("Multall stops by itself when EAVG < CONLIM. If it reaches the step limit first, "
                            "the case is accepted as 'stable' only if the mass flow and η_tt have settled."))

        self.timer = QtCore.QTimer(self, interval=1000)
        self.timer.timeout.connect(self._tick)
        doc.loaded.connect(self.show_existing)
        doc.changed.connect(lambda p: p == "name" and self.show_existing())
        self._update_buttons()
        self.show_existing()

    # ------------------------------------------------------------- actions
    def _confirm_inputs(self) -> bool:
        errors = [i for i in validate(self.doc.project, self.doc.base_dir) if i.level == "error"]
        if errors:
            QtWidgets.QMessageBox.warning(self, "Cannot run",
                                          "Fix these problems first:\n\n" + "\n".join(f"• {e}" for e in errors))
            return False
        return True

    def run(self):
        if not self._confirm_inputs():
            return
        case = self.doc.case_dir
        if (case / "result.json").exists() or (case / "stage.log").exists():
            r = QtWidgets.QMessageBox.question(
                self, "Overwrite results?",
                f"The folder\n{case}\nalready has results from a previous run.\n\nOverwrite them?")
            if r != QtWidgets.QMessageBox.Yes:
                return
        self.job = self.jobs.submit_case(self.doc.project, self.doc.base_dir, case, name=case.name)
        self._started()

    def continue_run(self):
        case = self.doc.case_dir
        if not (case / "flow_out").exists():
            QtWidgets.QMessageBox.information(self, "Nothing to continue",
                                              "Run the case first: there is no previous solution (flow_out).")
            return
        self.job = self.jobs.submit_continue(self.doc.project, case, self.doc.base_dir,
                                             extra_steps=self.cont_steps.value())
        self._started()

    def stop(self):
        if self.job is not None and self.job.status not in FINISHED:
            self.jobs.stop(self.job.id)
            self.phase.setText("Stopping: Multall is writing its results…")

    def _started(self):
        self.banner.hide()
        self._idle_monitor = None
        self.progress.setValue(0)
        self.timer.start()
        self._update_buttons()
        self.running_changed.emit(True)
        self._tick()

    # --------------------------------------------------------------- update
    @property
    def running(self) -> bool:
        return self.job is not None and self.job.status not in FINISHED

    def _update_buttons(self):
        run = self.running
        self.btn_run.setEnabled(not run)
        self.btn_cont.setEnabled(not run)
        self.cont_steps.setEnabled(not run)
        self.btn_stop.setEnabled(run)
        self.folder.setText(f"Output: {self.doc.case_dir}")

    def _tick(self):
        if self.job is None:
            return
        info = self.job.snapshot()
        mon = self.job.monitor()
        s = mon.poll()
        self._show_snapshot(s, info.remaining_s)
        if info.status == "queued":
            self.phase.setText("Queued (another job is running)")
        if info.status in FINISHED:
            self.timer.stop()
            self._update_buttons()
            self.running_changed.emit(False)
            res = self.job.result or {}
            st = res.get("status") or info.status
            col = theme.STATUS_COLORS.get(st, theme.MUTED)
            if info.status == "failed" and not res:
                self.banner.show_message("Failed", info.error or info.message, theme.ERR)
            else:
                self.banner.show_message(st.replace("_", " ").capitalize(), res.get("message", info.message), col)
            self.phase.setText(PHASE_TEXT["done"])
            self.finished.emit(str(self.job.folder))

    def _show_snapshot(self, s, remaining=None):
        if s.phase != "done":
            stopping = self.job is not None and self.job.cancel.is_set()
            self.phase.setText("Stopping: Multall is writing its results…" if stopping
                               else PHASE_TEXT.get(s.phase, s.phase))
        total = s.total_steps or s.nsteps_max
        self.progress.setValue(int(1000 * s.progress))
        self.m_step.set(f"{s.step} / {total}" if total else str(s.step))
        self.m_speed.set(f"{s.steps_per_s:.1f} steps/s" if s.steps_per_s else "—")
        self.m_left.set(format_duration(remaining if remaining is not None else s.remaining_s)
                        if s.phase not in ("done",) else "—")
        conv = s.eavg is not None and s.conlim and abs(s.eavg) <= s.conlim
        self.m_eavg.set(f"{s.eavg:.2e}" if s.eavg is not None else "—", theme.OK if conv else None)
        self.m_flow.set(f"{s.flow:.3f}" if s.flow is not None else "—")
        self.m_eta.set(f"{s.eta_tt:.4f}" if s.eta_tt is not None else "—")
        now = time.time()
        if now - self._last_draw > 2 or s.phase == "done":
            diagrams.live_convergence(self.plot.figure, s.hist, s.eta, s.conlim, total)
            self.plot.draw()
            self._last_draw = now

    def show_existing(self):
        """When idle, show the history of the last run of this case (if any)."""
        self._update_buttons()
        if self.running:
            return
        case = self.doc.case_dir
        self.banner.hide()
        if not (case / "stage.log").exists():
            self.phase.setText("Idle — this case has not been run yet")
            self.progress.setValue(0)
            for m in (self.m_step, self.m_speed, self.m_left, self.m_eavg, self.m_flow, self.m_eta):
                m.set("—")
            diagrams.live_convergence(self.plot.figure, _empty(), _empty(3), None, None)
            self.plot.draw()
            return
        mon = CaseMonitor(case)
        s = mon.poll()
        self._last_draw = 0
        self._show_snapshot(s)
        self.phase.setText("Last run of this case")
        status, message = s.status, s.message
        if (case / "result.json").exists() and (case / "multall.log").exists():
            try:      # current criteria and wording (the stored result may be older)
                from multall_tool.results import collect_results
                r = collect_results(case, self.doc.project.solver)
                if r.status != "failed":
                    status, message = r.status, r.message
            except Exception:  # noqa: BLE001
                pass
        if status:
            self.banner.show_message(status.replace("_", " ").capitalize(), message,
                                     theme.STATUS_COLORS.get(status, theme.MUTED))


def _empty(n: int = 5):
    import numpy as np
    return np.empty((0, n))
