"""1.8, paso 1.2 (área «medida»): lo que la ruta a la medida LEE no depende del idioma en que MUESTRA.

Cada prueba cuida un punto de lectura de `assisted.py` con una de tres formas: (a) se escribe en un idioma, se cambia
de idioma y se lee; (b) lo que guardó la 1.7.0, que solo escribía en español, se sigue leyendo; (c) en español todo
sale igual que antes. El otro idioma es el inventado «zz» de la fixture ``idioma_falso``: sus mensajes son los del
español entre «⟦» y «⟧», y su vocabulario de lectura es el que cada prueba le escribe.
"""
from __future__ import annotations

import json
import re

import pytest

from encorelab import assisted, idioma
from encorelab.cli import AGENTS_ROOT
from tests.conftest import proyecto_en
from tests.test_medida17 import (INVENTARIO, NEUTRAL, SEGURIDAD, accepted, allow_edits, answer_pending, close, deliver,
                                 engine, events_of, fulfil, interview, opportunities, pasted, project, read_inventory,
                                 redo, stage_of, start, sub, write_route)


# ------------------------------------------------------------------ ayudantes
def vocabulario_zz(tabla):
    """Le deja al idioma inventado su propio `lectura/assisted.json` y lo carga. Lo que no trae, sale del español."""
    carpeta = idioma.RAIZ / "zz" / "lectura"
    carpeta.mkdir(parents=True, exist_ok=True)
    (carpeta / "assisted.json").write_text(json.dumps(tabla, ensure_ascii=False), encoding="utf-8")
    idioma.recargar()


def hablar(monkeypatch, codigo, root=None):
    """Cambia el idioma del proceso y el de `ENCORELAB_LANG`. Desde el paso 1.5 un proyecto ya preparado habla el
    idioma que tiene guardado, no el de la variable: con `root`, ese proyecto también queda en `codigo`.
    (Varios ayudantes de las pruebas corren un comando de verdad, y cada comando fija el idioma del proceso.)"""
    monkeypatch.setenv("ENCORELAB_LANG", codigo)
    if root is not None:
        proyecto_en(root, codigo)
    assert idioma.usar(codigo) == codigo


def zz(texto_es: str) -> str:
    """Ese mensaje como lo trae el idioma inventado."""
    return f"⟦{texto_es}⟧"


def en_espanol(clave: str) -> str:
    """El mensaje de esa clave en español, sin importar el idioma activo."""
    return idioma.en_todos(clave)[0]


def como_la_1_7(root, cambiar):
    """Reescribe el archivo de ruta como lo habría dejado la 1.7.0: `cambiar(ruta)` le quita lo que esa versión no
    guardaba. Devuelve la ruta como quedó."""
    route = assisted.load(root)
    cambiar(route)
    assisted.save(root, route)
    return assisted.load(root)


# ------------------------------------------------------------------ 8.4 · R5: el rótulo que se compara
def test_el_bloque_para_la_persona_lleva_sus_cercas_en_cualquier_idioma(tmp_path, monkeypatch, idioma_falso):
    """`_step` reconocía la parte que se pega por su rótulo en español. Tres pasos lo pedían con el texto del idioma
    activo, y en otro idioma el bloque salía sin `<<<` ni `>>>`: el agente no sabía qué mostrar tal cual."""
    root = sub(tmp_path, "proyecto")
    hablar(monkeypatch, idioma_falso, root)
    interview(root, "saber si mi sistema de ventas es seguro")
    pasos = [assisted.do_propose(root, AGENTS_ROOT)["next"]]                         # la propuesta
    assisted.do_accept(root, AGENTS_ROOT, by="human", via="asistente")
    start(root)
    pasos.append(close(root, deliver(root, "encore-sereno", [SEGURIDAD], claims=True))["next"])    # la confirmación
    assert [p["step"] for p in pasos] == ["propuesta", "confirmar"]
    textos = [p["text"] for p in pasos] + [assisted.farewell_step(assisted.load(root), "si")]      # y la despedida
    for texto in textos:
        lineas = texto.splitlines()
        at = lineas.index("<<<")
        assert lineas[at - 1] == zz("PEGA ESTO:") and ">>>" in lineas[at + 1:], texto
        assert texto.count("<<<") == texto.count(">>>") == texto.count(zz("PEGA ESTO:")) == 1
    # la marca es interna: no es un texto, y un rótulo cualquiera (aunque diga lo mismo) no arma el bloque
    assert not isinstance(assisted._PASTE, str)
    assert "<<<" not in assisted._step("x", ("PEGA ESTO", "hola")) and "<<<" in assisted._step("x", (assisted._PASTE, "hola"))
    # en español el bloque sale como siempre
    hablar(monkeypatch, "es")
    assert assisted._step("x", (assisted._PASTE, "hola")) == "RUTA A LA MEDIDA · x\nPEGA ESTO:\n<<<\nhola\n>>>"


# ------------------------------------------------------------------ 8.1 · R1: «no» y «nada» a «¿algo más?»
def test_nada_mas_se_entiende_en_todos_los_idiomas(idioma_falso):
    for dicho in ("", "no", "No", "NADA", " nada "):
        assert assisted._clean_text("algo-mas", dicho) == "nada"
    assert assisted._clean_text("algo-mas", "nix") == "nix"              # en español no es un «no»: es un texto
    vocabulario_zz({"nada_mas": ["nix", "Ningúna"]})
    # se entiende lo de todos los idiomas, sea cual sea el activo, y lo que se guarda es siempre la clave
    for activo in ("es", "zz"):
        idioma.usar(activo)
        for dicho in ("", "no", "nada", "Nix", "NINGUNA", "ningúna"):
            assert assisted._clean_text("algo-mas", dicho) == "nada", (activo, dicho)
        assert assisted._clean_text("algo-mas", "nada más que eso") == "nada más que eso"


# ------------------------------------------------------------------ 8.1 · R4: las palabras del objetivo
def test_las_palabras_del_objetivo_son_las_del_idioma_activo_y_no_se_mezclan(idioma_falso):
    assert assisted.deduce_need("saber si es seguro", True, False) == "seguridad"
    assert assisted.deduce_need("kiero zaber zi ez zeguro", True, False) is None
    vocabulario_zz({"palabras_del_objetivo": {"con_sistema": {
        "seguridad": ["zeguro", "zegur*"], "arreglar": ["roto"], "inventada": ["zeguro"], "rapido": "no es una lista"}}})
    idioma.usar("zz")
    assert assisted.deduce_need("kiero zaber zi ez zeguro", True, False) == "seguridad"
    assert assisted.deduce_need("la zeguridad", True, False) == "seguridad"          # el `*` vale igual
    assert assisted.deduce_need("ezta roto y no ez zeguro", True, False) is None     # dos familias: no se deduce
    # las palabras del español no cuentan mientras el idioma activo trae su tabla
    assert assisted.deduce_need("saber si es seguro", True, False) is None
    # los códigos de las necesidades son del programa: la tabla no inventa uno, y el que no nombra queda sin palabras
    assert set(assisted.need_words(True)) == set(assisted.NEED_CODES[True])
    assert assisted.need_words(True)["entender"] == () == assisted.need_words(True)["rapido"]
    # la tabla que el idioma no trae sale del español (aquí, la de «sin sistema»)
    assert assisted.deduce_need("quiero ordenar la idea", False, False) == "ordenar-idea"
    idioma.usar("es")
    assert assisted.deduce_need("kiero zaber zi ez zeguro", True, False) is None
    assert assisted.deduce_need("saber si es seguro", True, False) == "seguridad"


def test_las_palabras_del_objetivo_en_espanol_son_las_de_la_1_7():
    """La tabla salió del código tal cual: mismas necesidades, mismas palabras y en el mismo orden."""
    con, sin = assisted.need_words(True), assisted.need_words(False)
    assert list(con) == ["seguridad", "base-de-datos", "entender", "documentar", "arreglar", "ordenar", "rapido",
                         "probado", "agregar", "renovar"] and list(sin) == ["ordenar-idea", "especificar", "construir"]
    assert con["seguridad"] == ("la seguridad", "es seguro", "es segura", "sea seguro", "sea segura", "vulnerab*",
                                "hacke*", "ataque informatic*", "ataques informatic*")
    assert con["arreglar"] == ("arregl*", "falla", "fallando", "error*", "bug*", "no funciona*", "se cae*")
    assert sin["ordenar-idea"] == ("ordenar la idea", "aclarar*", "idea", "ideas")
    assert sum(len(words) for words in {**con, **sin}.values()) == 66


# ------------------------------------------------------------------ 8.5 · R4: «y» pasa a «e»
def test_la_y_cambia_segun_la_regla_de_cada_idioma(idioma_falso):
    casos = {("a", "b"): "a y b", ("a", "b", "c"): "a, b y c", ("a", "impacto"): "a e impacto", ("a", "Índice"): "a e Índice",
             ("a", "hilo"): "a e hilo", ("a", "hielo"): "a y hielo", ("a", "«índice»"): "a e «índice»",
             ("a", "`informe.md`"): "a e `informe.md`", ("a", "yate"): "a y yate", ("solo",): "solo"}
    for items, dicho in casos.items():
        assert assisted._and(items) == dicho
    idioma.usar("zz")
    # sin tabla propia rige la del español, y la frase es un texto entero del idioma activo
    assert assisted._and(["a", "impacto"]) == zz("a e impacto") and assisted._and(["a", "b", "c"]) == zz("a, b y c")
    vocabulario_zz({"y_cambia": {"ante": []}})                           # un idioma donde «y» no cambia nunca
    assert assisted._and(["a", "impacto"]) == zz("a y impacto")
    vocabulario_zz({"y_cambia": {"ante": ["b"], "salvo": ["bu"]}})       # y uno con otra regla
    assert assisted._and(["a", "barco"]) == zz("a e barco") and assisted._and(["a", "buque"]) == zz("a y buque")
    idioma.usar("es")
    assert assisted._and(["a", "barco"]) == "a y barco"                  # la regla de otro idioma no toca al español


# ------------------------------------------------------------------ 8.5 · R6: «sácala» o «sácalo»
def test_el_nombre_que_no_se_lee_es_una_frase_entera_por_caso(idioma_falso):
    base = " cuyo nombre tiene letras que EncoreLab no puede leer"
    casos = {
        ("carpeta", None): f"hay una carpeta{base}. Cámbiale el nombre o sácala de la carpeta",
        ("carpeta", "src/año"): f"hay una carpeta{base}, en la carpeta src/año. Cámbiale el nombre o sácala de la carpeta",
        ("carpeta", ""): f"hay una carpeta{base}, en la carpeta principal del proyecto. Cámbiale el nombre o sácala de la carpeta",
        ("archivo", None): f"hay un archivo{base}. Cámbiale el nombre o sácalo de la carpeta",
        ("archivo", "src/cobros"): f"hay un archivo{base}, en la carpeta src/cobros. Cámbiale el nombre o sácalo de la carpeta",
        ("archivo", ""): f"hay un archivo{base}, en la carpeta principal del proyecto. Cámbiale el nombre o sácalo de la carpeta",
    }
    for found, dicho in casos.items():                                   # en español, lo mismo que decía la 1.7.0
        assert assisted._odd_name_words(found) == dicho
    assert assisted._odd_name_words(None) == casos[("archivo", None)]
    idioma.usar("zz")
    for found, dicho in casos.items():                                   # en otro idioma, un solo texto: nada armado por pedazos
        assert assisted._odd_name_words(found) == zz(dicho)


# ------------------------------------------------------------------ 8.3 · R3: por qué se detuvo una etapa
def sin_codigo(route):
    """Como la 1.7.0: el motivo de la detención es solo la frase."""
    for stage in route["stages"]:
        if stage.get("stopped"):
            stage["stopped"].pop("cause", None)


def test_el_error_inesperado_de_la_preparacion_se_reconoce_por_su_codigo(tmp_path, monkeypatch, idioma_falso):
    """La ruta se detiene en un idioma y se retoma en otro: antes, que era un error del programa se sabía porque el
    motivo empezaba con una frase en el idioma activo, y en otro idioma se ofrecían las salidas equivocadas."""
    from encorelab import security
    root = sub(tmp_path, "proyecto")
    accepted(root, "saber si mi sistema de ventas es seguro")
    with monkeypatch.context() as patch:
        patch.setattr(security, "run", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("boom")))
        res = start(root)
    frase = ("EncoreLab tuvo un error inesperado al preparar el escaneo de seguridad. El detalle técnico, para quien "
             "lo revise: RuntimeError: boom")
    stopped = stage_of(root)["stopped"]
    assert res["why"] == frase == stopped["why"]                         # la frase se guarda igual que en la 1.7.0
    assert stopped["cause"] == {"code": "preparacion-error", "step": "security", "detail": "RuntimeError: boom"}
    en_es = assisted.next_step(root, AGENTS_ROOT)
    (bloque_es,) = pasted(en_es["text"])
    assert bloque_es.splitlines() == [
        "La etapa 1 (El Sereno) no pudo empezar: EncoreLab tuvo un error inesperado al preparar el escaneo de seguridad.",
        assisted._ERROR_WAYS]
    assert "RuntimeError: boom" not in bloque_es and "RuntimeError: boom." in en_es["text"]     # el detalle, al agente
    # lo que guardó la 1.7.0 (la frase sola, en español) se dice exactamente igual
    como_la_1_7(root, sin_codigo)
    assert "cause" not in stage_of(root)["stopped"] and assisted.next_step(root, AGENTS_ROOT) == en_es
    # y en otro idioma: se ofrecen las salidas del error, el detalle sigue aparte y el motivo se dice con el texto de hoy
    for guardado in ("solo la frase", "con su código"):
        if guardado == "con su código":
            route = assisted.load(root)
            route["stages"][0]["stopped"]["cause"] = stopped["cause"]
            assisted.save(root, route)
        hablar(monkeypatch, "zz")
        paso = assisted.next_step(root, AGENTS_ROOT)
        assert paso["step"] == "detenida" and assisted._ERROR_WAYS in paso["text"] and assisted._ERROR_WAYS.startswith("⟦")
        assert zz(en_espanol("assisted.next_blocking.si_quiere_intentarlo_de_nuevo")) in paso["text"], guardado
        bloque = paso["text"].split("<<<\n")[1].split("\n>>>")[0]
        assert "RuntimeError: boom" not in bloque and "RuntimeError: boom." in paso["text"]
        if guardado == "con su código":
            assert paso["why"] == (f"{zz('EncoreLab tuvo un error inesperado al preparar')} {zz('el escaneo de seguridad')}."
                                   f" {zz('El detalle técnico, para quien lo revise:')} RuntimeError: boom")
            assert paso["why"] in assisted.status_view(root, AGENTS_ROOT)["text"]
        else:
            assert paso["why"] == frase and "al preparar el escaneo de seguridad." in bloque
        hablar(monkeypatch, "es")
    assert assisted.next_step(root, AGENTS_ROOT) == en_es                # de vuelta en español, lo mismo que al principio
    assert start(root)["ok"]                                             # y el reintento empieza la etapa


def test_el_paso_de_la_preparacion_que_fallo_se_reconoce_por_su_codigo(tmp_path, monkeypatch, idioma_falso):
    from encorelab import security
    root = sub(tmp_path, "proyecto")
    accepted(root, "saber si mi sistema de ventas es seguro")
    with monkeypatch.context() as patch:
        patch.setattr(security, "run", lambda *a, **k: (_ for _ in ()).throw(OSError("disco lleno")))
        res = start(root)
    frase = "la preparación «security» falló: disco lleno"
    stopped = stage_of(root)["stopped"]
    assert res["why"] == frase == stopped["why"]
    assert stopped["cause"] == {"code": "preparacion-fallo", "step": "security", "detail": "disco lleno"}
    en_es = assisted.next_step(root, AGENTS_ROOT)
    assert pasted(en_es["text"])[0].splitlines()[0] == (
        "La etapa 1 (El Sereno) no pudo empezar: falló la revisión que EncoreLab hace antes de empezar (la que busca "
        "riesgos de seguridad conocidos).")
    como_la_1_7(root, sin_codigo)                                        # la 1.7.0: la frase sola
    assert assisted.next_step(root, AGENTS_ROOT) == en_es
    hablar(monkeypatch, "zz")
    paso = assisted.next_step(root, AGENTS_ROOT)
    bloque = paso["text"].split("<<<\n")[1].split("\n>>>")[0]
    # a la persona, en simple y con el nombre llano del paso; el mensaje del sistema, aparte, para el agente
    assert zz("falló la revisión que EncoreLab hace antes de empezar") in bloque and assisted.PREP_SAYS["security"] in bloque
    assert "disco lleno" not in bloque and "«security»" not in bloque and "disco lleno." in paso["text"]
    assert paso["why"] == zz("la preparación «security» falló:") + " disco lleno"


def test_los_demas_motivos_del_programa_se_dicen_en_el_idioma_de_hoy(tmp_path, monkeypatch, idioma_falso):
    # la etapa que no empezó porque su agente ya no viene en el catálogo
    from tests.test_medida17 import fake_catalogue
    root = sub(tmp_path, "sin-agente")
    accepted(root, "saber si es seguro")
    res = start(root, fake_catalogue(tmp_path / "catalogo", ["encore-scout"]))
    gone = "necesita a encore-sereno, que ya no viene en este catálogo de EncoreLab"
    assert res["why"] == gone and stage_of(root)["stopped"]["cause"] == {"code": "agente-retirado", "agent": "encore-sereno"}
    assert f"no pudo empezar: {gone}" in assisted.status_view(root, AGENTS_ROOT)["text"]
    hablar(monkeypatch, "zz")
    assert zz(gone) in assisted.status_view(root, AGENTS_ROOT)["text"]
    assert assisted.next_step(root, AGENTS_ROOT)["why"] == zz(gone)
    hablar(monkeypatch, "es")
    # el handoff que detiene la etapa sin decir por qué: el motivo lo pone el programa
    root = sub(tmp_path, "sin-motivo")
    accepted(root, "saber si mi sistema de ventas es seguro")
    start(root)
    res = close(root, deliver(root, "encore-sereno", [], status="blocked", summary=""))
    stopped = stage_of(root)["stopped"]
    assert res["why"] == "sin motivo escrito" == stopped["why"] and stopped["cause"] == {"code": "sin-motivo"}
    assert "why_full" not in stopped
    for guardado in (None, sin_codigo):                                  # con su código, y como lo dejó la 1.7.0
        if guardado:
            como_la_1_7(root, guardado)
        hablar(monkeypatch, "zz")
        paso = assisted.next_step(root, AGENTS_ROOT)
        assert paso["why"] == zz("sin motivo escrito") and "sin motivo escrito⟧." in paso["text"].split("<<<\n")[1]
        hablar(monkeypatch, "es")
        assert assisted.next_step(root, AGENTS_ROOT)["why"] == "sin motivo escrito"
    # el motivo que escribe un agente no tiene código y se muestra como quedó, en cualquier idioma
    start(root)
    close(root, deliver(root, "encore-sereno", [], status="blocked", open_questions=["¿Quién puede ver los cobros?"]))
    assert "cause" not in stage_of(root)["stopped"]
    hablar(monkeypatch, "zz")
    assert assisted.next_step(root, AGENTS_ROOT)["why"] == "¿Quién puede ver los cobros?"
    # un código que este programa no conoce (lo escribió una versión posterior): vale la frase guardada
    route = assisted.load(root)
    route["stages"][0]["stopped"].update(why="otra cosa", cause={"code": "del-futuro"})
    assisted.save(root, route)
    assert assisted.next_step(root, AGENTS_ROOT)["why"] == "otra cosa"


# ------------------------------------------------------------------ 8.3 · R3: los avisos de la propuesta
def test_cada_aviso_del_motor_sale_con_su_codigo_y_la_frase_se_arma_de_el():
    vistos = set()
    casos = [engine(need="ordenar", kind="cambios"), engine(need="ordenar", kind="cambios", edits_allowed=True),
             engine(need="rapido"), engine(need="seguridad", kind="cambios"), engine(need="seguridad", extras=["base-de-datos"]),
             engine(need="ordenar-idea", has_system=False, tienes="sistema-fuera"),
             engine(need="arreglar", kind="cambios", exclude=["encore-debugger"]),
             engine(need="rapido", exclude=["encore-performance"], kind="cambios")]
    for inputs in casos:
        res = assisted.build_route(inputs)
        assert len(res["notices"]) == len(res["notice_codes"]) and all(isinstance(n, str) and n for n in res["notices"])
        assert [assisted.notice_words(code) for code in res["notice_codes"]] == res["notices"]
        vistos |= {code["code"] for code in res["notice_codes"]}
    assert {"cambios", "aplica", "medir", "tipo", "idea", "quitar", "sin-cambios"} <= vistos
    # los códigos no llevan texto: solo claves del programa
    assert assisted.build_route(engine(need="seguridad", kind="cambios"))["notice_codes"] == [
        {"code": "tipo", "dado": "informe", "pedido": "cambios"}]
    assert assisted.notice_words({"code": "tope", "agent": "encore-dba"}) == (
        "no cabe El Bodeguero: una ruta lleva hasta 3 etapas y 8 agentes")
    assert assisted.notice_words({"code": "del-futuro"}) is None and assisted.notice_words("suelto") is None


def test_el_aviso_de_cambios_se_reconoce_por_su_codigo_en_otro_idioma(tmp_path, monkeypatch, idioma_falso):
    """Lo que el agente sabe del permiso (`PERMISSION_YOU`) se buscaba con la frase del aviso como clave: con la
    propuesta armada en un idioma y leída en otro, el PARA TI salía sin esa parte."""
    root = sub(tmp_path, "proyecto")
    interview(root, NEUTRAL, necesitas="arreglar", resultado="cambios")
    res = assisted.do_propose(root, AGENTS_ROOT)
    version = assisted.load(root)["versions"][-1]
    assert res["notices"] == [assisted.N_CAMBIOS] == version["notices"]          # la frase se guarda como en la 1.7.0
    assert version["notice_codes"] == [{"code": "cambios"}]                      # y, aparte, su código
    en_es = assisted.next_step(root, AGENTS_ROOT)
    permiso_es = assisted.PERMISSION_YOU[assisted.N_CAMBIOS]
    assert permiso_es in en_es["text"] and f"Aviso: {assisted.N_CAMBIOS}\n" in en_es["text"]
    for guardado in ("con su código", "como la 1.7.0"):
        if guardado == "como la 1.7.0":
            como_la_1_7(root, lambda route: [v.pop("notice_codes", None) for v in route["versions"]])
            assert assisted.next_step(root, AGENTS_ROOT) == en_es            # en español, lo mismo
        hablar(monkeypatch, "zz")
        paso = assisted.next_step(root, AGENTS_ROOT)
        assert zz(permiso_es) == assisted.PERMISSION_YOU[assisted.N_CAMBIOS] and zz(permiso_es) in paso["text"], guardado
        # el aviso se le muestra a la persona con el texto de hoy, no con la frase que quedó guardada
        assert assisted.notices_today(assisted.load(root)["versions"][-1]) == [assisted.N_CAMBIOS]
        assert assisted.notice_codes(assisted.load(root)["versions"][-1]) == ["cambios"]
        hablar(monkeypatch, "es")


def test_los_avisos_que_guardo_una_version_anterior_se_siguen_entendiendo(idioma_falso):
    es = {clave: en_espanol(f"assisted.{clave}") for clave in ("n_cambios", "n_aplica", "n_medir", "n_idea", "n_sinbase")}
    suelto = "te entrego un informe, no cambios: en esta versión ese trabajo no entrega cambios"
    antiguo = "este proyecto ya permite cambios (allowLegacyEdits): se aplican si pasan sus pruebas"
    antiguo_no = "los cambios quedan preparados: para aplicarlos hay que poner allowLegacyEdits en true"
    version = {"notices": [es["n_cambios"], es["n_medir"], suelto, antiguo, antiguo_no, es["n_idea"], es["n_sinbase"], es["n_aplica"]]}
    assert assisted.notice_codes(version) == ["cambios", "medir", None, "aplica", "cambios", "idea", "sin-base", "aplica"]
    assert assisted.notices_today(version) == [es["n_cambios"], es["n_medir"], suelto, es["n_aplica"], es["n_cambios"],
                                               es["n_idea"], es["n_sinbase"], es["n_aplica"]]
    idioma.usar("zz")                                                    # los fijos, con el texto de hoy; el otro, como quedó
    assert assisted.notice_codes(version) == ["cambios", "medir", None, "aplica", "cambios", "idea", "sin-base", "aplica"]
    assert assisted.notices_today(version) == [zz(es["n_cambios"]), zz(es["n_medir"]), suelto, zz(es["n_aplica"]),
                                               zz(es["n_cambios"]), zz(es["n_idea"]), zz(es["n_sinbase"]), zz(es["n_aplica"])]
    # una lista de códigos que no calza con la de frases (un archivo tocado a mano) no se usa
    assert assisted.notice_codes({"notices": [suelto], "notice_codes": []}) == [None]
    assert assisted.notices_today({"notices": [suelto], "notice_codes": "roto"}) == [suelto]
    assert assisted.notices_today({}) == [] == assisted.notice_codes({"notices": None})


# ------------------------------------------------------------------ 8.3 · R3: la frase dentro del encargo
def test_el_encargo_de_velocidad_guarda_una_marca_y_no_una_frase(tmp_path, monkeypatch, idioma_falso):
    """Sin oportunidad de costo, el comienzo del encargo se cambiaba buscando la frase «Trabaja la oportunidad…» del
    idioma activo dentro del encargo guardado: con la ruta aceptada en otro idioma no se encontraba, y el encargo
    salía con la oportunidad vacía."""
    def hasta_la_etapa_2(nombre, verbo, cambiar=None):
        root = sub(tmp_path, nombre)
        accepted(root, "el sistema está muy lento")                      # se acepta en español
        if cambiar:
            como_la_1_7(root, cambiar)
        start(root)
        close(root, opportunities(root, ("OPP-001",), (verbo,)))
        return root

    assert assisted.FICHAS["encore-performance"]["brief"].startswith("{trabajo} Deja siempre `transformation.md`")
    propio_es = en_espanol("assisted.perf_own").replace("{contexto}", "ventas")
    trabajo_es = en_espanol("assisted.perf_work")
    # sin oportunidad de costo, empezando en otro idioma
    root = hasta_la_etapa_2("sin-costo", "restructure")
    assert stage_of(root, 2)["brief"].startswith("{trabajo} ")
    hablar(monkeypatch, "zz")
    brief = start(root)["brief"]
    assert zz(en_espanol("assisted.perf_own")).replace("{contexto}", "ventas") in brief
    assert "Trabaja la oportunidad" not in brief and "{trabajo}" not in brief and "{oportunidad}" not in brief
    # con oportunidad de costo
    hablar(monkeypatch, "es")
    root = hasta_la_etapa_2("con-costo", "optimize")
    hablar(monkeypatch, "zz")
    brief = start(root)["brief"]
    assert zz(trabajo_es).replace("{contexto}", "ventas").replace("{oportunidad}", "OPP-001") in brief and "{trabajo}" not in brief
    # la ruta que aceptó la 1.7.0 trae la frase en español en vez de la marca: se sigue entendiendo, en los dos idiomas
    def frase_en_vez_de_marca(route):
        stage = route["stages"][1]
        stage["brief"] = stage["brief"].replace("{trabajo}", trabajo_es)
        assert stage["brief"].startswith("Trabaja la oportunidad {oportunidad} del contexto «{contexto}».")

    for activo, propio in (("es", propio_es), ("zz", zz(en_espanol("assisted.perf_own")).replace("{contexto}", "ventas"))):
        hablar(monkeypatch, "es")
        root = hasta_la_etapa_2(f"antigua-{activo}", "restructure", frase_en_vez_de_marca)
        hablar(monkeypatch, activo)
        brief = start(root)["brief"]
        assert propio in brief and "Trabaja la oportunidad" not in brief and "{oportunidad}" not in brief, activo
    hablar(monkeypatch, "es")
    root = hasta_la_etapa_2("antigua-con-costo", "optimize", frase_en_vez_de_marca)
    assert "Trabaja la oportunidad OPP-001 del contexto «ventas»." in start(root)["brief"]


def test_que_no_hay_permiso_se_lee_de_un_dato_y_no_de_la_frase_del_encargo(tmp_path, monkeypatch, idioma_falso):
    """La línea «deja los cambios aparte» del encargo dependía de encontrar la frase del permiso, en el idioma activo,
    dentro del encargo guardado."""
    def en_la_etapa_que_cambia(nombre, permitido):
        root = sub(tmp_path, nombre)
        allow_edits(root, permitido)
        accepted(root, NEUTRAL, necesitas="arreglar", resultado="cambios")
        start(root)
        close(root, fulfil(root, stage_of(root, 1)))
        return root, start(root)["brief"]

    for permitido in (False, True):
        root, brief = en_la_etapa_que_cambia(f"permiso-{permitido}", permitido)
        stage = stage_of(root, 2)
        assert stage["edits_allowed"] is permitido and "edits_allowed" not in stage_of(root, 1)
        assert (f"\n- {assisted.APART_BRIEF}\n" in brief) is (not permitido)
        aparte_es = assisted.APART_BRIEF
        hablar(monkeypatch, "zz")                                        # la misma etapa, retomada en otro idioma
        assert (f"\n- {zz(aparte_es)}\n" in assisted.next_step(root, AGENTS_ROOT)["brief"]) is (not permitido)
        # la etapa que empezó con la 1.7.0 no trae el dato: se busca la frase, que quedó en español
        como_la_1_7(root, lambda route: route["stages"][1].pop("edits_allowed"))
        assert (f"\n- {zz(aparte_es)}\n" in assisted.next_step(root, AGENTS_ROOT)["brief"]) is (not permitido)
        hablar(monkeypatch, "es")
        assert assisted.next_step(root, AGENTS_ROOT)["brief"] == brief   # y en español, el mismo encargo de siempre


# ------------------------------------------------------------------ 8.3 · R3: el motivo que escribe el programa al archivar
def test_la_ruta_que_archiva_el_ciclo_guarda_su_codigo(tmp_path, monkeypatch, idioma_falso):
    root = sub(tmp_path, "proyecto")
    interview(root, "saber si mi sistema de ventas es seguro")
    archivada = assisted.retire_draft(root)
    (evento,) = [e for e in json.loads(archivada.read_text(encoding="utf-8"))["events"] if e["type"] == "left"]
    assert (evento["by"], evento["code"], evento["reason"]) == ("kernel", "ciclo", "se abrió el ciclo del proyecto")
    dice = "la ruta se archivó porque se abrió el ciclo del proyecto"
    antiguo = {"type": "left", "by": "kernel", "reason": "se abrió el ciclo del proyecto"}       # así lo dejó la 1.7.0
    assert assisted._event_words(evento) == dice == assisted._event_words(antiguo)
    idioma.usar("zz")
    hoy = zz("la ruta se archivó porque " + zz("se abrió el ciclo del proyecto"))
    assert assisted._event_words(evento) == hoy == assisted._event_words(antiguo)
    assert assisted._event_words({"type": "left", "by": "kernel"}) == hoy            # sin motivo: el de siempre
    # un motivo que no es el del programa se muestra como quedó
    assert assisted._event_words({"type": "left", "by": "kernel", "reason": "otro"}) == zz("la ruta se archivó porque otro")


# ------------------------------------------------------------------ 8.3 · R3: la ruta dañada
def test_la_ruta_danada_se_avisa_con_un_dato_y_no_con_su_rotulo(tmp_path, idioma_falso):
    from encorelab.state.machine import StateMachine
    from tests.test_medida17 import route_file
    root = sub(tmp_path, "proyecto")
    write_route(root, "en-curso", stages=[("encore-scout", "en-curso")])
    sana = assisted.resume_info(root, StateMachine(root).state)
    assert sana and "damaged" not in sana
    route_file(root).write_text("{ esto no es un archivo de ruta", encoding="utf-8")
    info = assisted.resume_info(root, StateMachine(root).state)
    assert (info["damaged"], info["label"], info["open"]) == (True, "dañada", False)
    idioma.usar("zz")
    info = assisted.resume_info(root, StateMachine(root).state)
    assert info["damaged"] is True and info["label"] == zz("dañada")     # el rótulo cambia con el idioma; el dato, no


# ------------------------------------------------------------------ 8.2 · R4 y R6: el filtro de nombres internos
PROPIO = ("", ("D-003", "D-002", "D-001"))         # lo que el filtro sabe del proyecto: sus códigos de decisión
FILTRADO = {                                       # texto de un agente -> lo que lee la persona (lo mismo que en la 1.7.0)
    "Revisa el archivo .encorelab/state.json y corre encorelab medida start.":
        "Revisa un archivo interno de EncoreLab y corre un comando de EncoreLab.",
    "Viene del archivo .encorelab/state.json.": "Viene de un archivo interno de EncoreLab.",
    "Mira su archivo .encorelab/state.json": "Mira su archivo interno de EncoreLab",
    "Mira su fichero .encorelab/state.json": "Mira un archivo interno de EncoreLab",
    "Quedan los archivos .encorelab/state.json, .encorelab/resume.json y _encore_sdd/claims/encore-scout.jsonl":
        "Quedan 3 archivos internos de EncoreLab",
    "Quedan sus tres archivos .encorelab/state.json y .encorelab/resume.json.": "Quedan sus 2 archivos internos de EncoreLab.",
    "Usa este comando encorelab facts y después el otro comando encorelab resume":
        "Usa este comando de EncoreLab y después el otro comando de EncoreLab",
    "Usa los comandos encorelab facts y encorelab resume.": "Usa 2 comandos de EncoreLab.",
    "Corre estos comandos encorelab facts y encorelab resume y luego avisa.": "Corre estos 2 comandos de EncoreLab y luego avisa.",
    "Depende del comando encorelab facts.": "Depende de un comando de EncoreLab.",
    "Falta dar allowLegacyEdits": "Falta dar el permiso para aplicar cambios",
    "Depende de allowLegacyEdits y se suma al permiso allowLegacyEdits.":
        "Depende del permiso para aplicar cambios y se suma al permiso para aplicar cambios.",
    "Cambia la opción allowLegacyEdits.": "Cambia la opción del permiso para aplicar cambios.",
    "Pregúntale al agente encore-scout o a ese agente encore-raro; lo hizo encore-sereno.":
        "Pregúntale a El Sapo o a ese agente; lo hizo El Sereno.",
    "Lo dijo del agente encore-inexistente.": "Lo dijo de un agente.",
    "Falta revisar D-001.": "Falta revisar una decisión anotada.",
    "Mira la decisión D-001 y las decisiones D-002 y D-003.": "Mira 3 decisiones anotadas.",
    "Esta decisión D-002 quedó anotada.": "Esta decisión quedó anotada.",
    "La D-001 ya quedó anotada.": "Una decisión ya quedó anotada.",
    "Sus decisiones D-001 y D-002 quedaron anotadas.": "Sus 2 decisiones quedaron anotadas.",
    "Elige D-001 o D-002.": "Elige una de 2 decisiones anotadas.",
    "Elige D-001 o D-002 ya anotadas.": "Elige una de 2 decisiones ya anotadas.",
    "Sale de las decisiones D-001 o D-002, que ya quedaron anotadas.": "Sale de una de 2 decisiones anotadas, que ya quedaron anotadas.",
    "Está en la carpeta .encorelab y viene de la carpeta .encorelab/respaldos":
        "Está en la carpeta interna de EncoreLab y viene de la carpeta interna de EncoreLab",
    "Mira p. ej. el archivo .encorelab/state.json. el comando encorelab facts sirve.":
        "Mira p. ej. un archivo interno de EncoreLab. Un comando de EncoreLab sirve.",
    "La carpeta encore-tienda y el repositorio encore-web son tuyos.": "La carpeta encore-tienda y el repositorio encore-web son tuyos.",
}


def test_el_filtro_en_espanol_dice_lo_mismo_que_en_la_1_7():
    for dicho, leido in FILTRADO.items():
        assert assisted._person_words(dicho, PROPIO) == leido


def test_el_vocabulario_del_filtro_no_esta_en_el_codigo():
    """Artículos, determinantes, contracciones, números, la «y» de una lista y las palabras que van antes de un nombre
    interno son del idioma: están en `lectura/assisted.json`, y con otra tabla el filtro lee otra gramática."""
    tabla = idioma.lectura("assisted.filtro")
    assert {"determinantes", "articulos", "contracciones", "numeros", "entre_dos", "una_u_otra", "sigue_la_frase",
            "abreviaturas", "no_es_un_agente", "archivo", "comando", "carpeta", "permiso", "agente", "decision",
            "detras", "se_juntan"} == set(tabla)
    for viejo in ("_DETS", "_NUMS", "_ARTICLES", "_CONTRACTED", "_LIST_SEP", "_STOP_WORD", "_NOT_AN_AGENT",
                  "_ABBREVIATIONS", "_ALREADY_NOTED", "_PERMISSION_ARTICLE", "_MANY", "NEED_WORDS"):
        assert not hasattr(assisted, viejo), viejo
    # sin vocabulario el filtro igual saca los nombres internos: solo deja en su lugar las palabras de alrededor
    vacio = dict(assisted._grammar())
    assert assisted._alt([]) == "(?!)" and re.search(assisted._alt([]), "cualquier cosa") is None
    assert assisted._alt(["de", "de la terminal", "de"]) == r"de\ la\ terminal|de" and vacio["key"]


def test_el_filtro_lee_con_la_gramatica_del_idioma_activo(idioma_falso):
    idioma.usar("zz")
    # el idioma que no trae su tabla usa la del español, y lo que pone es una frase entera del idioma activo
    assert assisted._person_words("Mira su archivo .encorelab/state.json", PROPIO) == "Mira " + zz("su archivo interno de EncoreLab")
    assert assisted._person_words("Usa estos dos comandos: encorelab facts y encorelab resume.", PROPIO) == (
        "Usa " + zz("estos 2 comandos de EncoreLab") + ".")
    assert assisted._person_words("Depende de allowLegacyEdits.") == "Depende " + zz("del permiso para aplicar cambios") + "."
    assert assisted._person_words("Elige D-001 o D-002 ya anotadas.", PROPIO) == "Elige " + zz("una de 2 decisiones") + " ya anotadas."
    assert assisted._person_words("Esta decisión D-002 quedó anotada.", PROPIO) == zz("Esta decisión") + " quedó anotada."
    # con su propia tabla, la gramática es la suya: otros determinantes, otra contracción, otros nombres, otra «y»
    vocabulario_zz({"filtro": {
        "determinantes": {"de_uno": ["ze", "zu", "zel"], "de_varios": ["zes", "zus"]},
        "articulos": ["ze", "zes", "zel"], "contracciones": {"zel": "zde"}, "numeros": ["zdos"],
        "entre_dos": ["zy", "zo"], "una_u_otra": ["zo"], "sigue_la_frase": ["zy", "zluego"], "abreviaturas": ["zej"],
        "no_es_un_agente": ["zcarpeta"],
        "archivo": {"nombres": {"zarchivo": "zarchivoz"}, "mismo_nombre": ["zarchivo"], "antes": ["zmismo"], "despues": ["zinterno"]},
        "comando": {"nombres": {"zcomando": "zcomandoz"}, "antes": [], "despues": []},
        "carpeta": {"nombres": ["zcarpeta"]},
        "permiso": {"se_quedan": ["zopcion"], "preposiciones": ["zde", "za"], "determinantes": ["ze"], "nombres": ["zpermiso"],
                    "con_de": ["zde"], "con_a": ["za"]},
        "agente": {"determinantes": ["ze", "zel", "zese"], "nombres": ["zagente"]},
        "decision": {"nombres": ["zdecision", "zdecisionez"], "despues": [], "numero": [], "articulos": ["ze"], "ya_dicho": ["zanotad"]}}})
    casos = {
        "Mira ze zmismo zarchivo zinterno .encorelab/state.json": "Mira " + zz("un archivo interno de EncoreLab"),
        "Viene zel zarchivo .encorelab/state.json": "Viene zde " + zz("un archivo interno de EncoreLab"),
        "Mira zu zarchivo .encorelab/state.json": "Mira " + zz("zu archivo interno de EncoreLab"),
        "Mira zus zdos zarchivoz .encorelab/state.json zy .encorelab/resume.json": "Mira " + zz("zus 2 archivos internos de EncoreLab"),
        "Usa zes zcomandoz encorelab facts zy encorelab resume zluego avisa": "Usa " + zz("2 comandos de EncoreLab") + " zluego avisa",
        "Depende zde allowLegacyEdits zy va za ze zpermiso allowLegacyEdits":
            "Depende " + zz("del permiso para aplicar cambios") + " zy va " + zz("al permiso para aplicar cambios"),
        "Cambia zopcion allowLegacyEdits": "Cambia " + zz("zopcion del " + zz("permiso para aplicar cambios")),
        "Pregunta zel zagente encore-scout o a zese zagente encore-raro": "Pregunta zde " + zz("El Sapo") + " o a " + zz("zese agente"),
        "Elige D-001 zo D-002": "Elige " + zz("una de 2 decisiones anotadas"),
        "Mira zu zdecision D-002 zanotada": "Mira " + zz("zu decisión") + " zanotada",
        "Mira zej. ze zarchivo .encorelab/state.json. ze zcomando encorelab facts": (
            "Mira zej. " + zz("un archivo interno de EncoreLab") + ". " + zz("un comando de EncoreLab")),
        "La zcarpeta encore-tienda es tuya": "La zcarpeta encore-tienda es tuya",
    }
    for dicho, leido in casos.items():
        assert assisted._person_words(dicho, PROPIO) == leido, dicho
    # y la gramática del español ya no cuenta: los nombres internos se van igual, las palabras de alrededor se quedan
    assert assisted._person_words("Viene del archivo .encorelab/state.json", PROPIO) == (
        "Viene del archivo " + zz("un archivo interno de EncoreLab"))
    assert assisted._person_words("Mira las decisiones D-001 y D-002", PROPIO) == (
        "Mira las decisiones " + zz("una decisión anotada") + " y " + zz("una decisión anotada"))
    # de vuelta en español, todo como siempre: las tablas no se mezclan ni quedan pegadas de un idioma a otro
    idioma.usar("es")
    for dicho, leido in FILTRADO.items():
        assert assisted._person_words(dicho, PROPIO) == leido
    assert assisted._person_words("Viene zel zarchivo .encorelab/state.json", PROPIO) == "Viene zel zarchivo un archivo interno de EncoreLab"


# ------------------------------------------------------------------ 8.5 · R6: uniones a mano y plurales por pedazos
def test_el_resumen_de_la_propuesta_es_una_frase_entera_por_caso(idioma_falso):
    sapo, alma = assisted.ficha_text("encore-scout"), assisted.ficha_text("encore-extract-soul")
    viejo, detective = assisted.ficha_text("encore-archaeologist"), assisted.ficha_text("encore-detective")
    una = "Una etapa: El Sereno revisa qué riesgos de seguridad tiene el sistema. Al final recibes un informe con los riesgos, qué tan graves son y cómo se arreglan."
    dos = (f"Dos etapas. Primero {sapo['alias']} {sapo['why']}; después {alma['alias']} {alma['why']}. "
           f"Al final recibes {alma['delivers']}.")
    tres = (f"Tres etapas. Primero {sapo['alias']} {sapo['why']}; después {viejo['alias']} {viejo['why']}; al final "
            f"{detective['alias']} {detective['why']}. Al final recibes {detective['delivers']}.")
    assert assisted._summary(["encore-sereno"]) == una                    # en español, como en la 1.7.0
    assert assisted._summary(["encore-scout", "encore-extract-soul"]) == dos
    assert assisted._summary(["encore-scout", "encore-archaeologist", "encore-detective"]) == tres
    idioma.usar("zz")
    for nombres in (["encore-sereno"], ["encore-scout", "encore-extract-soul"],
                    ["encore-scout", "encore-archaeologist", "encore-detective"]):
        dicho = assisted._summary(nombres)
        # un solo texto con sus huecos: empieza y termina en sus marcas, y entre un hueco y otro no hay nada del español
        assert dicho.startswith("⟦") and dicho.endswith("⟧") and "; después" in dicho or len(nombres) == 1
        sin_huecos = re.sub(r"⟦[^⟦⟧]*⟧", "@", dicho[1:-1])
        assert "⟦" not in sin_huecos and sin_huecos.count("@") == 2 * len(nombres) + 1, dicho


def test_tu_entrega_o_tus_entregas_es_una_frase_entera(tmp_path, monkeypatch, idioma_falso):
    root = sub(tmp_path, "proyecto")
    accepted(root, "saber si mi sistema de ventas es seguro")
    start(root)
    close(root, deliver(root, "encore-sereno", [SEGURIDAD], claims=True))
    es = assisted.render_final(root, assisted.load(root))
    assert f"Tu entrega quedó en {SEGURIDAD}." in es.splitlines()
    hablar(monkeypatch, "zz")
    assert zz(f"Tu entrega quedó en {SEGURIDAD}.") in assisted.render_final(root, assisted.load(root)).splitlines()
    hablar(monkeypatch, "es")
    # con dos entregas, y con las entregas junto a los cambios preparados
    assert idioma.texto("assisted.render_final.tus_entregas_quedaron_en", placed="x/: a y b") == "Tus entregas quedaron en x/: a y b."
    assert idioma.texto("assisted.render_final.en_esa_misma_carpeta_quedo", and_="a") == " En esa misma carpeta quedó tu entrega: a."
    assert idioma.texto("assisted.render_final.en_esa_misma_carpeta_quedaron", and_="a y b") == (
        " En esa misma carpeta quedaron tus entregas: a y b.")


def test_donde_termina_una_oracion_no_depende_de_las_letras_del_espanol():
    largo = "X" * 80
    # una minúscula después del punto sigue la oración, sea de la lengua que sea; una mayúscula o una cifra la empieza
    for sigue in ("los cobros", "às vezes falha", "ção", "über alles", "ñandú", "élite"):
        texto = f"Revisé p. ej. {sigue} del sistema. {largo}"
        assert assisted._cut_whole(texto, 60) == f"Revisé p. ej. {sigue} del sistema.", sigue
    for empieza in ("Los cobros", "Às vezes", "Über", "3 cosas", "«Así»"):
        assert assisted._cut_whole(f"Revisé todo. {empieza} quedan. {largo}", 20) == "Revisé todo.", empieza
    assert assisted._sentence_ends("Uno. dos. Tres") == [9] and assisted._sentence_ends("Uno.") == [4]


def test_la_pantalla_de_la_ruta_mide_su_columna_con_el_texto_del_idioma(idioma_falso):
    def columnas(texto):
        filas = [line for line in texto.splitlines() if any(line.startswith(f"    {need}") for need, _ in assisted._ABOUT_CAN)]
        assert len(filas) == len(assisted._ABOUT_CAN)
        return {line.index(who) for line, (_, who) in zip(filas, assisted._ABOUT_CAN)}

    assert columnas(assisted.render_about()) == {52}                      # en español, la de siempre: 4 + 48
    idioma.usar("zz")
    (columna,) = columnas(assisted.render_about())                        # en otro idioma, una sola columna y sin pisarse
    assert columna >= 4 + 2 + max(len(need) for need, _ in assisted._ABOUT_CAN)


# ------------------------------------------------------------------ 8.2 · R2: las claves no se traducen
def test_las_claves_que_lee_el_programa_no_salen_de_los_mensajes(idioma_falso):
    """Estados, campos, marcas y nombres de archivo son del programa: con otro idioma activo valen lo mismo."""
    def claves():
        fichas = {name: {k: v for k, v in ficha.items() if k != "brief"} for name, ficha in assisted.FICHAS.items()}
        return {
            "marcas": (assisted.CONTEXT_BEGIN, assisted.CONTEXT_END, assisted.SLASH_MARK, assisted._PERF_MARK),
            "fichas": fichas, "preparacion": dict(assisted.PREP_FILES), "verbos": dict(assisted.VERB_AGENT),
            "necesidades": {need: {k: v for k, v in spec.items()} for need, spec in assisted.NEEDS.items()},
            "codigos": assisted.NEED_CODES, "detienen": tuple(assisted._HALTING), "tipos": assisted.KIND_ORDER,
            "preguntas": list(assisted._all_ids()),
            "valores": {qid: [value for value, _ in q["options"]] for qid, q in assisted.QUESTIONS.items()},
            "huecos": sorted(set(re.findall(r"\{[a-z]+\}", " ".join(f["brief"] for f in assisted.FICHAS.values())))),
        }

    en_es = claves()
    assert "⟦" not in json.dumps(en_es, ensure_ascii=False, default=str)
    idioma.usar("zz")
    assert claves() == en_es
    assert en_es["marcas"] == ("<!-- encorelab:ruta-a-la-medida:inicio -->", "<!-- encorelab:ruta-a-la-medida:fin -->",
                               "{medida}", "{trabajo}")
    assert en_es["huecos"] == ["{bug}", "{contexto}", "{objetivo}", "{oportunidad}", "{out}", "{parte}", "{permiso}",
                               "{trabajo}", "{unidades}"]


TEXTO_GUARDADO = {      # lo que el archivo de ruta guarda como texto para mostrar: queda en el idioma en que se escribió
    "alias", "why", "receives_text", "delivers_text", "brief", "summary", "terms", "notices", "criterion", "question",
    "text", "notes", "reason"}


SE_CALCULA = {"at", "scans", "before"}      # fechas, y huellas de archivos cuyo contenido es texto para la persona


def solo_claves(dato, clave=None):
    """Un archivo de ruta sin sus fechas y sin los textos que guarda para mostrar: queda lo que el programa lee."""
    if isinstance(dato, dict):
        return {k: solo_claves(v, k) for k, v in dato.items()
                if k not in TEXTO_GUARDADO and k not in SE_CALCULA and not k.endswith("_at")}
    if isinstance(dato, list):
        return [solo_claves(v, clave) for v in dato]
    return dato


def distinto(a, b, donde="") -> list:
    """Dónde difieren dos datos leídos de JSON: una línea por cada lugar, con los dos valores."""
    if isinstance(a, dict) and isinstance(b, dict):
        return [linea for k in sorted(set(a) | set(b), key=str)
                for linea in (distinto(a[k], b[k], f"{donde}.{k}") if k in a and k in b else [f"{donde}.{k}: solo en uno"])]
    if isinstance(a, list) and isinstance(b, list) and len(a) == len(b):
        return [linea for i, (x, y) in enumerate(zip(a, b)) for linea in distinto(x, y, f"{donde}[{i}]")]
    return [] if a == b else [f"{donde}: {a!r} != {b!r}"]


FAMILIAS = [("seguridad", {}, "saber si mi sistema de ventas es seguro", {}),
            ("entender", {}, "quiero entender qué hace mi sistema", {"limites": "nada", "modo": "seguidas"}),
            ("ordenar", {}, NEUTRAL, {"necesitas": "ordenar", "resultado": "cambios", "limites": "no-tocar"}),
            ("rapido", {}, "el sistema está muy lento", {}),
            ("arreglar", {}, NEUTRAL, {"necesitas": "arreglar", "resultado": "cambios"}),
            ("ordenar-idea", {"code": False}, "tengo una idea y quiero aclararla", {"tienes": "idea"})]


@pytest.mark.parametrize("nombre, proyecto, objetivo, respuestas", FAMILIAS, ids=[f[0] for f in FAMILIAS])
def test_una_ruta_se_recorre_igual_cambiando_de_idioma_en_cada_paso(tmp_path, monkeypatch, idioma_falso, nombre,
                                                                   proyecto, objetivo, respuestas):
    """La misma ruta, recorrida entera en español y recorrida cambiando de idioma en cada acción del kernel (también a
    mitad de una acción): lo que el programa lee de su archivo (estados, códigos, etapas, archivos, resultados) queda
    idéntico. Lo único que cambia son los textos que guarda para mostrar."""
    from tests.test_medida17 import walk
    en_es = walk(sub(tmp_path, "es", **proyecto), objetivo, [], **respuestas)
    assert en_es["status"] == "terminada" and en_es["success"]["met"] == "si"
    turno = iter(["zz", "es"] * 2000)
    for accion in ("do_answer", "do_propose", "do_accept", "do_start", "do_close", "next_step", "status_view",
                   "render_final", "render_stage_summary", "resume_info"):
        def otra(*args, _real=getattr(assisted, accion), **kw):
            hablar(monkeypatch, next(turno))
            return _real(*args, **kw)
        monkeypatch.setattr(assisted, accion, otra)
    mezclada = walk(sub(tmp_path, "mezclada", **proyecto), objetivo, [], **respuestas)
    assert distinto(solo_claves(mezclada), solo_claves(en_es)) == []
    assert [(s["agent"], s["status"], s["result"]) for s in mezclada["stages"]] == [
        (s["agent"], s["status"], s["result"]) for s in en_es["stages"]]
    assert "⟦" not in json.dumps(solo_claves(mezclada), ensure_ascii=False)     # ningún texto del idioma quedó como clave


def test_el_bloque_de_contexto_se_encuentra_por_sus_marcas_en_cualquier_idioma(tmp_path, monkeypatch, idioma_falso):
    root = sub(tmp_path, "proyecto")
    hablar(monkeypatch, "zz")
    accepted(root, "saber si mi sistema de ventas es seguro")             # el bloque se escribe en un idioma
    contexto = assisted._context_file(root)
    primero = contexto.read_text(encoding="utf-8")
    assert primero.count(assisted.CONTEXT_BEGIN) == primero.count(assisted.CONTEXT_END) == 1 and "⟦" in primero
    hablar(monkeypatch, "es")
    assisted.write_context_block(root, assisted.load(root))               # y se reemplaza en otro
    segundo = contexto.read_text(encoding="utf-8")
    assert segundo.count(assisted.CONTEXT_BEGIN) == segundo.count(assisted.CONTEXT_END) == 1
    fuera = lambda texto: (texto.split(assisted.CONTEXT_BEGIN)[0], texto.split(assisted.CONTEXT_END)[1])     # noqa: E731
    assert fuera(segundo) == fuera(primero) and segundo != primero       # solo cambió el bloque, que ahora va en español
    assert "\n## Ruta a la medida" in segundo and "⟦## Ruta a la medida" in primero


# ------------------------------------------------------------------ revisión del paso 1.2
def test_el_estado_de_cada_propuesta_se_muestra_con_su_palabra(tmp_path, idioma_falso):
    """R5: la copia para leer mostraba el estado de cada propuesta con la clave que guarda el archivo («rechazada»).
    En otro idioma esa clave quedaba en español en medio de un texto traducido."""
    root = sub(tmp_path, "proyecto")
    interview(root, "quiero entender qué hace mi sistema", limites="nada")
    assisted.do_propose(root, AGENTS_ROOT)
    redo(root, "es mucho para mí")
    answer_pending(root, tamano="mas")
    assisted.do_propose(root, AGENTS_ROOT)
    route = assisted.load(root)
    assert [v["status"] for v in route["versions"]] == ["rechazada", "propuesta"]    # lo que se guarda es la clave
    es = assisted.render_readable(route)
    assert "### Versión 1 · rechazada · motivo: «es mucho para mí»\n" in es and "### Versión 2 · propuesta\n" in es
    aceptada = json.loads(json.dumps(route))
    aceptada["versions"][1]["status"] = "aceptada"
    assert "### Versión 2 · aceptada\n" in assisted.render_readable(aceptada)
    idioma.usar("zz")
    hoy = assisted.render_readable(route) + assisted.render_readable(aceptada)
    for palabra in ("rechazada", "propuesta", "aceptada"):
        assert f"· {zz(palabra)}" in hoy and f"· {palabra}" not in hoy, palabra
    assert assisted._VERSION_WORDS == {clave: zz(clave) for clave in ("propuesta", "rechazada", "aceptada")}
    # un estado que este programa no conoce (un archivo escrito a mano) se muestra como viene
    aceptada["versions"][1]["status"] = "otro"
    assert "· otro" in assisted.render_readable(aceptada)


def test_un_codigo_que_llega_sin_sus_datos_deja_la_frase_guardada(tmp_path, monkeypatch, idioma_falso):
    """Los códigos de los avisos y del motivo de una detención van en un archivo que alguien puede tocar a mano. Uno
    que llega sin sus datos, o con datos de otro tipo, no puede botar el programa ni mostrar «None»: vale la frase
    que quedó guardada al lado."""
    from encorelab import security
    rotos = [{"code": "tipo"}, {"code": "tipo", "dado": ["informe"], "pedido": "cambios"}, {"code": "tipo", "dado": "informe"},
             {"code": "sin-cambios", "dado": {}}, {"code": "quitar"}, {"code": "quitar", "agent": ""},
             {"code": "tope", "agent": ["encore-dba"]}, {"code": ["cambios"]}, {"code": None}]
    frases = [f"la frase {i}" for i in range(len(rotos))]
    for activo in ("es", "zz"):
        idioma.usar(activo)
        assert [assisted.notice_words(roto) for roto in rotos] == [None] * len(rotos)
        assert assisted.notices_today({"notices": frases, "notice_codes": rotos}) == frases
    idioma.usar("es")
    # con sus datos, la frase se sigue armando del código
    assert assisted.notice_words({"code": "quitar", "agent": "encore-dba"}) == assisted.N_QUITAR.format(alias="El Bodeguero")
    # el motivo de una detención
    root = sub(tmp_path, "proyecto")
    accepted(root, "saber si mi sistema de ventas es seguro")
    with monkeypatch.context() as patch:
        patch.setattr(security, "run", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("boom")))
        start(root)
    frase = stage_of(root)["stopped"]["why"]
    sano = assisted.next_step(root, AGENTS_ROOT)
    for roto in ({"code": "preparacion-error", "step": ["security"], "detail": "x"},
                 {"code": "preparacion-error", "step": "security", "detail": ["x"]},
                 {"code": "preparacion-fallo"}, {"code": "preparacion-fallo", "step": {"a": 1}, "detail": "x"},
                 {"code": "agente-retirado"}, {"code": "agente-retirado", "agent": 5},
                 {"code": "nombre-ilegible", "kind": "carpeta", "where": ["a"]}, {"code": "instalacion", "detail": 3},
                 {"code": 7}, "suelto", ["preparacion-error"]):
        route = assisted.load(root)
        route["stages"][0]["stopped"]["cause"] = roto
        assisted.save(root, route)
        hablar(monkeypatch, "es")
        assert assisted.next_step(root, AGENTS_ROOT) == sano, roto       # se lee de la frase, como la de la 1.7.0
        assert f"no pudo empezar: {frase}" in assisted.status_view(root, AGENTS_ROOT)["text"]
        hablar(monkeypatch, "zz")
        paso = assisted.next_step(root, AGENTS_ROOT)
        assert paso["why"] == frase and assisted._ERROR_WAYS in paso["text"] and "None" not in paso["text"], roto
        assert frase in assisted.status_view(root, AGENTS_ROOT)["text"]
    hablar(monkeypatch, "es")
    for roto in ({"code": "agente-retirado"}, {"code": "preparacion-fallo", "detail": "x"}, {"code": "sin-motivo", "said": 1}):
        assert assisted._stop_said({"alias": "El Sereno", "stopped": {"why": "lo que quedó escrito", "cause": roto}}) == (
            "lo que quedó escrito"), roto
    assert assisted._stop_said({"stopped": {"why": "x", "cause": {"code": "sin-motivo"}}}) == "sin motivo escrito"


def test_quien_sale_y_quien_entra_es_una_frase_entera_por_caso(idioma_falso):
    """R6: «sale», «salen», «entra» y «entran» eran palabras sueltas a las que se les pegaba la lista de nombres, con
    el verbo siempre adelante. Ahora cada caso es un texto entero con su hueco."""
    def cambio(antes, ahora):
        versiones = [{"n": 1, "status": "rechazada", "inputs": {"stages": antes, "objective": "x"}},
                     {"n": 2, "status": "propuesta", "inputs": {"stages": ahora, "objective": "x"}}]
        return assisted.changed_line({"versions": versiones}, versiones[1])

    def alias(nombre):
        return assisted.FICHA_TEXT[nombre]["alias"]

    uno = (["encore-scout", "encore-extract-soul"], ["encore-scout", "encore-sereno"])
    varios = (["encore-scout", "encore-extract-soul", "encore-archaeologist"], ["encore-sereno", "encore-dba", "encore-scout"])
    assert cambio(*uno) == "Cambió respecto de la anterior: sale El que saca la esencia; entra El Sereno."
    assert cambio(*varios) == (f"Cambió respecto de la anterior: salen El que saca la esencia y {alias('encore-archaeologist')}; "
                               "entran El Sereno y El Bodeguero.")
    idioma.usar("zz")
    assert cambio(*uno) == zz("Cambió respecto de la anterior: " + zz(f"sale {alias('encore-extract-soul')}") + "; "
                              + zz(f"entra {alias('encore-sereno')}") + ".")
    salen = assisted._and([alias("encore-extract-soul"), alias("encore-archaeologist")])
    entran = assisted._and([alias("encore-sereno"), alias("encore-dba")])
    assert cambio(*varios) == zz("Cambió respecto de la anterior: " + zz(f"salen {salen}") + "; " + zz(f"entran {entran}") + ".")
    for vieja in ("sale", "salen", "entra", "entran"):                   # las palabras sueltas ya no existen
        assert not idioma.hay(f"assisted.changed_line.{vieja}")


def test_una_cantidad_con_su_nombre_es_un_texto_entero(tmp_path, monkeypatch, idioma_falso):
    """R6: «2 etapas» se armaba pegando el número a la palabra en plural, con el número siempre adelante. Ahora el
    plural es un texto entero con su hueco `{n}`."""
    plurales = {"assisted.do_check.n_etapas": "3 etapas", "assisted.do_check.n_agentes": "3 agentes",
                "assisted.do_accept.n_etapas": "3 etapas", "assisted.claims_reasons.n_problemas": "3 problemas",
                "assisted.render_stage_summary.n_decisiones": "3 decisiones", "assisted.render_final.n_etapas": "3 etapas"}
    assert {clave: idioma.en_todos(clave, n=3)[0] for clave in plurales} == plurales
    for vieja in ("do_check.etapas", "do_check.agentes", "do_accept.etapas", "claims_reasons.problemas",
                  "render_stage_summary.decisiones", "render_final.etapas"):
        assert not idioma.hay(f"assisted.{vieja}"), vieja
    assert assisted.count(1, "una etapa", "1 etapas") == "una etapa" and assisted.count(0, "una etapa", "0 etapas") == "0 etapas"
    root = sub(tmp_path, "proyecto")
    interview(root, "quiero entender qué hace mi sistema", limites="nada")
    assisted.do_propose(root, AGENTS_ROOT)
    revisado = assisted.do_check(root, AGENTS_ROOT)
    etapas, agentes = len(revisado["stages"]), revisado["weight"]
    assert etapas >= 2 and agentes >= 2
    assert revisado["text"].splitlines()[0] == f"✓ la ruta calza con el catálogo de hoy: {etapas} etapas, {agentes} agentes"
    hablar(monkeypatch, "zz")
    assert assisted.do_check(root, AGENTS_ROOT)["text"].splitlines()[0] == zz(
        f"✓ la ruta calza con el catálogo de hoy: {zz(f'{etapas} etapas')}, {zz(f'{agentes} agentes')}")
    aceptada = assisted.do_accept(root, AGENTS_ROOT, by="human", via="asistente")["text"]
    assert zz(f"{etapas} etapas") in aceptada and f"{etapas} ⟦etapas⟧" not in aceptada


def test_los_extras_de_esto_entendi_se_unen_con_la_lista_del_idioma(tmp_path, monkeypatch, idioma_falso):
    """R4: en «Esto entendí», lo que la persona sumó se unía a mano con un « y » suelto, sin la regla de la «e» ni las
    comas. Ahora lo une `_and`, como a todas las listas."""
    root = sub(tmp_path, "proyecto", db=True)
    interview(root, "saber si mi sistema de ventas es seguro")
    route = assisted.load(root)
    assisted._put(route, "extras", ["base-de-datos"])
    (dos,) = [line for line in assisted._understood_lines(route) if line.startswith("2. ")]
    assert dos == "2. Tienes un sistema en esta carpeta y necesitas revisar si es seguro, y además la base de datos. Recibes un informe."
    # con más de uno (hoy ninguna necesidad los trae): la lista del idioma, con sus comas y su «e»
    monkeypatch.setitem(assisted.ADDABLE, "seguridad", (*assisted.ADDABLE["seguridad"], ("tercero", "Los cobros", "encore-dba"),
                                                        ("otro", "Imágenes", "encore-dba")))
    assisted._put(route, "extras", ["base-de-datos", "tercero", "otro"])
    (dos,) = [line for line in assisted._understood_lines(route) if line.startswith("2. ")]
    assert ", y además la base de datos, los cobros e imágenes. Recibes" in dos
    assert not idioma.hay("assisted.understood_lines.y")


# Frases que la 1.7.0 dejó escritas dentro de los archivos de una ruta, tal como eran (copiadas de su código). El
# programa las reconoce comparándolas con el texto en español de hoy: si uno de esos textos cambia, la ruta que quedó
# abierta con la 1.7.0 deja de entenderse sin ningún error. Esta lista no sale de los mensajes a propósito.
FRASES_DE_LA_1_7 = {
    "assisted.n_cambios": ("tu código no se toca. Los cambios quedan preparados en archivos aparte y tu sistema sigue igual "
                           "hasta que alguien los aplique: eso lo hace quien mantiene tu sistema. Si prefieres que los "
                           "aplique un agente, hay que dar un permiso antes de empezar: pregúntame cómo."),
    "assisted.n_aplica": "este proyecto ya permite que un agente cambie tu código. Los cambios se aplican solo si pasan sus pruebas.",
    "assisted.n_medir": "la mejora se mide solo si tu proyecto se puede ejecutar aquí; si no, queda declarada, sin medir",
    "assisted.n_idea": "trabajo con tu idea, no con el sistema: sus archivos no están en esta carpeta",
    "assisted.n_sinbase": "no encontré una base de datos en esta carpeta, así que esa parte no entra en la ruta",
    "assisted.perf_work": ("Trabaja la oportunidad {oportunidad} del contexto «{contexto}». Si no hay ninguna de costo, toma "
                           "el objetivo de la persona tal como lo dijo."),
    "assisted.permiso_text.false": ("Este proyecto no permite que un agente toque el código: deja los cambios preparados en "
                                    "`CHG-NNN.diff`, sin aplicar."),
    "assisted.left_by_cycle": "se abrió el ciclo del proyecto",
    "assisted.no_reason": "sin motivo escrito",
    "assisted.prep_unexpected": "EncoreLab tuvo un error inesperado al preparar",
    "assisted.prep_detail": " El detalle técnico, para quien lo revise: ",
    "assisted.prep_failed": "la preparación «{paso}» falló: ",
}


def test_las_frases_que_dejo_escritas_la_1_7_se_reconocen_tal_como_eran(idioma_falso):
    """R3: lo que la 1.7.0 guardó como frase se reconoce por su texto. Aquí las frases van copiadas de la 1.7.0, no
    leídas de los mensajes de hoy: si un texto en español cambia, esta prueba avisa que la frase antigua tiene que
    seguir entendiéndose (pasándola a `lectura/assisted.json`)."""
    f = FRASES_DE_LA_1_7
    for clave, frase in f.items():
        assert frase in idioma.en_todos(clave), clave
    avisos = {"notices": [f["assisted.n_cambios"], f["assisted.n_aplica"], f["assisted.n_medir"], f["assisted.n_idea"],
                          f["assisted.n_sinbase"]]}
    inesperado = ("EncoreLab tuvo un error inesperado al preparar el escaneo de seguridad. El detalle técnico, para quien "
                  "lo revise: RuntimeError: boom")
    encargo = f"Lee el inventario.\n{f['assisted.permiso_text.false']}\nDeja el informe."
    for activo in ("es", "zz"):
        idioma.usar(activo)
        assert assisted.notice_codes(avisos) == ["cambios", "aplica", "medir", "idea", "sin-base"], activo
        assert assisted._stop_cause({"why": "sin motivo escrito"}) == {"code": "sin-motivo"}
        assert assisted._stop_cause({"why": inesperado}) == {
            "code": "preparacion-error", "step": None, "detail": "RuntimeError: boom",
            "said": "EncoreLab tuvo un error inesperado al preparar el escaneo de seguridad."}
        assert assisted._stop_cause({"why": "la preparación «security» falló: disco lleno"}) == {
            "code": "preparacion-fallo", "step": "security", "detail": "disco lleno"}
        assert assisted._prepares_apart({"brief": encargo}) and not assisted._prepares_apart({"brief": "Lee el inventario."})
        dicho = assisted._event_words({"type": "left", "by": "kernel", "reason": f["assisted.left_by_cycle"]})
        assert dicho == assisted._event_words({"type": "left", "by": "kernel", "code": "ciclo"})

