#!/usr/bin/env python3
"""
Spec Scorer — Evalúa la calidad de una spec de feature
Basado en la rúbrica de references/evaluation_rubric.md

Uso:
    python scripts/spec_scorer.py --spec ruta/a/spec.md
    python scripts/spec_scorer.py --spec spec.md --json   # salida en JSON
"""

from __future__ import annotations

import argparse
import functools
import json
import os
import re
import sys
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path


# ─── El idioma ───────────────────────────────────────────────────────────────
# Este archivo corre solo y es el mismo en los tres idiomas: sus mensajes van aquí adentro, en TEXTOS.
# El idioma es el del proyecto (`lang` en .encorelab/state.json, buscando desde la carpeta actual hacia arriba; si no
# lo dice, español). Fuera de un proyecto, el de la variable ENCORELAB_LANG y, si no hay, español.

NOMBRES = {
    "en": "en eng english ingles inglés inglês",
    "es": "es esp spa espanol español spanish castellano espanhol",
    "pt": "pt por ptbr portugues portugués português portuguese brasileiro brazilian",
}


def codigo_de(valor):
    """El código (en, es, pt) de un idioma escrito como sea: `pt-BR`, `English`, `português`. None si no es ninguno."""
    texto = unicodedata.normalize("NFC", valor).strip().lower() if isinstance(valor, str) else ""
    formas = (texto, texto.replace("-", "").replace("_", ""), re.split(r"[-_.@ ]", texto)[0])
    return next((codigo for forma in formas for codigo, nombres in NOMBRES.items() if forma in nombres.split()), None)


@functools.lru_cache(maxsize=None)
def idioma():
    """El idioma en que se muestran los mensajes."""
    try:
        carpeta = Path.cwd()
    except OSError:
        carpeta = Path("/")
    for base in (carpeta, *carpeta.parents):
        estado = os.path.join(str(base), ".encorelab", "state.json")
        if os.path.isfile(estado):
            try:
                with open(estado, encoding="utf-8-sig") as f:
                    datos = json.load(f)
            except (OSError, ValueError, RecursionError):
                datos = None
            return codigo_de(datos.get("lang") if isinstance(datos, dict) else None) or "es"
    return codigo_de(os.environ.get("ENCORELAB_LANG")) or "es"


def t(clave, **datos):
    """El mensaje de esa clave en el idioma decidido, con sus datos."""
    return TEXTOS[idioma()][clave].format(**datos)


def numero(valor):
    """Un número como se escribe en un texto: en portugués, con coma."""
    return str(valor).replace(".", ",") if idioma() == "pt" else str(valor)


TEXTOS = {
    "es": {
        "desc": "Evalúa la calidad de una spec de feature (0–100)",
        "arg_spec": "Ruta al archivo .md de la spec",
        "arg_json": "Salida en formato JSON",
        "no_encontrado": "❌ Archivo no encontrado: {ruta}",
        "completitud": "Completitud",
        "testabilidad": "Testabilidad",
        "claridad": "Claridad",
        "alcance": "Alcance",
        "edge_cases": "Edge Cases",
        "seccion_1": "Sección 1 (Resumen)",
        "seccion_2": "Sección 2 (Contexto)",
        "seccion_3": "Sección 3 (Goals)",
        "seccion_4": "Sección 4 (Non-Goals)",
        "seccion_5": "Sección 5 (Usuarios)",
        "seccion_6": "Sección 6 (Requisitos)",
        "seccion_ok": "✅ {seccion} presente y completa",
        "seccion_corta": "⚠️ {seccion} presente pero con contenido insuficiente",
        "seccion_falta": "❌ {seccion} ausente",
        "rf_ok": "✅ {n} requisitos RF numerados",
        "rf_pocos": "⚠️ Solo {n} requisitos RF — se recomienda un mínimo de 5",
        "rf_muy_pocos": "❌ Pocos requisitos RF ({n}) — spec incompleta",
        "rf_falta": "❌ Ningún requisito RF numerado — imposible rastrear",
        "ng_ok": "✅ {n} non-goals definidos",
        "ng_pocos": "⚠️ Solo {n} non-goal(s) — agrega más para mayor claridad",
        "ng_falta": "❌ Non-goals ausentes — riesgo de scope creep",
        "huecos_ok": "✅ Ningún placeholder [corchete] sin completar",
        "huecos": "❌ {n} placeholder(s) sin completar — spec incompleta",
        "vagos_ok": "✅ Ausencia de términos vagos en los requisitos",
        "vagos": "⚠️ Términos vagos encontrados: {lista}",
        "flujo_ok": "✅ Flujo principal con {n} pasos",
        "flujo_corto": "⚠️ Flujo principal incompleto (< 3 pasos)",
        "flujo_falta": "❌ Flujo principal (happy path) ausente — esencial para las pruebas",
        "metricas_ok": "✅ Métricas de éxito numéricas presentes",
        "metricas_falta": "⚠️ Métricas de éxito sin valores numéricos — dificulta la validación",
        "abiertas_ok": "✅ {n} open question(s) señalada(s) explícitamente",
        "abiertas_falta": "⚠️ Posibles ambigüedades sin señalar (usa ⚠️ ABIERTO: o la sección 14)",
        "sujeto_ok": "✅ Requisitos con sujeto claro (sistema/usuario)",
        "sujeto_falta": "⚠️ Algunos requisitos sin sujeto explícito — ¿quién hace qué?",
        "contradiccion": "⚠️ Posible contradicción entre requisitos — revisar",
        "preciso_ok": "✅ Lenguaje preciso y sin términos vagos",
        "ng_claros": "✅ Non-goals claros y específicos ({n} ítems)",
        "ng_vagos": "⚠️ Non-goals presentes pero pueden ser más específicos",
        "ng_ausentes": "❌ Non-goals ausentes",
        "dependencias_ok": "✅ Dependencias e integraciones mapeadas",
        "dependencias_vacia": "⚠️ Sección de dependencias presente pero vacía",
        "dependencias_falta": "⚠️ Dependencias externas sin mapear (sección 10)",
        "rollout_ok": "✅ Plan de rollout/rollback presente",
        "rollout_falta": "⚠️ Plan de rollout/rollback ausente (sección 13)",
        "ec_falta": "❌ CRÍTICO: Ningún edge case definido — la implementación no sabrá cómo tratar los errores",
        "ec_ok": "✅ {n} edge cases cubiertos",
        "ec_pocos": "⚠️ Solo {n} edge case(s) — agrega casos de falla externa e inputs inválidos",
        "ec_muy_pocos": "❌ Solo {n} edge case — muy insuficiente",
        "ec_comportamiento": "✅ Edge cases con comportamiento esperado definido",
        "ec_sin_comportamiento": "⚠️ Edge cases sin comportamiento definido — son solo preguntas, no spec",
        "externas_ok": "✅ Cubre fallas de dependencias externas",
        "externas_falta": "⚠️ No cubre fallas de sistemas externos (timeouts, indisponibilidad)",
        "nota_90": "⭐ Excelente — Lista para implementar",
        "nota_80": "✅ Buena — Lista con ajustes menores",
        "nota_65": "⚠️  Adecuada — Implementable con riesgos",
        "nota_50": "🔶 Incompleta — Revisar antes de implementar",
        "nota_0": "❌ Insuficiente — Volver a la entrevista/borrador",
        "titulo": "  SPEC QUALITY REPORT",
        "archivo": "  Archivo: {ruta}",
        "total": "\n  SCORE TOTAL: {n}/100  —  {nota}\n",
        "desglose": "  DESGLOSE POR DIMENSIÓN:",
        "col_dimension": "Dimensión",
        "col_score": "Score",
        "col_peso": "Peso",
        "col_contribucion": "Contribución",
        "gaps": "\n  ❌ GAPS CRÍTICOS ({n}):",
        "mejoras": "\n  ⚠️  MEJORAS RECOMENDADAS ({n}):",
        "mas": "     ... y {n} sugerencia(s) más",
        "fuertes": "\n  ✅ PUNTOS FUERTES:",
    },
    "en": {
        "desc": "Scores the quality of a feature spec (0–100)",
        "arg_spec": "Path to the spec's .md file",
        "arg_json": "Output in JSON format",
        "no_encontrado": "❌ File not found: {ruta}",
        "completitud": "Completeness",
        "testabilidad": "Testability",
        "claridad": "Clarity",
        "alcance": "Scope",
        "edge_cases": "Edge Cases",
        "seccion_1": "Section 1 (Summary)",
        "seccion_2": "Section 2 (Context)",
        "seccion_3": "Section 3 (Goals)",
        "seccion_4": "Section 4 (Non-Goals)",
        "seccion_5": "Section 5 (Users)",
        "seccion_6": "Section 6 (Requirements)",
        "seccion_ok": "✅ {seccion} present and complete",
        "seccion_corta": "⚠️ {seccion} present but with too little content",
        "seccion_falta": "❌ {seccion} missing",
        "rf_ok": "✅ Numbered functional requirements (RF): {n}",
        "rf_pocos": "⚠️ Only {n} functional requirements (RF): at least 5 are recommended",
        "rf_muy_pocos": "❌ Too few functional requirements (RF): {n}. The spec is incomplete",
        "rf_falta": "❌ No numbered functional requirement (RF): impossible to trace",
        "ng_ok": "✅ {n} non-goals defined",
        "ng_pocos": "⚠️ Only {n} non-goal(s): add more to make it clearer",
        "ng_falta": "❌ Non-goals missing: risk of scope creep",
        "huecos_ok": "✅ No [bracketed] placeholder left to fill in",
        "huecos": "❌ {n} placeholder(s) not filled in: the spec is incomplete",
        "vagos_ok": "✅ No vague terms in the requirements",
        "vagos": "⚠️ Vague terms found: {lista}",
        "flujo_ok": "✅ Main flow with {n} steps",
        "flujo_corto": "⚠️ Main flow incomplete (< 3 steps)",
        "flujo_falta": "❌ Main flow (happy path) missing: essential for testing",
        "metricas_ok": "✅ Success metrics with numbers",
        "metricas_falta": "⚠️ Success metrics without numbers: harder to validate",
        "abiertas_ok": "✅ {n} open question(s) flagged explicitly",
        "abiertas_falta": "⚠️ Possible ambiguities not flagged (use ⚠️ OPEN: or section 14)",
        "sujeto_ok": "✅ Requirements with a clear subject (system/user)",
        "sujeto_falta": "⚠️ Some requirements have no explicit subject: who does what?",
        "contradiccion": "⚠️ Possible contradiction between requirements: review them",
        "preciso_ok": "✅ Precise language, with no vague terms",
        "ng_claros": "✅ Clear and specific non-goals ({n} items)",
        "ng_vagos": "⚠️ Non-goals present, but they could be more specific",
        "ng_ausentes": "❌ Non-goals missing",
        "dependencias_ok": "✅ Dependencies and integrations mapped",
        "dependencias_vacia": "⚠️ Dependencies section present but empty",
        "dependencias_falta": "⚠️ External dependencies not mapped (section 10)",
        "rollout_ok": "✅ Rollout/rollback plan present",
        "rollout_falta": "⚠️ Rollout/rollback plan missing (section 13)",
        "ec_falta": "❌ CRITICAL: No edge case defined: the implementation will not know how to handle errors",
        "ec_ok": "✅ {n} edge cases covered",
        "ec_pocos": "⚠️ Only {n} edge case(s): add cases for external failures and invalid inputs",
        "ec_muy_pocos": "❌ Only {n} edge case: far too few",
        "ec_comportamiento": "✅ Edge cases with the expected behavior defined",
        "ec_sin_comportamiento": "⚠️ Edge cases with no defined behavior: they are only questions, not a spec",
        "externas_ok": "✅ Covers failures of external dependencies",
        "externas_falta": "⚠️ Does not cover failures of external systems (timeouts, downtime)",
        "nota_90": "⭐ Excellent: ready to implement",
        "nota_80": "✅ Good: ready with minor adjustments",
        "nota_65": "⚠️  Adequate: can be implemented, with risks",
        "nota_50": "🔶 Incomplete: review it before implementing",
        "nota_0": "❌ Insufficient: go back to the interview or the draft",
        "titulo": "  SPEC QUALITY REPORT",
        "archivo": "  File: {ruta}",
        "total": "\n  TOTAL SCORE: {n}/100  ·  {nota}\n",
        "desglose": "  BREAKDOWN BY DIMENSION:",
        "col_dimension": "Dimension",
        "col_score": "Score",
        "col_peso": "Weight",
        "col_contribucion": "Contribution",
        "gaps": "\n  ❌ CRITICAL GAPS ({n}):",
        "mejoras": "\n  ⚠️  RECOMMENDED IMPROVEMENTS ({n}):",
        "mas": "     ... and {n} more suggestion(s)",
        "fuertes": "\n  ✅ STRENGTHS:",
    },
    "pt": {
        "desc": "Avalia a qualidade de uma spec de feature (0–100)",
        "arg_spec": "Caminho do arquivo .md da spec",
        "arg_json": "Saída em formato JSON",
        "no_encontrado": "❌ Arquivo não encontrado: {ruta}",
        "completitud": "Completude",
        "testabilidad": "Testabilidade",
        "claridad": "Clareza",
        "alcance": "Escopo",
        "edge_cases": "Casos de borda",
        "seccion_1": "Seção 1 (Resumo)",
        "seccion_2": "Seção 2 (Contexto)",
        "seccion_3": "Seção 3 (Objetivos)",
        "seccion_4": "Seção 4 (Fora do escopo)",
        "seccion_5": "Seção 5 (Usuários)",
        "seccion_6": "Seção 6 (Requisitos)",
        "seccion_ok": "✅ {seccion} presente e completa",
        "seccion_corta": "⚠️ {seccion} presente, mas com conteúdo insuficiente",
        "seccion_falta": "❌ {seccion} ausente",
        "rf_ok": "✅ {n} requisitos RF numerados",
        "rf_pocos": "⚠️ Só {n} requisitos RF: o recomendado é no mínimo 5",
        "rf_muy_pocos": "❌ Poucos requisitos RF ({n}): spec incompleta",
        "rf_falta": "❌ Nenhum requisito RF numerado: impossível rastrear",
        "ng_ok": "✅ {n} non-goals definidos",
        "ng_pocos": "⚠️ Só {n} non-goal(s): adicione mais para ficar mais claro",
        "ng_falta": "❌ Non-goals ausentes: risco de scope creep",
        "huecos_ok": "✅ Nenhum placeholder [colchete] por preencher",
        "huecos": "❌ {n} placeholder(s) por preencher: spec incompleta",
        "vagos_ok": "✅ Sem termos vagos nos requisitos",
        "vagos": "⚠️ Termos vagos encontrados: {lista}",
        "flujo_ok": "✅ Fluxo principal com {n} passos",
        "flujo_corto": "⚠️ Fluxo principal incompleto (< 3 passos)",
        "flujo_falta": "❌ Fluxo principal (happy path) ausente: essencial para os testes",
        "metricas_ok": "✅ Métricas de sucesso com números",
        "metricas_falta": "⚠️ Métricas de sucesso sem números: dificulta a validação",
        "abiertas_ok": "✅ {n} pergunta(s) em aberto sinalizada(s) explicitamente",
        "abiertas_falta": "⚠️ Possíveis ambiguidades sem sinalizar (use ⚠️ ABERTO: ou a seção 14)",
        "sujeto_ok": "✅ Requisitos com sujeito claro (sistema/usuário)",
        "sujeto_falta": "⚠️ Alguns requisitos sem sujeito explícito: quem faz o quê?",
        "contradiccion": "⚠️ Possível contradição entre requisitos: revise",
        "preciso_ok": "✅ Linguagem precisa e sem termos vagos",
        "ng_claros": "✅ Non-goals claros e específicos ({n} itens)",
        "ng_vagos": "⚠️ Non-goals presentes, mas podem ser mais específicos",
        "ng_ausentes": "❌ Non-goals ausentes",
        "dependencias_ok": "✅ Dependências e integrações mapeadas",
        "dependencias_vacia": "⚠️ Seção de dependências presente, mas vazia",
        "dependencias_falta": "⚠️ Dependências externas sem mapear (seção 10)",
        "rollout_ok": "✅ Plano de rollout/rollback presente",
        "rollout_falta": "⚠️ Plano de rollout/rollback ausente (seção 13)",
        "ec_falta": "❌ CRÍTICO: Nenhum caso de borda definido: a implementação não vai saber como tratar os erros",
        "ec_ok": "✅ {n} casos de borda cobertos",
        "ec_pocos": "⚠️ Só {n} caso(s) de borda: adicione casos de falha externa e de entradas inválidas",
        "ec_muy_pocos": "❌ Só {n} caso de borda: muito insuficiente",
        "ec_comportamiento": "✅ Casos de borda com o comportamento esperado definido",
        "ec_sin_comportamiento": "⚠️ Casos de borda sem comportamento definido: são só perguntas, não uma spec",
        "externas_ok": "✅ Cobre falhas de dependências externas",
        "externas_falta": "⚠️ Não cobre falhas de sistemas externos (timeouts, indisponibilidade)",
        "nota_90": "⭐ Excelente: pronta para implementar",
        "nota_80": "✅ Boa: pronta com pequenos ajustes",
        "nota_65": "⚠️  Adequada: dá para implementar, com riscos",
        "nota_50": "🔶 Incompleta: revise antes de implementar",
        "nota_0": "❌ Insuficiente: volte à entrevista ou ao rascunho",
        "titulo": "  RELATÓRIO DE QUALIDADE DA SPEC",
        "archivo": "  Arquivo: {ruta}",
        "total": "\n  PONTUAÇÃO TOTAL: {n}/100  ·  {nota}\n",
        "desglose": "  DETALHE POR DIMENSÃO:",
        "col_dimension": "Dimensão",
        "col_score": "Nota",
        "col_peso": "Peso",
        "col_contribucion": "Contribuição",
        "gaps": "\n  ❌ LACUNAS CRÍTICAS ({n}):",
        "mejoras": "\n  ⚠️  MELHORIAS RECOMENDADAS ({n}):",
        "mas": "     ... e mais {n} sugestão(ões)",
        "fuertes": "\n  ✅ PONTOS FORTES:",
    },
}


# ─── Lo que se busca en la spec ──────────────────────────────────────────────
# Una spec puede estar en cualquiera de los tres idiomas, que no siempre es el de los mensajes. Los títulos y las
# palabras se buscan en los tres a la vez: «3. Goals», «3. Objetivos» y «3. Metas» son la misma sección.

def titulo(numero_de_seccion, nombres):
    return r"^#{1,2}\s+" + str(numero_de_seccion) + r"[\.\s]+(?:" + nombres + ")"


SECCIONES = {
    1: titulo(1, r"Resum|(?:Executive\s+)?Summary|Overview|Sum[áa]rio|Vis[ãa]o geral"),
    2: titulo(2, r"Contexto|Context|Background"),
    3: titulo(3, r"Goals|Objetivos|Objectives|Metas"),
    4: titulo(4, r"Non.Goals|N[ãa]o[- ]?objetivos|No[- ]objetivos|Non.Objectives|Out of scope|Fuera del? alcance|Fora d[eo] escopo"),
    5: titulo(5, r"Usu[áa]ri|(?:Target\s+)?Users?\b|Personas"),
    6: titulo(6, r"Requisitos|(?:Functional\s+)?Requirements"),
}
REQUISITO = r"\b(?:RF|FR)-\d+"        # RF-01 en la plantilla; FR-01 es lo que se escribe muchas veces en inglés
FLUJO = r"Flujo Principal|Fluxo Principal|Main Flow|Primary Flow|Caminho feliz|Happy Path|6\.2"
DEPENDENCIAS = r"10[\.\s]+Integra|Dependências|Dependencias|Dependencies"
ROLLOUT = r"Rollout|Plan de Lanzamiento|Launch Plan|Release Plan|Plano de (?:Lançamento|Implantação)|13[\.\s]+"
EDGE_CASES = r"^#{1,2}\s+11[\.\s]+(?:Edge|Casos?\b)|Edge Cases|Casos de borda"
ABIERTO = r"⚠️\s*(?:ABIERTO|OPEN|ABERTO):|OQ-\d+"
SUJETO = (r"\b(el sistema|el usuario|la plataforma|the system|the user|the platform"
          r"|o sistema|o usuário|a plataforma)\b")
OPOSICION = r"(pero|sin embargo|no obstante|however|but|mas|porém|entretanto|no entanto)"
FALLA_EXTERNA = (r"(timeout|retry|fallback|indisponible|fuera de servicio|falla|fallo|error\s+\d{3}"
                 r"|unavailable|out of service|outage|\bfail(?:s|ed|ure|ures)?\b"
                 r"|indisponível|fora do ar|falha|erro\s+\d{3})")

# Los términos vagos van por idioma, el de la spec: «pronto» es vago en español y en portugués quiere decir «listo». El
# «logo» del portugués («luego») no está: se confunde con el logotipo.
VAGOS = {
    "es": ["rápidamente", "pronto", "brevemente", "algunos", "muchos", "de forma eficiente", "de forma intuitiva", "fácil de usar",
           "user-friendly", "performante", "ser bonito", "ser rápido", "ser bueno", "ser lindo",
           # sin tilde, y las que se cuelan del inglés
           "rapidamente", "quickly", "easily", "fast", "nice"],
    "en": ["quickly", "soon", "briefly", "some", "many", "efficiently", "intuitively", "easy to use",
           "user-friendly", "performant", "be pretty", "be beautiful", "be good", "easily", "fast", "nice"],
    "pt": ["rapidamente", "em breve", "brevemente", "alguns", "muitos", "de forma eficiente", "de forma intuitiva", "fácil de usar",
           "user-friendly", "performático", "ser bonito", "ser rápido", "ser bom", "ser lindo",
           "quickly", "easily", "fast", "nice"],
}
# Palabras que casi toda frase usa y que no comparten los tres: dicen en qué idioma está la spec
COMUNES = {
    "es": "el los las del una y con en su al",
    "en": "the and of to with for is in by an",
    "pt": "os do da dos das uma um com em não ao",
}


def idioma_de(text: str) -> str:
    """El idioma en que está escrita la spec, que puede no ser el de los mensajes. Ante la duda, español."""
    palabras = re.findall(r"[^\W\d_]+", text.lower())
    return max(COMUNES, key=lambda codigo: sum(palabras.count(p) for p in COMUNES[codigo].split()))


# ─── Estructuras de datos ────────────────────────────────────────────────────

@dataclass
class DimensionScore:
    name: str
    weight: float          # peso relativo (suma = 1.0)
    raw_score: float       # 0–100 dentro de la dimensión
    max_raw: float         # máximo posible
    issues: list[str] = field(default_factory=list)
    positives: list[str] = field(default_factory=list)

    @property
    def weighted_score(self) -> float:
        return (self.raw_score / self.max_raw) * self.weight * 100


@dataclass
class SpecReport:
    file: str
    total_score: float
    classification: str
    dimensions: list[DimensionScore]
    critical_gaps: list[str]
    suggestions: list[str]
    raw_text: str


# ─── Helpers de análisis ─────────────────────────────────────────────────────

def load_spec(path: str) -> str:
    p = Path(path)
    if not p.exists():
        print(t("no_encontrado", ruta=path), file=sys.stderr)
        sys.exit(1)
    return unicodedata.normalize("NFC", p.read_text(encoding="utf-8"))


def has_section(text: str, section_pattern: str) -> bool:
    return bool(re.search(section_pattern, text, re.IGNORECASE | re.MULTILINE))


def section_content(text: str, section_pattern: str) -> str:
    """Extrae el contenido de la sección hasta la siguiente sección del mismo nivel.

    Manda un título: «los casos de borda van más abajo», dicho antes en un párrafo, no es la sección.
    """
    flags = re.IGNORECASE | re.MULTILINE
    match = (re.search(r"^#{1,6}[ \t].*?(?:" + section_pattern + ")", text, flags)
             or re.search(section_pattern, text, flags))
    if not match:
        return ""
    start = match.end()
    next_section = re.search(r'^#{1,2}\s+\d+\.', text[start:], re.MULTILINE)
    end = start + next_section.start() if next_section else len(text)
    return text[start:end].strip()


def count_pattern(text: str, pattern: str) -> int:
    return len(re.findall(pattern, text, re.IGNORECASE | re.MULTILINE))


def has_content(text: str, min_words: int = 10) -> bool:
    words = re.findall(r'\b\w+\b', text)
    return len(words) >= min_words


def count_rf_items(text: str) -> int:
    return count_pattern(text, REQUISITO + r'\b')


def count_nf_items(text: str) -> int:
    return count_pattern(text, r'\bNG-\d+\b')


def count_ec_items(text: str) -> int:
    return count_pattern(text, r'\bEC-\d+\b')


def count_unfilled_placeholders(text: str) -> int:
    return count_pattern(text, r'\[[A-Z][^\]]{3,60}\]')


def has_numeric_metric(text: str) -> bool:
    # Busca patrones como "< 200ms", "≥ 25%", "99,9%", "< 2min"
    return bool(re.search(r'[<>≤≥]\s*\d+|=\s*\d+\s*%|\d+\s*(ms|min|h|%|d[ií]as?|dias?|days?)', text))


def has_vague_terms(text: str) -> list[str]:
    found = []
    for term in VAGOS[idioma_de(text)]:
        if re.search(r'\b' + re.escape(term) + r'\b', text, re.IGNORECASE):
            found.append(term)
    return found


def has_contradictions_signal(text: str) -> bool:
    # Heurística simple: presencia de "pero" / "sin embargo" / "no obstante" después de un requisito
    return bool(re.search(REQUISITO + r'.*?\b' + OPOSICION + r'\b', text, re.IGNORECASE | re.DOTALL))


# ─── Evaluadores por dimensión ────────────────────────────────────────────────

def score_completude(text: str) -> DimensionScore:
    dim = DimensionScore(name=t("completitud"), weight=0.30, raw_score=0, max_raw=30)
    score = 0

    # Secciones esenciales (1–6) presentes y con contenido
    required_sections = [(pattern, t(f"seccion_{n}")) for n, pattern in SECCIONES.items()]
    present = 0
    for pattern, name in required_sections:
        if has_section(text, pattern):
            content = section_content(text, pattern)
            if has_content(content, 8):
                present += 1
                dim.positives.append(t("seccion_ok", seccion=name))
            else:
                dim.issues.append(t("seccion_corta", seccion=name))
        else:
            dim.issues.append(t("seccion_falta", seccion=name))
    score += (present / len(required_sections)) * 10

    # Requisitos con IDs
    rf_count = count_rf_items(text)
    if rf_count >= 5:
        score += 8
        dim.positives.append(t("rf_ok", n=rf_count))
    elif rf_count >= 3:
        score += 5
        dim.issues.append(t("rf_pocos", n=rf_count))
    elif rf_count > 0:
        score += 2
        dim.issues.append(t("rf_muy_pocos", n=rf_count))
    else:
        dim.issues.append(t("rf_falta"))

    # Non-goals
    ng_count = count_nf_items(text)
    if ng_count >= 3:
        score += 7
        dim.positives.append(t("ng_ok", n=ng_count))
    elif ng_count >= 1:
        score += 4
        dim.issues.append(t("ng_pocos", n=ng_count))
    else:
        dim.issues.append(t("ng_falta"))

    # Placeholders sin completar
    placeholders = count_unfilled_placeholders(text)
    if placeholders == 0:
        score += 5
        dim.positives.append(t("huecos_ok"))
    else:
        penalty = min(placeholders * 2, 10)
        score = max(0, score - penalty)
        dim.issues.append(t("huecos", n=placeholders))

    dim.raw_score = min(score, dim.max_raw)
    return dim


def score_testabilidade(text: str) -> DimensionScore:
    dim = DimensionScore(name=t("testabilidad"), weight=0.25, raw_score=0, max_raw=25)
    score = 0

    # Verbos concretos — heurística: ausencia de términos vagos en los requisitos
    vague = has_vague_terms(text)
    if not vague:
        score += 10
        dim.positives.append(t("vagos_ok"))
    else:
        penalty = min(len(vague) * 3, 10)
        score += max(0, 10 - penalty)
        dim.issues.append(t("vagos", lista=", ".join(vague[:5])))

    # Flujo principal (happy path)
    has_happy_path = has_section(text, FLUJO)
    if has_happy_path:
        # Verifica que tenga al menos 3 pasos numerados
        happy_content = section_content(text, FLUJO)
        steps = count_pattern(happy_content, r'^\s*\d+\.')
        if steps >= 3:
            score += 8
            dim.positives.append(t("flujo_ok", n=steps))
        else:
            score += 4
            dim.issues.append(t("flujo_corto"))
    else:
        dim.issues.append(t("flujo_falta"))

    # Métricas numéricas en los goals
    goals_content = section_content(text, SECCIONES[3])
    if has_numeric_metric(goals_content) or has_numeric_metric(text[:2000]):
        score += 7
        dim.positives.append(t("metricas_ok"))
    else:
        dim.issues.append(t("metricas_falta"))

    dim.raw_score = min(score, dim.max_raw)
    return dim


def score_clareza(text: str) -> DimensionScore:
    dim = DimensionScore(name=t("claridad"), weight=0.20, raw_score=0, max_raw=20)
    score = 0

    # Open questions señaladas
    open_questions = count_pattern(text, ABIERTO)
    ambiguities_hidden = count_pattern(text, r'\?.*\?')  # múltiples interrogaciones — señal de duda
    if open_questions > 0:
        score += 6
        dim.positives.append(t("abiertas_ok", n=open_questions))
    elif ambiguities_hidden > 3:
        dim.issues.append(t("abiertas_falta"))

    # Sujeto claro en los requisitos
    rf_section = section_content(text, SECCIONES[6])
    subjects = count_pattern(rf_section, SUJETO)
    rf_count = count_rf_items(rf_section)
    if rf_count > 0 and subjects >= rf_count * 0.5:
        score += 6
        dim.positives.append(t("sujeto_ok"))
    elif rf_count > 0:
        dim.issues.append(t("sujeto_falta"))

    # Contradicciones
    if has_contradictions_signal(text):
        score = max(0, score - 5)
        dim.issues.append(t("contradiccion"))

    # Lenguaje técnico sin definición (heurística)
    vague = has_vague_terms(text)
    if not vague:
        score += 8
        dim.positives.append(t("preciso_ok"))
    else:
        score += max(0, 8 - len(vague) * 2)

    dim.raw_score = min(score, dim.max_raw)
    return dim


def score_alcance(text: str) -> DimensionScore:
    dim = DimensionScore(name=t("alcance"), weight=0.15, raw_score=0, max_raw=15)
    score = 0

    # Non-goals útiles
    ng_section = section_content(text, SECCIONES[4])
    ng_count = count_nf_items(text)
    if ng_count >= 3 and has_content(ng_section, 15):
        score += 7
        dim.positives.append(t("ng_claros", n=ng_count))
    elif ng_count >= 1:
        score += 4
        dim.issues.append(t("ng_vagos"))
    else:
        dim.issues.append(t("ng_ausentes"))

    # Dependencias mapeadas
    has_deps = has_section(text, DEPENDENCIAS)
    if has_deps:
        deps_content = section_content(text, DEPENDENCIAS)
        if has_content(deps_content, 5):
            score += 5
            dim.positives.append(t("dependencias_ok"))
        else:
            score += 2
            dim.issues.append(t("dependencias_vacia"))
    else:
        dim.issues.append(t("dependencias_falta"))

    # Plan de rollout
    has_rollout = has_section(text, ROLLOUT)
    if has_rollout:
        score += 3
        dim.positives.append(t("rollout_ok"))
    else:
        dim.issues.append(t("rollout_falta"))

    dim.raw_score = min(score, dim.max_raw)
    return dim


def score_edge_cases(text: str) -> DimensionScore:
    dim = DimensionScore(name=t("edge_cases"), weight=0.10, raw_score=0, max_raw=10)
    score = 0

    ec_count = count_ec_items(text)
    ec_section = section_content(text, EDGE_CASES)

    if ec_count == 0:
        dim.issues.append(t("ec_falta"))
        dim.raw_score = 0
        return dim

    if ec_count >= 4:
        score += 5
        dim.positives.append(t("ec_ok", n=ec_count))
    elif ec_count >= 2:
        score += 3
        dim.issues.append(t("ec_pocos", n=ec_count))
    else:
        score += 1
        dim.issues.append(t("ec_muy_pocos", n=ec_count))

    # Edge cases con comportamiento definido
    has_behavior = count_pattern(ec_section, r'\|[^|]{5,}')
    if has_behavior >= ec_count * 2:  # al menos trigger + comportamiento
        score += 3
        dim.positives.append(t("ec_comportamiento"))
    else:
        dim.issues.append(t("ec_sin_comportamiento"))

    # Cobertura de fallas externas
    covers_external = bool(re.search(FALLA_EXTERNA, ec_section, re.IGNORECASE))
    if covers_external:
        score += 2
        dim.positives.append(t("externas_ok"))
    else:
        dim.issues.append(t("externas_falta"))

    dim.raw_score = min(score, dim.max_raw)
    return dim


# ─── Score final e informe ─────────────────────────────────────────────────

def classify(score: float) -> str:
    if score >= 90: return t("nota_90")
    if score >= 80: return t("nota_80")
    if score >= 65: return t("nota_65")
    if score >= 50: return t("nota_50")
    return t("nota_0")


def build_report(spec_path: str) -> SpecReport:
    text = load_spec(spec_path)
    dims = [
        score_completude(text),
        score_testabilidade(text),
        score_clareza(text),
        score_alcance(text),
        score_edge_cases(text),
    ]
    total = sum(d.weighted_score for d in dims)

    critical_gaps = [
        issue for d in dims for issue in d.issues
        if issue.startswith("❌")
    ]
    suggestions = [
        issue for d in dims for issue in d.issues
        if issue.startswith("⚠️")
    ]

    return SpecReport(
        file=spec_path,
        total_score=round(total, 1),
        classification=classify(total),
        dimensions=dims,
        critical_gaps=critical_gaps,
        suggestions=suggestions,
        raw_text=text,
    )


# ─── Output ──────────────────────────────────────────────────────────────────

def print_report(report: SpecReport):
    print(f"\n{'='*60}")
    print(t("titulo"))
    print(t("archivo", ruta=report.file))
    print(f"{'='*60}")
    print(t("total", n=numero(report.total_score), nota=report.classification))

    print(t("desglose"))
    print(f"  {t('col_dimension'):<20} {t('col_score'):<10} {t('col_peso'):<8} {t('col_contribucion')}")
    print(f"  {'-'*50}")
    for d in report.dimensions:
        pct = round(d.raw_score / d.max_raw * 100)
        contrib = numero(round(d.weighted_score, 1))
        print(f"  {d.name:<20} {pct:>3}%{'':<5} {int(d.weight*100):>3}%{'':<3} {contrib:>5}/pt")

    if report.critical_gaps:
        print(t("gaps", n=len(report.critical_gaps)))
        for g in report.critical_gaps:
            print(f"     {g}")

    if report.suggestions:
        print(t("mejoras", n=len(report.suggestions)))
        for s in report.suggestions[:8]:  # top 8
            print(f"     {s}")
        if len(report.suggestions) > 8:
            print(t("mas", n=len(report.suggestions) - 8))

    positives = [p for d in report.dimensions for p in d.positives]
    if positives:
        print(t("fuertes"))
        for p in positives[:5]:
            print(f"     {p}")

    print(f"\n{'='*60}\n")


def print_json(report: SpecReport):
    output = {
        "file": report.file,
        "total_score": report.total_score,
        "classification": report.classification,
        "dimensions": [
            {
                "name": d.name,
                "score_pct": round(d.raw_score / d.max_raw * 100),
                "weighted_contribution": round(d.weighted_score, 1),
                "issues": d.issues,
                "positives": d.positives,
            }
            for d in report.dimensions
        ],
        "critical_gaps": report.critical_gaps,
        "suggestions": report.suggestions,
    }
    print(json.dumps(output, ensure_ascii=False, indent=2))


# ─── Entry point ─────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(
        description=t("desc")
    )
    parser.add_argument("--spec", required=True, help=t("arg_spec"))
    parser.add_argument("--json", action="store_true", help=t("arg_json"))

    args = parser.parse_args()
    report = build_report(args.spec)

    if args.json:
        print_json(report)
    else:
        print_report(report)

    # Exit code distinto de cero si score < 65 (para uso en CI/CD)
    sys.exit(0 if report.total_score >= 65 else 1)


if __name__ == "__main__":
    main()
