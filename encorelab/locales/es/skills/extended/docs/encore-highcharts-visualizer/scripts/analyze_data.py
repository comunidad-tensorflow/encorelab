#!/usr/bin/env python3
"""
Analiza datos y sugiere el mejor tipo de gráfico Highcharts.

Calcula estadísticas descriptivas e infiere la naturaleza de los datos
para recomendar tipos de gráfico adecuados.

Uso:
    python analyze_data.py <archivo> [--format json|text]
    python analyze_data.py datos.csv --suggest-chart

Salida:
    Estadísticas + sugerencias de tipos de gráfico.
"""

from __future__ import annotations

import argparse
import functools
import json
import os
import re
import sys
import unicodedata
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
        "desc": "Analiza datos y sugiere gráficos",
        "arg_archivo": "Ruta del archivo",
        "formato_no": "[ERROR] Formato no soportado: {ext}",
        "line": "Datos temporales — ideal para mostrar la tendencia a lo largo del tiempo",
        "area": "Datos temporales — el área enfatiza el volumen/magnitud",
        "stacked_area": "Múltiples series temporales — muestra la composición a lo largo del tiempo",
        "column": "{n} categorías — bueno para comparación directa",
        "bar": "Muchas categorías — las barras horizontales facilitan la lectura de las etiquetas",
        "pie": "Una serie con pocas categorías — muestra proporción/composición",
        "scatter": "Múltiples series numéricas — muestra la correlación entre variables",
        "heatmap": "Muchas categorías × series — el heatmap revela patrones matriciales",
        "solidgauge": "Valor único — ideal para KPI/indicador de progreso",
        "stacked_column": "Múltiples series positivas — muestra la composición por categoría",
        "resumen": "=== Resumen de los datos ===",
        "categorias": "Categorías: {n} ({tipo})",
        "temporal": "temporal",
        "categorico": "categórico",
        "series": "Series: {n}",
        "serie": "  • {nombre}: min={min}, max={max}, media={media}, {n} puntos",
        "sugeridos": "\n=== Gráficos sugeridos ===",
        "sugerido": "  {i}. {tipo} (score: {score})",
    },
    "en": {
        "desc": "Analyzes data and suggests charts",
        "arg_archivo": "Path to the file",
        "formato_no": "[ERROR] Unsupported format: {ext}",
        "line": "Time-based data: ideal for showing the trend over time",
        "area": "Time-based data: the area emphasizes the volume or magnitude",
        "stacked_area": "Several time series: shows how the composition changes over time",
        "column": "Categories: {n}. Good for a direct comparison",
        "bar": "Many categories: horizontal bars make the labels easier to read",
        "pie": "One series with few categories: shows proportion and composition",
        "scatter": "Several numeric series: shows the correlation between variables",
        "heatmap": "Many categories × series: the heatmap reveals patterns in the matrix",
        "solidgauge": "A single value: ideal for a KPI or a progress indicator",
        "stacked_column": "Several positive series: shows the composition by category",
        "resumen": "=== Data summary ===",
        "categorias": "Categories: {n} ({tipo})",
        "temporal": "time-based",
        "categorico": "categorical",
        "series": "Series: {n}",
        "serie": "  • {nombre}: min={min}, max={max}, mean={media}, points={n}",
        "sugeridos": "\n=== Suggested charts ===",
        "sugerido": "  {i}. {tipo} (score: {score})",
    },
    "pt": {
        "desc": "Analisa os dados e sugere gráficos",
        "arg_archivo": "Caminho do arquivo",
        "formato_no": "[ERROR] Formato não suportado: {ext}",
        "line": "Dados temporais: ideal para mostrar a tendência ao longo do tempo",
        "area": "Dados temporais: a área destaca o volume ou a magnitude",
        "stacked_area": "Várias séries temporais: mostra a composição ao longo do tempo",
        "column": "Categorias: {n}. Bom para uma comparação direta",
        "bar": "Muitas categorias: as barras horizontais facilitam a leitura dos rótulos",
        "pie": "Uma série com poucas categorias: mostra proporção e composição",
        "scatter": "Várias séries numéricas: mostra a correlação entre as variáveis",
        "heatmap": "Muitas categorias × séries: o heatmap revela padrões na matriz",
        "solidgauge": "Um único valor: ideal para um KPI ou um indicador de progresso",
        "stacked_column": "Várias séries positivas: mostra a composição por categoria",
        "resumen": "=== Resumo dos dados ===",
        "categorias": "Categorias: {n} ({tipo})",
        "temporal": "temporal",
        "categorico": "categórico",
        "series": "Séries: {n}",
        "serie": "  • {nombre}: min={min}, max={max}, média={media}, pontos={n}",
        "sugeridos": "\n=== Gráficos sugeridos ===",
        "sugerido": "  {i}. {tipo} (pontuação: {score})",
    },
}


def is_temporal(values: list) -> bool:
    """Detecta si una lista de valores parece ser temporal."""
    date_patterns = [
        r'\d{4}[-/]\d{1,2}[-/]\d{1,2}',  # 2024-01-15
        r'\d{1,2}[-/]\d{1,2}[-/]\d{4}',  # 15/01/2024
        r'(Ene|Feb|Mar|Abr|May|Jun|Jul|Ago|Sep|Set|Oct|Nov|Dic|Fev|Mai|Out|Dez)',
        r'(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)',
        r'Q[1-4]\s*\d{4}',  # Q1 2024
        r'\d{4}',  # Solo años
    ]
    if not values:
        return False
    matches = 0
    sample = values[:20]
    for v in sample:
        for pattern in date_patterns:
            if re.search(pattern, str(v), re.IGNORECASE):
                matches += 1
                break
    return matches / len(sample) > 0.6


def analyze_series(values: list) -> dict:
    """Analiza una serie de valores numéricos."""
    nums = [v for v in values if isinstance(v, (int, float)) and v is not None]
    if not nums:
        return {"type": "non_numeric", "count": len(values)}

    nums.sort()
    n = len(nums)
    total = sum(nums)
    mean = total / n
    variance = sum((x - mean) ** 2 for x in nums) / n

    return {
        "type": "numeric",
        "count": n,
        "min": min(nums),
        "max": max(nums),
        "mean": round(mean, 2),
        "median": nums[n // 2],
        "std": round(variance ** 0.5, 2),
        "sum": round(total, 2),
        "has_negatives": any(x < 0 for x in nums),
        "all_integers": all(x == int(x) for x in nums),
        "all_positive": all(x >= 0 for x in nums),
        "range": max(nums) - min(nums),
        "unique_values": len(set(nums))
    }


def suggest_charts(categories: list, series_analysis: list, n_series: int) -> list:
    """Sugiere tipos de gráfico a partir del análisis."""
    suggestions = []
    temporal = is_temporal(categories)
    n_categories = len(categories)
    all_positive = all(s.get("all_positive", True) for s in series_analysis)

    # Datos temporales → line/area
    if temporal:
        suggestions.append({
            "type": "line", "score": 95,
            "reason": t("line")
        })
        suggestions.append({
            "type": "area", "score": 85,
            "reason": t("area")
        })
        if n_series > 1 and all_positive:
            suggestions.append({
                "type": "stacked_area", "score": 80,
                "reason": t("stacked_area")
            })

    # Pocos puntos categóricos → column/bar
    if n_categories <= 20:
        suggestions.append({
            "type": "column", "score": 90 if not temporal else 70,
            "reason": t("column", n=n_categories)
        })
        if n_categories > 8:
            suggestions.append({
                "type": "bar", "score": 85,
                "reason": t("bar")
            })

    # Una serie con pocos ítems → pie
    if n_series == 1 and n_categories <= 8 and all_positive:
        suggestions.append({
            "type": "pie", "score": 80,
            "reason": t("pie")
        })

    # Dos series numéricas → scatter
    if n_series >= 2 and all(s.get("type") == "numeric" for s in series_analysis):
        suggestions.append({
            "type": "scatter", "score": 70,
            "reason": t("scatter")
        })

    # Muchos datos → considerar heatmap
    if n_categories > 20 and n_series > 5:
        suggestions.append({
            "type": "heatmap", "score": 75,
            "reason": t("heatmap")
        })

    # KPI único → gauge
    if n_series == 1 and n_categories == 1:
        suggestions.append({
            "type": "solidgauge", "score": 85,
            "reason": t("solidgauge")
        })

    # Stacked para composición
    if n_series > 1 and n_categories <= 15 and all_positive:
        suggestions.append({
            "type": "stacked_column", "score": 75,
            "reason": t("stacked_column")
        })

    # Ordenar por score
    suggestions.sort(key=lambda x: x["score"], reverse=True)
    return suggestions[:5]


def main():
    parser = argparse.ArgumentParser(description=t("desc"))
    parser.add_argument("filepath", help=t("arg_archivo"))
    parser.add_argument("--format", choices=["json", "text"], default="json")
    parser.add_argument("--suggest-chart", action="store_true", default=True)
    parser.add_argument("--encoding", default=None)
    parser.add_argument("--sheet", default=None)
    args = parser.parse_args()

    # Importar parse_data del mismo directorio
    script_dir = Path(__file__).parent
    sys.path.insert(0, str(script_dir))
    from parse_data import parse_csv, parse_json_data, parse_excel, detect_encoding

    path = Path(args.filepath)
    ext = path.suffix.lower()

    if ext in ('.csv', '.tsv', '.txt'):
        enc = args.encoding or detect_encoding(str(path))
        parsed = parse_csv(str(path), encoding=enc)
    elif ext == '.json':
        parsed = parse_json_data(str(path))
    elif ext in ('.xlsx', '.xls'):
        parsed = parse_excel(str(path), sheet=args.sheet)
    else:
        print(t("formato_no", ext=ext), file=sys.stderr)
        sys.exit(1)

    if "error" in parsed:
        print(f"[ERROR] {parsed['error']}", file=sys.stderr)
        sys.exit(1)

    # Analizar cada serie
    series_analysis = []
    for s in parsed.get("series", []):
        analysis = analyze_series(s["data"])
        analysis["name"] = s["name"]
        series_analysis.append(analysis)

    # Sugerir gráficos
    categories = parsed.get("categories", [])
    suggestions = suggest_charts(categories, series_analysis, len(series_analysis))

    result = {
        "data_summary": {
            "categories_count": len(categories),
            "series_count": len(series_analysis),
            "is_temporal": is_temporal(categories),
            "sample_categories": categories[:5]
        },
        "series_analysis": series_analysis,
        "chart_suggestions": suggestions
    }

    if args.format == "json":
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(t("resumen"))
        print(t("categorias", n=len(categories), tipo=t("temporal") if is_temporal(categories) else t("categorico")))
        print(t("series", n=len(series_analysis)))
        for s in series_analysis:
            print(t("serie", nombre=s["name"], min=numero(s.get("min")), max=numero(s.get("max")),
                    media=numero(s.get("mean")), n=s.get("count")))
        print(t("sugeridos"))
        for i, sug in enumerate(suggestions, 1):
            print(t("sugerido", i=i, tipo=sug["type"], score=sug["score"]))
            print(f"     {sug['reason']}")


if __name__ == "__main__":
    main()
