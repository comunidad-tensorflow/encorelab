"""Brief del preflight (Acto 0): la decisión de qué construir, antes de construir.

"Hoy el desafío no es escribir código sino decidir qué escribir." El brief fija la ambición
y las reglas del ciclo. Lo produce el agente ``encore-strategist`` (La Brújula) y lo valida
el kernel. Vive en ``.encorelab/brief.json`` (datos) + ``<output>/brief.md`` (prosa).

Inspirado en BOI (*Three Waves*, *AI Strategy Framework*, *Playbook AI-first*):

- ``wave``   1 = eficiencia (mismo sistema, más barato de mantener) ·
             2 = mejor calidad (no más rápido: mejor) ·
             3 = sistema nuevo (rediseño desde cero con IA en el núcleo).
- ``route``  nuevo | mejora | forge | evoluciona | rebuild | shift (ver ``state.machine``).
- ``idea``   qué se quiere construir o cambiar (rutas ``nuevo`` y ``mejora``).
- ``scope``  área del sistema que toca la mejora (ruta ``mejora``): módulos o rutas; la Forja se limita a ella.
- Toda ruta que construye escribe en ``target_path``, **siempre una copia aparte** del sistema original.
- ``decision`` re-ingeniería vs crear desde cero, con los cuatro criterios de la tabla
  de la idea original (lógica de negocio, documentación, riesgo operativo, presupuesto).
- ``ownership`` mapa IA / humano / híbrido de las tareas del nuevo sistema (Zero-Based
  Workflow Redesign de BOI), opcional.
"""
from __future__ import annotations

import hashlib
import re

ENGINES_REVIEW = ("claude", "codex", "gemini", "human")
ROUTES = ("nuevo", "mejora", "forge", "evoluciona", "rebuild", "shift")
BUILD_ROUTES = ("nuevo", "mejora", "evoluciona", "rebuild", "shift")
BRANDING = ("keep", "evolve", "new")

TEMPLATE: dict = {
    "schema": "encorelab.brief/1",
    "project": "",
    "objective": "",
    "wave": 1,
    "route": "forge",
    "idea": "",
    "scope": [],
    "decision": {"choice": "reengineer", "why": "",
                 "criteria": {"business_logic": "", "documentation": "", "operational_risk": "", "budget_time": ""}},
    "goals": [],
    "success_metrics": [],
    "constraints": [],
    "non_goals": [],
    "ui": False,
    "database": None,          # true/false; null = que lo decidan los indicios (El Bodeguero lo confirma)
    "branding": "keep",
    "target_stack": None,
    "target_path": "_encore_next",
    "reviewers": {"mode": "single", "critic": "claude", "cross": "codex", "optimizer": "codex",
                  "sample": 20, "max_rounds": 1},
    "odd": {"tdd": False, "runner": None, "slice_lines": 400},
    "pre_mortem": [],
    "ownership": [],
    "stakeholders": [],
    "reuse_forge": False,   # encore (ciclo ≥ 2): reutilizar claims y specs verificadas y saltar a arquitectura
}


# ---------------------------------------------------------------- nombres que sirven en cualquier sistema
# Lo que Windows no acepta en el nombre de un archivo o carpeta (mismas reglas que ``os.path.isreserved`` de
# Python 3.13). Lo usan el brief (``target_path``), el render (carpeta de cada unidad) y el almacén de claims.
_WIN_BAD_CHARS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
_WIN_DEVICES = frozenset(["CON", "PRN", "AUX", "NUL", "CONIN$", "CONOUT$"]
                         + [dev + n for dev in ("COM", "LPT") for n in "123456789\u00b9\u00b2\u00b3"])


def _is_device(name: str) -> bool:
    return name.partition(".")[0].rstrip(" ").upper() in _WIN_DEVICES


def portable_name(name: str) -> bool:
    """¿``name`` sirve tal cual como nombre de archivo o carpeta en Windows, macOS y Linux?"""
    if not name or name in (".", "..") or name != name.rstrip(". "):
        return False
    return not _WIN_BAD_CHARS.search(name) and not _is_device(name)


def _clean_name(name: str) -> str:
    clean = _WIN_BAD_CHARS.sub("_", name).rstrip(". ") or "_"
    return "_" + clean if _is_device(clean) else clean


def name_digest(name: str) -> str:
    """Seis caracteres estables (no cambian entre sistemas ni versiones de Python) que distinguen un nombre de otro."""
    return hashlib.sha1(name.encode("utf-8", "surrogatepass")).hexdigest()[:6]


def safe_name(name: str) -> str:
    """Nombre de archivo o carpeta que existe igual en Windows, macOS y Linux.

    Un nombre que ya sirve vuelve sin cambios, así nada de lo que ya está en disco se mueve. A los demás se les
    cambia lo que Windows no acepta y se les agregan seis caracteres del hash del nombre original: el resultado
    depende solo del nombre, y dos nombres distintos no terminan en el mismo archivo.
    """
    return name if portable_name(name) else f"{_clean_name(name)}-{name_digest(name)}"


def safe_path(path: str) -> str:
    """Como ``safe_name``, para una ruta relativa con «/» (cada tramo es una carpeta). Nunca sale hacia arriba."""
    parts = [seg for seg in path.split("/") if seg not in ("", ".")]    # «src/orders/» y «./src/orders» son «src/orders»
    if parts and all(portable_name(seg) for seg in parts):
        return "/".join(parts)
    kept = [_clean_name(seg) for seg in parts] or ["_"]
    return f"{'/'.join(kept)}-{name_digest(path)}"


# ---------------------------------------------------------------- target_path
_TARGET_HINT = "Escribe una carpeta aparte dentro del proyecto, por ejemplo `_encore_next` o `apps/nueva`."


def normalize_target_path(value) -> tuple[str, str | None]:
    """``target_path`` del brief → (ruta relativa con «/», error o None).

    Acepta la ruta como se escribe en Windows (``apps\\nueva``) y la deja en la forma que compara el hook de política
    y que guarda ``state.json``: relativa, con «/», sin ``./`` ni barras repetidas. Rechaza lo que saca la carpeta del
    proyecto (letra de unidad, ruta de red, ``/`` o ``\\`` inicial, algún ``..``) y los nombres que Windows no puede
    crear, para que el mismo brief sirva en macOS, Linux y Windows. Con error, la ruta devuelta es ``""``.
    """
    if not isinstance(value, str):
        return "", f"target_path debe ser un texto. {_TARGET_HINT}"
    p = value.strip().replace("\\", "/")
    if re.match(r"^[A-Za-z]:", p):
        return "", f"target_path no puede llevar letra de unidad (`{p[:2]}`). {_TARGET_HINT}"
    if p.startswith("//"):
        return "", f"target_path no puede ser una ruta de red (`\\\\servidor\\carpeta`). {_TARGET_HINT}"
    if p.startswith("/"):
        return "", f"target_path no puede empezar con `/` ni con `\\`. {_TARGET_HINT}"
    parts = [seg for seg in p.split("/") if seg not in ("", ".")]
    if ".." in parts:
        return "", f"target_path no puede salir del proyecto con `..`. {_TARGET_HINT}"
    if not parts:
        return "", f"target_path no puede ser la carpeta del sistema original. {_TARGET_HINT}"
    for seg in parts:
        if not portable_name(seg):
            return "", (f"target_path: `{seg}` no sirve como nombre de carpeta en Windows (sin : * ? \" < > |, sin punto "
                        f"ni espacio al final, y que no sea CON, PRN, AUX, NUL, COM1 a COM9 ni LPT1 a LPT9). {_TARGET_HINT}")
    return "/".join(parts), None


APART_ROUTES = ("mejora", "evoluciona", "rebuild", "shift")     # construyen una versión nueva aparte del sistema original


def target_conflict(root, b: dict) -> str | None:
    """Una ruta que parte de un sistema construye la versión nueva en una carpeta aparte. Si todo el código del
    proyecto ya está en esa carpeta (un producto que nació de una idea), el original y la versión nueva serían lo mismo."""
    if not isinstance(b, dict) or b.get("route") not in APART_ROUTES:
        return None
    folder, err = normalize_target_path(b.get("target_path"))
    if err or not folder:
        return None
    from .facts.scanner import only_code_is_in
    if not only_code_is_in(root, folder):
        return None
    return (f"ruta {b['route']}: construye una versión nueva aparte del sistema original, pero el único código de este "
            f"proyecto está en {folder}/, que es donde se escribiría. Para seguir mejorando un producto que nació de una "
            "idea usa `route: nuevo` (otra vuelta de la idea sobre lo construido); para rehacerlo aparte, cambia "
            "`target_path` a otra carpeta")


def validate_brief(b: dict) -> list[str]:
    errs: list[str] = []
    if not isinstance(b, dict):
        return ["el brief debe ser un objeto JSON"]
    if b.get("schema") not in (None, "encorelab.brief/1"):
        errs.append(f"schema no soportado: {b.get('schema')}")
    if len(str(b.get("objective", "")).strip()) < 15:
        errs.append("objective vacío o demasiado corto: ¿qué debe lograr este ciclo y para quién?")
    if b.get("wave") not in (1, 2, 3):
        errs.append("wave debe ser 1 (eficiencia), 2 (calidad) o 3 (sistema nuevo)")
    route = b.get("route")
    if route not in ROUTES:
        errs.append("route debe ser " + ", ".join(ROUTES))
    if route in ("nuevo", "mejora") and len(str(b.get("idea", "")).strip()) < 15:
        errs.append(f"ruta {route}: falta idea (qué se quiere construir o cambiar, en una o dos frases)")
    if route == "mejora" and not b.get("scope"):
        errs.append("ruta mejora: falta scope (módulos o rutas del sistema que toca la mejora)")
    if not b.get("success_metrics"):
        errs.append("success_metrics vacío: defina cómo se sabrá que el ciclo funcionó")
    if not isinstance(b.get("ui"), bool):
        errs.append("ui debe ser true o false")
    if b.get("database") is not None and not isinstance(b.get("database"), bool):
        errs.append("database debe ser true, false o null (no se sabe aún)")
    if b.get("ui") and b.get("branding") not in BRANDING:
        errs.append(f"con ui=true, branding debe ser {' | '.join(BRANDING)} (mantener, evolucionar o crear marca)")
    d = b.get("decision") or {}
    if d.get("choice") not in ("reengineer", "rebuild", "retire", "keep", "create"):
        errs.append("decision.choice debe ser reengineer, rebuild, retire, keep o create (idea nueva)")
    if len(str(d.get("why", "")).strip()) < 10:
        errs.append("decision.why vacío: justifique la decisión con los criterios")
    r = b.get("reviewers") or {}
    if r.get("mode") not in ("single", "dual"):
        errs.append("reviewers.mode debe ser single o dual")
    if r.get("mode") == "dual":
        a, c = r.get("critic"), r.get("cross")
        if a not in ENGINES_REVIEW or c not in ENGINES_REVIEW:
            errs.append(f"reviewers.critic/cross deben estar en {ENGINES_REVIEW}")
        elif a == c:
            errs.append("modo dual exige dos fiscales distintos (critic ≠ cross)")
    if route in BUILD_ROUTES:
        tp = b.get("target_path")
        if tp is None or (isinstance(tp, str) and not tp.strip()):
            errs.append(f"ruta {route}: exige target_path (dónde se escribe la nueva versión)")
        else:
            _, err = normalize_target_path(tp)
            if err:
                errs.append(f"ruta {route}: {err}")
    return errs
