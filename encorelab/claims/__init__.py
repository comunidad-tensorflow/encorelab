"""Claims: afirmaciones sobre el sistema legado con evidencia verificable.

Una claim es la unidad mínima de conocimiento extraído. El emoji 🟢/🟡/🔴 de
las specs Markdown es solo una *vista*; la fuente de verdad es ``claims.jsonl``
y la confianza de cada claim la valida el kernel contra el código real.
"""
from .model import CONFIDENCE, KINDS, Claim, Evidence, new_claim_id
from .store import ClaimStore, CLAIMS_DIR
from .verify import verify_claims, stamp_evidence
from .metrics import compute_metrics

__all__ = ["CONFIDENCE", "KINDS", "Claim", "Evidence", "new_claim_id", "ClaimStore", "CLAIMS_DIR",
           "verify_claims", "stamp_evidence", "compute_metrics"]
