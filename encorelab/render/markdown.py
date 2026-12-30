"""Render determinista de Markdown a partir de claims y hechos.

Las specs por unidad (``<output>/units/<unit>/requirements.md`` y ``design.md``)
mezclan prosa del Writer con un bloque generado por el kernel, delimitado por
marcadores. El kernel solo reescribe lo que está entre los marcadores; la prosa
del agente fuera de ellos se conserva. Así la narrativa es del LLM y la tabla de
afirmaciones (con su confianza verificada) es de la máquina.
"""
from __future__ import annotations

import os
import re
import sys
import unicodedata
from collections import Counter
from datetime import datetime
from pathlib import Path

from ..brief import name_digest, safe_path
from ..claims.model import EMOJI, LABEL_ES, Claim

BEGIN = "<!-- encorelab:claims:begin -->"
END = "<!-- encorelab:claims:end -->"
GENERATED_NOTE = "> Bloque generado por `encorelab render` a partir de `claims/`. No editar a mano: edite las claims."

KIND_SECTIONS = {
    "requirements.md": [
        ("Reglas de negocio", ["business_rule"]),
        ("Requisitos funcionales", ["requirement"]),
        ("Requisitos no funcionales", ["nfr"]),
        ("Permisos y roles", ["permission"]),
        ("Cachos (validación humana)", ["__gap__"]),
    ],
    "design.md": [
        ("Entidades y datos", ["entity", "data"]),
        ("Funciones y algoritmos", ["function"]),
        ("Flujos", ["flow", "state_machine"]),
        ("Contratos e integraciones", ["contract", "integration", "ui"]),
        ("Decisiones y deuda", ["decision", "debt", "other"]),
    ],
}


def _evref(c: Claim) -> str:
    refs = [f"`{e.ref()}`" for e in c.evidence[:3]]
    if len(c.evidence) > 3:
        refs.append(f"+{len(c.evidence) - 3}")
    return ", ".join(refs) if refs else "—"


def _table(claims: list[Claim]) -> str:
    rows = ["| ID | Afirmación | Confianza | Evidencia |", "|----|------------|-----------|-----------|"]
    for c in claims:
        st = c.statement.replace("|", "\\|").replace("\n", " ")
        if c.confidence == "gap" and c.question:
            q = c.question.replace("|", "\\|")
            st += f" — **Pregunta:** {q}"
        if c.blocking:
            st += " ⛔"
        rows.append(f"| {c.id} | {st} | {c.emoji()} {LABEL_ES[c.confidence]} | {_evref(c)} |")
    return "\n".join(rows)


def render_unit_block(unit: str, claims: list[Claim], file_name: str) -> str:
    parts = [BEGIN, GENERATED_NOTE, ""]
    for title, kinds in KIND_SECTIONS[file_name]:
        if kinds == ["__gap__"]:
            sel = [c for c in claims if c.confidence == "gap"]
        else:
            sel = [c for c in claims if c.kind in kinds and c.confidence != "gap"]
        if not sel:
            continue
        parts.append(f"### {title}")
        parts.append(_table(sel))
        parts.append("")
    cc = Counter(c.confidence for c in claims)
    parts.append(f"_Resumen de la unidad `{unit}`: {EMOJI['confirmed']} {cc['confirmed']} · {EMOJI['inferred']} {cc['inferred']} · {EMOJI['gap']} {cc['gap']}_")
    parts.append(END)
    return "\n".join(parts)


def splice_block(existing: str | None, block: str, header: str) -> str:
    if existing and BEGIN in existing and END in existing:
        return re.sub(re.escape(BEGIN) + r".*?" + re.escape(END), lambda _: block, existing, count=1, flags=re.S)
    if existing:
        return existing.rstrip() + "\n\n" + block + "\n"
    return header + "\n\n" + block + "\n"


def unit_dir(unit: str) -> str:
    """Carpeta de una unidad dentro de ``units/``: relativa, con «/», y que existe igual en Windows, macOS y Linux.

    Si el nombre ya sirve como carpeta, es el mismo nombre: los proyectos ya renderizados no se mueven. Una unidad
    con «/» (``src/orders``) sigue siendo una carpeta dentro de otra, como en la 1.4. A las demás (``pagos:v2``,
    ``aux``, ``../x``, nombres que terminan en punto) se les cambia lo que Windows no acepta y se les agregan seis
    caracteres del hash del nombre, así dos unidades distintas no caen en la misma carpeta ni salen de ``units/``.
    """
    return safe_path(str(unit))


def _plain(unit: str) -> str:
    """El nombre de la unidad sin tramos vacíos ni «.»: la carpeta en la que la 1.4 la escribía (``src/orders/``,
    ``./src/orders`` y ``src//orders`` eran ``src/orders``)."""
    return "/".join(seg for seg in str(unit).split("/") if seg not in ("", "."))


def _listed(base: Path, rel: str) -> bool:
    """¿Existe ``rel`` bajo ``base`` escrito exactamente así, tramo por tramo?

    Mira el listado de cada carpeta en vez de ``exists()``: no confunde mayúsculas en Windows ni en macOS, no sigue
    un ``..`` y no toma por carpeta un nombre de dispositivo de Windows. Los tramos vacíos y «.» no cuentan.
    """
    cur = base
    segs = _plain(rel).split("/") if _plain(rel) else []
    if not segs:
        return False
    for seg in segs:
        try:
            if seg not in os.listdir(cur):
                return False
        except OSError:
            return False
        cur = cur / seg
    return True


def unit_dirs(units, base: Path | None = None) -> dict:
    """Unidad → carpeta dentro de ``base`` (``<output>/units``), sin que dos unidades distintas compartan carpeta.

    Parte de ``unit_dir`` y mira lo que ya hay en disco para no mover nada:

    - Una unidad con nombre poco portable que ya tiene su carpeta escrita tal cual (un proyecto renderizado con la
      1.4 en macOS o Linux) la sigue usando.
    - ``Pagos`` y ``pagos`` son la misma carpeta en Windows y en macOS, y la segunda borraría el bloque de la
      primera. Cuando dos carpetas solo difieren en mayúsculas, conserva el nombre la que ya existe escrita así (o
      la primera en orden alfabético, si ninguna existe) y a las otras se les agrega el hash de su nombre.
    """
    out = {}
    for u in units:
        out[u] = unit_dir(u)
        plain = _plain(u)                       # ``./pagos:v2`` ya está en disco como ``pagos:v2``
        if out[u] != plain and base is not None and _listed(base, plain):
            out[u] = plain
    groups: dict[str, list] = {}
    for u in sorted(out, key=str):
        groups.setdefault(unicodedata.normalize("NFC", out[u]).casefold(), []).append(u)
    for same in groups.values():
        if len(same) > 1:
            keep = [u for u in same if base is not None and _listed(base, out[u])] or same[:1]
            for u in same:
                if u not in keep:
                    out[u] = f"{out[u]}-{name_digest(str(u))}"
    return out


def render_units(output_dir: Path, claims: list[Claim]) -> list[Path]:
    written = []
    by_unit: dict[str, list[Claim]] = {}
    for c in claims:
        by_unit.setdefault(c.unit, []).append(c)
    dirs = unit_dirs(by_unit, output_dir / "units")
    for unit, cs in sorted(by_unit.items()):
        udir = output_dir / "units" / dirs[unit]
        udir.mkdir(parents=True, exist_ok=True)
        for fname, title in (("requirements.md", "Requisitos"), ("design.md", "Diseño")):
            p = udir / fname
            existing = p.read_text(encoding="utf-8") if p.exists() else None
            header = f"# {unit} — {title}\n\n_Prosa del Writer arriba de este bloque; afirmaciones verificadas abajo._"
            p.write_text(splice_block(existing, render_unit_block(unit, cs, fname), header), encoding="utf-8")
            written.append(p)
    return written


def render_confidence_report(output_dir: Path, metrics: dict, verification: dict | None, project: str) -> Path:
    m = metrics
    d = m["confidence_distribution"]
    total = m["claims_total"] or 1
    lines = [f"# Informe de confianza — {project or 'proyecto'}", "",
             "> Generado por `encorelab metrics`. El índice resume la clasificación interna, **no** la precisión factual.", "",
             "## Resumen", "", "| Nivel | Cantidad | % |", "|---|---:|---:|"]
    for k in ("confirmed", "inferred", "gap"):
        lines.append(f"| {EMOJI[k]} {LABEL_ES[k]} | {d[k]} | {d[k] / total * 100:.1f}% |")
    lines += [f"| **Total** | {m['claims_total']} | 100% |", "",
              f"**Índice de confianza interno:** {m['confidence_index']}% (🟢 = 1.0, 🟡 = 0.5)  ",
              f"**Densidad de trazabilidad:** {m['traceability_density']} evidencias/claim  ",
              f"**Cachos bloqueantes:** {m['blocking_gaps']} · **Preguntas abiertas:** {m['open_questions']}  "]
    if m.get("expert_precision") is not None:
        lines.append(f"**Precisión validada por humano:** {m['expert_precision']}% ({m['validated']} aceptadas / {m['rejected']} rechazadas)  ")
    fc, uc = m["file_coverage"], m["unit_coverage"]
    lines += ["", "## Cobertura", "",
              f"- Archivos de código con evidencia: {fc['covered']}/{fc['total']}" + (f" ({fc['ratio'] * 100:.1f}%)" if fc['ratio'] is not None else ""),
              f"- Módulos con al menos una claim: {uc['covered']}/{uc['total']}" + (f" ({uc['ratio'] * 100:.1f}%)" if uc['ratio'] is not None else "")]
    if uc.get("uncovered"):
        lines.append("- Módulos sin claims: " + ", ".join(f"`{u}`" for u in uc["uncovered"][:20]))
    if verification:
        ev = verification.get("evidence", {})
        lines += ["", "## Verificación de evidencia", "",
                  f"- Resultado: {'✅ aprobada' if verification.get('passed') else '❌ con violaciones'}",
                  f"- Evidencias: ok {ev.get('ok', 0)} · sin sello {ev.get('unstamped', 0)} · desplazadas {ev.get('drifted', 0)} · faltantes {ev.get('missing', 0)}",
                  f"- Violaciones: {len(verification.get('violations', []))} · Sugerencias de reclasificación: {len(verification.get('suggestions', []))}"]
    lines += ["", "## Por unidad", "", "| Unidad | Claims | 🟢 | 🟡 | 🔴 | Índice | Bloqueantes |", "|---|---:|---:|---:|---:|---:|---:|"]
    for u, r in m["by_unit"].items():
        lines.append(f"| `{u}` | {r['claims']} | {r['confirmed']} | {r['inferred']} | {r['gap']} | {r['index']}% | {r['blocking_gaps']} |")
    p = output_dir / "confidence-report.md"
    p.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return p


_ANSWER = "- **Respuesta:**"


# solo abren sección los encabezados que escribe el kernel: otro título dentro de una respuesta es texto de la persona
_QUESTION_HEAD = re.compile(r"^## (C-\S+)(?: ⛔ bloqueante)?\s*$")
# el mismo encabezado con una marca de la persona («## ✅ C-pagos-001», «… (respondida)»): ver ``decisions.find_head``
_MARKED_QUESTION = re.compile(r"^#{1,6}\s.*?\b(C-[\w.\-]+-\d{3,})\b")
_QUESTION_FIELDS = re.compile(r"^- \*\*(?:Unidad|Respuesta):\*\*")
_LOOSE = "# Respuestas sin aplicar"


def written_answers(path: Path) -> dict[str, str]:
    """Lo que la persona ya escribió en ``questions.md``, por claim y tal cual: regenerar el archivo no se lo borra."""
    from ..decisions import find_head, read_text
    out: dict[str, list[str]] = {}
    cid, open_ = None, False
    lines = (read_text(path) or "").splitlines()
    for i, line in enumerate(lines):
        head = find_head(lines, i, _QUESTION_HEAD, _MARKED_QUESTION, _QUESTION_FIELDS)
        if head or line.strip() == _LOOSE:
            cid, open_ = head, False
        elif cid and not open_ and line.startswith(_ANSWER):
            out[cid], open_ = [line[len(_ANSWER):].strip()], True
        elif open_:
            out[cid].append(line.rstrip())
    joined = {k: "\n".join(v).rstrip() for k, v in out.items()}
    return {k: v for k, v in joined.items() if v.strip()}


def _is_applied(c: Claim, text: str) -> bool:
    """¿Esta respuesta, con estas palabras, ya quedó anotada en la claim? Que la claim esté validada no basta: la persona
    pudo corregir lo que había escrito, o responder después de que se confirmara otra cosa. Un cacho que se reabrió está
    sin responder, diga lo que diga su historial."""
    from ..decisions import SEEN
    if c.confidence == "gap":
        return False
    flat = lambda s: " ".join(str(s or "").split())
    noted = [e.note for e in c.evidence if e.kind == "user"]
    noted += [e.note[len(SEEN):] for e in c.evidence if str(e.note or "").startswith(SEEN)]
    noted += [re.sub(r"^respuesta de la persona a D-\d+: ", "", flat(h.get("reason")))
              for h in c.history if h.get("by") == "human" and h.get("to") != "gap"]
    return flat(text) in map(flat, noted)


def _answered_later(c: Claim, path: Path) -> bool:
    """¿La persona respondió la claim después de la última vez que se guardó el archivo? Entonces manda esa respuesta.

    Hace falta con lo que validó la 1.5.0, que no dejaba en la claim el texto del archivo. Una respuesta a una decisión no
    cuenta: puede preguntar otra cosa sobre la misma claim."""
    if c.confidence == "gap" or c.status != "validated":
        return False
    last = max((str(h.get("at")) for h in c.history if h.get("by") == "human" and h.get("to") != "gap"
                and not str(h.get("reason")).startswith("respuesta de la persona a D-")), default="")
    try:
        return datetime.fromisoformat(last).timestamp() >= path.stat().st_mtime
    except (ValueError, OSError):
        return False


def unapplied_answers(output_dir: Path, claims: list[Claim], doubts: bool = False) -> dict[str, str]:
    """Respuestas escritas en ``questions.md`` que nadie aplicó. ``doubts``: en su lugar, las que no dicen qué hacer
    («no sé», una pregunta de vuelta) de claims que la persona todavía no valida."""
    from ..decisions import is_doubt
    known = {c.id: c for c in claims}
    out, p = {}, Path(output_dir) / "questions.md"
    for cid, text in written_answers(p).items():
        c = known.get(cid)
        if c is None or is_doubt(text) != doubts or _answered_later(c, p):
            continue
        if not (c.status == "validated" and c.confidence != "gap" if doubts else _is_applied(c, text)):
            out[cid] = text
    return out


def render_questions(output_dir: Path, claims: list[Claim]) -> Path:
    from ..decisions import unreadable
    gaps = [c for c in claims if c.confidence == "gap"]
    p = output_dir / "questions.md"
    if unreadable(p):
        print(f"! no pude leer {p}: no lo reescribí, para no borrar lo que hayas respondido ahí", file=sys.stderr)
        return p
    written = written_answers(p)
    lines = ["# Preguntas para validación humana", "",
             "> Una por cacho 🔴. Responda en el campo **Respuesta**; luego `encorelab claims answer <id> --confidence firme|ojimetro --note \"...\"`.",
             "> En piloto automático y en etapa autónoma nadie espera estas respuestas: cada cacho se resuelve por supuesto "
             "y queda anotado en `memoria/decisiones-piloto.md`, donde se puede responder. Si escribes aquí, tu respuesta manda.", ""]
    if not gaps:
        lines.append("_Sin cachos registrados._")
    for c in sorted(gaps, key=lambda x: (not x.blocking, x.unit, x.id)):
        lines += [f"## {c.id} {'⛔ bloqueante' if c.blocking else ''}".rstrip(), "",
                  f"- **Unidad:** `{c.unit}` · **Tipo:** {c.kind} · **Estado:** {c.status}",
                  f"- **Afirmación:** {c.statement}",
                  f"- **Pregunta:** {c.question or '—'}",
                  f"- **Evidencia parcial:** {_evref(c)}",
                  f"{_ANSWER} {written.get(c.id, '')}",
                  ""]
    # un cacho que se resolvió por supuesto ya no es pregunta, pero lo que la persona escribió sigue valiendo
    asked, known = {c.id for c in gaps}, {c.id for c in claims}
    waiting = {**unapplied_answers(output_dir, claims), **unapplied_answers(output_dir, claims, doubts=True)}
    loose = {k: v for k, v in written.items() if k not in asked and (k in waiting or k not in known)}
    if loose:
        lines += [_LOOSE, "", "Las escribió la persona y no se han aplicado. Se aplican con `encorelab claims answer <id> "
                  "--confidence firme|ojimetro --note \"…\" --by human`. Un «no sé», un «pendiente» o una pregunta de vuelta no "
                  "se aplican: valen como sin responder.", ""]
        for cid in sorted(loose):
            lines += [f"## {cid}", "", f"{_ANSWER} {loose[cid]}", ""]
    p.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return p


def render_traceability(output_dir: Path, claims: list[Claim], facts: dict | None) -> list[Path]:
    tdir = output_dir / "traceability"
    tdir.mkdir(parents=True, exist_ok=True)
    # código → spec
    file_units: dict[str, set[str]] = {}
    file_conf: dict[str, Counter] = {}
    for c in claims:
        for e in c.evidence:
            if e.kind != "code":
                continue
            file_units.setdefault(e.path, set()).add(c.unit)
            file_conf.setdefault(e.path, Counter())[c.confidence] += 1
    code_files = [f["path"] for f in (facts or {}).get("files", []) if f.get("loc") is not None and not f.get("test")] if facts else sorted(file_units)
    lines = ["# Matriz código → spec", "", "> Generada por `encorelab render` desde las evidencias de las claims.", "",
             "| Archivo | Unidades | 🟢 | 🟡 | 🔴 | Cobertura |", "|---|---|---:|---:|---:|---|"]
    for f in sorted(set(code_files) | set(file_units)):
        units = ", ".join(f"`{u}`" for u in sorted(file_units.get(f, ())))
        cc = file_conf.get(f, Counter())
        cov = "n/a" if not units else ("🟢" if cc["confirmed"] else "🟡")
        lines.append(f"| `{f}` | {units or '—'} | {cc['confirmed']} | {cc['inferred']} | {cc['gap']} | {cov} |")
    p1 = tdir / "code-spec-matrix.md"
    p1.write_text("\n".join(lines) + "\n", encoding="utf-8")
    # impacto entre unidades (desde module_edges de facts + units)
    p2 = tdir / "spec-impact-matrix.md"
    edges = (facts or {}).get("module_edges", [])
    lines = ["# Matriz de impacto entre unidades", "", "> Aristas observadas en el grafo de imports (hechos, no inferencias).", "",
             "| Desde | Hacia | Peso (imports) |", "|---|---|---:|"]
    for e in edges:
        lines.append(f"| `{e['from']}` | `{e['to']}` | {e['weight']} |")
    if not edges:
        lines.append("| — | — | — |")
    p2.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return [p1, p2]


def render_inventory(output_dir: Path, facts: dict) -> Path:
    t = facts["totals"]
    lines = [f"# Inventario — {Path(facts['project_root']).name}", "",
             f"> Generado por `encorelab facts` el {facts['generated_at']}. Hechos observados, no inferencias.", "",
             "## Totales", "",
             f"- Archivos: {t['files']} · Código (sin tests): {t['code_files']} · Tests: {t['test_files']} · LOC: {t['loc']}",
             f"- Lenguaje principal: **{facts.get('primary_language') or 'n/d'}**"]
    g = facts.get("git")
    if g and not g.get("commits") and not g.get("first_commit"):
        # `git init` sin ningún commit, o git no respondió: el escáner guarda None en cada dato, no un texto vacío
        lines.append("- Git: repositorio sin commits todavía, o con un historial que no se pudo leer")
    elif g:
        lines.append(f"- Git: {g.get('commits')} commits · {g.get('authors')} autores · {(g.get('first_commit') or '')[:10]} → {(g.get('last_commit') or '')[:10]}")
    lines += ["", "## Lenguajes", "", "| Lenguaje | Archivos | LOC | Tipo |", "|---|---:|---:|---|"]
    for l in facts["languages"][:25]:
        lines.append(f"| {l['name']} | {l['files']} | {l['loc']} | {l['kind']} |")
    lines += ["", "## Dependencias", ""]
    for m in facts["manifests"]:
        lines.append(f"### `{m['path']}` ({m['manager']}, {len(m['dependencies'])} deps)")
        lines.append("")
        for d in m["dependencies"][:60]:
            lines.append(f"- {d['name']} `{d['version']}` _{d['scope']}_")
        lines.append("")
    lines += ["## Puntos de entrada", ""] + [f"- `{e['path']}` ({e['type']})" for e in facts["entry_points"][:60]] or ["- ninguno detectado"]
    lines += ["", "## Pistas de base de datos", ""] + ([f"- `{d['path']}` ({d['type']})" for d in facts["database_hints"][:60]] or ["- ninguna"])
    ts = facts["test_summary"]
    lines += ["", "## Tests", "", f"- Archivos de test: {ts['files']} (ratio {ts['ratio']}) · Frameworks: {', '.join(ts['frameworks']) or 'ninguno detectado'}"]
    lines += ["", "## Módulos (por carpeta)", "", "| Módulo | Archivos | LOC | Depende de | Usado por |", "|---|---:|---:|---|---|"]
    for m in facts["modules"]:
        lines.append(f"| `{m['path']}` | {m['file_count']} | {m['loc']} | {', '.join(f'`{d}`' for d in m['depends_on']) or '—'} | {', '.join(f'`{d}`' for d in m['depended_by']) or '—'} |")
    o = facts["organization_suggestion"]
    lines += ["", "## Sugerencia de organización de specs", "", f"- Granularidad sugerida: **{o['granularity']}** — {o['rationale']}"]
    for s in o["signals"]:
        lines.append(f"- Señal `{s['type']}`: " + ", ".join(f"`{e}`" for e in s["evidence"][:6]))
    p = output_dir / "inventory.md"
    output_dir.mkdir(parents=True, exist_ok=True)
    p.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return p


def render_all(output_dir: str | os.PathLike, claims: list[Claim], facts: dict | None, metrics: dict,
               verification: dict | None, project: str = "") -> list[Path]:
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    written = render_units(out, claims)
    written.append(render_confidence_report(out, metrics, verification, project))
    written.append(render_questions(out, claims))
    written += render_traceability(out, claims, facts)
    return written
