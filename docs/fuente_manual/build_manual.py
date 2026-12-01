"""Genera docs/Manual_Multall_Studio.pdf (español) y docs/Manual_Multall_Studio_EN.pdf (inglés, texto en
manual_en.py), con sus HTML intermedios.

    python docs/fuente_manual/build_manual.py

Necesita Chromium con Playwright (para imprimir a PDF). Las tablas de parámetros se generan
desde multall_gui/fields.py, así que siempre coinciden con el programa.
"""
from __future__ import annotations

import html
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))

from multall_gui import __version__  # noqa: E402
from multall_gui import fields as FL  # noqa: E402


def fig(name: str, caption: str) -> str:
    return (f'<figure><img src="img/{name}.jpg" alt=""><figcaption>{caption}</figcaption></figure>')


TXT = {"es": dict(opts="Opciones", box="Casilla «{}»: usa el valor por defecto.", adv="avanzado",
                  cols=("Campo", "Unidad", "Ruta en el proyecto", "Notas")),
       "en": dict(opts="Options", box="Tick box «{}»: uses the default value.", adv="advanced",
                  cols=("Field", "Unit", "Path in the project", "Notes"))}


def field_table(fs, title: str, stage: bool = False, lang: str = "es") -> str:
    T = TXT[lang]
    rows = []
    for f in fs:
        if f.kind == "text":
            continue
        path = f.path.replace("{stage}", "machine.stage") if stage else f.path
        unit = html.escape(f.unit) if f.unit else ""
        tip = html.escape(f.tip)
        if f.kind == "choice":
            tip = (tip + " " if tip else "") + T["opts"] + ": " + ", ".join(html.escape(str(t)) for _, t in f.choices) + "."
        if f.optional:
            tip = (tip + " " if tip else "") + T["box"].format(f.optional)
        adv = f" <span class='adv'>{T['adv']}</span>" if f.advanced else ""
        rows.append(f"<tr><td>{html.escape(f.label)}{adv}</td><td>{unit}</td><td><code>{html.escape(path)}</code></td>"
                    f"<td>{tip}</td></tr>")
    head = "".join(f"<th>{c}</th>" for c in T["cols"])
    return (f"<h4>{title}</h4><table class='params'><thead><tr>{head}</tr></thead>"
            f"<tbody>{''.join(rows)}</tbody></table>")


CSS = """
@page { size: A4; margin: 18mm 16mm 18mm 16mm; }
body { font-family: 'Inter', 'Segoe UI', 'DejaVu Sans', sans-serif; font-size: 10pt; line-height: 1.45; color: #1f2328; }
h1 { font-size: 22pt; margin: 0 0 4mm; color: #1f6feb; }
h2 { font-size: 15pt; margin: 9mm 0 3mm; padding-bottom: 1.5mm; border-bottom: 1.5px solid #d1d9e0; break-after: avoid; }
h3 { font-size: 12pt; margin: 6mm 0 2mm; break-after: avoid; }
h4 { font-size: 10.5pt; margin: 4mm 0 1.5mm; break-after: avoid; }
p, li { text-align: justify; hyphens: auto; }
code { font-family: 'DejaVu Sans Mono', Consolas, monospace; font-size: 8.6pt; background: #f6f8fa; padding: 0 2px; border-radius: 3px; }
pre { font-family: 'DejaVu Sans Mono', Consolas, monospace; font-size: 8.4pt; background: #f6f8fa; border: 1px solid #d1d9e0;
      border-radius: 5px; padding: 2.5mm 3mm; white-space: pre-wrap; break-inside: avoid; }
figure { margin: 4mm 0 5mm; break-inside: avoid; text-align: center; }
figure img { max-width: 100%; max-height: 112mm; border: 1px solid #d1d9e0; border-radius: 4px; }
figcaption { font-size: 8.8pt; color: #59636e; margin-top: 1.5mm; }
table { border-collapse: collapse; width: 100%; margin: 2mm 0 4mm; font-size: 8.8pt; break-inside: auto; }
th, td { border: 1px solid #d1d9e0; padding: 1.2mm 1.8mm; vertical-align: top; text-align: left; }
th { background: #f6f8fa; }
tr { break-inside: avoid; }
table.params td:nth-child(3) { white-space: nowrap; }
.adv { font-size: 7.5pt; color: #9a6700; border: 1px solid #e6c97a; border-radius: 3px; padding: 0 3px; }
.note { border-left: 3px solid #1f6feb; background: #f1f6ff; padding: 2mm 3mm; margin: 3mm 0; break-inside: avoid; }
.warn { border-left: 3px solid #9a6700; background: #fff8e6; padding: 2mm 3mm; margin: 3mm 0; break-inside: avoid; }
.cover { height: 250mm; display: flex; flex-direction: column; justify-content: center; }
.cover .sub { font-size: 13pt; color: #59636e; margin-bottom: 10mm; }
.cover img { width: 80mm; margin-bottom: 8mm; border-radius: 4mm; }
.toc ol { columns: 2; column-gap: 10mm; }
.toc li { margin: 1mm 0; }
.page { break-before: page; }
kbd { border: 1px solid #c4ccd4; border-bottom-width: 2px; border-radius: 3px; padding: 0 3px; font-size: 8.6pt; }
"""


def build_html() -> str:
    S = []
    a = S.append
    a(f"""<div class="cover">
<img src="../../multall_gui/resources/logo.png">
<h1>Multall Studio {__version__}</h1>
<div class="sub">Manual de usuario<br>Diseño de turbomáquinas axiales con Meangen 17.4, Stagen 18.1 y Multall-open 20.9</div>
<p>Programa y paquete <code>multall_tool</code> desarrollados a partir del Trabajo Fin de Grado de Andrés Moya Rodríguez.
Los programas de cálculo Meangen, Stagen y Multall son de J. D. Denton (Whittle Laboratory, Universidad de Cambridge).</p>
</div>""")

    a("""<div class="toc page"><h2>Contenido</h2><ol>
<li>Qué es Multall Studio</li><li>Instalación y primera ejecución</li><li>Conceptos: proyectos, casos y estudios</li>
<li>La ventana principal</li><li>Single design: entradas</li><li>Single design: Preview y 3D</li>
<li>Single design: Run y Results</li><li>Batch study</li><li>Explore: estadística y sensibilidad</li>
<li>Estados de convergencia</li><li>Modelos de pérdidas</li><li>Línea de comandos</li>
<li>Ficheros de un caso y de un estudio</li><li>Límites y problemas frecuentes</li><li>Referencias de parámetros</li>
</ol></div>""")

    a("""<h2 class="page">1. Qué es Multall Studio</h2>
<p>Multall Studio es una aplicación de escritorio para diseñar y analizar turbinas (y compresores) axiales con la cadena
de programas de J. D. Denton:</p>
<ol>
<li><b>Meangen</b> hace el diseño unidimensional en el radio de diseño a partir de los coeficientes de flujo φ, de carga ψ y
de reacción R de cada etapa, la velocidad de giro, el gasto y las condiciones de entrada, y escribe <code>stagen.dat</code>.</li>
<li><b>Stagen</b> genera la geometría 3D de los álabes y la malla, y escribe la entrada de Multall (<code>stage_new.dat</code>).</li>
<li><b>Multall-open</b> resuelve el flujo 3D viscoso estacionario (Navier-Stokes promediadas, con planos de mezcla entre filas)
y da los rendimientos, la potencia, la relación de presiones y el campo fluido completo.</li>
</ol>
<p>El programa prepara las entradas, lanza los tres programas, sigue la convergencia en vivo, comprueba si la solución es
fiable y presenta los resultados con las figuras del TFG. Además permite estudios de muchos casos (barridos, mapas φ–ψ,
muestreos aleatorios y mapas off-design) y su análisis estadístico.</p>
<p>Tiene tres modos de trabajo, a los que se accede desde la pantalla de inicio o desde la barra superior:</p>
<table><tr><th>Modo</th><th>Para qué sirve</th></tr>
<tr><td><b>Single design</b></td><td>Un diseño: entradas con vista previa 1D instantánea y comprobaciones, geometría 3D,
cálculo con Multall en vivo y postproceso.</td></tr>
<tr><td><b>Batch study</b></td><td>Muchos casos a partir de un diseño base, calculados en paralelo.</td></tr>
<tr><td><b>Explore</b></td><td>Tabla, gráficas, estadística y sensibilidad de los resultados de un estudio.</td></tr></table>
<p>Todo lo que hace la interfaz se puede hacer también desde la línea de comandos (capítulo 12), con el mismo paquete
<code>multall_tool</code>.</p>""")

    a("""<h2>2. Instalación y primera ejecución</h2>
<h3>2.1 Con el instalador</h3>
<p>Ejecuta <code>MultallStudio-<i>versión</i>-instalador.exe</code>. No necesita permisos de administrador: se instala para tu
usuario en <code>%LOCALAPPDATA%\\Programs\\Multall Studio</code>, crea el acceso en el menú Inicio (y en el escritorio si lo
marcas), con accesos también a los manuales en español e inglés, y se desinstala desde <i>Configuración → Aplicaciones</i>.
No hace falta tener Python ni Anaconda. Al desinstalar se conservan tus proyectos y resultados de
<code>Documentos\\Multall Studio</code>.</p>
<h3>2.2 Versión portable (zip)</h3>
<p>Descomprime <code>MultallStudio-<i>versión</i>-win64.zip</code> en cualquier carpeta en la que puedas escribir y abre
<code>Multall Studio.exe</code>. La carpeta contiene:</p>
<table><tr><th>Elemento</th><th>Contenido</th></tr>
<tr><td><code>Multall Studio.exe</code></td><td>La aplicación.</td></tr>
<tr><td><code>multall_tool.exe</code></td><td>La línea de comandos (capítulo 12).</td></tr>
<tr><td><code>bin\\</code></td><td><code>meangen.exe</code>, <code>stagen.exe</code> y <code>multall.exe</code> compilados para Windows.</td></tr>
<tr><td><code>ejemplos\\</code></td><td>El proyecto del TFG (turbina de 3 etapas), un compresor de 3 etapas y barridos de ejemplo.</td></tr>
<tr><td><code>docs\\</code></td><td>Este manual (en español y en inglés).</td></tr>
<tr><td><code>_internal\\</code></td><td>Python y las bibliotecas (Qt, NumPy, SciPy, Matplotlib, pandas). No hay que tocarla.</td></tr></table>
<h3>2.3 Desde el código fuente</h3>
<p>Con Anaconda (Python ≥ 3.10 con PySide6, NumPy, SciPy, Matplotlib, pandas y openpyxl) basta con abrir
<code>Multall Studio.bat</code> en la carpeta del proyecto, o ejecutar <code>python -m multall_gui</code>.
<code>Multall Studio (consola).bat</code> abre lo mismo mostrando los mensajes, útil si algo falla al arrancar.</p>
<h3>2.4 Primera ejecución y comprobación</h3>
<p>Al abrir el ejemplo del TFG desde la versión instalada, los ejemplos se copian a
<code>Documentos\\Multall Studio\\ejemplos</code> y sus resultados se guardan ahí, no en la carpeta del programa.
Para comprobar que todo funciona en un ordenador nuevo, ejecuta <code>Multall Studio.exe --selftest</code>: en 1–3 minutos
lanza los tres programas, un caso corto con sus figuras, un barrido de dos casos en paralelo, el explorador y la vista 3D, y
escribe el resultado en <code>selftest.log</code> (en la carpeta de registros; <i>Help → Open log folder</i>).</p>
<div class="note"><b>Ajustes</b> (<i>Edit → Settings</i>): la carpeta de los ejecutables (por defecto la carpeta <code>bin</code>
del programa) y el número de casos en paralelo por defecto para los estudios.</div>
<div class="note"><b>Registros.</b> Los mensajes y errores del programa se guardan en <code>multall_studio.log</code>, en
<code>%LOCALAPPDATA%\\Multall Studio</code> (<i>Help → Open log folder</i>). Si aparece un error inesperado, el programa lo muestra y
sigue funcionando; el detalle queda en ese fichero.</div>""")

    a("""<h2>3. Conceptos: proyectos, casos y estudios</h2>
<ul>
<li><b>Proyecto</b>: un fichero <code>.json</code> con todas las entradas de un diseño (máquina, etapas, entrada y gas, solver,
huelgo de punta y carpeta de ejecutables). Se crea con <i>File → New project</i>, que pregunta si partir de la turbina del TFG o del compresor de ejemplo, y se guarda con
<i>File → Save</i> (en la versión instalada se propone la carpeta <code>Documentos\\Multall Studio</code>). Los cambios sin
guardar se marcan con un asterisco en el título.</li>
<li><b>Carpeta de resultados</b> (<code>workdir</code>): por defecto <code>runs</code>, junto al fichero del proyecto.</li>
<li><b>Caso</b>: un cálculo Meangen → Stagen → Multall. Se guarda en <code>runs/&lt;nombre del caso&gt;/</code>. Si se vuelve a
calcular un caso con el mismo nombre, se borran antes los resultados anteriores.</li>
<li><b>Estudio</b>: un conjunto de casos a partir del diseño base, en <code>runs/&lt;nombre del estudio&gt;/</code>, con una
carpeta por caso, la definición (<code>sweep.json</code>), el diseño base usado (<code>project.json</code>) y la tabla de
resultados (<code>results.csv</code>).</li>
</ul>""")

    a("""<h2>4. La ventana principal</h2>"""
      + fig("home", "Pantalla de inicio: los tres modos, nuevo proyecto, abrir, ejemplo del TFG y proyectos recientes.") +
      """<p>La barra superior (<i>Home · Single design · Batch study · Explore</i>) cambia de modo en cualquier momento; los tres modos
trabajan sobre el mismo proyecto abierto. Menús:</p>
<table><tr><th>Menú</th><th>Opciones</th></tr>
<tr><td>File</td><td>Home, New project, Open…, Save, Save as…, Quit.</td></tr>
<tr><td>Edit</td><td>Settings… (ejecutables y procesos en paralelo).</td></tr>
<tr><td>Help</td><td>Manual de usuario en inglés (<kbd>F1</kbd>) y en español (este documento), Open README, Open log folder,
About.</td></tr></table>""")

    a("""<h2 class="page">5. Single design: entradas</h2>
<p>A la izquierda están todas las entradas, por pestañas: <i>Machine</i>, <i>Stages</i>, <i>Inlet &amp; gas</i>, <i>Solver</i> y
<i>Tip gap</i> y <i>Grid</i>. Cada cambio se valida al momento: los campos con problemas se marcan en rojo (error, impide calcular) o en ámbar
(aviso) y el motivo aparece al pasar el ratón y en la pestaña <i>Preview</i>; un doble clic en un aviso lleva al campo.</p>"""
      + fig("single_stages", "Pestaña Stages: etapas iguales o etapa a etapa; «Set ψ» calcula ψ para una potencia objetivo.") +
      """<ul>
<li><b>Stages</b>: con la casilla <i>All stages identical</i> marcada todas las etapas usan los mismos valores (etapa repetida,
como en el TFG); desmarcada, cada etapa tiene su pestaña con sus valores. <i>Set ψ</i> calcula el coeficiente de carga que da una
potencia objetivo (ψ = P / (ṁ U² N), ec. 6.1 del TFG); con etapas distintas multiplica todos los ψ por el mismo factor y conserva
el reparto entre etapas. Los campos marcados como <i>avanzados</i> se despliegan con <i>Advanced</i>.
<b>Ojo con φ en etapas distintas</b>: Meangen fija la velocidad axial con la etapa 1 y la mantiene en todas, así que el φ de las
etapas siguientes solo cambia los ángulos de sus álabes, no el flujo (la etapa trabajaría fuera de su incidencia de diseño). El
programa avisa y dice qué φ usar; para cambiar la velocidad axial se cambia φ de la etapa 1, y para cambiar φ de una etapa, su
radio.</li>
<li><b>Inlet &amp; gas</b>: P0 y T0 de entrada, R y γ del gas, y el espesor de las secciones de los álabes.</li>
<li><b>Solver</b>: pasos máximos, límite de convergencia, CFL, modelo de pérdidas y límite de tiempo, más los criterios con los que
se decide si un caso no convergido es aceptable (capítulo 10).</li>
<li><b>Tip gap</b>: huelgo de punta en los rotores (fracción del span en el borde de ataque y de salida y número de puntos de malla
dentro del huelgo).</li>
<li><b>Grid</b>: la malla de cálculo (apartado 5.2).</li>
</ul>
<p>Las tablas completas de parámetros, con su ruta en el fichero del proyecto, están en el capítulo 15.</p>
<h3>5.1 Turbina o compresor</h3>
<p>El tipo de máquina se elige en <i>Machine → Machine type</i>. Al cambiarlo, el programa ofrece cargar los valores típicos del otro
tipo, porque el resto de entradas siguen siendo las de la máquina anterior y no sirven (un ψ de turbina es 3–4 veces el de un
compresor). Se conservan el nombre del caso, el solver y el huelgo de punta. Diferencias principales:</p>
<table><tr><th></th><th>Turbina (TFG)</th><th>Compresor (ejemplo)</th></tr>
<tr><td>Primera fila</td><td>Estátor</td><td>Rotor (las filas 1, 3, 5… son rotores)</td></tr>
<tr><td>φ, ψ, R</td><td>0,40 · 1,20 · 0,50 (ψ habitual 0,8–3)</td><td>0,55 · 0,35 · 0,60 (ψ habitual 0,2–0,6)</td></tr>
<tr><td>Entrada</td><td>3,553 bar, 1190,8 K, γ 1,33</td><td>1,013 bar, 288,15 K, aire (γ 1,4)</td></tr>
<tr><td>Espesor máximo / cuerda</td><td>0,30</td><td>0,075 (valor de Meangen para rotores de compresor)</td></tr>
<tr><td>Ángulos QO (LE/TE fila 1, fila 2)</td><td>92 / 88 / 88 / 92</td><td>88 / 92 / 92 / 88</td></tr>
<tr><td>Desviación</td><td>1°</td><td>5°</td></tr></table>
<p>En un compresor el límite de carga lo marca la difusión: la vista previa calcula el <b>número de de Haller</b> de cada fila
(W2/W1 en el rotor, V3/V2 en el estátor) y avisa si baja de 0,72, cuando es probable que el flujo se desprenda; se corrige bajando
ψ o subiendo φ. También avisa si el Mach relativo de entrada al rotor es transónico (&gt; 0,85) o supersónico.</p>""")
    a(fig("compressor_preview", "Compresor de ejemplo (New project → Compressor): vista previa 1D con la potencia absorbida, la "
                                "relación de presiones y el Mach relativo de entrada al rotor; el rotor es la primera fila."))

    a("""<h3>5.2 Malla (Grid)</h3>
<p>Meangen escribe siempre la misma malla: 37 puntos de paso a paso (IM), 37 de cubo a carcasa (KM) y, en cada fila, 20 intervalos
axiales aguas arriba, 70 sobre el álabe y 15 aguas abajo; para tres etapas son 37 × 646 × 37 = 0,88 millones de puntos. La pestaña
<i>Grid</i> permite cambiarla: el programa reescribe esos valores en <code>stagen.dat</code> después de Meangen y antes de Stagen, así
que la geometría no cambia, solo cómo se discretiza. Con los valores por defecto el fichero queda idéntico al de Meangen.</p>"""
      + fig("single_grid", "Pestaña Grid con la malla estándar y un huelgo del 1 % del span: el resumen avisa de que la celda bajo el "
                           "huelgo es 2,9 veces la del huelgo y propone KM = 55.") +
      """<ul>
<li><b>Grid level</b>: <i>Coarse</i> (28 × 28, ≈0,4 veces los puntos; para pruebas rápidas), <i>Standard</i> (la de Meangen y el TFG)
y <i>Fine</i> (46 × 55 y 1,5 veces los intervalos axiales; ≈2,75 veces los puntos). Al tocar cualquier número la malla pasa a
<i>Custom</i>.</li>
<li><b>Puntos e intervalos</b>: IM, KM y los intervalos axiales de cada fila. El multigrid de Multall trabaja mejor con IM y KM de 19,
28, 37, 46, 55 o 64 (el programa lo indica si no).</li>
<li><b>Clustering at LE and TE</b>: 1 es el reparto axial de Meangen sobre el álabe (más fino en los bordes); 0, uniforme a lo largo
de la cuerda; más de 1, todavía más fino en los bordes de ataque y de salida.</li>
<li><b>Spacing and extent</b> (avanzado): razones de expansión paso a paso y en el span (Denton recomienda no pasar de 1,3; una razón
menor da celdas más finas junto a las paredes), relación máxima entre celdas, intervalos extra a la entrada y salida de la máquina y
longitud de los conductos de entrada y salida (en cuerdas axiales).</li>
</ul>
<p>El recuadro <i>Resulting grid</i> muestra el tamaño frente al límite del Multall incluido (48 × 1200 × 64), los puntos respecto a la
malla estándar y el tiempo por caso estimado: el tiempo crece en proporción al número de puntos (la memoria no cambia, ≈1 GB por
caso). Si la malla no cabe, la vista previa da un error y el caso no se lanza.</p>
<p><b>Malla y huelgo de punta.</b> Multall mete el huelgo en las últimas celdas del span: <i>n</i> celdas iguales (las de la pestaña
<i>Tip gap</i>) y reescala el resto. Con una malla gruesa y un huelgo pequeño, la celda de justo debajo del huelgo es mucho mayor que
las del huelgo (2,9 veces con KM = 37, 4 celdas y un huelgo del 1 %; 5,9 veces con un huelgo del 0,5 %), y ese salto degrada el flujo de
fuga; por eso con la malla de Meangen había que modelar huelgos mayores que los reales. El programa calcula ese salto, avisa si pasa de
2 (o baja de 0,5) y propone la solución más barata que lo deja por debajo de ≈1,6: subir KM (con KM = 55 el ejemplo anterior queda en
1,4), reducir la razón de expansión en el span o usar menos celdas en el huelgo. Así se puede usar el huelgo real del diseño.</p>
<p><b>Show grid…</b> genera la malla de verdad (Meangen, Stagen y un paso de Multall, unos segundos) y la dibuja: el canal de una fila
en una sección (cubo, media o punta) con las superficies del álabe, la altura de las celdas en el span en el borde de ataque de la fila
(las del huelgo en naranja, con el salto) y la malla meridional de toda la máquina. <i>Reset to Meangen's grid</i> vuelve a la malla
original. Los estudios off-design conservan la malla del caso de diseño del que parten.</p>"""
      + fig("grid_preview", "Show grid…: canal del rotor 1 a media altura, celdas en el span con el huelgo del 1 % resuelto con "
                            "KM = 55 (salto 1,4) y malla meridional de las tres etapas."))

    a("""<h2>6. Single design: Preview y 3D</h2>
<h3>6.1 Preview</h3>"""
      + fig("single_preview", "Preview: estimación 1D instantánea (potencia, relación de presiones, T0 de salida, U, Mach, malla), "
                              "avisos y triángulos de velocidades por etapa.") +
      """<p>Mientras se editan las entradas se recalcula al instante un modelo 1D en el radio de diseño (el mismo que usa Meangen):
potencia, relación de presiones total a total, temperatura total de salida, velocidad de arrastre, Mach máximo, tamaño de malla
estimado y los avisos (ángulos o Mach muy altos, relación cubo/punta baja, álabes muy cortos, malla que no cabe en Multall…). Debajo:
triángulos de velocidades de cada etapa, esquema meridional y tabla por fila. En compresores el indicador de Mach muestra el Mach
relativo de entrada al rotor y la tabla añade el número de de Haller (apartado 5.1).</p>
<p><b>Check with Meangen + Stagen</b> ejecuta solo Meangen y Stagen (≈1 s): da la geometría real, el número de álabes y el
tamaño exacto de la malla.</p>
<h3>6.2 3D</h3>"""
      + fig("view3d_design", "Vista 3D de la geometría de diseño (secciones de Stagen): anillo completo, estátores en naranja y rotores en azul.") +
      """<p>Dos fuentes: la <b>geometría de diseño</b> (Meangen + Stagen, no hace falta haber calculado) y la <b>malla de Multall</b>
de un caso calculado, que puede colorearse con presión estática, Mach relativo o absoluto, entropía o temperatura sobre la superficie
de los álabes. Se puede ver el anillo completo o un sector, con o sin cubo y carcasa.</p>
<p>Ratón: arrastre izquierdo gira, arrastre derecho desplaza, rueda acerca, doble clic encuadra. Botones <i>Iso</i>, <i>Side</i>,
<i>Axial</i> y <i>Close-up</i>. <i>Save image…</i> guarda la vista y <i>Export STL…</i> la geometría en milímetros (anillo completo o
el sector mostrado) para CAD o impresión 3D.</p>"""
      + fig("view3d_grid", "Malla de Multall coloreada con la presión estática.") +
      """<div class="note">La vista usa OpenGL. Si el ordenador no lo ofrece, se muestra una vista equivalente más sencilla
dibujada con Matplotlib.</div>""")

    a("""<h2 class="page">7. Single design: Run y Results</h2>
<h3>7.1 Run</h3>"""
      + fig("single_run", "Run: progreso, paso, velocidad, tiempo restante, residuo medio, gasto y η, con las gráficas en vivo.") +
      """<ul>
<li><b>Run case</b> lanza Meangen → Stagen → Multall con las entradas actuales. Si el caso ya tiene resultados, pide confirmación
para sobrescribirlos.</li>
<li>Durante el cálculo se ven la fase, el paso, los pasos por segundo, el tiempo restante, el residuo medio EAVG, el gasto y η_tt,
y tres gráficas: residuos (EAVG, ECONT, EMAX y CONLIM), gasto y η_tt (Multall lo escribe cada ≈200 pasos). El formulario queda
bloqueado mientras se calcula.</li>
<li><b>Stop</b> para limpiamente: Multall escribe sus resultados en el paso en que está.</li>
<li><b>Continue</b> sigue N pasos más desde la última solución (<code>flow_out</code>); se puede repetir: la gráfica muestra todas
las ejecuciones seguidas y los pasos se cuentan en total.</li>
</ul>
<p>Al terminar aparece el veredicto de convergencia (capítulo 10) y se pasa a <i>Results</i>.</p>
<h3>7.2 Results</h3>"""
      + fig("single_results", "Results: veredicto, rendimientos, tabla por etapa y galería de figuras (aquí, Mach relativo a mitad de span).") +
      """<p>Rendimientos total a total, total a estático y politrópico, relación de presiones, potencia, gasto, T0 de salida y pasos;
tabla por etapa (η, trabajo y reacción) y las figuras del TFG (13 con tres etapas; con menos, una figura de Cp menos): convergencia, vista meridional con cotas, secciones de álabes,
pérdidas acumuladas y por fila, Mach y ángulos en el span, Cp en la superficie de los álabes, Mach relativo y absoluto a mitad de
span, P0 relativa cerca del cubo y de la punta. Las figuras tienen zoom y desplazamiento (barra superior). Si el gasto calculado se
aleja más de un 5 % del de diseño se resalta: la máquina no está funcionando en su punto de diseño.</p>
<p>Exportaciones: <i>Save PNGs</i> (todas las figuras en <code>figs/</code> y los promedios en <code>medias.json</code>),
<i>ParaView .vts</i> (campo 3D completo) y <i>Matlab .mat</i> (compatible con los scripts de Matlab del TFG).</p>""")

    a("""<h2 class="page">8. Batch study</h2>"""
      + fig("batch_running", "Batch study durante el cálculo: definición a la izquierda; casos, progreso y convergencia del caso seleccionado a la derecha.") +
      """<h3>8.1 Definir el estudio</h3>
<p>Todos los casos parten del <b>diseño base</b> (el proyecto abierto, editable con <i>Edit base design</i>) y solo cambian las
variables del estudio. Tipos:</p>
<table><tr><th>Tipo</th><th>Casos</th></tr>
<tr><td>Grid — every combination</td><td>Todas las combinaciones de los valores de cada variable (5 valores de φ × 5 de ψ = 25 casos).
Con una sola variable es un barrido simple.</td></tr>
<tr><td>Pairs</td><td>El caso <i>i</i> toma el valor <i>i</i> de cada variable (todas las listas con la misma longitud): una lista de
diseños concretos.</td></tr>
<tr><td>Random sample</td><td>N diseños aleatorios dentro de los rangos, para estudios estadísticos: hipercubo latino (cobertura
uniforme) o gaussiana centrada en el rango (±3σ = rango). La semilla hace el muestreo repetible.</td></tr>
<tr><td>Off-design</td><td>Parte de la solución de un caso ya calculado (su <code>stage_new.dat</code>) y cambia velocidad, P0 y T0 de
entrada y presión de salida, como factores sobre el punto de diseño (1 = diseño). No vuelve a ejecutar Meangen ni Stagen.</td></tr></table>
<p>Cada variable se define con <i>from / to / points</i> (valores equiespaciados) o escribiendo la lista de valores. Se puede barrer
cualquier parámetro del formulario; los de etapa se aplican a todas las etapas (si el diseño base tiene etapas distintas, el
programa avisa de que cada caso tendrá el mismo valor en todas). Opciones: ψ calculado para una potencia objetivo,
otro número de pasos para todos los casos (útil para estudios de prueba cortos) y el número de procesos en paralelo (cada Multall
usa un núcleo y ≈1 GB de memoria).</p>
<p><b>Estudio de independencia de malla.</b> <i>Studies → New grid-independence study</i> crea un estudio <i>Pairs</i> con tres
mallas del diseño base: una más gruesa, la actual y una más fina, con todos los números de puntos divididos o multiplicados por ≈1,3
(IM y KM redondeados a valores buenos para el multigrid y dentro de los límites). Los pasos de tiempo crecen con el refinamiento axial,
porque una malla más fina necesita más pasos para converger. Al terminar, <i>Explore → Plots → Grid convergence</i> da el resultado
en una malla infinitamente fina y el error de la malla (apartado 9.2). Cualquier parámetro de la malla se puede barrer también en un
estudio normal.</p>
<p>Antes de lanzar, la tabla muestra cada caso con la comprobación 1D (✓ correcto, ▲ avisos, ✖ errores; el motivo, al pasar el ratón),
la potencia estimada y el tiempo total aproximado, que se ajusta a la velocidad medida en el ordenador en cuanto hay casos calculados.</p>
<h3>8.2 Calcular</h3>
<ul>
<li><b>Run study</b>. Si el estudio ya tiene casos calculados, pregunta si conservarlos y calcular solo el resto (los fallidos se
vuelven a calcular), o recalcular todo
(y avisa si el diseño base ha cambiado desde entonces).</li>
<li>Durante el cálculo: estado y porcentaje de cada caso, casos terminados por estado, tiempo transcurrido y restante, y la
convergencia en vivo del caso seleccionado.</li>
<li><b>Stop</b> para limpiamente los casos en marcha; los terminados se conservan.</li>
<li><b>Continue unconverged</b> calcula lo que falta y continúa N pasos, desde su solución, los casos no convergidos o parados.</li>
</ul>"""
      + fig("batch_done", "Estudio terminado: tabla de casos con sus resultados y gráfica rápida de η_tt frente a φ, una línea por valor de ψ.") +
      """<h3>8.3 Resultados</h3>
<p>Tabla ordenable con parámetros y resultados de cada caso; gráfica rápida (cualquier parámetro o resultado frente a otro, con una
línea por valor de un parámetro); <i>Case results…</i> abre los resultados completos de un caso (las mismas figuras que en Single
design); <i>Use as base design</i> copia las entradas del caso al diseño base para seguir afinándolo en Single design; exportación a
CSV y Excel. <i>Explore results</i> abre el estudio en el modo Explore. Al abrir el proyecto se carga su último estudio; el menú
<i>Studies</i> abre los demás o empieza uno nuevo.</p>""")

    a("""<h2 class="page">9. Explore: estadística y sensibilidad</h2>
<p>Analiza un estudio del proyecto (o cualquier carpeta de estudio con <i>Browse…</i>). <i>Reload</i> vuelve a leer los resultados de
un estudio que todavía se está calculando.</p>
<h3>9.1 Selección de casos</h3>
<p>Por estado (por defecto, solo convergidos y estables) y con una expresión de filtro sobre los nombres de las columnas (pásalos
el ratón por la cabecera de la tabla para verlos): <code>phi &gt; 0.38 and rpm == 5000</code>, <code>eta_tt &gt; 0.93</code>. Los
parámetros con puntos van entre comillas invertidas: <code>`solver.ilos` == 100</code>. Todo lo demás se calcula sobre los casos
seleccionados. Si no queda ningún caso seleccionado (por ejemplo, porque ninguno ha convergido), un aviso indica qué estados tiene
el estudio y qué marcar.</p>"""
      + fig("explore_data", "Data: un estudio real de 6 casos (φ × ψ) con su estado y resultados.") +
      """<h3>9.2 Pestañas</h3>
<table><tr><th>Pestaña</th><th>Contenido</th></tr>
<tr><td>Data</td><td>Tabla ordenable (opcionalmente con las magnitudes por etapa y del solver); doble clic abre los resultados del
caso; exportación de la selección a CSV o Excel.</td></tr>
<tr><td>Plots</td><td>x–y con una línea por valor de un parámetro (Figs. 6.1–6.2 del TFG); mapa de isolíneas con una banda rayada
donde otra magnitud está en un rango, p. ej. la potencia (mapas φ–ψ, Figs. 6.3–6.4); histograma; mapa off-design (Fig. 7.1). Si en el
mapa hay casos en el mismo punto (x, y) porque cambia otro parámetro, se promedian y se avisa: filtra ese parámetro para ver un mapa
limpio. El mapa de isolíneas usa los casos seleccionados; los no convergidos que incluyas aparecen rodeados en rojo.
En un estudio de malla, <i>Grid convergence</i> (apartado 9.4).</td></tr>
<tr><td>Statistics</td><td>Media, desviación típica σ, coeficiente de variación, percentiles 5–25–50–75–95 y asimetría; histogramas con
la normal ajustada; matriz de correlación (Spearman o Pearson, en negrita si p &lt; 0,05); matriz de dispersión.</td></tr>
<tr><td>Sensitivity</td><td>Influencia de cada parámetro en una salida (η_tt por defecto): tabla, gráfico de barras ordenado y
efectos principales.</td></tr></table>"""
      + fig("explore_stats", "Statistics: estadística descriptiva e histogramas de las salidas de los casos seleccionados.") +
      """<h3>9.3 Medidas de sensibilidad</h3>
<table><tr><th>Medida</th><th>Significado</th></tr>
<tr><td>Pearson r, Spearman ρ</td><td>Correlación lineal y de rangos (monótona) de la salida con cada entrada por separado, con su
p-valor (p &lt; 0,05: relación significativa).</td></tr>
<tr><td>SRC</td><td>Coeficiente de regresión estandarizado: cambio de la salida, en desviaciones típicas, por cada desviación típica de
la entrada, con las demás entradas fijas (regresión lineal múltiple). Válido si el R² del modelo es alto.</td></tr>
<tr><td>PRCC</td><td>Correlación parcial de rangos: la misma idea sobre rangos, descontando las demás entradas; capta cualquier efecto
monótono, aunque no sea lineal.</td></tr>
<tr><td>Pendiente</td><td>Unidades de salida por unidad de entrada (regresión múltiple).</td></tr>
<tr><td>Elasticidad</td><td>Cambio porcentual de la salida por 1 % de cambio de la entrada, en la media.</td></tr>
<tr><td>Efecto principal</td><td>En estudios en rejilla: diferencia entre la mayor y la menor media de la salida en los niveles de la
entrada.</td></tr></table>
<div class="warn">Si el R² del modelo lineal es bajo (&lt; 0,5) el programa lo avisa: los efectos no son lineales o dependen unos de
otros, y conviene fiarse más de PRCC / Spearman y mirar la gráfica de efectos principales. Con pocos casos (SRC y PRCC necesitan más
casos que entradas + 1) las medidas son poco fiables.</div>"""
      + fig("explore_sens", "Sensitivity de η_tt en el estudio de los tres modelos de pérdidas (ILOS = 10, 100, 200).") +
      """<p><b>Export report…</b> escribe en <code>runs/&lt;estudio&gt;/analysis/</code> un libro Excel (datos, selección, estadística
descriptiva, correlaciones con sus p-valores y sensibilidad de cada salida) y las figuras en PNG; la barra de estado indica dónde y
se abre la carpeta.</p>
<h3>9.4 Convergencia de malla</h3>
<p>En un estudio donde cambia la malla, <i>Plots → Grid convergence</i> dibuja la salida elegida (η_tt por defecto) frente al tamaño
de celda relativo h/h<sub>fina</sub> = (N<sub>fina</sub>/N)<sup>1/3</sup>, donde N es el número de puntos y h = 0 es una malla
infinitamente fina. Con tres mallas (los casos seleccionados; los no convergidos que marques aparecen huecos) aplica el procedimiento de Celik et al. (2008, <i>J. Fluids Eng.</i> 130, 078001): orden de convergencia observado
<i>p</i>, valor extrapolado de Richardson y <b>índice de convergencia de malla</b> GCI = 1,25·|ε|/(r<sup>p</sup> − 1), la banda de
error estimada de la malla fina (y de la intermedia). La comprobación asintótica GCI<sub>23</sub>/(r<sup>p</sup>·GCI<sub>12</sub>)
cercana a 1 indica que las mallas están en el rango asintótico. Si la convergencia es oscilatoria o el orden sale muy lejos de 2 se
avisa, porque la extrapolación es menos fiable. Con solo dos mallas se da su diferencia relativa. Como orientación, un GCI de unas
décimas de punto en η indica que la malla es suficiente. <i>Export report…</i> añade la tabla y la figura.</p>"""
      + fig("explore_gridconv", "Convergencia de malla del caso del TFG (28 × 482 × 28, 37 × 646 × 37 y 46 × 964 × 55): el gasto "
                                "converge con orden 2,1 hacia 14,26 kg/s; la malla estándar da 14,81 kg/s (+3,9 %).") +
      """<p>En el caso del TFG (3 etapas, sin huelgo) la relación de presiones apenas cambia con la malla (0,3 %), pero el gasto y la
potencia bajan al refinar: 15,26 → 14,81 → 14,53 kg/s y 6,50 → 6,31 → 6,17 MW, con orden ≈2 y comprobación asintótica 0,98. La malla
estándar sobrestima el gasto ≈4 % y la potencia ≈6 % respecto al valor extrapolado; η_tt cambia menos (0,9284, 0,9282 y 0,9250), pero
no de forma ordenada. Conviene comprobarlo en cada diseño nuevo, sobre todo si se compara con un gasto o una potencia objetivo.</p>""")

    a("""<h2 class="page">10. Estados de convergencia</h2>
<p>Multall se detiene por sí solo cuando el residuo medio EAVG baja de CONLIM. Si llega antes al número máximo de pasos, el programa
examina el historial para decidir si la solución es utilizable:</p>
<table><tr><th>Estado</th><th>Criterio</th><th>¿Usar el resultado?</th></tr>
<tr><td><b>converged</b></td><td>EAVG ≤ CONLIM antes del máximo de pasos.</td><td>Sí.</td></tr>
<tr><td><b>stable</b></td><td>Máximo de pasos sin CONLIM, pero en el último 10 % del historial el gasto varía menos de un 0,5 %, el error
de continuidad ECONT es menor del 1 % y η_tt cambia menos de 0,0005 en los últimos 1000 pasos.</td><td>Sí (es lo habitual en el caso
del TFG, cuyo EAVG se estanca en ≈1·10⁻³).</td></tr>
<tr><td><b>not_converged</b></td><td>Máximo de pasos y alguno de los criterios anteriores no se cumple.</td><td>Con cautela; mejor
continuar más pasos.</td></tr>
<tr><td><b>stopped</b></td><td>Parado por el usuario o por el límite de tiempo.</td><td>No; continuar.</td></tr>
<tr><td><b>failed</b></td><td>Error de Meangen, Stagen o Multall, malla demasiado grande o residuos no finitos.</td><td>No; ver el
mensaje.</td></tr></table>
<p>Las tolerancias se cambian en <i>Solver → Advanced</i>. Los resultados se vuelven a evaluar con los criterios actuales al
abrirlos.</p>""")

    a("""<h2>11. Modelos de pérdidas</h2>
<p>Campo <i>Loss model</i> de la pestaña <i>Solver</i> (parámetro ILOS de Multall):</p>
<table><tr><th>ILOS</th><th>Modelo</th></tr>
<tr><td>10</td><td>Longitud de mezcla original (el del TFG y el que escribe Stagen por defecto).</td></tr>
<tr><td>100</td><td>Nuevo modelo de longitud de mezcla, con transición.</td></tr>
<tr><td>200</td><td>Spalart-Allmaras (una ecuación de transporte de viscosidad turbulenta).</td></tr></table>
<p>Al elegir 100 o 200 el programa reescribe también, como haría Stagen, los datos del fichero de entrada de Multall que dependen del
modelo (límites de longitud de mezcla de cada fila y factores de Spalart-Allmaras). Como referencia, en el caso de diseño del TFG
(5000 pasos) se obtuvo η_tt = 0,9283 con ILOS = 10, 0,9328 con 100 y 0,9340 con 200; Spalart-Allmaras tardó ≈18 % más.</p>""")

    a("""<h2 class="page">12. Línea de comandos</h2>
<p>Con la versión instalada: <code>multall_tool.exe</code> en la carpeta del programa. Desde el código fuente:
<code>python -m multall_tool</code>. Órdenes:</p>
<pre>multall_tool new proyecto.json [--compressor]      crea un proyecto de ejemplo (TFG o compresor, 3 etapas)
multall_tool check proyecto.json                   comprueba los ejecutables con un caso de 20 pasos
multall_tool preview proyecto.json [--exact]       vista previa 1D y validación (exacta = Meangen + Stagen)
multall_tool run proyecto.json [--out runs/caso]   calcula un caso
multall_tool watch runs/caso                       sigue un caso en marcha
multall_tool sweep proyecto.json barrido.json [--out runs/barrido] [--jobs 2]
multall_tool stop runs/barrido|runs/caso           para limpiamente
multall_tool post runs/caso [--figs] [--vts] [--mat]
multall_tool explore runs/barrido [--output eta_tt] [--query "rpm == 5000"] [--all]
multall_tool plot-sweep runs/barrido [--power 5500 6300]
multall_tool stl runs/caso salida.stl [--grid] [--sector] [--no-hub]</pre>
<p>Un barrido se describe con un fichero JSON (el mismo formato que guarda Batch study en <code>sweep.json</code>):</p>
<pre>{"type": "grid", "params": {"phi": [0.35, 0.40, 0.45], "psi": [1.0, 1.2]}, "jobs": 2}
{"type": "pairs", "params": {"phi": [0.4, 0.35], "psi": [1.2, 0.9]}}
{"type": "sample", "n": 40, "method": "lhs", "seed": 42,
 "ranges": {"phi": [0.35, 0.45], "psi": [0.9, 1.25]}}
{"type": "offdesign", "base_stage_file": "runs/diseno/stage_new.dat",
 "scales": {"rpm_scale": [0.8, 1.0, 1.2], "pdown_scale": [0.85, 1.0, 1.2]}}
Opcionales: "psi_from_power_kw": 5600, "fixed": {"solver.nsteps_max": 1500}</pre>
<p>Los parámetros se nombran con un alias (<code>phi</code>, <code>psi</code>, <code>reaction</code>, <code>radius</code>,
<code>rpm</code>, <code>mass_flow</code>, <code>n_stages</code>, <code>p0_bar</code>, <code>t0_k</code>) o con su ruta en el proyecto
(capítulo 15).</p>""")

    a("""<h2>13. Ficheros de un caso y de un estudio</h2>
<table><tr><th>Fichero</th><th>Contenido</th></tr>
<tr><td><code>project.json</code>, <code>params.json</code></td><td>Entradas del caso y valores de las variables del estudio.</td></tr>
<tr><td><code>meangen.in</code> → <code>stagen.dat</code></td><td>Entrada y salida de Meangen.</td></tr>
<tr><td><code>stage_new.dat</code></td><td>Entrada de Multall escrita por Stagen (y ajustada por el programa: pasos, CONLIM, CFL, modelo de
pérdidas, off-design).</td></tr>
<tr><td><code>stage.log</code>, <code>multall.log</code></td><td>Historial de residuos y gasto; salida completa de Multall.</td></tr>
<tr><td><code>grid_out</code>, <code>flow_out</code></td><td>Malla y solución (para las figuras, las exportaciones y para continuar).</td></tr>
<tr><td><code>result.json</code></td><td>Resumen: estado, mensaje, rendimientos, potencia, presiones, temperaturas, valores por etapa, pasos y
tiempo.</td></tr>
<tr><td><code>figs/</code>, <code>flow.vts</code>, <code>multall_export.mat</code></td><td>Exportaciones.</td></tr>
<tr><td><code>stage.prev.log</code>, <code>multall.prev.log</code>, <code>eta.prev.csv</code></td><td>Ejecuciones anteriores de un
caso continuado (historial de residuos con los pasos acumulados, último registro completo e historial de η).</td></tr></table>
<p>Un estudio añade <code>sweep.json</code> (definición), <code>project.json</code> (diseño base), <code>results.csv</code> y, tras
exportar el informe, <code>analysis/</code>.</p>""")

    a("""<h2>14. Límites y problemas frecuentes</h2>
<ul>
<li><b>Tamaño de malla</b>: el Multall incluido está compilado para mallas de hasta 48 × 1200 × 64 puntos (IM × JM × KM); la del TFG
es 37 × 646 × 37. Con la malla estándar Stagen usa ≈106 puntos axiales por fila, así que caben hasta unas 5 etapas (con la pestaña
<i>Grid</i> se pueden reducir los intervalos axiales para meter más). Si un diseño no cabe, el caso falla al
momento con un mensaje claro (<code>[grid] … JM=1494 &gt; 1200</code>); la vista previa lo avisa antes.</li>
<li><b>Tiempo de cálculo</b>: en el portátil de desarrollo, ≈7 pasos/s con un caso y ≈5 pasos/s por caso con tres a la vez (malla del
TFG): un caso de 5000 pasos tarda 12–17 minutos.</li>
<li><b>«not_converged» frecuente</b>: aumenta los pasos o usa <i>Continue</i>; el caso del TFG llega a «stable» con 5000 pasos.</li>
<li><b>Compresores</b>: parte de <i>New project → Compressor</i> o acepta los valores típicos al cambiar el tipo de máquina
(apartado 5.1). Multall da la potencia de un compresor con signo negativo (potencia absorbida): en <i>Results</i> se muestra como
<i>Power absorbed</i> y en las tablas de los estudios aparece negativa.</li>
<li><b>Resultados de un proyecto sin guardar</b>: van a la carpeta de ejemplos
(<code>Documentos\\Multall Studio\\ejemplos\\runs</code> en la versión instalada); guarda antes el proyecto para elegir dónde.</li>
<li><b>La vista 3D aparece simplificada</b>: el ordenador no ofrece OpenGL; el resto del programa no se ve afectado.</li>
<li><b>El antivirus bloquea o retrasa los .exe</b>: los ejecutables no están firmados digitalmente; si Windows SmartScreen avisa, elige
<i>Más información → Ejecutar de todas formas</i>.</li>
<li><b>Algo falla</b>: ejecuta <code>Multall Studio.exe --selftest</code> y revisa <code>selftest.log</code> y
<code>multall_studio.log</code> (<i>Help → Open log folder</i>).</li>
</ul>""")

    a("""<h2 class="page">15. Referencias de parámetros</h2>
<p>Campos del formulario, su unidad y su ruta en el fichero del proyecto (la que se usa en los barridos). En los parámetros de etapa,
<code>machine.stage</code> son los valores comunes y <code>machine.stages.&lt;i&gt;</code> los de la etapa <i>i</i> (empezando en 0)
cuando las etapas son distintas.</p>""")
    a(field_table(FL.MACHINE, "Machine"))
    a(field_table(FL.STAGE, "Stages", stage=True))
    a(field_table(FL.INLET, "Inlet &amp; gas"))
    a(field_table(FL.THICKNESS, "Espesor de las secciones (Inlet &amp; gas)"))
    a(field_table(FL.SOLVER, "Solver"))
    a(field_table(FL.TIP_GAP, "Tip gap"))
    a(field_table(FL.GRID, "Grid"))
    body = "\n".join(S)
    return (f"<!doctype html><html lang='es'><head><meta charset='utf-8'><title>Manual de Multall Studio {__version__}</title>"
            f"<style>{CSS}</style></head><body>{body}</body></html>")


def _pdf(html_path: Path, pdf: Path, footer: str) -> None:
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page()
        pg.goto(html_path.as_uri())
        pg.wait_for_load_state("networkidle")
        pg.pdf(path=str(pdf), format="A4", print_background=True, display_header_footer=True,
               header_template="<span></span>",
               footer_template=("<div style='font-size:7.5pt;color:#888;width:100%;text-align:center;'>"
                                f"Multall Studio {__version__} — {footer} · "
                                "<span class='pageNumber'></span> / <span class='totalPages'></span></div>"),
               margin={"top": "16mm", "bottom": "18mm", "left": "16mm", "right": "16mm"})
        b.close()
    print(pdf, pdf.stat().st_size // 1024, "KB")


def main():
    from manual_en import build_html_en
    out_html = HERE / "manual.html"
    out_html.write_text(build_html(), encoding="utf-8")
    _pdf(out_html, ROOT / "docs" / "Manual_Multall_Studio.pdf", "manual de usuario")
    out_en = HERE / "manual_en.html"
    out_en.write_text(build_html_en(fig, field_table, CSS, __version__, FL), encoding="utf-8")
    _pdf(out_en, ROOT / "docs" / "Manual_Multall_Studio_EN.pdf", "user manual")


if __name__ == "__main__":
    main()
