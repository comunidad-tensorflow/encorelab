"""Máquina de estados del pipeline y contrato de handoff (meta-harness).

El orquestador LLM *propone* transiciones; el kernel las *acepta* solo cuando la
evidencia existe: artefactos en disco, claims verificadas y un handoff válido.
Ningún agente termina con "done".
"""
from .machine import PHASES, StateMachine, STATE_FILE, GateError
from .handoff import validate_handoff, load_handoff, HANDOFF_STATUS

__all__ = ["PHASES", "StateMachine", "STATE_FILE", "GateError", "validate_handoff", "load_handoff", "HANDOFF_STATUS"]
