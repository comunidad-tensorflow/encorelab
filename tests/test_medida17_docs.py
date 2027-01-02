"""1.7, entrega 2: lo que las instrucciones de los agentes y la documentación dicen de la ruta a la medida.

Cada prueba amarra un texto a lo que el programa hace de verdad: si el programa cambia, la prueba dice qué texto quedó
atrás. Los ayudantes vienen de ``tests/test_medida17.py``, importados por nombre (un ``import *`` volvería a correr sus
pruebas aquí).
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from encorelab import __version__, assisted, global_setup, memory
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
GUIDES = ("docs/RUTAS.md", "docs/MANUAL.md", "docs/EN-4-PASOS.md", "docs/AGENTES.md", "README.es.md", "CHANGELOG.md")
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


def entry_170(changelog):
    """El texto de la entrada 1.7.0 de CHANGELOG.md, la versión que trajo la ruta a la medida.

    Estas pruebas revisan lo que esa entrada cuenta: se pide por su número, para que una versión nueva no las rompa.
    """
    heads = list(re.finditer(r"^## (\d+\.\d+\.\d+) · \d{4}-\d{2}-\d{2}$", changelog, re.M))
    at = next(i for i, head in enumerate(heads) if head.group(1) == "1.7.0")
    return changelog[heads[at].start():heads[at + 1].start()]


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
    # el paso que despide la ruta no lo da `next`: lo trae la respuesta de `answer exito-final`, y también tiene su fila
    bye = assisted.do_answer(done, AGENTS_ROOT, "exito-final", "si", by="human", via="asistente")
    assert bye["next"] is None
    seen.append((bye["step"], bye["text"].split("RUTA A LA MEDIDA · ", 1)[1].splitlines()[0]))
    assert seen[-1] == ("terminada", "ruta cerrada")
    assert {step for step, _ in seen} == {"pregunta", "entendido", "propuesta", "sin-cambio", "empezar", "resumen",
                                          "etapa", "detenida", "recomendacion", "confirmar", "terminada"}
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
    # una preparación que falla detiene la ruta antes de la etapa. Las palabras de ese bloque son del programa y la
    # referencia no las cita: dice lo que pide el PARA TI del paso, que un motivo técnico se dice en simple
    halted = flat(section(read(REFERENCE), "## Ruta detenida", "## Retomar"))
    odd = sub(tmp_path, "preparacion")
    accepted(odd, "saber si es seguro")
    (odd / ".encorelab" / "facts.json").mkdir()                       # los hechos no se pueden guardar
    failed = start(odd)
    assert failed["step"] == "detenida" and failed["text"].startswith("RUTA DETENIDA")
    asks = "si el motivo es un mensaje técnico, dilo en simple"
    assert asks in assisted._STOPPED_YOU and f"PARA TI: {assisted._STOPPED_YOU}" in failed["text"]
    assert "Si el motivo que trae el bloque es un mensaje técnico, dilo en simple antes de mostrarlo: lo pide " \
           "`PARA TI`" in halted
    for old_words in ("falló", "[Errno", "«tal cual»", "tradúcelo"):  # ni el bloque viejo ni la regla de antes
        assert old_words not in halted, old_words
    # el mensaje del sistema por ese archivo ya no llega al bloque: va aparte, para quien lo pida. La referencia dejó de
    # poner ese error como ejemplo de motivo técnico dentro del bloque
    assert "facts.json" not in pasted(failed["text"])[0] and "facts.json" in outside(failed["text"])
    assert assisted._DETAIL_YOU in outside(failed["text"]) and "no pudo leer o guardar un archivo" not in halted
    (odd / ".encorelab" / "facts.json").rmdir()

    def boom(root):
        raise TypeError("algo que nadie previó")

    # un error que nadie previó: el bloque ya viene en simple, los caminos son otros y el mensaje técnico va aparte
    monkeypatch.setattr("encorelab.security.run", boom)
    broke = start(odd)["text"]
    unexpected = assisted._PREP_UNEXPECTED
    assert unexpected in pasted(broke)[0] and f"«{unexpected}…»" in halted
    assert "intentarlo de nuevo, o dejar la ruta" in pasted(broke)[0] and "intentarlo de nuevo o dejar la ruta" in halted
    assert "no es algo que tengas que resolver tú" in pasted(broke)[0]
    assert "No es algo que ella tenga que resolver" in halted
    assert "algo que nadie previó" not in pasted(broke)[0] and "algo que nadie previó" in outside(broke)
    assert "no va en el bloque" in assisted._DETAIL_YOU and assisted._DETAIL_YOU in outside(broke)
    assert "ese mensaje no va en el bloque: dáselo solo a quien lo pida para revisarlo" in halted
    # corregir una respuesta puede dejar sin valor otras: el aviso que la referencia cita, con lo que agrega cuando
    # entre las anuladas hay una que responde solo la persona (cómo se recorre la ruta)
    walk = section(read(REFERENCE), "## El recorrido, paso por paso", "## Las necesidades")
    understood = next(line for line in walk.splitlines() if line.startswith("| `esto entendí`"))
    fixed = sub(tmp_path, "corrige")
    interview(fixed, NEUTRAL, necesitas="entender")
    res = assisted.do_answer(fixed, AGENTS_ROOT, "necesitas", "seguridad")
    gone = "Dejaron de valer estas respuestas"
    assert res["cleared"] and gone in res["text"] and f"«{gone}…»" in understood
    assert "modo" not in res["cleared"] and assisted._ASK_AGAIN not in res["text"]
    signed = sub(tmp_path, "corrige-con-modo")
    interview(signed, NEUTRAL, necesitas="entender", alcance="parte")
    assert assisted.value_of(assisted.load(signed), "modo") == "por-etapas"
    res = assisted.do_answer(signed, AGENTS_ROOT, "necesitas", "seguridad")
    assert "modo" in res["cleared"] and assisted._ASK_AGAIN in res["text"]
    again = "Si el programa vuelve a preguntar alguna, pregúntasela a ella aunque ya la haya respondido"
    assert assisted._ASK_AGAIN.startswith(again) and f"«{again}…»" in understood
    assert "no repitas su respuesta anterior con --by human" in assisted._ASK_AGAIN
    assert "no repites su respuesta anterior con `--by human`" in understood
    assert "el aviso nombra las que se anularon: no las des por respondidas" in understood
    # la ruta quedó con una sola etapa: la forma de recorrerla dejó de valer y no se vuelve a preguntar
    asked = []
    assert assisted.value_of(answer_pending(signed, asked), "modo") is None
    assert asked and "modo" not in asked and title_of(signed)[0] == "entendido"
    assert "puede que alguna no vuelva a preguntarse" in understood


def test_the_director_and_resume_send_a_tailored_route_to_medida_next():
    director = read(DIRECTOR / "SKILL.md")
    part = section(director, "## Ruta a la medida\n", "## Bucle por fase")
    for words in ("`encorelab medida next`", "`PEGA ESTO`", "`PARA TI`", "`REGLA`", "`--by human`", "`--deduced`",
                  "`encorelab medida check --handoff <archivo>`", "`encorelab medida close --handoff <archivo>`",
                  "`references/ruta-a-la-medida.md`", "no corres `encorelab state advance`"):
        assert words in part, words
    assert len(part.strip().splitlines()) <= 45                       # la sección es corta: el detalle va en la referencia
    # las reglas 2 y 4 de «Lo que el kernel no puede hacer por ti»: firmar es de la persona, y al terminar o dejar la
    # ruta el asistente se detiene
    rules = flat(section(part, "**Lo que el kernel no puede hacer por ti**"))
    for words in ("2. **`--by human`** solo cuando la persona lo dijo o lo hizo en este chat: aceptar, pedir otra "
                  "propuesta, dejar la ruta, elegir o cambiar cómo se recorre y decir al final si quedó bien.",
                  "No firmas por ella ni la apuras.",
                  "4. **Al terminar o dejar la ruta, te detienes.** No corres otra vez `encorelab medida next` ni "
                  "abres el ciclo, salvo que ella lo pida, aunque el proyecto esté en piloto automático."):
        assert words in rules, words
    # los actos de la regla 2 son los que el programa reserva a la persona, cada uno con su verbo (aceptar, pedir,
    # dejar, elegir, cambiar, decir). Abrir una ruta, que pide la firma si el agente decide solo, va en la referencia
    two = rules[rules.index("2. **`--by human`**"):rules.index("3. **Una etapa.**")]
    verbs = {act: name.split()[0] for act, name in assisted.ACTO.items()}
    assert verbs.pop("objetivo") == "abrir" and "abrir una ruta lo pide la persona" in flat(read(REFERENCE))
    for act, verb in verbs.items():
        assert re.search(rf"\b{verb}\b", two), (act, verb)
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
    four, readme = read(REPO / "docs/EN-4-PASOS.md"), read(REPO / "README.es.md")
    for_agents = {"director": section(read(DIRECTOR / "SKILL.md"), "## Ruta a la medida\n", "## Bucle por fase"),
                  "referencia": read(REFERENCE),
                  "resume": section(read(RESUME), "## Si `resume` dice «Ruta: a la medida»", "## En piloto automático")}
    for_people = {"rutas": section(rutas, "## La ruta a la medida", "## Lo que ves en pantalla"),
                  "manual": section(manual, "## 6a. Ruta a la medida", "## 7. Comandos de terminal"),
                  "4 pasos": section(four, "### Opción 3: algo puntual", "## Después: cambiar de modo y retomar"),
                  "readme": section(readme, "**¿Algo puntual, o no sabes por dónde empezar?**", "**¿Qué ruta y en qué"),
                  "cambios": entry_170(read(REPO / "CHANGELOG.md")),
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
    # el motivo técnico de una ruta detenida se dice en simple: lo pide el paso, y es una excepción a «tal cual»
    assert "es un mensaje técnico, dilo en simple antes de mostrarlo" in flat(
        section(reference, "## Ruta detenida", "## Retomar"))
    assert "decir en simple un motivo técnico" in paste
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


def test_the_instructions_say_what_the_program_does_since_the_real_runs(tmp_path, capsys, monkeypatch):
    """Vuelta 6, segunda tanda: E1, E12, E13, E14, E15, E20 y E21, amarradas a lo que el programa hace."""
    director = read(DIRECTOR / "SKILL.md")
    part = section(director, "## Ruta a la medida\n", "## Bucle por fase")
    reference, resume = read(REFERENCE), read(RESUME)
    walk = section(reference, "## El recorrido, paso por paso", "## Las necesidades")
    stage = flat(section(reference, "## La etapa", "## Ruta detenida"))
    back = flat(section(reference, "## Retomar", "## Borrador olvidado"))
    other = flat(section(resume, "## Si `resume` dice «Ruta: a la medida»", "## En piloto automático"))
    ending = flat(section(reference, "## Al terminar o dejar la ruta"))

    def row(name):
        return next(line for line in walk.splitlines() if line.startswith(f"| `{name}`"))

    def resume_says(project):
        capsys.readouterr()
        assert run_cli(project, "resume") == 0
        return capsys.readouterr().out

    # E21 · el objetivo se guarda con las palabras de la persona, solo la parte que dice qué quiere lograr: lo dicen
    # el paso de la primera pregunta, la fila de la referencia y El Director, cuya sección no creció
    root = sub(tmp_path, "por-etapas")
    first = assisted.next_step(root, AGENTS_ROOT)["text"].splitlines()
    words = "guárdalo con sus palabras, solo la parte que dice qué quiere lograr"
    assert first[0].endswith("pregunta 1 de 10") and words in first[1]
    assert words in row("pregunta 1 de 10") and words in flat(part)
    for name, text in (("paso", "\n".join(first)), ("referencia", reference), ("director", part)):
        assert "propónselo" not in text and "ya es la respuesta a la primera pregunta" not in text, name
    assert len(part.strip().splitlines()) <= 42

    # E1 · por etapas, el «continuar» que vale es el que la persona escribe después de ver el resumen de la etapa
    accepted(root, NEUTRAL, necesitas="entender", alcance="parte")
    start(root)
    question, chosen = "¿Miro también las carpetas de respaldo?", "No: solo las que usa el sistema"
    assert run_cli(root, "decide", "add", "--agent", "encore-scout", "--question", question, "--chosen", chosen,
                   "--why", "las de respaldo no se usan") == 0
    assert close_scout(root)["step"] == "resumen"
    step = assisted.next_step(root, AGENTS_ROOT)
    assert step["text"].splitlines()[1].startswith(f"PARA TI: {assisted._SUMMARY_YOU}")
    closed = row("etapa N de M cerrada")
    same_turn = "Si la etapa se cerró en este mismo turno, no sigas: espera su «continuar»."
    assert same_turn in assisted._SUMMARY_YOU and same_turn in closed
    assert "escriba «continuar» después de ver este resumen: encorelab medida start" in assisted._SUMMARY_YOU
    assert "Solo «continuar» o «sigue», escritos después de ver ese resumen, empiezan la etapa siguiente" in closed
    assert "Un «continuar» escrito antes de ese resumen (el que empezó la etapa recién cerrada) no vale" in closed
    assert "`/encoreresume` y `/encorelab` tampoco cuentan como «continuar»: ver *Retomar*" in closed
    for gone in ("Si el mensaje que abrió esta conversación ya es", "en este turno pidió seguir", "no esperes otra vez",
                 "ese mensaje ya lo es"):
        assert gone not in reference and gone not in resume and gone not in step["text"], gone
    card = pasted(step["text"])[0]
    assert card.splitlines()[-1].endswith("Escribe «continuar» cuando quieras seguir.")

    # E15 · la pregunta y lo elegido de cada decisión llegan tal cual a la tarjeta de la etapa y al resumen final
    assert f"\n  · {question} → {chosen}" in card
    done = sub(tmp_path, "terminada")
    accepted(done, "saber si es seguro")
    start(done)
    assert run_cli(done, "decide", "add", "--agent", "encore-sereno", "--question", question, "--chosen", chosen,
                   "--why", "las de respaldo no se usan") == 0
    final = close(done, deliver(done, "encore-sereno", [SEGURIDAD], claims=True))["text"]
    assert f"\n  · El Sereno: {question} → {chosen}" in pasted(final)[0]
    assert ("Escribe la pregunta y lo elegido de cada decisión en palabras simples, como pide el encargo de la etapa: la "
            "persona las lee tal cual en la tarjeta y en el resumen final.") in stage

    # E20 · si una decisión no le calza: el comando de la referencia es el que dicta el paso, y el programa lo acepta
    cards = flat(section(reference, "**Si una decisión no le calza.**", "## Las necesidades"))
    listing, change = "encorelab decide list", 'encorelab decide review <id> --change "<lo que ella dijo>" --by human'
    assert listing in assisted._DECISIONS_YOU and change in assisted._DECISIONS_YOU
    assert assisted._DECISIONS_YOU in step["text"] and assisted._DECISIONS_YOU in final
    assert f"`{listing}`" in cards and f"`{change}`" in cards and "Solo si ella lo pide" in cards
    commands = next(a for a in build_parser()._actions if getattr(a, "choices", None) and "init" in a.choices)
    decide = commands.choices["decide"]
    assert {"--change", "--by"} <= {s for a in decide._actions for s in a.option_strings}
    monkeypatch.setenv("CLAUDECODE", "1")
    capsys.readouterr()
    assert run_cli(root, "decide", "list") == 0
    listed = capsys.readouterr().out
    assert "D-001" in listed and f"{question} → {chosen}" in listed
    assert "D-001" not in card and "D-001" not in pasted(final)[0]    # el código no sale en lo que ella lee
    assert run_cli(root, "decide", "review", "D-001", "--change", "sí, míralas también") == 2
    refused = capsys.readouterr()
    assert "no revisa sus propias decisiones" in refused.out + refused.err
    assert "tú no revisas las decisiones por ella" in cards
    assert run_cli(root, "decide", "review", "D-001", "--change", "sí, míralas también", "--by", "human") == 0
    answered = capsys.readouterr().out
    assert "D-001 cambiada por la persona" in answered and "el siguiente encore" in answered
    assert "«el siguiente encore»" in cards and "no rehace el trabajo de la etapa" in cards
    assert title_of(root) == ("resumen", "etapa 1 de 3 cerrada")      # anotar el cambio no mueve la ruta
    monkeypatch.delenv("CLAUDECODE")

    # E12 · una sola regla para retomar, con las mismas palabras en la referencia y en EncoreResume
    rule = (
        "Primero le cuentas dónde va, en hasta 5 líneas, con los alias y sin comandos ni rutas de archivo, y le "
        "muestras el bloque del paso pendiente (`encorelab medida next`), si trae uno.",
        "**Ruta por etapas, entre dos etapas** (el paso es `etapa N de M cerrada`). Esperas su «continuar». Solo "
        "«continuar» o «sigue», escritos después de ver ese resumen, empiezan la etapa siguiente: `/encoreresume` y "
        "`/encorelab` no cuentan como «continuar».",
        "**Ruta con todas las etapas seguidas.** Se lo cuentas y sigues, sin esperar.",
        "**Cualquier otro paso** (una pregunta, la propuesta, una etapa a medio hacer). Haces lo que dice ese paso.",
        "Si la conversación nueva empieza con «continuar» o «sigue», vale la misma regla, con una diferencia: entre "
        "dos etapas ese mensaje sí es su «continuar», porque ella vio el resumen cuando la etapa cerró. Dile en una "
        "línea qué etapa empieza y empiézala.",
        "**Trae la línea «Ruta a la medida: terminó…».** La ruta ya terminó. No preguntas el modo ni abres el ciclo, "
        "aunque `resume` diga «Falta saber cómo prefiere trabajar la persona»: eso es del ciclo completo y se hace "
        "cuando ella lo pida.",
        "**Esa línea dice «Falta decir si quedó bien».** `encorelab medida next` trae el resumen final y esa pregunta: "
        "va primero.",
        "**No lo dice.** Se la cuentas desde `<salida>/ruta-a-la-medida.md`, en hasta 5 líneas y sin comandos. No "
        "corras `encorelab medida next`: empezaría una ruta nueva. Si ella no dijo qué necesita ahora, pregúntaselo: "
        "otra ruta a su medida, o rehacer o renovar el sistema completo.")
    for words in rule:
        assert words in back and words in other, words
    assert ("**Una sola regla para retomar.** Vale cuando la persona vuelve con `/encoreresume`, o con `/encorelab` en "
            "una conversación nueva.") in back
    assert "Si escribió `/encoreresume`, «continuar» o «sigue»: `encorelab medida next`" not in other
    assert "y hasta que ella pida o prefiera el ciclo" in flat(director)
    assert "que la ruta termine o se deje no abre el ciclo" in flat(director)
    assert "hasta que termine, la deje o prefiera el ciclo" not in flat(director)
    # lo que esa regla da por cierto. Por etapas y entre dos etapas, `resume` dice «Ruta: a la medida» y la regla del modo
    said = resume_says(root)
    assert "Ruta: a la medida" in said and assisted.MODE_RULE["por-etapas"] in said
    assert "espera a que la persona diga «continuar»" in assisted.MODE_RULE["por-etapas"]
    # con todas las etapas seguidas el paso no espera a nadie
    in_a_row = sub(tmp_path, "seguidas")
    accepted(in_a_row, NEUTRAL, necesitas="entender", alcance="parte", modo="seguidas")
    close_scout(in_a_row)
    assert title_of(in_a_row) == ("empezar", "sigue la etapa 2 de 3")
    assert "no esperes su respuesta" in assisted.next_step(in_a_row, AGENTS_ROOT)["text"]
    # una ruta terminada y sin confirmar: la línea que la cuenta va antes de lo del ciclo, y `next` trae la pregunta
    said = resume_says(done)
    finished = next(line for line in said.splitlines() if line.startswith("Ruta a la medida: terminó"))
    asks_mode = "Falta saber cómo prefiere trabajar la persona"
    assert assisted._NOT_SAID == "Falta decir si quedó bien" and f" {assisted._NOT_SAID}. " in finished
    assert finished.endswith("El detalle: _encore_sdd/ruta-a-la-medida.md.") and "Ruta: a la medida" not in said
    assert said.index(finished) < said.index(assisted._FINISHED_YOU) < said.index(asks_mode)
    assert "El modo de trabajo y el Preflight son del ciclo completo" in assisted._FINISHED_YOU
    assert title_of(done) == ("confirmar", "ruta terminada, falta la confirmación")

    # E13 · al terminar: la respuesta final trae la despedida y nada más
    bye = assisted.do_answer(done, AGENTS_ROOT, "exito-final", "si", by="human", via="asistente")
    assert "RUTA A LA MEDIDA · ruta cerrada\n" in bye["text"] and f"PARA TI: {assisted._CLOSED_YOU}\n" in bye["text"]
    assert "termina el turno: no agregues comandos, rutas de archivo ni pasos tuyos" in assisted._CLOSED_YOU
    assert len(pasted(bye["text"])) == 1 and bye["next"] is None
    assert "responde con el paso `ruta cerrada`. Su bloque es la despedida: muéstraselo y nada más." in ending
    assert "Su bloque es la despedida: muéstraselo y termina el turno." in row("ruta cerrada")
    assert "**Nunca le das comandos de terminal ni rutas de archivo por tu cuenta.**" in ending
    # ya confirmada, `resume` la sigue contando (sin «falta decir») y `next` empezaría una ruta nueva
    said = resume_says(done)
    finished = next(line for line in said.splitlines() if line.startswith("Ruta a la medida: terminó"))
    assert " Se cumplió. " in finished and assisted._NOT_SAID not in said and asks_mode in said
    assert (done / "_encore_sdd" / "ruta-a-la-medida.md").is_file()
    again = assisted.next_step(done, AGENTS_ROOT)
    assert again["step"] == "pregunta" and "Esta pregunta empieza una ruta nueva" in again["text"]
    assert "devuelve la primera pregunta de una ruta nueva" in ending
    # por eso la regla 4 de El Director manda detenerse, también en piloto automático: ahí `resume` vuelve a mostrar la
    # orden del piloto, y justo antes dice que lo del ciclo vale solo cuando la persona lo pida
    assert "ni abres el ciclo, salvo que ella lo pida, aunque el proyecto esté en piloto automático." in flat(part)
    sm = StateMachine(done)
    sm.set_mode("piloto")
    sm.save()
    said = resume_says(done)
    assert "cuando la persona lo pida" in memory.CYCLE_LATER
    assert said.index(memory.CYCLE_LATER) < said.index(memory.AUTOPILOT_RULE)
    # dejarla no trae bloque, y después `next` también empezaría una ruta nueva
    left = sub(tmp_path, "dejada")
    accepted(left, "saber si es seguro")
    gone = assisted.do_leave(left, AGENTS_ROOT, "ya no la necesito", "human", "asistente")
    assert pasted(gone["text"]) == [] and "`encorelab medida leave` no trae bloque" in ending
    assert "Esta pregunta empieza una ruta nueva" in assisted.next_step(left, AGENTS_ROOT)["text"]
    # una ruta que terminó sin etapas repite su paso: la frase de antes decía que `next` abría siempre una ruta nueva
    assert "abriría una ruta nueva desde la primera pregunta" not in reference
    assert ("Después de una que terminó sin etapas (`te conviene una de las seis rutas` o `todavía no tengo una ruta`), "
            "repite ese mismo paso: la ruta nueva se abre con el comando de su `DESPUÉS`.") in ending
    # los cambios preparados los aplica quien mantiene el sistema; el permiso se lee al empezar la etapa que los hace
    apart, for_agent = assisted.N_CAMBIOS, assisted.PERMISSION_YOU[assisted.N_CAMBIOS]
    assert "eso lo hace quien mantiene tu sistema" in apart and "los aplica quien mantiene su sistema" in ending
    when = "antes de que empiece la etapa que hace los cambios"
    assert when in for_agent and "allowLegacyEdits en true en .encorelab/config.json" in for_agent
    assert f"pone `allowLegacyEdits` en `true` en `.encorelab/config.json` {when}" in stage
    assert "ella da el permiso antes de empezar una ruta nueva" in ending
    # y el ciclo completo empieza cuando ella escribe su comando: el modo no se pregunta por haber terminado la ruta
    assert assisted.slash_cycle() == "/encorelab (en Codex, $encorelab)"
    assert f"Para rehacer o renovar el sistema completo: {assisted.slash_cycle()}." in pasted(final)[0]
    assert "dile que empieza escribiendo `/encorelab` (en Codex, `$encorelab`)" in ending
    assert "La pregunta de cómo quiere trabajar no se hace todavía" in ending

    # E14 · «la ruta sale igual»: la salida nueva, su comando y quién elige
    same = sub(tmp_path, "igual")
    interview(same, "saber si es seguro")
    assisted.do_propose(same, AGENTS_ROOT)
    reason = "prefiero que además me expliques por qué pasó"
    redo(same, reason)
    answer_pending(same)
    assert title_of(same) == ("sin-cambio", "la ruta sale igual")
    step = assisted.next_step(same, AGENTS_ROOT)["text"]
    assert f"\n1. {assisted.SAME_OFFER}: «{reason}».\n" in pasted(step)[0] and "armarla con otro equipo" in pasted(step)[0]
    assert "\n  encorelab medida answer mismas si\n" in step and "No elijas por ella" in step
    unchanged = row("la ruta sale igual")
    for words in ("no recomiendes una salida ni redactes el objetivo por ella",
                  "Si la elige, `encorelab medida answer mismas si`, sin `--by human`",
                  "«con otro equipo»", "«Cambió respecto de la anterior…»",
                  "En `no queda ninguna etapa` esa salida no existe"):
        assert words in unchanged, words
    assert "otros agentes" not in unchanged and "otros agentes" not in step
    monkeypatch.setenv("CLAUDECODE", "1")                             # dentro de un asistente, y sin `--by human`
    assert medida(same, "answer", "mismas", "si") == 0
    monkeypatch.delenv("CLAUDECODE")
    assert title_of(same) == ("entendido", "esto entendí")
    proposed = assisted.do_propose(same, AGENTS_ROOT)
    assert proposed["stages"] == ["encore-sereno"]
    assert "\nCambió respecto de la anterior: las etapas son las mismas" in pasted(proposed["next"]["text"])[0]
    empty = sub(tmp_path, "sin-etapas")                               # sin etapas no hay «mismas etapas» que dejar
    interview(empty, NEUTRAL, necesitas="entender", alcance="parte")
    assisted.do_propose(empty, AGENTS_ROOT)
    redo(empty, "no quiero el reconocimiento")
    assisted.do_answer(empty, AGENTS_ROOT, "quitar", "encore-scout")
    answer_pending(empty)
    assert title_of(empty) == ("sin-cambio", "no queda ninguna etapa")
    assert "mismas" not in assisted.next_step(empty, AGENTS_ROOT)["text"]


# ------------------------------------------------------------------ C · documentación
def test_the_guides_list_what_the_tailored_route_can_build():
    rutas = can_table(read(REPO / "docs/RUTAS.md"))
    assert [(need, who) for need, who, _ in rutas] == list(assisted._ABOUT_CAN)
    assert {real for _, _, real in rutas} <= {"sí", "sin corrida real"}
    entry = entry_170(read(REPO / "CHANGELOG.md"))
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
    # cuándo se lee el permiso para aplicar cambios: las guías lo dicen como el programa. El aviso de la propuesta ya
    # no nombra el permiso ni su archivo: lo dice el paso, para el agente, y lo dice `encorelab rutas medida`
    when = "antes de que empiece la etapa que"
    assert set(assisted.PERMISSION_YOU) == {assisted.N_CAMBIOS, assisted.N_APLICA}
    for notice, for_agent in assisted.PERMISSION_YOU.items():
        assert when in for_agent and "allowLegacyEdits" in for_agent
        assert "allowLegacyEdits" not in notice and "config.json" not in notice
    assert assisted._WHEN_READ.startswith(when) and assisted._WHEN_READ in assisted.render_about()
    for name, part in (("docs/RUTAS.md", text), ("docs/MANUAL.md", read(REPO / "docs/MANUAL.md")), ("CHANGELOG.md", entry)):
        assert when in flat(part) and "antes de aceptar la propuesta" not in flat(part), name
    agentes = read(REPO / "docs/AGENTES.md")                          # los agentes a pedido ya no son «de ninguna etapa»
    assert "Ninguna etapa los usa" not in agentes and "ninguna etapa llama" not in agentes
    assert agentes.count("(RUTAS.md#la-ruta-a-la-medida)") >= 3


def test_the_security_example_in_the_guide_is_what_the_program_says(tmp_path):
    root = tmp_path / "proyecto"                                      # preparado para Claude Code, como en la guía:
    root.mkdir()                                                      # ahí el comando se escribe /encorelab medida
    put_file(root, "src/ventas.py", "def total(precios):\n    return sum(precios)\n")
    assert run_cli(root, "init", "--yes", "--primary", "claude") == 0
    text = read(REPO / "docs/RUTAS.md")
    example = section(text, "### Un ejemplo: «tengo código fuente y solo quiero revisar la seguridad»",
                      "### Lo que puede armar hoy")
    step = assisted.do_answer(root, AGENTS_ROOT, "objetivo", EXAMPLE)["next"]
    answers = {"tienes-aqui": "si", "alcance": "completo", "exito": "si", "explicacion": "simple"}
    asked = []
    while step["step"] == "pregunta":
        asked.append(step["question"]["id"])
        assert pasted(step["text"])[0].splitlines()[0] + "\n" in example, asked[-1]
        step = assisted.do_answer(root, AGENTS_ROOT, asked[-1], answers[asked[-1]])["next"]
    assert asked == list(answers) and "quedan a lo más cuatro preguntas" in example
    proposed = assisted.do_propose(root, AGENTS_ROOT)
    assert proposed["stages"] == ["encore-sereno"]
    blocks = [pasted(step["text"])[0], pasted(proposed["next"]["text"])[0]]
    for block in blocks:                                              # «Esto entendí» y la propuesta, línea por línea
        for line in filter(str.strip, block.splitlines()):
            assert f"\n> {line}\n" in example, line
    # la línea de lo deducido: el párrafo que la explica la nombra por sus primeras palabras
    deduced = next(line for line in blocks[0].splitlines() if "lo deduje" in line)
    assert deduced.startswith("No te pregunté esto") and "La línea «No te pregunté esto…»" in example
    assert f"`{SEGURIDAD}`" in example
    # el cierre: la pregunta con que termina el resumen final y la despedida, línea por línea
    assisted.do_accept(root, AGENTS_ROOT, by="human", via="asistente")
    start(root)
    final = pasted(close(root, deliver(root, "encore-sereno", [SEGURIDAD], claims=True))["text"])[0]
    assert final.splitlines()[0].startswith("Ruta a la medida terminada")
    assert f"\n> {final.splitlines()[-1]}\n" in example and final.splitlines()[-1].endswith("¿Se cumplió?")
    bye = assisted.do_answer(root, AGENTS_ROOT, "exito-final", "si", by="human", via="asistente")
    for line in filter(str.strip, pasted(bye["text"])[0].splitlines()):
        assert f"\n> {line}\n" in example, line
    quoted = [line[2:] for line in example.splitlines() if line.startswith("> ") and not line.startswith("> |")]
    said = "\n".join([step["text"], proposed["next"]["text"], final, bye["text"]])
    for line in quoted:                                               # y la guía no cita nada que el programa no diga
        assert line in said, line
    # si responde «en parte» o «no», el programa ofrece otra ruta con lo que faltó
    route = assisted.load(root)
    for met in ("en-parte", "no"):
        assert "te armo otra ruta con lo que faltó" in assisted.farewell_step(route, met)
    assert "te ofrece armar otra ruta con lo que faltó" in flat(example)


def test_the_guides_say_it_as_the_program_does_it(tmp_path, capsys, monkeypatch):
    """Vuelta 6: lo que los revisores encontraron en las guías, amarrado a lo que el programa hace."""
    rutas = section(read(REPO / "docs/RUTAS.md"), "## La ruta a la medida", "## Lo que ves en pantalla")
    limits = section(rutas, "### Límites de esta versión")
    manual, four = read(REPO / "docs/MANUAL.md"), read(REPO / "docs/EN-4-PASOS.md")
    entry = entry_170(read(REPO / "CHANGELOG.md"))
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
    in_a_row = sub(tmp_path, "todas-seguidas")                       # y con todas las etapas seguidas avanza sola
    accepted(in_a_row, NEUTRAL, necesitas="entender", alcance="parte", modo="seguidas")
    assert "continuar" not in pasted(close_scout(in_a_row)["text"])[0]
    option = section(four, "### Opción 3: algo puntual", "## Después: cambiar de modo y retomar")
    assert ("Si la ruta tiene más de una etapa, eliges cómo recorrerla. Por etapas: al cerrar cada una ves un resumen y "
            "sigues con «continuar». Todas seguidas: avanza sola hasta el final.") in flat(option)
    assert "Sirve cuando no quieres rehacer el sistema y necesitas una sola cosa" in option
    # la tabla de «Después» trae una sola fila para la ruta a la medida, y manda primero al asistente
    later = section(four, "## Después: cambiar de modo y retomar", "## Actualizar EncoreLab")
    after = [line for line in later.splitlines() if line.startswith("|") and "ruta a la medida" in line]
    assert len(after) == 1 and "| Pídeselo a tu asistente. En la terminal: " in after[0]
    for command in ("mode por-etapas", "mode seguidas", "leave"):
        assert f"`encorelab medida {command} --by human`" in after[0], command
    # el README no salta de «cinco caminos» a «séptima»
    readme = read(REPO / "README.es.md")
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
    # lo que EncoreLab prepara antes de una etapa se dice con las palabras de la propuesta, y se explica en las tres guías
    facts, scan = assisted.PREP_SAYS["facts"], assisted.PREP_SAYS["security"]
    sixth = section(manual, "## 6a. Ruta a la medida", "## 7. Comandos de terminal")
    for name, part in (("docs/RUTAS.md", rutas), ("docs/MANUAL.md", sixth), ("CHANGELOG.md", entry)):
        said = f"revisa tu sistema con un programa, sin IA: {facts} (el inventario) y {scan} (el escaneo)"
        assert said in flat(part), name
        assert "el inventario y el escaneo" not in flat(part).lower(), name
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


def test_the_guides_follow_the_program_since_the_real_runs(tmp_path, capsys, monkeypatch):
    """Vuelta 6, segunda tanda (D12): lo que las guías cuentan de la ruta, amarrado a lo que el programa hace hoy."""
    rutas = section(read(REPO / "docs/RUTAS.md"), "## La ruta a la medida", "## Lo que ves en pantalla")
    steps = flat(section(rutas, "## La ruta a la medida", "### Un ejemplo:"))
    again = flat(section(rutas, "### Aceptar, pedir otra o dejarla", "### Dos formas de recorrerla"))
    ways = flat(section(rutas, "### Dos formas de recorrerla", "### Retomar"))
    back = flat(section(rutas, "### Retomar", "### Qué queda guardado y dónde"))
    kept = section(rutas, "### Qué queda guardado y dónde", "### Límites de esta versión")
    limits = flat(section(rutas, "### Límites de esta versión"))
    manual = read(REPO / "docs/MANUAL.md")
    sixth = flat(section(manual, "## 6a. Ruta a la medida", "## 7. Comandos de terminal"))
    problems = section(manual, "## 9. Problemas frecuentes")
    entry = flat(entry_170(read(REPO / "CHANGELOG.md")))

    def says(project, *args):
        capsys.readouterr()
        assert run_cli(project, *args) == 0
        return capsys.readouterr().out

    def screen(project, opening):
        """La pantalla `encorelab medida`: ningún nombre de agente, y una sola línea final que dice qué falta o cómo
        seguir. Devuelve las líneas de las etapas."""
        lines = says(project, "medida").splitlines()
        assert "encore-" not in "\n".join(lines), lines
        last = [line for line in lines if line.startswith(("Falta ", "Para seguir: ", "Para armar otra: "))]
        assert last == [lines[-1]] and lines[-1].startswith(opening), lines
        return [line for line in lines if line.startswith("  ")]

    # la pantalla, a lo largo de una ruta de tres etapas y de una ya terminada
    root = sub(tmp_path, "por-etapas")
    interview(root, NEUTRAL, necesitas="entender", alcance="parte")
    assert screen(root, "Falta que ") == []
    assisted.do_propose(root, AGENTS_ROOT)
    assert screen(root, "Falta que ") == []
    assisted.do_accept(root, AGENTS_ROOT, by="human", via="asistente")
    assert screen(root, "Para seguir: ") == ["  ○ 1. El Sapo · pendiente", "  ○ 2. El Viejo · pendiente",
                                             "  ○ 3. El Sabueso · pendiente"]
    start(root)
    question, chosen = "¿Miro también las carpetas de respaldo?", "No: solo las que usa el sistema"
    assert run_cli(root, "decide", "add", "--agent", "encore-scout", "--question", question, "--chosen", chosen,
                   "--why", "las de respaldo no se usan") == 0
    card = pasted(close_scout(root)["text"])[0]
    assert screen(root, "Para seguir: ")[0] == "  ✓ 1. El Sapo · hecha"
    assert ("En la terminal, `encorelab medida` muestra en qué va: cada etapa con quien la hace, y una línea que dice "
            "qué falta o cómo seguir.") in back

    # retomar entre dos etapas: `/encorelab` muestra el resumen y espera; la etapa siguiente empieza con «continuar».
    # Es la regla de la referencia, y lo que el paso le dice al asistente
    assert "espera su «continuar»" in assisted._SUMMARY_YOU
    assert "`/encoreresume` y `/encorelab` no cuentan como «continuar»" in flat(read(REFERENCE))
    assert card.splitlines()[-1].endswith("Escribe «continuar» cuando quieras seguir.")
    assert ("Si la ruta va por etapas y quedó entre dos, `/encorelab` te muestra el resumen de la etapa cerrada y espera: "
            "la etapa siguiente empieza cuando escribes «continuar».") in back
    assert "En una ruta por etapas, entre dos etapas, `/encorelab` te muestra el resumen y espera tu «continuar»." in sixth
    assert "En una ruta por etapas, entre dos etapas, `/encorelab` muestra el resumen y espera tu «continuar»." in entry

    # lo que los agentes decidieron sin preguntar se ve en el resumen de cada etapa y en el resumen final
    assert "\nDecidió sin preguntarte:\n" in card and f"  · {question} → {chosen}" in card
    done = sub(tmp_path, "terminada")
    accepted(done, "saber si es seguro")
    start(done)
    assert run_cli(done, "decide", "add", "--agent", "encore-sereno", "--question", question, "--chosen", chosen,
                   "--why", "las de respaldo no se usan") == 0
    final = pasted(close(done, deliver(done, "encore-sereno", [SEGURIDAD], claims=True))["text"])[0]
    assert f"{question} → {chosen}" in final and "sin preguntarte" in final
    row = next(line for line in kept.splitlines() if line.startswith("| Lo que los agentes decidieron sin preguntarte |"))
    assert "Lo ves en el resumen de cada etapa y en el resumen final." in row
    assert "Si una decisión no te calza, díselo a tu asistente." in row
    assert "`_encore_sdd/memoria/decisiones-piloto.md`" in row
    assert (done / "_encore_sdd" / "memoria" / "decisiones-piloto.md").is_file()
    assert "ves el resumen de la ruta, con lo que los agentes decidieron sin preguntarte" in entry

    # el cierre: con la respuesta final la ruta queda cerrada
    assert screen(done, "Falta que ") == ["  ✓ 1. El Sereno · hecha"]
    bye = assisted.do_answer(done, AGENTS_ROOT, "exito-final", "si", by="human", via="asistente")
    assert "La ruta quedó cerrada." in pasted(bye["text"])[0]
    assert screen(done, "Para armar otra: ") == ["  ✓ 1. El Sereno · hecha"]
    assert "Con tu respuesta la ruta queda cerrada." in steps and "Con tu respuesta la ruta queda cerrada." in entry
    assert "Respondes sí, en parte o no. Con eso la ruta queda cerrada |" in sixth

    # `encorelab resume` también cuenta una ruta que ya terminó (A3): cuándo terminó, qué se pidió, si se cumplió y
    # dónde está el detalle, antes del mapa del ciclo
    said = says(done, "resume")
    told_line = next(line for line in said.splitlines() if line.startswith("Ruta a la medida: terminó el "))
    assert re.fullmatch(r"Ruta a la medida: terminó el \d{4}-\d{2}-\d{2}\. Pediste: «saber si es seguro»\. Se cumplió\. "
                        r"El detalle: _encore_sdd/ruta-a-la-medida\.md\.", told_line), told_line
    assert said.index(told_line) < said.index("/encoreforge")
    assert ("Cuando la ruta ya terminó, `encorelab resume` lo cuenta en una línea: cuándo terminó, qué pediste, si se "
            "cumplió y dónde está el detalle.") in back
    assert "En la terminal, `encorelab resume` dice en qué va y, cuando ya terminó, cómo terminó." in sixth
    assert ("Cuando la ruta ya terminó, `encorelab resume` lo cuenta en una línea, antes del mapa del ciclo, hasta que "
            "empieces un ciclo u otra ruta.") in entry
    # esa línea sale hasta que empiece un ciclo...
    sm = StateMachine(done)
    sm.state.update(phase="reconocimiento", completed=["preflight"])
    sm.save()
    assert "Ruta a la medida" not in says(done, "resume")
    # ...u otra ruta. Y si quedaron cambios preparados y sin aplicar, dice dónde están
    changes = sub(tmp_path, "con-cambios")
    folder = "_encore_refactor/ventas/transformations/OPP-001"
    accepted(changes, NEUTRAL, necesitas="ordenar", resultado="cambios")
    start(changes)
    close(changes, opportunities(changes))
    start(changes)
    put_file(changes, f"{folder}/transformation.md", "---\nstate: pending\n---\n\n# Cambio\n")
    put_file(changes, f"{folder}/CHG-002.diff", "--- a/src/ventas.py\n+++ b/src/ventas.py\n")
    assert close(changes, deliver(changes, "encore-restructure", [f"{folder}/transformation.md"]))["result"] == "preparado"
    said = says(changes, "resume").splitlines()
    at = next(n for n, line in enumerate(said) if line.startswith("Ruta a la medida: terminó el "))
    assert f" {assisted._NOT_SAID}. " in said[at]
    assert said[at + 1] == f"Quedaron cambios preparados y sin aplicar en {folder}/: CHG-002.diff."
    assert "Si quedaron cambios preparados y sin aplicar, dice dónde están." in back
    bye = assisted.do_answer(changes, AGENTS_ROOT, "exito-final", "en-parte", by="human", via="asistente")
    assert "Anotado: se cumplió en parte." in pasted(bye["text"])[0]
    assert " Se cumplió en parte. " in says(changes, "resume")
    assisted.do_answer(changes, AGENTS_ROOT, "objetivo", "saber si es seguro")
    said = says(changes, "resume")
    assert "Ruta a la medida: terminó" not in said and "a medio armar" in said
    assert "Esa línea sale hasta que empieces un ciclo u otra ruta." in back
    # los cambios preparados los aplica quien mantiene el sistema: lo dice el aviso de la propuesta y lo dicen los límites
    assert "eso lo hace quien mantiene tu sistema" in assisted.N_CAMBIOS
    assert "los revisa y los aplica quien mantiene el sistema" in limits

    # pedir otra (A1): cada propuesta que sigue a un rechazo trae una línea que dice qué cambió
    other = sub(tmp_path, "otra")
    interview(other, "quiero entender qué hace mi sistema", limites="nada")
    assisted.do_propose(other, AGENTS_ROOT)
    redo(other, "es mucho")
    answer_pending(other, quitar="encore-extract-soul")
    second = pasted(assisted.do_propose(other, AGENTS_ROOT)["next"]["text"])[0]
    assert sum(line.startswith("Cambió respecto de la anterior: ") for line in second.splitlines()) == 1
    assert "propone una ruta distinta, con una línea que dice qué cambió respecto de la anterior" in again
    assert "con una línea que dice qué cambió" in entry
    # si la ruta sale igual, no se vuelve a proponer sola: la persona elige entre tres salidas, y la primera la deja
    # con las mismas etapas
    same = sub(tmp_path, "igual")
    interview(same, "saber si es seguro")
    assisted.do_propose(same, AGENTS_ROOT)
    redo(same, "prefiero que además me expliques por qué pasó")
    answer_pending(same)
    with rejected(1, "esta propuesta es igual a la versión 1, que la persona rechazó"):
        assisted.do_propose(same, AGENTS_ROOT)
    block = pasted(assisted.next_step(same, AGENTS_ROOT)["text"])[0]
    assert [line[:2] for line in block.splitlines() if re.match(r"\d\. ", line)] == ["1.", "2.", "3."]
    told_words = "los agentes trabajan tomando en cuenta lo que pediste"
    assert told_words in assisted.SAME_OFFER and f"1. {assisted.SAME_OFFER}" in block
    assert f"Puedes dejarla con las mismas etapas: {told_words} al rechazarla." in again
    assert f"puedes dejarla con las mismas etapas: {told_words} al rechazarla." in entry
    assert "**Si la ruta sale igual.**" in again and "O puedes dejarla." in again
    assert "Sin que tú lo elijas, una propuesta rechazada no se vuelve a proponer igual." in again
    assert "Sin que tú lo elijas, una propuesta rechazada no se repite." in entry
    monkeypatch.setenv("CLAUDECODE", "1")
    assert medida(same, "answer", "mismas", "si") == 0                # lo elige ella: no pide `--by human`
    monkeypatch.delenv("CLAUDECODE")
    answer_pending(same)
    assert assisted.do_propose(same, AGENTS_ROOT)["stages"] == ["encore-sereno"]

    # una ruta detenida por un error de EncoreLab: el mensaje lo dice, y no es algo que la persona tenga que resolver
    for words in ("Fue un error de EncoreLab", "no es algo que tengas que resolver tú", "intentarlo de nuevo"):
        assert words in assisted._ERROR_WAYS, words
    assert "resolver lo que falta y seguir desde donde quedó, o dejar la ruta" in assisted._STOPPED_WAYS
    assert ("Si la detuvo un error de EncoreLab, el mensaje lo dice: no tienes que resolver nada, y puedes pedir que lo "
            "intente de nuevo.") in ways
    stopped = next(line for line in problems.splitlines() if line.startswith("| Una etapa de la ruta a la medida"))
    assert "Resuélvelo y escribe «continuar», o deja la ruta con `encorelab medida leave --by human`." in stopped
    assert ("Si dice que fue un error de EncoreLab, no tienes que resolver nada: pídele a tu asistente que lo intente de "
            "nuevo |") in stopped
    for part in (rutas, manual, entry):                               # las guías no citan el bloque de la etapa detenida
        assert "no pudo empezar:" not in part and "» falló" not in part

    # «Que funcione más rápido»: las guías lo dicen como `encorelab rutas medida`
    speed = next(line for line in assisted._ABOUT_LIMITS if "más rápido" in line)
    assert speed in says(root, "rutas", "medida") and "si el proyecto se puede ejecutar" in speed
    assert ("«Que funcione más rápido» mide la mejora solo si el proyecto se puede ejecutar; si no, la deja dicha, sin "
            "medir.") in entry
    assert ("La mide solo si el proyecto se puede ejecutar en esa carpeta. Si no, deja dicho cuánto espera mejorar, sin "
            "medirlo.") in limits
    if "declara" not in speed:                                        # con la frase nueva del programa: la del CHANGELOG
        assert speed in entry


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
    # con el archivo de ruta dañado, el cierre muestra la misma línea que `encorelab resume`, con el comando que lo
    # guarda aparte. Ni antes ni después de dañarlo dice que el proyecto «lleva» una ruta
    broken = tmp_path / "borrador"
    (broken / ".encorelab" / "assisted-route.json").write_text("{ roto", encoding="utf-8")
    capsys.readouterr()
    assert run_cli(broken, "resume") == 0
    line = next(line for line in capsys.readouterr().out.splitlines() if "dañado" in line)
    assert line == f"Ruta a la medida: {assisted.M_ROTA}" and line.endswith("encorelab medida leave --by human")
    assert run_cli(broken, "init", "--force", "--yes") == 0
    out = capsys.readouterr().out
    assert [shown.strip() for shown in out.splitlines() if "dañado" in shown] == [f"! {line}"]
    assert "Este proyecto lleva una ruta a la medida" not in out and "Tu ruta:" in out
    assert out.index(line) < out.index("Tu ruta:")                    # antes de la ruta del ciclo y del primer comando
    entry = entry_170(read(REPO / "CHANGELOG.md"))
    assert "Si el archivo de la ruta está dañado, lo dice con la misma línea que `encorelab resume`." in flat(entry)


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


def test_the_reference_says_how_to_add_the_database_asked_from_the_start(tmp_path, capsys):
    """Control final: quien pide de entrada la seguridad y también la base de datos no se queda sin la base de datos.
    El kernel guarda una sola necesidad y no deduce la segunda: la suma el asistente, y la referencia le dice cómo."""
    row = next(line for line in read(REFERENCE).splitlines() if line.startswith("| `esto entendí`, cuando pidió desde"))
    command = ("answer", "extras", "base-de-datos", "--deduced")
    assert f"`encorelab medida {' '.join(command)}`" in row and "es `seguridad`" in row
    root = sub(tmp_path, "con-base", db=True)
    interview(root, "revisar la seguridad y también la base de datos", necesitas="seguridad")
    step = assisted.next_step(root, AGENTS_ROOT)["text"]
    assert "· esto entendí" in step.splitlines()[0] and "base de datos».\n" in step     # solo en lo que ella pidió
    assert "además" not in step and "extras" not in step                 # el paso no lo ofrece: por eso va en la referencia
    assert medida(root, *command) == 0
    # la ruta pasa a tener dos etapas: antes de «Esto entendí» viene la pregunta de cómo recorrerla, que es de ella
    assert assisted.pending_question(assisted.load(root))["id"] == "modo" and "la pregunta de cómo recorrerla" in row
    answer_pending(root)
    understood = assisted.understood_text(assisted.load(root))
    assert "y además la base de datos" in understood and "lo deduje de lo que dijiste" in understood
    assert "además se revisa la base de datos" in row and "que lo dedujiste" in row
    assert assisted.do_propose(root, AGENTS_ROOT)["stages"] == ["encore-dba", "encore-sereno"]
    # sin una base de datos detectada el programa no acepta el valor, y la referencia dice qué hacer
    bare = sub(tmp_path, "sin-base")
    interview(bare, "revisar la seguridad y también la base de datos", necesitas="seguridad")
    capsys.readouterr()
    assert medida(bare, *command) == 2 and "no es una respuesta de «extras»" in capsys.readouterr().err
    assert "Si el programa responde que ese valor no vale, es que no detectó una base de datos" in row
    assert assisted.do_propose(bare, AGENTS_ROOT)["stages"] == ["encore-sereno"]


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
