"""Máquina de estados del pipeline y contrato de handoff (meta-harness).

El orquestador LLM *propone* transiciones; el kernel las *acepta* solo cuando la
evidencia existe: artefactos en disco, claims verificadas y un handoff válido.
Ningún agente termina con "done".
"""
from . import machine
from .machine import StateMachine, STATE_FILE, GateError
from .handoff import validate_handoff, load_handoff, HANDOFF_STATUS

def __getattr__(name):
    """`PHASES` trae textos (los alias): se lee de `machine` cada vez, en el idioma activo."""
    if name == "PHASES":
        return machine.PHASES
    raise AttributeError(name)


__all__ = ["PHASES", "StateMachine", "STATE_FILE", "GateError", "validate_handoff", "load_handoff", "HANDOFF_STATUS"]
