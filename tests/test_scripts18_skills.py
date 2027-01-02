"""Los cuatro scripts de las skills que le muestran texto a alguien, en los tres idiomas (1.8.0).

Son los mismos bytes en los tres: llevan sus mensajes en una tabla y deciden solos en qué idioma hablan, porque corren sin
EncoreLab. El puntuador de especificaciones, además, lee lo que escribió un agente: le da la misma nota a la misma
especificación en español, en inglés y en portugués.
"""
from __future__ import annotations

import ast
import importlib.util
import json
import os
import re
import shutil
import string
import subprocess
import sys
import unicodedata
from pathlib import Path

import pytest

from encorelab import idioma

LOCALES = Path(idioma.__file__).parent / "locales"
DATOS = Path(__file__).parent / "datos" / "scripts_skills"
VIEJO = json.loads((DATOS / "espanol_1_7.json").read_text(encoding="utf-8"))
SCRIPTS = {p.name: p for p in sorted((LOCALES / "es" / "skills" / "extended").rglob("scripts/*.py"))}
PUNTUADOR = SCRIPTS["spec_scorer.py"]
TRES = ("es", "en", "pt")
SEMBRADO = "import random, runpy, sys; random.seed(7); sys.argv = sys.argv[1:]; runpy.run_path(sys.argv[0], run_name='__main__')"


def correr(script, *argumentos, en, lang=None):
    """Lo corre como lo haría un agente: suelto, sin nada de EncoreLab a la mano y parado en la carpeta ``en``."""
    entorno = {k: v for k, v in os.environ.items() if not k.startswith(("ENCORE", "PYTHON"))}
    entorno.update({"PYTHONUTF8": "1", "TZ": "UTC"}, **({"ENCORELAB_LANG": lang} if lang is not None else {}))
    return subprocess.run([sys.executable, "-B", "-c", SEMBRADO, str(script), *argumentos], cwd=str(en), env=entorno,
                          capture_output=True, text=True, encoding="utf-8", timeout=60)


def modulo(ruta):
    """El script como módulo, para probar sus funciones sin abrir un proceso por caso."""
    spec = importlib.util.spec_from_file_location("script_" + ruta.stem, ruta)
    m = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = m          # los dataclass buscan su módulo ahí
    antes, sys.dont_write_bytecode = sys.dont_write_bytecode, True
    try:
        spec.loader.exec_module(m)
    finally:
        sys.dont_write_bytecode = antes
    return m


@pytest.fixture(scope="module")
def modulos():
    return {nombre: modulo(ruta) for nombre, ruta in SCRIPTS.items()}


@pytest.fixture
def puntuador(modulos, tmp_path, monkeypatch):
    """Puntúa un texto y devuelve el informe. Los mensajes salen en español salvo que se pida otro idioma."""
    m = modulos["spec_scorer.py"]
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("ENCORELAB_LANG", raising=False)

    def puntuar(texto, lang="es"):
        monkeypatch.setenv("ENCORELAB_LANG", lang)
        m.idioma.cache_clear()
        (tmp_path / "s.md").write_text(texto, encoding="utf-8")
        return m.build_report(str(tmp_path / "s.md"))
    yield puntuar
    m.idioma.cache_clear()


def notas(informe):
    return [round(d.raw_score, 4) for d in informe.dimensions] + [informe.total_score]


def spec(codigo):
    return (DATOS / f"{codigo}.md").read_text(encoding="utf-8")


# ------------------------------------------------------------------ los mismos bytes en los tres idiomas
def test_son_cuatro_y_cada_copia_tiene_los_mismos_bytes():
    assert sorted(SCRIPTS) == ["analyze_data.py", "parse_data.py", "sample_data.py", "spec_scorer.py"]
    for ruta in SCRIPTS.values():
        rel = ruta.relative_to(LOCALES / "es")
        for codigo in TRES:
            otra = LOCALES / codigo / rel
            if (LOCALES / codigo / rel).parent.parent.is_dir():          # la skill ya está en ese idioma
                assert otra.is_file(), f"{codigo}: falta {rel}"
                assert otra.read_bytes() == ruta.read_bytes(), f"{codigo}: {rel} tiene que ser el mismo archivo que en español"


def test_corren_solos_y_deciden_el_idioma_igual(modulos):
    """No usan nada del programa, y la parte que decide el idioma es la misma en los cuatro."""
    bloques = set()
    for nombre, ruta in SCRIPTS.items():
        texto = ruta.read_text(encoding="utf-8")
        for n in ast.walk(ast.parse(texto)):
            if isinstance(n, (ast.Import, ast.ImportFrom)):
                usados = [n.module or ""] if isinstance(n, ast.ImportFrom) else [a.name for a in n.names]
                assert not [u for u in usados if u.split(".")[0] == "encorelab"], nombre
        bloques.add(texto[texto.index("# ─── El idioma"):texto.index("    return TEXTOS[idioma()]")])
        # los mismos nombres de idioma que entiende el programa
        assert {n: codigo for codigo, todos in modulos[nombre].NOMBRES.items() for n in todos.split()} == idioma.ALIAS, nombre
    assert len(bloques) == 1


@pytest.mark.parametrize("nombre", sorted(SCRIPTS))
def test_las_tablas_de_los_tres_idiomas_van_parejas(modulos, nombre):
    m = modulos[nombre]
    campos = lambda s: sorted(c for _, c, _, _ in string.Formatter().parse(s) if c)          # noqa: E731
    es = m.TEXTOS["es"]
    usadas = set(re.findall(r'\bt\("(\w+)"', SCRIPTS[nombre].read_text(encoding="utf-8")))
    assert usadas <= set(es)
    armadas = ("seccion_", "col_")          # se piden con la clave armada: t(f"seccion_{n}")
    assert not [k for k in es if k not in usadas and not k.startswith(armadas)]
    for codigo in ("en", "pt"):
        otro = m.TEXTOS[codigo]
        assert list(otro) == list(es), codigo
        for clave, texto in otro.items():
            assert campos(texto) == campos(es[clave]), (codigo, clave)
            assert "—" not in texto, (codigo, clave)
            assert re.findall(r"[✅❌⚠⭐🔶•]|\[ERROR\]|\[INFO\]", texto) == re.findall(r"[✅❌⚠⭐🔶•]|\[ERROR\]|\[INFO\]", es[clave])
        # en portugués se escriben igual; cualquier otra frase repetida es una que se quedó sin traducir
        iguales = {k for k in es if otro[k] == es[k] and len(re.sub(r"\{\w+\}", "", es[k]).split()) > 3}
        assert iguales <= ({"sugeridos", "rf_ok"} if codigo == "pt" else set()), (codigo, iguales)
    if hasattr(m, "LISTAS"):
        for codigo in ("en", "pt"):
            assert {k: len(v) for k, v in m.LISTAS[codigo].items()} == {k: len(v) for k, v in m.LISTAS["es"].items()}


# ------------------------------------------------------------------ el español, igual que en la 1.7
@pytest.mark.parametrize("nombre", sorted(SCRIPTS))
def test_en_espanol_dicen_lo_mismo_que_en_la_1_7(tmp_path, nombre):
    """Las salidas de referencia se sacaron con los scripts de la 1.7 (b23f306)."""
    for archivo, contenido in VIEJO["archivos"].items():
        (tmp_path / archivo).write_text(contenido, encoding="utf-8")
    shutil.copy(DATOS / "es.md", tmp_path / "es.md")
    casos = [c for c in VIEJO["casos"] if c["script"] == nombre]
    assert casos
    for c in casos:
        r = correr(SCRIPTS[nombre], *c["argumentos"], en=tmp_path)
        salida = r.stdout.split("\n") if isinstance(c["salida"], list) else json.loads(r.stdout)
        # comparado como texto: el orden de las claves también cuenta
        assert (r.returncode, json.dumps(salida), r.stderr.split("\n")) == (c["codigo"], json.dumps(c["salida"]), c["error"]), c["argumentos"]


# ------------------------------------------------------------------ en qué idioma hablan
def _proyecto(raiz, estado):
    (raiz / ".encorelab").mkdir(parents=True)
    (raiz / ".encorelab" / "state.json").write_text(estado if isinstance(estado, str) else json.dumps(estado), encoding="utf-8")
    return raiz


@pytest.mark.parametrize("nombre", sorted(SCRIPTS))
def test_el_idioma_es_el_del_proyecto_y_fuera_el_de_la_variable(tmp_path, nombre):
    quien = {c: {"analyze_data.py": a, "parse_data.py": p, "sample_data.py": s, "spec_scorer.py": e}[nombre] for c, a, p, s, e in (
        ("es", "Formato no soportado", "Archivo no encontrado", "Tipos disponibles:", "Archivo no encontrado"),
        ("en", "Unsupported format", "File not found", "Available types:", "File not found"),
        ("pt", "Formato não suportado", "Arquivo não encontrado", "Tipos disponíveis:", "Arquivo não encontrado"))}
    argv = {"analyze_data.py": ["a.xyz"], "parse_data.py": ["no.csv"], "sample_data.py": ["--list"], "spec_scorer.py": ["--spec", "no.md"]}[nombre]

    def habla(en, lang=None):
        r = correr(SCRIPTS[nombre], *argv, en=en, lang=lang)
        assert "Traceback" not in r.stderr, r.stderr
        return [c for c in TRES if quien[c] in r.stdout + r.stderr]

    fuera = tmp_path / "fuera"
    fuera.mkdir()
    assert habla(fuera) == ["es"]
    for valor, codigo in (("en", "en"), ("pt-BR", "pt"), ("English", "en"), ("português", "pt"), ("klingon", "es"), ("", "es"),
                          (unicodedata.normalize("NFD", "português"), "pt")):
        assert habla(fuera, valor) == [codigo], valor
    # dentro de un proyecto manda el proyecto, también desde una carpeta de más adentro
    adentro = _proyecto(tmp_path / "pt", {"lang": "pt"}) / "a" / "b"
    adentro.mkdir(parents=True)
    assert habla(adentro) == habla(adentro, "en") == ["pt"]
    # el más cercano gana
    assert habla(_proyecto(tmp_path / "pt" / "a" / "otro", {"lang": "en"})) == ["en"]


def test_un_proyecto_sin_idioma_o_danado_habla_espanol(tmp_path):
    """Un proyecto de antes de la 1.8 no guarda el idioma y está en español: la variable no lo cambia, igual que el programa."""
    for i, estado in enumerate(({}, {"lang": None}, {"lang": "klingon"}, {"lang": 3}, [], "", "{roto", "null", "[" * 100000)):
        r = correr(SCRIPTS["sample_data.py"], "--list", en=_proyecto(tmp_path / str(i), estado), lang="en")
        assert (r.returncode, r.stderr) == (0, "") and r.stdout.startswith("Tipos disponibles:"), (i, r.stderr)
    # con la marca de orden de bytes que ponen algunos editores de Windows, se lee igual
    con_bom = _proyecto(tmp_path / "bom", "\ufeff" + json.dumps({"lang": "pt"}))
    assert correr(SCRIPTS["sample_data.py"], "--list", en=con_bom).stdout.startswith("Tipos disponíveis:")


def test_las_claves_del_json_no_cambian_con_el_idioma(tmp_path):
    """Las lee quien arma el gráfico o el informe: solo cambia el texto para la persona."""
    for archivo, contenido in VIEJO["archivos"].items():
        (tmp_path / archivo).write_text(contenido, encoding="utf-8")
    shutil.copy(DATOS / "es.md", tmp_path / "es.md")

    def forma(dato):
        if isinstance(dato, dict):
            return {k: forma(v) for k, v in dato.items()}
        return [forma(v) for v in dato] if isinstance(dato, list) else "texto" if isinstance(dato, str) else dato
    vistos = 0
    for c in VIEJO["casos"]:
        if isinstance(c["salida"], dict):
            for codigo in ("en", "pt"):
                r = correr(SCRIPTS[c["script"]], *c["argumentos"], en=tmp_path, lang=codigo)
                assert json.dumps(forma(json.loads(r.stdout))) == json.dumps(forma(c["salida"])), (codigo, c["argumentos"])
                vistos += 1
    assert vistos > 30


def test_el_resumen_de_los_datos_en_ingles_y_en_portugues(tmp_path):
    (tmp_path / "v.csv").write_text(VIEJO["archivos"]["ventas.csv"], encoding="utf-8")
    en = correr(SCRIPTS["analyze_data.py"], "v.csv", "--format", "text", en=tmp_path, lang="en").stdout
    pt = correr(SCRIPTS["analyze_data.py"], "v.csv", "--format", "text", en=tmp_path, lang="pt").stdout
    assert en.startswith("=== Data summary ===\nCategories: 4 (time-based)\nSeries: 2\n  • ventas: min=0, max=40.0, mean=17.62, points=4\n")
    assert pt.startswith("=== Resumo dos dados ===\nCategorias: 4 (temporal)\nSéries: 2\n  • ventas: min=0, max=40,0, média=17,62, pontos=4\n")
    meses = [json.loads(correr(SCRIPTS["sample_data.py"], "--type", "line", en=tmp_path, lang=c).stdout)["categories"][:5] for c in TRES]
    assert meses == [["Ene", "Feb", "Mar", "Abr", "May"], ["Jan", "Feb", "Mar", "Apr", "May"], ["Jan", "Fev", "Mar", "Abr", "Mai"]]


# ------------------------------------------------------------------ el puntuador lee los tres idiomas
def test_la_misma_especificacion_saca_la_misma_nota_en_los_tres_idiomas(puntuador):
    """La 1.7 le daba 100 en español, 85,3 en inglés y 88,7 en portugués."""
    for mensajes in TRES:          # y no depende del idioma de los mensajes
        for codigo in TRES:
            informe = puntuador(spec(codigo), mensajes)
            assert notas(informe) == [30, 25, 20, 15, 10, 100.0], (mensajes, codigo, informe.critical_gaps, informe.suggestions)


def _secciones(texto):
    partes = re.split(r"(?m)^(?=## \d+\.)", texto)
    return partes[0], {int(re.match(r"## (\d+)", p).group(1)): p for p in partes[1:]}


def test_lo_que_falta_baja_la_nota_igual_en_los_tres_idiomas(puntuador):
    """Le quita a cada una lo mismo: una sección, el cuerpo de una sección o un grupo de filas."""
    cabezas = {c: _secciones(spec(c)) for c in TRES}
    numeros = list(cabezas["es"][1])
    assert all(list(cabezas[c][1]) == numeros for c in TRES)
    bajan = 0

    def igual(cambio, que):
        nonlocal bajan
        informes = {c: puntuador(cambio(*cabezas[c])) for c in TRES}
        nota = notas(informes["es"])
        assert notas(informes["en"]) == nota and notas(informes["pt"]) == nota, (que, {c: notas(i) for c, i in informes.items()})
        # los avisos son los mismos, en el idioma de los mensajes
        assert informes["en"].critical_gaps == informes["es"].critical_gaps == informes["pt"].critical_gaps, que
        assert informes["en"].suggestions == informes["es"].suggestions == informes["pt"].suggestions, que
        bajan += nota[-1] < 100
    for n in numeros:
        igual(lambda cabeza, s: cabeza + "".join(t for k, t in s.items() if k != n), f"sin la sección {n}")
        igual(lambda cabeza, s: cabeza + "".join(t if k != n else t.split("\n")[0] + "\n\n" for k, t in s.items()), f"la sección {n} vacía")
    for marca in ("RF-", "NG-", "EC-", "OQ-"):
        for quedan in (0, 1, 2, 3):
            def corta(cabeza, s, marca=marca, quedan=quedan):
                vistas, lineas = 0, []
                for linea in (cabeza + "".join(s.values())).split("\n"):
                    if re.search(r"\b" + marca + r"\d", linea):
                        vistas += 1
                        if vistas > quedan:
                            continue
                    lineas.append(linea)
                return "\n".join(lineas)
            igual(corta, f"{quedan} {marca}")
    assert bajan >= 20


@pytest.mark.parametrize("numero, titulos", [
    (1, ["Resumen", "Resumo", "Summary", "Executive summary", "Overview", "Visão geral"]),
    (2, ["Contexto y motivación", "Contexto e motivação", "Context", "Background and motivation"]),
    (3, ["Goals", "Objetivos", "Metas", "Objectives", "Goals (Objetivos)"]),
    (4, ["Non-Goals", "Non-goals (Out of scope)", "Out of scope", "Fuera del alcance", "Fuera de alcance", "Fora do escopo", "Fora de escopo",
         "No objetivos", "Não objetivos", "Não-objetivos", "Non-objectives"]),
    (5, ["Usuarios", "Usuários e personas", "Users", "Target users", "User personas", "Personas"]),
    (6, ["Requisitos funcionales", "Requisitos funcionais", "Functional requirements", "Requirements"]),
    (10, ["Integraciones y dependencias", "Integrações e dependências", "Integrations and dependencies", "Dependencies", "Dependências"]),
    (11, ["Edge cases", "Edge Cases y manejo de errores", "Casos borde", "Casos límite", "Casos de borda", "Casos de borda e tratamento de erros"]),
    (13, ["Plan de rollout", "Plan de lanzamiento", "Rollout plan", "Launch plan", "Plano de lançamento", "Plano de implantação"]),
])
def test_acepta_el_titulo_de_cada_seccion_en_los_tres_idiomas(puntuador, numero, titulos):
    """Un agente no siempre copia el título de la plantilla letra por letra."""
    for codigo in TRES:
        cabeza, secciones = _secciones(spec(codigo))
        for titulo in titulos:
            cambiada = secciones[numero].split("\n", 1)
            cambiada = f"## {numero}. {titulo}\n{cambiada[1]}"
            informe = puntuador(cabeza + "".join(cambiada if k == numero else t for k, t in secciones.items()))
            assert informe.total_score == 100.0, (codigo, titulo, informe.critical_gaps, informe.suggestions)


def test_encuentra_el_flujo_principal_y_quien_hace_cada_cosa_en_los_tres_idiomas(puntuador):
    """El flujo, aunque el título no lleve número ni «(Happy Path)». El sujeto, cuando es siempre el usuario o la plataforma."""
    for codigo, titulos, sujetos in (
            ("es", ("Flujo principal", "Happy path"), ("El sistema", "El usuario", "La plataforma")),
            ("en", ("Main flow", "Primary flow", "Happy path"), ("The system", "The user", "The platform")),
            ("pt", ("Fluxo principal", "Caminho feliz"), ("O sistema", "O usuário", "A plataforma"))):
        for titulo in titulos:
            texto = re.sub(r"(?m)^### 6\.2 .*$", f"### {titulo}", spec(codigo))
            assert texto != spec(codigo) and puntuador(texto).total_score == 100.0, (codigo, titulo)
        for sujeto in sujetos:
            texto = re.sub("|".join(sujetos), sujeto, spec(codigo), flags=re.IGNORECASE)
            assert puntuador(texto).total_score == 100.0, (codigo, sujeto)


@pytest.mark.parametrize("codigo, frase", [
    ("es", "Los casos de borda y los edge cases van más abajo. El flujo principal (happy path) sigue igual. Dependencias: una."),
    ("en", "The edge cases are below. The main flow (happy path) stays the same. Dependencies: one."),
    ("pt", "Os casos de borda estão abaixo. O fluxo principal (caminho feliz) continua igual. Dependências: uma.")], ids=TRES)
def test_nombrar_una_seccion_en_un_parrafo_no_es_la_seccion(puntuador, codigo, frase):
    """Se leía desde la primera vez que aparecía el nombre: con eso en el resumen, la nota bajaba hasta 9 puntos."""
    texto = re.sub(r"(?m)^(## 1\. .*)$", lambda m: f"{m.group(1)}\n{frase}", spec(codigo), count=1)
    assert frase in texto and notas(puntuador(texto)) == [30, 25, 20, 15, 10, 100.0]
    sin_titulo = re.sub(r"(?m)^## 11\..*$", {"es": "Edge cases:", "en": "Edge cases:", "pt": "Casos de borda:"}[codigo], spec(codigo))
    assert notas(puntuador(sin_titulo))[4] == 10                              # si no hay título, vale donde se nombra


def test_los_requisitos_en_ingles_tambien_se_numeran_FR(puntuador):
    """«FR-01» es lo que se escribe muchas veces en inglés. «NFR-01» y «RNF-01» no son requisitos funcionales."""
    con_fr = re.sub(r"\bRF-", "FR-", spec("en"))
    assert notas(puntuador(con_fr)) == notas(puntuador(spec("en")))
    sin = "\n".join(linea for linea in spec("en").split("\n") if "| RF-" not in linea).replace("RNF-", "NFR-")
    assert any("Ningún requisito RF" in g for g in puntuador(sin).critical_gaps)


def _con(codigo, frase):
    return spec(codigo).replace("\n## 7.", f"\n{frase}\n\n## 7.", 1)


def test_los_terminos_vagos_se_buscan_en_el_idioma_de_la_especificacion(puntuador):
    vagas = {"es": ("El sistema responde rápidamente.", "El aviso sale pronto.", "Guarda algunos datos.", "Debe ser fácil de usar."),
             "en": ("The system answers quickly.", "The alert goes out soon.", "It saves some data.", "It must be easy to use."),
             "pt": ("O sistema responde rapidamente.", "O aviso sai em breve.", "Ele salva alguns dados.", "Deve ser fácil de usar.")}
    for codigo, frases in vagas.items():
        uno = [puntuador(_con(codigo, f)) for f in frases]
        assert all(len(i.suggestions) == 1 and "Términos vagos" in i.suggestions[0] for i in uno), (codigo, [i.suggestions for i in uno])
        assert {i.total_score for i in uno} == {95.0}, codigo          # una palabra, un solo descuento
    # «pronto» es «listo» en portugués, y un logo es un dibujo en los tres
    for codigo, frase in (("pt", "O sistema avisa quando o arquivo está pronto."), ("pt", "O sistema mostra o logo da empresa."),
                          ("es", "El sistema muestra el logo de la empresa."), ("en", "The system shows the logo of the company.")):
        assert puntuador(_con(codigo, frase)).total_score == 100.0, frase


def test_lo_que_queda_abierto_y_lo_que_se_contradice_en_los_tres_idiomas(puntuador):
    for codigo, marca in (("es", "⚠️ ABIERTO:"), ("en", "⚠️ OPEN:"), ("pt", "⚠️ ABERTO:")):
        sin_oq = spec(codigo).replace("OQ-01 | ", "")
        assert marca in sin_oq and puntuador(sin_oq).total_score == 100.0, codigo
        assert puntuador(sin_oq.replace(marca, "")).total_score == 94.0, codigo
    for codigo, palabra in (("es", "pero"), ("es", "sin embargo"), ("en", "but"), ("en", "however"), ("pt", "mas"), ("pt", "no entanto"), ("pt", "porém")):
        informe = puntuador(_con(codigo, f"RF-01 {palabra} RF-02"))
        assert any("contradicción" in s for s in informe.suggestions), (codigo, palabra)


def test_las_tildes_como_caracter_aparte_no_cambian_la_nota(puntuador):
    """Un archivo escrito en una Mac puede traer la tilde como un carácter aparte."""
    for codigo in TRES:
        assert puntuador(unicodedata.normalize("NFD", spec(codigo))).total_score == 100.0, codigo


def test_el_informe_en_ingles_y_en_portugues_no_mezcla_espanol(tmp_path):
    """Pasa por casi todos los mensajes y no deja ninguno en español."""
    for archivo in ("nada.md", "floja.md", "media.md"):
        (tmp_path / archivo).write_text(VIEJO["archivos"][archivo], encoding="utf-8")
    m = modulo(PUNTUADOR)
    frases = {c: [re.escape(re.split(r"\{", m.TEXTOS["es"][k])[0].strip()) + r"\b" for k in m.TEXTOS["es"]
                  if m.TEXTOS[c][k] != m.TEXTOS["es"][k] and len(re.split(r"\{", m.TEXTOS["es"][k])[0].strip()) > 9] for c in ("en", "pt")}
    for codigo in ("en", "pt"):
        for archivo in ("nada.md", "floja.md", "media.md"):
            for extra in ((), ("--json",)):
                salida = correr(PUNTUADOR, "--spec", archivo, *extra, en=tmp_path, lang=codigo).stdout
                assert not re.findall("|".join(frases[codigo]), salida), (codigo, archivo)
    r = correr(PUNTUADOR, "--spec", "floja.md", en=tmp_path, lang="en")
    assert "  TOTAL SCORE: 26.3/100  ·  ❌ Insufficient: go back to the interview or the draft" in r.stdout
    r = correr(PUNTUADOR, "--spec", "floja.md", en=tmp_path, lang="pt")
    assert "  PONTUAÇÃO TOTAL: 26,3/100  ·  ❌ Insuficiente: volte à entrevista ou ao rascunho" in r.stdout
