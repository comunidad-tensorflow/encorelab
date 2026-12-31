"""Scout determinista: construye ``.encorelab/facts.json`` a partir del repositorio.

Todo lo que está aquí se puede recalcular y comparar byte a byte. Ningún LLM
participa; el agente ``encore-scout`` solo interpreta este archivo.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

from .. import DEFAULT_NEXT, ENCORE_DIR, __version__
from .deps import parse_manifest
from .imports import extract_imports, resolve_to_module
from .languages import (CODE_LANGS, CONFIG_LANGS, DB_PATTERNS, DOC_LANGS, ENTRY_PATTERNS, EXCLUDED_DIRS,
                        is_manifest, is_test_file, language_of)
from ..idioma import texto

FACTS_FILE = f"{ENCORE_DIR}/facts.json"
MAX_TEXT_BYTES = 2_000_000  # archivos mayores se inventarían pero no se leen
SRC_ROOTS = ("src", "app", "lib", "internal", "pkg", "apps", "packages", "services", "modules",
             "cmd", "source", "backend", "frontend", "server", "client", "core", "domain")


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()[:16]


def _walk(root: Path, extra_excludes: set[str], skip: str | None = None):
    """Archivos del proyecto. ``extra_excludes`` son nombres de carpeta (a cualquier profundidad); ``skip`` es una
    carpeta concreta, por su ruta relativa a la raíz (``apps/nueva``)."""
    excl = EXCLUDED_DIRS | extra_excludes
    for dirpath, dirnames, filenames in os.walk(root):
        here = Path(dirpath).relative_to(root)
        dirnames[:] = sorted(d for d in dirnames if d not in excl and not d.startswith(".git")
                             and (skip is None or (here / d).as_posix() != skip))
        for fn in sorted(filenames):
            p = Path(dirpath) / fn
            try:
                if p.is_symlink():
                    continue
            except OSError:
                continue
            yield p


def _git_info(root: Path) -> dict | None:
    if not (root / ".git").exists():
        return None
    git = shutil.which("git")

    def run(*args):
        # El historial es un dato de contexto: si git no está, no responde o escribe algo ilegible, el inventario
        # sigue sin él. git escribe UTF-8 (los nombres de autor llevan tildes) y, sin `encoding`, Python 3.9 a 3.14
        # lo leía en Windows con cp1252 y se caía. La entrada va vacía porque `git shortlog` lee de stdin cuando el
        # repositorio aún no tiene commits, y se quedaba esperando.
        if not git:
            return ""
        try:
            return subprocess.run([git, *args], cwd=root, capture_output=True, encoding="utf-8", errors="replace",
                                  stdin=subprocess.DEVNULL, timeout=20).stdout.strip()
        except Exception:
            return ""
    commits = run("rev-list", "--count", "HEAD")
    first = run("log", "--reverse", "--format=%cI", "--max-count=1")
    last = run("log", "-1", "--format=%cI")
    authors = [ln for ln in run("shortlog", "-sn", "--all").split("\n") if ln.strip()]
    return {
        "commits": int(commits) if commits.isdigit() else None,
        "first_commit": first or None,
        "last_commit": last or None,
        "authors": len(authors) or None,
        "head": run("rev-parse", "--short", "HEAD") or None,
    }


class _ModuleIndex:
    """Asigna cada archivo de código a un módulo por su carpeta de primer nivel de dominio."""

    def __init__(self, code_files: list[str]):
        self.modules: dict[str, dict] = {}
        self.file_to_module: dict[str, str] = {}
        counts: Counter = Counter()
        for rel in code_files:
            mod = self._module_key(rel)
            self.file_to_module[rel] = mod
            counts[mod] += 1
        for mod, n in counts.items():
            self.modules[mod] = {"name": mod.rsplit("/", 1)[-1], "path": mod, "file_count": n, "files": []}
        for rel, mod in self.file_to_module.items():
            self.modules[mod]["files"].append(rel)

    @staticmethod
    def _module_key(rel: str) -> str:
        parts = rel.split("/")
        if len(parts) == 1:
            return "(root)"
        # saltar raíces de código genéricas: src/auth/x.py → src/auth
        idx = 0
        while idx < len(parts) - 1 and parts[idx] in SRC_ROOTS:
            idx += 1
        if idx >= len(parts) - 1:
            return "/".join(parts[:idx]) or "(root)"
        return "/".join(parts[: idx + 1])

    def module_of_path(self, path_like: str) -> str | None:
        path_like = path_like.strip("/")
        if not path_like:
            return None
        # coincidencia por prefijo de módulo
        best = None
        for mod in self.modules:
            if mod == "(root)":
                continue
            if path_like == mod or path_like.startswith(mod + "/"):
                if best is None or len(mod) > len(best):
                    best = mod
        if best:
            return best
        # coincidencia por nombre de módulo (p.ej. import "auth" con módulo src/auth)
        head = path_like.split("/")[0].lower()
        for mod in self.modules:
            if mod.rsplit("/", 1)[-1].lower() == head:
                return mod
        return None


def _organization_suggestion(files: list[dict], modules: dict) -> dict:
    signals = []
    routing = [f["path"] for f in files if f.get("entry_type") == "routing"]
    if routing:
        signals.append({"type": "centralized_routing", "evidence": routing[:10]})
    domain_dirs = [m for m in modules if m != "(root)" and (modules[m]["file_count"] >= 2 or "/" in m)]
    if len(domain_dirs) >= 3:
        signals.append({"type": "top_level_domain_folders", "evidence": domain_dirs[:10]})
    bdd = [f["path"] for f in files if f["path"].endswith(".feature") or "/cypress/e2e/" in f["path"]]
    if bdd:
        signals.append({"type": "behavior_specs", "evidence": bdd[:10]})
    kinds = [s["type"] for s in signals]
    if len(kinds) >= 2:
        gran, why = "hybrid", texto("facts_scanner.organization_suggestion.coexisten_varias_senales_de_organizacion")
    elif "centralized_routing" in kinds:
        gran, why = "endpoint", texto("facts_scanner.organization_suggestion.enrutamiento_centralizado_detectado")
    elif "top_level_domain_folders" in kinds:
        gran, why = "module", texto("facts_scanner.organization_suggestion.carpetas_de_primer_nivel_con")
    elif "behavior_specs" in kinds:
        gran, why = "use-case", texto("facts_scanner.organization_suggestion.specs_de_comportamiento_gherkin_e2e")
    else:
        gran, why = "feature", texto("facts_scanner.organization_suggestion.sin_senal_clara_organizar_por")
    return {"granularity": gran, "rationale": why, "signals": signals, "features": []}


def _new_version_folder(root: Path) -> str | None:
    """La carpeta donde EncoreLab construye la versión nueva (``next_folder`` del estado), si existe en disco."""
    try:
        st = json.loads((root / ENCORE_DIR / "state.json").read_bytes())
    except (OSError, ValueError):
        st = {}
    folder = str((st if isinstance(st, dict) else {}).get("next_folder") or DEFAULT_NEXT).replace("\\", "/").strip("/")
    return folder if folder and (root / folder).is_dir() else None


def _installed(root: Path) -> set[str]:
    """Lo que instaló EncoreLab (skills, CLAUDE.md/AGENTS.md, hook): no es parte del sistema analizado."""
    try:
        return set(json.loads((root / ENCORE_DIR / "manifest.json").read_text(encoding="utf-8")).get("files", {}))
    except (OSError, ValueError, AttributeError, TypeError):
        return set()


def _code_outside(root: Path, extra: set[str], skip: str, installed: set[str]) -> bool:
    """¿Hay código del sistema fuera de la carpeta de la versión nueva?"""
    for p in _walk(root, extra, skip):
        rel = p.relative_to(root).as_posix()
        if rel not in installed and language_of(rel) in CODE_LANGS:
            return True
    return False


def only_code_is_in(root: str | os.PathLike, folder: str) -> bool:
    """¿Todo el código del proyecto está dentro de ``folder``? Es el caso de un producto que nació de una idea:
    no hay un sistema aparte, lo construido es el sistema."""
    root = Path(root).resolve()
    folder = str(folder or "").replace("\\", "/").strip("/")
    if not folder or not (root / folder).is_dir():
        return False
    has_code = any(language_of(p.relative_to(root).as_posix()) in CODE_LANGS for p in _walk(root / folder, set()))
    return has_code and not _code_outside(root, set(), folder, _installed(root))


def build_facts(root: str | os.PathLike, exclude: list[str] | None = None, read_imports: bool = True) -> dict:
    root = Path(root).resolve()
    extra = set(exclude or [])
    files: list[dict] = []
    manifests: list[dict] = []
    lang_counter: Counter = Counter()
    lang_loc: Counter = Counter()
    code_files: list[str] = []
    texts: dict[str, str] = {}
    installed = _installed(root)

    # La versión nueva que EncoreLab construye no es parte del sistema que se analiza: contarla diluye la cobertura
    # y mezcla sus módulos con los del original. Se deja fuera, salvo que sea el único código del proyecto: un
    # proyecto que nació de una idea no tiene sistema anterior, y ahí lo construido es el sistema.
    product = _new_version_folder(root)
    skip = product if product and _code_outside(root, extra, product, installed) else None

    for p in _walk(root, extra, skip):
        rel = p.relative_to(root).as_posix()
        if rel in installed:
            continue
        try:
            size = p.stat().st_size
        except OSError:
            continue
        lang = language_of(rel)
        entry = {"path": rel, "bytes": size, "lang": lang}
        is_text = lang is not None and size <= MAX_TEXT_BYTES
        if is_text:
            try:
                raw = p.read_bytes()
            except OSError:
                raw = b""
            entry["sha256"] = _sha(raw)
            if b"\x00" in raw[:4096]:
                entry["binary"] = True
            else:
                text = raw.decode("utf-8", errors="replace")
                entry["loc"] = text.count("\n") + (1 if text and not text.endswith("\n") else 0)
                if lang in CODE_LANGS or is_manifest(rel):
                    texts[rel] = text
        if lang:
            lang_counter[lang] += 1
            lang_loc[lang] += entry.get("loc", 0)
        if lang in CODE_LANGS and not entry.get("binary"):
            entry["test"] = is_test_file(rel)
            if not entry["test"]:
                code_files.append(rel)
        if lang not in DOC_LANGS:
            for pat, kind in ENTRY_PATTERNS:
                if pat.search(rel) and (kind not in ("app_entry", "routing", "cli_entry") or lang in CODE_LANGS):
                    entry["entry_type"] = kind
                    break
            for pat, kind in DB_PATTERNS:
                if pat.search(rel) and lang is not None and (kind != "migrations_dir" or lang in CODE_LANGS):
                    entry["db_hint"] = kind
                    break
        if is_manifest(rel):
            m = parse_manifest(p, rel)
            if m:
                manifests.append(m)
        files.append(entry)

    index = _ModuleIndex(code_files)

    # Grafo de imports módulo → módulo
    edges: dict[tuple[str, str], int] = defaultdict(int)
    external: Counter = Counter()
    if read_imports:
        for rel in code_files:
            text = texts.get(rel)
            if text is None:
                continue
            lang = language_of(rel)
            src_mod = index.file_to_module[rel]
            for target in extract_imports(text, lang or ""):
                dst = resolve_to_module(target, rel, lang or "", index.module_of_path, [])
                if dst and dst != src_mod:
                    edges[(src_mod, dst)] += 1
                elif dst is None and not target.startswith("."):
                    external[target.split("/")[0].split(".")[0]] += 1

    loc_of = {f["path"]: f.get("loc", 0) for f in files}
    modules_out = []
    for key in sorted(index.modules):
        m = index.modules[key]
        modules_out.append({
            "name": m["name"], "path": m["path"], "file_count": m["file_count"],
            "loc": sum(loc_of.get(fp, 0) for fp in m["files"]),
            "files": m["files"],
            "depends_on": sorted({dst for (src, dst) in edges if src == key}),
            "depended_by": sorted({src for (src, dst) in edges if dst == key}),
        })

    primary = lang_counter.most_common(1)
    code_langs_sorted = sorted(((l, n) for l, n in lang_counter.items() if l in CODE_LANGS), key=lambda x: -x[1])
    tests = [f for f in files if f.get("test")]
    facts = {
        "schema": "encorelab.facts/1",
        "encorelab_version": __version__,
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "project_root": str(root),
        "git": _git_info(root),
        # la carpeta de la versión nueva, si existe: `scanned` dice si entró en estos hechos (solo cuando es el sistema)
        "new_version": {"folder": product, "scanned": skip is None} if product else None,
        "totals": {
            "files": len(files),
            "code_files": len(code_files),
            "test_files": len(tests),
            "loc": sum(lang_loc.values()),
            "bytes": sum(f["bytes"] for f in files),
        },
        "languages": [{"name": l, "files": n, "loc": lang_loc[l], "kind": "code" if l in CODE_LANGS else ("config" if l in CONFIG_LANGS else "other")}
                      for l, n in lang_counter.most_common()],
        "primary_language": code_langs_sorted[0][0] if code_langs_sorted else (primary[0][0] if primary else None),
        "manifests": manifests,
        "external_imports": [{"name": k, "refs": v} for k, v in external.most_common(60)],
        "entry_points": [{"path": f["path"], "type": f["entry_type"]} for f in files if f.get("entry_type")],
        "database_hints": [{"path": f["path"], "type": f["db_hint"]} for f in files if f.get("db_hint")],
        "test_summary": {
            "files": len(tests),
            "frameworks": _detect_test_frameworks(manifests, texts),
            "ratio": round(len(tests) / len(code_files), 3) if code_files else 0.0,
        },
        "modules": modules_out,
        "module_edges": [{"from": s, "to": d, "weight": w} for (s, d), w in sorted(edges.items())],
        "organization_suggestion": _organization_suggestion(files, index.modules),
        "files": files,
    }
    return facts


def _detect_test_frameworks(manifests: list[dict], texts: dict[str, str]) -> list[str]:
    names = {d["name"].lower() for m in manifests for d in m["dependencies"]}
    known = ["pytest", "unittest", "jest", "vitest", "mocha", "jasmine", "cypress", "playwright",
             "junit", "testng", "xunit", "nunit", "mstest", "rspec", "minitest", "phpunit", "go test",
             "cucumber", "behave", "karma"]
    found = [k for k in known if any(k.replace(" ", "") in n for n in names)]
    corpus = "\n".join(list(texts.values())[:300])
    if "import pytest" in corpus and "pytest" not in found:
        found.append("pytest")
    if "import unittest" in corpus and "unittest" not in found:
        found.append("unittest")
    if "func Test" in corpus and "go test" not in found:
        found.append("go test")
    return found


def load_facts(root: str | os.PathLike) -> dict:
    path = Path(root) / FACTS_FILE
    if not path.exists():
        raise FileNotFoundError(texto("facts_scanner.load_facts.no_existe_ejecute_encorelab_facts", facts_file=FACTS_FILE))
    return json.loads(path.read_text(encoding="utf-8"))


def save_facts(root: str | os.PathLike, facts: dict) -> Path:
    path = Path(root) / FACTS_FILE
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(facts, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return path


def facts_slice(facts: dict, module: str | None = None, max_files: int = 400) -> dict:
    """Recorte de hechos para un agente: evita cargar el inventario completo en contexto."""
    out = {k: v for k, v in facts.items() if k != "files"}
    if module:
        mods = [m for m in facts["modules"] if m["path"] == module or m["name"] == module]
        out["modules"] = mods
        wanted = {f for m in mods for f in m["files"]}
        out["files"] = [f for f in facts["files"] if f["path"] in wanted][:max_files]
        out["module_edges"] = [e for e in facts["module_edges"] if e["from"] in {m["path"] for m in mods} or e["to"] in {m["path"] for m in mods}]
    else:
        out["modules"] = [{k: v for k, v in m.items() if k != "files"} for m in facts["modules"]]
    return out
