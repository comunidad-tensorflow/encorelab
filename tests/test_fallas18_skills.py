"""1.8: fallas que ya existían en el texto de las skills, corregidas antes de llevarlas a tres idiomas.

Las skills son texto para el agente, pero el programa y otras herramientas leen parte de lo que enseñan: una palabra clave
de Gherkin, el nombre de un comando, un valor de ``doc_level``, el formato de ``questions.md``. Aquí se comprueba eso.
"""
from __future__ import annotations

import functools
import json
import re
from pathlib import Path

import pytest

from encorelab.agents.registry import RENAMED, Registry
from encorelab.claims.model import Claim, Evidence
from encorelab.cli import AGENTS_ROOT, build_parser
from encorelab.render.markdown import render_questions, unapplied_answers, written_answers

REPO = Path(__file__).resolve().parent.parent
SKILLS = Path(AGENTS_ROOT)
COMMANDS = SKILLS / "core" / "commands"
TEXT = (".md", ".yaml", ".yml", ".json", ".py", ".feature", ".txt", ".toml", ".js")


def read(path):
    return Path(path).read_text(encoding="utf-8")


@functools.lru_cache(maxsize=None)
def skill_texts():
    """Todo el texto de las skills (SKILL.md, references/, scripts/ y agents/), por ruta relativa."""
    return {p.relative_to(SKILLS).as_posix(): read(p) for p in sorted(SKILLS.rglob("*")) if p.is_file() and p.suffix in TEXT}


@functools.lru_cache(maxsize=None)
def catalog():
    return frozenset(Registry(SKILLS).agents)


# ------------------------------------------------------------------ 1. la plantilla de paridad es Gherkin en español
# Las palabras clave de Gherkin para «# language: es». Un título lleva «:» después; un paso, un espacio.
GHERKIN_ES = {"feature": ("Característica", "Necesidad del negocio", "Requisito"),
              "rule": ("Regla de negocio", "Regla"),
              "background": ("Antecedentes",),
              "scenario": ("Esquema del escenario", "Escenario", "Ejemplo"),
              "examples": ("Ejemplos",),
              "step": ("Dado", "Dada", "Dados", "Dadas", "Cuando", "Entonces", "Y", "E", "Pero", "*")}
INSPECTOR = SKILLS / "extended" / "migration" / "encore-inspector"
PARITY_TEMPLATE = INSPECTOR / "references" / "templates" / "parity_test.feature"


def _keyword(line):
    """``(tipo, palabra clave)`` de una línea de Gherkin, o ``(None, None)`` si no empieza con una del español."""
    for kind, words in GHERKIN_ES.items():
        for word in words:
            if line.startswith(word + (" " if kind == "step" else ":")):
                return kind, word
    return None, None


def read_gherkin(text):
    """Lector mínimo de Gherkin en español: mira la palabra clave con que empieza cada línea, como uno de verdad.

    Devuelve el idioma, la palabra clave de la característica y los escenarios con las de sus pasos. Lanza ``ValueError``
    con el número de línea si una línea no empieza con una palabra clave y tampoco es comentario, etiqueta, tabla o la
    descripción libre que puede ir justo debajo de un título.
    """
    doc = {"language": None, "feature": None, "scenarios": []}
    where, described, quoted = "start", False, False
    for n, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if line.startswith(('"""', "```")):
            quoted = not quoted
            continue
        if quoted or not line or line.startswith(("@", "|")):
            continue
        if line.startswith("#"):
            lang = re.fullmatch(r"#\s*language\s*:\s*([\w-]+)", line)
            if lang and where == "start":
                doc["language"] = lang.group(1)
            continue
        if doc["language"] != "es":
            raise ValueError(f"línea {n}: falta «# language: es» antes del contenido (sin eso, Gherkin lee en inglés)")
        kind, word = _keyword(line)
        if kind == "feature" and where == "start":
            doc["feature"], where, described = word, "feature", True
        elif kind in ("rule", "background", "scenario", "examples") and where != "start":
            where, described = kind, True
            if kind == "scenario":
                doc["scenarios"].append({"keyword": word, "steps": []})
        elif kind == "step" and where in ("background", "scenario"):
            described = False
            if where == "scenario":
                doc["scenarios"][-1]["steps"].append(word)
        elif kind is None and described:
            continue                                   # descripción libre debajo de un título («Como… Quiero… Para…»)
        else:
            raise ValueError(f"línea {n}: «{line}» no empieza con una palabra clave de Gherkin en español que valga ahí")
    if not doc["feature"]:
        raise ValueError("no hay ninguna característica")
    return doc


def test_the_parity_template_is_gherkin_a_spanish_reader_accepts():
    """Decía «Funcionalidad», que no es palabra clave: un lector de Gherkin rechazaba el archivo entero."""
    doc = read_gherkin(read(PARITY_TEMPLATE))
    assert (doc["language"], doc["feature"]) == ("es", "Característica")
    assert len(doc["scenarios"]) == 3 and {s["keyword"] for s in doc["scenarios"]} == {"Escenario"}
    for scenario in doc["scenarios"]:
        assert {"Dado", "Cuando", "Entonces"} <= set(scenario["steps"]), scenario


@pytest.mark.parametrize("change", [("Característica:", "Funcionalidad:"), ("# language: es", "# idioma: es"),
                                    ("    Cuando ", "    Si "), ("  Escenario: El orden", "  Caso: El orden")])
def test_the_minimal_reader_rejects_what_a_gherkin_reader_rejects(change):
    """El lector de la prueba no deja pasar cualquier cosa: sin la palabra clave correcta, falla."""
    text = read(PARITY_TEMPLATE)
    assert change[0] in text
    with pytest.raises(ValueError):
        read_gherkin(text.replace(*change))


def test_the_inspector_names_the_keywords_of_its_own_template():
    """La skill le pide al agente «Gherkin válido» y le dicta las palabras clave: tienen que ser las del español."""
    known = {word for words in GHERKIN_ES.values() for word in words}
    rule = next(line for line in read(INSPECTOR / "SKILL.md").splitlines() if "Gherkin válido" in line)
    dictated = re.search(r"((?:[^\W\d_]+ / )+[^\W\d_]+)", rule).group(1).split(" / ")
    assert len(dictated) >= 5 and set(dictated) <= known, set(dictated) - known
    assert "# language: es" in rule and dictated[0] == read_gherkin(read(PARITY_TEMPLATE))["feature"]


def test_the_inspector_names_its_feature_files_with_spanish_placeholders():
    """«<NN>-<nome-curto>.feature» y «<NN>-<tela>.feature»: el hueco le dice al agente cómo llamar el archivo, y estaba en portugués."""
    named = {path for doc in INSPECTOR.rglob("*.md") for path in re.findall(r"`([^`\s]*<[^`\s]*\.feature)`", read(doc))}
    assert named == {"parity_tests/screens/<NN>-<pantalla>.feature", "parity_tests/<NN>-<nombre-corto>.feature"}


# ------------------------------------------------------------------ 2. los comandos citados existen
# «/encore-docs» o «$encore-docs» en el texto. No cuenta una ruta (skills/encore-dba/SKILL.md) ni un nombre con hueco
# («/encore-<siguiente>»).
CITED = re.compile(r"(?<![\w/.$<-])[/$](encore[a-z0-9]*(?:-[a-z0-9]+)*)(?![\w<*{]|-[\w<*{])")
DOCS_TEAM = "extended/docs/"


def test_every_command_a_skill_cites_is_an_agent_of_the_catalog():
    """«/encore-documentation» y «/encore-chronicler» mandaban a la persona a comandos que no existen."""
    known = catalog() | set(RENAMED)                   # de los nombres antiguos se ocupa test_nombres16
    cited, missing = 0, []
    for name, text in skill_texts().items():
        for line in text.splitlines():
            for agent in CITED.findall(line):
                cited += 1
                if agent not in known:
                    missing.append(f"{name}: /{agent}")
    assert missing == []
    assert cited > 400                                 # si cae, la expresión dejó de encontrar las citas


def test_the_citation_pattern_sees_commands_and_skips_paths_and_placeholders():
    found = CITED.findall("usa `/encore-docs`, `$encore-debugger` o (/encoreshift); no `.claude/skills/encore-dba/SKILL.md`, "
                          "ni `/encore-<siguiente>`, ni `/encore-pricing-*`, ni https://github.com/x/encorelab")
    assert found == ["encore-docs", "encore-debugger", "encoreshift"]
    assert CITED.findall("corre `/encore-chronicler` y luego /encore-documentation.") == ["encore-chronicler", "encore-documentation"]


def test_the_visual_docs_team_points_to_the_agent_that_builds_the_site():
    """El mini-sitio lo arma /encore-docs: el sello y la arquitectura 3D lo nombran así."""
    assert "encore-docs" in catalog()
    for name in ("encore-sello-generativo/SKILL.md", "encore-sello-generativo/references/PALETTE_BY_STYLE.md",
                 "encore-arquitectura-3d/SKILL.md"):
        assert "`/encore-docs`" in skill_texts()[DOCS_TEAM + name], name


def test_every_producer_of_a_docs_source_is_an_agent_of_the_catalog():
    """``producer`` dice quién escribe cada fuente del mini-sitio. La crónica no la escribe ningún agente: lo dice así."""
    sources = skill_texts()[DOCS_TEAM + "encore-docs/references/expected_sources.yaml"]
    producers = re.findall(r'^\s*producer: "(.*)"$', sources, re.M)
    named = [agent for value in producers for agent in re.findall(r"encore[a-z0-9]*(?:-[a-z0-9]+)+", value)]
    assert len(producers) == sources.count("- id: ") and "encore-writer" in named
    assert set(named) <= catalog(), set(named) - catalog()
    chronicle = sources.split("- id: chronicle", 1)[1].split("- id: ", 1)[0]
    assert re.search(r'producer: "\(humano', chronicle)
    for name in ("encore-docs/SKILL.md", "encore-docs-publisher/SKILL.md"):        # y las dos skills ya no mandan a nadie
        assert ".encorelab/chronicle.md" in skill_texts()[DOCS_TEAM + name] and "chronicler" not in skill_texts()[DOCS_TEAM + name]


# ------------------------------------------------------------------ 3. los valores de doc_level son los del programa
_LEVEL = r"`[^\W\d_]+`\+?"
_LEVELS = r"((?:" + _LEVEL + r"(?:\s*(?:,|/|o\b|y\b)\s*)?)+)"
# «`doc_level`: `x`», «`doc_level` es `x` o `y`», «`doc_level` ≥ `x`», «`doc_level` (por defecto `x`)»
ASSIGNED = re.compile(r"`doc_level`\)?\s*(?::|=|es\b|≥|>=|\(por defecto)\s*" + _LEVELS)
# «En `x`: …», «En `x` y `y` añade…» al comenzar una frase
BY_LEVEL = re.compile(r"(?:^|(?<=[.;:] ))(?:[-*] )?En " + _LEVELS, re.M)


def doc_levels():
    """Los valores que acepta el programa: los de ``encorelab init --doc-level``, que son los del esquema del estado."""
    sub = next(a for a in build_parser()._actions if getattr(a, "choices", None) and "init" in a.choices)
    levels = set(next(a for a in sub.choices["init"]._actions if a.dest == "doc_level").choices)
    schema = json.loads(read(REPO / "encorelab" / "schemas" / "state.schema.json"))
    assert levels == set(schema["properties"]["doc_level"]["enum"])
    return levels


def _table_heads(text):
    """Cabecera de cada tabla Markdown (sus celdas) con la última línea escrita antes de la tabla."""
    lines = text.splitlines()
    for i in range(len(lines) - 1):
        if lines[i].lstrip().startswith("|") and re.fullmatch(r"\s*\|[\s:|-]*-[\s:|-]*\|\s*", lines[i + 1]):
            before = next((x for x in reversed(lines[:i]) if x.strip()), "")
            yield [cell.strip().strip("`*") for cell in lines[i].strip().strip("|").split("|")], before


def named_levels(text, valid):
    """Los valores de ``doc_level`` que nombra un texto, estén bien o mal escritos.

    Cuentan tres formas: el valor que sigue a ``doc_level`` (asignado o comparado), las columnas de una tabla de niveles
    y, en un texto que ya nombra niveles, la frase que empieza con «En `nivel`».
    """
    words = lambda chunk: re.findall(r"`([^\W\d_]+)`", chunk)
    named = [w for m in ASSIGNED.finditer(" ".join(text.split())) for w in words(m.group(1))]
    for cells, before in _table_heads(text):
        if valid & set(cells) or "`doc_level`" in before:
            named += cells[1:]
    if named:
        named += [w for m in BY_LEVEL.finditer(text) for w in words(m.group(1))]
    return named


def test_no_skill_names_a_doc_level_the_program_does_not_accept():
    """«essencial» y «detalhado» venían del portugués: el programa solo acepta esencial, completo y detallado."""
    valid = doc_levels()
    assert valid == {"esencial", "completo", "detallado"}
    naming, wrong = {}, []
    for name, text in skill_texts().items():
        named = named_levels(text, valid)
        if named:
            naming[name] = named
            wrong += [f"{name}: {level}" for level in named if level not in valid]
    assert wrong == []
    for name, count in (("core/shared/encore-extract-soul/SKILL.md", 7), ("extended/translators/encore-n8n/SKILL.md", 1),
                        ("core/discovery/encore-cartographer/SKILL.md", 3)):
        assert len(naming.get(name, [])) >= count, name     # si cae, la lectura dejó de encontrar los niveles
    assert len(naming) >= 8


def test_the_level_reading_finds_a_wrong_value_in_each_of_its_forms():
    valid = {"esencial", "completo", "detallado"}
    assert named_levels("- `doc_level`: `essencial` (la spec ya es compacta)", valid) == ["essencial"]
    assert named_levels("cuando `doc_level` es `completo` o\n  `detalhado`, porque", valid) == ["completo", "detalhado"]
    assert named_levels("`doc_level` (por defecto `full`), `doc_language`", valid) == ["full"]
    table = "`doc_level` controla la profundidad.\n\n| Aspecto | essential | complete | detailed |\n|---|---|---|---|\n| a | 1 | 2 | 3 |\n"
    assert named_levels(table, valid) == ["essential", "complete", "detailed"]
    table = "| Aspecto | essencial | completo |\n|---------|-----------|----------|\n\nEn `essencial`: lista. En `completo` y `detalhado`: bloque."
    assert named_levels(table, valid) == ["essencial", "completo", "essencial", "completo", "detalhado"]
    # lo que no nombra un nivel: otros campos del estado, el nivel del asistente de `init`, otra tabla, otro «En `x`»
    for text in ("Lea `state.json` (`output_folder`, `doc_level`, `chat_language`).", "si `doc_level` está vacío: el de `setup.json`",
                 "(`doc_level` vacío): el `level` de `setup.json` (`ligero` → `esencial`,", "**Opcionales por `doc_level`:** `contracts.md`",
                 "| Estado | open | done |\n|---|---|---|\n", "En `comparables`, la única normalización permitida es el plan anual."):
        assert named_levels(text, valid) == [], text


def test_the_portuguese_spellings_of_the_levels_are_gone_from_every_skill():
    """La lectura de arriba mira tres formas de nombrar un nivel. En las demás («(`detallado`)», «`ligero` → `esencial`»)
    tampoco puede volver la palabra en portugués, que en español no existe. Los cuatro scripts no cuentan: son el mismo
    archivo en los tres idiomas y llevan adentro sus mensajes en portugués (``test_scripts18_skills.py``)."""
    spelled = re.compile(r"\b(?:essencia(?:l|is)|detalhad[oa]s?)\b")
    assert spelled.findall("(`detalhado`); `ligero` → `essencial`; lo esencial, detallado") == ["detalhado", "essencial"]
    assert [f"{name}: {word}" for name, text in skill_texts().items() if not name.endswith(".py")
            for word in sorted(set(spelled.findall(text.lower())))] == []


# ------------------------------------------------------------------ 4. sin restos de portugués en textos en español
# Palabras que el portugués escribe así y el español no. Lista corta a propósito: ninguna existe en español.
PORTUGUESE = {"não", "você", "vocês", "são", "também", "através", "além", "até", "então", "arquivo", "arquivos", "usuário",
              "usuários", "cópia", "fonte", "canônica", "artefatos", "projeto", "faixa", "baseada", "complexidade",
              "senioridade", "custo", "abaixo", "houver", "uma", "risco", "classe", "subiu", "pontos", "duvida", "dúvida",
              "sufixo", "retangulo", "retângulo", "vermelho"}
ESTIMATE = "extended/pricing/encore-pricing-estimate/references/example-estimate.json"
SIZE = "extended/pricing/encore-pricing-size/references/example-size.json"
LEGACY_ARTIFACTS = "extended/migration/encore-migrate/references/expected_legacy_artifacts.yaml"
DEBUGGER = "extended/bugs/encore-debugger/SKILL.md"
BUGS_README = "extended/bugs/encore-debugger/references/bugs-readme-template.md"


def _prose(name):
    """Los textos de un archivo: de un JSON, los valores con frases; de un YAML, los comentarios; de un Markdown, todo.

    Quedan fuera las claves y los valores que son identificadores (rutas, nombres de archivo, opciones), que no se traducen.
    """
    text = skill_texts()[name]
    if name.endswith(".json"):
        out = []

        def walk(node):
            if isinstance(node, dict):
                for value in node.values():
                    walk(value)
            elif isinstance(node, list):
                for value in node:
                    walk(value)
            elif isinstance(node, str) and " " in node:
                out.append(node)
        walk(json.loads(text))
        return out
    if name.endswith((".yaml", ".yml")):
        return [line.split("#", 1)[1] for line in text.splitlines() if "#" in line]
    return [text]


def portuguese_in(texts):
    found = []
    for text in texts:
        low = text.lower()
        found += sorted({w for w in re.findall(r"[^\W\d_]+", low) if w in PORTUGUESE})
        found += ["está sendo"] if "está sendo" in " ".join(low.split()) else []
    return found


@pytest.mark.parametrize("name", [ESTIMATE, SIZE, LEGACY_ARTIFACTS, DEBUGGER, BUGS_README])
def test_the_spanish_texts_carry_no_portuguese_leftovers(name):
    """Quedaban frases enteras en portugués en ejemplos y comentarios, y huecos como «<sufixo>»."""
    texts = _prose(name)
    assert texts and sum(len(t) for t in texts) > 100, name       # hay texto que mirar
    assert portuguese_in(texts) == []


def test_the_portuguese_check_tells_the_two_languages_apart():
    assert portuguese_in(["Faixa baseada em 32 a 80h para complexidade L, custo directo e markup de projeto."]) \
        == ["baseada", "complexidade", "custo", "faixa", "projeto"]
    assert portuguese_in(["Esta cópia é instalada junto com o agente", "isso está  sendo usado"]) == ["cópia", "está sendo"]
    assert portuguese_in(["(nombres descriptivos, ej.: `intake/teleprompter-retangulo-vermelho.png`)"]) == ["retangulo", "vermelho"]
    assert portuguese_in(["Rango basado en 32 a 80 h para complejidad L, costo directo y markup de proyecto.",
                          "Copia local de la lista de artefactos; la clase subió por riesgo, incluida 1 duda alta.",
                          "Hasta que el usuario lo copia, apenas se usa: está siendo revisado."]) == []


def test_the_estimate_example_says_the_same_in_its_two_files():
    """El ejemplo viene en JSON y en Markdown: la orientación final es la misma frase en los dos, y en español."""
    data = json.loads(skill_texts()[ESTIMATE])
    assert data["guidance_es"] in skill_texts()[ESTIMATE.replace(".json", ".md")]
    for scenario in data["scenarios"].values():
        assert scenario["explanation_es"].startswith("Rango "), scenario["explanation_es"]


def test_the_ids_of_bugs_and_opportunities_use_the_same_placeholders():
    """Un bug se llama BUG-<fecha>-<sufijo>-<slug>, igual que una oportunidad de mejora: decía <data> y <sufixo>."""
    shapes = {}
    for name, text in skill_texts().items():
        for kind, holes in re.findall(r"\b(BUG|OPP)-((?:<[^<>]+>-?)+)", text):
            shapes.setdefault(kind, set()).update(re.findall(r"<([^<>]+)>", holes))
    assert shapes["BUG"] == {"YYYYMMDD", "fecha", "sufijo", "slug", "4 chars base32"}
    assert shapes["BUG"] - {"4 chars base32"} <= shapes["OPP"]
    assert "BUG-<fecha>-<sufijo>-<slug>/" in skill_texts()[DEBUGGER] and "BUG-<fecha>-<sufijo>-<slug>/" in skill_texts()[BUGS_README]


# ------------------------------------------------------------------ 5. los actos se numeran como en el README
_ACT = r"(0|[IVX]+)"


def acts_of_the_readme():
    """``{comando: número de acto}`` según la sección «Cuatro actos y un encore» del README, que es la referencia."""
    section = re.split(r"^## .*Cuatro actos y un encore\s*$", read(REPO / "README.es.md"), flags=re.M)[1].split("\n## ", 1)[0]
    table = {cmd: n for n, cmd in re.findall(r"^\| " + _ACT + r" · [^|]+\| `/(\w+)` \|", section, re.M)}
    drawn = {cmd: n for n, cmd in re.findall(r"Acto " + _ACT + r" · /(\w+)", section)}
    assert table == drawn and sorted(set(table.values()) - {"0"}) == ["I", "II", "III", "IV"]      # cuatro actos, y el 0
    return table


def test_the_readme_numbers_four_acts_and_the_brief_before_them():
    assert acts_of_the_readme() == {"encorelab": "0", "encoreforge": "I", "encoreshift": "II", "encorecraft": "III",
                                    "encorebuild": "IV"}


def test_the_command_skills_number_the_acts_like_the_readme():
    """/encorecraft y /encorebuild se presentaban como «Acto II», el número de /encoreshift."""
    acts = acts_of_the_readme()
    presented, tabled = {}, {}
    for path in sorted(COMMANDS.rglob("*")):
        if not path.is_file() or path.suffix not in TEXT:
            continue
        text, where = read(path), path.relative_to(COMMANDS).as_posix()
        assert set(re.findall(r"\bActo " + _ACT + r"\b", text)) <= set(acts.values()), where
        for name, n in re.findall(r"\b(Encore[A-Z]\w+)\*{0,2}, (?:el )?Acto " + _ACT + r"\b", text):   # «EncoreCraft, Acto III…»
            assert acts.get(name.lower()) == n, f"{where}: {name} se presenta como Acto {n}"
            presented.setdefault(name.lower(), []).append(where)
        for n, cmd in re.findall(r"^\| " + _ACT + r" · [^|]+\| `/(\w+)` \|", text, re.M):                # la tabla del Director
            assert acts.get(cmd) == n, f"{where}: /{cmd} figura como {n}"
            tabled[cmd] = n
    for cmd in ("encoreforge", "encoreshift", "encorecraft", "encorebuild"):           # cada acto se presenta con su número
        assert {f"{cmd}/SKILL.md", f"{cmd}/agents/openai.yaml"} <= set(presented.get(cmd, [])), cmd
    assert tabled == acts


def test_what_codex_shows_of_each_command_is_still_the_start_of_its_description():
    """Al corregir el número cambia la descripción: lo que muestra Codex sigue siendo su comienzo, y cabe en el límite."""
    for skill in sorted(COMMANDS.glob("*/SKILL.md")):
        description = re.search(r'^description: "(.*)"$', read(skill), re.M).group(1)
        short = re.search(r'short_description: "(.*)"', read(skill.parent / "agents" / "openai.yaml")).group(1)
        assert len(description.encode("utf-8")) <= 1024, skill.parent.name
        if "Acto " in short:
            assert description.startswith(short), skill.parent.name
    assert Registry(SKILLS).doctor() == []


def test_the_guides_number_the_acts_like_the_readme():
    acts = acts_of_the_readme()
    seen = 0
    for guide in sorted((REPO / "docs").glob("*.md")):
        for n, cmd in re.findall(r"Acto " + _ACT + r" · `?/(\w+)", read(guide)):
            seen += 1
            assert acts.get(cmd) == n, f"{guide.name}: /{cmd} figura como Acto {n}"
    assert seen >= 5                                   # el manual recorre los cinco


# ------------------------------------------------------------------ 6. la plantilla de questions.md es la que el programa lee
REVIEWER = SKILLS / "core" / "discovery" / "encore-reviewer"
QUESTIONS_TEMPLATE = REVIEWER / "references" / "questions-template.md"
ANSWER = "por inactividad, a los 30 minutos"


def _block(text, heading):
    """El primer bloque de código que hay bajo un título de la plantilla."""
    return re.search(r"^```markdown\n(.*?)^```", text.split(heading, 1)[1], re.S | re.M).group(1)


def example_questions():
    return _block(read(QUESTIONS_TEMPLATE), "## Ejemplo de archivo generado")


def _answered(example, answer=ANSWER):
    """El ejemplo con una respuesta puesta donde la plantilla dice: a continuación del primer rótulo «Respuesta»."""
    return re.sub(r"(\*\*Respuesta:\*\*).*", lambda m: f"{m.group(1)} {answer}", example, count=1)


def _claims_of(example):
    """Las claims que hay detrás del ejemplo, leídas de sus campos."""
    claims = []
    for head, body in re.findall(r"^## (.+)\n((?:(?!## ).*\n?)*)", example, re.M):
        cid, _, mark = head.partition(" ")
        field = dict(re.findall(r"^- \*\*([^:*]+):\*\* ?(.*)$", body, re.M))
        unit, kind, status = re.fullmatch(r"`(.+)` · \*\*Tipo:\*\* (\S+) · \*\*Estado:\*\* (\S+)", field["Unidad"]).groups()
        path, line = re.fullmatch(r"`(.+):(\d+)`", field["Evidencia parcial"]).groups()
        claims.append(Claim(id=cid, unit=unit, kind=kind, statement=field["Afirmación"], confidence="gap",
                            source_agent="encore-reviewer", question=field["Pregunta"], blocking=bool(mark), status=status,
                            evidence=[Evidence(path=path, line_start=int(line))]))
    return claims


def _same(text):
    return [line.rstrip() for line in text.rstrip().splitlines()]


def test_an_answer_written_where_the_template_says_is_read_by_the_program(tmp_path):
    """La plantilla enseñaba «## Pregunta N» y «**Respuesta:** <!-- completa aquí -->»: el programa no leía nada de ahí."""
    path = tmp_path / "questions.md"
    path.write_text(example_questions(), encoding="utf-8")
    assert written_answers(path) == {}                                   # sin responder, nada que aplicar
    path.write_text(_answered(example_questions()), encoding="utf-8")
    assert written_answers(path) == {"C-auth-001": ANSWER}
    path.write_text(_answered(example_questions(), ANSWER + "\ny se renueva con cada pedido"), encoding="utf-8")
    assert written_answers(path) == {"C-auth-001": ANSWER + "\ny se renueva con cada pedido"}     # puede seguir abajo


def test_the_template_example_is_what_the_program_writes(tmp_path):
    """El ejemplo es un archivo real: con las mismas claims, `encorelab render` escribe eso, y conserva la respuesta."""
    example = example_questions()
    claims = _claims_of(example)
    assert [c.id for c in claims] == ["C-auth-001", "C-orders-001"] and [c.blocking for c in claims] == [True, False]
    assert all(c.validate() == [] for c in claims)
    assert _same(read(render_questions(tmp_path, claims))) == _same(example)
    (tmp_path / "questions.md").write_text(_answered(example), encoding="utf-8")
    assert unapplied_answers(tmp_path, claims) == {"C-auth-001": ANSWER}
    assert _same(read(render_questions(tmp_path, claims))) == _same(_answered(example))


def test_the_entry_the_template_teaches_has_the_fields_of_the_program(tmp_path):
    template = read(QUESTIONS_TEMPLATE)
    fields = lambda entry: re.findall(r"^- \*\*([^:*]+):\*\*", entry, re.M)
    entry = _block(template, "## Cómo se crea este archivo")
    written = read(render_questions(tmp_path, _claims_of(example_questions()))).split("\n## ")[1]
    assert fields(entry) == fields(written) == ["Unidad", "Afirmación", "Pregunta", "Evidencia parcial", "Respuesta"]
    assert entry.startswith("## <id de la claim> ⛔ bloqueante\n") and "`encorelab render`" in template
    for name in ("SKILL.md", "references/questions-template.md", "references/confidence-report-template.md"):   # ni rastro del formato viejo
        for old in ("## Pregunta", "pregunta-N", "completa aquí", "Respondida"):
            assert old not in read(REVIEWER / name), f"{name}: {old}"
