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
from .idioma import constantes, count, texto

_K = constantes(globals(), "security")

SEVERITIES = ("critica", "alta", "media", "baja")
BLOCKING = ("critica", "alta")
# Cómo se muestra cada severidad, aquí y en `encorelab db` y `encorelab review`. Se guarda la clave.
SEVERITY_NAME = _K("SEVERITY_NAME", lambda: {
    "critica": texto("security.severity_name.critica"),
    "alta": texto("security.severity_name.alta"),
    "media": texto("security.severity_name.media"),
    "baja": texto("security.severity_name.baja"),
})


def severity_name(severity):
    """Cómo se muestra una severidad. Una que no se conoce sale tal cual."""
    return SEVERITY_NAME.get(severity, severity) if isinstance(severity, str) else severity


SCOPES = ("legacy", "target")

SKIP_DIRS = {".git", "node_modules", ".venv", "venv", "env", "__pycache__", ".pytest_cache", "dist", "build",
             ".mypy_cache", ".tox", ".idea", ".vscode", "vendor", "coverage", ".next", ".nuxt", ".claude", ".agents", ".codex", ".gemini", ENCORE_DIR}
TEXT_EXT = {".py", ".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs", ".java", ".kt", ".cs", ".go", ".rb", ".php", ".rs",
            ".c", ".cpp", ".h", ".swift", ".scala", ".sh", ".bash", ".ps1", ".sql", ".yml", ".yaml", ".json", ".toml",
            ".ini", ".cfg", ".conf", ".env", ".properties", ".xml", ".html", ".htm", ".vue", ".svelte", ".tf", ".dockerfile"}
TEXT_NAMES = {"Dockerfile", ".env", "docker-compose.yml", "Makefile"}
MAX_BYTES = 1_000_000

# (id, severidad, descripción, regex, reparación). Las reglas se aplican línea a línea.
RULES: list[tuple[str, str, str, str, str]] = _K("RULES", lambda: [
    ("SEC-SECRET-PRIVKEY", "critica", texto("security.rules.0.sec_secret_privkey.2"),
        r"-----BEGIN (?:RSA |EC |DSA |OPENSSH |PGP )?PRIVATE KEY-----",
     texto("security.rules.0.sec_secret_privkey.4")),
    ("SEC-SECRET-AWS", "critica", texto("security.rules.1.sec_secret_aws.2"), r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b",
     texto("security.rules.1.sec_secret_aws.4")),
    ("SEC-SECRET-TOKEN", "critica", texto("security.rules.2.sec_secret_token.2"),
     r"\b(?:ghp_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,}|xox[baprs]-[A-Za-z0-9-]{10,}|sk-(?:ant-|proj-)?[A-Za-z0-9_\-]{20,}|sk_live_[A-Za-z0-9]{20,}|AIza[0-9A-Za-z_\-]{35})",
     texto("security.rules.2.sec_secret_token.4")),
    ("SEC-SECRET-ASSIGN", "alta", texto("security.rules.3.sec_secret_assign.2"),
     r"""(?i)\b(?:password|passwd|pwd|secret|api[_-]?key|access[_-]?token|auth[_-]?token|client[_-]?secret)\b\s*[:=]\s*["'][^"'\s]{6,}["']""",
     texto("security.rules.3.sec_secret_assign.4")),
    ("SEC-EVAL", "alta", texto("security.rules.4.sec_eval.2"), r"(?<![\w.])(?:eval|exec)\s*\(",
     texto("security.rules.4.sec_eval.4")),
    ("SEC-SHELL", "alta", texto("security.rules.5.sec_shell.2"),
     r"(?:os\.system\s*\(|subprocess\.\w+\([^)]*shell\s*=\s*True|child_process\.exec(?:Sync)?\s*\(|Runtime\.getRuntime\(\)\.exec|shell_exec\s*\(|\bpassthru\s*\()",
     texto("security.rules.5.sec_shell.4")),
    ("SEC-SQL-CONCAT", "alta", texto("security.rules.6.sec_sql_concat.2"),
     r"""(?i)["'`]\s*(?:SELECT|INSERT|UPDATE|DELETE)\b[^"'`]*["'`]\s*(?:\+|%|\.format\(|\$\{)|f["'](?:SELECT|INSERT|UPDATE|DELETE)\b[^"']*\{""",
     texto("security.rules.6.sec_sql_concat.4")),
    ("SEC-DESERIALIZE", "alta", texto("security.rules.7.sec_deserialize.2"),
        r"(?:pickle\.loads?\s*\(|yaml\.load\s*\((?![^)]*SafeLoader)|unserialize\s*\(|ObjectInputStream)",
        # encorelab: ignore (patrón)
     texto("security.rules.7.sec_deserialize.4")),
    ("SEC-TLS-OFF", "alta", texto("security.rules.8.sec_tls_off.2"),
        r"(?:verify\s*=\s*False|rejectUnauthorized\s*:\s*false|InsecureSkipVerify\s*:\s*true|CURLOPT_SSL_VERIFYPEER\s*,\s*(?:0|false))",
     texto("security.rules.8.sec_tls_off.4")),
    ("SEC-XSS", "media", texto("security.rules.9.sec_xss.2"),
        r"(?:\.innerHTML\s*=|document\.write\s*\(|dangerouslySetInnerHTML|\|\s*safe\b|mark_safe\s*\()",
        # encorelab: ignore (patrón)
     texto("security.rules.9.sec_xss.4")),
    ("SEC-WEAK-HASH", "media", texto("security.rules.10.sec_weak_hash.2"),
        r"(?i)(?:\bmd5\s*\(|hashlib\.(?:md5|sha1)\s*\(|MessageDigest\.getInstance\(\s*[\"'](?:MD5|SHA-?1)[\"'])",
     texto("security.rules.10.sec_weak_hash.4")),
    ("SEC-DEBUG", "media", texto("security.rules.11.sec_debug.2"),
        r"""(?i)^\s*(?:DEBUG\s*=\s*True|app\.run\([^)]*debug\s*=\s*True|["']?debug["']?\s*:\s*true)""",
     texto("security.rules.11.sec_debug.4")),
    ("SEC-CORS-ANY", "media", texto("security.rules.12.sec_cors_any.2"),
        r"""(?i)(?:Access-Control-Allow-Origin["']?\s*[:,]\s*["']\*|origin\s*:\s*["']\*["']|CORS_ORIGIN_ALLOW_ALL\s*=\s*True)""",
     texto("security.rules.12.sec_cors_any.4")),
    ("SEC-HTTP", "baja", texto("security.rules.13.sec_http.2"),
        r"""["']http://(?!localhost|127\.0\.0\.1|0\.0\.0\.0|\[::1\]|example\.|www\.w3\.org|schemas\.)[^"'\s]+""",
     texto("security.rules.13.sec_http.4")),
    ("SEC-RANDOM", "baja", texto("security.rules.14.sec_random.2"),
     r"(?i)(?:token|password|secret|otp|salt)\w*\s*=\s*.*\b(?:Math\.random\(|random\.random\(|random\.randint\()",
     texto("security.rules.14.sec_random.4")),
])
_COMPILED = _K("_COMPILED", lambda: [(i, s, d, re.compile(rx), fix) for i, s, d, rx, fix in RULES])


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


ONLY_PERSON = _K("ONLY_PERSON")


def accept(root: str | os.PathLike, finding_id: str, note: str, by: str = "human") -> dict:
    """Una persona acepta el riesgo de un hallazgo. Queda escrito quién firmó; un agente no puede firmar."""
    by = "human" if by == "persona" else by        # así se guardaba hasta la 1.4
    if by != "human":
        raise ValueError(ONLY_PERSON)
    if len((note or "").strip()) < 10:
        raise ValueError(texto("security.accept.explica_por_que_se_acepta"))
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
        raise ValueError(texto("security.run.alcance_invalido_use_legacy_o", scope=scope))
    root = Path(root)
    base = scope_base(root, scope)
    if not base.exists():
        raise FileNotFoundError(texto("security.run.no_existe_nada_que_revisar",
              relative_to=base.relative_to(root) if base != root else base))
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
    title = texto("security.render.legado_solo_alerta") if rep["scope"] == "legacy" else texto("security.render.codigo_nuevo_antes_de_la")
    c = rep["counts"]
    lines = [texto("security.render.escaneo_de_seguridad", title=title), "",
             texto("security.render.generado_por_encorelab_security_el", at=rep['at'], base=rep['base']), "",
             count(rep["total"], texto("security.render.un_hallazgo", critica=c["critica"], alta=c["alta"], media=c["media"],
                                       baja=c["baja"]),
                   texto("security.render.hallazgos_critica_alta_media_baja",
                         total=rep['total'], critica=c['critica'], alta=c['alta'], media=c['media'], baja=c['baja'])), ""]
    if rep["scope"] == "target":
        lines += [(texto("security.render.sin_hallazgos_criticos_o_altos") if rep["ok"] else
                   texto("security.render.hallazgo_s_critico_s_o", open_blocking=rep['open_blocking'])), ""]
    if not rep["findings"]:
        return "\n".join(lines + [texto("security.render.sin_hallazgos"), ""])
    lines += [texto("security.render.id_severidad_hallazgo_donde_como"), "|---|---|---|---|---|"]
    for f in rep["findings"]:
        sev = severity_name(f["severity"]) + (texto("security.render.aceptado") if f.get("accepted") else "")
        lines.append(f"| `{f['id']}` | {sev} | {f['title']}: `{f['snippet'].replace('|', '¦')}` | `{f['path']}:{f['line']}` | {f['fix']} |")
    return "\n".join(lines + [""])


def gate_reasons(root: str | os.PathLike, scope: str) -> list[str]:
    """Razones por las que la ronda (legacy) o el control (target) de El Sereno no cierran."""
    root = Path(root)
    name = "security-legacy.json" if scope == "legacy" else "security-target.json"
    rep = _read_json(root / ENCORE_DIR / name)
    cmd = "encorelab security" + ("" if scope == "legacy" else " --target")
    if rep is None:
        return [texto("security.gate_reasons.el_sereno_falta_el_escaneo", cmd=cmd)]
    if scope == "legacy":
        return []
    acc = accepted(root)
    open_b = [f for f in rep.get("findings", []) if f.get("severity") in BLOCKING and f.get("id") not in acc]
    if open_b:
        ids = ", ".join(f["id"] for f in open_b[:5]) + (" …" if len(open_b) > 5 else "")
        # sin preguntas (piloto o etapa) no se sugiere aceptar: esa salida es solo de la persona
        way = (texto("security.gate_reasons.aceptar_un_riesgo_es_solo")
               if decides_alone(_state(root)) else
               texto("security.gate_reasons.o_que_una_persona_acepte"))
        return [texto("security.gate_reasons.el_sereno_hallazgo_s_critico", n_open_b=len(open_b), ids=ids, cmd=cmd, way=way)]
    return []
