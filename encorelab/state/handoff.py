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

HANDOFF_STATUS = ("completed", "partial", "blocked")
REQUIRED = ("agent", "phase", "status", "summary", "artifacts", "next")


def load_handoff(path: str | os.PathLike) -> dict:
    """Lee un handoff. ``ValueError`` (con el nombre del archivo) si no es JSON válido o no es un objeto."""
    p = Path(path)
    try:
        data = json.loads(p.read_bytes())               # en bytes: json reconoce UTF-8 (con o sin marca), UTF-16 y UTF-32
    except ValueError as e:                             # JSON mal formado o bytes que no son texto
        raise ValueError(f"{p} no es JSON válido: {e}") from None
    if not isinstance(data, dict):
        raise ValueError(f"{p}: el handoff debe ser un objeto JSON")
    return data


def validate_handoff(root: str | os.PathLike, h: dict) -> list[str]:
    root = Path(root)
    errs: list[str] = []
    for k in REQUIRED:
        if k not in h:
            errs.append(f"falta campo obligatorio '{k}'")
    if errs:
        return errs
    if h.get("schema") not in (None, "encorelab.handoff/1"):
        errs.append(f"schema no soportado: {h.get('schema')}")
    if not isinstance(h["status"], str) or h["status"] not in HANDOFF_STATUS:
        errs.append(f"status inválido '{h['status']}' (use {', '.join(HANDOFF_STATUS)})")
    summary = str(h.get("summary", "")).strip()
    if len(summary) < 20 or summary.lower() in ("done", "finished", "ok", "completed", "listo", "hecho"):
        errs.append("summary insuficiente: diga qué se hizo y por qué, no 'done'")
    if not isinstance(h["artifacts"], list):
        errs.append("artifacts debe ser una lista de rutas")
    else:
        for a in h["artifacts"]:
            if not isinstance(a, str) or not a.strip():           # un número o un objeto no es una ruta
                errs.append(f"artifacts debe ser una lista de rutas (texto) y trae {json.dumps(a, ensure_ascii=False)}")
            elif not os.path.exists(root / a):          # también con un texto más largo que un nombre de archivo
                errs.append(f"artefacto declarado no existe: {a}")
        if h["status"] == "completed" and not h["artifacts"]:
            errs.append("completed sin artefactos: nada que entregar")
    cf = h.get("claims_file")
    if cf and not isinstance(cf, str):
        errs.append("claims_file debe ser una ruta (texto)")
    elif cf and not os.path.exists(root / cf):
        errs.append(f"claims_file no existe: {cf}")
    ver = h.get("verification") or {}
    if not isinstance(ver, dict):
        errs.append('verification debe ser un objeto, por ejemplo {"result": "passed"}')
        ver = {}
    result = str(ver.get("result", "")).lower()
    if h["status"] == "completed":
        if result == "passed":
            pass
        elif result == "n/a":
            if not ver.get("evidence"):
                errs.append("verification n/a requiere 'evidence' explicando por qué no aplica")
        else:
            errs.append("completed exige verification.result == passed (o n/a con motivo)")
        if h.get("unresolved"):
            errs.append("completed con 'unresolved' no vacío: use status partial")
    if h["status"] == "blocked" and not (h.get("open_questions") or h.get("risks")):
        errs.append("blocked sin open_questions ni risks")
    run = h.get("run")
    if run is not None and not (isinstance(run, str) or (isinstance(run, list) and all(isinstance(x, str) for x in run))):
        errs.append("run debe ser un texto o una lista de textos: los comandos para ejecutar el producto")
    nxt = h.get("next") or {}
    if not isinstance(nxt, dict) or not nxt.get("agent"):
        errs.append("next.agent es obligatorio (o 'human' / 'none')")
    return errs


def next_handoff_name(output_dir: str | os.PathLike, agent: str) -> Path:
    d = Path(output_dir) / "handoffs"
    d.mkdir(parents=True, exist_ok=True)
    n = len(list(d.glob("*.json"))) + 1
    return d / f"{n:03d}-{agent}.json"
