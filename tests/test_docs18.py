"""Las guías, el README y los textos de comunidad en los tres idiomas: los botones, los enlaces y que digan lo mismo.

Es el mismo motor de la herramienta ``tests/paridad_docs.py``, que dice qué corregir.
"""
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
import paridad_agentes as pa  # noqa: E402
import paridad_docs as pd  # noqa: E402

REPO = Path(__file__).resolve().parents[1]
RUTAS = [(d, i, r) for d, rutas in pd.DOCS.items() for i, r in rutas.items()]
OTROS = ("en", "pt")


def leer(ruta):
    return (REPO / ruta).read_text(encoding="utf-8")


# ------------------------------------------------------------------ los documentos
@pytest.mark.parametrize("doc, idioma, ruta", RUTAS, ids=[r for _, _, r in RUTAS])
def test_cada_documento_esta_en_los_tres_idiomas_y_empieza_con_sus_botones(doc, idioma, ruta):
    assert (REPO / ruta).is_file(), f"falta {ruta}"
    linea = leer(ruta).split("\n", 1)[0]
    assert linea == pd.selector(doc, idioma), f"{ruta}: corre python tests/paridad_docs.py selector"
    assert re.findall(r'badge/[^"]*-(\w{6})\?', linea).count(pd.ENCENDIDO) == 1


def test_no_hay_guias_en_un_solo_idioma():
    """Una guía nueva entra con sus traducciones, o esta prueba lo dice."""
    for carpeta in ("docs", "docs/en", "docs/pt"):
        assert sorted(p.stem for p in (REPO / carpeta).glob("*.md")) == sorted(pd.GUIAS), carpeta
    assert sorted(p.name for p in REPO.glob("README*.md")) == ["README.es.md", "README.md", "README.pt.md"]


@pytest.mark.parametrize("ruta", [r for _, _, r in RUTAS] + [*pd.COMUNIDAD, "CHANGELOG.md", "i18n/TRADUCIR.md", "i18n/PLAN.md", "i18n/PROGRESO.md"])
def test_los_enlaces_y_las_anclas_llegan(ruta):
    assert pd.enlaces_malos(ruta) == []


@pytest.mark.parametrize("idioma", OTROS)
@pytest.mark.parametrize("doc", list(pd.DOCS))
def test_un_documento_traducido_dice_lo_mismo_que_el_de_espanol(idioma, doc):
    problemas, faltan, _ = pd.revisar(idioma, [doc])
    assert not faltan and not problemas, "\n".join(pa.decir(p) for p in problemas)


@pytest.mark.parametrize("idioma", OTROS)
def test_no_sobran_excepciones_en_los_documentos(idioma):
    motor = pd.revisar(idioma)[2]
    sobran = [(a, r, t) for a, reglas in motor.excepciones.items() for r, ts in reglas.items()
              for t in ([""] if isinstance(ts, str) else ts) if (a, r, t) not in motor.usadas]
    assert sobran == []


# ------------------------------------------------------------------ lo que nombran existe
def _existe():
    from encorelab.agents.registry import Registry
    from encorelab.cli import AGENTS_ROOT, build_parser
    sub = next(a for a in build_parser()._actions if getattr(a, "choices", None) and "init" in a.choices)
    return set(Registry(AGENTS_ROOT).agents), set(sub.choices)


@pytest.mark.parametrize("ruta", [r for _, _, r in RUTAS] + list(pd.COMUNIDAD))
def test_los_comandos_que_nombran_existen(ruta):
    agentes, comandos = _existe()
    texto = leer(ruta)
    malos = {c for c in re.findall(r"`encorelab ([a-z][\w-]*)", texto) if c not in comandos}
    malos |= {c for c in re.findall(r"`[/$](encore[\w-]*)", texto) if c not in agentes}
    assert malos == set()


@pytest.mark.parametrize("ruta", [r for d, _, r in RUTAS if d == "AGENTES"])
def test_la_guia_de_los_agentes_tiene_una_ficha_de_cada_uno(ruta):
    agentes, _ = _existe()
    fichas = re.findall(r"^#### ([\w-]+)", leer(ruta), re.M)
    indice = re.findall(r"^\| \[`([\w-]+)`\]\([^)]+\) \| [^|]+ \|", leer(ruta), re.M)
    assert sorted(fichas) == sorted(agentes) == sorted(indice)


def test_la_pregunta_del_idioma_sale_igual_que_en_el_programa(monkeypatch, capsys):
    """La guía de instalación muestra la pregunta como sale en la terminal."""
    import encorelab.idioma as idioma
    from encorelab import setup_wizard as sw
    from conftest import publicar
    publicar(monkeypatch, "es", "en", "pt")
    monkeypatch.setattr(sw, "sugerido", lambda: "es")
    preguntas = []
    monkeypatch.setattr("builtins.input", lambda p="": preguntas.append(p) or "")
    assert sw.ask_language(sw.UI(False)) == "es"
    vista = (capsys.readouterr().out + preguntas[0]).rstrip()
    for i in pd.IDIOMAS:
        assert "```text\n" + vista + "\n```" in leer(pd.DOCS["INSTALACION"][i]), i
    assert idioma.PUBLICADOS


def test_la_demo_dice_cada_paso_en_los_tres_idiomas():
    """Cada texto de la demo va con ``t "español" "inglés" "portugués"``: ninguno suelto en español."""
    guion = leer("examples/js-a-python/run_example.sh")
    assert not re.findall(r'^ *(?:paso|nota) "(?!\$\(t )', guion, re.M)
    ternas = re.findall(r'\$\(t "((?:[^"\\]|\\.)*)" \\\n +"((?:[^"\\]|\\.)*)" \\\n +"((?:[^"\\]|\\.)*)"\)', guion)
    assert len(ternas) == guion.count('$(t "') > 25
    for es, en, pt in ternas:
        for clave in (r"`[^`]+`", r"C-\w+-\d+", r"P-\d+", r"\b\d+\b", r"/encore\w+", r"\w+\.(?:md|json)", r"--\w+", r"\$\w+"):
            assert sorted(re.findall(clave, es)) == sorted(re.findall(clave, en)) == sorted(re.findall(clave, pt)), es
        assert not pa.Motor("en", excepciones={}).quedo_en_espanol(en), en


# ------------------------------------------------------------------ los textos de comunidad
@pytest.mark.parametrize("ruta", pd.COMUNIDAD)
def test_los_textos_de_comunidad_traen_los_tres_idiomas_en_el_mismo_archivo(ruta):
    texto = leer(ruta)
    assert [t for t in re.findall(r"^## (.+)$", texto, re.M)] == ["English", "Español", "Português"]
    assert "**[English](#english)** · **[Español](#español)** · **[Português](#português)**" in texto
    partes = re.split(r"^## .+$", texto, flags=re.M)[1:]
    forma = [([len(x) for x in re.findall(r"^(#+) ", p, re.M)], len(re.findall(r"^```", p, re.M)), len(re.findall(r"^\|", p, re.M)),
              len(re.findall(r"^(?:\*|\d+\.) ", p, re.M)), sorted(re.findall(r"\]\(([^)]+)\)", p)), sorted(re.findall(r"`([^`\n]+)`", p)))
             for p in partes]
    for i in (0, 2):
        assert forma[i][:5] == forma[1][:5], ruta
    assert [len(f[5]) for f in forma] == [len(forma[1][5])] * 3, ruta


def test_lo_que_se_ve_en_pypi_esta_en_ingles():
    """PyPI muestra el README principal y la descripción: van en inglés, con los botones a los otros dos."""
    datos = leer("pyproject.toml")
    assert 'readme = "README.md"' in datos
    for clase in ("English", "Spanish", "Portuguese (Brazilian)"):
        assert f'"Natural Language :: {clase}"' in datos
    descripcion = re.search(r'^description = "(.+)"$', datos, re.M).group(1)
    assert "the agent claims, the kernel verifies" in descripcion
    assert not pa.Motor("en", excepciones={}).quedo_en_espanol(descripcion)


# ------------------------------------------------------------------ la herramienta
def test_las_anclas_son_las_de_github():
    texto = "# Uno\n\n## 🚀 Instalar en un minuto\n\n### 6a. Ruta a la medida · `/encorelab medida`\n\n## Uno\n\n```bash\n# no es un título\n```\n<a id=\"vieja\"></a>\n"
    assert pd.anclas(texto) == {"uno", "uno-1", "-instalar-en-un-minuto", "6a-ruta-a-la-medida--encorelab-medida", "vieja"}


def test_los_enlaces_de_markdown_y_de_html_se_ven_y_los_de_un_ejemplo_no():
    texto = "[a](X.md#y) y `[b](no.md)`\n\n```\n[c](no.md)\n```\n<a href=\"#z\"><img src=\"i.png\"></a>\n"
    assert pd.enlaces(texto) == [(1, "X.md#y"), (6, "#z"), (6, "i.png")]


def test_un_enlace_roto_un_ancla_que_no_existe_y_uno_a_otro_idioma_se_avisan(monkeypatch, tmp_path):
    monkeypatch.setattr(pd, "RAIZ", tmp_path)
    (tmp_path / "docs" / "en").mkdir(parents=True)
    for ruta, texto in (("docs/en/RUTAS.md", "# Routes\n\n[a](MANUAL.md#uno) [b](NADA.md) [c](#routes) [d](../MANUAL.md)\n"),
                        ("docs/en/MANUAL.md", "# One\n"), ("docs/MANUAL.md", "# Uno\n")):
        (tmp_path / ruta).write_text(texto, encoding="utf-8")
    malos = pd.enlaces_malos("docs/en/RUTAS.md")
    assert len(malos) == 3 and "ese título no existe" in malos[0] and "no lleva a ningún archivo" in malos[1] and "va a la versión en Español" in malos[2]


def test_los_botones_se_ponen_una_sola_vez(monkeypatch, tmp_path):
    monkeypatch.setattr(pd, "RAIZ", tmp_path)
    (tmp_path / "README.es.md").write_text("# Hola\n", encoding="utf-8")
    assert pd.escribir_selector() == ["README.es.md"] and pd.escribir_selector() == []
    texto = (tmp_path / "README.es.md").read_text(encoding="utf-8")
    assert texto.endswith("</p>\n\n# Hola\n") and pd.sin_selector(texto) == ("# Hola\n", 3)
