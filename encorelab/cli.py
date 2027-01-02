"""CLI de EncoreLab: un comando por función (`cmd_…`). La lista que muestra `encorelab --help` es la plantilla
``ayuda.txt`` de cada idioma.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path

from . import DEFAULT_OUTPUT, ENCORE_DIR, __version__
from .agents.installer import install, manifest_status, uninstall, update as update_project
from .agents.registry import ENGINES, Registry
from .claims.metrics import compute_metrics
from .claims.model import Claim, Evidence, new_claim_id, normalize_confidence, now_iso
from .claims.store import ClaimStore
from .claims.verify import apply_suggestions, stamp_evidence, verify_claims
from .facts.scanner import build_facts, facts_slice, load_facts, save_facts
from .render.markdown import render_all, render_inventory
from .routes import fit, phase_name
from .parity.runner import PARITY_FILE, load_parity, render_parity_report, run_parity
from .security import severity_name
from .state.handoff import load_handoff, validate_handoff
from .state.machine import ORDER, GateError, StateMachine
from . import review, telemetry
from . import idioma
from .idioma import constantes, count, medida, plantilla, texto

_K = constantes(globals(), "cli")

PKG_ROOT = Path(__file__).resolve().parent.parent
# El catálogo de agentes en español: el original, contra el que se sabe qué agentes existen. En un paquete exportado en
# otro idioma el español no viaja, y es el del idioma que sí viaja (`idioma.carpeta_agentes`). De dónde se copian los
# agentes lo dice `--agents-root`, que queda vacío y se resuelve con la carpeta del idioma decidido (`main`).
AGENTS_ROOT = idioma.carpeta_agentes(idioma.BASE)
# Los comandos que traen `--lang` para elegir el idioma, y con qué orden lo decide cada uno (`idioma.decidir`).
# `export` también tiene un `--lang`, pero es el idioma de lo que exporta, no el de este comando: lo lee `cmd_export`.
LANG_SCOPE = {"setup": "computador", "init": "proyecto"}


def _out(data, as_json: bool):
    if as_json:
        print(json.dumps(data, indent=2, ensure_ascii=False))
    return data


def _state(root: Path) -> StateMachine:
    return StateMachine(root)


def _output_dir(root: Path) -> Path:
    sm = _state(root)
    return root / sm.state.get("output_folder", DEFAULT_OUTPUT)


def _verification_path(root: Path) -> Path:
    return root / ENCORE_DIR / "verification.json"


# ------------------------------------------------------------------ commands
def _rel(root: Path, p) -> str:
    """Ruta relativa al proyecto y siempre con «/»: lo que se guarda o se muestra es igual en Windows, macOS y Linux."""
    p = Path(p)
    try:
        return (p.resolve().relative_to(root.resolve()) if p.is_absolute() else p).as_posix()
    except ValueError:
        return str(p)


_EVIDENCE_REF = re.compile(r"^(.*?)(?::(\d+)(?:-(\d+))?)?$")


def _evidence_ref(root: Path, ref: str):
    """``ruta[:inicio[-fin]]`` → (ruta relativa con «/», inicio, fin). Acepta rutas de Windows (``C:\\x\\a.js:10-20``)."""
    m = _EVIDENCE_REF.match(ref.strip())
    path = m.group(1)
    ls = int(m.group(2)) if m.group(2) else None
    le = int(m.group(3)) if m.group(3) else ls
    # En Windows «\\» siempre separa carpetas. En los demás solo se cambia si no existe un archivo llamado así.
    if "\\" in path and (os.name == "nt" or not (root / path).exists()):
        path = path.replace("\\", "/")
    if Path(path).is_absolute():
        path = _rel(root, path)
    return path, ls, le


def cmd_init(a):
    root = Path(a.root).resolve()
    from .agents.installer import location_problem
    problem = location_problem(root, nested=getattr(a, "nested", False))
    if problem:          # ni la carpeta de usuario, ni la raíz del disco, ni una subcarpeta de otro proyecto
        print(f"✗ {problem}", file=sys.stderr)
        return 2
    try:
        if not a.bare:   # sin terminal interactiva (un agente, CI, Git Bash) el asistente usa los valores por defecto
            from .setup_wizard import run_wizard
            return run_wizard(root, a)
        from .setup_wizard import apply_languages, asked_languages, language_kept, project_language
        state_path = root / ENCORE_DIR / "state.json"
        lang, origin = project_language(root, a)          # el del proyecto si ya lo tiene; si no, el que se decidió
        said = language_kept(a, lang, origin)             # `--lang` no cambia un proyecto que ya está en otro idioma
        kept = False
        if state_path.exists():
            if not a.force:
                print(texto("cli.cmd_init.este_proyecto_ya_esta_preparado", encore_dir=ENCORE_DIR))
                if said:
                    print(said)
                return 1
            from .setup_wizard import keep_or_backup_state
            kept = keep_or_backup_state(root, print)      # `--force` no reinicia el ciclo: el estado legible se conserva
        langs = asked_languages(a)                        # --chat-language y --doc-language: solo los que se pidieron
        if not kept:
            sm = StateMachine(root)
            # el idioma del chat y el de los documentos parten iguales al del proyecto, salvo que se pidan otros
            sm.state = StateMachine.fresh(project=a.project or root.name, user=a.user,
                                          chat_language=langs.get("chat_language"),
                                          doc_language=langs.get("doc_language"), lang=lang,
                                          output_folder=a.output, doc_level=a.doc_level or "esencial")
            sm.save()
        elif langs:                                       # el ciclo sigue igual: solo cambian los idiomas que se pidieron
            sm = StateMachine(root)
            if apply_languages(sm, langs):
                sm.save()
                from .agents.installer import refresh_rules
                refresh_rules(root)                       # las reglas del asistente dicen el idioma en que responde
        cfg = root / ENCORE_DIR / "config.json"
        if not cfg.exists():
            cfg.write_text(json.dumps({"version": 1, "allowLegacyEdits": False, "allowedPaths": []}, indent=2) + "\n", encoding="utf-8")
        print(texto("cli.cmd_init.ya_existia_en_el_ciclo", encore_dir=ENCORE_DIR,
            root=root) if kept else texto("cli.cmd_init.creado_en",
              encore_dir=ENCORE_DIR, root=root))
        if said:
            print(said)
        return 0
    except PermissionError as e:
        print(texto("cli.cmd_init.no_pude_escribir_en_sin", dato=e.filename or root), file=sys.stderr)
        return 1


def cmd_facts(a):
    root = Path(a.root).resolve()
    facts = build_facts(root, exclude=a.exclude or [], read_imports=not a.no_imports)
    p = save_facts(root, facts)
    out = _output_dir(root)
    inv = render_inventory(out, facts)
    sm = _state(root)
    sm.checkpoint("encore-facts", files=[_rel(root, p), _rel(root, inv)],
                  code_files=facts["totals"]["code_files"], modules=len(facts["modules"]))
    sm.save()
    t = facts["totals"]
    print(texto("cli.cmd_facts.facts_y_lenguaje_principal",
          files=count(t["files"], texto("cli.count.archivo"), texto("cli.count.archivos", n=t["files"])),
          code_files=count(t["code_files"], texto("cli.count.de_codigo_uno"), texto("cli.count.de_codigo", n=t["code_files"])),
          modules=count(len(facts["modules"]), texto("cli.count.modulo"), texto("cli.count.modulos", n=len(facts["modules"]))),
          manifests=count(len(facts["manifests"]), texto("cli.count.manifiesto"),
                          texto("cli.count.manifiestos", n=len(facts["manifests"]))), primary_language=facts['primary_language']))
    print(f"→ {_rel(root, p)}  → {_rel(root, inv)}")
    nv = facts.get("new_version")
    if nv:                                # que se vea qué se hizo con la carpeta de la versión nueva
        print(texto("cli.cmd_facts.es_el_sistema_no_hay", folder=nv['folder']) if nv["scanned"] else
              texto("cli.cmd_facts.quedo_fuera_es_la_version", folder=nv['folder']))
    return 0


def cmd_slice(a):
    root = Path(a.root).resolve()
    facts = load_facts(root)
    _out(facts_slice(facts, a.module, max_files=a.max_files), True)
    return 0


def cmd_claims(a):
    root = Path(a.root).resolve()
    store = ClaimStore(_output_dir(root))
    if a.action == "list":
        claims = store.load(a.agent) if a.agent else store.load_all()
        if a.unit:
            claims = [c for c in claims if c.unit == a.unit]
        if a.confidence:
            claims = [c for c in claims if c.confidence == a.confidence]
        if a.json:
            _out([c.to_dict() for c in claims], True)
        else:
            for c in claims:
                print(f"{c.emoji()} {c.id:28} {c.kind:14} {c.statement[:90]}  [{', '.join(e.ref() for e in c.evidence[:2])}]")
            print(count(len(claims), texto("cli.cmd_claims.una_claim"), texto("cli.cmd_claims.claims", n_claims=len(claims))))
        return 0
    if a.action == "add":
        if not a.agent:
            print(texto("cli.cmd_claims.agent_es_obligatorio_para_add"), file=sys.stderr)
            return 2
        unit = a.unit or "root"
        cid = a.id or new_claim_id(unit, store.next_seq(unit))
        evs = []
        for ref in a.evidence or []:
            path, ls, le = _evidence_ref(root, ref)
            evs.append(Evidence(path=path, line_start=ls, line_end=le, kind=a.evidence_kind))
        c = Claim(id=cid, unit=unit, kind=a.kind, statement=a.statement, confidence=a.confidence or "inferred",
                  source_agent=a.agent, evidence=evs, phase=a.phase, question=a.question, blocking=a.blocking,
                  tags=a.tag or [])
        errs = c.validate()
        if errs:
            for e in errs:
                print("✗", e, file=sys.stderr)
            return 1
        if a.stamp:
            stamp_evidence(root, [c])
        written = store.append(a.agent, c)
        name = written.name if isinstance(written, Path) else f"{a.agent}.jsonl"   # un nombre que Windows no admite se guarda con otro
        print(texto("cli.cmd_claims.anadida_a_claims", emoji=c.emoji(), id=c.id, name=name))
        return 0
    if a.action == "answer":
        a.id = a.id or a.id_pos
        if not a.id or not a.confidence:
            print(texto("cli.cmd_claims.uso_encorelab_claims_answer_id"), file=sys.stderr)
            return 2
        a.by = _who(root, a, texto("cli.cmd_claims.no_es_una_respuesta_usa"))
        if a.by is None:
            return 2
        return _answer_claim(root, store, a.id, a.confidence, a.note, a.by)
    if a.action == "lint":
        errs = []
        for c in store.load_all():
            errs += c.validate()
        errs += [texto("cli.cmd_claims.id_duplicado", d=d) for d in store.duplicate_ids()]
        for e in errs:
            print("✗", e)
        print(texto("cli.cmd_claims.claims_validas") if not errs else texto("cli.cmd_claims.problema_s", n_errs=len(errs)))
        return 1 if errs else 0
    return 2


def _who(root: Path, a, agent_way: str, own_work: bool = False) -> str | None:
    """Quién firma un acto que por defecto es de la persona (``--by``).

    En piloto automático con el ciclo en curso el flag es obligatorio siempre: el agente trabaja en la misma terminal
    que la persona, así que tener terminal no dice quién teclea. Con el piloto encendido y el ciclo sin empezar o ya
    concluido basta con que haya una persona en la terminal (terminal de verdad y fuera de una sesión de asistente).
    Fuera del piloto automático firma la persona, como siempre. Un agente tiene que decir quién es, y si dice
    ``human`` está hablando por ella. En etapa autónoma basta con que haya una persona en la terminal, también con el
    ciclo en curso: entre etapas es ella quien responde. ``own_work``: revisar una decisión del propio agente; ahí se
    exige lo mismo también en paso a paso, donde igual registra decisiones que la persona no ha visto. Devuelve ``None`` (y explica por qué) cuando no se puede asumir.
    """
    if getattr(a, "by", None):
        return a.by
    from .state.machine import MODE_NAME, cycle_running, effective_mode, person_at_terminal
    try:
        st = json.loads((root / ENCORE_DIR / "state.json").read_bytes())
    except (OSError, ValueError):
        st = None
    mode = effective_mode(root, st)                  # el modo que rige: el de la ruta a la medida, si manda una
    if (mode == "piloto" and cycle_running(st)) or ((own_work or mode != "paso") and not person_at_terminal()):
        print(texto("cli.who.indica_quien_firma_by_human", mode_name=MODE_NAME[mode], agent_way=agent_way), file=sys.stderr)
        return None
    return "human"


def _refresh_questions(root: Path, store: ClaimStore) -> None:
    """Pone al día ``questions.md`` si ya existe: lo que se aplicó sale y lo que falta aplicar se conserva."""
    from .render.markdown import render_questions
    out = _output_dir(root)
    if (out / "questions.md").exists():
        try:
            render_questions(out, store.load_all())
        except (ValueError, OSError) as e:
            print(texto("cli.refresh_questions.no_pude_poner_al_dia", e=e), file=sys.stderr)


def _answer_claim(root: Path, store: ClaimStore, cid: str, confidence: str, note: str, by: str) -> int:
    """``encorelab claims answer``: la respuesta queda en la claim, en ``respuestas.md`` y en el supuesto que la cerraba."""
    from . import decisions as dc
    from .memory import record_answer
    from .render.markdown import written_answers
    answered = by == "human" and confidence != "gap"
    if not answered:                       # al reabrir, lo que ya se aplicó sale antes: no es la respuesta a lo que se pregunta ahora
        _refresh_questions(root, store)
    # lo que la persona dejó en questions.md para este cacho, con sus palabras: la nota suele ser un resumen o una corrección
    said = " ".join(written_answers(_output_dir(root) / "questions.md").get(cid, "").split())
    said = said if answered and said and not dc.is_doubt(said) else ""
    note = note or said
    agent, cs, c = next(((f.stem, cs, c) for f in store.files() for cs in [store.load(f.stem)] for c in cs if c.id == cid),
                        (None, [], None))
    if c is None:
        print(texto("cli.answer_claim.no_encontrada", cid=cid))
        return 1
    if c.confidence == "gap" and by != "human" and confidence != "gap":
        # un agente no cierra un cacho con una respuesta: lo resuelve por supuesto y queda la decisión
        print(texto("cli.answer_claim.es_un_cacho_lo_responde", cid=cid), file=sys.stderr)
        return 2
    c.reclassify(confidence, note or texto("cli.answer_claim.respuesta_humana"), by=by)
    if answered:
        c.status = "validated"
    if note:                               # solo la respuesta de una persona cuenta como evidencia de usuario
        c.evidence.append(Evidence(path="questions.md", kind="user" if by == "human" else "external", note=note))
    if said and said != " ".join(note.split()):                    # así se sabe que lo escrito ahí ya se tuvo en cuenta
        c.evidence.append(Evidence(path="questions.md", kind="external", note=dc.SEEN + said))
    if by == "human":
        record_answer(root, _state(root).state, c.id, c.question or c.statement,
            note or texto("cli.answer_claim.respuesta_humana"), confidence, by)
    store.save(agent, cs)
    print(texto("cli.answer_claim.reclasificada"))
    if answered:
        try:
            for d in dc.answered_claim(root, cid, note):
                print(f"✓ {d['id']} {dc.LABEL[d['status']]}"
                      + (f": {d['review']['value'][:90]}{_when(d)}" if d["status"] == "cambiada" else ""))
        except (ValueError, OSError) as e:                         # la respuesta ya quedó en la claim: no se pierde por esto
            print(texto("cli.answer_claim.no_pude_poner_al_dia", cid=cid, e=e), file=sys.stderr)
    _refresh_questions(root, store)
    return 0


def cmd_verify(a):
    root = Path(a.root).resolve()
    store = ClaimStore(_output_dir(root))
    files = store.files()
    total_report = {"schema": "encorelab.verification/1", "verified_at": now_iso(), "claims": 0,
                    "evidence": {"ok": 0, "unstamped": 0, "drifted": 0, "missing": 0},
                    "violations": [], "warnings": [], "suggestions": [], "passed": True, "by_agent": {}}
    for f in files:
        agent = f.stem
        claims = store.load(agent)
        if a.stamp:
            n = stamp_evidence(root, claims)
            if n:
                store.save(agent, claims)
        rep = verify_claims(root, claims, strict=a.strict)
        if a.apply and rep["suggestions"]:
            n = apply_suggestions(claims, rep)
            if n:
                store.save(agent, claims)
                rep = verify_claims(root, claims, strict=a.strict)
                rep["applied"] = n
        total_report["claims"] += rep["claims"]
        for k in total_report["evidence"]:
            total_report["evidence"][k] += rep["evidence"].get(k, 0)
        total_report["violations"] += rep["violations"]
        total_report["warnings"] += rep["warnings"]
        total_report["suggestions"] += rep["suggestions"]
        total_report["by_agent"][agent] = {"claims": rep["claims"], "violations": len(rep["violations"]), "passed": rep["passed"]}
    total_report["passed"] = not total_report["violations"]
    _verification_path(root).parent.mkdir(parents=True, exist_ok=True)
    _verification_path(root).write_text(json.dumps(total_report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    if a.json:
        _out(total_report, True)
    else:
        ev = total_report["evidence"]
        print(texto("cli.cmd_verify.claims_evidencias_ok_sin_sello",
              claims=total_report['claims'], ok=ev['ok'], unstamped=ev['unstamped'], drifted=ev['drifted'],
              missing=ev['missing']))
        for v in total_report["violations"][:50]:
            print(f"  ✗ {v['claim']} [{v['type']}] {v['detail']}")
        for w in total_report["warnings"][:20]:
            print(f"  ! {w['claim']} [{w['type']}] {w['detail']}")
        for s in total_report["suggestions"][:30]:
            print(f"  → {s['claim']}: {s['from']} → {s['to']} ({s['reason']})")
        print(texto("cli.cmd_verify.resultado_aprobada") if total_report["passed"] else texto("cli.cmd_verify.resultado_violacion_es",
              n_violations=len(total_report['violations'])))
    return 0 if total_report["passed"] else 1


def _load_verification(root: Path) -> dict | None:
    p = _verification_path(root)
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def cmd_metrics(a):
    root = Path(a.root).resolve()
    out = _output_dir(root)
    claims = ClaimStore(out).load_all()
    try:
        facts = load_facts(root)
    except FileNotFoundError:
        facts = None
    ver = _load_verification(root)
    m = compute_metrics(claims, facts, ver)
    m["usage"] = collect_usage(root)
    rec_p = root / ENCORE_DIR / "review" / "reconcile.json"
    if rec_p.exists():
        rec = json.loads(rec_p.read_text(encoding="utf-8"))
        m["fiscales"] = {k: rec.get(k) for k in ("names", "sampled", "judged", "outcomes", "agreement_rate", "hallucination_rate", "flagged_rate")}
    (root / ENCORE_DIR / "metrics.json").write_text(json.dumps(m, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    from .render.markdown import render_confidence_report
    sm = _state(root)
    p = render_confidence_report(out, m, ver, sm.state.get("project", ""))
    if a.json:
        _out(m, True)
    else:
        d = m["confidence_distribution"]
        print(texto("cli.cmd_metrics.claims_firme_al_ojimetro_cacho",
              claims_total=m['claims_total'], confirmed=d['confirmed'], inferred=d['inferred'], gap=d['gap'],
              confidence_index=medida(m['confidence_index']), traceability_density=medida(m['traceability_density']),
              blocking_gaps=m['blocking_gaps']))
        print(f"→ {ENCORE_DIR}/metrics.json  → {p.relative_to(root)}")
    return 0


def cmd_render(a):
    root = Path(a.root).resolve()
    out = _output_dir(root)
    claims = ClaimStore(out).load_all()
    try:
        facts = load_facts(root)
    except FileNotFoundError:
        facts = None
    ver = _load_verification(root)
    m = compute_metrics(claims, facts, ver)
    sm = _state(root)
    written = render_all(out, claims, facts, m, ver, sm.state.get("project", ""))
    for p in written:
        print("→", p.relative_to(root))
    return 0


def cmd_parity(a):
    root = Path(a.root).resolve()
    out = _output_dir(root)
    path = Path(a.file) if a.file else out / PARITY_FILE
    if not path.is_absolute():
        path = root / path
    try:
        spec = load_parity(path)
    except FileNotFoundError:
        print(texto("cli.cmd_parity.no_existe_escribe_ahi_los", rel=_rel(root, path)), file=sys.stderr)
        return 2
    except (OSError, ValueError) as e:
        print(f"✗ {_rel(root, path)}: {e}", file=sys.stderr)
        return 2
    claims = ClaimStore(out).load_all()
    rep = run_parity(spec, root, sides=a.side or None, claims=claims or None)
    (root / ENCORE_DIR / "parity-report.json").write_text(json.dumps(rep, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    md = render_parity_report(rep, out / "migration" / "parity-report.md")
    if a.json:
        _out(rep, True)
    else:
        for n, why in rep["sides_skipped"].items():
            print(texto("cli.cmd_parity.lado_omitido", n=n, why=why))
        for r in rep["results"]:
            marks = " ".join(f"{n}:{'✓' if s.get('passed') else '✗'}" for n, s in r["sides"].items())
            print(f"  {'✓' if r['passed'] else '✗'} {r['id']:8} {r['title'][:60]:60} {marks}")
            if not r["passed"]:
                for n, s in r["sides"].items():
                    if not s.get("passed"):
                        print(f"      {n}: {s.get('error') or '; '.join(s.get('diffs', []))}")
        cov = rep.get("coverage")
        if cov and cov["ratio"] is not None:
            print(texto("cli.cmd_parity.cobertura_de_claims_de_comportamiento",
                  n_covered=len(cov['covered']), behavioral_claims=cov['behavioral_claims'],
                  ratio=format(cov['ratio'] * 100, '.0f'))
                  + (texto("cli.cmd_parity.sin_escenario",
                      uncovered=', '.join(cov['uncovered'])) if cov["uncovered"] else ""))
        print(f"→ {md.relative_to(root)}")
        for n, note in (rep.get("sides_fallback") or {}).items():
            print(texto("cli.cmd_parity.lado", n=n, note=note))
        if rep.get("not_applicable"):
            print(texto("cli.cmd_parity.no_aplican_a_este_lado", not_applicable=', '.join(rep['not_applicable'])))
        where = ", ".join(rep["sides_run"]) or texto("cli.cmd_parity.ningun_lado")
        if rep["ok"] and rep.get("partial"):
            print(count(rep["scenarios"],
                        texto("cli.cmd_parity.resultado_parcial_un_escenario", passed=rep["passed"], where=where),
                        texto("cli.cmd_parity.resultado_parcial_escenarios_solo_en",
                              passed=rep["passed"], scenarios=rep["scenarios"], where=where)))
        else:
            print((texto("cli.cmd_parity.resultado_paridad") if rep["ok"] else texto("cli.cmd_parity.resultado"))
                  + count(rep["scenarios"], texto("cli.cmd_parity.un_escenario_en", passed=rep["passed"], where=where),
                          texto("cli.cmd_parity.escenarios_en", passed=rep["passed"], scenarios=rep["scenarios"], where=where))
                  + ("" if rep["ok"] or not rep.get("reasons") else " · " + "; ".join(rep["reasons"])))
    return 0 if rep["ok"] else 1


def _read_handoff(path):
    """El handoff, o None después de decir en una línea por qué no se pudo leer."""
    try:
        return load_handoff(path)
    except FileNotFoundError:
        print(texto("cli.read_handoff.no_encuentro_el_handoff", path=path), file=sys.stderr)
    except OSError as e:
        print(texto("cli.read_handoff.no_pude_leer_el_handoff", path=path, dato=e.strerror or e), file=sys.stderr)
    except ValueError as e:
        print(f"✗ {e}", file=sys.stderr)
    return None


def cmd_handoff(a):
    root = Path(a.root).resolve()
    h = _read_handoff(a.file)
    if h is None:
        return 2
    errs = validate_handoff(root, h)
    for e in errs:
        print("✗", e)
    print(texto("cli.cmd_handoff.handoff_valido") if not errs else texto("cli.cmd_handoff.problema_s", n_errs=len(errs)))
    return 1 if errs else 0


def cmd_state(a):
    root = Path(a.root).resolve()
    sm = _state(root)
    for note in sm.notes:
        print(f"⚠ {note}", file=sys.stderr)
    if not sm.path.exists() and a.action in ("show", "set-next", "set"):
        # sin state.json no hay proyecto: mostrar un estado «sano» de fábrica haría creer que sí lo hay
        if a.action == "show":
            _out({"initialized": False}, True)
        print(texto("cli.cmd_state.este_proyecto_aun_no_tiene"), file=sys.stderr)
        return 1
    if a.action == "show":
        _out(sm.status(), True)
        return 0
    if a.action in ("set-next", "set"):
        # lo que antes se editaba a mano en state.json, que ahora solo escribe el kernel
        try:
            if a.action == "set-next":
                if not a.agent or a.kv:
                    raise ValueError(texto("cli.cmd_state.uso_encorelab_state_set_next"))
                done = texto("cli.cmd_state.carpeta_de_la_nueva_version", set_next_folder=sm.set_next_folder(a.agent))
            else:
                pairs = [x for x in [a.agent, *(a.kv or [])] if x]
                if not pairs or any("=" not in x for x in pairs):
                    raise ValueError(texto("cli.cmd_state.uso_encorelab_state_set_campo"))
                fields = sm.set_profile(dict(x.split("=", 1) for x in pairs))
                done = " · ".join(f"{k}: {v}" for k, v in fields.items())
        except ValueError as e:
            print(f"✗ {e}", file=sys.stderr)
            return 2
        sm.save()
        print(f"✓ {done}")
        if a.action == "set" and "chat_language" in fields:
            # las reglas del asistente empiezan con el idioma en que le responde a la persona: no pueden decir otro
            from .agents.installer import refresh_rules
            redone = refresh_rules(root)
            if redone:
                print(texto("cli.cmd_state.reglas_del_asistente_rehechas", redone=", ".join(redone)))
        return 0
    if a.action == "checkpoint":
        data = {}
        for kv in a.kv or []:
            k, _, v = kv.partition("=")
            data[k] = v
        sm.checkpoint(a.agent, **data)
        sm.save()
        print(texto("cli.cmd_state.checkpoint_guardado", agent=a.agent))
        return 0
    if a.action == "specs":
        specs = dict(sm.state.get("specs") or {})
        if a.granularity:
            specs["granularity"] = a.granularity
            specs["custom_folders"] = list(a.folder or []) if a.granularity == "custom" else []   # solo valen con custom
            specs["decided_at"] = now_iso()
            sm.state["specs"] = specs
            sm.event("specs", granularity=a.granularity)
            sm.save()
            print(texto("cli.cmd_state.organizacion_de_las_specs", granularity=a.granularity))
            return 0
        _out(specs or {"granularity": None, "custom_folders": [], "decided_at": None}, True)
        return 0
    if a.action == "advance":
        h = _read_handoff(a.handoff) if a.handoff else None
        if a.handoff and h is None:
            return 2
        ver = _load_verification(root)
        phase_before = sm.phase
        try:
            nxt = sm.advance(h, ver, force=a.force)
        except GateError as e:
            print(texto("cli.cmd_state.transicion_rechazada"))
            for r in e.reasons:
                print("  -", r)
            return 1
        sm.save()
        u = (h or {}).get("usage") if isinstance(h, dict) else None
        if isinstance(u, dict):
            telemetry.record(root, {"kind": "handoff", "phase": phase_before, "agent": h.get("agent"), **{k: u.get(k) for k in ("model", "tokens_in", "tokens_out", "seconds")}})
        print(texto("cli.cmd_state.fase_agente", nxt=phase_name(nxt), agent=sm.status()['agent']))
        if phase_before != "init":
            _show_cards(sm, phase_before, nxt, h)
        closing = _stage_closing(sm, phase_before)
        if closing:
            print(closing)
        return 0
    return 2


def _show_cards(sm: StateMachine, before: str, nxt: str, handoff) -> None:
    """Las tarjetas de la fase que cerró (y de la etapa y el ciclo, si cerraron): en pantalla y en ``resumen-etapas.md``."""
    from . import cards
    forced = next((bool(e.get("forced")) for e in reversed(sm.state.get("events") or []) if e.get("type") == "advance"), False)
    try:
        for block in cards.on_advance(sm, before, nxt, handoff if isinstance(handoff, dict) else None, forced=forced):
            print(block)
    except Exception as e:               # la fase ya avanzó: una tarjeta que no se puede armar no deshace el avance
        print(texto("cli.show_cards.la_fase_avanzo_pero_no", name=type(e).__name__, e=e), file=sys.stderr)


def _stage_closing(sm: StateMachine, before: str) -> str | None:
    """Al cerrar una etapa, el kernel lo dice: es donde se detienen los dos modos por etapas."""
    from .hooks.check_policy import STAGES, stage_of, work_mode
    from .routes import stage_name
    mode, closed, after = work_mode(sm.state), stage_of(before), stage_of(sm.phase)
    if mode == "piloto" or not closed or closed == after:
        return None
    # las etapas se comparan por su clave (`Forja`, `Giro`…); lo que se muestra es su nombre en el idioma de ahora
    if not after:
        return (texto("cli.stage_closing.etapa_cerrada_y_ciclo_concluido", closed=stage_name(closed)))
    if mode == "paso" and closed == "Preflight":         # confirmar el brief ya es pedir que siga
        return (texto("cli.stage_closing.etapa_preflight_cerrada_el_si", after=stage_name(after), stages=STAGES[after][0]))
    ask = texto("cli.stage_closing.pide_confirmacion_para_seguir_con") if mode == "paso" else texto("cli.stage_closing.di_que_la_siguiente_es")
    return (texto("cli.stage_closing.etapa_cerrada_detente_aqui_muestra",
          closed=stage_name(closed), ask=ask, after=stage_name(after), stages=STAGES[after][0]))


def cmd_agents(a):
    reg = Registry(a.agents_root)
    if a.action == "list":
        for team, specs in reg.teams().items():
            print(f"\n{team}")
            for s in specs:
                mark = "M" if s.invocation == "model" else "U"
                print(f"  {mark} {s.name:34} {s.role:12} {s.description[:70]}")
        print(count(len(reg.agents), texto("cli.cmd_agents.un_agente"), texto("cli.cmd_agents.agentes", n_agents=len(reg.agents))))
        return 0
    if a.action == "doctor":
        errs = reg.doctor()
        if not reg.agents:      # sin carpeta o sin agentes no hay nada que revisar: decirlo, no dar un visto bueno
            errs = [reg.flaw()]
        for e in errs:
            print("✗", e)
        print(count(len(reg.agents), texto("cli.cmd_agents.un_agente_2"),
                    texto("cli.cmd_agents.agentes_2", n_agents=len(reg.agents))) + (texto("cli.cmd_agents.invariantes_integras") if not errs else texto("cli.cmd_agents.violacion_es",
              n_errs=len(errs))))
        return 1 if errs else 0
    root = Path(a.root).resolve()
    if a.action == "show":
        name = getattr(a, "name", None)
        if not name:
            print(texto("cli.cmd_agents.falta_el_nombre_del_agente"),
                  file=sys.stderr)
            return 2
        spec = reg.agents.get(name)
        if not spec:
            print(texto("cli.cmd_agents.no_existe_el_agente_mira", name=name), file=sys.stderr)
            return 1
        # primero la copia del proyecto (es la que la persona pudo ajustar); si no hay, la del paquete
        cands = [root / d / spec.name / "SKILL.md" for d in dict.fromkeys(x for e in ENGINES.values() for x in e["skills"])]
        path = next((c for c in cands if c.is_file()), spec.dir / "SKILL.md")
        if getattr(a, "path", False):
            print(path)
        else:
            print(f"<!-- {path} -->")
            print(path.read_text(encoding="utf-8", errors="replace"))
        return 0
    if a.action == "install":
        # sin --engine, los asistentes con los que ya se preparó el proyecto: uno de Codex no se llena de archivos de Claude
        engines = a.engine or [e for e in manifest_status(root).get("engines") or [] if e in ENGINES] or ["claude-code"]
        bad = [e for e in engines if e not in ENGINES]
        if bad:
            print(texto("cli.cmd_agents.engines_desconocidos_validos", bad=bad, engines=', '.join(ENGINES)), file=sys.stderr)
            return 2
        from .agents.installer import compare_versions, location_problem, newer_message
        problem = location_problem(root, nested=True)       # instalar a mano en una subcarpeta ya es pedirlo
        if problem:
            print(f"✗ {problem}", file=sys.stderr)
            return 2
        prev = manifest_status(root)
        before = prev.get("version")
        if compare_versions(before, __version__) == 1:      # no se mezclan agentes viejos en un proyecto más nuevo
            print(f"✗ {newer_message(before)}", file=sys.stderr)
            return 1
        # el bloqueo: se pide; si no, queda como estaba anotado (en una instalación nueva: no se pidió)
        hook = True if a.claude_hook else (None if prev.get("installed") else False)
        try:
            res = install(root, a.agents_root, engines, buckets=tuple(a.buckets.split(",")), project=a.project,
                          user=a.user, output_folder=a.output, only=a.only, claude_hook=hook)
        except PermissionError as e:
            print(texto("cli.cmd_agents.no_pude_escribir_en_sin", dato=e.filename or root), file=sys.stderr)
            return 1
        for n in res.get("notes", []):
            print("•", n)
        made, kept = len(res["created"]), len(res["skipped"])
        print(texto("cli.cmd_agents.instalados_para", engines=", ".join(engines),
              installed=count(res["agents"], texto("cli.cmd_agents.instalado_un_agente"),
                              texto("cli.cmd_agents.instalados_agentes", n=res["agents"])),
              created=count(made, texto("cli.cmd_agents.un_archivo_creado"), texto("cli.cmd_agents.archivos_creados", n=made)),
              skipped=count(kept, texto("cli.cmd_agents.un_omitido"), texto("cli.cmd_agents.omitidos", n=kept))))
        if compare_versions(res.get("version"), __version__) == -1:
            print(texto("cli.cmd_agents.lo_que_ya_estaba_sigue", version=res['version']))
        return 0
    if a.action == "status":
        _out(manifest_status(root), True)
        return 0
    if a.action == "uninstall":
        try:
            res = uninstall(root)
        except PermissionError as e:
            print(texto("cli.cmd_agents.no_pude_borrar_sin_permiso", dato=e.filename or root), file=sys.stderr)
            return 1
        if not res.get("installed"):
            print(texto("cli.cmd_agents.este_proyecto_no_tiene_agentes"))
            return 0
        print(texto("cli.cmd_agents.eliminados_conservados_los_modificaste",
              n_removed=len(res['removed']), n_kept=len(res['kept'])))
        for k in res["kept"]:
            print(f"  = {k}")
        for n in res.get("notes", []):
            print("•", n)
        return 0
    return 2


def _environment() -> dict:
    """Lo que hay en este computador: sirve para diagnosticar una instalación en Mac, Windows o Linux."""
    import platform
    import shutil
    from . import global_setup as gs
    exe = shutil.which("encorelab")
    tools = {b: shutil.which(b) for b in ("claude", "codex", "gemini", "agy", "git", "pipx", "uv")}
    return {"system": platform.system() or "?", "release": platform.release(), "machine": platform.machine(),
            "python": platform.python_version(), "python_executable": sys.executable,
            "python_ok": sys.version_info >= (3, 9), "encorelab": __version__, "command": exe,
            "package": str(Path(__file__).resolve().parent), "tools": tools, "setup": gs.status()}


def cmd_doctor(a):
    import platform
    from . import global_setup as gs
    from .agents.installer import enclosing_project, project_checkup
    env = _environment()
    # en macOS `release` es la versión del kernel Darwin (25.x), no la del sistema (26.x): se muestra la del sistema
    env["os_version"] = (platform.mac_ver()[0] if env["system"] == "Darwin" else "") or env["release"]
    root = Path(a.root).resolve()
    doors_bad, doors_warn = gs.problems(env["setup"])
    prepared = (root / ENCORE_DIR / "state.json").exists()
    check = project_checkup(root, on_path=bool(env["command"])) if prepared else None
    if check:
        check["warnings"] += gs.differs_from_project(root)
    outer = None if prepared else enclosing_project(root)
    if getattr(a, "json", False):
        reg = Registry(a.agents_root)
        inv = reg.doctor()
        _out({"environment": env, "agents": len(reg.agents), "invariants": inv,
              "doors": {"problems": doors_bad, "warnings": doors_warn}, "project": check,
              "inside": str(outer) if outer else None}, True)
        return 1 if inv or doors_bad or (check and check["problems"]) else 0
    name = {"Darwin": "macOS", "Windows": "Windows", "Linux": "Linux"}.get(env["system"], env["system"])
    print(texto("cli.cmd_doctor.computador_python",
          name=name, os_version=env['os_version'], machine=env['machine'], python=env['python'])
          + ("" if env["python_ok"] else texto("cli.cmd_doctor.se_necesita_3_9_o")))
    print(f"  encorelab {env['encorelab']} · " + (texto("cli.cmd_doctor.comando_en",
        command=env['command']) if env["command"] else
          texto("cli.cmd_doctor.el_comando_encorelab_no_esta")))
    t = env["tools"]
    found = [f"{lbl} ✓" for lbl, b in (("Claude Code", "claude"), ("Codex", "codex"), ("Gemini CLI", "gemini"), ("Antigravity", "agy")) if t[b]]
    print(texto("cli.cmd_doctor.asistentes") + (" · ".join(found) if found else texto("cli.cmd_doctor.ninguno_encontrado_en_el_path")))
    st = env["setup"]
    if st["installed"]:
        dirs = " · ".join(r["dir"] for r in st["targets"])
        print(texto("cli.cmd_doctor.comandos_de_usuario_encorelab_setup",
              dato='✗' if doors_bad else '✓', version=st['version'], dirs=dirs))
    else:
        print(texto("cli.cmd_doctor.comandos_de_usuario_encorelab_setup_2"))
    for p in doors_bad:                  # puertas que faltan, de otra versión o en una carpeta sin permiso
        print("  ✗", p)
    for p in doors_warn:
        print("  !", p)
    rc = cmd_agents(argparse.Namespace(action="doctor", agents_root=a.agents_root, root=a.root)) or (1 if doors_bad else 0)
    if outer:
        print(texto("cli.cmd_doctor.proyecto_esta_carpeta_esta_dentro", outer=outer))
    if check:
        sm = _state(root)
        st = sm.state
        probs = []
        if st.get("schema") not in ("encorelab.state/2", "encorelab.state/3"):
            probs.append(texto("cli.cmd_doctor.state_json_con_schema_desconocido"))
        if st.get("phase") not in ORDER:
            probs.append(texto("cli.cmd_doctor.fase_desconocida", phase=st.get('phase')))
        probs += check["problems"]       # versión, archivos que faltan y el bloqueo de Claude Code, leídos del disco
        for p in check["warnings"]:      # entre ellos, que el bloqueo depende del PATH con el que se abre Claude Code
            print("!", p)
        for p in probs:
            print("✗", p)
        print(texto("cli.cmd_doctor.proyecto") if not probs else texto("cli.cmd_doctor.proyecto_2", n_probs=len(probs)))
        rc = rc or (1 if probs else 0)
    return rc


# ---------------------------------------------------------------- instalación de usuario y puesta al día
def _language(a, scope: str) -> tuple[str, str]:
    """El idioma de este comando y de dónde salió (`idioma.decidir`). `main` lo deja en `a.language`."""
    return getattr(a, "language", None) or idioma.decidir(scope, a.root, getattr(a, "lang", None))


def cmd_setup(a):
    from . import global_setup as gs
    if a.status:
        st = gs.status()
        bad, warn = gs.problems(st)
        rc = 0 if st["installed"] and not bad else 1         # el código dice lo mismo que el texto, también con --json
        if a.json:
            _out(st, True); return rc
        if not st["installed"]:
            print(texto("cli.cmd_setup.comandos_de_usuario_no_instalados"))
            return 1
        print(texto("cli.cmd_setup.comandos_de_usuario_version",
            version=st['version']) + ("" if st["current"] else texto("cli.cmd_setup.el_kernel_es",
              version=__version__)))
        for r in st["targets"]:
            extra = "".join(f" · {n} {lbl}" for n, lbl in ((r["modified"], texto("cli.cmd_setup.modificado_s")),
                (r["missing"], texto("cli.cmd_setup.faltante_s"))) if n)
            print(texto("cli.cmd_setup.en",
                  label=r['label'], dato=', '.join(r['skills']) or texto("cli.cmd_setup.ninguno"), dir=r['dir'],
                  extra=extra))
        for p in bad:
            print("✗", p)
        for p in warn:
            print("!", p)
        return rc
    try:
        if a.uninstall:
            res = gs.uninstall()
            if a.json:
                _out(res, True); return 0
            if not res["installed"]:
                print(texto("cli.cmd_setup.no_habia_comandos_de_usuario"))
                if res["lang_removed"]:
                    print(texto("cli.cmd_setup.idioma_borrado"))
                return 0
            print(count(len(res["removed"]),
                        texto("cli.cmd_setup.quitado_un_archivo_conservados_los", n_kept=len(res["kept"])),
                        texto("cli.cmd_setup.quitados_archivos_conservados_los",
                              n_removed=len(res['removed']), n_kept=len(res['kept']))))
            for k in res["kept"]:
                print(f"  = {k}")
            if res["lang_removed"]:
                print(texto("cli.cmd_setup.idioma_borrado"))
            print(texto("cli.cmd_setup.los_proyectos_ya_preparados_con"))
            return 0
        recorded = (gs.load() or {}).get("version")
        if not getattr(a, "force", False) and gs.compare_versions(recorded, __version__) == 1:
            # igual que la renovación automática: lo que dejó un kernel más nuevo no se baja de versión sin pedirlo
            msg = (texto("cli.cmd_setup.los_comandos_de_usuario_son", recorded=recorded, version=__version__))
            if a.json:
                _out({"ok": False, "newer": True, "version": __version__, "installed_version": recorded, "message": msg}, True)
            else:
                print(f"✗ {msg}", file=sys.stderr)
            return 1
        alias = {"claude-code": "claude", "codex": "agents", "gemini": "agents", "gemini-cli": "agents", "antigravity": "agents"}
        lang, origin = _language(a, "computador")
        if origin == "computador" and not a.json and len(idioma.disponibles()) > 1:
            # el computador ya tiene idioma: no se pregunta de nuevo; se dice, con el comando para cambiarlo
            print(texto("cli.cmd_setup.idioma_de_este_computador", nombre=idioma.nombre(lang),
                        otros="|".join(x for x in idioma.opciones() if x != lang)))
        # el idioma queda guardado en el computador cuando alguien lo eligió: con --lang, con la variable o al preguntar
        res = gs.install(a.agents_root or idioma.carpeta_agentes(lang), [alias.get(e, e) for e in (a.engine or [])] or None,
                         force=getattr(a, "force", False), lang=lang, save_lang=origin in ("opcion", "variable", "pregunta"))
    except (ValueError, FileNotFoundError) as e:
        print(f"✗ {e}", file=sys.stderr)
        return 2
    except gs.Busy as e:
        print(f"✗ {e}", file=sys.stderr)
        return 1
    except OSError as e:                 # sin permiso en ~/.encorelab o en una carpeta de skills: mensaje, no un volcado
        print(texto("cli.cmd_setup.no_pude_escribir_en_revisa",
              dato=e.filename or gs.manifest_path().parent, dato2=e.strerror or e), file=sys.stderr)
        return 1
    if a.json:
        _out(res, True); return 0 if res["ok"] else 1
    print(f"EncoreLab {res['version']} · " + (texto("cli.cmd_setup.comandos_disponibles_en_todos_tus") if res["ok"] else
                                              texto("cli.cmd_setup.comandos_de_usuario_no_quedo")))
    reasons = {"enlace": texto("cli.cmd_setup.es_un_enlace_a_otra"), "modificada": texto("cli.cmd_setup.la_modificaste"),
        "ajena": texto("cli.cmd_setup.ya_existia_y_no_la")}
    for r in res["targets"] + res.get("others", []):     # lo pedido y lo que ya estaba anotado en otra parte
        done = r["installed"] or r["updated"] or r["current"]
        if r["error"]:
            print(texto("cli.cmd_setup.no_pude_escribir_en_revisa_2", label=r['label'], dir=r['dir'], error=r['error']))
            continue
        what = texto("cli.cmd_setup.instalados") if r["installed"] else (texto("cli.cmd_setup.actualizados") if r["updated"] else texto("cli.cmd_setup.ya_estaban_al_dia") if done else texto("cli.cmd_setup.no_instalados"))
        what += texto("cli.cmd_setup.menos", kept=', '.join(r['kept'])) if done and r["kept"] else ""
        mark ="✗" if not done else "!" if r["kept"] else "✓" if r["detected"] else "·"
        print(texto("cli.cmd_setup.en_2", mark=mark, label=r['label'], what=what, dir=r['dir'])
              + ("" if r["primary"] else texto("cli.cmd_setup.ya_estaba_instalado_ahi_tambien"))
              + ("" if r["detected"] or not done else texto("cli.cmd_setup.aun_no_lo_veo_instalado")))
        if done:
            print(texto("cli.cmd_setup.se_usan_asi", use=r['use']))
        for n in r["kept"]:
            print(texto("cli.cmd_setup.no_toque",
                  n=n, reasons=reasons.get(r['why'].get(n), texto("cli.cmd_setup.no_esta_como_encorelab_la"))))
        if r["kept"]:
            print(f"      {gs.kept_hint(r)}")
        for b in r["backups"]:           # --force: qué se reemplazó y dónde quedó lo que había
            print(f"      {b}")
        for note in gs.retired_notes(r):     # un comando que cambió de nombre
            print(f"      · {note}")
    for d in res.get("dropped", []):
        print(texto("cli.cmd_setup.ya_no_existe_la_saque", d=d))
    if not res["ok"]:
        print(texto("cli.cmd_setup.no_quedo_todo_instalado_revisa"))
        return 1
    print(texto("cli.cmd_setup.listo_abre_tu_asistente_en"))
    print(texto("cli.cmd_setup.piloto_automatico_la_primera_vez"))
    print(texto("cli.cmd_setup.ahi_sus_agentes_sin_tocar"))
    print(texto("cli.cmd_setup.si_un_proyecto_trae_su"))
    print(texto("cli.cmd_setup.proyecto_y_codex_muestra_las"))
    return 0


def cmd_upgrade(a):
    from . import upgrade as up
    try:
        res = up.run(check=a.check, say=(lambda m: print(m, file=sys.stderr)) if a.json else print)
    except up.UpgradeError as e:
        if a.json:
            _out({"status": "sin-consulta", "installed": __version__, "error": str(e)}, True)
        else:
            print(f"✗ {e}", file=sys.stderr)
        return 1
    failed = res["status"] == "fallo"
    if a.json:
        _out(res, True)
        return 1 if failed else 0
    status, new = res["status"], res["latest"]
    if status == "al-dia":
        print(texto("cli.cmd_upgrade.tienes_la_ultima_version_de", installed=res['installed'])
              + (texto("cli.cmd_upgrade.pypi_publica_la", new=new) if new != res["installed"] else ""))
        for n in res["notes"]:
            print(f"  {n}")
    elif status == "hay-nueva":
        print(texto("cli.cmd_upgrade.hay_una_version_nueva_de", new=new, installed=res['installed']))
        print(texto("cli.cmd_upgrade.para_instalarla_encorelab_upgrade"))
        print(texto("cli.cmd_upgrade.que_cambia", releases_url=up.RELEASES_URL))
        for n in res["notes"]:
            print(f"  {n}")
    elif status == "manual":
        print(texto("cli.cmd_upgrade.hay_una_version_nueva_de", new=new, installed=res['installed']))
        print(texto("cli.cmd_upgrade.en_windows_un_programa_no")
              if res["installer"] in ("pipx", "uv") and os.name == "nt" else texto("cli.cmd_upgrade.actualizala_con"))
        print(f"  {res['command']}")
        for n in res["notes"]:
            print(f"  {n}")
        print(texto("cli.cmd_upgrade.despues_en_cada_proyecto_que"))
    elif status == "actualizado":
        print(f"✓ EncoreLab {res['installed']} → {res['installed_after']}.")
        for n in res["notes"]:
            print(f"  {n}")
        print(texto("cli.cmd_upgrade.falta_ponerlo_al_dia_en"))
    else:
        print(texto("cli.cmd_upgrade.hay_una_version_nueva_y", new=new, installed=res['installed']), file=sys.stderr)
        for n in res["notes"]:
            print(f"  {n}", file=sys.stderr)
        print(texto("cli.cmd_upgrade.el_comando_que_intente", command=res['command']), file=sys.stderr)
    return 1 if failed else 0


def _renewed(res: dict) -> str:
    """Lo que hizo una puesta al día, en una línea: «60 actualizados · 1 archivo nuevo · 0 conservados»."""
    updated, created, kept = (len(res[k]) for k in ("updated", "created", "kept"))
    return " · ".join((
        count(updated, texto("cli.cmd_update.un_actualizado"), texto("cli.cmd_update.actualizados", n=updated)),
        count(created, texto("cli.cmd_update.un_archivo_nuevo"), texto("cli.cmd_update.archivos_nuevos", n=created)),
        count(kept, texto("cli.cmd_update.un_conservado"), texto("cli.cmd_update.conservados", n=kept))))


def cmd_update(a):
    root = Path(a.root).resolve()
    from .agents.installer import location_problem
    problem = location_problem(root, nested=True)       # la carpeta de usuario preparada por error no se pone al día
    if problem:
        print(f"✗ {problem}", file=sys.stderr)
        return 2
    # el bloqueo de Claude Code queda como estaba, salvo que la persona pida crearlo o descartarlo
    hook = True if getattr(a, "claude_hook", False) else False if getattr(a, "no_claude_hook", False) else None
    try:
        res = update_project(root, a.agents_root, downgrade=getattr(a, "downgrade", False), claude_hook=hook)
    except PermissionError as e:
        print(texto("cli.cmd_update.no_pude_escribir_en_sin", dato=e.filename or root), file=sys.stderr)
        return 1
    refused = not res.get("installed") or bool(res.get("newer"))
    if a.json:
        _out(res, True); return 1 if refused else 0
    if not res.get("installed"):
        if res.get("inside"):
            print(texto("cli.cmd_update.esta_carpeta_esta_dentro_del", inside=res['inside']))
        else:
            # sin terminal, `encorelab init` a secas no pregunta nada: se dice el comando completo
            print(texto("cli.cmd_update.este_proyecto_aun_no_tiene"))
        return 1
    if res.get("newer") or res.get("manifest") is False:  # proyecto de un kernel más nuevo, o sin agentes instalados
        for n in res.get("notes", []):
            print("✗" if res.get("newer") else "•", n)
        return 1 if res.get("newer") else 0
    same = res.get("from") == res["to"]
    done = res.get("version") == res["to"]               # la versión solo se anota cuando todo quedó en ella
    print((f"EncoreLab {res['to']}" + ("" if same or not res.get("from") else texto("cli.cmd_update.antes",
          from_=res['from'])) if done else
           texto("cli.cmd_update.encorelab_puesta_al_dia_incompleta", version=res.get('version'), to=res['to']))
          + " · " + _renewed(res)
          + (count(len(res["retired"]), texto("cli.cmd_update.un_retirado"),
                   texto("cli.cmd_update.retirados", n_retired=len(res['retired']))) if res.get("retired") else ""))
    for k in res["kept"]:
        print(texto("cli.cmd_update.lo_modificaste_tu_o_no", k=k))
    for n in res.get("notes", []):
        print("•", n)
    print(texto("cli.cmd_update.el_estado_del_ciclo_la"))
    _refresh_decisions(root)
    from . import global_setup as gs
    if not gs.load():
        print(texto("cli.cmd_update.aun_no_corres_encorelab_setup"))
    return 0


# ---------------------------------------------------------------- el idioma
def _wrong_language(asked) -> str | None:
    """Por qué no sirve el idioma que se pidió (`--lang`, `encorelab lang <idioma>` o, en `init`, la variable). None: sirve."""
    code = idioma.publicado(asked)
    if not code:
        return texto("cli.main.no_tengo_ese_idioma", pedido=asked,
                     hay=", ".join(f"{x} ({idioma.nombre(x)})" for x in idioma.opciones()))
    if idioma.no_viaja(code):
        return texto("cli.main.no_viaja_ese_idioma", pedido=idioma.nombre(code), suyo=idioma.nombre(idioma.del_paquete()))
    return None


def _forget_variable() -> str:
    """El comando que quita ENCORELAB_LANG de esta terminal."""
    return f"Remove-Item Env:{idioma.VARIABLE}" if os.name == "nt" else f"unset {idioma.VARIABLE}"


def _variable_line(says: str) -> str:
    return texto("cli.cmd_lang.variable_dice_otro", variable=idioma.VARIABLE, nombre=idioma.nombre(says), quitar=_forget_variable())


def _show_language(root: Path, as_json: bool) -> int:
    """``encorelab lang``: el idioma del proyecto y el del computador, de dónde sale cada uno y cómo cambiarlos."""
    from .agents.installer import enclosing_project
    project, origin = idioma.anotado_en(root)
    outer = None if project else enclosing_project(root)
    saved = idioma.del_computador()
    computer = saved or idioma.BASE
    variable = idioma.publicado(os.environ.get(idioma.VARIABLE))
    options = [x for x in idioma.opciones() if not idioma.no_viaja(x)]
    if as_json:
        _out({"project": {"lang": project, "source": origin, "inside": str(outer) if outer else None},
              "computer": {"lang": computer, "source": "guardado" if saved else "defecto"},
              "variable": variable, "available": options}, True)
        return 0
    name = idioma.nombre(project) if project else ""
    print({"estado": texto("cli.cmd_lang.proyecto_estado", nombre=name, encore_dir=ENCORE_DIR),
           "registro": texto("cli.cmd_lang.proyecto_registro", nombre=name, encore_dir=ENCORE_DIR),
           "danado": texto("cli.cmd_lang.proyecto_danado", nombre=name, encore_dir=ENCORE_DIR),
           "sin_anotar": texto("cli.cmd_lang.proyecto_sin_anotar", nombre=name)}.get(origin)
          or (texto("cli.cmd_lang.proyecto_dentro_de", outer=outer) if outer else texto("cli.cmd_lang.proyecto_no_hay")))
    if saved:
        print(texto("cli.cmd_lang.computador_guardado", nombre=idioma.nombre(computer), archivo=idioma.archivo_computador()))
    elif idioma.del_paquete() in (None, computer):       # un paquete en otro idioma no va a hablar español: no se dice
        print(texto("cli.cmd_lang.computador_nadie_eligio", nombre=idioma.nombre(computer)))
    # el lanzador de un paquete exportado siempre deja la variable puesta con el idioma del paquete: eso no se avisa
    if idioma.variable_distinta(computer) not in (None, idioma.del_paquete()):
        print(_variable_line(variable))
    if len(options) < 2:
        print(texto("cli.cmd_lang.solo_hay_uno", nombre=idioma.nombre((options or [idioma.BASE])[0])))
        return 0
    others = "|".join(x for x in options if not (x == computer and project in (None, x)))
    if project:
        print(texto("cli.cmd_lang.como_cambiar_los_dos", otros=others))
        print(texto("cli.cmd_lang.como_cambiar_el_proyecto", otros="|".join(x for x in options if x != project)))
    else:
        print(texto("cli.cmd_lang.como_cambiar_el_computador", otros=others))
    return 0


def _plain_language(value, code: str) -> bool:
    """¿``chat_language`` o ``doc_language`` dice solo ese idioma? Uno con más detalle (`es-CL`) lo eligió la persona."""
    raw = str(value or "").strip().lower()
    return not raw or raw == code or idioma.ALIAS.get(raw) == code


def _language_in_project(root: Path, sm: StateMachine, before: str, code: str) -> dict:
    """La parte del proyecto de ``encorelab lang <idioma>``, ya comprobado que se puede: guarda el idioma y copia.

    El idioma se guarda primero y de una vez: si la copia se corta, el proyecto ya dice el idioma nuevo y repetir el
    comando la termina. Un ``OSError`` al guardar sale de aquí tal cual (no cambió nada); uno al copiar va en ``error``.
    """
    from .agents.installer import _write_json
    from .hooks.check_policy import ROUTE_OPEN, route_state
    from .setup_wizard import translate_context
    new = {"lang": code}
    noted = idioma.normalizar(sm.state.get("lang")) or before      # el anotado, aunque no esté publicado y no mande
    for field in ("chat_language", "doc_language"):
        if _plain_language(sm.state.get(field), before) or _plain_language(sm.state.get(field), noted):
            new[field] = code
    new = {k: v for k, v in new.items() if sm.state.get(k) != v}
    if new:
        sm.state.update(new)
        sm.event("set", fields=sorted(new))
        _write_json(sm.path, sm.state)
    idioma.usar(code)                                    # lo que sigue, avisos y reglas, ya sale en el idioma nuevo
    res = {"lang": code, "before": before, "fields": sorted(new),
           "respected": {k: sm.state[k] for k in ("chat_language", "doc_language") if not _plain_language(sm.state.get(k), code)},
           "route_open": (route_state(root) or {}).get("status") in ROUTE_OPEN,
           "updated": [], "created": [], "kept": [], "notes": [], "context": None, "error": None}
    try:
        done = update_project(root, idioma.carpeta_agentes(code))
        res.update({k: done.get(k) or [] for k in ("updated", "created", "kept", "notes")})
        res["context"] = translate_context(root, sm.output_dir, sm.phase)
    except OSError as e:
        res["error"] = f"{e.filename or root}: {e.strerror or e}"
    return res


def _language_in_computer(code: str) -> dict:
    """La parte del computador: ``~/.encorelab/lang`` y los comandos de usuario que ya están instalados. Nunca lanza."""
    from . import global_setup as gs
    res = {"lang": code, "before": idioma.del_computador(), "saved": False, "commands": None, "targets": [], "error": None}
    try:
        idioma.guardar_computador(code)
        res["saved"] = True
        source = idioma.carpeta_agentes(code)
        if not gs.load():
            res["commands"] = "no_instalados"            # no se instala nada donde no había: eso es `encorelab setup`
        elif not source.is_dir():
            res["commands"] = "no_vienen"                # el paquete de claude.ai no trae comandos de usuario
        else:
            done = gs.install(source, refresh=True, lang=code, wait=15.0)
            res["commands"], res["targets"] = "renovados", done["targets"]
            res["error"] = "; ".join(f"{r['dir']}: {r['error']}" for r in done["targets"] if r["error"]) or None
    except (OSError, RuntimeError) as e:                 # RuntimeError: otro comando los instala, o no hay carpeta de usuario
        res["error"] = str(getattr(e, "strerror", None) or e)
    return res


def cmd_lang(a):
    """``encorelab lang``: ver el idioma, o cambiarlo sin perder nada (sección 6 de ``i18n/PLAN.md``).

    Primero se comprueba todo sin escribir; después se guarda el idioma; al final se copian los archivos. Así un comando
    cortado se termina repitiéndolo.
    """
    from . import global_setup as gs
    from .agents.installer import _kernel_only, enclosing_project, location_problem, update_problem
    root = Path(a.root).resolve()
    if a.language_wanted is None:
        if a.project_only:
            print("✗ " + texto("cli.cmd_lang.falta_el_idioma"), file=sys.stderr)
            return 2
        return _show_language(root, a.json)
    wrong = _wrong_language(a.language_wanted)
    if wrong:
        print(f"✗ {wrong}", file=sys.stderr)
        return 2
    code, before = idioma.publicado(a.language_wanted), idioma.del_proyecto(root)
    # 1 · comprobar: nada de esto escribe
    if before:
        problem = location_problem(root, nested=True)    # la carpeta de usuario preparada por error no se pone al día
        if problem:
            print(f"✗ {problem}", file=sys.stderr)
            return 2
    elif a.project_only:
        print("✗ " + texto("cli.cmd_lang.solo_el_proyecto_sin_proyecto"), file=sys.stderr)
        return 1
    source = idioma.carpeta_agentes(code)
    problem = update_problem(root, source) if before else None if _kernel_only() else Registry(source).problem()
    if not problem and not a.project_only:
        recorded = None
        try:
            recorded = (gs.load() or {}).get("version")
        except RuntimeError:                             # este usuario no tiene carpeta: se dirá al guardar
            pass
        if gs.compare_versions(recorded, __version__) == 1:
            problem = texto("cli.cmd_setup.los_comandos_de_usuario_son", recorded=recorded, version=__version__)
    if problem:
        print(f"✗ {problem}", file=sys.stderr)
        return 1
    sm = _state(root) if before else None                # un state.json dañado se detiene aquí, con su explicación
    # 2 y 3 · guardar el idioma y copiar
    try:
        project = _language_in_project(root, sm, before, code) if sm else None
    except OSError as e:
        print("✗ " + texto("cli.cmd_lang.no_pude_guardar", donde=e.filename or root, error=e.strerror or e), file=sys.stderr)
        return 1
    computer = None if a.project_only else _language_in_computer(code)
    idioma.usar(code)
    variable = idioma.variable_distinta(code)            # solo si dice otro idioma que el que se acaba de pedir
    outer = None if before else enclosing_project(root)
    failed = any(x and x["error"] for x in (project, computer))
    if a.json:
        _out({"ok": not failed, "lang": code, "project": project, "computer": computer, "variable": variable,
              "inside": str(outer) if outer else None}, True)
        return 1 if failed else 0
    if project:
        _print_project_language(root, sm, project)
    if computer:
        _print_computer_language(computer)
    if outer:
        print(texto("cli.cmd_lang.dentro_de_un_proyecto", outer=outer))
    elif not project and computer["saved"]:
        print(texto("cli.cmd_lang.sin_proyecto"))
    if variable:
        print("! " + _variable_line(variable))
    return 1 if failed else 0


def _print_project_language(root: Path, sm: StateMachine, res: dict) -> None:
    code = res["lang"]
    name = idioma.nombre(code)
    print(texto("cli.cmd_lang.proyecto_ya_estaba", nombre=name) if res["before"] == code else
          texto("cli.cmd_lang.proyecto_cambio", nombre=name))
    if res["error"]:
        print(texto("cli.cmd_lang.proyecto_a_medias", error=res["error"]), file=sys.stderr)
    else:
        print(texto("cli.cmd_lang.agentes_y_reglas", cuenta=_renewed(res)))
    for k in res["kept"]:
        print(texto("cli.cmd_update.lo_modificaste_tu_o_no", k=k))
    for n in res["notes"]:
        print("•", n)
    from .agents.installer import chat_language_name
    if "chat_language" in res["respected"]:
        print(texto("cli.cmd_lang.tu_asistente_sigue_en", idioma=chat_language_name(res["respected"]["chat_language"]), codigo=code))
    if "doc_language" in res["respected"]:
        print(texto("cli.cmd_lang.los_documentos_siguen_en", idioma=chat_language_name(res["respected"]["doc_language"]), codigo=code))
    print(texto("cli.cmd_lang.los_documentos_no_cambian"))
    where = _rel(root, sm.output_dir / "inputs" / "contexto.md")
    if res["context"] == "guardado":
        print(texto("cli.cmd_lang.contexto_guardado", where=where))
    elif res["context"] == "citado":
        print(texto("cli.cmd_lang.contexto_citado", where=where))
    elif res["context"] == "editado":
        print(texto("cli.cmd_lang.contexto_editado", where=where))
    if res["route_open"]:
        print(texto("cli.cmd_lang.la_ruta_a_la_medida"))
    if not res["error"]:
        _refresh_decisions(root)


def _print_computer_language(res: dict) -> None:
    from . import global_setup as gs
    name = idioma.nombre(res["lang"])
    if not res["saved"]:
        try:
            where = str(idioma.archivo_computador())
        except RuntimeError:                             # este usuario no tiene carpeta
            where = "~/.encorelab/lang"
        print(texto("cli.cmd_lang.computador_no_se_pudo", archivo=where, error=res["error"]), file=sys.stderr)
        return
    print(texto("cli.cmd_lang.computador_ya_estaba", nombre=name) if res["before"] == res["lang"] else
          texto("cli.cmd_lang.computador_cambio", nombre=name))
    if res["error"]:
        print(texto("cli.cmd_lang.computador_a_medias", error=res["error"]), file=sys.stderr)
    dirs = [r["dir"] for r in res["targets"] if not r["error"] and (r["installed"] or r["updated"] or r["current"])]
    if dirs:
        print(texto("cli.cmd_lang.comandos_en", dirs=" · ".join(dirs)))
    for r in res["targets"]:
        if r["kept"]:
            print(texto("cli.cmd_lang.comandos_sin_tocar", kept=", ".join(r["kept"]), dir=r["dir"], kept_hint=gs.kept_hint(r)))
        for note in gs.retired_notes(r):
            print(f"  · {note}")
    if res["commands"] == "no_instalados":
        print(texto("cli.cmd_lang.comandos_no_instalados"))
    elif res["commands"] == "no_vienen":
        print(texto("cli.cmd_lang.comandos_no_vienen"))


def _refresh_decisions(root: Path) -> None:
    """Después de poner al día el proyecto: un informe de decisiones de una versión anterior gana dónde responderlas."""
    try:
        from . import decisions as dc
        if dc.refresh_report(root):
            print(texto("cli.cmd_update.ahora_puedes_responder_las_decisiones",
                  relative_to=dc.report_path(root).relative_to(root).as_posix()))
    except (OSError, ValueError):
        pass                                             # la puesta al día no depende del informe de decisiones


def cmd_hook(a):
    """Punto de entrada de los hooks de los asistentes: lee el evento por stdin y responde por stdout.

    ``policy`` revisa una escritura o una pregunta (PreToolUse) y ``stop`` atiende el fin del turno (Stop). Un nombre
    que esta versión no conoce termina en silencio con código 0: un hook que registró un kernel más nuevo no debe
    bloquear a quien todavía tiene este.
    """
    from .hooks import check_policy
    check_policy.main([a.name or "policy"])
    return 0


# ---------------------------------------------------------------- brief (Acto 0)
def cmd_brief(a):
    from .brief import TEMPLATE, target_conflict, validate_brief
    root = Path(a.root).resolve()
    p = root / ENCORE_DIR / "brief.json"
    if a.action == "template":
        if p.exists() and not a.force:
            print(texto("cli.cmd_brief.brief_json_ya_existe_use", encore_dir=ENCORE_DIR))
            return 1
        p.parent.mkdir(parents=True, exist_ok=True)
        b = dict(TEMPLATE)
        b["project"] = _state(root).state.get("project", root.name)
        p.write_text(json.dumps(b, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(texto("cli.cmd_brief.brief_json_plantilla_completela_con", encore_dir=ENCORE_DIR))
        return 0
    if not p.exists():
        print(texto("cli.cmd_brief.no_existe_brief_json_encorelab", encore_dir=ENCORE_DIR), file=sys.stderr)
        return 1
    try:
        b = json.loads(p.read_bytes())         # lo edita la persona: desde bytes vale con BOM y en UTF-16
    except (UnicodeDecodeError, ValueError) as e:
        print(texto("cli.cmd_brief.brief_json_no_es_json", encore_dir=ENCORE_DIR, e=e), file=sys.stderr)
        return 1
    if a.action == "show":
        _out(b, True)
        return 0
    errs = validate_brief(b)
    clash = target_conflict(root, b)
    if clash:
        errs.append(clash)
    for e in errs:
        print("✗", e)
    print(texto("cli.cmd_brief.brief_valido") if not errs else texto("cli.cmd_brief.problema_s", n_errs=len(errs)))
    return 1 if errs else 0


# ---------------------------------------------------------------- Los Fiscales
def _review_dir(root: Path) -> Path:
    return root / ENCORE_DIR / review.REVIEW_DIR


def _brief(root: Path) -> dict:
    p = root / ENCORE_DIR / "brief.json"
    try:
        return json.loads(p.read_bytes()) if p.exists() else {}
    except (OSError, UnicodeDecodeError, ValueError):
        return {}


def _config(root: Path) -> dict:
    p = root / ENCORE_DIR / "config.json"
    try:
        return json.loads(p.read_bytes())      # lo edita la persona: desde bytes vale con BOM y en UTF-16, como en el hook
    except (OSError, UnicodeDecodeError, ValueError):
        return {}


def cmd_review(a):
    root = Path(a.root).resolve()
    rdir = _review_dir(root)
    out = _output_dir(root)
    store = ClaimStore(out)
    pk_path = rdir / "packet.json"
    rv_cfg = (_brief(root).get("reviewers") or {})
    if a.action == "delivery":
        sm = _state(root)
        code_dir = root / (sm.state.get("next_folder") or "_encore_next")
        prompt = review.build_delivery_prompt(root, store.load_all(), code_dir, _brief(root))
        if not a.engine:
            print(prompt); return 0
        rdir.mkdir(parents=True, exist_ok=True)
        res = review.run_engine(a.engine, prompt, root, _config(root).get("review_engines"), timeout=a.timeout)
        telemetry.record_engine_call(root, res, "delivery", sm.phase)
        (rdir / f"{a.engine}-delivery.raw.txt").write_text(res["stdout"], encoding="utf-8")
        try:
            rows = review.normalize_findings(review.extract_json_array(res["stdout"]))
        except ValueError:
            print(texto("cli.cmd_review.no_devolvio_un_arreglo_json", engine=a.engine)); return 1
        (rdir / f"{a.engine}-delivery.json").write_text(json.dumps({"engine": a.engine, "seconds": res["seconds"],
            "findings": rows}, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        by = {k: sum(1 for r in rows if r["severity"] == k) for k in ("alta", "media", "baja")}
        print(texto("cli.cmd_review.hallazgo_s_alta_media_baja",
              engine=a.engine, n_rows=len(rows), alta=by['alta'], media=by['media'], baja=by['baja']))
        for r in rows:
            print(f"  [{severity_name(r['severity'])}] {r.get('claim_id') or '—'} {r.get('file')}:{r.get('line')} · {r['finding']}")
        return 0
    if a.action == "pack":
        sample = a.sample or int(rv_cfg.get("sample", 20))
        pk = review.build_packet(root, store.load_all(), sample=sample, unit=a.unit, seed=a.seed)
        rdir.mkdir(parents=True, exist_ok=True)
        pk_path.write_text(json.dumps(pk, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        chars = len(review.render_items(pk))
        one = (texto("cli.cmd_review.paquete_una_claim_de_una", chars=chars // 4) if pk["pool"] == 1 else
               texto("cli.cmd_review.paquete_una_claim_de_varias", pool=pk["pool"], chars=chars // 4))
        print(count(len(pk["items"]), one, texto("cli.cmd_review.paquete_claims_de_candidatas_tokens",
                                                 n_items=len(pk["items"]), pool=pk["pool"], chars=chars // 4)))
        print(f"→ {pk_path.relative_to(root)}")
        return 0
    if not pk_path.exists():
        print(texto("cli.cmd_review.falta_el_paquete_ejecute_encorelab"), file=sys.stderr)
        return 1
    pk = json.loads(pk_path.read_text(encoding="utf-8"))
    if a.action == "prompt":
        text = review.build_prompt(a.role, pk, _brief(root))
        if a.out:                    # a un archivo: igual en bash, PowerShell y cmd (sin redirección ni /tmp)
            dest = Path(a.out) if Path(a.out).is_absolute() else root / a.out
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_text(text + "\n", encoding="utf-8")
            print(texto("cli.cmd_review.prompt_del_fiscal_en", role=a.role, rel=_rel(root, dest)))
            return 0
        print(text)
        return 0
    if a.action in ("run", "record"):
        reviewer = a.reviewer or a.engine
        if not reviewer:
            print(texto("cli.cmd_review.indique_engine_run_o_reviewer"), file=sys.stderr)
            return 2
        meta = {"engine": a.engine or reviewer}
        if a.action == "run":
            prompt = review.build_prompt(a.role, pk, _brief(root))
            try:
                res = review.run_engine(a.engine, prompt, root, _config(root).get("review_engines"), timeout=a.timeout)
            except (FileNotFoundError, ValueError) as e:
                print(f"✗ {e}", file=sys.stderr)
                return 1
            telemetry.record_engine_call(root, res, a.role, _state(root).phase)
            raw = rdir / f"{reviewer}-{a.role}.raw.txt"
            raw.write_text(res["stdout"] + ("\n--- stderr ---\n" + res["stderr"] if res["stderr"] else ""), encoding="utf-8")
            meta.update({k: res[k] for k in ("seconds", "prompt_chars", "returncode")})
            text = res["stdout"]
        else:
            text = Path(a.file).read_text(encoding="utf-8") if a.file else sys.stdin.read()
        try:
            rows = review.extract_json_array(text)
        except ValueError as e:
            print(texto("cli.cmd_review.salida_cruda_en_encorelab_review", e=e), file=sys.stderr)
            return 1
        if a.role == "optimizer":
            props_p = rdir / "proposals.json"
            old = json.loads(props_p.read_text(encoding="utf-8")) if props_p.exists() else []
            old = [p for p in old if p.get("by") != reviewer]
            props = old + review.normalize_proposals(rows, reviewer, start=len(old) + 1)
            props_p.write_text(json.dumps(props, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            review.save_records(rdir, reviewer, "optimizer", [], meta)
            new, where = len(props) - len(old), props_p.relative_to(root)
            print(count(new, texto("cli.cmd_review.una_propuesta", reviewer=reviewer, relative_to=where),
                        texto("cli.cmd_review.propuestas", reviewer=reviewer, n_props=new, relative_to=where)))
            return 0
        verdicts = review.normalize_verdicts(rows, pk)
        p = review.save_records(rdir, reviewer, "critic", verdicts, meta)
        from collections import Counter
        c = Counter(v["verdict"] for v in verdicts)
        print(count(len(pk["items"]), texto("cli.cmd_review.un_veredicto", reviewer=reviewer, n_verdicts=len(verdicts)),
                    texto("cli.cmd_review.veredictos", reviewer=reviewer, n_verdicts=len(verdicts), n_items=len(pk["items"])))
              + " · ".join(f"{k} {n}" for k, n in c.items()))
        print(f"→ {p.relative_to(root)}")
        return 0
    if a.action == "reconcile":
        recs = review.load_records(rdir, "critic")
        rec = review.reconcile(pk, recs)
        (rdir / "reconcile.json").write_text(json.dumps(rec, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        props_p = rdir / "proposals.json"
        props = json.loads(props_p.read_text(encoding="utf-8")) if props_p.exists() else []
        md = out / "fiscales-report.md"
        md.parent.mkdir(parents=True, exist_ok=True)
        md.write_text(review.render_reconcile_md(rec, props), encoding="utf-8")
        applied = 0
        if a.apply:
            by_agent = {f.stem: store.load(f.stem) for f in store.files()}
            applied = review.apply_reconcile(by_agent, rec)
            for ag, cs in by_agent.items():
                store.save(ag, cs)
        o = rec["outcomes"]
        pct = lambda x: texto("cli.cmd_review.n_d") if x is None else f"{x * 100:.0f}%"
        print(texto("cli.cmd_review.fiscales_juzgadas_acuerdo_alucinacion",
              names=', '.join(rec['names']), judged=rec['judged'], sampled=rec['sampled'], pct=pct(rec['agreement_rate']),
              pct2=pct(rec['hallucination_rate']), disputed=o.get('disputed', 0)) + (texto("cli.cmd_review.reclasificadas",
                    applied=applied) if a.apply else ""))
        print(f"→ {md.relative_to(root)}")
        return 0
    if a.action == "decide":
        props_p = rdir / "proposals.json"
        props = json.loads(props_p.read_text(encoding="utf-8")) if props_p.exists() else []
        for p in props:
            if p["id"] == a.proposal:
                if not a.decision:
                    print(texto("cli.cmd_review.uso_encorelab_review_decide_p"), file=sys.stderr)
                    return 2
                who = _who(root, a, texto("cli.cmd_review.usa_by_piloto_note_por"))
                if who is None:
                    return 2
                p["status"] = {"accept": "accepted", "reject": "rejected"}[a.decision]
                p["decided_at"] = now_iso()
                p["decided_by"] = who
                if a.note:
                    p["decision_note"] = a.note
                props_p.write_text(json.dumps(props, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
                print(f"{p['id']} → {p['status']}")
                return 0
        print(texto("cli.cmd_review.no_existe", proposal=a.proposal), file=sys.stderr)
        return 1
    return 2


# ---------------------------------------------------------------- ODD (EncoreBuild)
def cmd_odd(a):
    from .odd import check_features, new_feature
    root = Path(a.root).resolve()
    tasks = _output_dir(root) / "build" / "tasks"
    if a.action == "new":
        odd_cfg = (_brief(root).get("odd") or {})
        try:
            p = new_feature(tasks, a.name, a.objective or "", tdd=a.tdd or bool(odd_cfg.get("tdd")),
                            runner=a.runner or odd_cfg.get("runner"), slice_lines=int(odd_cfg.get("slice_lines", 400)))
        except FileExistsError as e:
            print(f"✗ {e}", file=sys.stderr)
            return 1
        print(f"→ {p.relative_to(root)}")
        return 0
    known = {c.id for c in ClaimStore(_output_dir(root)).load_all()}
    from .hypothesis import known_ids
    rep = check_features(tasks, known_claims=known, known_hypotheses=known_ids(root))
    if a.json:
        _out(rep, True)
    else:
        for f in rep["features"]:
            cited = len(f["claims_cited"])
            print(texto("cli.cmd_odd.feature", file=format(f["file"], "40"),
                  tasks=count(f["tasks"], texto("cli.cmd_odd.una_tarea", done=f["done"]),
                              texto("cli.cmd_odd.tareas", done=f["done"], tasks=f["tasks"])),
                  cited=count(cited, texto("cli.cmd_odd.una_claim_citada"), texto("cli.cmd_odd.claims_citadas", n=cited))))
        for e in rep["errors"][:40]:
            print("  ✗", e)
        print(texto("cli.cmd_odd.resultado_odd_integro") if not rep["errors"] else texto("cli.cmd_odd.resultado_problema_s",
              n_errors=len(rep['errors'])))
    return 0 if not rep["errors"] else 1


# ---------------------------------------------------------------- uso (tokens, tiempo)
def collect_usage(root: Path) -> dict:
    out = _output_dir(root)
    per_agent: dict[str, dict] = {}
    for f in sorted((out / "handoffs").glob("*.json")) if (out / "handoffs").exists() else []:
        try:
            h = json.loads(f.read_text(encoding="utf-8"))
        except ValueError:
            continue
        u = h.get("usage") or {}
        ag = per_agent.setdefault(h.get("agent", "?"), {"handoffs": 0, "tokens_in": 0, "tokens_out": 0, "seconds": 0.0, "models": []})
        ag["handoffs"] += 1
        for k in ("tokens_in", "tokens_out", "seconds"):
            if isinstance(u.get(k), (int, float)):
                ag[k] += u[k]
        if u.get("model") and u["model"] not in ag["models"]:
            ag["models"].append(u["model"])
    rec = root / ENCORE_DIR / review.REVIEW_DIR / "reconcile.json"
    fiscales = json.loads(rec.read_text(encoding="utf-8")).get("usage") if rec.exists() else None
    tot = {k: sum(v[k] for v in per_agent.values()) for k in ("tokens_in", "tokens_out", "seconds")}
    return {"per_agent": per_agent, "totals": tot, "fiscales": fiscales,
            "note": texto("cli.collect_usage.tokens_y_tiempo_los_declara")}


# ---------------------------------------------------------------- Encore (loop)
def cmd_loop(a):
    root = Path(a.root).resolve()
    sm = _state(root)
    if a.action == "status":
        cyc = sm.state.get("cycle", 1)
        arch = sorted((root / ENCORE_DIR / "cycles").glob("*")) if (root / ENCORE_DIR / "cycles").exists() else []
        print(texto("cli.cmd_loop.ciclo_actual_fase_ciclos_archivados", cyc=cyc, phase=phase_name(sm.phase), n_arch=len(arch)))
        for d in arch:
            m = d / "metrics.json"
            if m.exists():
                mm = json.loads(m.read_text(encoding="utf-8"))
                print(texto("cli.cmd_loop.ciclo_claims_indice_bloqueantes",
                      name=d.name, claims_total=mm.get('claims_total'), confidence_index=medida(mm.get('confidence_index')),
                      blocking_gaps=mm.get('blocking_gaps')))
        return 0
    from .state.machine import ROUTE_BLOCK, ROUTE_BLOCKING, route_state
    rs = route_state(root)
    if rs is not None and rs["status"] in ROUTE_BLOCKING:   # antes de aplicar nada: un encore rechazado no deja nada escrito
        print("✗", ROUTE_BLOCK)
        return 1
    if sm.phase == "concluido":
        _apply_written(root)
    try:
        n = sm.new_cycle(a.reason or "")
    except GateError as e:
        print("✗", "; ".join(e.reasons))
        return 1
    sm.save()
    print(texto("cli.cmd_loop.encore_ciclo_abierto_en_preflight", n=n))
    return 0


def _apply_written(root: Path) -> None:
    """Antes de abrir el encore se aplica lo que la persona escribió en los archivos: si no, entraría un ciclo tarde."""
    from . import decisions as dc
    from .render.markdown import unapplied_answers
    try:
        if dc.file_answers(root):
            _print_review(dc.review_file(root, "human"))
        out = _output_dir(root)
        claims = ClaimStore(out).load_all()
        said, clash = unapplied_answers(out, claims), dc.summary(root)["clash"].values()
        for c in claims:                                 # los cachos que se supusieron y ella respondió después
            if c.id in said and c.id not in clash and c.confidence != "gap":
                print(texto("cli.apply_written.en_questions_md", id=c.id, split=' '.join(said[c.id].split())[:90]))
                _answer_claim(root, ClaimStore(out), c.id, c.confidence, "", "human")
    except (ValueError, OSError) as e:                   # un registro dañado ya lo explica `new_cycle`
        print(f"! {e}", file=sys.stderr)


# ---------------------------------------------------------------- calidad
def cmd_quality(a):
    from . import quality
    root = Path(a.root).resolve()
    sm = _state(root) if (root / ENCORE_DIR).exists() else None
    before = Path(a.before).resolve() if a.before else root
    nxt = a.after or (sm.state.get("next_folder") if sm else None) or "_encore_next"
    after = (root / nxt).resolve() if not Path(nxt).is_absolute() else Path(nxt)
    b = quality.measure(before)
    if after.exists() and any(after.iterdir()):
        data = quality.compare(b, quality.measure(after))
        if sm:
            quality.save(root, data)
            out = _output_dir(root); out.mkdir(parents=True, exist_ok=True)
            (out / "quality-report.md").write_text(quality.render_md(data), encoding="utf-8")
        if a.json:
            return _out(data["delta"], True) and 0
        for k, d in data["delta"].items():
            ch = "" if d["change_pct"] is None else medida(f" ({d['change_pct']:+.1f}%)")
            print(f"{k:16} {medida(d['before'])} → {medida(d['after'])}{ch}")
        return 0
    data = {"before": b}
    if sm:
        quality.save(root, data)
    if a.json:
        _out(b, True); return 0
    print(texto("cli.cmd_quality.legado_complejidad",
          files=count(b["files"], texto("cli.count.archivo"), texto("cli.count.archivos", n=b["files"])),
          loc=count(b["loc"], texto("cli.count.linea"), texto("cli.count.lineas", n=b["loc"])),
          functions=count(b["functions"], texto("cli.count.funcion"), texto("cli.count.funciones", n=b["functions"])), cc_total=b['cc_total'],
          cc_per_function=medida(b['cc_per_function']), test_ratio=medida(b['test_ratio'])))
    print(texto("cli.cmd_quality.sin_nueva_version_en_todavia", name=after.name))
    return 0


# ---------------------------------------------------------------- exportar
def cmd_usage(a):
    root = Path(a.root).resolve()
    sm = _state(root)
    s = telemetry.summarize(root, sm.state, include_claude=a.claude)
    if a.json:
        _out(s, True); return 0
    md = texto("cli.cmd_usage.costo_del_ciclo_tiempo_y") + telemetry.render_table(s) + "\n"
    if a.claude:
        md += count(s["claude_messages"], texto("cli.cmd_usage.tokens_de_una_respuesta"),
                    texto("cli.cmd_usage.tokens_de_claude_code_leidos", claude_messages=s["claude_messages"]))
    else:
        md += texto("cli.cmd_usage.para_sumar_los_tokens_de")
    out = _output_dir(root); out.mkdir(parents=True, exist_ok=True)
    (out / "usage-report.md").write_text(md, encoding="utf-8")
    print(md)
    return 0


def cmd_security(a):
    from . import security
    root = Path(a.root).resolve()
    if a.action == "accept":
        if not a.id_pos or not a.note:
            print(texto("cli.cmd_security.uso_encorelab_security_accept_id"), file=sys.stderr)
            return 2
        by = _who(root, a, texto("cli.cmd_security.no_aceptes_el_riesgo_corrige"))
        if by is None:
            return 2
        try:
            security.accept(root, a.id_pos, a.note, by=by)
        except ValueError as e:
            print(f"✗ {e}", file=sys.stderr); return 2
        print(texto("cli.cmd_security.riesgo_aceptado_y_registrado_en", id_pos=a.id_pos, encore_dir=ENCORE_DIR))
        return 0
    rep = security.run(root, "target" if a.target else "legacy")
    if a.json:
        _out(rep, True); return 0 if rep["ok"] else 1
    c = rep["counts"]
    scope = texto("cli.cmd_security.codigo_nuevo") if a.target else texto("cli.cmd_security.legado")
    print(count(rep["total"],
                texto("cli.cmd_security.el_sereno_un_hallazgo", dato=scope, base=rep["base"],
                      critica=c["critica"], alta=c["alta"], media=c["media"], baja=c["baja"]),
                texto("cli.cmd_security.el_sereno_hallazgos_critica_alta", dato=scope, base=rep["base"], total=rep["total"],
                      critica=c["critica"], alta=c["alta"], media=c["media"], baja=c["baja"])))
    wide = fit(7, security.SEVERITY_NAME.values(), 0)
    for f in rep["findings"][:a.limit]:
        print(f"  [{security.severity_name(f['severity']):<{wide}}] {f['id']} {f['path']}:{f['line']} · {f['title']}" + (texto("cli.cmd_security.aceptado") if f.get("accepted") else ""))
    if rep["total"] > a.limit:
        print(texto("cli.cmd_security.mas_en", total=rep['total'] - a.limit, markdown=rep['markdown']))
    print(f"→ {rep['markdown']}")
    if a.target:
        # sin preguntas (piloto o etapa) no se sugiere aceptar: esa salida es solo de la persona
        how = (texto("cli.cmd_security.corrige_y_vuelve_a_correr")
               if _state(root).status()["mode"] != "paso" else
               texto("cli.cmd_security.corrige_o_acepta_con_encorelab"))
        print(texto("cli.cmd_security.resultado_sin_criticos_ni_altos") if rep["ok"] else
              texto("cli.cmd_security.resultado_critico_s_o_alto", open_blocking=rep['open_blocking'], how=how))
        return 0 if rep["ok"] else 1
    print(texto("cli.cmd_security.legado_solo_alerta_cada_hallazgo"))
    return 0


def cmd_db(a):
    from . import db
    root = Path(a.root).resolve()
    if a.action == "accept":
        if not a.id_pos or not a.note:
            print(texto("cli.cmd_db.uso_encorelab_db_accept_id"), file=sys.stderr)
            return 2
        by = _who(root, a, texto("cli.cmd_db.no_lo_aceptes_corrige_el"))
        if by is None:
            return 2
        try:
            db.accept(root, a.id_pos, a.note, by=by)
        except ValueError as e:
            print(f"✗ {e}", file=sys.stderr); return 2
        print(texto("cli.cmd_db.aceptado_y_registrado_en_db", id_pos=a.id_pos, encore_dir=ENCORE_DIR))
        return 0
    rep = db.run(root, "target" if a.target else "legacy")
    if a.json:
        _out(rep, True); return 0 if rep["ok"] else 1
    eng = ", ".join(f"{k} ({db.family_name(v['family'])})" for k, v in rep["engines"].items()) or texto("cli.cmd_db.ninguno_detectado")
    c = rep["counts"]
    print(texto("cli.cmd_db.el_bodeguero",
          dato=texto("cli.cmd_db.base_nueva") if a.target else texto("cli.cmd_db.base_actual"), base=rep['base']))
    print(texto("cli.cmd_db.motores", eng=eng))
    if rep["orms"]:
        print(texto("cli.cmd_db.orm_y_migraciones") + ", ".join(rep["orms"]))
    print(texto("cli.cmd_db.tablas", n_tables=len(rep['tables'])) + (" · ".join(f"{k}: {len(v)}" for k,
        v in rep["objects"].items()) or texto("cli.cmd_db.sin_vistas_ni_triggers")))
    print(texto("cli.cmd_db.hallazgos_alta_media_baja", alta=c['alta'], media=c['media'], baja=c['baja']))
    shown = [x for x in rep["findings"] if x["severity"] != "baja"][:a.limit]
    wide = fit(5, [db.severity_name(x["severity"]) for x in shown], 0)
    for f in shown:
        print(f"    [{db.severity_name(f['severity']):<{wide}}] {f['id']} · {f['message']}" + (texto("cli.cmd_db.aceptado") if f.get("accepted") else ""))
    # la primera línea de `requests` dice para quién es la lista y qué hacer con ella según el modo
    for i, r in enumerate(rep["requests"]):
        print(f"  {r}" if i == 0 else f"    {'·' if rep.get('autopilot') else '?'} {r}")
    for w in rep.get("warnings") or []:
        print(f"  ⚠ {w}")
    print(f"→ {rep['markdown']}")
    if a.target:
        # sin preguntas (piloto o etapa) no se sugiere aceptar: esa salida es solo de la persona
        how = (texto("cli.cmd_db.corrige_el_esquema_y_vuelve")
               if rep.get("autopilot") else texto("cli.cmd_db.corrige_o_acepta_con_encorelab"))
        print(texto("cli.cmd_db.resultado_sin_problemas_altos_abiertos") if rep["ok"] else
              texto("cli.cmd_db.resultado_problema_s_altos", open_high=rep['open_high'], how=how))
        return 0 if rep["ok"] else 1
    return 0


def cmd_hypothesis(a):
    from . import hypothesis as hy
    root = Path(a.root).resolve()
    try:
        if a.action == "add":
            # sin `--by` firma «piloto» si el piloto automático está encendido y no hay una persona en la terminal
            h = hy.add(root, a.si, a.entonces, a.metric, a.op, a.target, a.by, a.id_pos)
            goal = texto("cli.cmd_hypothesis.la_cierra_una_persona") if h["metric"] == "manual" else f"{h['op']} {h['target']}"
            print(texto("cli.cmd_hypothesis.registrada", id=h['id'], metric=h['metric'], goal=goal))
            return 0
        if a.action == "close":
            if not a.id_pos:
                print(texto("cli.cmd_hypothesis.uso_encorelab_hypothesis_close_h"), file=sys.stderr)
                return 2
            who = _who(root, a, texto("cli.cmd_hypothesis.una_hipotesis_manual_no_la"))
            if who is None:
                return 2
            h = hy.close(root, a.id_pos, a.result, a.note, who)
            print(texto("cli.cmd_hypothesis.cerrada_como", id=h['id'], status=hy.status_name(h['status']))
                  + (texto("cli.cmd_hypothesis.retirada_por_el_piloto_queda",
                      decision=h['decision']) if h.get("decision") else ""))
            return 0
    except ValueError as e:
        print(f"✗ {e}", file=sys.stderr)
        return 2
    if a.action == "check":
        rep = hy.check(root)
        if a.json:
            _out(rep, True); return 0 if not rep["open"] else 1
        items = rep["hypotheses"]
    else:
        items = hy.load(root)
        if a.json:
            _out({"hypotheses": items}, True); return 0
    if not items:
        print(texto("cli.cmd_hypothesis.sin_hipotesis_registra_la_primera"))
        print(texto("cli.cmd_hypothesis.un_objetivo_relativo_al_legado"))
        return 0
    print(texto("cli.cmd_hypothesis.hipotesis_del_ciclo_metodo_encore"))
    for h in items:
        goal = "manual" if h["metric"] == "manual" else f"{h['metric']} {h['op']} {h['target']}"
        print(texto("cli.cmd_hypothesis.si",
              icon=hy.ICON.get(h['status'], '?'), id=h['id'], status=hy.status_name(h['status']), si=h['si'][:60],
              entonces=h['entonces'][:60]))
        print(f"      {goal}" + (f" · {h['note']}" if h.get("note") else ""))
    if a.action == "check":
        print(f"→ {rep['markdown']}")
        if rep.get("for_person"):       # la misma regla que la compuerta de entrega en los modos sin preguntas
            print(texto("cli.cmd_hypothesis.quedan_para_la_persona_que", for_person=', '.join(rep['for_person'])))
        if rep["open"]:
            print(texto("cli.cmd_hypothesis.resultado_sin_resolver", n_open=len(rep['open']), open=', '.join(rep['open'])))
            return 1
        print(texto("cli.cmd_hypothesis.resultado_nada_por_resolver_ahora") if rep.get("for_person") else
              texto("cli.cmd_hypothesis.resultado_todas_resueltas_las_refutadas"))
    return 0


MODE_LABEL = _K("MODE_LABEL", lambda: {
    "paso": texto("cli.mode_label.paso"),
    "etapa": texto("cli.mode_label.etapa"),
    "piloto": texto("cli.mode_label.piloto"),
})
# El nombre corto de cada modo es un texto aparte: no se saca de MODE_LABEL cortándolo en los dos puntos.
MODE_SHORT = _K("MODE_SHORT", lambda: {
    "paso": texto("cli.mode_short.paso"),
    "etapa": texto("cli.mode_short.etapa"),
    "piloto": texto("cli.mode_short.piloto"),
})


def cmd_mode(a):
    root = Path(a.root).resolve()
    if not (root / ENCORE_DIR / "state.json").exists():
        from .agents.installer import enclosing_project
        outer = enclosing_project(root)
        if getattr(a, "json", False):    # quien pide JSON recibe JSON, también cuando no hay proyecto
            _out({"initialized": False, "inside": str(outer) if outer else None}, True)
            return 1
        if outer:                        # una subcarpeta de un proyecto ya preparado: el modo es el de ese proyecto
            print(texto("cli.cmd_mode.esta_carpeta_esta_dentro_del", outer=outer))
            return 1
        # sin terminal, `encorelab init` a secas prepara el proyecto en paso a paso: se dice el comando completo
        print(texto("cli.cmd_mode.este_proyecto_aun_no_tiene",
                    opcion={"piloto": " --autopilot", "etapa": " --mode etapa"}.get(a.value, "")))
        return 1
    from .state.machine import cycle_running, person_at_terminal, work_mode
    sm = _state(root)
    for note in sm.notes:
        print(f"⚠ {note}", file=sys.stderr)
    from .state.machine import ROUTE_BLOCKING, effective_mode, route_governs
    r = route_governs(root, sm.state)
    if r is not None and r["status"] in ROUTE_BLOCKING:        # manda la ruta: state.json y setup.json no se tocan
        from .assisted import MODE_LABEL as ROUTE_LABEL
        if a.value:
            print(texto("cli.cmd_mode.mientras_dure_la_ruta_a"), file=sys.stderr)
            return 1
        if a.json:
            _out({"autopilot": False, "mode": effective_mode(root, sm.state), "route_mode": r["mode"],
                  "project_mode": work_mode(sm.state)}, True)
            return 0
        print(texto("cli.cmd_mode.modo_manda_la_ruta_a", route_label=ROUTE_LABEL[r['mode']]))
        print(texto("cli.cmd_mode.el_modo_del_proyecto_vuelve", partition=MODE_SHORT[work_mode(sm.state)]))
        return 0
    if a.value:
        now, want = work_mode(sm.state), a.value
        by = getattr(a, "by", None)
        if by and by != "human":
            print(texto("cli.cmd_mode.el_modo_solo_lo_cambia"), file=sys.stderr)
            return 2
        leaves_pilot = now == "piloto" and want != "piloto"
        starts_asking = now == "etapa" and want == "paso"
        if by != "human" and ((leaves_pilot and (cycle_running(sm.state) or not person_at_terminal()))
                              or (starts_asking and not person_at_terminal())):
            # La misma regla de quién firma (`_who`): con el ciclo en curso, o sin una persona en la terminal, quien
            # corre el kernel es el agente, y salir del piloto lo decide la persona. Si no, bastaría con apagarlo
            # antes de empezar para firmar por ella lo que el piloto no puede.
            active = texto("cli.cmd_mode.el_piloto_automatico_esta_activo") if leaves_pilot else texto("cli.cmd_mode.la_etapa_autonoma_esta_activa")
            print(texto("cli.cmd_mode.y_el_modo_solo_lo", active=active), file=sys.stderr)
            return 2
        if now != want or sm.notes:      # con un valor arreglado al cargar, se guarda ya corregido
            sm.set_mode(want)
            sm.event("mode", mode=want, autopilot=want == "piloto", **({"by": by} if by else {}))
            sm.save()
            from .decisions import _log
            _log(root, texto("cli.cmd_mode.modo_cambiado_a", partition=MODE_SHORT[want]))
            sm._retire_draft()           # con el ciclo en curso y sin preguntas, un borrador de ruta a la medida se archiva
        sp = root / ENCORE_DIR / "setup.json"        # también si no cambió: la persona ya dijo cómo prefiere trabajar
        try:
            setup = json.loads(sp.read_bytes())
            setup.update(autopilot=want == "piloto", mode=want, mode_chosen=True)
            sp.write_text(json.dumps(setup, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        except (OSError, ValueError, AttributeError):
            pass
    mode = work_mode(sm.state)
    if a.json:
        _out({"autopilot": mode == "piloto", "mode": mode}, True)
        return 0
    print(texto("cli.cmd_mode.modo", mode_label=MODE_LABEL[mode]))
    if mode != "paso":
        print(texto("cli.cmd_mode.decisiones_para_revisar_encorelab_decide"))
    return 0


def _when(d: dict) -> str:
    from .decisions import NEXT_ENCORE
    return texto("cli.when.se_aplica_en_este_ciclo") if d.get("applied_cycle") else texto("cli.when.se_aplica_en_el_siguiente",
          next_encore=NEXT_ENCORE)


def _print_review(rep: dict) -> None:
    for d in rep["confirmed"]:
        print(texto("cli.print_review.confirmada", id=d['id'], chosen=d['chosen'][:90]))
    for d in rep["changed"]:
        print(texto("cli.print_review.cambiada", id=d['id'], value=d['review']['value'][:90], when=_when(d)))
    for did, why in rep["skipped"]:
        print(texto("cli.print_review.sin_aplicar", did=did, why=why))


def _review_file(root: Path, a) -> int:
    """``encorelab decide review --from-file``: aplica lo que la persona respondió en el archivo de decisiones."""
    from . import decisions as dc
    who = _who(root, a, texto("cli.review_file.no_contestes_por_ella_solo"), own_work=True)
    if who is None:
        return 2
    where = dc.report_path(root).relative_to(root).as_posix()
    rep = dc.review_file(root, who)
    _print_review(rep)
    if not any(rep.values()):
        print(texto("cli.review_file.no_hay_respuestas_nuevas_en", where=where))
    left = len(dc.pending_ids(root))
    print(texto("cli.review_file.por_responder", left=left) + (f" → {where}" if left else ""))
    return 0


def cmd_decide(a):
    from . import decisions as dc
    root = Path(a.root).resolve()
    try:
        if a.action == "add":
            d = dc.add(root, a.question, a.chosen, a.why, a.option or [], a.agent, a.impact or "medio", a.claim)
            print(texto("cli.cmd_decide.registrada_impacto",
                  id=d['id'], agent=d['agent'], impact=dc.impact_name(d['impact']), chosen=d['chosen'][:100]))
            print(texto("cli.cmd_decide.sigue_sin_esperar_respuesta",
                  relative_to=dc.report_path(root).relative_to(root).as_posix()))
            return 0
        if a.action == "applied":
            for d in dc.mark_applied(root, a.id_pos or [], a.note, a.by or "piloto"):
                print(texto("cli.cmd_decide.aplicada", id=d['id'], value=d['review']['value'][:90]))
            left = dc.summary(root)["to_apply_now"]
            print(texto("cli.cmd_decide.por_aplicar_en_este_ciclo",
                  left=', '.join(left) if left else texto("cli.cmd_decide.ninguna")))
            return 0
        if a.action == "review":
            ids = list(dict.fromkeys(a.id_pos or []))
            if a.from_file:
                if ids or a.ok or a.change or a.pending:
                    print(texto("cli.cmd_decide.from_file_va_solo_aplica"), file=sys.stderr)
                    return 2
                return _review_file(root, a)
            bulk = bool(a.ok and a.pending and not ids)          # todas las que faltan, opcionalmente de un impacto
            if (a.change and (len(ids) != 1 or a.ok)) or not (a.ok or a.change) or not (ids or bulk):
                print(texto("cli.cmd_decide.uso_encorelab_decide_review_d"), file=sys.stderr)
                return 2
            who = _who(root, a, texto("cli.cmd_decide.no_revisa_sus_propias_decisiones"), own_work=True)
            if who is None:
                return 2
            if bulk:
                done, left = dc.confirm_pending(root, [a.impact] if a.impact else None, a.note, who)
                if not done and not left:
                    print(texto("cli.cmd_decide.sin_decisiones_por_revisar") + (texto("cli.cmd_decide.de_impacto",
                        impact=dc.impact_name(a.impact)) if a.impact else "") + ".")
                for did, why in sorted(left.items()):
                    print(texto("cli.cmd_decide.queda_fuera", did=did, why=why))
            elif a.change or len(ids) == 1:
                done = [dc.review(root, ids[0], "change" if a.change else "ok", a.change or "", a.note, who)]
            else:
                done = dc.confirm(root, ids, a.note, who)
            for d in done:
                print(f"✓ {d['id']} {dc.LABEL[d['status']]}"
                      + (f": {d['review']['value'][:90]}" if d["status"] == "cambiada" and not a.change else "")
                      + (_when(d) if d["status"] == "cambiada" else "")
                      + (f": {d['chosen'][:90]}" if (len(done) > 1 or bulk) and d["status"] != "cambiada" else ""))
            return 0
    except ValueError as e:
        print(f"✗ {e}", file=sys.stderr)
        return 2
    items = dc.load(root)
    sm = dc.summary(root)
    if sm.get("damaged"):               # un registro dañado no se muestra como «sin decisiones»
        print(f"✗ {sm['damaged']}", file=sys.stderr)
        if not a.json:
            return 1
    todo = set(sm["to_apply"])          # lo que la persona cambió y sigue por aplicar, también durante el ciclo siguiente
    if a.pending:
        items = [d for d in items if d.get("status") == "pendiente"]
    if a.to_apply:
        items = [d for d in items if d.get("id") in todo]
    if a.json:
        _out({"decisions": items, **sm}, True)
        return 1 if sm.get("damaged") else 0
    if not items:
        print(texto("cli.cmd_decide.sin_decisiones_por_revisar_2") if a.pending else texto("cli.cmd_decide.sin_decisiones_cambiadas_por_aplicar") if a.to_apply else
              texto("cli.cmd_decide.sin_decisiones_registradas_lo_que"))
        return 0
    print(texto("cli.cmd_decide.decisiones_que_encorelab_tomo_sin"))
    for d in items:
        print(texto("cli.cmd_decide.impacto",
              icon=dc.ICON.get(d.get('status'), '?'), id=d['id'], label=dc.LABEL.get(d.get('status'), '?'),
              dato=phase_name(d.get('phase')) or '—', dato2=d.get('agent') or '—', impact=dc.impact_name(d.get('impact'))))
        # los signos de pregunta los pone el texto de cada idioma, no se arman aquí
        print(texto("cli.cmd_decide.pregunta_y_eleccion", question=d['question'].strip('¿?')[:110], chosen=d['chosen'][:110]))
        if d.get("status") == "cambiada":       # lo que indicó la persona es lo que hay que aplicar
            pend = texto("cli.cmd_decide.por_aplicar") if d.get("id") in todo else ""
            print(texto("cli.cmd_decide.la_persona_indico",
                  pend=pend, dato=str((d.get('review') or {}).get('value') or '')[:200]))
    print(f"→ {dc.report_path(root).relative_to(root).as_posix()}")
    if sm.get("answers"):
        print(texto("cli.cmd_decide.respondidas_en_el_archivo_y", answers=', '.join(sm['answers'])))
    if sm.get("unclear"):
        print(texto("cli.cmd_decide.respuestas_del_archivo_que_no", unclear=', '.join(sm['unclear'])))
    print(texto("cli.cmd_decide.por_revisar_responde_en_ese", n_pending=len(sm['pending'])))
    if len(sm["pending"]) > 1:
        print(texto("cli.cmd_decide.varias_a_la_vez_encorelab"))
    return 0


def cmd_resume(a):
    from .memory import render_resume, resume_view
    root = Path(a.root).resolve()
    if not (root / ENCORE_DIR / "state.json").exists():
        # sin terminal, `encorelab init` a secas no pregunta nada: se dice el comando completo
        from .agents.installer import enclosing_project
        outer = enclosing_project(root)
        if a.json:                       # quien pide JSON recibe JSON, también cuando no hay proyecto
            _out({"initialized": False, "inside": str(outer) if outer else None}, True)
            return 0
        if outer:
            print(texto("cli.cmd_resume.esta_carpeta_esta_dentro_del", outer=outer))
            return 0
        print(texto("cli.cmd_resume.este_proyecto_aun_no_tiene"))
        return 0
    v = resume_view(_state(root))
    if a.json:
        _out(v, True); return 0
    print(render_resume(v))
    return 0


def cmd_recap(a):
    from . import cards
    from .hooks.check_policy import STAGES
    root = Path(a.root).resolve()
    if not (root / ENCORE_DIR / "state.json").exists():
        if a.json:
            _out({"initialized": False}, True)
            return 0
        print(texto("cli.cmd_recap.este_proyecto_aun_no_tiene"))
        return 0
    sm = _state(root)
    # Las tarjetas de una ruta a la medida viven en su archivo (`stages[].card`), no en `cards.json`.
    from .state.machine import route_governs, route_state
    rs = route_state(root)
    route = None
    if rs is not None and rs["status"] in ("aceptada", "en-curso", "terminada") and rs["total"]:
        from . import assisted
        try:
            route = assisted.load(root)
        except assisted.DamagedRoute:
            route = None
    stage = None
    if a.stage:
        from . import routes
        stage = routes.stage_key(a.stage)       # por su clave, o por su nombre en cualquier idioma
        if stage is None:
            print(texto("cli.cmd_recap.no_existe_la_etapa_las", stage=a.stage,
                        stages=', '.join(routes.stage_name(n) for n in STAGES)), file=sys.stderr)
            return 2
    if a.json:
        cyc = int(sm.state.get("cycle") or 1)
        # `stage` va con su clave, que no cambia; `alias` va en el idioma de ahora, no en el del día en que se guardó
        data = {"cycle": cyc, "phase": sm.phase,
                "cards": [cards.shown(c) for c in cards.load(root) if c.get("cycle") == cyc],
                "next_step": cards.next_step(sm.state) if sm.phase == "concluido" else None}
        if route:
            data["assisted"] = {"status": route["status"],
                                "cards": [s["card"] for s in route["stages"] if s.get("status") == "hecha" and s.get("card")]}
        _out(data, True)
        return 0
    if route and route_governs(root, sm.state) is not None:     # manda la ruta: el ciclo todavía no tiene tarjetas
        print(assisted.render_cards(root, route))
        return 0
    print(cards.recap(sm, "cycle" if a.cycle else "stage" if a.stage is not None else "last", stage))
    if route:
        # Lo que hizo la ruta se lee en su copia para leer: `encorelab medida status` no imprime las tarjetas.
        copy = assisted.output_dir(root) / assisted.READABLE_NAME
        detail = texto("cli.cmd_recap.el_detalle_de_la_ruta",
            readable_name=assisted.readable_name(root)) if copy.is_file() else ""
        print(texto("cli.cmd_recap.ruta_a_la_medida_etapas", done=rs['done'], total=rs['total'], detail=detail))
    return 0


# Cómo se nombra entre paréntesis el estado de la ruta a la medida. En español es su clave, como siempre.
ROUTE_STATUS = _K("ROUTE_STATUS", lambda: {
    "entrevista": texto("cli.route_status.entrevista"),
    "propuesta": texto("cli.route_status.propuesta"),
    "aceptada": texto("cli.route_status.aceptada"),
    "en-curso": texto("cli.route_status.en_curso"),
    "terminada": texto("cli.route_status.terminada"),
    "abandonada": texto("cli.route_status.abandonada"),
})


def cmd_rutas(a):
    """Las rutas recomendadas. Funciona en cualquier carpeta; dentro de un proyecto marca la ruta que lleva."""
    from . import routes
    from .state.machine import route_governs, route_state
    root = Path(a.root).resolve()
    state = ui = database = current = None
    governs = False                                    # ¿manda una ruta a la medida abierta, con el ciclo sin empezar?
    if (root / ENCORE_DIR / "state.json").exists():
        sm = _state(root)
        state, current, ui, database = sm.state, sm.state.get("route"), sm.state.get("ui"), sm.has_database()
        governs = route_governs(root, state) is not None
        if sm.phase in ("init", "preflight"):          # el brief se está escribiendo: lo que ya dice vale antes de avanzar
            try:
                brief = json.loads((root / ENCORE_DIR / "brief.json").read_text(encoding="utf-8"))
            except (OSError, ValueError):
                brief = {}
            if isinstance(brief, dict) and brief.get("route") in routes.SCENARIOS:
                current = brief["route"]
                ui = brief["ui"] if isinstance(brief.get("ui"), bool) else ui
            elif current is None and not governs:      # todavía no hay brief: lo que se respondió en `encorelab init`
                try:
                    chosen = json.loads((root / ENCORE_DIR / "setup.json").read_text(encoding="utf-8")).get("route")
                except (OSError, ValueError, AttributeError):
                    chosen = None
                current = chosen if chosen in routes.SCENARIOS else None
    route = (a.route or "").lower() or None
    if route == routes.MEDIDA:                         # la séptima: no es un escenario fijo, se explica aparte
        from . import assisted
        if a.json:
            _out(assisted.about_data(AGENTS_ROOT), True)
        else:
            print(assisted.render_about(bool(assisted.registry_names(AGENTS_ROOT)), assisted.slash_route(root)))
        return 0
    if route and route not in routes.SCENARIOS:
        print(texto("cli.cmd_rutas.no_existe_la_ruta_las", route=a.route, order=', '.join(routes.ORDER)), file=sys.stderr)
        return 2
    if a.json:
        mine = lambda r: (ui, database, state) if r == current else (None, None, None)   # noqa: E731
        if route:
            _out(routes.as_data(route, *mine(route)), True)
        else:
            from . import assisted
            rs = route_state(root)
            _out({"current": current, "routes": [routes.as_data(r, *mine(r)) for r in routes.ORDER],
                  "after": [{"need": n, "do": d} for n, d in routes.AFTER],
                  "medida": {"route": routes.MEDIDA, "title": routes.MEDIDA_TITLE, "command": "encorelab medida",
                             "available": bool(assisted.registry_names(AGENTS_ROOT)),
                             "status": rs["status"] if rs else None}}, True)
        return 0
    if route:
        own = route == current
        print(routes.render_route(route, ui if own else None, database if own else None, state if own else None))
        return 0
    from . import assisted
    print(routes.render_index(current, ui, database, medida=bool(assisted.registry_names(AGENTS_ROOT))))
    if governs:
        status = route_state(root)["status"]
        print(texto("cli.cmd_rutas.este_proyecto_lleva_una_ruta", status=ROUTE_STATUS.get(status, status)))
    return 0


# Lo que `_who` le dice al agente cuando quiere firmar por la persona un acto de la ruta a la medida. Las claves son
# las de `assisted.ACTO`.
AGENT_WAY = _K("AGENT_WAY", lambda: {
    "accept": texto("cli.agent_way.accept"),
    "redo": texto("cli.agent_way.redo"),
    "leave": texto("cli.agent_way.leave"),
    "mode": texto("cli.agent_way.mode"),
    "modo": texto("cli.agent_way.modo"),
    "exito-final": texto("cli.agent_way.exito_final"),
    "objetivo": texto("cli.agent_way.objetivo"),
})


def _medida_signature(root: Path, a) -> str | None:
    """La firma de la persona en un acto de ``encorelab medida``. ``None`` si esa acción no la exige.

    La exigen aceptar, rehacer y dejar la ruta, cambiar cómo se recorre (``mode`` con valor), las respuestas ``modo`` y
    ``exito-final`` y, con el proyecto en etapa autónoma o piloto automático, el ``answer objetivo`` que abre una ruta.
    Es la regla de ``encorelab decide review``: dentro de un asistente o sin terminal hace falta ``--by human``.
    """
    from . import assisted
    from .state.machine import decides_alone, route_state
    act = None
    if a.action in ("accept", "redo", "leave"):
        act = a.action
    elif a.action == "mode" and a.args and a.args[0].strip():
        act = "mode"
    elif a.action == "answer" and a.args and a.args[0] in ("modo", "exito-final"):
        act = a.args[0]
    elif a.action == "answer" and a.args and a.args[0] == "objetivo":
        rs = route_state(root)                      # abre una ruta si no hay ninguna abierta
        if (rs is None or rs["status"] in ("terminada", "abandonada")) and decides_alone(_state(root).state):
            act = "objetivo"
    if act is None:
        return None
    who = _who(root, a, AGENT_WAY[act], own_work=True)
    if who is None:                                 # `_who` ya lo explicó en stderr: el texto es para quien lee el JSON
        raise assisted.Rejected(texto("cli.medida_signature.falta_la_firma_agrega_by", agent_way=AGENT_WAY[act]), 2,
            {"said": True})
    if who != "human":
        raise assisted.Rejected(assisted.M_SOLO_PERSONA.format(acto=assisted.ACTO[act]), 2)
    return "human"


def _medida_run(root: Path, a, action: str, signed: str | None, via: str) -> dict:
    """Reparte la acción de ``encorelab medida`` a ``assisted``. Devuelve lo que la acción responde."""
    from . import assisted

    def listed(value):
        return [x.strip() for x in value.split(",") if x.strip()] if value is not None else None

    cat = a.agents_root
    if action == "next":
        return assisted.next_step(root, cat)
    if action == "answer":
        if not a.args:                              # ni la pregunta ni la respuesta
            code, text = assisted.T[30]
            raise assisted.Rejected(text.format(id="<id>"), code)
        return assisted.do_answer(root, cat, a.args[0], " ".join(a.args[1:]), a.deduced, signed, via)
    if action == "propose":
        return assisted.do_propose(root, cat, listed(a.stages))
    if action == "check":
        return assisted.do_check(root, cat, listed(a.stages), a.handoff)
    if action == "accept":
        return assisted.do_accept(root, cat, signed, via)
    if action == "redo":
        return assisted.do_redo(root, cat, a.reason, signed, via)
    if action == "start":
        return assisted.do_start(root, cat, listed(a.units))
    if action == "close":
        return assisted.do_close(root, cat, a.handoff)      # sin `--handoff` lo dice `do_close`
    if action == "mode":
        return assisted.do_mode(root, cat, a.args[0] if a.args else None, signed, via)
    if action == "leave":
        return assisted.do_leave(root, cat, a.reason, signed, via)
    return assisted.status_view(root, cat)


def cmd_medida(a):
    """La ruta a la medida. Las reglas viven en ``assisted.py``; aquí se comprueba la firma y se imprime la respuesta."""
    from . import assisted
    from .state.machine import person_at_terminal
    root = Path(a.root).resolve()
    action = a.action
    try:
        qid = a.args[0] if action == "answer" and a.args else None
        assisted.guard(root, a.agents_root, action, qid)
        signed = _medida_signature(root, a)             # None si la acción no exige firma; lanza Rejected si falta
        via = "terminal" if person_at_terminal() else "asistente"
        res = _medida_run(root, a, action, signed, via)
    except assisted.Rejected as e:
        if a.json and e.data.get("initialized") is False:
            _out(e.data, True)
        elif a.json:
            reasons = e.data.get("reasons")             # un cierre o una secuencia que no pasa: una razón por línea
            error = e.message.splitlines()[0].rstrip(":") if reasons else e.message
            _out({"ok": False, "action": action, "error": error, "code": e.code,
                  **({"reasons": reasons} if reasons else {})}, True)
        elif e.data.get("initialized") is False:
            print(e.message)
        elif e.message and not e.data.get("said"):
            print(f"✗ {e.message}", file=sys.stderr)
        return e.code
    if a.json:
        _out(res, True)
    else:
        print(res["text"])
    return int(res.get("code", 0))


def cmd_export(a):
    from . import export
    try:
        lang = export.idioma_pedido(a.lang)          # solo un idioma publicado; sin --lang, el del proceso
    except export.IdiomaNoDisponible as e:
        print(f"✗ {e}", file=sys.stderr)
        return 2
    dest = Path(a.dest).resolve()
    if a.target == "plugin":
        p = export.export_plugin(dest, lang=lang)
    else:
        p = export.export_claude_ai(dest, lang=lang)
    print(f"→ {p}")
    return 0


# -------------------------------------------------------------------- parser
def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="encorelab", description=plantilla("ayuda.txt"), formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--version", action="version", version=f"encorelab {__version__}")
    p.add_argument("--root", default=".", help=texto("cli.build_parser.raiz_del_proyecto_legado_default"))
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("init", help=texto("cli.build_parser.prepara_esta_carpeta_como_proyecto"),
                       description=texto("cli.build_parser.prepara_la_carpeta_actual_como"))
    s.set_defaults(fn=cmd_init)
    s.add_argument("--project", default=""); s.add_argument("--user", default="")
    s.add_argument("--lang", default=None, metavar=texto("cli.build_parser.idioma"),
                   help=texto("cli.build_parser.init_idioma_del_proyecto", opciones=", ".join(idioma.opciones())))
    # sin valor por defecto: así se sabe si se pidieron, y `init --force` no pisa los que el proyecto ya tenía
    s.add_argument("--chat-language", default=None, help=texto("cli.build_parser.idioma_en_que_el_asistente"))
    s.add_argument("--doc-language", default=None, help=texto("cli.build_parser.idioma_de_los_documentos_proyecto"))
    s.add_argument("--doc-level", default=None, choices=["esencial", "completo", "detallado"],
                   help=texto("cli.build_parser.cuanto_detalle_llevan_los_documentos"))
    s.add_argument("--output", default=DEFAULT_OUTPUT)
    s.add_argument("--force", action="store_true",
                   help=texto("cli.build_parser.proyecto_ya_preparado_reinstala_agentes"))
    s.add_argument("--nested", action="store_true",
                   help=texto("cli.build_parser.preparar_un_proyecto_aparte_dentro"))
    s.add_argument("--bare", action="store_true", help=texto("cli.build_parser.solo_crear_encorelab_sin_asistente"))
    s.add_argument("--yes", action="store_true", help=texto("cli.build_parser.asistente_sin_preguntas_con_los"))
    s.add_argument("--primary", choices=["claude", "codex", "gemini"]); s.add_argument("--secondary", choices=["claude",
        "codex", "gemini", "none", "auto"], help=texto("cli.build_parser.auto_el_segundo_modelo_instalado"))
    s.add_argument("--level", choices=["ligero", "completo", "detallado"])
    # hasta la 1.7.0 `--l` bastaba para `--level`; con `--lang` al lado quedó ambiguo. Se acepta igual, sin anunciarlo
    s.add_argument("--l", dest="level", choices=["ligero", "completo", "detallado"], help=argparse.SUPPRESS)
    s.add_argument("--mode", choices=["paso", "etapa", "piloto"],
                   help=texto("cli.build_parser.como_trabajar_paso_por_etapas"))
    s.add_argument("--autopilot", action="store_true", help=texto("cli.build_parser.lo_mismo_que_mode_piloto"))
    s.add_argument("--system", default=""); s.add_argument("--company", default=""); s.add_argument("--industry", default="")
    s.add_argument("--country", default=""); s.add_argument("--objective", default="")
    s.add_argument("--no-hook", action="store_true"); s.add_argument("--extended", action="store_true")
    s.add_argument("--route", choices=["nuevo", "mejora", "forge", "evoluciona", "rebuild", "shift"],
                   help=texto("cli.build_parser.desde_donde_partes_ideanuevo_ideamejora"))
    s.add_argument("--idea", default="", help=texto("cli.build_parser.rutas_nuevo_y_mejora_que"))

    s = sub.add_parser("facts"); s.set_defaults(fn=cmd_facts)
    s.add_argument("--exclude", action="append"); s.add_argument("--no-imports", action="store_true")

    s = sub.add_parser("slice"); s.set_defaults(fn=cmd_slice)
    s.add_argument("module", nargs="?"); s.add_argument("--max-files", type=int, default=400)

    s = sub.add_parser("claims"); s.set_defaults(fn=cmd_claims)
    s.add_argument("action", choices=["list", "add", "answer", "lint"])
    s.add_argument("id_pos", nargs="?", help=texto("cli.build_parser.id_de_la_claim_para"))
    s.add_argument("--agent"); s.add_argument("--unit"); s.add_argument("--kind", default="other")
    s.add_argument("--statement", default=""); s.add_argument("--confidence", default=None, type=normalize_confidence,
                   help=texto("cli.build_parser.add_confianza_default_inferred_list"))
    s.add_argument("--evidence", action="append", help=texto("cli.build_parser.path_inicio_fin_repetible"))
    s.add_argument("--evidence-kind", default="code"); s.add_argument("--phase"); s.add_argument("--question")
    s.add_argument("--blocking", action="store_true"); s.add_argument("--tag", action="append"); s.add_argument("--id")
    s.add_argument("--stamp", action="store_true"); s.add_argument("--note")
    s.add_argument("--by", default=None, help=texto("cli.build_parser.answer_quien_responde_human_por"))
    s.add_argument("--json", action="store_true")

    s = sub.add_parser("verify"); s.set_defaults(fn=cmd_verify)
    s.add_argument("--stamp", action="store_true"); s.add_argument("--apply", action="store_true")
    s.add_argument("--strict", action="store_true"); s.add_argument("--json", action="store_true")

    s = sub.add_parser("metrics"); s.set_defaults(fn=cmd_metrics); s.add_argument("--json", action="store_true")
    s = sub.add_parser("render"); s.set_defaults(fn=cmd_render)

    s = sub.add_parser("parity", help=texto("cli.build_parser.paridad_legado_nueva_version_los"),
                       description=texto("cli.build_parser.corre_los_escenarios_de_parity"))
    s.set_defaults(fn=cmd_parity)
    s.add_argument("--file", help=texto("cli.build_parser.default_output", parity_file=PARITY_FILE))
    s.add_argument("--side", action="append", help=texto("cli.build_parser.legacy_target_repetible_default_todos"))
    s.add_argument("--json", action="store_true")

    s = sub.add_parser("handoff"); s.set_defaults(fn=cmd_handoff)
    s.add_argument("action", choices=["validate"]); s.add_argument("file")

    s = sub.add_parser("state", help=texto("cli.build_parser.estado_del_ciclo_ver_avanzar"),
                       description=texto("cli.build_parser.show_fase_ruta_y_modo"))
    s.set_defaults(fn=cmd_state)
    s.add_argument("action", choices=["show", "advance", "checkpoint", "specs", "set-next", "set"],
                   help=texto("cli.build_parser.set_next_carpeta_carpeta_de"))
    s.add_argument("agent", nargs="?"); s.add_argument("kv", nargs="*")
    s.add_argument("--handoff"); s.add_argument("--force", action="store_true")
    s.add_argument("--granularity", choices=["module", "use-case", "endpoint", "hybrid", "feature", "custom"],
                   help=texto("cli.build_parser.specs_como_se_organizan_las"))
    s.add_argument("--folder", action="append", help=texto("cli.build_parser.specs_carpeta_propia_repetible_solo"))

    s = sub.add_parser("agents"); s.set_defaults(fn=cmd_agents)
    s.add_argument("action", choices=["list", "doctor", "install", "uninstall", "status", "show"])
    s.add_argument("name", nargs="?", help=texto("cli.build_parser.show_nombre_del_agente_p"))
    s.add_argument("--path", action="store_true", help=texto("cli.build_parser.show_solo_la_ruta_del"))
    s.add_argument("--agents-root", default=None); s.add_argument("--engine", action="append")
    s.add_argument("--buckets", default="core,extended,vendored"); s.add_argument("--only", action="append")
    s.add_argument("--project", default=""); s.add_argument("--user", default=""); s.add_argument("--output", default=DEFAULT_OUTPUT)
    s.add_argument("--claude-hook", action="store_true",
                   help=texto("cli.build_parser.install_registra_el_bloqueo_de"))

    s = sub.add_parser("brief", help=texto("cli.build_parser.acto_0_brief_del_preflight")); s.set_defaults(fn=cmd_brief)
    s.add_argument("action", choices=["template", "validate", "show"]); s.add_argument("--force", action="store_true")

    s = sub.add_parser("review",
        help=texto("cli.build_parser.los_fiscales_revision_dual_con")); s.set_defaults(fn=cmd_review)
    s.add_argument("action", choices=["pack", "prompt", "run", "record", "reconcile", "decide", "delivery"])
    s.add_argument("proposal", nargs="?"); s.add_argument("decision", nargs="?", choices=["accept", "reject"])
    s.add_argument("--sample", type=int); s.add_argument("--unit"); s.add_argument("--seed", type=int, default=7)
    s.add_argument("--role", default="critic", choices=["critic", "optimizer"])
    s.add_argument("--engine", help=texto("cli.build_parser.claude_codex_gemini_run")); s.add_argument("--reviewer",
        help=texto("cli.build_parser.nombre_del_fiscal_record"))
    s.add_argument("--file", help=texto("cli.build_parser.record_archivo_con_el_json"))
    s.add_argument("--out", help=texto("cli.build_parser.prompt_escribirlo_en_este_archivo"))
    s.add_argument("--timeout", type=int, default=900); s.add_argument("--apply", action="store_true")
    s.add_argument("--by", default=None, help=texto("cli.build_parser.decide_quien_decide_la_propuesta"))
    s.add_argument("--note", default="", help=texto("cli.build_parser.decide_por_que_se_acepta"))

    s = sub.add_parser("odd",
        help=texto("cli.build_parser.encorebuild_documentos_de_feature_odd")); s.set_defaults(fn=cmd_odd)
    s.add_argument("action", choices=["new", "check"]); s.add_argument("name", nargs="?", default="feature")
    s.add_argument("--objective"); s.add_argument("--tdd", action="store_true"); s.add_argument("--runner")
    s.add_argument("--json", action="store_true")

    s = sub.add_parser("loop", help=texto("cli.build_parser.encore_nuevo_ciclo_de_mejora")); s.set_defaults(fn=cmd_loop)
    s.add_argument("action", choices=["status", "new"]); s.add_argument("--reason")

    s = sub.add_parser("quality", help=texto("cli.build_parser.calidad_antes_vs_despues")); s.set_defaults(fn=cmd_quality)
    s.add_argument("--before"); s.add_argument("--after"); s.add_argument("--json", action="store_true")

    s = sub.add_parser("usage", help=texto("cli.build_parser.costo_tiempo_y_tokens_por")); s.set_defaults(fn=cmd_usage)
    s.add_argument("--claude", action="store_true",
        help=texto("cli.build_parser.sumar_tokens_reales_de_las")); s.add_argument("--json", action="store_true")

    s = sub.add_parser("security",
        help=texto("cli.build_parser.el_sereno_escaneo_de_seguridad")); s.set_defaults(fn=cmd_security)
    s.add_argument("action", nargs="?", choices=["scan", "accept"], default="scan"); s.add_argument("id_pos", nargs="?")
    s.add_argument("--target", action="store_true", help=texto("cli.build_parser.revisar_el_codigo_nuevo_next"))
    s.add_argument("--note", default=""); s.add_argument("--limit", type=int, default=15); s.add_argument("--json", action="store_true")
    s.add_argument("--by", default=None, help=texto("cli.build_parser.accept_quien_acepta_el_riesgo"))

    s = sub.add_parser("db", help=texto("cli.build_parser.el_bodeguero_la_base_de")); s.set_defaults(fn=cmd_db)
    s.add_argument("action", nargs="?", choices=["scan", "accept"], default="scan"); s.add_argument("id_pos", nargs="?")
    s.add_argument("--target", action="store_true", help=texto("cli.build_parser.revisar_el_esquema_de_la"))
    s.add_argument("--note", default=""); s.add_argument("--limit", type=int, default=12); s.add_argument("--json", action="store_true")
    s.add_argument("--by", default=None, help=texto("cli.build_parser.accept_quien_acepta_el_problema"))

    s = sub.add_parser("hypothesis",
        help=texto("cli.build_parser.metodo_encore_hipotesis_con_metrica")); s.set_defaults(fn=cmd_hypothesis)
    s.add_argument("action", nargs="?", choices=["list", "add", "check", "close"], default="list"); s.add_argument("id_pos", nargs="?")
    s.add_argument("--si", default="", help=texto("cli.build_parser.que_haremos")); s.add_argument("--entonces", default="",
        help=texto("cli.build_parser.que_esperamos_que_pase"))
    s.add_argument("--metric", default="manual", help=texto("cli.build_parser.quality_cc_per_function_parity"))
    s.add_argument("--op", default="<=", help=texto("cli.build_parser.o")); s.add_argument("--target", default=None,
        help=texto("cli.build_parser.numero_o_relativo_al_legado"))
    s.add_argument("--result", default="",
        help=texto("cli.build_parser.al_cerrar_confirmada_refutada_o")); s.add_argument("--note", default="")
    s.add_argument("--by", default=None); s.add_argument("--json", action="store_true")

    s = sub.add_parser("resume", help=texto("cli.build_parser.donde_quedo_el_trabajo_y")); s.set_defaults(fn=cmd_resume)
    s.add_argument("--json", action="store_true")

    s = sub.add_parser("recap", help=texto("cli.build_parser.vuelve_a_mostrar_las_tarjetas"),
                       description=texto("cli.build_parser.las_tarjetas_que_encorelab_state"))
    s.set_defaults(fn=cmd_recap)
    s.add_argument("--stage", nargs="?", const="", default=None, metavar=texto("cli.build_parser.etapa"),
                   help=texto("cli.build_parser.la_tarjeta_de_una_etapa"))
    s.add_argument("--cycle", action="store_true", help=texto("cli.build_parser.el_ciclo_completo_una_fila"))
    s.add_argument("--json", action="store_true")

    s = sub.add_parser("rutas", aliases=["routes"], help=texto("cli.build_parser.las_rutas_recomendadas_que_etapas"),
                       description=texto("cli.build_parser.sin_argumento_los_seis_escenarios"))
    s.set_defaults(fn=cmd_rutas)
    s.add_argument("route", nargs="?", metavar=texto("cli.build_parser.ruta"),
                   help=texto("cli.build_parser.nuevo_mejora_forge_evoluciona_rebuild"))
    s.add_argument("--json", action="store_true")

    s = sub.add_parser("medida", help=texto("cli.build_parser.ruta_a_la_medida_entrevista"))
    s.set_defaults(fn=cmd_medida)
    s.add_argument("action", nargs="?", default="status",
                   choices=["next", "answer", "propose", "check", "accept", "redo", "start", "close", "mode", "leave", "status"])
    s.add_argument("args", nargs="*", help=texto("cli.build_parser.answer_id_valor_mode_por"))
    s.add_argument("--deduced", action="store_true", help=texto("cli.build_parser.answer_la_respuesta_la_dedujo"))
    s.add_argument("--stages", help=texto("cli.build_parser.propose_check_secuencia_de_agentes"))
    s.add_argument("--handoff", help=texto("cli.build_parser.close_check_archivo_del_handoff"))
    s.add_argument("--reason", help=texto("cli.build_parser.redo_leave_motivo_con_las"))
    s.add_argument("--units", help=texto("cli.build_parser.start_carpetas_de_la_parte"))
    s.add_argument("--by", default=None,
                   help=texto("cli.build_parser.accept_redo_leave_mode_answer"))
    s.add_argument("--json", action="store_true")
    s.add_argument("--agents-root", default=None)

    s = sub.add_parser("mode", help=texto("cli.build_parser.ver_o_cambiar_como_trabajas"),
                       description=texto("cli.build_parser.sin_valor_muestra_el_modo"))
    s.set_defaults(fn=cmd_mode)
    s.add_argument("value", nargs="?", choices=["paso", "etapa", "piloto"]); s.add_argument("--json", action="store_true")
    s.add_argument("--by", default=None, help=texto("cli.build_parser.quien_cambia_el_modo_volver"))

    s = sub.add_parser("decide", help=texto("cli.build_parser.decisiones_tomadas_sin_preguntar_para"),
                       description=texto("cli.build_parser.add_el_agente_registra_una"))
    s.set_defaults(fn=cmd_decide)
    s.add_argument("action", nargs="?", choices=["list", "add", "review", "applied"], default="list")
    s.add_argument("id_pos", nargs="*", help=texto("cli.build_parser.review_y_applied_una_o"))
    s.add_argument("--question", default="", help=texto("cli.build_parser.lo_que_el_agente_habria"))
    s.add_argument("--option", action="append", help=texto("cli.build_parser.opcion_considerada_repetible"))
    s.add_argument("--chosen", default="", help=texto("cli.build_parser.la_opcion_elegida"))
    s.add_argument("--why", default="", help=texto("cli.build_parser.por_que_es_la_que"))
    s.add_argument("--impact", default=None, choices=["alto", "medio", "bajo"],
                   help=texto("cli.build_parser.add_impacto_de_la_decision"))
    s.add_argument("--agent", default=None, help=texto("cli.build_parser.agente_que_decide_por_defecto"))
    s.add_argument("--claim", default=None, help=texto("cli.build_parser.cacho_que_esta_decision_resuelve"))
    s.add_argument("--ok", action="store_true", help=texto("cli.build_parser.review_la_persona_confirma_la"))
    s.add_argument("--change", default="", help=texto("cli.build_parser.review_la_persona_indica_lo"))
    s.add_argument("--note", default=""); s.add_argument("--by", default=None)
    s.add_argument("--pending", action="store_true",
                   help=texto("cli.build_parser.list_solo_las_que_faltan"))
    s.add_argument("--from-file", action="store_true",
                   help=texto("cli.build_parser.review_aplica_lo_que_la"))
    s.add_argument("--to-apply", action="store_true", help=texto("cli.build_parser.list_solo_las_que_la"))
    s.add_argument("--json", action="store_true")

    s = sub.add_parser("export",
        help=texto("cli.build_parser.empaquetar_para_claude_code_plugin")); s.set_defaults(fn=cmd_export)
    s.add_argument("target", choices=["plugin", "claude-ai"]); s.add_argument("--dest", default="dist")
    s.add_argument("--lang", default=None, metavar=texto("cli.build_parser.idioma"),
                   help=texto("export.opcion_lang", hay=", ".join(idioma.disponibles())))

    s = sub.add_parser("doctor", help=texto("cli.build_parser.diagnostico_tu_computador_los_agentes"),
                       description=texto("cli.build_parser.diagnostico_tu_computador_los_comandos"))
    s.set_defaults(fn=cmd_doctor)
    s.add_argument("--agents-root", default=None); s.add_argument("--json", action="store_true")

    s = sub.add_parser("setup", help=texto("cli.build_parser.una_vez_por_computador_encorelab"),
                       description=texto("cli.build_parser.una_vez_por_computador_copia"))
    s.set_defaults(fn=cmd_setup)
    s.add_argument("--engine", action="append", choices=["claude", "agents", "claude-code", "codex", "gemini", "gemini-cli", "antigravity"],
                   help=texto("cli.build_parser.limitar_a_un_asistente_por"))
    s.add_argument("--status", action="store_true", help=texto("cli.build_parser.ver_que_hay_instalado_a"))
    s.add_argument("--uninstall", action="store_true", help=texto("cli.build_parser.quitar_los_comandos_de_usuario"))
    s.add_argument("--force", action="store_true",
                   help=texto("cli.build_parser.reemplazar_tambien_lo_que_modificaste"))
    s.add_argument("--lang", default=None, metavar=texto("cli.build_parser.idioma"),
                   help=texto("cli.build_parser.setup_idioma_del_computador", opciones=", ".join(idioma.opciones())))
    s.add_argument("--yes", action="store_true", help=texto("cli.build_parser.setup_sin_preguntas"))
    s.add_argument("--agents-root", default=None); s.add_argument("--json", action="store_true")

    s = sub.add_parser("upgrade", help=texto("cli.build_parser.revisa_si_hay_una_version"),
                       description=texto("cli.build_parser.consulta_en_pypi_la_ultima"))
    s.set_defaults(fn=cmd_upgrade)
    s.add_argument("--check", action="store_true", help=texto("cli.build_parser.solo_revisa_si_hay_una"))
    s.add_argument("--json", action="store_true")

    s = sub.add_parser("update", help=texto("cli.build_parser.pone_al_dia_los_agentes"),
                       description=texto("cli.build_parser.pone_al_dia_este_proyecto"))
    s.set_defaults(fn=cmd_update)
    s.add_argument("--agents-root", default=None); s.add_argument("--json", action="store_true")
    s.add_argument("--downgrade", action="store_true",
                   help=texto("cli.build_parser.el_proyecto_es_de_un"))
    g = s.add_mutually_exclusive_group()
    g.add_argument("--claude-hook", action="store_true",
                   help=texto("cli.build_parser.volver_a_crear_el_bloqueo"))
    g.add_argument("--no-claude-hook", action="store_true",
                   help=texto("cli.build_parser.dejar_anotado_que_este_proyecto"))

    offered = ", ".join(idioma.opciones())
    s = sub.add_parser("lang", help=texto("cli.build_parser.lang_ver_o_cambiar"),
                       description=texto("cli.build_parser.lang_que_hace", opciones=offered))
    s.set_defaults(fn=cmd_lang)
    s.add_argument("language_wanted", nargs="?", default=None, metavar=texto("cli.build_parser.idioma"),
                   help=texto("cli.build_parser.lang_idioma_nuevo", opciones=offered))
    s.add_argument("--project-only", action="store_true", help=texto("cli.build_parser.lang_solo_el_proyecto"))
    s.add_argument("--json", action="store_true")

    s = sub.add_parser("hook", help=texto("cli.build_parser.uso_interno_lo_llaman_los")); s.set_defaults(fn=cmd_hook)
    # sin `choices`: un nombre desconocido (de un kernel más nuevo) no es un error, termina en silencio
    s.add_argument("name", nargs="?", default="policy", help=texto("cli.build_parser.policy_escrituras_y_preguntas_o"))
    s.add_argument("rest", nargs=argparse.REMAINDER, help=argparse.SUPPRESS)
    return p


def command_shapes() -> dict[str, tuple[list[str], list[str]]]:
    """Cómo se escribe cada subcomando de ``encorelab``, leído del analizador de argumentos: sus acciones (los valores
    que acepta un argumento sin nombre) y sus opciones que llevan un valor. Con eso la ruta a la medida reconoce un
    comando de terminal dentro de lo que escribe un agente, sin una lista aparte que mantener. Dos argumentos no
    traen su lista en el analizador y se suman aquí: la ruta de ``rutas`` y el nombre de ``hook``."""
    from . import routes
    free = {"rutas": [*routes.ORDER, routes.MEDIDA], "hook": ["policy", "stop"]}
    free["routes"] = free["rutas"]
    shapes: dict[str, tuple[list[str], list[str]]] = {}
    for group in build_parser()._actions:
        if not isinstance(group, argparse._SubParsersAction):
            continue
        for name, parser in group.choices.items():
            actions = [str(c) for a in parser._actions if not a.option_strings for c in a.choices or ()]
            valued = [flag for a in parser._actions if a.nargs != 0 for flag in a.option_strings]
            shapes[name] = (actions + free.get(name, []), valued)
    return shapes


def general_options() -> tuple[list[str], list[str]]:
    """Las opciones de ``encorelab`` que van antes del subcomando (``encorelab --root <carpeta> resume``), leídas del
    analizador de argumentos: ``(las que van solas, las que llevan un valor)``."""
    options = [a for a in build_parser()._actions if a.option_strings]
    return ([flag for a in options if a.nargs == 0 for flag in a.option_strings],
            [flag for a in options if a.nargs != 0 for flag in a.option_strings])


def _utf8_streams() -> None:
    """La salida lleva ✓, 🟢 y tildes. En Windows, cuando no va a una consola (un agente o un `|` la capturan), Python
    usa la página de códigos del sistema y un solo carácter fuera de ella detiene el comando. Se fija UTF-8, que es
    lo que leen los agentes; si algo no se puede representar, se reemplaza en vez de fallar."""
    for stream in (sys.stdout, sys.stderr, sys.stdin):
        try:
            if (getattr(stream, "encoding", None) or "").lower().replace("-", "").replace("_", "") != "utf8":
                stream.reconfigure(encoding="utf-8", errors="replace")
            elif stream is not sys.stdin:
                stream.reconfigure(errors="replace")
        except (AttributeError, ValueError, OSError):
            pass


MEDIDA_FLAGS = ("--deduced", "--json")                                                  # sin valor
MEDIDA_VALUE_FLAGS = ("--by", "--stages", "--handoff", "--reason", "--units", "--agents-root")   # con su valor


def _medida_flags_last(argv: list[str]) -> list[str]:
    """``encorelab medida``: deja sus flags después de la acción y de sus argumentos, en el mismo orden.

    Con una acción opcional y argumentos libres, argparse de Python 3.9 y 3.11 no acepta un flag entre la acción y sus
    argumentos (``medida answer --deduced explicacion simple``); el de 3.13 sí. Un agente los puede escribir en
    cualquier orden, así que se ordenan antes de leerlos. Otro subcomando no se toca. Tampoco lo que sigue a un ``--``
    ni un valor de respuesta que empieza con ``-``: no es ninguno de estos flags.
    """
    i = 0
    while i < len(argv) and argv[i].startswith("-"):    # el subcomando: lo primero que no es una opción
        i += 2 if argv[i] == "--root" else 1            # `--root <carpeta>` trae su valor aparte
    if i >= len(argv) or argv[i] != "medida":
        return argv
    rest = argv[i + 1:]
    end = rest.index("--") if "--" in rest else len(rest)
    kept, flags, j = [], [], 0
    while j < end:
        item = rest[j]
        if item in MEDIDA_VALUE_FLAGS:
            flags += rest[j:min(j + 2, end)]; j += 2
            continue
        if item in MEDIDA_FLAGS or ("=" in item and item.split("=", 1)[0] in MEDIDA_FLAGS + MEDIDA_VALUE_FLAGS):
            flags.append(item)
        else:
            kept.append(item)
        j += 1
    return argv[:i + 1] + kept + flags + rest[end:]


def _peek(argv: list[str]) -> tuple[str | None, str, str | None]:
    """El subcomando, ``--root`` y ``--lang`` tal como se escribieron, sin armar todavía el analizador de argumentos.

    El idioma se decide antes de armar los comandos, porque la ayuda y las opciones ya salen en él. ``--root`` va
    antes del subcomando y ``--lang`` después, y solo cuenta en los comandos de ``LANG_SCOPE``. Lo que aquí no se vea
    (una opción abreviada) lo corrige ``_settle_language`` con los argumentos ya leídos.
    """
    cmd, root, lang, i = None, ".", None, 0
    while i < len(argv) and argv[i] != "--":
        name, eq, value = argv[i].partition("=")
        if name in ("--root", "--lang") and (name == "--root") == (cmd is None):
            if not eq:
                i += 1
                value = argv[i] if i < len(argv) else ""
            if name == "--root":
                root = value
            else:
                lang = value
        elif cmd is None and not argv[i].startswith("-"):
            cmd = argv[i]
        i += 1
    return cmd, root, (lang if cmd in LANG_SCOPE else None)


def _may_ask_language(a) -> bool:
    """¿Corresponde preguntar el idioma? Solo ``setup`` e ``init``, con más de un idioma publicado y una persona en
    la terminal. Nunca con ``--yes``, ``--json``, ``--status``, ``--uninstall`` ni ``init --bare``, que no pregunta nada,
    ni con la variable ``CI`` encendida: ahí puede haber terminal, pero nadie que conteste. Vacía, ``0``, ``false`` o
    ``no`` es apagada, como en los instaladores."""
    from .state.machine import person_at_terminal
    if a.fn not in (cmd_setup, cmd_init) or len(idioma.disponibles()) < 2 or getattr(a, "yes", False):
        return False
    if any(getattr(a, flag, False) for flag in ("json", "status", "uninstall", "bare")):
        return False
    if os.environ.get("CI", "").strip().lower() not in ("", "0", "false", "no"):
        return False
    return person_at_terminal()


def _settle_language(a, peeked: tuple, decided: tuple) -> int:
    """Con los argumentos ya leídos, cierra lo del idioma. Devuelve 0, o el código de salida si hay que detenerse.

    - Si lo leído no es lo que se vio antes de armar los comandos, se decide de nuevo con lo leído.
    - Un ``--lang`` que no es un idioma publicado es un error, y muestra los que hay. También lo es, dentro de un
      paquete exportado, uno cuyas skills no viajaron. ``init`` da ese mismo error si el idioma viene de
      ``ENCORELAB_LANG`` o del computador: dejaría un proyecto en un idioma con los agentes de otro. Los demás
      comandos siguen, y un proyecto ya preparado manda sobre la variable: ahí no hay nada que frenar.
    - Si nadie eligió idioma y corresponde, se pregunta: es lo primero que sale, antes de cualquier otro mensaje. Dentro
      de un paquete exportado ``init`` no pregunta: trae un solo idioma y prepara el proyecto en ese.
    - Deja en ``a.language`` el idioma y de dónde salió (``idioma.ORIGENES``), y resuelve ``--agents-root``: sin
      pedir otra, es la carpeta de agentes de ese idioma.
    """
    scope = LANG_SCOPE.get(a.cmd, "proyecto")
    asked = getattr(a, "lang", None) if a.fn in (cmd_setup, cmd_init) else None
    if (a.root, asked) != peeked:
        decided = idioma.decidir(scope, a.root, asked)
        idioma.usar(decided[0])
    wrong = _wrong_language(asked) if asked is not None else None
    if not wrong and a.fn is cmd_init and decided[1] in ("variable", "computador"):
        wrong = _wrong_language(decided[0])
    if wrong:
        print(f"✗ {wrong}", file=sys.stderr)
        return 2
    if decided[1] == "defecto":                          # nadie eligió, o la variable dice algo que no es un idioma
        package = idioma.del_paquete() if a.fn is cmd_init else None
        if package:
            decided = (package, "defecto")
        elif _may_ask_language(a):
            from .setup_wizard import ask_language
            decided = (ask_language(), "pregunta")
        idioma.usar(decided[0])
    a.language = decided
    if getattr(a, "agents_root", "") is None:
        a.agents_root = str(idioma.carpeta_agentes(decided[0]))
    return 0


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else list(argv)
    _utf8_streams()
    # El idioma se decide antes de armar los comandos: `setup` con el orden del computador y todo lo demás con el del
    # proyecto. La ayuda y las opciones ya salen en ese idioma.
    cmd, root, asked = _peek(argv)
    decided = idioma.decidir(LANG_SCOPE.get(cmd, "proyecto"), root, asked)
    idioma.usar(decided[0])
    # `--target -30%` : argparse < 3.14 toma "-30%" por una opción; se une como `--target=-30%`
    fixed, i = [], 0
    while i < len(argv):
        if argv[i] == "--target" and i + 1 < len(argv) and argv[i + 1].startswith("-"):
            fixed.append(f"--target={argv[i + 1]}"); i += 2
        else:
            fixed.append(argv[i]); i += 1
    argv = _medida_flags_last(fixed)
    if not argv:
        from .setup_wizard import UI, menu, use_color
        menu(UI(use_color()))
        return 0
    p = build_parser()
    a = p.parse_args(argv)
    from .state.machine import DamagedState
    try:
        stop = _settle_language(a, (root, asked), decided)
        if stop:
            return stop
        if a.fn not in (cmd_hook, cmd_setup, cmd_lang):      # tras actualizar el paquete, los comandos de usuario se renuevan solos
            # siempre en el idioma guardado en el computador: ni el del proyecto ni la variable ENCORELAB_LANG
            from . import global_setup
            for line in global_setup.refresh_notice(global_setup.refresh_if_stale()):
                print(line, file=sys.stderr)   # «actualizados» solo si algo se renovó; lo que no se pudo, se dice aparte
        return int(a.fn(a) or 0)
    except KeyboardInterrupt:
        print(texto("cli.main.cancelado"), file=sys.stderr)
        return 130
    except (FileNotFoundError, DamagedState) as e:
        print(f"✗ {e}", file=sys.stderr)
        return 1
    except BrokenPipeError:
        return 0


if __name__ == "__main__":
    sys.exit(main())
