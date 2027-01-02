#!/usr/bin/env python3
"""Compara las guías, el README y los ejemplos de un idioma con los de español, y revisa los enlaces de todos.

Uso, desde la raíz del repositorio (no hace falta instalar nada):

    python tests/paridad_docs.py en               todo lo que ya está en inglés
    python tests/paridad_docs.py pt MANUAL        un solo documento, por su nombre
    python tests/paridad_docs.py enlaces          los enlaces y las anclas de los tres idiomas
    python tests/paridad_docs.py selector         escribe en cada documento la línea con los botones de idioma

Dice el archivo, la línea y qué falta. Sale con 0 si no hay nada que corregir y con 1 si lo hay. Un documento que todavía no
está en ese idioma se nombra, pero no es un problema. Solo lo es si lo pides por su nombre.

La comparación es la de las skills (``paridad_agentes.py``), con lo propio de un documento: los enlaces van a la guía del
mismo idioma y las anclas son los títulos traducidos. Lo que se permite está en ``tests/datos/docs_excepciones.json``.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter, namedtuple
from pathlib import Path

import paridad_agentes as pa

RAIZ = pa.RAIZ
IDIOMAS = ("en", "es", "pt")                         # el orden de los botones
NOMBRE = {"en": "English", "es": "Español", "pt": "Português"}
REPO = "https://github.com/comunidad-tensorflow/encorelab/blob/main/"
CRUDO = "https://raw.githubusercontent.com/comunidad-tensorflow/encorelab/main/"
BOTON = "https://img.shields.io/badge/{nombre}-{color}?style=for-the-badge"
ENCENDIDO, APAGADO = "22C55E", "6B7280"

# Cada documento con su archivo en cada idioma. El README principal es el inglés. Las guías en español no se mueven: las
# páginas ya publicadas de versiones anteriores apuntan ahí.
GUIAS = ("EN-4-PASOS", "INSTALACION", "MANUAL", "RUTAS", "AGENTES", "METODO-ENCORE")
DOCS = {"README": {"en": "README.md", "es": "README.es.md", "pt": "README.pt.md"}}
DOCS.update({g: {"es": f"docs/{g}.md", "en": f"docs/en/{g}.md", "pt": f"docs/pt/{g}.md"} for g in GUIAS})
DOCS.update({n: {"es": f"{ruta}.md", "en": f"{ruta}.en.md", "pt": f"{ruta}.pt.md"}
             for n, ruta in (("js-a-python", "examples/js-a-python/README"), ("gilded-rose", "examples/gilded-rose-e2e/RESULTADOS"))})
# Los textos cortos de comunidad llevan los tres idiomas en el mismo archivo: GitHub los busca por su nombre.
COMUNIDAD = ("CODE_OF_CONDUCT.md", "CONTRIBUTING.md", "SECURITY.md", "THIRD_PARTY_NOTICES.md")

Enlace = namedtuple("Enlace", "linea destino")


# ------------------------------------------------------------------ los botones de idioma
def selector(doc: str, idioma: str) -> str:
    """La primera línea de un documento: un botón por idioma, con el suyo encendido. Los enlaces son completos, porque
    PyPI no entiende los relativos."""
    botones = []
    for otro in IDIOMAS:
        nombre = NOMBRE[otro]
        imagen = BOTON.format(nombre=nombre.replace("ñ", "%C3%B1").replace("ê", "%C3%AA"), color=ENCENDIDO if otro == idioma else APAGADO)
        botones.append(f'<a href="{REPO}{DOCS[doc][otro]}"><img src="{imagen}" alt="{nombre}"></a>')
    return f'<p align="center">{" ".join(botones)}</p>'


def sin_selector(texto: str) -> tuple:
    """El texto sin la línea de los botones, y en qué línea empieza."""
    m = re.match(r'<p align="center"><a href="[^\n]*badge/English-[^\n]*</p>\n\n?', texto)
    return (texto[m.end():], m.group(0).count("\n") + 1) if m else (texto, 1)


def escribir_selector() -> list:
    """Pone o corrige los botones en todos los documentos que existen. Devuelve los que cambiaron."""
    cambiados = []
    for doc, rutas in DOCS.items():
        for idioma, ruta in rutas.items():
            p = RAIZ / ruta
            if p.is_file():
                antes = p.read_text(encoding="utf-8")
                ahora = selector(doc, idioma) + "\n\n" + sin_selector(antes)[0].lstrip("\n")
                if ahora != antes:
                    p.write_bytes(ahora.encode("utf-8"))
                    cambiados.append(ruta)
    return cambiados


# ------------------------------------------------------------------ enlaces y anclas
_CERCADO = re.compile(r"^( *)(`{3,}|~{3,}).*?^ *\2[ \t]*$", re.M | re.S)


def _tapa(texto: str, rx) -> str:
    """El texto con esos pedazos en blanco: las líneas siguen siendo las mismas."""
    return rx.sub(lambda m: re.sub(r"[^\n]", " ", m.group(0)), texto)


def ancla(titulo: str) -> str:
    """El ancla que GitHub le pone a un título."""
    t = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", titulo.strip())
    t = re.sub(r"<[^>]+>|[`*]", "", t)
    return re.sub(r"[^\w\- ]", "", t.lower()).replace(" ", "-")


def anclas(texto: str) -> set:
    """Todas las anclas de un documento: las de sus títulos, con -1, -2… si se repiten, y las escritas a mano."""
    limpio, vistas, todas = _tapa(texto, _CERCADO), Counter(), set()
    for t in re.findall(r"^ {0,3}#{1,6}[ \t]+(.+?)[ \t]*#*$", limpio, re.M):
        a = ancla(t)
        todas.add(f"{a}-{vistas[a]}" if vistas[a] else a)
        vistas[a] += 1
    return todas | set(re.findall(r"<a (?:id|name)=\"([^\"]+)\"", limpio))


def enlaces(texto: str) -> list:
    """Los enlaces y las imágenes, en Markdown y en HTML, con su línea. Sin los que están dentro de un bloque de código."""
    limpio = _tapa(_tapa(texto, _CERCADO), re.compile(r"(?<!`)`[^`\n]+`(?!`)"))
    sitios = [(m.start(), m.group(1)) for m in re.finditer(r"\]\(([^()\s]+(?:\([^()]*\))?[^()\s]*)\)", limpio)]
    sitios += [(m.start(), m.group(1)) for m in re.finditer(r"(?:href|src)=\"([^\"]+)\"", limpio)]
    return [Enlace(limpio.count("\n", 0, i) + 1, d) for i, d in sorted(sitios)]


def _destino(desde: str, destino: str):
    """(archivo del repositorio, ancla) de un enlace, o None si sale a otro sitio."""
    if destino.startswith("#"):
        return desde, destino[1:]
    for base in (REPO, CRUDO):
        if destino.startswith(base):
            ruta, _, a = destino[len(base):].partition("#")
            return ruta, a
    if re.match(r"[a-z][a-z0-9+.-]*:", destino):
        return None
    ruta, _, a = destino.partition("#")
    partes = []
    for x in (Path(desde).parent / ruta).as_posix().split("/"):
        partes = partes[:-1] if x == ".." else partes + [x] if x not in ("", ".") else partes
    return "/".join(partes), a


def idioma_de(ruta: str) -> tuple:
    """(documento, idioma) de un archivo, o (None, None)."""
    return next(((d, i) for d, rutas in DOCS.items() for i, r in rutas.items() if r == ruta), (None, None))


def enlaces_malos(ruta: str) -> list:
    """Lo que está mal en los enlaces de un archivo: no llega a nada, el ancla no existe o va a otro idioma."""
    texto = (RAIZ / ruta).read_text(encoding="utf-8")
    cuerpo, desde = sin_selector(texto)
    mio, malos = idioma_de(ruta)[1], []
    for e in enlaces(cuerpo):
        d = _destino(ruta, e.destino)
        if not d:
            continue
        archivo, a = d
        linea = e.linea + desde - 1
        if not (RAIZ / archivo).exists():
            malos.append(f"{ruta}:{linea}: {e.destino} no lleva a ningún archivo")
            continue
        if a and archivo.endswith(".md") and a not in anclas((RAIZ / archivo).read_text(encoding="utf-8")):
            malos.append(f"{ruta}:{linea}: {e.destino}: ese título no existe")
        doc, suyo = idioma_de(archivo)
        if mio and suyo and suyo != mio:
            malos.append(f"{ruta}:{linea}: {e.destino} va a la versión en {NOMBRE[suyo]}; la de este idioma es {DOCS[doc][mio]}")
    return malos


# ------------------------------------------------------------------ la comparación
def _comparable(texto: str, idioma: str) -> str:
    """El documento con los enlaces dichos igual en los tres idiomas, sin anclas, y las placas sin su texto."""
    for doc, rutas in DOCS.items():
        if doc != "README" and idioma != "es":
            texto = texto.replace(REPO + rutas[idioma], REPO + rutas["es"])
            texto = re.sub(r"(?<=\]\()" + re.escape(Path(rutas[idioma]).name) + r"(?=[#)])", Path(rutas["es"]).name, texto)
    texto = texto.replace(REPO + DOCS["README"][idioma], REPO + "README")
    texto = re.sub(r"(\]\((?:https?://github\.com/comunidad-tensorflow/)?[^()\s#]*)#[^()\s]+\)", lambda m: m.group(1) + ")"
                   if m.group(1) != "](" else "](#)", texto)
    texto = re.sub(r"(href=\"(?:" + re.escape(REPO) + r"[^\"#]*)?)#[^\"]*\"", r'\1#"', texto)
    texto = re.sub(r"(?<=[\n`])ENCORELAB_LANG=" + idioma + r" (?=bash examples/)", "", texto)   # la demo, en el idioma del documento
    texto = re.sub(r"(img\.shields\.io/badge/)[^\"?]*", r"\1x", texto)
    texto = re.sub(r"(img\.shields\.io/[^\"]*?label=)[^&\"]*", r"\1x", texto)
    return re.sub(r"(docs/assets/banner)(?:\.(?:en|pt))?\.png", r"\1.png", texto)


def elegir(nombre: str) -> list:
    """Los documentos con ese nombre, con o sin extensión; todos si no se pide ninguno."""
    n = Path(nombre).name
    n = re.sub(r"(?:\.(?:en|es|pt))?\.md$", "", n)
    return [d for d in DOCS if not nombre or d == nombre or d == n] or [d for d, r in DOCS.items() if nombre in r.values()]


def revisar(idioma: str, docs: list = None, excepciones: dict = None):
    """Compara esos documentos con el español. Devuelve (problemas, los que faltan, el motor)."""
    if excepciones is None:
        excepciones = pa._json(pa.DATOS / "docs_excepciones.json")
    motor, faltan = pa.Motor(idioma, excepciones=excepciones), []
    for doc in docs or list(DOCS):
        rutas = DOCS[doc]
        if not (RAIZ / rutas[idioma]).is_file():
            faltan.append(doc)
            continue
        (es, n), (tr, m) = (sin_selector((RAIZ / rutas[i]).read_text(encoding="utf-8")) for i in ("es", idioma))
        motor.comparar_md(rutas[idioma], _comparable(es, "es"), _comparable(tr, idioma), n, m)
    return motor.problemas, faltan, motor


def main(argv: list = None) -> int:
    ap = argparse.ArgumentParser(description="Compara los documentos de un idioma con los de español y revisa los enlaces.")
    ap.add_argument("que", choices=("en", "pt", "enlaces", "selector"))
    ap.add_argument("documento", nargs="?", default="", help=f"uno solo: {', '.join(DOCS)}")
    a = ap.parse_args(argv)
    docs = elegir(a.documento)
    if not docs:
        print(f"✗ No hay un documento «{a.documento}». Elige: {', '.join(DOCS)}.")
        return 1
    if a.que == "selector":
        cambiados = escribir_selector()
        print("\n".join(f"✓ {r}" for r in cambiados) or "✓ Los botones ya estaban bien en todos.")
        return 0
    if a.que == "enlaces":
        rutas = [r for d in docs for r in DOCS[d].values()] + ([] if a.documento else list(COMUNIDAD) + ["CHANGELOG.md"])
        malos = [x for r in rutas if (RAIZ / r).is_file() for x in enlaces_malos(r)]
        print("\n".join(malos + [f"\n✗ {len(malos)} por corregir."]) if malos else "✓ Todos los enlaces y las anclas llegan.")
        return 1 if malos else 0
    problemas, faltan, motor = revisar(a.que, docs)
    for p in problemas:
        print(pa.decir(p))
    malos = [x for d in docs if d not in faltan for x in enlaces_malos(DOCS[d][a.que])]
    print("\n".join(malos))
    if a.documento and faltan:
        print(f"✗ {faltan[0]} todavía no está en {a.que}: {DOCS[faltan[0]][a.que]}")
        return 1
    total = len(problemas) + len(malos)
    print(f"✗ {total} por corregir." if total else f"✓ {len(docs) - len(faltan)} documentos de «{a.que}» sin nada que corregir.")
    if motor.permitidos:
        print(f"· {motor.permitidos} avisos permitidos en tests/datos/docs_excepciones.json.")
    if faltan:
        print(f"· Sin traducir todavía: {', '.join(faltan)}.")
    return 1 if total else 0


if __name__ == "__main__":
    for s in (sys.stdout, sys.stderr):
        if hasattr(s, "reconfigure"):
            s.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
