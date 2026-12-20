#!/usr/bin/env python3
"""
Genera datos de ejemplo listos para distintos tipos de gráfico Highcharts.

Útil cuando el usuario quiere explorar un tipo de gráfico sin tener datos reales.

Uso:
    python sample_data.py --type line
    python sample_data.py --type pie --items 6
    python sample_data.py --type stock --days 365
    python sample_data.py --type sankey
    python sample_data.py --list  (lista todos los tipos)

Salida:
    JSON con opciones Highcharts listas para usar.
"""

import sys
import json
import random
import argparse
from datetime import datetime, timedelta


def sample_line(months: int = 12, series_count: int = 2) -> dict:
    """Datos de ejemplo para line/spline/area chart."""
    months_list = ['Ene','Feb','Mar','Abr','May','Jun',
                   'Jul','Ago','Sep','Oct','Nov','Dic'][:months]
    series = []
    for i in range(series_count):
        base = random.randint(50, 200)
        data = [round(base + random.gauss(0, 20) + j * random.uniform(-2, 5), 1)
                for j in range(months)]
        series.append({"name": f"Serie {chr(65+i)}", "data": data})
    return {"categories": months_list, "series": series, "suggested_type": "line"}


def sample_column(categories: int = 6, series_count: int = 2) -> dict:
    """Datos de ejemplo para column/bar chart."""
    cats = [f"Categoría {chr(65+i)}" for i in range(categories)]
    series = []
    for i in range(series_count):
        data = [random.randint(20, 150) for _ in range(categories)]
        series.append({"name": f"Grupo {i+1}", "data": data})
    return {"categories": cats, "series": series, "suggested_type": "column"}


def sample_pie(items: int = 6) -> dict:
    """Datos de ejemplo para pie/donut chart."""
    names = ['Tecnología', 'Salud', 'Finanzas', 'Educación',
             'Comercio minorista', 'Industria', 'Energía', 'Transporte'][:items]
    values = [random.randint(5, 35) for _ in range(items)]
    total = sum(values)
    data = [{"name": n, "y": round(v / total * 100, 1)} for n, v in zip(names, values)]
    # Destacar el mayor
    max_idx = max(range(len(data)), key=lambda i: data[i]["y"])
    data[max_idx]["sliced"] = True
    data[max_idx]["selected"] = True
    return {"series": [{"name": "Participación", "colorByPoint": True, "data": data}],
            "suggested_type": "pie"}


def sample_scatter(points: int = 50) -> dict:
    """Datos de ejemplo para scatter chart."""
    data_a = [[round(random.gauss(5, 2), 1), round(random.gauss(5, 2), 1)]
              for _ in range(points)]
    data_b = [[round(random.gauss(8, 1.5), 1), round(random.gauss(3, 1.5), 1)]
              for _ in range(points)]
    return {"series": [
        {"name": "Grupo A", "data": data_a},
        {"name": "Grupo B", "data": data_b}
    ], "suggested_type": "scatter"}


def sample_heatmap(rows: int = 7, cols: int = 12) -> dict:
    """Datos de ejemplo para heatmap."""
    row_cats = ['Lun','Mar','Mié','Jue','Vie','Sáb','Dom'][:rows]
    col_cats = ['Ene','Feb','Mar','Abr','May','Jun',
                'Jul','Ago','Sep','Oct','Nov','Dic'][:cols]
    data = [[x, y, random.randint(0, 100)] for x in range(cols) for y in range(rows)]
    return {
        "xCategories": col_cats, "yCategories": row_cats,
        "series": [{"data": data}], "suggested_type": "heatmap"
    }


def sample_sankey() -> dict:
    """Datos de ejemplo para Sankey diagram."""
    data = [
        ['Marketing', 'Leads', 1000],
        ['Ventas directas', 'Leads', 500],
        ['Referidos', 'Leads', 300],
        ['Leads', 'Calificados', 900],
        ['Leads', 'Descartados', 900],
        ['Calificados', 'Propuesta', 600],
        ['Calificados', 'Perdidos', 300],
        ['Propuesta', 'Cerrados', 400],
        ['Propuesta', 'Perdidos', 200],
    ]
    return {
        "series": [{"keys": ["from", "to", "weight"], "data": data}],
        "suggested_type": "sankey"
    }


def sample_gauge(value: float = None) -> dict:
    """Datos de ejemplo para gauge/solid gauge."""
    val = value or round(random.uniform(30, 95), 1)
    return {
        "series": [{"name": "Rendimiento", "data": [val]}],
        "suggested_type": "solidgauge",
        "min": 0, "max": 100
    }


def sample_treemap() -> dict:
    """Datos de ejemplo para treemap."""
    data = [
        {"name": "Brasil", "value": 211, "colorValue": 1},
        {"name": "México", "value": 128, "colorValue": 2},
        {"name": "Colombia", "value": 50, "colorValue": 3},
        {"name": "Argentina", "value": 45, "colorValue": 4},
        {"name": "Peru", "value": 32, "colorValue": 5},
        {"name": "Venezuela", "value": 28, "colorValue": 6},
        {"name": "Chile", "value": 19, "colorValue": 7},
        {"name": "Ecuador", "value": 17, "colorValue": 8},
    ]
    return {"series": [{"data": data}], "suggested_type": "treemap"}


def sample_stock(days: int = 365) -> dict:
    """Datos de ejemplo para stock chart (OHLC)."""
    start = datetime(2024, 1, 1)
    price = 150.0
    data = []
    for i in range(days):
        date = start + timedelta(days=i)
        if date.weekday() >= 5:
            continue
        o = round(price + random.gauss(0, 2), 2)
        h = round(o + abs(random.gauss(0, 3)), 2)
        l = round(o - abs(random.gauss(0, 3)), 2)
        c = round(random.uniform(l, h), 2)
        price = c
        ts = int(date.timestamp() * 1000)
        data.append([ts, o, h, l, c])
    return {"series": [{"type": "candlestick", "name": "ACME", "data": data}],
            "suggested_type": "stock"}


def sample_funnel() -> dict:
    """Datos de ejemplo para funnel chart."""
    data = [
        ['Visitantes del sitio', 15654],
        ['Downloads', 4064],
        ['Registros', 1987],
        ['Prueba activa', 976],
        ['Compra', 846]
    ]
    return {"series": [{"data": data}], "suggested_type": "funnel"}


GENERATORS = {
    "line": sample_line, "spline": sample_line, "area": sample_line,
    "column": sample_column, "bar": sample_column,
    "pie": sample_pie, "donut": sample_pie,
    "scatter": sample_scatter, "bubble": sample_scatter,
    "heatmap": sample_heatmap,
    "sankey": sample_sankey,
    "gauge": sample_gauge, "solidgauge": sample_gauge,
    "treemap": sample_treemap,
    "stock": sample_stock, "candlestick": sample_stock,
    "funnel": sample_funnel, "pyramid": sample_funnel,
}


def main():
    parser = argparse.ArgumentParser(description="Genera datos de ejemplo para Highcharts")
    parser.add_argument("--type", "-t", choices=list(GENERATORS.keys()),
                        help="Tipo de gráfico")
    parser.add_argument("--list", "-l", action="store_true", help="Lista los tipos disponibles")
    parser.add_argument("--output", "-o", help="Guardar en un archivo")
    args = parser.parse_args()

    if args.list:
        print("Tipos disponibles:")
        for t in sorted(set(GENERATORS.keys())):
            print(f"  • {t}")
        return

    if not args.type:
        parser.print_help()
        sys.exit(1)

    generator = GENERATORS[args.type]
    result = generator()

    output = json.dumps(result, ensure_ascii=False, indent=2)
    if args.output:
        with open(args.output, 'w', encoding='utf-8') as f:
            f.write(output)
        print(f"[INFO] Guardado en: {args.output}", file=sys.stderr)
    else:
        print(output)


if __name__ == "__main__":
    main()
