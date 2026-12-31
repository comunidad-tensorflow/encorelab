"""1.8.0 · el motor de idioma: de dónde sale cada texto, qué pasa si falta y cómo cambian las constantes.

Tres grupos: el motor solo (con una carpeta de idiomas inventada), los archivos de mensajes contra el código
(toda clave que el código pide existe, y no sobra ninguna) y el programa entero con un idioma inventado (ninguna
constante de texto queda pegada al español).
"""
import ast
import hashlib
import importlib
import json
import pkgutil
import re
from pathlib import Path

import pytest

import encorelab
from encorelab import idioma

PAQUETE = Path(encorelab.__file__).resolve().parent
MENSAJES = PAQUETE / "locales" / "es" / "mensajes"


# ------------------------------------------------------------------ el motor solo
@pytest.fixture
def carpeta(tmp_path, monkeypatch):
    """Una carpeta de idiomas mínima: español completo y un «zz» al que le falta un texto."""
    def escribir(codigo, modulo, textos):
        d = tmp_path / codigo / "mensajes"
        d.mkdir(parents=True, exist_ok=True)
        (d / f"{modulo}.json").write_text(json.dumps(textos, ensure_ascii=False), encoding="utf-8")
    escribir("es", "demo", {"hola": "Hola, {nombre}.", "solo_es": "Solo en español", "llaves": "Usa {nombre} y deja {otra} y {} tal cual"})
    escribir("zz", "demo", {"hola": "Zz {nombre}!", "llaves": "ZZ {nombre} {otra} {}"})
    for codigo, tabla in (("es", {"si": ["sí", "si"], "gramatica": {"y": "y", "articulos": ["el", "la"]}}),
                          ("zz", {"si": ["zi", "si"], "gramatica": {"y": "zy"}})):
        (tmp_path / codigo / "lectura").mkdir()
        (tmp_path / codigo / "lectura" / "demo.json").write_text(json.dumps(tabla, ensure_ascii=False), encoding="utf-8")
    (tmp_path / "es" / "plantillas").mkdir()
    (tmp_path / "es" / "plantillas" / "carta.md").write_text("Hola {nombre}\n", encoding="utf-8")
    monkeypatch.setattr(idioma, "_constantes", [])               # las constantes del programa no entran en estas pruebas
    monkeypatch.setattr(idioma, "RAIZ", tmp_path)
    yield tmp_path
    idioma.usar("es")
    monkeypatch.undo()


def test_un_texto_sale_en_el_idioma_activo_con_sus_datos(carpeta):
    assert idioma.texto("demo.hola", nombre="Ana") == "Hola, Ana."
    assert idioma.usar("zz") == "zz" and idioma.activo() == "zz"
    assert idioma.texto("demo.hola", nombre="Ana") == "Zz Ana!"


def test_si_falta_la_traduccion_sale_en_espanol_y_nada_se_cae(carpeta):
    idioma.usar("zz")
    assert idioma.texto("demo.solo_es") == "Solo en español"
    assert idioma.texto("demo.no_existe") == "[demo.no_existe]" and idioma.texto("otro.modulo") == "[otro.modulo]"
    assert idioma.hay("demo.hola") and not idioma.hay("demo.no_existe")


def test_solo_se_reemplazan_los_datos_entregados_y_de_una_sola_pasada(carpeta):
    # una llave suelta o un dato que no se entregó quedan como están: un ejemplo con llaves no rompe nada
    assert idioma.texto("demo.llaves", nombre="X") == "Usa X y deja {otra} y {} tal cual"
    # el valor de un dato no se vuelve a leer como plantilla
    assert idioma.texto("demo.llaves", nombre="{otra}", otra="B") == "Usa {otra} y deja B y {} tal cual"
    assert idioma.texto("demo.hola", nombre=3) == "Hola, 3."


def test_un_idioma_que_no_existe_deja_el_espanol(carpeta):
    assert idioma.usar("klingon") == "es" and idioma.usar("") == "es" and idioma.usar(None) == "es"
    assert idioma.existentes() == ("es", "zz")
    assert idioma.disponibles() == ("es",)                       # zz tiene carpeta pero no está publicado


@pytest.mark.parametrize("escrito,codigo", [
    ("es", "es"), ("ES", "es"), ("es-CL", "es"), ("es_CL.UTF-8", "es"), ("Español", "es"), ("espanol", "es"), ("spanish", "es"),
    (" zz ", "zz"), ("zz-ZZ", "zz"), ("pt", None), ("english", None), ("", None), (None, None), ("xx", None)])
def test_normalizar_acepta_codigo_region_y_nombre_solo_de_idiomas_que_existen(carpeta, escrito, codigo):
    assert idioma.normalizar(escrito) == codigo


def test_las_constantes_registradas_cambian_con_el_idioma_y_vuelven(carpeta):
    espacio = {}
    K = idioma.constantes(espacio, "demo")
    espacio["HOLA"] = K("HOLA")                                   # la clave sale del nombre: demo.hola
    espacio["_SOLO_ES"] = K("_SOLO_ES")                           # sin el guion bajo: demo.solo_es
    espacio["TABLA"] = K("TABLA", lambda: {"a": idioma.texto("demo.hola", nombre="A"), "n": 1})
    espacio["DERIVADA"] = K("DERIVADA", lambda: espacio["HOLA"].upper())    # se arma con otra: se registra después
    assert espacio["HOLA"] == "Hola, {nombre}." and espacio["DERIVADA"] == "HOLA, {NOMBRE}."
    idioma.usar("zz")
    assert espacio == {"HOLA": "Zz {nombre}!", "_SOLO_ES": "Solo en español", "TABLA": {"a": "Zz A!", "n": 1},
                       "DERIVADA": "ZZ {NOMBRE}!"}
    idioma.usar("es")
    assert espacio["TABLA"] == {"a": "Hola, A.", "n": 1} and espacio["DERIVADA"] == "HOLA, {NOMBRE}."


def test_leer_en_todos_los_idiomas_y_la_gramatica_de_uno(carpeta):
    assert idioma.en_todos("demo.hola", nombre="X") == ("Hola, X.", "Zz X!")
    assert idioma.en_todos("demo.solo_es") == ("Solo en español",) and idioma.en_todos("demo.nada") == ()
    assert idioma.lectura_todos("demo.si") == ("sí", "si", "zi")       # la unión, sin repetir, español primero
    assert idioma.lectura_todos("demo.gramatica.y") == ("y", "zy") and idioma.lectura_todos("demo.no.existe") == ()
    assert idioma.lectura("demo.gramatica.y") == "y" and idioma.lectura("demo.gramatica.y", "zz") == "zy"
    idioma.usar("zz")
    assert idioma.lectura("demo.gramatica.y") == "zy"
    assert idioma.lectura("demo.gramatica.articulos") == ["el", "la"]  # lo que zz no trae, del español
    assert idioma.lectura("otro.no.existe") is None


def test_una_plantilla_larga_sale_del_idioma_activo_o_del_espanol(carpeta):
    idioma.usar("zz")
    assert idioma.plantilla("carta.md", nombre="Ana") == "Hola Ana\n"
    assert idioma.plantilla("no-existe.md") == "[no-existe.md]"


def test_la_carpeta_de_skills_es_la_del_idioma_o_la_del_espanol(carpeta):
    real = idioma._PAQUETE / "es" / "skills"
    assert idioma.carpeta_skills() == real and idioma.carpeta_skills("zz") == real     # la carpeta de prueba no trae skills
    (carpeta / "zz" / "skills").mkdir()
    assert idioma.carpeta_skills("zz") == carpeta / "zz" / "skills" and idioma.carpeta_skills("es") == real
    idioma.usar("zz")
    assert idioma.carpeta_skills() == carpeta / "zz" / "skills"


def test_el_motor_no_importa_nada_del_paquete():
    tree = ast.parse((PAQUETE / "idioma.py").read_text(encoding="utf-8"))
    for n in ast.walk(tree):
        assert not (isinstance(n, ast.ImportFrom) and n.level), "idioma.py no puede importar del paquete: todos lo importan a él"
        if isinstance(n, ast.Import):
            assert all(not a.name.startswith("encorelab") for a in n.names)


# ------------------------------------------------------------------ los archivos de mensajes contra el código
def _modulos():
    return [p for p in sorted(PAQUETE.rglob("*.py")) if "locales" not in p.parts and "skills" not in p.parts]


def _modid(path: Path) -> str:
    return path.relative_to(PAQUETE).as_posix()[:-3].replace("/", "_")


def _pedidos():
    """Cada texto que el código pide: (archivo, línea, clave, datos entregados o None si no se sabe)."""
    out = []
    for path in _modulos():
        if path.name == "idioma.py":
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for n in ast.walk(tree):
            if not (isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.args):
                continue
            a0 = n.args[0]
            if n.func.id in ("texto", "en_todos"):
                assert isinstance(a0, ast.Constant) and isinstance(a0.value, str), \
                    f"{path.name}:{n.lineno}: la clave de texto() va escrita, no calculada (así se puede revisar)"
                datos = None if any(k.arg is None for k in n.keywords) else {k.arg for k in n.keywords}
                out.append((path, n.lineno, a0.value, datos))
            elif n.func.id == "_K" and len(n.args) == 1 and isinstance(a0, ast.Constant):
                out.append((path, n.lineno, f"{_modid(path)}.{a0.value.lstrip('_').lower()}", None))
    return out


def _plantillas_pedidas():
    """Cada texto largo que el código pide: (archivo, línea, nombre de la plantilla, datos entregados)."""
    out = []
    for path in _modulos():
        if path.name == "idioma.py":
            continue
        for n in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "plantilla":
                assert n.args and isinstance(n.args[0], ast.Constant) and isinstance(n.args[0].value, str), \
                    f"{path.name}:{n.lineno}: el nombre de plantilla() va escrito, no calculado"
                out.append((path, n.lineno, n.args[0].value, {k.arg for k in n.keywords if k.arg}))
    return out


def _catalogos(codigo="es"):
    return {f.stem: json.loads(f.read_text(encoding="utf-8")) for f in sorted((PAQUETE / "locales" / codigo / "mensajes").glob("*.json"))}


def test_toda_clave_que_el_codigo_pide_existe_en_espanol():
    cat = _catalogos()
    faltan = [f"{p.name}:{ln} {clave}" for p, ln, clave, _ in _pedidos()
              if clave.partition(".")[2] not in cat.get(clave.partition(".")[0], {})]
    assert not faltan, "claves que el código pide y no están en locales/es/mensajes:\n" + "\n".join(faltan[:20])


def test_las_plantillas_que_el_codigo_pide_existen_y_no_sobra_ninguna():
    carpeta = PAQUETE / "locales" / "es" / "plantillas"
    estan = {f.name for f in carpeta.iterdir()}
    pedidas = _plantillas_pedidas()
    assert {nombre for _, _, nombre, _ in pedidas} == estan
    for path, ln, nombre, datos in pedidas:
        contenido = (carpeta / nombre).read_bytes()
        assert contenido.endswith(b"\n") and b"\r" not in contenido, nombre           # se leen y se escriben tal cual
        huecos = set(re.findall(r"\{([A-Za-z_][A-Za-z0-9_]*)\}", contenido.decode("utf-8")))
        assert datos <= huecos, f"{path.name}:{ln} {nombre}: entrega {sorted(datos - huecos)} y la plantilla no lo usa"


def test_no_sobra_ningun_texto_en_los_archivos_de_mensajes():
    pedidas = {clave for _, _, clave, _ in _pedidos()}
    sobran = [f"{mod}.{k}" for mod, textos in _catalogos().items() for k in textos if f"{mod}.{k}" not in pedidas]
    assert not sobran, "textos que ya nadie pide (bórralos de los tres idiomas):\n" + "\n".join(sobran[:20])


def test_cada_dato_que_el_codigo_entrega_tiene_su_lugar_en_el_texto():
    cat = _catalogos()
    mal = []
    for path, ln, clave, datos in _pedidos():
        mod, _, nombre = clave.partition(".")
        texto = cat.get(mod, {}).get(nombre)
        if texto is None or not datos:
            continue
        huecos = set(re.findall(r"\{([A-Za-z_][A-Za-z0-9_]*)\}", texto))
        if datos - huecos:
            mal.append(f"{path.name}:{ln} {clave}: entrega {sorted(datos - huecos)} y el texto no lo usa")
    assert not mal, "\n".join(mal[:20])


def test_los_archivos_de_mensajes_son_planos_ordenados_por_modulo_y_solo_traen_texto():
    conocidos = {_modid(p) for p in _modulos()}
    for mod, textos in _catalogos().items():
        assert mod in conocidos, f"{mod}.json no corresponde a ningún módulo"
        assert textos and all(isinstance(k, str) and isinstance(v, str) for k, v in textos.items()), mod
        assert all(re.fullmatch(r"[a-z0-9_]+(\.[a-z0-9_]+)*", k) for k in textos), f"{mod}: claves en minúsculas, con puntos"
        assert all(v.strip() for v in textos.values()), f"{mod}: un texto vacío no es un texto"


# ------------------------------------------------------------------ el programa entero con un idioma inventado
def _todo_cargado():
    for m in pkgutil.walk_packages(encorelab.__path__, "encorelab."):
        if ".locales" not in m.name and not m.name.endswith("__main__"):
            importlib.import_module(m.name)


def _foto():
    """El valor de cada constante registrada, tal como está ahora."""
    return [(espacio.get("__name__"), nombre, repr(espacio[nombre])) for espacio, nombre, _ in idioma._constantes]


def test_ninguna_constante_de_texto_queda_pegada_al_espanol(idioma_falso):
    _todo_cargado()
    antes = _foto()
    assert len(antes) > 200                                       # el registro tiene lo que debe: no se vació
    idioma.usar(idioma_falso)
    con_zz = _foto()
    pegadas = [f"{mod}.{nombre}" for (mod, nombre, a), (_, _, b) in zip(antes, con_zz) if a == b]
    assert not pegadas, "constantes que no cambian con el idioma:\n" + "\n".join(pegadas)
    assert all("⟦" in valor for _, _, valor in con_zz)
    idioma.usar("es")
    assert _foto() == antes                                       # y vuelven exactas


def test_nadie_guarda_una_copia_vieja_de_una_constante_de_otro_modulo(idioma_falso):
    """`from .x import NOMBRE` al cargar el módulo deja una copia que no cambia con el idioma: se importa el módulo."""
    import sys
    _todo_cargado()
    en_espanol = [(espacio, nombre, espacio[nombre]) for espacio, nombre, _ in idioma._constantes]
    idioma.usar(idioma_falso)
    modulos = [(n, vars(m)) for n, m in sorted(sys.modules.items()) if n.startswith("encorelab") and m is not None]
    viejas = []
    for espacio, nombre, valor in en_espanol:
        if espacio[nombre] == valor:
            continue                                              # no cambió: la otra prueba dice por qué
        viejas += [f"{n}.{nombre} (copia de {espacio.get('__name__')}.{nombre})" for n, otro in modulos
                   if otro is not espacio and nombre in otro and otro[nombre] == valor]
    assert not viejas, "copias que quedaron en el idioma anterior:\n" + "\n".join(viejas)


# ------------------------------------------------------------------ nada de texto en el código
_PALABRA = re.compile(r"[A-Za-zÁÉÍÓÚÜÑáéíóúüñ]{2,}")
_COMUNES = set("""el la los las un una de del que en y o no se con por para es su tu te lo al ya más mas sin este esta esa ese
hay si sí como cada todo toda todos todas nada solo sobre entre desde hasta cuando donde qué cuál cómo quién ni pero
fue ser está están son tiene falta usa corre archivo archivos carpeta proyecto agente agentes ruta etapa fase
versión nueva nuevo comando persona sistema código texto""".split())
PERMITIDO = Path(__file__).parent / "datos" / "espanol_en_el_codigo.json"
# Módulos que llevan sus textos adentro a propósito (sección 3 de i18n/PLAN.md): corren sin el paquete.
CON_TEXTO_PROPIO = {"hooks/check_policy.py"}
LARGO = 80          # de un texto largo (el código de un lanzador) se anota el comienzo


def _parece_espanol(s: str) -> bool:
    if re.search(r"[áéíóúñ¿¡Ñ]", s, re.I) and re.search(r"[A-Za-z]{2}", s):
        return True
    palabras = [w.lower() for w in _PALABRA.findall(s)]
    return len(palabras) >= 2 and " " in s.strip() and any(w in _COMUNES for w in palabras)


def _espanol_en(path: Path):
    """Las cadenas de un módulo que parecen una frase en español y no son documentación: {(ámbito, texto)}."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    padre = {hijo: nodo for nodo in ast.walk(tree) for hijo in ast.iter_child_nodes(nodo)}
    doc = set()
    for n in ast.walk(tree):
        if isinstance(n, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)) and n.body:
            b = n.body[0]
            if isinstance(b, ast.Expr) and isinstance(b.value, ast.Constant) and isinstance(b.value.value, str):
                doc.add(b.value)

    def ambito(n):
        nombres, q = [], padre.get(n)
        while q is not None:
            if isinstance(q, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                nombres.append(q.name)
            elif isinstance(q, (ast.Assign, ast.AnnAssign)) and isinstance(padre.get(q), ast.Module):
                t = q.targets[0] if isinstance(q, ast.Assign) else q.target
                nombres.append(t.id if isinstance(t, ast.Name) else "<módulo>")
            q = padre.get(q)
        return ".".join(reversed(nombres)) or "<módulo>"

    out = set()
    for n in ast.walk(tree):
        if n in doc:
            continue
        if isinstance(n, ast.JoinedStr):
            texto = "".join(v.value if isinstance(v, ast.Constant) else "{}" for v in n.values)
        elif isinstance(n, ast.Constant) and isinstance(n.value, str) and not isinstance(padre.get(n), ast.JoinedStr):
            texto = n.value
        else:
            continue
        p = padre.get(n)
        if isinstance(p, ast.FormattedValue) and p.format_spec is n:
            continue
        if _parece_espanol(texto):
            out.add((ambito(n), texto))
    return out


def test_no_queda_texto_en_espanol_en_el_codigo_fuera_de_lo_anotado():
    """Todo texto para la persona vive en locales/. Lo que el código conserva en español está anotado, con su motivo
    (``tests/datos/espanol_en_el_codigo.json``): claves que se guardan o se comparan, marcas de archivo y el código
    de los lanzadores. Un texto nuevo va a los mensajes; el vocabulario con que se lee, a ``lectura/``."""
    anotado = json.loads(PERMITIDO.read_text(encoding="utf-8"))
    assert all(len(x) == 4 and x[3].strip() for x in anotado), "cada anotación lleva módulo, ámbito, texto y motivo"
    permitido = {(a, b, c) for a, b, c, _ in anotado}
    hallado = set()
    for path in _modulos():
        rel = path.relative_to(PAQUETE).as_posix()
        if rel in CON_TEXTO_PROPIO or rel == "idioma.py":
            continue
        hallado |= {(rel, ambito, texto[:LARGO]) for ambito, texto in _espanol_en(path)}
    nuevos = sorted(hallado - permitido)
    assert not nuevos, ("texto en español en el código (pásalo a locales/es/mensajes con texto(), o anótalo en "
                        f"{PERMITIDO.name} con su motivo):\n" + "\n".join(f"{a} · {b} · {c!r}" for a, b, c in nuevos[:25]))
    viejos = sorted(permitido - hallado)
    assert not viejos, (f"anotaciones de {PERMITIDO.name} que ya no existen en el código (bórralas):\n"
                        + "\n".join(f"{a} · {b} · {c!r}" for a, b, c in viejos[:25]))


# ------------------------------------------------------------------ el español no cambia sin querer
FOTO = Path(__file__).parent / "datos" / "textos_es_1_7.json"
# Textos en español que cambiaron a propósito desde que salieron del código: clave -> motivo. Van en archivos
# tests/datos/cambios_aprobados/<tema>.json, cada uno un objeto {"módulo.clave": "motivo"}.
# Esta prueba y sus archivos se retiran al publicar la 1.8.0: desde ahí el español se cuida como cualquier otro cambio.
CAMBIOS_APROBADOS: dict = {}
for _archivo in sorted((Path(__file__).parent / "datos" / "cambios_aprobados").glob("*.json")):
    CAMBIOS_APROBADOS.update(json.loads(_archivo.read_text(encoding="utf-8")))


def _huella(contenido: str) -> str:
    return hashlib.sha256(contenido.encode("utf-8")).hexdigest()[:12]


def _textos_de_hoy() -> dict:
    hoy = {f"{mod}.{k}": _huella(v) for mod, textos in _catalogos().items() for k, v in textos.items()}
    for f in sorted((PAQUETE / "locales" / "es" / "plantillas").iterdir()):
        hoy[f"plantillas/{f.name}"] = _huella(f.read_text(encoding="utf-8"))
    return hoy


def test_el_espanol_solo_cambia_donde_esta_aprobado():
    """Al sacar los textos del código se comprobó que lo que EncoreLab muestra en español quedó idéntico. Esta foto
    de ese momento avisa si después un texto en español cambia o desaparece sin que nadie lo haya decidido."""
    foto = json.loads(FOTO.read_text(encoding="utf-8"))
    hoy = _textos_de_hoy()
    distintos = sorted(k for k, h in foto.items() if hoy.get(k) != h and k not in CAMBIOS_APROBADOS)
    assert not distintos, ("textos en español que cambiaron o desaparecieron sin estar en CAMBIOS_APROBADOS:\n"
                           + "\n".join(distintos[:25]))
    sobran = sorted(k for k in CAMBIOS_APROBADOS if k not in foto or hoy.get(k) == foto[k])
    assert not sobran, "aprobados que no cambiaron o que no estaban en la foto (bórralos):\n" + "\n".join(sobran)


def test_el_paquete_que_se_instala_lleva_la_carpeta_de_idiomas():
    """Sin `locales/` en los datos del paquete, EncoreLab instalado con pip mostraría claves en vez de textos."""
    datos = (PAQUETE.parent / "pyproject.toml").read_text(encoding="utf-8")
    assert re.search(r'^encorelab = \[[^\]]*"locales/\*\*/\*"', datos, re.M)
