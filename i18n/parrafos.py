#!/usr/bin/env python3
"""Los párrafos que se repiten en las skills, traducidos una sola vez.

Uso, desde la raíz del repositorio (no hace falta instalar nada):

    python i18n/parrafos.py en core/discovery/encore-scout     copia la skill al inglés con los repetidos ya traducidos
    python i18n/parrafos.py pt core/discovery                  lo mismo con un equipo completo
    python i18n/parrafos.py --revisar en                       dice dónde una traducción no usa el texto de la tabla
    python i18n/parrafos.py --revisar en encore-scout          lo mismo, solo en una skill
    python i18n/parrafos.py --faltan                           párrafos en español que se repiten y no están en la tabla

La copia nunca pisa nada: si la skill ya existe en ese idioma, no la toca. Solo cambia los párrafos de la tabla, el
encabezado ``compatibility`` y ``language``. Lo demás queda en español, para traducirlo a mano.

La tabla es ``i18n/parrafos.json``. Cada párrafo tiene su español, su inglés y su portugués, con huecos como ``{agente}``
para lo que varía. Un párrafo con varias formas en español y el mismo sentido lleva una lista en ``es``. Los ``trozos`` son
frases que se repiten dentro de párrafos que en lo demás son distintos: esa frase sale traducida y el resto queda en español.
No entra ``vendored``: ese texto es de otros proyectos.
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import sys
import textwrap
from collections import defaultdict
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "tests"))

import paridad_agentes as paridad  # noqa: E402  (es el motor de tests/, que tampoco se instala)

TABLA = Path(__file__).resolve().parent / "parrafos.json"
ANCHO = 120
DESDE_CUANTOS = 3        # un párrafo entra en la tabla cuando está en tres archivos o más
_HUECO = re.compile(r"\{(\w+)\}")


def _junta(s: str) -> str:
    return " ".join(s.split())


class Tabla:
    """Reconoce un párrafo en español y lo escribe en otro idioma."""

    def __init__(self, archivo: Path = TABLA):
        datos = json.loads(archivo.read_text(encoding="utf-8"))
        self.huecos = datos["huecos"]
        self.parrafos, self.trozos = datos["parrafos"], datos["trozos"]
        self.compatibilidad = datos["compatibility"]
        self._justos, self._con_huecos, self._trozos = {}, [], []
        for clave, p in self.parrafos.items():
            for forma in self.formas(p):
                if any(h in self.huecos for h in _HUECO.findall(forma)):
                    self._con_huecos.append((_junta(_HUECO.split(forma)[0]), re.compile(self._rx(forma)), clave))
                else:
                    self._justos.setdefault(_junta(forma), clave)
        largos = sorted(((f, c) for c, p in self.trozos.items() for f in self.formas(p)), key=lambda x: -len(x[0]))
        self._trozos = [(re.compile(r"(?<!\w)" + self._rx(f) + r"(?!\w)"), c) for f, c in largos]

    @staticmethod
    def formas(p: dict) -> list:
        return [p["es"]] if isinstance(p["es"], str) else p["es"]

    def _rx(self, forma: str) -> str:
        """La expresión regular de una forma en español. Solo son huecos los de la tabla: lo demás entre llaves es texto."""
        out, vistos = [], set()
        for i, t in enumerate(_HUECO.split(_junta(forma))):
            if i % 2 == 0:
                out.append(re.escape(t))
            elif t not in self.huecos:
                out.append(re.escape("{" + t + "}"))
            elif t in vistos:
                out.append(f"(?P={t})")
            else:
                vistos.add(t)
                out.append(f"(?P<{t}>{self.huecos[t]})")
        return "".join(out)

    def reconocer(self, texto: str):
        """(clave, datos) del párrafo completo, o None si no está en la tabla."""
        t = _junta(texto)
        if t in self._justos:
            return self._justos[t], {}
        for comienzo, rx, clave in self._con_huecos:
            if t.startswith(comienzo):
                m = rx.fullmatch(t)
                if m:
                    return clave, m.groupdict()
        return None

    def partes(self, texto: str) -> list:
        """El texto partido en [(pedazo, None) o (pedazo, (clave, datos))]: los segundos son trozos de la tabla."""
        partes = [(_junta(texto), None)]
        for rx, clave in self._trozos:
            nuevas = []
            for pedazo, hallado in partes:
                pos = 0
                for m in rx.finditer(pedazo) if hallado is None else ():
                    nuevas += [(pedazo[pos:m.start()], None), (m.group(0), (clave, m.groupdict()))]
                    pos = m.end()
                nuevas.append((pedazo[pos:], hallado))
            partes = [x for x in nuevas if x[0]]
        return partes

    def escribir(self, clave: str, datos: dict, idioma: str) -> str:
        texto = (self.parrafos.get(clave) or self.trozos[clave])[idioma]
        return _HUECO.sub(lambda m: datos.get(m.group(1), m.group(0)), texto)

    def conoce(self, texto: str) -> bool:
        """Si la tabla sabe traducir el párrafo completo."""
        return self.reconocer(texto) is not None or not any(h is None and re.search(r"\w", x) for x, h in self.partes(texto))

    def traducir(self, texto: str, idioma: str):
        """El párrafo con lo que la tabla sabe traducir, o None si no trae nada de la tabla."""
        hallado = self.reconocer(texto)
        if hallado:
            return self.escribir(*hallado, idioma)
        partes = self.partes(texto)
        if not any(h for _, h in partes):
            return None
        return "".join(self.escribir(*h, idioma) if h else pedazo for pedazo, h in partes)


# ------------------------------------------------------------------ un archivo
def _con_ancho(texto: str, primera: str, resto: str) -> list:
    """El texto en líneas de hasta 120, sin cortar un comando ni un título citado, y sin dejar una viñeta falsa al comienzo."""
    pegado = re.sub(r"(`+)(?!`).+?(?<!`)\1(?!`)|(?<![*\w])\*[^*\s][^*]{0,40}\*(?!\*)", lambda m: m.group(0).replace(" ", "\0"), texto)
    pegado = re.sub(r" (?=(?:[-*+>#|]|\d+[.)])(?: |$))", "\0", pegado)
    lineas = textwrap.wrap(pegado, ANCHO, initial_indent=primera, subsequent_indent=resto, break_long_words=False,
                           break_on_hyphens=False)
    return [x.replace("\0", " ") for x in lineas]


_PREFIJO = re.compile(r"^(\s*(?:>\s?)*)((?:#{1,6}|[-*+]|\d+(?:\.\d+)*[a-z]?[.)])\s+)?")


def _sin_marca(linea: str) -> str:
    """Una línea de un bloque de código sin su sangría, su viñeta ni sus #: un «## Notas» de una plantilla es «Notas»."""
    return linea[_PREFIJO.match(linea).end():]


def _bloques(texto: str) -> list:
    """[(primera línea, última línea, tipo, texto)], con las líneas contadas desde 0. En un bloque de código, línea por línea."""
    _, cuerpo, desde = paridad.encabezado(texto)
    out = []
    for b in paridad.partir(cuerpo, desde):
        if b.tipo == "codigo":
            out += [(n - 1, n - 1, "codigo", _sin_marca(t)) for n, t in b.lineas if t.strip()]
        elif b.lineas and b.tipo != "oculto":
            out.append((b.lineas[0][0] - 1, b.lineas[-1][0] - 1, b.tipo, b.texto))
    return out


def traducir(texto: str, idioma: str, tabla: Tabla) -> str:
    """El mismo archivo con los párrafos de la tabla en otro idioma. Conserva viñetas, sangrías y el ancho de las líneas."""
    lineas = texto.split("\n")
    for primera, ultima, tipo, parrafo in reversed(_bloques(texto)):
        nuevo = tabla.traducir(parrafo, idioma)
        if nuevo is None:
            continue
        m = _PREFIJO.match(lineas[primera])
        cabeza = lineas[primera][: m.end()] if tipo in ("titulo", "vineta", "paso", "codigo") else m.group(1)
        if primera == ultima:
            lineas[primera] = cabeza + nuevo
        else:
            resto = re.match(r"\s*(?:>\s?)*\s*", lineas[primera + 1]).group(0)
            lineas[primera: ultima + 1] = _con_ancho(nuevo, cabeza, resto)
    cabezal, _, _ = paridad.encabezado(texto)
    for i in range(1, len(cabezal) + 1):
        m = re.match(r"^(compatibility:\s*)(.+?)\s*$", lineas[i])
        if m:
            for c in tabla.compatibilidad:
                if paridad.valor_yaml(m.group(2)) == c["es"]:
                    lineas[i] = m.group(1) + c[idioma]
        lineas[i] = re.sub(r"^(\s+language:\s*)es\s*$", lambda m: m.group(1) + idioma, lineas[i])
    return "\n".join(lineas)


# ------------------------------------------------------------------ copiar, revisar y buscar lo que falta
def propias(skills: list) -> list:
    return [s for s in skills if not s.startswith("vendored/")]


def copiar(skill: str, idioma: str, tabla: Tabla, locales: Path = paridad.LOCALES) -> int:
    """Copia una skill al otro idioma. Devuelve cuántos párrafos quedaron puestos, o -1 si ya existía."""
    es, otro = locales / "es" / "skills" / skill, locales / idioma / "skills" / skill
    if otro.exists():
        return -1
    puestos = 0
    for p in sorted(es.rglob("*")):
        if not p.is_file() or "__pycache__" in p.parts:
            continue
        destino = otro / p.relative_to(es)
        destino.parent.mkdir(parents=True, exist_ok=True)
        if p.suffix != ".md":
            shutil.copy(p, destino)
            continue
        texto = p.read_text(encoding="utf-8")
        puestos += sum(1 for *_, t in _bloques(texto) if tabla.traducir(t, idioma) is not None)
        destino.write_bytes(traducir(texto, idioma, tabla).encode("utf-8"))
    return puestos


def revisar(idioma: str, skills: list, tabla: Tabla, locales: Path = paridad.LOCALES, **kw) -> list:
    """Problemas: dónde una traducción no usa el texto de la tabla. Las excepciones son las de tests/datos/, regla «parrafos»."""
    motor = paridad.Motor(idioma, locales, **kw)
    for skill in propias(skills):
        for p in sorted((motor.otro / skill).rglob("*.md")):
            rel = p.relative_to(motor.otro).as_posix()
            original = motor.es / rel
            if not original.is_file():
                continue
            try:
                t_es, t_tr = original.read_text(encoding="utf-8"), p.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                continue                      # lo avisa tests/paridad_agentes.py
            fa, ca, na = paridad.encabezado(t_es)
            fb, cb, nb = paridad.encabezado(t_tr)
            suyas = {k: (v, n) for k, v, n in paridad.claves_yaml(fb)}
            for k, v, _ in paridad.claves_yaml(fa):
                for c in tabla.compatibilidad if k == "compatibility" and k in suyas else ():
                    if paridad.valor_yaml(v) == c["es"] and paridad.valor_yaml(suyas[k][0]) != c[idioma]:
                        motor.aviso(rel, suyas[k][1], "parrafos", f"compatibility va así: {c[idioma]}")
            for x, y in motor.emparejar(paridad.partir(ca, na), paridad.partir(cb, nb)):
                if x is None or y is None:
                    continue
                if x.tipo != "codigo":
                    pares = [(y.linea, x.texto, y.texto)]
                elif len(x.lineas) == len(y.lineas):
                    pares = [(n, _sin_marca(a), _sin_marca(b)) for (_, a), (n, b) in zip(x.lineas, y.lineas)]
                else:
                    continue
                for linea, a, b in pares:
                    hallado = tabla.reconocer(a)
                    if hallado:
                        va = _junta(tabla.escribir(*hallado, idioma))
                        if va != _junta(b):
                            motor.aviso(rel, linea, "parrafos", f"este párrafo está en la tabla ({hallado[0]}) y va así: {va}")
                        continue
                    for clave, datos in [h for _, h in tabla.partes(a) if h]:
                        va = _junta(tabla.escribir(clave, datos, idioma))
                        if va not in _junta(b):
                            motor.aviso(rel, linea, "parrafos", f"esta frase está en la tabla ({clave}) y va así: {va}")
    return sorted(motor.problemas, key=lambda p: (p.archivo, p.linea))


def _en_cuantos(locales: Path) -> tuple:
    """({párrafo: archivos}, {párrafo: cómo se ve}) de las skills propias en español. Su nombre pasa a ser {agente}."""
    raiz, out, muestra = locales / "es" / "skills", defaultdict(set), {}
    for skill in propias(paridad.todas(locales)):
        nombre = re.compile(re.escape(skill.rsplit("/", 1)[1]) + r"(?![\w-])")
        for p in sorted((raiz / skill).rglob("*.md")):
            for *_, texto in _bloques(p.read_text(encoding="utf-8")):
                t = _junta(texto)
                clave = nombre.sub("{agente}", t)
                out[clave].add(p.relative_to(raiz).as_posix())
                muestra.setdefault(clave, t)
    return out, muestra


def faltan(tabla: Tabla, locales: Path = paridad.LOCALES) -> dict:
    """{párrafo: archivos} de lo que está en tres archivos o más, lleva español y la tabla no reconoce."""
    motor = paridad.Motor("en", locales, excepciones={})
    veces, muestra = _en_cuantos(locales)
    return {muestra[k]: sorted(v) for k, v in veces.items()
            if len(v) >= DESDE_CUANTOS and not tabla.conoce(muestra[k]) and _lleva_espanol(muestra[k], motor)}


def _lleva_espanol(texto: str, motor: paridad.Motor) -> bool:
    """Si un párrafo repetido lleva algo en español fuera de los comandos, las rutas y los huecos."""
    return motor.parece_espanol(motor.sin_huecos(motor._limpia_prosa(texto)).strip())


def frases_repetidas(tabla: Tabla, locales: Path = paridad.LOCALES) -> dict:
    """Lo mismo con las frases y los paréntesis de los párrafos que no se repiten enteros. Es una ayuda: no es un error."""
    motor = paridad.Motor("en", locales, excepciones={})
    out, (veces, muestra) = defaultdict(set), _en_cuantos(locales)
    for k, v in veces.items():
        if tabla.conoce(muestra[k]):
            continue
        resto = " \0 ".join(pedazo for pedazo, h in tabla.partes(muestra[k]) if not h)
        frases = {f.strip(" .;:") for f in re.split(r"\0|(?<=[.!?;])\s+|\((?=[^()]{15,}\))|(?<=\w{3})\)", resto)}
        for f in frases:
            if len(f.split()) > 4 and _lleva_espanol(f, motor):
                out[f] |= v
    return {f: sorted(v) for f, v in out.items() if len(v) >= DESDE_CUANTOS}


def main(argv: list = None) -> int:
    ap = argparse.ArgumentParser(description="Los párrafos que se repiten en las skills, traducidos una sola vez.")
    ap.add_argument("idioma", nargs="?", help="en o pt")
    ap.add_argument("alcance", nargs="?", default="", help="una skill o un equipo (core/discovery)")
    ap.add_argument("--revisar", action="store_true", help="dice dónde una traducción no usa el texto de la tabla")
    ap.add_argument("--faltan", action="store_true", help="párrafos en español que se repiten y no están en la tabla")
    ap.add_argument("--locales", default=str(paridad.LOCALES), help="otra carpeta locales, para probar con una copia")
    a = ap.parse_args(argv)
    tabla, locales = Tabla(), Path(a.locales)
    if a.faltan:
        quedan, frases = faltan(tabla, locales), frases_repetidas(tabla, locales)
        for titulo, que in (("Párrafos", quedan), ("Frases dentro de otros párrafos (no es un error)", frases)):
            if que:
                print(f"{titulo}:\n")
            for t, archivos in sorted(que.items(), key=lambda x: -len(x[1])):
                print(f"{len(archivos)} archivos: {t}\n    " + "\n    ".join(archivos[:5]) + "\n")
        print(f"✗ Faltan {len(quedan)} párrafos en i18n/parrafos.json." if quedan else
              "✓ La tabla tiene todos los párrafos que se repiten.")
        return 1 if quedan else 0
    if a.idioma not in ("en", "pt"):
        print("✗ Di el idioma: en o pt. Ejemplo: python i18n/parrafos.py en core/discovery/encore-scout")
        return 1
    skills = propias(paridad.elegir(a.alcance, locales)[0])
    if not skills:
        print(f"✗ En español no hay ninguna skill propia ni equipo «{a.alcance}». Ejemplos: core/discovery, encore-scout.")
        return 1
    if a.revisar:
        hechas = [s for s in skills if (locales / a.idioma / "skills" / s).is_dir()]
        problemas = revisar(a.idioma, hechas, tabla, locales)
        for p in problemas:
            print(paridad.decir(p))
        print(f"\n✗ {len(problemas)} por corregir." if problemas else
              f"✓ {len(hechas)} skill{'s' if len(hechas) != 1 else ''} de «{a.idioma}» con los párrafos de la tabla.")
        return 1 if problemas else 0
    if not a.alcance:
        print("✗ Di qué skill o qué equipo copiar. Ejemplo: python i18n/parrafos.py en core/discovery/encore-scout")
        return 1
    for s in skills:
        n = copiar(s, a.idioma, tabla, locales)
        print(f"· {s}: ya existe en {a.idioma}. No la toqué." if n < 0 else
              f"✓ {s}: copiada a {a.idioma} con {n} párrafo{'s' if n != 1 else ''} de la tabla. Falta traducir el resto.")
    return 0


if __name__ == "__main__":
    for s in (sys.stdout, sys.stderr):
        if hasattr(s, "reconfigure"):
            s.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
