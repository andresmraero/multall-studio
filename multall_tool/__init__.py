"""multall_tool: automatización y postproceso del sistema Meangen–Stagen–Multall.

Módulos:
  config      proyecto (JSON) con diseño, solver, huelgo de punta y ejecutables
  meangen_io  generación de meangen.in (etapa repetida o etapas distintas)
  stage_file  edición de stagen.dat y stage_new.dat (controles, off-design, huelgo)
  runner      ejecución de un caso (pseudo-terminal, logs, parada limpia)
  results     lectura de multall.log / stage.log y diagnóstico de convergencia
  sweeps      barridos (malla, parejas, muestreo, off-design) en paralelo y reanudables
  flowfield   lectura de grid_out/flow_out, promedios, pérdidas, Cp, exportación
  plots       figuras de caso y de barridos
"""
__version__ = "0.1.0"
