"""EncoreLab — re-desarrollar software una y otra vez, con gobierno.

*Encore* = "otra vez": tomar un sistema (legado o hecho por IA), entenderlo con evidencia,
especificarlo, rediseñarlo y volver a construirlo; y repetir el ciclo con mejora continua.

Kernel determinista (sin LLM) que rodea a los agentes:

- ``facts``   : extracción de hechos del repositorio (inventario, lenguajes,
                dependencias, módulos, grafo de imports, pistas de BD).
- ``claims``  : afirmaciones con evidencia verificable y escala de confianza.
- ``state``   : máquina de estados con transiciones validadas por evidencia
                (meta-harness) y contrato de handoff entre agentes.
- ``render``  : especificaciones Markdown generadas desde las claims.
- ``agents``  : registro, instalación y verificación de los agentes (SKILL.md).

Principio: el agente declara, el kernel verifica. Nada se marca 🟢 FIRME
sin evidencia que el kernel pueda abrir, contar y hashear.
"""

__version__ = "1.3.0"

ENCORE_DIR = ".encorelab"
DEFAULT_OUTPUT = "_encore_sdd"
DEFAULT_FORWARD = "_encore_forward"
DEFAULT_NEXT = "_encore_next"      # código de la nueva versión (EncoreBuild), salvo que el brief diga otra ruta

# Carpetas en las que el framework tiene permitido escribir (política no destructiva).
WRITABLE_FOLDERS = (
    ENCORE_DIR,
    DEFAULT_OUTPUT,
    DEFAULT_FORWARD,
    DEFAULT_NEXT,
    "_encore_docs",
    "_encore_bugs",
    "_encore_refactor",
)
