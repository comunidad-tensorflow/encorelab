#!/usr/bin/env python3
"""Compara las skills de un idioma con las de español y dice qué se perdió o cambió al traducir.

Uso, desde la raíz del repositorio (no hace falta instalar nada):

    python tests/paridad_agentes.py en core/discovery/encore-scout     una skill
    python tests/paridad_agentes.py en encore-scout                    la misma, solo con su nombre
    python tests/paridad_agentes.py pt core/discovery                  un equipo
    python tests/paridad_agentes.py pt                                 todo lo que ya está traducido

Dice el archivo, la línea, la regla y qué falta. Sale con 0 si no hay nada que corregir y con 1 si lo hay. Las skills que
todavía no están en ese idioma se cuentan, pero no son un problema. Solo lo son si pides una por su nombre.

No mira si la traducción suena bien: mira lo que rompe el trabajo del agente. Es el mismo motor que usa
``tests/test_agentes18.py``. Sus tablas están en ``tests/datos/``:

- ``huecos.json``: los huecos de los ejemplos (``<archivo>``), los nombres, los rótulos y los términos que sí se
  traducen, con su inglés y su portugués.
- ``restos_espanol.json``: palabras del español que no existen en el otro idioma, los falsos amigos y las formas de
  Portugal.
- ``agentes_excepciones.json``: lo que se permite, por idioma, archivo y regla, con su motivo.
"""
from __future__ import annotations

import argparse
import fnmatch
import json
import re
import sys
import unicodedata
from collections import Counter, namedtuple
from functools import lru_cache
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
LOCALES = RAIZ / "encorelab" / "locales"
DATOS = Path(__file__).resolve().parent / "datos"

# Cada regla con lo que revisa. Son los nombres que se usan en agentes_excepciones.json.
REGLAS = {
    "archivos": "los mismos archivos",
    "bytes": "lo que no lleva texto queda con los mismos bytes",
    "encabezado": "el mismo encabezado YAML",
    "descripcion": "description y short_description",
    "codigo": "comandos, opciones, rutas, archivos, claves y cifras, y lo que se prohíbe",
    "huecos": "los huecos de los ejemplos, con la tabla",
    "estructura": "títulos, tablas, viñetas, pasos, párrafos y bloques de código",
    "simbolos": "los signos que son señal",
    "marcas": "las marcas ocultas",
    "identificadores": "C-, D-, RF- y los demás",
    "enlaces": "los enlaces a otros archivos",
    "titulos": "los títulos que se citan existen",
    "raya": "sin raya larga",
    "comillas": "sin « »",
    "restos": "sin restos de español",
    "portugal": "sin formas de Portugal, sin «tu» y con el género del glosario",
    "largo": "ningún párrafo perdió la mitad ni una frase",
    "mensajes": "los mensajes, rótulos y nombres del programa, como los escribe el programa, y los términos del glosario",
    "parrafos": "los párrafos repetidos, con la tabla de i18n/parrafos.json (lo revisa i18n/parrafos.py)",
}

Problema = namedtuple("Problema", "archivo linea regla texto")
Resultado = namedtuple("Resultado", "problemas revisadas faltan permitidos sin_uso")
Bloque = namedtuple("Bloque", "tipo nivel cita linea texto extra lineas")

_NOMBRE_TIPO = {"titulo": "un título", "codigo": "un bloque de código", "fila": "una fila de tabla", "vineta": "una viñeta",
                "paso": "un paso numerado", "parrafo": "un párrafo", "linea": "una línea separadora",
                "oculto": "un comentario oculto"}
_TEXTO = {".md", ".yaml", ".yml", ".json", ".toml", ".feature"}
_SCRIPTS_CON_TEXTO = {"command-metadata.json"}    # lo único de scripts/ de vendored que lee una persona


def _leer(p: Path) -> str:
    return p.read_text(encoding="utf-8")


@lru_cache(maxsize=None)
def _json(p: Path):
    return json.loads(_leer(p)) if p.is_file() else {}


def _junta(s: str) -> str:
    return " ".join(s.split())


def _corta(s: str, n: int = 60) -> str:
    s = _junta(s)
    return s if len(s) <= n else s[: n - 1].rstrip() + "…"


# ------------------------------------------------------------------ partir un Markdown en bloques
_CERCA = re.compile(r"^(\s*)(`{3,}|~{3,})\s*([^`\s]*)[^`]*$")
_TITULO = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")
_VINETA = re.compile(r"^(\s*)([-*+])\s+(.*)$")
_PASO = re.compile(r"^(\s*)(\d+(?:\.\d+)*[a-z]?)[.)]\s+(.*)$")
_LINEA = re.compile(r"^\s*(?:-{3,}|\*{3,}|_{3,})\s*$")
_CITA = re.compile(r"^\s{0,3}>\s?")


def _celdas(fila: str) -> list:
    """Las celdas de una fila de tabla. Un «|» entre acentos graves o escapado no separa."""
    limpia = re.sub(r"(`+)(?!`).+?(?<!`)\1(?!`)", lambda m: "`" * len(m.group(0)), fila.strip())
    limpia = limpia.replace("\\|", "  ")
    fila = fila.strip()
    cortes = [i for i, c in enumerate(limpia) if c == "|"]
    bordes = [-1, *cortes, len(fila)]
    celdas = [fila[a + 1:b].strip() for a, b in zip(bordes, bordes[1:])]
    if celdas and not celdas[0]:
        celdas = celdas[1:]
    if celdas and not celdas[-1]:
        celdas = celdas[:-1]
    return celdas


def partir(texto: str, desde: int = 1) -> list:
    """Los bloques de un Markdown, en orden. Una línea partida a 120 columnas se junta con la que sigue."""
    bloques, abierto, sangrias = [], None, []

    def cerrar():
        nonlocal abierto
        if abierto:
            tipo, nivel, cita, linea, partes, extra = abierto
            bloques.append(Bloque(tipo, nivel, cita, linea, " ".join(p.strip() for _, p in partes).strip(), extra,
                                  tuple(partes)))
        abierto = None

    lineas = texto.split("\n")
    i = 0
    while i < len(lineas):
        cruda, n = lineas[i], desde + i
        cita = 0
        linea = cruda
        while _CITA.match(linea):
            linea = _CITA.sub("", linea, count=1)
            cita += 1
        m = _CERCA.match(linea)
        if m:
            cerrar()
            marca, etiqueta, dentro = m.group(2), m.group(3), []
            i += 1
            while i < len(lineas):
                fin = lineas[i]
                for _ in range(cita):
                    fin = _CITA.sub("", fin, count=1)
                if re.match(r"^\s*" + re.escape(marca[0]) + "{" + str(len(marca)) + r",}\s*$", fin):
                    break
                dentro.append((desde + i, fin))
                i += 1
            bloques.append(Bloque("codigo", 0, bool(cita), n, "\n".join(t for _, t in dentro), etiqueta.lower(),
                                  tuple(dentro)))
            i += 1
            continue
        if not linea.strip():
            cerrar()
            i += 1
            continue
        if linea.lstrip().startswith("<!--") and not (abierto and "-->" in linea):
            cerrar()
            partes = [(n, linea)]
            while "-->" not in lineas[i] and i + 1 < len(lineas):
                i += 1
                partes.append((desde + i, lineas[i]))
            abierto = ["oculto", 0, bool(cita), n, partes, ""]
            cerrar()
            i += 1
            continue
        m = _TITULO.match(linea)
        if m:
            cerrar()
            sangrias = []
            bloques.append(Bloque("titulo", len(m.group(1)), bool(cita), n, m.group(2), "", ((n, m.group(2)),)))
            i += 1
            continue
        if _LINEA.match(linea) and not (abierto and abierto[0] == "parrafo"):
            cerrar()
            bloques.append(Bloque("linea", 0, bool(cita), n, "", "", ()))
            i += 1
            continue
        if linea.lstrip().startswith("|"):
            cerrar()
            celdas = _celdas(linea)
            bloques.append(Bloque("fila", len(celdas), bool(cita), n, linea.strip(), "", ((n, linea.strip()),)))
            i += 1
            continue
        m = _VINETA.match(linea) or _PASO.match(linea)
        if m:
            cerrar()
            sangria = len(m.group(1).expandtabs(4))
            while sangrias and sangria < sangrias[-1]:
                sangrias.pop()
            if not sangrias or sangria > sangrias[-1]:
                sangrias.append(sangria)
            tipo = "paso" if m.group(2)[0].isdigit() else "vineta"
            casilla = re.match(r"\[[ xX]\]", m.group(3))
            extra = m.group(2) if tipo == "paso" else (casilla.group(0).lower() if casilla else "")
            abierto = [tipo, len(sangrias), bool(cita), n, [(n, m.group(3))], extra]
            i += 1
            continue
        if abierto and abierto[2] == bool(cita):
            abierto[4].append((n, linea))
        else:
            cerrar()
            if not linea[:1].isspace():
                sangrias = []
            abierto = ["parrafo", 0, bool(cita), n, [(n, linea)], ""]
        i += 1
    cerrar()
    return bloques


def encabezado(texto: str) -> tuple:
    """(líneas del encabezado YAML, el resto, en qué línea empieza el resto)."""
    lineas = texto.split("\n")
    if lineas and lineas[0].strip() == "---":
        for i in range(1, len(lineas)):
            if lineas[i].strip() == "---":
                return lineas[1:i], "\n".join(lineas[i + 1:]), i + 2
    return [], texto, 1


def claves_yaml(lineas: list, desde: int = 2) -> list:
    """(camino de la clave, valor como está escrito, línea). Un valor de varias líneas se junta."""
    out, pila, bloque = [], [], None
    for i, l in enumerate(lineas):
        sangria = len(l) - len(l.lstrip())
        if bloque is not None and (not l.strip() or sangria > bloque):
            out[-1][1] += "\n" + l.strip()
            continue
        bloque = None
        if not l.strip() or l.lstrip().startswith("#"):
            continue
        m = re.match(r"^(\s*)((?:- )?)([\"']?[\w./$@-]+[\"']?):(?:\s+(.*?))?\s*$", l)
        if not m:
            if out:
                out.append([out[-1][0] + "[]", l.strip(), desde + i])
            continue
        sangria = len(m.group(1)) + len(m.group(2))
        while pila and pila[-1][0] >= sangria:
            pila.pop()
        pila.append((sangria, m.group(3).strip("\"'")))
        valor = m.group(4) or ""
        out.append([".".join(k for _, k in pila), valor, desde + i])
        if re.fullmatch(r"[|>][+-]?\d*", valor):
            bloque = len(m.group(1))
    return [tuple(x) for x in out]


def valor_yaml(v: str) -> str:
    v = v.strip()
    if len(v) >= 2 and v[0] == v[-1] == '"':
        return v[1:-1].replace('\\"', '"').replace("\\\\", "\\")
    if len(v) >= 2 and v[0] == v[-1] == "'":
        return v[1:-1].replace("''", "'")
    return re.sub(r"^[|>][+-]?\d*\n", "", v)


def _yaml_roto(v: str) -> str:
    """Por qué un valor de una línea no se puede leer como YAML, o vacío si está bien."""
    v = re.sub(r"(?:^|(?<=[\"'\w\]}>]))\s+#\s.*$", "", v.strip())
    if not v or v[0] in "[{|>":
        return ""
    if v[0] == '"':
        return "" if re.fullmatch(r'"(?:[^"\\]|\\.)*"', v) else "las comillas no cierran o hay una sin escapar (\\\")"
    if v[0] == "'":
        return "" if re.fullmatch(r"'(?:[^']|'')*'", v) else "las comillas simples no cierran o hay una sin repetir"
    if ": " in v or v[0] in "&*!%@`":
        return "lleva «: » o un signo especial: va entre comillas dobles"
    return ""


# ------------------------------------------------------------------ las piezas que no se traducen
_ACENTOS = re.compile(r"(?<!`)(`+)(?!`)(.+?)(?<!`)\1(?!`)", re.S)
_ANGULOS = re.compile(r"<(?![!/])[^<>\n]{1,160}>")
_ENLACE = re.compile(r"(?<!!)\[([^\[\]]*)\]\(([^()\s]+(?:\([^()]*\))?[^()\s]*)\)|!\[([^\[\]]*)\]\(([^()\s]+)\)")
_URL = re.compile(r"(?:https?|file)://[^\s)\]>»\"”`]*[^\s)\]>»\"”`.,;:]")
_OCULTA = re.compile(r"<!--.*?-->", re.S)
_ID = re.compile(r"(?<![\w-])[A-Z]{1,3}-[a-z][a-z0-9_-]*-\d+|(?<![\w-])(?:[A-Z]{1,6}-)+(?:\d[\w.]*|N{1,4}\b|X{1,4}\b|#+|(?=…|\*|<|`|\{|\s|[,.;)]))")
_EXT = ("md|json|jsonl|py|sh|ps1|sql|ya?ml|toml|cmd|feature|bak|html?|css|jsx?|tsx?|mjs|svg|png|jpe?g|webp|gif|pdf|csv|xlsx?|"
        "env|lock|txt|xml|dfm|pas|cs|java|php|rb|go|vue|svelte|log|ini|cfg|prisma|dbml|mmd|docx?|woff2|zip")
_FIJO = [
    ("codigo", re.compile(r"(?<![\w-])--[a-z][a-z0-9-]*")),                                   # --by
    ("codigo", re.compile(r"(?<![\w/.>*}-])/encore[a-z-]*(?![\w/])")),                          # /encoreloop
    ("codigo", re.compile(r"(?<![\w/.])[\w./*-]*\w\.(?:" + _EXT + r")\b(?!\()")),               # state.json
    ("codigo", re.compile(r"(?<![\w/.<>}-])[._][A-Za-z][\w-]*(?:/[\w.*-]+)*/?")),                  # _encore_sdd/, .encorelab/x
    ("codigo", re.compile(r"(?<![\w.-])[a-z][a-z0-9]*(?:_[a-z0-9]+)+(?![\w-]*[áéíóúñ])\b")),       # target_path
    ("codigo", re.compile(r"(?<![\w.-])[a-z]+(?:[A-Z][a-z0-9]+)+\b")),                           # allowLegacyEdits
    ("codigo", re.compile(r"\b[A-Z][A-Z0-9]*(?:_[A-Z0-9]+)+\b")),                                 # NAV_LINKS
    ("codigo", re.compile(r"(?<![\w-])encore-[a-z0-9-]*[a-z0-9]\b(?![/.])")),                    # encore-scout
    ("codigo", re.compile(r"\{\{[^{}\n]+\}\}")),                                                # {{project_name}}
    ("codigo", _URL),
    ("identificadores", _ID),
]
_SIGNOS = "→←↑↓↔⇒⇐↳·•≤≥≠≈±×"


@lru_cache(maxsize=None)
def nombres_de_comandos(raiz: Path = RAIZ) -> frozenset:
    """Los nombres de comandos y subcomandos, leídos de cli.py sin importarlo."""
    p = raiz / "encorelab" / "cli.py"
    return frozenset(re.findall(r"""add_parser\(\s*["']([a-z][a-z0-9-]*)["']""", _leer(p))) if p.is_file() else frozenset()


def _comandos(texto: str) -> set:
    """«encorelab decide add», con las palabras que son comandos de verdad."""
    reales, out = nombres_de_comandos(), set()
    for m in re.finditer(r"(?<![\w./-])encorelab((?: [a-z][a-z-]*)+)", texto):
        palabras = []
        for p in m.group(1).split():
            if p not in reales:
                break
            palabras.append(p)
        if palabras:
            out.add("encorelab " + " ".join(palabras))
    return out


def _piezas(texto: str, comandos: bool = True) -> set:
    """(regla, pieza) de todo lo que se cita tal cual y se reconoce por su forma."""
    limpio = _ANGULOS.sub(" ", texto).replace("**", " ")
    limpio = re.sub(r"(?<![\w/])_([^_\n]*\s[^_\n]*)_(?![\w/])", r"\1", limpio)      # _una frase en cursiva_ no es una ruta
    out = set()
    for regla, rx in _FIJO:
        for m in rx.finditer(limpio):
            pieza = m.group(0)
            if rx is _FIJO[2][1] and re.fullmatch(r"(?:\d+\.)+\w+|[pP]\.ej|e\.g|i\.e", pieza):
                continue
            out.add((regla, pieza))
    if comandos:
        out |= {("codigo", c) for c in _comandos(limpio)}
    return out


def _signos(texto: str) -> Counter:
    """Los signos que son señal: emojis, vistos, flechas. Las líneas de un dibujo (│ ─) no cuentan."""
    return Counter(c for c in texto if c in _SIGNOS
                   or (unicodedata.category(c) == "So" and not "\u2500" <= c <= "\u25ff") or c in "○●◆◇■□▲▼▶◀")


def _cifras(texto: str) -> set:
    """Los números de un texto, sin sus separadores: 1.024 y 1,024 son el mismo."""
    texto = _ANGULOS.sub(" ", re.sub(r"\d{1,3}(?:\.\d{3}){2}-[\dkK]|\d{3}\.\d{3}\.\d{3}-\d\d", " ", texto))
    out = set()
    for m in re.finditer(r"(?<![\w.,#-])\d+(?:[.,]\d+)*(?![\w-]*[a-z])", texto):
        n = re.sub(r"[.,]", "", m.group(0))
        if len(n) <= 6:
            out.add(n)
    return out


# ------------------------------------------------------------------ el motor
class Motor:
    def __init__(self, idioma: str, locales: Path = LOCALES, datos: Path = DATOS, excepciones: dict = None):
        self.idioma, self.locales = idioma, Path(locales)
        self.es, self.otro = self.locales / "es" / "skills", self.locales / idioma / "skills"
        huecos = _json(datos / "huecos.json")
        self.huecos = {k: v[idioma] if isinstance(v[idioma], list) else [v[idioma]]
                       for parte in ("huecos", "sueltos") for k, v in huecos.get(parte, {}).items()}
        self.rotulos = {k: v[idioma] if isinstance(v[idioma], list) else [v[idioma]]
                        for k, v in huecos.get("rotulos", {}).items()}
        self.terminos = {k: v[idioma] if isinstance(v[idioma], list) else [v[idioma]]
                         for k, v in huecos.get("terminos", {}).items()}
        restos = _json(datos / "restos_espanol.json")
        self.falsos = [(re.compile(rf"(?i)(?<![\w-])(?:{es})(?![\w-])"), re.compile(rf"(?i)(?<![\w-])(?:{mal})(?![\w-])"), bien)
                       for es, mal, bien in restos.get("falsos_amigos", {}).get(idioma, [])]
        self.de_portugal = [(re.compile(rf"(?i)(?<![\w-])(?:{mal})(?![\w-])"), bien)
                            for mal, bien in restos.get("frases_portugal", [])] if idioma == "pt" else []
        self.palabras = set(" ".join(restos.get(idioma, [])).split())
        self.portugal = {k: v for k, v in restos.get("portugal", {}).items()} if idioma == "pt" else {}
        self.tambien = set(" ".join(restos.get("tambien", {}).get(idioma, [])).split())
        self.fijas = set(" ".join(restos.get("claves_fijas", [])).split())
        self.espanol = {p for lista in ("espanol", "en", "pt") for p in " ".join(restos.get(lista, [])).split()}
        todas = _json(datos / "agentes_excepciones.json") if excepciones is None else excepciones
        self.excepciones = todas.get(idioma, {})
        self.usadas, self.problemas, self.permitidos = set(), [], 0
        self._rx_huecos = self._arma_rx()
        self._titulos, self._indices, self._claves = {}, {}, {}
        self._patrones = {}

    # ---------------------------------------------------------------- avisos
    def aviso(self, archivo: str, linea: int, regla: str, texto: str):
        for patron, reglas in self.excepciones.items():
            if not fnmatch.fnmatchcase(archivo, patron):
                continue
            permitido = reglas.get(regla)
            if isinstance(permitido, str):
                self.usadas.add((patron, regla, ""))
                self.permitidos += 1
                return
            for trozo in permitido or {}:
                if trozo in texto:
                    self.usadas.add((patron, regla, trozo))
                    self.permitidos += 1
                    return
        p = Problema(archivo, linea, regla, texto)
        if p not in self.problemas:
            self.problemas.append(p)

    # ---------------------------------------------------------------- huecos
    def _arma_rx(self):
        def rx(k):
            e = re.escape(k)
            return (r"(?<![\w<-])" if k[:1].isalnum() else "") + e + (r"(?![\w>-])" if k[-1:].isalnum() else "")
        claves = sorted(self.huecos, key=len, reverse=True)
        return re.compile("|".join([rx(k) for k in claves] + [r"<(?![!/])[^<>\n]{1,160}>"]))

    def parece_espanol(self, texto: str) -> bool:
        """Si un texto es una frase o una palabra en español, y no una clave."""
        if re.search(r"[ñáéíóúÑÁÉÍÓÚ¿¡]|[^\W\d_]{3,} y [^\W\d_]{3,}", texto) or re.match(r"#{1,6} [^\W\d_]|- \*\*", texto):
            return True
        limpio = re.sub(r"[\w./*-]*[/_.=][\w./*=-]*|--[\w-]+", " ", texto)
        palabras = re.findall(r"[^\W\d_]{2,}(?:-[^\W\d_]+)*", limpio)
        if len(palabras) < 2:
            return bool(palabras) and palabras[0] not in self.fijas and palabras[0].lower() in self.espanol \
                and (palabras[0][:1].isupper() or re.match(r"[->] ", texto) is not None)
        return any(p.lower() in self.espanol and (p not in self.fijas or texto[:1].isupper()) for p in palabras)

    def quedo_en_espanol(self, texto: str) -> bool:
        """Si un texto trae una palabra que existe en español y no en el idioma de la traducción."""
        limpio = re.sub(r"[\w./*-]*[/_.=][\w./*=-]*|--[\w-]+", " ", texto)
        palabras = re.findall(r"[^\W\d_]{2,}(?:-[^\W\d_]+)*", limpio)
        return bool(self._ES_LETRAS.search(texto)) or len(palabras) > 1 and any(p.lower() in self.palabras for p in palabras)

    def patron(self, texto: str, sin_citas: bool = False) -> str:
        """Expresión regular de cómo se ve ese texto en el otro idioma: lo mismo, con los huecos de la tabla."""
        clave = (texto, sin_citas)
        if clave in self._patrones:
            return self._patrones[clave]
        out, pos = [], 0

        def fijo(t):
            if not sin_citas:
                return re.escape(t)
            partes = re.split(r"(\"[^\"]*\"|'[^']*'|«[^»]*»)", t)
            return "".join({'"': r"[\"“][^\"”]*[\"”]", "'": r"'[^']*'", "«": r"[\"“][^\"”]*[\"”]"}[p[0]]
                           if i % 2 and self.parece_espanol(p) else re.escape(p) for i, p in enumerate(partes))
        if sin_citas:                       # una cita que trae un hueco adentro («<motivo>») también es texto libre
            texto = re.sub(r"\"([^\"]*<[^\"]*)\"", lambda m: '"ñ"' if self.parece_espanol(m.group(1)) else m.group(0), texto)
        for m in self._rx_huecos.finditer(texto):
            out.append(fijo(texto[pos:m.start()]))
            h = m.group(0)
            if h in self.huecos:
                formas = [re.escape(v) for v in self.huecos[h]]
                if self.hueco_largo(h):       # la tabla da una forma; otra también vale, si no quedó en español
                    fija = re.match(r"\[[A-ZÁÉÍÓÚÑ]{2,}\b|.", h).group(0)
                    formas.append(f"(?!{re.escape(h)}){re.escape(fija)}" + r"[^<>\[\]\n]+" + re.escape(h[-1]))
                out.append("(?:" + "|".join(formas) + ")")
            elif self.hueco_libre(h):
                out.append(r"<[^<>\n]+>")
            else:
                out.append(re.escape(h))
            pos = m.end()
        out.append(fijo(texto[pos:]))
        p = re.sub(r"(?:\\ |\s)+", r"\\s+", "".join(out))
        p = re.sub(r"(language:\\s\+)es\b", r"\g<1>" + self.idioma, p)      # una skill dice en qué idioma está
        self._patrones[clave] = p
        return p

    @staticmethod
    def hueco_largo(h: str) -> bool:
        """Un hueco de más de tres palabras es una frase: hay varias formas buenas de traducirla."""
        return h[:1] in "<[" and len(re.findall(r"[^\W\d_]+", h)) > 3

    def falta_hueco(self, h: str, es: str, tr: str) -> bool:
        """Si un hueco de la tabla no está en la traducción, o sigue en español."""
        if any(v in tr for v in self.huecos[h]):
            return False
        rx = re.compile(r"<(?![!/])[^<>\n]+>" if h[:1] == "<" else r"\[[^\[\]\n]+\]")
        return not self.hueco_largo(h) or h in tr or len(rx.findall(tr)) < len(rx.findall(es))

    def contar_huecos(self, archivo: str, linea: int, es: str, tr: str, antes: int):
        """Que no se pierda un hueco de los que no están en la tabla. No repite lo que ya se avisó."""
        a, b = len(_ANGULOS.findall(es)), len(_ANGULOS.findall(tr))
        if b < a and not any(p.regla in ("huecos", "codigo") for p in self.problemas[antes:]):
            self.aviso(archivo, linea, "huecos", f"en español hay {a} huecos entre < > y aquí {b}")

    def hueco_libre(self, h: str) -> bool:
        """Un hueco en español que no está en la tabla. Los que llevan guion bajo o punto (<precio_maximo>) son claves."""
        dentro = h[1:-1]
        if h in self.huecos or not h.startswith("<") or re.fullmatch(r"[\w.\[\]*]*[_.][\w.\[\]*]*", dentro):
            return False
        return self.parece_espanol(dentro) or self.parece_espanol(dentro.replace("-", " ").replace("|", " ")) \
            or (len(dentro) > 2 and (dentro.lower() in self.espanol or dentro.lower() in self.solo_espanol[0]))

    def en_otro(self, texto: str) -> str:
        """Ese texto con los huecos cambiados por la primera forma de la tabla, para mostrarlo en un aviso."""
        return self._rx_huecos.sub(lambda m: self.huecos.get(m.group(0), [m.group(0)])[0], texto)

    # ---------------------------------------------------------------- comparar un trozo de texto
    def comparar_texto(self, archivo: str, linea: int, es: str, tr: str, tr_archivo: str = "", es_archivo: str = "",
                       lineas=()):
        """Las piezas de un texto en español tienen que estar en el traducido."""
        def donde(trozo):
            return next((n for n, t in lineas if trozo in t), linea)

        antes = len(self.problemas)
        # los enlaces
        for texto, destino, alt, imagen in _ENLACE.findall(es):
            d = destino or imagen
            if d.startswith("#") or "](" + d in tr or re.search(re.escape("](") + self.patron(d) + r"\)", tr):
                continue
            self.aviso(archivo, linea, "enlaces", f"falta el enlace a {d}")
        # lo que va entre acentos graves
        suyos = [_junta(m.group(2)) for m in _ACENTOS.finditer(tr)]
        quedan, libres, tr_junto = list(suyos), [], _junta(tr)
        vistos = set()
        for m in _ACENTOS.finditer(es):
            t = _junta(m.group(2))
            if t in vistos:
                continue
            vistos.add(t)
            iguales = [s for s in suyos if re.fullmatch(self.patron(t), s)]
            if not iguales and any(c in t for c in "\"'«"):
                iguales = [s for s in suyos if re.fullmatch(self.patron(t, True), s)]
            seccion = re.fullmatch(r"(\S+\.md) § (.+)", t)
            if not iguales and seccion:       # `archivo.md § Título`: el archivo es el mismo y el título, el traducido
                iguales = [s for s in suyos if s.startswith(seccion.group(1) + " § ")]
                debe = self.titulo_traducido(archivo, seccion.group(2), seccion.group(1))
                if iguales and debe and not any(s.endswith(" § " + debe) for s in iguales):
                    self.aviso(archivo, linea, "titulos", f"`{_corta(t)}`: en la traducción ese título es «{debe}»")
            if not iguales and self.es_mensaje(t):
                iguales = [s for s in suyos if self.cita_bien(t, s)]
            if iguales:
                s = self.sin_huecos(t)
                if t in iguales and self.parece_espanol(s) and self.quedo_en_espanol(s) and not self.es_clave(t):
                    self.aviso(archivo, donde(t), "restos", f"`{_corta(t)}` sigue en español")
                quedan = [s for s in quedan if s not in iguales]
                continue
            if self.parece_espanol(self.sin_huecos(t)) and not self.es_clave(t):
                libres.append(t)
                continue
            mal = self.hueco_mal(t, suyos)
            if mal:
                self.aviso(archivo, donde(mal), "huecos", f"`{_corta(mal)}` se escribe `{_corta(self.en_otro(t))}`")
                quedan = [s for s in quedan if s != mal]
                continue
            if re.fullmatch(self.patron(t), tr_junto) or self.suelto_en(t, tr_junto):
                self.aviso(archivo, donde(t), "codigo", f"`{_corta(t)}` perdió sus acentos graves")
                continue
            regla = "identificadores" if _ID.fullmatch(t) else "codigo"
            self.aviso(archivo, linea, regla, f"falta `{_corta(self.en_otro(t))}`")
        quedan = [q for q in quedan if q not in es]
        if len(quedan) < len(libres):
            faltan = [t for t in libres if not self.es_mensaje(t)] or libres
            self.aviso(archivo, linea, "codigo", f"falta entre acentos graves, traducido: `{_corta(faltan[-1])}`")
        # las piezas del texto libre y de lo que no lleva acentos graves
        prosa_es = _ENLACE.sub(r" \1\3 ", _ACENTOS.sub(" ", es))
        for regla, pieza in sorted(set().union(_piezas(prosa_es, False), *(_piezas(t) for t in libres))):
            if pieza not in tr and not re.search(self.patron(pieza), tr):
                self.aviso(archivo, linea, regla, f"falta {_corta(pieza)}")
        # comandos, opciones y rutas que el español no trae en ninguna parte
        for regla, pieza in sorted(set().union(*[_piezas(s) for s in quedan]) if quedan else ()):
            if es_archivo and regla == "codigo" and pieza not in es_archivo and not self.en_la_tabla(pieza) \
                    and re.match(r"--|/encore|encorelab |encore-|[._]\w|\w*_\w|.*\.\w+$", pieza):
                self.aviso(archivo, donde(pieza), "codigo", f"`{_corta(pieza)}` no está en el español")
        # los huecos fuera de los acentos graves
        for h in sorted(set(_ANGULOS.findall(prosa_es))):
            if h in self.huecos and self.falta_hueco(h, es, tr):
                self.aviso(archivo, donde(h), "huecos", self.como_va(h))
            elif h not in self.huecos and " " not in h and not self.parece_espanol(h) and h not in tr:
                self.aviso(archivo, linea, "codigo", f"falta {h}")
        for h in sorted(set(_ANGULOS.findall(tr))):
            if h in self.huecos and h not in self.huecos[h] and h in es:
                self.aviso(archivo, donde(h), "huecos", self.como_va(h))
        self.contar_huecos(archivo, linea, es, tr, antes)
        # las cifras
        suyas = _cifras(tr)
        faltan = sorted(c for c in _cifras(prosa_es) if c not in suyas and c not in re.sub(r"[.,]", "", tr))
        if faltan:
            self.aviso(archivo, linea, "codigo", f"falta la cifra {', '.join(faltan)}")
        # los signos y las marcas
        a, b = _signos(es), _signos(tr)
        if a != b:
            faltan, sobran = "".join((a - b).elements()), "".join((b - a).elements())
            self.aviso(archivo, linea, "simbolos", "; ".join(x for x in (faltan and f"falta {faltan}",
                                                                          sobran and f"sobra {sobran}") if x))
        self.comparar_marcas(archivo, linea, es, tr)
        self.comparar_rotulos(archivo, linea, es, tr)
        self.comparar_falsos(archivo, linea, es, tr)
        self.comparar_mensajes(archivo, linea, es, tr)
        self.comparar_citas(archivo, linea, es, tr)
        if sum(tr.count(r) for r in "—―") > sum(es.count(r) for r in "—―"):
            self.aviso(archivo, next((n for n, t in lineas if "—" in t or "―" in t), linea), "raya",
                       "raya larga: usa punto, coma, dos puntos o paréntesis")
        elif tr.count("–") > es.count("–"):
            self.aviso(archivo, donde("–"), "raya", "raya «–» que el español no trae")
        elif len(re.findall(r"\w - \w", _ACENTOS.sub(" ", tr))) > len(re.findall(r"\w - \w", _ACENTOS.sub(" ", es))):
            self.aviso(archivo, donde(" - "), "raya", "« - » en medio de una frase es una raya larga escrita con guion: usa dos puntos, coma o punto")
        self.comparar_fuerza(archivo, linea, es, tr)
        la, lb = len(_junta(prosa_es)), len(_junta(_ENLACE.sub(r" \1\3 ", _ACENTOS.sub(" ", tr))))
        if la >= 120 and not 0.55 <= lb / la <= 1.7:
            self.problemas = [q for q in self.problemas if q[:3] != (archivo, linea, "largo")]
            self.aviso(archivo, linea, "largo", f"el español tiene {la} letras y aquí hay {lb}: ¿falta o sobra una parte?")

    def suelto_en(self, t: str, tr: str) -> bool:
        return len(t) > 3 and re.search(r"(?<![\w`])" + self.patron(t) + r"(?![\w`])", tr) is not None

    def sin_huecos(self, t: str) -> str:
        return self._rx_huecos.sub(" ", t)

    def es_clave(self, t: str) -> bool:
        """Lo que está entre acentos graves es una clave, aunque parezca una palabra en español."""
        return t in self.fijas or all(p in self.fijas for p in re.split(r"[\s,/|]+", t) if p)

    def como_va(self, h: str) -> str:
        bien = self.huecos[h][0]
        return f"falta {h}" if bien == h else f"{h} se escribe {bien}"

    def en_la_tabla(self, pieza: str) -> bool:
        return any(pieza in v for vs in self.huecos.values() for v in vs)

    def hueco_mal(self, t: str, suyos: list) -> str:
        """El texto de la traducción que es este mismo, con el hueco en español o con otro nombre."""
        if t in suyos and not re.fullmatch(self.patron(t), t):
            return t
        if "<" not in t:
            return ""
        partes = [re.escape(x) for x in re.split(r"<[^<>\n]+>", t)]
        rx = r"<[^<>\n]+>".join(partes)
        return next((s for s in suyos if re.fullmatch(rx, s)), "")

    def comparar_marcas(self, archivo, linea, es, tr):
        a = Counter(_junta(m) for m in _OCULTA.findall(es))
        b = Counter(_junta(m) for m in _OCULTA.findall(tr))
        fijas = Counter({m: n for m, n in a.items() if "encorelab:" in m or re.fullmatch(r"<!-- ?[A-Z0-9_:/ -]+ ?-->", m)})
        for m in (fijas - b):
            self.aviso(archivo, linea, "marcas", f"falta la marca {_corta(m, 80)}")
        if not (fijas - b) and sum(a.values()) != sum(b.values()):
            self.aviso(archivo, linea, "marcas", f"{sum(a.values())} marcas ocultas en español, {sum(b.values())} aquí")

    _FUERZA = {"en": r"\b(?:never|not|cannot|no|none|nothing|nobody|without|nor|neither)\b|n't\b",
               "pt": r"\b(?:nunca|jamais|não|nenhum|nenhuma|nada|ninguém|sem|nem)\b"}

    def comparar_fuerza(self, archivo, linea, es, tr):
        """Un «nunca» que se pierde cambia lo que el agente hace."""
        rx = self._FUERZA.get(self.idioma)
        if not rx:
            return
        prosa, suya = _ACENTOS.sub(" ", es), _ACENTOS.sub(" ", tr)
        hay, queda = len(re.findall(r"\b(?:nunca|jamás)\b", prosa, re.I)), len(re.findall(r"\b(?:never|nunca|jamais)\b", suya, re.I))
        niega = len(re.findall(r"(?:^|[.:;]\s+|\*\*|[\"“(«]\s*)No\b", prosa))
        if queda < hay:
            self.aviso(archivo, linea, "codigo", f"el español dice «nunca» {hay} veces y aquí «"
                       f"{'never' if self.idioma == 'en' else 'nunca'}» está {queda}")
        elif len(re.findall(r"\bNO\b", prosa)) > len(re.findall(r"\b(?:NOT|NO|NEVER|NÃO|NUNCA)\b", suya)) and not prosa.isupper():
            self.aviso(archivo, linea, "codigo", "el español dice «NO» en mayúsculas y aquí se perdió")
        elif niega > len(re.findall(rx, suya, re.I)):
            self.aviso(archivo, linea, "codigo", f"el español prohíbe {niega} veces con «No …» y aquí hay menos negaciones")
        elif re.search(r"\b(?:nunca|jamás|no)\b", _ACENTOS.sub(" ", es), re.I) and re.search(
                r"\b(?:[Nn]unca|NUNCA|[Jj]amás|NO)\b", _ACENTOS.sub(" ", es)) and not re.search(rx, tr, re.I):
            self.aviso(archivo, linea, "codigo", "el español dice «nunca» y aquí no hay ninguna negación")
        else:
            self.comparar_frases(archivo, linea, es, tr)

    # Lo que niega en español, y todo lo que en el otro idioma puede decir lo mismo: «no se cambia» es «stays the same».
    _NIEGA_ES = re.compile(r"\b(?:no|nunca|jamás|tampoco|nadie|ningún|ninguna|ninguno|sin)\b", re.I)
    _NIEGA = {
        "en": re.compile(r"\b(?:never|not|cannot|no|none|nothing|nobody|nowhere|without|nor|neither|unless|avoid\w*|only|out of|free|rather than|instead of|sans|"
                         r"miss|misses|missing|lack\w*|fail\w*|refus\w*|denied|absent|skip\w*|else|off\w+|"
                         r"un(?!der|til|ion|it|ique)\w{4,}|in(?:valid|complete|access|correct|consist|suffic|visib|activ|depend|capab)\w*|"
                         r"im(?:possib|mutab)\w*|(?:dis|mis)(?!p|t)\w{4,}|"
                         r"\w{2,}less(?:ly)?|non-?\w+|zero|hardly|stays?|differ\w*|otherwise)\b|n['’]t\b", re.I),
        "pt": re.compile(r"\b(?:nunca|jamais|não|nenhum|nenhuma|nada|ninguém|sem|nem|tampouco|evit\w+|só|em vez|falt\w+|deix\w+|pare|"
                         r"in(?:válid|complet|acess|corret|consist|sufic|visív|ativ|depend|capa)\w*|im(?:possív|utáv)\w*|"
                         r"des(?:ativ|cart|ligad|conhec|necess|atualiz)\w*|preenchid\w+|ficam?|ficaram|caso contrário|senão)\b", re.I)}
    # Al revés: una negación que el español no trae, ni con otra palabra.
    _AGREGA = {"en": re.compile(r"\b(?:never|not|cannot)\b|n['’]t\b", re.I), "pt": re.compile(r"\b(?:nunca|jamais|não)\b", re.I)}
    _NIEGA_ES_ANCHO = re.compile(r"\b(?:no|not|nunca|jamás|tampoco|nadie|ningún|ninguna|ninguno|ni|sin|nada|evit\w+|solo|sólo|únicamente|"
                                 r"salvo|excepto|falt\w*|ausentes?|vací[oa]s?|pendientes?|prohib\w+|rechaz\w+|sobra\w*|(?:in|des|im)\w{4,}|en vez|en lugar|"
                                 r"todavía|aún|deja\w*|rojo)\b", re.I)
    _LARGO_TIPICO = {"en": 0.91, "pt": 1.0}        # cuánto mide la traducción de un texto de cada 100 letras en español

    @staticmethod
    def frases(t: str) -> list:
        """Un texto partido en frases. La celda de una tabla también es una frase."""
        t = re.sub(r"\b(p\. ?ej|p\. ?ex|ej|ex|e\.g|i\.e|vs|etc)\.", r"\1", _ACENTOS.sub(" X ", t))
        t = re.sub(r"\*\*|[\"“”«»]|(?<!\w)--[a-z][\w-]*", "", re.sub(r"<[^<>\n]+>", "X", t))     # un hueco no dice «no»: lo mira «huecos»
        return [f for f in re.split(r"(?<=[.;:!?])\s+|\s*\|\s*", t) if re.search(r"\w", f)]

    def comparar_frases(self, archivo, linea, es, tr):
        """Frase por frase: que la que prohíbe siga prohibiendo, y que no falte ninguna."""
        if self.idioma not in self._NIEGA:
            return
        a, b = self.frases(es), self.frases(tr)
        if len(a) == len(b):
            for x, y in zip(a, b):
                if x == y:                          # quedó igual que en español: eso lo dice «restos»
                    continue
                if self._NIEGA_ES.search(x) and not self._NIEGA[self.idioma].search(y):
                    self.aviso(archivo, linea, "codigo", f"el español dice que no («{_corta(x)}») y aquí esa frase no lo dice: «{_corta(y)}»")
                elif self._AGREGA[self.idioma].search(y) and not self._NIEGA_ES_ANCHO.search(x):
                    self.aviso(archivo, linea, "codigo", f"aquí dice que no («{_corta(y)}») y el español no lo dice: «{_corta(x)}»")
        elif len(b) < len(a) <= 12:
            # Juntar dos frases está bien; si además el texto quedó más corto, lo probable es que falte una. En un párrafo de más de
            # doce frases, una sola pesa tan poco que no se distingue de una traducción más breve.
            la, lb = sum(map(len, a)), sum(map(len, b))
            if la >= 60 and lb / la / self._LARGO_TIPICO[self.idioma] < min(0.95, 1 - 0.5 * (len(a) - len(b)) / len(a)):
                self.aviso(archivo, linea, "largo", f"el español tiene {len(a)} frases y aquí hay {len(b)}, con menos texto: ¿falta una?")

    def comparar_celdas(self, archivo, linea, es, tr):
        """Lo que va en una columna de una tabla sigue en esa columna."""
        a, b = _celdas(es), _celdas(tr)
        if len(a) != len(b):
            return
        suyas = [[_junta(m.group(2)) for m in _ACENTOS.finditer(c)] + list(_signos(c)) for c in b]
        for i, celda in enumerate(a):
            for t in [_junta(m.group(2)) for m in _ACENTOS.finditer(celda)] + list(_signos(celda)):
                donde = [j for j, s in enumerate(suyas) if any(re.fullmatch(self.patron(t), x) for x in s)]
                if donde and i not in donde:
                    self.aviso(archivo, linea, "estructura", f"`{_corta(t)}` va en la columna {i + 1} y aquí está en la {donde[0] + 1}")
                    return

    # ---------------------------------------------------------------- rótulos y nombres del glosario
    def comparar_rotulos(self, archivo, linea, es, tr):
        limpio = re.sub(r"[\w./<>-]*\w\.(?:" + _EXT + r")\b", " ", _ACENTOS.sub(" ", es))
        bajo = tr.lower()
        # lo de vendored es de otros proyectos: ahí «pantalla» o «evidencia» no son términos de EncoreLab
        tabla = self.rotulos if archivo.startswith("vendored/") else {**self.terminos, **self.rotulos}
        for k in sorted(tabla, key=len, reverse=True):
            rx = ("(?i)" if k[0].islower() else "") + r"(?<![\w-])" + re.escape(k) + r"(?![\w-])"
            if not re.search(rx, limpio):
                continue
            limpio = re.sub(rx, " ", limpio)
            if not any(re.search(r"(?<![^\W\d_])" + re.escape(v.lower()), bajo) for v in tabla[k]):
                self.aviso(archivo, linea, "mensajes", f"«{k}» es {' o '.join(tabla[k])} en el glosario")

    def comparar_falsos(self, archivo, linea, es, tr):
        """Una palabra que se parece a la española y significa otra cosa. Solo cuenta si el español trae la suya."""
        prosa, suya = _ACENTOS.sub(" ", es), _ACENTOS.sub(" ", tr)
        suya = re.sub(r"\{[^{}\n]*\}", " ", suya)
        for rx, mal, bien in self.falsos if not archivo.startswith("vendored/") else ():
            m = rx.search(prosa) and mal.search(suya)
            if m:
                self.aviso(archivo, linea, "mensajes", f"«{m.group(0)}» es un falso amigo: aquí es {bien}")

    # ---------------------------------------------------------------- mensajes del programa
    @property
    def mensajes(self) -> list:
        """[(clave, texto en español, texto en el otro idioma)]"""
        if not hasattr(self, "_mensajes"):
            out = []
            for f in sorted((self.locales / "es" / "mensajes").glob("*.json")):
                otro = self.locales / self.idioma / "mensajes" / f.name
                suyos = _json(otro)
                out += [(f"{f.stem}.{k}", _junta(v), _junta(suyos[k])) for k, v in _json(f).items() if k in suyos]
            self._mensajes = [(k, es, tr, re.compile(self._rx_mensaje(es)), self._letras(es)) for k, es, tr in out]
            self._por_cita = {}
        return self._mensajes

    @staticmethod
    def _letras(m: str) -> int:
        """Cuántas letras trae un mensaje sin contar sus datos."""
        return len(re.sub(r"\{\w+\}|[\W\d_]", "", m))

    @staticmethod
    def _cita(q: str) -> str:
        return _junta(q).rstrip("…").rstrip(" .:").lstrip("… ")

    @staticmethod
    def _rx_mensaje(m: str) -> str:
        m = m.rstrip("…").rstrip(" .:")
        return r".+?".join(re.escape(p) for p in re.split(r"\{[A-Za-z_]\w*\}", m))

    def es_mensaje(self, q: str) -> list:
        """[(clave, entero, texto en el otro idioma)] de los mensajes que esa cita repite. Vacío si no es un mensaje."""
        q = self._cita(q)
        todos = self.mensajes
        if q in self._por_cita:
            return self._por_cita[q]
        palabras, out = q.split(), []
        letras = re.sub(r"[^\w ]", "", q)
        rotulo = len(palabras) > 1 and q[:1].isupper() or (len(letras) > 3 and letras.isupper()) or q[:1] in "¿¡"
        if len(letras) >= 3 and rotulo or len(palabras) > 2:
            # un mensaje que es casi todo datos («{group} del {words}») calzaría con cualquier frase
            propias = self._letras(q)
            out = [(k, True, otro) for k, _, otro, rx, n in todos if 3 <= n <= propias and n >= propias * 0.6 and rx.fullmatch(q)]
        if not out and len(palabras) >= 3 and len(q) >= 14 and self.parece_espanol(q) and not re.match(r"encorelab |/", q):
            borde = re.compile(r"(?<!\w)" + re.escape(q) + r"(?!\w)")
            out = [(k, False, otro) for k, es, otro, *_ in todos if q in es and borde.search(es)]
        self._por_cita[q] = out
        return out

    def cita_bien(self, es: str, tr: str) -> bool:
        """Si «tr» repite el mismo mensaje del programa que «es», en el otro idioma."""
        t = self._cita(tr)
        for _, entero, otro in self.es_mensaje(es):
            if re.fullmatch(self._rx_mensaje(otro), t, re.I):
                return True
            if not entero and len(t.split()) >= 2 and re.search(r"(?<!\w)" + re.escape(t) + r"(?!\w)", otro, re.I):
                return True
        return False

    _CITAS = re.compile(r"«([^«»]{2,300})»|\"([^\"]{2,300})\"|“([^“”]{2,300})”|(?<!`)`([^`]{2,300})`|\*\*([^*]{3,300})\*\*|"
                        r"(?<![*\w])\*([^*]{3,300})\*(?![*\w])")

    def _citas(self, texto: str) -> list:
        return [next(g for g in m.groups() if g) for m in self._CITAS.finditer(texto)]

    def comparar_mensajes(self, archivo, linea, es, tr):
        suyas = None
        for m in re.finditer(r"«([^«»]{2,300})»|\"([^\"]{2,300})\"|“([^“”]{2,300})”", _ACENTOS.sub(" ", es)):
            q = next(g for g in m.groups() if g)
            casos = self.es_mensaje(q)
            if not casos:
                continue
            suyas = self._citas(tr) if suyas is None else suyas
            if any(self.cita_bien(q, s) for s in suyas):
                continue
            otros = list(dict.fromkeys(o for _, _, o in casos))
            self.aviso(archivo, linea, "mensajes", f"«{_corta(q, 50)}» es un mensaje del programa ({casos[0][0]}). "
                                                   f"Aquí {'es' if casos[0][1] else 'sale de'}: {_corta(otros[0], 110)}")

    # ---------------------------------------------------------------- títulos citados
    def titulos(self, raiz: Path, rel: str) -> list:
        """Los títulos de un archivo, sin acentos graves ni negritas."""
        clave = (raiz, rel)
        if clave not in self._titulos:
            p = raiz / rel
            try:
                bloques = partir(*encabezado(_leer(p))[1:]) if p.is_file() else []
            except UnicodeDecodeError:
                bloques = []                  # ya se avisa al revisar ese archivo
            self._titulos[clave] = [self._limpio(b.texto) for b in bloques if b.tipo == "titulo"]
        return self._titulos[clave]

    @staticmethod
    def _limpio(t: str) -> str:
        return _junta(re.sub(r"[`*]", "", t)).rstrip(".:")

    def _md(self) -> list:
        if not hasattr(self, "_lista_md"):
            self._lista_md = sorted(p.relative_to(self.es).as_posix() for p in self.es.rglob("*.md"))
        return self._lista_md

    _SECCION = re.compile(r"(§\s*)?(?:(?<![*\w])\*([^*\n]{2,120})\*(?![*\w])|«([^»]{2,120})»|\"([^\"]{2,120})\"|“([^”]{2,120})”)")

    def _indice(self, raiz: Path) -> dict:
        """{título: [(archivo, qué número de título es)]} de todas las skills de un idioma."""
        if raiz not in self._indices:
            self._indices[raiz] = out = {}
            for f in self._md():
                for n, x in enumerate(self.titulos(raiz, f)):
                    out.setdefault(x.lower(), []).append((f, n))
        return self._indices[raiz]

    def titulo_traducido(self, archivo: str, titulo: str, cita: str = "") -> str:
        """Cómo se llama en la traducción un título del español, o vacío si no se sabe."""
        lugares = self._indice(self.es).get(self._limpio(titulo).lower(), [])
        orden = [x for x in lugares if cita and x[0].endswith("/" + cita)] or [x for x in lugares if x[0] == archivo]
        for f, i in orden:
            suyos = self.titulos(self.otro, f)
            if len(suyos) == len(self.titulos(self.es, f)):
                return suyos[i]
        return ""

    def comparar_citas(self, archivo, linea, es, tr):
        """Un título citado (§ *Paso a paso*) se cita con el título que tiene en la traducción."""
        if not ("§" in es or "§" in tr or "*" in es or "ección" in es or "er " in es):
            return
        skill = self._skill_de(archivo)
        for m in self._SECCION.finditer(es):
            t = self._limpio(next(g for g in m.groups()[1:] if g))
            lugares = self._indice(self.es).get(t.lower(), [])
            if not lugares:
                continue
            pide = bool(m.group(1)) or bool(re.search(r"\b[Vv]er(?: la sección)?$|\bsección$", es[:m.start()].rstrip()))
            if not pide and not m.group(2):
                continue
            citados = self._archivos_citados(es)
            orden = ([x for x in lugares if x[0] == archivo] + [x for x in lugares if any(x[0].endswith("/" + c) for c in citados)]
                     + [x for x in lugares if x[0].startswith(skill + "/")] + (lugares if m.group(1) else []))
            if not orden or not (self.otro / orden[0][0]).is_file():
                continue                      # no es un título, o esa skill todavía no está traducida
            f, i = orden[0]
            suyos = self.titulos(self.otro, f)
            if len(suyos) != len(self.titulos(self.es, f)):
                continue                      # ya se avisó que los títulos no calzan
            if self._limpio(suyos[i]).lower() not in self._limpio(tr).lower():
                self.aviso(archivo, linea, "titulos", f"cita *{t}*; en la traducción ese título es *{suyos[i]}*")
        for m in self._SECCION.finditer(tr):
            if not m.group(1):
                continue
            t = self._limpio(next(g for g in m.groups()[1:] if g))
            citados = [c for c in self._archivos_citados(tr) if any(f.endswith("/" + c) for f in self._md())]
            if citados and not any((self.otro / f).is_file() for f in self._md() if any(f.endswith("/" + c) for c in citados)):
                continue                      # el archivo que cita todavía no está traducido
            if t.lower() not in self._indice(self.otro):
                self.aviso(archivo, linea, "titulos", f"el título *{_corta(t)}* no existe en este idioma")

    @staticmethod
    def _archivos_citados(texto: str) -> list:
        return [re.sub(r"^(?:\.\.?/)+", "", c) for c in re.findall(r"[\w./-]+\.md", texto)]

    @staticmethod
    def _skill_de(archivo: str) -> str:
        return "/".join(archivo.split("/")[:3])

    # ---------------------------------------------------------------- bloques de código
    _CLAVE_JSON = re.compile(r"\"([^\"\n]{1,60})\"\s*:")
    _CLAVE_YAML = re.compile(r"^\s*(?:- )?([a-z][a-z0-9_-]*):(?:\s|$)")
    _CONSOLA = {"bash", "sh", "shell", "console", "zsh", "powershell", "ps1", "pwsh", "cmd", "bat"}
    _PROGRAMA = {"python", "py", "js", "javascript", "ts", "typescript", "sql", "css", "java", "php", "csharp", "cs", "go",
                 "ruby", "delphi", "pascal", "c", "cpp", "kotlin", "swift", "rust"}

    def _sin_textos(self, codigo: str) -> str:
        """Un programa sin comentarios, sin textos entre comillas y con los huecos del otro idioma."""
        c = re.sub(r"/\*.*?\*/|<!--.*?-->|\{#.*?#\}", " ", codigo, flags=re.S)
        c = re.sub(r"\"\"\".*?\"\"\"|'''.*?'''", "''", c, flags=re.S)
        c = re.sub(r"\"(?:[^\"\\\n]|\\.)*\"|'(?:[^'\\\n]|\\.)*'|`(?:[^`\\]|\\.)*`", "''", c)
        c = re.sub(r"(?m)(?:(?<![:\w])//|(?<![\w&])#(?![0-9a-fA-F]{3,8}\b)|(?<!-)--(?= )).*$", " ", c)
        return _junta(c)

    def comparar_codigo(self, archivo, es: Bloque, tr: Bloque, es_archivo: str):
        linea, etiqueta, antes = tr.linea, es.extra, len(self.problemas)
        if es.extra != tr.extra:
            self.aviso(archivo, linea, "estructura", f"el bloque de código lleva la etiqueta «{es.extra}» y aquí dice «{tr.extra}»")
        lineas_tr = [_junta(t) for _, t in tr.lineas]

        def donde(trozo):
            return next((n for n, t in tr.lineas if trozo in t), linea)
        if etiqueta in ("gherkin", "feature"):
            self.comparar_gherkin(archivo, es.lineas, tr.lineas)
        faltan = []
        for rx in ((self._CLAVE_JSON, self._CLAVE_YAML) if etiqueta != "mermaid" else ()):
            suyas = {m.group(1) for _, t in tr.lineas for m in rx.finditer(t)}
            prosa = etiqueta not in ("yaml", "yml", "json", "jsonc", "json5") and rx is self._CLAVE_YAML
            for _, t in es.lineas:
                for m in rx.finditer(t):
                    k = m.group(1)
                    if prosa and k not in self.fijas and k in self.espanol:
                        continue
                    if k not in suyas and k not in faltan and self.huecos.get(k, [""])[0] not in suyas \
                            and not re.search(r"[<>{]", k):
                        faltan.append(k)
        for k in faltan:
            self.aviso(archivo, linea, "codigo", f"falta la clave «{k}» en el bloque de código")
        self.comparar_valores(archivo, linea, etiqueta, es.texto, tr.texto)
        todo = "\n".join(lineas_tr)
        if etiqueta in self._CONSOLA or re.match(r"\s*(?:\$ )?encorelab ", es.texto):
            for _, cruda in es.lineas:
                l = _junta(re.sub(r"(?:^|\s)#\s.*$", "", cruda))
                if not l:
                    continue
                candidatas = [_junta(re.sub(r"(?:^|\s)#\s.*$", "", t)) for t in lineas_tr]
                if any(re.fullmatch(self.patron(l), t) or re.fullmatch(self.patron(l, True), t) for t in candidatas):
                    continue
                if not l.startswith("encorelab ") and self.parece_espanol(self.sin_huecos(re.sub(r"\"[^\"]*\"|'[^']*'", " ", l))):
                    continue                  # una frase dentro del bloque: más abajo se miran sus piezas
                mal = self.hueco_mal(l, candidatas)
                if mal:
                    self.aviso(archivo, donde(mal[:20]), "huecos", f"«{_corta(mal)}» se escribe «{_corta(self.en_otro(l), 90)}»")
                else:
                    self.aviso(archivo, linea, "codigo", f"en el bloque de código falta la línea «{_corta(self.en_otro(l), 90)}»")
        elif etiqueta in self._PROGRAMA:
            a, b = self._sin_textos(es.texto), self._sin_textos(tr.texto)
            if not re.fullmatch(self.patron(a), b):
                x, y = a.split(" "), b.split(" ")
                i = next((i for i, (p, q) in enumerate(zip(x, y)) if p != q), min(len(x), len(y)))
                self.aviso(archivo, linea, "codigo", f"cambió el programa del bloque de código: «{_corta(' '.join(x[i:i + 6]))}» "
                                                     f"y aquí «{_corta(' '.join(y[i:i + 6]))}»")
        for regla, pieza in sorted(_piezas(es.texto)):
            if pieza not in todo and not re.search(self.patron(pieza), todo):
                self.aviso(archivo, linea, regla, f"en el bloque de código falta {_corta(pieza)}")
        for regla, pieza in sorted(_piezas(tr.texto)):
            if regla == "codigo" and re.match(r"--|/encore|encorelab |encore-|[._]\w", pieza) and pieza not in es_archivo \
                    and not self.en_la_tabla(pieza):
                self.aviso(archivo, donde(pieza), "codigo", f"{_corta(pieza)} no está en el español")
        for h in sorted(set(_ANGULOS.findall(es.texto))):
            if h in self.huecos and self.falta_hueco(h, es.texto, tr.texto):
                self.aviso(archivo, donde(h), "huecos", self.como_va(h))
        for h in sorted(set(re.findall(r"\[[^\[\]\n]{2,60}\]", es.texto))):
            if h in self.huecos and self.falta_hueco(h, es.texto, tr.texto):
                self.aviso(archivo, donde(h), "huecos", self.como_va(h))
        for h in sorted(set(_ANGULOS.findall(tr.texto))):
            if h in self.huecos and h not in self.huecos[h] and h in es.texto:
                self.aviso(archivo, donde(h), "huecos", self.como_va(h))
        self.contar_huecos(archivo, linea, es.texto, tr.texto, antes)
        a, b = _signos(es.texto), _signos(tr.texto)
        if a != b:
            faltan, sobran = "".join((a - b).elements()), "".join((b - a).elements())
            self.aviso(archivo, linea, "simbolos", "en el bloque de código " + "; ".join(
                x for x in (faltan and f"falta {_corta(faltan)}", sobran and f"sobra {_corta(sobran)}") if x))
        self.comparar_marcas(archivo, linea, es.texto, tr.texto)
        self.comparar_rotulos(archivo, linea, es.texto, tr.texto)
        self.comparar_fuerza(archivo, linea, es.texto, tr.texto)
        if etiqueta in ("", "md", "markdown", "text", "txt", "yaml", "yml", "json"):
            suyas = [_junta(t) for _, t in tr.lineas]
            a, b = sum(1 for _, t in es.lineas if t.strip()), sum(1 for t in suyas if t)
            if abs(a - b) > max(1, a * 0.2):
                self.aviso(archivo, linea, "estructura", f"el bloque de código tiene {a} líneas en español y {b} aquí")
            ta = [len(m.group(1)) for _, t in es.lineas for m in [_TITULO.match(t)] if m]
            tb = [len(m.group(1)) for _, t in tr.lineas for m in [_TITULO.match(t)] if m]
            if ta != tb and etiqueta in ("md", "markdown"):
                self.aviso(archivo, linea, "estructura", f"el bloque de código tiene {len(ta)} títulos en español y {len(tb)} aquí")
        if "—" in tr.texto and tr.texto.count("—") > es.texto.count("—"):
            self.aviso(archivo, donde("—"), "raya", "raya larga: usa punto, coma, dos puntos o paréntesis")
        originales = {_junta(t) for _, t in es.lineas}
        for n, t in tr.lineas:
            self.restos(archivo, n, self._texto_de_codigo(t, etiqueta), codigo=True, igual=_junta(t) in originales,
                        es=es.texto if etiqueta in ("", "md", "markdown", "text", "txt") else "")

    _PAR = re.compile(r"[\"']?([A-Za-z][\w-]*)[\"']?\s*:\s*(?:\"([A-Za-z][\w.:/-]*)\"|([a-z][\w.-]*)(?=\s*(?:#.*)?$))", re.M)
    _CORTO = re.compile(r"\"([A-Za-z][\w./#:-]*)\"|'([A-Za-z][\w./#:-]*)'")
    # lo que dicen estas claves en un ejemplo es un texto o un nombre inventado: se puede traducir
    _SE_TRADUCE = {"label", "name", "displayName", "display_name", "title", "target", "legacy", "area", "feature", "captures", "text", "note",
                   "description", "summary", "value", "default"}

    def comparar_valores(self, archivo, linea, etiqueta, es, tr):
        """Un valor fijo de un ejemplo (``"action": "transformar"``, ``"status": "completed"``) no se traduce: alguien lo lee."""
        datos = etiqueta in ("", "json", "jsonc", "json5", "yaml", "yml")
        programa = etiqueta in self._PROGRAMA | {"html", "jsx", "tsx", "svg", "xml", "vue"}
        if datos:
            suyos = {(k, v or w) for k, v, w in self._PAR.findall(tr)}
            claves = {k for k, _ in suyos}
            for k, v, w in dict.fromkeys(self._PAR.findall(es)):
                v = v or w
                if k not in claves or (k, v) in suyos or v == "es" or v in self.huecos or (etiqueta == "" and not self.es_clave(v) and w):
                    continue
                if self.es_clave(v) or k not in self._SE_TRADUCE and v.lower() not in self.espanol and v.lower() not in self.solo_espanol[0]:
                    self.aviso(archivo, linea, "codigo", f"en el bloque de código {k} es «{v}» y aquí cambió: es un valor, no se traduce")
        elif programa:
            suyos = {a or b for a, b in self._CORTO.findall(tr)}
            for a, b in dict.fromkeys(self._CORTO.findall(es)):
                v = a or b
                if v not in suyos and re.search(r"[-_./#:]\w|[a-z][A-Z]", v) and not any(re.fullmatch(self.patron(v), s) for s in suyos):
                    self.aviso(archivo, linea, "codigo", f"en el bloque de código falta «{_corta(v)}», que es un nombre del programa")
        if re.search(r"\blang=[\"']es[\"']", es) and re.search(r"\blang=[\"']es[\"']", tr):
            self.aviso(archivo, linea, "codigo", f"el ejemplo dice lang=\"es\" y en este idioma va lang=\"{'pt-BR' if self.idioma == 'pt' else self.idioma}\"")

    def _texto_de_codigo(self, linea: str, etiqueta: str) -> str:
        """De una línea de código, lo que alguien lee: comentarios, textos entre comillas y frases."""
        if etiqueta in self._PROGRAMA | self._CONSOLA | {"html", "jsx", "tsx", "svg", "xml", "vue"}:
            partes = re.findall(r"(?:^|\s)(?:#|//|--)\s(.*)$|/\*(.*?)\*/|<!--(.*?)-->|\"([^\"]*)\"|>([^<>{}]+)<", linea)
            return " . ".join(x for p in partes for x in p if x and " " in x.strip())
        linea = re.sub(r"\"[^\"]{1,60}\"\s*:", " ", linea)
        linea = re.sub(r"^\s*(?:- )?[a-z][\w-]*:(?=\s|$)", " ", linea)
        return linea

    _GHERKIN = [  # español, inglés, portugués
        ("Característica", "Feature", "Funcionalidade"), ("Antecedentes", "Background", "Contexto"),
        ("Esquema del escenario", "Scenario Outline", "Esquema do Cenário"), ("Escenario", "Scenario", "Cenário"),
        ("Ejemplos", "Examples", "Exemplos"), ("Dado", "Given", "Dado"), ("Dada", "Given", "Dada"), ("Cuando", "When", "Quando"),
        ("Entonces", "Then", "Então"), ("Y", "And", "E"), ("Pero", "But", "Mas"), ("Regla", "Rule", "Regra"),
    ]

    def comparar_gherkin(self, archivo, es: list, tr: list):
        """Las palabras clave de un escenario van en su idioma, una por línea y en el mismo orden."""
        col = {"en": 1, "pt": 2}.get(self.idioma)
        if not col:
            return

        def pasos(lineas, c):
            out = []
            for n, t in lineas:
                for fila in self._GHERKIN:
                    alternativas = {"Given": ["Given"], "Dado": ["Dado", "Dada", "Dados", "Dadas"],
                                    "Dada": ["Dado", "Dada", "Dados", "Dadas"]}.get(fila[c], [fila[c]])
                    if re.match(r"\s*(?:" + "|".join(alternativas) + r")(?=[: ])", t, re.I if c == 0 and len(fila[c]) > 3 else 0):
                        out.append((fila[1], n, fila[col]))
                        break
                if re.match(r"\s*#\s*language:", t):
                    out.append(("idioma", n, t.split(":", 1)[1].strip()))
            return out
        a, b = pasos(es, 0), pasos(tr, col)
        for i, (palabra, _, debe) in enumerate(a):
            linea = b[i][1] if i < len(b) else (tr[-1][0] if tr else 1)
            if i >= len(b) or b[i][0] != palabra:
                debe = f"# language: {self.idioma}" if palabra == "idioma" else debe
                self.aviso(archivo, linea, "codigo", f"en el escenario va «{debe}» (palabra {i + 1} de {len(a)})")
                break
            if palabra == "idioma" and b[i][2] != self.idioma:
                self.aviso(archivo, linea, "codigo", f"va «# language: {self.idioma}»")

    # ---------------------------------------------------------------- restos de español
    _ES_LETRAS = re.compile(r"[ñÑ¿¡]")
    _SUFIJOS = {
        "en": re.compile(r"(?:ción|ciones|sión|siones|mente|idad|idades|iendo|ados|adas|ándolo|ándola|arlo|arla|irlo|erlo|[áíóú]\w*)$"),
        "pt": re.compile(r"(?:ción|sión|[^a]ón|iendo|[a-z]{3}dad|[a-z]{3}tad|ándo\w*|iéndo\w*|"
                         r"(?:log|graf|nom|ter|ner|ant|metr|sof)ía)$"),
    }
    # «y» y «en» entre dos palabras. Solas pueden ser un eje o el código de un idioma.
    _CORTAS = {"en": re.compile(r"[^\W\d_]{2,}(?<!axis)(?<!axes)(?<!and) (y) [^\W\d_]{2,}"),
               "pt": re.compile(r"[^\W\d_]{2,}(?<!eixo)(?<!eixos) (y|en) [^\W\d_]{2,}")}
    _SIN_SUFIJO = {"en": {"comment", "moment", "cement", "augment", "torment", "mente"},
                   "pt": set()}

    def _limpia_prosa(self, t: str) -> str:
        t = _OCULTA.sub(" ", t)
        t = _ENLACE.sub(r" \1\3 ", t)
        t = _ACENTOS.sub(" ", t)
        t = _ANGULOS.sub(" ", t)
        t = _URL.sub(" ", t)
        t = re.sub(r"\{\{?[^{}\n]*\}?\}", " ", t)
        t = re.sub(r"\bet al\b", " ", t)
        t = re.sub(r"[\w./*~-]*[/_\\=@][\w./*=@~-]*|[\w-]*\w\.(?:" + _EXT + r")\b|(?<!\w)--?[a-z][\w-]*", " ", t)
        return t

    @staticmethod
    def _sin_valores(texto: str, es: str) -> str:
        """Saca los comandos que van sin acentos graves, con los valores que el español también trae: «encorelab mode paso»."""
        comandos = [m.group(0).split() for m in re.finditer(r"(?<![\w./-])encorelab(?: [\w=|-]+)+", _ACENTOS.sub(" ", es))]

        def saca(m):
            suyas = m.group(0).split(" ")
            n = max((next((i for i, (a, b) in enumerate(zip(c, suyas)) if a != b), min(len(c), len(suyas))) for c in comandos), default=0)
            return " ".join(suyas[n:])
        return re.sub(r"(?<![\w./-])encorelab(?: [\w=|-]+)+", saca, texto) if comandos else texto

    def claves_de(self, archivo: str) -> set:
        """Los nombres de campo de los .json de la skill: en un bloque de código son claves, aunque se lean en español."""
        skill = self._skill_de(archivo)
        if skill not in self._claves:
            self._claves[skill] = {k for p in (self.es / skill).rglob("*.json")
                                   for k in re.findall(r'"(\w+)"\s*:', _leer(p))} if skill else set()
        return self._claves[skill]

    @property
    def solo_espanol(self) -> tuple:
        """(palabras de los textos del programa que están en español y no en el otro idioma, todas las del otro idioma)."""
        if not hasattr(self, "_solo"):
            def palabras(idioma):
                todo = "\n".join(_leer(p) for p in sorted((self.locales / idioma).glob("*/*"))
                                 if p.is_file() and p.suffix in (".json", ".md", ".txt"))
                return set(re.findall(r"[^\W\d_]{4,}", self._limpia_prosa(re.sub(r'"[\w.]+":', " ", todo)).lower()))
            suyas = palabras(self.idioma) if (self.locales / self.idioma).is_dir() else set()
            self._solo = (palabras("es") - suyas if suyas else set()), suyas
        return self._solo

    _CARA = {"en": re.compile(r".{3,}[oa]s?$"),
             "pt": re.compile(r"(?!.*ientes?$).*(?:ll[aeio]|(?<![qg])ue[^s]|ie[^s])(?:.*[aeo][sn]?)?$")}

    @property
    def minusculas(self) -> set:
        """Las palabras que las skills en español escriben con minúscula: así «Presupuesto» no se confunde con «Kafka»."""
        if not hasattr(self, "_minusculas"):
            self._minusculas = {p for f in self.es.rglob("*.md") for p in re.findall(r"(?<![\w./-])[^\W\d_A-Z]{4,}(?![\w/-])", _leer(f))}
        return self._minusculas

    def copiadas(self, es: str) -> set:
        """Las palabras de un texto en español que, si salen igual en la traducción, se quedaron sin traducir.

        En inglés: las que el programa usa en español y no en inglés, y las que terminan como una palabra en español.
        En portugués muchas se escriben igual, así que solo cuentan las que tienen cara de español (ll, ue, ie)."""
        solo, suyas = self.solo_espanol
        cara = self._CARA.get(self.idioma)
        out = set()
        for p in set(re.findall(r"[^\W\d_]{4,}", self._limpia_prosa(es))):
            b = p.lower()
            if b in suyas or b in self.tambien or b in self.fijas or not cara:
                continue
            if cara.fullmatch(b) if self.idioma == "pt" else b in solo or cara.fullmatch(b) and (p.islower() or b in self.minusculas):
                out.add(b)
        return out

    def restos(self, archivo, linea, texto, codigo=False, igual=False, lineas=(), es=""):
        """Palabras que existen en español y no en el idioma de la traducción.

        Unas vienen de restos_espanol.json. Las otras son las que siguen igual que en el español de al lado (``es``) y que
        el programa usa en español y no en este idioma."""
        limpio = self._limpia_prosa(self._sin_valores(texto, es))
        malas, portugal = [], []
        suyas = self.copiadas(es) if es else ()
        habla_de_rutas = re.search(r"\b(?:routes?|rotas?)\b", limpio, re.I)
        for m in re.finditer(r"[^\W\d_]+(?:-[^\W\d_]+)*", limpio):
            p, b = m.group(0), m.group(0).lower()
            if p in ("nuevo", "mejora", "evoluciona") and habla_de_rutas:
                continue                      # el nombre de una ruta no se traduce: «the nuevo route»
            if codigo and (b in self.fijas or p in self.claves_de(archivo)):
                continue
            if b in self.portugal:
                portugal.append((p, self.portugal[b]))
            elif b in self.palabras or b in suyas or self._ES_LETRAS.search(p):
                malas.append(p)
            elif self.idioma in self._SUFIJOS and (p.islower() or p.istitle() and re.search(r"[áíóú]\w{0,3}$", p)) and self._SUFIJOS[self.idioma].search(b) \
                    and b not in self._SIN_SUFIJO[self.idioma]:
                malas.append(p)
        if "¿" in limpio or "¡" in limpio:
            malas.append("¿" if "¿" in limpio else "¡")
        for m in self._CORTAS[self.idioma].finditer(limpio) if self.idioma in self._CORTAS else ():
            malas.append(m.group(1))

        def donde(p):
            return next((n for n, t in lineas if re.search(r"(?<!\w)" + re.escape(p) + r"(?!\w)", t) or p in "¿¡" and p in t), linea)
        malas = list(dict.fromkeys(malas))
        if malas:
            self.aviso(archivo, donde(malas[0]), "restos", "en español: " + ", ".join(malas[:5]) + ("…" if len(malas) > 5 else ""))
        elif igual and not codigo:
            self.aviso(archivo, linea, "restos", f"quedó igual que en español: «{_corta(texto)}»")
        for p, bien in dict(portugal).items():
            self.aviso(archivo, donde(p), "portugal", f"«{p}» es de Portugal: en Brasil es «{bien}»")
        for rx, bien in self.de_portugal:
            m = rx.search(limpio)
            if m:
                self.aviso(archivo, donde(m.group(0).split()[-1]), "portugal", f"«{m.group(0)}»: en Brasil, y en el glosario, es {bien}")
        if self.idioma == "pt":
            m = re.search(r"\b(est(?:á|ão|ava|avam|ou|iver|eja|ejam))\s+a\s+([a-zç]+[aei]r)\b", limpio)
            if m:
                self.aviso(archivo, donde(m.group(0)), "portugal", f"«{m.group(0)}» es de Portugal: usa el gerundio")
            m = re.search(r"\b\w*(?:ón|én)[io][a-z]{1,3}\b", limpio)
            if m:
                self.aviso(archivo, donde(m.group(0)), "portugal", f"«{m.group(0)}» es de Portugal: en Brasil lleva circunflejo (ô, ê)")
        for c in "«»":
            if c in texto:
                self.aviso(archivo, donde(c) if not lineas else next((n for n, t in lineas if c in t), linea), "comillas",
                           "« » son del español: " + ("usa \" \"" if self.idioma == "en" else "usa “ ”"))
                break

    # ---------------------------------------------------------------- un Markdown entero
    def comparar_md(self, archivo: str, es: str, tr: str, desde_es: int = 1, desde_tr: int = 1):
        a, b = partir(es, desde_es), partir(tr, desde_tr)
        es_todo = es
        for x, y in self.emparejar(a, b):
            if x is None:
                self.aviso(archivo, y.linea, "estructura", f"sobra {_NOMBRE_TIPO[y.tipo]}: «{_corta(y.texto)}»")
                continue
            if y is None:
                cerca = next((q.linea for p, q in self._ultimos if p and q and p.linea < x.linea), desde_tr)
                self.aviso(archivo, cerca, "estructura", f"falta {_NOMBRE_TIPO[x.tipo]} (línea {x.linea} del español): "
                                                          f"«{_corta(x.texto)}»")
                continue
            self.comparar_bloque(archivo, x, y, es_todo)

    def comparar_bloque(self, archivo, x: Bloque, y: Bloque, es_todo: str):
        if x.tipo == "codigo":
            return self.comparar_codigo(archivo, x, y, es_todo)
        if x.tipo == "linea":
            return None
        if x.nivel != y.nivel:
            que = {"titulo": "el título es de nivel", "fila": "las columnas de la fila son",
                   "vineta": "la viñeta va en el nivel", "paso": "el paso va en el nivel"}.get(x.tipo, "el nivel es")
            self.aviso(archivo, y.linea, "estructura", f"{que} {x.nivel} en español y {y.nivel} aquí: «{_corta(y.texto, 40)}»")
        if x.cita != y.cita:
            self.aviso(archivo, y.linea, "estructura", "el español " + ("lleva «>» y aquí no" if x.cita else "no lleva «>»"))
        if x.extra != y.extra:
            self.aviso(archivo, y.linea, "estructura", f"el español empieza con «{x.extra or '-'}» y aquí con «{y.extra or '-'}»")
        if x.tipo == "fila" and re.fullmatch(r"[\s|:-]+", x.texto):
            return None
        self.comparar_texto(archivo, y.linea, x.texto, y.texto, es_archivo=es_todo, lineas=y.lineas)
        if x.tipo == "fila":
            self.comparar_celdas(archivo, y.linea, x.texto, y.texto)
        limpio = self._limpia_prosa(x.texto)
        igual = x.texto == y.texto and self.parece_espanol(limpio) and \
            len(re.findall(r"[^\W\d_]{3,}", limpio)) >= (8 if self.idioma == "pt" else 3)
        self.restos(archivo, y.linea, y.texto, igual=igual, lineas=y.lineas, es=x.texto)
        return None

    def _piezas_de(self, b: Bloque, propio: bool) -> frozenset:
        """Lo que ayuda a reconocer el mismo bloque en los dos idiomas."""
        t = b.texto if not propio else self.en_otro(b.texto)
        return frozenset({_junta(m.group(2)) for m in _ACENTOS.finditer(t)} | {p for _, p in _piezas(t)}
                         | {"#" + c for c in _cifras(t)} | set(_signos(t)))

    def emparejar(self, a: list, b: list) -> list:
        """Parejas (bloque en español, bloque traducido). Con la misma forma, uno a uno; si no, lo más parecido en orden."""
        if [x.tipo for x in a] == [y.tipo for y in b]:
            self._ultimos = list(zip(a, b))
            return self._ultimos
        pa, pb = [self._piezas_de(x, True) for x in a], [self._piezas_de(y, False) for y in b]

        def parecido(i, j):
            x, y = a[i], b[j]
            if x.tipo != y.tipo:
                return 0.0
            p = 1.0 + (0.4 if x.nivel == y.nivel else 0) + (0.3 if x.extra == y.extra else 0)
            union = pa[i] | pb[j]
            if union:
                p += 2.0 * len(pa[i] & pb[j]) / len(union)
            la, lb = len(x.texto) + 1, len(y.texto) + 1
            return p + 0.8 * min(la, lb) / max(la, lb)
        n, m = len(a), len(b)
        mejor = [[0.0] * (m + 1) for _ in range(n + 1)]
        for i in range(n - 1, -1, -1):
            fila, abajo = mejor[i], mejor[i + 1]
            for j in range(m - 1, -1, -1):
                v = abajo[j] if abajo[j] >= fila[j + 1] else fila[j + 1]
                s = parecido(i, j)
                if s and s + abajo[j + 1] > v:
                    v = s + abajo[j + 1]
                fila[j] = v
        out, i, j = [], 0, 0
        while i < n or j < m:
            s = parecido(i, j) if i < n and j < m else 0
            if s and abs(mejor[i][j] - (s + mejor[i + 1][j + 1])) < 1e-9:
                out.append((a[i], b[j]))
                i, j = i + 1, j + 1
            elif i < n and abs(mejor[i][j] - mejor[i + 1][j]) < 1e-9:
                out.append((a[i], None))
                i += 1
            else:
                out.append((None, b[j]))
                j += 1
        self._ultimos = list(reversed([p for p in out if p[0] and p[1]]))
        return out

    # ---------------------------------------------------------------- el encabezado y los YAML
    _LIBRES = ("description", "compatibility", "argument-hint", "encorelab.alias")

    def comparar_encabezado(self, archivo: str, es: list, tr: list):
        a, b = claves_yaml(es), claves_yaml(tr)
        ka, kb = [k for k, _, _ in a], [k for k, _, _ in b]
        if not tr:
            return self.aviso(archivo, 1, "encabezado", "no trae encabezado YAML (las líneas entre ---)") if es else None
        for k in ka:
            if k not in kb:
                self.aviso(archivo, 1, "encabezado", f"falta la clave {k}")
        for k, _, n in b:
            if k not in ka:
                self.aviso(archivo, n, "encabezado", f"sobra la clave {k}")
        if set(ka) == set(kb) and ka != kb:
            i = next(i for i, (p, q) in enumerate(zip(ka, kb)) if p != q)
            self.aviso(archivo, b[i][2], "encabezado", f"las claves van en el mismo orden: aquí toca {ka[i]} y dice {kb[i]}")
        suyas = {k: (v, n) for k, v, n in b}
        for k, v, _ in a:
            if k not in suyas:
                continue
            valor, n = suyas[k]
            roto = _yaml_roto(valor)
            if roto:
                self.aviso(archivo, n, "encabezado", f"{k}: {roto}")
            if k.endswith("language") and v == "es":
                if valor != self.idioma:
                    self.aviso(archivo, n, "encabezado", f"{k} dice {valor or 'nada'} y va {self.idioma}")
            elif k == "description":
                self.comparar_description(archivo, n, valor_yaml(v), valor_yaml(valor))
            elif k == "encorelab.alias":
                self.comparar_alias(archivo, n, valor_yaml(v), valor_yaml(valor))
            elif k in self._LIBRES:
                v, valor = valor_yaml(v), valor_yaml(valor)
                if not valor.strip():
                    self.aviso(archivo, n, "encabezado", f"{k} está vacío")
                elif k == "argument-hint" and [*map(len, re.findall(r"[\[\]<>|]", v))] != [*map(len, re.findall(r"[\[\]<>|]", valor))]:
                    self.aviso(archivo, n, "encabezado", f"{k}: cambian los corchetes o las barras de «{v}»")
                elif self.parece_espanol(v):
                    self.restos(archivo, n, valor, igual=v == valor)
                    for regla, pieza in sorted(_piezas(v)):
                        if pieza not in valor:
                            self.aviso(archivo, n, regla, f"{k}: falta {pieza}")
            elif v == valor or re.fullmatch(self.patron(v), valor):
                continue
            elif self.parece_espanol(valor_yaml(v)) and not archivo.endswith("/SKILL.md"):
                self.comparar_texto(archivo, n, valor_yaml(v), valor_yaml(valor))      # una plantilla de references/
                self.restos(archivo, n, valor_yaml(valor))
            else:
                self.aviso(archivo, n, "encabezado", f"{k} es «{_corta(v)}» y aquí dice «{_corta(valor)}»")
        return None

    def comparar_description(self, archivo, n, es, tr):
        peso = len(tr.encode("utf-8"))
        if not tr.strip():
            return self.aviso(archivo, n, "descripcion", "la description está vacía")
        if peso > 1024:
            self.aviso(archivo, n, "descripcion", f"la description pesa {peso} bytes: el tope es 1024")
        if _junta(tr) == _junta(es):
            return self.aviso(archivo, n, "descripcion", "la description es la misma que en español")
        for regla, pieza in sorted(p for p in _piezas(es) if p[1].startswith(("/encore", "encore-"))):
            if pieza not in tr:
                self.aviso(archivo, n, regla, f"en la description falta {pieza}")
        if "\n" in tr.strip():
            self.aviso(archivo, n, "descripcion", "la description va en una sola línea")
        if "<" in tr and "<" not in es:
            self.aviso(archivo, n, "descripcion", "la description lleva «<», que el español no trae")
        if "—" in tr and "—" not in es:
            self.aviso(archivo, n, "raya", "raya larga en la description")
        self.comparar_rotulos(archivo, n, es, tr)
        self.restos(archivo, n, tr)
        return None

    def comparar_alias(self, archivo, n, es, tr):
        """El alias de una skill es el mismo nombre que dice el programa, o el del glosario."""
        buenos = {otro for _, v, otro, *_ in self.mensajes if v == es} | set(self.rotulos.get(es, []))
        buenos |= {b for k, bs in self.rotulos.items() if es.split(" ", 1)[-1] == k for b in bs}
        if not tr:
            self.aviso(archivo, n, "encabezado", "encorelab.alias está vacío")
        elif buenos and not any(b.lower() in tr.lower() for b in buenos):
            self.aviso(archivo, n, "mensajes", f"el alias «{es}» es «{sorted(buenos)[0]}» en este idioma")
        elif not buenos and tr == es:
            self.aviso(archivo, n, "restos", f"el alias sigue en español: {es}")

    def comparar_yaml(self, archivo: str, es: str, tr: str):
        a, b = claves_yaml(es.split("\n"), 1), claves_yaml(tr.split("\n"), 1)
        ka, kb = [k for k, _, _ in a], [k for k, _, _ in b]
        if ka != kb:
            i = next((i for i, (p, q) in enumerate(zip(ka, kb)) if p != q), min(len(ka), len(kb)))
            self.aviso(archivo, b[i][2] if i < len(b) else 1, "estructura", "las claves no son las mismas: en español sigue "
                       f"{ka[i] if i < len(ka) else 'nada'} y aquí {kb[i] if i < len(kb) else 'nada'}")
        suyas = {}
        for k, v, n in b:
            suyas.setdefault(k, []).append((v, n))
        for k, v, _ in a:
            if not suyas.get(k):
                continue
            valor, n = suyas[k].pop(0)
            roto = _yaml_roto(valor)
            if roto:
                self.aviso(archivo, n, "encabezado", f"{k}: {roto}")
            (v, nota), (valor, nota_tr) = self._con_nota(v), self._con_nota(valor)
            if bool(nota) != bool(nota_tr):
                self.aviso(archivo, n, "estructura", f"{k}: el comentario del final " + ("falta" if nota else "sobra"))
            elif nota:
                self.comparar_texto(archivo, n, nota, nota_tr)
                self.restos(archivo, n, nota_tr)
            limpio = valor_yaml(v)
            if k.endswith("short_description"):
                self.comparar_short(archivo, n, limpio, valor_yaml(valor))
            elif k.endswith("language") and v == "es":
                if valor != self.idioma:
                    self.aviso(archivo, n, "encabezado", f"{k} dice {valor} y va {self.idioma}")
            elif self.parece_espanol(limpio) and not self.es_clave(limpio) and not (
                    k.endswith("display_name") and re.match(r"(?i)encorelab|encore", limpio)):
                self.comparar_texto(archivo, n, limpio, valor_yaml(valor))
                self.restos(archivo, n, valor_yaml(valor), igual=limpio == valor_yaml(valor))
            elif k.endswith("display_name"):
                if not valor_yaml(valor).strip():
                    self.aviso(archivo, n, "encabezado", f"{k} está vacío")
                elif valor != v and not self.parece_espanol(re.sub(r"^Encore\w*\s*", "", limpio)):
                    self.aviso(archivo, n, "encabezado", f"{k} es «{limpio}», un nombre que no está en español: va igual")
                elif valor != v:
                    self.restos(archivo, n, valor_yaml(valor))
            elif valor != v and not re.fullmatch(self.patron(v), valor):
                self.aviso(archivo, n, "codigo", f"{k} es «{_corta(v)}» y aquí dice «{_corta(valor)}»")
        ca, cb = self._comentarios(es), self._comentarios(tr)
        if len(ca) != len(cb):
            self.aviso(archivo, cb[0][0] if cb else 1, "estructura", f"{len(ca)} comentarios en español y {len(cb)} aquí")
        else:
            for (_, x), (n, y) in zip(ca, cb):
                self.comparar_texto(archivo, n, x, y)
                self.restos(archivo, n, y, igual=x == y and len(x.split()) > 5 and self.parece_espanol(x))

    @staticmethod
    def _con_nota(v: str) -> tuple:
        """Un valor de YAML y el comentario que lleva al final de la línea."""
        m = re.fullmatch(r"(\"(?:[^\"\\]|\\.)*\"|'[^']*'|[^\"'#\n|>][^\n]*?|)\s+#\s(.*)", v)
        return (m.group(1), m.group(2)) if m else (v, "")

    @staticmethod
    def _comentarios(texto: str) -> list:
        """Los comentarios de un YAML: líneas seguidas juntas, como un párrafo."""
        out, antes = [], -2
        for i, l in enumerate(texto.split("\n")):
            m = re.match(r"^\s*#+\s?(.*)$", l)
            if not m:
                continue
            t = m.group(1)
            if i == antes + 1 and t.strip() and not re.match(r"\s*(?:-|\d+\.)\s", t) and out and out[-1][1]:
                out[-1][1] += " " + t.strip()
            else:
                out.append([i + 1, t.strip()])
            antes = i
        return [(n, t) for n, t in out if t]

    def comparar_short(self, archivo, n, es, tr):
        """Una línea de hasta 120 letras. Si la española es el comienzo de su description, la traducida también."""
        malo = problema_short(tr)
        if malo:
            return self.aviso(archivo, n, "descripcion", malo)
        if tr == es:
            return self.aviso(archivo, n, "descripcion", "la short_description es la misma que en español")
        skill = self._skill_de(archivo)
        d_es, d_tr = descripcion(self.es / skill), descripcion(self.otro / skill)
        if d_tr and es_comienzo(es, d_es) and not es_comienzo(tr, d_tr):
            self.aviso(archivo, n, "descripcion", "la short_description es el comienzo de la description, letra por letra")
        if "—" in tr:
            self.aviso(archivo, n, "raya", "raya larga en la short_description")
        self.restos(archivo, n, tr)
        return None

    # ---------------------------------------------------------------- JSON, TOML y Gherkin
    def comparar_json(self, archivo: str, es: str, tr: str):
        def linea(trozo):
            i = tr.find(json.dumps(trozo, ensure_ascii=False)[1:-1][:40])
            return tr.count("\n", 0, i) + 1 if i >= 0 else 1
        try:
            a, b = json.loads(es), json.loads(tr)
        except ValueError as e:
            return self.aviso(archivo, getattr(e, "lineno", 1), "codigo", "no se puede leer como JSON")

        def andar(x, y, camino):
            if type(x) is not type(y):
                return self.aviso(archivo, linea(str(y)), "codigo", f"{camino or 'la raíz'} cambió de tipo")
            if isinstance(x, dict):
                if list(x) != list(y):
                    faltan, sobran = [k for k in x if k not in y], [k for k in y if k not in x]
                    self.aviso(archivo, linea(sobran[0]) if sobran else 1, "codigo",
                               f"{camino or 'la raíz'}: " + (f"faltan {faltan[:3]}; sobran {sobran[:3]}" if faltan or sobran
                                                             else "las claves van en el mismo orden"))
                for k in x:
                    if k in y:
                        andar(x[k], y[k], f"{camino}.{k}" if camino else k)
            elif isinstance(x, list):
                if len(x) != len(y):
                    self.aviso(archivo, 1, "codigo", f"{camino} tiene {len(x)} elementos en español y {len(y)} aquí")
                for i, (p, q) in enumerate(zip(x, y)):
                    andar(p, q, f"{camino}[{i}]")
            elif isinstance(x, str) and self.parece_espanol(x) and not self.es_clave(x):
                self.comparar_texto(archivo, linea(y), x, y)
                self.restos(archivo, linea(y), y, igual=x == y and " " in x and not camino.endswith("author"))
            elif x != y and not (isinstance(x, str) and re.fullmatch(self.patron(x), y)):
                self.aviso(archivo, linea(str(y)), "codigo", f"{camino} es «{_corta(str(x))}» y aquí dice «{_corta(str(y))}»")
            return None
        return andar(a, b, "")

    def comparar_toml(self, archivo: str, es: str, tr: str):
        """Claves y valores cortos; lo que va entre ''' es un Markdown."""
        def partes(t):
            out, i, lineas = [], 0, t.split("\n")
            while i < len(lineas):
                m = re.match(r"^\s*([\w.-]+)\s*=\s*(.*)$", lineas[i])
                if m and re.match(r"'''|\"\"\"", m.group(2)):
                    marca, n, dentro = m.group(2)[:3], i + 1, [m.group(2)[3:]]
                    while marca not in dentro[-1] and i + 1 < len(lineas):
                        i += 1
                        dentro.append(lineas[i])
                    dentro[-1] = dentro[-1].split(marca)[0]
                    out.append((m.group(1), "\n".join(dentro), n, True))
                elif m:
                    out.append((m.group(1), m.group(2).strip(), i + 1, False))
                elif re.match(r"^\s*\[", lineas[i]):
                    out.append((lineas[i].strip(), "", i + 1, False))
                i += 1
            return out
        a, b = partes(es), partes(tr)
        if [k for k, *_ in a] != [k for k, *_ in b]:
            return self.aviso(archivo, 1, "estructura", "las claves no son las mismas que en español")
        for (k, x, n0, largo), (_, y, n, _) in zip(a, b):
            if largo:
                self.comparar_md(archivo, x, y, n0, n)
            elif self.parece_espanol(valor_yaml(x)):
                self.comparar_texto(archivo, n, valor_yaml(x), valor_yaml(y))
                self.restos(archivo, n, valor_yaml(y), igual=x == y)
            elif x != y:
                self.aviso(archivo, n, "codigo", f"{k} es «{_corta(x)}» y aquí dice «{_corta(y)}»")
        return None

    def comparar_feature(self, archivo: str, es: str, tr: str):
        a, b = list(enumerate(es.split("\n"), 1)), list(enumerate(tr.split("\n"), 1))
        self.comparar_gherkin(archivo, a, b)
        x = Bloque("codigo", 0, False, 1, es, "", tuple(a))
        y = Bloque("codigo", 0, False, 1, tr, "", tuple(b))
        self.comparar_codigo(archivo, x, y, es)

    # ---------------------------------------------------------------- una skill
    def lleva_texto(self, p: Path) -> bool:
        """Si el archivo trae algo que se lee en español. Si no, va con los mismos bytes."""
        if p.suffix not in _TEXTO or p.name.startswith("LICENSE"):
            return False
        if "vendored" in p.parts and "scripts" in p.parts and p.name not in _SCRIPTS_CON_TEXTO:
            return False
        t = _leer(p)
        if p.suffix == ".json":
            try:
                datos = json.loads(t)
            except ValueError:
                return False

            def textos(x):
                if isinstance(x, dict):
                    return [s for v in x.values() for s in textos(v)]
                if isinstance(x, list):
                    return [s for v in x for s in textos(v)]
                return [x] if isinstance(x, str) else []
            return any(self.parece_espanol(s) and not self.es_clave(s) for s in textos(datos))
        if p.suffix in (".yaml", ".yml") and p.name != "openai.yaml":
            return self.parece_espanol(" . ".join([v for _, v, _ in claves_yaml(t.split("\n"))] +
                                                  [c for _, c in self._comentarios(t)]))
        return True

    def revisar_skill(self, skill: str):
        es, tr = self.es / skill, self.otro / skill

        def archivos(raiz):
            return {p.relative_to(raiz).as_posix(): p for p in sorted(raiz.rglob("*"))
                    if p.is_file() and "__pycache__" not in p.parts}
        a, b = archivos(es), archivos(tr)
        for f in a:
            if f not in b:
                self.aviso(f"{skill}/{f}", 1, "archivos", "falta este archivo")
        for f in b:
            if f not in a:
                self.aviso(f"{skill}/{f}", 1, "archivos", "este archivo no está en el español")
        for f, p in a.items():
            if f not in b:
                continue
            nombre = f"{skill}/{f}"
            if not self.lleva_texto(p):
                if p.read_bytes() != b[f].read_bytes():
                    self.aviso(nombre, 1, "bytes", "este archivo no lleva texto para traducir: va igual, byte por byte")
                continue
            try:
                t_es, t_tr = _leer(p), _leer(b[f])
            except UnicodeDecodeError:
                self.aviso(nombre, 1, "bytes", "no se puede leer como UTF-8")
                continue
            if "\r" in b[f].read_bytes().decode("utf-8") and "\r" not in p.read_bytes().decode("utf-8"):
                self.aviso(nombre, 1, "bytes", "trae saltos de línea de Windows (\\r)")
            if t_tr.startswith("\ufeff"):
                self.aviso(nombre, 1, "bytes", "trae una marca BOM al principio")
            if t_es.endswith("\n") and not t_tr.endswith("\n"):
                self.aviso(nombre, t_tr.count("\n") + 1, "estructura", "termina sin salto de línea")
            if p.suffix == ".md":
                fa, ca, na = encabezado(t_es)
                fb, cb, nb = encabezado(t_tr)
                if fa or fb:
                    self.comparar_encabezado(nombre, fa, fb)
                self.comparar_md(nombre, ca, cb, na, nb)
            elif p.suffix == ".json":
                self.comparar_json(nombre, t_es, t_tr)
            elif p.suffix in (".yaml", ".yml"):
                self.comparar_yaml(nombre, t_es, t_tr)
            elif p.suffix == ".toml":
                self.comparar_toml(nombre, t_es, t_tr)
            else:
                self.comparar_feature(nombre, t_es, t_tr)

    # ---------------------------------------------------------------- todo
    def revisar(self, skills: list) -> Resultado:
        faltan = [s for s in skills if not (self.otro / s).is_dir()]
        hechas = [s for s in skills if s not in faltan]
        for s in hechas:
            self.revisar_skill(s)
        del_es = todas(self.locales)
        if set(del_es) <= set(skills) and self.otro.is_dir():
            for f in sorted(self.otro.rglob("*")):
                rel = f.relative_to(self.otro).as_posix()
                if f.is_file() and self._skill_de(rel) not in del_es and "__pycache__" not in f.parts:
                    self.aviso(rel, 1, "archivos", "en español no existe esta skill, o este archivo está fuera de una skill")
        orden = sorted(self.problemas, key=lambda p: (p.archivo, p.linea))
        sin_uso = []
        for patron, reglas in self.excepciones.items():
            if not any(fnmatch.fnmatchcase(f"{s}/{f.relative_to(self.es / s).as_posix()}", patron)
                       for s in hechas for f in (self.es / s).rglob("*") if f.is_file()):
                continue
            for regla, permitido in reglas.items():
                trozos = [""] if isinstance(permitido, str) else list(permitido)
                sin_uso += [(patron, regla, t) for t in trozos if (patron, regla, t) not in self.usadas]
        return Resultado(orden, hechas, faltan, self.permitidos, sin_uso)


# ------------------------------------------------------------------ la tabla de huecos
def huecos_sin_tabla(locales: Path = LOCALES) -> dict:
    """{hueco en español de hasta cinco palabras: archivo} de los que faltan en huecos.json."""
    motor, out = Motor("en", locales, excepciones={}), {}
    for p in sorted(motor.es.rglob("*")):
        if p.is_file() and motor.lleva_texto(p):
            for h in _ANGULOS.findall(_leer(p)):
                if len(h.split()) <= 5 and h not in out and motor.hueco_libre(h):
                    out[h] = p.relative_to(motor.es).as_posix()
    return out


# ------------------------------------------------------------------ description y short_description
def descripcion(skill: Path) -> str:
    p = skill / "SKILL.md"
    if not p.is_file():
        return ""
    return next((valor_yaml(v) for k, v, _ in claves_yaml(encabezado(_leer(p))[0]) if k == "description"), "")


def es_comienzo(corta: str, larga: str) -> bool:
    """Si la short_description es el comienzo de la description. Puede terminar en puntos suspensivos."""
    c = re.sub(r"(?:…|\.\.\.)$", "", corta.strip()).rstrip()
    return bool(c) and larga.startswith(c)


def problema_short(s: str) -> str:
    """La regla que hoy cumplen las skills en español: una línea, con texto, de hasta 120 letras."""
    if not s.strip():
        return "la short_description está vacía"
    if "\n" in s:
        return "la short_description va en una sola línea"
    return f"la short_description tiene {len(s)} letras: el tope es 120" if len(s) > 120 else ""


# ------------------------------------------------------------------ qué skills
def todas(locales: Path = LOCALES, idioma: str = "es") -> list:
    """Las skills de un idioma: «core/discovery/encore-scout»."""
    raiz = Path(locales) / idioma / "skills"
    return sorted(p.parent.relative_to(raiz).as_posix() for p in raiz.glob("*/*/*/SKILL.md"))


def elegir(alcance: str, locales: Path = LOCALES) -> tuple:
    """(skills que calzan con lo que se pidió, si se pidió una sola por su nombre)."""
    lista, a = todas(locales), alcance.strip("/").replace("\\", "/")
    a = re.sub(r"^.*locales/\w+/skills/?", "", a)
    a = re.sub(r"/(?:SKILL\.md|references/.*|agents/.*)$", "", a)
    if not a:
        return lista, False
    if a in lista:
        return [a], True
    una = [s for s in lista if s.rsplit("/", 1)[1] == a]
    return (una, True) if una else ([s for s in lista if s.startswith(a + "/") or f"/{a}/" in f"/{s}"], False)


def revisar(idioma: str, alcance: str = "", locales: Path = LOCALES, **kw) -> Resultado:
    return Motor(idioma, locales, **kw).revisar(elegir(alcance, locales)[0])


def decir(p: Problema) -> str:
    return f"{p.archivo}:{p.linea}: [{p.regla}] {p.texto}"


def main(argv: list = None) -> int:
    ap = argparse.ArgumentParser(description="Compara las skills traducidas con las de español.",
                                 epilog="Reglas: " + "; ".join(f"{k} ({v})" for k, v in REGLAS.items()) + ".")
    ap.add_argument("idioma", help="en o pt")
    ap.add_argument("alcance", nargs="?", default="", help="una skill, un equipo o nada para revisar todo")
    ap.add_argument("--regla", action="append", choices=sorted(REGLAS), help="muestra solo esa regla (se puede repetir)")
    ap.add_argument("--locales", default=str(LOCALES), help="otra carpeta locales, para probar con una copia")
    a = ap.parse_args(argv)
    locales = Path(a.locales)
    if a.idioma == "es" or not (locales / a.idioma).is_dir():
        otros = sorted(p.name for p in locales.iterdir() if p.is_dir() and p.name != "es") if locales.is_dir() else []
        print(f"✗ No existe el idioma «{a.idioma}». Elige: {', '.join(otros) or 'ninguno todavía'}.")
        return 1
    skills, una = elegir(a.alcance, locales)
    if not skills:
        print(f"✗ En español no hay ninguna skill ni equipo «{a.alcance}». Ejemplos: core/discovery, encore-scout.")
        return 1
    r = Motor(a.idioma, locales).revisar(skills)
    problemas = [p for p in r.problemas if not a.regla or p.regla in a.regla]
    for p in problemas:
        print(decir(p))
    if una and r.faltan:
        print(f"✗ {r.faltan[0]} todavía no está en {a.idioma}: {locales / a.idioma / 'skills' / r.faltan[0]}")
        return 1
    if problemas:
        archivos = len({p.archivo for p in problemas})
        print(f"\n✗ {len(problemas)} por corregir en {archivos} archivo{'s' if archivos > 1 else ''}.")
    else:
        print(f"✓ {len(r.revisadas)} skill{'s' if len(r.revisadas) != 1 else ''} de «{a.idioma}» sin nada que corregir.")
    if r.permitidos:
        print(f"· {r.permitidos} aviso{'s' if r.permitidos > 1 else ''} permitido{'s' if r.permitidos > 1 else ''} en "
              "tests/datos/agentes_excepciones.json.")
    for patron, regla, trozo in r.sin_uso:
        print(f"· Excepción que ya no hace falta: {patron} [{regla}] {trozo}".rstrip())
    if r.faltan:
        print(f"· Sin traducir todavía: {len(r.faltan)} de {len(skills)}.")
    return 1 if problemas else 0


if __name__ == "__main__":
    for s in (sys.stdout, sys.stderr):
        if hasattr(s, "reconfigure"):
            s.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
