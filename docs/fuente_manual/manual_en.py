"""English text of the user manual (docs/Manual_Multall_Studio_EN.pdf).

Same structure, figures and parameter tables as the Spanish manual in build_manual.py; keep both
in step when one of them changes. Built by build_manual.py.
"""
from __future__ import annotations


def build_html_en(fig, field_table, css: str, version: str, FL) -> str:
    S = []
    a = S.append
    a(f"""<div class="cover">
<img src="../../multall_gui/resources/logo.png">
<h1>Multall Studio {version}</h1>
<div class="sub">User manual<br>Design of axial turbomachines with Meangen 17.4, Stagen 18.1 and Multall-open 20.9</div>
<p>Program and <code>multall_tool</code> package developed from the Bachelor's thesis (TFG) of Andrés Moya Rodríguez.
The solvers Meangen, Stagen and Multall are by J. D. Denton (Whittle Laboratory, University of Cambridge).</p>
</div>""")

    a("""<div class="toc page"><h2>Contents</h2><ol>
<li>What Multall Studio is</li><li>Installation and first run</li><li>Concepts: projects, cases and studies</li>
<li>The main window</li><li>Single design: inputs</li><li>Single design: Preview and 3D</li>
<li>Single design: Run and Results</li><li>Batch study</li><li>Explore: statistics and sensitivity</li>
<li>Convergence states</li><li>Loss models</li><li>Command line</li>
<li>Files of a case and of a study</li><li>Limits and common problems</li><li>Parameter reference</li>
</ol></div>""")

    a("""<h2 class="page">1. What Multall Studio is</h2>
<p>Multall Studio is a desktop application to design and analyse axial turbines (and compressors) with J. D. Denton's chain
of programs:</p>
<ol>
<li><b>Meangen</b> makes the one-dimensional design at the design radius from the flow coefficient φ, the loading coefficient ψ
and the reaction R of each stage, the rotational speed, the mass flow and the inlet conditions, and writes <code>stagen.dat</code>.</li>
<li><b>Stagen</b> generates the 3D blade geometry and the grid, and writes the Multall input (<code>stage_new.dat</code>).</li>
<li><b>Multall-open</b> solves the steady 3D viscous flow (Reynolds-averaged Navier-Stokes, with mixing planes between rows)
and gives the efficiencies, power, pressure ratio and the complete flow field.</li>
</ol>
<p>The program prepares the inputs, runs the three programs, follows the convergence live, checks whether the solution can be
trusted and presents the results with the figures of the TFG. It also runs studies of many cases (sweeps, φ–ψ maps, random
samples and off-design maps) and their statistical analysis.</p>
<p>It has three working modes, reached from the home screen or from the top bar:</p>
<table><tr><th>Mode</th><th>What it is for</th></tr>
<tr><td><b>Single design</b></td><td>One design: inputs with an instant 1D preview and checks, 3D geometry, live Multall run and
post-processing.</td></tr>
<tr><td><b>Batch study</b></td><td>Many cases from a base design, computed in parallel.</td></tr>
<tr><td><b>Explore</b></td><td>Table, plots, statistics and sensitivity of the results of a study.</td></tr></table>
<p>Everything the interface does can also be done from the command line (chapter 12), with the same <code>multall_tool</code>
package.</p>""")

    a("""<h2>2. Installation and first run</h2>
<h3>2.1 With the installer</h3>
<p>Run <code>MultallStudio-<i>version</i>-instalador.exe</code>. It needs no administrator rights: it installs for your user in
<code>%LOCALAPPDATA%\\Programs\\Multall Studio</code>, adds the Start-menu entries (program and manuals; a desktop icon if you tick
it) and is uninstalled from <i>Settings → Apps</i>. Python or Anaconda are not needed. Uninstalling keeps your projects and results in
<code>Documents\\Multall Studio</code>.</p>
<h3>2.2 Portable version (zip)</h3>
<p>Unzip <code>MultallStudio-<i>version</i>-win64.zip</code> into any folder you can write to and open
<code>Multall Studio.exe</code>. The folder contains:</p>
<table><tr><th>Item</th><th>Contents</th></tr>
<tr><td><code>Multall Studio.exe</code></td><td>The application.</td></tr>
<tr><td><code>multall_tool.exe</code></td><td>The command line (chapter 12).</td></tr>
<tr><td><code>bin\\</code></td><td><code>meangen.exe</code>, <code>stagen.exe</code> and <code>multall.exe</code> compiled for Windows.</td></tr>
<tr><td><code>ejemplos\\</code></td><td>The TFG project (3-stage turbine), a 3-stage compressor and example sweeps.</td></tr>
<tr><td><code>docs\\</code></td><td>This manual (in English and Spanish).</td></tr>
<tr><td><code>_internal\\</code></td><td>Python and the libraries (Qt, NumPy, SciPy, Matplotlib, pandas). Do not touch it.</td></tr></table>
<h3>2.3 From the source code</h3>
<p>With Anaconda (Python ≥ 3.10 with PySide6, NumPy, SciPy, Matplotlib, pandas and openpyxl) just open
<code>Multall Studio.bat</code> in the project folder, or run <code>python -m multall_gui</code>.
<code>Multall Studio (consola).bat</code> opens the same showing the messages, useful if something fails at start-up.</p>
<h3>2.4 First run and check</h3>
<p>When the TFG example is opened from the installed version, the examples are copied to
<code>Documents\\Multall Studio\\ejemplos</code> and their results are stored there, not in the program folder.
To check that everything works on a new computer, run <code>Multall Studio.exe --selftest</code>: in 1–3 minutes it runs the three
programs, a short case with its figures, a sweep of two cases in parallel, the explorer and the 3D view, and writes the result to
<code>selftest.log</code> (in the log folder; <i>Help → Open log folder</i>).</p>
<div class="note"><b>Settings</b> (<i>Edit → Settings</i>): the folder of the executables (by default the program's <code>bin</code>
folder) and the default number of parallel cases for studies.</div>
<div class="note"><b>Logs.</b> The program's messages and errors are saved in <code>multall_studio.log</code>, in
<code>%LOCALAPPDATA%\\Multall Studio</code> (<i>Help → Open log folder</i>). If an unexpected error appears, the program shows it and
keeps working; the details stay in that file.</div>""")

    a("""<h2>3. Concepts: projects, cases and studies</h2>
<ul>
<li><b>Project</b>: a <code>.json</code> file with all the inputs of a design (machine, stages, inlet and gas, solver, tip gap and
executables folder). It is created with <i>File → New project</i>, which asks whether to start from the TFG turbine or from the
example compressor, and saved with <i>File → Save</i> (the installed version proposes the folder
<code>Documents\\Multall Studio</code>). Unsaved changes are marked with an asterisk in the title.</li>
<li><b>Results folder</b> (<code>workdir</code>): <code>runs</code> by default, next to the project file.</li>
<li><b>Case</b>: one Meangen → Stagen → Multall computation, stored in <code>runs/&lt;case name&gt;/</code>. If a case with the same
name is computed again, the previous results are deleted first.</li>
<li><b>Study</b>: a set of cases derived from the base design, in <code>runs/&lt;study name&gt;/</code>, with one folder per case,
the definition (<code>sweep.json</code>), the base design used (<code>project.json</code>) and the results table
(<code>results.csv</code>).</li>
</ul>""")

    a("""<h2>4. The main window</h2>"""
      + fig("home", "Home screen: the three modes, new project, open, TFG example and recent projects.") +
      """<p>The top bar (<i>Home · Single design · Batch study · Explore</i>) changes mode at any time; the three modes work on the
same open project. Menus:</p>
<table><tr><th>Menu</th><th>Options</th></tr>
<tr><td>File</td><td>Home, New project, Open…, Save, Save as…, Quit.</td></tr>
<tr><td>Edit</td><td>Settings… (executables and parallel processes).</td></tr>
<tr><td>Help</td><td>User manual in English (this document, <kbd>F1</kbd>) and in Spanish, Open README, Open log folder,
About.</td></tr></table>""")

    a("""<h2 class="page">5. Single design: inputs</h2>
<p>All the inputs are on the left, in tabs: <i>Machine</i>, <i>Stages</i>, <i>Inlet &amp; gas</i>, <i>Solver</i>, <i>Tip gap</i>
and <i>Grid</i>. Every change is validated at once: fields with problems are marked in red (error, prevents running) or amber (warning) and the reason
appears in the tooltip and in the <i>Preview</i> tab; double-clicking a warning takes you to the field.</p>"""
      + fig("single_stages", "Stages tab: identical stages or stage by stage; «Set ψ» computes ψ for a target power.") +
      """<ul>
<li><b>Stages</b>: with <i>All stages identical</i> ticked every stage uses the same values (repeating stage, as in the TFG);
unticked, each stage has its own tab with its own values. <i>Set ψ</i> computes the loading coefficient that gives a target power
(ψ = P / (ṁ U² N), eq. 6.1 of the TFG); with different stages it multiplies every ψ by the same factor and keeps the split of the
work between stages. Fields marked <i>advanced</i> are shown with <i>Advanced</i>.
<b>Beware of φ in different stages</b>: Meangen fixes the axial velocity with stage 1 and keeps it in every stage, so the φ of later
stages only changes their blade angles, not the flow (the stage would work off its design incidence). The program warns and tells
which φ to use; to change the axial velocity change φ of stage 1, and to change φ of one stage, change its radius.</li>
<li><b>Inlet &amp; gas</b>: inlet P0 and T0, R and γ of the gas, and the thickness of the blade sections.</li>
<li><b>Solver</b>: maximum steps, convergence limit, CFL, loss model and time limit, plus the criteria used to decide whether an
unconverged case is acceptable (chapter 10).</li>
<li><b>Tip gap</b>: rotor tip clearance (fraction of the span at the leading and trailing edge, and number of grid points inside
the gap).</li>
<li><b>Grid</b>: the computational grid (section 5.2).</li>
</ul>
<p>The complete parameter tables, with their path in the project file, are in chapter 15.</p>
<h3>5.1 Turbine or compressor</h3>
<p>The machine type is chosen in <i>Machine → Machine type</i>. When it is changed, the program offers to load the typical values of
the other type, because the rest of the inputs are still those of the previous machine and do not fit (a turbine ψ is 3–4 times that
of a compressor). The case name, the solver and the tip gap are kept. Main differences:</p>
<table><tr><th></th><th>Turbine (TFG)</th><th>Compressor (example)</th></tr>
<tr><td>First row</td><td>Stator</td><td>Rotor (rows 1, 3, 5… are rotors)</td></tr>
<tr><td>φ, ψ, R</td><td>0.40 · 1.20 · 0.50 (usual ψ 0.8–3)</td><td>0.55 · 0.35 · 0.60 (usual ψ 0.2–0.6)</td></tr>
<tr><td>Inlet</td><td>3.553 bar, 1190.8 K, γ 1.33</td><td>1.013 bar, 288.15 K, air (γ 1.4)</td></tr>
<tr><td>Maximum thickness / chord</td><td>0.30</td><td>0.075 (Meangen's value for compressor rotors)</td></tr>
<tr><td>QO angles (LE/TE row 1, row 2)</td><td>92 / 88 / 88 / 92</td><td>88 / 92 / 92 / 88</td></tr>
<tr><td>Deviation</td><td>1°</td><td>5°</td></tr></table>
<p>In a compressor the loading limit is set by diffusion: the preview computes the <b>de Haller number</b> of each row (W2/W1 in the
rotor, V3/V2 in the stator) and warns when it falls below 0.72, where the flow is likely to separate; lower ψ or raise φ. It also
warns when the rotor relative inlet Mach number is transonic (&gt; 0.85) or supersonic.</p>""")
    a(fig("compressor_preview", "Example compressor (New project → Compressor): 1D preview with the absorbed power, the pressure ratio "
                                "and the rotor relative inlet Mach number; the rotor is the first row."))

    a("""<h3>5.2 Grid</h3>
<p>Meangen always writes the same grid: 37 points from blade to blade (IM), 37 from hub to casing (KM) and, in each row, 20 axial
intervals upstream, 70 on the blade and 15 downstream; for three stages that is 37 × 646 × 37 = 0.88 million points. The <i>Grid</i>
tab lets you change it: the program rewrites those values in <code>stagen.dat</code> after Meangen and before Stagen, so the geometry
does not change, only how it is discretised. With the default values the file is identical to Meangen's.</p>"""
      + fig("single_grid", "Grid tab with the standard grid and a tip gap of 1 % of span: the summary warns that the cell below the "
                           "gap is 2.9 times a gap cell and suggests KM = 55.") +
      """<ul>
<li><b>Grid level</b>: <i>Coarse</i> (28 × 28, ≈0.4 times the points; for quick trials), <i>Standard</i> (Meangen's and the TFG's)
and <i>Fine</i> (46 × 55 and 1.5 times the axial intervals; ≈2.75 times the points). Editing any count makes the grid
<i>Custom</i>.</li>
<li><b>Points and intervals</b>: IM, KM and the axial intervals of each row. Multall's multigrid works best with IM and KM of 19, 28,
37, 46, 55 or 64 (the program says so otherwise).</li>
<li><b>Clustering at LE and TE</b>: 1 is Meangen's axial spacing on the blade (finer at the edges); 0, uniform along the chord; above
1, even finer at the leading and trailing edges.</li>
<li><b>Spacing and extent</b> (advanced): pitchwise and spanwise expansion ratios (Denton recommends not above 1.3; a smaller ratio
gives finer cells near the walls), maximum ratio between cells, extra intervals at the machine inlet and outlet, and length of the
inlet and outlet ducts (in axial chords).</li>
</ul>
<p>The <i>Resulting grid</i> box shows the size against the limit of the bundled Multall (48 × 1200 × 64), the points relative to the
standard grid and the estimated time per case: the time grows in proportion to the number of points (memory does not change, ≈1 GB
per case). If the grid does not fit, the preview gives an error and the case is not started.</p>
<p><b>Grid and tip gap.</b> Multall puts the gap in the last cells of the span: <i>n</i> equal cells (those of the <i>Tip gap</i>
tab), rescaling the rest. With a coarse grid and a small gap, the cell just below the gap is much larger than the gap cells (2.9 times
with KM = 37, 4 cells and a 1 % gap; 5.9 times with a 0.5 % gap), and that jump degrades the leakage flow; this is why Meangen's grid
forced larger gaps than the real ones. The program computes the jump, warns when it exceeds 2 (or falls below 0.5) and suggests the
cheapest fix that brings it below ≈1.6: a larger KM (with KM = 55 the example above becomes 1.4), a smaller spanwise expansion
ratio, or fewer cells in the gap. The real clearance of the design can then be used.</p>
<p><b>Show grid…</b> generates the actual grid (Meangen, Stagen and one Multall step, a few seconds) and draws it: the passage of a
row at a section (hub, mid or tip) with the blade surfaces, the height of the spanwise cells at the row's leading edge (gap cells in
orange, with the jump) and the meridional grid of the whole machine. <i>Reset to Meangen's grid</i> restores the original grid.
Off-design studies keep the grid of the design case they start from.</p>"""
      + fig("grid_preview", "Show grid…: passage of rotor 1 at midspan, spanwise cells with the 1 % gap resolved with KM = 55 "
                            "(jump 1.4) and meridional grid of the three stages."))

    a("""<h2>6. Single design: Preview and 3D</h2>
<h3>6.1 Preview</h3>"""
      + fig("single_preview", "Preview: instant 1D estimate (power, pressure ratio, exit T0, U, Mach, grid), warnings and velocity "
                              "triangles of each stage.") +
      """<p>While the inputs are edited, a 1D model at the design radius (the same one Meangen uses) is recomputed instantly: power,
total-to-total pressure ratio, exit total temperature, blade speed, maximum Mach number, estimated grid size and the warnings (very high
angles or Mach numbers, low hub-to-tip ratio, very short blades, grid too large for Multall…). Below: velocity triangles of each stage,
meridional sketch and a table per row. In compressors the Mach indicator shows the rotor relative inlet Mach number and the table adds
the de Haller number (section 5.1).</p>
<p><b>Check with Meangen + Stagen</b> runs only Meangen and Stagen (≈1 s): it gives the real geometry, the blade numbers and the exact
grid size.</p>
<h3>6.2 3D</h3>"""
      + fig("view3d_design", "3D view of the design geometry (Stagen sections): full annulus, stators in orange and rotors in blue.") +
      """<p>Two sources: the <b>design geometry</b> (Meangen + Stagen, no run needed) and the <b>Multall grid</b> of a computed case,
which can be coloured with static pressure, relative or absolute Mach number, entropy or temperature on the blade surfaces. The full
annulus or a sector can be shown, with or without hub and casing.</p>
<p>Mouse: left drag rotates, right drag pans, wheel zooms, double click fits. Buttons <i>Iso</i>, <i>Side</i>, <i>Axial</i> and
<i>Close-up</i>. <i>Save image…</i> saves the view and <i>Export STL…</i> the geometry in millimetres (full annulus or the sector
shown) for CAD or 3D printing.</p>"""
      + fig("view3d_grid", "Multall grid coloured with static pressure.") +
      """<div class="note">The view uses OpenGL. If the computer does not offer it, an equivalent, simpler view drawn with Matplotlib is
shown.</div>""")

    a("""<h2 class="page">7. Single design: Run and Results</h2>
<h3>7.1 Run</h3>"""
      + fig("single_run", "Run: progress, step, speed, time left, mean residual, mass flow and η, with the live plots.") +
      """<ul>
<li><b>Run case</b> runs Meangen → Stagen → Multall with the current inputs. If the case already has results, it asks before
overwriting them.</li>
<li>During the run you see the phase, the step, the steps per second, the time left, the mean residual EAVG, the mass flow and η_tt,
and three plots: residuals (EAVG, ECONT, EMAX and CONLIM), mass flow and η_tt (Multall writes it every ≈200 steps). The form is
locked while computing.</li>
<li><b>Stop</b> stops cleanly: Multall writes its results at the step it has reached.</li>
<li><b>Continue</b> runs N more steps from the last solution (<code>flow_out</code>); it can be repeated: the plot shows all the runs
one after the other and the steps are counted in total.</li>
</ul>
<p>At the end the convergence verdict appears (chapter 10) and the view moves to <i>Results</i>.</p>
<h3>7.2 Results</h3>"""
      + fig("single_results", "Results: verdict, efficiencies, table per stage and figure gallery (here, relative Mach number at midspan).") +
      """<p>Total-to-total, total-to-static and polytropic efficiencies, pressure ratio, power, mass flow, exit T0 and steps; a table per
stage (η, work and reaction) and the figures of the TFG (13 with three stages; with fewer, one Cp figure less): convergence, meridional
view with dimensions, blade sections, cumulative and per-row losses, spanwise Mach number and angles, blade surface Cp, relative and
absolute Mach number at midspan, relative P0 near the hub and the tip. The figures have zoom and pan (top bar). If the computed mass
flow differs from the design value by more than 5 %, it is highlighted: the machine is not running at its design point.</p>
<p>Exports: <i>Save PNGs</i> (all the figures in <code>figs/</code> and the averages in <code>medias.json</code>),
<i>ParaView .vts</i> (complete 3D field) and <i>Matlab .mat</i> (compatible with the Matlab scripts of the TFG).</p>""")

    a("""<h2 class="page">8. Batch study</h2>"""
      + fig("batch_running", "Batch study while computing: definition on the left; cases, progress and convergence of the selected case on the right.") +
      """<h3>8.1 Defining the study</h3>
<p>Every case starts from the <b>base design</b> (the open project, editable with <i>Edit base design</i>) and only the study variables
change. Types:</p>
<table><tr><th>Type</th><th>Cases</th></tr>
<tr><td>Grid — every combination</td><td>Every combination of the values of each variable (5 values of φ × 5 of ψ = 25 cases). With a
single variable it is a simple sweep.</td></tr>
<tr><td>Pairs</td><td>Case <i>i</i> takes value <i>i</i> of each variable (all lists of the same length): a list of specific
designs.</td></tr>
<tr><td>Random sample</td><td>N random designs inside the ranges, for statistical studies: Latin hypercube (uniform coverage) or a
Gaussian centred in the range (±3σ = range). The seed makes the sample repeatable.</td></tr>
<tr><td>Off-design</td><td>Starts from the solution of a computed case (its <code>stage_new.dat</code>) and changes speed, inlet P0 and
T0 and exit pressure, as factors on the design point (1 = design). Meangen and Stagen are not run again.</td></tr></table>
<p>Each variable is defined with <i>from / to / points</i> (evenly spaced values) or by typing the list of values. Any parameter of the
form can be swept; stage parameters apply to every stage (if the base design has different stages, the program warns that each case
will have the same value in all of them). Options: ψ computed for a target power, a different number of steps for every case (useful
for short trial studies) and the number of parallel processes (each Multall uses one core and ≈1 GB of memory).</p>
<p><b>Grid-independence study.</b> <i>Studies → New grid-independence study</i> creates a <i>Pairs</i> study with three grids
of the base design: a coarser one, the current one and a finer one, with every point count divided or multiplied by ≈1.3 (IM and KM
rounded to multigrid-friendly values and within the limits). The time steps grow with the axial refinement, because a finer grid needs
more steps to converge. When it finishes, <i>Explore → Plots → Grid convergence</i> gives the result on an infinitely fine grid and
the error of the grid (section 9.4). Any grid parameter can also be swept in an ordinary study.</p>
<p>Before running, the table shows each case with the 1D check (✓ correct, ▲ warnings, ✖ errors; the reason in the tooltip), the
estimated power and the approximate total time, which adapts to the speed measured on the computer as soon as cases have run.</p>
<h3>8.2 Computing</h3>
<ul>
<li><b>Run study</b>. If the study already has computed cases, it asks whether to keep them and compute only the rest (failed cases are
computed again), or recompute everything (and warns if the base design has changed since then).</li>
<li>While computing: status and percentage of each case, finished cases by status, elapsed and remaining time, and the live
convergence of the selected case.</li>
<li><b>Stop</b> stops the running cases cleanly; finished ones are kept.</li>
<li><b>Continue unconverged</b> computes what is missing and continues the unconverged or stopped cases by N steps, from their
solution.</li>
</ul>"""
      + fig("batch_done", "Finished study: table of cases with their results and quick plot of η_tt against φ, one line per value of ψ.") +
      """<h3>8.3 Results</h3>
<p>Sortable table with the parameters and results of each case; quick plot (any parameter or result against another, with one line per
value of a parameter); <i>Case results…</i> opens the complete results of a case (the same figures as in Single design); <i>Use as base
design</i> copies the inputs of the case to the base design to keep refining it in Single design; export to CSV and Excel.
<i>Explore results</i> opens the study in Explore mode. Opening the project loads its last study; the <i>Studies</i> menu opens the
others or starts a new one.</p>""")

    a("""<h2 class="page">9. Explore: statistics and sensitivity</h2>
<p>Analyses a study of the project (or any study folder with <i>Browse…</i>). <i>Reload</i> reads again the results of a study that is
still running.</p>
<h3>9.1 Selecting cases</h3>
<p>By status (by default, only converged and stable) and with a filter expression on the column names (hover over the table header to
see them): <code>phi &gt; 0.38 and rpm == 5000</code>, <code>eta_tt &gt; 0.93</code>. Parameters with dots go between backticks:
<code>`solver.ilos` == 100</code>. Everything else is computed on the selected cases. If no case is selected (for example, none has
converged), a message says which statuses the study has and what to tick.</p>"""
      + fig("explore_data", "Data: a real study of 6 cases (φ × ψ) with their status and results.") +
      """<h3>9.2 Tabs</h3>
<table><tr><th>Tab</th><th>Contents</th></tr>
<tr><td>Data</td><td>Sortable table (optionally with the per-stage and solver quantities); double click opens the results of the case;
export of the selection to CSV or Excel.</td></tr>
<tr><td>Plots</td><td>x–y with one line per value of a parameter (Figs. 6.1–6.2 of the TFG); contour map with a hatched band where
another quantity is in a range, e.g. the power (φ–ψ maps, Figs. 6.3–6.4); histogram; off-design map (Fig. 7.1). If the map has cases at
the same (x, y) point because another parameter changes, they are averaged and a warning is shown: filter that parameter for a clean
map. The contour map uses the selected cases; unconverged ones that you include are circled in red. In a grid study, <i>Grid convergence</i> (section 9.4).</td></tr>
<tr><td>Statistics</td><td>Mean, standard deviation σ, coefficient of variation, percentiles 5–25–50–75–95 and skewness; histograms with
the fitted normal; correlation matrix (Spearman or Pearson, in bold if p &lt; 0.05); scatter matrix.</td></tr>
<tr><td>Sensitivity</td><td>Influence of each parameter on an output (η_tt by default): table, sorted bar chart and main
effects.</td></tr></table>"""
      + fig("explore_stats", "Statistics: descriptive statistics and histograms of the outputs of the selected cases.") +
      """<h3>9.3 Sensitivity measures</h3>
<table><tr><th>Measure</th><th>Meaning</th></tr>
<tr><td>Pearson r, Spearman ρ</td><td>Linear and rank (monotonic) correlation of the output with each input separately, with its p-value
(p &lt; 0.05: significant relation).</td></tr>
<tr><td>SRC</td><td>Standardised regression coefficient: change of the output, in standard deviations, per standard deviation of the
input, with the other inputs fixed (multiple linear regression). Valid if the R² of the model is high.</td></tr>
<tr><td>PRCC</td><td>Partial rank correlation: the same idea on ranks, removing the other inputs; it captures any monotonic effect,
even if not linear.</td></tr>
<tr><td>Slope</td><td>Output units per input unit (multiple regression).</td></tr>
<tr><td>Elasticity</td><td>Percentage change of the output per 1 % change of the input, at the mean.</td></tr>
<tr><td>Main effect</td><td>In grid studies: difference between the largest and smallest mean of the output over the levels of the
input.</td></tr></table>
<div class="warn">If the R² of the linear model is low (&lt; 0.5) the program warns: the effects are not linear or depend on each
other, and PRCC / Spearman and the main-effects plot are more reliable. With few cases (SRC and PRCC need more cases than inputs + 1)
the measures are unreliable.</div>"""
      + fig("explore_sens", "Sensitivity of η_tt in the study of the three loss models (ILOS = 10, 100, 200).") +
      """<p><b>Export report…</b> writes to <code>runs/&lt;study&gt;/analysis/</code> an Excel workbook (data, selection, descriptive
statistics, correlations with their p-values and sensitivity of each output) and the figures as PNG; the status bar shows where, and the
folder is opened.</p>
<h3>9.4 Grid convergence</h3>
<p>In a study where the grid changes, <i>Plots → Grid convergence</i> plots the chosen output (η_tt by default) against the relative
cell size h/h<sub>fine</sub> = (N<sub>fine</sub>/N)<sup>1/3</sup>, where N is the number of points and h = 0 is an infinitely fine
grid. With three grids (the selected cases; unconverged ones you tick are drawn hollow) it applies the procedure of Celik et al. (2008, <i>J. Fluids Eng.</i> 130, 078001): observed order of
convergence <i>p</i>, Richardson-extrapolated value and <b>grid convergence index</b> GCI = 1.25·|ε|/(r<sup>p</sup> − 1), the
estimated error band of the fine grid (and of the middle one). An asymptotic check GCI<sub>23</sub>/(r<sup>p</sup>·GCI<sub>12</sub>)
close to 1 means the grids are in the asymptotic range. If the convergence is oscillatory or the order is far from 2 a warning is
shown, because the extrapolation is less reliable. With only two grids their relative difference is given. As a guide, a GCI of a few
tenths of a point in η means the grid is fine enough. <i>Export report…</i> adds the table and the figure.</p>"""
      + fig("explore_gridconv", "Grid convergence of the TFG case (28 × 482 × 28, 37 × 646 × 37 and 46 × 964 × 55): the mass flow "
                                "converges with order 2.1 towards 14.26 kg/s; the standard grid gives 14.81 kg/s (+3.9 %).") +
      """<p>In the TFG case (3 stages, no tip gap) the pressure ratio hardly changes with the grid (0.3 %), but the mass flow and the
power fall as the grid is refined: 15.26 → 14.81 → 14.53 kg/s and 6.50 → 6.31 → 6.17 MW, with order ≈2 and an asymptotic check of
0.98. The standard grid overestimates the mass flow by ≈4 % and the power by ≈6 % relative to the extrapolated value; η_tt changes less
(0.9284, 0.9282 and 0.9250), but not in an orderly way. It is worth checking for every new design, above all when comparing with a
target mass flow or power.</p>""")

    a("""<h2 class="page">10. Convergence states</h2>
<p>Multall stops by itself when the mean residual EAVG falls below CONLIM. If it reaches the maximum number of steps first, the program
examines the history to decide whether the solution is usable:</p>
<table><tr><th>State</th><th>Criterion</th><th>Use the result?</th></tr>
<tr><td><b>converged</b></td><td>EAVG ≤ CONLIM before the maximum number of steps.</td><td>Yes.</td></tr>
<tr><td><b>stable</b></td><td>Maximum steps without reaching CONLIM, but over the last 10 % of the history the mass flow varies less than
0.5 %, the continuity error ECONT is below 1 % and η_tt changes less than 0.0005 over the last 1000 steps.</td><td>Yes (usual for the TFG
case, whose EAVG stalls at ≈1·10⁻³).</td></tr>
<tr><td><b>not_converged</b></td><td>Maximum steps and one of the criteria above is not met.</td><td>With caution; better continue for
more steps.</td></tr>
<tr><td><b>stopped</b></td><td>Stopped by the user or by the time limit.</td><td>No; continue.</td></tr>
<tr><td><b>failed</b></td><td>Error in Meangen, Stagen or Multall, grid too large or non-finite residuals.</td><td>No; see the
message.</td></tr></table>
<p>The tolerances are changed in <i>Solver → Advanced</i>. Results are reassessed with the current criteria when they are opened.</p>""")

    a("""<h2>11. Loss models</h2>
<p><i>Loss model</i> field of the <i>Solver</i> tab (Multall's ILOS parameter):</p>
<table><tr><th>ILOS</th><th>Model</th></tr>
<tr><td>10</td><td>Original mixing-length model (the one of the TFG and the one Stagen writes by default).</td></tr>
<tr><td>100</td><td>New mixing-length model, with transition.</td></tr>
<tr><td>200</td><td>Spalart-Allmaras (one transport equation for the turbulent viscosity).</td></tr></table>
<p>When 100 or 200 is chosen, the program also rewrites, as Stagen would, the model-dependent data of the Multall input file
(mixing-length limits of each row and Spalart-Allmaras factors). For reference, in the TFG design case (5000 steps) η_tt = 0.9283 was
obtained with ILOS = 10, 0.9328 with 100 and 0.9340 with 200; Spalart-Allmaras took ≈18 % longer.</p>""")

    a("""<h2 class="page">12. Command line</h2>
<p>With the installed version: <code>multall_tool.exe</code> in the program folder. From the source code:
<code>python -m multall_tool</code>. Commands (the built-in help is in Spanish):</p>
<pre>multall_tool new project.json [--compressor]       writes an example project (TFG or compressor, 3 stages)
multall_tool check project.json                    checks the executables with a 20-step case
multall_tool preview project.json [--exact]        1D preview and validation (exact = Meangen + Stagen)
multall_tool run project.json [--out runs/case]    computes a case
multall_tool watch runs/case                       follows a running case
multall_tool sweep project.json sweep.json [--out runs/sweep] [--jobs 2]
multall_tool stop runs/sweep|runs/case             stops cleanly
multall_tool post runs/case [--figs] [--vts] [--mat]
multall_tool explore runs/sweep [--output eta_tt] [--query "rpm == 5000"] [--all]
multall_tool plot-sweep runs/sweep [--power 5500 6300]
multall_tool stl runs/case out.stl [--grid] [--sector] [--no-hub]</pre>
<p>A sweep is described with a JSON file (the same format Batch study saves in <code>sweep.json</code>):</p>
<pre>{"type": "grid", "params": {"phi": [0.35, 0.40, 0.45], "psi": [1.0, 1.2]}, "jobs": 2}
{"type": "pairs", "params": {"phi": [0.4, 0.35], "psi": [1.2, 0.9]}}
{"type": "sample", "n": 40, "method": "lhs", "seed": 42,
 "ranges": {"phi": [0.35, 0.45], "psi": [0.9, 1.25]}}
{"type": "offdesign", "base_stage_file": "runs/design/stage_new.dat",
 "scales": {"rpm_scale": [0.8, 1.0, 1.2], "pdown_scale": [0.85, 1.0, 1.2]}}
Optional: "psi_from_power_kw": 5600, "fixed": {"solver.nsteps_max": 1500}</pre>
<p>Parameters are named with an alias (<code>phi</code>, <code>psi</code>, <code>reaction</code>, <code>radius</code>, <code>rpm</code>,
<code>mass_flow</code>, <code>n_stages</code>, <code>p0_bar</code>, <code>t0_k</code>) or with their path in the project
(chapter 15).</p>""")

    a("""<h2>13. Files of a case and of a study</h2>
<table><tr><th>File</th><th>Contents</th></tr>
<tr><td><code>project.json</code>, <code>params.json</code></td><td>Inputs of the case and values of the study variables.</td></tr>
<tr><td><code>meangen.in</code> → <code>stagen.dat</code></td><td>Meangen input and output.</td></tr>
<tr><td><code>stage_new.dat</code></td><td>Multall input written by Stagen (and adjusted by the program: steps, CONLIM, CFL, loss model,
off-design).</td></tr>
<tr><td><code>stage.log</code>, <code>multall.log</code></td><td>History of residuals and mass flow; complete Multall output.</td></tr>
<tr><td><code>grid_out</code>, <code>flow_out</code></td><td>Grid and solution (for the figures, the exports and to continue).</td></tr>
<tr><td><code>result.json</code></td><td>Summary: status, message, efficiencies, power, pressures, temperatures, per-stage values, steps
and time.</td></tr>
<tr><td><code>figs/</code>, <code>flow.vts</code>, <code>multall_export.mat</code></td><td>Exports.</td></tr>
<tr><td><code>stage.prev.log</code>, <code>multall.prev.log</code>, <code>eta.prev.csv</code></td><td>Earlier runs of a continued case
(residual history with cumulative steps, last complete log and η history).</td></tr></table>
<p>A study adds <code>sweep.json</code> (definition), <code>project.json</code> (base design), <code>results.csv</code> and, after
exporting the report, <code>analysis/</code>.</p>""")

    a("""<h2>14. Limits and common problems</h2>
<ul>
<li><b>Grid size</b>: the bundled Multall is compiled for grids of up to 48 × 1200 × 64 points (IM × JM × KM); the TFG grid is
37 × 646 × 37. With the standard grid Stagen uses ≈106 axial points per row, so up to about 5 stages fit
(fewer axial intervals in the <i>Grid</i> tab make room for more). If a design does not fit, the case fails at once with
a clear message (<code>[grid] … JM=1494 &gt; 1200</code>); the preview warns beforehand.</li>
<li><b>Computing time</b>: on the development laptop, ≈7 steps/s with one case and ≈5 steps/s per case with three at once (TFG grid): a
5000-step case takes 12–17 minutes.</li>
<li><b>Frequent «not_converged»</b>: increase the steps or use <i>Continue</i>; the TFG case reaches «stable» with 5000 steps.</li>
<li><b>Compressors</b>: start from <i>New project → Compressor</i> or accept the typical values when changing the machine type
(section 5.1). Multall gives the power of a compressor with a negative sign (absorbed power): <i>Results</i> shows it as
<i>Power absorbed</i>, and in study tables it appears as negative.</li>
<li><b>Results of an unsaved project</b>: they go to the examples folder (<code>Documents\\Multall Studio\\ejemplos\\runs</code> in the
installed version); save the project first to choose where they go.</li>
<li><b>The 3D view looks simplified</b>: the computer does not offer OpenGL; the rest of the program is not affected.</li>
<li><b>The antivirus blocks or delays the .exe files</b>: the executables are not digitally signed; if Windows SmartScreen warns,
choose <i>More info → Run anyway</i>.</li>
<li><b>Something fails</b>: run <code>Multall Studio.exe --selftest</code> and check <code>selftest.log</code> and
<code>multall_studio.log</code> (<i>Help → Open log folder</i>).</li>
</ul>""")

    a("""<h2 class="page">15. Parameter reference</h2>
<p>Form fields, their unit and their path in the project file (the one used in sweeps). In stage parameters,
<code>machine.stage</code> holds the common values and <code>machine.stages.&lt;i&gt;</code> those of stage <i>i</i> (starting at 0)
when the stages are different.</p>""")
    for fs, title, st in ((FL.MACHINE, "Machine", False), (FL.STAGE, "Stages", True), (FL.INLET, "Inlet &amp; gas", False),
                          (FL.THICKNESS, "Blade section thickness (Inlet &amp; gas)", False), (FL.SOLVER, "Solver", False),
                          (FL.TIP_GAP, "Tip gap", False), (FL.GRID, "Grid", False)):
        a(field_table(fs, title, stage=st, lang="en"))
    body = "\n".join(S)
    return (f"<!doctype html><html lang='en'><head><meta charset='utf-8'><title>Multall Studio {version} user manual</title>"
            f"<style>{css}</style></head><body>{body}</body></html>")
