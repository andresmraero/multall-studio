"""Batch study page: definition on the left, cases and progress on the right."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, List, Optional

from PySide6 import QtCore, QtWidgets

from multall_tool.config import Project
from multall_tool.jobs import DEFAULT_THROUGHPUT, FINISHED, QUEUED, RUNNING, Job, JobManager
from multall_tool.monitor import format_duration
from multall_tool.preview import _estimate_grid, quick_preview, validate

from . import study as S
from . import theme
from .document import ProjectDocument
from .panels.batch_run import FINAL, GOOD, BatchRunPanel, CaseRow
from .panels.batch_setup import StudySetup
from .panels.results_panel import ResultsPanel
from .settings import AppSettings

MAX_CHECK = 3000        # cases checked with the 1D preview (beyond that only built)


class BatchStudyPage(QtWidgets.QWidget):
    edit_base = QtCore.Signal()
    base_replaced = QtCore.Signal()
    explore = QtCore.Signal(str)            # study folder

    def __init__(self, doc: ProjectDocument, jobs: JobManager, settings: AppSettings, parent=None):
        super().__init__(parent)
        self.doc, self.jobs, self.settings = doc, jobs, settings
        self.job: Optional[Job] = None
        self._resume = True
        self._rows: List[CaseRow] = []
        self._study: Optional[S.Study] = None
        self._folder: Optional[Path] = None
        self._ignore_loaded = False
        self._dialogs: List[QtWidgets.QDialog] = []
        self._throughput: Optional[float] = None
        self._auto = None                    # (name, sweep) of the automatic default study

        lay = QtWidgets.QHBoxLayout(self)
        lay.setContentsMargins(8, 8, 8, 8)
        split = QtWidgets.QSplitter(QtCore.Qt.Horizontal)
        self.setup = StudySetup(doc, settings.default_jobs)
        scroll = QtWidgets.QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QtWidgets.QFrame.NoFrame)
        scroll.setWidget(self.setup)
        scroll.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarAlwaysOff)
        scroll.setMinimumWidth(430)
        self.run = BatchRunPanel()
        split.addWidget(scroll)
        split.addWidget(self.run)
        split.setStretchFactor(1, 1)
        split.setSizes([520, 920])
        lay.addWidget(split)

        self._debounce = QtCore.QTimer(self, singleShot=True, interval=250)
        self._debounce.timeout.connect(self.rebuild)
        self.timer = QtCore.QTimer(self, interval=1000)
        self.timer.timeout.connect(self._tick)

        self.setup.changed.connect(self._debounce.start)
        self.setup.edit_base.connect(self.edit_base)
        self.setup.open_study.connect(self.open_study)
        self.setup.new_study.connect(self.new_study)
        self.setup.new_grid_study.connect(self.new_grid_study)
        self.setup.load_base.connect(self._load_study_base)
        self.run.run_clicked.connect(self.start)
        self.run.stop_clicked.connect(self.stop)
        self.run.continue_clicked.connect(self.continue_unconverged)
        self.run.open_case.connect(self.show_case)
        self.run.use_as_base.connect(self.use_as_base)
        self.run.explore.connect(lambda: self._folder is not None and self.explore.emit(str(self._folder)))
        doc.loaded.connect(self._doc_loaded)
        doc.changed.connect(self._doc_changed)
        self._doc_loaded()

    # ------------------------------------------------------------- studies
    @property
    def running(self) -> bool:
        # the job is released only after the page has shown its final state (_tick)
        return self.job is not None

    def _doc_loaded(self):
        if self._ignore_loaded or self.running:
            return
        self._throughput = S.measured_throughput(self.doc.base_dir, self.doc.project)
        self.setup.refresh_base()
        studies = S.list_studies(self.doc.base_dir, self.doc.project)
        if studies:
            self.open_study(str(studies[0]))
        else:
            self.new_study()

    def _doc_changed(self, _path: str):
        if self.running:
            return
        self.setup.refresh_base()
        if self._untouched_default():
            self.new_study()                 # re-centre the default ranges on the new base design
        self._debounce.start()

    def _untouched_default(self) -> bool:
        """The study is still the automatic one of new_study (not edited, nothing on disk)."""
        if self._auto is None:
            return False
        st = self.setup.study()
        if st.to_sweep() != self._auto[1] or st.name != self._auto[0]:
            return False
        return not S.study_dir(self.doc.base_dir, self.doc.project, st.name).exists()

    def new_study(self):
        if self.running:
            return
        names = {d.name for d in S.list_studies(self.doc.base_dir, self.doc.project)}
        i = 1
        while f"study_{i}" in names or S.study_dir(self.doc.base_dir, self.doc.project, f"study_{i}").exists():
            i += 1
        p = self.doc.project
        st = S.Study(name=f"study_{i}", type="grid", jobs=self.setup.jobs.value())
        for key in ("phi", "psi"):
            c = S.current_value(p, key) or 0.4
            st.variables.append(S.Variable(key, S.linspace(round(c * 0.9, 4), round(c * 1.1, 4), 3)))
        self.setup.set_study(st)
        st2 = self.setup.study()
        self._auto = (st2.name, st2.to_sweep())

    def _free_name(self, stem: str) -> str:
        names = {d.name for d in S.list_studies(self.doc.base_dir, self.doc.project)}
        i = 1
        while f"{stem}_{i}" in names or S.study_dir(self.doc.base_dir, self.doc.project, f"{stem}_{i}").exists():
            i += 1
        return f"{stem}_{i}"

    def new_grid_study(self):
        """Predefined 'pairs' study: coarser, current and finer grid of the base design."""
        if self.running:
            return
        st = S.grid_independence_study(self.doc.project, self._free_name("grid_independence"),
                                       self.setup.jobs.value())
        if len(st.variables[0].values) < 3:
            QtWidgets.QMessageBox.information(
                self, "Grid-independence study",
                "The base grid is already at the limit of the Multall executable, so only a coarser grid "
                "can be added. The study compares the two; a third grid is needed to extrapolate.")
        self._auto = None
        self.setup.set_study(st)

    def open_study(self, folder: str):
        if self.running:
            return
        self._auto = None
        try:
            st = S.load_study(Path(folder))
        except Exception as e:  # noqa: BLE001
            QtWidgets.QMessageBox.warning(self, "Cannot open study", f"{folder}\n\n{type(e).__name__}: {e}")
            return
        self.setup.set_study(st)

    # ------------------------------------------------------------ the cases
    def rebuild(self):
        """Build the case list from the definition, check every case with the 1D
        preview and read the results already on disk."""
        if self.running:
            return
        from multall_tool.sweeps import build_cases
        st = self.setup.study()
        problems = st.problems()
        folder = S.study_dir(self.doc.base_dir, self.doc.project, st.name or "study")
        specs = []
        if not problems:
            try:
                specs = build_cases(self.doc.project, st.to_sweep(), self.doc.base_dir)
            except Exception as e:  # noqa: BLE001
                problems.append(f"{type(e).__name__}: {e}")
        if st.type == "offdesign" and st.base_stage_file:
            f = Path(st.base_stage_file)
            f = f if f.is_absolute() else self.doc.base_dir / f
            if not f.exists():
                problems.append(f"{f} does not exist")
        self._study, self._folder = st, folder
        pkeys = [v.key for v in st.variables]
        if st.psi_from_power_kw and "psi" not in pkeys:
            pkeys.append("psi")
        rows = []
        n_err = n_warn = 0
        work = 0.0                                   # Σ cells·steps
        cells_od = None
        if st.type == "offdesign" and specs:
            try:
                from multall_tool.stage_file import StageFile
                im, jm, km = StageFile(specs[0].base_stage_file).grid_dims()
                cells_od = im * jm * km
            except Exception:  # noqa: BLE001
                cells_od = None
        for i, sp in enumerate(specs, 1):
            r = CaseRow(i, sp.name, sp.params, folder / sp.name)
            if st.type != "offdesign" and i <= MAX_CHECK:
                pv = quick_preview(sp.project)
                errs = [x for x in pv.issues if x.level == "error"]
                warns = [x for x in pv.issues if x.level == "warning"]
                n_err += bool(errs)
                n_warn += bool(warns) and not errs
                r.power1d = pv.power_kw
                if errs:
                    r.check, r.check_level = f"✖ {len(errs)}", "error"
                elif warns:
                    r.check, r.check_level = f"▲ {len(warns)}", "warning"
                else:
                    r.check = "✓"
                r.check_tip = "\n".join(str(x) for x in errs + warns) or "No problems in the 1D check"
                g = pv.grid or _estimate_grid(sp.project)
            else:
                g = None
            cells = cells_od if st.type == "offdesign" else (g[0] * g[1] * g[2] if g else 37 * 646 * 37)
            work += (cells or 37 * 646 * 37) * sp.project.solver.nsteps_max
            rows.append(r)
        self._rows = rows
        self._refresh_status()
        self.run.set_cases(rows, pkeys, st.type, folder)

        # summary
        n = len(rows)
        if n:
            thr = self._throughput or DEFAULT_THROUGHPUT
            jobs = max(1, min(st.jobs, n))
            todo = sum(r.status not in GOOD for r in rows)
            secs = work * (todo / n) / thr / jobs
            steps = sorted({sp.project.solver.nsteps_max for sp in specs})
            stxt = f"{steps[0]}" if len(steps) == 1 else f"{steps[0]}–{steps[-1]}"
            done_txt = f", {n - todo} already computed" if todo < n else ""
            txt = (f"{n} cases{done_txt} · {stxt} steps each · ≈ {format_duration(secs)} with {jobs} "
                   f"process{'es' if jobs > 1 else ''}")
            if self._throughput is None:
                txt += " (estimate from the reference speed; it adapts once a case has run on this computer)"
        else:
            txt = "No cases"
        warn = []
        if n_err:
            warn.append(f"{n_err} case(s) fail the 1D check and will probably fail (hover the ✖ in the table)")
        if st.nsteps and "solver.nsteps_max" in pkeys:
            warn.append("“Maximum time steps” is one of the variables, so the step override is not used")
        if n > 500:
            warn.append(f"{n} cases: consider fewer values or a random sample")
        self.setup.show_summary(txt, problems + warn)
        self.setup.base_warn.setVisible(any(r.result for r in rows) and S.base_changed(folder, self.doc.project))
        self.run.set_running(False, can_run=bool(rows) and not problems)
        if not self.running:
            fin = sum(r.status in FINAL for r in rows)
            self.run.state.setText("Not run yet" if fin == 0 else f"{fin} of {n} cases computed")

    def _refresh_status(self, running: Optional[Dict[str, float]] = None):
        """Status of every case from its folder (and the running job)."""
        active = self.running
        t0 = self.job.created if self.job is not None else 0
        running = running or {}
        for r in self._rows:
            rj = r.folder / "result.json"
            try:
                mt = rj.stat().st_mtime
            except FileNotFoundError:
                mt = None
            if mt is not None:
                if r._mtime != mt:
                    try:
                        r.result = json.loads(rj.read_text(encoding="utf-8"))
                        r._mtime = mt
                    except (OSError, ValueError):
                        r.result = None            # being written
                st = (r.result or {}).get("status", "failed")
                stale = active and mt < t0 and not (self._resume and st in GOOD)
                if stale:
                    r.status, r.result, r._mtime = "queued", None, None
                else:
                    r.status = st
                r.progress = None
                continue
            r.result, r._mtime = None, None
            if active:
                r.status = "running" if r.name in running else "queued"
                r.progress = running.get(r.name)
            else:
                r.status = "incomplete" if (r.folder / "stage.log").exists() else "planned"
                r.progress = None

    # ---------------------------------------------------------------- run
    def _check_before_run(self) -> bool:
        st = self.setup.study()
        probs = st.problems()
        if probs:
            QtWidgets.QMessageBox.warning(self, "Cannot run", "\n".join(f"• {p}" for p in probs))
            return False
        errors = [i for i in validate(self.doc.project, self.doc.base_dir) if i.level == "error"]
        if errors:
            QtWidgets.QMessageBox.warning(self, "Cannot run", "Fix the base design first:\n\n"
                                          + "\n".join(f"• {e}" for e in errors))
            return False
        bad = sum(r.check_level == "error" for r in self._rows)
        if bad:
            r = QtWidgets.QMessageBox.question(
                self, "Cases with errors",
                f"{bad} of {len(self._rows)} cases fail the 1D check and will probably fail.\n\nRun anyway?")
            if r != QtWidgets.QMessageBox.Yes:
                return False
        return True

    def start(self):
        if self.running or not self._check_before_run():
            return
        self.rebuild()
        done = [r for r in self._rows if r.result]
        resume = True
        if done:
            changed = S.base_changed(self._folder, self.doc.project)
            box = QtWidgets.QMessageBox(self)
            box.setWindowTitle("Cases already computed")
            box.setIcon(QtWidgets.QMessageBox.Warning if changed else QtWidgets.QMessageBox.Question)
            good = sum(r.status in GOOD for r in done)
            text = (f"{len(done)} cases of this study already have results ({good} converged or stable).\n\n"
                    "Keep them and compute only the rest, or recompute everything?")
            if changed:
                text += ("\n\nThe base design has changed since they were computed: recomputing everything "
                         "is recommended.")
            box.setText(text)
            b_keep = box.addButton("Keep finished cases", QtWidgets.QMessageBox.AcceptRole)
            b_all = box.addButton("Recompute all", QtWidgets.QMessageBox.DestructiveRole)
            box.addButton(QtWidgets.QMessageBox.Cancel)
            box.setDefaultButton(b_all if changed else b_keep)
            box.exec()
            if box.clickedButton() is b_all:
                resume = False
            elif box.clickedButton() is not b_keep:
                return
        self._submit(resume=resume, continue_steps=None)

    def continue_unconverged(self, steps: int):
        if self.running or not self._check_before_run():
            return
        self.rebuild()
        pend = [r for r in self._rows if r.status not in GOOD]
        if not pend:
            QtWidgets.QMessageBox.information(self, "Nothing to continue", "Every case is converged or stable.")
            return
        self._submit(resume=True, continue_steps=steps)

    def _submit(self, resume: bool, continue_steps: Optional[int]):
        st = self.setup.study()
        S.save_study(st, self._folder)
        self._resume = resume
        self.job = self.jobs.submit_sweep(self.doc.project.copy(), st.to_sweep(), self._folder,
                                          self.doc.base_dir, jobs=st.jobs, resume=resume,
                                          continue_steps=continue_steps, name=st.name)
        self.setup.setEnabled(False)
        self.run.set_running(True)
        self.run.state.setText("Starting…")
        self.timer.start()
        self._tick()

    def stop(self):
        if self.running:
            self.jobs.stop(self.job.id)
            self.run.state.setText("Stopping: the running cases write their results…")
            self.run.btn_stop.setEnabled(False)

    def _tick(self):
        if self.job is None:
            return
        info = self.job.snapshot()
        running: Dict[str, float] = {}
        for name in info.running_cases:
            try:
                running[name] = self.job.case_monitor(self._folder / name).poll().progress
            except Exception:  # noqa: BLE001
                running[name] = 0.0
        self._refresh_status(running)
        self.run.model.refresh_rows()
        self.run.update_status(info)
        self.run.show_job(info, running)
        self.run.update_convergence()
        if info.status in FINISHED:
            self.timer.stop()
            self._refresh_status()
            self.run.model.refresh_rows()
            self.run.update_status(info)
            self.run.update_convergence(force=True)
            self.run.draw_quick()
            self.setup.setEnabled(True)
            self.run.set_running(False)
            rows = self._rows
            good = sum(r.status in GOOD for r in rows)
            bad = sum(r.status in ("not_converged", "stopped") for r in rows)
            fail = sum(r.status == "failed" for r in rows)
            left = sum(r.status not in FINAL for r in rows)
            word = {"done": "Finished", "cancelled": "Stopped", "failed": "Failed"}.get(info.status, info.status)
            txt = f"{word}: {good} converged or stable, {bad} not converged, {fail} failed"
            if left:
                txt += f", {left} not run"
            self.run.state.setText(txt)
            if info.status == "failed":
                QtWidgets.QMessageBox.warning(self, "Batch study failed", info.error or info.message)
            self.job_finished_rebuild()

    def job_finished_rebuild(self):
        job = self.job
        self.job = None            # so rebuild() is allowed; keep the final state text
        txt = self.run.state.text()
        self.rebuild()
        self.run.state.setText(txt)
        del job

    # ------------------------------------------------------------ cases
    def show_case(self, folder: str):
        dlg = QtWidgets.QDialog(self)
        dlg.setWindowTitle(f"{Path(folder).name} — case results")
        dlg.setAttribute(QtCore.Qt.WA_DeleteOnClose)
        lay = QtWidgets.QVBoxLayout(dlg)
        lay.setContentsMargins(0, 0, 0, 0)
        panel = ResultsPanel(self.doc, follow_doc=False)
        panel.load(folder)
        lay.addWidget(panel)
        dlg.resize(1250, 820)
        self._dialogs.append(dlg)
        dlg.destroyed.connect(lambda *_, d=dlg: self._dialogs.remove(d) if d in self._dialogs else None)
        dlg.show()
        if panel.btn_figs.isEnabled():
            panel.generate()

    def use_as_base(self, folder: str):
        f = Path(folder) / "project.json"
        if not f.exists():
            return
        r = QtWidgets.QMessageBox.question(
            self, "Use as base design",
            f"Replace the inputs of the base design with those of\n{Path(folder).name}?\n\n"
            "The study definition is not changed. You can undo it by reopening the project without saving.")
        if r != QtWidgets.QMessageBox.Yes:
            return
        self._replace_base(Project.load(f), Path(folder).name)

    def _load_study_base(self):
        if self._folder is None or not (self._folder / "project.json").exists():
            return
        r = QtWidgets.QMessageBox.question(self, "Base design",
                                           "Replace the current base design with the one this study was run "
                                           "with?")
        if r == QtWidgets.QMessageBox.Yes:
            self._replace_base(Project.load(self._folder / "project.json"), self.doc.project.name, switch=False)

    def _replace_base(self, p: Project, name: str, switch: bool = True):
        cur = self.doc.project
        p.executables, p.workdir, p.name = cur.executables, cur.workdir, name
        p.description = cur.description
        st = self.setup.study()
        self.doc.project = p
        self._ignore_loaded = True
        try:
            self.doc.touch()
            self.doc.loaded.emit()
        finally:
            self._ignore_loaded = False
        self.setup.set_study(st)
        if switch:
            self.base_replaced.emit()
