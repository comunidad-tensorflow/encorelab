"""El Sereno, parte determinista: escaneo de seguridad sin IA y compuerta de las dos rondas.

Dos alcances:

- ``legacy`` (ronda): revisa el sistema original. **Solo alerta**: el legado nunca se toca; cada hallazgo
  se convierte en requisito de la versión nueva. La compuerta exige que el escaneo exista y que El Sereno
  haya escrito ``<output>/seguridad/legado.md``.
- ``target`` (control): revisa el código nuevo antes de la entrega. La compuerta **no deja pasar** hallazgos
  críticos o altos abiertos, salvo que una persona los acepte con ``encorelab security accept``.

El escaneo busca patrones conocidos (secretos, funciones peligrosas, configuración insegura). No reemplaza
una auditoría: es el piso que el kernel puede comprobar. El agente ``encore-sereno`` agrega el juicio
(OWASP Top 10, autenticación, permisos, datos personales) como claims con evidencia.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path

from . import DEFAULT_NEXT, DEFAULT_OUTPUT, ENCORE_DIR
from .claims.verify import split_lines
from .state.machine import decides_alone

SEVERITIES = ("critica", "alta", "media", "baja")
BLOCKING = ("critica", "alta")
SCOPES = ("legacy", "target")

SKIP_DIRS = {".git", "node_modules", ".venv", "venv", "env", "__pycache__", ".pytest_cache", "dist", "build",
             ".mypy_cache", ".tox", ".idea", ".vscode", "vendor", "coverage", ".next", ".nuxt", ".claude", ".agents", ".codex", ".gemini", ENCORE_DIR}
TEXT_EXT = {".py", ".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs", ".java", ".kt", ".cs", ".go", ".rb", ".php", ".rs",
            ".c", ".cpp", ".h", ".swift", ".scala", ".sh", ".bash", ".ps1", ".sql", ".yml", ".yaml", ".json", ".toml",
            ".ini", ".cfg", ".conf", ".env", ".properties", ".xml", ".html", ".htm", ".vue", ".svelte", ".tf", ".dockerfile"}
TEXT_NAMES = {"Dockerfile", ".env", "docker-compose.yml", "Makefile"}
MAX_BYTES = 1_000_000

# (id, severidad, descripción, regex, reparación). Las reglas se aplican línea a línea.
RULES: list[tuple[str, str, str, str, str]] = [
    ("SEC-SECRET-PRIVKEY", "critica", "Clave privada en el código", r"-----BEGIN (?:RSA |EC |DSA |OPENSSH |PGP )?PRIVATE KEY-----",
     "Sacar la clave del repositorio, rotarla y leerla desde un gestor de secretos."),
    ("SEC-SECRET-AWS", "critica", "Llave de acceso de AWS", r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b",
     "Revocar la llave en AWS y usar roles o variables de entorno."),
    ("SEC-SECRET-TOKEN", "critica", "Token de servicio (GitHub, Slack, OpenAI, Anthropic, Stripe, Google)",
     r"\b(?:ghp_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,}|xox[baprs]-[A-Za-z0-9-]{10,}|sk-(?:ant-|proj-)?[A-Za-z0-9_\-]{20,}|sk_live_[A-Za-z0-9]{20,}|AIza[0-9A-Za-z_\-]{35})",
     "Revocar el token y leerlo desde variables de entorno o un gestor de secretos."),
    ("SEC-SECRET-ASSIGN", "alta", "Contraseña o clave escrita en el código",
     r"""(?i)\b(?:password|passwd|pwd|secret|api[_-]?key|access[_-]?token|auth[_-]?token|client[_-]?secret)\b\s*[:=]\s*["'][^"'\s]{6,}["']""",
     "Mover el valor a una variable de entorno o gestor de secretos; nunca versionarlo."),
    ("SEC-EVAL", "alta", "Ejecución dinámica de código (eval/exec)", r"(?<![\w.])(?:eval|exec)\s*\(",
     "Eliminar eval/exec; usar un parser o un mapa explícito de operaciones permitidas."),
    ("SEC-SHELL", "alta", "Comando de sistema con shell (inyección de comandos)",
     r"(?:os\.system\s*\(|subprocess\.\w+\([^)]*shell\s*=\s*True|child_process\.exec(?:Sync)?\s*\(|Runtime\.getRuntime\(\)\.exec|shell_exec\s*\(|\bpassthru\s*\()",
     "Usar la API sin shell con la lista de argumentos y validar cada entrada."),
    ("SEC-SQL-CONCAT", "alta", "SQL armado concatenando texto (inyección SQL)",
     r"""(?i)["'`]\s*(?:SELECT|INSERT|UPDATE|DELETE)\b[^"'`]*["'`]\s*(?:\+|%|\.format\(|\$\{)|f["'](?:SELECT|INSERT|UPDATE|DELETE)\b[^"']*\{""",
     "Usar consultas parametrizadas o el ORM; nunca concatenar entradas."),
    ("SEC-DESERIALIZE", "alta", "Deserialización insegura", r"(?:pickle\.loads?\s*\(|yaml\.load\s*\((?![^)]*SafeLoader)|unserialize\s*\(|ObjectInputStream)",  # encorelab: ignore (patrón)
     "Usar formatos seguros (JSON) o yaml.safe_load; nunca deserializar datos no confiables."),
    ("SEC-TLS-OFF", "alta", "Verificación TLS desactivada", r"(?:verify\s*=\s*False|rejectUnauthorized\s*:\s*false|InsecureSkipVerify\s*:\s*true|CURLOPT_SSL_VERIFYPEER\s*,\s*(?:0|false))",
     "Mantener la verificación de certificados; usar un CA propio si hace falta."),
    ("SEC-XSS", "media", "HTML insertado sin escapar (XSS)", r"(?:\.innerHTML\s*=|document\.write\s*\(|dangerouslySetInnerHTML|\|\s*safe\b|mark_safe\s*\()",  # encorelab: ignore (patrón)
     "Usar textContent o el escape del framework; sanitizar si el HTML es necesario."),
    ("SEC-WEAK-HASH", "media", "Hash débil (MD5/SHA-1)", r"(?i)(?:\bmd5\s*\(|hashlib\.(?:md5|sha1)\s*\(|MessageDigest\.getInstance\(\s*[\"'](?:MD5|SHA-?1)[\"'])",
     "Para contraseñas usar bcrypt, scrypt o Argon2; para integridad, SHA-256 o superior."),
    ("SEC-DEBUG", "media", "Modo depuración activado", r"""(?i)^\s*(?:DEBUG\s*=\s*True|app\.run\([^)]*debug\s*=\s*True|["']?debug["']?\s*:\s*true)""",
     "Desactivar el modo depuración fuera de desarrollo y leerlo desde configuración."),
    ("SEC-CORS-ANY", "media", "CORS abierto a cualquier origen", r"""(?i)(?:Access-Control-Allow-Origin["']?\s*[:,]\s*["']\*|origin\s*:\s*["']\*["']|CORS_ORIGIN_ALLOW_ALL\s*=\s*True)""",
     "Limitar los orígenes permitidos a una lista explícita."),
    ("SEC-HTTP", "baja", "URL sin cifrar (http://)", r"""["']http://(?!localhost|127\.0\.0\.1|0\.0\.0\.0|\[::1\]|example\.|www\.w3\.org|schemas\.)[^"'\s]+""",
     "Usar https en todas las conexiones externas."),
    ("SEC-RANDOM", "baja", "Aleatorio no criptográfico en contexto sensible",
     r"(?i)(?:token|password|secret|otp|salt)\w*\s*=\s*.*\b(?:Math\.random\(|random\.random\(|random\.randint\()",
     "Usar secrets (Python) o crypto.randomBytes / crypto.getRandomValues."),
]
_COMPILED = [(i, s, d, re.compile(rx), fix) for i, s, d, rx, fix in RULES]


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _read_json(p: Path):
    try:
        return json.loads(p.read_bytes())      # desde bytes: vale con BOM y en UTF-16 (lo que guarda PowerShell 5.1)
    except (OSError, UnicodeDecodeError, ValueError):
        return None


def _mask(line: str) -> str:
    """Muestra la línea sin revelar el secreto: deja los primeros 4 caracteres de cada valor largo."""
    s = line.strip()
    s = re.sub(r"([\"'])([^\"']{4})[^\"']{4,}([\"'])", r"\1\2…\3", s)
    s = re.sub(r"\b((?:AKIA|ASIA|ghp_|github_pat_|xox[baprs]-|sk-|sk_live_|AIza)[A-Za-z0-9]{0,2})[A-Za-z0-9_\-]{6,}", r"\1…", s)
    return s[:160]


def _is_text(p: Path) -> bool:
    return p.suffix.lower() in TEXT_EXT or p.name in TEXT_NAMES or p.name.startswith(".env")


def scan(base: str | os.PathLike, exclude: tuple[str, ...] = ()) -> list[dict]:
    """Recorre ``base`` y devuelve los hallazgos, ordenados por severidad, archivo y línea."""
    base = Path(base)
    out: list[dict] = []
    skip_prefix = tuple(e.rstrip("/") + "/" for e in exclude)
    for dirpath, dirnames, filenames in os.walk(base):
        rel_dir = Path(dirpath).relative_to(base).as_posix()
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS and not d.startswith("_encore")
                       and not (f"{rel_dir}/{d}/" if rel_dir != "." else f"{d}/").startswith(skip_prefix)]
        for fn in filenames:
            p = Path(dirpath) / fn
            if not _is_text(p):
                continue
            try:
                if p.stat().st_size > MAX_BYTES:
                    continue
                # mismas líneas que ve un editor: splitlines() también corta en salto de página o U+2028 y corre la numeración
                lines = split_lines(p.read_text(encoding="utf-8", errors="ignore"))
            except OSError:
                continue
            rel = p.relative_to(base).as_posix()
            for n, line in enumerate(lines, 1):
                if "encorelab: ignore" in line or "nosec" in line:
                    continue
                for rid, sev, desc, rx, fix in _COMPILED:
                    if rx.search(line):
                        fid = "S-" + hashlib.sha1(f"{rid}:{rel}:{line.strip()}".encode()).hexdigest()[:8]  # encorelab: ignore (solo un id)
                        out.append({"id": fid, "rule": rid, "severity": sev, "title": desc, "path": rel, "line": n,
                                    "snippet": _mask(line), "fix": fix})
    rank = {s: i for i, s in enumerate(SEVERITIES)}
    out.sort(key=lambda f: (rank[f["severity"]], f["path"], f["line"]))
    return out


def _state(root: Path) -> dict:
    return _read_json(root / ENCORE_DIR / "state.json") or {}


def scope_base(root: str | os.PathLike, scope: str) -> Path:
    root = Path(root)
    if scope == "target":
        return root / str(_state(root).get("next_folder") or DEFAULT_NEXT).replace("\\", "/")
    return root


def accepted(root: str | os.PathLike) -> dict:
    return _read_json(Path(root) / ENCORE_DIR / "security-accepted.json") or {}


ONLY_PERSON = ("aceptar un riesgo es solo de la persona (`--by human`): el agente corrige el hallazgo y vuelve a correr "
               "el escaneo")


def accept(root: str | os.PathLike, finding_id: str, note: str, by: str = "human") -> dict:
    """Una persona acepta el riesgo de un hallazgo. Queda escrito quién firmó; un agente no puede firmar."""
    by = "human" if by == "persona" else by        # así se guardaba hasta la 1.4
    if by != "human":
        raise ValueError(ONLY_PERSON)
    if len((note or "").strip()) < 10:
        raise ValueError("explica por qué se acepta el riesgo (mínimo 10 caracteres)")
    root = Path(root)
    acc = accepted(root)
    acc[finding_id] = {"note": note.strip(), "by": by, "at": _now()}
    p = root / ENCORE_DIR / "security-accepted.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(acc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return acc


def run(root: str | os.PathLike, scope: str = "legacy") -> dict:
    """Escanea el alcance pedido, guarda ``.encorelab/security-<scope>.json`` y el resumen Markdown."""
    if scope not in SCOPES:
        raise ValueError(f"alcance inválido '{scope}' (use legacy o target)")
    root = Path(root)
    base = scope_base(root, scope)
    if not base.exists():
        raise FileNotFoundError(f"no existe {base.relative_to(root) if base != root else base}: nada que revisar")
    findings = scan(base)
    acc = accepted(root)
    for f in findings:
        f["accepted"] = f["id"] in acc
    counts = {s: sum(1 for f in findings if f["severity"] == s) for s in SEVERITIES}
    open_blocking = [f for f in findings if f["severity"] in BLOCKING and not f["accepted"]]
    rep = {"schema": "encorelab.security/1", "scope": scope, "at": _now(),
           "base": "." if base == root else base.relative_to(root).as_posix(),
           "counts": counts, "total": len(findings), "open_blocking": len(open_blocking),
           "ok": scope == "legacy" or not open_blocking, "findings": findings}
    out = root / ENCORE_DIR / f"security-{'legacy' if scope == 'legacy' else 'target'}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(rep, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    output = _state(root).get("output_folder") or DEFAULT_OUTPUT
    md = root / output / "seguridad" / f"escaneo-{'legado' if scope == 'legacy' else 'entrega'}.md"
    md.parent.mkdir(parents=True, exist_ok=True)
    md.write_text(render(rep), encoding="utf-8")
    rep["markdown"] = md.relative_to(root).as_posix()
    return rep


def render(rep: dict) -> str:
    title = "legado (solo alerta)" if rep["scope"] == "legacy" else "código nuevo (antes de la entrega)"
    c = rep["counts"]
    lines = [f"# Escaneo de seguridad · {title}", "",
             f"_Generado por `encorelab security` el {rep['at']}. Alcance: `{rep['base']}`. "
             "Escaneo determinista de patrones; El Sereno agrega el análisis._", "",
             f"**{rep['total']} hallazgos** · crítica {c['critica']} · alta {c['alta']} · media {c['media']} · baja {c['baja']}", ""]
    if rep["scope"] == "target":
        lines += [("✓ Sin hallazgos críticos o altos abiertos." if rep["ok"] else
                   f"✗ {rep['open_blocking']} hallazgo(s) crítico(s) o alto(s) abiertos: la entrega no cierra."), ""]
    if not rep["findings"]:
        return "\n".join(lines + ["_Sin hallazgos._", ""])
    lines += ["| ID | Severidad | Hallazgo | Dónde | Cómo repararlo |", "|---|---|---|---|---|"]
    for f in rep["findings"]:
        sev = f["severity"] + (" (aceptado)" if f.get("accepted") else "")
        lines.append(f"| `{f['id']}` | {sev} | {f['title']}: `{f['snippet'].replace('|', '¦')}` | `{f['path']}:{f['line']}` | {f['fix']} |")
    return "\n".join(lines + [""])


def gate_reasons(root: str | os.PathLike, scope: str) -> list[str]:
    """Razones por las que la ronda (legacy) o el control (target) de El Sereno no cierran."""
    root = Path(root)
    name = "security-legacy.json" if scope == "legacy" else "security-target.json"
    rep = _read_json(root / ENCORE_DIR / name)
    cmd = "encorelab security" + ("" if scope == "legacy" else " --target")
    if rep is None:
        return [f"El Sereno: falta el escaneo (`{cmd}`)"]
    if scope == "legacy":
        return []
    acc = accepted(root)
    open_b = [f for f in rep.get("findings", []) if f.get("severity") in BLOCKING and f.get("id") not in acc]
    if open_b:
        ids = ", ".join(f["id"] for f in open_b[:5]) + (" …" if len(open_b) > 5 else "")
        # sin preguntas (piloto o etapa) no se sugiere aceptar: esa salida es solo de la persona
        way = ("Aceptar un riesgo es solo de la persona: si no se puede corregir, aterriza con un handoff `blocked`"
               if decides_alone(_state(root)) else
               "O que una persona acepte el riesgo con `encorelab security accept <id> --note …`")
        return [f"El Sereno: {len(open_b)} hallazgo(s) crítico(s) o alto(s) sin corregir en el código nuevo ({ids}). "
                f"Corrige y vuelve a correr `{cmd}`. {way}"]
    return []
