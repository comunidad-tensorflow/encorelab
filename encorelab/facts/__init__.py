"""Capa de hechos: lo que el kernel puede observar del repositorio sin un LLM.

``build_facts(root)`` devuelve un dict serializable (ver ``schemas/facts.schema.json``).
Los hechos no son claims: son observaciones deterministas y reproducibles. Los
agentes LLM los consumen como contexto estructurado y producen claims sobre ellos.
"""
from .scanner import build_facts, load_facts, FACTS_FILE

__all__ = ["build_facts", "load_facts", "FACTS_FILE"]
