#!/usr/bin/env python3
"""
Spec Scorer — Evalúa la calidad de una spec de feature
Basado en la rúbrica de references/evaluation_rubric.md

Uso:
    python scripts/spec_scorer.py --spec ruta/a/spec.md
    python scripts/spec_scorer.py --spec spec.md --json   # salida en JSON
"""

import argparse
import json
import re
import sys
from pathlib import Path
from dataclasses import dataclass, field
from typing import Optional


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
        print(f"❌ Archivo no encontrado: {path}", file=sys.stderr)
        sys.exit(1)
    return p.read_text(encoding="utf-8")


def has_section(text: str, section_pattern: str) -> bool:
    return bool(re.search(section_pattern, text, re.IGNORECASE | re.MULTILINE))


def section_content(text: str, section_pattern: str) -> str:
    """Extrae el contenido de la sección hasta la siguiente sección del mismo nivel."""
    match = re.search(section_pattern, text, re.IGNORECASE | re.MULTILINE)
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
    return count_pattern(text, r'\bRF-\d+\b')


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
    vague = ["rápidamente", "pronto", "brevemente", "algunos", "muchos",
             "de forma eficiente", "de forma intuitiva", "fácil de usar",
             "user-friendly", "performante", "ser bonito", "ser rápido",
             "ser bueno", "ser lindo",
             # términos heredados de specs en portugués e inglés
             "rapidamente", "logo", "alguns", "muitos", "fácil de usar",
             "performático", "ser bom", "quickly", "easily", "fast", "nice"]
    found = []
    for term in vague:
        if re.search(r'\b' + re.escape(term) + r'\b', text, re.IGNORECASE):
            found.append(term)
    return found


def has_contradictions_signal(text: str) -> bool:
    # Heurística simple: presencia de "pero" / "sin embargo" / "no obstante" después de un requisito
    return bool(re.search(r'RF-\d+.*?\b(pero|sin embargo|no obstante|mas|porém|entretanto|however|but)\b', text,
                           re.IGNORECASE | re.DOTALL))


# ─── Evaluadores por dimensión ────────────────────────────────────────────────

def score_completude(text: str) -> DimensionScore:
    dim = DimensionScore(name="Completitud", weight=0.30, raw_score=0, max_raw=30)
    score = 0

    # Secciones esenciales (1–6) presentes y con contenido
    required_sections = [
        (r'^#{1,2}\s+1[\.\s]+Resum', "Sección 1 (Resumen)"),
        (r'^#{1,2}\s+2[\.\s]+Contexto', "Sección 2 (Contexto)"),
        (r'^#{1,2}\s+3[\.\s]+Goals', "Sección 3 (Goals)"),
        (r'^#{1,2}\s+4[\.\s]+Non.Goals', "Sección 4 (Non-Goals)"),
        (r'^#{1,2}\s+5[\.\s]+Usu[áa]ri', "Sección 5 (Usuarios)"),
        (r'^#{1,2}\s+6[\.\s]+Requisitos', "Sección 6 (Requisitos)"),
    ]
    present = 0
    for pattern, name in required_sections:
        if has_section(text, pattern):
            content = section_content(text, pattern)
            if has_content(content, 8):
                present += 1
                dim.positives.append(f"✅ {name} presente y completa")
            else:
                dim.issues.append(f"⚠️ {name} presente pero con contenido insuficiente")
        else:
            dim.issues.append(f"❌ {name} ausente")
    score += (present / len(required_sections)) * 10

    # Requisitos con IDs
    rf_count = count_rf_items(text)
    if rf_count >= 5:
        score += 8
        dim.positives.append(f"✅ {rf_count} requisitos RF numerados")
    elif rf_count >= 3:
        score += 5
        dim.issues.append(f"⚠️ Solo {rf_count} requisitos RF — se recomienda un mínimo de 5")
    elif rf_count > 0:
        score += 2
        dim.issues.append(f"❌ Pocos requisitos RF ({rf_count}) — spec incompleta")
    else:
        dim.issues.append("❌ Ningún requisito RF numerado — imposible rastrear")

    # Non-goals
    ng_count = count_nf_items(text)
    if ng_count >= 3:
        score += 7
        dim.positives.append(f"✅ {ng_count} non-goals definidos")
    elif ng_count >= 1:
        score += 4
        dim.issues.append(f"⚠️ Solo {ng_count} non-goal(s) — agrega más para mayor claridad")
    else:
        dim.issues.append("❌ Non-goals ausentes — riesgo de scope creep")

    # Placeholders sin completar
    placeholders = count_unfilled_placeholders(text)
    if placeholders == 0:
        score += 5
        dim.positives.append("✅ Ningún placeholder [corchete] sin completar")
    else:
        penalty = min(placeholders * 2, 10)
        score = max(0, score - penalty)
        dim.issues.append(f"❌ {placeholders} placeholder(s) sin completar — spec incompleta")

    dim.raw_score = min(score, dim.max_raw)
    return dim


def score_testabilidade(text: str) -> DimensionScore:
    dim = DimensionScore(name="Testabilidad", weight=0.25, raw_score=0, max_raw=25)
    score = 0

    # Verbos concretos — heurística: ausencia de términos vagos en los requisitos
    vague = has_vague_terms(text)
    if not vague:
        score += 10
        dim.positives.append("✅ Ausencia de términos vagos en los requisitos")
    else:
        penalty = min(len(vague) * 3, 10)
        score += max(0, 10 - penalty)
        dim.issues.append(f"⚠️ Términos vagos encontrados: {', '.join(vague[:5])}")

    # Flujo principal (happy path)
    has_happy_path = has_section(text, r'Flujo Principal|Fluxo Principal|Happy Path|6\.2')
    if has_happy_path:
        # Verifica que tenga al menos 3 pasos numerados
        happy_content = section_content(text, r'Flujo Principal|Fluxo Principal|Happy Path|6\.2')
        steps = count_pattern(happy_content, r'^\s*\d+\.')
        if steps >= 3:
            score += 8
            dim.positives.append(f"✅ Flujo principal con {steps} pasos")
        else:
            score += 4
            dim.issues.append("⚠️ Flujo principal incompleto (< 3 pasos)")
    else:
        dim.issues.append("❌ Flujo principal (happy path) ausente — esencial para las pruebas")

    # Métricas numéricas en los goals
    goals_content = section_content(text, r'^#{1,2}\s+3[\.\s]+Goals')
    if has_numeric_metric(goals_content) or has_numeric_metric(text[:2000]):
        score += 7
        dim.positives.append("✅ Métricas de éxito numéricas presentes")
    else:
        dim.issues.append("⚠️ Métricas de éxito sin valores numéricos — dificulta la validación")

    dim.raw_score = min(score, dim.max_raw)
    return dim


def score_clareza(text: str) -> DimensionScore:
    dim = DimensionScore(name="Claridad", weight=0.20, raw_score=0, max_raw=20)
    score = 0

    # Open questions señaladas
    open_questions = count_pattern(text, r'⚠️\s*ABIERTO:|⚠️\s*ABERTO:|OQ-\d+')
    ambiguities_hidden = count_pattern(text, r'\?.*\?')  # múltiples interrogaciones — señal de duda
    if open_questions > 0:
        score += 6
        dim.positives.append(f"✅ {open_questions} open question(s) señalada(s) explícitamente")
    elif ambiguities_hidden > 3:
        dim.issues.append("⚠️ Posibles ambigüedades sin señalar (usa ⚠️ ABIERTO: o la sección 14)")

    # Sujeto claro en los requisitos
    rf_section = section_content(text, r'^#{1,2}\s+6[\.\s]+Requisitos')
    subjects = count_pattern(rf_section, r'\b(el sistema|el usuario|la plataforma|o sistema|o usuário|a plataforma|the system|the user)\b')
    rf_count = count_rf_items(rf_section)
    if rf_count > 0 and subjects >= rf_count * 0.5:
        score += 6
        dim.positives.append("✅ Requisitos con sujeto claro (sistema/usuario)")
    elif rf_count > 0:
        dim.issues.append("⚠️ Algunos requisitos sin sujeto explícito — ¿quién hace qué?")

    # Contradicciones
    if has_contradictions_signal(text):
        score = max(0, score - 5)
        dim.issues.append("⚠️ Posible contradicción entre requisitos — revisar")

    # Lenguaje técnico sin definición (heurística)
    vague = has_vague_terms(text)
    if not vague:
        score += 8
        dim.positives.append("✅ Lenguaje preciso y sin términos vagos")
    else:
        score += max(0, 8 - len(vague) * 2)

    dim.raw_score = min(score, dim.max_raw)
    return dim


def score_alcance(text: str) -> DimensionScore:
    dim = DimensionScore(name="Alcance", weight=0.15, raw_score=0, max_raw=15)
    score = 0

    # Non-goals útiles
    ng_section = section_content(text, r'^#{1,2}\s+4[\.\s]+Non.Goals')
    ng_count = count_nf_items(text)
    if ng_count >= 3 and has_content(ng_section, 15):
        score += 7
        dim.positives.append(f"✅ Non-goals claros y específicos ({ng_count} ítems)")
    elif ng_count >= 1:
        score += 4
        dim.issues.append("⚠️ Non-goals presentes pero pueden ser más específicos")
    else:
        dim.issues.append("❌ Non-goals ausentes")

    # Dependencias mapeadas
    has_deps = has_section(text, r'10[\.\s]+Integra|Dependências|Dependencias|Dependencies')
    if has_deps:
        deps_content = section_content(text, r'10[\.\s]+Integra|Dependências|Dependencias')
        if has_content(deps_content, 5):
            score += 5
            dim.positives.append("✅ Dependencias e integraciones mapeadas")
        else:
            score += 2
            dim.issues.append("⚠️ Sección de dependencias presente pero vacía")
    else:
        dim.issues.append("⚠️ Dependencias externas sin mapear (sección 10)")

    # Plan de rollout
    has_rollout = has_section(text, r'Rollout|Plan de Lanzamiento|Plano de Lançamento|13[\.\s]+')
    if has_rollout:
        score += 3
        dim.positives.append("✅ Plan de rollout/rollback presente")
    else:
        dim.issues.append("⚠️ Plan de rollout/rollback ausente (sección 13)")

    dim.raw_score = min(score, dim.max_raw)
    return dim


def score_edge_cases(text: str) -> DimensionScore:
    dim = DimensionScore(name="Edge Cases", weight=0.10, raw_score=0, max_raw=10)
    score = 0

    ec_count = count_ec_items(text)
    ec_section = section_content(text, r'^#{1,2}\s+11[\.\s]+Edge|Edge Cases')

    if ec_count == 0:
        dim.issues.append("❌ CRÍTICO: Ningún edge case definido — la implementación no sabrá cómo tratar los errores")
        dim.raw_score = 0
        return dim

    if ec_count >= 4:
        score += 5
        dim.positives.append(f"✅ {ec_count} edge cases cubiertos")
    elif ec_count >= 2:
        score += 3
        dim.issues.append(f"⚠️ Solo {ec_count} edge case(s) — agrega casos de falla externa e inputs inválidos")
    else:
        score += 1
        dim.issues.append(f"❌ Solo {ec_count} edge case — muy insuficiente")

    # Edge cases con comportamiento definido
    has_behavior = count_pattern(ec_section, r'\|[^|]{5,}')
    if has_behavior >= ec_count * 2:  # al menos trigger + comportamiento
        score += 3
        dim.positives.append("✅ Edge cases con comportamiento esperado definido")
    else:
        dim.issues.append("⚠️ Edge cases sin comportamiento definido — son solo preguntas, no spec")

    # Cobertura de fallas externas
    covers_external = bool(re.search(
        r'(timeout|indisponible|indisponível|fuera de servicio|fora do ar|falla|fallo|falha|error\s+\d{3}|erro\s+\d{3}|retry|fallback)',
        ec_section, re.IGNORECASE
    ))
    if covers_external:
        score += 2
        dim.positives.append("✅ Cubre fallas de dependencias externas")
    else:
        dim.issues.append("⚠️ No cubre fallas de sistemas externos (timeouts, indisponibilidad)")

    dim.raw_score = min(score, dim.max_raw)
    return dim


# ─── Score final e informe ─────────────────────────────────────────────────

def classify(score: float) -> str:
    if score >= 90: return "⭐ Excelente — Lista para implementar"
    if score >= 80: return "✅ Buena — Lista con ajustes menores"
    if score >= 65: return "⚠️  Adecuada — Implementable con riesgos"
    if score >= 50: return "🔶 Incompleta — Revisar antes de implementar"
    return "❌ Insuficiente — Volver a la entrevista/borrador"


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
    print(f"  SPEC QUALITY REPORT")
    print(f"  Archivo: {report.file}")
    print(f"{'='*60}")
    print(f"\n  SCORE TOTAL: {report.total_score}/100  —  {report.classification}\n")

    print("  DESGLOSE POR DIMENSIÓN:")
    print(f"  {'Dimensión':<20} {'Score':<10} {'Peso':<8} {'Contribución'}")
    print(f"  {'-'*50}")
    for d in report.dimensions:
        pct = round(d.raw_score / d.max_raw * 100)
        contrib = round(d.weighted_score, 1)
        print(f"  {d.name:<20} {pct:>3}%{'':<5} {int(d.weight*100):>3}%{'':<3} {contrib:>5}/pt")

    if report.critical_gaps:
        print(f"\n  ❌ GAPS CRÍTICOS ({len(report.critical_gaps)}):")
        for g in report.critical_gaps:
            print(f"     {g}")

    if report.suggestions:
        print(f"\n  ⚠️  MEJORAS RECOMENDADAS ({len(report.suggestions)}):")
        for s in report.suggestions[:8]:  # top 8
            print(f"     {s}")
        if len(report.suggestions) > 8:
            print(f"     ... y {len(report.suggestions) - 8} sugerencia(s) más")

    positives = [p for d in report.dimensions for p in d.positives]
    if positives:
        print(f"\n  ✅ PUNTOS FUERTES:")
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
        description="Evalúa la calidad de una spec de feature (0–100)"
    )
    parser.add_argument("--spec", required=True, help="Ruta al archivo .md de la spec")
    parser.add_argument("--json", action="store_true", help="Salida en formato JSON")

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
