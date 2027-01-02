"""1.8: fallas del kernel que ya existían antes de preparar los tres idiomas (i18n/INVENTARIO.md, sección 9)."""
from __future__ import annotations

import json
import sys
import unicodedata

import pytest

from encorelab import ENCORE_DIR, db, decisions as dc, hypothesis as hy, review
from encorelab.state.machine import StateMachine
from tests.conftest import run_cli

# ------------------------------------------------------------------ 1 · qué pregunta una pregunta
CANCEL = "Cuando se cancela un pedido, ¿se reembolsa?"
BLOCK = "Si el cliente no paga, ¿se bloquea la cuenta?"
HISTORY = "Para el histórico, ¿qué hacemos?"


@pytest.mark.parametrize("question, asks_for_data", [
    (CANCEL, False), (BLOCK, False), ("¿Hay base de datos?", False), ("¿Cuándo se factura?", True), ("¿Qué motor conviene?", True),
    # la condición va primero y la pregunta después: cuenta la pregunta
    ("En cuanto se pague, ¿se despacha?", False), ("Como no hay base de datos, ¿usamos archivos?", False),
    ("Donde hay stock, ¿se despacha el mismo día?", False), (HISTORY, True),
    ("Cuando se cancela un pedido, ¿qué pasa con el pago?", True),
    # sin «¿», o con el «¿» al principio de la frase: sin tilde y con coma decide lo que viene después de la coma
    ("¿Cuando se cancela un pedido, se reembolsa?", False), ("Cuando se cancela un pedido, se reembolsa?", False),
    ("Cuando se cancela un pedido, que pasa con el pago?", True),
    # sin tilde y sin coma sigue siendo abierta, como antes
    ("¿Cuando se factura?", True), ("Cuando se factura?", True), ("¿Que motor conviene?", True), ("¿En que estado parten?", True),
    # con tilde siempre pregunta, aunque traiga comas
    ("¿Qué hacer con la hipótesis H-001 (la complejidad baja, al menos 30 %), que el kernel no puede medir?", True),
    (unicodedata.normalize("NFD", "¿Cuándo se factura, a fin de mes?"), True),
    ("Los fiscales (codex) no encuentran sustento para: «El tope es 5 millones». ¿Es correcto?", False),
])
def test_a_question_is_open_by_what_it_asks_not_by_how_the_sentence_starts(question, asks_for_data):
    """Con lo decidido en «No, …»: a una pregunta abierta el «sí» la confirma; a una de sí o no, la contradice."""
    d = {"question": question, "chosen": "No, queda como está"}
    assert dc._kind("sí", d) == ("ok" if asks_for_data else "change")
    assert dc._kind("no", d) == ("unclear" if asks_for_data else "ok")


@pytest.mark.parametrize("question, chosen, answer, kind", [
    # la falla: «cuando» sin tilde abre la condición, no la pregunta. El «sí» contradice lo decidido
    (CANCEL, "no", "sí", "change"), (CANCEL, "No, no se reembolsa", "sí", "change"), (CANCEL, "no", "no", "ok"),
    (CANCEL, "Sí, completo", "no", "change"), (CANCEL, "Sí, completo", "sí", "ok"), (CANCEL, "no", "ok", "ok"),
    ("¿Cuando se cancela un pedido, se reembolsa?", "no", "sí", "change"),
    ("Cuando se cancela un pedido, se reembolsa?", "no", "sí", "change"),
    ("En cuanto se pague, ¿se despacha?", "no", "sí", "change"),
    (BLOCK, "sí", "no", "change"), (BLOCK, "sí", "sí", "ok"),
    ("¿Hay base de datos?", "no", "sí", "change"), ("¿Hay base de datos?", "no", "no", "ok"),
    # las abiertas siguen igual: el «sí» confirma y el «no» no dice qué corresponde
    ("¿Cuándo se factura?", "A fin de mes", "sí", "ok"), ("¿Cuándo se factura?", "A fin de mes", "no", "unclear"),
    ("¿Qué motor conviene?", "PostgreSQL", "sí", "ok"), ("¿Qué motor conviene?", "PostgreSQL", "no", "unclear"),
    ("¿Cuando se factura?", "A fin de mes", "sí", "ok"),
    (HISTORY, "No migrarlo", "sí", "ok"), (HISTORY, "No migrarlo", "no", "unclear"),
])
def test_a_bare_yes_or_no_is_read_against_the_question_that_was_asked(question, chosen, answer, kind):
    assert dc._kind(answer, {"question": question, "chosen": chosen}) == kind


@pytest.mark.parametrize("question", [
    # la primera pregunta pide un dato, pero después viene una de sí o no: el «sí» puede ser para esa
    "El legado no reembolsa. ¿Qué hacemos? ¿Lo mantenemos?",
    "Cuando se cancela un pedido, ¿qué pasa con el pago? ¿Se reembolsa?",
    # la pregunta que pide un dato está citada, y la que se hace es de sí o no
    "La pregunta era «¿Cuál es el tope diario?». ¿Asumimos 5 millones?",
    "Para C-pagos-003 (¿cuál es el tope diario?): ¿usamos 5 millones?",
    # la de sí o no va primero, sin «¿»
    "Se reembolsa? ¿Cuánto?",
    # detrás de un texto, sin tilde no se sabe si pregunta o compara
    "Para los pedidos web, ¿como máximo 3 intentos?", "Si falla el pago, ¿cuando se reintenta se avisa?",
    "«¿Como máximo 3 intentos?»",
])
def test_a_text_before_the_question_does_not_turn_a_yes_into_a_confirmation(question):
    """Mirar la pregunta y no el comienzo de la frase no puede abrir lo que antes se comparaba con lo decidido."""
    d = {"question": question, "chosen": "No, queda como está"}
    assert dc._kind("sí", d) == "change" and dc._kind("no", d) == "ok"


@pytest.mark.parametrize("question", [
    HISTORY, "Si el cliente no paga, ¿qué hacemos?", "**¿Qué motor conviene?**", "1. ¿Cuánto dura la sesión, en horas?",
    "El legado no reembolsa. ¿Qué hacemos? ¿En cuánto plazo?", "Para el histórico, ¿qué hacemos? (ver el brief)",
])
def test_a_text_before_a_question_that_asks_for_data_keeps_it_open(question):
    """Con tilde y sin otra pregunta de sí o no detrás, el texto de antes no cambia lo que se pregunta."""
    d = {"question": question, "chosen": "No migrarlo"}
    assert dc._kind("sí", d) == "ok" and dc._kind("no", d) == "unclear"


def test_a_yes_that_contradicts_the_decision_is_saved_as_a_change(tmp_path):
    """De punta a punta: la persona responde «sí» en el archivo a una decisión que decía «no»."""
    sm = StateMachine(tmp_path)
    sm.set_mode("etapa")
    sm.state.update(project="demo", phase="excavacion", completed=[], route="rebuild")
    sm.save()
    dc.add(tmp_path, CANCEL, "no", "es lo que mejor sirve al objetivo del brief")
    p = dc.report_path(tmp_path)
    text = p.read_text(encoding="utf-8")
    assert text.count("- **Tu respuesta:**") == 1
    p.write_text(text.replace("- **Tu respuesta:**", "- **Tu respuesta:** sí"), encoding="utf-8")
    out = dc.review_file(tmp_path)
    assert [d["id"] for d in out["changed"]] == ["D-001"] and out["confirmed"] == [] and out["skipped"] == []
    d = dc.load(tmp_path)[0]
    assert d["status"] == "cambiada" and d["review"]["value"] == "sí"


# ------------------------------------------------------------------ 2 · el número de una meta
def _hypothesis(root, target, metric="quality.loc", op="<="):
    return hy.add(root, "separar reglas", "baja la complejidad", metric, op, target)


def _quality(root, **after):
    p = root / ENCORE_DIR / "quality.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({"before": dict(after), "after": after}), encoding="utf-8")


@pytest.mark.parametrize("target", ["1.000", "1,000", "2.500", "12.345", "123,456", "-1.000", "+2,500", " 1.000 ", "1.000%", "-12,345 %"])
def test_a_target_that_reads_as_thousands_or_as_decimals_is_not_saved(tmp_path, target):
    """Antes «1.000» y «1,000» se guardaban y se leían como 1."""
    with pytest.raises(ValueError, match="puede separar miles o decimales"):
        _hypothesis(tmp_path, target)
    assert hy.load(tmp_path) == []


def test_the_rejection_shows_both_ways_to_write_it():
    for target, thousands, decimals, sign in (("1.000", "(1000)", "(1.0)", "el punto"), ("1,250", "(1250)", "(1,25)", "la coma"),
                                              ("-12,345%", "(-12345%)", "(-12,3450%)", "la coma")):
        with pytest.raises(ValueError) as e:
            hy._parse_target(target)
        said = str(e.value)
        assert f"«{target}»" in said and sign in said and thousands in said and decimals in said
        assert "—" not in said and "–" not in said


@pytest.mark.parametrize("target, value", [
    ("0,125", 0.125), ("0.125", 0.125), ("2,5", 2.5), ("2.5", 2.5), ("1000", 1000.0), ("1.0", 1.0), ("1,00", 1.0),
    ("1.0000", 1.0), ("1234.567", 1234.567), ("0.975", 0.975), ("0", 0.0), ("1e3", 1000.0),
    # con los dos signos, el último es el decimal y el otro separa miles
    ("1.234,5", 1234.5), ("1,234.5", 1234.5), ("1.234,567", 1234.567), ("-1.234,5", -1234.5), ("1.234.567,89", 1234567.89),
    ("1,234,567.89", 1234567.89),
    # el mismo signo repetido solo puede separar miles
    ("1.234.567", 1234567.0), ("1,234,567", 1234567.0),
])
def test_a_target_with_a_single_reading_keeps_its_value(target, value):
    assert hy._parse_target(target) == (value, False)


def test_a_relative_target_follows_the_same_rules():
    assert hy._parse_target("-30%") == (-30.0, True) and hy._parse_target("+12,5 %") == (12.5, True)
    assert hy._parse_target("1.234,5%") == (1234.5, True) and hy._parse_target("0,125%") == (0.125, True)
    assert hy._parse_target(None) == (None, False) and hy._parse_target("") == (None, False)


@pytest.mark.parametrize("target", ["abc", "1.2,5", "1,2.3,4", "1.23.456", "1.234,", "--5", "%"])
def test_a_target_that_is_not_a_number_is_told_in_spanish(target):
    """Antes salía el error de Python en inglés: «could not convert string to float»."""
    with pytest.raises(ValueError) as e:
        hy._parse_target(target)
    assert f"no entiendo «{target}» como número" in str(e.value) and "could not convert" not in str(e.value)


def test_cli_rejects_an_ambiguous_target_like_any_other_mistake(tmp_path, capsys):
    assert run_cli(tmp_path, "init", "--bare", "--project", "demo") == 0
    add = ("hypothesis", "add", "--si", "separar reglas", "--entonces", "baja la complejidad", "--metric", "quality.loc", "--op", "<=")
    capsys.readouterr()
    for target in ("1.000", "1,000"):
        assert run_cli(tmp_path, *add, "--target", target) == 2
        io = capsys.readouterr()
        assert io.err.startswith(f"✗ no sé cuánto es «{target}»") and "(1000)" in io.err and io.err.count("\n") == 1
        assert "Traceback" not in io.err and "registrada" not in io.out and hy.load(tmp_path) == []
    assert run_cli(tmp_path, *add, "--target", "abc") == 2
    assert capsys.readouterr().err.startswith("✗ no entiendo «abc» como número")
    assert run_cli(tmp_path, *add, "--target", "1.234,5") == 0 and hy.load(tmp_path)[0]["target"] == "1.234,5"
    _quality(tmp_path, loc=1200)
    h = hy.check(tmp_path)["hypotheses"][0]
    assert h["status"] == "confirmada" and "objetivo <= 1234.5" in h["note"]


def test_a_saved_target_that_reads_two_ways_is_not_measured_against_a_guess(tmp_path, capsys):
    """Una hipótesis que una versión anterior guardó con «1.000»: se medía contra 1 sin avisar."""
    _hypothesis(tmp_path, "1000")
    p = tmp_path / ENCORE_DIR / "hypotheses.json"
    data = json.loads(p.read_text(encoding="utf-8"))
    data["hypotheses"][0]["target"] = "1.000"
    p.write_text(json.dumps(data), encoding="utf-8")
    _quality(tmp_path, loc=900)
    rep = hy.check(tmp_path)
    h = rep["hypotheses"][0]
    assert h["status"] == "inconclusa" and rep["open"] == ["H-001"] and h["value"] == 900
    assert "no sé cuánto es «1.000»" in h["note"] and "declárala de nuevo" in h["note"]
    assert "H-001" in hy.gate_reasons(tmp_path, "entrega", "rebuild")[0]             # la entrega la nombra, sin traza
    assert run_cli(tmp_path, "hypothesis", "check") == 1 and "«1.000»" in capsys.readouterr().out
    assert hy.close(tmp_path, "H-001", "descartada", "la declaro de nuevo con 1000")["status"] == "descartada"


# ------------------------------------------------------------------ 3 · la severidad que escribe el fiscal
def _finding(severity, text="no valida el tope diario"):
    return {"claim_id": "C-pagos-001", "severity": severity, "file": "pagos.py", "line": 12, "finding": text}


@pytest.mark.parametrize("word, severity", [
    ("alta", "alta"), ("critica", "alta"), ("crítica", "alta"), ("critical", "alta"), ("high", "alta"),
    ("media", "media"), ("medium", "media"), ("baja", "baja"), ("low", "baja"),
    # sin distinguir mayúsculas ni espacios
    ("CRÍTICA", "alta"), (" High ", "alta"), ("Critical\n", "alta"), ("ALTA", "alta"), ("  Medium", "media"), ("LOW ", "baja"),
    (unicodedata.normalize("NFD", "Crítica"), "alta"),
])
def test_the_words_a_reviewer_uses_for_severity_keep_their_weight(word, severity, capsys):
    """Antes «critica», «crítica», «critical» y «high» bajaban a media sin aviso."""
    row = review.normalize_findings([_finding(word)])[0]
    assert row["severity"] == severity and "severity_unknown" not in row
    assert capsys.readouterr().err == ""


def test_an_unknown_severity_stays_medium_and_is_told_in_one_line(capsys):
    rows = review.normalize_findings([_finding("blocker"), _finding("alta"), _finding("  Muy   grave "), _finding("blocker"),
                                      {"finding": "sin severidad"}, _finding(None), _finding("")])
    assert [r["severity"] for r in rows] == ["media", "alta", "media", "media", "media", "media", "media"]
    assert [r.get("severity_unknown") for r in rows] == ["blocker", None, "Muy grave", "blocker", None, None, None]
    err = capsys.readouterr().err
    assert err == f"! {review.unknown_severity_note(rows)}\n" and err.count("\n") == 1
    assert "3 hallazgos traían una severidad que no conozco («blocker», «Muy grave»)" in err and "quedaron en media" in err
    assert "`severity_unknown`" in err and "—" not in err and "–" not in err


def test_one_unknown_severity_is_told_in_singular_and_none_says_nothing():
    one = review.unknown_severity_note([{"severity": "media", "severity_unknown": "urgente"}, {"severity": "alta"}])
    assert one.startswith("1 hallazgo traía una severidad que no conozco («urgente») y quedó en media.")
    assert review.unknown_severity_note([{"severity": "alta"}]) == "" and review.unknown_severity_note([]) == ""


def test_review_delivery_counts_a_critical_finding_as_high_and_warns_about_an_unknown_word(tmp_path, capsys):
    """De punta a punta por el CLI, con un fiscal de mentira que responde en inglés y con una palabra inventada."""
    assert run_cli(tmp_path, "init", "--bare", "--project", "demo") == 0
    found = [_finding("critical"), _finding("High", "acepta montos negativos"), _finding("blocker", "no registra quién aprueba")]
    fiscal = tmp_path / "fiscal_falso.py"
    fiscal.write_text(f"import sys\nsys.stdin.read()\nprint({json.dumps(found)!r})\n", encoding="utf-8")
    cfg = tmp_path / ENCORE_DIR / "config.json"
    config = json.loads(cfg.read_text(encoding="utf-8")) if cfg.exists() else {}
    config["review_engines"] = {"falso": [sys.executable, str(fiscal)]}
    cfg.write_text(json.dumps(config), encoding="utf-8")
    capsys.readouterr()
    assert run_cli(tmp_path, "review", "delivery", "--engine", "falso") == 0
    io = capsys.readouterr()
    assert "falso: 3 hallazgo(s) · alta 2 · media 1 · baja 0" in io.out
    assert "! 1 hallazgo traía una severidad que no conozco («blocker») y quedó en media." in io.err
    saved = json.loads((tmp_path / ENCORE_DIR / "review" / "falso-delivery.json").read_text(encoding="utf-8"))["findings"]
    assert [(f["severity"], f.get("severity_unknown")) for f in saved] == [("alta", None), ("alta", None), ("media", "blocker")]


# ------------------------------------------------------------------ 4 · columnas con dato personal
def _flagged(column):
    """¿`encorelab db` marca la columna como dato personal? Por el mismo camino que un volcado: ``parse_ddl`` y ``lint``."""
    found = db.lint(db.parse_ddl(f'CREATE TABLE t (id INT PRIMARY KEY, "{column}" VARCHAR(40), creado_en DATE);', "schema.sql"))
    assert {f["column"] for f in found} <= {column.lower()}
    return [f["rule"] for f in found] == ["DB-SENSITIVE"]


@pytest.mark.parametrize("column", [
    "rut", "rut_cliente", "clienteRut", "RUT", "RUT_CLIENTE", "RUTCliente", "rut-cliente", "rut2", "id_rut_dv", "ruts",
    "dni", "DNI", "numero_dni", "nroDni", "ssn", "userSSN", "curp", "CURP", "iban", "IBAN_DESTINO"])
def test_a_short_code_counts_when_it_is_a_whole_word_of_the_column_name(column):
    assert _flagged(column)


@pytest.mark.parametrize("column", [
    "RUTcliente", "DNIcliente", "RUTempresa", "IBANdestino", "CURPalumno", "SSNlast4", "clienteRUTdv", "nroDNItitular"])
def test_a_code_in_capitals_glued_to_a_lowercase_word_is_a_whole_word_too(column):
    """El otro cambio de mayúscula: la sigla entera en mayúsculas y la palabra que sigue en minúsculas."""
    assert _flagged(column)


@pytest.mark.parametrize("column", [
    "Ruta", "rutaArchivo", "RutaArchivo", "valorBRUTO", "BRUTOmensual", "FRUTAfresca", "IDNivel", "CSSName", "TRUTHvalue"])
def test_capitals_do_not_make_a_code_out_of_a_piece_of_another_word(column):
    assert not _flagged(column)


@pytest.mark.parametrize("column", [
    "valor_bruto", "ruta", "brutos", "peso_bruto", "valorBruto", "RUTA", "BRUTOS", "rutas", "rutina", "tipo_fruta", "ground_truth",
    "midnight_run", "idnivel", "codnivel", "classname", "businessname", "escriban"])
def test_a_piece_of_another_word_is_not_personal_data(column):
    """Antes «valor_bruto» se marcaba como dato personal porque contiene «rut»."""
    assert not _flagged(column)


@pytest.mark.parametrize("column", [
    "password", "password_hash", "passwordhash", "userpassword", "passWord", "passwd", "contrasena", "clave", "clave_web", "claveweb",
    "secret", "client_secret", "clientSecret", "clientsecret", "secretkey", "secreto", "pregunta_secreta", "secretArn",
    "token", "accesstoken", "cedula", "cedulaidentidad", "email", "eMail", "emails", "useremail", "correo", "correo_electronico",
    "phone", "telephone", "cellphone", "phonenumber", "telefono", "telefonocasa", "telefonos", "celular",
    "card", "cards", "card_number", "cardNumber", "cardnumber", "creditcard", "credit_card", "tarjeta", "numerotarjeta",
    "cuenta", "numero_cuenta", "birth", "birthdate", "birthday", "date_of_birth", "nacimiento", "fecha_nacimiento", "fechanacimiento",
    "address", "addresses", "ip_address", "direccion", "direcciones", "direccionEnvio", "direccioncliente", "nombredireccion",
    "salud", "prevision_salud", "previsionsalud", "saludOcupacional", "diagnostico", "diagnosis"])
def test_the_detections_that_were_right_are_not_lost(column):
    """Las palabras largas valen también pegadas a otra, como antes."""
    assert _flagged(column)


@pytest.mark.parametrize("column", [
    "secretaria", "id_secretaria", "nombreSecretario", "SECRETARIA", "secretary", "subsecretaria",
    "discarded_at", "discardedAt", "discardedat", "is_discarded", "wildcard", "wild_card", "wildCard", "scorecard", "scoreCard",
    "cardinality", "cardinalidad", "redireccion", "url_redireccion", "urlRedireccion", "redirecciones",
    "saludo", "saludos", "mensaje_saludo", "saludoInicial", "saludable"])
def test_a_word_that_only_contains_a_sensitive_one_is_something_else(column):
    """El mismo criterio para el resto de la lista: una secretaria no es un secreto ni un saludo es la salud."""
    assert not _flagged(column)


@pytest.mark.parametrize("column", ["nombre", "estado", "total", "cantidad", "car_description", "descripcion"])
def test_a_column_that_names_no_personal_data_is_left_alone(column):
    assert not _flagged(column)


def test_lint_flags_the_rut_and_not_the_gross_value():
    ddl = ("CREATE TABLE ventas (id SERIAL PRIMARY KEY, rut_cliente VARCHAR(12), valor_bruto FLOAT, ruta TEXT, "
           "brutos INT, creado_en TIMESTAMPTZ);")
    found = db.lint(db.parse_ddl(ddl, "schema.sql"))
    assert {f["column"] for f in found if f["rule"] == "DB-SENSITIVE"} == {"rut_cliente"}
    assert {f["column"] for f in found if f["rule"] == "DB-MONEY-FLOAT"} == {"valor_bruto"}     # sigue siendo un monto


def test_the_schema_keeps_how_a_mixed_case_column_was_written():
    """El nombre sigue en minúsculas, como siempre; lo escrito se guarda aparte solo si mezcla mayúsculas y minúsculas."""
    ddl = "CREATE TABLE Clientes (Id INT PRIMARY KEY, [clienteRut] VARCHAR(12), RUT_EMPRESA VARCHAR(12), valor_bruto INT);"
    cols = db.parse_ddl(ddl, "schema.sql")["tables"]["clientes"]["columns"]
    assert [c["name"] for c in cols] == ["id", "clienterut", "rut_empresa", "valor_bruto"]
    assert [c.get("written") for c in cols] == ["Id", "clienteRut", None, None]


# ------------------------------------------------------------------ db.py: el código pegado a otra palabra
@pytest.mark.parametrize("column", [
    "rutcliente", "RUTCLIENTE", "nrorut", "NRORUT", "RUTDV", "rutdv", "clienterut", "CLIRUT", "numrut", "rutpaciente",
    "RUTTRABAJADOR", "dnicliente", "numdni", "nrodni", "userssn", "ssnlast4", "curpalumno", "nrocurp"])
def test_a_code_glued_to_another_word_is_still_personal_data(column):
    """El volcado de un sistema antiguo escribe todo junto: con la regla de la palabra completa sola, estos nombres
    dejaban de marcarse y la 1.7.0 los marcaba."""
    assert db.is_sensitive(column)


@pytest.mark.parametrize("column", [
    "ruta", "rutas", "rutina", "rutinario", "rutero", "rutaArchivo", "RUTA_ARCHIVO", "valor_bruto", "bruto", "brutos",
    "fruta", "frutal", "FRUTAfresca", "disfruta", "estructura", "instruccion", "abrupto", "corrupto", "escrutinio",
    "recluta", "truth", "midnight", "classname", "escriban", "reciban", "urlRedireccion"])
def test_a_piece_of_another_word_is_not_a_code(column):
    """El código vale al final de una palabra, o al principio si sigue una consonante: dentro de otra palabra, no."""
    assert not db.is_sensitive(column)
