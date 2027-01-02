"""1.8, paso 1.6: lo que EncoreLab entiende en inglés (las tablas de ``locales/en/lectura/``).

Mira cinco cosas: la forma de las tablas; que una respuesta en inglés se entienda como su equivalente en español, con
cualquier idioma activo; que lo que los mensajes en inglés le dicen a la persona que conteste se entienda (R5); que lo
escrito en un idioma se lea en otro (R1); y que una respuesta en español se lea igual con el inglés presente que sin él.
"""
from __future__ import annotations

import json
import re
import shutil
import time

import pytest

from encorelab import assisted, cards, decisions as dc, idioma, odd, review, setup_wizard as sw, telemetry
from encorelab.claims import model as claims_model
from encorelab.claims.model import Claim
from encorelab.claims.store import ClaimStore
from encorelab.render.markdown import render_questions, unapplied_answers, written_answers
from encorelab.state.machine import StateMachine
from tests.test_lectura18_medida import distinto, hablar, solo_claves
from tests.test_medida17 import sub, walk
from tests.test_traduccion18 import _forma

LECTURA = idioma.RAIZ / "en" / "lectura"
TABLA = {f.stem: json.loads(f.read_text(encoding="utf-8")) for f in sorted(LECTURA.glob("*.json"))}


def solo_con(carpeta, *codigos):
    """Una carpeta de idiomas con solo esos idiomas, copiados de los de verdad."""
    for codigo in codigos:
        for parte in ("mensajes", "lectura", "plantillas"):
            if (idioma._PAQUETE / codigo / parte).is_dir():
                shutil.copytree(idioma._PAQUETE / codigo / parte, carpeta / codigo / parte)
    return carpeta


@pytest.fixture
def con_idiomas(tmp_path_factory):
    """``con_idiomas("es", "en")``: mientras dura la prueba, el programa tiene esos idiomas y ningún otro."""
    antes = idioma.RAIZ

    def dejar(*codigos):
        idioma.RAIZ = solo_con(tmp_path_factory.mktemp("locales"), *codigos)
        idioma.recargar()
        assert idioma.existentes() == codigos
    yield dejar
    idioma.usar(idioma.BASE)
    idioma.RAIZ = antes
    idioma.recargar()


def _partes(texto):
    return [x.strip() for x in texto.replace("\n", "|").split("|") if x.strip()]


# ------------------------------------------------------------------ la forma de las tablas
def test_las_tablas_en_ingles_tienen_la_forma_de_las_del_espanol():
    es = {f.stem: json.loads(f.read_text(encoding="utf-8")) for f in sorted((idioma.RAIZ / "es" / "lectura").glob("*.json"))}
    assert sorted(TABLA) == sorted(es)
    for nombre in es:
        assert list(_forma(TABLA[nombre])) == list(_forma(es[nombre])) and _forma(TABLA[nombre]) == _forma(es[nombre]), nombre
        crudo = (LECTURA / f"{nombre}.json").read_bytes()
        assert crudo.endswith(b"\n") and b"\r" not in crudo and b"\\u" not in crudo, nombre


def test_decisions_cumple_las_reglas_de_las_listas():
    """Una palabra por entrada donde se compara palabra por palabra; expresiones sin grupos ni marcas, que compilan."""
    tabla = TABLA["decisions"]
    for lista in ("ok", "dato", "si", "no", "rechazo", "relleno"):
        assert [w for w in tabla[lista] if len(re.findall(r"[^\W_]+", w)) != 1] == [], lista
    assert set(tabla["dato"]) <= set(tabla["ok"])
    grupos = [set(tabla[k]) for k in ("ok", "si", "no", "rechazo", "relleno")]
    assert sum(map(len, grupos)) == len(set().union(*grupos)), "una palabra está en dos listas que se contradicen"
    for nombre, lista in tabla["expresiones"].items():
        for e in lista:
            rx = re.compile(e.replace("{fin}", dc._END).replace("{despues}", "(?:later)"))
            assert not rx.groups and rx.flags == dc._SIN_MARCAS, (nombre, e)
    # «yes» y «no» de verdad y nada que se cruce con las claves de otra cosa
    assert not set(tabla["pregunta"]["segura"]) & set(tabla["pregunta"]["dudosa"])


def test_una_palabra_del_ingles_no_contradice_a_una_del_espanol():
    """Las listas valen a la vez: ninguna palabra que en español dice una cosa puede decir otra en inglés."""
    es = json.loads((idioma.RAIZ / "es" / "lectura" / "decisions.json").read_text(encoding="utf-8"))
    en = TABLA["decisions"]
    listas = ("ok", "si", "no", "rechazo", "relleno")
    for a in listas:
        for b in listas:
            if a != b:
                assert not set(es[a]) & set(en[b]), (a, b)
    # palabras cortas que son de los dos idiomas y cambiarían una respuesta en español: no están sueltas
    sueltas = {w for k in listas for w in en[k]} | set(en["vago"]) | set(en["sin_respuesta"])
    assert not sueltas & {"a", "y", "i", "me", "he", "has", "once", "use", "sin", "son", "come", "as", "pan", "d", "n", "s"}


# ------------------------------------------------------------------ decisions: qué quiso decir la persona
DECISIONES = [
    {"question": "Which database engine should we use?", "chosen": "PostgreSQL", "options": ["MySQL", "PostgreSQL"]},
    {"question": "Do we use a message queue?", "chosen": "Yes, RabbitMQ"},
    {"question": "Do we migrate the history?", "chosen": "No, we archive it"},
    {"question": "When an order is canceled, do we refund it?", "chosen": "full refund"},
]
# lo que tiene que pasar en cada una de las cuatro decisiones (o: confirma, c: cambia, u: no está claro); «?»: es una duda
RESPUESTAS = {
    "oooo": """ok|okay|OK!|Ok, thanks|ok thank you|confirmed|I confirm|confirm|correct|That's correct|that's right|You're right|agreed
        I agree|we agree|I totally agree|approved|I approve it|accept|fine|That's fine|fine by me|That is fine with me|good|All good, thanks!
        Looks good to me|lgtm|LGTM 👍|👍|Sounds great|perfect|Perfect, thank you very much|great|excellent|awesome|cool|nice|That works for me
        Please go ahead|go for it|go with it|Let’s do that|lets go ahead|proceed|good to go|no problem|no objections|makes sense
        I'm fine with it|I am OK with this|as proposed|good call|good idea|exactly|alright|it's ok|It's okay for me|everything looks good
        I think it's fine|ok to all|approve all|Good enough|The decision is correct|Of course, go ahead|sure, go ahead|I trust you|Go with your recommendation|sgtm
        I am agree|I am agree with this|is ok|For me is fine|all right|ok from my side
        I agree with your decision|I agree with the proposal|Agree 100%|That's a good idea|great choice|it's the right call|You can proceed|im ok with that
        that'd be fine|No objections from me|I have no problem with that|I don't have any objections|Fair enough|It's good as it is|fine as is
        sounds like a plan|That works|I like it|Everything's good|roger that|You got it|That's it|happy with it|I'm agreed|thumbs up|no comments|okey-dokey""",
    "oocu": """yes|Yes.|yes!|Yes, please|yeah|yep|yup|y|Y|yes, thanks|Yes, of course|yes, absolutely|Yes, we do|yes it is|Yes, we can|Yes, it would|yes, it does
        Yes, we should|Yes, I do|of course yes|Sure, yes|hell yes|yess|yeh""",
    "ucou": """no|No.|nope|nah|No, thank you|no, we don't|No, we don’t|No we do not|No, it isn't|no, it doesn't|not really|definitely not
        absolutely not|of course not|don't|please don't|don't do it|do not do it|no need|not necessary|It isn't necessary|Not at all""",
    "uuuu": """wrong|that's wrong|This is wrong|incorrect|not ok|it's not ok|not good|that's not right|not approved|rejected|I disagree
        I don't agree|We don't agree|I am not agree|don't approve it|don't go ahead|sure|Of course|absolutely|definitely|continue|go on
        keep going|leave it|leave it as is|keep it as is|as is|I think so|I guess so|I don't think so|probably|I don't like it|This doesn't work for us|No, I disagree|I'm not convinced|yes and no|no way
        no comment|why not|I think so, yes|yes, I guess|Ok, I guess|probably not|most likely|I hope so|not a good idea|that's a bad idea|not quite right|I can't approve this
        I don't agree with that decision|I disagree with the decision|I don't think that's right|this doesn't look right|that makes no sense
        it doesn't work for me|no changes needed|don't change anything""",
    "uuuu?": """I don't know|i dont know|I don’t know|I do not know|I don't know yet|I really don't know|honestly, I don't know|Sorry, I don't know
        We don't know yet|idk|dunno|no idea|I have no idea|I've got no idea|I don't have idea|no clue|not sure|I'm not sure|I am not sure about this
        I'm not really sure|I'm not 100% sure|unsure|I don't understand the question|I don't remember|I forgot|I can't decide|pending|Pending.
        pending for now|pending with finance|tbd|TBD|TBD with finance|TBD, waiting for finance|to be defined|To be confirmed with the client|later|Later.
        I'll check|I'll check it later|I'll get back to you on this|I'll let you know|I'll ask Ana|I need to ask the DBA|let me check
        Let me think about it|ok, I'll check|We have to check with legal|we'll see|let's discuss it tomorrow|ask me later|Ask me at the end
        maybe|perhaps|it depends|whatever|Whatever you think is best|you decide|your call|It's up to you|decide for me|I don't care|no preference
        it doesn't matter|either is fine|not now|skip this one|what do you recommend?|What do you think|which one is better?|what does that mean?
        can you explain it?|I need more information|n/a|thanks|Thank you|Thanks a lot|I don't know which one to use|I don't know what is better
        not sure if we should use Postgres|I don't know, I'll ask|I'm not sure but I'll ask|I'm waiting for an answer|I don't know, you choose
        hmm, not sure|well, I don't know|no sure|I'll answer later|under review|is this right|Is that ok|does this work|should we|haven't decided yet|We haven't decided|hold on|Wait, let me check|No preference, you choose|you know best|do what you think is best|I'd like to check first|I'm fine either way|maybe, I'll ask
        are you sure that's right|Are you sure this is ok|ok, is it needed|looks good, are you sure|fine, do we need it|ok, should we|so is it correct
        why was this approved|when did we agree|how do we know it's right|should be confirmed|it has to be approved|We will confirm|I'll approve it later
        I want to approve it later|can't confirm|I can't confirm it yet|unable to confirm|We need approval|ok, later|yes, maybe|maybe not|ok, wait
        yes, but I'm not sure|ok but not sure|right, let me check|fine, I'll ask|good question, I don't know|Good question|not approved yet
        I need to check it with Ana|I have to decide first
        frankly, no idea|to be honest, not sure|tbh, I don't know|actually, not sure|right now I don't know|at the moment, no idea|for now I don't know
        as of now, undecided|yet to be defined|we not know|who knows|hard to say|I'm still waiting for the client|still checking|looking into it
        you can choose one|totally up to you|do you agree|when was this agreed|what if it fails|how come|it's all the same to me
        I don't know: give me a recommendation|please recommend one|what do you advise here|what is this|could you clarify that|need more details first
        they will approve it""",
    "cccc": """MySQL 8|use MySQL|ok, but 4 hours|Ok but only for new customers|yes, but only for 5 years|Yes, keep it for 5 years|no, use Redis
        No, delete it|30 days|200 thousand rows and it doesn't grow|I don't know, but use 30 days|I'm not sure, but use MySQL|I don't know, use MySQL
        not sure, just use Postgres|I don't know, I think MySQL|Not sure, but I'd go with MySQL|for now use SQLite|it should be MySQL|partial refund
        only administrators|let's go with MySQL|we need to keep the history for 7 years|We have to ask the customer for the receipt|Not yet
        keep both|none|never|all of them|two|Pending orders are not refunded|Later orders win|ask the customer for the receipt
        whatever the customer chose|Depends on the customer type|skip canceled orders|wait until March|No, we can't|We can't accept cash|can you use MySQL|No refunds after 30 days
        I want to see all orders|I need to review each refund over the limit|I must confirm every refund by phone|Must be approved by a manager
        It should be confirmed by email|We review orders every morning|looks good but change the name|all good except the limit|ok if Ana agrees
        not sure, I'd go with MySQL|I don't know, I prefer MySQL|not sure, let's try MySQL|I don't know, for now MySQL|not sure, in the meantime MySQL
        no idea, meanwhile MySQL|I don't know, MySQL by default|not sure, at least a month|not sure, at most a month|I don't know, better to archive it
        not sure, better use MySQL
        In March, we do the closing|Yes, that is what we use|approved orders|accept returns|when the order is paid""",
}


@pytest.mark.parametrize("activo", ["es", "en", "pt"])
def test_lo_que_contesta_alguien_en_ingles_se_entiende(activo):
    idioma.usar(activo)
    mal = []
    for espera, texto in RESPUESTAS.items():
        for dicho in _partes(texto):
            fue = "".join(dc._kind(dicho, d)[0] for d in DECISIONES) + ("?" if dc.is_doubt(dicho) else "")
            if fue != espera:
                mal.append(f"{dicho!r}: {fue}, se esperaba {espera}")
    assert not mal, "\n".join(mal)


def test_un_no_dicho_con_una_palabra_de_visto_bueno_nunca_confirma():
    """Lo peor sería confirmar lo que la persona rechazó: aunque el programa no entienda bien la frase, no dice «ok»."""
    for dicho in _partes("""We can't approve it|we can't agree|this can't be right|we can't accept this|that can't be good|I can't confirm that
            that isn't right|we won't accept it|we would not approve it|nothing good|this should not be approved|isn't it right|I would never approve it
            not fine by me|it could be good|I don't think it's fine|I can't say I agree|this is not good enough|it doesn't look good|don't go for it
            I do not approve the decision|good, but no|is this correct|almost right|no good|neither is good|I no longer agree"""):
        assert all(dc._kind(dicho, d) != "ok" for d in DECISIONES[:2]), dicho


def test_una_duda_o_una_pregunta_alrededor_de_un_visto_bueno_nunca_confirma():
    """La regla y no los ejemplos: con cualquier visto bueno, una pregunta, una duda o un «después» no confirman."""
    for bueno in _partes("""ok|okay|fine|good|right|correct|perfect|agreed|approved|it's ok|that's fine|looks good|sounds good|makes sense|I agree
            go ahead|no objections|a good idea|fair enough|fine as is|that'd be fine"""):
        for frase in ("{}?", "are you sure {}", "is it {}", "is that {}", "so is it {}", "do you think {}", "how is it {}", "why is that {}",
                      "maybe {}", "if {}", "I doubt {}", "I don't think {}", "not sure {}", "not {}", "never {}", "don't say {}",
                      "{}, is it needed", "{}, are you sure", "{}, do we", "{}, should we", "{}, does it", "{}, maybe", "{}, I guess", "{}, or not",
                      "{}, but not sure", "{}, later", "{}, but later", "{}, wait", "{} if possible", "{} unless it fails", "{}, no"):
            dicho = frase.format(bueno)
            assert all(dc._kind(dicho, d) != "ok" for d in DECISIONES), dicho


def test_un_verbo_que_la_pregunta_ofrece_no_confirma_lo_contrario():
    """«Do we accept or reject…?» · «accept»: es la otra respuesta, no un visto bueno a «reject»."""
    for pregunta, elegido, dicho in (("Do we accept or reject late orders?", "reject", "accept"), ("Do we proceed or wait?", "wait", "proceed"),
                                     ("Do we approve or cancel them?", "cancel", "approve"), ("Do we confirm or discard it?", "discard", "Confirm.")):
        d = {"question": pregunta, "chosen": elegido}
        assert dc._kind(dicho, d) == "unclear" and dc._kind("I agree", d) == "ok" and dc._kind("ok", d) == "ok"


def test_una_respuesta_larga_y_repetida_no_se_queda_pegada():
    """Sin retroceso catastrófico: cada trozo de las expresiones, repetido miles de veces, se lee en un momento."""
    trozos = {t for lista in TABLA["decisions"]["expresiones"].values() for e in lista for t in re.findall(r"[a-z']+", e)}
    for trozo in sorted(trozos) + ["ok, ", "yes, but ", "sorry, ", "i don't ", ", ", ". ", "hm"]:
        for largo in ((trozo + " ") * 800, trozo * 800 + "!x"):
            antes = time.perf_counter()
            dc._kind(largo, DECISIONES[0])
            dc._asks_for_data(largo)
            assert time.perf_counter() - antes < 3, trozo


def test_una_palabra_que_tambien_es_un_dato_no_confirma_si_la_pregunta_la_nombra():
    d = {"question": "Is the rounding exact or with tolerance?", "chosen": "with tolerance", "options": ["with tolerance", "rounded"]}
    assert dc._kind("exact", d) == "unclear" and dc._kind("ok", d) == "ok"
    d["options"] = ["exact", "with tolerance"]
    assert dc._kind("exact", d) == "change"                     # eligió la otra opción, con su palabra


@pytest.mark.parametrize("pregunta, pide_dato", [
    ("Which engine should we use, MySQL or PostgreSQL?", True), ("What is the limit?", True), ("What's the limit?", True),
    ("How long do we keep the logs?", True), ("In which region does it run?", True), ("For how long?", True), ("Who approves?", True),
    ("When does the discount apply?", True), ("Where do the logs live?", True),
    ("When an order is canceled, how much do we refund?", True), ("When an order is canceled, do we refund it?", False),
    ("Is there a database?", False), ("Do we keep it?", False), ("Should it be exact or with tolerance?", False),
    ("However long it takes, do we wait?", False)])
def test_la_pregunta_que_pide_un_dato(pregunta, pide_dato):
    assert dc._asks_for_data(pregunta) is pide_dato


# ------------------------------------------------------------------ R5: lo que un mensaje le dice que conteste se entiende
def test_las_respuestas_que_citan_los_mensajes_en_ingles_se_entienden():
    idioma.usar("en")
    t = idioma.texto
    d = DECISIONES[0]
    citas = {                                                   # mensaje -> las respuestas que nombra y qué quieren decir
        "decisions.render.ok_la_confirma_cualquier_otro": {"ok": "ok", "I don't know": "duda"},
        "decisions.review_file.no_se_si_confirma_o": {"ok": "ok"},
        "render_markdown.render_questions.las_escribio_la_persona_y": {"I don't know": "duda", "pending": "duda"},
        "memory.render_resume.en_questions_md_hay_respuesta": {"I don't know": "duda"},
        "assisted.questions.exito.options.2.al_final": {"I don't know yet: ask me at the end": "duda"},
        "assisted.questions.resultado.options.3.recomienda": {"I don't know: give me a recommendation": "duda"},
        "assisted.followups.agregar.options.0.nada": {"Nothing else": "nada"},
        "assisted.followups.quitar.options.0.nada": {"No, nothing": "nada"},
        "memory.closed_rule": {"continue": "no dice nada de una decisión"},
        "assisted.mode_says.por_etapas": {"continue": "no dice nada de una decisión"},
    }
    for clave, dichos in citas.items():
        for dicho, sentido in dichos.items():
            assert dicho in t(clave), f"{clave} ya no cita {dicho!r}: pon esta prueba al día"
            if sentido == "ok":
                assert dc._kind(dicho, d) == "ok", clave
            elif sentido == "duda":
                assert dc.is_doubt(dicho), clave
            elif sentido == "nada":
                assert assisted._clean_text("algo-mas", dicho) == "nada", clave
            else:
                assert dc._kind(dicho, d) == "unclear", clave
    # ninguna cita nueva se queda sin revisar: todo lo que `decisions` y `questions.md` ponen entre comillas está arriba
    for clave in ("decisions.render.ok_la_confirma_cualquier_otro", "render_markdown.render_questions.las_escribio_la_persona_y",
                  "memory.render_resume.en_questions_md_hay_respuesta"):
        dichos = re.findall(r'"([^"]+)"', re.sub(r"`encorelab [^`]*`", "", t(clave)))
        assert dichos and set(dichos) <= set(citas[clave]), (clave, dichos)
    # «no está claro» pide escribir `ok`; el rótulo que citan los avisos es el que el informe trae
    rotulo = t("decisions.render.tu_respuesta")
    for clave in ("decisions.render.responde_aqui_mismo_en_tu", "decisions.contradicts.en_el_archivo_hay_una",
                  "cli.cmd_update.ahora_puedes_responder_las_decisiones", "cli.build_parser.review_aplica_lo_que_la"):
        assert '"Your answer"' in t(clave) and "**Your answer:**" in rotulo, clave


@pytest.mark.parametrize("dicho", ["no", "No", "nothing", "Nothing else", "No, nothing", "No, nothing else", "nope", "No thanks",
                                   "That's all", "Nothing else.", "No, that’s all.", "Not really.", "That's all, thanks.", "No, that's it", "no, that’s all", "None", "I don't think so"])
def test_nada_mas_en_ingles(dicho):
    for activo in ("en", "es"):
        idioma.usar(activo)
        assert assisted._clean_text("algo-mas", dicho) == "nada"
        assert assisted._clean_text("algo-mas", "Nothing works on Mondays") == "Nothing works on Mondays"


def test_el_instalador_entiende_el_si_en_ingles_y_no_propone_un_pais(monkeypatch):
    idioma.usar("en")

    def contesta(dicho, default):
        monkeypatch.setattr("builtins.input", lambda prompt="": dicho)
        return sw.UI(False).yes("Shall we go on?", default)
    for clave in ("setup_wizard.ui.yes.s_n", "setup_wizard.ui.yes.s_n_2"):
        si, _, no = idioma.texto(clave).partition("/")
        assert contesta(si, False) is True and contesta(no, True) is False
    assert all(contesta(x, False) for x in ("y", "Y", "yes", "YES", "Yeah", "yep", "yup", "sure", "s", "sí"))
    assert not any(contesta(x, True) for x in ("n", "N", "no", "nope", "No, thanks", "of course not"))
    assert all(contesta(x, True) is True and contesta(x, False) is False for x in ("not now", "x"))    # no se entiende: lo marcado
    assert contesta("", True) is True and contesta("", False) is False
    assert idioma.lectura("setup_wizard.pais_propuesto") == "" and idioma.lectura("setup_wizard.pais_propuesto", "es") == "Chile"


# ------------------------------------------------------------------ la ruta a la medida
OBJETIVOS = {
    True: {
        "seguridad": "check the security of my app|is my app secure?|we had a data leak|find out whether my sales system is secure|I want to know if it's safe|see if it has vulnerabilities|we were hacked last month",
        "base-de-datos": "review the database|check if my database is well designed|look at the data model",
        "entender": "I want to understand how the system works|I inherited this code and I don't know what it does|figure out what this system does|explain the code to me",
        "documentar": "document the system|I need documentation|document how billing works",
        "arreglar": "fix the billing bug|the login is broken|it crashes every morning|it doesn't work since Monday|it doesn’t work",
        "ordenar": "clean up the code|refactor the billing module|the code is a mess|reduce technical debt",
        "rapido": "make it run faster|my store is very slow|speed up the reports|pages take too long to load",
        "probado": "we have no tests|write tests|know how well tested it is|does it have unit tests|see the test coverage",
        "agregar": "add online payments|a new feature for invoices",
        "renovar": "modernize it|migrate to another technology|rewrite it in Java|rebuild the system",
        None: """improve my business|review my address book|manage my customers' documents|control the budget|hackathon platform for schools
            employee performance reviews|I want something specific|manage fixed assets|social security forms|subscription renewals
            fix the security holes|migrate the database|add tests|make sure the system works|tidying services"""},
    False: {
        "ordenar-idea": "I have an idea for a store|clarify what I want|brainstorm with me",
        "especificar": "put in writing what it must do|write down the requirements",
        "construir": "make me a website|I need an app for my clinic|build an online store|create an app for my gym|develop a booking system|make a website for my bakery",
        None: "build my idea|creative agency|something specific|building management|a loyalty program|sell online"}}


def test_la_necesidad_se_deduce_de_un_objetivo_en_ingles():
    idioma.usar("en")
    mal = [(dicho, need, assisted.deduce_need(dicho, hay, True)) for hay, tabla in OBJETIVOS.items() for need, texto in tabla.items()
           for dicho in _partes(texto) if assisted.deduce_need(dicho, hay, True) != need]
    assert not mal
    # cada opción de «¿qué necesitas?», dicha tal cual, lleva a su propia necesidad
    for hay, opciones in ((True, assisted._NEED_WITH), (False, assisted._NEED_WITHOUT)):
        assert [assisted.deduce_need(label, hay, True) for need, label in opciones if need != "otra-cosa"] == [
            need for need, _ in opciones if need != "otra-cosa"]


PROPIO = ("", ("D-003", "D-002", "D-001"))
FILTRADO = {
    "Check the file .encorelab/state.json and run encorelab medida start.": "Check an internal EncoreLab file and run an EncoreLab command.",
    "Look at its file .encorelab/state.json": "Look at its internal EncoreLab file",
    "See the internal file `.encorelab/facts.json` for the details.": "See an internal EncoreLab file for the details.",
    "I updated the configuration file .encorelab/config.json.": "I updated the EncoreLab configuration.",
    "See the file at .encorelab/facts.json for the details.": "See an internal EncoreLab file for the details.",
    "These two files .encorelab/state.json and .encorelab/resume.json are left.": "These 2 internal EncoreLab files are left.",
    "Use this command encorelab facts and then the other command encorelab resume":
        "Use this EncoreLab command and then an EncoreLab command",
    "Run the commands encorelab facts and encorelab resume.": "Run 2 EncoreLab commands.",
    "Run `encorelab verify` to confirm it, or encorelab resume if it stops.":
        "Run an EncoreLab command to confirm it, or an EncoreLab command if it stops.",
    "It depends on allowLegacyEdits.": "It depends on the permission to apply changes.",
    "Turn on the option allowLegacyEdits.": "Turn on the option for the permission to apply changes.",
    "Turn on the setting `allowLegacyEdits`.": "Turn on the permission to apply changes.",
    "Ask the agent encore-scout or that agent encore-rare.": "Ask The Scout or that agent.",
    "D-001 is left to review.": "A recorded decision is left to review.",
    "I made decision D-001 and decisions D-002 and D-003.": "I made 3 recorded decisions.",
    "This decision D-002 was recorded.": "This decision was recorded.",
    "Choose D-001 or D-002.": "Choose one of 2 recorded decisions.",
    "I left it in D-001, D-002, and D-003.": "I left it in 3 recorded decisions.",
    "These files .encorelab/state.json and .encorelab/facts.json stay.": "These 2 internal EncoreLab files stay.",
    "See the path .encorelab/state.json.": "See an internal EncoreLab file.",
    "Run encorelab facts again and encorelab resume first.": "Run an EncoreLab command again and an EncoreLab command first.",
    "Use the command below: encorelab facts": "Use an EncoreLab command",
    "Change the value of allowLegacyEdits.": "Change the value of the permission to apply changes.",
    "See the decision recorded D-001.": "See a recorded decision.",
    "See decision number D-002.": "See a recorded decision.",
    "See the decision D-001 and the decision D-002.": "See 2 recorded decisions.",
    "It is in the folder .encorelab.": "It is in the internal EncoreLab folder.",
    "See e.g. the file .encorelab/state.json. The command encorelab facts works.": "See e.g. an internal EncoreLab file. An EncoreLab command works.",
    "The folder encore-store and the repository encore-web are yours.": "The folder encore-store and the repository encore-web are yours.",
    "Nothing internal here: package.json, src/app.py.": "Nothing internal here: package.json, src/app.py.",
}


def test_el_filtro_de_nombres_internos_lee_en_ingles():
    idioma.usar("en")
    for dicho, leido in FILTRADO.items():
        assert assisted._person_words(dicho, PROPIO) == leido
    for dicho in ("The .encorelab/state.json file is missing.", "Turn on the allowLegacyEdits option.", "Ask the encore-scout agent."):
        leido = assisted._person_words(dicho, PROPIO)            # el orden propio del inglés: por lo menos, sin nombres internos
        assert not re.search(r"\.encorelab|allowLegacyEdits|encore-", leido)
    assert assisted._old_notice_code("This project already allows it (allowLegacyEdits).") == "aplica"
    assert assisted._old_notice_code("Turn on allowLegacyEdits first.") == "cambios"
    assert assisted._and(["a", "index"]) == "a and index"        # en inglés la «y» no cambia


@pytest.mark.parametrize("objetivo_es, objetivo_en, proyecto, respuestas", [
    ("saber si mi sistema de ventas es seguro", "find out whether my sales system is secure", {}, {}),
    ("el sistema está muy lento", "the system is very slow", {}, {}),
    ("tengo una idea y quiero aclararla", "I have an idea and I want to clarify it", {"code": False}, {"tienes": "idea"})])
def test_una_ruta_pedida_en_ingles_es_la_misma_y_se_lee_en_los_otros_idiomas(tmp_path, monkeypatch, objetivo_es, objetivo_en,
                                                                           proyecto, respuestas):
    en_es = walk(sub(tmp_path, "es", **proyecto), objetivo_es, [], **respuestas)
    hablar(monkeypatch, "en")
    root = sub(tmp_path, "en", **proyecto)
    en_en = walk(root, objetivo_en, [], **respuestas)

    def limpia(ruta, objetivo):                                  # lo que cada uno pidió, con sus palabras, no se compara
        texto = json.dumps(solo_claves(ruta), ensure_ascii=False)
        return json.loads(texto.replace(objetivo, "objetivo").replace(assisted.normalize(objetivo), "objetivo"))
    assert distinto(limpia(en_en, objetivo_en), limpia(en_es, objetivo_es)) == []
    for activo in ("es", "pt", "en"):                            # guardada en inglés, se lee entera en cualquiera
        hablar(monkeypatch, activo)
        assert assisted.load(root) == en_en and assisted.status_view(root, sw.AGENTS_ROOT)


# ------------------------------------------------------------------ R1: se escribe en un idioma y se lee en otro
def _informe(root):
    sm = StateMachine(root)
    sm.set_mode("etapa")
    sm.state.update(project="demo", phase="excavacion", completed=[], route="rebuild")
    sm.save()
    for d in DECISIONES:
        dc.add(root, d["question"], d["chosen"], "it is what best serves the goal", options=d.get("options"))


@pytest.mark.parametrize("escribe, lee", [("en", "es"), ("en", "pt"), ("es", "en"), ("pt", "en")])
def test_el_informe_de_decisiones_va_y_vuelve_entre_idiomas(tmp_path, escribe, lee):
    idioma.usar(escribe)
    _informe(tmp_path)
    rotulo = dc.before_data(idioma.texto("decisions.render.tu_respuesta"))
    partes = dc.report_path(tmp_path).read_text(encoding="utf-8").split(rotulo + " ")
    assert len(partes) == 5
    dichos = ["looks good to me", "no, use Redis", "I'll ask finance", "I don’t know yet"]
    dc.report_path(tmp_path).write_text(partes[0] + "".join(rotulo + " " + d + p for d, p in zip(dichos, partes[1:])), encoding="utf-8")
    idioma.usar(lee)
    assert list(dc.file_answers(tmp_path).values()) == dichos
    dc.add(tmp_path, "¿Queda otra cosa?", "sí", "es lo que mejor sirve al objetivo del brief")          # se reescribe en el otro idioma
    assert list(dc.file_answers(tmp_path).values()) == dichos
    out = dc.review_file(tmp_path)
    assert [[d["id"] for d in out[k]] for k in ("confirmed", "changed")] == [["D-001"], ["D-002"]]
    assert {x[0] for x in out["skipped"]} == {"D-003", "D-004"}
    idioma.usar(escribe)
    assert dc.file_answers(tmp_path) == {"D-003": dichos[2], "D-004": dichos[3]}


def test_las_preguntas_abiertas_van_y_vuelven_entre_idiomas(tmp_path):
    out = tmp_path / "_encore_sdd"
    for i, unit in enumerate(("pagos", "ventas"), 1):
        ClaimStore(out).append("encore-detective", Claim(id=f"C-{unit}-00{i}", unit=unit, kind="business_rule", confidence="gap",
                               statement="The daily limit is not in the code", source_agent="encore-detective", question="What is the limit?"))
    claims = ClaimStore(out).load_all()
    idioma.usar("en")
    p = render_questions(out, claims)
    antes, primera, segunda = p.read_text(encoding="utf-8").split("- **Answer:** ")
    p.write_text(f"{antes}- **Answer:** 500 dollars{primera}- **Answer:** pending{segunda}", encoding="utf-8")
    for activo in ("es", "pt", "en"):
        idioma.usar(activo)
        assert written_answers(render_questions(out, claims)) == {"C-pagos-001": "500 dollars", "C-ventas-002": "pending"}
        assert unapplied_answers(out, claims) == {"C-pagos-001": "500 dollars"}
        assert unapplied_answers(out, claims, doubts=True) == {"C-ventas-002": "pending"}


def test_los_campos_de_una_tarea_la_confianza_y_la_severidad_en_ingles(tmp_path):
    linea = ("- [x] T-001 Charge the card · claims: C-pay-001 · accepts: the test passes · evidence: pytest, 3 passed · "
             "commit: abc1234 · Risk: high · hypothesis: H-002")
    for activo in ("en", "es", "pt"):
        idioma.usar(activo)
        (t,) = odd.parse_tasks(linea)
        assert (t["claims"], t["accept"], t["evidence"], t["commit"], t["risk"], t["hypotheses"]) == (
            ["C-pay-001"], "the test passes", "pytest, 3 passed", "abc1234", "high", ["H-002"])
        assert [claims_model.normalize_confidence(w) for w in ("Firm", "eyeballed", "gap", "firme", "ojímetro", "cacho")] == [
            "confirmed", "inferred", "gap"] * 2
        rows = review.normalize_findings([{"severity": w, "finding": "f"} for w in ("Critical", "high", "major", "medium", "moderate", "low", "minor", "trivial")])
        assert [r["severity"] for r in rows] == ["alta"] * 3 + ["media"] * 2 + ["baja"] * 2 + ["media"]
        # «trivial» también se escribe en español, donde no es una severidad conocida: se avisa igual que siempre
        assert [r.get("severity_unknown") for r in rows] == [None] * 7 + ["trivial"]
    for campo, formas in TABLA["odd"]["campos"].items():         # una clave nunca pasa a ser otra forma de otro campo
        assert not set(formas) & set(odd.FIELDS), campo
    idioma.usar("en")                                            # y la plantilla en inglés se lee entera
    (t,) = odd.parse_tasks(odd.new_feature(tmp_path / "t", "Charge").read_text(encoding="utf-8"))
    assert t["accept"] and t["claims"] and t["hypotheses"]


def test_cada_forma_inglesa_de_un_campo_una_confianza_o_una_severidad_es_la_suya(con_idiomas):
    """Una por una y solo con el inglés de más: si falta una palabra en la tabla, se nota."""
    con_idiomas("es", "en")
    campos = {"claims": ["claim"], "acepta": ["accepts", "accept", "acceptance", "acceptance criteria", "acceptance criterion"],
              "evidencia": ["evidence"], "commit": ["commits"], "riesgo": ["risk", "risks"], "hipotesis": ["hypothesis", "hypotheses"]}
    nombres, _ = odd._fields()
    assert {f: campo for campo, formas in campos.items() for f in formas}.items() <= nombres.items()
    confianza = {"firm": "confirmed", "eyeballed": "inferred", "eyeball": "inferred", "gap": "gap", "gaps": "gap"}
    assert {w: claims_model.normalize_confidence(w) for w in confianza} == confianza
    severidad = {"critical": "alta", "high": "alta", "severe": "alta", "major": "alta", "medium": "media", "moderate": "media", "low": "baja",
                 "minor": "baja"}
    assert severidad.items() <= review.severity_words().items()
    assert TABLA["review"]["severidad"] == {k: [w for w, s in severidad.items() if s == k] for k in ("alta", "media", "baja")}
    assert "readme.md" in idioma.lectura_todos("cards.guias")


def _etiqueta(texto):
    return re.sub(r"[\s*_:(`]+$", "", re.sub(r"^[\s*_+>-]+", "", re.split(r"\{", texto, maxsplit=1)[0])).casefold()


@pytest.mark.parametrize("modulo, empieza", [("decisions", "render."), ("render_markdown", "render_questions."), ("render_markdown", "answer"),
                                             ("setup_wizard", "brief_fields."), ("routes", "stage_name.")])
def test_ningun_rotulo_en_ingles_es_el_de_otra_cosa_en_otro_idioma(modulo, empieza):
    """Dentro de un mismo lector, el rótulo de una cosa no puede ser el de otra distinta en otro idioma."""
    dice = {}
    for codigo in idioma.existentes():
        for clave, texto in idioma._catalogo(codigo, modulo).items():
            if clave.startswith(empieza) and _etiqueta(texto):
                dice.setdefault(_etiqueta(texto), set()).add(re.sub(r"_2$", "", clave))
    assert {rotulo: claves for rotulo, claves in dice.items() if len(claves) > 1} == {}


# ------------------------------------------------------------------ números, guía y gatillos
def test_los_numeros_en_ingles_llevan_coma_de_miles_y_punto_decimal():
    fila = {"phase": "excavacion", "agent": "x", "seconds": 90, "engine_calls": 1, "engine_tokens": 1234567, "claude_in": 0, "claude_out": 0,
            "claude_cache": 0}
    uso = {"phases": [fila], "total": fila, "claude_included": False}
    idioma.usar("en")
    assert (cards._pct(0.3), cards._decimal("1.2"), cards._measure(4.5)) == ("30%", "1.2", "4.5")
    assert "1,234,567" in telemetry.render_table(uso) and "1.5 min" in telemetry.render_table(uso)
    idioma.usar("es")
    assert cards._pct(0.3) == "30 %" and cards._decimal("1.2") == "1,2" and "1.234.567" in telemetry.render_table(uso)


def test_las_frases_que_anuncian_cuando_usar_un_agente_estan_en_la_tabla_del_ingles():
    assert TABLA["agents_registry"]["gatillos"] == [
        "Use when the user types", "Use when the user writes", "Use when the user says", 'Use with "', "Activate with ", "Trigger with ",
        'typing "', 'asking for "']


# ------------------------------------------------------------------ el español no cambia
EN_ESPANOL = """ok|okay|sí|si|no|n|s|yes|confirmo|dale|vale|bien|perfecto|no sé|no se|no lo sé|no se migra|no sé aún|ni idea|no tengo idea
    no estoy seguro|no estoy segura, pero usa 30 días|no me acuerdo|pendiente|pendiente de pago|por definir con ventas|lo confirmo después
    te aviso mañana|hay que preguntar|déjame preguntar|decide tú|me da igual|uf, no sé|mmm, ni idea|hmm, no sé|ok, no sé|oh, no sé|todo ok
    me parece bien|me parece que no|tal cual|sin problemas|no hay problema que|claro que sí|sí, claro|por favor|ok, gracias|ok, pero 4 horas
    gracias|claro|ya|obvio|déjalo así|sigue|mal|no, está mal|no ok|exacto|conforme|usa MySQL 8|use MySQL|no sé, use MySQL|ni idea, use Redis
    no tengo idea, use la otra|30 días|postgres|¿cuál conviene?|tbd|tbd, gracias|uf, tbd|n/a|lo reviso|después|más tarde|👍|7|a|x|de acuerdo
    no, son archivos|sí, por 5 años|creo que sí|mejor no|mientras tanto sí|por ahora no|sí y no|ok y gracias|no y no|la a|la I|el i|opción I
    la fase I|a o b|me gusta|me sirve|as|has|son dos|sin eso|once|come|pan|para mí ok|con Ana|se usa|no has dicho|no me sirve|no a todo
    cuando se pueda|trivial|don Pedro|na|im|el pass|no, don Pedro|donde corre hoy|como está|que siga igual|ok d|ok a|d|i|me""".replace("\n", "|")
PREGUNTAS = ["¿Qué motor conviene?", "¿Hay base de datos?", "Cuando se cancela un pedido, ¿se reembolsa?", "¿Como máximo 30 días?", "que motor conviene",
             "El legado no reembolsa. ¿Qué hacemos? ¿Lo mantenemos?", "¿Exacto o con tolerancia?", "Cuando se cancela un pedido, se reembolsa", "¿Para cuándo?"]
ELEGIDO = ["PostgreSQL", "Sí, por 5 años", "No, se archiva", "exacto"]


def _lo_que_se_entiende():
    dichos = [x.strip() for x in EN_ESPANOL.split("|")]
    fuera = {}
    for dicho in dichos + [x.capitalize() + "." for x in dichos]:
        fuera[dicho] = (dc._words(dc._plain(dicho)), dc.is_doubt(dicho), dc._polarity(dicho), dc._asks_for_data(dicho),
                        assisted.normalize(dicho) in {assisted.normalize(w) for w in idioma.lectura_todos("assisted.nada_mas")},
                        dicho.casefold() in idioma.lectura_todos("setup_wizard.si"), review.severity_words().get(dicho.lower()),
                        *(dc._kind(dicho, {"question": q, "chosen": c, "options": ["exacto", c]}) for q in PREGUNTAS for c in ELEGIDO))
    fuera["preguntas"] = [dc._asks_for_data(q) for q in PREGUNTAS]
    return fuera


def test_una_respuesta_en_espanol_se_lee_igual_con_el_ingles_presente(con_idiomas):
    """Muestra fija de la comparación grande (más de un millón de lecturas), con las palabras cortas que chocan."""
    con_idiomas("es")
    solo_es = _lo_que_se_entiende()
    con_idiomas("es", "en")
    assert len(solo_es) > 200 and _lo_que_se_entiende() == solo_es
    # la única diferencia a propósito: «y» a secas, que en español no dice nada, es el sí corto del inglés
    d = {"question": "¿Hay cola?", "chosen": "Sí"}
    assert dc._kind("y", d) == "ok"
    con_idiomas("es")
    assert dc._kind("y", d) == "unclear"
