"""Parseo determinista de manifiestos de dependencias (sin instalar nada)."""
from __future__ import annotations

import json
import re
from pathlib import Path

from ..db import decode_text


def _read(path: Path) -> str:
    """Texto de un manifiesto, venga como venga de Windows.

    Un ``package.json`` guardado con BOM de UTF-8 daba cero dependencias, y un ``requirements.txt`` creado con
    ``pip freeze > requirements.txt`` en PowerShell 5.1 (UTF-16) también. ``decode_text`` respeta el BOM.
    """
    return decode_text(path.read_bytes())


def _pkg_json(path: Path) -> list[dict]:
    try:
        data = json.loads(_read(path))
    except json.JSONDecodeError:
        return []
    out = []
    for section, scope in (("dependencies", "runtime"), ("devDependencies", "dev"),
                           ("peerDependencies", "peer"), ("optionalDependencies", "optional")):
        for name, ver in (data.get(section) or {}).items():
            out.append({"name": name, "version": str(ver), "scope": scope})
    return out


def _requirements(path: Path) -> list[dict]:
    out = []
    for line in _read(path).split("\n"):
        line = line.split("#", 1)[0].strip()
        if not line or line.startswith(("-", "git+", "http")):
            continue
        m = re.match(r"^([A-Za-z0-9_.\-\[\]]+)\s*([=<>!~]=?\s*[^;]+)?", line)
        if m:
            out.append({"name": m.group(1), "version": (m.group(2) or "").strip() or "*", "scope": "runtime"})
    return out


def _pyproject(path: Path) -> list[dict]:
    text = _read(path)
    out = []
    # [project] dependencies = [...]
    m = re.search(r"^dependencies\s*=\s*\[(.*?)\]", text, re.S | re.M)
    if m:
        for item in re.findall(r"[\"']([^\"']+)[\"']", m.group(1)):
            mm = re.match(r"^([A-Za-z0-9_.\-\[\]]+)\s*(.*)$", item)
            if mm:
                out.append({"name": mm.group(1), "version": mm.group(2).strip() or "*", "scope": "runtime"})
    # [tool.poetry.dependencies]
    m = re.search(r"^\[tool\.poetry\.dependencies\]\n(.*?)(?=^\[|\Z)", text, re.S | re.M)
    if m:
        for line in m.group(1).splitlines():
            mm = re.match(r"^([A-Za-z0-9_.\-]+)\s*=\s*(.+)$", line.strip())
            if mm and mm.group(1) != "python":
                out.append({"name": mm.group(1), "version": mm.group(2).strip().strip('"'), "scope": "runtime"})
    return out


def _go_mod(path: Path) -> list[dict]:
    out = []
    text = _read(path)
    for name, ver in re.findall(r"^\s*([\w./\-]+\.[\w./\-]+)\s+(v[\w.\-+]+)", text, re.M):
        out.append({"name": name, "version": ver, "scope": "runtime"})
    return out


def _pom(path: Path) -> list[dict]:
    text = _read(path)
    out = []
    for block in re.findall(r"<dependency>(.*?)</dependency>", text, re.S):
        g = re.search(r"<groupId>(.*?)</groupId>", block)
        a = re.search(r"<artifactId>(.*?)</artifactId>", block)
        v = re.search(r"<version>(.*?)</version>", block)
        s = re.search(r"<scope>(.*?)</scope>", block)
        if a:
            out.append({"name": f"{g.group(1) + ':' if g else ''}{a.group(1)}",
                        "version": v.group(1) if v else "*", "scope": s.group(1) if s else "runtime"})
    return out


def _gradle(path: Path) -> list[dict]:
    text = _read(path)
    out = []
    for scope, coord in re.findall(r"^\s*(implementation|api|compile|testImplementation|runtimeOnly)\s*\(?\s*['\"]([^'\"]+)['\"]", text, re.M):
        parts = coord.split(":")
        name = ":".join(parts[:2]) if len(parts) >= 2 else coord
        ver = parts[2] if len(parts) >= 3 else "*"
        out.append({"name": name, "version": ver, "scope": "dev" if "test" in scope.lower() else "runtime"})
    return out


def _gemfile(path: Path) -> list[dict]:
    out = []
    for name, ver in re.findall(r"^\s*gem\s+['\"]([^'\"]+)['\"](?:\s*,\s*['\"]([^'\"]+)['\"])?", _read(path), re.M):
        out.append({"name": name, "version": ver or "*", "scope": "runtime"})
    return out


def _cargo(path: Path) -> list[dict]:
    text = _read(path)
    out = []
    for section, scope in (("dependencies", "runtime"), ("dev-dependencies", "dev")):
        m = re.search(rf"^\[{section}\]\n(.*?)(?=^\[|\Z)", text, re.S | re.M)
        if not m:
            continue
        for line in m.group(1).splitlines():
            mm = re.match(r"^([A-Za-z0-9_\-]+)\s*=\s*(.+)$", line.strip())
            if mm:
                ver = mm.group(2)
                vm = re.search(r"version\s*=\s*\"([^\"]+)\"", ver) or re.match(r"^\"([^\"]+)\"", ver)
                out.append({"name": mm.group(1), "version": vm.group(1) if vm else ver, "scope": scope})
    return out


def _composer(path: Path) -> list[dict]:
    try:
        data = json.loads(_read(path))
    except json.JSONDecodeError:
        return []
    out = []
    for section, scope in (("require", "runtime"), ("require-dev", "dev")):
        for name, ver in (data.get(section) or {}).items():
            out.append({"name": name, "version": str(ver), "scope": scope})
    return out


def _csproj(path: Path) -> list[dict]:
    text = _read(path)
    return [{"name": n, "version": v or "*", "scope": "runtime"}
            for n, v in re.findall(r"<PackageReference\s+Include=\"([^\"]+)\"(?:\s+Version=\"([^\"]+)\")?", text)]


PARSERS = {
    "package.json": _pkg_json,
    "requirements.txt": _requirements,
    "requirements-dev.txt": _requirements,
    "pyproject.toml": _pyproject,
    "go.mod": _go_mod,
    "pom.xml": _pom,
    "build.gradle": _gradle,
    "build.gradle.kts": _gradle,
    "Gemfile": _gemfile,
    "Cargo.toml": _cargo,
    "composer.json": _composer,
}


def parse_manifest(path: Path, rel: str) -> dict | None:
    name = path.name
    parser = PARSERS.get(name)
    if parser is None and (name.endswith(".csproj") or name.endswith(".fsproj")):
        parser = _csproj
    if parser is None:
        return None
    try:
        deps = parser(path)
    except OSError:
        deps = []
    manager = {
        "package.json": "npm", "requirements.txt": "pip", "requirements-dev.txt": "pip",
        "pyproject.toml": "pip/poetry", "go.mod": "go modules", "pom.xml": "maven",
        "build.gradle": "gradle", "build.gradle.kts": "gradle", "Gemfile": "bundler",
        "Cargo.toml": "cargo", "composer.json": "composer",
    }.get(name, "nuget" if name.endswith("proj") else "unknown")
    return {"path": rel, "manager": manager, "dependencies": deps}
