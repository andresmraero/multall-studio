# multall_tool

Automatización y postproceso del sistema **Meangen → Stagen → Multall** (J. D. Denton, Multall-open 20.9).
Sustituye a los ~70 scripts sueltos del TFG por un único paquete Python con configuración en JSON,
ejecución robusta, barridos en paralelo, diagnóstico de convergencia y todas las figuras del TFG.

## Estructura

```
multall_tool/        paquete
  config.py          proyecto (JSON): gas, entrada, máquina, solver, huelgo de punta, malla, ejecutables
  meangen_io.py      genera meangen.in (etapa repetida o etapas distintas)
  stage_file.py      edita stagen.dat / stage_new.dat (malla, controles, off-design, huelgo de punta)
  runner.py          ejecuta un caso (pseudo-terminal, logs sin búfer, límites de malla, parada limpia)
  preview.py         vista previa 1D (analítica o con Meangen + Stagen) y validación de entradas
  monitor.py         seguimiento en vivo de un caso (residuos, gasto, η, tiempo restante)
  jobs.py            gestor de trabajos en segundo plano (casos, continuaciones, barridos)
  post.py            figuras y exportaciones de un caso (lo usan la consola y la interfaz)
  geometry3d.py      geometría 3D de los álabes (secciones de Stagen o malla de Multall) y STL
  explore.py         estadística y sensibilidad de un barrido, figuras e informe
  results.py         lee multall.log y stage.log; estado de convergencia
  sweeps.py          barridos grid / pairs / sample / offdesign, paralelos y reanudables
  flowfield.py       lee grid_out + flow_out; promedios, pérdidas, Cp, dimensiones; exporta .vts y .mat
  plots.py           figuras de caso y de barridos
  __main__.py        línea de comandos
multall_gui/         interfaz gráfica (PySide6): Multall Studio
empaquetado/         construcción del .exe (PyInstaller) y del instalador (Inno Setup)
docs/                manual de usuario (PDF) y su fuente
ejemplos/            proyectos y barridos del TFG y un compresor de 3 etapas (proyecto_compresor_3etapas.json)
bin/                 aquí van meangen, stagen y multall.x (o .exe en Windows)
fuentes_windows/     fuentes parcheados y scripts para compilar los .exe de Windows
```

Requisitos: Python ≥ 3.10, numpy, scipy, matplotlib, pandas (y openpyxl para Excel). PyVista **no** es necesario
(el `.vts` se escribe directamente y se abre en ParaView o con `pyvista.read`).

## Uso rápido

```bash
python -m multall_tool check ejemplos/proyecto_tfg_3etapas.json     # comprueba ejecutables (20 pasos)
python -m multall_tool preview ejemplos/proyecto_tfg_3etapas.json [--exact]   # vista previa 1D y avisos
python -m multall_tool run   ejemplos/proyecto_tfg_3etapas.json             # → runs/tfg_3etapas
python -m multall_tool watch runs/tfg_3etapas                          # seguir el caso desde otra consola
python -m multall_tool post  runs/tfg_3etapas --figs --vts            # figuras + medias + ParaView
python -m multall_tool sweep ejemplos/proyecto_tfg_3etapas.json ejemplos/barrido_phi_psi.json --jobs 2   # → runs/barrido_phi_psi
python -m multall_tool plot-sweep runs/barrido_phi_psi --power 5500 6300
python -m multall_tool sweep ejemplos/proyecto_tfg_3etapas.json ejemplos/offdesign_mapa.json        # usa runs/tfg_3etapas/stage_new.dat
python -m multall_tool plot-sweep runs/offdesign_mapa
python -m multall_tool stop runs/barrido_phi_psi                      # parada limpia
python -m multall_tool sweep ... --continue-steps 2000                 # continúa los no convergidos desde flow_out
```

Desde Python:

```python
from multall_tool.config import Project
from multall_tool.runner import CaseSpec, run_case
from multall_tool.flowfield import FlowField
from multall_tool import plots

p = Project.load("ejemplos/proyecto_tfg_3etapas.json")
r = run_case(CaseSpec("diseno", p), "runs/diseno", ".")
print(r.status, r.eta_tt, r.power_kw)
ff = FlowField("runs/diseno")
fig, medias = plots.spanwise_rows(ff, "loss", ("exit",), loss_reference="row")
fig.savefig("perdidas.png")
```

## Interfaz gráfica: Multall Studio

`Multall Studio.bat` (doble clic) abre la aplicación de escritorio con el Python de Anaconda
(necesita PySide6, que Anaconda ya trae). También `python -m multall_gui [proyecto.json]`.

- **Inicio:** nuevo proyecto (plantilla del TFG), abrir, ejemplo del TFG y proyectos recientes;
  modos *Single design*, *Batch study* y *Explore*. Arriba, una barra para pasar de uno a otro.
- **Single design:** a la izquierda, todas las entradas por pestañas (Machine, Stages —iguales o
  etapa a etapa, con "ψ desde una potencia objetivo"—, Inlet & gas, Solver, Tip gap, Grid). Los campos con
  problemas se marcan en rojo/ámbar con el motivo en la ayuda emergente.
  A la derecha:
  - *Preview*: cifras clave, avisos, triángulos de velocidad, esquema meridional y tabla de filas,
    al instante mientras se edita; "Check with Meangen + Stagen" da la geometría y malla exactas.
  - *Run*: ejecutar, parar (limpio) y continuar N pasos; progreso, tiempo restante y gráficas en vivo
    de residuos, gasto y η.
  - *Results*: veredicto de convergencia, rendimientos, tabla por etapa, galería con las figuras del
    TFG (con zoom) y exportación a PNG, ParaView (.vts) y Matlab (.mat).
  - *3D*: los álabes en 3D (OpenGL, anillo completo o un sector, cubo y carcasa). Dos fuentes:
    la geometría de diseño (secciones de Stagen; no hace falta haber calculado) y la malla de
    Multall, que se puede colorear con presión, Mach relativo/absoluto, entropía o temperatura
    sobre la superficie. Exporta imagen y STL (mm) del anillo completo o del sector mostrado.
- Los proyectos nuevos guardan sus resultados en `runs/<nombre del caso>` junto al archivo del
  proyecto. Edit → Settings: carpeta de ejecutables y nº de procesos para barridos.
- **Batch study:** muchos casos a partir del diseño base (el proyecto abierto):
  - Tipos: *Grid* (todas las combinaciones; con una variable es un barrido simple), *Pairs*
    (lista de diseños concretos), *Random sample* (hipercubo latino o gaussiana, con semilla) y
    *Off-design* (parte de la solución de un caso ya calculado y cambia velocidad, P0/T0 de entrada y
    presión de salida).
  - Cualquier parámetro del formulario se puede barrer (los de etapa se aplican a todas las etapas);
    opcionalmente ψ desde una potencia objetivo, otro nº de pasos para todo el estudio (pruebas
    cortas) y nº de procesos en paralelo.
  - Antes de lanzar, la tabla muestra cada caso con la comprobación 1D (✓ / ▲ / ✖, motivo en la
    ayuda emergente), la potencia estimada y el tiempo total aproximado (se ajusta a la velocidad
    medida en este PC en cuanto hay casos calculados).
  - Durante el cálculo: estado y % de cada caso, progreso global y tiempo restante, convergencia en
    vivo del caso seleccionado. *Stop* para limpiamente; *Continue unconverged* calcula lo que falta y
    continúa N pasos desde su solución los no convergidos o parados.
  - Al relanzar un estudio con casos ya calculados pregunta si conservarlos o recalcular todo (y
    avisa si el diseño base ha cambiado desde entonces).
  - Resultados: tabla ordenable, gráfica rápida (cualquier parámetro o resultado frente a otro, una
    línea por valor de un parámetro), ventana de resultados de cada caso (las figuras del TFG),
    "Use as base design" para seguir afinando un caso en Single design, y exportación CSV / Excel.
  - Cada estudio vive en `runs/<nombre del estudio>/`: `sweep.json` (el mismo formato que usa la
    consola), `project.json` (diseño base usado), una carpeta por caso y `results.csv`. Al abrir el
    proyecto se carga el último estudio; el menú *Studies* abre los demás.
  - *Explore results* abre el estudio en la página Explore.
  - *Studies → New grid-independence study*: estudio *Pairs* con una malla más gruesa, la actual y una
    más fina del diseño base (pasos de tiempo proporcionales al refinamiento axial).
- **Explore:** análisis de los resultados de un estudio (cualquiera de `runs/`, o una carpeta con
  *Browse*):
  - Selección de casos por estado (por defecto solo convergidos y estables) y por una expresión
    (`phi > 0.38 and rpm == 5000`, `eta_tt > 0.93`; los parámetros con puntos entre comillas
    invertidas: `` `solver.ilos` == 100 ``).
  - *Data*: tabla ordenable con parámetros, rendimientos y (opcional) magnitudes por etapa y del solver;
    doble clic abre los resultados del caso; exportación CSV / Excel de la selección.
  - *Plots*: x–y con una línea por valor de un parámetro (Figs. 6.1–6.2), mapa de isolíneas con banda
    sombreada de otra magnitud, p. ej. la potencia (mapas φ–ψ, Figs. 6.3–6.4), histograma y mapa
    off-design (Fig. 7.1). Si en el mapa hay casos repetidos en el mismo (x, y) porque cambia otro
    parámetro, se promedian y se avisa: filtra ese parámetro para ver un mapa limpio. En un estudio de
    malla, *Grid convergence*: la salida frente al tamaño de celda, con la extrapolación de Richardson,
    el orden observado y el GCI de la malla fina.
  - *Statistics*: media, σ, CV, percentiles y asimetría; histogramas con la normal ajustada; matriz de
    correlación (Spearman o Pearson, en negrita si p < 0,05); matriz de dispersión.
  - *Sensitivity* de una salida (η_tt por defecto) a cada parámetro: SRC (regresión lineal
    estandarizada, con su R²), PRCC (correlación parcial de rangos), Spearman, Pearson, pendiente,
    elasticidad y efecto principal (estudios en rejilla); gráfico de barras ordenado y efectos
    principales. Si el R² del modelo lineal es bajo se avisa de que conviene mirar PRCC / Spearman.
  - *Export report…*: `runs/<estudio>/analysis/` con `analysis.xlsx` (datos, selección, descriptiva,
    correlaciones, p-valores y sensibilidad de cada salida) y las figuras en PNG. Lo mismo por consola:
    `python -m multall_tool explore runs/<estudio> [--output eta_tt] [--query "rpm == 5000"] [--all]`.

## Programa empaquetado (Windows) y manual

- `docs/Manual_Multall_Studio.pdf` (español) y `docs/Manual_Multall_Studio_EN.pdf` (inglés): manual de usuario
  (Help → User manual, F1 abre el inglés). Se regeneran los dos con `python docs/fuente_manual/build_manual.py`; el
  texto inglés está en `docs/fuente_manual/manual_en.py` (hay que mantener los dos al día). Las tablas de
  parámetros salen de `multall_gui/fields.py`.
- `empaquetado/construir.bat` (doble clic) construye el programa para Windows sin tocar el Anaconda:
  crea un entorno aislado en `_build/venv` (la primera vez descarga ≈300 MB), ejecuta PyInstaller con
  `empaquetado/multall_studio.spec`, añade `bin/*.exe`, los ejemplos y el manual, lanza la autoprueba
  del programa construido y deja en `dist/` el zip portable (`MultallStudio-<versión>-win64.zip`) y, si
  Inno Setup 6 está instalado, el instalador (`MultallStudio-<versión>-instalador.exe`, instalación por
  usuario sin permisos de administrador). Registro en `empaquetado/construir.log`.
- `empaquetado/instalador.bat` genera solo el instalador a partir del programa ya construido y lo prueba
  (instalación silenciosa en `_build/prueba_instalacion`, autoprueba y desinstalación). Busca Inno Setup 6
  en `Inno Setup 6` junto al proyecto, en Archivos de programa o en `%LOCALAPPDATA%/Programs`.
- El programa empaquetado incluye `Multall Studio.exe` (interfaz) y `multall_tool.exe` (línea de
  comandos). En él los ejemplos se copian a `Documentos/Multall Studio/ejemplos` y los registros van a
  `%LOCALAPPDATA%/Multall Studio` (Help → Open log folder).
- `Multall Studio.exe --selftest` (o `python -m multall_gui --selftest`) comprueba una instalación:
  ejecutables, vista previa, un caso corto con figuras, un barrido de 2 casos en paralelo, explorador,
  geometría 3D y OpenGL; escribe `selftest.log`.

## Geometría 3D de los álabes

`geometry3d.py` construye cada fila a partir de:

- **Las secciones de Stagen** (`stage_new.dat`): 3 secciones por fila (cubo, medio, punta) con x,
  r·θ de una cara, espesor tangencial y r; la otra cara es r·θ − espesor. Se interpola linealmente
  en span. Comparado con `grid_out`, reproduce las superficies de Multall con < 1 mm de diferencia
  (0,03 mm de media); solo difiere el borde de salida, donde Multall añade su *cusp*, y un giro
  constante de cada fila de rotor (~5–6°), que es solo su posición angular relativa.
- **La malla de Multall** (`grid_out`): caras I = 1 e I = IM entre LE y TE, como `threed_plot.m`,
  con la opción de llevar cualquier magnitud del flujo sobre la superficie.

`python -m multall_tool stl runs/caso salida.stl [--grid] [--sector] [--no-hub]` exporta el STL
(binario, en mm) para CAD o impresión 3D.

## Antes y durante el cálculo

**Vista previa y validación** (`preview.py`). `quick_preview(project)` calcula en 0,2 ms, en el radio
de diseño y con el mismo modelo que Meangen, los triángulos de velocidad, los Mach, las alturas de
álabe, la potencia y el tamaño de malla estimado. `exact_preview(project, base_dir)` ejecuta solo
Meangen y Stagen (≈ 1 s) y lee la geometría real, el nº de álabes y la malla exacta. En el caso del
TFG ambas coinciden: ángulos y Mach idénticos, alturas a < 1 mm, potencia 6,255 MW.
Las dos devuelven avisos (`Issue`: error / warning / info) con la ruta del parámetro afectado:
valores imposibles, ψ o φ fuera de rango, ángulos > 76°, Mach > 1, cubo/punta < 0,5, álabes muy
cortos, radio de cubo negativo, malla por encima de los límites del ejecutable, huelgo en filas que no
son rotores, P0 que parece estar en kPa… Con algún `error`, `preview.ok` es falso.

**Compresores.** La vista previa 1D también los calcula (el rotor es la fila 1; Vt = U(1 − R ∓ ψ/2) a la
entrada y salida del rotor, como Meangen): en el compresor de ejemplo coincide con Meangen + Stagen
(PR 2,237 frente a 2,238). Avisa además del número de de Haller (W2/W1 en el rotor, V3/V2 en el estátor)
por debajo de 0,72, del Mach relativo de entrada transónico o supersónico y de espesores o ángulos QO de
turbina. Multall escribe la potencia de un compresor con signo negativo y su relación de presiones como
`POexit/POinlet`; `pressure_ratio` es siempre > 1 en los dos tipos de máquina.

**Límites de malla.** Antes de lanzar Multall se comprueba que IM × JM × KM cabe en los arrays con los
que se compiló (`executables.max_grid`; por defecto 48 × 1200 × 64 en Windows y 64 × 2500 × 82 en Linux).
Si no cabe, el caso falla al momento con un mensaje claro (`[grid] … JM=1494 > 1200`).

**Malla** (`config.Grid`, pestaña *Grid*). Meangen escribe siempre la misma malla (IM = KM = 37; 20 / 70 / 15
intervalos axiales antes, sobre y después de cada fila; razones de expansión 1,25). `StagenFile.set_grid()` la
reescribe en `stagen.dat` antes de Stagen: nº de puntos, razones de expansión paso a paso y en el span,
agrupamiento axial en los bordes (`edge_clustering`), intervalos extra y longitud de entrada y salida. Con los
valores por defecto el fichero no cambia. Niveles predefinidos en `GRID_LEVELS` (coarse / standard / fine).
`preview.tip_gap_jump()` calcula la relación entre la celda bajo el huelgo y las del huelgo tal como hace Multall
(2,9 con KM = 37, 4 celdas y 1 % de huelgo; 1,4 con KM = 55); la validación avisa si pasa de 2 y
`suggest_km_for_tip_gap()` propone KM, razón de expansión o nº de celdas. `runner.generate_grid()` genera la malla
real (Meangen + Stagen + 1 paso de Multall, ≈5 s) para dibujarla con `plots.grid_view()`.
Estudio de independencia de malla: `config.grid_refinement_levels()` da tres mallas (÷/× ≈1,3 por dirección,
IM/KM redondeados a valores de multigrid, dentro de los límites) y `explore.grid_convergence()` aplica
Richardson y el GCI de Celik et al. (2008) con razones de refinamiento distintas; `fig_grid_convergence()` lo
dibuja. Comprobaciones: `python pruebas/prueba_malla.py --bin bin`.

**Seguimiento en vivo** (`monitor.py`). `CaseMonitor(case_dir).poll()` lee solo lo nuevo de
`stage.log` y `multall.log` y devuelve fase, paso, progreso, historial de residuos y gasto, historial
de η_tt y potencia, pasos/s y tiempo restante. En una continuación muestra también la ejecución previa.
Para que los logs se actualicen paso a paso, los programas se lanzan con `GFORTRAN_UNBUFFERED_ALL=y`
(sin esto gfortran escribe en bloques y `stage.log` se queda cientos de pasos por detrás).

**Trabajos en segundo plano** (`jobs.py`). `JobManager` lanza casos, continuaciones y barridos en
hilos, con cola (`max_running`), parada limpia, estado, progreso y tiempo restante (`job.snapshot()`),
y nunca ejecuta dos trabajos en la misma carpeta. Es la base de la interfaz gráfica.
`estimate_seconds(n_casos, pasos, celdas, procesos)` estima la duración de un barrido antes de lanzarlo.

## El proyecto (JSON)

Las rutas relativas del proyecto (`executables.folder`, `workdir`) y de los barridos (`base_stage_file`)
se interpretan respecto a la carpeta del fichero del proyecto.


Todo lo que antes estaba escrito dentro de los scripts: condiciones de entrada, rpm, gasto, número de
etapas, φ, ψ, R, radio, cuerdas, huecos, desviación, incidencia, ángulos QO, espesores, pasos del solver,
huelgo de punta y rutas de los ejecutables. `machine.stages` (lista) permite etapas distintas.
Las claves que empiezan por `_` se ignoran (sirven de comentario). Una clave mal escrita da error.

Modelo de pérdidas (`solver.ilos`): 10 = longitud de mezcla (el del TFG, por defecto en Stagen),
100 = nuevo modelo de longitud de mezcla con transición, 200 = Spalart-Allmaras. Stagen escribe
`stage_new.dat` siempre para ILOS = 10; al elegir 100 o 200 la herramienta reescribe también, como
haría Stagen, la línea de factores de Spalart-Allmaras y los límites de longitud de mezcla de cada fila
(valores por defecto de Stagen: 0,02 / 0,03 / 0,03 / 0,04, FSTURB = 1, TURBVIS_DAMP = 0,5). Un barrido
puede compararlos: `"params": {"solver.ilos": [10, 100, 200]}`.

Parámetros en barridos: alias (`phi`, `psi`, `reaction`, `radius`, `rpm`, `mass_flow`, `n_stages`,
`p0_bar`, `t0_k`) o cualquier ruta con puntos (`machine.stage.axial_chord_1`, `solver.cfl`,
`machine.stages.2.loading_coeff`, `grid.km`, `grid.n_on`).

## Barridos

| type | qué hace |
|---|---|
| `grid` | producto cartesiano de las listas de `params` |
| `pairs` | empareja las listas (mismo tamaño) |
| `sample` | `n` muestras en `ranges`, `method` = `lhs` o `gaussian` (Xu & Lou) |
| `offdesign` | parte de un `stage_new.dat` y combina `rpm_scale`, `pdown_scale`, `pt_scale`, `tt_scale` |

`psi_from_power_kw` calcula ψ en cada caso para dar esa potencia (ec. 6.1 del TFG).
Cada caso queda en su carpeta con `result.json`; `results.csv` reúne parámetros, η_tt, η_ts, η_pol,
PR, potencia, gasto, T0/P0 de entrada y salida, pasos, residuos y estado. Si se relanza el mismo
barrido, los casos ya terminados (`converged` o `stable`) no se repiten.
`fixed` asigna valores a todos los casos sin que cuenten como variables (p. ej.
`"fixed": {"solver.nsteps_max": 1500}` para un estudio de prueba corto).

## Estados de convergencia

| estado | criterio |
|---|---|
| `converged` | Multall paró antes de NSTEPS_MAX con EAVG ≤ CONLIM |
| `stable` | agotó NSTEPS_MAX, pero el gasto varía < 0,5 % en el último 10 %, ECONT < 0,01 y η_tt varía < 0,0005 en los últimos 1000 pasos |
| `not_converged` | agotó NSTEPS_MAX sin estabilizarse (gasto o η) |
| `stopped` | parado con `stop`, por timeout o con stopit |
| `failed` | fallo de un programa o sin resultados (el mensaje dice en qué paso) |

Los umbrales están en `solver` (`flow_window_frac`, `flow_tolerance`, `econt_max`,
`eta_window_steps`, `eta_tolerance`). La columna `eta_drift` del CSV da la variación de η_tt en la
ventana final: es el mejor indicador de si el resultado es fiable.

En el diseño de 3 etapas del TFG el gasto se estabiliza hacia el paso 2000, pero η_tt aún cambia en el
tercer decimal hasta el paso ~5000 (0,9285 → 0,9295 → 0,9283). Alcanzar CONLIM = 0,001 tampoco
garantiza un η asentado (el despegue convergió con η variando 0,003 en sus últimos 1000 pasos).
5000 pasos es el valor por defecto.

**Continuar casos no convergidos.** `--continue-steps N` (o `continue_steps` en `run_sweep`) continúa
desde su `flow_out` (IF_RESTART = 1) los casos `not_converged`/`stopped`, en vez de repetirlos.
Al reanudar un barrido, el estado de cada caso se reevalúa con los criterios actuales.

**Parar un barrido:** usa `python -m multall_tool stop carpeta` (o `FileFlag.set()`); matar el
proceso principal deja vivos los procesos trabajadores.

## Postproceso

`FlowField` lee `grid_out`/`flow_out` (enteros y reales de 4 u 8 bytes, autodetectados) en ~2 s.

- Distribuciones a lo largo del span con `mode='mass'` (promedio másico pitchwise, por defecto),
  `'area'` o `'point'` con un `I` concreto (los scripts de Matlab usaban I = 18).
- Coeficiente de pérdidas de entropía `loss_reference='machine'` (acumulado desde la entrada, como
  las Tablas/Figs. del TFG) o `'row'` (pérdida propia de cada fila).
- Cp superficial con referencia en la entrada de cada fila (P0 absoluta en estátores, relativa en rotores).
- Contornos álabe a álabe a cualquier span, vista meridional con cotas, secciones hub/mid/tip.
- `export_vts` (ParaView/PyVista) y `export_mat` (mismos nombres de variables que
  `multall_to_matlab_with_losses.py`, para seguir usando los .m si se quiere).

Figuras de barridos: `sweep_lines` (η frente a φ por rpm), `phi_psi_map` (con banda de potencia),
`offdesign_map` (trabajo corregido frente a velocidad corregida, isolíneas de η).

## Windows

Los ejecutables de Windows (`bin/meangen.exe`, `bin/stagen.exe`, `bin/multall.exe`) se generan desde
`fuentes_windows/`, que contiene:

- Los fuentes de Meangen 17.4, Stagen 18.1 y Multall-open 20.9 con la línea `OPEN(... FILE='/dev/tty')`
  comentada (meangen línea 61, multall línea 91). Stagen ya la tenía comentada.
- `commall-open-20.9` con límites de malla reducidos: **IM ≤ 48, JM ≤ 1200, KM ≤ 64**. El original
  (64×2500×82) reserva ≈ 5,4 GB de memoria estática, más de lo que admite un ejecutable de Windows;
  con estos límites queda en ≈ 1,5 GB. El TFG usa 37×646×37, así que hay margen para ~5 etapas.
  Si se necesita una malla mayor, se suben `ID`, `JD`, `KD` (y `MAXKI ≥ max(ID, KD)`) y se recompila.
- `compilar_windows.bat` / `preparar_y_compilar.bat`: buscan gfortran (PATH, MSYS2, Anaconda o la carpeta
  un gfortran local) y compilan con `-O2 -std=legacy -fno-automatic -static -Wl,--stack,268435456`.
  Los .exe no dependen de DLL de gfortran.

`probar_windows.bat` busca el Python de Anaconda, ejecuta `check` y el caso de diseño del TFG.
`python -m multall_tool check proyecto.json` confirma que todo funciona antes de lanzar barridos.
