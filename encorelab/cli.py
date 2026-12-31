"""CLI de EncoreLab.

  encorelab init        Asistente de instalación: proyecto, empresa, modelos, nivel y modo (--bare: solo .encorelab/)
  encorelab facts       Extrae hechos deterministas → .encorelab/facts.json + inventory.md
  encorelab slice       Recorte de facts para un módulo (contexto acotado para un agente)
  encorelab claims      add | list | answer | lint
  encorelab verify      Verifica evidencia de las claims (--stamp sella hashes, --apply reclasifica)
  encorelab metrics     Métricas del protocolo de evaluación → metrics.json + confidence-report.md
  encorelab render      Markdown desde claims (units/, questions.md, traceability/)
  encorelab parity      Escenarios de paridad legado ↔ reimplementación (--side corre un solo lado: no abre la puerta)
  encorelab handoff     validate <archivo>
  encorelab state       show | advance [--handoff f] [--force] | checkpoint <agente> [k=v…] | specs
                        set-next <carpeta> | set campo=valor
  encorelab agents      list | doctor | install | uninstall | status | show <agente>
  encorelab brief       template | validate | show      (Acto 0 · preflight)
  encorelab review      pack | prompt | run | record | reconcile | decide   (Los Fiscales, Claude + Codex)
  encorelab odd         new | check                     (EncoreBuild con ODD verificado)
  encorelab loop        status | new                    (Encore: nuevo ciclo de mejora continua)
  encorelab quality     Calidad antes vs. después (LOC, funciones, complejidad, tests)
  encorelab usage       Costo por fase: tiempo, llamadas y tokens (--claude suma Claude Code)
  encorelab security    El Sereno: escaneo de seguridad del legado (o --target, del código nuevo) · accept <id>
  encorelab db          El Bodeguero: motores, esquema y problemas de la base (o --target, la nueva) · accept <id>
  encorelab resume      Dónde quedó el trabajo: mapa de la ruta, último agente y el comando para seguir
  encorelab mode        paso | etapa | piloto           (ver o cambiar cómo trabajas; volver a paso: --by human)
  encorelab medida [acción]   ruta a la medida: entrevista, propuesta y etapas con los agentes justos
  encorelab decide      add | list | review | applied   (decisiones tomadas sin preguntar; --from-file aplica tus respuestas)
  encorelab hook        policy | stop                   (uso interno: lo llaman los hooks de Claude Code)
  encorelab setup       Una vez por computador: deja /encorelab disponible en todos tus proyectos (Claude Code, Codex, Gemini)
  encorelab upgrade     Revisa si hay una versión nueva del programa y la instala (--check: solo revisa)
  encorelab update      Pone al día los agentes, el hook y las reglas de este proyecto con la versión instalada del kernel
  encorelab export      plugin | claude-ai              (Claude Code plugin · skill para claude.ai/API)
  encorelab doctor      Diagnóstico: tu computador (sistema, Python, PATH, modelos), los agentes y el proyecto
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
from .parity.runner import PARITY_FILE, load_parity, render_parity_report, run_parity
from .state.handoff import load_handoff, validate_handoff
from .state.machine import ORDER, GateError, StateMachine
from . import review, telemetry

PKG_ROOT = Path(__file__).resolve().parent.parent
AGENTS_ROOT = Path(__file__).resolve().parent / "skills"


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
        state_path = root / ENCORE_DIR / "state.json"
        kept = False
        if state_path.exists():
            if not a.force:
                print(f"Este proyecto ya está preparado ({ENCORE_DIR}/state.json existe). Para ponerlo al día: encorelab update")
                return 1
            from .setup_wizard import keep_or_backup_state
            kept = keep_or_backup_state(root, print)      # `--force` no reinicia el ciclo: el estado legible se conserva
        from .setup_wizard import apply_languages, asked_languages
        langs = asked_languages(a)                        # --chat-language y --doc-language: solo los que se pidieron
        if not kept:
            sm = StateMachine(root)
            sm.state = StateMachine.fresh(project=a.project or root.name, user=a.user,
                                          chat_language=langs.get("chat_language", "es"),
                                          doc_language=langs.get("doc_language", "es"),
                                          output_folder=a.output, doc_level=a.doc_level or "esencial")
            sm.save()
        elif langs:                                       # el ciclo sigue igual: solo cambian los idiomas que se pidieron
            sm = StateMachine(root)
            if apply_languages(sm, langs):
                sm.save()
        cfg = root / ENCORE_DIR / "config.json"
        if not cfg.exists():
            cfg.write_text(json.dumps({"version": 1, "allowLegacyEdits": False, "allowedPaths": []}, indent=2) + "\n", encoding="utf-8")
        print(f"{ENCORE_DIR}/ ya existía en {root}: el ciclo sigue donde estaba" if kept else f"Creado {ENCORE_DIR}/ en {root}")
        return 0
    except PermissionError as e:
        print(f"✗ no pude escribir en {e.filename or root}: sin permiso. Revisa de quién es esa carpeta y repite.", file=sys.stderr)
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
    print(f"facts: {t['files']} archivos · {t['code_files']} de código · {len(facts['modules'])} módulos · "
          f"{len(facts['manifests'])} manifiestos · lenguaje principal {facts['primary_language']}")
    print(f"→ {_rel(root, p)}  → {_rel(root, inv)}")
    nv = facts.get("new_version")
    if nv:                                # que se vea qué se hizo con la carpeta de la versión nueva
        print(f"{nv['folder']}/ es el sistema: no hay código fuera de esa carpeta." if nv["scanned"] else
              f"{nv['folder']}/ quedó fuera: es la versión nueva, no el sistema que se analiza.")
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
            print(f"{len(claims)} claims")
        return 0
    if a.action == "add":
        if not a.agent:
            print("--agent es obligatorio para add", file=sys.stderr)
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
        print(f"{c.emoji()} {c.id} añadida a claims/{name}")
        return 0
    if a.action == "answer":
        a.id = a.id or a.id_pos
        if not a.id or not a.confidence:
            print("uso: encorelab claims answer <id> --confidence firme|ojimetro|cacho [--note …]", file=sys.stderr)
            return 2
        a.by = _who(root, a, "no es una respuesta: usa `encorelab decide add --claim <id>` y queda anotada para revisión.")
        if a.by is None:
            return 2
        return _answer_claim(root, store, a.id, a.confidence, a.note, a.by)
    if a.action == "lint":
        errs = []
        for c in store.load_all():
            errs += c.validate()
        errs += [f"id duplicado: {d}" for d in store.duplicate_ids()]
        for e in errs:
            print("✗", e)
        print("✓ claims válidas" if not errs else f"✗ {len(errs)} problema(s)")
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
        print(f"✗ {MODE_NAME[mode]} indica quién firma: `--by human` solo si lo pide o lo hace la persona. "
              f"Si decide el agente, {agent_way}", file=sys.stderr)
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
            print(f"! no pude poner al día questions.md: {e}", file=sys.stderr)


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
        print(f"no encontrada: {cid}")
        return 1
    if c.confidence == "gap" and by != "human" and confidence != "gap":
        # un agente no cierra un cacho con una respuesta: lo resuelve por supuesto y queda la decisión
        print(f"✗ {cid} es un cacho: lo responde la persona (`--by human`) o lo resuelve el piloto con "
              f"`encorelab decide add --claim {cid}`, que deja la decisión anotada para revisión.", file=sys.stderr)
        return 2
    c.reclassify(confidence, note or "respuesta humana", by=by)
    if answered:
        c.status = "validated"
    if note:                               # solo la respuesta de una persona cuenta como evidencia de usuario
        c.evidence.append(Evidence(path="questions.md", kind="user" if by == "human" else "external", note=note))
    if said and said != " ".join(note.split()):                    # así se sabe que lo escrito ahí ya se tuvo en cuenta
        c.evidence.append(Evidence(path="questions.md", kind="external", note=dc.SEEN + said))
    if by == "human":
        record_answer(root, _state(root).state, c.id, c.question or c.statement, note or "respuesta humana", confidence, by)
    store.save(agent, cs)
    print("reclasificada")
    if answered:
        try:
            for d in dc.answered_claim(root, cid, note):
                print(f"✓ {d['id']} {dc.LABEL[d['status']]}"
                      + (f": {d['review']['value'][:90]}{_when(d)}" if d["status"] == "cambiada" else ""))
        except (ValueError, OSError) as e:                         # la respuesta ya quedó en la claim: no se pierde por esto
            print(f"! no pude poner al día la decisión ligada a {cid}: {e}", file=sys.stderr)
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
        print(f"claims: {total_report['claims']} · evidencias ok {ev['ok']} · sin sello {ev['unstamped']} · desplazadas {ev['drifted']} · faltantes {ev['missing']}")
        for v in total_report["violations"][:50]:
            print(f"  ✗ {v['claim']} [{v['type']}] {v['detail']}")
        for w in total_report["warnings"][:20]:
            print(f"  ! {w['claim']} [{w['type']}] {w['detail']}")
        for s in total_report["suggestions"][:30]:
            print(f"  → {s['claim']}: {s['from']} → {s['to']} ({s['reason']})")
        print("RESULTADO: ✓ APROBADA" if total_report["passed"] else f"RESULTADO: ✗ {len(total_report['violations'])} violación(es)")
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
        print(f"claims {m['claims_total']} · 🟢 firme {d['confirmed']} 🟡 al ojímetro {d['inferred']} 🔴 cacho {d['gap']} · índice {m['confidence_index']}% · "
              f"densidad {m['traceability_density']} · bloqueantes {m['blocking_gaps']}")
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
        print(f"✗ no existe {_rel(root, path)}: escribe ahí los escenarios de paridad (ver references/parity-schema.md)", file=sys.stderr)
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
            print(f"  ! lado {n} omitido: {why}")
        for r in rep["results"]:
            marks = " ".join(f"{n}:{'✓' if s.get('passed') else '✗'}" for n, s in r["sides"].items())
            print(f"  {'✓' if r['passed'] else '✗'} {r['id']:8} {r['title'][:60]:60} {marks}")
            if not r["passed"]:
                for n, s in r["sides"].items():
                    if not s.get("passed"):
                        print(f"      {n}: {s.get('error') or '; '.join(s.get('diffs', []))}")
        cov = rep.get("coverage")
        if cov and cov["ratio"] is not None:
            print(f"cobertura de claims de comportamiento: {len(cov['covered'])}/{cov['behavioral_claims']} ({cov['ratio'] * 100:.0f}%)"
                  + (f" · sin escenario: {', '.join(cov['uncovered'])}" if cov["uncovered"] else ""))
        print(f"→ {md.relative_to(root)}")
        for n, note in (rep.get("sides_fallback") or {}).items():
            print(f"  ! lado {n}: {note}")
        if rep.get("not_applicable"):
            print(f"  · no aplican a este lado: {', '.join(rep['not_applicable'])}")
        where = ", ".join(rep["sides_run"]) or "ningún lado"
        if rep["ok"] and rep.get("partial"):
            print(f"RESULTADO: ✓ parcial {rep['passed']}/{rep['scenarios']} escenarios, solo en {where}. "
                  "Para la entrega corre `encorelab parity` sin --side: tienen que correr los dos lados.")
        else:
            print(("RESULTADO: ✓ PARIDAD " if rep["ok"] else "RESULTADO: ✗ ") + f"{rep['passed']}/{rep['scenarios']} escenarios en {where}"
                  + ("" if rep["ok"] or not rep.get("reasons") else " · " + "; ".join(rep["reasons"])))
    return 0 if rep["ok"] else 1


def _read_handoff(path):
    """El handoff, o None después de decir en una línea por qué no se pudo leer."""
    try:
        return load_handoff(path)
    except FileNotFoundError:
        print(f"✗ no encuentro el handoff {path}", file=sys.stderr)
    except OSError as e:
        print(f"✗ no pude leer el handoff {path}: {e.strerror or e}", file=sys.stderr)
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
    print("✓ handoff válido" if not errs else f"✗ {len(errs)} problema(s)")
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
        print("Este proyecto aún no tiene EncoreLab. Prepáralo con `encorelab init --yes` (agrega `--autopilot` para el "
              "piloto automático).", file=sys.stderr)
        return 1
    if a.action == "show":
        _out(sm.status(), True)
        return 0
    if a.action in ("set-next", "set"):
        # lo que antes se editaba a mano en state.json, que ahora solo escribe el kernel
        try:
            if a.action == "set-next":
                if not a.agent or a.kv:
                    raise ValueError("uso: encorelab state set-next <carpeta>")
                done = f"carpeta de la nueva versión: {sm.set_next_folder(a.agent)}"
            else:
                pairs = [x for x in [a.agent, *(a.kv or [])] if x]
                if not pairs or any("=" not in x for x in pairs):
                    raise ValueError("uso: encorelab state set campo=valor [campo=valor …]")
                fields = sm.set_profile(dict(x.split("=", 1) for x in pairs))
                done = " · ".join(f"{k}: {v}" for k, v in fields.items())
        except ValueError as e:
            print(f"✗ {e}", file=sys.stderr)
            return 2
        sm.save()
        print(f"✓ {done}")
        return 0
    if a.action == "checkpoint":
        data = {}
        for kv in a.kv or []:
            k, _, v = kv.partition("=")
            data[k] = v
        sm.checkpoint(a.agent, **data)
        sm.save()
        print(f"checkpoint {a.agent} guardado")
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
            print(f"✓ organización de las specs: {a.granularity}")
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
            print("✗ transición rechazada:")
            for r in e.reasons:
                print("  -", r)
            return 1
        sm.save()
        u = (h or {}).get("usage") if isinstance(h, dict) else None
        if isinstance(u, dict):
            telemetry.record(root, {"kind": "handoff", "phase": phase_before, "agent": h.get("agent"), **{k: u.get(k) for k in ("model", "tokens_in", "tokens_out", "seconds")}})
        print(f"✓ fase → {nxt} (agente: {sm.status()['agent']})")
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
        print(f"! la fase avanzó, pero no pude armar su tarjeta ({type(e).__name__}: {e})", file=sys.stderr)


def _stage_closing(sm: StateMachine, before: str) -> str | None:
    """Al cerrar una etapa, el kernel lo dice: es donde se detienen los dos modos por etapas."""
    from .hooks.check_policy import STAGES, stage_of, work_mode
    mode, closed, after = work_mode(sm.state), stage_of(before), stage_of(sm.phase)
    if mode == "piloto" or not closed or closed == after:
        return None
    if not after:
        return (f"Etapa {closed} cerrada y ciclo concluido. Detente: muestra las tarjetas y di qué decisiones quedan por "
                "revisar. El siguiente paso es el que nombra la tarjeta del ciclo.")
    if mode == "paso" and closed == "Preflight":         # confirmar el brief ya es pedir que siga
        return (f"Etapa Preflight cerrada. El sí de la persona al brief vale para seguir: corre {after} "
                f"({STAGES[after][0]}) sin volver a preguntárselo.")
    ask = "pide confirmación para seguir con" if mode == "paso" else "di que la siguiente es"
    return (f"Etapa {closed} cerrada. Detente aquí, muestra la tarjeta de la etapa y {ask} {after} ({STAGES[after][0]}). "
            f"No empieces la etapa siguiente en este turno, salvo que la persona ya haya escrito {STAGES[after][0]} en él: "
            "eso es pedirla.")


def cmd_agents(a):
    reg = Registry(a.agents_root)
    if a.action == "list":
        for team, specs in reg.teams().items():
            print(f"\n{team}")
            for s in specs:
                mark = "M" if s.invocation == "model" else "U"
                print(f"  {mark} {s.name:34} {s.role:12} {s.description[:70]}")
        print(f"\n{len(reg.agents)} agentes")
        return 0
    if a.action == "doctor":
        errs = reg.doctor()
        if not reg.agents:      # sin carpeta o sin agentes no hay nada que revisar: decirlo, no dar un visto bueno
            errs = [reg.flaw()]
        for e in errs:
            print("✗", e)
        print(f"{len(reg.agents)} agentes · " + ("✓ invariantes íntegras" if not errs else f"✗ {len(errs)} violación(es)"))
        return 1 if errs else 0
    root = Path(a.root).resolve()
    if a.action == "show":
        name = getattr(a, "name", None)
        if not name:
            print("✗ falta el nombre del agente: encorelab agents show <agente>. Mira la lista con: encorelab agents list",
                  file=sys.stderr)
            return 2
        spec = reg.agents.get(name)
        if not spec:
            print(f"✗ no existe el agente '{name}'. Mira la lista con: encorelab agents list", file=sys.stderr)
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
            print(f"engines desconocidos: {bad}. Válidos: {', '.join(ENGINES)}", file=sys.stderr)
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
            print(f"✗ no pude escribir en {e.filename or root}: sin permiso. Revisa de quién es esa carpeta y repite.", file=sys.stderr)
            return 1
        for n in res.get("notes", []):
            print("•", n)
        print(f"instalados {res['agents']} agentes para {', '.join(engines)} · {len(res['created'])} archivos creados · {len(res['skipped'])} omitidos (preexistentes)")
        if compare_versions(res.get("version"), __version__) == -1:
            print(f"Lo que ya estaba sigue en la versión {res['version']}: corre `encorelab update` para ponerlo al día.")
        return 0
    if a.action == "status":
        _out(manifest_status(root), True)
        return 0
    if a.action == "uninstall":
        try:
            res = uninstall(root)
        except PermissionError as e:
            print(f"✗ no pude borrar {e.filename or root}: sin permiso. Revisa de quién es esa carpeta y repite.", file=sys.stderr)
            return 1
        if not res.get("installed"):
            print("Este proyecto no tiene agentes instalados por EncoreLab: no hay nada que quitar.")
            return 0
        print(f"eliminados {len(res['removed'])} · conservados (los modificaste tú) {len(res['kept'])}")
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
    print(f"Computador: {name} {env['os_version']} ({env['machine']}) · Python {env['python']}"
          + ("" if env["python_ok"] else " ✗ se necesita 3.9 o superior"))
    print(f"  encorelab {env['encorelab']} · " + (f"comando en {env['command']}" if env["command"] else
          "! el comando `encorelab` no está en el PATH de esta terminal: abre una terminal nueva y, si sigue igual, "
          "corre `pipx ensurepath` o `uv tool update-shell` (según con cuál lo instalaste)"))
    t = env["tools"]
    found = [f"{lbl} ✓" for lbl, b in (("Claude Code", "claude"), ("Codex", "codex"), ("Gemini CLI", "gemini"), ("Antigravity", "agy")) if t[b]]
    print("  Asistentes: " + (" · ".join(found) if found else "ninguno encontrado en el PATH (instala Claude Code, Codex o Gemini CLI)"))
    st = env["setup"]
    if st["installed"]:
        dirs = " · ".join(r["dir"] for r in st["targets"])
        print(f"  Comandos de usuario (encorelab setup): {'✗' if doors_bad else '✓'} versión {st['version']} en {dirs}")
    else:
        print("  Comandos de usuario (encorelab setup): no instalados. Con `encorelab setup` /encorelab queda disponible "
              "en todos tus proyectos")
    for p in doors_bad:                  # puertas que faltan, de otra versión o en una carpeta sin permiso
        print("  ✗", p)
    for p in doors_warn:
        print("  !", p)
    rc = cmd_agents(argparse.Namespace(action="doctor", agents_root=a.agents_root, root=a.root)) or (1 if doors_bad else 0)
    if outer:
        print(f"proyecto: esta carpeta está dentro de {outer}, que ya tiene EncoreLab. Corre `encorelab doctor` ahí para revisarlo.")
    if check:
        sm = _state(root)
        st = sm.state
        probs = []
        if st.get("schema") not in ("encorelab.state/2", "encorelab.state/3"):
            probs.append("state.json con schema desconocido")
        if st.get("phase") not in ORDER:
            probs.append(f"fase desconocida {st.get('phase')}")
        probs += check["problems"]       # versión, archivos que faltan y el bloqueo de Claude Code, leídos del disco
        for p in check["warnings"]:      # entre ellos, que el bloqueo depende del PATH con el que se abre Claude Code
            print("!", p)
        for p in probs:
            print("✗", p)
        print("proyecto: ✓" if not probs else f"proyecto: ✗ {len(probs)}")
        rc = rc or (1 if probs else 0)
    return rc


# ---------------------------------------------------------------- instalación de usuario y puesta al día
def cmd_setup(a):
    from . import global_setup as gs
    if a.status:
        st = gs.status()
        bad, warn = gs.problems(st)
        rc = 0 if st["installed"] and not bad else 1         # el código dice lo mismo que el texto, también con --json
        if a.json:
            _out(st, True); return rc
        if not st["installed"]:
            print("Comandos de usuario: no instalados. Corre `encorelab setup` (una sola vez por computador).")
            return 1
        print(f"Comandos de usuario: versión {st['version']}" + ("" if st["current"] else f" (el kernel es {__version__})"))
        for r in st["targets"]:
            extra = "".join(f" · {n} {lbl}" for n, lbl in ((r["modified"], "modificado(s)"), (r["missing"], "faltante(s)")) if n)
            print(f"  {r['label']}: {', '.join(r['skills']) or 'ninguno'} en {r['dir']}{extra}")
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
                print("No había comandos de usuario instalados.")
                return 0
            print(f"Quitados {len(res['removed'])} archivos · conservados (los modificaste tú, o están detrás de un enlace) {len(res['kept'])}.")
            for k in res["kept"]:
                print(f"  = {k}")
            print("Los proyectos ya preparados con `encorelab init` siguen funcionando igual.")
            return 0
        recorded = (gs.load() or {}).get("version")
        if not getattr(a, "force", False) and gs.compare_versions(recorded, __version__) == 1:
            # igual que la renovación automática: lo que dejó un kernel más nuevo no se baja de versión sin pedirlo
            msg = (f"los comandos de usuario son de la versión {recorded} y este kernel es la {__version__}: actualiza el "
                   "kernel con `encorelab upgrade` en vez de "
                   f"bajarlos de versión. Si de verdad quieres dejarlos en la {__version__}: `encorelab setup --force`.")
            if a.json:
                _out({"ok": False, "newer": True, "version": __version__, "installed_version": recorded, "message": msg}, True)
            else:
                print(f"✗ {msg}", file=sys.stderr)
            return 1
        alias = {"claude-code": "claude", "codex": "agents", "gemini": "agents", "gemini-cli": "agents", "antigravity": "agents"}
        res = gs.install(a.agents_root, [alias.get(e, e) for e in (a.engine or [])] or None, force=getattr(a, "force", False))
    except (ValueError, FileNotFoundError) as e:
        print(f"✗ {e}", file=sys.stderr)
        return 2
    except gs.Busy as e:
        print(f"✗ {e}", file=sys.stderr)
        return 1
    except OSError as e:                 # sin permiso en ~/.encorelab o en una carpeta de skills: mensaje, no un volcado
        print(f"✗ no pude escribir en {e.filename or gs.manifest_path().parent}: {e.strerror or e}. Revisa de quién es "
              "esa carpeta y repite.", file=sys.stderr)
        return 1
    if a.json:
        _out(res, True); return 0 if res["ok"] else 1
    print(f"EncoreLab {res['version']} · " + ("comandos disponibles en todos tus proyectos" if res["ok"] else
                                              "comandos de usuario: no quedó todo instalado"))
    reasons = {"enlace": "es un enlace a otra carpeta", "modificada": "la modificaste", "ajena": "ya existía y no la instaló EncoreLab"}
    for r in res["targets"] + res.get("others", []):     # lo pedido y lo que ya estaba anotado en otra parte
        done = r["installed"] or r["updated"] or r["current"]
        if r["error"]:
            print(f"  ✗ {r['label']}: no pude escribir en {r['dir']}: {r['error']}. Revisa de quién es esa carpeta y repite.")
            continue
        what = "instalados" if r["installed"] else ("actualizados" if r["updated"] else "ya estaban al día" if done else "NO instalados")
        what += f", menos {', '.join(r['kept'])}" if done and r["kept"] else ""
        mark ="✗" if not done else "!" if r["kept"] else "✓" if r["detected"] else "·"
        print(f"  {mark} {r['label']}: {what} en {r['dir']}"
              + ("" if r["primary"] else " (ya estaba instalado ahí: también se mantiene al día)")
              + ("" if r["detected"] or not done else " (aún no lo veo instalado; quedará listo cuando lo instales)"))
        if done:
            print(f"      se usan así: {r['use']}")
        for n in r["kept"]:
            print(f"      ! no toqué {n}: {reasons.get(r['why'].get(n), 'no está como EncoreLab la dejó')}")
        if r["kept"]:
            print(f"      {gs.kept_hint(r)}")
        for b in r["backups"]:           # --force: qué se reemplazó y dónde quedó lo que había
            print(f"      {b}")
        for note in gs.retired_notes(r):     # un comando que cambió de nombre
            print(f"      · {note}")
    for d in res.get("dropped", []):
        print(f"  · {d} ya no existe: la saqué del registro")
    if not res["ok"]:
        print("No quedó todo instalado: revisa las líneas con ✗ o con !. `encorelab setup --status` muestra cómo quedó.")
        return 1
    print("Listo. Abre tu asistente en la carpeta de cualquier proyecto y escribe /encorelab (por etapas) o /encoreauto")
    print("(piloto automático). La primera vez en cada proyecto, EncoreLab lo prepara solo: crea .encorelab/ e instala")
    print("ahí sus agentes, sin tocar tu código. Para quitarlos: encorelab setup --uninstall")
    print("Si un proyecto trae su propia copia de estos comandos: en Claude Code manda la de usuario, en Gemini CLI la del")
    print("proyecto, y Codex muestra las dos. `encorelab doctor` avisa cuando no son iguales.")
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
        print(f"✓ Tienes la última versión de EncoreLab: {res['installed']}."
              + (f" (PyPI publica la {new})" if new != res["installed"] else ""))
    elif status == "hay-nueva":
        print(f"Hay una versión nueva de EncoreLab: {new} (tienes la {res['installed']}).")
        print("  Para instalarla:   encorelab upgrade")
        print(f"  Qué cambia:        {up.RELEASES_URL}")
        for n in res["notes"]:
            print(f"  {n}")
    elif status == "manual":
        print(f"Hay una versión nueva de EncoreLab: {new} (tienes la {res['installed']}).")
        print("En Windows un programa no se puede reemplazar mientras está en uso. Cópialo en esta misma terminal:"
              if res["installer"] in ("pipx", "uv") and os.name == "nt" else "Actualízala con:")
        print(f"  {res['command']}")
        for n in res["notes"]:
            print(f"  {n}")
        print("Después, en cada proyecto que ya usa EncoreLab: encorelab update")
    elif status == "actualizado":
        print(f"✓ EncoreLab {res['installed']} → {res['installed_after']}.")
        for n in res["notes"]:
            print(f"  {n}")
        print("Falta ponerlo al día en cada proyecto que ya usa EncoreLab: abre su carpeta y corre `encorelab update`.")
    else:
        print(f"✗ Hay una versión nueva ({new}) y no quedó instalada: sigues en la {res['installed']}.", file=sys.stderr)
        for n in res["notes"]:
            print(f"  {n}", file=sys.stderr)
        print(f"  El comando que intenté: {res['command']}", file=sys.stderr)
    return 1 if failed else 0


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
        print(f"✗ no pude escribir en {e.filename or root}: sin permiso. Revisa de quién es esa carpeta y repite.", file=sys.stderr)
        return 1
    refused = not res.get("installed") or bool(res.get("newer"))
    if a.json:
        _out(res, True); return 1 if refused else 0
    if not res.get("installed"):
        if res.get("inside"):
            print(f"Esta carpeta está dentro del proyecto {res['inside']}, que ya tiene EncoreLab: corre `encorelab update` ahí.")
        else:
            # sin terminal, `encorelab init` a secas no pregunta nada: se dice el comando completo
            print("Este proyecto aún no tiene EncoreLab. Empieza con: encorelab init --yes "
                  "(agrega --autopilot para el piloto automático)")
        return 1
    if res.get("newer") or res.get("manifest") is False:  # proyecto de un kernel más nuevo, o sin agentes instalados
        for n in res.get("notes", []):
            print("✗" if res.get("newer") else "•", n)
        return 1 if res.get("newer") else 0
    same = res.get("from") == res["to"]
    done = res.get("version") == res["to"]               # la versión solo se anota cuando todo quedó en ella
    print((f"EncoreLab {res['to']}" + ("" if same or not res.get("from") else f" (antes {res['from']})") if done else
           f"EncoreLab: puesta al día incompleta, el proyecto sigue anotado en la versión {res.get('version')} (el kernel es la {res['to']})")
          + f" · {len(res['updated'])} actualizados · {len(res['created'])} archivos nuevos · {len(res['kept'])} conservados"
          + (f" · {len(res['retired'])} retirados" if res.get("retired") else ""))
    for k in res["kept"]:
        print(f"  = {k}: lo modificaste tú o no lo instaló EncoreLab; no se toca")
    for n in res.get("notes", []):
        print("•", n)
    print("El estado del ciclo, la memoria y tus documentos no cambian.")
    try:
        from . import decisions as dc
        if dc.refresh_report(root):
            print(f"Ahora puedes responder las decisiones pendientes en {dc.report_path(root).relative_to(root).as_posix()}, "
                  "en «Tu respuesta» de cada una.")
    except (OSError, ValueError):
        pass                                             # la puesta al día no depende del informe de decisiones
    from . import global_setup as gs
    if not gs.load():
        print("¿Aún no corres `encorelab setup`? Una sola vez por computador deja /encorelab disponible en todos tus proyectos.")
    return 0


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
            print(f"{ENCORE_DIR}/brief.json ya existe (use --force para recrear)")
            return 1
        p.parent.mkdir(parents=True, exist_ok=True)
        b = dict(TEMPLATE)
        b["project"] = _state(root).state.get("project", root.name)
        p.write_text(json.dumps(b, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"→ {ENCORE_DIR}/brief.json (plantilla; complétela con el Estratega)")
        return 0
    if not p.exists():
        print(f"✗ no existe {ENCORE_DIR}/brief.json (encorelab brief template)", file=sys.stderr)
        return 1
    try:
        b = json.loads(p.read_bytes())         # lo edita la persona: desde bytes vale con BOM y en UTF-16
    except (UnicodeDecodeError, ValueError) as e:
        print(f"✗ {ENCORE_DIR}/brief.json no es JSON válido: {e}", file=sys.stderr)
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
    print("✓ brief válido" if not errs else f"✗ {len(errs)} problema(s)")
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
            print(f"✗ {a.engine} no devolvió un arreglo JSON (ver {a.engine}-delivery.raw.txt)"); return 1
        (rdir / f"{a.engine}-delivery.json").write_text(json.dumps({"engine": a.engine, "seconds": res["seconds"],
            "findings": rows}, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        by = {k: sum(1 for r in rows if r["severity"] == k) for k in ("alta", "media", "baja")}
        print(f"{a.engine}: {len(rows)} hallazgo(s) · alta {by['alta']} · media {by['media']} · baja {by['baja']} → .encorelab/review/{a.engine}-delivery.json")
        for r in rows:
            print(f"  [{r['severity']}] {r.get('claim_id') or '—'} {r.get('file')}:{r.get('line')} · {r['finding']}")
        return 0
    if a.action == "pack":
        sample = a.sample or int(rv_cfg.get("sample", 20))
        pk = review.build_packet(root, store.load_all(), sample=sample, unit=a.unit, seed=a.seed)
        rdir.mkdir(parents=True, exist_ok=True)
        pk_path.write_text(json.dumps(pk, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        chars = len(review.render_items(pk))
        print(f"paquete: {len(pk['items'])} claims de {pk['pool']} candidatas · ~{chars // 4} tokens de contexto por fiscal")
        print(f"→ {pk_path.relative_to(root)}")
        return 0
    if not pk_path.exists():
        print("✗ falta el paquete: ejecute `encorelab review pack`", file=sys.stderr)
        return 1
    pk = json.loads(pk_path.read_text(encoding="utf-8"))
    if a.action == "prompt":
        text = review.build_prompt(a.role, pk, _brief(root))
        if a.out:                    # a un archivo: igual en bash, PowerShell y cmd (sin redirección ni /tmp)
            dest = Path(a.out) if Path(a.out).is_absolute() else root / a.out
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_text(text + "\n", encoding="utf-8")
            print(f"✓ prompt del fiscal ({a.role}) en {_rel(root, dest)}")
            return 0
        print(text)
        return 0
    if a.action in ("run", "record"):
        reviewer = a.reviewer or a.engine
        if not reviewer:
            print("✗ indique --engine (run) o --reviewer (record)", file=sys.stderr)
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
            print(f"✗ {e} (salida cruda en .encorelab/review/)", file=sys.stderr)
            return 1
        if a.role == "optimizer":
            props_p = rdir / "proposals.json"
            old = json.loads(props_p.read_text(encoding="utf-8")) if props_p.exists() else []
            old = [p for p in old if p.get("by") != reviewer]
            props = old + review.normalize_proposals(rows, reviewer, start=len(old) + 1)
            props_p.write_text(json.dumps(props, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            review.save_records(rdir, reviewer, "optimizer", [], meta)
            print(f"{reviewer}: {len(props) - len(old)} propuestas → {props_p.relative_to(root)}")
            return 0
        verdicts = review.normalize_verdicts(rows, pk)
        p = review.save_records(rdir, reviewer, "critic", verdicts, meta)
        from collections import Counter
        c = Counter(v["verdict"] for v in verdicts)
        print(f"{reviewer}: {len(verdicts)}/{len(pk['items'])} veredictos · " + " · ".join(f"{k} {n}" for k, n in c.items()))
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
        pct = lambda x: "n/d" if x is None else f"{x * 100:.0f}%"
        print(f"fiscales {', '.join(rec['names'])} · juzgadas {rec['judged']}/{rec['sampled']} · acuerdo {pct(rec['agreement_rate'])} · "
              f"alucinación {pct(rec['hallucination_rate'])} · disputas {o.get('disputed', 0)}" + (f" · reclasificadas {applied}" if a.apply else ""))
        print(f"→ {md.relative_to(root)}")
        return 0
    if a.action == "decide":
        props_p = rdir / "proposals.json"
        props = json.loads(props_p.read_text(encoding="utf-8")) if props_p.exists() else []
        for p in props:
            if p["id"] == a.proposal:
                if not a.decision:
                    print("uso: encorelab review decide P-00N accept|reject [--by piloto --note \"por qué\"]", file=sys.stderr)
                    return 2
                who = _who(root, a, "usa `--by piloto --note \"por qué\"` y regístralo con `encorelab decide add`.")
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
        print(f"✗ no existe {a.proposal}", file=sys.stderr)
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
            print(f"  {f['file']:40} {f['done']}/{f['tasks']} tareas · {len(f['claims_cited'])} claims citadas")
        for e in rep["errors"][:40]:
            print("  ✗", e)
        print("RESULTADO: ✓ ODD íntegro" if not rep["errors"] else f"RESULTADO: ✗ {len(rep['errors'])} problema(s)")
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
            "note": "tokens y tiempo los declara cada agente en handoff.usage; el kernel solo suma"}


# ---------------------------------------------------------------- Encore (loop)
def cmd_loop(a):
    root = Path(a.root).resolve()
    sm = _state(root)
    if a.action == "status":
        cyc = sm.state.get("cycle", 1)
        arch = sorted((root / ENCORE_DIR / "cycles").glob("*")) if (root / ENCORE_DIR / "cycles").exists() else []
        print(f"ciclo actual {cyc} · fase {sm.phase} · ciclos archivados {len(arch)}")
        for d in arch:
            m = d / "metrics.json"
            if m.exists():
                mm = json.loads(m.read_text(encoding="utf-8"))
                print(f"  ciclo {d.name}: claims {mm.get('claims_total')} · índice {mm.get('confidence_index')}% · bloqueantes {mm.get('blocking_gaps')}")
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
    print(f"✓ encore: ciclo {n} abierto en preflight (claims y specs se conservan; `encorelab verify` mostrará lo que cambió)")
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
                print(f"{c.id} en questions.md: {' '.join(said[c.id].split())[:90]}")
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
            ch = "" if d["change_pct"] is None else f" ({d['change_pct']:+.1f}%)"
            print(f"{k:16} {d['before']} → {d['after']}{ch}")
        return 0
    data = {"before": b}
    if sm:
        quality.save(root, data)
    if a.json:
        _out(b, True); return 0
    print(f"legado: {b['files']} archivos · {b['loc']} líneas · {b['functions']} funciones · "
          f"complejidad {b['cc_total']} ({b['cc_per_function']}/función) · tests/código {b['test_ratio']}")
    print(f"(sin nueva versión en {after.name}/ todavía: solo línea base)")
    return 0


# ---------------------------------------------------------------- exportar
def cmd_usage(a):
    root = Path(a.root).resolve()
    sm = _state(root)
    s = telemetry.summarize(root, sm.state, include_claude=a.claude)
    if a.json:
        _out(s, True); return 0
    md = "# Costo del ciclo: tiempo y tokens por fase\n\n" + telemetry.render_table(s) + "\n"
    if a.claude:
        md += f"\nTokens de Claude Code leídos de {s['claude_messages']} respuestas locales del proyecto.\n"
    else:
        md += "\nPara sumar los tokens de Claude Code: `encorelab usage --claude` (lee las transcripciones locales, nada sale de la máquina).\n"
    out = _output_dir(root); out.mkdir(parents=True, exist_ok=True)
    (out / "usage-report.md").write_text(md, encoding="utf-8")
    print(md)
    return 0


def cmd_security(a):
    from . import security
    root = Path(a.root).resolve()
    if a.action == "accept":
        if not a.id_pos or not a.note:
            print("✗ uso: encorelab security accept <id> --note \"por qué se acepta el riesgo\"", file=sys.stderr)
            return 2
        by = _who(root, a, "no aceptes el riesgo: corrige el hallazgo y vuelve a correr `encorelab security --target`. "
                           "Si no se puede corregir, aterriza con un handoff `blocked`.")
        if by is None:
            return 2
        try:
            security.accept(root, a.id_pos, a.note, by=by)
        except ValueError as e:
            print(f"✗ {e}", file=sys.stderr); return 2
        print(f"✓ riesgo {a.id_pos} aceptado y registrado en {ENCORE_DIR}/security-accepted.json")
        return 0
    rep = security.run(root, "target" if a.target else "legacy")
    if a.json:
        _out(rep, True); return 0 if rep["ok"] else 1
    c = rep["counts"]
    print(f"El Sereno · {'código nuevo' if a.target else 'legado'} ({rep['base']}): {rep['total']} hallazgos · "
          f"crítica {c['critica']} · alta {c['alta']} · media {c['media']} · baja {c['baja']}")
    for f in rep["findings"][:a.limit]:
        print(f"  [{f['severity']:<7}] {f['id']} {f['path']}:{f['line']} · {f['title']}" + (" (aceptado)" if f.get("accepted") else ""))
    if rep["total"] > a.limit:
        print(f"  … {rep['total'] - a.limit} más en {rep['markdown']}")
    print(f"→ {rep['markdown']}")
    if a.target:
        # sin preguntas (piloto o etapa) no se sugiere aceptar: esa salida es solo de la persona
        how = ("corrige y vuelve a correr `encorelab security --target`. Aceptar un riesgo es solo de la persona"
               if _state(root).status()["mode"] != "paso" else
               "corrige o acepta con `encorelab security accept <id> --note …`")
        print("RESULTADO: ✓ sin críticos ni altos abiertos" if rep["ok"] else
              f"RESULTADO: ✗ {rep['open_blocking']} crítico(s) o alto(s) abiertos: {how}")
        return 0 if rep["ok"] else 1
    print("Legado: solo alerta. Cada hallazgo debe quedar resuelto en la versión nueva (seguridad/legado.md).")
    return 0


def cmd_db(a):
    from . import db
    root = Path(a.root).resolve()
    if a.action == "accept":
        if not a.id_pos or not a.note:
            print("✗ uso: encorelab db accept <id> --note \"por qué se acepta\"", file=sys.stderr)
            return 2
        by = _who(root, a, "no lo aceptes: corrige el esquema y vuelve a correr `encorelab db --target`. "
                           "Si no se puede corregir, aterriza con un handoff `blocked`.")
        if by is None:
            return 2
        try:
            db.accept(root, a.id_pos, a.note, by=by)
        except ValueError as e:
            print(f"✗ {e}", file=sys.stderr); return 2
        print(f"✓ {a.id_pos} aceptado y registrado en {ENCORE_DIR}/db-accepted.json")
        return 0
    rep = db.run(root, "target" if a.target else "legacy")
    if a.json:
        _out(rep, True); return 0 if rep["ok"] else 1
    eng = ", ".join(f"{k} ({v['family']})" for k, v in rep["engines"].items()) or "ninguno detectado"
    c = rep["counts"]
    print(f"El Bodeguero · {'base nueva' if a.target else 'base actual'} ({rep['base']})")
    print(f"  Motores: {eng}")
    if rep["orms"]:
        print("  ORM y migraciones: " + ", ".join(rep["orms"]))
    print(f"  Tablas: {len(rep['tables'])} · " + (" · ".join(f"{k}: {len(v)}" for k, v in rep["objects"].items()) or "sin vistas ni triggers"))
    print(f"  Hallazgos: alta {c['alta']} · media {c['media']} · baja {c['baja']}")
    for f in [x for x in rep["findings"] if x["severity"] != "baja"][:a.limit]:
        print(f"    [{f['severity']:<5}] {f['id']} · {f['message']}" + (" (aceptado)" if f.get("accepted") else ""))
    # la primera línea de `requests` dice para quién es la lista y qué hacer con ella según el modo
    for i, r in enumerate(rep["requests"]):
        print(f"  {r}" if i == 0 else f"    {'·' if rep.get('autopilot') else '?'} {r}")
    for w in rep.get("warnings") or []:
        print(f"  ⚠ {w}")
    print(f"→ {rep['markdown']}")
    if a.target:
        # sin preguntas (piloto o etapa) no se sugiere aceptar: esa salida es solo de la persona
        how = ("corrige el esquema y vuelve a correr `encorelab db --target`. Aceptar un problema es solo de la persona"
               if rep.get("autopilot") else "corrige o acepta con `encorelab db accept <id> --note …`")
        print("RESULTADO: ✓ sin problemas altos abiertos" if rep["ok"] else
              f"RESULTADO: ✗ {rep['open_high']} problema(s) altos: {how}")
        return 0 if rep["ok"] else 1
    return 0


def cmd_hypothesis(a):
    from . import hypothesis as hy
    root = Path(a.root).resolve()
    try:
        if a.action == "add":
            # sin `--by` firma «piloto» si el piloto automático está encendido y no hay una persona en la terminal
            h = hy.add(root, a.si, a.entonces, a.metric, a.op, a.target, a.by, a.id_pos)
            goal = "la cierra una persona" if h["metric"] == "manual" else f"{h['op']} {h['target']}"
            print(f"✓ {h['id']} registrada · {h['metric']} {goal}")
            return 0
        if a.action == "close":
            if not a.id_pos:
                print("✗ uso: encorelab hypothesis close <H-001> --result confirmada|refutada|descartada --note \"…\"", file=sys.stderr)
                return 2
            who = _who(root, a, "una hipótesis manual no la cierra un agente: queda abierta para la persona. Solo si el "
                                "kernel ya intentó medir una y no puede, retírala con `--result descartada --by piloto`.")
            if who is None:
                return 2
            h = hy.close(root, a.id_pos, a.result, a.note, who)
            print(f"✓ {h['id']} cerrada como {h['status']}"
                  + (f" · retirada por el piloto: queda la decisión {h['decision']} para la persona" if h.get("decision") else ""))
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
        print("Sin hipótesis. Registra la primera: encorelab hypothesis add --si \"…\" --entonces \"…\" "
              "--metric quality.cc_per_function --op \"<=\" --target 2.5")
        print("(un objetivo relativo al legado, como --target -30%, solo sirve si `encorelab quality` ya midió una línea "
              "base distinta de cero)")
        return 0
    print("Hipótesis del ciclo (Método Encore, tiempo 2)")
    for h in items:
        goal = "manual" if h["metric"] == "manual" else f"{h['metric']} {h['op']} {h['target']}"
        print(f"  {hy.ICON.get(h['status'], '?')} {h['id']} [{h['status']}] si {h['si'][:60]} → {h['entonces'][:60]}")
        print(f"      {goal}" + (f" · {h['note']}" if h.get("note") else ""))
    if a.action == "check":
        print(f"→ {rep['markdown']}")
        if rep.get("for_person"):       # la misma regla que la compuerta de entrega en los modos sin preguntas
            print(f"Quedan para la persona, que las mide fuera del sistema; no frenan la entrega: {', '.join(rep['for_person'])}")
        if rep["open"]:
            print(f"RESULTADO: {len(rep['open'])} sin resolver ({', '.join(rep['open'])})")
            return 1
        print("RESULTADO: ✓ nada por resolver ahora (las refutadas también son aprendizaje)" if rep.get("for_person") else
              "RESULTADO: ✓ todas resueltas (las refutadas también son aprendizaje)")
    return 0


MODE_LABEL = {
    "paso": "paso a paso: por etapas; te pregunta solo lo decisivo, y lo demás lo decide y lo deja anotado",
    "etapa": "etapa autónoma: por etapas, sin preguntas; cada etapa corre sola, guarda las dudas y se detiene al cerrar",
    "piloto": "piloto automático: todas las etapas seguidas, sin preguntas; decide y deja cada decisión escrita",
}


def cmd_mode(a):
    root = Path(a.root).resolve()
    if not (root / ENCORE_DIR / "state.json").exists():
        from .agents.installer import enclosing_project
        outer = enclosing_project(root)
        if getattr(a, "json", False):    # quien pide JSON recibe JSON, también cuando no hay proyecto
            _out({"initialized": False, "inside": str(outer) if outer else None}, True)
            return 1
        if outer:                        # una subcarpeta de un proyecto ya preparado: el modo es el de ese proyecto
            print(f"Esta carpeta está dentro del proyecto {outer}, que ya tiene EncoreLab: el modo se ve y se cambia "
                  f"ahí (encorelab --root \"{outer}\" mode).")
            return 1
        # sin terminal, `encorelab init` a secas prepara el proyecto en paso a paso: se dice el comando completo
        print("Este proyecto aún no tiene EncoreLab. Empieza con: encorelab init --yes"
              + {"piloto": " --autopilot", "etapa": " --mode etapa"}.get(a.value, ""))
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
            print("✗ mientras dure la ruta a la medida manda la ruta: el modo del proyecto no se cambia ahora. Para "
                  "cambiar cómo se recorre la ruta: encorelab medida mode por-etapas | seguidas --by human", file=sys.stderr)
            return 1
        if a.json:
            _out({"autopilot": False, "mode": effective_mode(root, sm.state), "route_mode": r["mode"],
                  "project_mode": work_mode(sm.state)}, True)
            return 0
        print(f"Modo: manda la ruta a la medida. Cómo se recorre: {ROUTE_LABEL[r['mode']]}")
        print(f"El modo del proyecto ({MODE_LABEL[work_mode(sm.state)].partition(':')[0]}) vuelve cuando la ruta termine "
              "o se deje. Para cambiar cómo se recorre la ruta: encorelab medida mode por-etapas | seguidas --by human")
        return 0
    if a.value:
        now, want = work_mode(sm.state), a.value
        by = getattr(a, "by", None)
        if by and by != "human":
            print("✗ el modo solo lo cambia la persona (`--by human`).", file=sys.stderr)
            return 2
        leaves_pilot = now == "piloto" and want != "piloto"
        starts_asking = now == "etapa" and want == "paso"
        if by != "human" and ((leaves_pilot and (cycle_running(sm.state) or not person_at_terminal()))
                              or (starts_asking and not person_at_terminal())):
            # La misma regla de quién firma (`_who`): con el ciclo en curso, o sin una persona en la terminal, quien
            # corre el kernel es el agente, y salir del piloto lo decide la persona. Si no, bastaría con apagarlo
            # antes de empezar para firmar por ella lo que el piloto no puede.
            active = "el piloto automático está activo" if leaves_pilot else "la etapa autónoma está activa"
            print(f"✗ {active} y el modo solo lo cambia la persona. Si lo pide ella, repite el "
                  "comando con `--by human`. Si eres el agente, no lo cambies: decide, regístralo con "
                  "`encorelab decide add` y sigue.", file=sys.stderr)
            return 2
        if now != want or sm.notes:      # con un valor arreglado al cargar, se guarda ya corregido
            sm.set_mode(want)
            sm.event("mode", mode=want, autopilot=want == "piloto", **({"by": by} if by else {}))
            sm.save()
            from .decisions import _log
            _log(root, f"modo cambiado a {MODE_LABEL[want].partition(':')[0]}")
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
    print(f"Modo: {MODE_LABEL[mode]}")
    if mode != "paso":
        print("Decisiones para revisar: encorelab decide list · el modo lo cambia solo la persona "
              "(encorelab mode paso --by human)")
    return 0


def _when(d: dict) -> str:
    from .decisions import NEXT_ENCORE
    return " · se aplica en este ciclo, antes de seguir" if d.get("applied_cycle") else f" · se aplica en el siguiente encore ({NEXT_ENCORE})"


def _print_review(rep: dict) -> None:
    for d in rep["confirmed"]:
        print(f"✓ {d['id']} confirmada: {d['chosen'][:90]}")
    for d in rep["changed"]:
        print(f"✓ {d['id']} cambiada: {d['review']['value'][:90]}{_when(d)}")
    for did, why in rep["skipped"]:
        print(f"! {did} sin aplicar: {why}")


def _review_file(root: Path, a) -> int:
    """``encorelab decide review --from-file``: aplica lo que la persona respondió en el archivo de decisiones."""
    from . import decisions as dc
    who = _who(root, a, "no contestes por ella: solo se aplica lo que la persona escribió en el archivo.", own_work=True)
    if who is None:
        return 2
    where = dc.report_path(root).relative_to(root).as_posix()
    rep = dc.review_file(root, who)
    _print_review(rep)
    if not any(rep.values()):
        print(f"No hay respuestas nuevas en {where}. Escríbelas después de «Tu respuesta:» y guarda el archivo.")
    left = len(dc.pending_ids(root))
    print(f"Por responder: {left}" + (f" → {where}" if left else ""))
    return 0


def cmd_decide(a):
    from . import decisions as dc
    root = Path(a.root).resolve()
    try:
        if a.action == "add":
            d = dc.add(root, a.question, a.chosen, a.why, a.option or [], a.agent, a.impact or "medio", a.claim)
            print(f"✓ {d['id']} registrada ({d['agent']}, impacto {d['impact']}): {d['chosen'][:100]}")
            print(f"→ {dc.report_path(root).relative_to(root).as_posix()} · sigue sin esperar respuesta")
            return 0
        if a.action == "applied":
            for d in dc.mark_applied(root, a.id_pos or [], a.note, a.by or "piloto"):
                print(f"✓ {d['id']} aplicada: {d['review']['value'][:90]}")
            left = dc.summary(root)["to_apply_now"]
            print(f"Por aplicar en este ciclo: {', '.join(left) if left else 'ninguna'}")
            return 0
        if a.action == "review":
            ids = list(dict.fromkeys(a.id_pos or []))
            if a.from_file:
                if ids or a.ok or a.change or a.pending:
                    print("✗ `--from-file` va solo: aplica todas las respuestas escritas en el archivo.", file=sys.stderr)
                    return 2
                return _review_file(root, a)
            bulk = bool(a.ok and a.pending and not ids)          # todas las que faltan, opcionalmente de un impacto
            if (a.change and (len(ids) != 1 or a.ok)) or not (a.ok or a.change) or not (ids or bulk):
                print('✗ uso: encorelab decide review <D-001> --ok | --change "lo que corresponde" [--note "…"]\n'
                      "  varias a la vez: encorelab decide review <D-001> <D-002> --ok · todas las que faltan: "
                      "encorelab decide review --ok --pending [--impact bajo|medio|alto]\n"
                      "  lo que respondiste en el archivo: encorelab decide review --from-file\n"
                      "  dentro de un asistente o en piloto automático se agrega --by human: firma la persona.\n"
                      "  `--change` va con una sola decisión.", file=sys.stderr)
                return 2
            who = _who(root, a, "no revisa sus propias decisiones: la revisión es de la persona.", own_work=True)
            if who is None:
                return 2
            if bulk:
                done, left = dc.confirm_pending(root, [a.impact] if a.impact else None, a.note, who)
                if not done and not left:
                    print("Sin decisiones por revisar" + (f" de impacto {a.impact}" if a.impact else "") + ".")
                for did, why in sorted(left.items()):
                    print(f"! {did} queda fuera: {why}")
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
        print("Sin decisiones por revisar." if a.pending else "Sin decisiones cambiadas por aplicar." if a.to_apply else
              "Sin decisiones registradas. Lo que un agente resuelve sin preguntar se registra con: encorelab decide add "
              '--question "…" --chosen "…" --why "…"')
        return 0
    print("Decisiones que EncoreLab tomó sin preguntar")
    for d in items:
        print(f"  {dc.ICON.get(d.get('status'), '?')} {d['id']} [{dc.LABEL.get(d.get('status'), '?')}] "
              f"{d.get('phase') or '—'} · {d.get('agent') or '—'} · impacto {d.get('impact')}")
        print(f"      ¿{d['question'].strip('¿?')[:110]}? → {d['chosen'][:110]}")
        if d.get("status") == "cambiada":       # lo que indicó la persona es lo que hay que aplicar
            pend = " (por aplicar)" if d.get("id") in todo else ""
            print(f"      la persona indicó{pend}: {str((d.get('review') or {}).get('value') or '')[:200]}")
    print(f"→ {dc.report_path(root).relative_to(root).as_posix()}")
    if sm.get("answers"):
        print(f"Respondidas en el archivo y sin aplicar: {', '.join(sm['answers'])} · aplícalas con "
              "`encorelab decide review --from-file --by human`")
    if sm.get("unclear"):
        print(f"Respuestas del archivo que no dicen con claridad qué hacer: {', '.join(sm['unclear'])}")
    print(f"Por revisar: {len(sm['pending'])} · responde en ese archivo, o confirma con `encorelab decide review <id> --ok --by human` o cambia con `--change \"…\"`")
    if len(sm["pending"]) > 1:
        print("Varias a la vez: `encorelab decide review <id> <id> --ok --by human` · todas las de un impacto: "
              "`encorelab decide review --ok --pending --impact bajo --by human`")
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
            print(f"Esta carpeta está dentro del proyecto {outer}, que ya tiene EncoreLab: retoma el trabajo ahí "
                  f"(encorelab --root \"{outer}\" resume).")
            return 0
        print("Este proyecto aún no tiene EncoreLab. Empieza con: encorelab init --yes "
              "(agrega --autopilot para el piloto automático)")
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
        print("Este proyecto aún no tiene EncoreLab. Empieza con: encorelab init --yes "
              "(agrega --autopilot para el piloto automático)")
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
        stage = next((n for n in STAGES if n.lower() == a.stage.lower()), None)
        if stage is None:
            print(f"✗ no existe la etapa '{a.stage}'. Las etapas son: {', '.join(STAGES)}", file=sys.stderr)
            return 2
    if a.json:
        cyc = int(sm.state.get("cycle") or 1)
        data = {"cycle": cyc, "phase": sm.phase, "cards": [c for c in cards.load(root) if c.get("cycle") == cyc],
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
        detail = f" El detalle de la ruta: {assisted.readable_name(root)}." if copy.is_file() else ""
        print(f"Ruta a la medida · etapas hechas: {rs['done']} de {rs['total']}.{detail}")
    return 0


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
        print(f"✗ no existe la ruta '{a.route}'. Las rutas son: {', '.join(routes.ORDER)} · además: medida", file=sys.stderr)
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
        print(f"  Este proyecto lleva una ruta a la medida ({route_state(root)['status']}): encorelab medida")
    return 0


# Lo que `_who` le dice al agente cuando quiere firmar por la persona un acto de la ruta a la medida. Las claves son
# las de `assisted.ACTO`.
AGENT_WAY = {
    "accept": "no aceptes por ella: muéstrale la propuesta y espera su respuesta.",
    "redo": "no la rechaces por ella: pregúntale qué no le sirve.",
    "leave": "no dejes la ruta por ella: si una etapa no puede seguir, ciérrala con un handoff blocked.",
    "mode": "no lo cambies tú: decide, regístralo con encorelab decide add y sigue.",
    "modo": "no elijas por ella: hazle la pregunta.",
    "exito-final": "no respondas por ella: hazle la pregunta.",
    "objetivo": "no abras una ruta a la medida por tu cuenta: sigue con lo que tenías encargado.",
}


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
        raise assisted.Rejected("falta la firma: agrega --by human solo si lo pide o lo hace la persona. "
                                f"Si decide el agente, {AGENT_WAY[act]}", 2, {"said": True})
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
    from .export import export_claude_ai, export_plugin
    dest = Path(a.dest).resolve()
    if a.target == "plugin":
        p = export_plugin(dest)
    else:
        p = export_claude_ai(dest)
    print(f"→ {p}")
    return 0


# -------------------------------------------------------------------- parser
def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="encorelab", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--version", action="version", version=f"encorelab {__version__}")
    p.add_argument("--root", default=".", help="raíz del proyecto legado (default: .)")
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("init", help="Prepara esta carpeta como proyecto: estado, agentes y contexto",
                       description="Prepara la carpeta actual como proyecto EncoreLab: crea .encorelab/, instala los agentes y "
                                   "guarda el contexto. No se usa en tu carpeta de usuario ni dentro de otro proyecto ya "
                                   "preparado. Si el proyecto ya está preparado, lo que corresponde es `encorelab update`.")
    s.set_defaults(fn=cmd_init)
    s.add_argument("--project", default=""); s.add_argument("--user", default="")
    # sin valor por defecto: así se sabe si se pidieron, y `init --force` no pisa los que el proyecto ya tenía
    s.add_argument("--chat-language", default=None, help="idioma en que el asistente te habla (proyecto nuevo: es)")
    s.add_argument("--doc-language", default=None, help="idioma de los documentos (proyecto nuevo: es)")
    s.add_argument("--doc-level", default=None, choices=["esencial", "completo", "detallado"],
                   help="cuánto detalle llevan los documentos (proyecto nuevo: esencial con --bare, completo sin él)")
    s.add_argument("--output", default=DEFAULT_OUTPUT)
    s.add_argument("--force", action="store_true",
                   help="proyecto ya preparado: reinstala agentes y contexto; el ciclo (fase, eventos, modo) no se reinicia")
    s.add_argument("--nested", action="store_true",
                   help="preparar un proyecto aparte dentro de otro que ya tiene EncoreLab (monorepo)")
    s.add_argument("--bare", action="store_true", help="solo crear .encorelab/ (sin asistente ni agentes)")
    s.add_argument("--yes", action="store_true", help="asistente sin preguntas, con los valores de los argumentos")
    s.add_argument("--primary", choices=["claude", "codex", "gemini"]); s.add_argument("--secondary", choices=["claude", "codex", "gemini", "none", "auto"], help="auto: el segundo modelo instalado, si hay")
    s.add_argument("--level", choices=["ligero", "completo", "detallado"])
    s.add_argument("--mode", choices=["paso", "etapa", "piloto"],
                   help="cómo trabajar: paso (por etapas, pregunta solo lo decisivo) · etapa (por etapas, sin preguntas: guarda "
                        "las dudas y las respondes en el archivo) · piloto (todas las etapas seguidas, sin preguntas)")
    s.add_argument("--autopilot", action="store_true", help="lo mismo que --mode piloto")
    s.add_argument("--system", default=""); s.add_argument("--company", default=""); s.add_argument("--industry", default="")
    s.add_argument("--country", default=""); s.add_argument("--objective", default="")
    s.add_argument("--no-hook", action="store_true"); s.add_argument("--extended", action="store_true")
    s.add_argument("--route", choices=["nuevo", "mejora", "forge", "evoluciona", "rebuild", "shift"],
                   help="desde dónde partes: idea→nuevo, idea→mejora, sistema→forge|evoluciona|rebuild")
    s.add_argument("--idea", default="", help="rutas nuevo y mejora: qué se quiere construir o cambiar")

    s = sub.add_parser("facts"); s.set_defaults(fn=cmd_facts)
    s.add_argument("--exclude", action="append"); s.add_argument("--no-imports", action="store_true")

    s = sub.add_parser("slice"); s.set_defaults(fn=cmd_slice)
    s.add_argument("module", nargs="?"); s.add_argument("--max-files", type=int, default=400)

    s = sub.add_parser("claims"); s.set_defaults(fn=cmd_claims)
    s.add_argument("action", choices=["list", "add", "answer", "lint"])
    s.add_argument("id_pos", nargs="?", help="id de la claim (para answer)")
    s.add_argument("--agent"); s.add_argument("--unit"); s.add_argument("--kind", default="other")
    s.add_argument("--statement", default=""); s.add_argument("--confidence", default=None, type=normalize_confidence,
                   help="add: confianza (default inferred) · list: filtro · answer: nueva confianza")
    s.add_argument("--evidence", action="append", help="path:inicio-fin (repetible)")
    s.add_argument("--evidence-kind", default="code"); s.add_argument("--phase"); s.add_argument("--question")
    s.add_argument("--blocking", action="store_true"); s.add_argument("--tag", action="append"); s.add_argument("--id")
    s.add_argument("--stamp", action="store_true"); s.add_argument("--note")
    s.add_argument("--by", default=None, help="answer: quién responde (human por defecto; obligatorio en los modos sin preguntas)")
    s.add_argument("--json", action="store_true")

    s = sub.add_parser("verify"); s.set_defaults(fn=cmd_verify)
    s.add_argument("--stamp", action="store_true"); s.add_argument("--apply", action="store_true")
    s.add_argument("--strict", action="store_true"); s.add_argument("--json", action="store_true")

    s = sub.add_parser("metrics"); s.set_defaults(fn=cmd_metrics); s.add_argument("--json", action="store_true")
    s = sub.add_parser("render"); s.set_defaults(fn=cmd_render)

    s = sub.add_parser("parity", help="Paridad legado ↔ nueva versión: los mismos escenarios en los dos lados",
                       description="Corre los escenarios de parity.json en el legado y en la nueva versión y compara las "
                                   "salidas. Deja el informe en .encorelab/parity-report.json. Con --side corre un solo "
                                   "lado: sirve para depurar, pero un informe parcial no abre la puerta de la fase. "
                                   "Códigos de salida: 0 en verde, 1 en rojo, 2 si parity.json no se puede leer.")
    s.set_defaults(fn=cmd_parity)
    s.add_argument("--file", help=f"default: <output>/{PARITY_FILE}")
    s.add_argument("--side", action="append", help="legacy, target… (repetible; default: todos)")
    s.add_argument("--json", action="store_true")

    s = sub.add_parser("handoff"); s.set_defaults(fn=cmd_handoff)
    s.add_argument("action", choices=["validate"]); s.add_argument("file")

    s = sub.add_parser("state", help="Estado del ciclo: ver, avanzar de fase, guardar avances",
                       description="show: fase, ruta y modo · advance: pasa a la fase siguiente si las puertas lo permiten "
                                   "(--handoff adjunta el handoff del agente) · checkpoint <agente> k=v: guarda el avance "
                                   "de un agente · specs: cómo se organizan las specs · set-next <carpeta>: carpeta de la "
                                   "nueva versión · set campo=valor: datos del proyecto. El archivo .encorelab/state.json "
                                   "no se edita a mano: se cambia con estos comandos.")
    s.set_defaults(fn=cmd_state)
    s.add_argument("action", choices=["show", "advance", "checkpoint", "specs", "set-next", "set"],
                   help="set-next <carpeta>: carpeta de la nueva versión · set campo=valor: project, user_name, "
                        "chat_language, doc_language, answer_mode")
    s.add_argument("agent", nargs="?"); s.add_argument("kv", nargs="*")
    s.add_argument("--handoff"); s.add_argument("--force", action="store_true")
    s.add_argument("--granularity", choices=["module", "use-case", "endpoint", "hybrid", "feature", "custom"],
                   help="specs: cómo se organizan las specs (sin valor, muestra la actual)")
    s.add_argument("--folder", action="append", help="specs: carpeta propia (repetible, solo con custom)")

    s = sub.add_parser("agents"); s.set_defaults(fn=cmd_agents)
    s.add_argument("action", choices=["list", "doctor", "install", "uninstall", "status", "show"])
    s.add_argument("name", nargs="?", help="show: nombre del agente (p. ej. encore-dba)")
    s.add_argument("--path", action="store_true", help="show: solo la ruta del SKILL.md")
    s.add_argument("--agents-root", default=str(AGENTS_ROOT)); s.add_argument("--engine", action="append")
    s.add_argument("--buckets", default="core,extended,vendored"); s.add_argument("--only", action="append")
    s.add_argument("--project", default=""); s.add_argument("--user", default=""); s.add_argument("--output", default=DEFAULT_OUTPUT)
    s.add_argument("--claude-hook", action="store_true",
                   help="install: registra el bloqueo de Claude Code en .claude/settings.json (si ese archivo no existe)")

    s = sub.add_parser("brief", help="Acto 0: brief del preflight"); s.set_defaults(fn=cmd_brief)
    s.add_argument("action", choices=["template", "validate", "show"]); s.add_argument("--force", action="store_true")

    s = sub.add_parser("review", help="Los Fiscales: revisión dual con dos LLM"); s.set_defaults(fn=cmd_review)
    s.add_argument("action", choices=["pack", "prompt", "run", "record", "reconcile", "decide", "delivery"])
    s.add_argument("proposal", nargs="?"); s.add_argument("decision", nargs="?", choices=["accept", "reject"])
    s.add_argument("--sample", type=int); s.add_argument("--unit"); s.add_argument("--seed", type=int, default=7)
    s.add_argument("--role", default="critic", choices=["critic", "optimizer"])
    s.add_argument("--engine", help="claude | codex | gemini (run)"); s.add_argument("--reviewer", help="nombre del fiscal (record)")
    s.add_argument("--file", help="record: archivo con el JSON del fiscal (default stdin)")
    s.add_argument("--out", help="prompt: escribirlo en este archivo (ej. .encorelab/review/prompt-critic.txt)")
    s.add_argument("--timeout", type=int, default=900); s.add_argument("--apply", action="store_true")
    s.add_argument("--by", default=None, help="decide: quién decide la propuesta (human | piloto); obligatorio en los modos sin preguntas")
    s.add_argument("--note", default="", help="decide: por qué se acepta o rechaza")

    s = sub.add_parser("odd", help="EncoreBuild: documentos de feature ODD"); s.set_defaults(fn=cmd_odd)
    s.add_argument("action", choices=["new", "check"]); s.add_argument("name", nargs="?", default="feature")
    s.add_argument("--objective"); s.add_argument("--tdd", action="store_true"); s.add_argument("--runner")
    s.add_argument("--json", action="store_true")

    s = sub.add_parser("loop", help="Encore: nuevo ciclo de mejora continua"); s.set_defaults(fn=cmd_loop)
    s.add_argument("action", choices=["status", "new"]); s.add_argument("--reason")

    s = sub.add_parser("quality", help="Calidad antes vs. después"); s.set_defaults(fn=cmd_quality)
    s.add_argument("--before"); s.add_argument("--after"); s.add_argument("--json", action="store_true")

    s = sub.add_parser("usage", help="Costo: tiempo y tokens por fase, agente y fiscal"); s.set_defaults(fn=cmd_usage)
    s.add_argument("--claude", action="store_true", help="sumar tokens reales de las sesiones locales de Claude Code"); s.add_argument("--json", action="store_true")

    s = sub.add_parser("security", help="El Sereno: escaneo de seguridad sin IA"); s.set_defaults(fn=cmd_security)
    s.add_argument("action", nargs="?", choices=["scan", "accept"], default="scan"); s.add_argument("id_pos", nargs="?")
    s.add_argument("--target", action="store_true", help="revisar el código nuevo (next_folder) en vez del legado")
    s.add_argument("--note", default=""); s.add_argument("--limit", type=int, default=15); s.add_argument("--json", action="store_true")
    s.add_argument("--by", default=None, help="accept: quién acepta el riesgo; solo vale human (obligatorio en los modos sin preguntas)")

    s = sub.add_parser("db", help="El Bodeguero: la base de datos sin conectarse a ella"); s.set_defaults(fn=cmd_db)
    s.add_argument("action", nargs="?", choices=["scan", "accept"], default="scan"); s.add_argument("id_pos", nargs="?")
    s.add_argument("--target", action="store_true", help="revisar el esquema de la versión nueva (next_folder)")
    s.add_argument("--note", default=""); s.add_argument("--limit", type=int, default=12); s.add_argument("--json", action="store_true")
    s.add_argument("--by", default=None, help="accept: quién acepta el problema; solo vale human (obligatorio en los modos sin preguntas)")

    s = sub.add_parser("hypothesis", help="Método Encore: hipótesis con métrica que el kernel verifica"); s.set_defaults(fn=cmd_hypothesis)
    s.add_argument("action", nargs="?", choices=["list", "add", "check", "close"], default="list"); s.add_argument("id_pos", nargs="?")
    s.add_argument("--si", default="", help="qué haremos"); s.add_argument("--entonces", default="", help="qué esperamos que pase")
    s.add_argument("--metric", default="manual", help="quality.cc_per_function, parity.ratio, security.open_blocking, db.open_high o manual")
    s.add_argument("--op", default="<=", help="<=, >=, <, > o =="); s.add_argument("--target", default=None, help="número, o %% relativo al legado (-30%%)")
    s.add_argument("--result", default="", help="al cerrar: confirmada, refutada o descartada"); s.add_argument("--note", default="")
    s.add_argument("--by", default=None); s.add_argument("--json", action="store_true")

    s = sub.add_parser("resume", help="Dónde quedó el trabajo y qué comando correr ahora"); s.set_defaults(fn=cmd_resume)
    s.add_argument("--json", action="store_true")

    s = sub.add_parser("recap", help="Vuelve a mostrar las tarjetas de resumen: la última fase, una etapa o el ciclo",
                       description="Las tarjetas que `encorelab state advance` muestra al cerrar cada fase, cada etapa y el "
                                   "ciclo. Sin opciones, la última. Quedan también en <output>/memoria/resumen-etapas.md.")
    s.set_defaults(fn=cmd_recap)
    s.add_argument("--stage", nargs="?", const="", default=None, metavar="ETAPA",
                   help="la tarjeta de una etapa (sin nombre, la última que tuvo fases): Preflight, Idea, Forja, Giro, Oficio u Obra")
    s.add_argument("--cycle", action="store_true", help="el ciclo completo: una fila por etapa, también a mitad de camino")
    s.add_argument("--json", action="store_true")

    s = sub.add_parser("rutas", aliases=["routes"], help="Las rutas recomendadas: qué etapas y comandos según lo que quieres lograr",
                       description="Sin argumento, los seis escenarios con su camino por etapas y lo que se puede hacer "
                                   "después del ciclo. Con una ruta, su detalle: etapas, comandos, fases, quién trabaja, el "
                                   "modo que conviene y lo que sigue. Dentro de un proyecto marca la ruta que lleva.")
    s.set_defaults(fn=cmd_rutas)
    s.add_argument("route", nargs="?", metavar="RUTA",
                   help="nuevo, mejora, forge, evoluciona, rebuild o shift; medida explica la ruta a la medida")
    s.add_argument("--json", action="store_true")

    s = sub.add_parser("medida", help="ruta a la medida: entrevista, propuesta y etapas con los agentes justos")
    s.set_defaults(fn=cmd_medida)
    s.add_argument("action", nargs="?", default="status",
                   choices=["next", "answer", "propose", "check", "accept", "redo", "start", "close", "mode", "leave", "status"])
    s.add_argument("args", nargs="*", help="answer: <id> <valor> · mode: por-etapas | seguidas")
    s.add_argument("--deduced", action="store_true", help="answer: la respuesta la dedujo el agente de lo que dijo la persona")
    s.add_argument("--stages", help="propose, check: secuencia de agentes separada por comas")
    s.add_argument("--handoff", help="close, check: archivo del handoff de la etapa")
    s.add_argument("--reason", help="redo, leave: motivo, con las palabras de la persona")
    s.add_argument("--units", help="start: carpetas de la parte, separadas por comas")
    s.add_argument("--by", default=None,
                   help="accept, redo, leave, mode, answer modo, answer exito-final: quién firma; solo vale human")
    s.add_argument("--json", action="store_true")
    s.add_argument("--agents-root", default=str(AGENTS_ROOT))

    s = sub.add_parser("mode", help="Ver o cambiar cómo trabajas: paso a paso, etapa autónoma o piloto automático",
                       description="Sin valor, muestra el modo. `paso`: por etapas; pregunta solo lo decisivo, y lo demás lo "
                                   "decide y lo anota. `etapa`: por etapas, sin preguntas; cada etapa corre sola, guarda las "
                                   "dudas y se detiene al cerrar. `piloto`: todas las etapas seguidas, sin preguntas. Volver "
                                   "a un modo que pregunta lo decide la persona: `encorelab mode paso --by human`.")
    s.set_defaults(fn=cmd_mode)
    s.add_argument("value", nargs="?", choices=["paso", "etapa", "piloto"]); s.add_argument("--json", action="store_true")
    s.add_argument("--by", default=None, help="quién cambia el modo: volver a un modo que pregunta exige --by human")

    s = sub.add_parser("decide", help="Decisiones tomadas sin preguntar, para que la persona las revise y responda",
                       description="add: el agente registra una decisión que tomó sin preguntar (pregunta, opciones, la "
                                   "elegida y por qué sirve al objetivo del brief). list: las decisiones, con --pending "
                                   "solo las que faltan por revisar. review: la persona confirma (--ok) o corrige "
                                   "(--change) una o varias, o aplica de una vez lo que respondió en el archivo (--from-file); "
                                   "cuando la corre un agente exige --by human. applied: el agente deja constancia de que "
                                   "aplicó lo que la persona cambió (--note, qué corrigió). Todo queda en "
                                   "<carpeta de salida>/memoria/decisiones-piloto.md.")
    s.set_defaults(fn=cmd_decide)
    s.add_argument("action", nargs="?", choices=["list", "add", "review", "applied"], default="list")
    s.add_argument("id_pos", nargs="*", help="review y applied: una o varias decisiones (D-001 D-002)")
    s.add_argument("--question", default="", help="lo que el agente habría preguntado a la persona")
    s.add_argument("--option", action="append", help="opción considerada (repetible)")
    s.add_argument("--chosen", default="", help="la opción elegida")
    s.add_argument("--why", default="", help="por qué es la que mejor sirve al objetivo del brief")
    s.add_argument("--impact", default=None, choices=["alto", "medio", "bajo"],
                   help="add: impacto de la decisión (medio si no se indica) · review --ok --pending: solo las de ese impacto")
    s.add_argument("--agent", default=None, help="agente que decide (por defecto, el de la fase actual)")
    s.add_argument("--claim", default=None, help="cacho (🔴) que esta decisión resuelve por supuesto: pasa a 🟡")
    s.add_argument("--ok", action="store_true", help="review: la persona confirma la decisión")
    s.add_argument("--change", default="", help="review: la persona indica lo que corresponde")
    s.add_argument("--note", default=""); s.add_argument("--by", default=None)
    s.add_argument("--pending", action="store_true",
                   help="list: solo las que faltan por revisar · review --ok: confirma todas las que faltan")
    s.add_argument("--from-file", action="store_true",
                   help="review: aplica lo que la persona escribió en «Tu respuesta» de decisiones-piloto.md")
    s.add_argument("--to-apply", action="store_true", help="list: solo las que la persona cambió y aún no se aplican")
    s.add_argument("--json", action="store_true")

    s = sub.add_parser("export", help="Empaquetar para Claude Code (plugin) o claude.ai/API (skill zip)"); s.set_defaults(fn=cmd_export)
    s.add_argument("target", choices=["plugin", "claude-ai"]); s.add_argument("--dest", default="dist")

    s = sub.add_parser("doctor", help="Diagnóstico: tu computador, los agentes y el proyecto",
                       description="Diagnóstico: tu computador, los comandos de usuario, los agentes y el proyecto de esta carpeta. "
                                   "Marca con ✗ lo que hay que arreglar (y termina con código 1) y con ! lo que conviene saber.")
    s.set_defaults(fn=cmd_doctor)
    s.add_argument("--agents-root", default=str(AGENTS_ROOT)); s.add_argument("--json", action="store_true")

    s = sub.add_parser("setup", help="Una vez por computador: /encorelab disponible en todos tus proyectos",
                       description="Una vez por computador: copia /encorelab, /encoreauto y /encoreidea a tus carpetas de skills "
                                   "(~/.claude/skills y ~/.agents/skills) para que estén disponibles en todos tus proyectos. "
                                   "No toca una carpeta que no instaló EncoreLab o que modificaste, salvo con --force. "
                                   "Termina con código 1 si algo no quedó instalado.")
    s.set_defaults(fn=cmd_setup)
    s.add_argument("--engine", action="append", choices=["claude", "agents", "claude-code", "codex", "gemini", "gemini-cli", "antigravity"],
                   help="limitar a un asistente (por defecto, todos): claude = Claude Code · agents = Codex, Gemini CLI y Antigravity")
    s.add_argument("--status", action="store_true", help="ver qué hay instalado a nivel de usuario")
    s.add_argument("--uninstall", action="store_true", help="quitar los comandos de usuario (solo lo que EncoreLab instaló)")
    s.add_argument("--force", action="store_true",
                   help="reemplazar también lo que modificaste o no instaló EncoreLab; antes guarda una copia en ~/.encorelab/respaldos/")
    s.add_argument("--agents-root", default=str(AGENTS_ROOT)); s.add_argument("--json", action="store_true")

    s = sub.add_parser("upgrade", help="Revisa si hay una versión nueva del programa y la instala",
                       description="Consulta en PyPI la última versión publicada y, si es más nueva, la instala con el mismo "
                                   "programa que instaló EncoreLab (pipx o uv). Actualiza el programa, una vez por computador; "
                                   "los agentes de cada proyecto los pone al día `encorelab update`.")
    s.set_defaults(fn=cmd_upgrade)
    s.add_argument("--check", action="store_true", help="solo revisa si hay una versión nueva, sin instalar nada")
    s.add_argument("--json", action="store_true")

    s = sub.add_parser("update", help="Pone al día los agentes, el hook y las reglas de este proyecto",
                       description="Pone al día este proyecto después de actualizar el kernel: renueva los agentes, el bloqueo "
                                   "de Claude Code y las reglas que EncoreLab instaló, y agrega los agentes nuevos. Lo que "
                                   "modificaste se conserva y se informa. El estado del ciclo, la memoria y tus documentos no cambian.")
    s.set_defaults(fn=cmd_update)
    s.add_argument("--agents-root", default=str(AGENTS_ROOT)); s.add_argument("--json", action="store_true")
    s.add_argument("--downgrade", action="store_true",
                   help="el proyecto es de un kernel más nuevo: dejarlo igual en la versión de este kernel")
    g = s.add_mutually_exclusive_group()
    g.add_argument("--claude-hook", action="store_true",
                   help="volver a crear el bloqueo de Claude Code si falta .claude/settings.json")
    g.add_argument("--no-claude-hook", action="store_true",
                   help="dejar anotado que este proyecto no usa el bloqueo de Claude Code (no borra nada)")

    s = sub.add_parser("hook", help="Uso interno: lo llaman los hooks de los asistentes"); s.set_defaults(fn=cmd_hook)
    # sin `choices`: un nombre desconocido (de un kernel más nuevo) no es un error, termina en silencio
    s.add_argument("name", nargs="?", default="policy", help="policy (escrituras y preguntas) o stop (fin del turno)")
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


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else list(argv)
    _utf8_streams()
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
    if a.fn not in (cmd_hook, cmd_setup):          # tras actualizar el paquete, los comandos de usuario se renuevan solos
        from . import global_setup
        for line in global_setup.refresh_notice(global_setup.refresh_if_stale(AGENTS_ROOT)):
            print(line, file=sys.stderr)   # «actualizados» solo si algo se renovó; lo que no se pudo, se dice aparte
    from .state.machine import DamagedState
    try:
        return int(a.fn(a) or 0)
    except KeyboardInterrupt:
        print("\nCancelado.", file=sys.stderr)
        return 130
    except (FileNotFoundError, DamagedState) as e:
        print(f"✗ {e}", file=sys.stderr)
        return 1
    except BrokenPipeError:
        return 0


if __name__ == "__main__":
    sys.exit(main())
