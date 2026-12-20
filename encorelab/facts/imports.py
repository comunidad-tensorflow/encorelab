"""Grafo de imports aproximado por lenguaje (regex), resuelto a módulos internos.

No pretende ser un parser completo: produce aristas módulo→módulo con el
conteo de archivos que las sostienen, suficiente para que el Architect no tenga
que inventar dependencias. Las aristas son hechos (observadas), no inferencias.
"""
from __future__ import annotations

import re

IMPORT_RE: dict[str, list[re.Pattern]] = {
    "Python": [
        re.compile(r"^\s*from\s+([\w.]+)\s+import\s", re.M),
        re.compile(r"^\s*import\s+([\w.]+)", re.M),
    ],
    "JavaScript": [
        re.compile(r"""(?:import|export)\s+(?:[^'"]*?\s+from\s+)?['"]([^'"]+)['"]"""),
        re.compile(r"""require\(\s*['"]([^'"]+)['"]\s*\)"""),
    ],
    "TypeScript": [
        re.compile(r"""(?:import|export)\s+(?:[^'"]*?\s+from\s+)?['"]([^'"]+)['"]"""),
        re.compile(r"""require\(\s*['"]([^'"]+)['"]\s*\)"""),
    ],
    "Go": [re.compile(r'"([\w./\-]+)"')],
    "Java": [re.compile(r"^\s*import\s+(?:static\s+)?([\w.]+)", re.M)],
    "Kotlin": [re.compile(r"^\s*import\s+([\w.]+)", re.M)],
    "C#": [re.compile(r"^\s*using\s+([\w.]+)\s*;", re.M)],
    "PHP": [re.compile(r"^\s*use\s+([\w\\]+)", re.M), re.compile(r"""(?:require|include)(?:_once)?\s*\(?\s*['"]([^'"]+)['"]""")],
    "Ruby": [re.compile(r"""^\s*require(?:_relative)?\s+['"]([^'"]+)['"]""", re.M)],
    "Rust": [re.compile(r"^\s*use\s+([\w:]+)", re.M)],
    "COBOL": [re.compile(r"\bCOPY\s+([\w\-]+)", re.I), re.compile(r"\bCALL\s+['\"]([\w\-]+)['\"]", re.I)],
    "C": [re.compile(r'^\s*#include\s+"([^"]+)"', re.M)],
    "C++": [re.compile(r'^\s*#include\s+"([^"]+)"', re.M)],
    "Vue": [re.compile(r"""import\s+[^'"]*?from\s+['"]([^'"]+)['"]""")],
    "Svelte": [re.compile(r"""import\s+[^'"]*?from\s+['"]([^'"]+)['"]""")],
}

JS_LIKE = {"JavaScript", "TypeScript", "Vue", "Svelte"}


def extract_imports(text: str, lang: str) -> list[str]:
    pats = IMPORT_RE.get(lang)
    if not pats:
        return []
    found: list[str] = []
    for pat in pats:
        found.extend(pat.findall(text))
    return found


def resolve_to_module(target: str, src_rel: str, lang: str, module_of_path, module_roots: list[str]) -> str | None:
    """Devuelve el módulo interno al que apunta ``target`` o None si es externo/no resoluble."""
    if lang in JS_LIKE:
        if target.startswith("."):
            base = src_rel.rsplit("/", 1)[0] if "/" in src_rel else ""
            parts = (base.split("/") if base else [])
            for seg in target.split("/"):
                if seg == "..":
                    if parts:
                        parts.pop()
                elif seg not in (".", ""):
                    parts.append(seg)
            return module_of_path("/".join(parts))
        if target.startswith("@/") or target.startswith("~/"):
            return module_of_path(target[2:])
        return None
    if lang == "Python":
        rel = target.lstrip(".")
        if target.startswith("."):
            base = src_rel.rsplit("/", 1)[0] if "/" in src_rel else ""
            return module_of_path(base + ("/" + rel.replace(".", "/") if rel else ""))
        return module_of_path(rel.replace(".", "/"))
    if lang in ("Java", "Kotlin", "C#", "PHP", "Rust", "Go"):
        sep = "\\" if lang == "PHP" else ("::" if lang == "Rust" else ("." if lang in ("Java", "Kotlin", "C#") else "/"))
        parts = [p for p in target.split(sep) if p]
        for i in range(len(parts), 0, -1):
            cand = "/".join(parts[:i])
            mod = module_of_path(cand)
            if mod:
                return mod
        return None
    if lang in ("Ruby", "C", "C++"):
        if target.startswith("."):
            base = src_rel.rsplit("/", 1)[0] if "/" in src_rel else ""
            return module_of_path(base + "/" + target.lstrip("./"))
        return module_of_path(target)
    if lang == "COBOL":
        return module_of_path(target.lower())
    return None
