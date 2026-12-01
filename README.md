# Multall Studio

A desktop application and Python toolkit that turns the turbomachinery design system
**Multall-open** by **J. D. Denton** (Meangen → Stagen → Multall) into a complete workflow
for design studies, with a modern interface for academic use.

Beyond the interface, it adds capabilities that the original programs do not have:

- **Parametric and batch studies**: hundreds of designs generated, run in parallel and
  collected automatically — full-factorial grids, lists of designs, Latin hypercube and
  Gaussian sampling — with resume, clean stop and continuation of unconverged cases.
- **Off-design studies** from a converged solution (speed, inlet conditions, back pressure).
- **Grid-independence studies** with Richardson extrapolation and GCI.
- **Statistics and sensitivity analysis** of the results (correlations, SRC, PRCC,
  main effects), φ–ψ maps and an Excel report.
- **Instant 1D preview and input validation**, live convergence monitoring, 3D views of
  blades and grid, and export to ParaView, Matlab and STL.

> **The flow physics and numerics are entirely Denton's:** every case is computed by his
> Meangen, Stagen and Multall. Multall Studio automates how they are set up, run in large
> numbers and analysed. Please cite Denton (2017) — see [NOTICE.md](NOTICE.md).

*Versión en español más abajo.*

## Download

Windows 10/11, 64-bit: download the installer from the
[Releases](../../releases) page. It includes everything (Python, the interface and the
compiled Denton programs). Open the TFG example from the start screen to see the whole
workflow in about 10 minutes.

User manual: [English](docs/Manual_Multall_Studio_EN.pdf) ·
[Español](docs/Manual_Multall_Studio.pdf)

## Features

- **Single design**: all Meangen inputs in tabs (turbine or compressor, identical or
  different stages, tip gap, grid), with validation and an instant 1D preview
  (velocity triangles, meridional sketch, warnings).
- **Run**: run, stop cleanly and continue; live residuals, mass flow and efficiency.
- **Results**: convergence verdict, stage table, spanwise and blade-to-blade figures,
  3D view of blades and grid coloured by flow variables, export to PNG, ParaView (.vts),
  Matlab (.mat) and STL.
- **Batch study**: grid, pairs, Latin hypercube and off-design studies, in parallel;
  grid-independence studies with Richardson extrapolation and GCI.
- **Explore**: filtering, plots, φ–ψ maps, statistics and sensitivity analysis
  (SRC, PRCC…), with an Excel report.
- Everything the interface does can also be done from the command line
  (`python -m multall_tool --help`).

## Running from source

Requirements: Python ≥ 3.10 with numpy, scipy, matplotlib, pandas, openpyxl and PySide6
(Anaconda has them all), and the compiled Denton programs in `bin/`:

1. Build them with `fuentes_windows/compilar_windows.bat` (needs gfortran), or copy
   `meangen.exe`, `stagen.exe` and `multall.exe` from an installed copy.
2. Start the interface with `Multall Studio.bat` or `python -m multall_gui`.

Building the installer: see `empaquetado/` and [docs/DESARROLLO.md](docs/DESARROLLO.md)
(PyInstaller + Inno Setup).

## Repository layout

```
multall_gui/       desktop interface (PySide6)
multall_tool/      core package: inputs, runs, monitoring, studies, post-processing, CLI
fuentes_windows/   Denton's Fortran sources with the minimal Windows changes (see NOTICE.md)
empaquetado/       PyInstaller spec, build scripts and Inno Setup installer
docs/              user manuals (ES/EN), their source, and developer notes
ejemplos/          example projects and studies (the author's undergraduate thesis turbine
                   and a 3-stage compressor)
pruebas/           regression tests
matlab_opcional/   optional Matlab post-processing scripts
```

## Origin

Developed by Andrés Moya Rodríguez from the work of his undergraduate thesis (TFG) at
Universidad Carlos III de Madrid, to spend less time on setting up Multall and more on
analysing results. Feedback, bug reports and suggestions are welcome via Issues.

## Licence

The code in this repository is released under the [MIT licence](LICENSE).
**Multall-open (Meangen, Stagen, Multall) is the work of J. D. Denton, is not covered by
that licence and is redistributed with attribution; see [NOTICE.md](NOTICE.md).**

---

## En español

**Multall Studio** es una aplicación de escritorio y un paquete de Python que convierten el
sistema de diseño de turbomáquinas **Multall-open** de **J. D. Denton** en un flujo de
trabajo completo para estudios de diseño. Además de la interfaz, añade lo que los programas
originales no tienen: estudios paramétricos y en masa en paralelo (rejilla, listas de
diseños, hipercubo latino), off-design a partir de una solución convergida, estudios de
independencia de malla (Richardson y GCI), estadística y análisis de sensibilidad, vista
previa 1D con validación, seguimiento en vivo y vista 3D. Todo el cálculo fluido lo hacen
Meangen, Stagen y Multall de Denton.

- **Descarga:** instalador para Windows en [Releases](../../releases).
- **Manual:** [docs/Manual_Multall_Studio.pdf](docs/Manual_Multall_Studio.pdf).
- **Notas de desarrollo:** [docs/DESARROLLO.md](docs/DESARROLLO.md).
- **Cita** a Denton (2017) en cualquier trabajo que use resultados obtenidos con el
  programa; condiciones de Multall-open en [NOTICE.md](NOTICE.md).

Desarrollado por Andrés Moya Rodríguez a partir de su TFG en la Universidad Carlos III de
Madrid. Sugerencias y fallos: pestaña *Issues*.
