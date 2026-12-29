"""1.7, entrega 2: lo que las instrucciones de los agentes y la documentación dicen de la ruta a la medida.

Cada prueba amarra un texto a lo que el programa hace de verdad: si el programa cambia, la prueba dice qué texto quedó
atrás. Los ayudantes vienen de ``tests/test_medida17.py``, importados por nombre (un ``import *`` volvería a correr sus
pruebas aquí).
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from encorelab import __version__, assisted, global_setup
from encorelab import setup_wizard as sw
from encorelab.agents.installer import policy_block
from encorelab.agents.registry import Registry
from encorelab.cli import AGENTS_ROOT, build_parser
from encorelab.state import machine
from encorelab.state.machine import StateMachine
from tests.conftest import run_cli
from tests.test_medida17 import (NEUTRAL, SEGURIDAD, accepted, ago, answer_pending, bug_file, close, close_scout,
                                 deliver, interview, medida, old, opportunities, pasted, put_file, redo, rejected,
                                 stage_of, start, sub, told)

REPO = Path(__file__).resolve().parent.parent
DIRECTOR = AGENTS_ROOT / "core/commands/encorelab"
REFERENCE = DIRECTOR / "references/ruta-a-la-medida.md"
RESUME = AGENTS_ROOT / "core/commands/encoreresume/SKILL.md"
HELP = AGENTS_ROOT / "core/shared/encore-agents-help/SKILL.md"
GUIDES = ("docs/RUTAS.md", "docs/MANUAL.md", "docs/EN-4-PASOS.md", "docs/AGENTES.md", "README.md", "CHANGELOG.md")
LONG_DASHES = (chr(0x2014), chr(0x2013))
EXAMPLE = "tengo código fuente y solo quiero revisar la seguridad"


def read(path):
    return Path(path).read_text(encoding="utf-8")


def texts():
    """Todo lo que la entrega 2 escribe sobre la ruta: instrucciones de agentes, bloque de política y guías."""
    out = {str(p.relative_to(REPO)): read(p) for p in (DIRECTOR / "SKILL.md", REFERENCE, RESUME, HELP)}
    out.update({name: read(REPO / name) for name in GUIDES})
    out["policy_block"] = policy_block("_encore_sdd", "_encore_next", True)
    return out


def flat(text):
    """El texto en una sola línea: una cita partida por un salto de línea se encuentra igual."""
    return " ".join(text.split())


def section(text, start, end=None):
    """El trozo de ``text`` que va desde el título ``start`` hasta el título ``end`` (o hasta el final)."""
    begin = text.index(start)
    return text[begin:text.index(end, begin + len(start))] if end else text[begin:]


def first_entry(changelog):
    """La entrada más nueva de CHANGELOG.md: ``(versión, fecha, texto)``."""
    heads = list(re.finditer(r"^## (\d+\.\d+\.\d+) · (\d{4}-\d{2}-\d{2})$", changelog, re.M))
    return heads[0].group(1), heads[0].group(2), changelog[heads[0].start():heads[1].start()]


def can_table(text):
    """Las filas de la tabla «Necesitas | Lo arma con | Corrida real» de un texto."""
    block = text[text.index("| Necesitas | Lo arma con | Corrida real |"):]
    rows = []
    for line in block.splitlines()[2:]:
        line = line.strip()
        if not line.startswith("|"):
            break
        rows.append(tuple(cell.strip() for cell in line.strip("|").split("|")))
    return rows


def title_of(root):
    step = assisted.next_step(root, AGENTS_ROOT)
    return step["step"], step["text"].splitlines()[0].split(" · ", 1)[1]


def outside(text):
    """Lo que una respuesta trae fuera de sus bloques PEGA ESTO: lo que la persona no ve."""
    return re.sub(r"PEGA ESTO:\n<<<\n.*?\n>>>", "", text, flags=re.S)


# ------------------------------------------------------------------ A · instrucciones de los agentes
def test_the_texts_only_name_medida_actions_and_flags_that_exist():
    sub_cmds = next(a for a in build_parser()._actions if getattr(a, "choices", None) and "init" in a.choices)
    parser = sub_cmds.choices["medida"]
    actions = set(next(a for a in parser._actions if a.dest == "action").choices)
    flags = {s for a in parser._actions for s in a.option_strings}
    seen = set()
    for name, text in texts().items():
        for span in re.findall(r"`(encorelab medida[^`\n]*)`", text):
            words = span.split()[2:]
            if words and re.fullmatch(r"[a-z][a-z-]*", words[0]):
                assert words[0] in actions, (name, span)
                seen.add(words[0])
            for flag in re.findall(r"(?<![\w-])--[a-z][a-z-]*", span):
                assert flag in flags, (name, span)
    assert {"next", "answer", "propose", "check", "accept", "redo", "start", "close", "mode", "leave"} <= seen
    # y ningún texto nombra un comando de terminal ni un comando de asistente que no exista
    commands, agents = set(sub_cmds.choices), set(Registry(AGENTS_ROOT).agents)
    for name, text in texts().items():
        if name == "CHANGELOG.md":
            text = first_entry(text)[2]                               # la historia nombra comandos que ya no existen
        assert set(re.findall(r"`encorelab ([a-z][a-z-]*)", text)) <= commands, name
        assert set(re.findall(r"`[/$](encore[\w-]*)", text)) <= agents, name


def test_the_reference_lists_the_needs_the_program_offers():
    block = section(read(REFERENCE), "## Las necesidades", "## La etapa")
    rows = re.findall(r"^\| `([a-z-]+)` \| ([^|]+?) \|", block, re.M)
    assert sorted(rows) == sorted(assisted.QUESTIONS["necesitas"]["options"])


def test_the_reference_explains_every_step_the_program_dictates(tmp_path):
    table = section(read(REFERENCE), "## El recorrido, paso por paso", "## Las necesidades")
    names = [n for cell in re.findall(r"^\| (`[^|]+) \|", table, re.M) for n in re.findall(r"`([^`]+)`", cell)]

    def pattern(name):
        out = re.escape(name)
        for token, regex in (("<alias>", ".+"), ("<agente>", r"[\w-]+"), (" …", ".*")):
            out = out.replace(re.escape(token), regex)
        return re.sub(r"\b[NM]\b", r"\\d+", out)

    patterns = [pattern(n) for n in names]
    seen = []
    one = sub(tmp_path, "una-etapa")                                  # una etapa, con una propuesta rechazada
    seen.append(title_of(one))
    assisted.do_answer(one, AGENTS_ROOT, "objetivo", EXAMPLE)
    seen.append(title_of(one))
    answer_pending(one)
    seen.append(title_of(one))
    assisted.do_propose(one, AGENTS_ROOT)
    seen.append(title_of(one))
    redo(one, "quiero otra cosa")
    seen.append(title_of(one))
    answer_pending(one)
    seen.append(title_of(one))
    parts = sub(tmp_path, "segunda-parte")                            # una pregunta con segunda parte
    for qid, value in (("objetivo", EXAMPLE), ("tienes-aqui", "si"), ("alcance", "parte")):
        assisted.do_answer(parts, AGENTS_ROOT, qid, value)
    seen.append(title_of(parts))
    assert seen[-1][1].endswith(", segunda parte")
    steps = sub(tmp_path, "por-etapas")                               # tres etapas, por etapas, y una detenida
    accepted(steps, NEUTRAL, necesitas="entender", alcance="parte")
    seen.append(title_of(steps))
    closed = close_scout(steps)
    seen.append(title_of(steps))
    cards = [closed["text"]]                                          # lo que responde cada cierre que cerró bien
    start(steps)
    seen.append(title_of(steps))
    close(steps, deliver(steps, stage_of(steps, 2)["agent"], ["_encore_sdd/nota.md"], status="blocked"))
    seen.append(title_of(steps))
    row = sub(tmp_path, "seguidas")                                   # todas las etapas seguidas
    accepted(row, NEUTRAL, necesitas="entender", alcance="parte", modo="seguidas")
    cards.append(close_scout(row)["text"])
    seen.append(title_of(row))
    six = sub(tmp_path, "una-de-las-seis")                            # termina en una recomendación
    interview(six, "quiero dejar documentado mi sistema")
    seen.append(title_of(six))
    done = sub(tmp_path, "terminada")                                 # falta decir si quedó bien
    accepted(done, "saber si es seguro")
    start(done)
    risk = "Hay una clave escrita en el código"
    last = close(done, deliver(done, "encore-sereno", [SEGURIDAD], claims=True, risks=[risk]))["text"]
    seen.append(title_of(done))
    assert {step for step, _ in seen} == {"pregunta", "entendido", "propuesta", "sin-cambio", "empezar", "resumen",
                                          "etapa", "detenida", "recomendacion", "confirmar"}
    for step, title in seen:
        assert any(re.fullmatch(p, title) for p in patterns), (step, title)
    # «Las tarjetas»: la tarjeta de la etapa cerrada va dentro del bloque del paso que sigue y nunca suelta
    assert "La tarjeta nunca viene suelta" in flat(read(REFERENCE))
    for said in cards:
        assert pasted(said)[0].startswith("Etapa 1 de 3 cerrada") and "Hizo:" not in outside(said)
    # y el resumen final trae los riesgos de la última etapa, que ya no se muestran aparte
    assert pasted(last)[0].startswith("Ruta a la medida terminada") and f"Riesgos: {risk}" in pasted(last)[0]
    assert "Hizo:" not in last and "Riesgos:" not in outside(last)


def test_the_reference_quotes_messages_the_program_really_gives(tmp_path, capsys, monkeypatch):
    text = flat(read(REFERENCE))
    quoted = {"Este proyecto aún no tiene EncoreLab": assisted.M_NOINIT,
              "otro comando de la ruta a la medida está escribiendo": assisted.T[36][1],
              "el archivo de la ruta a la medida está dañado": assisted.M_ROTA,
              "el ciclo de este proyecto ya empezó": assisted.M_CICLO,
              "La ruta a la medida no está disponible aquí": assisted.M_NOCAT,
              "este proyecto lleva una ruta a la medida aceptada": machine.ROUTE_BLOCK}
    for words, message in quoted.items():
        assert words in message and words in text, words
    # la frase con que todos reconocen la ruta al retomar es la que imprime `encorelab resume`
    root = sub(tmp_path, "proyecto")
    capsys.readouterr()
    assert run_cli(root, "resume") == 0
    asks_mode = "Falta saber cómo prefiere trabajar la persona"       # recién preparado, `resume` pide el modo primero
    assert asks_mode in capsys.readouterr().out
    assert asks_mode in text and asks_mode in flat(read(DIRECTOR / "SKILL.md"))
    interview(root, "saber si es seguro")
    capsys.readouterr()
    assert run_cli(root, "resume") == 0
    assert "Ruta: a la medida" in capsys.readouterr().out
    for name in (DIRECTOR / "SKILL.md", RESUME, REFERENCE):
        assert "«Ruta: a la medida»" in read(name), name
    assert "«Ruta: a la medida»" in policy_block("_encore_sdd", "_encore_next", True)
    # con el ciclo ya empezado, la ruta a medio armar deja de mandar y `resume` lo dice con otra frase
    sm = StateMachine(root)
    sm.state.update(phase="inventory", completed=["preflight"])
    sm.save()
    forgotten = "Quedó una ruta a la medida a medio armar que ya no aplica"
    assert forgotten in assisted.resume_info(root, sm.state)["lines"][0] and forgotten in text
    # una parte que el programa no sabe ubicar y una etapa que no cierra: las dos respuestas que cita la referencia
    part = sub(tmp_path, "una-parte")
    accepted(part, NEUTRAL, necesitas="entender", alcance="parte", alcance_parte="la facturación")
    close_scout(part)
    lost = "no sé qué carpetas corresponden a"
    with rejected(1, lost):
        start(part)
    assert lost in text and "`encorelab medida start --units <carpeta,carpeta>`" in text
    start(part, units=["src/cobros"])
    stopped = close(part, deliver(part, stage_of(part, 2)["agent"], ["_encore_sdd/nota.md"], status="blocked"))
    assert stopped["text"].startswith("RUTA DETENIDA") and "«RUTA DETENIDA…»" in text
    # esa misma respuesta trae el paso «ruta detenida» completo, y su bloque trae los dos caminos
    assert "RUTA A LA MEDIDA · ruta detenida en la etapa 2 de 3" in stopped["text"]
    assert "Hay dos caminos" in pasted(stopped["text"])[0] and "esa misma salida trae" in text
    # los dos motivos técnicos que la referencia cita, como los da hoy la preparación de una etapa
    odd = sub(tmp_path, "preparacion")
    accepted(odd, "saber si es seguro")
    (odd / ".encorelab" / "facts.json").mkdir()                       # los hechos no se pueden guardar
    failed = "la preparación «facts» falló"
    assert failed in start(odd)["text"] and failed in text
    (odd / ".encorelab" / "facts.json").rmdir()

    def boom(root):
        raise TypeError("algo que nadie previó")

    monkeypatch.setattr("encorelab.security.run", boom)
    unexpected = "EncoreLab tuvo un error inesperado al preparar"
    assert unexpected in start(odd)["text"] and unexpected in text
    # corregir una respuesta puede dejar sin valor otras: el aviso que la referencia cita
    fixed = sub(tmp_path, "corrige")
    interview(fixed, NEUTRAL, necesitas="entender")
    res = assisted.do_answer(fixed, AGENTS_ROOT, "necesitas", "seguridad")
    gone = "Dejaron de valer estas respuestas"
    assert res["cleared"] and gone in res["text"] and gone in text


def test_the_director_and_resume_send_a_tailored_route_to_medida_next():
    director = read(DIRECTOR / "SKILL.md")
    part = section(director, "## Ruta a la medida\n", "## Bucle por fase")
    for words in ("`encorelab medida next`", "`PEGA ESTO`", "`PARA TI`", "`REGLA`", "`--by human`", "`--deduced`",
                  "`encorelab medida check --handoff <archivo>`", "`encorelab medida close --handoff <archivo>`",
                  "`references/ruta-a-la-medida.md`", "no corres `encorelab state advance`"):
        assert words in part, words
    assert len(part.strip().splitlines()) <= 45                       # la sección es corta: el detalle va en la referencia
    # la viñeta de entrada va antes de preparar el proyecto con --route, del piloto automático, del modo y del paso 3
    entry = director.index("- **Ruta a la medida.**")
    for later in ("- Si no existe `.encorelab/`", "- Si `state.autopilot` es `true`",
                  "- Si `resume` dice que falta saber cómo prefiere trabajar", "3. Según `phase`:"):
        assert entry < director.index(later), later
    assert director.index("## Al activarte") < entry < director.index("## Ruta a la medida\n")
    resume = read(RESUME)
    part = section(resume, "## Si `resume` dice «Ruta: a la medida»", "## En piloto automático")
    for words in ("`encorelab medida next`", "`encorelab/references/ruta-a-la-medida.md`",
                  "No corres `encorelab state advance`", "no pasas a `encoreauto`"):
        assert words in part, words
    helped = read(HELP)
    assert "| Algo puntual, o no sabes por dónde empezar | `/encorelab medida` |" in helped
    assert "Algo puntual:            /encorelab medida" in helped and "`encorelab rutas medida`" in helped


def test_the_director_description_fits_and_its_reference_ships():
    director = read(DIRECTOR / "SKILL.md")
    description = re.search(r'^description: "(.*)"$', director, re.M).group(1)
    assert len(description.encode("utf-8")) <= 1024 and "/encorelab medida" in description
    short = re.search(r'short_description: "(.*)"', read(DIRECTOR / "agents/openai.yaml")).group(1)
    assert description.startswith(short)                              # lo que muestra Codex sigue siendo su comienzo
    assert REFERENCE.is_file() and "`references/ruta-a-la-medida.md`" in director.split("Referencias:")[-1]
    assert Registry(AGENTS_ROOT).doctor() == []                       # las cinco invariantes del catálogo siguen íntegras


def test_the_reference_reaches_the_project_and_the_user_install(tmp_path):
    rel = "skills/encorelab/references/ruta-a-la-medida.md"
    for primary in ("claude", "codex", "gemini"):                     # los tres asistentes reciben la referencia
        root = tmp_path / primary
        root.mkdir()
        (root / "app.py").write_text("def total(precios):\n    return sum(precios)\n", encoding="utf-8")
        assert run_cli(root, "init", "--yes", "--primary", primary) == 0
        folders = [".agents"] + ([".claude"] if primary == "claude" else [])
        for folder in folders:
            assert (root / folder / rel).read_text(encoding="utf-8") == read(REFERENCE), (primary, folder)
    res = global_setup.install(AGENTS_ROOT, targets=["claude", "agents"], force=True)
    assert res
    for target in ("claude", "agents"):
        assert (global_setup.skills_dir(target) / "encorelab/references/ruta-a-la-medida.md").is_file(), target


def test_every_agent_saves_its_handoff_under_its_own_name():
    named = 0
    for skill in sorted(AGENTS_ROOT.rglob("SKILL.md")):
        for name in re.findall(r"handoffs/<NNN>-([a-z0-9-]+)\.json", read(skill)):
            named += 1
            assert name == skill.parent.name, skill.relative_to(AGENTS_ROOT)
    assert named >= 60                                                # la prueba mira de verdad casi todo el catálogo


def test_the_new_texts_have_no_long_dashes_and_people_never_read_kernel():
    rutas, manual = read(REPO / "docs/RUTAS.md"), read(REPO / "docs/MANUAL.md")
    four, readme = read(REPO / "docs/EN-4-PASOS.md"), read(REPO / "README.md")
    for_agents = {"director": section(read(DIRECTOR / "SKILL.md"), "## Ruta a la medida\n", "## Bucle por fase"),
                  "referencia": read(REFERENCE),
                  "resume": section(read(RESUME), "## Si `resume` dice «Ruta: a la medida»", "## En piloto automático")}
    for_people = {"rutas": section(rutas, "## La ruta a la medida", "## Lo que ves en pantalla"),
                  "manual": section(manual, "## 6a. Ruta a la medida", "## 7. Comandos de terminal"),
                  "4 pasos": section(four, "### Opción 3: algo puntual", "## Después: cambiar de modo y retomar"),
                  "readme": section(readme, "**¿Algo puntual, o no sabes por dónde empezar?**", "**¿Qué ruta y en qué"),
                  "cambios": first_entry(read(REPO / "CHANGELOG.md"))[2],
                  "menu": sw.ASSISTED_NOTE}
    for name, text in {**for_agents, **for_people}.items():
        assert not any(dash in text for dash in LONG_DASHES), name
    for name, text in for_people.items():
        assert "kernel" not in text.lower(), name
        assert "ruta a la medida" in text.lower() or "ruta a tu medida" in text.lower(), name


def test_the_instructions_follow_what_the_real_runs_and_the_reviewers_found(tmp_path, capsys, monkeypatch):
    """Vuelta 6: lo que cambió en El Director, su referencia y EncoreResume, amarrado a lo que el programa hace."""
    director = read(DIRECTOR / "SKILL.md")
    part = section(director, "## Ruta a la medida\n", "## Bucle por fase")
    reference, resume = read(REFERENCE), read(RESUME)
    how = section(part, "**Cómo se lee un paso.**", "**Lo que el kernel no puede hacer por ti**")
    walk = section(reference, "## El recorrido, paso por paso", "## Las necesidades")

    def row(table, name):
        return next(line for line in table.splitlines() if line.startswith(f"| `{name}`"))

    # los rótulos que el programa imprime en la entrevista están en la tabla de El Director y en la lista de la
    # referencia, también PREGUNTAS, de donde sale el <id> para corregir una respuesta de «Esto entendí»
    root = sub(tmp_path, "rotulos")
    said = [assisted.next_step(root, AGENTS_ROOT)["text"],
            assisted.do_answer(root, AGENTS_ROOT, "objetivo", EXAMPLE)["next"]["text"]]
    answer_pending(root)
    understood = assisted.next_step(root, AGENTS_ROOT)
    assert understood["step"] == "entendido"
    said.append(understood["text"])
    bare = [re.sub(r"<<<\n.*?\n>>>", "", text, flags=re.S) for text in said]    # sin lo que va dentro de los bloques
    labels = {label for text in bare for label in re.findall(r"^([A-ZÁÉÍÓÚÑ]+(?: [A-ZÁÉÍÓÚÑ]+)*):", text, re.M)}
    assert {"PARA TI", "PEGA ESTO", "VALORES", "DESPUÉS", "PREGUNTAS", "REGLA"} <= labels
    intro = flat(reference[:reference.index("## El recorrido, paso por paso")])
    for label in labels:
        assert f"`{label}`" in how and f"`{label}`" in intro, label
    ids = re.search(r"^PREGUNTAS: (.*)$", understood["text"], re.M).group(1)
    assert "objetivo = " in ids and "encorelab medida answer <id> <valor>" in understood["text"]
    assert "El `<id>` sale de la parte `PREGUNTAS`" in row(walk, "esto entendí")
    # la regla 1 remite a la REGLA del paso, que es la que dice cuándo vale --deduced, y ocupa una sola línea
    assert re.search(r"^REGLA: ENTREVISTA: .*--deduced", understood["text"], re.M)
    one = "1. **Entrevista.** Manda la `REGLA` de cada paso; `--deduced`, solo como esa regla dice.\n"
    assert one + "2. **`--by human`**" in part                        # ocupa una sola línea: la sección no creció
    # el bloque se muestra tal cual, con cuatro excepciones: la cuarta es contar lo que se guardó con --deduced
    paste = row(how, "PEGA ESTO")
    assert "tal cual (en `chat_language`, si no es español, sin cambiar el sentido)" in paste
    assert "decir en una línea, antes del bloque, lo que guardaste con `--deduced`" in paste
    asks = row(walk, "pregunta N de 10")
    assert "Si guardaste algo con `--deduced`, puedes decírselo en una línea, antes del bloque" in asks
    # la frase que ofrece la ruta ya no nombra «el ciclo completo», que la persona no conoce
    offer = "Para eso no hace falta rehacer todo el sistema: puedo armarte una ruta corta, a tu medida."
    assert offer in flat(part) and "no hace falta el ciclo completo" not in flat(part)
    # cuándo dejan de correr las otras viñetas, y cuándo se abre la referencia
    assert "Desde que entras a esa sección (se la ofrezcas tú, la pida ella o la muestre `resume`)" in flat(director)
    assert "Desde que le ofreces la ruta" not in flat(director)
    assert ("Antes de seguir el primer paso de cada conversación, o si `resume` trae cualquier otra línea sobre la "
            "ruta, también si retomas a mitad de ruta, lee `references/ruta-a-la-medida.md`") in flat(part)
    # una ruta que terminó sin etapas repite su paso: la salida es el comando de DESPUÉS, no mostrarlo otra vez
    six = sub(tmp_path, "una-de-las-seis")
    interview(six, "quiero dejar documentado mi sistema")
    none = sub(tmp_path, "sin-ruta")
    interview(none, NEUTRAL, necesitas="otra-cosa")
    assisted.do_answer(none, AGENTS_ROOT, "necesitas", "ninguna")
    again = "Si ella vuelve a pedir una ruta y sale este mismo paso, no se lo repitas"
    for project, title in ((six, "te conviene una de las seis rutas"), (none, "todavía no tengo una ruta")):
        first, second = assisted.next_step(project, AGENTS_ROOT), assisted.next_step(project, AGENTS_ROOT)
        assert first["text"] == second["text"] and first["text"].splitlines()[0].endswith(title), title
        assert re.search(r"^DESPUÉS: .*encorelab medida answer objetivo", first["text"], re.M), title
        assert again in row(walk, title) and "el comando de `DESPUÉS`" in row(walk, title), title
    # preguntar por las carpetas, solo en una ruta por etapas
    stage = flat(section(reference, "## La etapa", "## Ruta detenida"))
    assert "con sus palabras y solo en una ruta por etapas" in stage
    # la firma: el rechazo dice qué hacer en vez de firmar, y la referencia manda ahí en lugar de mandar a preguntar
    signed = sub(tmp_path, "firma")
    interview(signed, "saber si es seguro")
    assisted.do_propose(signed, AGENTS_ROOT)
    monkeypatch.setenv("CLAUDECODE", "1")
    capsys.readouterr()
    assert medida(signed, "accept") == 2
    refused = capsys.readouterr().err
    assert "indica quién firma" in refused and "Si decide el agente, " in refused
    cannot = section(reference, "## Cuando un comando no puede", "## Al terminar o dejar la ruta")
    sign = next(line for line in cannot.splitlines() if "indica quién firma" in line)
    assert "no lo firmes" in sign and "después de «Si decide el agente»" in sign and "Pregúntale" not in sign
    # el motivo técnico de una ruta detenida se traduce aunque el paso mande mostrarlo tal cual
    assert "tradúcelo antes de mostrarlo, aunque `PARA TI` diga «tal cual»" in flat(
        section(reference, "## Ruta detenida", "## Retomar"))
    # «¿en qué vamos?»: `encorelab medida` responde en cualquier momento, también a media entrevista
    back = flat(section(reference, "## Retomar", "## Borrador olvidado"))
    assert "Si pregunta «¿en qué vamos?» en cualquier momento: corre `encorelab medida` y cuéntaselo" in back
    assert "en hasta 5 líneas, sin comandos ni rutas de archivo" in back
    capsys.readouterr()
    assert medida(root) == 0 and capsys.readouterr().out.startswith("Ruta a la medida · ")
    # al terminar o dejar la ruta no se abre el ciclo, tampoco si el asistente empuja al terminar el turno
    ending = flat(section(reference, "## Al terminar o dejar la ruta"))
    assert "o el asistente te empuje a seguir al terminar el turno" in ending
    # EncoreResume no hace «lo que esa línea indica»: con el archivo dañado, esa línea dicta un comando firmado
    (signed / ".encorelab" / "assisted-route.json").write_text("{ roto", encoding="utf-8")
    capsys.readouterr()
    assert run_cli(signed, "resume") == 0
    assert "encorelab medida leave --by human" in capsys.readouterr().out
    other = flat(section(resume, "## Si `resume` dice «Ruta: a la medida»", "## En piloto automático"))
    assert "haz lo que esa línea indica" not in other
    assert ("sigue `encorelab/references/ruta-a-la-medida.md` § *Retomar*: un comando con `--by human` lo corres solo "
            "si ella lo pide") in other


# ------------------------------------------------------------------ C · documentación
def test_the_guides_list_what_the_tailored_route_can_build():
    rutas = can_table(read(REPO / "docs/RUTAS.md"))
    assert [(need, who) for need, who, _ in rutas] == list(assisted._ABOUT_CAN)
    assert {real for _, _, real in rutas} <= {"sí", "sin corrida real"}
    entry = first_entry(read(REPO / "CHANGELOG.md"))[2]
    assert rutas == can_table(entry)                                  # la misma tabla en las dos partes
    # «sí» solo en las tres rutas que el plan compromete recorrer. La frase del CHANGELOG y la del manual no cuentan
    # las rutas recorridas: remiten a la columna, así valen igual con ninguna fila en «sí» y con las tres. Si alguna
    # vuelve a contarlas, la cuenta tiene que calzar con la tabla
    real = {need for need, _, run in rutas if run == "sí"}
    assert real <= {"Revisar si es seguro", "Arreglar algo que falla", "Ordenar la idea"}
    manual = section(read(REPO / "docs/MANUAL.md"), "## 6a. Ruta a la medida", "## 7. Comandos de terminal")
    assert "La columna «Corrida real» dice, ruta por ruta, si además ya se recorrió entera" in flat(entry)
    assert "dice además, ruta por ruta, si ya se recorrió entera" in flat(manual)
    counts = {"Ninguna ruta": 0, "Una ruta": 1, "Dos rutas": 2, "Tres rutas": 3, "Todas las rutas": len(rutas)}
    for name, part in (("CHANGELOG.md", entry), ("docs/MANUAL.md", manual)):
        for words in re.findall(r"(Ninguna ruta|Una ruta|Dos rutas|Tres rutas|Todas las rutas) se recorri", part):
            assert counts[words] == len(real), (name, words)
        # la marca está en la tabla de la guía: el programa no marca ninguna ruta
        assert "salen marcadas" not in part and "rutas salen" not in part, name
    assert "corrida real" not in assisted.render_about().lower()
    text = read(REPO / "docs/RUTAS.md")
    assert "«Sin corrida real» quiere decir" in text
    for name in ("forge", "mejora", "nuevo", "evoluciona", "rebuild", "shift"):   # a dónde deriva lo que no arma
        assert f"`{name}`" in section(text, "Hay trabajos que la ruta a la medida no arma", "### Aceptar, pedir otra")
    # cuándo se lee el permiso para aplicar cambios: las guías lo dicen como el aviso de la propuesta
    when = "antes de que empiece la etapa que"
    assert when in assisted.N_CAMBIOS and when in assisted.N_APLICA
    for name, part in (("docs/RUTAS.md", text), ("docs/MANUAL.md", read(REPO / "docs/MANUAL.md")), ("CHANGELOG.md", entry)):
        assert when in flat(part) and "antes de aceptar la propuesta" not in flat(part), name
    agentes = read(REPO / "docs/AGENTES.md")                          # los agentes a pedido ya no son «de ninguna etapa»
    assert "Ninguna etapa los usa" not in agentes and "ninguna etapa llama" not in agentes
    assert agentes.count("(RUTAS.md#la-ruta-a-la-medida)") >= 3


def test_the_security_example_in_the_guide_is_what_the_program_says(tmp_path):
    root = sub(tmp_path, "proyecto")
    text = read(REPO / "docs/RUTAS.md")
    step = assisted.do_answer(root, AGENTS_ROOT, "objetivo", EXAMPLE)["next"]
    answers = {"tienes-aqui": "si", "alcance": "completo", "exito": "si", "explicacion": "simple"}
    asked = []
    while step["step"] == "pregunta":
        asked.append(step["question"]["id"])
        assert pasted(step["text"])[0].splitlines()[0] + "\n" in text, asked[-1]
        step = assisted.do_answer(root, AGENTS_ROOT, asked[-1], answers[asked[-1]])["next"]
    assert asked == list(answers) and "quedan a lo más cuatro preguntas" in text
    proposed = assisted.do_propose(root, AGENTS_ROOT)
    assert proposed["stages"] == ["encore-sereno"]
    blocks = [pasted(step["text"])[0], pasted(proposed["next"]["text"])[0]]
    for block in blocks:                                              # «Esto entendí» y la propuesta, línea por línea
        for line in filter(str.strip, block.splitlines()):
            assert f"\n> {line}\n" in text, line
    assert f"`{SEGURIDAD}`" in text


def test_the_guides_say_it_as_the_program_does_it(tmp_path, capsys, monkeypatch):
    """Vuelta 6: lo que los revisores encontraron en las guías, amarrado a lo que el programa hace."""
    rutas = section(read(REPO / "docs/RUTAS.md"), "## La ruta a la medida", "## Lo que ves en pantalla")
    limits = section(rutas, "### Límites de esta versión")
    manual, four = read(REPO / "docs/MANUAL.md"), read(REPO / "docs/EN-4-PASOS.md")
    entry = first_entry(read(REPO / "CHANGELOG.md"))[2]
    noticed = section(entry, "- **Cambios que puedes notar si ya usabas EncoreLab:**", "- **Seis agentes a pedido")
    # el CHANGELOG nombra los dos cambios que faltaban: `facts` sin commits y la clave nueva de `state show`
    root = sub(tmp_path, "proyecto")
    capsys.readouterr()
    assert run_cli(root, "state", "show") == 0
    assert json.loads(capsys.readouterr().out)["answer_mode"] in ("chat", "file")
    assert "`encorelab state show` trae una clave nueva, `answer_mode`" in noticed
    assert "`encorelab facts` ya no termina con un error en un repositorio git que todavía no tiene commits" in noticed
    # aceptar es de la persona: sin declararlo, el programa rechaza el paso; con la declaración pasa y queda anotado,
    # no comprobado. Las guías dicen «no debe» y no «no puede», y no hablan de «la firma» sin explicarla
    interview(root, "saber si es seguro")
    assisted.do_propose(root, AGENTS_ROOT)
    context = root / "_encore_sdd" / "inputs" / "contexto.md"

    def blocks():
        return context.read_text(encoding="utf-8").count(assisted.CONTEXT_BEGIN) if context.exists() else 0

    monkeypatch.setenv("CLAUDECODE", "1")
    assert medida(root, "accept") == 2 and blocks() == 0
    assert medida(root, "accept", "--by", "human") == 0 and assisted.load(root)["status"] == "aceptada"
    assert "Tu asistente no debe aceptar, pedir otra ni dejar la ruta por su cuenta" in flat(rutas)
    assert "EncoreLab le rechaza ese paso si no declara que lo pediste tú." in flat(rutas)
    assert "- **Que decidiste tú queda anotado, no comprobado.**" in limits and "lo anota tu asistente" in flat(limits)
    for name, part in (("docs/RUTAS.md", rutas), ("CHANGELOG.md", entry)):
        assert not re.search(r"\bfirmas?\b", part.lower()) and "no puede aceptar" not in part, name
    # el bloque de contexto.md aparece al aceptar la ruta y se quita al dejarla
    assert blocks() == 1
    assert medida(root, "leave", "--by", "human") == 0 and blocks() == 0
    assert "`_encore_sdd/inputs/contexto.md`. Aparece cuando aceptas la ruta y se quita si la dejas |" in rutas
    # «continuar» se escribe solo entre dos etapas: una ruta de una etapa pasa directo al resumen final
    monkeypatch.delenv("CLAUDECODE")
    one = sub(tmp_path, "una-etapa")
    accepted(one, "saber si es seguro")
    start(one)
    assert "continuar" not in pasted(close(one, deliver(one, "encore-sereno", [SEGURIDAD], claims=True))["text"])[0]
    three = sub(tmp_path, "por-etapas")
    accepted(three, NEUTRAL, necesitas="entender", alcance="parte")
    assert "«continuar»" in pasted(close_scout(three)["text"])[0]
    option = section(four, "### Opción 3: algo puntual", "## Después: cambiar de modo y retomar")
    assert "Si la ruta tiene más de una etapa, al cerrar cada una ves un resumen y sigues con «continuar»" in flat(option)
    assert "Sirve cuando no quieres rehacer el sistema y necesitas una sola cosa" in option
    # la tabla de «Después» trae una sola fila para la ruta a la medida, y manda primero al asistente
    later = section(four, "## Después: cambiar de modo y retomar", "## Actualizar EncoreLab")
    after = [line for line in later.splitlines() if line.startswith("|") and "ruta a la medida" in line]
    assert len(after) == 1 and "| Pídeselo a tu asistente. En la terminal: " in after[0]
    for command in ("mode por-etapas", "mode seguidas", "leave"):
        assert f"`encorelab medida {command} --by human`" in after[0], command
    # el README no salta de «cinco caminos» a «séptima»
    readme = read(REPO / "README.md")
    readme = section(readme, "**¿Algo puntual, o no sabes por dónde empezar?**", "**¿Qué ruta y en qué")
    assert "séptima" not in readme
    assert "Va aparte de los caminos de la tabla y se llama [ruta a la medida](" in flat(readme)
    # los límites no le piden a la persona editar un archivo: remiten a la sección del manual que lo explica
    assert "allowLegacyEdits" not in limits and "config.json" not in limits and "el brief" not in limits
    assert "(MANUAL.md#8-permitir-escribir-fuera-de-las-carpetas-de-encorelab) dice cómo" in flat(limits)
    assert '"allowLegacyEdits": true' in section(manual, "## 8. Permitir escribir fuera de las carpetas de EncoreLab",
                                                  "## 9. Problemas frecuentes")
    # los detalles que no le cambian nada a la persona salieron, y los dos que quedan cierran los límites
    for name in GUIDES:
        assert "Detalles para quien administra" not in read(REPO / name), name
    assert "\n### " not in limits[4:]                                 # «Límites» ya no tiene otra parte debajo
    last_two = [line for line in limits.splitlines() if line.startswith("- **")][-2:]
    assert [line.split("**")[1] for line in last_two] == ["«Aplicado» es una comprobación gruesa.",
                                                         "La carpeta de salida va dentro del proyecto."]
    for gone in ("hora universal", "20.000 archivos", "otro comando está escribiendo", "Después de terminar"):
        assert gone not in rutas, gone
    for target in re.findall(r"\]\((?!https?:)([^)\s]+)\)", entry):  # los enlaces del CHANGELOG llegan a un título
        path, _, anchor = target.partition("#")
        slugs = {re.sub(r"[^\w\- ]", "", head.strip().lower()).replace(" ", "-")
                 for head in re.findall(r"^#{1,6} (.+)$", read(REPO / (path or "CHANGELOG.md")), re.M)}
        assert not anchor or anchor in slugs, target
    # palabras que no se explicaban
    for name, part in (("docs/RUTAS.md", flat(rutas)), ("CHANGELOG.md", flat(entry))):
        assert "declara la mejora" not in part and "inventario del sistema y los escaneos" not in part, name
        assert part.count("paquete para claude.ai") == 1, name
        assert part.count("paquete para claude.ai") == part.count("el que arma `encorelab export claude-ai`"), name
    assert "hace la lista de lo que hay (el inventario) y busca riesgos conocidos (el escaneo)" in flat(rutas)
    # «Para actualizar» dice qué cambia y qué no en un proyecto que ya existe, con la frase de `encorelab update`
    updated = tmp_path / "actualizado"
    updated.mkdir()
    assert run_cli(updated, "init", "--yes", "--primary", "claude") == 0
    capsys.readouterr()
    assert run_cli(updated, "update") == 0
    kept = "El estado del ciclo, la memoria y tus documentos no cambian."
    how = flat(section(entry, "- **Para actualizar:**"))
    assert kept in capsys.readouterr().out and kept in how
    assert "| `/encorelab medida` | Ruta a la medida |" in read(updated / "CLAUDE.md")
    assert "renueva los agentes y el bloque de EncoreLab en `CLAUDE.md` o `AGENTS.md`" in how
    assert "Hasta entonces, el `/encorelab` de ese proyecto no conoce la ruta a la medida." in how
    assert "la ruta a la medida queda disponible cuando el ciclo concluya" in how


def test_the_version_is_the_same_everywhere():
    version, date, entry = first_entry(read(REPO / "CHANGELOG.md"))
    assert version == __version__
    assert re.search(r'^version = "(.+)"$', read(REPO / "pyproject.toml"), re.M).group(1) == __version__
    citation = read(REPO / "CITATION.cff")
    assert re.search(r'^version: "(.+)"$', citation, re.M).group(1) == __version__
    assert re.search(r'^date-released: "(.+)"$', citation, re.M).group(1) == date
    assert "`encorelab upgrade`" in entry and "`encorelab update`" in entry       # cómo se llega a esta versión


# ------------------------------------------------------------------ B · asistente de inicio y bloque de política
def test_init_force_names_an_open_tailored_route(tmp_path, capsys):
    def closing(name, upto, primary="claude"):
        root = tmp_path / name
        root.mkdir()
        (root / "app.py").write_text("def total(precios):\n    return sum(precios)\n", encoding="utf-8")
        assert run_cli(root, "init", "--yes", "--primary", primary) == 0
        if upto == "aceptada":
            accepted(root, "saber si es seguro")
        elif upto == "entrevista":
            assisted.do_answer(root, AGENTS_ROOT, "objetivo", "saber si es seguro")
        capsys.readouterr()
        assert run_cli(root, "init", "--force", "--yes") == 0
        return capsys.readouterr().out

    out = closing("aceptada", "aceptada")
    assert "Este proyecto lleva una ruta a la medida (aceptada, falta empezar)." in out
    assert "encorelab medida leave --by human" in out and "escribe /encorelab:" in out
    assert "Tu ruta:" not in out                                      # no manda a abrir el ciclo con la ruta en pie
    # mientras manda la ruta, el cierre ofrece el comando que sí sirve y no el del modo del proyecto, que se rechaza
    assert "encorelab medida mode por-etapas | seguidas --by human" in out and "encorelab mode paso" not in out
    out = closing("borrador", "entrevista")
    assert "Este proyecto lleva una ruta a la medida (a medio armar)." in out
    assert "Para seguirla: /encorelab medida. Si empiezas el ciclo, se archiva sola." in out and "Tu ruta:" in out
    assert "encorelab mode paso" in out                               # a medio armar no manda: el modo se cambia igual
    out = closing("borrador-codex", "entrevista", primary="codex")    # el comando va como se escribe en ese asistente
    assert "Para seguirla: $encorelab medida. Si empiezas el ciclo, se archiva sola." in out
    out = closing("sin-ruta", None)
    assert "ruta a la medida" not in out and "Tu ruta:" in out


def test_the_wizard_menu_mentions_the_tailored_route_and_keeps_its_options(tmp_path):
    shown = {}

    class Quiet(sw.UI):
        def out(self, text=""):
            pass

        def choose(self, label, options, default=1):
            shown[label] = options
            return options[default - 1][0]

    routes = {"nuevo": "Una idea", "rebuild": "Un sistema"}
    assert sw._choose_route(Quiet(False), tmp_path, routes, "rebuild") == "rebuild"
    options = shown["Elige el camino"]
    assert [key for key, _ in options] == ["nuevo", "rebuild", sw.ASK_ME]
    last = options[-1][1]
    assert last.startswith("No sé: recomiéndame una ruta\n") and last.endswith(sw.ASSISTED_NOTE)
    note = sw.ASSISTED_NOTE                                           # dice qué hacer ahora y no anuncia una opción 7
    assert "Deja el camino propuesto" in note and "/encorelab medida" in note and "encorelab rutas medida" in note
    assert "séptima" not in note and all(len(line) <= 110 for line in note.splitlines())


def test_the_project_policy_names_the_tailored_route():
    for slash in (True, False):
        block = policy_block("_encore_sdd", "_encore_next", slash)
        cmd = "/encorelab medida" if slash else "encorelab medida"
        assert f"| `{cmd}` | Ruta a la medida |" in block
        assert "`encorelab medida next`" in block and "`encorelab state advance` no se usa" in block
        # separa la ruta que manda de la que quedó a medio armar, y no salta de «cinco caminos» a «séptima»
        assert "Con la ruta aceptada o en curso manda esa ruta" in block and "Si está a medio armar" in block
        assert "séptima" not in block
        assert not any(dash in block for dash in LONG_DASHES)


# ------------------------------------------------------------------ lo que las instrucciones dan por cierto
def test_status_next_and_check_agree_on_the_step(tmp_path, capsys, monkeypatch):
    monkeypatch.setenv("CLAUDECODE", "1")

    def same(root, step):
        """`status` y `next` dicen el mismo paso; `check` sin entrega dice ese paso o rechaza sin nombrar otro."""
        assert [told(capsys, root, action)["step"] for action in ("status", "next")] == [step, step]
        capsys.readouterr()
        medida(root, "check", "--json")
        assert json.loads(capsys.readouterr().out).get("step") in (step, None)

    root = sub(tmp_path, "ruta")
    same(root, "pregunta")
    assisted.do_answer(root, AGENTS_ROOT, "objetivo", EXAMPLE)
    same(root, "pregunta")
    answer_pending(root)
    same(root, "entendido")
    assisted.do_propose(root, AGENTS_ROOT)
    same(root, "propuesta")
    assisted.do_accept(root, AGENTS_ROOT, by="human", via="asistente")
    same(root, "empezar")
    start(root)
    same(root, "etapa")
    close(root, deliver(root, "encore-sereno", [SEGURIDAD], claims=True))
    same(root, "confirmar")
    stopped = sub(tmp_path, "detenida")
    accepted(stopped, NEUTRAL, necesitas="entender", alcance="parte")
    close_scout(stopped)
    same(stopped, "resumen")
    start(stopped)
    close(stopped, deliver(stopped, stage_of(stopped, 2)["agent"], ["_encore_sdd/nota.md"], status="blocked"))
    same(stopped, "detenida")
    six = sub(tmp_path, "una-de-las-seis")
    interview(six, "quiero dejar documentado mi sistema")
    same(six, "recomendacion")


def test_a_project_with_history_only_closes_with_new_deliveries(tmp_path):
    """Un proyecto que ya trabajó con EncoreLab: lo que quedó de antes no cierra ninguna etapa de la ruta."""
    root = sub(tmp_path, "con-historia")
    folder = "_encore_refactor/ventas/transformations/OPP-001"
    leftovers = [put_file(root, "_encore_forward/app.py"),
                 put_file(root, "_encore_refactor/ventas/inventory.md", "# Inventario de antes\n"),
                 put_file(root, "_encore_refactor/ventas/opportunities/OPP-001-algo.md",
                          "---\nid: OPP-001\nverb: restructure\n---\n"),
                 put_file(root, f"{folder}/transformation.md", "---\nstate: applied\ngreen_after: true\n---\n"),
                 put_file(root, f"{folder}/CHG-001.diff", "--- a/src/ventas.py\n+++ b/src/ventas.py\n"),
                 root / bug_file(root, "status: resolved\nresolution_kind: fixed", name="BUG-007")]
    for path in leftovers:
        old(path)
    assert run_cli(root, "state", "checkpoint", "encore-refactor", "context=ventas", "order=OPP-001") == 0
    sm = StateMachine(root)
    sm.state["checkpoints"]["encore-refactor"]["updated_at"] = ago(86400)       # el orden es de ayer
    sm.save()
    accepted(root, NEUTRAL, necesitas="ordenar", resultado="cambios")

    def refused(handoff, *reasons):
        with rejected(1, "cierre rechazado:") as info:
            close(root, handoff)
        assert info.value.data["reasons"] == list(reasons)

    start(root)                                                       # etapa 1: el inventario de calidad
    stale = deliver(root, "encore-refactor", ["_encore_refactor/ventas/inventory.md",
                                              "_encore_refactor/ventas/opportunities/OPP-001-algo.md"])
    refused(stale, "falta una entrega nueva que calce con _encore_refactor/**/*.md",
            "falta el dato del orden: encorelab state checkpoint encore-refactor context=<contexto> order=<id,id>")
    assert close(root, opportunities(root))["closed"] is True
    assert start(root)["agent"] == "encore-restructure"               # etapa 2: el especialista que fijó el inventario
    change = deliver(root, "encore-restructure", [f"{folder}/transformation.md"])
    refused(change, "falta una entrega nueva que calce con _encore_refactor/*/transformations/*/transformation.md",
            "la etapa no aplicó cambios y tampoco dejó un cambio propuesto (CHG-NNN.diff)")
    put_file(root, f"{folder}/transformation.md", "---\nstate: pending\n---\n\n# Cambio\n")
    refused(change, "la etapa no aplicó cambios y tampoco dejó un cambio propuesto (CHG-NNN.diff)")
    put_file(root, f"{folder}/CHG-002.diff", "--- a/src/ventas.py\n+++ b/src/ventas.py\n")
    res = close(root, change)
    assert (res["closed"], res["result"], assisted.load(root)["status"]) == (True, "preparado", "terminada")


def test_the_suite_never_looks_at_the_real_user_folder(tmp_path_factory):
    """Con la versión nueva, un comando que refresca la instalación de usuario no puede tocar la de quien corre la suite."""
    base = tmp_path_factory.getbasetemp().resolve()
    for folder in (global_setup.home(), Path.home()):
        assert base in folder.resolve().parents, folder
    assert not global_setup.manifest_path().exists()                  # parte vacía: nada heredado de la máquina
