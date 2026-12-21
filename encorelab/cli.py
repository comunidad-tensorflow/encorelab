"""CLI de EncoreLab.

  encorelab init        Asistente de instalación: proyecto, empresa, modelos, nivel y modo (--bare: solo .encorelab/)
  encorelab facts       Extrae hechos deterministas → .encorelab/facts.json + inventory.md
  encorelab slice       Recorte de facts para un módulo (contexto acotado para un agente)
  encorelab claims      add | list | answer | lint
  encorelab verify      Verifica evidencia de las claims (--stamp sella hashes, --apply reclasifica)
  encorelab metrics     Métricas del protocolo de evaluación → metrics.json + confidence-report.md
  encorelab render      Markdown desde claims (units/, questions.md, traceability/)
  encorelab parity      Escenarios de paridad legado ↔ reimplementación (migración entre lenguajes)
  encorelab handoff     validate <archivo>
  encorelab state       show | advance [--handoff f] [--force] | checkpoint <agente> [k=v…]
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
  encorelab mode        paso | piloto                   (ver o cambiar el modo: paso a paso o piloto automático)
  encorelab decide      add | list | review             (piloto automático: decisiones tomadas sin preguntar, para revisar)
  encorelab setup       Una vez por equipo: deja /encorelab disponible en todos tus proyectos (Claude Code, Codex, Gemini)
  encorelab update      Pone al día los agentes, el hook y las reglas de este proyecto con la versión instalada del kernel
  encorelab export      plugin | claude-ai              (Claude Code plugin · skill para claude.ai/API)
  encorelab doctor      Diagnóstico: tu equipo (sistema, Python, PATH, modelos), los agentes y el proyecto
"""
from __future__ import annotations

import argparse
import json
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
    if "\\" in path and not (root / path).exists():
        path = path.replace("\\", "/")
    if Path(path).is_absolute():
        path = _rel(root, path)
    return path, ls, le


def cmd_init(a):
    root = Path(a.root).resolve()
    if not a.bare:       # sin terminal interactiva (un agente, CI, Git Bash) el asistente usa los valores por defecto
        from .setup_wizard import run_wizard
        return run_wizard(root, a)
    sm = StateMachine(root)
    if (root / ENCORE_DIR / "state.json").exists() and not a.force:
        print(f"{ENCORE_DIR}/state.json ya existe (usa --force para recrear)")
        return 1
    sm.state = StateMachine.fresh(project=a.project or root.name, user=a.user, chat_language=a.chat_language,
                                  doc_language=a.doc_language, output_folder=a.output, doc_level=a.doc_level)
    sm.save()
    cfg = root / ENCORE_DIR / "config.json"
    if not cfg.exists():
        cfg.write_text(json.dumps({"version": 1, "allowLegacyEdits": False, "allowedPaths": []}, indent=2) + "\n", encoding="utf-8")
    print(f"Creado {ENCORE_DIR}/ en {root}")
    return 0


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
        changed = 0
        for agent_file in store.files():
            agent = agent_file.stem
            cs = store.load(agent)
            for c in cs:
                if c.id == a.id:
                    c.reclassify(a.confidence, a.note or "respuesta humana", by=a.by)
                    if a.by == "human" and a.confidence != "gap":
                        c.status = "validated"
                    if a.note:  # solo la respuesta de una persona cuenta como evidencia de usuario
                        c.evidence.append(Evidence(path="questions.md", kind="user" if a.by == "human" else "external", note=a.note))
                    if a.by == "human":
                        from .memory import record_answer
                        record_answer(root, _state(root).state, c.id, c.question or c.statement,
                                      a.note or "respuesta humana", a.confidence, a.by)
                    changed += 1
            if changed:
                store.save(agent, cs)
                break
        print("reclasificada" if changed else f"no encontrada: {a.id}")
        return 0 if changed else 1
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


def _who(root: Path, a, agent_way: str) -> str | None:
    """Quién firma un acto que por defecto es de la persona (``--by``).

    En piloto automático, quien corre el kernel sin terminal suele ser un agente: ahí no se asume «human». La persona
    en su terminal no necesita el flag; un agente tiene que decir quién es, y si dice ``human`` está hablando por ella.
    Devuelve ``None`` (y explica por qué) cuando no se puede asumir.
    """
    if getattr(a, "by", None):
        return a.by
    try:
        autopilot = bool(json.loads((root / ENCORE_DIR / "state.json").read_text(encoding="utf-8")).get("autopilot"))
    except (OSError, ValueError, AttributeError):
        autopilot = False
    try:
        at_terminal = bool(sys.stdin and sys.stdin.isatty())
    except (OSError, ValueError):
        at_terminal = False
    if autopilot and not at_terminal:
        print("✗ en piloto automático indica quién firma: `--by human` solo si lo pide o lo hace la persona. "
              f"Si decide el agente, {agent_way}", file=sys.stderr)
        return None
    return "human"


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


def cmd_handoff(a):
    root = Path(a.root).resolve()
    h = load_handoff(a.file)
    errs = validate_handoff(root, h)
    for e in errs:
        print("✗", e)
    print("✓ handoff válido" if not errs else f"✗ {len(errs)} problema(s)")
    return 1 if errs else 0


def cmd_state(a):
    root = Path(a.root).resolve()
    sm = _state(root)
    if a.action == "show":
        _out(sm.status(), True)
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
        h = load_handoff(a.handoff) if a.handoff else None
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
        return 0
    return 2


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
        for e in errs:
            print("✗", e)
        print(f"{len(reg.agents)} agentes · " + ("✓ invariantes íntegras" if not errs else f"✗ {len(errs)} violación(es)"))
        return 1 if errs else 0
    root = Path(a.root).resolve()
    if a.action == "show":
        name = getattr(a, "name", None)
        spec = reg.agents.get(name or "")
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
        engines = a.engine or ["claude-code"]
        bad = [e for e in engines if e not in ENGINES]
        if bad:
            print(f"engines desconocidos: {bad}. Válidos: {', '.join(ENGINES)}", file=sys.stderr)
            return 2
        res = install(root, a.agents_root, engines, buckets=tuple(a.buckets.split(",")), project=a.project,
                      user=a.user, output_folder=a.output, only=a.only, claude_hook=a.claude_hook)
        for n in res.get("notes", []):
            print("•", n)
        print(f"instalados {res['agents']} agentes para {', '.join(engines)} · {len(res['created'])} archivos creados · {len(res['skipped'])} omitidos (preexistentes)")
        return 0
    if a.action == "status":
        _out(manifest_status(root), True)
        return 0
    if a.action == "uninstall":
        res = uninstall(root)
        print(f"eliminados {len(res['removed'])} · conservados (modificados por usted) {len(res['kept'])}")
        return 0
    return 2


def _environment() -> dict:
    """Lo que hay en este equipo: sirve para diagnosticar una instalación en Mac, Windows o Linux."""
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
    env = _environment()
    if getattr(a, "json", False):
        reg = Registry(a.agents_root)
        _out({"environment": env, "agents": len(reg.agents), "invariants": reg.doctor()}, True)
        return 0
    name = {"Darwin": "macOS", "Windows": "Windows", "Linux": "Linux"}.get(env["system"], env["system"])
    print(f"Equipo: {name} {env['release']} ({env['machine']}) · Python {env['python']}"
          + ("" if env["python_ok"] else " ✗ se necesita 3.9 o superior"))
    print(f"  encorelab {env['encorelab']} · " + (f"comando en {env['command']}" if env["command"] else
          "! el comando `encorelab` no está en el PATH de esta terminal (abre una nueva o corre `pipx ensurepath`)"))
    t = env["tools"]
    found = [f"{lbl} ✓" for lbl, b in (("Claude Code", "claude"), ("Codex", "codex"), ("Gemini CLI", "gemini"), ("Antigravity", "agy")) if t[b]]
    print("  Asistentes: " + (" · ".join(found) if found else "ninguno encontrado en el PATH (instala Claude Code, Codex o Gemini CLI)"))
    st = env["setup"]
    if st["installed"]:
        dirs = " · ".join(r["dir"] for r in st["targets"])
        print(f"  Comandos de usuario (encorelab setup): ✓ versión {st['version']} en {dirs}")
    else:
        print("  Comandos de usuario (encorelab setup): no instalados. Con `encorelab setup` /encorelab queda disponible "
              "en todos tus proyectos")
    rc = cmd_agents(argparse.Namespace(action="doctor", agents_root=a.agents_root, root=a.root))
    root = Path(a.root).resolve()
    if (root / ENCORE_DIR / "state.json").exists():
        sm = _state(root)
        st = sm.state
        probs = []
        if st.get("schema") not in ("encorelab.state/2", "encorelab.state/3"):
            probs.append("state.json con schema desconocido")
        if st.get("phase") not in ORDER:
            probs.append(f"fase desconocida {st.get('phase')}")
        ms = manifest_status(root)
        if ms.get("installed") and ms.get("version") != __version__:
            probs.append(f"versión instalada {ms.get('version')} ≠ paquete {__version__}: corre `encorelab update`")
        sp = root / ".claude" / "settings.json"
        hook_txt = sp.read_text(encoding="utf-8", errors="replace") if sp.is_file() else ""
        if "encorelab hook policy" in hook_txt and not env["command"]:
            print("! el bloqueo de Claude Code llama al comando `encorelab` y no está en el PATH de esta terminal: "
                  "abre Claude Code desde una terminal donde `encorelab --version` responda")
        if "check_policy.py" in hook_txt and "AskUserQuestion" not in hook_txt:
            print("! el bloqueo de este proyecto es de una versión anterior (no frena las preguntas del piloto "
                  "automático): corre `encorelab update`")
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
        if a.json:
            _out(st, True); return 0
        if not st["installed"]:
            print("Comandos de usuario: no instalados. Corre `encorelab setup` (una sola vez por equipo).")
            return 1
        print(f"Comandos de usuario: versión {st['version']}" + ("" if st["current"] else f" (el kernel es {__version__})"))
        for r in st["targets"]:
            extra = "".join(f" · {n} {lbl}" for n, lbl in ((r["modified"], "modificado(s)"), (r["missing"], "faltante(s)")) if n)
            print(f"  {r['label']}: {', '.join(r['skills']) or '—'} en {r['dir']}{extra}")
        return 0
    if a.uninstall:
        res = gs.uninstall()
        if a.json:
            _out(res, True); return 0
        if not res["installed"]:
            print("No había comandos de usuario instalados.")
            return 0
        print(f"Quitados {len(res['removed'])} archivos · conservados (los modificaste tú) {len(res['kept'])}.")
        print("Los proyectos ya preparados con `encorelab init` siguen funcionando igual.")
        return 0
    alias = {"claude-code": "claude", "codex": "agents", "gemini": "agents", "gemini-cli": "agents", "antigravity": "agents"}
    try:
        res = gs.install(a.agents_root, [alias.get(e, e) for e in (a.engine or [])] or None)
    except (ValueError, FileNotFoundError) as e:
        print(f"✗ {e}", file=sys.stderr)
        return 2
    if a.json:
        _out(res, True); return 0
    print(f"EncoreLab {res['version']} · comandos disponibles en todos tus proyectos")
    for r in res["targets"]:
        what = "instalados" if r["installed"] else ("actualizados" if r["updated"] else "ya estaban al día")
        mark = "✓" if r["detected"] else "·"
        print(f"  {mark} {r['label']}: {what} en {r['dir']}" + ("" if r["detected"] else " (aún no lo veo instalado; quedará listo cuando lo instales)"))
        print(f"      se usan así: {r['use']}")
        if r["kept"]:
            print(f"      ! no se tocó {', '.join(r['kept'])}: ya existía y no es de EncoreLab, o lo modificaste tú")
    print("Listo. Abre tu asistente en la carpeta de cualquier proyecto y escribe /encorelab (paso a paso) o /encoreauto")
    print("(piloto automático). La primera vez en cada proyecto, EncoreLab lo prepara solo: crea .encorelab/ e instala")
    print("ahí sus agentes, sin tocar tu código. Para quitarlos: encorelab setup --uninstall")
    return 0


def cmd_update(a):
    root = Path(a.root).resolve()
    res = update_project(root, a.agents_root)
    if a.json:
        _out(res, True); return 0 if res.get("installed") else 1
    if not res.get("installed"):
        print("Este proyecto aún no tiene EncoreLab. Empieza con: encorelab init")
        return 1
    same = res.get("from") == res["to"]
    print(f"EncoreLab {res['to']}" + ("" if same or not res.get("from") else f" (antes {res['from']})")
          + f" · {len(res['updated'])} actualizados · {len(res['created'])} archivos nuevos · {len(res['kept'])} conservados")
    for k in res["kept"]:
        print(f"  = {k}: lo modificaste tú o no lo instaló EncoreLab; no se toca")
    for n in res.get("notes", []):
        print("•", n)
    print("El estado del ciclo, la memoria y tus documentos no cambian.")
    return 0


def cmd_hook(a):
    """Punto de entrada de los hooks de los asistentes: lee el evento por stdin y responde por stdout."""
    from .hooks import check_policy
    check_policy.main()
    return 0


# ---------------------------------------------------------------- brief (Acto 0)
def cmd_brief(a):
    from .brief import TEMPLATE, validate_brief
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
    try:
        n = sm.new_cycle(a.reason or "")
    except GateError as e:
        print("✗", "; ".join(e.reasons))
        return 1
    sm.save()
    print(f"✓ encore: ciclo {n} abierto en preflight (claims y specs se conservan; `encorelab verify` mostrará lo que cambió)")
    return 0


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
        try:
            security.accept(root, a.id_pos, a.note)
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
        print("RESULTADO: ✓ sin críticos ni altos abiertos" if rep["ok"] else
              f"RESULTADO: ✗ {rep['open_blocking']} crítico(s) o alto(s) abiertos: corrija o acepte con `encorelab security accept <id> --note …`")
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
        try:
            db.accept(root, a.id_pos, a.note)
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
    for r in rep["requests"]:
        print(f"  {'·' if rep.get('autopilot') else '?'} {r}")
    for w in rep.get("warnings") or []:
        print(f"  ⚠ {w}")
    print(f"→ {rep['markdown']}")
    if a.target:
        print("RESULTADO: ✓ sin problemas altos abiertos" if rep["ok"] else
              f"RESULTADO: ✗ {rep['open_high']} problema(s) altos: corrija o acepte con `encorelab db accept <id> --note …`")
        return 0 if rep["ok"] else 1
    return 0


def cmd_hypothesis(a):
    from . import hypothesis as hy
    root = Path(a.root).resolve()
    try:
        if a.action == "add":
            h = hy.add(root, a.si, a.entonces, a.metric, a.op, a.target, a.by or "human", a.id_pos)
            goal = "la cierra una persona" if h["metric"] == "manual" else f"{h['op']} {h['target']}"
            print(f"✓ {h['id']} registrada · {h['metric']} {goal}")
            return 0
        if a.action == "close":
            if not a.id_pos:
                print("✗ uso: encorelab hypothesis close <H-001> --result confirmada|refutada|descartada --note \"…\"", file=sys.stderr)
                return 2
            who = _who(root, a, "una hipótesis manual no la cierra un agente: queda abierta para la persona.")
            if who is None:
                return 2
            h = hy.close(root, a.id_pos, a.result, a.note, who)
            print(f"✓ {h['id']} cerrada como {h['status']}")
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
        print("Sin hipótesis. Registra la primera: encorelab hypothesis add --si \"…\" --entonces \"…\" --metric quality.cc_per_function --op \"<=\" --target -30%")
        return 0
    print("Hipótesis del ciclo (Método Encore, tiempo 2)")
    for h in items:
        goal = "manual" if h["metric"] == "manual" else f"{h['metric']} {h['op']} {h['target']}"
        print(f"  {hy.ICON.get(h['status'], '?')} {h['id']} [{h['status']}] si {h['si'][:60]} → {h['entonces'][:60]}")
        print(f"      {goal}" + (f" · {h['note']}" if h.get("note") else ""))
    if a.action == "check":
        print(f"→ {rep['markdown']}")
        if rep["open"]:
            print(f"RESULTADO: {len(rep['open'])} sin resolver ({', '.join(rep['open'])})")
            return 1
        print("RESULTADO: ✓ todas resueltas (las refutadas también son aprendizaje)")
    return 0


def cmd_mode(a):
    root = Path(a.root).resolve()
    if not (root / ENCORE_DIR / "state.json").exists():
        print("Este proyecto aún no tiene EncoreLab. Empieza con: encorelab init")
        return 1
    sm = _state(root)
    label = {True: "piloto automático: EncoreLab decide, deja cada decisión escrita y sigue sin preguntar",
             False: "paso a paso: un acto a la vez y pregunta lo que necesita"}
    if a.value:
        want = a.value == "piloto"
        if bool(sm.state.get("autopilot")) != want:
            sm.state["autopilot"] = want
            sm.event("mode", autopilot=want)
            sm.save()
            sp = root / ENCORE_DIR / "setup.json"
            try:
                setup = json.loads(sp.read_text(encoding="utf-8"))
                setup["autopilot"] = want
                sp.write_text(json.dumps(setup, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            except (OSError, ValueError):
                pass
            from .decisions import _log
            _log(root, f"modo cambiado a {'piloto automático' if want else 'paso a paso'}")
    on = bool(sm.state.get("autopilot"))
    if a.json:
        _out({"autopilot": on, "mode": "piloto" if on else "paso"}, True)
        return 0
    print(f"Modo: {label[on]}")
    if on:
        print("Decisiones para revisar: encorelab decide list · volver a paso a paso: encorelab mode paso")
    return 0


def cmd_decide(a):
    from . import decisions as dc
    root = Path(a.root).resolve()
    try:
        if a.action == "add":
            d = dc.add(root, a.question, a.chosen, a.why, a.option or [], a.agent, a.impact, a.claim)
            print(f"✓ {d['id']} registrada ({d['agent']}, impacto {d['impact']}): {d['chosen'][:100]}")
            print(f"→ {dc.report_path(root).relative_to(root).as_posix()} · sigue sin preguntar")
            return 0
        if a.action == "review":
            if not a.id_pos or not (a.ok or a.change):
                print('✗ uso: encorelab decide review <D-001> --ok | --change "lo que corresponde" [--note "…"]', file=sys.stderr)
                return 2
            who = _who(root, a, "no revisa sus propias decisiones: la revisión es de la persona.")
            if who is None:
                return 2
            d = dc.review(root, a.id_pos, "change" if a.change else "ok", a.change or "", a.note, who)
            print(f"✓ {d['id']} {dc.LABEL[d['status']]}"
                  + (" · se aplica en el siguiente encore (/encoreloop)" if d["status"] == "cambiada" else ""))
            return 0
    except ValueError as e:
        print(f"✗ {e}", file=sys.stderr)
        return 2
    items = dc.load(root)
    if a.pending:
        items = [d for d in items if d.get("status") == "pendiente"]
    if a.to_apply:
        todo = set(dc.summary(root)["to_apply"])
        items = [d for d in items if d.get("id") in todo]
    if a.json:
        _out({"decisions": items, **dc.summary(root)}, True)
        return 0
    if not items:
        print("Sin decisiones por revisar." if a.pending else "Sin decisiones cambiadas por aplicar." if a.to_apply else
              "Sin decisiones del piloto. En piloto automático cada una se registra con: encorelab decide add "
              '--question "…" --chosen "…" --why "…"')
        return 0
    print("Decisiones del piloto automático (lo que EncoreLab decidió en vez de preguntar)")
    for d in items:
        print(f"  {dc.ICON.get(d.get('status'), '?')} {d['id']} [{dc.LABEL.get(d.get('status'), '?')}] "
              f"{d.get('phase') or '—'} · {d.get('agent') or '—'} · impacto {d.get('impact')}")
        print(f"      ¿{d['question'].strip('¿?')[:110]}? → {d['chosen'][:110]}")
        if d.get("status") == "cambiada":       # lo que indicó la persona es lo que hay que aplicar
            pend = "" if d.get("applied_cycle") else " (por aplicar)"
            print(f"      la persona indicó{pend}: {str((d.get('review') or {}).get('value') or '')[:200]}")
    sm = dc.summary(root)
    print(f"→ {dc.report_path(root).relative_to(root).as_posix()}")
    print(f"Por revisar: {len(sm['pending'])} · confirma con `encorelab decide review <id> --ok` o cambia con `--change \"…\"`")
    return 0


def cmd_resume(a):
    from .memory import render_resume, resume_view
    root = Path(a.root).resolve()
    if not (root / ENCORE_DIR / "state.json").exists():
        print("Este proyecto aún no tiene EncoreLab. Empieza con: encorelab init")
        return 0
    v = resume_view(_state(root))
    if a.json:
        _out(v, True); return 0
    print(render_resume(v))
    return 0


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

    s = sub.add_parser("init"); s.set_defaults(fn=cmd_init)
    s.add_argument("--project", default=""); s.add_argument("--user", default="")
    s.add_argument("--chat-language", default="es"); s.add_argument("--doc-language", default="es")
    s.add_argument("--doc-level", default="esencial", choices=["esencial", "completo", "detallado"])
    s.add_argument("--output", default=DEFAULT_OUTPUT); s.add_argument("--force", action="store_true")
    s.add_argument("--bare", action="store_true", help="solo crear .encorelab/ (sin asistente ni agentes)")
    s.add_argument("--yes", action="store_true", help="asistente sin preguntas, con los valores de los argumentos")
    s.add_argument("--primary", choices=["claude", "codex", "gemini"]); s.add_argument("--secondary", choices=["claude", "codex", "gemini", "none", "auto"], help="auto: el segundo modelo instalado, si hay")
    s.add_argument("--level", choices=["ligero", "completo", "detallado"]); s.add_argument("--autopilot", action="store_true")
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
    s.add_argument("--by", default=None, help="answer: quién responde (human por defecto; obligatorio en piloto automático)")
    s.add_argument("--json", action="store_true")

    s = sub.add_parser("verify"); s.set_defaults(fn=cmd_verify)
    s.add_argument("--stamp", action="store_true"); s.add_argument("--apply", action="store_true")
    s.add_argument("--strict", action="store_true"); s.add_argument("--json", action="store_true")

    s = sub.add_parser("metrics"); s.set_defaults(fn=cmd_metrics); s.add_argument("--json", action="store_true")
    s = sub.add_parser("render"); s.set_defaults(fn=cmd_render)

    s = sub.add_parser("parity"); s.set_defaults(fn=cmd_parity)
    s.add_argument("--file", help=f"default: <output>/{PARITY_FILE}")
    s.add_argument("--side", action="append", help="legacy, target… (repetible; default: todos)")
    s.add_argument("--json", action="store_true")

    s = sub.add_parser("handoff"); s.set_defaults(fn=cmd_handoff)
    s.add_argument("action", choices=["validate"]); s.add_argument("file")

    s = sub.add_parser("state"); s.set_defaults(fn=cmd_state)
    s.add_argument("action", choices=["show", "advance", "checkpoint", "specs"])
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
    s.add_argument("--claude-hook", action="store_true", help="activa el hook PreToolUse en .claude/settings.json (si no existe)")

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
    s.add_argument("--by", default=None, help="decide: quién decide la propuesta (human | piloto); obligatorio en piloto automático")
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

    s = sub.add_parser("db", help="El Bodeguero: la base de datos sin conectarse a ella"); s.set_defaults(fn=cmd_db)
    s.add_argument("action", nargs="?", choices=["scan", "accept"], default="scan"); s.add_argument("id_pos", nargs="?")
    s.add_argument("--target", action="store_true", help="revisar el esquema de la versión nueva (next_folder)")
    s.add_argument("--note", default=""); s.add_argument("--limit", type=int, default=12); s.add_argument("--json", action="store_true")

    s = sub.add_parser("hypothesis", help="Método Encore: hipótesis con métrica que el kernel verifica"); s.set_defaults(fn=cmd_hypothesis)
    s.add_argument("action", nargs="?", choices=["list", "add", "check", "close"], default="list"); s.add_argument("id_pos", nargs="?")
    s.add_argument("--si", default="", help="qué haremos"); s.add_argument("--entonces", default="", help="qué esperamos que pase")
    s.add_argument("--metric", default="manual", help="quality.cc_per_function, parity.ratio, security.open_blocking, db.open_high o manual")
    s.add_argument("--op", default="<=", help="<=, >=, <, > o =="); s.add_argument("--target", default=None, help="número, o %% relativo al legado (-30%%)")
    s.add_argument("--result", default="", help="al cerrar: confirmada, refutada o descartada"); s.add_argument("--note", default="")
    s.add_argument("--by", default=None); s.add_argument("--json", action="store_true")

    s = sub.add_parser("resume", help="Dónde quedó el trabajo y qué comando correr ahora"); s.set_defaults(fn=cmd_resume)
    s.add_argument("--json", action="store_true")

    s = sub.add_parser("mode", help="Ver o cambiar el modo: paso a paso o piloto automático"); s.set_defaults(fn=cmd_mode)
    s.add_argument("value", nargs="?", choices=["paso", "piloto"]); s.add_argument("--json", action="store_true")

    s = sub.add_parser("decide", help="Piloto automático: decisiones tomadas sin preguntar, para que la persona las revise")
    s.set_defaults(fn=cmd_decide)
    s.add_argument("action", nargs="?", choices=["list", "add", "review"], default="list"); s.add_argument("id_pos", nargs="?")
    s.add_argument("--question", default="", help="lo que el agente habría preguntado a la persona")
    s.add_argument("--option", action="append", help="opción considerada (repetible)")
    s.add_argument("--chosen", default="", help="la opción elegida")
    s.add_argument("--why", default="", help="por qué es la que mejor sirve al objetivo del brief")
    s.add_argument("--impact", default="medio", choices=["alto", "medio", "bajo"])
    s.add_argument("--agent", default=None, help="agente que decide (por defecto, el de la fase actual)")
    s.add_argument("--claim", default=None, help="cacho (🔴) que esta decisión resuelve por supuesto: pasa a 🟡")
    s.add_argument("--ok", action="store_true", help="review: la persona confirma la decisión")
    s.add_argument("--change", default="", help="review: la persona indica lo que corresponde")
    s.add_argument("--note", default=""); s.add_argument("--by", default=None)
    s.add_argument("--pending", action="store_true", help="list: solo las que faltan por revisar")
    s.add_argument("--to-apply", action="store_true", help="list: solo las que la persona cambió y aún no se aplican")
    s.add_argument("--json", action="store_true")

    s = sub.add_parser("export", help="Empaquetar para Claude Code (plugin) o claude.ai/API (skill zip)"); s.set_defaults(fn=cmd_export)
    s.add_argument("target", choices=["plugin", "claude-ai"]); s.add_argument("--dest", default="dist")

    s = sub.add_parser("doctor", help="Diagnóstico: tu equipo, los agentes y el proyecto"); s.set_defaults(fn=cmd_doctor)
    s.add_argument("--agents-root", default=str(AGENTS_ROOT)); s.add_argument("--json", action="store_true")

    s = sub.add_parser("setup", help="Una vez por equipo: /encorelab disponible en todos tus proyectos"); s.set_defaults(fn=cmd_setup)
    s.add_argument("--engine", action="append", choices=["claude", "agents", "claude-code", "codex", "gemini", "gemini-cli", "antigravity"],
                   help="limitar a un asistente (por defecto, todos): claude = Claude Code · agents = Codex, Gemini CLI y Antigravity")
    s.add_argument("--status", action="store_true", help="ver qué hay instalado a nivel de usuario")
    s.add_argument("--uninstall", action="store_true", help="quitar los comandos de usuario (solo lo que EncoreLab instaló)")
    s.add_argument("--agents-root", default=str(AGENTS_ROOT)); s.add_argument("--json", action="store_true")

    s = sub.add_parser("update", help="Pone al día los agentes, el hook y las reglas de este proyecto"); s.set_defaults(fn=cmd_update)
    s.add_argument("--agents-root", default=str(AGENTS_ROOT)); s.add_argument("--json", action="store_true")

    s = sub.add_parser("hook", help="Uso interno: lo llaman los hooks de los asistentes"); s.set_defaults(fn=cmd_hook)
    s.add_argument("name", nargs="?", default="policy", choices=["policy"])
    return p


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
    argv = fixed
    if not argv:
        from .setup_wizard import UI, menu, use_color
        menu(UI(use_color()))
        return 0
    p = build_parser()
    a = p.parse_args(argv)
    if a.fn not in (cmd_hook, cmd_setup):          # tras actualizar el paquete, los comandos de usuario se renuevan solos
        from . import global_setup
        if global_setup.refresh_if_stale(AGENTS_ROOT):
            print(f"encorelab: comandos de usuario actualizados a la versión {__version__}", file=sys.stderr)
    try:
        return int(a.fn(a) or 0)
    except FileNotFoundError as e:
        print(f"✗ {e}", file=sys.stderr)
        return 1
    except BrokenPipeError:
        return 0


if __name__ == "__main__":
    sys.exit(main())
