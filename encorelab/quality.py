"""Métricas de calidad deterministas (antes vs. después), sin dependencias.

`encorelab quality` mide el legado y la nueva versión con la misma vara: archivos, líneas de código,
funciones, complejidad ciclomática aproximada (McCabe: 1 + puntos de decisión por función, o por archivo
cuando el lenguaje no se analiza por función) y proporción de tests. Para Python usa `ast` (exacto por
función); para el resto, conteo de palabras clave de decisión sobre el código sin comentarios ni strings.

No reemplaza a SonarQube/radon/lizard: da una línea base reproducible que no depende de instalar nada.
"""
from __future__ import annotations

import ast
import json
import re
from pathlib import Path

from . import DEFAULT_FORWARD, DEFAULT_NEXT, DEFAULT_OUTPUT, ENCORE_DIR
from .facts.languages import CODE_LANGS, EXCLUDED_DIRS, is_test_file, language_of
from .facts.scanner import _walk
from .idioma import count, medida, texto

QUALITY_FILE = f"{ENCORE_DIR}/quality.json"
SKIP = {ENCORE_DIR, DEFAULT_OUTPUT, DEFAULT_FORWARD, DEFAULT_NEXT, ".claude", ".agents"}

_DECISION = re.compile(r"\b(if|elif|else\s+if|for|foreach|while|case|catch|except|when|unless|until)\b|&&|\|\||\?(?!\?)")
_FUNC = re.compile(r"\bfunction\b|=>|\bdef\s+\w+|\bfunc\s+\w+|\bfn\s+\w+|\bsub\s+\w+|"
                   r"^\s*(?:public|private|protected|static|internal|async|override|virtual|final|\s)*"
                   r"(?!(?:if|for|foreach|while|switch|catch|return|else|do|try|using|lock|new|function)\b)"
                   r"[\w<>\[\],.]+(?:\s+[\w<>\[\],.]+)?\s*\([^;{}]*\)\s*(?:throws\s+[\w.,\s]+)?\{\s*$", re.M)
_LINE_COMMENT = {"Python": "#", "Ruby": "#", "Shell": "#", "Perl": "#", "R": "#", "PHP": "//", "SQL": "--"}
_STR = re.compile(r'"(?:\\.|[^"\\\n])*"|\'(?:\\.|[^\'\\\n])*\'|`(?:\\.|[^`\\])*`')
_BLOCK = re.compile(r"/\*.*?\*/", re.S)


def _strip(text: str, lang: str) -> list[str]:
    if lang != "Python":
        text = _BLOCK.sub("", text)
    text = _STR.sub('""', text)
    mark = _LINE_COMMENT.get(lang, "//")
    out = []
    for ln in text.splitlines():
        s = ln.strip()
        if not s or s.startswith(mark) or (lang not in _LINE_COMMENT and s.startswith("#")):
            continue
        out.append(ln)
    return out


class _PyCC(ast.NodeVisitor):
    def __init__(self):
        self.funcs: list[tuple[str, int]] = []

    def _cc(self, node) -> int:
        n = 1
        for sub in ast.walk(node):
            if isinstance(sub, (ast.If, ast.For, ast.AsyncFor, ast.While, ast.ExceptHandler, ast.IfExp,
                                ast.comprehension, ast.Assert)):
                n += 1
            elif isinstance(sub, ast.BoolOp):
                n += len(sub.values) - 1
            elif hasattr(ast, "match_case") and isinstance(sub, ast.match_case):
                n += 1
        return n

    def visit_FunctionDef(self, node):
        self.funcs.append((node.name, self._cc(node)))
        self.generic_visit(node)

    visit_AsyncFunctionDef = visit_FunctionDef


def _measure_file(text: str, lang: str) -> dict:
    lines = _strip(text, lang)
    loc = len(lines)
    if lang == "Python":
        try:
            v = _PyCC(); v.visit(ast.parse(text))
            ccs = [c for _, c in v.funcs]
            return {"loc": loc, "functions": len(ccs), "cc_total": sum(ccs) or 1, "cc_max": max(ccs, default=1),
                    "exact": True}
        except SyntaxError:
            pass
    body = "\n".join(lines)
    decisions = len(_DECISION.findall(body))
    funcs = len(_FUNC.findall(body))
    cc = decisions + max(funcs, 1)
    return {"loc": loc, "functions": funcs, "cc_total": cc, "cc_max": None, "exact": False}


def measure(path: str | Path) -> dict:
    root = Path(path).resolve()
    if not root.exists():
        raise FileNotFoundError(texto("quality.measure.no_existe", root=root))
    files = []
    for p in _walk(root, set(SKIP)):
        rel = p.relative_to(root).as_posix()
        if any(part in SKIP or part in EXCLUDED_DIRS for part in Path(rel).parts[:-1]):
            continue
        lang = language_of(rel)
        if lang not in CODE_LANGS:
            continue
        try:
            text = p.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        m = _measure_file(text, lang)
        m.update(path=rel, language=lang, test=is_test_file(rel))
        files.append(m)
    prod = [f for f in files if not f["test"]]
    tests = [f for f in files if f["test"]]
    loc = sum(f["loc"] for f in prod)
    fn = sum(f["functions"] for f in prod)
    cc = sum(f["cc_total"] for f in prod)
    langs: dict[str, int] = {}
    for f in prod:
        langs[f["language"]] = langs.get(f["language"], 0) + f["loc"]
    hot = sorted(prod, key=lambda f: f["cc_total"], reverse=True)[:5]
    return {
        "path": str(root), "files": len(prod), "test_files": len(tests), "loc": loc,
        "test_loc": sum(f["loc"] for f in tests), "functions": fn, "cc_total": cc,
        "cc_per_function": round(cc / fn, 2) if fn else None,
        "cc_per_100_loc": round(100 * cc / loc, 2) if loc else None,
        "test_ratio": round(sum(f["loc"] for f in tests) / loc, 2) if loc else None,
        "languages": langs, "hotspots": [{"path": f["path"], "cc": f["cc_total"], "loc": f["loc"]} for f in hot],
        "method": "python-ast + keyword-count (aprox. McCabe)",
    }


def compare(before: dict, after: dict) -> dict:
    keys = ("files", "loc", "functions", "cc_total", "cc_per_function", "cc_per_100_loc", "test_ratio")
    delta = {}
    for k in keys:
        b, a = before.get(k), after.get(k)
        if isinstance(b, (int, float)) and isinstance(a, (int, float)):
            delta[k] = {"before": b, "after": a, "change_pct": round(100 * (a - b) / b, 1) if b else None}
    return {"before": before, "after": after, "delta": delta}


def render_md(q: dict) -> str:
    labels = {"files": texto("quality.render_md.archivos_de_codigo"), "loc": texto("quality.render_md.lineas_de_codigo"),
        "functions": texto("quality.render_md.funciones"),
              "cc_total": texto("quality.render_md.complejidad_ciclomatica_total"),
                  "cc_per_function": texto("quality.render_md.complejidad_por_funcion"),
              "cc_per_100_loc": texto("quality.render_md.complejidad_por_100_lineas"),
                  "test_ratio": texto("quality.render_md.lineas_de_test_codigo")}
    out = [texto("quality.render_md.calidad_antes_vs_despues"), "",
           texto("quality.render_md.medido_por_encorelab_quality_misma", method=q['before']['method']), "",
           texto("quality.render_md.metrica_legado_nueva_version_cambio"), "|---|---:|---:|---:|"]
    for k, d in q["delta"].items():
        ch = "" if d["change_pct"] is None else medida(f"{d['change_pct']:+.1f}%")
        out.append(f"| {labels.get(k, k)} | {medida(d['before'])} | {medida(d['after'])} | {ch} |")
    for side, title in (("before", texto("quality.render_md.legado")), ("after", texto("quality.render_md.nueva_version"))):
        out += ["", texto("quality.render_md.puntos_calientes", title=title), ""]
        out += [count(h["loc"], texto("quality.render_md.complejidad_una_linea", path=h["path"], cc=h["cc"]),
                      texto("quality.render_md.complejidad_lineas", path=h["path"], cc=h["cc"], loc=h["loc"])) for h in q[side]["hotspots"]] or [texto("quality.render_md.sin_codigo")]
    return "\n".join(out) + "\n"


def save(root: Path, data: dict) -> Path:
    p = root / QUALITY_FILE
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    return p
