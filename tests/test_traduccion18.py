"""1.8: cada idioma que viene con el programa trae lo mismo que el español, con la misma forma.

El español es el original. Un idioma nuevo (una carpeta en ``encorelab/locales/``) pasa por estas pruebas en cuanto
existe, esté publicado o no. No miran si la traducción suena bien: miran lo que rompe el programa o cambia lo que hace.
La guía para quien traduce está en ``i18n/TRADUCIR.md``.

Las excepciones van en ``tests/datos/traduccion_excepciones.json``: ``{"<idioma>": {"<módulo>.<clave>": "motivo"}}``.
"""
from __future__ import annotations

import json
import re
import unicodedata
from pathlib import Path

import pytest

import encorelab
from encorelab import idioma

LOCALES = Path(encorelab.__file__).resolve().parent / "locales"
BASE = LOCALES / "es"
OTROS = sorted(p.name for p in LOCALES.iterdir() if p.is_dir() and p.name != "es" and (p / "mensajes").is_dir())
EXCEPCIONES_ARCHIVO = Path(__file__).parent / "datos" / "traduccion_excepciones.json"
EXCEPCIONES = json.loads(EXCEPCIONES_ARCHIVO.read_text(encoding="utf-8")) if EXCEPCIONES_ARCHIVO.is_file() else {}

pytestmark = pytest.mark.parametrize("codigo", OTROS or [pytest.param("ninguno", marks=pytest.mark.skip(
    reason="todavía no hay otro idioma en encorelab/locales/"))])

_HUECO = re.compile(r"\{([A-Za-z_][A-Za-z0-9_]*)\}")
# Lo que nunca se traduce (sección 7 de i18n/INVENTARIO.md) y se puede reconocer por su forma.
_FIJO = [
    re.compile(r"(?<![\w-])--[a-z][a-z0-9-]*"),                                   # opciones: --lang, --by
    re.compile(r"(?<![\w/.])/encore[a-z-]*"),                                      # comandos del asistente: /encoreloop
    re.compile(r"\bencorelab(?: [a-z][a-z-]+)+"),                                  # comandos: encorelab decide add
    re.compile(r"[\w./-]*\w\.(?:md|json|py|sh|ps1|sql|ya?ml|toml|cmd|feature|bak)\b"),   # archivos: state.json
    re.compile(r"\b[a-z][a-z0-9]*(?:_[a-z0-9]+)+\b"),                              # claves: target_path, answer_mode
]
_ENTRE_ANGULOS = re.compile(r"<[^<>\n]*>")          # los huecos de un ejemplo (<archivo>) sí se traducen
_SUBCOMANDO = re.compile(r"\bencorelab((?: [a-z][a-z-]+)+)")


def _mensajes(codigo: str) -> dict:
    return {f.stem: json.loads(f.read_text(encoding="utf-8")) for f in sorted((LOCALES / codigo / "mensajes").glob("*.json"))}


def _pares(codigo: str):
    """(clave completa, texto en español, texto traducido) de todo lo que está en los dos."""
    es, otro = _mensajes("es"), _mensajes(codigo)
    return [(f"{mod}.{k}", v, otro[mod][k]) for mod, textos in es.items() if mod in otro
            for k, v in textos.items() if isinstance(otro[mod].get(k), str)]


def _sin(codigo: str, malos: list) -> list:
    ok = EXCEPCIONES.get(codigo, {})
    return [m for m in malos if m.split(" ", 1)[0].rstrip(":") not in ok]


def _comandos_reales() -> set:
    """Los comandos y subcomandos que existen: «encorelab decide» sí; «encorelab instalado», que es una frase, no."""
    import argparse
    from encorelab import cli
    out = set()

    def walk(p, nombre):
        out.add(nombre)
        for a in p._actions:
            if isinstance(a, argparse._SubParsersAction):
                for k, sp in a.choices.items():
                    walk(sp, f"{nombre} {k}")
    walk(cli.build_parser(), "encorelab")
    return out


def _fijos(texto: str, comandos: set) -> set:
    """Las piezas de un texto que no se traducen: opciones, comandos, archivos y claves con guion bajo."""
    limpio = _HUECO.sub(" ", _ENTRE_ANGULOS.sub(" ", texto))
    out = set()
    for rx in _FIJO:
        for m in rx.finditer(limpio):
            pieza = m.group(0)
            if rx is _FIJO[2]:                       # de «encorelab decide add ahora», solo lo que es comando de verdad
                palabras = pieza.split()
                while len(palabras) > 1 and " ".join(palabras) not in comandos:
                    palabras.pop()
                if len(palabras) < 2:
                    continue
                pieza = " ".join(palabras)
            out.add(pieza)
    return out


def _simbolos(texto: str) -> list:
    """Los signos que son señal y no palabra: emojis, vistos, flechas y el punto medio que separa."""
    return sorted(c for c in texto if c in "→·•" or unicodedata.category(c) == "So")


# ------------------------------------------------------------------ los mismos textos
def test_trae_los_mismos_archivos_y_las_mismas_claves_en_el_mismo_orden(codigo):
    es, otro = _mensajes("es"), _mensajes(codigo)
    assert sorted(otro) == sorted(es), (f"archivos de más: {sorted(set(otro) - set(es))}; "
                                         f"faltan: {sorted(set(es) - set(otro))}")
    for mod in es:
        assert all(isinstance(v, str) and v.strip() for v in otro[mod].values()), f"{mod}: un texto vacío o que no es texto"
        faltan, sobran = [k for k in es[mod] if k not in otro[mod]], [k for k in otro[mod] if k not in es[mod]]
        assert not faltan and not sobran, f"{mod}: faltan {faltan[:8]}; sobran {sobran[:8]}"
        assert list(otro[mod]) == list(es[mod]), f"{mod}: las claves van en el mismo orden que en español"


def test_cada_texto_trae_los_mismos_datos(codigo):
    """Un dato que falta se pierde en pantalla; uno de más o una llave suelta puede botar el programa."""
    malos = [f"{clave}: español {sorted(set(_HUECO.findall(es)))}, aquí {sorted(set(_HUECO.findall(tr)))}"
             for clave, es, tr in _pares(codigo) if set(_HUECO.findall(es)) != set(_HUECO.findall(tr))]
    malos += [f"{clave}: llaves sueltas" for clave, es, tr in _pares(codigo)
              if _HUECO.sub("", tr).count("{") != _HUECO.sub("", es).count("{")
              or _HUECO.sub("", tr).count("}") != _HUECO.sub("", es).count("}")]
    assert not _sin(codigo, malos), "\n".join(_sin(codigo, malos)[:30])


def test_cada_texto_conserva_sus_bordes_y_sus_lineas(codigo):
    """Los espacios y saltos de línea del principio y del final son parte del dibujo: el código pega textos entre sí."""
    def bordes(s):
        return re.match(r"\s*", s).group(0), re.search(r"\s*$", s).group(0)
    malos = [f"{clave}: cambian los espacios del borde" for clave, es, tr in _pares(codigo) if bordes(es) != bordes(tr)]
    malos += [f"{clave}: {es.count(chr(10))} saltos de línea en español, {tr.count(chr(10))} aquí"
              for clave, es, tr in _pares(codigo) if es.count("\n") != tr.count("\n")]
    assert not _sin(codigo, malos), "\n".join(_sin(codigo, malos)[:30])


def test_lo_que_no_se_traduce_sigue_igual(codigo):
    """Opciones, comandos, nombres de archivo y claves se citan tal cual (regla 7 del glosario)."""
    comandos = _comandos_reales()
    malos = []
    for clave, es, tr in _pares(codigo):
        faltan = sorted(_fijos(es, comandos) - _fijos(tr, comandos) - {p for p in _fijos(es, comandos) if p in tr})
        if faltan:
            malos.append(f"{clave}: falta tal cual {faltan}")
    assert not _sin(codigo, malos), "\n".join(_sin(codigo, malos)[:30])


def test_los_signos_que_son_senal_quedan_iguales(codigo):
    malos = [f"{clave}: español {''.join(_simbolos(es))!r}, aquí {''.join(_simbolos(tr))!r}"
             for clave, es, tr in _pares(codigo) if _simbolos(es) != _simbolos(tr)]
    assert not _sin(codigo, malos), "\n".join(_sin(codigo, malos)[:30])


def test_sin_raya_larga_donde_el_espanol_no_la_trae(codigo):
    malos = [f"{clave}: raya larga" for clave, es, tr in _pares(codigo)
             if any(tr.count(r) > es.count(r) for r in "—–")]
    assert not _sin(codigo, malos), "\n".join(_sin(codigo, malos)[:30])


def test_los_textos_del_lanzador_de_windows_van_sin_tildes(codigo):
    """cmd lee los .cmd con la página de códigos de la consola: solo letras, números y signos de ASCII."""
    malos = [f"{clave}: {tr!r}" for clave, es, tr in _pares(codigo)
             if clave.startswith("export.shim_cmd.") and not tr.isascii()]
    assert not malos, "\n".join(malos)


def test_casi_nada_quedo_sin_traducir(codigo):
    """Un texto largo idéntico al español casi siempre es uno que se pasó por alto."""
    largos = [(clave, es, tr) for clave, es, tr in _pares(codigo) if len(re.findall(r"[^\W\d_]{3,}", es)) >= 6]
    iguales = [clave for clave, es, tr in largos if es == tr and clave not in EXCEPCIONES.get(codigo, {})]
    assert len(iguales) <= len(largos) * 0.01, "textos idénticos al español:\n" + "\n".join(iguales[:30])


# ------------------------------------------------------------------ los textos largos
def test_trae_las_mismas_plantillas_con_los_mismos_datos(codigo):
    es = {f.name: f.read_text(encoding="utf-8") for f in sorted((BASE / "plantillas").iterdir())}
    carpeta = LOCALES / codigo / "plantillas"
    otro = {f.name: f.read_bytes() for f in sorted(carpeta.iterdir())} if carpeta.is_dir() else {}
    assert sorted(otro) == sorted(es), f"plantillas de más: {sorted(set(otro) - set(es))}; faltan: {sorted(set(es) - set(otro))}"
    comandos = _comandos_reales()
    for nombre, original in es.items():
        assert otro[nombre].endswith(b"\n") and b"\r" not in otro[nombre], f"{nombre}: termina en un salto de línea, sin \\r"
        tr = otro[nombre].decode("utf-8")
        assert set(_HUECO.findall(tr)) == set(_HUECO.findall(original)), f"{nombre}: los datos {{así}} son los mismos"
        for forma, que in ((r"(?m)^#{1,6} ", "títulos"), (r"(?m)^```", "bloques de código"), (r"(?m)^\s*[-*] ", "viñetas"),
                           (r"(?m)^\s*\d+\. ", "pasos numerados"), (r"(?m)^\|", "filas de tabla")):
            assert len(re.findall(forma, tr)) == len(re.findall(forma, original)), f"{nombre}: cambia el número de {que}"
        faltan = sorted(p for p in _fijos(original, comandos) if p not in tr)
        assert not faltan, f"{nombre}: falta tal cual {faltan}"
        assert all(tr.count(r) <= original.count(r) for r in "—–"), f"{nombre}: raya larga"


# ------------------------------------------------------------------ lo que el programa entiende
# Tablas donde la clave también es una palabra del idioma («archivo»: «archivos», «del»: «de»): se compara el tipo de
# sus valores, no las claves.
_POR_PALABRA = {("filtro", "contracciones"), ("filtro", "se_juntan"), ("filtro", "archivo", "nombres"),
                ("filtro", "comando", "nombres")}


def _forma(valor, camino=()):
    if isinstance(valor, dict):
        if camino in _POR_PALABRA:
            return {"una palabra": "str"} if all(isinstance(v, str) for v in valor.values()) else "mal"
        return {k: _forma(v, (*camino, k)) for k, v in valor.items()}
    return type(valor).__name__


def test_las_tablas_de_lectura_tienen_la_misma_forma(codigo):
    """Cada idioma trae sus propias palabras, en las mismas tablas. Un idioma publicado las trae todas."""
    carpeta = LOCALES / codigo / "lectura"
    if not carpeta.is_dir() and codigo not in idioma.PUBLICADOS:
        pytest.skip("este idioma todavía no trae tablas de lectura")
    es = {f.name: json.loads(f.read_text(encoding="utf-8")) for f in sorted((BASE / "lectura").glob("*.json"))}
    otro = {f.name: json.loads(f.read_text(encoding="utf-8")) for f in sorted(carpeta.glob("*.json"))}
    assert sorted(otro) == sorted(es), f"tablas de más: {sorted(set(otro) - set(es))}; faltan: {sorted(set(es) - set(otro))}"
    for nombre in es:
        assert _forma(otro[nombre]) == _forma(es[nombre]), f"{nombre}: las mismas claves y el mismo tipo de valor"
