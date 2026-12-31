"""Almacén de claims en JSON Lines: ``<output>/claims/<agente>.jsonl``.

Un archivo por agente emisor evita conflictos de escritura y hace auditable
en qué fase nació cada afirmación (la idea del paper: "an incorrect claim can be
traced to the stage in which it was introduced").
"""
from __future__ import annotations

import json
import os
from pathlib import Path

from ..brief import portable_name, safe_name
from .model import Claim, new_claim_id
from ..idioma import texto

CLAIMS_DIR = "claims"


def _dump(claim: Claim) -> str:
    """Una claim en una sola línea física.

    ``json.dumps(ensure_ascii=False)`` deja sin escapar U+0085, U+2028 y U+2029, que muchos lectores de JSONL (y las
    versiones anteriores de este almacén) toman por saltos de línea. Se escriben como ``\\uXXXX``: es el mismo JSON.
    """
    line = json.dumps(claim.to_dict(), ensure_ascii=False)
    return line.replace("\x85", "\\u0085").replace("\u2028", "\\u2028").replace("\u2029", "\\u2029") + "\n"


class ClaimStore:
    def __init__(self, output_dir: str | os.PathLike):
        self.dir = Path(output_dir) / CLAIMS_DIR

    def files(self) -> list[Path]:
        if not self.dir.exists():
            return []
        return sorted(p for p in self.dir.glob("*.jsonl") if p.is_file())

    def path(self, agent: str) -> Path:
        """Archivo de claims de un agente: ``<agente>.jsonl``.

        Un nombre que Windows no puede crear o que saldría de la carpeta (``aux``, ``a:b``, ``../x``) se guarda con
        un nombre seguro, salvo que el archivo ya exista escrito así (almacenes de versiones anteriores).
        """
        name = f"{agent}.jsonl"
        if not portable_name(agent):
            try:
                listed = name in os.listdir(self.dir)
            except OSError:
                listed = False
            if not listed:
                name = f"{safe_name(agent)}.jsonl"
        return self.dir / name

    def load(self, agent: str | None = None) -> list[Claim]:
        claims: list[Claim] = []
        files = [self.path(agent)] if agent else self.files()
        for f in files:
            if not f.exists():
                continue
            # Una claim por línea física y solo «\n» separa: splitlines() también corta en U+0085, U+2028 y U+2029,
            # que pueden venir dentro del texto de una claim. utf-8-sig: tolera el BOM de un archivo editado a mano.
            for n, line in enumerate(f.read_text(encoding="utf-8-sig").split("\n"), 1):
                line = line.strip()
                if not line:
                    continue
                try:
                    claims.append(Claim.from_dict(json.loads(line)))
                except (json.JSONDecodeError, KeyError) as e:
                    raise ValueError(texto("claims_store.claimstore.load.linea_invalida", name=f.name, n=n, e=e)) from e
        return claims

    def load_all(self) -> list[Claim]:
        return self.load()

    def save(self, agent: str, claims: list[Claim]) -> Path:
        self.dir.mkdir(parents=True, exist_ok=True)
        path = self.path(agent)
        path.write_text("".join(_dump(c) for c in claims), encoding="utf-8")
        return path

    def append(self, agent: str, claim: Claim) -> Path:
        self.dir.mkdir(parents=True, exist_ok=True)
        path = self.path(agent)
        with path.open("a", encoding="utf-8") as fh:
            fh.write(_dump(claim))
        return path

    def next_seq(self, unit: str) -> int:
        prefix = new_claim_id(unit, 0).rsplit("-", 1)[0] + "-"     # el prefijo que llevan los ids: pagos:v2 → C-pagos-v2-
        seqs = [int(c.id.rsplit("-", 1)[1]) for c in self.load_all() if c.id.startswith(prefix)]
        return (max(seqs) + 1) if seqs else 1

    def by_unit(self) -> dict[str, list[Claim]]:
        out: dict[str, list[Claim]] = {}
        for c in self.load_all():
            out.setdefault(c.unit, []).append(c)
        return out

    def duplicate_ids(self) -> list[str]:
        seen, dups = set(), []
        for c in self.load_all():
            if c.id in seen:
                dups.append(c.id)
            seen.add(c.id)
        return dups
