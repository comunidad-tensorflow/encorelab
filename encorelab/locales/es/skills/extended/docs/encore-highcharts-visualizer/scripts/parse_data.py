#!/usr/bin/env python3
"""
Analiza datos de CSV, JSON o Excel y los formatea para usarlos en Highcharts.

Detecta automáticamente el formato, la codificación y la estructura de los datos.
Salida: JSON listo para embeberse en las opciones de Highcharts.

Uso:
    python parse_data.py <archivo> [--format categories|timeseries|xy|pie]
    python parse_data.py datos.xlsx --sheet "Hoja1"
    python parse_data.py datos.csv --encoding utf-8
    python parse_data.py datos.json --output formatted.json

Salida:
    JSON con: { categories, series, metadata }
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


TEXTOS = {
    "es": {
        "desc": "Convierte datos al formato Highcharts",
        "arg_archivo": "Ruta del archivo de datos",
        "arg_codificacion": "Codificación del archivo CSV",
        "arg_delimitador": "Delimitador del CSV",
        "arg_hoja": "Nombre de la hoja de Excel",
        "arg_salida": "Guardar el resultado en un archivo",
        "pocas_filas": "Archivo con menos de 2 filas",
        "json_no": "Formato JSON no reconocido",
        "hoja_pocas_filas": "Hoja con menos de 2 filas",
        "no_encontrado": "[ERROR] Archivo no encontrado: {ruta}",
        "formato_no": "[ERROR] Formato no soportado: {ext}",
        "filas": "[INFO] Filas: {filas}, Columnas: {columnas}",
        "serie": "[INFO]   Serie '{nombre}': {n} puntos",
        "guardado": "[INFO] Guardado en: {ruta}",
    },
    "en": {
        "desc": "Converts data to the Highcharts format",
        "arg_archivo": "Path to the data file",
        "arg_codificacion": "Encoding of the CSV file",
        "arg_delimitador": "Delimiter of the CSV file",
        "arg_hoja": "Name of the Excel sheet",
        "arg_salida": "Save the result to a file",
        "pocas_filas": "The file has fewer than 2 rows",
        "json_no": "JSON format not recognized",
        "hoja_pocas_filas": "The sheet has fewer than 2 rows",
        "no_encontrado": "[ERROR] File not found: {ruta}",
        "formato_no": "[ERROR] Unsupported format: {ext}",
        "filas": "[INFO] Rows: {filas}, Columns: {columnas}",
        "serie": "[INFO]   Series '{nombre}': points={n}",
        "guardado": "[INFO] Saved to: {ruta}",
    },
    "pt": {
        "desc": "Converte os dados para o formato do Highcharts",
        "arg_archivo": "Caminho do arquivo de dados",
        "arg_codificacion": "Codificação do arquivo CSV",
        "arg_delimitador": "Delimitador do CSV",
        "arg_hoja": "Nome da planilha do Excel",
        "arg_salida": "Salvar o resultado em um arquivo",
        "pocas_filas": "O arquivo tem menos de 2 linhas",
        "json_no": "Formato JSON não reconhecido",
        "hoja_pocas_filas": "A planilha tem menos de 2 linhas",
        "no_encontrado": "[ERROR] Arquivo não encontrado: {ruta}",
        "formato_no": "[ERROR] Formato não suportado: {ext}",
        "filas": "[INFO] Linhas: {filas}, Colunas: {columnas}",
        "serie": "[INFO]   Série '{nombre}': pontos={n}",
        "guardado": "[INFO] Salvo em: {ruta}",
    },
}


def detect_encoding(filepath: str) -> str:
    """Intenta detectar la codificación del archivo."""
    encodings = ['utf-8', 'utf-8-sig', 'latin1', 'iso-8859-1', 'cp1252']
    for enc in encodings:
        try:
            with open(filepath, 'r', encoding=enc) as f:
                f.read(1000)
            return enc
        except (UnicodeDecodeError, UnicodeError):
            continue
    return 'utf-8'


def parse_number(value: str) -> float | None:
    """Convierte una cadena en número, tratando los formatos BR y US."""
    if not value or not isinstance(value, str):
        return value if isinstance(value, (int, float)) else None
    value = value.strip().replace(' ', '')
    # Formato BR: 1.234,56
    if ',' in value and '.' in value and value.rindex(',') > value.rindex('.'):
        value = value.replace('.', '').replace(',', '.')
    # Formato BR sin separador de miles: 123,45
    elif ',' in value and '.' not in value:
        value = value.replace(',', '.')
    # Quitar símbolos de moneda
    for symbol in ['R$', '$', '€', '£', '%']:
        value = value.replace(symbol, '')
    try:
        return float(value)
    except ValueError:
        return None


def parse_csv(filepath: str, encoding: str = 'utf-8', delimiter: str = None) -> dict:
    """Convierte un CSV al formato Highcharts."""
    import csv

    with open(filepath, 'r', encoding=encoding) as f:
        content = f.read()

    # Detectar el delimitador
    if delimiter is None:
        sniffer = csv.Sniffer()
        try:
            dialect = sniffer.sniff(content[:2000])
            delimiter = dialect.delimiter
        except csv.Error:
            delimiter = ',' if ',' in content else ';' if ';' in content else '\t'

    lines = content.strip().split('\n')
    reader = csv.reader(lines, delimiter=delimiter)
    rows = list(reader)

    if len(rows) < 2:
        return {"error": t("pocas_filas")}

    headers = [h.strip() for h in rows[0]]
    data_rows = rows[1:]

    # Primera columna = categorías, las demás = series
    categories = [row[0].strip() for row in data_rows if row]
    series = []
    for col_idx in range(1, len(headers)):
        values = []
        for row in data_rows:
            if col_idx < len(row):
                val = parse_number(row[col_idx])
                values.append(val if val is not None else 0)
            else:
                values.append(0)
        series.append({
            "name": headers[col_idx],
            "data": values
        })

    return {
        "categories": categories,
        "series": series,
        "metadata": {
            "rows": len(data_rows),
            "columns": len(headers),
            "headers": headers,
            "delimiter": delimiter,
            "encoding": encoding
        }
    }


def parse_json_data(filepath: str) -> dict:
    """Convierte un JSON al formato Highcharts."""
    with open(filepath, 'r', encoding='utf-8') as f:
        data = json.load(f)

    # Si ya está en formato Highcharts, devolverlo directamente
    if isinstance(data, dict) and 'series' in data:
        return data

    # Si es un array de objetos [{x: ..., y: ...}]
    if isinstance(data, list) and len(data) > 0 and isinstance(data[0], dict):
        keys = list(data[0].keys())
        category_key = keys[0]
        categories = [str(item.get(category_key, '')) for item in data]
        series = []
        for key in keys[1:]:
            values = [parse_number(str(item.get(key, 0))) or 0 for item in data]
            series.append({"name": key, "data": values})
        return {
            "categories": categories,
            "series": series,
            "metadata": {"rows": len(data), "keys": keys, "format": "array_of_objects"}
        }

    # Si es un array de arrays [[cat, v1, v2], ...]
    if isinstance(data, list) and len(data) > 0 and isinstance(data[0], list):
        categories = [str(row[0]) for row in data[1:]]
        headers = data[0]
        series = []
        for col_idx in range(1, len(headers)):
            values = [parse_number(str(row[col_idx])) or 0
                      for row in data[1:] if col_idx < len(row)]
            series.append({"name": str(headers[col_idx]), "data": values})
        return {
            "categories": categories,
            "series": series,
            "metadata": {"rows": len(data) - 1, "format": "array_of_arrays"}
        }

    return {"error": t("json_no"), "raw": data}


def parse_excel(filepath: str, sheet: str = None) -> dict:
    """Convierte un Excel al formato Highcharts."""
    from openpyxl import load_workbook

    wb = load_workbook(filepath, read_only=True, data_only=True)

    if sheet:
        ws = wb[sheet]
    else:
        ws = wb.active

    rows = list(ws.iter_rows(values_only=True))
    if len(rows) < 2:
        return {"error": t("hoja_pocas_filas")}

    headers = [str(h).strip() if h else f"Col_{i}" for i, h in enumerate(rows[0])]
    data_rows = rows[1:]

    categories = [str(row[0]).strip() if row[0] else '' for row in data_rows]
    series = []
    for col_idx in range(1, len(headers)):
        values = []
        for row in data_rows:
            val = row[col_idx] if col_idx < len(row) else 0
            if isinstance(val, (int, float)):
                values.append(val)
            else:
                parsed = parse_number(str(val)) if val else 0
                values.append(parsed or 0)
        series.append({"name": headers[col_idx], "data": values})

    return {
        "categories": categories,
        "series": series,
        "metadata": {
            "rows": len(data_rows),
            "columns": len(headers),
            "headers": headers,
            "sheet": ws.title,
            "sheets_available": wb.sheetnames
        }
    }


def main():
    parser = argparse.ArgumentParser(description=t("desc"))
    parser.add_argument("filepath", help=t("arg_archivo"))
    parser.add_argument("--encoding", default=None, help=t("arg_codificacion"))
    parser.add_argument("--delimiter", default=None, help=t("arg_delimitador"))
    parser.add_argument("--sheet", default=None, help=t("arg_hoja"))
    parser.add_argument("--output", "-o", help=t("arg_salida"))
    args = parser.parse_args()

    path = Path(args.filepath)
    if not path.exists():
        print(t("no_encontrado", ruta=path), file=sys.stderr)
        sys.exit(1)

    ext = path.suffix.lower()

    if ext in ('.csv', '.tsv', '.txt'):
        encoding = args.encoding or detect_encoding(str(path))
        result = parse_csv(str(path), encoding=encoding, delimiter=args.delimiter)
    elif ext == '.json':
        result = parse_json_data(str(path))
    elif ext in ('.xlsx', '.xls'):
        result = parse_excel(str(path), sheet=args.sheet)
    else:
        print(t("formato_no", ext=ext), file=sys.stderr)
        sys.exit(1)

    if "error" in result:
        print(f"[ERROR] {result['error']}", file=sys.stderr)
        sys.exit(1)

    meta = result.get("metadata", {})
    print(t("filas", filas=meta.get("rows", "?"), columnas=meta.get("columns", len(result.get("series", [])) + 1)),
          file=sys.stderr)
    if 'series' in result:
        for s in result['series']:
            print(t("serie", nombre=s["name"], n=len(s["data"])), file=sys.stderr)

    output = json.dumps(result, ensure_ascii=False, indent=2)

    if args.output:
        with open(args.output, 'w', encoding='utf-8') as f:
            f.write(output)
        print(t("guardado", ruta=args.output), file=sys.stderr)
    else:
        print(output)


if __name__ == "__main__":
    main()
