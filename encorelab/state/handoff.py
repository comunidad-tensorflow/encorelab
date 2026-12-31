"""Handoff: el paquete estructurado con el que un agente entrega su trabajo.

Formato JSON (``<output>/handoffs/<NNN>-<agente>.json``). Campos mínimos:

{
  "schema": "encorelab.handoff/1",
  "agent": "encore-scout",
  "phase": "reconocimiento",
  "status": "completed" | "partial" | "blocked",
  "summary": "qué se hizo, en 2-5 líneas",
  "artifacts": ["_encore_sdd/inventory.md", ...],       # deben existir en disco
  "claims_file": "_encore_sdd/claims/encore-scout.jsonl",   # opcional
  "claims_added": 12,                                    # opcional
  "verification": {"command": "encorelab verify", "result": "passed|failed|n/a", "evidence": "..."},
  "open_questions": ["..."],
  "risks": ["..."],
  "unresolved": ["..."],
  "run": ["cd _encore_next", "npm install", "npm start"],   # opcional, en la entrega: cómo se ejecuta el producto
  "next": {"agent": "encore-archaeologist", "reason": "..."}
}

Reglas: ``completed`` exige verification.result == passed (o n/a con motivo) y
cero ``unresolved``; cada artefacto declarado debe existir; ``blocked`` exige
al menos una ``open_questions`` o ``risks``.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
from ..idioma import texto

HANDOFF_STATUS = ("completed", "partial", "blocked")
REQUIRED = ("agent", "phase", "status", "summary", "artifacts", "next")


def load_handoff(path: str | os.PathLike) -> dict:
    """Lee un handoff. ``ValueError`` (con el nombre del archivo) si no es JSON válido o no es un objeto."""
    p = Path(path)
    try:
        data = json.loads(p.read_bytes())               # en bytes: json reconoce UTF-8 (con o sin marca), UTF-16 y UTF-32
    except ValueError as e:                             # JSON mal formado o bytes que no son texto
        raise ValueError(texto("state_handoff.load_handoff.no_es_json_valido", p=p, e=e)) from None
    if not isinstance(data, dict):
        raise ValueError(texto("state_handoff.load_handoff.el_handoff_debe_ser_un", p=p))
    return data


def validate_handoff(root: str | os.PathLike, h: dict) -> list[str]:
    root = Path(root)
    errs: list[str] = []
    for k in REQUIRED:
        if k not in h:
            errs.append(texto("state_handoff.validate_handoff.falta_campo_obligatorio", k=k))
    if errs:
        return errs
    if h.get("schema") not in (None, "encorelab.handoff/1"):
        errs.append(texto("state_handoff.validate_handoff.schema_no_soportado", schema=h.get('schema')))
    if not isinstance(h["status"], str) or h["status"] not in HANDOFF_STATUS:
        errs.append(texto("state_handoff.validate_handoff.status_invalido_use",
              status=h['status'], handoff_status=', '.join(HANDOFF_STATUS)))
    summary = str(h.get("summary", "")).strip()
    if len(summary) < 20 or summary.lower() in ("done", "finished", "ok", "completed", "listo", "hecho"):
        errs.append(texto("state_handoff.validate_handoff.summary_insuficiente_diga_que_se"))
    if not isinstance(h["artifacts"], list):
        errs.append(texto("state_handoff.validate_handoff.artifacts_debe_ser_una_lista"))
    else:
        for a in h["artifacts"]:
            if not isinstance(a, str) or not a.strip():           # un número o un objeto no es una ruta
                errs.append(texto("state_handoff.validate_handoff.artifacts_debe_ser_una_lista_2",
                      dumps=json.dumps(a, ensure_ascii=False)))
            elif not os.path.exists(root / a):          # también con un texto más largo que un nombre de archivo
                errs.append(texto("state_handoff.validate_handoff.artefacto_declarado_no_existe", a=a))
        if h["status"] == "completed" and not h["artifacts"]:
            errs.append(texto("state_handoff.validate_handoff.completed_sin_artefactos_nada_que"))
    cf = h.get("claims_file")
    if cf and not isinstance(cf, str):
        errs.append(texto("state_handoff.validate_handoff.claims_file_debe_ser_una"))
    elif cf and not os.path.exists(root / cf):
        errs.append(texto("state_handoff.validate_handoff.claims_file_no_existe", cf=cf))
    ver = h.get("verification") or {}
    if not isinstance(ver, dict):
        errs.append(texto("state_handoff.validate_handoff.verification_debe_ser_un_objeto"))
        ver = {}
    result = str(ver.get("result", "")).lower()
    if h["status"] == "completed":
        if result == "passed":
            pass
        elif result == "n/a":
            if not ver.get("evidence"):
                errs.append(texto("state_handoff.validate_handoff.verification_n_a_requiere_evidence"))
        else:
            errs.append(texto("state_handoff.validate_handoff.completed_exige_verification_result"))
        if h.get("unresolved"):
            errs.append(texto("state_handoff.validate_handoff.completed_con_unresolved_no_vacio"))
    if h["status"] == "blocked" and not (h.get("open_questions") or h.get("risks")):
        errs.append(texto("state_handoff.validate_handoff.blocked_sin_open_questions_ni"))
    run = h.get("run")
    if run is not None and not (isinstance(run, str) or (isinstance(run, list) and all(isinstance(x, str) for x in run))):
        errs.append(texto("state_handoff.validate_handoff.run_debe_ser_un_texto"))
    nxt = h.get("next") or {}
    if not isinstance(nxt, dict) or not nxt.get("agent"):
        errs.append(texto("state_handoff.validate_handoff.next_agent_es_obligatorio_o"))
    return errs


def next_handoff_name(output_dir: str | os.PathLike, agent: str) -> Path:
    d = Path(output_dir) / "handoffs"
    d.mkdir(parents=True, exist_ok=True)
    n = len(list(d.glob("*.json"))) + 1
    return d / f"{n:03d}-{agent}.json"
