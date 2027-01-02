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
from ..claims import model as claims_model
from ..claims.model import EMOJI, Claim
from ..idioma import armado, constantes, count, en_todos, medida, texto

_K = constantes(globals(), "render_markdown")

BEGIN = "<!-- encorelab:claims:begin -->"
END = "<!-- encorelab:claims:end -->"
GENERATED_NOTE = _K("GENERATED_NOTE")

KIND_SECTIONS = _K("KIND_SECTIONS", lambda: {
    "requirements.md": [
        (texto("render_markdown.kind_sections.requirements_md.0.0"), ["business_rule"]),
        (texto("render_markdown.kind_sections.requirements_md.1.0"), ["requirement"]),
        (texto("render_markdown.kind_sections.requirements_md.2.0"), ["nfr"]),
        (texto("render_markdown.kind_sections.requirements_md.3.0"), ["permission"]),
        (texto("render_markdown.kind_sections.requirements_md.4.0"), ["__gap__"]),
    ],
    "design.md": [
        (texto("render_markdown.kind_sections.design_md.0.0"), ["entity", "data"]),
        (texto("render_markdown.kind_sections.design_md.1.0"), ["function"]),
        (texto("render_markdown.kind_sections.design_md.2.0"), ["flow", "state_machine"]),
        (texto("render_markdown.kind_sections.design_md.3.0"), ["contract", "integration", "ui"]),
        (texto("render_markdown.kind_sections.design_md.4.0"), ["decision", "debt", "other"]),
    ],
})


def _evref(c: Claim) -> str:
    refs = [f"`{e.ref()}`" for e in c.evidence[:3]]
    if len(c.evidence) > 3:
        refs.append(f"+{len(c.evidence) - 3}")
    return ", ".join(refs) if refs else "—"


def _table(claims: list[Claim]) -> str:
    rows = [texto("render_markdown.table.id_afirmacion_confianza_evidencia"), "|----|------------|-----------|-----------|"]
    for c in claims:
        st = c.statement.replace("|", "\\|").replace("\n", " ")
        if c.confidence == "gap" and c.question:
            q = c.question.replace("|", "\\|")
            st += texto("render_markdown.table.pregunta", q=q)
        if c.blocking:
            st += " ⛔"
        rows.append(f"| {c.id} | {st} | {c.emoji()} {claims_model.LABEL_ES[c.confidence]} | {_evref(c)} |")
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
    parts.append(texto("render_markdown.render_unit_block.resumen_de_la_unidad",
          unit=unit, confirmed=EMOJI['confirmed'], confirmed2=cc['confirmed'], inferred=EMOJI['inferred'],
          inferred2=cc['inferred'], gap=EMOJI['gap'], gap2=cc['gap']))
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
        for fname, title in (("requirements.md", texto("render_markdown.render_units.requisitos")), ("design.md",
                texto("render_markdown.render_units.diseno"))):
            p = udir / fname
            existing = p.read_text(encoding="utf-8") if p.exists() else None
            header = texto("render_markdown.render_units.prosa_del_writer_arriba_de", unit=unit, title=title)
            p.write_text(splice_block(existing, render_unit_block(unit, cs, fname), header), encoding="utf-8")
            written.append(p)
    return written


def render_confidence_report(output_dir: Path, metrics: dict, verification: dict | None, project: str) -> Path:
    m = metrics
    d = m["confidence_distribution"]
    total = m["claims_total"] or 1
    lines = [texto("render_markdown.render_confidence_report.informe_de_confianza",
          dato=project or texto("render_markdown.render_confidence_report.proyecto")), "",
             texto("render_markdown.render_confidence_report.generado_por_encorelab_metrics_el"), "",
             texto("render_markdown.render_confidence_report.resumen"), "",
                 texto("render_markdown.render_confidence_report.nivel_cantidad"), "|---|---:|---:|"]
    for k in ("confirmed", "inferred", "gap"):
        lines.append(f"| {EMOJI[k]} {claims_model.LABEL_ES[k]} | {d[k]} | {medida(format(d[k] / total * 100, '.1f'))}% |")
    lines += [texto("render_markdown.render_confidence_report.total_100", claims_total=m['claims_total']), "",
              texto("render_markdown.render_confidence_report.indice_de_confianza_interno_1",
                    confidence_index=medida(m['confidence_index'])),
              texto("render_markdown.render_confidence_report.densidad_de_trazabilidad_evidencias",
                    traceability_density=medida(m['traceability_density'])),
              texto("render_markdown.render_confidence_report.cachos_bloqueantes_preguntas_abiertas",
                    blocking_gaps=m['blocking_gaps'], open_questions=m['open_questions'])]
    if m.get("expert_precision") is not None:
        lines.append(texto("render_markdown.render_confidence_report.precision_validada_por_humano",
              expert_precision=medida(m['expert_precision']),
              validated=count(m["validated"], texto("render_markdown.render_confidence_report.una_aceptada"),
                              texto("render_markdown.render_confidence_report.aceptadas", n=m["validated"])),
              rejected=count(m["rejected"], texto("render_markdown.render_confidence_report.una_rechazada"),
                             texto("render_markdown.render_confidence_report.rechazadas", n=m["rejected"]))))
    fc, uc = m["file_coverage"], m["unit_coverage"]
    lines += ["", texto("render_markdown.render_confidence_report.cobertura"), "",
              texto("render_markdown.render_confidence_report.archivos_de_codigo_con_evidencia",
                    covered=fc['covered'],
                        total=fc['total']) + (medida(f" ({fc['ratio'] * 100:.1f}%)") if fc['ratio'] is not None else ""),
              texto("render_markdown.render_confidence_report.modulos_con_al_menos_una",
                    covered=uc['covered'],
                        total=uc['total']) + (medida(f" ({uc['ratio'] * 100:.1f}%)") if uc['ratio'] is not None else "")]
    if uc.get("uncovered"):
        lines.append(texto("render_markdown.render_confidence_report.modulos_sin_claims") + ", ".join(f"`{u}`" for u in uc["uncovered"][:20]))
    if verification:
        ev = verification.get("evidence", {})
        lines += ["", texto("render_markdown.render_confidence_report.verificacion_de_evidencia"), "",
                  texto("render_markdown.render_confidence_report.resultado",
                        dato=texto("render_markdown.render_confidence_report.aprobada") if verification.get('passed') else texto("render_markdown.render_confidence_report.con_violaciones")),
                  texto("render_markdown.render_confidence_report.evidencias_ok_sin_sello_desplazadas",
                        ok=ev.get('ok', 0), unstamped=ev.get('unstamped', 0), drifted=ev.get('drifted', 0),
                        missing=ev.get('missing', 0)),
                  texto("render_markdown.render_confidence_report.violaciones_sugerencias_de",
                        n_violations=len(verification.get('violations', [])),
                        n_suggestions=len(verification.get('suggestions', [])))]
    lines += ["", texto("render_markdown.render_confidence_report.por_unidad"), "",
        texto("render_markdown.render_confidence_report.unidad_claims_indice_bloqueantes"),
        "|---|---:|---:|---:|---:|---:|---:|"]
    for u, r in m["by_unit"].items():
        lines.append(f"| `{u}` | {r['claims']} | {r['confirmed']} | {r['inferred']} | {r['gap']} | {medida(r['index'])}% | {r['blocking_gaps']} |")
    p = output_dir / "confidence-report.md"
    p.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return p


# Los rótulos de ``questions.md`` se escriben en el idioma activo (estas dos constantes) y se leen en todos: ver ``_lee``
_ANSWER = _K("_ANSWER")
_LOOSE = _K("_LOOSE")
# el encabezado de una pregunta con una marca de la persona («## ✅ C-pagos-001», «… (respondida)»): ver ``decisions.find_head``
_MARKED_QUESTION = re.compile(r"^#{1,6}\s.*?\b(C-[\w.\-]+-\d{3,})\b")
# cualquier título que nombre una claim, esté en el idioma que esté: ver ``_foreign``
_ANY_QUESTION = re.compile(r"^\W*#{1,6}\s.*?\bC-[\w.\-]+-\d{3,}\b")


class _Reading:
    """Con qué se reconoce lo que el kernel escribió en ``questions.md``, en cualquiera de los idiomas que existen."""

    def __init__(self):
        from ..decisions import before_data
        alt = lambda words: "|".join(re.escape(w) for w in sorted(set(words), key=lambda w: (-len(w), w))) or r"(?!)"
        self.answers = tuple(dict.fromkeys(t.rstrip() for t in en_todos("render_markdown.answer") if t.strip()))
        # un rótulo que en algún idioma quedó vacío no reconoce nada: si entrara, cada línea en blanco cerraría la pregunta
        self.loose = frozenset(t.strip() for t in en_todos("render_markdown.loose") if t.strip())
        # solo abren sección los encabezados que escribe el kernel: otro título dentro de una respuesta es texto de la persona
        blocking = alt(t.strip() for t in en_todos("render_markdown.render_questions.bloqueante") if t.strip())
        self.head = re.compile(r"^## (C-\S+)(?: (?:" + blocking + r"))?\s*$")
        unit = [before_data(t).rstrip(" `") for t in en_todos("render_markdown.render_questions.unidad_tipo_estado")]
        self.fields = re.compile("^(?:" + alt(x for x in (*unit, *self.answers) if x) + ")")


_lee = armado(_Reading)


def written_answers(path: Path) -> dict[str, str]:
    """Lo que la persona ya escribió en ``questions.md``, por claim y tal cual: regenerar el archivo no se lo borra."""
    from ..decisions import find_head, read_text
    out: dict[str, list[str]] = {}
    cid, open_ = None, False
    lines = (read_text(path) or "").splitlines()
    reading = _lee()
    for i, line in enumerate(lines):
        head = find_head(lines, i, reading.head, _MARKED_QUESTION, reading.fields)
        if head or line.strip() in reading.loose:
            cid, open_ = head, False
        elif cid and not open_ and (label := max((a for a in reading.answers if line.startswith(a)), key=len, default=None)):
            out[cid], open_ = [line[len(label):].strip()], True
        elif open_:
            out[cid].append(line.rstrip())
    joined = {k: "\n".join(v).rstrip() for k, v in out.items()}
    return {k: v for k, v in joined.items() if v.strip()}


def _foreign(path: Path) -> bool:
    """¿El archivo trae preguntas y ningún rótulo que este programa reconozca? Lo escribió un idioma que aquí no está:
    reescribirlo borraría lo que la persona respondió ahí, porque no se puede leer."""
    from ..decisions import read_text
    lines = (read_text(path) or "").splitlines()
    return any(_ANY_QUESTION.match(x) for x in lines) and not any(_lee().fields.match(x) for x in lines)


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
        print(texto("render_markdown.render_questions.no_pude_leer_no_lo", p=p), file=sys.stderr)
        return p
    if _foreign(p):                                      # está en un idioma que no se puede leer: no se pisa
        print(texto("render_markdown.render_questions.no_reconozco_los_rotulos", p=p), file=sys.stderr)
        return p
    written = written_answers(p)
    lines = [texto("render_markdown.render_questions.preguntas_para_validacion_humana"), "",
             texto("render_markdown.render_questions.una_por_cacho_responda_en"),
             texto("render_markdown.render_questions.en_piloto_automatico_y_en"), ""]
    if not gaps:
        lines.append(texto("render_markdown.render_questions.sin_cachos_registrados"))
    for c in sorted(gaps, key=lambda x: (not x.blocking, x.unit, x.id)):
        lines += [f"## {c.id} {texto('render_markdown.render_questions.bloqueante') if c.blocking else ''}".rstrip(), "",
                  texto("render_markdown.render_questions.unidad_tipo_estado", unit=c.unit, kind=c.kind, status=c.status),
                  texto("render_markdown.render_questions.afirmacion", statement=c.statement),
                  texto("render_markdown.render_questions.pregunta", dato=c.question or '—'),
                  texto("render_markdown.render_questions.evidencia_parcial", evref=_evref(c)),
                  f"{_ANSWER} {written.get(c.id, '')}",
                  ""]
    # un cacho que se resolvió por supuesto ya no es pregunta, pero lo que la persona escribió sigue valiendo
    asked, known = {c.id for c in gaps}, {c.id for c in claims}
    waiting = {**unapplied_answers(output_dir, claims), **unapplied_answers(output_dir, claims, doubts=True)}
    loose = {k: v for k, v in written.items() if k not in asked and (k in waiting or k not in known)}
    if loose:
        lines += [_LOOSE, "", texto("render_markdown.render_questions.las_escribio_la_persona_y"), ""]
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
    lines = [texto("render_markdown.render_traceability.matriz_codigo_spec"), "",
        texto("render_markdown.render_traceability.generada_por_encorelab_render_desde"), "",
             texto("render_markdown.render_traceability.archivo_unidades_cobertura"), "|---|---|---:|---:|---:|---|"]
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
    lines = [texto("render_markdown.render_traceability.matriz_de_impacto_entre_unidades"), "",
        texto("render_markdown.render_traceability.aristas_observadas_en_el_grafo"), "",
             texto("render_markdown.render_traceability.desde_hacia_peso_imports"), "|---|---|---:|"]
    for e in edges:
        lines.append(f"| `{e['from']}` | `{e['to']}` | {e['weight']} |")
    if not edges:
        lines.append("| — | — | — |")
    p2.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return [p1, p2]


def render_inventory(output_dir: Path, facts: dict) -> Path:
    t = facts["totals"]
    lines = [texto("render_markdown.render_inventory.inventario", name=Path(facts['project_root']).name), "",
             texto("render_markdown.render_inventory.generado_por_encorelab_facts_el", generated_at=facts['generated_at']),
                 "",
             texto("render_markdown.render_inventory.totales"), "",
             texto("render_markdown.render_inventory.archivos_codigo_sin_tests_tests",
                   files=t['files'], code_files=t['code_files'], test_files=t['test_files'], loc=t['loc']),
             texto("render_markdown.render_inventory.lenguaje_principal",
                   dato=facts.get('primary_language') or texto("render_markdown.render_inventory.n_d"))]
    g = facts.get("git")
    if g and not g.get("commits") and not g.get("first_commit"):
        # `git init` sin ningún commit, o git no respondió: el escáner guarda None en cada dato, no un texto vacío
        lines.append(texto("render_markdown.render_inventory.git_repositorio_sin_commits_todavia"))
    elif g:
        lines.append(texto("render_markdown.render_inventory.git",
              commits=count(g.get("commits"), texto("render_markdown.render_inventory.un_commit"),
                            texto("render_markdown.render_inventory.commits", n=g.get("commits"))),
              authors=count(g.get("authors"), texto("render_markdown.render_inventory.un_autor"),
                            texto("render_markdown.render_inventory.autores", n=g.get("authors"))), dato=(g.get('first_commit') or '')[:10],
              dato2=(g.get('last_commit') or '')[:10]))
    lines += ["", texto("render_markdown.render_inventory.lenguajes"), "",
        texto("render_markdown.render_inventory.lenguaje_archivos_loc_tipo"), "|---|---:|---:|---|"]
    for l in facts["languages"][:25]:
        lines.append(f"| {l['name']} | {l['files']} | {l['loc']} | {l['kind']} |")
    lines += ["", texto("render_markdown.render_inventory.dependencias"), ""]
    for m in facts["manifests"]:
        lines.append(count(len(m["dependencies"]),
                           texto("render_markdown.render_inventory.una_dep", path=m["path"], manager=m["manager"]),
                           texto("render_markdown.render_inventory.deps", path=m["path"], manager=m["manager"],
                                 n_dependencies=len(m["dependencies"]))))
        lines.append("")
        for d in m["dependencies"][:60]:
            lines.append(f"- {d['name']} `{d['version']}` _{d['scope']}_")
        lines.append("")
    lines += [texto("render_markdown.render_inventory.puntos_de_entrada"),
        ""] + ([f"- `{e['path']}` ({e['type']})" for e in facts["entry_points"][:60]] or [texto("render_markdown.render_inventory.ninguno_detectado")])
    lines += ["", texto("render_markdown.render_inventory.pistas_de_base_de_datos"),
        ""] + ([f"- `{d['path']}` ({d['type']})" for d in facts["database_hints"][:60]] or [texto("render_markdown.render_inventory.ninguna")])
    ts = facts["test_summary"]
    lines += ["", texto("render_markdown.render_inventory.tests"), "",
        texto("render_markdown.render_inventory.archivos_de_test_ratio_frameworks",
          files=ts['files'], ratio=medida(ts['ratio']),
          dato=', '.join(ts['frameworks']) or texto("render_markdown.render_inventory.ninguno_detectado_2"))]
    lines += ["", texto("render_markdown.render_inventory.modulos_por_carpeta"), "",
        texto("render_markdown.render_inventory.modulo_archivos_loc_depende_de"), "|---|---:|---:|---|---|"]
    for m in facts["modules"]:
        lines.append(f"| `{m['path']}` | {m['file_count']} | {m['loc']} | {', '.join(f'`{d}`' for d in m['depends_on']) or '—'} | {', '.join(f'`{d}`' for d in m['depended_by']) or '—'} |")
    o = facts["organization_suggestion"]
    lines += ["", texto("render_markdown.render_inventory.sugerencia_de_organizacion_de_specs"), "",
        texto("render_markdown.render_inventory.granularidad_sugerida",
          granularity=o['granularity'], rationale=o['rationale'])]
    for s in o["signals"]:
        lines.append(texto("render_markdown.render_inventory.senal",
            type=s['type']) + ", ".join(f"`{e}`" for e in s["evidence"][:6]))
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
