"""1.8, paso 1.7a: lo que solo se ve con las tablas de lectura de los tres idiomas juntas.

El filtro de la Ruta a la Medida con el orden del inglés y las uniones del portugués, el sí y el no de cualquier idioma
como respuesta, la pregunta que viene después de un texto, la alternativa que no se eligió, y que las palabras de un
idioma no cambian cómo se lee otro.
"""
from __future__ import annotations

import ast
import json
import re
import shutil
import time
from pathlib import Path

import pytest

from encorelab import assisted, decisions as dc, idioma
from tests.test_lectura18_medida import hablar
from tests.test_medida17 import sub, walk

PROPIO = ("", ("D-003", "D-002", "D-001"))
IDIOMAS = ("es", "en", "pt")


def filtrar(dicho):
    return assisted._person_words(dicho, PROPIO)


def leida(dicho, pregunta, elegido, *opciones):
    return dc._kind(dicho, {"question": pregunta, "chosen": elegido, "options": list(opciones)})


# ------------------------------------------------------------------ 1. el portugués junta la preposición y el artículo
SE_JUNTAN = {
    "Falta a revisão do encore-dba.": "Falta a revisão do Almoxarife.",
    "Da encore-dba veio tudo. Pelo encore-dba passou.": "Do Almoxarife veio tudo. Pelo Almoxarife passou.",
    "A revisão de encore-dba e de encore-scout.": "A revisão do Almoxarife e do Olheiro.",
    "Enviei ao encore-dba.": "Enviei ao Almoxarife.",
    "Não mexi na pasta .encorelab/.": "Não mexi na pasta interna do EncoreLab.",
    "Está em `.encorelab/`.": "Está na pasta interna do EncoreLab.",
    "Está no .encorelab/state.json.": "Está em um arquivo interno do EncoreLab.",
    "Li o .encorelab/config.json.": "Li a configuração do EncoreLab.",
    "Defina em .encorelab/config.json.": "Defina na configuração do EncoreLab.",
    "Passa pelo .encorelab/config.json e vai pelo encorelab facts.":
        "Passa pela configuração do EncoreLab e vai por um comando do EncoreLab.",
    "Está no `encorelab facts`.": "Está em um comando do EncoreLab.",
    "Isso está na permissão allowLegacyEdits.": "Isso está na permissão para aplicar mudanças.",
    "Isso passa pela permissão allowLegacyEdits.": "Isso passa pela permissão para aplicar mudanças.",
    "Seu .encorelab/state.json está velho.": "Seu arquivo interno do EncoreLab está velho.",
    "No seu .encorelab/state.json falta algo.": "No seu arquivo interno do EncoreLab falta algo.",
    "Neste .encorelab/config.json está.": "Na configuração do EncoreLab está.",
    "Este .encorelab/ é velho. Cada .encorelab/a.json conta.": "A pasta interna do EncoreLab é velho. Cada arquivo interno do EncoreLab conta.",
    "A .encorelab/ guarda o estado. Apaguei a .encorelab/respaldos/ antiga.":      # «a» sola antes de la carpeta es su artículo
        "A pasta interna do EncoreLab guarda o estado. Apaguei a pasta interna do EncoreLab antiga.",
    "Falta algo na .encorelab/, parte da .encorelab/, e passa pela `.encorelab/`.":
        "Falta algo na pasta interna do EncoreLab, parte da pasta interna do EncoreLab, e passa pela pasta interna do EncoreLab.",
    "Mexi em minha .encorelab/ e na sua .encorelab/ também. Nesta .encorelab/ falta.":
        "Mexi na pasta interna do EncoreLab e na pasta interna do EncoreLab também. Na pasta interna do EncoreLab falta.",
    "Num .encorelab/state.json. Os .encorelab/a.json e .encorelab/b.json.":
        "Em um arquivo interno do EncoreLab. Um arquivo interno do EncoreLab e um arquivo interno do EncoreLab.",
    "Com seu encore-dba. Do seu encore-scout. Do seu agente encore-rare.": "Com O Almoxarife. Do Olheiro. Do seu agente.",
    "Em relação a .encorelab/state.json e a .encorelab/config.json.": "Em relação a um arquivo interno do EncoreLab e à configuração do EncoreLab.",
    "É o que o encore-dba pediu.": "É o que O Almoxarife pediu.",
}


def test_el_portugues_junta_la_preposicion_con_el_articulo_de_lo_que_entra():
    idioma.usar("pt")
    assert {dicho: filtrar(dicho) for dicho in SE_JUNTAN} == SE_JUNTAN


def test_cada_union_es_de_dos_palabras_y_solo_el_portugues_las_tiene():
    uniones = {codigo: idioma.lectura("assisted.filtro", codigo)["se_juntan"] for codigo in IDIOMAS}
    assert uniones["es"] == uniones["en"] == {} and len(uniones["pt"]) == 44
    for dos, una in uniones["pt"].items():
        assert len(dos.split()) == 2 and assisted._joined("vem " + dos.split()[0] + " ", dos.split()[1] + " x", {dos: una}) == ("vem ", una + " x")
        assert assisted._joined("vem ", dos.capitalize() + " x", {dos: una}) == ("vem ", una[:1].upper() + una[1:] + " x")
    assert assisted._joined("sub-de ", "o x", uniones["pt"]) == ("sub-de ", "o x")          # «de» es el final de otra palabra


# ------------------------------------------------------------------ 2. el inglés pone el nombre después
DETRAS = {
    "The .encorelab/state.json file is missing.": "An internal EncoreLab file is missing.",
    "Your .encorelab/state.json file is missing.": "Your internal EncoreLab file is missing.",
    "This .encorelab/state.json is old.": "This internal EncoreLab file is old.",
    "I updated your .encorelab/config.json.": "I updated the EncoreLab configuration.",
    "The .encorelab/config.json file changed.": "The EncoreLab configuration changed.",
    "Check that .encorelab/state.json exists.": "Check that an internal EncoreLab file exists.",
    "I read the `.encorelab/state.json` and `.encorelab/resume.json` files.": "I read 2 internal EncoreLab files.",
    "Read your .encorelab/a.json, .encorelab/b.json, and .encorelab/c.json files.": "Read your 3 internal EncoreLab files.",
    "The files .encorelab/a.json, .encorelab/b.json, and .encorelab/c.json stay.": "3 internal EncoreLab files stay.",
    "The .encorelab/a.json file and the .encorelab/b.json file.": "An internal EncoreLab file and an internal EncoreLab file.",
    "The _encore_sdd/claims/*.jsonl files are old.": "Some internal EncoreLab files are old.",
    "Run the `encorelab verify` command again.": "Run an EncoreLab command again.",
    "Another encorelab verify command failed.": "Another EncoreLab command failed.",
    "Run the encorelab facts, encorelab resume, and encorelab verify commands.": "Run 3 EncoreLab commands.",
    "I need the allowLegacyEdits permission.": "I need the permission to apply changes.",
    "Turn on the allowLegacyEdits option.": "Turn on the permission to apply changes.",
    "Ask the encore-scout agent.": "Ask The Scout.",
    "Ask that encore-rare agent.": "Ask that agent.",
    "My encore-scout subagent and our encore-rare agent ran.": "The Scout and our agent ran.",
    "I edited the .encorelab/config.json configuration file.": "I edited the EncoreLab configuration.",
    "The .encorelab/state.json data file is broken.": "An internal EncoreLab file is broken.",
    "The D-001 decision is pending.": "A recorded decision is pending.",
    "This D-001 decision was recorded.": "This decision was recorded.",
    "I made the D-001, D-002, and D-003 decisions.": "I made 3 recorded decisions.",
    "The .encorelab folder holds the state.": "The internal EncoreLab folder holds the state.",
    "Look in your .encorelab/backups directory.": "Look in the internal EncoreLab folder.",
    "The encore-store folder is yours.": "The encore-store folder is yours.",
    "The encore-web repository is yours.": "The encore-web repository is yours.",
    "Open the **.encorelab/state.json** file.": "Open the **an internal EncoreLab file** file.",    # la negrita queda entera
    "Read **the .encorelab/a.json and .encorelab/b.json** files.": "Read **2 internal EncoreLab files** files.",
}


def test_el_filtro_en_ingles_entiende_el_nombre_que_viene_despues():
    idioma.usar("en")
    assert {dicho: filtrar(dicho) for dicho in DETRAS} == DETRAS


def test_el_espanol_no_tiene_nombres_detras_y_su_filtro_no_cambia():
    assert all(lista == [] for lista in idioma.lectura("assisted.filtro", "es")["detras"].values())
    for dicho, leido in {"Está en su .encorelab/state.json file": "Está en su un archivo interno de EncoreLab file",
                         "Mira el .encorelab/a.json, y .encorelab/b.json": "Mira el un archivo interno de EncoreLab, y un archivo interno de EncoreLab",
                         "Viene de el encore-dba": "Viene de El Bodeguero"}.items():
        assert filtrar(dicho) == leido


@pytest.mark.parametrize("codigo", IDIOMAS)
def test_el_filtro_no_se_demora_con_un_texto_largo(codigo):
    idioma.usar(codigo)
    for trozo in (".encorelab/a.json, ", "the .encorelab/a.json and ", "encorelab facts, ", "do encore-dba de ", "your ", "D-001, "):
        antes = time.perf_counter()
        filtrar(trozo * 3000 + ".encorelab/a.json")
        assert time.perf_counter() - antes < 5, trozo


# ------------------------------------------------------------------ 3 y 4. «sim», «yes» y «Nada.»
OPCIONES = (("si", "Sí, eso"), ("otro", "Otra cosa"), ("no", "No, todavía"))


@pytest.mark.parametrize("activo", IDIOMAS)
def test_el_si_y_el_no_de_cualquier_idioma_nombran_la_opcion(activo):
    idioma.usar(activo)
    for dicho in ("sí", "si", "Sí.", "yes", "Yes!", "yeah", "sim", "Sim."):
        assert assisted._match(OPCIONES, dicho) == "si", dicho
        assert assisted._match((("no", "No"), ("otro", "Otra cosa")), dicho) is None, dicho
        assert assisted._match_many(OPCIONES, dicho) == ["si"], dicho
    for dicho in ("no", "No.", "nope", "não", "Nao"):
        assert assisted._match(OPCIONES, dicho) == "no", dicho
        assert assisted._match(OPCIONES[:2], dicho) is None, dicho
    # lo que `decisions` cuenta como un no dentro de una frase, o como un sí a una decisión, aquí no elige nada
    for dicho in ("won", "don", "not", "didn", "s", "n", "pode", "ok", "yes but later", "no sé", "y"):
        assert assisted._match(OPCIONES, dicho) is None, dicho


@pytest.mark.parametrize("activo, objetivo, si", [("pt", "saber se o meu sistema de vendas é seguro", "sim"),
                                                  ("en", "find out whether my sales system is secure", "yes")])
def test_en_la_entrevista_se_contesta_con_el_si_del_idioma(tmp_path, monkeypatch, activo, objetivo, si):
    def ruta(nombre, dicho):
        return walk(sub(tmp_path, nombre), objetivo, [], exito=dicho)
    hablar(monkeypatch, activo)
    con_clave, con_palabra = ruta("clave", "si"), ruta("palabra", si)
    assert assisted.value_of(con_palabra, "exito") == assisted.value_of(con_clave, "exito") == "si"


@pytest.mark.parametrize("dicho", ["nada", "Nada.", "No.", "no!", "¡Nada!", "Nothing.", "All good!", "Nenhuma."])
def test_nada_mas_con_punto_es_nada_mas(dicho):
    for activo in IDIOMAS:
        idioma.usar(activo)
        assert assisted._clean_text("algo-mas", dicho) == "nada"
        for otro in ("Nada. Solo que no toques pagos.", "no tocar pagos.", "..."):
            assert assisted._clean_text("algo-mas", otro) == otro


# ------------------------------------------------------------------ 5. la pregunta que viene después de un texto
@pytest.mark.parametrize("pregunta, pide_dato", [
    ("The legacy system does not refund. What do we do?", True), ("We have two engines: which one do we use?", True),
    ("The legacy system does not refund. Do we keep it?", False), ("The legacy system does not refund. What do we do? Do we keep it?", False),
    ("El legado no reembolsa. Qué hacemos?", True), ("El legado no reembolsa. Lo mantenemos?", False),
    ("El legado no reembolsa. que hacemos?", False),           # sin tilde puede ser una condición: ante la duda, no
    ("El legado no reembolsa. Qué hacemos? Lo mantenemos?", False), ("El legado no reembolsa. ¿Qué hacemos? ¿Lo mantenemos?", False),
    ("O legado não devolve. Quais pedidos ficam?", True), ("O legado não devolve. Mantemos?", False),
    ("The refund is manual. Which is fine.", False),           # no pregunta nada
    ("Which engine: MySQL or Postgres?", True), ("Qué motor usamos: MySQL o Postgres?", True)])
def test_la_pregunta_abierta_con_texto_antes(pregunta, pide_dato):
    for activo in IDIOMAS:
        idioma.usar(activo)
        assert dc._asks_for_data(pregunta) is pide_dato


SIN_MARCA = ["El legado no reembolsa. Qué hacemos?", "The legacy system does not refund. What do we do?", "O legado não devolve. Quais pedidos ficam?"]


@pytest.mark.parametrize("pregunta", SIN_MARCA)
def test_despues_de_un_texto_y_sin_signo_un_si_o_un_no_a_secas_se_preguntan(pregunta):
    """El cambio va solo hacia volver a preguntar: un «sí» que antes no confirmaba sigue sin confirmar."""
    for si, no in (("sí", "no"), ("yes", "no"), ("sim", "não")):
        for elegido in ("se mantiene", "No, se archiva"):
            assert leida(si, pregunta, elegido) == leida(no, pregunta, elegido) == "unclear"
        assert leida(si, pregunta, "Sí, se migra") == "ok" and leida(no, pregunta, "Sí, se migra") == "unclear"
        assert leida(f"{si}, ok", pregunta, "No, se archiva") == "unclear"
    assert leida("ok", pregunta, "No, se archiva") == "ok" and leida("solo pedidos", pregunta, "todo") == "change"
    con_signo = "El legado no reembolsa. ¿Qué hacemos?"                        # aquí se sabe qué se pregunta: igual que siempre
    assert leida("sí", con_signo, "se mantiene") == leida("sí", "What do we do?", "keep it") == "ok"


# ------------------------------------------------------------------ 6. la otra alternativa no confirma
OTRA = [      # (pregunta, lo decidido, lo que nombra la otra alternativa, lo que sigue siendo un visto bueno)
    ("¿Seguimos adelante o esperamos?", "esperamos", "adelante|ok, adelante|sigamos adelante|Adelante, gracias", "ok|dale|de acuerdo|👍|esperamos"),
    ("¿Seguimos adelante o esperamos?", "no seguir adelante todavía", "adelante", "ok"),
    ("¿Seguimos adelante ó esperamos?", "esperamos", "adelante", "ok"),
    ("¿Seguimos adelante o esperamos?", "esperar el respaldo antes de seguir adelante", "adelante|ok, adelante", "ok|dale"),
    ("Do we go ahead or wait?", "wait for the backup before we go ahead", "go ahead|let's go ahead", "ok"),
    ("¿Está bien así o lo cambiamos?", "cambiarlo", "está bien|así está bien|me parece bien", "ok|vale|sin problema"),
    ("¿Se aprueba o se rechaza?", "se rechaza", "apruebo|aprobado|apruebo la decisión", "ok|conforme"),
    ("¿Lo dejamos tal cual o lo migramos?", "migrarlo", "tal cual", "ok|sin problema"),
    ("¿Qué talla usamos, S o M?", "M", "s|S", "sí|ok"),
    ("Do we go ahead or wait?", "wait", "go ahead|let's go ahead|yes, go ahead|go ahead with it", "ok|agreed|no problem|I agree with the decision"),
    ("Do we do it or wait?", "wait", "let's do it", "ok"),
    ("Do we approve or reject them?", "reject them", "approved|I approve", "ok"),
    ("Which size, X or Y?", "X", "Y|y", "yes|ok"),
    ("Seguimos em frente ou esperamos?", "esperamos", "vamos em frente|pode seguir em frente", "ok|beleza|de acordo"),
    ("Aprovamos ou recusamos?", "recusar", "aprovado|aprovo", "ok|combinado, pode seguir"),
]


@pytest.mark.parametrize("pregunta, elegido, otra, bueno", OTRA)
def test_la_alternativa_que_no_se_eligio_nunca_confirma(pregunta, elegido, otra, bueno):
    for activo in IDIOMAS:
        idioma.usar(activo)
        assert {d: leida(d, pregunta, elegido) for d in otra.split("|")} == dict.fromkeys(otra.split("|"), "unclear")
        assert {d: leida(d, pregunta, elegido) for d in bueno.split("|")} == dict.fromkeys(bueno.split("|"), "ok")


def test_la_alternativa_elegida_y_la_pregunta_sin_alternativas_confirman_igual_que_antes():
    for pregunta, elegido, dicho in (
            ("¿Seguimos adelante o esperamos?", "seguimos adelante", "adelante"), ("¿Se aprueba o se rechaza?", "se aprueba", "aprobado"),
            ("¿Seguimos adelante o esperamos?", "seguir adelante sin esperar", "adelante"), ("¿Está bien así o lo cambiamos?", "está bien así, sin cambios", "está bien"),
            ("¿Seguimos adelante o está todo por ver?", "está decidido: seguimos adelante", "adelante"),       # «está» no nombra la otra
            ("¿Seguimos adelante con el corte?", "Sí, el viernes", "adelante"), ("¿Está bien migrar?", "Sí, todo", "está bien"),
            ("¿Hay respaldo o no?", "Sí, diario", "no hay problema"), ("¿Hay respaldo, sí o no?", "Yes, diario", "sí"),
            ("¿Probamos primero o migramos?", "migramos", "aprobado"), ("O prazo de 30 dias está bom?", "Sim, 30 dias", "tá bom")):
        assert leida(dicho, pregunta, elegido) == "ok", (pregunta, dicho)
    assert leida("no", "¿Migramos o no?", "Sí, migramos") == "change"          # lo que ya era un cambio sigue siéndolo


def test_una_opcion_que_no_se_eligio_tampoco_confirma():
    assert leida("adelante", "¿Qué hacemos?", "esperar", "adelante ya", "esperar") == "unclear"
    assert leida("s", "¿Qué talla?", "M", "S", "M") == "unclear"
    assert leida("sí", "¿Qué hacemos?", "solo pedidos", "sí, todo", "no") == "unclear"
    assert leida("ok", "¿Qué hacemos?", "esperar", "adelante ya", "esperar") == "ok"
    assert leida("adelante", "¿Qué hacemos?", "adelante, no esperar", "adelante, no esperar", "esperar") == "ok"      # la que sí se eligió


def test_la_misma_palabra_conjugada_se_reconoce_y_una_parecida_no():
    for a, b in (("aprobado", "aprueba"), ("confirmo", "confirmamos"), ("approved", "approve"), ("sigamos", "seguimos"), ("s", "s")):
        assert dc._same_word(a, b) and dc._same_word(b, a)
    for a, b in (("aprobado", "probamos"), ("bien", "buena"), ("s", "si"), ("vale", "valor"), ("enviar", "envase"), ("confirmo", "confirmaciones"), ("ok", "oki")):
        assert not dc._same_word(a, b)


# ------------------------------------------------------------------ 7. los tres idiomas juntos
@pytest.fixture
def con_idiomas(tmp_path_factory):
    antes = idioma.RAIZ

    def dejar(*codigos):
        raiz = tmp_path_factory.mktemp("locales")
        for codigo in codigos:
            for parte in ("mensajes", "lectura", "plantillas"):
                shutil.copytree(idioma._PAQUETE / codigo / parte, raiz / codigo / parte)
        idioma.RAIZ = raiz
        idioma.recargar()
        assert idioma.existentes() == codigos
    yield dejar
    idioma.usar(idioma.BASE)
    idioma.RAIZ = antes
    idioma.recargar()


DECISIONES = [("¿Qué motor conviene?", "PostgreSQL", "MySQL", "PostgreSQL"), ("¿Usamos cola?", "Sí, RabbitMQ"), ("¿Se migra?", "No, se archiva"),
              ("¿Seguimos adelante o esperamos?", "esperamos")]


def _lecturas(dichos):
    """Lo que entiende cada lector de una respuesta: la decisión, la duda, «nada más», la opción."""
    return {d: ([leida(d, *x) for x in DECISIONES], dc.is_doubt(d), dc._polarity(d),
                assisted._clean_text("algo-mas", d), assisted._match(OPCIONES, d)) for d in dichos}


def _respuestas():
    from tests import test_lectura18_en as en, test_lectura18_pt as pt
    ingles = [x.strip() for texto in en.RESPUESTAS.values() for x in texto.replace("\n", "|").split("|")]
    portugues = [x for lista in (*pt.RESPUESTAS.values(), pt.TAMBIEN_OK, pt.TAMBIEN_SI, pt.TAMBIEN_DUDA, pt.REPREGUNTA, pt.ES_EL_DATO) for x in lista]
    espanol = [x.strip() for x in en.EN_ESPANOL.split("|") if x.strip() != "yes"]      # «yes» sí es del inglés: nombra la opción
    espanol += [a + b + c for b in pt.BASE_ES if b != "y" for a in ("", "la verdad, ", "ok, ") for c in ("", ".", ", gracias", "?", " mañana")]
    return {"es": espanol, "en": ingles, "pt": portugues}


PREGUNTAS = {
    "es": ["¿Qué motor conviene?", "¿Hay cola?", "Cuando se cancela, ¿se reembolsa?", "¿Da como resultado un error?", "Do de pecho, ¿sirve?",
           "El legado no reembolsa. Qué hacemos?", "¿A quién se avisa?", "¿Se migra o no?"],
    "en": ["What is the limit?", "Do we keep it?", "As what user does it run?", "When an order is canceled, do we refund it?", "Is it a como table?",
           "It does not refund. What do we do?", "To whom do we send it?", "Do we wait or go ahead?"],
    "pt": ["O que fazemos?", "Mantemos?", "Do que precisa?", "Quando vence, renova?", "Quais ficam?", "Está certo usar PostgreSQL?",
           "O legado não devolve. Quais pedidos ficam?", "Seguimos ou esperamos?"]}


@pytest.mark.parametrize("codigo", IDIOMAS)
def test_un_idioma_se_lee_igual_con_los_otros_dos_presentes(con_idiomas, codigo):
    """Muestra fija de la comparación grande. El español se lee igual solo que acompañado, y una respuesta en inglés no
    cambia por el portugués ni al revés. Aquí el español va con cada idioma y con los dos; los otros, con el español."""
    dichos = [d for d in dict.fromkeys(_respuestas()[codigo]) if d]
    con_idiomas(*dict.fromkeys(("es", codigo)))
    antes, abiertas = _lecturas(dichos), [q for q in PREGUNTAS[codigo] if dc._asks_for_data(q)]
    con_idiomas(*IDIOMAS)
    assert [q for q in PREGUNTAS[codigo] if dc._asks_for_data(q)] == abiertas and len(abiertas) >= 3
    distintas = {d: (antes[d], ahora) for d, ahora in _lecturas(dichos).items() if ahora != antes[d]}
    assert len(dichos) > 400 and distintas == {}


def test_ninguna_palabra_suelta_dice_lo_contrario_en_otro_idioma():
    """Las listas valen a la vez: lo que en un idioma es un visto bueno, un sí o un no no puede ser lo contrario en otro."""
    listas = {codigo: {k: {assisted.normalize(w) for w in idioma.lectura(f"decisions.{k}", codigo)} for k in ("ok", "si", "no", "rechazo")}
              for codigo in IDIOMAS}
    for a in IDIOMAS:
        for b in IDIOMAS:
            for bueno in ("ok", "si"):
                for malo in ("no", "rechazo"):
                    assert not listas[a][bueno] & listas[b][malo], (a, bueno, b, malo)
    for clave, otra in (("si", "no"), ("no", "si")):
        suma = [{assisted.normalize(w) for w in idioma.lectura_todos(f"assisted.{x}")} for x in (clave, otra)]
        assert suma[0] and not suma[0] & suma[1]


def _claves_que_se_leen():
    """Los rótulos que el programa escribe y después lee en cualquier idioma: lo que el código le pide a `en_todos`."""
    claves = set()
    for archivo in Path(idioma.__file__).parent.rglob("*.py"):
        for nodo in ast.walk(ast.parse(archivo.read_text(encoding="utf-8"))):
            if isinstance(nodo, ast.Call) and getattr(nodo.func, "id", getattr(nodo.func, "attr", "")) == "en_todos" and nodo.args:
                if isinstance(nodo.args[0], ast.Constant):
                    claves.add(nodo.args[0].value)
    return claves


def test_ningun_rotulo_que_se_lee_nombra_dos_cosas_entre_los_tres_idiomas():
    dice, claves = {}, _claves_que_se_leen()
    assert len(claves) > 15 and "decisions.render.tu_respuesta" in claves
    for clave in claves:
        for dicho in idioma.en_todos(clave):
            rotulo = " ".join(re.sub(r"[*_:#\-`(]+", " ", dicho.split("{")[0]).split()).casefold()
            if rotulo:
                dice.setdefault((clave.split(".")[0], rotulo), set()).add(re.sub(r"_2$", "", clave))
    assert {r: c for r, c in dice.items() if len(c) > 1} == {}


def test_las_tablas_nuevas_tienen_las_mismas_claves_en_los_tres_idiomas():
    for codigo in IDIOMAS:
        tabla = json.loads((idioma._PAQUETE / codigo / "lectura" / "assisted.json").read_text(encoding="utf-8"))
        assert tabla["si"] and tabla["no"] and list(tabla["filtro"])[-2:] == ["detras", "se_juntan"]
        assert idioma.lectura("decisions.pregunta.alternativa", codigo)
