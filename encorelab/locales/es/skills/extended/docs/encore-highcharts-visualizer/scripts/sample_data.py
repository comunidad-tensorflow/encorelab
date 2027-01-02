#!/usr/bin/env python3
"""
Genera datos de ejemplo listos para distintos tipos de gráfico Highcharts.

Útil cuando el usuario quiere explorar un tipo de gráfico sin tener datos reales.

Uso:
    python sample_data.py --type line
    python sample_data.py --type pie
    python sample_data.py --type stock
    python sample_data.py --type sankey
    python sample_data.py --list  (lista todos los tipos)

Salida:
    JSON con opciones Highcharts listas para usar.
"""

from __future__ import annotations

import argparse
import functools
import json
import os
import random
import re
import sys
import unicodedata
from datetime import datetime, timedelta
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


TEXTOS = {
    "es": {
        "desc": "Genera datos de ejemplo para Highcharts",
        "arg_tipo": "Tipo de gráfico",
        "arg_lista": "Lista los tipos disponibles",
        "arg_salida": "Guardar en un archivo",
        "disponibles": "Tipos disponibles:",
        "guardado": "[INFO] Guardado en: {ruta}",
        "serie": "Serie {letra}",
        "categoria": "Categoría {letra}",
        "grupo": "Grupo {x}",
        "participacion": "Participación",
        "rendimiento": "Rendimiento",
    },
    "en": {
        "desc": "Generates sample data for Highcharts",
        "arg_tipo": "Chart type",
        "arg_lista": "List the available types",
        "arg_salida": "Save to a file",
        "disponibles": "Available types:",
        "guardado": "[INFO] Saved to: {ruta}",
        "serie": "Series {letra}",
        "categoria": "Category {letra}",
        "grupo": "Group {x}",
        "participacion": "Share",
        "rendimiento": "Performance",
    },
    "pt": {
        "desc": "Gera dados de exemplo para o Highcharts",
        "arg_tipo": "Tipo de gráfico",
        "arg_lista": "Lista os tipos disponíveis",
        "arg_salida": "Salvar em um arquivo",
        "disponibles": "Tipos disponíveis:",
        "guardado": "[INFO] Salvo em: {ruta}",
        "serie": "Série {letra}",
        "categoria": "Categoria {letra}",
        "grupo": "Grupo {x}",
        "participacion": "Participação",
        "rendimiento": "Desempenho",
    },
}
# Los nombres de los datos de ejemplo
LISTAS = {
    "es": {
        "meses": ["Ene", "Feb", "Mar", "Abr", "May", "Jun", "Jul", "Ago", "Sep", "Oct", "Nov", "Dic"],
        "dias": ["Lun", "Mar", "Mié", "Jue", "Vie", "Sáb", "Dom"],
        "sectores": ["Tecnología", "Salud", "Finanzas", "Educación", "Comercio minorista",
                     "Industria", "Energía", "Transporte"],
        "ventas": ["Marketing", "Ventas directas", "Referidos", "Leads", "Calificados",
                   "Descartados", "Propuesta", "Perdidos", "Cerrados"],
        "paises": ["Brasil", "México", "Colombia", "Argentina", "Peru", "Venezuela", "Chile", "Ecuador"],
        "embudo": ["Visitantes del sitio", "Downloads", "Registros", "Prueba activa", "Compra"],
    },
    "en": {
        "meses": ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"],
        "dias": ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"],
        "sectores": ["Technology", "Health", "Finance", "Education", "Retail",
                     "Manufacturing", "Energy", "Transportation"],
        "ventas": ["Marketing", "Direct sales", "Referrals", "Leads", "Qualified",
                   "Discarded", "Proposal", "Lost", "Won"],
        "paises": ["Brazil", "Mexico", "Colombia", "Argentina", "Peru", "Venezuela", "Chile", "Ecuador"],
        "embudo": ["Site visitors", "Downloads", "Sign-ups", "Active trial", "Purchase"],
    },
    "pt": {
        "meses": ["Jan", "Fev", "Mar", "Abr", "Mai", "Jun", "Jul", "Ago", "Set", "Out", "Nov", "Dez"],
        "dias": ["Seg", "Ter", "Qua", "Qui", "Sex", "Sáb", "Dom"],
        "sectores": ["Tecnologia", "Saúde", "Finanças", "Educação", "Varejo", "Indústria", "Energia", "Transporte"],
        "ventas": ["Marketing", "Vendas diretas", "Indicações", "Leads", "Qualificados",
                   "Descartados", "Proposta", "Perdidos", "Fechados"],
        "paises": ["Brasil", "México", "Colômbia", "Argentina", "Peru", "Venezuela", "Chile", "Equador"],
        "embudo": ["Visitantes do site", "Downloads", "Cadastros", "Teste ativo", "Compra"],
    },
}


def lista(clave):
    """Los nombres de esa clave en el idioma decidido."""
    return list(LISTAS[idioma()][clave])


def sample_line(months: int = 12, series_count: int = 2) -> dict:
    """Datos de ejemplo para line/spline/area chart."""
    months_list = lista("meses")[:months]
    series = []
    for i in range(series_count):
        base = random.randint(50, 200)
        data = [round(base + random.gauss(0, 20) + j * random.uniform(-2, 5), 1)
                for j in range(months)]
        series.append({"name": t("serie", letra=chr(65+i)), "data": data})
    return {"categories": months_list, "series": series, "suggested_type": "line"}


def sample_column(categories: int = 6, series_count: int = 2) -> dict:
    """Datos de ejemplo para column/bar chart."""
    cats = [t("categoria", letra=chr(65+i)) for i in range(categories)]
    series = []
    for i in range(series_count):
        data = [random.randint(20, 150) for _ in range(categories)]
        series.append({"name": t("grupo", x=i+1), "data": data})
    return {"categories": cats, "series": series, "suggested_type": "column"}


def sample_pie(items: int = 6) -> dict:
    """Datos de ejemplo para pie/donut chart."""
    names = lista("sectores")[:items]
    values = [random.randint(5, 35) for _ in range(items)]
    total = sum(values)
    data = [{"name": n, "y": round(v / total * 100, 1)} for n, v in zip(names, values)]
    # Destacar el mayor
    max_idx = max(range(len(data)), key=lambda i: data[i]["y"])
    data[max_idx]["sliced"] = True
    data[max_idx]["selected"] = True
    return {"series": [{"name": t("participacion"), "colorByPoint": True, "data": data}],
            "suggested_type": "pie"}


def sample_scatter(points: int = 50) -> dict:
    """Datos de ejemplo para scatter chart."""
    data_a = [[round(random.gauss(5, 2), 1), round(random.gauss(5, 2), 1)]
              for _ in range(points)]
    data_b = [[round(random.gauss(8, 1.5), 1), round(random.gauss(3, 1.5), 1)]
              for _ in range(points)]
    return {"series": [
        {"name": t("grupo", x="A"), "data": data_a},
        {"name": t("grupo", x="B"), "data": data_b}
    ], "suggested_type": "scatter"}


def sample_heatmap(rows: int = 7, cols: int = 12) -> dict:
    """Datos de ejemplo para heatmap."""
    row_cats = lista("dias")[:rows]
    col_cats = lista("meses")[:cols]
    data = [[x, y, random.randint(0, 100)] for x in range(cols) for y in range(rows)]
    return {
        "xCategories": col_cats, "yCategories": row_cats,
        "series": [{"data": data}], "suggested_type": "heatmap"
    }


def sample_sankey() -> dict:
    """Datos de ejemplo para Sankey diagram."""
    marketing, direct, referrals, leads, qualified, discarded, proposal, lost, won = lista("ventas")
    data = [
        [marketing, leads, 1000],
        [direct, leads, 500],
        [referrals, leads, 300],
        [leads, qualified, 900],
        [leads, discarded, 900],
        [qualified, proposal, 600],
        [qualified, lost, 300],
        [proposal, won, 400],
        [proposal, lost, 200],
    ]
    return {
        "series": [{"keys": ["from", "to", "weight"], "data": data}],
        "suggested_type": "sankey"
    }


def sample_gauge(value: float = None) -> dict:
    """Datos de ejemplo para gauge/solid gauge."""
    val = value or round(random.uniform(30, 95), 1)
    return {
        "series": [{"name": t("rendimiento"), "data": [val]}],
        "suggested_type": "solidgauge",
        "min": 0, "max": 100
    }


def sample_treemap() -> dict:
    """Datos de ejemplo para treemap."""
    data = [{"name": name, "value": value, "colorValue": i}
            for i, (name, value) in enumerate(zip(lista("paises"), (211, 128, 50, 45, 32, 28, 19, 17)), 1)]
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
    data = [[name, value] for name, value in zip(lista("embudo"), (15654, 4064, 1987, 976, 846))]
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
    parser = argparse.ArgumentParser(description=t("desc"))
    parser.add_argument("--type", "-t", choices=list(GENERATORS.keys()),
                        help=t("arg_tipo"))
    parser.add_argument("--list", "-l", action="store_true", help=t("arg_lista"))
    parser.add_argument("--output", "-o", help=t("arg_salida"))
    args = parser.parse_args()

    if args.list:
        print(t("disponibles"))
        for tipo in sorted(set(GENERATORS.keys())):
            print(f"  • {tipo}")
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
        print(t("guardado", ruta=args.output), file=sys.stderr)
    else:
        print(output)


if __name__ == "__main__":
    main()
