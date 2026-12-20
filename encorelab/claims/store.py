"""Almacén de claims en JSON Lines: ``<output>/claims/<agente>.jsonl``.

Un archivo por agente emisor evita conflictos de escritura y hace auditable
en qué fase nació cada afirmación (la idea del paper: "an incorrect claim can be
traced to the stage in which it was introduced").
"""
from __future__ import annotations

import json
import os
from pathlib import Path

from .model import Claim

CLAIMS_DIR = "claims"


class ClaimStore:
    def __init__(self, output_dir: str | os.PathLike):
        self.dir = Path(output_dir) / CLAIMS_DIR

    def files(self) -> list[Path]:
        if not self.dir.exists():
            return []
        return sorted(p for p in self.dir.glob("*.jsonl") if p.is_file())

    def load(self, agent: str | None = None) -> list[Claim]:
        claims: list[Claim] = []
        files = [self.dir / f"{agent}.jsonl"] if agent else self.files()
        for f in files:
            if not f.exists():
                continue
            for n, line in enumerate(f.read_text(encoding="utf-8").splitlines(), 1):
                line = line.strip()
                if not line:
                    continue
                try:
                    claims.append(Claim.from_dict(json.loads(line)))
                except (json.JSONDecodeError, KeyError) as e:
                    raise ValueError(f"{f.name}:{n}: línea inválida ({e})") from e
        return claims

    def load_all(self) -> list[Claim]:
        return self.load()

    def save(self, agent: str, claims: list[Claim]) -> Path:
        self.dir.mkdir(parents=True, exist_ok=True)
        path = self.dir / f"{agent}.jsonl"
        path.write_text("".join(json.dumps(c.to_dict(), ensure_ascii=False) + "\n" for c in claims), encoding="utf-8")
        return path

    def append(self, agent: str, claim: Claim) -> Path:
        self.dir.mkdir(parents=True, exist_ok=True)
        path = self.dir / f"{agent}.jsonl"
        with path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(claim.to_dict(), ensure_ascii=False) + "\n")
        return path

    def next_seq(self, unit: str) -> int:
        prefix = f"C-{unit}-"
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
