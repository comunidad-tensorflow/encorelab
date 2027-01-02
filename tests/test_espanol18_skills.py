"""1.8: el español de las skills, tal como va a servir de original para las traducciones.

Tres cosas que se comprueban solas: que no vuelva el portugués (menos las claves que lee un programa o un esquema), que
todo lo que una skill cita exista (agentes, comandos de ``encorelab`` con sus opciones, rutas del paquete) y que las tres
puertas de entrada se fijen en el idioma del proyecto.
"""
from __future__ import annotations

import argparse
import functools
import json
import re
import shutil
from pathlib import Path

import pytest

from encorelab import idioma
from encorelab.agents.registry import Registry
from encorelab.claims.metrics import compute_metrics
from encorelab.claims.model import Claim, Evidence
from encorelab.cli import AGENTS_ROOT, build_parser
from encorelab.render.markdown import render_confidence_report
from tests.conftest import publicar, run_cli

SKILLS = Path(AGENTS_ROOT)
DOORS = ("encorelab", "encoreauto", "encoreidea")
STAGES = {"encoreforge": "Forja", "encoreshift": "Giro", "encorecraft": "Oficio", "encorebuild": "Obra"}
TEXT = (".md", ".yaml", ".yml", ".json", ".feature")


@functools.lru_cache(maxsize=None)
def textos():
    """Los textos de las skills propias (sin ``vendored/``, que es de otros, ni los scripts), por ruta relativa."""
    return {p.relative_to(SKILLS).as_posix(): p.read_text(encoding="utf-8") for p in sorted(SKILLS.rglob("*"))
            if p.is_file() and p.suffix in TEXT and "vendored" not in p.relative_to(SKILLS).parts}


@functools.lru_cache(maxsize=None)
def carpetas():
    """La carpeta de cada agente, por su nombre."""
    return {p.parent.name: p.parent for p in SKILLS.rglob("SKILL.md")}


def skill(nombre):
    return (carpetas()[nombre] / "SKILL.md").read_text(encoding="utf-8")


# ------------------------------------------------------------------ 1. no vuelve el portugués
# Palabras que el portugués escribe así y el español no. Ninguna existe en español.
PORTUGUES = frozenset("""
    não você vocês são também através além até então arquivo arquivos usuário usuários cópia fonte fontes canônica artefatos projeto
    projetos faixa baseada complexidade senioridade custo custos abaixo acima houver uma umas risco riscos subiu pontos
    dúvida dúvidas sufixo prefixo retangulo retângulo vermelho tela telas nome nomes fluxo fluxos pagamento pagamentos loja
    lojas leitora executa executar escreve escrever adendo adendos estoque itens criado criada vegetais
    composição imutabilidade supervisão excecoes exceções opcao opção opções relatório ficheiro baixo origem taxa taxas dados
    desenvolvedor preço preços preco precos encomenda ferramenta ferramentas muitos muitas sugestão sessão versão ação ações
    informação configuração atualizar atualização pessoa pessoas fisica serviço serviços servico servicos recorrente faz outro
    outros governo pequena cidade falhou moeda unidade lucro presumido somente guinada ofício leitura gravação
    excluir deletar mudança mudanças novo novos velho estão isso isto pelo pela pelos pelas ao aos às sem numa seu
    sua seus suas meu minha equipe membros tarefa tarefas passo passos teste testes resposta respostas pergunta perguntas
    lacuna decisão decisões revisao revisão geracao geração escavacao escavação interpretacao interpretação reconhecimento
    ideação regras regra negócio tabela tabelas coluna linha linhas chave chaves aplicativo janela botão botao senha
    cadastro cadastrar quantidade comissão imposto impostos receita receitas despesa média melhor pior maior mais muito
    pouco desempenho segurança qualidade manutenção melhoria correção erro erros falha falhas concluído fechado
    sob vazio vazia fim liquido composicao supervisao esforco perfis
    """.split())
# El portugués que sí se queda: claves y valores que lee un esquema o un programa. No se traducen.
CLAVES = frozenset("""
    pessoa_fisica api_servico ferramenta_interna tanto_faz encomenda muitos recorrente outro pequena_empresa governo
    busca_falhou moeda_diferente unidade_diferente fora_do_alcance cidade loja precos origem simples_servicos lucro_presumido
    """.split())
# Nombres propios de instituciones y fuentes de Brasil y Portugal, el sinónimo que el profile todavía acepta, las fases de
# Reversa con su equivalencia y el nombre de la etapa en portugués que entiende /encoreauto.
NOMBRES = ("Receita Federal", "Lucro Presumido", "Segurança Social", "Sistemas de Informação", "y `baixo` como sinónimos",
           "reconhecimento=reconocimiento, escavacao=excavacion, interpretacao=interpretacion, geracao=generacion, revisao=revision",
           "Vale igual con `until` o `até`", "`até a Guinada`")


def portugues_en(texto):
    """Las palabras en portugués de un texto, también dentro de un identificador (``pedido_itens``)."""
    texto = " ".join(texto.split())
    for nombre in NOMBRES:
        texto = texto.replace(nombre, " ")
    vistas = set()
    for ficha in re.findall(r"\w+", texto.lower()):
        if ficha in CLAVES:
            continue
        vistas.update(w for w in re.findall(r"[^\W\d_]+", ficha) if w in PORTUGUES)
    return sorted(vistas)


def test_ninguna_skill_trae_palabras_en_portugues():
    """Quedaban en ejemplos, huecos de plantilla, nombres de archivo inventados y descripciones cortas."""
    assert {ruta: malas for ruta, texto in textos().items() for malas in [portugues_en(texto)] if malas} == {}
    assert len(textos()) > 250                                               # si baja, se dejó de mirar algo


def test_el_buscador_de_portugues_distingue_los_dos_idiomas():
    assert portugues_en("Auditoria leitora estrita. Executa o actions.md e escreve progress") == ["escreve", "executa", "leitora"]
    assert portugues_en("`042-pagamento-pix`, `<fluxo>`, `pedido_itens`, `liquido_unidade`") \
        == ["fluxo", "itens", "liquido", "pagamento", "unidade"]
    assert portugues_en("canal `loja`, `precos`, `ferramenta_interna` y «busca_falhou»; fuente: Receita Federal") == []
    assert portugues_en("El equipo anota cada tarea y sus archivos: nada nuevo, salvo un menor riesgo para la persona.") == []


def test_cada_clave_en_portugues_que_se_queda_la_lee_de_verdad_un_esquema():
    """Si una clave deja de estar en los esquemas de precios, o en la tabla de regímenes, ya no hay por qué dejarla."""
    claves = set()

    def recorre(nodo):
        if isinstance(nodo, dict):
            claves.update(nodo)
            for valor in nodo.values():
                recorre(valor)
        elif isinstance(nodo, list):
            for valor in nodo:
                recorre(valor)
        elif isinstance(nodo, str) and " " not in nodo:
            claves.add(nodo)
    for ruta, texto in textos().items():
        if ruta.startswith("extended/pricing/") and ruta.endswith("-schema.json"):
            recorre(json.loads(texto))
    regimenes = textos()["extended/pricing/encore-pricing-profile/references/tax-regimes.md"]
    claves.update(re.findall(r"^\| (\w+) \|", regimenes, re.M))
    assert sorted(CLAVES - claves) == []


def test_las_descripciones_cortas_estan_en_espanol():
    """Codex muestra ``short_description``: cuatro estaban en portugués aunque la skill ya estaba en español."""
    for nombre, carpeta in sorted(carpetas().items()):
        if "vendored" in carpeta.relative_to(SKILLS).parts:
            continue
        interfaz = (carpeta / "agents" / "openai.yaml").read_text(encoding="utf-8")
        corta = re.search(r'^  short_description: "(.+)"$', interfaz, re.M).group(1)
        assert portugues_en(corta) == [], f"{nombre}: {corta}"
        larga = re.search(r'^description: "(.*)"$', skill(nombre), re.M).group(1)
        assert len(larga.encode("utf-8")) <= 1024, nombre


def test_los_generos_que_el_portugues_cambia_estan_bien():
    """«o estágio físico» y «um adendo» son masculinos; «la etapa física» y «una adenda», no."""
    malo = re.compile(r"\b(?:el|un|del|al|este|cada uno de los) \**(?:etapa|adenda)s?\b|\betapas? físicos?\b|\betapa: <físico>", re.I)
    assert malo.findall("el **etapa física**, un adenda, la etapa física y una adenda") == ["el **etapa", "un adenda"]
    assert {r: malo.findall(t) for r, t in textos().items() if malo.search(t)} == {}


# ------------------------------------------------------------------ 2. lo que se cita existe
AGENTE = re.compile(r"(?<![\w-])encore-[a-z0-9]+(?:-[a-z0-9]+)*(?![\w-])")
# No son agentes: etiquetas ``<meta>``, identificadores y clases del HTML del mini-sitio, y los ``$id`` de los esquemas.
NO_AGENTE = frozenset(("encore-category", "encore-producer-agent", "encore-generated-at", "encore-placeholder",
                       "encore-template", "encore-doc-nav", "encore-error-panel", "encore-warning-banner", "encore-toast"))


def agentes_que_faltan(texto, catalogo):
    return sorted({a for a in AGENTE.findall(texto)
                   if a not in catalogo and a not in NO_AGENTE and not re.fullmatch(r"encore-pricing-\w+-v\d+", a)})


def test_cada_agente_que_nombra_una_skill_existe():
    """«encore-security-auditor» era el productor de ejemplo de un informe: no hay agente con ese nombre."""
    catalogo = frozenset(Registry(SKILLS).agents)
    assert {r: m for r, t in textos().items() for m in [agentes_que_faltan(t, catalogo)] if m} == {}
    assert agentes_que_faltan('{"producer": "encore-security-auditor"}, encore-writer y <meta name="encore-category">',
                              catalogo) == ["encore-security-auditor"]


@functools.lru_cache(maxsize=None)
def ordenes():
    """``{comando: (opciones, acciones)}`` de ``encorelab``, leído de su analizador de argumentos."""
    grupo = next(a for a in build_parser()._actions if isinstance(a, argparse._SubParsersAction))
    return {nombre: ({o for a in p._actions for o in a.option_strings},
                     next((set(map(str, a.choices)) for a in p._actions if not a.option_strings and a.choices), set()))
            for nombre, p in grupo.choices.items()}


def codigo_de(texto):
    """Lo que el texto pone como código: cada línea de un bloque y cada trozo entre acentos graves."""
    bloques = re.findall(r"^[ >]*```.*?^[ >]*```", texto, re.S | re.M)
    for bloque in bloques:
        yield from re.sub(r"\\\n\s*", " ", bloque).splitlines()
        texto = texto.replace(bloque, "\n")
    for trozo in re.findall(r"`([^`]+)`", texto):
        yield " ".join(trozo.split())


def ordenes_malas(texto):
    """``(citas de encorelab, las que no existen)``: el comando, su acción o una de sus opciones."""
    citas, malas = 0, []
    for codigo in codigo_de(texto):
        for resto in re.findall(r"(?<![\w/.-])encorelab\s+(?=[a-z-])([^`«»\"“”\n|]*)", codigo):
            partes = [x.strip(".,;:[]()") for x in re.split(r"\s+(?:&&|;|#)|\)|;|→", resto)[0].split()]
            if not partes or partes[0].startswith("-"):
                continue
            citas += 1
            if partes[0] not in ordenes():
                malas.append(f"encorelab {partes[0]}")
                continue
            opciones, acciones = ordenes()[partes[0]]
            malas += [f"encorelab {partes[0]} {p}" for p in partes[1:] if p.startswith("--") and p.split("=")[0] not in opciones]
            if acciones and len(partes) > 1 and re.fullmatch(r"[a-z-]+", partes[1]) and not partes[1].startswith("-") \
                    and partes[1] not in acciones:
                malas.append(f"encorelab {partes[0]} {partes[1]}")
    return citas, malas


def test_cada_comando_de_encorelab_que_cita_una_skill_existe_con_sus_opciones():
    revisadas = {ruta: ordenes_malas(texto) for ruta, texto in textos().items()}
    assert {ruta: malas for ruta, (_, malas) in revisadas.items() if malas} == {}
    assert sum(citas for citas, _ in revisadas.values()) > 1000              # si baja, se dejaron de ver las citas
    assert ordenes_malas("`encorelab volar`, `encorelab state brincar` y `encorelab decide add --inventada x`; `encorelab state show`") \
        == (4, ["encorelab volar", "encorelab state brincar", "encorelab decide --inventada"])


RUTA = re.compile(r"(?<![\w/<.>-])((?:[\w.<>*{}-]+/)+[\w.<>*{}-]+\.(?:md|ya?ml|json|py|feature|js|html|txt|sh|tpl)(?:\.tpl)?)(?![\w/])")
PROPIAS = ("references", "templates", "scripts", "agents")


def rutas_que_faltan(ruta, texto):
    """Las rutas del paquete que cita un archivo y no están: las de su propia carpeta y las de una carpeta hermana.

    ``assets/`` no cuenta: es también la carpeta del mini-sitio que se genera en el proyecto de la persona.
    """
    carpeta = next(c for c in carpetas().values() if SKILLS / ruta == c / "SKILL.md" or c in (SKILLS / ruta).parents)
    faltan = []
    for cita in RUTA.findall(texto):
        primera = cita.split("/")[0]
        if "<" in cita or "*" in cita or "{" in cita:
            continue
        if primera in PROPIAS and not any((base / cita).exists() for base in (carpeta, (SKILLS / ruta).parent)):
            faltan.append(cita)
        elif primera in carpetas() and not (carpetas()[primera].parent / cita).exists():
            faltan.append(cita)
    return sorted(set(faltan))


def test_cada_ruta_del_paquete_que_cita_una_skill_existe():
    """El equipo de documentación mandaba a correr scripts y a usar plantillas HTML que el paquete no trae."""
    assert {r: f for r, t in textos().items() for f in [rutas_que_faltan(r, t)] if f} == {}
    mapper = "extended/docs/encore-docs-mapper/SKILL.md"
    assert rutas_que_faltan(mapper, "corre `templates/documentation/scripts/extract_modules.py` con `references/extraction-policy.md`, "
                                    "`encore-docs-publisher/references/chasis.md` y `encore-docs-publisher/references/otro.md`") \
        == ["encore-docs-publisher/references/otro.md", "templates/documentation/scripts/extract_modules.py"]


SECCION = re.compile(r"`(?:[\w<>.-]+/)*([\w<>-]+/)?([\w-]+\.md)`? § (?:\*([^*]+)\*|\"([^\"]+)\"|([^`*\"|,.:;()]+))")


def secciones_que_faltan(texto):
    """``(citas, las que no llevan a un título)``: «`archivo.md` § Sección», si el paquete trae ese archivo o su plantilla."""
    citas, faltan = 0, []
    for carpeta, archivo, *nombres in SECCION.findall(" ".join(texto.split())):
        seccion = next(n for n in nombres if n).strip()
        destinos = [t for r, t in textos().items() if r.endswith(f"/{carpeta}{archivo}")]
        if not destinos and archivo != "SKILL.md":                           # «_encore_sdd/migration/parity_specs.md»
            destinos = [t for r, t in textos().items() if r.endswith(f"/{archivo}")]
        if not destinos and archivo != "SKILL.md":
            continue                                                         # un documento del proyecto, sin plantilla
        citas += 1
        if not any(re.search(rf"^#+ .*{re.escape(seccion)}", t, re.M) for t in destinos):
            faltan.append(f"{archivo} § {seccion}")
    return citas, faltan


def test_cada_seccion_que_cita_una_skill_existe():
    """El traspaso mandaba a «Honra al paradigma elegido»: la plantilla la llama «Respeto al…» y la de topología no estaba."""
    revisadas = {ruta: secciones_que_faltan(texto) for ruta, texto in textos().items()}
    assert {ruta: faltan for ruta, (_, faltan) in revisadas.items() if faltan} == {}
    assert sum(citas for citas, _ in revisadas.values()) > 60
    assert secciones_que_faltan("`target_architecture.md § Honra al paradigma elegido`, `target_architecture.md § Componentes`, "
                                "`encorelab/references/piloto-automatico.md` § *Paso a paso* y `encore-sereno/SKILL.md` § *Nada*") \
        == (4, ["target_architecture.md § Honra al paradigma elegido", "SKILL.md § Nada"])


def test_lo_derivado_a_codificacion_se_llama_igual_en_todo_el_equipo():
    """El Reconstructor buscaba «REFERIDOS A CODIFICACIÓN» y la plantilla escribe «DERIVADO A CODIFICACIÓN»: no los hallaba."""
    dichos = {(r, d.lower()) for r, t in textos().items()
              for d in re.findall(r"\b\w+ a (?:la )?codificación\b", t, re.I) if re.match("referid|derivad", d, re.I)}
    assert len({r for r, _ in dichos}) >= 6
    assert {d for _, d in dichos} == {"derivado a codificación", "derivados a codificación"}
    for plantilla in ("handoff.md", "ambiguity_log.md"):
        texto = (carpetas()["encore-migrate"] / "references" / "templates" / plantilla).read_text(encoding="utf-8")
        assert "\n## Ítems derivados a codificación\n" in texto, plantilla
    assert 'la sección "Ítems derivados a codificación"' in skill("encore-reconstructor")


def test_los_requisitos_salen_con_los_id_que_otras_skills_buscan():
    """``encore-audit`` sigue cada ``RF`` y ``encore-pricing-size`` los cuenta: la lista de secciones tiene que pedirlos."""
    texto = skill("encore-requirements")
    for seccion, prefijo in (("4. Reglas de negocio nuevas o modificadas", "RN"), ("5. Requisitos funcionales", "RF"),
                             ("6. Requisitos no funcionales", "RNF")):
        linea = next(x for x in texto.splitlines() if f"`## {seccion}`" in x)
        assert f"`{prefijo}-01`" in linea, linea


def test_ninguna_skill_de_migracion_cita_una_pregunta_abierta_que_nadie_define():
    """Decían «es OQ-02» y «(OQ-03)»: eran de una lista que el paquete no trae."""
    citas = {r: re.findall(r"\bOQ-\d+", t) for r, t in textos().items() if r.startswith("extended/migration/")}
    assert {r: c for r, c in citas.items() if c} == {}


def test_nadie_manda_a_cargar_una_plantilla_del_proyecto_que_encorelab_no_crea():
    """``.encorelab/templates/`` solo existe si el proyecto la puso: cada cita dice qué hacer cuando no está."""
    for ruta, texto in textos().items():
        for linea in texto.splitlines():
            if ".encorelab/templates/" in linea and "<nombre>" not in linea:
                assert "si el proyecto" in linea.lower() or "que el proyecto tenga" in linea, f"{ruta}: {linea[:120]}"


def test_las_secciones_finas_del_expres_llevan_los_numeros_del_ciclo_completo():
    """El exprés escribe unas pocas secciones «con el número canónico»: ese número tiene que estar escrito en alguna parte."""
    completo = {"requirements.md": skill("encore-requirements"), "roadmap.md": skill("encore-plan"), "actions.md": skill("encore-to-do")}
    expres = skill("encore-code-express")
    for archivo, texto in completo.items():
        parte = expres.split(f"\n### {archivo}\n", 1)[1].split("\n### ", 1)[0].split("\n## ", 1)[0]
        finas = set(re.findall(r"`(## (?:\d+\. |Fase \d, )[^`]+)`", parte))
        assert len(finas) >= 2, archivo
        assert finas <= set(re.findall(r"`(## (?:\d+\. |Fase \d, )[^`]+)`", texto)), archivo


# ------------------------------------------------------------------ 3. los nombres y valores son los de EncoreLab
def test_el_director_nombra_las_etapas_en_espanol():
    """La tabla del Director decía Forge, Shift, Craft y Build: son los nombres en inglés."""
    filas = dict(re.findall(r"^\| [IVX]+ · (\w+) \| `/(\w+)` \|", skill("encorelab"), re.M))
    assert {orden: etapa for etapa, orden in filas.items()} == STAGES
    sueltas = re.compile(r"\b(?:(?:[Ee]l|[Dd]el|[Ee]n|[Mm]odo|la) \**)(Forge|Shift|Craft|Build)\b")
    assert sueltas.findall("si el Forge no terminó, en **Craft**; EncoreForge no cuenta") == ["Forge", "Craft"]
    assert {r: sueltas.findall(t) for r, t in textos().items() if r.startswith("core/") and sueltas.search(t)} == {}


def test_los_valores_por_defecto_que_dicen_las_skills_son_los_del_programa():
    """Si nadie elige nivel (``init --bare``) queda ``esencial``, y el idioma es ``es``: una skill decía ``completo`` y dos ``Español``."""
    alma = skill("encore-extract-soul")
    assert "`doc_level` (por defecto `esencial`)" in alma and "`doc_level` (por defecto `completo`)" not in alma
    codigo = re.compile(r'"?(?:doc|chat)_language"?`?\s*[:=]\s*[`"]([^`"]+)[`"]')
    valores = {(r, v) for r, t in textos().items() for v in codigo.findall(t)}
    assert codigo.findall('"doc_language": "Español"') == ["Español"]
    assert valores and {v for _, v in valores} <= {"es", "en", "pt"}, valores


def test_la_plantilla_del_informe_de_confianza_es_lo_que_escribe_el_kernel(tmp_path):
    """La plantilla enseñaba otro informe, con secciones que el kernel no escribe. Ahora el ejemplo sale de él."""
    unidades = {"auth": (8, 3, 1, 0), "orders": (12, 5, 2, 1), "payments": (6, 8, 4, 2)}           # 🟢, 🟡, 🔴, bloqueantes
    archivos = {"auth": 4, "orders": 6, "payments": 5, "notifications": 3}
    claims = []
    for unidad, (firmes, medias, cachos, bloqueantes) in unidades.items():
        for i, confianza in enumerate(["confirmed"] * firmes + ["inferred"] * medias + ["gap"] * cachos):
            claims.append(Claim(
                id=f"C-{unidad}-{i + 1:03d}", unit=unidad, kind="business_rule", statement="x", confidence=confianza,
                source_agent="t", question="¿?" if confianza == "gap" else None,
                blocking=confianza == "gap" and i - firmes - medias < bloqueantes,
                status="validated" if confianza == "confirmed" and i < 3 else
                       "rejected" if unidad == "orders" and i == 3 else "open",
                evidence=[Evidence(path=f"src/{unidad}/f{i % archivos[unidad]}.py", line_start=1)]))
    hechos = {"files": [{"path": f"src/{u}/f{i}.py", "lang": "Python", "loc": 10} for u, n in archivos.items() for i in range(n)],
              "modules": [{"path": f"src/{u}", "files": [f"src/{u}/f{i}.py" for i in range(n)]} for u, n in archivos.items()]}
    revision = {"passed": True, "evidence": {"ok": 49, "unstamped": 0, "drifted": 0, "missing": 0}, "violations": [],
                "suggestions": ["a", "b"]}
    escrito = render_confidence_report(tmp_path, compute_metrics(claims, hechos, revision), revision, "Tienda Demo")
    plantilla = (carpetas()["encore-reviewer"] / "references" / "confidence-report-template.md").read_text(encoding="utf-8")
    ejemplo = plantilla.split("\n## Ejemplo de archivo generado\n", 1)[1].split("```markdown\n", 1)[1].split("```", 1)[0]
    limpio = lambda texto: [linea.rstrip() for linea in texto.strip().splitlines()]
    assert limpio(ejemplo) == limpio(escrito.read_text(encoding="utf-8"))
    assert "## Lectura del Reviewer" in plantilla and "`references/confidence-report-template.md`" in skill("encore-reviewer")


# ------------------------------------------------------------------ 4. el idioma del proyecto en las puertas de entrada
@pytest.mark.parametrize("nombre", DOORS)
def test_cada_puerta_de_entrada_mira_primero_el_idioma_del_proyecto(nombre):
    """Las skills de la persona están en el idioma de su computador; el proyecto puede estar en otro."""
    texto = skill(nombre)
    paso = texto.split("**Antes que nada, el idioma.**", 1)[1].split("\n\n", 1)[0]
    idioma_de_la_skill = re.search(r"^encorelab:\n(?:  .*\n)*?  language: (\w+)$", texto.split("\n---\n")[0], re.M).group(1)
    assert f"`encorelab.language: {idioma_de_la_skill}`" in paso
    assert ".encorelab/state.json" in paso and "`lang`" in paso and f"`encorelab agents show {nombre}`" in paso
    assert "si no trae `lang`, el proyecto está en español" in " ".join(paso.split())      # los de 1.7.0 no lo traen
    assert "una sola vez" in " ".join(paso.split())                          # que no dé vueltas si no hay traducción
    assert texto.index("**Antes que nada, el idioma.**") < texto.index("\n## ")      # antes de la primera sección
    assert len(paso.splitlines()) <= 6                                       # un paso corto


@pytest.mark.parametrize("nombre", DOORS)
def test_el_comando_de_ese_paso_da_el_texto_en_el_idioma_del_proyecto(nombre, idioma_falso, monkeypatch, tmp_path, capsys):
    """Lo que promete el paso: con el proyecto en otro idioma, ``agents show`` muestra ese texto y dice dónde está."""
    publicar(monkeypatch, "zz")
    destino = idioma.RAIZ / "zz" / "skills"
    shutil.copytree(SKILLS, destino)
    for archivo in destino.rglob("SKILL.md"):
        archivo.write_text(archivo.read_text(encoding="utf-8") + "\n⟦en zz⟧\n", encoding="utf-8")
    (tmp_path / ".encorelab").mkdir()
    (tmp_path / ".encorelab" / "state.json").write_text(json.dumps({"lang": "zz"}), encoding="utf-8")
    assert run_cli(tmp_path, "agents", "show", nombre) == 0
    primera, resto = capsys.readouterr().out.split("\n", 1)
    archivo = Path(re.fullmatch(r"<!-- (.+) -->", primera).group(1))
    assert archivo.name == "SKILL.md" and destino in archivo.parents
    assert "⟦en zz⟧" in resto


def test_un_proyecto_sin_idioma_anotado_sigue_en_espanol_aunque_el_computador_este_en_otro(
        idioma_falso, monkeypatch, tmp_path, capsys):
    """Un proyecto de 1.7.0: su ``state.json`` no trae ``lang``. El paso dice que es español y el comando da ese texto."""
    publicar(monkeypatch, "zz")
    for codigo in ("es", "zz"):
        shutil.copytree(SKILLS, idioma.RAIZ / codigo / "skills")
    for archivo in (idioma.RAIZ / "zz" / "skills").rglob("SKILL.md"):
        archivo.write_text(archivo.read_text(encoding="utf-8") + "\n⟦en zz⟧\n", encoding="utf-8")
    idioma.guardar_computador("zz")
    viejo = tmp_path / "viejo"
    (viejo / ".encorelab").mkdir(parents=True)
    (viejo / ".encorelab" / "state.json").write_text("{}", encoding="utf-8")
    for nombre in DOORS:
        assert run_cli(viejo, "agents", "show", nombre) == 0
        assert "⟦en zz⟧" not in capsys.readouterr().out, nombre
    nuevo = tmp_path / "nuevo"
    nuevo.mkdir()
    assert run_cli(nuevo, "agents", "show", DOORS[0]) == 0                   # sin proyecto manda el computador
    assert "⟦en zz⟧" in capsys.readouterr().out


def test_encoreauto_hasta_entiende_los_tres_idiomas():
    vuelo = skill("encoreauto").split("\n## Vuelo\n", 1)[1].split("\n## ", 1)[0]
    intro = " ".join(vuelo.split("\n1. ", 1)[0].split())
    assert "/encoreauto hasta arquitectura" in intro and "`until`" in intro and "`até`" in intro
    assert "en español, inglés o portugués" in intro and "fase o de la etapa" in intro
    assert "sin hacerla" in intro                                            # igual que dice docs/RUTAS.md
