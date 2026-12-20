"""Paridad de comportamiento entre el sistema legado y su reimplementación.

Es el puente entre especificación y código nuevo (los "53 escenarios Gherkin" del
caso ATM del paper), pero ejecutable: cada escenario se envía como JSON por stdin a
cada lado (legado y destino), la salida JSON se compara con lo esperado y entre lados,
y cada escenario declara qué claims cubre. Así una migración se puede auditar claim
por claim: "C-pricing-007 está cubierta por P-006, que pasa en JS y en Python".
"""
from .runner import PARITY_FILE, load_parity, run_parity, render_parity_report

__all__ = ["PARITY_FILE", "load_parity", "run_parity", "render_parity_report"]
