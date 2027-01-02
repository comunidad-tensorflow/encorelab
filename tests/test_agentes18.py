"""1.8: las skills de cada idioma hacen lo mismo que las de español.

El español es el original. Una skill traducida pasa por estas pruebas en cuanto existe en
``encorelab/locales/<idioma>/skills/``, esté publicado el idioma o no. Que falten skills solo es un error en un idioma
publicado. Si todavía no hay ninguna traducida, estas pruebas pasan.

El motor es ``tests/paridad_agentes.py`` y los párrafos repetidos son los de ``i18n/parrafos.py``. Los dos son también
herramientas para quien traduce: si algo falla aquí, córrelas y dicen el archivo, la línea y qué corregir.

    python tests/paridad_agentes.py en core/discovery/encore-scout
    python i18n/parrafos.py --revisar en core/discovery/encore-scout

Las excepciones van en ``tests/datos/agentes_excepciones.json``: ``{"<idioma>": {"<archivo>": {"<regla>": "motivo"}}}``.
La segunda mitad del archivo prueba el motor mismo, con skills inventadas.
"""
from __future__ import annotations

import fnmatch
import json
import re
import shutil
import subprocess
import sys
from functools import lru_cache
from pathlib import Path

import pytest

from encorelab import idioma

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "i18n"))

import parrafos  # noqa: E402  (i18n/ no es un paquete: es la herramienta de quien traduce)

paridad = parrafos.paridad
LOCALES = paridad.LOCALES
SKILLS = paridad.todas()
OTROS = sorted(p.parent.name for p in LOCALES.glob("*/skills") if p.parent.name != "es" and p.is_dir())
HECHAS = [(codigo, skill) for codigo in OTROS for skill in SKILLS if (LOCALES / codigo / "skills" / skill).is_dir()]
TABLA = parrafos.Tabla()
IDIOMAS = ("en", "pt")

por_idioma = pytest.mark.parametrize("codigo", IDIOMAS)
por_traducida = pytest.mark.parametrize("codigo, skill", HECHAS or [pytest.param("ninguno", "ninguna", marks=pytest.mark.skip(
    reason="todavía no hay skills traducidas en encorelab/locales/"))])


@lru_cache(maxsize=None)
def _motor(codigo: str) -> paridad.Motor:
    return paridad.Motor(codigo)          # uno por idioma: leer los mensajes y los títulos de todas las skills demora


def _dicho(problemas) -> str:
    return "\n".join(["", *map(paridad.decir, problemas)])


# ------------------------------------------------------------------ las skills traducidas
@por_traducida
def test_una_skill_traducida_hace_lo_mismo_que_la_de_espanol(codigo, skill):
    motor = _motor(codigo)
    motor.revisar([skill])
    problemas = [p for p in motor.problemas if p.archivo.startswith(skill + "/")]
    assert not problemas, _dicho(problemas)


@por_traducida
def test_una_skill_traducida_usa_los_parrafos_de_la_tabla(codigo, skill):
    problemas = parrafos.revisar(codigo, [skill], TABLA)
    assert not problemas, _dicho(problemas)


def _faltan(locales: Path = LOCALES) -> dict:
    """{idioma publicado: las skills que le faltan}. A un idioma sin publicar le pueden faltar."""
    todas = paridad.todas(locales)
    return {c: f for c in idioma.PUBLICADOS for f in [[s for s in todas if not (locales / c / "skills" / s).is_dir()]] if f}


def test_a_un_idioma_publicado_no_le_falta_ninguna_skill():
    assert not _faltan()


def test_ningun_idioma_trae_skills_que_no_estan_en_espanol():
    sobran = [p for c in OTROS for p in paridad.revisar(c).problemas if p.regla == "archivos" and "no existe esta skill" in p.texto]
    assert not sobran, _dicho(sobran)


# ------------------------------------------------------------------ el español, que es el original
@pytest.mark.parametrize("skill", SKILLS)
def test_las_descripciones_del_espanol_cumplen_la_regla_que_se_le_pide_a_la_traduccion(skill):
    larga = paridad.descripcion(LOCALES / "es" / "skills" / skill)
    assert 0 < len(larga.encode("utf-8")) <= 1024
    ficha = LOCALES / "es" / "skills" / skill / "agents" / "openai.yaml"
    if ficha.is_file():
        cortas = [paridad.valor_yaml(v) for k, v, _ in paridad.claves_yaml(ficha.read_text(encoding="utf-8").split("\n"), 1)
                  if k.endswith("short_description")]
        assert len(cortas) == 1
        assert not paridad.problema_short(cortas[0]), cortas[0]


def test_la_tabla_de_huecos_trae_todos_los_de_las_skills():
    assert not paridad.huecos_sin_tabla(), "agrégalos a tests/datos/huecos.json, con su inglés y su portugués"


def test_la_tabla_de_parrafos_trae_todos_los_que_se_repiten():
    faltan = parrafos.faltan(TABLA)
    assert not faltan, "agrégalos a i18n/parrafos.json, con su inglés y su portugués:\n" + "\n".join(faltan)


# ------------------------------------------------------------------ las tablas
def _datos(nombre: str) -> dict:
    return json.loads((paridad.DATOS / nombre).read_text(encoding="utf-8"))


def _formas(v) -> list:
    return [v] if isinstance(v, str) else v


@por_idioma
def test_cada_hueco_de_la_tabla_tiene_su_traduccion_y_la_misma_forma(codigo):
    malos = []
    for parte in ("huecos", "sueltos", "rotulos", "terminos"):
        for hueco, v in _datos("huecos.json")[parte].items():
            for otro in _formas(v.get(codigo, "")):
                if not otro.strip() or re.search("[«»—]", otro) or [otro.count(c) for c in "<>[]"] != [hueco.count(c) for c in "<>[]"]:
                    malos.append((hueco, otro))
                elif parte == "huecos" and " " not in hueco and " " in otro:
                    malos.append((hueco, otro))           # un hueco sin espacios va sin espacios
    assert not malos


@por_idioma
def test_la_tabla_de_parrafos_cumple_lo_mismo_que_una_skill(codigo):
    """El inglés y el portugués de la tabla pasan por el mismo motor: los mismos huecos, comandos, cifras y mensajes."""
    ejemplos = {"agente": "encore-scout", "origen": "reversa-scout@1.3.6", "archivo": "risks.md", "clave": "risks",
                "gancho": "after-plan", "numero": "6"}
    assert set(ejemplos) == set(TABLA.huecos)
    motor, distintos = paridad.Motor(codigo, excepciones={}), []
    for clave, p in {**TABLA.parrafos, **TABLA.trozos}.items():
        for forma in TABLA.formas(p):
            suyos = [sorted(set(h for h in re.findall(r"\{(\w+)\}", t) if h in TABLA.huecos)) for t in (forma, p[codigo])]
            if suyos[0] != suyos[1]:
                distintos.append(clave)
            es = re.sub(r"\{(\w+)\}", lambda m: ejemplos.get(m.group(1), m.group(0)), forma)
            tr = TABLA.escribir(clave, ejemplos, codigo)
            motor.comparar_texto(clave, 1, es, tr)
            motor.restos(clave, 1, tr, es=es)
    assert not distintos
    assert not motor.problemas, _dicho(motor.problemas)
    for c in TABLA.compatibilidad:
        assert c[codigo].strip() and c[codigo] != c["es"]


def test_una_frase_de_la_tabla_no_esta_dos_veces():
    formas = [" ".join(f.split()) for p in [*TABLA.parrafos.values(), *TABLA.trozos.values()] for f in TABLA.formas(p)]
    assert sorted(formas) == sorted(set(formas))


@por_idioma
def test_las_palabras_de_la_lista_no_son_palabras_del_otro_idioma(codigo):
    """Los mensajes del programa ya están bien traducidos: lo que el motor marca ahí y su español no dice, es un error suyo."""
    motor, falsas = paridad.Motor(codigo, excepciones={}), []
    for f in sorted((LOCALES / codigo / "mensajes").glob("*.json")):
        es = json.loads((LOCALES / "es" / "mensajes" / f.name).read_text(encoding="utf-8"))
        for clave, texto in json.loads(f.read_text(encoding="utf-8")).items():
            motor.problemas.clear()
            motor.restos(f"{f.stem}.{clave}", 1, texto, es=es[clave])
            for p in motor.problemas:
                # un valor que el programa lee sí queda en español: «encorelab medida answer tienes sistema-aqui»
                marcadas = re.sub(r"^en español: |…$", "", p.texto).split(", ")
                if p.regla != "restos" or not all(re.search(rf"\b{re.escape(m)}\b", es[clave]) for m in marcadas):
                    falsas.append(p)
    assert not falsas, _dicho(falsas)


@por_idioma
def test_el_programa_ya_cumple_los_terminos_y_no_cae_en_los_falsos_amigos(codigo):
    """Los mensajes del programa están revisados: si uno cae en un falso amigo o en una forma de Portugal, la lista está mal."""
    motor = paridad.Motor(codigo, excepciones={})
    assert motor.falsos and motor.terminos and bool(motor.de_portugal) == (codigo == "pt")
    for f in sorted((LOCALES / codigo / "mensajes").glob("*.json")):
        es = json.loads((LOCALES / "es" / "mensajes" / f.name).read_text(encoding="utf-8"))
        for clave, texto in json.loads(f.read_text(encoding="utf-8")).items():
            motor.comparar_falsos(f"{f.stem}.{clave}", 1, es[clave], texto)
            motor.restos(f"{f.stem}.{clave}", 1, texto, es=es[clave])
    malos = [p for p in motor.problemas if p.regla in ("mensajes", "portugal")]
    assert not malos, _dicho(malos)


def test_las_excepciones_dicen_su_motivo_y_apuntan_a_algo_que_existe():
    raiz = LOCALES / "es" / "skills"
    archivos = [p.relative_to(raiz).as_posix() for p in raiz.rglob("*") if p.is_file()]
    for codigo, suyas in _datos("agentes_excepciones.json").items():
        assert codigo in IDIOMAS
        for patron, reglas in suyas.items():
            assert any(fnmatch.fnmatchcase(a, patron) for a in archivos), patron
            assert reglas and set(reglas) <= set(paridad.REGLAS), patron
            for permitido in reglas.values():
                for motivo in [permitido] if isinstance(permitido, str) else permitido.values():
                    assert len(motivo) > 20, f"{patron}: di por qué se permite"


# ================================================================== el motor, con skills inventadas
SKILL = "core/discovery/encore-prueba"
ES = {
    "SKILL.md": """---
name: encore-prueba
description: "Revisa los archivos del proyecto y deja un informe corto para el equipo. Úsalo con /encore-prueba."
compatibility: Claude Code, Codex, Cursor, Gemini CLI y demás engines compatibles con Agent Skills.
argument-hint: "[archivo]"
metadata:
  version: "1.0.0"
encorelab:
  team: discovery
  phase: reconocimiento
  language: es
---

# Cómo revisar un proyecto

Lee cada archivo y escribe lo que encuentres, con una frase para cada cosa que le sirva a la persona que lo va a leer
después. **Nunca borres nada del proyecto.**

## Entrada

1. Corre `encorelab facts --json` y lee `.encorelab/facts.json`.
2. Si falta `target_path`, corre `encorelab decide add --title "<título>"` y sigue.

## Señales

| Señal | Qué quiere decir | Regla |
|---|---|---|
| 🟢 | Hay una prueba que lo demuestra | RF-01 |
| 🔴 | Todavía nadie lo probó | C-otra-002 |

- Guarda el informe en `_encore_sdd/<unidad>/informe.md`, con 3 ejemplos → y avisa.
- La tabla se llena como dice [su guía](references/guia.md), § *Cómo se llena*.
- Si falta algo, pregunta "¿Qué parte del sistema quieres revisar?" y espera la respuesta.

<!-- encorelab:inicio -->

```bash
encorelab claims new --type regla   # anota la regla
```

## Al terminar

Sigue con `/encoreloop`. Si algo quedó sin probar, vuelve a § *Entrada*.
""",
    "references/guia.md": """# Guía de la tabla

## Cómo se llena

Una fila por archivo. El ejemplo del cliente:

```json
{"archivo": "ventas.py", "nota": "Calcula el precio final"}
```
""",
    "agents/openai.yaml": """interface:
  display_name: "EncoreLab Prueba"
  short_description: "Revisa los archivos del proyecto y deja un informe corto"
policy:
  allow_implicit_invocation: false
""",
    "references/esquema.json": '{"type": "object", "required": ["archivo", "nota"]}\n',
    "scripts/cuenta.py": "# Cuenta las filas\nprint(len(open('tabla.csv', encoding='utf-8').readlines()))\n",
}
EN = {
    "SKILL.md": """---
name: encore-prueba
description: "Reviews the project files and leaves a short report for the team. Use it with /encore-prueba."
compatibility: Claude Code, Codex, Cursor, Gemini CLI, and other engines compatible with Agent Skills.
argument-hint: "[file]"
metadata:
  version: "1.0.0"
encorelab:
  team: discovery
  phase: reconocimiento
  language: en
---

# How to review a project

Read each file and write down what you find, with one sentence for each thing that helps the person who will read it
later. **Never delete anything from the project.**

## Input

1. Run `encorelab facts --json` and read `.encorelab/facts.json`.
2. If `target_path` is missing, run `encorelab decide add --title "<title>"` and go on.

## Signals

| Signal | What it means | Rule |
|---|---|---|
| 🟢 | There is a test that proves it | RF-01 |
| 🔴 | Nobody has tested it yet | C-otra-002 |

- Save the report in `_encore_sdd/<unit>/informe.md`, with 3 examples → and let people know.
- Fill in the table as [its guide](references/guia.md) says, § *How to fill it in*.
- If something is missing, ask "Which part of the system do you want to review?" and wait for the answer.

<!-- encorelab:inicio -->

```bash
encorelab claims new --type regla   # write down the rule
```

## When you finish

Go on with `/encoreloop`. If something was left untested, go back to § *Input*.
""",
    "references/guia.md": """# Guide to the table

## How to fill it in

One row per file. The example from the client:

```json
{"archivo": "ventas.py", "nota": "Calculates the final price"}
```
""",
    "agents/openai.yaml": """interface:
  display_name: "EncoreLab Prueba"
  short_description: "Reviews the project files and leaves a short report"
policy:
  allow_implicit_invocation: false
""",
}
PT = {
    "SKILL.md": """---
name: encore-prueba
description: "Revisa os arquivos do projeto e deixa um relatório curto para a equipe. Use com /encore-prueba."
compatibility: Claude Code, Codex, Cursor, Gemini CLI e outras engines compatíveis com Agent Skills.
argument-hint: "[arquivo]"
metadata:
  version: "1.0.0"
encorelab:
  team: discovery
  phase: reconocimiento
  language: pt
---

# Como revisar um projeto

Leia cada arquivo e escreva o que encontrar, com uma frase para cada coisa que sirva para a pessoa que vai ler
depois. **Nunca apague nada do projeto.**

## Entrada

1. Rode `encorelab facts --json` e leia `.encorelab/facts.json`.
2. Se faltar `target_path`, rode `encorelab decide add --title "<título>"` e siga.

## Sinais

| Sinal | O que quer dizer | Regra |
|---|---|---|
| 🟢 | Há um teste que comprova | RF-01 |
| 🔴 | Ninguém testou ainda | C-otra-002 |

- Salve o relatório em `_encore_sdd/<unidade>/informe.md`, com 3 exemplos → e avise.
- A tabela se preenche como diz [o guia dela](references/guia.md), § *Como preencher*.
- Se faltar algo, pergunte “Que parte do sistema você quer revisar?” e espere a resposta.

<!-- encorelab:inicio -->

```bash
encorelab claims new --type regla   # anote a regra
```

## Ao terminar

Siga com `/encoreloop`. Se algo ficou sem testar, volte para § *Entrada*.
""",
    "references/guia.md": """# Guia da tabela

## Como preencher

Uma linha por arquivo. O exemplo do cliente:

```json
{"archivo": "ventas.py", "nota": "Calcula o preço final"}
```
""",
    "agents/openai.yaml": """interface:
  display_name: "EncoreLab Prueba"
  short_description: "Revisa os arquivos do projeto e deixa um relatório curto"
policy:
  allow_implicit_invocation: false
""",
}
MENSAJES = {
    "es": {"pregunta": "¿Qué parte del sistema quieres revisar?", "listo": "Listo: el informe quedó en {archivo}."},
    "en": {"pregunta": "Which part of the system do you want to review?", "listo": "Done: the report is in {archivo}."},
    "pt": {"pregunta": "Que parte do sistema você quer revisar?", "listo": "Pronto: o relatório ficou em {archivo}."},
}
TEXTOS = {"es": ES, "en": EN, "pt": PT}


def _escribe(p: Path, texto: str) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(texto.encode("utf-8"))


@pytest.fixture
def mundo(tmp_path) -> Path:
    """Una carpeta ``locales`` con una skill inventada en los tres idiomas, bien traducida."""
    locales = tmp_path / "locales"
    for codigo, archivos in TEXTOS.items():
        _escribe(locales / codigo / "mensajes" / "prueba.json", json.dumps(MENSAJES[codigo], ensure_ascii=False))
        for nombre, texto in {**ES, **archivos}.items():
            _escribe(locales / codigo / "skills" / SKILL / nombre, texto)
    return locales


def _cambia(locales: Path, codigo: str, archivo: str, antes: str, despues: str) -> None:
    p = locales / codigo / "skills" / SKILL / archivo
    texto = p.read_bytes().decode("utf-8")
    assert antes in texto, f"la prueba quiere cambiar «{antes}», que no está en {archivo}"
    _escribe(p, texto.replace(antes, despues, 1))


def _problemas(locales: Path, codigo: str, **kw) -> list:
    return paridad.revisar(codigo, SKILL, locales, **{"excepciones": {}, **kw}).problemas


@por_idioma
def test_una_traduccion_bien_hecha_no_tiene_problemas(mundo, codigo):
    r = paridad.revisar(codigo, "", mundo, excepciones={})
    assert not r.problemas, _dicho(r.problemas)
    assert (r.revisadas, r.faltan) == ([SKILL], [])
    assert not parrafos.revisar(codigo, [SKILL], TABLA, mundo)


# (regla, idioma, archivo, lo que dice, lo que se rompe, una parte del aviso)
ROTO = [
    ("encabezado", "en", "SKILL.md", "name: encore-prueba", "name: encore-test", "name es «encore-prueba»"),
    ("encabezado", "pt", "SKILL.md", "  language: pt", "  language: es", "va pt"),
    ("encabezado", "en", "SKILL.md", "  team: discovery\n", "", "falta la clave encorelab.team"),
    ("encabezado", "en", "SKILL.md", "  version:", "  versión_: 1\n  version:", "sobra la clave"),
    ("encabezado", "en", "SKILL.md", "  team: discovery\n  phase: reconocimiento\n", "  phase: reconocimiento\n  team: discovery\n", "mismo orden"),
    ("encabezado", "en", "SKILL.md", "phase: reconocimiento", "phase: reconnaissance", "phase es «reconocimiento»"),
    ("encabezado", "en", "SKILL.md", 'hint: "[file]"', 'hint: "file"', "corchetes"),
    ("encabezado", "en", "SKILL.md", 'description: "Reviews the project files and', 'description: Reviews: the project files and', "comillas"),
    ("descripcion", "en", "SKILL.md", "a short report for the team", "a short report for the team" + " and more" * 120, "el tope es 1024"),
    ("descripcion", "en", "SKILL.md", EN["SKILL.md"].split("\n")[2], ES["SKILL.md"].split("\n")[2], "la misma que en español"),
    ("descripcion", "pt", "SKILL.md", PT["SKILL.md"].split("\n")[2], 'description: ""', "vacía"),
    ("descripcion", "en", "agents/openai.yaml", "Reviews the project files", "Checks the project files", "el comienzo de la description"),
    ("descripcion", "en", "agents/openai.yaml", "a short report", "a short report " + "x" * 120, "el tope es 120"),
    ("codigo", "en", "SKILL.md", "encorelab facts --json", "encorelab fact --json", "falta `encorelab facts --json`"),
    ("codigo", "pt", "SKILL.md", "facts --json", "facts", "falta `encorelab facts --json`"),
    ("codigo", "en", "SKILL.md", "`target_path`", "`target_route`", "falta `target_path`"),
    ("codigo", "en", "SKILL.md", "`/encoreloop`", "`/encore-loop`", "falta `/encoreloop`"),
    ("codigo", "en", "SKILL.md", "`.encorelab/facts.json`", "the facts file", "falta `.encorelab/facts.json`"),
    ("codigo", "en", "SKILL.md", "`.encorelab/facts.json`", ".encorelab/facts.json", "perdió sus acentos graves"),
    ("codigo", "en", "SKILL.md", "and go on.", "and go on with `--force`.", "no está en el español"),
    ("codigo", "en", "SKILL.md", "with 3 examples", "with 5 examples", "falta la cifra 3"),
    ("codigo", "en", "SKILL.md", "--type regla", "--type rule", "en el bloque de código falta la línea"),
    ("codigo", "en", "references/guia.md", '"archivo": ', '"file": ', "falta la clave «archivo»"),
    ("codigo", "en", "SKILL.md", "**Never delete anything", "**Delete anything", "«nunca»"),
    ("huecos", "en", "SKILL.md", "/<unit>/", "/<unidad>/", "se escribe `_encore_sdd/<unit>/informe.md`"),
    ("huecos", "pt", "SKILL.md", "/<unidade>/", "/<módulo>/", "<unidade>"),
    ("estructura", "en", "SKILL.md", "## Signals", "### Signals", "nivel 2 en español y 3 aquí"),
    ("estructura", "en", "SKILL.md", "| 🔴 | Nobody has tested it yet | C-otra-002 |\n", "", "falta una fila"),
    ("estructura", "pt", "SKILL.md", "| Há um teste que comprova |", "|", "las columnas de la fila"),
    ("estructura", "en", "SKILL.md", "```bash", "```sh", "etiqueta «bash»"),
    ("estructura", "en", "SKILL.md", "- Fill in the table", "Fill in the table", "viñeta"),
    ("estructura", "en", "SKILL.md", "2. If `target_path`", "3. If `target_path`", "empieza con «2»"),
    ("estructura", "en", "SKILL.md", "\n## When you finish\n", "", "falta un título"),
    ("estructura", "en", "references/guia.md", "One row per file.", "- One more thing.\n\nOne row per file.", "sobra una viñeta"),
    ("simbolos", "en", "SKILL.md", "| 🟢 |", "| 🟡 |", "falta 🟢; sobra 🟡"),
    ("simbolos", "pt", "SKILL.md", "→ e avise", "e avise", "falta →"),
    ("marcas", "en", "SKILL.md", "<!-- encorelab:inicio -->", "<!-- encorelab:start -->", "falta la marca"),
    ("identificadores", "en", "SKILL.md", "C-otra-002", "C-other-002", "falta C-otra-002"),
    ("identificadores", "pt", "SKILL.md", "RF-01", "RF-10", "falta RF-01"),
    ("enlaces", "en", "SKILL.md", "(references/guia.md)", "(references/guide.md)", "falta el enlace a references/guia.md"),
    ("titulos", "en", "SKILL.md", "§ *How to fill it in*", "§ *How it is filled in*", "ese título es *How to fill it in*"),
    ("titulos", "en", "SKILL.md", "back to § *Input*", "back to § *Entry*", "ese título es *Input*"),
    ("raya", "en", "SKILL.md", "Go on with", "Go on — with", "raya larga"),
    ("raya", "pt", "SKILL.md", "deixa um relatório", "deixa — um relatório", "raya larga en la description"),
    ("comillas", "pt", "SKILL.md", "“Que parte do sistema você quer revisar?”", "«Que parte do sistema você quer revisar?»", "« »"),
    ("restos", "en", "SKILL.md", "what you find", "lo que encuentres", "en español"),
    ("restos", "pt", "SKILL.md", "Ninguém testou ainda", "Todavía ninguém testou", "Todavía"),
    ("restos", "pt", "SKILL.md", "e escreva o que", "y escreva o que", "en español: y"),
    ("restos", "en", "SKILL.md", "# write down the rule", "# anota la regla", "en español"),
    ("restos", "en", "references/guia.md", "# Guide to the table", "# Guía de la tabla", "en español"),
    ("portugal", "pt", "SKILL.md", "Leia cada arquivo", "Leia cada ficheiro", "en Brasil es «arquivo»"),
    ("portugal", "pt", "SKILL.md", "para a equipe", "para a equipa", "en Brasil es «equipe»"),
    ("portugal", "pt", "SKILL.md", "que vai ler", "que está a ler", "gerundio"),
    ("largo", "en", "SKILL.md", ", with one sentence for each thing that helps the person who will read it\nlater", "", "falta o sobra una parte"),
    ("mensajes", "en", "SKILL.md", "Which part of the system do you want to review?", "What do you want to look at?", "es un mensaje del programa"),
    ("bytes", "en", "references/esquema.json", '"archivo"', '"file"', "byte por byte"),
    ("bytes", "pt", "scripts/cuenta.py", "# Cuenta las filas", "# Conta as linhas", "byte por byte"),
]


@pytest.mark.parametrize("regla, codigo, archivo, antes, despues, aviso", ROTO,
                         ids=[f"{i}-{r[0]}-{r[1]}" for i, r in enumerate(ROTO)])
def test_el_motor_ve_lo_que_se_rompe(mundo, regla, codigo, archivo, antes, despues, aviso):
    _cambia(mundo, codigo, archivo, antes, despues)
    problemas = _problemas(mundo, codigo)
    assert [p for p in problemas if p.regla == regla and aviso in p.texto and p.archivo == f"{SKILL}/{archivo}"], _dicho(problemas)


def test_cada_regla_tiene_su_prueba():
    assert {r[0] for r in ROTO} | {"archivos", "parrafos"} == set(paridad.REGLAS)


# Lo que cambia de verdad al traducir, o lo que una buena traducción puede hacer distinto: (idioma, archivo, antes, después)
BIEN = [
    ("en", "SKILL.md", "with one sentence for each thing", "and keep it to one sentence for each thing"),            # otra redacción
    ("en", "SKILL.md", "Read each file and write down what you find, with one sentence for each thing that helps the person who will read it\n"
                       "later. ", "Read each file and write down what you find, with one sentence for\neach thing that helps the person who\n"
                                  "will read it later. "),                                                          # cortada en otra parte
    ("en", "SKILL.md", '--title "<title>"', '--title "<short title>"'),                                                  # un texto entre comillas
    ("en", "SKILL.md", "3 examples", "3 good examples (for instance, a red one)"),
    ("en", "SKILL.md", "Run `encorelab facts --json` and read `.encorelab/facts.json`",
     "Read `.encorelab/facts.json` after you run `encorelab facts --json`"),                                       # otro orden
    ("en", "SKILL.md", "Nobody has tested it yet", "Nobody has tested it yet, in the nuevo route"),                     # el nombre de una ruta
    ("en", "SKILL.md", "what you find", "what you find in the `datos` phase"),                                        # una clave del programa
    ("en", "SKILL.md", "and go on.", "and go on. Use the normal base, the final idea, and the formal area."),        # se escriben igual
    ("en", "SKILL.md", "what you find", "the x and y axis"),                                                          # «y» no es siempre español
    ("pt", "SKILL.md", "Ninguém testou ainda", "Ninguém testou ainda o caso normal do cliente"),
    ("pt", "SKILL.md", "Siga com", "De fato, siga com"),                                                             # «de fato» es de Brasil
    ("pt", "SKILL.md", "Há um teste que comprova", "Existe um teste que comprova"),
    ("pt", "SKILL.md", "Use com /encore-prueba", "Use com o comando /encore-prueba"),
    ("pt", "references/guia.md", "Calcula o preço final", "Calcula o total"),                                      # el texto de un ejemplo
    ("en", "references/guia.md", "ventas.py", "ventas.py"),
]


@pytest.mark.parametrize("codigo, archivo, antes, despues", BIEN, ids=[f"{i}-{b[0]}" for i, b in enumerate(BIEN)])
def test_el_motor_no_se_queja_de_una_buena_traduccion(mundo, codigo, archivo, antes, despues):
    _cambia(mundo, codigo, archivo, antes, despues)
    problemas = _problemas(mundo, codigo)
    assert not problemas, _dicho(problemas)


# Un texto en español, su buena traducción y una rota: (regla, idioma, español, bien, mal, una parte del aviso)
PARES = [
    # lo que se prohíbe, frase por frase
    ("codigo", "en", "Lee el plan. El agente no cambia los archivos del legado.",
     "Read the plan. The agent does not change the legacy files.", "Read the plan. The agent changes the legacy files.", "el español dice que no"),
    ("codigo", "en", "No abras la base y no la copies. No escribas en `main`.",       # las negaciones de una frase no tapan la que falta en otra
     "Do not open the database and do not copy it. Do not write to `main`.",
     "Do not open the database and do not copy it. Write to `main`.", "el español dice que no"),
    ("codigo", "pt", "Cierra el lote sin pruebas pendientes. Sigue con el otro.",
     "Feche o lote sem testes pendentes. Siga com o outro.", "Feche o lote com testes pendentes. Siga com o outro.", "el español dice que no"),
    ("codigo", "en", "Guarda el resultado en la carpeta. Avisa al equipo.",
     "Save the result in the folder. Tell the team.", "Do not save the result in the folder. Tell the team.", "el español no lo dice"),
    ("codigo", "pt", "Guarda el resultado en la carpeta. Avisa al equipo.",
     "Salve o resultado na pasta. Avise a equipe.", "Não salve o resultado na pasta. Avise a equipe.", "el español no lo dice"),
    ("codigo", "en", "El nombre no se cambia. Úsalo igual.", "The name stays the same. Use it as it is.",
     "The name changes. Use it as it is.", "el español dice que no"),
    # una frase que se perdió
    ("largo", "en", "Lee el plan completo antes de empezar. Anota cada duda en el informe. Avisa a la persona cuando termines.",
     "Read the whole plan before you start. Write down every question in the report, and tell the person when you finish.",
     "Read the whole plan before you start. Tell the person when you finish.", "¿falta una?"),
    ("largo", "pt", "Lee el plan completo antes de empezar. Anota cada duda en el informe. Avisa a la persona cuando termines.",
     "Leia o plano completo antes de começar. Anote cada dúvida no relatório e avise a pessoa quando terminar.",
     "Leia o plano completo antes de começar. Avise a pessoa quando terminar.", "¿falta una?"),
    # una tabla con las columnas cambiadas
    ("estructura", "en", "| Comando | Salida |\n|---|---|\n| `encorelab facts` | `facts.json` |",
     "| Command | Output |\n|---|---|\n| `encorelab facts` | `facts.json` |",
     "| Command | Output |\n|---|---|\n| `facts.json` | `encorelab facts` |", "va en la columna 1"),
    # los valores fijos de un ejemplo
    ("codigo", "en", '```json\n{"action": "transformar", "label": "Cerrar mes"}\n```',
     '```json\n{"action": "transformar", "label": "Close month"}\n```', '```json\n{"action": "transform", "label": "Close month"}\n```',
     "action es «transformar»"),
    ("codigo", "pt", "```yaml\nstatus: completed\n```", "```yaml\nstatus: completed\n```", "```yaml\nstatus: concluído\n```", "status es «completed»"),
    ("codigo", "en", '```js\nboton.emit("pedido-cerrado");\n```', '```js\nboton.emit("pedido-cerrado");\n```',
     '```js\nboton.emit("order-closed");\n```', "es un nombre del programa"),
    ("codigo", "pt", '```html\n<html lang="es">\n```', '```html\n<html lang="pt-BR">\n```', '```html\n<html lang="es">\n```', 'lang="pt-BR"'),
    # la raya disfrazada
    ("raya", "en", "El plan es corto: tres pasos.", "The plan is short: three steps.", "The plan is short - three steps.", "raya larga"),
    # portugués de Brasil, y el género del glosario
    ("portugal", "pt", "Revisa la base de datos.", "Revise o banco de dados.", "Revise a base de dados.", "banco de dados"),
    ("portugal", "pt", "Escribe el handoff.", "Escreva o handoff.", "Escreva a handoff.", "o handoff"),
    ("portugal", "pt", "Revisa tu plan.", "Revise o seu plano.", "Revise o teu plano.", "«teu»"),
    # los términos del glosario y los falsos amigos
    ("mensajes", "en", "Anota cada hallazgo.", "Write down each finding.", "Write down each discovery.", "«hallazgo» es finding"),
    ("mensajes", "pt", "Anota el supuesto.", "Anote a suposição.", "Anote o suposto.", "suposto"),
    ("mensajes", "en", "Mira el estado actual.", "Look at the current status.", "Look at the actual status.", "falso amigo"),
]


def _agrega(mundo: Path, codigo: str, es: str, tr: str) -> list:
    """Los problemas de una skill con un texto más al final de su guía."""
    for quien, texto in (("es", es), (codigo, tr)):
        p = mundo / quien / "skills" / SKILL / "references" / "guia.md"
        _escribe(p, TEXTOS[quien]["references/guia.md"] + f"\n{texto}\n")
    return _problemas(mundo, codigo)


@pytest.mark.parametrize("regla, codigo, es, bien, mal, aviso", PARES, ids=[f"{i}-{p[0]}-{p[1]}" for i, p in enumerate(PARES)])
def test_el_motor_distingue_una_buena_traduccion_de_una_rota(mundo, regla, codigo, es, bien, mal, aviso):
    problemas = _agrega(mundo, codigo, es, bien)
    assert not problemas, _dicho(problemas)
    problemas = _agrega(mundo, codigo, es, mal)
    assert [p for p in problemas if p.regla == regla and aviso in p.texto], _dicho(problemas)


def test_los_archivos_que_faltan_y_los_que_sobran(mundo):
    suya = mundo / "en" / "skills" / SKILL
    (suya / "references" / "guia.md").unlink()
    _escribe(suya / "references" / "guide.md", "# Guide\n")
    dicho = {(p.archivo, p.texto) for p in _problemas(mundo, "en") if p.regla == "archivos"}
    assert dicho == {(f"{SKILL}/references/guia.md", "falta este archivo"),
                     (f"{SKILL}/references/guide.md", "este archivo no está en el español")}


def test_una_skill_que_no_existe_en_espanol_se_avisa(mundo):
    _escribe(mundo / "en" / "skills" / "core" / "discovery" / "encore-nueva" / "SKILL.md", "---\nname: encore-nueva\n---\n")
    assert [p.regla for p in paridad.revisar("en", "", mundo, excepciones={}).problemas] == ["archivos"]


def test_un_archivo_roto_se_avisa_y_no_detiene_la_revision(mundo):
    suya = mundo / "en" / "skills" / SKILL
    (suya / "references" / "guia.md").write_bytes("# Guide\n\ncaf\xe9\n".encode("latin-1"))
    _escribe(suya / "SKILL.md", "\ufeff" + EN["SKILL.md"].replace("\n", "\r\n"))
    textos = [p.texto for p in _problemas(mundo, "en") if p.regla == "bytes"]
    assert any("UTF-8" in t for t in textos) and any("BOM" in t for t in textos) and any("Windows" in t for t in textos)


def test_un_hueco_largo_se_traduce_libre_pero_tiene_que_estar(mundo):
    largo = "<lo que la persona contó de su último cierre de mes>"
    _cambia(mundo, "es", "SKILL.md", "y sigue.", f"y sigue con {largo}.")
    _cambia(mundo, "en", "SKILL.md", "and go on.", "and go on with <what the person said about their last month-end close>.")
    assert not _problemas(mundo, "en")
    _cambia(mundo, "en", "SKILL.md", "<what the person said about their last month-end close>", "what they said")
    assert [p.regla for p in _problemas(mundo, "en")] == ["huecos"]


# ------------------------------------------------------------------ las excepciones
def test_una_excepcion_calla_solo_su_regla_y_su_archivo(mundo):
    _cambia(mundo, "en", "SKILL.md", "Go on with", "Go on — with")
    _cambia(mundo, "en", "SKILL.md", "| 🟢 |", "| 🟡 |")
    motivo = "El original trae una raya larga."
    for archivo, quedan in ((f"{SKILL}/SKILL.md", ["simbolos"]), (f"{SKILL}/*", ["simbolos"]), (f"{SKILL}/otro.md", ["simbolos", "raya"])):
        r = paridad.revisar("en", SKILL, mundo, excepciones={"en": {archivo: {"raya": motivo}}})
        assert sorted(p.regla for p in r.problemas) == sorted(quedan)
        assert r.permitidos == 2 - len(quedan)
    assert len(_problemas(mundo, "en", excepciones={"pt": {f"{SKILL}/SKILL.md": {"raya": motivo}}})) == 2


def test_una_excepcion_puede_ser_de_un_solo_aviso_y_se_dice_si_sobra(mundo):
    _cambia(mundo, "en", "SKILL.md", "`.encorelab/facts.json`", ".encorelab/facts.json")
    _cambia(mundo, "en", "SKILL.md", "with 3 examples", "with 5 examples")
    una = {"en": {f"{SKILL}/SKILL.md": {"codigo": {"perdió sus acentos graves": "El original lo escribe así.", "no sale": "Ya no hace falta."}}}}
    r = paridad.revisar("en", SKILL, mundo, excepciones=una)
    assert [p.texto for p in r.problemas] == ["falta la cifra 3"]
    assert r.sin_uso == [(f"{SKILL}/SKILL.md", "codigo", "no sale")]


# ------------------------------------------------------------------ publicado o no
def test_que_falten_skills_solo_es_un_error_en_un_idioma_publicado(mundo, monkeypatch):
    _escribe(mundo / "es" / "skills" / "core" / "discovery" / "encore-otra" / "SKILL.md", ES["SKILL.md"])
    r = paridad.revisar("en", "", mundo, excepciones={})
    assert not r.problemas and r.faltan == ["core/discovery/encore-otra"]
    monkeypatch.setattr(idioma, "PUBLICADOS", ("es",))
    assert not _faltan(mundo)
    monkeypatch.setattr(idioma, "PUBLICADOS", ("es", "en"))
    assert _faltan(mundo) == {"en": ["core/discovery/encore-otra"]}


def test_sin_ninguna_carpeta_de_skills_no_hay_problemas(mundo):
    shutil.rmtree(mundo / "en" / "skills")
    r = paridad.revisar("en", "", mundo, excepciones={})
    assert not r.problemas and r.faltan == [SKILL]


# ------------------------------------------------------------------ las dos herramientas, desde la línea de comandos
def test_la_herramienta_sale_con_cero_o_con_uno(mundo, capsys):
    donde = ["--locales", str(mundo)]
    for alcance in ([], ["core/discovery"], [SKILL], ["encore-prueba"]):
        assert paridad.main(["en", *alcance, *donde]) == 0
        assert "sin nada que corregir" in capsys.readouterr().out
    _cambia(mundo, "en", "SKILL.md", "Go on with", "Go on — with")
    assert paridad.main(["en", *donde]) == 1
    linea = EN["SKILL.md"].split("\n").index(next(x for x in EN["SKILL.md"].split("\n") if x.startswith("Go on with"))) + 1
    assert f"{SKILL}/SKILL.md:{linea}: [raya]" in capsys.readouterr().out
    assert paridad.main(["en", "--regla", "restos", *donde]) == 0          # solo esa regla
    for malo in (["fr", *donde], ["es", *donde], ["en", "no-existe", *donde]):
        assert paridad.main(malo) == 1
    shutil.rmtree(mundo / "pt" / "skills" / SKILL)
    assert paridad.main(["pt", "core/discovery", *donde]) == 0             # falta, y el equipo puede estar a medias
    assert paridad.main(["pt", SKILL, *donde]) == 1                        # la pediste por su nombre y no está


def test_las_herramientas_corren_solas_sin_instalar_nada(mundo, tmp_path):
    for orden in (["tests/paridad_agentes.py", "en"], ["i18n/parrafos.py", "--revisar", "pt"]):
        r = subprocess.run([sys.executable, str(RAIZ / orden[0]), *orden[1:], "--locales", str(mundo)], cwd=str(tmp_path),
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding="utf-8")
        assert r.returncode == 0 and "✓" in r.stdout, r.stdout


# ------------------------------------------------------------------ los párrafos repetidos
def _ejemplo() -> tuple:
    """(clave, español, inglés) de un párrafo largo de la tabla que nombra al agente, tomado de la tabla de hoy."""
    clave, p = max(((c, p) for c, p in TABLA.parrafos.items() if "{agente}" in TABLA.formas(p)[0]), key=lambda x: len(x[1]["en"]))
    datos = {"agente": "encore-prueba", "origen": "reversa-x@1.0", "archivo": "a.md", "clave": "a", "gancho": "after-plan", "numero": "4"}
    es = re.sub(r"\{(\w+)\}", lambda m: datos.get(m.group(1), m.group(0)), TABLA.formas(p)[0])
    return clave, es, TABLA.escribir(clave, datos, "en")


def _con_repetido(mundo: Path) -> tuple:
    """Deja la skill solo en español, con un párrafo de la tabla en una viñeta partida y con sangría."""
    for codigo in IDIOMAS:
        shutil.rmtree(mundo / codigo / "skills")
    clave, es, en = _ejemplo()
    partido = "\n".join(parrafos._con_ancho(es, "- ", "  "))
    _cambia(mundo, "es", "SKILL.md", "## Al terminar\n", f"{partido}\n\n## Al terminar\n")
    return clave, en


def test_la_copia_trae_los_parrafos_repetidos_ya_traducidos_y_lo_demas_igual(mundo, capsys):
    _, en = _con_repetido(mundo)
    assert parrafos.main(["en", "core/discovery", "--locales", str(mundo)]) == 0
    assert re.search(r"copiada a en con [1-9]\d* párrafo", capsys.readouterr().out)
    es, suya = mundo / "es" / "skills" / SKILL, mundo / "en" / "skills" / SKILL
    assert {p.relative_to(suya).as_posix() for p in suya.rglob("*") if p.is_file()} == set(ES)
    for nombre in set(ES) - {"SKILL.md"}:
        assert (suya / nombre).read_bytes() == (es / nombre).read_bytes()
    texto = (suya / "SKILL.md").read_text(encoding="utf-8")
    assert en in " ".join(texto.split())
    assert all(len(x) <= 120 or x.startswith("  `") for x in texto.split("\n")[8:])          # un comando largo no se parte
    assert "\n  language: en\n" in texto
    assert f"\ncompatibility: {TABLA.compatibilidad[0]['en']}\n" in texto
    assert "Lee cada archivo y escribe lo que encuentres" in texto
    assert not parrafos.revisar("en", [SKILL], TABLA, mundo)


def test_la_copia_no_pisa_una_skill_que_ya_existe(mundo, capsys):
    antes = {p: p.read_bytes() for p in (mundo / "en").rglob("*") if p.is_file()}
    assert parrafos.main(["en", SKILL, "--locales", str(mundo)]) == 0
    assert "No la toqué" in capsys.readouterr().out
    assert {p: p.read_bytes() for p in (mundo / "en").rglob("*") if p.is_file()} == antes


def test_revisar_dice_donde_no_se_uso_la_tabla(mundo, capsys):
    clave, en = _con_repetido(mundo)
    parrafos.main(["en", SKILL, "--locales", str(mundo)])
    assert parrafos.main(["--revisar", "en", "--locales", str(mundo)]) == 0
    palabra = en.split()[-1]
    _cambia(mundo, "en", "SKILL.md", palabra, palabra.rstrip(".") + " again.")
    _cambia(mundo, "en", "SKILL.md", TABLA.compatibilidad[0]["en"], "Any engine.")
    capsys.readouterr()
    assert parrafos.main(["--revisar", "en", "--locales", str(mundo)]) == 1
    dicho = capsys.readouterr().out
    assert f"({clave})" in dicho and "compatibility va así" in dicho and dicho.count("[parrafos]") == 2
    permitido = {"en": {f"{SKILL}/SKILL.md": {"parrafos": "Aquí el texto va distinto a propósito."}}}
    assert not parrafos.revisar("en", [SKILL], TABLA, mundo, excepciones=permitido)


def test_faltan_ve_un_parrafo_que_se_repite_en_tres_archivos(mundo, capsys):
    frase = "Anota en la bitácora cada cosa nueva que aprendiste hoy de este proyecto."
    for i, nombre in enumerate(("uno", "dos", "tres")):
        assert not parrafos.faltan(TABLA, mundo), i
        _escribe(mundo / "es" / "skills" / "core" / "discovery" / f"encore-{nombre}" / "SKILL.md",
                 f"---\nname: encore-{nombre}\n---\n\n# El agente {nombre}\n\n- {frase}\n")
    assert list(parrafos.faltan(TABLA, mundo)) == [frase]
    assert parrafos.main(["--faltan", "--locales", str(mundo)]) == 1
    assert "encore-uno/SKILL.md" in capsys.readouterr().out


def test_la_herramienta_de_parrafos_dice_que_le_falta(mundo, capsys):
    donde = ["--locales", str(mundo)]
    for malo in ([], ["en"], ["fr", SKILL], ["en", "no-existe"], ["en", "vendored"]):
        assert parrafos.main([*malo, *donde]) == 1
        assert capsys.readouterr().out.startswith("✗")


@por_idioma
def test_la_copia_de_las_skills_de_verdad_usa_la_tabla(codigo, tmp_path):
    """La primera skill de cada equipo, copiada con la herramienta, pasa la revisión y conserva su forma."""
    shutil.copytree(LOCALES / "es" / "skills", tmp_path / "es" / "skills")
    equipos = {}
    for s in parrafos.propias(SKILLS):
        equipos.setdefault(s.rsplit("/", 1)[0], s)
    for s in equipos.values():
        assert parrafos.copiar(s, codigo, TABLA, tmp_path) >= 0
        for p in (tmp_path / codigo / "skills" / s).rglob("*.md"):
            original = tmp_path / "es" / "skills" / p.relative_to(tmp_path / codigo / "skills")
            formas = [[(b.tipo, b.nivel, b.extra) for b in paridad.partir(x.read_text(encoding="utf-8"))] for x in (original, p)]
            assert formas[0] == formas[1], p
    problemas = parrafos.revisar(codigo, list(equipos.values()), TABLA, tmp_path)
    assert not problemas, _dicho(problemas)
