"""1.8, paso 1.6: lo que EncoreLab entiende en portugués de Brasil (``locales/pt/lectura``).

Las respuestas de estas listas son las que daría una persona en Brasil, con tildes y sin ellas. Cada punto de lectura
tiene que entenderlas como entiende su equivalente en español, y lo escrito en español tiene que leerse igual que antes.
"""
from __future__ import annotations

import json
import re
import shutil
import time

import pytest

from encorelab import assisted, cards, idioma, odd, review, telemetry
from encorelab import decisions as dc
from encorelab import setup_wizard as sw
from encorelab.claims.model import normalize_confidence

PT = idioma._PAQUETE / "pt"
ES = idioma._PAQUETE / "es"


def tabla(codigo, modulo):
    return json.loads((idioma._PAQUETE / codigo / "lectura" / f"{modulo}.json").read_text(encoding="utf-8"))


@pytest.fixture
def solo(tmp_path_factory):
    """Deja disponibles solo los idiomas que se piden, con sus archivos de verdad."""
    antes = idioma.RAIZ

    def dejar(*codigos):
        raiz = tmp_path_factory.mktemp("idiomas")
        for codigo in codigos:
            for sub in ("mensajes", "lectura", "plantillas"):
                shutil.copytree(idioma._PAQUETE / codigo / sub, raiz / codigo / sub)
        idioma.RAIZ = raiz
        idioma.recargar()
    yield dejar
    idioma.usar(idioma.BASE)
    idioma.RAIZ = antes
    idioma.recargar()


# ------------------------------------------------------------------ lo que responde la persona a una decisión
DECISIONES = [
    {"question": "Qual banco de dados usamos?", "chosen": "PostgreSQL", "options": ["MySQL", "PostgreSQL"]},
    {"question": "Usamos fila de mensagens?", "chosen": "Sim, RabbitMQ"},
    {"question": "O histórico é migrado?", "chosen": "Não, vai para o arquivo"},
    {"question": "Quando um pedido é cancelado, tem reembolso?", "chosen": "reembolso total"},
    {"question": "O arredondamento é exato ou com tolerância?", "chosen": "com tolerância", "options": ["exato", "com tolerância"]},
]
# qué es cada respuesta para cada decisión: o = confirma, c = cambio, u = no se sabe; con «?» además es una duda
RESPUESTAS = {
    "ooooo": [
        "ok", "Ok.", "beleza", "blz", "tá combinado", "combinado, pode seguir", "perfeito", "perfeito!", "bora", "bora lá", "fechou",
        "concordo", "concordo com a decisão", "concordo com tudo", "aprovo", "aprovo tudo",
        "aprovado, pode seguir", "aprovada", "confirmo", "confirmo a decisão", "está certo isso aí mesmo",
        "tudo certo", "tudo bem", "tudo ok", "tá bom", "ta bom", "tá ótimo", "está ótimo", "está bom assim",
        "tá bom assim", "está certo assim", "está bem assim", "ficou ótimo", "parece bom", "me parece bom",
        "me parece ótimo", "me parece bem", "parece perfeito", "pode ir", "pode seguir", "pode seguir em frente",
        "pode confirmar", "pode fazer", "pode mandar ver", "vai em frente", "vamos nessa", "vamos em frente",
        "manda ver", "por mim tudo bem", "por mim, tudo certo", "para mim está bom", "pra mim tá bom",
        "por mim ok", "sem problema", "sem problemas", "nenhum problema", "não tem problema", "nao tem problema",
        "não vejo problema", "isso", "isso mesmo", "é isso", "é isso aí", "isso aí", "exatamente", "ótimo",
        "otimo", "muito bom", "show de bola", "gostei", "muito legal", "ok, obrigado", "ok obrigada",
        "beleza, valeu", "perfeito, muito obrigado", "por favor, pode seguir", "de acordo", "estou de acordo",
        "tô de acordo", "totalmente de acordo", "eu concordo", "correto", "tá certo", "ta certo", "certinho", "👍",
        "✅", "do jeito que está", "sem mudar nada", "aceito", "aceito a sugestão", "concordo com você", "ok tudo",
        "está tudo certo", "tá tudo certo", "está tudo bem", "achei ótimo", "pode aprovar", "mantenho a decisão",
        "certo, pode seguir", "ok então", "então tá bom", "valeu, perfeito", "né, tá bom",
    ],
    "oocuu": [
        "sim", "Sim.", "SIM", "s", "sim, claro", "sim, com certeza", "claro que sim", "com certeza",
        "com certeza absoluta", "sim sim", "sim, por favor", "sim, obrigado", "aham", "uhum", "pode", "pode sim",
        "é claro que sim", "lógico que sim", "sem dúvida", "sim mesmo", "ah sim",
    ],
    "ucouu": [
        "não", "Não.", "nao", "NAO", "n", "não, obrigado", "não mesmo", "não, valeu", "não né", "naum",
    ],
    "uuuuu?": [
        "não sei", "nao sei", "Não sei.", "n sei", "não sei ainda", "ainda não sei", "ainda nao sei", "eu não sei",
        "isso eu não sei", "isso não sei", "sei lá", "sei la", "não faço ideia", "nao faco ideia",
        "não faço a mínima ideia", "não tenho ideia", "nem ideia", "não tenho certeza", "ainda não tenho certeza",
        "não estou certo", "não estou seguro", "não estou segura", "não tô certo", "não entendi", "não entendo",
        "não entendi a pergunta", "não lembro", "não me lembro", "não lembro agora", "pendente", "Pendente.",
        "pendente (financeiro)", "em aberto", "a definir", "a definir com o financeiro", "a confirmar",
        "por definir", "depois", "depois eu vejo", "vejo depois", "vejo isso depois", "depois vejo isso",
        "mais tarde", "amanhã te digo", "amanhã eu confirmo", "te aviso amanhã", "te falo depois",
        "te confirmo mais tarde", "vejo com o João", "confirmo com a equipe", "tenho que perguntar",
        "preciso perguntar", "preciso perguntar ao financeiro", "preciso consultar o DBA",
        "preciso ver com o time", "vou perguntar", "vou perguntar pro João", "vou ver com o pessoal",
        "vou verificar", "vou pensar", "deixa eu ver", "deixa eu pensar", "deixa eu ver com o João",
        "tenho que confirmar com o cliente", "falta confirmar com o cliente", "você decide", "vc decide",
        "decide aí", "decida você", "escolha você", "tanto faz", "pra mim tanto faz", "para mim, tanto faz",
        "qual vocês recomendam?", "o que você acha?", "como assim?", "talvez", "quem sabe", "putz, não sei",
        "poxa, não sei", "olha, não sei", "na verdade não sei", "hum, não sei", "hmm não sei",
        "sinceramente, não sei", "então, não sei", "bom, não sei", "obrigado", "obrigada", "valeu",
        "muito obrigado", "n/a", "não decidi ainda", "ainda não decidimos", "ainda não decidi",
        "ainda não foi definido", "o que você achar melhor", "agora não", "ainda não sei: me pergunte no final",
        "não sabemos ainda", "dá no mesmo", "me dá no mesmo", "é melhor perguntar ao João",
        "vou ter que perguntar",
    ],
    "uuuuu": [
        "claro", "é claro", "já", "ja", "óbvio", "pode ser", "tá", "ta", "fechado", "segue", "deixa assim",
        "deixa como está", "deixa quieto", "pode deixar", "errado", "está errado", "tá errado", "incorreto",
        "discordo", "não concordo", "ruim", "não, está errado", "não está certo", "não está bom", "não é isso",
        "bom", "acho que sim", "acho que não", "mal", "recuso", "reprovado", "não pode", "ok não", "né",
    ],
    "ccccc": [
        "MySQL", "usa MySQL", "use MySQL", "não, usa MySQL", "não, use MySQL", "usem a outra", "30 dias",
        "ok, mas 4 horas", "ok, mas com backup", "concordo, mas só para pedidos", "não sei, mas usa 30 dias",
        "não sei, use MySQL", "não sei, mas use a outra", "não tenho certeza, mas acho que MySQL",
        "não sei, acho que MySQL", "não sei, por enquanto deixa o PostgreSQL", "não migrar", "não migra",
        "não mexer no servidor", "no servidor", "no servidor novo", "na nuvem", "por partes", "só os pedidos",
        "só leitura", "sim, mas só para clientes novos", "melhor não", "sim, 5 anos", "não, são arquivos", "nunca",
        "sempre", "a segunda opção", "as duas", "vou ver os logs de erro todo dia", "pendente de pagamento",
        "depois do fechamento", "depois de 30 dias", "amanhã às 18h", "tanque", "semanal", "hoje", "mais rápido",
        "confirmado por e-mail", "já existe no sistema", "claro e escuro", "com o DBA", "a definição do cliente",
        "até 3 vezes", "o mesmo de antes", "pode excluir depois de 90 dias", "está no servidor",
        "tudo menos os clientes", "nada", "nenhum", "apagar", "manter", "talvez 30 dias", "escolha do cliente",
        "certo valor mínimo", "bom para todos", "todo mundo", "isso fica no financeiro",
    ],
}


def leida(said, decisiones=DECISIONES):
    letra = {"ok": "o", "change": "c", "unclear": "u"}
    return "".join(letra[dc._kind(said, d)] for d in decisiones) + ("?" if dc.is_doubt(said) else "")


@pytest.mark.parametrize("activo", ["es", "pt"])
def test_lo_que_responde_una_persona_en_brasil_se_entiende(activo):
    idioma.usar(activo)
    mal = [(said, leida(said), espera) for espera, dichas in RESPUESTAS.items() for said in dichas if leida(said) != espera]
    assert not mal


# Segunda vuelta (revisión): lo que se dice igual de seguido y lo que se le parece sin serlo. Van con la misma notación.
TAMBIEN_OK = [
    "blza", "belê", "joinha", "beleza pura", "opa, beleza", "ah, tá bom", "ah beleza", "pode crer", "boa ideia",
    "ótima escolha", "gostei da ideia", "gostei da decisão", "concordo 100%", "de acordo com a decisão",
    "aprovamos a decisão", "vamos com essa", "nada a mudar", "nada a acrescentar", "não mudaria nada",
    "nada contra", "não tenho nada contra", "não vejo problema nenhum", "problema nenhum", "sem problema nenhum",
    "sem problema algum", "desse jeito mesmo", "desse jeito está bom", "me parece uma boa", "faz sentido",
    "faz todo sentido", "faz sentido, pode seguir", "ok de minha parte", "tranquilo, pode seguir",
    "por mim tranquilo", "excelente, obrigado", "tá excelente", "comfirmo", "ficou tranquilo",
]
TAMBIEN_SI = [
    "simm", "siim", "claro, sim", "sem dúvida alguma", "sem sombra de dúvida", "tem sim", "usamos sim",
    "quero sim", "opa, pode sim",
]
TAMBIEN_DUDA = [
    "ñ sei", "nsei", "sei não", "acho que não sei", "também não sei", "não faço nem ideia", "não faço idéia",
    "zero ideia", "faço ideia não", "não saberia dizer", "desconheço", "não tenho essa informação",
    "não tenho como saber", "sem opinião", "boa pergunta", "tenho dúvidas", "tô em dúvida", "na dúvida",
    "difícil dizer", "ainda estou pensando", "estou vendo com o time", "a gente vê depois", "depois a gente decide",
    "depois falamos", "me pergunte depois", "me pergunte no final", "deixa pra depois", "fica para depois",
    "decidir depois", "vou decidir depois", "vou responder depois", "preciso pensar melhor",
    "preciso de mais tempo", "mais pra frente", "agora não sei", "agora não posso", "ainda não vi",
    "nunca pensei nisso", "não está claro pra mim", "não compreendi", "me explica melhor", "como assim",
    "pra mim é indiferente", "vê com o João", "vou dar uma olhada", "espera aí", "peraí", "talvez sim",
    "pode ser que sim", "pode ser, não sei", "mano, não sei", "nossa, não sei", "então... não sei",
    "bom... não sei", "pra ser honesto, não sei", "a verdade é que não sei", "infelizmente não sei",
    "sobre isso não sei", "isso aí eu não sei", "não me convenceu", "a ser definido", "está pendente",
    "deixa em aberto", "vc q sabe", "a seu critério", "como achar melhor", "o que for melhor",
    "o que você recomenda", "me recomende", "pode escolher você", "prefiro não responder",
    "prefiro que você decida", "hum", "pq", "por quê",
]
REPREGUNTA = [                                     # no confirma ni cambia nada: se vuelve a preguntar
    "combinado", "mantém", "mantenha assim", "segue assim", "demorou", "partiu", "na boa", "sem mudanças",
    "confio em vocês", "acho que está certo", "acho que tá bom", "acho bom", "parece que sim", "parece que não",
    "deve ser", "mais ou menos", "quase", "quase isso", "sim e não", "ah tá", "qualquer um", "tá tudo errado",
    "não acho bom", "não curti", "assim não", "não muito", "no mesmo", "no pessoal", "só no pessoal",
    "não faz sentido", "não é uma boa", "não é boa ideia", "não está combinado", "com certeza não", "isso não",
]
ES_EL_DATO = [                                     # empieza como una duda o un visto bueno, pero dice qué corresponde
    "ver depois do teste", "responder depois de 30 dias", "aviso depois do pagamento", "aviso amanhã às 18h",
    "confirmar depois do pagamento", "depois pergunta o CPF", "depois define o preço", "pergunta ao usuário",
    "pergunte ao cliente antes de excluir", "na dúvida, bloquear", "esqueci minha senha", "fica pendente até pagar",
    "mais adiante no fluxo", "qualquer um do financeiro", "explicar ao cliente", "sem informação de preço",
    "não definir limite", "recomende um produto parecido", "o gerente decide", "boa qualidade", "bom desempenho",
    "aceito só pix", "aprovado pelo gerente", "se aprovado", "combinado de dois campos", "show de prêmios",
    "uma boa margem", "faz sentido só para pedidos", "sem problema se atrasar", "gostei da segunda opção",
    "pode, mas só o gerente", "não sei, vamos de MySQL", "não sei, acho que 30 dias", "no mesmo servidor",
    "ok, sem fila", "sim, com backup", "tudo certo, menos os pedidos", "vamos de Kafka", "concordo em parte",
    "confirmo que não usamos", "está certo que não usamos", "quase tudo",
]
TAMBIEN_OK += ["estou de acordo com a proposta", "estou de acordo com tudo", "tal qual", "não tenho objeção", "perfeito demais"]
TAMBIEN_SI += ["com ctz"]
TAMBIEN_DUDA += [
    "sei lá, cara", "sem a menor ideia", "em aberto, ainda", "sem resposta ainda", "talvez, depende do João", "pergunto pro João",
    "você decide, por favor", "escolha por mim", "explica melhor", "esqueci", "estou indeciso", "pendente ainda", "pula essa",
    "aviso depois", "confirmo com o João", "vocês escolhem", "vc resolve", "escolha", "por enquanto não sei", "não sei por enquanto", "por enquanto não temos ideia",
]
ANTES_DE_LA_DUDA = [
    "puxa", "pô", "eita", "para mim", "por mim", "por enquanto", "cara", "desculpa", "pra ser sincero", "sendo sincera", "vixe", "ixi",
    "confesso que", "pra falar a verdade", "ainda", "na verdade", "olha", "poxa", "nossa", "infelizmente", "também",
]
# dicen que no saben, pero dejan un dato: es lo que corresponde mientras tanto
DUDA_CON_DATO = [
    "não sei, mas coloca o MySQL", "não tenho certeza mas coloca o MySQL", "não sei, porém o MySQL serve", "não sei, creio na segunda",
    "não sei, prefiro MySQL", "não sei, melhor MySQL", "não sei, deixa o PostgreSQL enquanto isso", "não sei, por enquanto MySQL", "não sei, por ora PostgreSQL",
    "não sei, usem MySQL", "não sei, hoje usamos MySQL", "não sei, vamos usar MySQL", "não sei, vamos com a segunda", "não sei use MySQL", "não tenho certeza, use MySQL",
    "não tenho certeza use MySQL", "não sei, então use MySQL",
]


def test_lo_que_va_antes_de_la_duda_no_la_tapa_y_un_dato_despues_manda():
    assert [a for a in ANTES_DE_LA_DUDA if leida(f"{a} não sei") != "uuuuu?"] == []
    assert [a for a in ANTES_DE_LA_DUDA if leida(f"{a}, não faço ideia") != "uuuuu?"] == []
    assert [s for s in DUDA_CON_DATO if leida(s) != "ccccc"] == []
    assert leida("tá bom que seja MySQL") == "ccccc" and leida("parece bom que não migre") == "ccccc"


@pytest.mark.parametrize("activo", ["es", "pt"])
@pytest.mark.parametrize("dichas, espera", [(TAMBIEN_OK, "ooooo"), (TAMBIEN_SI, "oocuu"), (TAMBIEN_DUDA, "uuuuu?"), (REPREGUNTA, "uuuuu"),
                                            (ES_EL_DATO, "ccccc")], ids=["ok", "si", "duda", "repregunta", "dato"])
def test_la_segunda_vuelta_de_respuestas_se_entiende(activo, dichas, espera):
    idioma.usar(activo)
    for final in ("", ".", "!"):
        assert [(s, leida(s + final)) for s in dichas if leida(s + final) != espera] == []
    assert [(s, leida(s.upper())) for s in dichas if leida(s.upper()) != espera] == []


def test_una_respuesta_con_signo_de_pregunta_nunca_confirma():
    for s in [*TAMBIEN_OK, *TAMBIEN_SI, *RESPUESTAS["ooooo"], *RESPUESTAS["oocuu"]]:
        if s[-1].isalpha():
            assert leida(s + "?") == "uuuuu?", s


def test_la_palabra_que_la_pregunta_ofrece_es_un_dato_y_no_un_visto_bueno():
    for pregunta, dicho in (("O nível é bom ou ótimo?", "ótimo"), ("A qualidade é boa ou ruim?", "boa"), ("Pagamento aceito ou recusado?", "aceito"),
                            ("O caixa já fechou ou está aberto?", "fechou"), ("O texto precisa ser perfeito ou só legível?", "perfeito")):
        assert dc._kind(dicho, {"question": pregunta, "chosen": "outro"}) == "unclear", dicho
        assert dc._kind(dicho, {"question": "Qual banco usamos?", "chosen": "outro"}) == "ok", dicho


def test_las_expresiones_entran_todas_y_ninguna_se_demora():
    """Una expresión con un grupo o una marca global se descarta en silencio (``_expr``): aquí se exige que entren todas.
    Y una respuesta que repite el mismo arranque muchas veces no puede colgar el programa."""
    t = tabla("pt", "decisions")
    for nombre, lista in t["expresiones"].items():
        for item in lista:
            rx = re.compile(item.replace("{fin}", dc._END))
            assert not rx.groups and rx.flags == re.compile("").flags, (nombre, item)
    for nombre in ("ok", "dato", "si", "no", "rechazo", "relleno"):
        assert [w for w in t[nombre] if len(re.findall(r"[^\W_]+", w)) != 1] == [], nombre
    assert set(t["dato"]) <= set(t["ok"]) and not set(t["ok"]) & {*t["no"], *t["rechazo"], *t["relleno"]}
    idioma.usar("pt")
    antes = time.perf_counter()
    for trozo in ("isso eu ", "isso aí ", "eu ", "a gente ", "por mim ", "ainda ", "bom... ", "na verdade ", "não tenho ", "sem ", "melhor "):
        for largo in (trozo * 300, trozo * 300 + "z", (trozo.strip() + ", ") * 300 + "z"):
            dc.is_doubt(largo)
            dc._kind(largo, DECISIONES[1])
    assert time.perf_counter() - antes < 10


@pytest.mark.parametrize("dicho", ["combinado", "combinada", "está combinado", "está legal", "está tranquilo", "tranquilo", "excelente", "acato",
                                   "recuso", "firmeza", "preciso consultar", "a confirmar", "a definir", "bom", "em", "com"])
def test_lo_que_existe_en_los_dos_idiomas_nunca_confirma_por_culpa_del_portugues(dicho):
    """En español estas palabras son el dato («despliegue combinado», «está legal»): si el portugués las leyera como un
    visto bueno, firmaría una decisión que la persona no aprobó. A lo más, se vuelve a preguntar."""
    assert "o" not in leida(dicho, DECISIONES_ES)


ABIERTAS = [
    "Qual banco usamos?", "Que banco usamos?", "O que fazemos com o histórico?", "Como são feitos os reembolsos?",
    "Quando vence?", "Onde ficam os logs?", "Quem aprova?", "Quantos dias de backup?", "Quanto pesa a tabela?",
    "Em qual servidor roda?", "Em que fuso horário rodam os fechamentos?", "De onde vem o preço?",
    "Para quem vai o aviso?", "Pra onde vai?", "Por que mudou?", "Quais relatórios ficam?",
    "Com quantas casas decimais?", "Até quando guardamos?", "Por quanto tempo?", "Com que frequência?",
    "A quem avisamos?", "Do que precisa?", "o que acontece com os pedidos antigos?", "Qual o limite diário?",
    "Aonde vai?", "Da onde vem o preço?", "Da qual tabela?",
]
DE_SI_O_NO = [
    "Tem banco de dados?", "Usamos fila?", "Quando um pedido é cancelado, tem reembolso?",
    "Como hoje, mantemos o backup diário?", "O histórico é migrado?", "Há testes?", "Podemos excluir?",
    "O arredondamento é exato?", "A fila fica?", "Se falhar, tentamos de novo?", "Quanto aos backups, mantemos?",
    "Que tal, usamos cache?", "Dá para excluir os registros antigos?", "Está certo usar PostgreSQL?",
]


@pytest.mark.parametrize("activo", ["es", "pt"])
def test_la_pregunta_en_portugues_que_pide_un_dato_se_distingue_de_la_de_si_o_no(activo):
    idioma.usar(activo)
    assert [q for q in ABIERTAS if not dc._asks_for_data(q)] == []
    assert [q for q in DE_SI_O_NO if dc._asks_for_data(q)] == []
    assert not {"que", "como", "quando", "onde", "quem", "qual"} & set(tabla("pt", "decisions")["pregunta"]["segura"])


def test_el_sinonimo_de_cada_campo_la_confianza_y_la_severidad():
    (t,) = odd.parse_tasks("- [ ] T-001 Calcular juros · claims: C-a-001 · aceita: bate com o legado · evidência: pytest "
                           "· risco: baixo · hipótese: H-001")
    assert (t["claims"], t["accept"], t["evidence"], t["risk"], t["hypotheses"]) == (
        ["C-a-001"], "bate com o legado", "pytest", "baixo", ["H-001"])
    (t,) = odd.parse_tasks("- [ ] T-002 x · critério de aceite: fecha · hipotese: H-002")
    assert t["accept"] == "fecha" and t["hypotheses"] == ["H-002"]
    for dicho, nivel in {"olhômetro": "inferred", "No olhometro": "inferred", "inferido": "inferred", "LACUNA": "gap",
                         "confirmado": "confirmed", "firme": "confirmed"}.items():
        assert normalize_confidence(dicho) == nivel
    pesos = review.severity_words()
    assert [pesos[w] for w in ("crítica", "critica", "média", "médio", "baixa", "baixo")] == ["alta", "alta", "media", "media", "baja", "baja"]


# ------------------------------------------------------------------ el instalador y los números
def test_la_letra_del_si_y_el_pais():
    si = {str(x).casefold() for x in idioma.lectura_todos("setup_wizard.si")}
    idioma.usar("pt")
    letra, _, otra = idioma.texto("setup_wizard.ui.yes.s_n").partition("/")
    assert letra.casefold() in si and otra.casefold() not in si
    assert {"sim", "s"} <= si and not {"não", "nao", "n", "no"} & si
    assert idioma.lectura("setup_wizard.pais_propuesto") == "Brasil"
    idioma.usar("es")
    assert idioma.lectura("setup_wizard.pais_propuesto") == "Chile"


def test_los_numeros_van_como_dice_el_glosario():
    idioma.usar("pt")
    assert cards._pct(0.3) == "30%" and cards._measure(4.5) == "4,5" and cards._tokens(2_500_000).startswith("2,5 ")
    fase = {"phase": "datos", "agent": "x", "seconds": 90, "engine_calls": 1, "engine_tokens": 1234567, "claude_in": 0,
            "claude_out": 0, "claude_cache": 0}
    dicho = telemetry.render_table({"phases": [fase], "total": fase, "claude_included": False})
    assert "1,5" in dicho and "1.234.567" in dicho
    idioma.usar("es")
    assert cards._pct(0.3) == "30 %" and cards._measure(4.5) == "4.5"


# ------------------------------------------------------------------ la ruta a la medida
CON_SISTEMA = {
    "seguridad": [
        "saber se o meu sistema de vendas é seguro", "quero saber se meu site esta seguro",
        "ver se tem alguma vulnerabilidade", "tenho medo de ser hackeado", "melhorar a segurança do sistema",
        "saber se alguém pode invadir o sistema", "cuidar da segurança dos dados", "deixar o sistema mais seguro",
        "ver se meu app é seguro", "saber se o sistema de pedidos é seguro", "ver se está seguro",
    ],
    "base-de-datos": [
        "revisar o banco de dados", "ver se as tabelas do banco estão bem feitas",
        "quero que olhem a base de dados",
    ],
    "entender": [
        "entender o que o sistema faz", "quero entender como ele funciona", "como funciona o cálculo de juros",
        "ninguém sabe o que esse sistema faz",
    ],
    "documentar": [
        "deixar o sistema documentado", "preciso da documentação do sistema", "documentar as regras",
    ],
    "arreglar": [
        "corrigir um erro no fechamento", "o relatório está dando erro", "a tela de pagamento não funciona",
        "o sistema vive caindo", "consertar o cálculo do frete", "tem um bug no login", "parou de funcionar ontem",
        "o sistema fica travando", "nao funciona o botao de salvar",
    ],
    "ordenar": [
        "organizar o código por dentro", "o código está uma bagunça", "refatorar o módulo de pedidos",
        "o código está desorganizado",
    ],
    "rapido": [
        "deixar o sistema mais rápido", "o sistema está muito lento", "o relatório demora muito",
        "reduzir a lentidão", "melhorar o desempenho do sistema", "a tela demora pra abrir",
    ],
    "probado": [
        "saber o quanto está testado", "ver a cobertura de testes", "tem testes automatizados?",
    ],
    "agregar": [
        "acrescentar um relatório de vendas", "adicionar pagamento por pix", "quero uma nova funcionalidade",
        "criar uma nova tela de clientes",
    ],
    "renovar": [
        "passar para outra tecnologia", "migrar para a nuvem", "modernizar o sistema", "reescrever em Python",
        "refazer do zero",
    ],
    None: [
        "melhorar o meu sistema", "avaliação de desempenho dos funcionários", "revisar as cobranças",
        "deixar mais rápido e mais seguro", "entender por que dá erro", "controlar o estoque do banco",
        "uma trava para pedidos grandes", "documento fiscal dos clientes", "achar falhas de segurança",
        "módulo de seguros", "reajustar o aluguel", "cotação de frete e seguro", "saúde e seguro de vida",
        "minhas vendas estão caindo", "sistema de conserto de celulares",
    ],
}


SIN_SISTEMA = {
    "ordenar-idea": [
        "organizar a ideia do app", "tenho uma ideia de negócio", "esclarecer o que eu quero",
    ],
    "especificar": [
        "deixar por escrito o que o sistema deve fazer", "levantar os requisitos", "especificar o sistema",
        "botar no papel como vai ser",
    ],
    "construir": [
        "criar um aplicativo de entregas", "desenvolver um sistema de estoque", "construir um site",
        "programar um robô",
    ],
    None: [
        "um aplicativo para minha loja", "vender mais", "tenho uma ideia e quero criar um app",
    ],
}


def test_la_necesidad_se_deduce_de_lo_que_dice_la_persona():
    idioma.usar("pt")
    for frases, hay in ((CON_SISTEMA, True), (SIN_SISTEMA, False)):
        mal = [(f, assisted.deduce_need(f, hay, hay), need) for need, dichas in frases.items() for f in dichas
               if assisted.deduce_need(f, hay, hay) != need]
        assert not mal
    for modo in ("con_sistema", "sin_sistema"):              # las palabras van sin tildes y en minúsculas: así se comparan
        for palabras in tabla("pt", "assisted")["palabras_del_objetivo"][modo].values():
            assert palabras and all(w == assisted.normalize(w) for w in palabras)
    assert assisted._and(["a", "impacto"]) == "a e impacto" and assisted._and(["a", "b", "c"]) == "a, b e c"


def test_nada_mas_en_portugues():
    for activo in ("es", "pt"):
        idioma.usar(activo)
        for dicho in ("não", "Nao", "nada", "Nada mais", "Não, nada mais", "Não, mais nada", "só isso", "é só isso",
                      "não, obrigado", "por enquanto não",
                      "não, valeu", "não preciso de mais nada", "não, tá bom", "por enquanto é só", "é isso aí", "Só isso!"):
            assert assisted._clean_text("algo-mas", dicho) == "nada", dicho
        for dicho in ("não mexer no módulo de cobrança", "nada de mexer nos pedidos", "só isso que falei do pix",
                      "não precisa de app", "nenhum relatório novo"):
            assert assisted._clean_text("algo-mas", dicho) == dicho


FILTRO = {
    "Vem do caminho .encorelab/state.json.":
        "Vem de um arquivo interno do EncoreLab.",
    "Revisei o arquivo `.encorelab/state.json` e está tudo certo.":
        "Revisei um arquivo interno do EncoreLab e está tudo certo.",
    "Deixei o resultado no arquivo _encore_sdd/claims/encore-scout.jsonl.":
        "Deixei o resultado em um arquivo interno do EncoreLab.",
    "O conteúdo do arquivo `.encorelab/state.json` mudou.":
        "O conteúdo de um arquivo interno do EncoreLab mudou.",
    "Rode o comando `encorelab facts` antes de começar.":
        "Rode um comando do EncoreLab antes de começar.",
    "Falta rodar encorelab medida start e depois avisar a pessoa.":
        "Falta rodar um comando do EncoreLab e depois avisar a pessoa.",
    "Depois do comando `encorelab facts`, o inventário fica pronto.":
        "Depois de um comando do EncoreLab, o inventário fica pronto.",
    "No próximo comando `encorelab resume` aparece o resumo.":
        "Em um comando do EncoreLab aparece o resumo.",
    "Os comandos `encorelab facts` e `encorelab db` já rodaram.":
        "2 comandos do EncoreLab já rodaram.",
    "Os três arquivos .encorelab/state.json, .encorelab/resume.json e .encorelab/config.json estão lá.":
        "3 arquivos internos do EncoreLab estão lá.",
    "Olhei nos arquivos .encorelab/state.json e .encorelab/resume.json.":
        "Olhei em 2 arquivos internos do EncoreLab.",
    "O seu arquivo `.encorelab/state.json` está danificado.":
        "O seu arquivo interno do EncoreLab está danificado.",
    "Não mexi em nenhum arquivo `.encorelab/state.json`.":
        "Não mexi em nenhum arquivo interno do EncoreLab.",
    "A pasta .encorelab/ tem tudo.":
        "A pasta interna do EncoreLab tem tudo.",
    "A permissão `allowLegacyEdits` está desligada.":
        "A permissão para aplicar mudanças está desligada.",
    "A opção allowLegacyEdits está em false.":
        "A opção da permissão para aplicar mudanças está em false.",
    "Depende da permissão allowLegacyEdits.":
        "Depende da permissão para aplicar mudanças.",
    "Está escrito na opção `allowLegacyEdits`.":
        "Está escrito na opção da permissão para aplicar mudanças.",
    "O allowLegacyEdits está desligado.":
        "A permissão para aplicar mudanças está desligado.",
    "Por causa do allowLegacyEdits não apliquei nada.":
        "Por causa da permissão para aplicar mudanças não apliquei nada.",
    "Graças à permissão allowLegacyEdits apliquei.":
        "Graças à permissão para aplicar mudanças apliquei.",
    "O agente encore-scout já fez o inventário.":
        "O Olheiro já fez o inventário.",
    "O encore-sereno encontrou dois problemas.":
        "O Vigia encontrou dois problemas.",
    "Foi feito pelo encore-reviewer.":
        "Foi feito por um agente.",
    "Este agente encore-xyz não existe.":
        "Este agente não existe.",
    "Um agente encore-xyz falhou.":
        "Um agente falhou.",
    "A decisão D-001 foi registrada.":
        "Uma decisão foi registrada.",
    "Veja a D-001.":
        "Veja uma decisão registrada.",
    "Mudou por causa da decisão D-001.":
        "Mudou por causa de uma decisão registrada.",
    "Registrei na D-001 e na D-002.":
        "Registrei em 2 decisões registradas.",
    "Sigo as decisões D-001, D-002 e D-003.":
        "Sigo 3 decisões registradas.",
    "Depende da D-001 ou da D-002.":
        "Depende de uma de 2 decisões registradas.",
    "A sua decisão D-001 vale.":
        "A sua decisão registrada vale.",
    "As duas decisões (D-001 e D-002) ficaram para revisar.":
        "2 decisões registradas ficaram para revisar.",
    "A minha decisão registrada D-002 foi anotada no relatório.":
        "A minha decisão foi anotada no relatório.",
    "Ver p. ex. `.encorelab/state.json`.":
        "Ver p. ex. um arquivo interno do EncoreLab.",
    "O caminho `.encorelab/state.json` não existe.":
        "Um arquivo interno do EncoreLab não existe.",
    "Todos os arquivos .encorelab/state.json e .encorelab/resume.json existem.":
        "2 arquivos internos do EncoreLab existem.",
    "Neste arquivo .encorelab/state.json está a fase.":
        "Em um arquivo interno do EncoreLab está a fase.",
    "O arquivo de estado do projeto é .encorelab/state.json.":
        "O arquivo de estado do projeto é um arquivo interno do EncoreLab.",
    "Use encorelab medida next para ver, ou encorelab resume se preferir.":
        "Use um comando do EncoreLab para ver, ou um comando do EncoreLab se preferir.",
    "Copie _encore_sdd/claims/*.jsonl para outra pasta.":
        "Copie alguns arquivos internos do EncoreLab para outra pasta.",
    "Peça pro encore-sereno.":
        "Peça para O Vigia.",
    "Copiei pro arquivo .encorelab/state.json.":
        "Copiei para um arquivo interno do EncoreLab.",
    "Vários arquivos .encorelab/a.json e .encorelab/b.json mudaram.":
        "2 arquivos internos do EncoreLab mudaram.",
    "Rode encorelab resume e --depois avise.":
        "Rode um comando do EncoreLab e --depois avise.",
    "Veja os seguintes arquivos: .encorelab/a.json e .encorelab/b.json.":
        "Veja 2 arquivos internos do EncoreLab.",
    "Rode o comando do terminal encorelab facts.":
        "Rode um comando do EncoreLab.",
    "Depende de allowLegacyEdits.":
        "Depende da permissão para aplicar mudanças.",
    "Veja a decisão número D-001.":
        "Veja uma decisão registrada.",
    "Esse arquivo interno .encorelab/state.json não se edita.":
        "Esse arquivo interno do EncoreLab não se edita.",
}


def test_el_filtro_de_nombres_internos_habla_portugues():
    idioma.usar("pt")
    propio = ("", ("D-003", "D-002", "D-001"))
    for dicho, queda in FILTRO.items():
        assert assisted._person_words(dicho, propio) == queda
    for dicho in ("O código fica na pasta encore-datos do projeto encore-tienda.", "Mudei o package.json e o datos/vendas.jsonl.",
                  "Falta a D-009.", "Veja https://x.io/encore-scout e escreva para a@encore-x.com."):
        assert assisted._person_words(dicho, propio) == dicho


def test_lo_que_deja_una_contraccion_no_repite_el_articulo():
    """Un determinante que trae su preposición («do», «nesta») tiene que estar también en los artículos: si se
    quedara, saldría «de do arquivo»."""
    f = tabla("pt", "assisted")["filtro"]
    dets = {*f["determinantes"]["de_uno"], *f["determinantes"]["de_varios"]}
    assert set(f["contracciones"]) <= set(f["articulos"]) and set(f["contracciones"]) <= dets
    assert set(f["contracciones"].values()) == {"de", "em", "a", "por", "para"}


# ------------------------------------------------------------------ R5: las citas calzan
CITAS = [      # (archivo, clave, lo que el mensaje le dice a la persona que puede contestar, cómo se lee)
    ("decisions", "render.ok_la_confirma_cualquier_otro", "`ok`", "ok"),
    ("decisions", "review_file.no_se_si_confirma_o", "`ok`", "ok"),
    ("decisions", "render.ok_la_confirma_cualquier_otro", "“não sei”", "duda"),
    ("render_markdown", "render_questions.las_escribio_la_persona_y", "“não sei”", "duda"),
    ("render_markdown", "render_questions.las_escribio_la_persona_y", "“pendente”", "duda"),
    ("memory", "render_resume.en_questions_md_hay_respuesta", "“não sei”", "duda"),
    ("assisted", "questions.exito.options.2.al_final", "Ainda não sei: me pergunte no final", "duda"),
    ("assisted", "questions.resultado.options.3.recomienda", "Não sei: me recomende", "duda"),
    ("assisted", "questions.tienes.options.4.no_se", "Não sei onde estão os arquivos", "duda"),
    ("assisted", "followups.quitar.options.0.nada", "Não, nada", "nada"),
    ("assisted", "followups.agregar.options.0.nada", "Não, mais nada", "nada"),
]


def test_lo_que_un_mensaje_dice_que_se_conteste_se_entiende():
    vistas = set()
    for modulo, clave, cita, como in CITAS:
        texto = json.loads((PT / "mensajes" / f"{modulo}.json").read_text(encoding="utf-8"))[clave]
        assert cita in texto, (modulo, clave)
        dicho = cita.strip("“”`")
        vistas.add(cita)
        if como == "ok":
            assert leida(dicho) == "ooooo"
        elif como == "duda":
            assert dc.is_doubt(dicho), dicho
        else:
            assert assisted._clean_text("algo-mas", dicho) == "nada"
    # y ninguna otra cita de duda quedó fuera de la lista
    for archivo in (PT / "mensajes").glob("*.json"):
        for clave, texto in json.loads(archivo.read_text(encoding="utf-8")).items():
            for cita in re.findall("“[^”{}]+”", texto):
                if re.match("“(?:não sei|sim|não|ok|nada|pendente|depois)", cita, re.I):
                    assert cita in vistas or "etapa" in cita, (archivo.name, clave, cita)


def test_la_etiqueta_de_cada_opcion_se_acepta_en_portugues():
    idioma.usar("pt")
    for qid, q in assisted.QUESTIONS.items():
        for valor, etiqueta in q["options"]:
            if etiqueta and "{" not in etiqueta:
                assert assisted._match(q["options"], etiqueta) == valor, (qid, etiqueta)


def _rotulo(texto):
    return " ".join(re.sub(r"[*_:#\-]+", " ", texto.split("{")[0]).split()).casefold()


def test_los_rotulos_que_se_leen_no_chocan_con_los_del_espanol():
    """El mismo rótulo no puede nombrar dos cosas distintas en el mismo lector (``en_todos`` los lee a la vez)."""
    lectores = {
        "decisions": [("render.detalle",), ("render.respuestas_sin_aplicar",), ("render.ciclos_anteriores",), ("render.revision",),
                      ("render.lo_que_habria_preguntado",), ("render.tu_respuesta", "render.tu_respuesta_2"), ("render.decision",),
                      ("render.por_que",), ("render.otras_opciones_que_considero",)],
        "render_markdown": [("answer",), ("loose",), ("render_questions.unidad_tipo_estado",), ("render_questions.afirmacion",),
                            ("render_questions.pregunta",), ("render_questions.bloqueante",)],
        "routes": [(f"stage_name.{e}",) for e in ("preflight", "idea", "forja", "giro", "oficio", "obra")],
        "setup_wizard": [(f"brief_fields.{c}",) for c in ("route", "idea", "scope", "objective", "models", "sample")]}
    for modulo, cosas in lectores.items():
        duenos = {}
        for carpeta in (ES, PT):
            textos = json.loads((carpeta / "mensajes" / f"{modulo}.json").read_text(encoding="utf-8"))
            for cosa in cosas:
                for clave in cosa:
                    rotulo = _rotulo(textos[clave])
                    assert rotulo and duenos.setdefault(rotulo, cosa) == cosa, (modulo, clave, rotulo)


# ------------------------------------------------------------------ ida y vuelta entre idiomas
POR_QUE = "é o que melhor serve ao objetivo do briefing"


def proyecto(root):
    from encorelab.state.machine import StateMachine
    sm = StateMachine(root)
    sm.set_mode("etapa")
    sm.state.update(project="demo", phase="excavacion", completed=[], route="rebuild")
    sm.save()


@pytest.mark.parametrize("escribe, lee", [("pt", "es"), ("es", "pt"), ("pt", "pt")])
def test_el_informe_escrito_en_un_idioma_se_responde_en_portugues_y_se_aplica_en_otro(tmp_path, escribe, lee):
    idioma.usar(escribe)
    proyecto(tmp_path)
    for q, c in (("Qual banco de dados usamos?", "PostgreSQL"), ("Usamos fila?", "Sim, RabbitMQ"), ("Quantos dias de backup?", "30"),
                 ("Onde ficam os logs?", "no servidor")):
        dc.add(tmp_path, q, c, POR_QUE)
    path = dc.report_path(tmp_path)
    texto, rotulo = path.read_text(encoding="utf-8"), {"es": "- **Tu respuesta:** ", "pt": "- **Sua resposta:** "}[escribe]
    partes = texto.split(rotulo)
    assert len(partes) == 5
    path.write_text(partes[0] + "".join(rotulo + r + p for r, p in zip(
        ("pode seguir", "nao", "ainda não sei", "na nuvem\n## e também\n- uma cópia local"), partes[1:])), encoding="utf-8")
    idioma.usar(lee)
    hecho = dc.review_file(tmp_path)
    como = {d["id"]: d for d in dc.load(tmp_path)}
    assert (len(hecho["confirmed"]), len(hecho["changed"]), len(hecho["skipped"])) == (1, 2, 1)
    assert [como[f"D-00{n}"]["status"] for n in (1, 2, 3, 4)] == ["confirmada", "cambiada", "pendiente", "cambiada"]
    assert "ainda não sei" in path.read_text(encoding="utf-8")             # lo que no se aplicó sigue en el archivo


def test_una_ruta_empezada_en_portugues_se_sigue_en_espanol(tmp_path, monkeypatch):
    from encorelab.cli import AGENTS_ROOT
    from tests.test_medida17 import interview, sub
    root = sub(tmp_path, "proyecto")
    monkeypatch.setenv("ENCORELAB_LANG", "pt")
    idioma.usar("pt")
    interview(root, "saber se o meu sistema de vendas é seguro")
    assisted.do_propose(root, AGENTS_ROOT)
    en_pt = assisted.load(root)
    assert assisted.value_of(en_pt, "necesitas") == "seguridad" and en_pt["status"] == "propuesta"
    monkeypatch.setenv("ENCORELAB_LANG", "es")
    idioma.usar("es")
    paso = assisted.next_step(root, AGENTS_ROOT)
    assert paso["step"] == "propuesta" and "RUTA A LA MEDIDA" in paso["text"]


# ------------------------------------------------------------------ el español no cambia
BASE_ES = [
    "ok", "vale", "dale", "sí", "si", "no", "no sé", "no se", "ya", "claro", "bien", "bueno", "listo", "de una",
    "hágale", "dale nomás", "ok po", "ya po", "sí po", "no po", "está bien", "ta bien", "me parece", "de acuerdo",
    "estoy de acuerdo", "no estoy de acuerdo", "ni idea", "ni tan claro", "lo veo mañana", "más tarde",
    "mas tarde", "luego te digo", "no me acuerdo", "qué sé yo", "quién sabe", "a lo mejor", "quizás", "tal vez",
    "puede ser", "supongo", "creo que sí", "creo que no", "mejor no", "para mí está bien", "para mi esta bien",
    "por mí dale", "como quieras", "lo que tú digas", "decide tú", "me da igual", "perfecto", "excelente",
    "genial", "buenísimo", "impecable", "de lujo", "súper", "no gracias", "sin problema", "no hay drama",
    "todo bien", "está mal", "eso no", "eso sí", "así no", "así está bien", "a la segunda no", "la primera",
    "la segunda", "ninguna", "ambas", "las dos", "depende", "no aplica", "no corresponde", "confirmado",
    "rechazado", "aprobado", "no aprobado", "legal", "finanzas", "ventas", "producción", "no sé mas",
    "no se mas nada", "está legal", "está tranquilo", "tranquilo", "excelente", "acato", "firmeza", "gente, no sé", "espera",
    "no sé, vamos de a poco", "no sé, vamos de una", "depende", "indiferente", "explícame", "explica", "ah, está ok", "no sé, mas o menos", "no sé, mas tarde lo veo", "no migrar", "sí migrar", "si se puede",
    "no se puede", "no se toca", "con respaldo", "con tolerancia", "de 30 días", "30 días", "en el servidor",
    "no en el servidor", "hacerlo por partes", "seguimos", "sigamos", "adelante", "o la otra", "e incluso",
    "a mano", "solo lectura", "solo", "mismo", "lo mismo", "lo mismo de antes", "el mismo servidor", "no el mismo",
    "todo", "nada", "nunca", "siempre", "hoy", "ayer", "ahora", "ahora no", "todavía no", "aún no", "por ahora no",
    "por ahora sí", "una vez al día", "máximo 3", "hasta 3", "como está", "como antes", "que siga igual",
    "que se borre", "que no se borre", "dejarlo", "bórralo", "borrar", "migrar", "archivar", "fecha", "hora",
    "uno", "dos", "a", "b", "c", "d", "o", "y", "a confirmar con ventas", "Legal", "BOM listo", "me parece que no",
]
ANTES = ["", "aún ", "uf, ", "la verdad, ", "pucha, ", "bueno, ", "ah, ", "mmm ", "por mí, ", "entonces "]
DESPUES = ["", ".", ", gracias", " por favor", "?", " que sí", " pero 3 días", " con Ana", " todavía", ", mas adelante", " mas tarde",
           ", usa MySQL", ", use MySQL", " o no", " la decisión", " mañana"]
DECISIONES_ES = [
    {"question": "¿Qué motor de base conviene?", "chosen": "PostgreSQL", "options": ["MySQL", "PostgreSQL"]},
    {"question": "¿Usamos cola de mensajes?", "chosen": "Sí, RabbitMQ"},
    {"question": "¿Se migra el historial?", "chosen": "No, se archiva"},
    {"question": "¿El redondeo es exacto o con tolerancia?", "chosen": "con tolerancia", "options": ["exacto", "con tolerancia"]},
]
PREGUNTAS_ES = ["¿Qué motor conviene?", "¿Hay base de datos?", "Cuando se cancela un pedido, ¿se reembolsa?", "¿Como máximo 30 días?",
                "¿Cuando vence, se renueva?", "¿En qué zona horaria?", "¿Con cuántos decimales?", "¿Se usa caché?", "¿No se migra?",
                "El legado no reembolsa. ¿Qué hacemos? ¿Lo mantenemos?", "¿O se borra?", "¿A quién se avisa?", "¿Por qué cambió?",
                "¿Da como resultado un error?", "¿Da que pensar?", "Da cuando vence, ¿se avisa?"]


def _todo_lo_leido():
    dichas = [a + b + d for b in BASE_ES for a in ANTES for d in DESPUES]
    return {"decisiones": {s: (leida(s, DECISIONES_ES), dc._polarity(s)) for s in dichas},
            "preguntas": {q: dc._asks_for_data(q) for q in PREGUNTAS_ES},
            "nada": {s: assisted._clean_text("algo-mas", s) for s in BASE_ES},
            "si": {s: s.casefold() in {x.casefold() for x in idioma.lectura_todos("setup_wizard.si")} for s in BASE_ES},
            "severidad": {s: review.severity_words().get(s) for s in BASE_ES}}


def test_el_portugues_no_cambia_como_se_lee_el_espanol(solo):
    """Las listas de respuestas de todos los idiomas valen a la vez: las del portugués no tocan una respuesta en español.
    Es una muestra fija (más de 15.000 respuestas) de la comparación grande que se hizo al escribir las tablas."""
    solo("es")
    antes = _todo_lo_leido()
    solo("es", "pt")
    ahora = _todo_lo_leido()
    for punto, leidas in antes.items():
        assert [(s, v, ahora[punto][s]) for s, v in leidas.items() if v != ahora[punto][s]] == [], punto
    assert len(antes["decisiones"]) > 15_000 and dc.is_doubt("não sei")


def test_las_frases_de_agentes_en_portugues_salieron_de_la_tabla_del_espanol():
    es, pt = tabla("es", "agents_registry")["gatillos"], tabla("pt", "agents_registry")["gatillos"]
    assert set(es) == {"pedir \"", "Use cuando el usuario escriba", "Use cuando el usuario digite"}
    assert {"digitar \"", "Use com \"", "Ative com "} <= set(pt)


def test_las_palabras_sueltas_de_las_tablas_chicas():
    (t,) = odd.parse_tasks("- [ ] T-003 x · afirmações: C-a-001 · riscos: alto · evidências: pytest")
    assert t["claims"] == ["C-a-001"] and t["risk"] == "alto" and t["evidence"] == "pytest"
    assert {"LEIAME.md", "LEIA-ME.md", "README.md"} <= set(idioma.lectura_todos("cards.guias"))
    assert "já permite" in idioma.lectura_todos("assisted.aviso_antiguo_ya_permite")
    assert tabla("pt", "claims_model")["confianza"]["confirmed"] and tabla("pt", "review")["severidad"]["alta"]
    depois = tabla("pt", "decisions")["despues"]
    assert {"depois", "amanhã", "mais tarde"} <= set(depois)
