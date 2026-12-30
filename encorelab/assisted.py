"""Ruta a la medida (`encorelab medida`): la séptima ruta, que se arma para lo que la persona necesita.

Conversa con quien no sabe qué agentes usar, le propone una secuencia corta (de 1 a 3 etapas) con agentes del
catálogo y la recorre por etapas o con todas las etapas seguidas. Vive fuera del ciclo de fases y lleva su propio
archivo, `.encorelab/assisted-route.json`, que solo escribe este módulo.

Qué hay aquí, en orden:

- datos: las preguntas de la entrevista, las necesidades, las fichas de los 18 agentes con ruta y la clasificación
  de los otros 78;
- archivo de ruta: leer, guardar, archivar la anterior, el candado de las acciones que escriben y la copia legible;
- entrevista: qué pregunta toca, cómo se guarda una respuesta, qué deduce el kernel y la segunda vuelta;
- motor: una función pura que convierte las respuestas en una de cuatro salidas (ruta, ruta con aviso,
  recomendación de una de las seis rutas, o «todavía no tengo una ruta»);
- acciones (`do_*`, `next_step`, `status_view`): cargan, validan el estado, cambian, guardan y devuelven datos y
  texto. Este módulo no imprime ni lee `sys.argv`: eso lo hace `cli.py`;
- textos: lo que el agente le pega a la persona, tal cual.

El nombre del archivo, sus estados y la lectura mínima viven en `hooks/check_policy.py`, porque el hook corre suelto,
sin el paquete. De ahí se importan; nunca al revés.
"""
from __future__ import annotations

import contextlib
import copy
import fnmatch
import hashlib
import json
import os
import posixpath
import random
import re
import time
import unicodedata
from pathlib import Path

from . import ENCORE_DIR, DEFAULT_OUTPUT, DEFAULT_FORWARD, DEFAULT_NEXT, __version__     # noqa: F401
from .hooks.check_policy import (ASSISTED_REL, ROUTE_BLOCKING, ROUTE_DRAFT, ROUTE_MODES, ROUTE_OPEN, ROUTE_SCHEMA,
                                 ROUTE_STATUSES, _epoch, cycle_started, decides_alone, route_state)     # noqa: F401

# Los demás módulos del paquete (decisions, routes, db, facts, agents, state) se importan dentro de la función que
# los usa, para no crear ciclos de importación.


class DamagedRoute(Exception):
    """El archivo de ruta existe y no se puede leer como ruta."""


class Rejected(Exception):
    """La acción no se puede hacer ahora. `message` es el texto para la persona o el agente; `code` es 1 o 2."""

    def __init__(self, message: str, code: int = 1, data: dict | None = None):
        super().__init__(message)
        self.message = message
        self.code = code
        self.data = data or {}


# ------------------------------------------------------------------ constantes
SCHEMA = ROUTE_SCHEMA
TYPE = "medida"
ARCHIVE_REL = ".encorelab/assisted"            # rutas anteriores: NN.json (dos dígitos, desde 01)
LOCK_REL = ".encorelab/assisted.lock"          # candado de las acciones que escriben
LOCK_WAIT = 20.0                               # segundos que una acción espera su turno antes de avisar
LOCK_STALE = 300.0                             # un candado más viejo es de un proceso que murió (start prepara dentro)
READ_TRIES = 10                                # lecturas del archivo de ruta antes de darlo por ilegible (0,05 s entre una y otra)
READABLE_NAME = "ruta-a-la-medida.md"          # copia para leer, en la carpeta de salida
MAX_STAGES = 3
MAX_WEIGHT = 8
FRESH_SLACK = 2.0                              # segundos de tolerancia al comparar fechas de archivos
CONTEXT_BEGIN = "<!-- encorelab:ruta-a-la-medida:inicio -->"
CONTEXT_END = "<!-- encorelab:ruta-a-la-medida:fin -->"
POR_DEFINIR = "por-definir"                    # la etapa que se decide al cerrar otra

# ------------------------------------------------------------------ reglas de conducta y palabras para mostrar
MODE_LABEL = {"por-etapas": "por etapas", "seguidas": "todas las etapas seguidas"}      # rótulo corto, tras «:»
MODE_SAYS = {       # la frase completa, dicha a la persona
    "por-etapas": "Vamos etapa por etapa: al cerrar cada una te muestro el resumen y espero tu «continuar».",
    "seguidas": "Hago todas las etapas seguidas y tú revisas al final."}
_MODE_ONLY = {"por-etapas": "por etapas", "seguidas": "con todas las etapas seguidas"}   # tras «se recorre solo»
MODE_RULE = {
    "por-etapas": ("POR ETAPAS: pregunta solo lo decisivo, de a una pregunta. Al cerrar cada etapa muestra su resumen "
                   "y espera a que la persona diga «continuar»."),
    "seguidas": ("ETAPAS SEGUIDAS: no le preguntes a la persona. Decide, regístralo con `encorelab decide add "
                 "--question \"…\" --chosen \"…\" --why \"…\"` y sigue con la etapa siguiente sin esperar. La persona "
                 "revisa todo al final."),
}
INTERVIEW_RULE = ("ENTREVISTA: una pregunta a la vez, con el texto que te doy y sin agregar preguntas tuyas. Si la "
                  "persona ya lo dijo y este paso ofrece --deduced, no preguntes y guárdalo así. Si el paso no lo "
                  "ofrece, la respuesta es de la persona: si ya la dijo con sus palabras, guárdala sin --deduced. "
                  "Aceptar, rehacer, dejar la ruta y elegir cómo se recorre son actos de la persona.")
# La primera pregunta lleva una sola indicación sobre lo que la persona ya dijo: la misma en su PARA TI y en su REGLA.
# No se le propone para confirmar: «Esto entendí» se lo muestra después, y ahí lo corrige.
_FIRST_SAID = ("Si ya lo dijo (junto al comando o al pedirte la ruta), no se lo preguntes de nuevo: guárdalo con sus "
               "palabras, solo la parte que dice qué quiere lograr. «Esto entendí» se lo muestra para que lo corrija.")
FIRST_RULE = ("ENTREVISTA: una pregunta a la vez, con el texto que te doy y sin agregar preguntas tuyas. Si la "
              "persona ya dijo qué quiere lograr, guárdalo con sus palabras y no se lo preguntes de nuevo. Aceptar, "
              "rehacer, dejar la ruta y elegir cómo se recorre son actos de la persona.")
STATUS_WORDS = {"entrevista": "a medio armar", "propuesta": "propuesta, falta tu respuesta",
                "aceptada": "aceptada, falta empezar", "en-curso": "en curso", "terminada": "terminada",
                "abandonada": "dejada"}
TIENES_WORDS = {"sistema-aqui": "un sistema en esta carpeta", "sistema-fuera": "un sistema cuyos archivos no están aquí",
                "idea": "una idea", "documentos": "documentos de lo que quieres",
                "no-se": "un sistema, pero no sabes dónde están sus archivos"}
PREP_WORDS = {"facts": "los hechos del sistema (inventario)", "security": "el escaneo de seguridad",
              "db": "la lectura de la base de datos", "quality": "las medidas de calidad"}
# Los mismos pasos como se le dicen a la persona en la propuesta, tras «EncoreLab revisa tu sistema con un programa,
# sin IA:». PREP_WORDS queda para lo que lee el agente (el encargo y el motivo de una etapa que no pudo empezar).
PREP_SAYS = {"facts": "hace la lista de lo que hay", "security": "busca riesgos de seguridad conocidos",
             "db": "lee cómo está armada la base de datos",
             "quality": "mide qué tan complejo es el código y cuánto está probado"}

# ------------------------------------------------------------------ necesidades (secciones 3 y 4 del contrato)
KIND_SHORT = {"informe": "un informe", "plan": "un plan", "cambios": "los cambios para tu código"}
KIND_NAME = {"informe": "un informe", "plan": "un plan", "cambios": "cambios"}     # para el aviso N-TIPO
KIND_ORDER = ("informe", "plan", "cambios")
_BOTH = ("por-etapas", "seguidas")

NEEDS = {      # necesidades que el motor resuelve con etapas
    #                 tipos que puede entregar        tipo si no se elige   parte de un sistema   preparación extra   modos
    "seguridad":     {"kinds": ("informe",),          "default": "informe", "system": True,  "prep": (), "modes": _BOTH},
    "base-de-datos": {"kinds": ("informe",),          "default": "informe", "system": True,  "prep": (), "modes": _BOTH},
    "entender":      {"kinds": ("informe",),          "default": "informe", "system": True,  "prep": (), "modes": _BOTH},
    "arreglar":      {"kinds": ("informe", "cambios"), "default": "informe", "system": True, "prep": (), "modes": _BOTH},
    "ordenar":       {"kinds": ("informe", "plan", "cambios"), "default": "plan", "system": True, "prep": (), "modes": _BOTH},
    "rapido":        {"kinds": ("cambios",),          "default": "cambios", "system": True,  "prep": (), "modes": _BOTH},
    "probado":       {"kinds": ("informe",),          "default": "informe", "system": True,  "prep": ("quality",), "modes": _BOTH},
    "ordenar-idea":  {"kinds": ("plan",),             "default": "plan",    "system": False, "prep": (), "modes": _BOTH},
    "especificar":   {"kinds": ("plan",),             "default": "plan",    "system": False, "prep": (), "modes": _BOTH},
}

RECOMMEND = {  # necesidades que se derivan a una de las seis rutas: argumentos de routes.recommend
    "documentar": (True, "entender"),     # forge
    "agregar": (True, "parte"),           # mejora
    "construir": (False, None),           # nuevo
    # "renovar" usa las respuestas renovar-final y renovar-igual: evoluciona, rebuild o shift
}

# Palabras con que el kernel deduce la necesidad; ya van sin tildes y en minúsculas. Una entrada calza con la palabra
# o la frase completa; la que termina en `*` calza con toda palabra que empiece así («hacke*»: hackear, hackearon).
# Ante la duda no se deduce: una palabra que también nombra un negocio (seguros, lentes, pruebas de laboratorio,
# riesgos, esquema de precios, comida rápida, empresa de seguridad, documentos tributarios, registro de fallas,
# pedidos que se ordenan, demoras de los camiones, probadores) no va sola, porque preguntar cuesta una pregunta y
# deducir mal cuesta más.
NEED_WORDS = {
    True: {       # con sistema
        "seguridad": ("la seguridad", "es seguro", "es segura", "sea seguro", "sea segura", "vulnerab*", "hacke*",
                      "ataque informatic*", "ataques informatic*"),
        "base-de-datos": ("base de datos", "bases de datos", "tablas de la base", "esquema de la base"),
        "entender": ("entender*", "comprender*", "como funciona*"),
        "documentar": ("documentar*", "documentad*", "documentacion"),
        "arreglar": ("arregl*", "falla", "fallando", "error*", "bug*", "no funciona*", "se cae*"),
        "ordenar": ("ordenar el codigo", "ordenar el sistema", "desorden*", "refactor*", "limpiar el codigo"),
        "rapido": ("mas rapid*", "rapidez", "lento*", "lenta*", "lentitud", "se demora*", "rendimiento del sistema"),
        "probado": ("probado", "probada", "pruebas automaticas", "pruebas unitarias", "tests automaticos",
                    "tests unitarios", "cobertura de pruebas", "cobertura de tests"),
        "agregar": ("agregar*", "anadir*", "nueva funcion*", "nuevo modulo*"),
        "renovar": ("renovar*", "modernizar*", "migrar*", "otra tecnologia*", "reescribir*"),
    },
    False: {      # sin sistema
        "ordenar-idea": ("ordenar la idea", "aclarar*", "idea", "ideas"),
        "especificar": ("dejar escrito", "especific*", "requisit*"),
        "construir": ("construir*", "crear*", "desarrollar*", "programar*"),
    },
}

CRITERIA = {      # (necesidad, tipo de resultado que resolvió el motor) -> criterio que se le propone a la persona
    ("seguridad", "informe"): "saber qué riesgos graves hay y cómo se arreglan",
    ("entender", "informe"): "poder explicar con mis palabras qué hace el sistema y cómo está armado",
    ("base-de-datos", "informe"): "saber cómo está armada la base de datos y qué problemas tiene",
    ("arreglar", "informe"): "saber por qué falla y qué hay que cambiar para arreglarlo",
    ("arreglar", "cambios"): "tener la falla explicada y el arreglo preparado para revisarlo",
    ("ordenar", "informe"): "saber qué conviene ordenar primero y por qué",
    ("ordenar", "plan"): "saber qué conviene ordenar primero y por qué",
    ("ordenar", "cambios"): "tener preparado el primer cambio de orden, con pruebas que muestren que nada se rompe",
    ("rapido", "informe"): "saber qué lo hace lento y qué conviene cambiar primero",
    ("rapido", "plan"): "saber qué lo hace lento y qué conviene cambiar primero",
    ("rapido", "cambios"): "saber qué lo hace lento y tener preparada una mejora",
    ("probado", "informe"): "saber qué partes están probadas y cuáles no",
    ("ordenar-idea", "plan"): "tener la idea escrita, con el problema claro y lo que queda fuera",
    ("especificar", "plan"): "tener escrito qué debe hacer el sistema, listo para construirlo",
}

PART_CRITERIA = {      # el mismo criterio cuando la persona pidió ver solo una parte: no habla de «el sistema»
    ("entender", "informe"): "poder explicar con mis palabras cómo funciona esta parte: {parte}",
}
# Y cuando el proyecto ya permite que un agente aplique los cambios: la propuesta dice «aplica… si pasa sus pruebas»,
# y un criterio que hablara de un cambio «preparado» diría otra cosa que ella.
APPLIED_CRITERIA = {
    ("arreglar", "cambios"): "tener la falla explicada y el arreglo aplicado en mi código, con sus pruebas",
    ("ordenar", "cambios"): "tener aplicado el primer cambio de orden, con pruebas que muestren que nada se rompe",
    ("rapido", "cambios"): "saber qué lo hace lento y tener aplicada una mejora",
}

ADDABLE = {      # necesidad -> ((etiqueta, texto visible, agente que agrega),)
    "seguridad": (("base-de-datos", "La base de datos", "encore-dba"),),
    "probado": (("una-parte-a-fondo", "Una parte, a fondo", "encore-depth-inspection"),),
}
_SCOPE_LABEL = "una-parte-a-fondo"             # no suma un agente por `extras`: cambia el alcance a «parte»

# ------------------------------------------------------------------ preguntas de la entrevista (sección 3.1)
_NEED_WITH = (      # opciones de «necesitas» cuando el sistema está en la carpeta
    ("entender", "Entender qué hace"), ("documentar", "Dejarlo documentado"), ("seguridad", "Revisar si es seguro"),
    ("base-de-datos", "Revisar la base de datos"), ("arreglar", "Arreglar algo que falla"),
    ("ordenar", "Ordenar el código por dentro"), ("rapido", "Que funcione más rápido"),
    ("probado", "Saber qué tan probado está (solo diagnóstico)"), ("agregar", "Agregarle algo nuevo"),
    ("renovar", "Renovarlo o pasarlo a otra tecnología"), ("otra-cosa", "Otra cosa"))
_NEED_WITHOUT = (   # y cuando todavía no hay sistema
    ("ordenar-idea", "Ordenar la idea"), ("especificar", "Dejar escrito qué debe hacer"), ("construir", "Construirlo"),
    ("otra-cosa", "Otra cosa"))
_NONE_FITS = "ninguna"                         # valor interno de «necesitas», nunca visible: nada de la lista le sirve
# Cómo se le dice a la persona el comando que abre la ruta en su asistente: Codex no usa la barra, usa el signo `$`.
# Se nombra solo la forma del asistente principal del proyecto (`slash_route` y `slash_cycle`). Estas dos constantes
# son la forma que nombra a los dos: va cuando no se sabe cuál es (un proyecto sin preparar, o sin ese dato).
SLASH_BOTH = "/encorelab medida (en Codex, $encorelab medida)"
SLASH_CYCLE = "/encorelab (en Codex, $encorelab)"   # el ciclo completo
_SLASH_SIGN = {"claude": "/", "gemini": "/", "codex": "$"}      # asistente principal -> el signo de sus comandos
SLASH_MARK = "{medida}"                         # en un texto fijo, donde va el comando que abre la ruta

QUESTIONS = {
    "objetivo": {"num": 1, "kind": "texto", "deducible": False, "options": (),
                 "text": "¿Qué quieres lograr? Cuéntalo con tus palabras. (ej. saber si mi sistema de ventas es seguro)"},
    "tienes-aqui": {"num": 2, "kind": "opcion", "deducible": False,
                    "text": "Encontré un sistema en esta carpeta. ¿Trabajamos con eso?",
                    "options": (("si", "Sí"), ("no", "No, es otra cosa"))},
    "tienes": {"num": 2, "kind": "opcion", "deducible": False,      # solo `sistema-aqui`, con archivos de programa (3.4)
               "text": "¿Qué tienes hoy?",
               "options": (("sistema-aqui", "El sistema está en esta carpeta"),
                           ("sistema-fuera", "El sistema funciona, pero sus archivos no están aquí"),
                           ("idea", "Todavía no hay sistema: tengo una idea"),
                           ("documentos", "Todavía no hay sistema: tengo documentos"),
                           ("no-se", "No sé dónde están los archivos"))},
    "copiar": {"num": 2, "kind": "opcion", "deducible": False,
               "text": ("Para trabajar con tu sistema necesito sus archivos en esta carpeta. Cuando los copies, escribe "
                        f"{SLASH_MARK} y partimos de nuevo. Mientras tanto, ¿ordenamos la idea de lo que quieres "
                        "lograr?"),
               "options": (("ordenar-idea", "Sí, ordenemos la idea mientras tanto"),
                           ("esperar", "No, primero copio los archivos"))},
    "necesitas": {"num": 3, "kind": "opcion", "deducible": True,
                  "text": "¿Cuál de estas se parece más a lo que necesitas?",
                  "options": _NEED_WITH + _NEED_WITHOUT[:-1]},
    "renovar-final": {"num": 3, "kind": "opcion", "deducible": False, "text": "¿Qué quieres tener al final?",
                      "options": (("mismo", ""), ("otro", ""))},     # las etiquetas se leen de routes.WANTS (options_for)
    "renovar-igual": {"num": 3, "kind": "opcion", "deducible": False,
                      "text": "¿La versión nueva tiene que hacer exactamente lo mismo que el sistema actual?",
                      "options": (("si", "Sí"), ("no", "No"))},
    "resultado": {"num": 4, "kind": "opcion", "deducible": True, "text": "¿Qué quieres recibir al final?",
                  "options": (("informe", "Un informe: qué encontré y qué tan grave es"),
                              ("plan", "Un plan: qué hacer y en qué orden"),
                              ("cambios", "Los cambios para tu código, preparados y sin aplicar: tú decides después si "
                                          "se aplican"),
                              ("recomienda", "No sé: recomiéndame"))},
    "alcance": {"num": 5, "kind": "opcion", "deducible": True, "text": "¿Lo vemos completo o solo una parte?",
                "options": (("completo", "Completo"), ("parte", "Solo una parte"))},
    "alcance-parte": {"num": 5, "kind": "texto", "deducible": True, "options": (),
                      "text": "¿Cuál? Dila como la conoces (ej. los cobros)"},
    "limites": {"num": 6, "kind": "varias", "deducible": True,
                "text": "¿Hay algo que debamos respetar? Puedes elegir más de una.",
                "options": (("corta", "Que sea rápido y barato: prefiero la versión corta"),
                            ("no-tocar", "Hay partes que no se tocan"), ("tecnologia", "La tecnología no se cambia"),
                            ("nada", "Nada especial"))},
    "no-tocar-cuales": {"num": 6, "kind": "texto", "deducible": True, "options": (),
                        "text": "¿Cuáles? Dilas como las conoces."},
    "exito": {"num": 7, "kind": "opcion", "deducible": False,
              "text": "¿Cómo vas a saber que quedó bien? Te propongo: «{criterio}»",
              "options": (("si", "Sí, ese"), ("otro", "Prefiero otro"), ("al-final", "No sé todavía: pregúntame al final"))},
    "exito-texto": {"num": 7, "kind": "texto", "deducible": True, "options": (),
                    "text": "¿Cuál sería? Dilo con tus palabras."},
    "explicacion": {"num": 8, "kind": "opcion", "deducible": True, "text": "¿Cómo prefieres que te lo explique?",
                    "options": (("simple", "En simple"), ("terminos", "Con algunos términos técnicos"),
                                ("detalle", "Con todo el detalle"))},
    "algo-mas": {"num": 9, "kind": "texto", "deducible": False, "options": (), "text": "¿Algo más que debamos saber?"},
    "modo": {"num": 10, "kind": "opcion", "deducible": False,       # y además exige firma
             "text": "Tu ruta va a tener {n} etapas (te la muestro enseguida). ¿Cómo las recorremos?",
             "options": (("por-etapas", "Por etapas: al terminar cada una te muestro un resumen y espero a que "
                                        "escribas «continuar» (recomendado)"),
                         ("seguidas", "Todas las etapas seguidas: las hago una tras otra sin detenerme y tú revisas "
                                      "todo al final"))},
    "exito-final": {"num": 7, "kind": "opcion", "deducible": False,     # y además exige firma
                    "text": "Al empezar dijimos cómo ibas a saber que quedó bien: «{criterio}». ¿Se cumplió?",
                    "options": (("si", "Sí"), ("en-parte", "En parte"), ("no", "No"))},
}
# La opción «cambios» cuando el proyecto ya permite que un agente toque el código (`allowLegacyEdits` en true)
RESULT_APPLIED = "Los cambios para tu código: este proyecto ya permite aplicarlos"
_FINAL_WITHOUT_CRITERION = "Al empezar dejamos para el final cómo saber si quedó bien. ¿Te sirvió lo que recibiste?"
# Cuando el criterio lo dedujo el agente de lo que la persona contó, «dijimos» no sería cierto: ella nunca lo dijo así
_FINAL_DEDUCED = "Al empezar anoté cómo ibas a saber que quedó bien: «{criterio}». ¿Se cumplió?"
# Pregunta 7 cuando la ruta entrega cambios y el proyecto no deja aplicarlos: va en el bloque, antes de las opciones
EXITO_APART = ("Ojo: los cambios quedan preparados en archivos aparte. Tu sistema sigue igual hasta que alguien los "
               "aplique.")
_SIGNED = ("modo", "exito-final")              # respuestas que exigen la firma de la persona
# Lo que se le suma al aviso «Dejaron de valer estas respuestas…» cuando entre ellas hay una firmada. Va en
# condicional: una firmada que deja de valer puede no preguntarse otra vez (`modo`, si la ruta quedó con una etapa).
_ASK_AGAIN = ("Si el programa vuelve a preguntar alguna, pregúntasela a ella aunque ya la haya respondido: no repitas "
              "su respuesta anterior con --by human.")
_TEXT_LENGTH = {"objetivo": (3, 600), "alcance-parte": (2, 300), "no-tocar-cuales": (2, 300), "exito-texto": (2, 300),
                "algo-mas": (0, 600)}
# El orden en que `pending_question` recorre la tabla 3.3 y el orden que usa la regla de «responder de nuevo».
_ROWS = ("objetivo", "tienes-aqui", "tienes", "copiar", "necesitas", "renovar-final", "renovar-igual", "resultado",
         "alcance", "alcance-parte", "limites", "no-tocar-cuales", "exito", "exito-texto", "explicacion", "algo-mas",
         "modo")
QUESTION_ORDER = ("objetivo", "tienes-aqui", "tienes", "copiar", "necesitas", "renovar-final", "renovar-igual", "extras",
                  "resultado", "alcance", "alcance-parte", "limites", "no-tocar-cuales", "excluir", "exito",
                  "exito-texto", "explicacion", "algo-mas", "modo")
_KEPT = ("explicacion", "algo-mas", "modo")    # no se borran al responder de nuevo una pregunta anterior

# Segunda vuelta (sección 3.8): cinco preguntas cerradas, en este orden. Las opciones que dependen de la ruta
# (etapas que quitar, cosas que sumar, otros resultados) se arman en `options_for`; aquí van las fijas.
FOLLOWUPS = {
    "tamano": {"text": "¿Es más de lo que necesitas, o menos?", "neutral": "bien",
               "options": (("mas", "Es más de lo que necesito"), ("menos", "Es menos: falta algo"),
                           ("bien", "El tamaño está bien"))},
    "quitar": {"text": "¿Hay algo que no quieres que revise?", "neutral": "nada", "options": (("nada", "No, nada"),)},
    "agregar": {"text": "¿Qué más quieres que revise?", "neutral": "nada", "options": (("nada", "No, nada más"),)},
    "objetivo-mal": {"text": "¿Quieres cambiar lo que quieres lograr?", "neutral": "no",
                     "options": (("si", "Sí, quiero cambiarlo"), ("no", "No, está bien así"))},
    "otro-resultado": {"text": "¿Prefieres otro resultado?", "neutral": "no",
                       "options": (("no", "No, ese resultado está bien"),)},
}
_SIZE_TEXT = {"mas": "¿Es más de lo que necesitas?", "menos": "¿Le falta algo?"}    # cuando solo se ofrece una de las dos
FOLLOWUP_KEYS = ("limites", "extras", "excluir", "resultado", "alcance", "alcance-parte")
FOLLOWUP_CAN = {     # cómo se le dice a la persona lo que cada tema puede cambiar (paso sin-cambio)
    "tamano": "hacerla más corta o más completa", "quitar": "quitar una etapa o devolver la que quité",
    "agregar": "sumar algo más", "otro-resultado": "entregarte otro tipo de resultado",
    "objetivo": "partir de nuevo desde lo que quieres lograr",
}
_SIZE_CAN = {"mas": "más corta", "menos": "más completa"}                     # lo que hace cada respuesta del tamaño
_SCOPE_CAN = {"completo": "verlo completo", "parte": "ver solo una parte"}    # lo que hace cada alcance: va el otro
# La salida de «la ruta sale igual»: las mismas etapas, con el pedido de la persona en el encargo de cada una. Es una
# respuesta de la vuelta (se guarda con las de segunda vuelta y un `redo` la deja atrás), pero no es una de sus cinco
# preguntas: solo se ofrece en ese paso, y no cambia ninguna respuesta de las que mira el motor.
SAME = "mismas"
SAME_OPTIONS = (("si", "Sí, con las mismas etapas"),)
SAME_OFFER = "La dejo con las mismas etapas, y los agentes trabajan tomando en cuenta lo que pediste"
# Lo que sobrevive a «entendiste mal». `modo` lo firmó la persona: se conserva hasta saber cuántas etapas tiene la ruta
# nueva (ver `_stages_open`); si queda con una sola, deja de valer como siempre (`refresh`).
_KEPT_ON_WRONG_GOAL = ("tienes-aqui", "tienes", "copiar", "explicacion", "modo")

# ------------------------------------------------------------------ fichas de los 18 agentes con ruta (sección 4.4)
PREP_FILES = {      # archivos que deja cada paso de preparación sin IA
    "facts": (".encorelab/facts.json", "{out}/inventory.md"),
    "security": (".encorelab/security-legacy.json",),
    "db": (".encorelab/db-legacy.json",),
    "quality": (".encorelab/quality.json",),
}

PERMISO_TEXT = {    # qué pasa con los cambios, según el permiso que el kernel lee al empezar la etapa
    False: ("Este proyecto no permite que un agente toque el código: deja los cambios preparados en `CHG-NNN.diff`, "
            "sin aplicar."),
    True: ("Este proyecto sí permite que un agente toque el código (`allowLegacyEdits`): aplica solo los cambios que "
           "pasen sus pruebas y deja el resto preparado en `CHG-NNN.diff`. Di en tu resumen qué archivos cambiaste."),
}

BUG_WORK = {        # cómo empieza el encargo de quien corrige, según lo que dejó la etapa anterior
    "bug.md": "Trabaja este bug, que registró la etapa anterior: `{archivo}`. No tomes otro.",
    "report.md": "Trabaja lo que encontró la inspección de la etapa anterior: `{archivo}`.",
    None: "Trabaja el bug que registró la etapa anterior.",
}

_Q = (("encore-refactor",),)                                   # los especialistas de calidad van después del inventario
_T = (("glob", "_encore_refactor/*/transformations/*/transformation.md"), ("result", "transformation"))
# Lo que el cierre lee de `transformation.md` (`code_result`): `state: applied` con `green_after: true` es un cambio
# aplicado; cualquier otro estado, con su `CHG-NNN.diff`, es un cambio preparado. El encargo nombra el valor que va.
_PREPARED = "Cuando el cambio quede preparado y sin aplicar, escribe `state: proposed` en `transformation.md`."
_SPEC = ("Trabaja solo la oportunidad {oportunidad} del contexto «{contexto}». Deja siempre `transformation.md` en "
         "`_encore_refactor/{contexto}/transformations/{oportunidad}/`, apliques o no. {permiso} " + _PREPARED + " No "
         "edites `.encorelab/config.json` ni pidas que lo editen por ti.")


_PERF_WORK = ("Trabaja la oportunidad {oportunidad} del contexto «{contexto}». Si no hay ninguna de costo, toma el "
              "objetivo de la persona tal como lo dijo.")
_PERF_OWN = ("El inventario del contexto «{contexto}» no trae ninguna oportunidad de costo: define tú una a partir del "
             "objetivo de la persona, tal como lo dijo, y trabaja esa.")     # reemplaza a `_PERF_WORK` al empezar


def _quality(needs=("ordenar",)):
    return {"needs": needs, "starts_from": ("sistema",), "delivers_kind": ("cambios",), "prep": (), "requires": _Q,
            "includes": (), "also_install": ("encore-refactor",), "brief": _SPEC, "seed": (), "closes_with": _T,
            "weight": 1}


FICHAS = {
    "encore-scout": {
        "needs": ("entender", "probado"), "starts_from": ("sistema",), "delivers_kind": ("informe",),
        "prep": ("facts",), "requires": (), "includes": (), "also_install": (),
        "brief": ("Haz el reconocimiento del sistema que está en esta carpeta. Agrega tu lectura al final de "
                  "`{out}/inventory.md`, sin borrar lo que ya trae, y registra tus claims. No decidas cómo se "
                  "organizan las specs: en esta ruta no se escriben specs."),
        "seed": (), "closes_with": (("changed", "{out}/inventory.md"), ("claims", "")), "weight": 1},
    "encore-extract-soul": {
        "needs": ("entender",), "starts_from": ("sistema",), "delivers_kind": ("informe",),
        "prep": ("facts",), "requires": (), "includes": (), "also_install": (),
        "brief": ("Extrae la esencia del sistema: qué hace, para quién y qué reglas no se pueden perder. Deja "
                  "`{out}/esencia.md`, o `{out}/esencia.<fecha>.md` si ya existe una. No llames a encore-writer."),
        "seed": (), "closes_with": (("glob", "{out}/esencia*.md"),), "weight": 1},
    "encore-archaeologist": {
        "needs": ("entender",), "starts_from": ("sistema",), "delivers_kind": ("informe",),
        "prep": ("facts",), "requires": (("encore-scout",),), "includes": (), "also_install": (),
        "brief": ("Analiza solo la parte «{parte}». Sus unidades ya están en tu cola "
                  "(`checkpoints.encore-archaeologist.modules_pending`): {unidades}. No agregues otras. Deja "
                  "`{out}/code-analysis.md` y tus claims, y termina con la cola vacía."),
        "seed": (("encore-archaeologist", "modules_pending", "{unidades}"), ("encore-archaeologist", "modules_done", "")),
        "closes_with": (("file", "{out}/code-analysis.md"), ("claims", ""), ("queue-empty", "encore-archaeologist")),
        "weight": 1},
    "encore-detective": {
        "needs": ("entender",), "starts_from": ("sistema",), "delivers_kind": ("informe",),
        "prep": (), "requires": (("encore-archaeologist",),), "includes": (), "also_install": (),
        "brief": ("Interpreta solo la parte «{parte}», a partir de `{out}/code-analysis.md`. Deja `{out}/domain.md` "
                  "y tus claims."),
        "seed": (), "closes_with": (("file", "{out}/domain.md"), ("claims", "")), "weight": 1},
    "encore-sereno": {
        "needs": ("seguridad",), "starts_from": ("sistema",), "delivers_kind": ("informe",),
        "prep": ("facts", "security"), "requires": (), "includes": (), "also_install": (),
        "brief": ("Haz la ronda de seguridad al sistema actual. Es el trabajo «ronda», no «control», aunque la fase "
                  "del proyecto diga `init`. El escaneo ya lo corrió el kernel: parte de "
                  "`.encorelab/security-legacy.json`. Deja `{out}/seguridad/legado.md` y tus claims. Donde tu informe "
                  "diría «cómo se repara en la versión nueva», escribe «cómo se repara»: aquí no hay versión nueva."),
        "seed": (), "closes_with": (("scan", "security"), ("file", "{out}/seguridad/legado.md"), ("claims", "")),
        "weight": 1},
    "encore-dba": {
        "needs": ("base-de-datos",), "starts_from": ("sistema",), "delivers_kind": ("informe",),
        "prep": ("facts", "db"), "requires": (), "includes": (), "also_install": (),
        "brief": ("Haz el trabajo de la fase «datos» (la base actual), aunque la fase del proyecto diga `init`. El "
                  "kernel ya corrió `encorelab db`: parte de `.encorelab/db-legacy.json`. Deja `{out}/datos/esquema.md` "
                  "y `{out}/datos/diagnostico.md`. No diseñes la base nueva."),
        "seed": (), "closes_with": (("scan", "db"), ("file", "{out}/datos/esquema.md"), ("file", "{out}/datos/diagnostico.md")),
        "weight": 1},
    "encore-refactor": {
        "needs": ("ordenar", "rapido"), "starts_from": ("sistema",), "delivers_kind": ("informe", "plan"),
        "prep": ("facts", "quality"), "requires": (), "includes": (), "also_install": (),
        "brief": ("Haz solo el inventario de oportunidades y su orden. No enrutes a ningún especialista ni apliques "
                  "nada. Al terminar deja el orden en un dato que el kernel lee: `encorelab state checkpoint "
                  "encore-refactor context=<contexto> order=<id,id>` (el primero es la oportunidad número 1; deja "
                  "`order=` vacío si no encontraste ninguna)."),
        "seed": (), "closes_with": (("glob", "_encore_refactor/**/*.md"), ("checkpoint", "encore-refactor")), "weight": 1},
    "encore-restructure": _quality(),
    "encore-simplify": _quality(),
    "encore-modularize": _quality(),
    "encore-decouple": _quality(),
    "encore-standardize": _quality(),
    "encore-performance": dict(_quality(("rapido", "ordenar")), prep=("quality",), brief=(
        _PERF_WORK + " Deja siempre `transformation.md` en `_encore_refactor/{contexto}/"
        "transformations/<oportunidad>/`, apliques o no, con la medición de antes y después si puedes ejecutar el "
        "proyecto; si no puedes, dilo en ese archivo y deja la mejora declarada, sin medir. {permiso} " + _PREPARED
        + " No edites `.encorelab/config.json` ni pidas que lo editen por ti.")),
    "encore-debugger": {
        "needs": ("arreglar",), "starts_from": ("sistema",), "delivers_kind": ("informe",),
        "prep": (), "requires": (), "includes": (), "also_install": ("encore-debugger-fix", "encore-debugger-graph"),
        "brief": ("Registra la falla completa, sin la ruta exprés, y detente ahí: no corrijas ni llames a "
                  "encore-debugger-fix. Deja el `bug.md` en `_encore_bugs/<contexto>/bugs/<bug>/`."),
        "seed": (), "closes_with": (("glob", "_encore_bugs/*/bugs/*/bug.md"),), "weight": 1},
    "encore-debugger-fix": {
        "needs": ("arreglar",), "starts_from": ("sistema",), "delivers_kind": ("cambios",),
        "prep": (), "requires": (("encore-debugger", "encore-depth-inspection"),), "includes": (),
        "also_install": ("encore-debugger",),
        "brief": ("{bug} La corrección va en `fix/CHG-NNN.diff`, dentro de la carpeta del bug. {permiso} No edites "
                  "`.encorelab/config.json` ni pidas que lo editen por ti."),
        "seed": (), "closes_with": (("glob", "_encore_bugs/*/bugs/*/bug.md"), ("result", "bug")), "weight": 1},
    "encore-depth-inspection": {
        "needs": ("probado",), "starts_from": ("sistema",), "delivers_kind": ("informe",),
        "prep": ("facts", "quality"), "requires": (), "includes": (),
        "also_install": ("encore-debugger", "encore-debugger-graph"),
        "brief": ("Inspecciona solo esta parte: «{parte}». Deja `report.md` en "
                  "`_encore_bugs/<contexto>/inspections/<barrido>/`. No corrijas nada."),
        "seed": (), "closes_with": (("glob", "_encore_bugs/*/inspections/*/report.md"),), "weight": 1},
    "encore-brainstorm": {
        "needs": ("ordenar-idea",), "starts_from": ("idea", "documentos", "sistema"), "delivers_kind": ("plan",),
        "prep": (), "requires": (),
        "includes": ("encore-framer", "encore-explorer", "encore-challenger", "encore-arbiter", "encore-pre-spec"),
        "also_install": (),
        "brief": ("Conduce la sesión completa con tus cinco agentes sobre esta idea: «{objetivo}». Termina con "
                  "`pre-spec.md` en la carpeta de la sesión (`{out}/brainstorms/<sesión>/`). No sigas a otro flujo."),
        "seed": (), "closes_with": (("glob", "{out}/brainstorms/*/pre-spec.md"),), "weight": 6},
    "encore-greenfield": {
        "needs": ("especificar",), "starts_from": ("idea", "documentos"), "delivers_kind": ("plan",),
        "prep": (), "requires": (),
        "includes": ("encore-ideator", "encore-persona-researcher", "encore-drafter", "encore-spec-sdd"),
        "also_install": (),
        "brief": ("Trabaja en modo guiado, que ya está sembrado (`checkpoints.encore-greenfield.mode = guiado`), con "
                  "tus cuatro agentes y esta idea: «{objetivo}». Termina en `{out}/prd.md` y `{out}/sdd/`. No sigas a "
                  "/encore-forward ni llegues al código."),
        "seed": (("encore-greenfield", "mode", "guiado"),),
        "closes_with": (("file", "{out}/prd.md"), ("glob", "{out}/sdd/*.md")), "weight": 5},
}

ORDER18 = ("encore-scout", "encore-archaeologist", "encore-detective", "encore-extract-soul", "encore-dba",
           "encore-sereno", "encore-refactor", "encore-restructure", "encore-simplify", "encore-modularize",
           "encore-decouple", "encore-standardize", "encore-performance", "encore-depth-inspection",
           "encore-debugger", "encore-debugger-fix", "encore-brainstorm", "encore-greenfield")

CHOICE_FROM = ("encore-restructure", "encore-simplify", "encore-modularize", "encore-decouple", "encore-standardize",
               "encore-performance")
VERB_AGENT = {"restructure": "encore-restructure", "simplify": "encore-simplify", "modularize": "encore-modularize",
              "decouple": "encore-decouple", "standardize": "encore-standardize", "optimize": "encore-performance"}
VERB_WORDS = {      # cómo se le dice a la persona el tipo de una oportunidad: nunca el verbo interno
    "restructure": "reordenar la estructura", "simplify": "simplificar", "modularize": "separar en módulos",
    "decouple": "separar partes que dependen demasiado entre sí", "standardize": "unificar el estilo",
    "optimize": "mejorar la velocidad"}
# `prune` no está: borrar código nunca se hace sin la persona.
_CHOICE_REQUIRES = (("encore-refactor",),)     # la etapa por definir necesita antes el inventario


def _text(alias, short, why, receives, delivers):
    return {"alias": alias, "short": short, "why": why, "receives": receives, "delivers": delivers}


_FIRST_CHANGE = ("el primer cambio de orden", "prepara el primer cambio de la lista",
                 "la oportunidad número 1 del inventario", "el cambio preparado, con su plan y sus pruebas")

FICHA_TEXT = {      # lo que se le muestra a la persona; `alias` es «quién la hace»
    "encore-scout": _text("El Sapo", "el reconocimiento general",
                          "mira el sistema completo por encima para saber qué hay",
                          "los archivos de tu sistema y el inventario que arma EncoreLab",
                          "el inventario con su lectura: qué partes hay y qué llama la atención"),
    "encore-extract-soul": _text("El que saca la esencia", "la esencia del sistema",
                                 "deja en pocas páginas qué hace el sistema y qué reglas no se pueden perder",
                                 "los archivos de tu sistema", "la esencia del sistema, escrita en simple"),
    "encore-archaeologist": _text("El Viejo", "el análisis del código de esa parte",
                                  "lee a fondo el código de la parte que te interesa",
                                  "la parte que nombraste y el inventario", "el análisis de esa parte, con evidencia"),
    "encore-detective": _text("El Sabueso", "las reglas del negocio de esa parte",
                              "interpreta qué reglas del negocio hay detrás de ese código", "el análisis del código",
                              "las reglas y decisiones de esa parte"),
    "encore-sereno": _text("El Sereno", "la revisión de seguridad", "revisa qué riesgos de seguridad tiene el sistema",
                           "tu sistema y el escaneo de seguridad que corre EncoreLab",
                           "un informe con los riesgos, qué tan graves son y cómo se arreglan"),
    "encore-dba": _text("El Bodeguero", "la revisión de la base de datos",
                        "revisa cómo está armada la base de datos y qué problemas tiene",
                        "lo que EncoreLab detecta de tu base de datos", "el esquema explicado y un diagnóstico"),
    "encore-refactor": _text("El que hace el inventario de calidad", "el inventario de lo que conviene ordenar",
                             "busca qué conviene ordenar en el código y en qué orden",
                             "tu sistema y las medidas de calidad que calcula EncoreLab",
                             "la lista de oportunidades, ordenada"),
    "encore-restructure": _text("El especialista en reordenar", *_FIRST_CHANGE),
    "encore-simplify": _text("El especialista en simplificar", *_FIRST_CHANGE),
    "encore-modularize": _text("El especialista en separar por módulos", *_FIRST_CHANGE),
    "encore-decouple": _text("El especialista en desacoplar", *_FIRST_CHANGE),
    "encore-standardize": _text("El especialista en unificar el estilo", *_FIRST_CHANGE),
    "encore-performance": _text("El especialista en velocidad", "la mejora de velocidad",
                                "prepara una mejora de velocidad", "el inventario y las medidas de calidad",
                                "la mejora preparada"),
    "encore-debugger": _text("El que registra la falla", "el registro de la falla",
                             "deja la falla bien descrita: qué pasa, dónde y cómo se repite",
                             "lo que cuentas de la falla y tu sistema", "el registro de la falla"),
    "encore-debugger-fix": _text("El que corrige la falla", "el arreglo de la falla",
                                 "busca la causa y prepara el arreglo", "el registro de la falla",
                                 "el arreglo preparado, con sus pruebas"),
    "encore-depth-inspection": _text("El inspector a fondo", "la inspección a fondo de esa parte",
                                     "revisa en detalle la parte que nombraste, buscando fallas",
                                     "la parte que nombraste y las medidas de calidad",
                                     "un informe de inspección de esa parte"),
    "encore-brainstorm": _text("El equipo de ideas (6 agentes)", "ordenar la idea",
                               "ordena tu idea: el problema, las alternativas y lo que queda fuera",
                               "tu idea, con tus palabras", "la idea ordenada y lista para el paso siguiente"),
    "encore-greenfield": _text("El equipo de proyecto nuevo (5 agentes)", "dejar escrito qué debe hacer",
                               "deja escrito qué debe hacer el sistema, sin llegar al código",
                               "tu idea o tus documentos", "el documento de requisitos y las especificaciones"),
    POR_DEFINIR: _text("El especialista que indique el inventario", *_FIRST_CHANGE),
}

NEED_TEXT = {       # (necesidad, agente) -> lo que cambia de su ficha cuando la etapa responde a esa necesidad
    ("probado", "encore-scout"): {
        "why": "mira qué partes del sistema tienen pruebas y cuáles no",
        "delivers": "el inventario con su lectura: qué partes están probadas y cuáles no"},
}
NEED_BRIEF = {      # necesidad -> línea que se suma al encargo de cada etapa de esa ruta
    "probado": ("La persona quiere saber qué tan probado está su sistema: di qué partes tienen pruebas y cuáles no, a "
                "partir de `.encorelab/quality.json` y de los archivos de prueba que encuentres. No escribas pruebas."),
}


# Lo que cambia de la ficha de quien hace cambios cuando el proyecto ya permite aplicarlos (`allowLegacyEdits` en
# true al armar la propuesta): ahí «prepara» y «preparado» no serían ciertos, porque el cambio que pase sus pruebas
# se aplica.
_FIRST_APPLIED = {"why": "aplica el primer cambio de la lista si pasa sus pruebas",
                  "delivers": "el cambio aplicado en tu código, con su plan y sus pruebas"}
APPLY_TEXT = {
    **{name: _FIRST_APPLIED for name in ("encore-restructure", "encore-simplify", "encore-modularize",
                                         "encore-decouple", "encore-standardize", POR_DEFINIR)},
    "encore-performance": {"why": "aplica una mejora de velocidad si pasa sus pruebas",
                           "delivers": "la mejora aplicada en tu código"},
    "encore-debugger-fix": {"why": "busca la causa y aplica el arreglo si pasa sus pruebas",
                            "delivers": "el arreglo aplicado en tu código, con sus pruebas"},
}


def ficha_text(name, need=None, applies=False) -> dict:
    """Los textos de ese agente para la persona. Algunos cambian con la necesidad a la que responde la ruta, y los de
    quien hace cambios, con el permiso para aplicarlos (`applies`)."""
    return {**FICHA_TEXT[name], **NEED_TEXT.get((need, name), {}), **(APPLY_TEXT.get(name, {}) if applies else {})}


# ------------------------------------------------------------------ clasificación de los otros 78 agentes (sección 4.6)
_WITH_ROUTE = "tiene ficha en esta versión"
_UNCLASSIFIED = "no está clasificado para la ruta a la medida"


def _group(reason, *names):
    return {name: reason for name in names}


RESERVE = {         # en reserva: todavía no tienen ruta a la medida en esta versión
    **_group("es de la ruta forge (dejar documentado): usa esa ruta",
             "encore-cartographer", "encore-writer", "encore-reviewer"),
    **_group("es del equipo que agrega funciones nuevas: por ahora usa la ruta mejora",
             "encore-requirements", "encore-clarify", "encore-plan", "encore-to-do", "encore-audit",
             "encore-code-express", "encore-coding", "encore-sync"),
    **_group("pide insumos que la entrevista todavía no recoge", "encore-design-system", "encore-visor"),
}

NOT_ELIGIBLE = {    # no pueden ser una etapa por sí solos
    **_group("es un comando del ciclo: conduce una etapa completa, no es un agente",
             "encoreauto", "encorebuild", "encorecraft", "encoredatos", "encoreforge", "encoreidea", "encorelab",
             "encoreloop", "encoreresume", "encoresereno", "encoreshift"),
    **_group("es un agente del ciclo y necesita el brief del ciclo",
             "encore-strategist", "encore-inventor", "encore-optimizer", "encore-architect", "encore-developer",
             "encore-ui-designer", "encore-ux-researcher"),
    **_group("lo conduce encore-brainstorm dentro de su etapa",
             "encore-framer", "encore-explorer", "encore-challenger", "encore-arbiter", "encore-pre-spec"),
    **_group("lo conduce encore-greenfield dentro de su etapa",
             "encore-ideator", "encore-persona-researcher", "encore-drafter", "encore-spec-sdd"),
    **_group("orquesta o apoya un ciclo de cambios completo",
             "encore-forward", "encore-forward-autonomous", "encore-forward-resume", "encore-add",
             "encore-requirements-quality", "encore-principles"),
    **_group("apoya a otro agente, o hace algo que solo decide la persona",
             "encore-debugger-graph", "encore-debugger-debate", "encore-prune"),
    **_group("la documentación visual queda fuera de esta versión",
             "encore-docs", "encore-docs-analyst", "encore-docs-mapper", "encore-docs-publisher",
             "encore-docs-storyteller"),
    **_group("dibuja para otro agente: no entrega por sí solo",
             "encore-arquitectura-3d", "encore-especialista-d3", "encore-highcharts-visualizer",
             "encore-image-prompt-json", "encore-sello-generativo"),
    **_group("es del equipo de precios: otro tema, con su propia entrada",
             "encore-pricing", "encore-pricing-advisor", "encore-pricing-estimate", "encore-pricing-product",
             "encore-pricing-profile", "encore-pricing-research", "encore-pricing-size"),
    **_group("la migración queda fuera de esta versión: usa las rutas shift o rebuild",
             "encore-curator", "encore-inspector", "encore-migrate", "encore-migration-designer",
             "encore-migration-strategist", "encore-paradigm-advisor", "encore-reconstructor",
             "encore-screen-translator"),
    **_group("es ayuda o herramienta de otro flujo", "encore-agents-help", "frontend-design", "impeccable", "encore-n8n"),
}

# ------------------------------------------------------------------ avisos del motor (sección 4.3)
N_TIPO = "te entrego {dado}, no {pedido}: en esta versión ese trabajo no entrega {pedido}"
# El mismo aviso cuando el trabajo sí entregaba cambios y la persona quitó la etapa que los hacía: la causa es otra
N_SIN_CAMBIOS = "te entrego {dado}, no cambios: quitaste la etapa que los hacía"
# El permiso para tocar el código (`allowLegacyEdits`) no se lee al aceptar: se lee al empezar la etapa que cambia
# código (`_prepare_stage`, que lo deja dicho en el encargo) y otra vez al cerrarla (`code_result`).
_WHEN_READ = "antes de que empiece la etapa que los hace"
# Los dos avisos de cambios van en lo que lee la persona: no nombran el permiso ni su archivo. Eso se lo dice el paso
# al agente (`PERMISSION_YOU`), para cuando ella pregunte.
N_CAMBIOS = ("tu código no se toca. Los cambios quedan preparados en archivos aparte y tu sistema sigue igual hasta que "
             "alguien los aplique: eso lo hace quien mantiene tu sistema. Si prefieres que los aplique un agente, hay "
             "que dar un permiso antes de empezar: pregúntame cómo.")
N_APLICA = "este proyecto ya permite que un agente cambie tu código. Los cambios se aplican solo si pasan sus pruebas."
PERMISSION_YOU = {      # aviso -> lo que el agente sabe del permiso, en el PARA TI de la propuesta
    N_CAMBIOS: ("Si pregunta cómo dar el permiso: lo da ella a mano, poniendo allowLegacyEdits en true en "
                ".encorelab/config.json antes de que empiece la etapa que hace los cambios; tú no puedes editar ese "
                "archivo. Explícaselo en simple."),
    N_APLICA: ("Si prefiere que los cambios queden solo preparados: lo cambia ella a mano, poniendo allowLegacyEdits en "
               "false en .encorelab/config.json antes de que empiece la etapa que hace los cambios; tú no puedes "
               "editar ese archivo. Explícaselo en simple."),
}


def notices_today(version) -> list[str]:
    """Los avisos de esa versión, como se le muestran hoy a la persona. Un aviso de cambios que guardó una versión
    anterior del programa nombraba el permiso y su archivo: se muestra con el texto de hoy. El archivo de ruta no se
    reescribe."""
    def today(notice):
        if "allowLegacyEdits" not in notice:
            return notice
        return N_APLICA if "ya permite" in notice else N_CAMBIOS
    return [today(notice) for notice in version.get("notices") or []]


N_MEDIR = "la mejora se mide solo si tu proyecto se puede ejecutar aquí; si no, queda declarada, sin medir"
N_IDEA = "trabajo con tu idea, no con el sistema: sus archivos no están en esta carpeta"
N_SINBASE = "no encontré una base de datos en esta carpeta, así que esa parte no entra en la ruta"
N_QUITAR = "también salió {alias}: necesita el trabajo de la etapa que quitaste"
N_TOPE = "no cabe {alias}: una ruta lleva hasta 3 etapas y 8 agentes"
PLAIN_WHY = {       # por qué conviene cada una de las seis rutas, dicho en simple: lo que se le pega a la persona
    "nuevo": "no partes de un sistema: la idea se escribe primero y de ahí se construye",
    "forge": "solo necesitas entenderlo: esta ruta lo deja documentado con evidencia y no construye nada",
    "mejora": "lo nuevo toca una parte: se estudia solo esa parte y se construye en una copia aparte",
    "evoluciona": "se queda en su tecnología: se mejora por partes y se comprueba que siga haciendo lo mismo",
    "shift": "cambia la tecnología pero no lo que hace: se comprueba contra el sistema original",
    "rebuild": ("cambia la tecnología y puede cambiar lo que hace: se reconstruye con lo que tu negocio necesita "
                "conservar"),
}
CHOICE_LINE = "La etapa 2 la hace el especialista que indique el inventario de la etapa 1. Al aceptar, aceptas eso."

# ------------------------------------------------------------------ mensajes de rechazo (secciones 2.4 y 2.6)
M_NOINIT = ("Este proyecto aún no tiene EncoreLab. Prepáralo con: encorelab init --yes --primary <claude, codex o "
            "gemini>\nSi eres un agente: no le muestres a la persona la línea «Tu ruta: …» que imprime init. Es la "
            "ruta por defecto del ciclo, no la suya.")
# `encorelab medida` y `medida status` los mira la persona: ahí va solo lo que ella escribe en su asistente
M_NOINIT_STATUS = f"Este proyecto aún no tiene EncoreLab. Escribe {SLASH_BOTH} en tu asistente y él lo prepara."
M_NOCAT = ("La ruta a la medida no está disponible aquí: este paquete no trae el catálogo de agentes. Usa una de las "
           "seis rutas. Para este proyecto te recomiendo «{ruta}»: {por_que}. Detalle: encorelab rutas {ruta}")
M_CICLO = ("el ciclo de este proyecto ya empezó (fase «{fase}»). La ruta a la medida se arma antes de empezar un ciclo "
           "o cuando el ciclo concluye. Para seguir con el ciclo: encorelab resume")
M_CICLO_DRAFT = " Quedó una ruta a medio armar que ya no aplica: quítala con encorelab medida leave --by human"
M_ROTA = ("el archivo de la ruta a la medida está dañado y no se puede leer. Para guardarlo aparte y liberar el "
          "proyecto: encorelab medida leave --by human")
M_SOLO_PERSONA = "{acto} es solo de la persona (--by human)"
M_CONFIRMA = ("esa necesidad lleva a una de las seis rutas y cierra la entrevista: confírmala con la persona y guárdala "
              "sin --deduced")
ACTO = {"accept": "aceptar la ruta", "redo": "pedir otra propuesta", "leave": "dejar la ruta",
        "mode": "cambiar cómo se recorre la ruta", "modo": "elegir cómo se recorre la ruta",
        "exito-final": "decir si quedó bien", "objetivo": "abrir una ruta a la medida"}

T = {       # id del mensaje -> (código de salida, texto). Los ids con letra son la segunda forma del mismo mensaje.
    1: (1, "todavía no hay una ruta a la medida. Se empieza con el objetivo: encorelab medida answer objetivo "
           "\"<lo que la persona quiere lograr>\""),
    2: (1, "la propuesta ya está armada. Si la persona quiere cambiar algo: encorelab medida redo --reason "
           "\"<qué no le sirve>\" --by human"),
    3: (1, "la ruta ya está aceptada y sus respuestas no se cambian. Para dejarla: encorelab medida leave --by human"),
    4: (1, "esa ruta ya {acabo}. Para armar otra: encorelab medida answer objetivo \"<lo que la persona quiere lograr>\""),
    5: (1, "no hay una entrevista abierta. Mira el paso que toca con: encorelab medida next"),
    6: (1, "falta responder la pregunta «{id}». Mírala con: encorelab medida next"),
    7: (1, "esta propuesta es igual a la versión {n}, que la persona rechazó. encorelab medida next devuelve el paso "
           "«la ruta sale igual», con lo que todavía se puede cambiar y el texto para decírselo a la persona. También "
           "puedes armar otra secuencia con: encorelab medida propose --stages <agente,agente>"),
    "7m": (1, "esa secuencia es igual a la versión {n}, que la persona rechazó. Arma otra distinta, o mira el paso que "
              "toca con: encorelab medida next"),
    8: (1, "--stages solo vale después de que la persona rechazó una propuesta"),
    9: (2, "esa secuencia no sirve:"),
    10: (1, "ya hay una propuesta esperando respuesta. La persona la acepta (accept) o pide otra (redo)"),
    11: (1, "esa ruta ya {acabo}"),
    12: (1, "todavía no hay una propuesta. Mira el paso que toca con: encorelab medida next"),
    13: (1, "la ruta ya está aceptada. Sigue con: encorelab medida next"),
    14: (1, "la ruta ya está aceptada y no se rehace. Para dejarla y armar otra: encorelab medida leave --by human"),
    15: (1, "no hay una ruta aceptada. Mira el paso que toca con: encorelab medida next"),
    16: (1, "falta que la persona acepte la propuesta: encorelab medida accept --by human"),
    17: (1, "la ruta ya terminó: no quedan etapas"),
    18: (1, "no hay una etapa en curso. Empieza la que toca con: encorelab medida start"),
    19: (1, "todavía no hay una ruta aceptada. Cómo se recorre se elige en la entrevista (pregunta «modo»)"),
    20: (1, "la ruta tiene una sola etapa: no hay otra forma de recorrerla"),
    21: (1, "no hay una ruta a la medida que dejar"),
    22: (1, "esa ruta ya terminó: no hay nada que dejar"),
    23: (1, "esa ruta ya se había dejado"),
    24: (2, "falta el motivo: encorelab medida redo --reason \"<qué no le sirve a la persona>\" --by human"),
    25: (2, "falta el handoff: encorelab medida close --handoff <archivo>"),
    26: (2, "no existe el modo '{valor}'. Los modos de la ruta son: por-etapas, seguidas"),
    27: (2, "no existe la pregunta '{id}'. Las preguntas son: {ids}"),
    28: (2, "'{valor}' no es una respuesta de «{id}». Vale: {valen}"),
    29: (1, "la pregunta «{id}» no toca ahora. La que toca es «{falta}»: encorelab medida next"),
    "29n": (1, "la pregunta «{id}» no toca ahora. Mira el paso que toca con: encorelab medida next"),
    30: (2, "falta la respuesta: encorelab medida answer {id} <valor>"),
    31: (2, "«{id}» no se deduce: la responde la persona"),
    "31c": (2, "«{id}» no se deduce en esta ruta: los cambios van a quedar preparados y sin aplicar, así que cómo va a "
               "saber que quedó bien se le pregunta a la persona. Si ella ya lo dijo con sus palabras, guárdalo sin "
               "--deduced"),
    "31t": (2, "de «tienes» solo se deduce sistema-aqui, y solo si el kernel encontró archivos de programa: lo demás lo "
               "responde la persona"),
    32: (1, "no encontré archivos de programa en esta carpeta, así que no puedo trabajar con «el sistema está en esta "
            "carpeta». Si el sistema existe, sus archivos no están aquí (valor sistema-fuera)"),
    33: (1, "con esas respuestas no queda ninguna etapa. encorelab medida next devuelve el paso «no queda ninguna "
            "etapa», con lo que se puede cambiar y el texto para decírselo a la persona."),
    34: (1, "en esta versión ese trabajo se recorre solo {modo}"),
    35: (1, "la ruta que saldría no calza con el catálogo de hoy: {razones}"),
    36: (1, "otro comando de la ruta a la medida está escribiendo y no ha terminado: vuelve a correr este en unos "
            "segundos"),
    37: (1, "falta que la persona elija cómo recorrer las etapas: encorelab medida answer modo <por-etapas o seguidas> "
            "--by human"),
}
_ENDED = {"terminada": "terminó", "abandonada": "se dejó"}

# Tabla de transiciones (sección 2.5): acción -> estado de la ruta (None es «sin ruta») -> mensaje con que se rechaza.
# Aquí van solo las celdas que dependen nada más que del estado; lo que depende de otra cosa (qué pregunta se
# responde, si hay una etapa en curso, cuántas etapas tiene la ruta) lo comprueba cada acción.
STATE_REJECT = {
    "answer": {"aceptada": 3, "en-curso": 3},
    "propose": {None: 5, "propuesta": 10, "aceptada": 3, "en-curso": 3, "terminada": 5, "abandonada": 5},
    "check": {None: 5, "terminada": 11, "abandonada": 11},         # solo sin --stages
    "accept": {None: 12, "entrevista": 12, "aceptada": 13, "en-curso": 13, "terminada": 11, "abandonada": 11},
    "redo": {None: 12, "entrevista": 12, "aceptada": 14, "en-curso": 14, "terminada": 11, "abandonada": 11},
    "start": {None: 15, "entrevista": 15, "propuesta": 16, "terminada": 17, "abandonada": 11},
    "close": {None: 18, "entrevista": 18, "propuesta": 18, "aceptada": 18, "terminada": 17, "abandonada": 11},
    "mode": {None: 19, "entrevista": 19, "propuesta": 19, "terminada": 11, "abandonada": 11},
    "leave": {None: 21, "terminada": 22, "abandonada": 23},
}


def _t(n, /, **data) -> Rejected:
    """El rechazo con el mensaje `n` de la tabla 2.6, listo para lanzar."""
    code, text = T[n]
    return Rejected(text.format(**data) if data else text, code)


def _by_state(action: str, route: dict | None) -> None:
    """Lanza el rechazo de la tabla de transiciones si esa acción no vale en el estado de la ruta."""
    status = route["status"] if route else None
    n = STATE_REJECT.get(action, {}).get(status)
    if n is not None:
        raise _t(n, acabo=_ENDED.get(status, "")) if n in (4, 11) else _t(n)


# ------------------------------------------------------------------ archivo de ruta (sección 2)
def now() -> str:
    """La hora de ahora, en ISO con zona y al segundo: la misma forma que usa el estado del proyecto."""
    from .state.machine import _now
    return _now()


def route_path(root) -> Path:
    return Path(root) / ASSISTED_REL


def _state(root) -> dict:
    """`state.json` del proyecto. No escribe. Un archivo dañado lanza `DamagedState`, como en el resto del CLI."""
    from .state.machine import StateMachine
    return StateMachine(root).state


def _tidy(name) -> str:
    """Una ruta relativa escrita de una sola forma: con `/`, sin `./` al comienzo y sin barra al final.

    La barra invertida separa carpetas solo en Windows. En Linux y macOS es parte del nombre, igual que para el resto
    del kernel (`root / nombre`): así la ruta nombra la misma carpeta donde se escriben claims y handoffs.
    """
    text = str(name)
    return posixpath.normpath(text.replace("\\", "/") if os.sep == "\\" else text)


def _out_name(root) -> str:
    """El nombre de la carpeta de salida, como se escribe en los textos y en las rutas relativas: `./salida` y
    `salida/` quedan `salida`. En Windows `docs\\salida` queda `docs/salida`; en Linux y macOS es una sola carpeta
    con ese nombre, que es la que crea y usa el resto del kernel (ver `output_dir`)."""
    return _tidy(_state(root).get("output_folder") or DEFAULT_OUTPUT)


def output_dir(root) -> Path:
    """La carpeta de salida del proyecto, leída de `state.json`: la misma carpeta que usa el resto del kernel."""
    return Path(root) / str(_state(root).get("output_folder") or DEFAULT_OUTPUT)


def readable_name(root) -> str:
    """Dónde queda la copia para leer, como se le nombra a la persona: `<salida>/ruta-a-la-medida.md`."""
    return f"{_out_name(root)}/{READABLE_NAME}"


def _read_bytes(path) -> bytes:
    """Los bytes del archivo. En Windows abrirlo falla un instante mientras otro proceso lo reemplaza: se reintenta."""
    for _ in range(READ_TRIES - 1):
        try:
            return path.read_bytes()
        except PermissionError:
            time.sleep(0.05)
    return path.read_bytes()


def load(root) -> dict | None:
    """La ruta del proyecto, o `None` si no hay archivo. Lanza `DamagedRoute` si existe y no se puede leer como ruta.

    Lee los bytes como el hook (`route_state`): UTF-8 con o sin BOM, o UTF-16. Así los dos dan por dañado lo mismo.
    """
    path = route_path(root)
    if not path.exists():
        return None
    try:
        data = json.loads(_read_bytes(path))
    except (OSError, ValueError, RecursionError) as e:
        raise DamagedRoute(f"{ASSISTED_REL} no se puede leer ({e})") from e
    if not isinstance(data, dict) or data.get("schema") != SCHEMA:
        raise DamagedRoute(f"{ASSISTED_REL} no es un archivo de ruta")
    if not isinstance(data.get("status"), str) or data["status"] not in ROUTE_STATUSES:
        raise DamagedRoute(f"{ASSISTED_REL} trae un estado que no existe")
    wrong = shape_problems(data)
    if wrong:                                       # alguien lo escribió a mano: vale lo mismo que un archivo ilegible
        raise DamagedRoute(f"{ASSISTED_REL} no tiene la forma de una ruta ({', '.join(wrong[:3])})")
    return data


# ---- la forma del archivo de ruta (2.1): se comprueba al leerlo, y el resto del módulo la da por sentada
def _is_str(x) -> bool:
    return isinstance(x, str)


def _opt_str(x) -> bool:
    return x is None or isinstance(x, str)


def _is_int(x) -> bool:
    return isinstance(x, int) and not isinstance(x, bool)


def _opt_int(x) -> bool:
    return x is None or _is_int(x)


def _is_bool(x) -> bool:
    return isinstance(x, bool)


def _strs(x) -> bool:
    return isinstance(x, list) and all(isinstance(i, str) for i in x)


def _is_dict(x) -> bool:
    return isinstance(x, dict)


def _one_of(*values):
    return lambda x: isinstance(x, (str, type(None))) and x in values


def _map_of(check):
    return lambda x: isinstance(x, dict) and all(isinstance(k, str) and check(v) for k, v in x.items())


_LIST_ANSWERS = ("limites", "extras", "excluir")                # las respuestas que guardan una lista
_SHAPE_ANSWER = {"id": _is_str, "source": _is_str, "from": _opt_str, "by": _is_str,
                 "signed": lambda x: x is None or isinstance(x, dict), "at": _is_str}
_SHAPE_DETECTED = {"at": _is_str, "code_files": _is_int, "database": _is_bool, "engines": _strs, "tables": _is_int,
                   "schema_files": _is_int}
_SHAPE_FOLLOWUP = {"round": _is_int, "topic": _is_str, "question": _is_str, "value": _is_str, "source": _is_str,
                   "at": _is_str}
_SHAPE_INPUTS = {"stages": _strs, "kind": _opt_str, "objective": _is_str, "scope": _opt_str, "part": _opt_str,
                 "limits": _strs, "untouched": _opt_str, "mode": _opt_str}
_SHAPE_VERSION = {"n": _is_int, "status": _one_of("propuesta", "rechazada", "aceptada"), "origin": _is_str,
                  "outcome": _is_str, "rule": _is_str, "stages": _strs, "notices": _strs, "summary": _is_str,
                  "proposed_at": _is_str, "reason": _opt_str, "decided_at": _opt_str, "accepted_by": _opt_str,
                  "accepted_via": _opt_str, "rejected_by": _opt_str, "rejected_via": _opt_str}
_SHAPE_STAGE = {"n": _is_int, "agent": _opt_str, "alias": _is_str, "why": _is_str, "receives": _strs,
                "delivers": _strs, "receives_text": _is_str, "delivers_text": _is_str,
                "kind": _one_of("informe", "plan", "cambios"), "prep": _strs, "brief": _is_str,
                "status": _one_of("pendiente", "en-curso", "hecha"), "started_at": _opt_str, "finished_at": _opt_str,
                "resumed_at": _opt_str, "prep_done": _strs, "scans": _map_of(_opt_str), "units": _strs,
                "handoff": _opt_str, "summary": _opt_str, "result": _one_of(None, "aplicado", "preparado")}
_SHAPE_BEFORE = {"forward": _is_bool, "files": _map_of(_opt_str)}
_SHAPE_WAS = {"existed": _is_bool}                  # lo que había antes de que la ruta lo cambiara; `value` es libre
_SHAPE_SEED = {"agent": _is_str, "key": _is_str, **_SHAPE_WAS}
_SHAPE_PROGRESS = {"agent": _is_str, **_SHAPE_WAS,              # el avance que `resume.json` guardaba de un agente
                   "value": lambda x: x is None or isinstance(x, dict)}
_SHAPE_STOPPED = {"at": _is_str, "status": _is_str, "handoff": _opt_str, "why": _opt_str}
# `why_full` (opcional, desde la vuelta 6b): el motivo entero, cuando no cupo en `why`
_SHAPE_CHOICE = {"from": _strs, "decided_at_close_of": _is_int}
_SHAPE_DECIDED = {"opportunity": _is_str, "verb": _is_str, "at": _is_str}
_SHAPE_CARD = {"summary": _opt_str, "result": _opt_str, "artifacts": _strs, "risks": _strs, "open_questions": _strs,
               "decisions": _strs, "decisions_file": _opt_str, "prepared": _strs, "notes": _strs}
# La tarjeta puede traer menos: se mira lo que trae. `decisions_file` y `prepared` los anotan las tarjetas desde la
# quinta corrección.
_SHAPE_SUCCESS = {"criterion": _opt_str, "met": _one_of(None, "si", "en-parte", "no"), "confirmed_by": _opt_str,
                  "confirmed_via": _opt_str, "at": _opt_str}
_SHAPE_ROOT = {"type": _is_str, "n": _is_int, "created_at": _is_str, "updated_at": _is_str, "round": _is_int,
               "outcome": _one_of(None, "ruta", "ruta-con-aviso", "recomendacion", "sin-ruta"),
               "accepted": _opt_int, "mode": _one_of(*ROUTE_MODES), "facts_at": _opt_str, "finished_at": _opt_str}


def _misfits(where, data, shape, optional=False) -> list[str]:
    """Los campos de `shape` que a ese objeto le faltan o trae con otro tipo, con su nombre completo."""
    if not isinstance(data, dict):
        return [where]
    return [f"{where}.{key}" if where else key for key, fits in shape.items()
            if (key not in data and not optional) or (key in data and not fits(data[key]))]


def _answer_misfits(where, answer) -> list[str]:
    wrong = _misfits(where, answer, _SHAPE_ANSWER)
    if isinstance(answer, dict) and answer.get("id") in _LIST_ANSWERS and not _strs(answer.get("value")):
        wrong.append(f"{where}.value")
    elif isinstance(answer, dict) and answer.get("id") not in _LIST_ANSWERS and not _is_str(answer.get("value")):
        wrong.append(f"{where}.value")
    return wrong


def _stage_misfits(where, stage) -> list[str]:
    wrong = _misfits(where, stage, _SHAPE_STAGE)
    if not isinstance(stage, dict):
        return wrong
    wrong += _misfits(f"{where}.before", stage.get("before"), _SHAPE_BEFORE)
    if "tree" in (stage.get("before") if isinstance(stage.get("before"), dict) else {}) \
            and not _is_str(stage["before"]["tree"]):
        wrong.append(f"{where}.before.tree")        # la firma del árbol solo la traen las etapas que cambian código
    if "seeds" in (stage.get("before") if isinstance(stage.get("before"), dict) else {}):
        seeds = stage["before"]["seeds"]            # lo sembrado solo lo traen las etapas cuya ficha siembra algo
        if not isinstance(seeds, list):
            wrong.append(f"{where}.before.seeds")
        for i, row in enumerate(seeds if isinstance(seeds, list) else []):
            wrong += _misfits(f"{where}.before.seeds[{i}]", row, _SHAPE_SEED)
    if "progress" in (stage.get("before") if isinstance(stage.get("before"), dict) else {}):
        rows = stage["before"]["progress"]          # el avance anterior solo lo traen las etapas que ya empezaron
        if not isinstance(rows, list):
            wrong.append(f"{where}.before.progress")
        for i, row in enumerate(rows if isinstance(rows, list) else []):
            wrong += _misfits(f"{where}.before.progress[{i}]", row, _SHAPE_PROGRESS)
    if stage.get("stopped") is not None:
        wrong += _misfits(f"{where}.stopped", stage["stopped"], _SHAPE_STOPPED)
    if stage.get("card") is not None:
        wrong += _misfits(f"{where}.card", stage["card"], _SHAPE_CARD, optional=True)
    if "choice" in stage or stage.get("agent") is None:          # la etapa por definir trae de dónde se elige
        choice = stage.get("choice")
        wrong += _misfits(f"{where}.choice", choice, _SHAPE_CHOICE)
        if isinstance(choice, dict) and choice.get("decided") is not None:
            wrong += _misfits(f"{where}.choice.decided", choice["decided"], _SHAPE_DECIDED)
    return wrong


def shape_problems(route) -> list[str]:
    """Los campos de 2.1 que a ese archivo de ruta le faltan o trae con otra forma. Lista vacía: se puede recorrer.

    Mira cada clave y cada tipo que el resto del módulo da por sentado; lo que el archivo trae de más no molesta.
    """
    from . import routes
    if not isinstance(route, dict):
        return ["(raíz)"]
    wrong = _misfits("", route, _SHAPE_ROOT)
    wrong += _misfits("catalog", route.get("catalog"), {"kernel": _is_str, "agents": _is_int})
    wrong += _misfits("detected", route.get("detected"), _SHAPE_DETECTED)
    wrong += _misfits("success", route.get("success"), _SHAPE_SUCCESS)
    interview = route.get("interview")
    lists = {"answers": [], "skipped": [], "followups": []}
    if not isinstance(interview, dict) or "base" not in interview:
        wrong.append("interview")
    for key in lists:
        if isinstance(interview, dict) and isinstance(interview.get(key), list):
            lists[key] = interview[key]
        elif isinstance(interview, dict):
            wrong.append(f"interview.{key}")
    for i, answer in enumerate(lists["answers"]):
        wrong += _answer_misfits(f"interview.answers[{i}]", answer)
    for i, skipped in enumerate(lists["skipped"]):
        wrong += _misfits(f"interview.skipped[{i}]", skipped, {"id": _is_str, "why": _is_str})
    for i, followup in enumerate(lists["followups"]):
        wrong += _misfits(f"interview.followups[{i}]", followup, _SHAPE_FOLLOWUP)
    base = interview.get("base") if isinstance(interview, dict) else None
    if base is not None:
        wrong += _misfits("interview.base", base, {"round": _is_int, "answers": _is_dict})
        saved = base.get("answers") if isinstance(base, dict) and isinstance(base.get("answers"), dict) else {}
        for key, answer in saved.items():
            if answer is not None:
                wrong += _answer_misfits(f"interview.base.answers.{key}", answer)
    for key in ("versions", "stages", "events"):
        if not isinstance(route.get(key), list):
            wrong.append(key)
    for i, version in enumerate(route.get("versions") if isinstance(route.get("versions"), list) else []):
        wrong += _misfits(f"versions[{i}]", version, _SHAPE_VERSION)
        if isinstance(version, dict):
            wrong += _misfits(f"versions[{i}].inputs", version.get("inputs"), _SHAPE_INPUTS)
            if "terms" in version and not _strs(version["terms"]):      # solo lo traen las versiones de hoy
                wrong.append(f"versions[{i}].terms")
    for i, stage in enumerate(route.get("stages") if isinstance(route.get("stages"), list) else []):
        wrong += _stage_misfits(f"stages[{i}]", stage)
    for i, event in enumerate(route.get("events") if isinstance(route.get("events"), list) else []):
        wrong += _misfits(f"events[{i}]", event, {"at": _is_str, "type": _is_str})
    if "before" in route:                           # solo lo traen las rutas aceptadas que cambiaron `setup.json`
        if not isinstance(route["before"], dict):
            wrong.append("before")
        elif "objective_hint" in route["before"]:
            wrong += _misfits("before.objective_hint", route["before"]["objective_hint"], _SHAPE_WAS)
    recommendation, no_route = route.get("recommendation"), route.get("no_route")
    if recommendation is not None or route.get("outcome") == "recomendacion" or "recommendation" not in route:
        wrong += _misfits("recommendation", recommendation,
                          {"route": _one_of(*routes.ORDER), "why": _is_str, "command": _is_str})
    if no_route is not None or route.get("outcome") == "sin-ruta" or "no_route" not in route:
        wrong += _misfits("no_route", no_route, {"why": _is_str, "text": _is_str})
    if route.get("status") == "propuesta" and isinstance(route.get("versions"), list) and not any(
            isinstance(v, dict) and v.get("status") == "propuesta" for v in route["versions"]):
        wrong.append("versions")                    # dice que hay una propuesta esperando, y no trae ninguna
    status, outcome = route.get("status"), route.get("outcome")
    walked = isinstance(status, str) and (status in ROUTE_BLOCKING or (
        status == "terminada" and isinstance(outcome, str) and outcome in ("ruta", "ruta-con-aviso")))
    if walked and route.get("stages") == []:
        wrong.append("stages")                      # dice que se recorre, o que se recorrió, y no trae ninguna etapa
    elif isinstance(status, str) and status in ROUTE_BLOCKING and isinstance(route.get("stages"), list) and not any(
            isinstance(s, dict) and s.get("status") in ("en-curso", "pendiente") for s in route["stages"]):
        wrong.append("stages")                      # dice que se recorre, y no le queda etapa en curso ni pendiente
    return wrong


def save(root, route) -> None:
    """Escribe la ruta completa, o no la toca, y rehace la copia para leer si ya hay alguna propuesta."""
    from .decisions import _atomic_write
    route["updated_at"] = now()
    _atomic_write(route_path(root), json.dumps(route, indent=2, ensure_ascii=False) + "\n")
    if route.get("versions"):
        with contextlib.suppress(OSError):       # la copia es solo para la persona: si falla, la ruta ya quedó escrita
            _atomic_write(output_dir(root) / READABLE_NAME,
                          render_readable(route, str(_state(root).get("project") or ""), root))


def _archived(root) -> int:
    """El mayor número que ya tiene una ruta archivada (0 si no hay ninguna)."""
    folder = Path(root) / ARCHIVE_REL
    if not folder.is_dir():
        return 0
    nums = [int(m.group(1)) for m in (re.match(r"(\d+)\.", p.name) for p in folder.iterdir()) if m]
    return max(nums, default=0)


def _move_aside(root, suffix) -> Path | None:
    """Mueve el archivo de ruta a `.encorelab/assisted/NN<suffix>`, con el siguiente número libre. Sin archivo: `None`."""
    path = route_path(root)
    if not path.exists():
        return None
    folder = Path(root) / ARCHIVE_REL
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / f"{_archived(root) + 1:02d}{suffix}"
    os.replace(path, target)
    return target


def archive(root) -> Path | None:
    """Mueve el archivo de ruta a `.encorelab/assisted/NN.json` (`NN.roto.json` si está dañado). Sin archivo: `None`."""
    try:
        load(root)
        suffix = ".json"
    except DamagedRoute:
        suffix = ".roto.json"
    return _move_aside(root, suffix)


def new_route(root, agents_root) -> dict:
    """Archiva la ruta anterior, si existe, y devuelve una nueva en `entrevista`. No la guarda."""
    archive(root)
    at = now()
    return {
        "schema": SCHEMA, "type": TYPE, "n": _archived(root) + 1, "status": "entrevista", "outcome": None,
        "created_at": at, "updated_at": at,
        "catalog": {"kernel": __version__, "agents": len(registry_names(agents_root))},
        "detected": detect(root), "round": 1,
        "interview": {"answers": [], "skipped": [], "followups": [], "base": None},
        "versions": [], "accepted": None, "mode": "por-etapas", "stages": [],
        "success": {"criterion": None, "met": None, "confirmed_by": None, "confirmed_via": None, "at": None},
        "recommendation": None, "no_route": None, "facts_at": None, "finished_at": None,
        "events": [{"at": at, "type": "created"}],
    }


def add_event(route, type, /, **data) -> None:
    """Agrega un evento a la historia. Los dos primeros van por posición: un evento puede llevar el dato `route`."""
    route["events"].append({"at": now(), "type": type, **data})


@contextlib.contextmanager
def _route_lock(root, wait=None):
    """Una sola acción a la vez lee, cambia y escribe la ruta: el mismo patrón de `decisions._locked`.

    El candado es un archivo creado en exclusiva. Quien lo encuentra espera su turno hasta `wait` segundos (sin decirlo,
    `LOCK_WAIT`); si lleva más de `LOCK_STALE` segundos es de un proceso que murió, y se retira. Nunca crea
    `.encorelab/`: en una carpeta sin preparar avisa.
    """
    lock = Path(root) / LOCK_REL
    deadline = time.monotonic() + (LOCK_WAIT if wait is None else wait)
    while True:
        try:
            fd = os.open(str(lock), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            break
        except FileExistsError:
            pass
        except FileNotFoundError:                       # no existe `.encorelab/`: el proyecto no está preparado
            raise Rejected(M_NOINIT, 1, {"initialized": False}) from None
        except PermissionError:                         # en Windows, mientras otro proceso lo está borrando
            if not lock.exists() and not os.access(str(lock.parent), os.W_OK):
                # no hay candado y la carpeta no deja escribir: esperar no lo arregla
                raise Rejected(f"no puedo escribir en {lock.parent}: sin permiso. Revisa de quién es esa carpeta y "
                               "repite el comando", 1) from None
        try:
            if time.time() - lock.stat().st_mtime > LOCK_STALE:
                lock.unlink()
                continue
        except OSError:
            pass                                        # desapareció entre medio: se intenta de nuevo
        if time.monotonic() >= deadline:
            raise _t(36)
        time.sleep(0.01 + 0.04 * random.random())
    try:
        with contextlib.suppress(OSError):
            os.write(fd, f"{os.getpid()} {now()}\n".encode("utf-8"))
        os.close(fd)
        yield
    finally:
        with contextlib.suppress(OSError):
            lock.unlink()


# ------------------------------------------------------------------ catálogo de agentes (secciones 4.5 a 4.7)
def registry_names(agents_root) -> set[str]:
    """Los nombres de agente que trae este paquete. Carpeta vacía o ausente: conjunto vacío."""
    from .agents.registry import Registry
    try:
        return set(Registry(agents_root).agents)
    except OSError:
        return set()


def classify(name) -> tuple[str, str]:
    """`(grupo, motivo)` del agente, con su nombre de hoy: `con-ruta`, `reserva`, `no-elegible` o `desconocido`."""
    from .agents.registry import current_name
    cur = current_name(name)
    if cur in FICHAS:
        return "con-ruta", _WITH_ROUTE
    if cur in RESERVE:
        return "reserva", RESERVE[cur]
    if cur in NOT_ELIGIBLE:
        return "no-elegible", NOT_ELIGIBLE[cur]
    return "desconocido", _UNCLASSIFIED


def unclassified(agents_root) -> list[str]:
    """Agentes del registro que nadie clasificó. Con el catálogo de hoy tiene que dar `[]`."""
    return sorted(n for n in registry_names(agents_root) if classify(n)[0] == "desconocido")


_CHOICE_FICHA = {"requires": _CHOICE_REQUIRES, "starts_from": ("sistema",), "includes": (), "delivers_kind": ("cambios",),
                 "weight": 1}
_PART_AGENTS = ("encore-archaeologist", "encore-detective", "encore-depth-inspection")     # su encargo lleva {parte}


def _ficha(name) -> dict | None:
    """La ficha del agente; la de la etapa por definir es la que comparten los seis candidatos."""
    return _CHOICE_FICHA if name == POR_DEFINIR else FICHAS.get(name)


def weight_of(stages) -> int:
    """Cuánto pesa la secuencia en el tope de 8 agentes: cada etapa, más los agentes que ella misma encadena."""
    return sum((_ficha(n) or {"weight": 1})["weight"] for n in stages)


def check_stages(stages, agents_root, has_system=True, database=True, manual=False, part=None):
    """Revisa una secuencia de nombres. Devuelve `(secuencia con los nombres de hoy, razones)`; sin razones, vale."""
    from .agents.registry import current_name
    names = [n if n == POR_DEFINIR else current_name(n) for n in stages]
    if not names:
        return names, ["falta la secuencia: --stages <agente,agente>"]
    reasons: list[str] = []
    known = registry_names(agents_root)
    good: list[str] = []            # las que pasan la revisión del catálogo: de ahí en adelante se mira la secuencia
    for name in dict.fromkeys(names):
        if name == POR_DEFINIR:
            if manual:
                reasons.append("por-definir no se pide a mano: lo fija el kernel al cerrar encore-refactor")
            else:
                good.append(name)
            continue
        group, why = classify(name)
        if name not in known:
            reasons.append(f"{name} ya no viene en este catálogo de EncoreLab" if group != "desconocido"
                           else f"no existe el agente {name}")
        elif group == "reserva":
            reasons.append(f"{name} todavía no tiene ruta en esta versión: {why}")
        elif group == "no-elegible":
            reasons.append(f"{name} no puede ser una etapa por sí solo: {why}")
        elif group == "desconocido":
            reasons.append(f"{name} {why}")
        else:
            good.append(name)
    for name in dict.fromkeys(names):
        if names.count(name) > 1:
            reasons.append(f"{name} aparece dos veces")
    for name in dict.fromkeys(names):
        for other in names:
            if other != name and name in (_ficha(other) or {}).get("includes", ()):
                reasons.append(f"{name} ya va dentro de la etapa de {other}")
    for name in good:
        before = names[:names.index(name)]
        for group in _ficha(name)["requires"]:
            if not any(g in before for g in group):
                reasons.append(f"{name} necesita que antes vaya {' o '.join(group)}")
    for name in good:
        if not has_system and "idea" not in _ficha(name)["starts_from"]:
            reasons.append(f"{name} necesita un sistema en esta carpeta")
    for name in good:
        if has_system and "sistema" not in _ficha(name)["starts_from"]:
            reasons.append(f"{name} parte de una idea, no de un sistema que ya existe")
    if "encore-dba" in good and not database:
        reasons.append("encore-dba necesita una base de datos y no encontré ninguna en esta carpeta")
    if manual and not part:
        for name in good:
            if name in _PART_AGENTS:
                reasons.append(f"{name} trabaja sobre una parte: primero guarda cuál, con lo que dijo la persona: "
                               "encorelab medida answer alcance parte --deduced y encorelab medida answer "
                               "alcance-parte \"<la parte>\" --deduced")
    if len(names) > MAX_STAGES:
        reasons.append(f"son {len(names)} etapas y una ruta lleva hasta {MAX_STAGES}")
    if weight_of(names) > MAX_WEIGHT:
        reasons.append(f"son {weight_of(names)} agentes en total y el tope es {MAX_WEIGHT}")
    return names, reasons


# ------------------------------------------------------------------ motor (secciones 4.2 y 4.3)
def _result(outcome=None, stages=(), optional=(), kind=None, notices=(), recommend=None, why=None, rule=None) -> dict:
    return {"outcome": outcome, "stages": list(stages), "optional": list(optional), "kind": kind,
            "notices": list(notices), "recommend": recommend, "why": why, "rule": rule}


def _order_key(name) -> float:
    """Posición en `ORDER18`; la etapa por definir va justo después del inventario de calidad."""
    if name == POR_DEFINIR:
        return ORDER18.index("encore-refactor") + 0.5
    return ORDER18.index(name) if name in ORDER18 else len(ORDER18)


def build_route(inputs: dict) -> dict:
    """De las respuestas a una de cuatro salidas. Función pura: no lee el disco y con lo mismo responde lo mismo."""
    from . import routes
    need = inputs.get("need")
    # Paso 1: lo que se resuelve antes de armar etapas.
    if inputs.get("copy") == "esperar":
        return _result("sin-ruta", why="faltan-archivos", rule="P1")
    if need is None or need == "otra-cosa" or (need == "renovar" and not inputs.get("renew_final")):
        return _result(rule="P2")
    if need == "renovar":
        route, why = routes.recommend(True, inputs.get("renew_final"), bool(inputs.get("renew_same")))
        return _result("recomendacion", recommend=route, why=why, rule="R17")
    if need in RECOMMEND:
        route, why = routes.recommend(*RECOMMEND[need])
        return _result("recomendacion", recommend=route, why=why,
                       rule={"documentar": "R16", "construir": "R18", "agregar": "R19"}[need])
    if need not in NEEDS:                           # `ninguna`, o un valor que nadie conoce: nada calza
        return _result("sin-ruta", why="sin-ficha", rule="P3")
    spec = NEEDS[need]
    if spec["system"] and not inputs.get("has_system"):
        return _result("sin-ruta", why="faltan-archivos", rule="P4")
    if need == "base-de-datos" and not inputs.get("database"):
        return _result("sin-ruta", why="sin-base", rule="P5")

    # Paso 2: qué tipo de resultado se entrega.
    notices: list[str] = []
    asked = inputs.get("kind")
    kind = asked if asked in spec["kinds"] else spec["default"]
    if asked not in spec["kinds"] and asked not in (None, "recomienda"):
        notices.append(N_TIPO.format(dado=KIND_NAME[kind], pedido=KIND_NAME.get(asked, asked)))

    # Paso 3: la regla de la necesidad.
    part = inputs.get("scope") == "parte"
    changes_notice = N_APLICA if inputs.get("edits_allowed") else N_CAMBIOS
    optional: list[str] = []
    if need == "seguridad":
        rule, stages = "R1", ["encore-sereno"]
    elif need == "base-de-datos":
        rule, stages = "R3", ["encore-dba"]
    elif need == "entender" and not part:
        rule, stages, optional = "R5", ["encore-scout", "encore-extract-soul"], ["encore-scout"]
    elif need == "entender":
        rule, stages = "R6", ["encore-scout", "encore-archaeologist", "encore-detective"]
    elif need == "ordenar" and kind != "cambios":
        rule, stages = "R7", ["encore-refactor"]
    elif need == "ordenar":
        rule, stages = "R8", ["encore-refactor", POR_DEFINIR]
        notices.append(changes_notice)
    elif need == "rapido":
        rule, stages = "R9", ["encore-refactor", "encore-performance"]
        notices += [changes_notice, N_MEDIR]
    elif need == "arreglar" and kind != "cambios":
        rule, stages = "R10", ["encore-debugger"]
    elif need == "arreglar":
        rule, stages = "R11", ["encore-debugger", "encore-debugger-fix"]
        notices.append(changes_notice)
    elif need == "probado" and not part:
        rule, stages = "R12", ["encore-scout"]
    elif need == "probado":
        rule, stages = "R13", ["encore-scout", "encore-depth-inspection"]
    elif need == "ordenar-idea":
        rule, stages = "R14", ["encore-brainstorm"]
        if inputs.get("tienes") in ("sistema-fuera", "no-se"):
            notices.append(N_IDEA)
    else:
        rule, stages = "R15", ["encore-greenfield"]

    # Paso 4: lo que la persona pidió sumar.
    extra: list[str] = []
    for label in inputs.get("extras") or []:
        entry = next((e for e in ADDABLE.get(need, ()) if e[0] == label), None)
        if entry is None or label == _SCOPE_LABEL:
            continue
        agent = entry[2]
        if agent == "encore-dba" and not inputs.get("database"):
            if N_SINBASE not in notices:
                notices.append(N_SINBASE)
        elif agent not in stages:
            stages.append(agent)
            extra.append(agent)

    # Paso 5: límites y exclusiones.
    if "corta" in (inputs.get("limits") or []):
        stages = [s for s in stages if s not in optional]
        optional = []
    exclude = inputs.get("exclude") or []
    stages = [s for s in stages if s not in exclude]
    while True:                                     # lo que necesita el trabajo de una etapa que ya no está
        orphan = next((s for i, s in enumerate(stages)
                       if any(not any(g in stages[:i] for g in group) for group in _ficha(s)["requires"])), None)
        if orphan is None:
            break
        stages.remove(orphan)
        notices.append(N_QUITAR.format(alias=FICHA_TEXT[orphan]["alias"]))
    stages = sorted(dict.fromkeys(stages), key=_order_key)
    while len(stages) > MAX_STAGES or weight_of(stages) > MAX_WEIGHT:
        last = next((s for s in reversed(stages) if s in extra), None)
        if last is None:
            break
        stages.remove(last)
        notices.append(N_TOPE.format(alias=FICHA_TEXT[last]["alias"]))
    if not stages:
        return _result("sin-ruta", kind=kind, notices=notices, why="sin-etapas", rule=rule)
    if kind == "cambios" and not any("cambios" in _ficha(s)["delivers_kind"] for s in stages):
        # salió la única etapa que entregaba cambios: el tipo baja al que sí entregan las que quedan, y se avisa
        kind = _ficha(stages[-1])["delivers_kind"][0]
        notices = [n for n in notices if n not in (N_CAMBIOS, N_APLICA, N_MEDIR)]
        notices.append(N_SIN_CAMBIOS.format(dado=KIND_NAME[kind]))
    if any(s in extra for s in stages):
        rule += "+"
    # Paso 6.
    return _result("ruta-con-aviso" if notices else "ruta", stages, [s for s in optional if s in stages], kind,
                   notices, rule=rule)


def manual_kind(names) -> str:
    """Tipo de resultado de una secuencia pedida a mano: `cambios` si alguna etapa cambia código."""
    fichas = [_ficha(n) for n in names if _ficha(n)]
    if any("cambios" in f["delivers_kind"] for f in fichas):
        return "cambios"
    return fichas[-1]["delivers_kind"][0] if fichas else "informe"


def manual_notices(route, names, edits_allowed) -> list[str]:
    """Los avisos de una secuencia pedida a mano, con los mismos textos del motor."""
    notices = []
    if any("cambios" in (_ficha(n) or {}).get("delivers_kind", ()) for n in names):
        notices.append(N_APLICA if edits_allowed else N_CAMBIOS)
    if "encore-performance" in names:
        notices.append(N_MEDIR)
    if "encore-brainstorm" in names and value_of(route, "tienes") in ("sistema-fuera", "no-se"):
        notices.append(N_IDEA)
    return notices


def _version(route, n=None) -> dict | None:
    """La versión número `n`; sin número, la última."""
    versions = route.get("versions") or []
    if n is None:
        return versions[-1] if versions else None
    return next((v for v in versions if v.get("n") == n), None)


def _fill(text: str, out: str) -> str:
    return text.replace("{out}", out)


def _fill_path(text: str, out: str) -> str:
    """Como `_fill`, para una ruta o un patrón de entrega: queda escrita como la deja `_artifacts`."""
    return _tidy(_fill(text, out))


def _build_stage(route, n, name, kind, before, out=DEFAULT_OUTPUT, extra_prep=()) -> dict:
    """La etapa `n` para ese agente (o por definir), con la forma de 2.1. `before` son las etapas anteriores."""
    text = ficha_text(name, value_of(route, "necesitas"))
    stage = {"n": n, "agent": None if name == POR_DEFINIR else name, "alias": text["alias"], "why": text["why"],
             "receives": [], "delivers": [], "receives_text": text["receives"], "delivers_text": text["delivers"],
             "kind": "cambios", "prep": [], "brief": "", "status": "pendiente", "started_at": None,
             "finished_at": None, "resumed_at": None, "prep_done": [], "scans": {},
             "before": {"forward": False, "files": {}}, "units": [], "handoff": None, "summary": None,
             "stopped": None, "result": None, "card": None}
    if name == POR_DEFINIR:
        inventory = next((s["n"] for s in reversed(before) if s.get("agent") == "encore-refactor"), max(n - 1, 1))
        stage["choice"] = {"from": list(CHOICE_FROM), "decided_at_close_of": inventory, "decided": None}
        return stage
    ficha = FICHAS[name]
    stage["kind"] = kind if kind in ficha["delivers_kind"] else ficha["delivers_kind"][0]
    stage["prep"] = list(dict.fromkeys([*ficha["prep"], *extra_prep]))
    stage["delivers"] = [_fill_path(data, out) for what, data in ficha["closes_with"]
                         if what in ("file", "changed", "glob")]
    receives = [_fill_path(f, out) for step in stage["prep"] for f in PREP_FILES.get(step, ())]
    for group in ficha["requires"]:
        prior = next((s for s in reversed(before) if s.get("agent") in group), None)
        receives += prior["delivers"] if prior else []
    stage["receives"] = list(dict.fromkeys(receives))
    stage["brief"] = (_fill(ficha["brief"], out)
                      .replace("{objetivo}", str(value_of(route, "objetivo") or ""))
                      .replace("{parte}", str(value_of(route, "alcance-parte") or "todo el sistema")))
    return stage


def materialize(route, names, out=DEFAULT_OUTPUT) -> list[dict]:
    """Convierte los nombres de una versión en etapas, con sus textos ya resueltos. `out` es la carpeta de salida."""
    version = _version(route, route.get("accepted")) or _version(route)
    kind = ((version or {}).get("inputs") or {}).get("kind")
    need = value_of(route, "necesitas")
    stages: list[dict] = []
    for n, name in enumerate(names, 1):
        extra_prep = NEEDS[need]["prep"] if n == 1 and need in NEEDS else ()
        stages.append(_build_stage(route, n, name, kind, stages, out, extra_prep))
    return stages


def fingerprint(route, names, kind) -> dict:
    """La huella de una propuesta: lo que la persona ve y recibe de ella, no solo sus agentes."""
    return {"stages": list(names),
            "kind": kind,
            "objective": normalize(value_of(route, "objetivo") or ""),
            "scope": value_of(route, "alcance"),
            "part": normalize(value_of(route, "alcance-parte") or "") or None,
            "limits": sorted(x for x in (value_of(route, "limites") or []) if x != "nada"),
            "untouched": normalize(value_of(route, "no-tocar-cuales") or "") or None,
            "mode": value_of(route, "modo")}


def fingerprint_now(route) -> dict:
    """La huella de lo que el motor armaría ahora mismo."""
    res = preview(route)
    return fingerprint(route, res["stages"], res["kind"])


def reads_as(fp) -> dict:
    """Lo que la persona distingue de una propuesta con esa huella: dos huellas que dan lo mismo aquí se leen igual.

    El tipo de resultado no entra: cuando cambia lo que se hace, ya cambió las etapas (informe y plan de «ordenar» son
    la misma etapa). La parte solo cuenta con alcance «parte», lo que no se toca solo con ese límite marcado, y cómo
    se recorre solo si hay más de una etapa. Es lo mismo que escribe `render_proposal`.
    """
    stages, limits = list(fp.get("stages") or []), sorted(fp.get("limits") or [])
    return {"stages": stages, "objective": fp.get("objective"), "scope": fp.get("scope"),
            "part": fp.get("part") if fp.get("scope") == "parte" else None, "limits": limits,
            "untouched": fp.get("untouched") if "no-tocar" in limits else None,
            "mode": fp.get("mode") if len(stages) >= 2 else None}


def same_as_rejected(route, fp) -> int | None:
    """El número de la versión rechazada que la persona leería igual que esa huella, o `None`."""
    mine = reads_as(fp)
    for v in route.get("versions") or []:
        if v.get("status") != "rechazada":
            continue
        old = reads_as(v.get("inputs") or {})
        if any(old[k] != mine[k] for k in mine if k != "mode"):
            continue
        if old["mode"] is None or mine["mode"] is None or old["mode"] == mine["mode"]:
            return v.get("n")
    return None


# ------------------------------------------------------------------ entrevista: lo que hay y lo que se sabe (sección 3)
def detect(root) -> dict:
    """Lo que hay en la carpeta, sin escribir nada. Cada lectura va por separado: si una falla, vale como «no hay»."""
    from . import db
    from .facts.scanner import build_facts
    root = Path(root)
    inputs_db = output_dir(root) / "inputs" / "db"
    code_files, engines, tables, schemas, given = 0, [], 0, 0, False
    try:
        code_files = int(build_facts(root, read_imports=False)["totals"]["code_files"])
    except (OSError, ValueError):
        pass
    try:
        extra = [p for p in inputs_db.rglob("*")] if inputs_db.is_dir() else []
        engines = sorted(db.detect_engines(root, extra)["engines"])
    except (OSError, ValueError):
        pass
    try:
        files = db.schema_files(root, [inputs_db])
        tables = sum(len(db.parse_ddl(db._text(p), p.name)["tables"]) for p in files)
        given = any(inputs_db in p.parents for p in files)          # hay un esquema en inputs/db
        schemas = len(files)
    except (OSError, ValueError):
        pass
    return {"at": now(), "code_files": code_files, "database": bool(engines) or tables > 0 or given,
            "engines": engines, "tables": tables, "schema_files": schemas}


def normalize(text) -> str:
    """Minúsculas, sin tildes y con espacios simples: para comparar lo que escribe una persona."""
    plain = unicodedata.normalize("NFD", str(text or "").lower())
    return " ".join("".join(c for c in plain if unicodedata.category(c) != "Mn").split())


def _says(plain, word) -> bool:
    """Ese texto, ya normalizado, trae la palabra o la frase de `NEED_WORDS`: completa, o como comienzo si lleva `*`."""
    whole = not word.endswith("*")
    return re.search(r"\b" + re.escape(word.rstrip("*")) + (r"\b" if whole else ""), plain) is not None


def deduce_need(text, has_system, database) -> str | None:
    """La necesidad, si las palabras del objetivo aciertan una sola familia. En cualquier otro caso, `None`."""
    plain = normalize(text)
    hits = [need for need, words in NEED_WORDS[bool(has_system)].items() if any(_says(plain, word) for word in words)]
    if len(hits) != 1 or (hits[0] == "base-de-datos" and not database):
        return None
    return hits[0]


def answer_of(route, qid) -> dict | None:
    return next((a for a in route["interview"]["answers"] if a.get("id") == qid), None)


def value_of(route, qid, default=None):
    found = answer_of(route, qid)
    return default if found is None else found.get("value")


def _put(route, qid, value, source="persona", origin=None, by="persona", signed=None) -> dict:
    """Guarda la respuesta de ese id; si ya había una, la reemplaza en su lugar."""
    entry = {"id": qid, "value": value, "source": source, "from": origin, "by": by, "signed": signed, "at": now()}
    answers = route["interview"]["answers"]
    for i, old in enumerate(answers):
        if old.get("id") == qid:
            answers[i] = entry
            return entry
    answers.append(entry)
    return entry


def _drop(route, qid) -> None:
    route["interview"]["answers"] = [a for a in route["interview"]["answers"] if a.get("id") != qid]


def primary_of(root) -> str | None:
    """El asistente principal del proyecto (`claude`, `codex` o `gemini`): lo guarda `encorelab init` en `setup.json`
    (`models.primary`), que es de donde lo lee el resto del kernel. `None` si no está o no es uno de los tres."""
    models = (_setup_read(root) or {}).get("models")
    found = models.get("primary") if isinstance(models, dict) else None
    return found if isinstance(found, str) and found in _SLASH_SIGN else None


def slash_route(root=None) -> str:
    """El comando que abre la ruta a la medida, como lo escribe la persona en su asistente principal: con Claude o
    Gemini, `/encorelab medida`; con Codex, `$encorelab medida`. Si no se sabe cuál es, las dos formas."""
    sign = _SLASH_SIGN.get(primary_of(root)) if root is not None else None
    return f"{sign}encorelab medida" if sign else SLASH_BOTH


def slash_cycle(root=None) -> str:
    """Lo mismo para el comando del ciclo completo: `/encorelab`, `$encorelab` o, si no se sabe, las dos formas."""
    sign = _SLASH_SIGN.get(primary_of(root)) if root is not None else None
    return f"{sign}encorelab" if sign else SLASH_CYCLE


def slash_of(root, command) -> str:
    """Un comando del asistente que viene escrito con `/` (el que empieza una de las seis rutas, `/encoreidea`), como
    se escribe en el asistente principal del proyecto: con Codex, `$encoreidea`. Si no se sabe cuál es, queda igual."""
    sign = _SLASH_SIGN.get(primary_of(root)) if root is not None else None
    return f"{sign}{command[1:]}" if sign and str(command).startswith("/") else command


def edits_allowed(root) -> bool:
    """`allowLegacyEdits` es exactamente `true` en `.encorelab/config.json`. Ausente, ilegible u otro valor: no."""
    try:
        data = json.loads((Path(root) / ENCORE_DIR / "config.json").read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return False
    return isinstance(data, dict) and data.get("allowLegacyEdits") is True


def inputs_of(route, edits_allowed=False) -> dict:
    """Los datos del motor que salen de las respuestas. `edits_allowed` solo decide qué aviso de cambios sale."""
    def A(qid):
        return value_of(route, qid)
    return {"has_system": A("tienes") == "sistema-aqui", "tienes": A("tienes"), "copy": A("copiar"),
            "need": A("necesitas"), "kind": A("resultado"), "scope": A("alcance"), "part": A("alcance-parte"),
            "limits": A("limites") or [], "extras": A("extras") or [], "exclude": A("excluir") or [],
            "database": bool(route["detected"].get("database")), "renew_final": A("renovar-final"),
            "renew_same": A("renovar-igual") == "si", "edits_allowed": bool(edits_allowed)}


def preview(route, edits_allowed=False) -> dict:
    """Lo que el motor armaría con las respuestas de ahora."""
    return build_route(inputs_of(route, edits_allowed))


def _system(route) -> bool:
    return value_of(route, "tienes") == "sistema-aqui"


def _kinds(route) -> tuple:
    need = value_of(route, "necesitas")
    return NEEDS[need]["kinds"] if need in NEEDS else ()


def _modes(route) -> tuple:
    need = value_of(route, "necesitas")
    return NEEDS[need]["modes"] if need in NEEDS else _BOTH


def _proposed(route) -> dict | None:
    """La versión que espera la respuesta de la persona."""
    return next((v for v in reversed(route.get("versions") or []) if v.get("status") == "propuesta"), None)


def _rejected(route) -> dict | None:
    """La última versión que la persona rechazó."""
    return next((v for v in reversed(route.get("versions") or []) if v.get("status") == "rechazada"), None)


def _n_stages(route) -> int:
    """Cuántas etapas tiene lo que se va a recorrer: las de la versión propuesta o las que armaría el motor."""
    if route["status"] == "propuesta":
        return len((_proposed(route) or {}).get("stages") or [])
    return len(preview(route)["stages"])


def _label(options, value) -> str:
    return next((label for v, label in options if v == value), str(value))


def _need_label(value) -> str:
    return _label(QUESTIONS["necesitas"]["options"], value)


def criterion_of(route, applies=False) -> str | None:
    """El criterio que la pregunta 7 le propone a la persona, según la necesidad y el tipo de resultado.

    Con alcance «solo una parte», un criterio que hablaba de todo el sistema habla de esa parte. `applies`: el
    proyecto ya permite aplicar los cambios, y el criterio de una ruta que los entrega habla de un cambio aplicado.
    """
    key, part = (value_of(route, "necesitas"), preview(route)["kind"]), value_of(route, "alcance-parte")
    if value_of(route, "alcance") == "parte" and part and key in PART_CRITERIA:
        return PART_CRITERIA[key].replace("{parte}", part)
    if applies and key in APPLIED_CRITERIA:
        return APPLIED_CRITERIA[key]
    return CRITERIA.get(key)


def chosen_criterion(route, applies=False) -> str | None:
    """El criterio que la persona confirmó: el propuesto, el suyo, o `None` si lo dejó para el final. `applies`: como
    en `criterion_of`; el criterio que ella escribió no cambia."""
    choice = value_of(route, "exito")
    if choice == "si":
        return criterion_of(route, applies)
    return value_of(route, "exito-texto") if choice == "otro" else None


# ------------------------------------------------------------------ entrevista: segunda vuelta (sección 3.8)
def _round_open(route) -> bool:
    """La segunda vuelta sigue abierta: hubo un rechazo y la persona no dijo que el objetivo estaba mal entendido."""
    return route.get("round", 1) >= 2 and route["interview"].get("base") is not None


def _followup(route, topic) -> dict | None:
    """La respuesta de segunda vuelta de ese tema en la vuelta actual."""
    return next((f for f in route["interview"]["followups"]
                 if f.get("round") == route.get("round") and f.get("topic") == topic), None)


def same_offer(reason=None) -> str:
    """La salida «mismas etapas» como se le ofrece a la persona, con el motivo de su último rechazo."""
    return SAME_OFFER + (f": «{reason}»" if reason else "")


def _same_stages(route) -> bool:
    """La persona eligió en esta vuelta seguir con las mismas etapas (`answer mismas si`)."""
    return (_followup(route, SAME) or {}).get("value") == "si"


def rejection_reasons(route, most=3) -> list[str]:
    """Los motivos con que la persona rechazó propuestas de esta ruta: los más recientes, del último hacia atrás."""
    reasons = [v.get("reason") for v in reversed(route.get("versions") or [])
               if v.get("status") == "rechazada" and isinstance(v.get("reason"), str) and v["reason"].strip()]
    return reasons[:most]


def _addable_today(route) -> list[tuple]:
    """Las entradas de `ADDABLE` de esta necesidad que hoy se pueden sumar."""
    out = []
    for label, text, agent in ADDABLE.get(value_of(route, "necesitas"), ()):
        if agent == "encore-dba" and not route["detected"].get("database"):
            continue
        if label == _SCOPE_LABEL and value_of(route, "alcance") == "parte":
            continue
        out.append((label, text, agent))
    return out


def _limits(values) -> list[str]:
    """Los límites marcados, en el orden de la pregunta; sin ninguno queda `nada`."""
    order = [v for v, _ in QUESTIONS["limites"]["options"]]
    marked = sorted({v for v in values if v in order and v != "nada"}, key=order.index)
    return marked or ["nada"]


def _effect(route, topic, value) -> None:
    """El efecto de una respuesta de segunda vuelta sobre las respuestas que mira el motor."""
    if value == FOLLOWUPS[topic]["neutral"]:
        return
    if topic == "tamano":
        marked = [v for v in (value_of(route, "limites") or []) if v != "corta"]
        if value == "mas":
            _put(route, "limites", _limits(marked + ["corta"]))
            if answer_of(route, "extras") is not None:
                _put(route, "extras", [])
        elif answer_of(route, "limites") is not None:
            _put(route, "limites", _limits(marked))
    elif topic == "quitar":
        gone = list(value_of(route, "excluir") or [])
        if value not in gone:
            _put(route, "excluir", gone + [value])
    elif topic == "agregar":
        if value == _SCOPE_LABEL:
            _put(route, "alcance", "parte")
        else:
            extras = list(value_of(route, "extras") or [])
            if value not in extras:
                _put(route, "extras", extras + [value])
    elif topic == "objetivo-mal":                   # «sí»: se parte de nuevo desde lo que quiere lograr
        route["interview"]["answers"] = [a for a in route["interview"]["answers"]
                                         if a.get("id") in _KEPT_ON_WRONG_GOAL]
        route["interview"]["base"] = None
    elif topic == "otro-resultado":
        _put(route, "resultado", value)


def _replay(route) -> None:
    """Deja las seis respuestas como estaban al rechazar y vuelve a aplicar, en orden, las respuestas de esta vuelta."""
    interview = route["interview"]
    base = interview.get("base")
    if base is None:
        return
    for key in FOLLOWUP_KEYS:
        saved = (base.get("answers") or {}).get(key)
        if saved is None:
            _drop(route, key)
        else:
            _put(route, key, None).update(copy.deepcopy(saved))
    mine = {f.get("topic"): f.get("value") for f in interview["followups"] if f.get("round") == route.get("round")}
    for topic in FOLLOWUPS:
        if topic in mine:
            _effect(route, topic, mine[topic])
        if interview.get("base") is None:           # «entendiste mal» cerró la vuelta: lo que sigue ya no se aplica
            break


def followup_text(topic, values) -> str:
    """El texto de una pregunta de segunda vuelta. La del tamaño pregunta solo por lo que hoy se puede responder."""
    asked = [v for v in _SIZE_TEXT if v in values]
    if topic == "tamano" and len(asked) == 1:
        return _SIZE_TEXT[asked[0]]
    return FOLLOWUPS[topic]["text"]


def apply_followup(route, topic, value, question=None) -> None:
    """Guarda (o reemplaza) la respuesta de este tema en la vuelta actual y recalcula los efectos de la vuelta."""
    followups = route["interview"]["followups"]
    entry = {"round": route.get("round"), "topic": topic, "question": question or FOLLOWUPS[topic]["text"],
             "value": value, "source": "persona", "at": now()}
    old = _followup(route, topic)
    if old is None:
        followups.append(entry)
    else:
        followups[followups.index(old)] = entry
    _replay(route)


def changes(route, topic, value) -> bool:
    """Esa respuesta de segunda vuelta cambiaría lo que la persona ve de la ruta."""
    trial = copy.deepcopy(route)
    apply_followup(trial, topic, value)
    return reads_as(fingerprint_now(trial)) != reads_as(fingerprint_now(route))


def _without(route, topic) -> dict:
    """La ruta como estaría sin la respuesta de ese tema en esta vuelta: así sus opciones no dependen de ella."""
    if _followup(route, topic) is None:
        return route
    view = copy.deepcopy(route)
    view["interview"]["followups"].remove(_followup(view, topic))
    _replay(view)
    return view


def _candidates(route, topic) -> list[tuple[str, str]]:
    """Las opciones de ese tema que la tabla 3.8 deja ofrecer, sin las neutras y antes de mirar si cambian algo."""
    res = preview(route)
    fixed = dict(FOLLOWUPS[topic]["options"])
    if topic == "tamano":
        short = "corta" in (value_of(route, "limites") or [])
        return ([("mas", fixed["mas"])] if res["optional"] and not short else []) + \
               ([("menos", fixed["menos"])] if short else [])
    if topic == "quitar":
        stages = (_rejected(route) or {}).get("stages") or []
        if len(stages) < 2:
            return []
        return [(name, f"La etapa {n}: {FICHA_TEXT[name]['short']}") for n, name in enumerate(stages, 1)
                if name in FICHA_TEXT]
    if topic == "agregar":
        extras = value_of(route, "extras") or []
        if len(res["stages"]) >= MAX_STAGES:
            return []
        return [(label, text) for label, text, agent in _addable_today(route)
                if label not in extras and agent not in res["stages"]]
    if topic == "otro-resultado":
        kinds = _kinds(route)
        labels = dict(QUESTIONS["resultado"]["options"])
        return [(k, labels[k]) for k in KIND_ORDER if k in kinds and k != res["kind"]] if len(kinds) > 1 else []
    return []


def _followup_options(route, topic) -> list[tuple[str, str]]:
    """Opciones visibles de una pregunta de segunda vuelta: las que cambian algo, y siempre la neutra."""
    spec = FOLLOWUPS[topic]
    if topic == "objetivo-mal":
        return list(spec["options"])
    view = _without(route, topic)
    shown = [(v, label) for v, label in _candidates(view, topic) if changes(view, topic, v)]
    return shown + [(spec["neutral"], dict(spec["options"])[spec["neutral"]])]


def _asks_followup(route, topic) -> bool:
    """«Se pregunta si» de la tabla 3.8: una pregunta sin ninguna opción que cambie algo no se hace."""
    return topic == "objetivo-mal" or len(_followup_options(route, topic)) > 1


def _pending_followups(route) -> list[str]:
    """Las preguntas de segunda vuelta que faltan en esta vuelta, en su orden."""
    if not _round_open(route):
        return []
    return [t for t in FOLLOWUPS if _followup(route, t) is None and _asks_followup(route, t)]


def _proposable(route) -> bool:
    """Con esas respuestas el motor arma etapas y lo que sale no es una versión que la persona ya rechazó."""
    res = preview(route)
    fp = fingerprint(route, res["stages"], res["kind"])
    if not fp["stages"]:
        return False
    if fp["mode"] is None and len(fp["stages"]) >= 2 and len(_modes(route)) > 1:
        # falta elegir cómo se recorre: sirve si con alguno de los modos la propuesta es nueva
        return any(same_as_rejected(route, dict(fp, mode=mode)) is None for mode in _modes(route))
    return same_as_rejected(route, fp) is None


def _way_out(route, topic, value) -> bool:
    """Esa respuesta de segunda vuelta saca del paso `sin-cambio`: deja algo nuevo que proponer."""
    trial = copy.deepcopy(route)
    apply_followup(trial, topic, value)
    return _proposable(trial)


def _size_can(values, answered=None) -> str:
    """Lo que se puede hacer hoy con el tamaño, dicho a la persona: acortarla, completarla, las dos cosas o nada.

    `values` son las respuestas de `tamano` que sirven de salida y `answered` la que ya dio en esta vuelta. La neutra
    deshace esa respuesta, así que va para el otro lado. Sin ninguna de las dos, texto vacío: del tamaño no se habla.
    """
    undone = {"mas": "menos", "menos": "mas"}.get(answered) if FOLLOWUPS["tamano"]["neutral"] in values else None
    ways = [words for value, words in _SIZE_CAN.items() if value in values or value == undone]
    return f"hacerla {' o '.join(ways)}" if ways else ""


def _remove_can(values, answered=None) -> str:
    """Lo que se puede hacer hoy con las etapas, dicho a la persona: quitar una, devolver la que quitó, las dos o nada.

    `values` son las respuestas de `quitar` que sirven de salida y `answered` la que ya dio en esta vuelta. La neutra
    deshace esa respuesta: solo «devuelve» una etapa si en esta vuelta se quitó alguna.
    """
    neutral = FOLLOWUPS["quitar"]["neutral"]
    ways = ["quitar una etapa"] if any(v != neutral for v in values) else []
    if neutral in values and answered not in (None, neutral):
        ways.append("devolver la que quité")
    return " o ".join(ways)


def change_topics(route) -> list[dict]:
    """Lo que todavía se puede cambiar cuando la ruta sale igual a una rechazada, o sin etapas.

    Solo entra lo que el comando `answer` acepta (las opciones de la pregunta) y lleva a una propuesta nueva: un valor
    que dejaría la ruta sin etapas o igual a otra versión rechazada no es una salida.
    """
    topics = []
    if _round_open(route):
        for topic in ("tamano", "quitar", "agregar", "otro-resultado"):
            if _followup(route, topic) is None and not _asks_followup(route, topic):
                continue
            values = [v for v, _ in _followup_options(route, topic) if _way_out(route, topic, v)]
            can = FOLLOWUP_CAN[topic]
            answered = (_followup(route, topic) or {}).get("value")
            if topic == "tamano":                   # solo lo que hoy se puede: más corta, más completa o las dos
                can = _size_can(values, answered)
            elif topic == "quitar":                 # lo mismo: quitar una etapa, devolver la quitada o las dos
                can = _remove_can(values, answered)
            if values:
                topics.append({"topic": topic, "values": values, "can": can})
    scope = value_of(route, "alcance")
    if scope is not None:
        other = "completo" if scope == "parte" else "parte"
        trial = copy.deepcopy(route)                # con el otro alcance; la parte se pregunta de nuevo
        _put(trial, "alcance", other)
        _drop(trial, "alcance-parte")
        if _proposable(trial):
            topics.append({"topic": "alcance", "values": [other], "can": _SCOPE_CAN[other]})
    topics.append({"topic": "objetivo", "values": ["<lo que quiere lograr, dicho de nuevo>"],
                   "can": FOLLOWUP_CAN["objetivo"]})
    return topics


# ------------------------------------------------------------------ entrevista: la pregunta que toca (sección 3.3)
def options_for(route, qid) -> list[tuple[str, str]]:
    """Las opciones `(valor, etiqueta)` que esa pregunta muestra en este momento."""
    if qid in FOLLOWUPS:
        return _followup_options(route, qid)
    if qid == "extras":
        return [(label, text) for label, text, _ in _addable_today(route) if label != _SCOPE_LABEL] + [("nada", "Nada")]
    options = list(QUESTIONS[qid]["options"])
    if qid == "necesitas":
        options = [o for o in (_NEED_WITH if _system(route) else _NEED_WITHOUT)
                   if o[0] != "base-de-datos" or route["detected"].get("database")]
    elif qid == "renovar-final":
        from . import routes
        wants = dict(routes.WANTS)
        options = [(v, wants[v]) for v, _ in options]
    elif qid == "resultado":
        options = [o for o in options if o[0] in _kinds(route) or o[0] == "recomienda"]
    elif qid == "limites":
        res = preview(route)
        keep = {"nada"}
        if res["optional"] or "corta" in (value_of(route, "limites") or []):
            keep.add("corta")
        if res["kind"] == "cambios":
            keep |= {"no-tocar", "tecnologia"}
        options = [o for o in options if o[0] in keep]
    elif qid == "modo":
        options = [o for o in options if o[0] in _modes(route)]
    return options


def _asks(route, qid) -> bool:
    """«Se pregunta si» de la tabla 3.3, fila por fila."""
    def A(q):
        return value_of(route, q)
    code = int(route["detected"].get("code_files") or 0)
    need = A("necesitas")
    if qid == "objetivo":
        return A("objetivo") is None
    if qid == "tienes-aqui":
        return code > 0 and A("tienes") is None and A("tienes-aqui") is None
    if qid == "tienes":
        return A("tienes") is None
    if qid == "copiar":
        return A("tienes") in ("sistema-fuera", "no-se") and A("copiar") is None
    if qid == "necesitas":
        found = answer_of(route, "necesitas")
        return found is None or need == "otra-cosa" or (found.get("source") == "deducida" and need not in NEEDS)
    if qid == "renovar-final":
        return need == "renovar" and A("renovar-final") is None
    if qid == "renovar-igual":
        return A("renovar-final") == "otro" and A("renovar-igual") is None
    if qid == "resultado":
        return need in NEEDS and len(NEEDS[need]["kinds"]) > 1 and A("resultado") is None
    if qid == "alcance":
        return _system(route) and need != "arreglar" and A("alcance") is None
    if qid == "alcance-parte":
        return A("alcance") == "parte" and A("alcance-parte") is None
    if qid == "limites":
        return len(options_for(route, "limites")) > 1 and A("limites") is None
    if qid == "no-tocar-cuales":
        return "no-tocar" in (A("limites") or []) and A("no-tocar-cuales") is None
    if qid == "exito":
        return A("exito") is None
    if qid == "exito-texto":
        return A("exito") == "otro" and A("exito-texto") is None
    if qid == "explicacion":
        return A("explicacion") is None
    if qid == "algo-mas":
        return _n_stages(route) >= 3 and A("algo-mas") is None
    if qid == "modo":
        return _n_stages(route) >= 2 and len(_modes(route)) > 1 and A("modo") is None
    return False


def _confirm_pending(route) -> bool:
    """La ruta terminó con etapas y falta que la persona diga si quedó bien."""
    return (route["status"] == "terminada" and route.get("outcome") in ("ruta", "ruta-con-aviso")
            and (route.get("success") or {}).get("met") is None)


def _question(route, qid, edits=False) -> dict:
    """Una pregunta del catálogo, resuelta para mostrar: su texto, sus opciones numeradas y su forma. `edits`: como en
    `pending_question`."""
    spec = QUESTIONS[qid]
    text, form = spec["text"], None
    if qid == "exito":
        text = text.replace("{criterio}", criterion_of(route, edits) or "")
    elif qid == "modo":
        text = text.replace("{n}", str(_n_stages(route)))
    elif qid == "exito-final":
        criterion = (route.get("success") or {}).get("criterion")
        if criterion and _criterion_deduced(route):
            text = _FINAL_DEDUCED
        text = text.replace("{criterio}", criterion) if criterion else _FINAL_WITHOUT_CRITERION
    elif qid == "necesitas":
        found = answer_of(route, "necesitas")
        if found is not None and found.get("value") == "otra-cosa":
            form = "otra-cosa"
        elif found is not None and found.get("source") == "deducida" and found.get("value") not in NEEDS:
            form = "confirmar"
            text = f"Por lo que me cuentas, quieres: «{_need_label(found.get('value'))}». ¿Es eso?"
    options = [{"n": n, "value": v, "label": label} for n, (v, label) in enumerate(options_for(route, qid), 1)]
    return {"id": qid, "num": spec["num"], "kind": spec["kind"], "text": text, "options": options, "form": form}


def _criterion_deduced(route) -> bool:
    """El criterio de éxito de la ruta lo anotó el agente con `--deduced`: la persona no lo dijo como criterio."""
    return value_of(route, "exito") == "otro" and (answer_of(route, "exito-texto") or {}).get("source") == "deducida"


def changes_kept_apart(route, edits) -> bool:
    """Lo que se recibe son cambios y el proyecto no deja aplicarlos: quedan preparados y el sistema sigue igual."""
    return not edits and preview(route)["kind"] == "cambios"


def pending_question(route, edits=False, slash=None) -> dict | None:
    """La pregunta que falta, lista para mostrar, o `None` si la entrevista está completa.

    `edits`: el proyecto ya permite que un agente toque el código. Cambia cómo se dice la opción «cambios» de lo que
    se recibe al final (pregunta 4 y su par de la segunda vuelta) y el criterio que propone la pregunta 7 cuando la
    ruta entrega cambios: ahí «preparados y sin aplicar» no sería cierto.
    `slash`: el comando que abre la ruta, como se escribe en el asistente del proyecto (`slash_route`). Sin él van las
    dos formas.
    """
    q = _pending(route, edits)
    if q is not None:
        q["text"] = q["text"].replace(SLASH_MARK, slash or SLASH_BOTH)
    if edits and q is not None and q["id"] in _RESULT_ASKED:
        for option in q["options"]:
            if option["value"] == "cambios":
                option["label"] = RESULT_APPLIED
    return q


_RESULT_ASKED = ("resultado", "otro-resultado")     # las dos preguntas que ofrecen «cambios»


def _pending(route, edits=False) -> dict | None:
    """La pregunta que falta, con las etiquetas del catálogo."""
    if route["status"] == "propuesta":
        return _question(route, "modo") if _asks(route, "modo") else None
    if route["status"] != "entrevista":
        return None
    waiting = _pending_followups(route)
    if waiting:
        topic = waiting[0]
        done = sum(1 for t in FOLLOWUPS if _followup(route, t) is not None)
        options = [{"n": n, "value": v, "label": label}
                   for n, (v, label) in enumerate(_followup_options(route, topic), 1)]
        return {"id": topic, "num": None, "kind": "opcion", "text": followup_text(topic, [o["value"] for o in options]),
                "options": options, "form": None, "i": done + 1, "k": done + len(waiting)}
    qid = next((q for q in _ROWS if _asks(route, q)), None)
    return None if qid is None else _question(route, qid, edits)


# ------------------------------------------------------------------ entrevista: guardar una respuesta (3.4 a 3.6)
NO_ROUTE_TEXT = {      # «para esto todavía no tengo una ruta», según el motivo
    "sin-ficha": ("Para esto todavía no tengo una ruta. Lo que pides no calza con ninguno de los trabajos que hoy puedo "
                  "armar a la medida. Si quieres ver las seis rutas completas, pídemelo."),
    "faltan-archivos": ("Para esto todavía no tengo una ruta: necesito los archivos de tu sistema en esta carpeta. "
                        f"Cópialos aquí y escribe {SLASH_MARK}: partimos de nuevo."),
    "sin-base": ("Para esto todavía no tengo una ruta: no encontré una base de datos en esta carpeta. Si tienes su "
                 "esquema, déjalo en {salida}/inputs/db/ y escribe " + SLASH_MARK + "."),
}


def _skipped(route) -> list[dict]:
    """Las preguntas que no se hacen, con su porqué. Una pregunta que tiene respuesta nunca se anota."""
    need = value_of(route, "necesitas")
    if need not in NEEDS:
        return []
    out: list[dict] = []

    def skip(qid, why):
        if answer_of(route, qid) is None:
            out.append({"id": qid, "why": why})

    kinds = NEEDS[need]["kinds"]
    if len(kinds) == 1:
        skip("resultado", f"ese trabajo entrega una sola cosa: {KIND_SHORT[kinds[0]]}")
    if not _system(route):
        skip("alcance", "todavía no hay sistema")
    elif need == "arreglar":
        skip("alcance", "la parte ya es la falla que hay que arreglar")
    if len(options_for(route, "limites")) <= 1:
        skip("limites", "ninguna opción cambia esta ruta")
    n = _n_stages(route)
    if n < 3:
        skip("algo-mas", "la ruta tiene una o dos etapas")
    if n < 2:
        skip("modo", "la ruta tiene una sola etapa")
    elif len(NEEDS[need]["modes"]) < 2:
        skip("modo", f"en esta versión ese trabajo se recorre solo {_MODE_ONLY[NEEDS[need]['modes'][0]]}")
    return out


_DECIDE_STAGES = _ROWS[:_ROWS.index("exito")]     # las preguntas de las que depende cuántas etapas tiene la ruta


def _stages_open(route) -> bool:
    """Falta alguna respuesta de las que deciden las etapas: todavía no se sabe cuántas tendrá la ruta."""
    return any(_asks(route, qid) for qid in _DECIDE_STAGES)


def _close_if_decided(route) -> None:
    """Desenlaces que cierran la entrevista sin propuesta. Solo cierran con una respuesta de la persona (3.6)."""
    if _asks(route, "renovar-igual"):               # falta la segunda pregunta de «renovarlo»: todavía no se sabe
        return
    res = build_route(inputs_of(route))
    need = answer_of(route, "necesitas")
    if res["rule"] != "P1" and (need is None or need.get("source") != "persona"):
        return
    if res["outcome"] == "recomendacion":
        from . import routes
        route.update(status="terminada", outcome="recomendacion", finished_at=now(),
                     recommendation={"route": res["recommend"], "why": res["why"],
                                     "command": routes.start_command(res["recommend"])})
        add_event(route, "recommended", route=res["recommend"])
    elif res["outcome"] == "sin-ruta" and res["why"] in NO_ROUTE_TEXT:
        route.update(status="terminada", outcome="sin-ruta", finished_at=now(),
                     no_route={"why": res["why"], "text": NO_ROUTE_TEXT[res["why"]]})
        add_event(route, "no-route", why=res["why"])


def refresh(route) -> None:
    """Recalcula lo que el kernel deduce, las preguntas que se omiten y, si corresponde, el desenlace. No pisa respuestas."""
    if route["status"] not in ROUTE_DRAFT:
        return
    if value_of(route, "copiar") == "ordenar-idea" and answer_of(route, "necesitas") is None:
        _put(route, "necesitas", "ordenar-idea", "deducida", "regla", "kernel")
    if (answer_of(route, "necesitas") is None and answer_of(route, "tienes") is not None
            and answer_of(route, "objetivo") is not None and not _asks(route, "copiar")):
        need = deduce_need(value_of(route, "objetivo"), _system(route), bool(route["detected"].get("database")))
        if need is not None:                        # lo dedujo EncoreLab: la bitácora también lo cuenta
            _put(route, "necesitas", need, "deducida", "objetivo", "kernel")
            add_event(route, "answer", id="necesitas", source="deducida", by="kernel")
    # `modo` deja de valer cuando la ruta queda con menos de dos etapas. La excepción: la persona volvió a decir lo
    # que quiere lograr (`record_answer` marca su `modo` con `kept`). Ahí la entrevista se rehace y, a medio camino,
    # la ruta puede verse con una etapa o con ninguna: se espera a saber cuántas tiene antes de anular lo que firmó.
    mode = answer_of(route, "modo")
    if mode is not None and not (mode.get("kept") is True and _stages_open(route)):
        mode.pop("kept", None)
        if _n_stages(route) < 2 or len(_modes(route)) < 2:
            _drop(route, "modo")
    route["interview"]["skipped"] = _skipped(route)
    if route["status"] == "entrevista":
        _close_if_decided(route)
        if route["status"] == "terminada":          # cerró sin etapas (una de las seis rutas, o sin ruta): nada que recorrer
            _drop(route, "modo")


def _match(options, raw) -> str | None:
    """El valor de la opción que nombra `raw`: por su número, por su valor o por su etiqueta exacta."""
    text = normalize(raw)
    if text.isdecimal() and len(text) <= 3 and 1 <= int(text) <= len(options):
        return options[int(text) - 1][0]
    return next((value for value, label in options if text in (normalize(value), normalize(label))), None)


def _match_many(options, raw) -> list[str] | None:
    """Como `_match`, para varias respuestas separadas por coma o por espacio. `None` si alguna no calza."""
    whole = _match(options, raw)
    if whole is not None:
        return [whole]
    picked: list = []
    for chunk in (c for c in str(raw).split(",") if c.strip()):
        one = _match(options, chunk)
        picked += [one] if one is not None else [_match(options, word) for word in chunk.split()]
    return None if not picked or None in picked else list(dict.fromkeys(picked))


def writable(text) -> str:
    """Ese texto, listo para guardarse en UTF-8: lo que no se puede escribir (un byte suelto de otra codificación que
    llegó por la línea de comandos) queda como «?»."""
    return ("" if text is None else str(text)).encode("utf-8", "replace").decode("utf-8")


def _clean_text(qid, raw) -> str:
    """Un texto libre, revisado contra el largo que admite esa pregunta.

    Se guarda sin llaves y sin las dos marcas del bloque de `contexto.md`: con ellas el kernel rellena los encargos y
    encuentra su bloque, y dentro de un texto de la persona las tomaría por suyas.
    """
    text = " ".join(writable(raw).split())
    for mark in (CONTEXT_BEGIN, CONTEXT_END, "{", "}"):
        text = text.replace(mark, " ")
    text = " ".join(text.split())
    low, high = _TEXT_LENGTH[qid]
    if qid == "algo-mas" and normalize(text) in ("", "no", "nada"):
        return "nada"
    if not low <= len(text) <= high:
        raise _t(28, valor=text, id=qid, valen=f"un texto de {low} a {high} caracteres")
    return text


def _all_ids() -> list[str]:
    return [*QUESTIONS, "extras", *FOLLOWUPS, SAME]


def _question_order(qid) -> int:
    """El lugar de esa pregunta en la entrevista. Un id que el kernel no conoce (un archivo escrito a mano) va al final."""
    return QUESTION_ORDER.index(qid) if qid in QUESTION_ORDER else len(QUESTION_ORDER)


def _no_turn(route, qid) -> Rejected:
    pending = pending_question(route)
    return _t(29, id=qid, falta=pending["id"]) if pending else _t("29n", id=qid)


def _pick(route, qid, raw, deduced) -> object:
    """El valor que se guarda para esa pregunta, o el rechazo si `raw` no es una respuesta suya (3.4, punto 4)."""
    kind = "opcion" if qid in FOLLOWUPS else "varias" if qid == "extras" else QUESTIONS[qid]["kind"]
    if kind == "texto":
        return _clean_text(qid, raw)
    options = options_for(route, qid)
    wrong = _t(28, valor=raw, id=qid, valen=", ".join(v for v, _ in options))
    if kind == "varias":
        picked = _match_many(options, raw)
        if picked is None or ("nada" in picked and len(picked) > 1):
            raise wrong
        if qid == "extras":
            return [] if picked == ["nada"] else picked
        return _limits(picked)
    value = _match(options, raw)
    plain = normalize(raw)
    if value is None and qid in _RESULT_ASKED and plain == normalize(RESULT_APPLIED) \
            and any(v == "cambios" for v, _ in options):
        value = "cambios"                           # la etiqueta que se muestra cuando el proyecto ya permite aplicarlos
    if qid == "tienes":
        if deduced and value != "sistema-aqui":
            raise _t("31t")
        if value == "sistema-aqui" and not int(route["detected"].get("code_files") or 0):
            raise _t(32)
    if value is None and qid == "resultado" and deduced and plain in KIND_ORDER:
        value = plain                               # lo que la persona dijo que quería recibir, aunque no se ofrezca
    if value is None and qid == "necesitas" and plain == _NONE_FITS:
        if deduced:
            raise _t(31, id=qid)                    # que nada le sirve lo dice la persona
        if value_of(route, "necesitas") == "otra-cosa":
            value = _NONE_FITS
    if value is None and qid in FOLLOWUPS and plain == (_followup(route, qid) or {}).get("value"):
        value = plain                               # corregir con el mismo valor que ya estaba guardado
    if value is None:
        raise wrong
    return value


def _sale_igual(route) -> int | None:
    """El número de la versión rechazada a la que la ruta saldría igual con estas respuestas, o `None`. Es lo que
    decide el paso «la ruta sale igual»; no mira si la persona ya eligió seguir con las mismas etapas."""
    if route["status"] != "entrevista" or pending_question(route) is not None:
        return None
    res = preview(route)
    if res["why"] == "sin-etapas":
        return None
    return same_as_rejected(route, fingerprint(route, res["stages"], res["kind"]))


def _record_same(route, raw, deduced) -> dict:
    """`answer mismas si`: la salida de «la ruta sale igual». Solo vale en ese paso, la elige la persona y no borra
    ni cambia ninguna otra respuesta: lo único que hace es dejar que `propose` arme la versión con las mismas etapas."""
    if deduced:
        raise _t(31, id=SAME)
    value = _match(SAME_OPTIONS, raw)
    if value is None:
        raise _t(28, valor=raw, id=SAME, valen=", ".join(v for v, _ in SAME_OPTIONS))
    if route["status"] == "propuesta":              # tabla 2.5: con la propuesta armada solo se responde `modo`
        raise _t(2)
    if _sale_igual(route) is None:
        raise _no_turn(route, SAME)
    followups = route["interview"]["followups"]
    entry = {"round": route.get("round"), "topic": SAME, "question": same_offer((_rejected(route) or {}).get("reason")),
             "value": value, "source": "persona", "at": now()}
    old = _followup(route, SAME)
    if old is None:
        followups.append(entry)
    else:
        followups[followups.index(old)] = entry
    add_event(route, "answer", id=SAME, source="persona")
    refresh(route)
    return {"id": SAME, "value": value, "cleared": [], "final": None}


def record_answer(route, qid, raw, deduced=False, by=None, via=None, apart=False) -> dict:
    """Valida y guarda una respuesta, y recalcula lo que depende de ella. No escribe en disco.

    `apart`: los cambios de esta ruta van a quedar preparados y sin aplicar (`changes_kept_apart`). Ahí la pregunta 7
    no se deduce, en ninguna de sus dos partes: un criterio sacado de «quiero que lo arregles» no se puede cumplir con
    el sistema igual que antes. Lo que la persona dijo con sus palabras se guarda igual, sin `--deduced`."""
    interview = route["interview"]
    stored = [a.get("id") for a in interview["answers"]]       # lo guardado antes de esta respuesta (ver `cleared`)
    raw, qid = writable(raw).strip(), writable(qid)
    if qid not in QUESTIONS and qid not in FOLLOWUPS and qid not in ("extras", SAME):
        raise _t(27, id=qid, ids=", ".join(_all_ids()))
    if not raw and qid != "algo-mas":
        raise _t(30, id=qid)
    if qid == SAME:
        return _record_same(route, raw, deduced)
    status, followup = route["status"], qid in FOLLOWUPS
    if deduced and qid != "tienes":                 # `tienes` tiene su propia regla: la revisa `_pick`
        if apart and qid in _SUCCESS_ASKED:
            raise _t("31c", id=qid)
        if not (qid == "extras" or (followup and qid != "objetivo-mal") or QUESTIONS.get(qid, {}).get("deducible")):
            raise _t(31, id=qid)
        if answer_of(route, "tienes") is None:
            raise _no_turn(route, qid)

    # Qué pregunta se puede responder ahora: la pendiente, una ya respondida (se corrige) o una que se deduce.
    asked = pending_question(route) or {}
    pending = asked.get("id")
    if status == "propuesta":                       # tabla 2.5: con la propuesta armada solo se responde `modo`
        if qid != "modo":
            raise _t(2)
        if pending != "modo" and answer_of(route, "modo") is None:
            raise _no_turn(route, qid)
    elif qid == "exito-final":
        if not _confirm_pending(route):
            raise _no_turn(route, qid)
    elif status != "entrevista":
        raise _no_turn(route, qid)
    elif followup:
        if not _round_open(route) or not (pending == qid or _followup(route, qid) is not None or deduced):
            raise _no_turn(route, qid)
    elif qid == "extras":
        if value_of(route, "necesitas") not in NEEDS:
            raise _no_turn(route, qid)
    elif not (pending == qid or answer_of(route, qid) is not None or deduced):
        raise _no_turn(route, qid)

    value = _pick(route, qid, raw, deduced)
    if deduced and qid == "necesitas" and asked.get("form") == "confirmar" and value not in NEEDS:
        raise Rejected(M_CONFIRMA, 2)               # si no, el paso se repite igual: confirmar es de la persona
    signed = None
    if qid in _SIGNED:
        if by != "human":
            raise Rejected(M_SOLO_PERSONA.format(acto=ACTO[qid]), 2)
        signed = {"by": "human", "via": via}

    dropped: list[str] = []                         # lo que se borra por venir después de la pregunta que se corrige
    if followup:
        apply_followup(route, qid, value, followup_text(qid, [v for v, _ in options_for(route, qid)]))
        if deduced and _followup(route, qid) is not None:
            _followup(route, qid)["source"] = "deducida"
    else:
        saved = [qid]
        if answer_of(route, qid) is not None and qid in _ROWS:               # responder de nuevo: lo que sigue se borra
            later = QUESTION_ORDER[QUESTION_ORDER.index(qid) + 1:]
            for old in list(interview["answers"]):
                if old.get("id") in later and old.get("id") not in _KEPT and \
                        (qid != "objetivo" or old.get("source") == "deducida"):
                    dropped.append(old["id"])
                    _drop(route, old["id"])
        if deduced:
            _put(route, qid, value, "deducida", "objetivo", "agente")
        else:
            _put(route, qid, value, signed=signed)
        if qid == "tienes-aqui" and value == "si":
            _put(route, "tienes", "sistema-aqui")
            saved.append("tienes")
        if qid == "exito-texto" and deduced:
            _put(route, "exito", "otro", "deducida", "objetivo", "agente")
            saved.append("exito")
        if qid == "modo" and status == "propuesta" and _proposed(route) is not None:
            _proposed(route)["inputs"]["mode"] = value
        if qid == "exito-final":
            route["success"].update(met=value, confirmed_by="human", confirmed_via=via, at=now())
        base = interview.get("base")
        if route.get("round", 1) >= 2 and base is not None:       # lo que la persona responde manda sobre la copia
            for key in FOLLOWUP_KEYS:
                if key in saved or key in dropped:
                    base["answers"][key] = copy.deepcopy(answer_of(route, key))
            added = _followup(route, "agregar")
            if qid == "extras" and added is not None and added.get("value") != _SCOPE_LABEL:
                added["value"] = FOLLOWUPS["agregar"]["neutral"]

    restated = (qid == "objetivo" and "objetivo" in stored) or (qid == "objetivo-mal" and value == "si")
    if restated and answer_of(route, "modo") is not None:
        answer_of(route, "modo")["kept"] = True     # cambió lo que quiere lograr, no cómo recorrerlo (ver `refresh`)
    add_event(route, "answer", id=qid, source="deducida" if deduced else "persona")
    if qid == "exito-final":
        add_event(route, "confirmed", met=value, by="human", via=via)
    refresh(route)
    final = route.get("outcome") if status == "entrevista" and route["status"] == "terminada" else None
    # Todo lo que esta respuesta borró del archivo: lo de arriba (`dropped`) y lo que borra `refresh` o el efecto de
    # una respuesta de segunda vuelta (por ejemplo `modo`, cuando la ruta queda con menos de dos etapas).
    left = {a.get("id") for a in route["interview"]["answers"]}
    cleared = sorted((q for q in dict.fromkeys(stored) if isinstance(q, str) and q not in left), key=_question_order)
    return {"id": qid, "value": value, "cleared": cleared, "final": final}


# ------------------------------------------------------------------ textos de la entrevista (9.2 y 9.3)
QUESTION_WORDS = {     # cada pregunta, dicha en simple: para «esto lo deduje…»; con LOG_WORDS, para la bitácora
    "objetivo": "qué quieres lograr", "tienes-aqui": "lo que tienes", "tienes": "lo que tienes",
    "copiar": "si ordenamos la idea mientras copias los archivos", "necesitas": "qué necesitas",
    "renovar-final": "qué quieres tener al final", "renovar-igual": "si la versión nueva tiene que hacer lo mismo",
    "resultado": "qué recibes", "alcance": "el alcance", "alcance-parte": "el alcance",
    "limites": "lo que hay que respetar", "no-tocar-cuales": "lo que hay que respetar",
    "exito": "cómo saber que quedó bien", "exito-texto": "cómo saber que quedó bien",
    "explicacion": "cómo explicártelo", "algo-mas": "si hay algo más que debamos saber",
    "modo": "cómo se recorre la ruta", "exito-final": "si quedó bien", "extras": "lo que se suma",
    "tamano": "el tamaño de la ruta", "quitar": "qué no quieres que revise",
    "agregar": "qué más quieres que revise", "objetivo-mal": "si quieres cambiar lo que quieres lograr",
    "otro-resultado": "si prefieres otro resultado", SAME: "si seguimos con las mismas etapas"}
# Cuatro preguntas comparten nombre con la que las antecede. Donde hay que distinguirlas (la bitácora de la copia para
# leer y la línea PREGUNTAS de «Esto entendí»), cada una lleva el suyo. «Esto lo deduje…» sigue con QUESTION_WORDS.
LOG_WORDS = {**QUESTION_WORDS, "tienes-aqui": "si trabajamos con el sistema de esta carpeta",
             "alcance-parte": "qué parte vemos", "no-tocar-cuales": "qué partes no se tocan",
             "exito-texto": "tu forma de saber que quedó bien"}


def _lower_first(text: str) -> str:
    return text[:1].lower() + text[1:]


def count(n, one, many) -> str:
    """Una cantidad con su nombre, en buen español: `count(1, "una etapa", "etapas")` es «una etapa»; con 2, «2 etapas»."""
    return one if n == 1 else f"{n} {many}"


def when(stamp) -> str:
    """Una fecha del archivo de ruta como la lee la persona: en la hora local del computador, `AAAA-MM-DD HH:MM`.

    Es la única función que muestra fechas. Sin fecha, o con una que no se puede leer: texto vacío.
    """
    epoch = _epoch(stamp) if stamp else None
    if epoch is None:
        return ""
    try:
        return time.strftime("%Y-%m-%d %H:%M", time.localtime(epoch))
    except (OSError, OverflowError, ValueError):
        return ""


def _understood_lines(route, mode=None, applies=False) -> list[str]:
    """Las tres líneas numeradas de «Esto entendí». Sin objetivo, sin «qué tienes» o sin necesidad: ninguna.

    `mode` es cómo se recorre la ruta hoy, cuando ya está aceptada: la persona pudo cambiarlo después de la entrevista
    con `medida mode`, y la copia para leer dice el que vale. La respuesta de la entrevista no se toca.
    `applies`: el proyecto ya permite aplicar los cambios (ver `criterion_of`).
    """
    def A(qid):
        return value_of(route, qid)
    need, kind = A("necesitas"), preview(route)["kind"]
    if A("objetivo") is None or A("tienes") not in TIENES_WORDS or need not in NEEDS or kind is None:
        return []
    wants = _lower_first(_need_label(need))
    if A("tienes") == "idea" and need == "ordenar-idea":
        wants = "ordenarla"                         # «tienes una idea y necesitas ordenar la idea» repite la palabra
    two = f"2. Tienes {TIENES_WORDS[A('tienes')]} y necesitas {wants}"
    if A("alcance") == "parte" and A("alcance-parte"):
        two += f": solo en «{A('alcance-parte')}»"
    extras = [text.lower() for label, text, _ in ADDABLE.get(need, ()) if label in (A("extras") or [])]
    if extras:
        two += f", y además {' y '.join(extras)}"
    two += f". Recibes {KIND_SHORT[kind]}."
    criterion = chosen_criterion(route, applies)
    three = f"3. Cómo vas a saber que quedó bien: «{criterion}»." if criterion else \
        "3. Cómo saber si quedó bien lo vemos al final."
    limits = A("limites") or []
    if "no-tocar" in limits and A("no-tocar-cuales"):
        three += f" No se toca: {A('no-tocar-cuales')}."
    if "tecnologia" in limits:
        three += " La tecnología no se cambia."
    if "corta" in limits:
        three += " Va la versión corta."
    if A("modo") in MODE_SAYS:
        three += f" {MODE_SAYS[mode if mode in MODE_SAYS else A('modo')]}"
    return [f"1. Pediste: «{A('objetivo')}».", two, three]


_LIMIT_SAYS = {"corta": "va la versión corta", "no-tocar": "hay partes que no se tocan",
               "tecnologia": "la tecnología no se cambia", "nada": "no hay nada especial que respetar"}
_SIZE_SAYS = {"mas": "la quieres más corta", "menos": "la quieres más completa", "bien": "el tamaño está bien"}


def _deduced_words(route) -> list[str]:
    """Lo que se anotó sin preguntarle a la persona, dicho con su valor: «necesitas revisar si es seguro», «recibes
    un informe». Van las respuestas deducidas de la entrevista, en su orden, y después las de esta segunda vuelta.

    Lo que el kernel resuelve por regla (`from: regla`) no cuenta: sale de una respuesta que ella sí dio.
    """
    def A(qid):
        return value_of(route, qid)
    deduced = {a.get("id") for a in route["interview"]["answers"]
               if a.get("source") == "deducida" and a.get("from") != "regla"}
    limits = A("limites") or []
    said = {}
    if A("tienes") in TIENES_WORDS:
        said["tienes"] = f"tienes {TIENES_WORDS[A('tienes')]}"
    if A("necesitas"):
        said["necesitas"] = f"necesitas {_lower_first(_need_label(A('necesitas')))}"
    kind = preview(route)["kind"]
    if A("resultado") in KIND_SHORT and A("resultado") != kind:      # lo pidió así, y la ruta entrega otra cosa
        said["resultado"] = f"quieres recibir {KIND_SHORT[A('resultado')]}"
    elif kind in KIND_SHORT:
        said["resultado"] = f"recibes {KIND_SHORT[kind]}"
    part = f"vemos solo esta parte: «{A('alcance-parte')}»" if A("alcance-parte") else "vemos solo una parte"
    said["alcance"] = part if A("alcance") == "parte" else "lo vemos completo"
    said["alcance-parte"] = part
    untouched = f"no se toca: {A('no-tocar-cuales')}" if A("no-tocar-cuales") else _LIMIT_SAYS["no-tocar"]
    # solo los límites que el kernel conoce: un valor escrito a mano en el archivo de ruta no se nombra ni rompe nada
    kept = [untouched if v == "no-tocar" else _LIMIT_SAYS[v] for v in limits if v in _LIMIT_SAYS]
    said["limites"] = _and(kept) if kept else ""
    if not ("limites" in deduced and untouched in kept):       # si «limites» ya lo dijo, no va otra vez
        said["no-tocar-cuales"] = untouched
    criterion = chosen_criterion(route)
    if criterion:
        said["exito"] = said["exito-texto"] = f"vas a saber que quedó bien así: «{criterion}»"
    if A("explicacion") in _EXPLAIN_WORDS:
        said["explicacion"] = f"te lo explico {_EXPLAIN_WORDS[A('explicacion')]}"
    extras = [text.lower() for label, text, _ in ADDABLE.get(A("necesitas"), ()) if label in (A("extras") or [])]
    said["extras"] = f"además se revisa {_and(extras)}" if extras else "no se suma nada más"
    words = [said[q] for q in QUESTION_ORDER if q in deduced and said.get(q)]
    for topic in FOLLOWUPS if _round_open(route) else ():
        found = _followup(route, topic) or {}
        value = found.get("value")
        if found.get("source") != "deducida" or not isinstance(value, str):
            continue
        if topic == "tamano" and value in _SIZE_SAYS:
            words.append(_SIZE_SAYS[value])
        elif topic == "quitar":
            words.append(f"no quieres {FICHA_TEXT[value]['short']}" if value in FICHA_TEXT
                         else "no quieres quitar nada")
        elif topic == "agregar":
            label = next((text.lower() for group in ADDABLE.values() for tag, text, _ in group if tag == value), None)
            words.append(f"quieres sumar {label}" if label else "no quieres sumar nada más")
        elif topic == "otro-resultado":
            words.append(f"prefieres recibir {KIND_SHORT[value]}" if value in KIND_SHORT
                         else "el resultado está bien así")
    return list(dict.fromkeys(words))


SAME_CHOSEN = "Elegiste dejar las mismas etapas"     # «esto entendí», después de `answer mismas si`


def understood_text(route, applies=False) -> str:
    """«Esto entendí»: tres líneas, lo que se dedujo sin preguntar (si hay), con su valor, y la pregunta de cierre.

    Si la persona eligió seguir con las mismas etapas (la salida de «la ruta sale igual») y la ruta sigue saliendo
    igual, se le dice eso con su pedido: si no, este bloque sale idéntico al de antes y parece que no se la escuchó.
    `applies`: el proyecto ya permite aplicar los cambios (ver `criterion_of`).
    """
    lines = ["Esto entendí:", *_understood_lines(route, applies=applies)]
    if _same_stages(route) and _sale_igual(route) is not None:
        reason = (_rejected(route) or {}).get("reason")
        lines.append(f"{SAME_CHOSEN}. Los agentes van a trabajar tomando en cuenta lo que pediste: «{reason}»."
                     if reason else f"{SAME_CHOSEN}.")
    words = _deduced_words(route)
    if words:
        lines.append(f"No te pregunté esto, lo deduje de lo que dijiste: {'; '.join(words)}.")
    lines.append("¿Está bien así, o cambio algo?")
    return "\n".join(lines)


def question_text(route, q, note=None) -> str:
    """El bloque para pegar de una pregunta: su texto, una nota si la lleva y, si tiene, sus opciones numeradas."""
    lines = [q["text"], *([note] if note else [])]
    lines += [f"{o['n']:>2}. {o['label']}" for o in q.get("options") or []]
    if len(q.get("options") or []) > 4:
        lines.append("Puedes responder con el número o con tus palabras.")
    return "\n".join(lines)


# ------------------------------------------------------------------ pasos: el texto que dicta `next` (5.6 y 9.1 a 9.5)
_WANTED_HINT = ("Si la persona dijo qué quiere recibir (por ejemplo, que le arregles algo), guárdalo: encorelab medida "
                "answer resultado <informe, plan o cambios> --deduced")
_NEW_ROUTE = "si la persona quiere armar otra ruta a la medida: encorelab medida answer objetivo \"<lo que quiere lograr>\""
_PROPOSAL_NEXT = ("si acepta: encorelab medida accept --by human. Si quiere otra cosa: encorelab medida redo --reason "
                  "\"<qué no le sirve>\" --by human. Si la quiere dejar: encorelab medida leave --by human.")
STAGE_AGENTS = "Agentes que pueden ser etapa: " + ", ".join(ORDER18)
_TABLE_HEAD = ["| Etapa | Quién la hace | Por qué está | Qué recibe | Qué entrega |", "|---|---|---|---|---|"]
_COUNT_WORDS = {1: "Una etapa", 2: "Dos etapas", 3: "Tres etapas"}


def _step(title, *parts) -> str:
    """Arma el texto de un paso. `parts` son pares `(rótulo, texto)`; los vacíos no van."""
    lines = [f"RUTA A LA MEDIDA · {title}"]
    for label, text in parts:
        if not text:
            continue
        lines += ["PEGA ESTO:", "<<<", text, ">>>"] if label == "PEGA ESTO" else [f"{label}: {text}"]
    return "\n".join(lines)


def _values_line(q) -> str:
    return " · ".join(f"{o['n']} = {o['value']}" for o in q.get("options") or [])


_PART_WORDS = {2: ", segunda parte", 3: ", tercera parte"}


def _part_of(route, q) -> int:
    """Qué parte de su pregunta es esa fila. Varias filas de la tabla 3.3 llevan el mismo número (la 5 pregunta el
    alcance y, si es una parte, cuál): así el paso de cada una tiene su nombre. Cuenta las filas de ese número que
    ya tienen respuesta y van antes; «Otra cosa» vuelve a preguntar la misma fila, y esa vuelta es otra parte."""
    qid, num = q["id"], q.get("num")
    if num is None or qid not in _ROWS:
        return 1
    earlier = _ROWS[:_ROWS.index(qid)]
    part = 1 + sum(1 for row in earlier if QUESTIONS[row]["num"] == num and answer_of(route, row) is not None)
    return part + 1 if q.get("form") == "otra-cosa" else part


_SUCCESS_ASKED = ("exito", "exito-texto")           # las dos partes de la pregunta 7


def _question_step(route, q, signed_open=False, lead=(), apart=False) -> str:
    """El paso `pregunta` completo (9.2). `signed_open`: la respuesta abre una ruta y abrirla exige firma.

    `apart`: los cambios de esta ruta van a quedar preparados y sin aplicar (`changes_kept_apart`). Ahí la pregunta 7
    se hace siempre, sin ofrecer `--deduced`, y su bloque lo avisa: un criterio deducido de «quiero que lo arregles»
    no se puede cumplir con el sistema igual que antes.
    """
    qid, options = q["id"], q.get("options") or []
    apart = apart and qid in _SUCCESS_ASKED
    title = f"segunda vuelta, pregunta {q['i']} de {q['k']}" if q.get("num") is None else \
        f"pregunta {q['num']} de 10" + _PART_WORDS.get(_part_of(route, q), "")
    rule = ("REGLA", INTERVIEW_RULE)
    if q.get("form") == "otra-cosa":
        visible = " · ".join(f"{o['value']} = {o['label']}" for o in options if o["value"] != "otra-cosa")
        gap = "<etiqueta de la opción que elegiste>"                # lo único de un PEGA ESTO que completa el agente
        return _step(
            title,
            ("PARA TI", f"la persona eligió «Otra cosa». Lee su objetivo («{value_of(route, 'objetivo')}») y proponle la "
                        "opción de esta lista que más se le parezca, con una frase de por qué. No inventes opciones. "
                        f"El texto de PEGA ESTO trae un hueco, «{gap}»: complétalo tú con la etiqueta de la opción que "
                        "propones, antes de mostrárselo a la persona. " + _WANTED_HINT),
            ("OPCIONES", visible),
            ("PEGA ESTO", f"Por lo que me cuentas, lo más parecido que puedo hacer es: «{gap}». ¿Te sirve eso?"),
            ("DESPUÉS", "si dice que sí: encorelab medida answer necesitas <valor>. Si ninguna le sirve: encorelab "
                        "medida answer necesitas ninguna"),
            rule)
    if q.get("form") == "confirmar":
        value = value_of(route, "necesitas")
        return _step(
            title,
            ("PARA TI", f"de lo que la persona dijo salió que necesita «{_need_label(value)}». Eso lleva a una de las "
                        "seis rutas y cierra esta entrevista, así que confírmalo con ella antes. No respondas por "
                        "ella. " + _WANTED_HINT),
            ("PEGA ESTO", q["text"]),
            ("DESPUÉS", f"si dice que sí: encorelab medida answer necesitas {value}. Si dice que no: muéstrale la lista "
                        "de OPCIONES y guarda lo que elija con encorelab medida answer necesitas <valor>"),
            ("OPCIONES", " · ".join(f"{o['n']}. {o['label']}" for o in options)),
            ("VALORES", _values_line(q)),
            rule)
    signed = qid in _SIGNED or (qid == "objetivo" and signed_open)
    you = ["hazle esta pregunta a la persona."]
    if len(options) > 4:
        you.append("Son más de cuatro opciones: muéstralas como lista numerada en el chat, no en un menú.")
    elif options:
        you.append("Puedes usar el menú de preguntas de tu asistente.")
    if ((qid in FOLLOWUPS and qid != "objetivo-mal") or QUESTIONS.get(qid, {}).get("deducible")) and not apart:
        you.append(f"Si ya lo dijo con claridad, no preguntes: encorelab medida answer {qid} <valor> --deduced")
    if qid in _SIGNED:
        you.append("Esta respuesta es de la persona: usa --by human solo si ella respondió.")
    if qid == "objetivo":
        you.append(_FIRST_SAID)
        if signed_open:
            you.append("En este proyecto el agente decide solo: abrir una ruta a la medida lo pide la persona, por eso "
                       "el comando lleva --by human.")
            you.append("Hazla en el chat, sin menú. Hasta que guardes el objetivo, el kernel puede negarte el menú y "
                       "pedirte al terminar el turno que sigas con el ciclo: no sigas, la persona pidió la ruta a la "
                       "medida y esperas su respuesta.")
    elif qid == "tienes-aqui":
        you.append("Si la persona ya dijo que su sistema está en esta carpeta, no preguntes: encorelab medida answer "
                   "tienes sistema-aqui --deduced")
    elif qid == "necesitas":
        you.append(_WANTED_HINT)
    elif qid == "exito" and not apart:
        you.append("Si la persona ya dijo cómo va a saber que quedó bien, no preguntes: encorelab medida answer "
                   "exito-texto \"<lo que dijo>\" --deduced")
    arg = {"texto": "\"<lo que dijo, con sus palabras>\"", "varias": "<valor,valor>"}.get(q["kind"], "<valor>")
    if qid == "objetivo":                           # la primera pregunta: una sola indicación, en PARA TI y en REGLA
        arg, rule = "\"<lo que quiere lograr, con sus palabras>\"", ("REGLA", FIRST_RULE)
    return _step(title,
                 *(("PARA TI", line) for line in lead),
                 ("PARA TI", " ".join([*map(_sentence, you[:-1]), you[-1]])),
                 ("PEGA ESTO", question_text(route, q, EXITO_APART if apart and qid == "exito" else None)),
                 ("DESPUÉS", f"encorelab medida answer {qid} {arg}" + (" --by human" if signed else "")),
                 ("VALORES", _values_line(q)),
                 rule)


def correctable(route) -> list[str]:
    """Los ids que `answer` acepta corregir ahora, en «Esto entendí»: lo que esta ruta ya tiene respondido o deducido.

    Primero las preguntas de la entrevista, en su orden, y después las de la segunda vuelta que ya se respondieron en
    esta vuelta. Lo que el kernel guarda sin que sea una pregunta (`excluir`) no entra.
    """
    known, answered = _all_ids(), {a.get("id") for a in route["interview"]["answers"]}
    ids = [q for q in QUESTION_ORDER if q in answered and q in known]
    if _round_open(route):
        ids += [t for t in FOLLOWUPS if _followup(route, t) is not None]
    return ids


def _questions_line(route) -> str:
    """La línea PREGUNTAS de «Esto entendí»: `id = nombre` de cada pregunta que se puede corregir en esta ruta."""
    signed = " (con --by human)"
    return " · ".join(f"{q} = {LOG_WORDS[q]}{signed if q in _SIGNED else ''}" for q in correctable(route))


def _understood_step(route, applies=False) -> str:
    extras = " Si sobra algo de lo que se suma: encorelab medida answer extras nada" if value_of(route, "extras") else ""
    return _step(
        "esto entendí",
        ("PARA TI", "muéstrale esto a la persona antes de proponer nada. No lo resumas. Si la persona dijo qué quiere "
                    "recibir (por ejemplo, que le arregles algo) y no está anotado, guárdalo antes: encorelab medida "
                    "answer resultado <informe, plan o cambios> --deduced"),
        ("PEGA ESTO", understood_text(route, applies)),
        ("DESPUÉS", "si dice que está bien: encorelab medida propose. Si corrige algo: encorelab medida answer <id> "
                    "<valor> y mira otra vez el paso." + extras),
        ("PREGUNTAS", _questions_line(route)),
        ("REGLA", INTERVIEW_RULE))


def _unchanged_step(form, version, topics) -> str:
    """El paso `sin-cambio`: la ruta saldría igual a una rechazada, o sin etapas. Dice qué se puede cambiar.

    Cuando sale igual, la primera salida es seguir con las mismas etapas y el pedido de la persona (`SAME`): va en
    una lista numerada, con el motivo de su último rechazo. Sin etapas esa salida no existe.
    """
    same = form == "igual"
    commands = ["según lo que diga:"]
    for t in topics:
        values = t["values"]
        arg = f"\"{values[0]}\"" if t["topic"] == "objetivo" else \
            values[0] if len(values) == 1 else f"<{' o '.join(values)}>"
        commands.append(f"  encorelab medida answer {t['topic']} {arg}")
    commands += ["  Para armarla con otro equipo: encorelab medida propose --stages <agente,agente> (revísala antes con "
                 "encorelab medida check --stages <agente,agente>)",
                 f"  {STAGE_AGENTS}",
                 "  Para dejarla: encorelab medida leave --by human"]
    offer = next((t["can"] for t in topics if t["topic"] == SAME), None) if same else None
    can = [t["can"] for t in topics if t["can"] and t["topic"] != SAME]
    if offer:
        ask = "qué salida elige"
        block = ("Con lo que me dices, la ruta me sale igual a la que no te sirvió.\n"
                 "¿Qué hacemos? Estas son las salidas:\n"
                 f"1. {offer}.\n"
                 f"2. Cambiamos algo. Puedo: {_or([*can, 'armarla con otro equipo'])}.\n"
                 "3. La dejamos.")
    else:
        ask = "qué cambia"
        block = (("Con lo que me dices, la ruta me sale igual a la que no te sirvió." if same
                  else "Con lo que quitaste no me queda ninguna etapa.")
                 + f"\n¿Qué cambiamos? Puedo: {_or([*can, 'armarla con otro equipo'])}. Si prefieres, la dejamos.")
    return _step(
        "la ruta sale igual" if same else "no queda ninguna etapa",
        ("PARA TI", "no llames a propose. "
                    + (f"Con estas respuestas la ruta sale igual a la versión {version}, que la persona rechazó."
                       if same else "Con lo que la persona quitó no queda ninguna etapa.")
                    + f" Díselo y pregúntale {ask}. No elijas por ella. Si pide armarla con otro equipo, la "
                      "secuencia la propones tú con los agentes de la lista de DESPUÉS, y ella decide si la acepta "
                      "cuando la vea como propuesta. Esa lista trae nombres internos: no se la muestres."),
        ("PEGA ESTO", block),
        ("DESPUÉS", "\n".join(commands)),
        ("TEMAS", " · ".join(f"{t['topic']} = {', '.join(t['values'])}" for t in topics)),
        ("REGLA", INTERVIEW_RULE))


def _summary(names, need=None, applies=False) -> str:
    """La explicación de dos o tres líneas de una propuesta (se guarda en `versions[].summary`)."""
    texts = [ficha_text(n, need, applies) for n in names]
    parts = [f"{t['alias']} {t['why']}" for t in texts]
    end = f" Al final recibes {texts[-1]['delivers']}."
    if len(parts) == 1:
        return f"Una etapa: {parts[0]}.{end}"
    joined = f"Primero {parts[0]}; después {parts[1]}" + "".join(
        f"; {'al final' if i == len(parts) else 'después'} {p}" for i, p in enumerate(parts[2:], 3))
    return f"{_COUNT_WORDS.get(len(parts), f'{len(parts)} etapas')}. {joined}.{end}"


def _rows(names, need=None, applies=False) -> list[dict]:
    """Una fila por etapa. Un nombre que el catálogo de hoy no trae se salta, y las demás conservan su número."""
    rows = []
    for n, name in enumerate(names, 1):
        if name in FICHA_TEXT:
            text = ficha_text(name, need, applies)
            rows.append({"n": n, "agent": None if name == POR_DEFINIR else name, "alias": text["alias"],
                         "why": text["why"], "receives": text["receives"], "delivers": text["delivers"]})
    return rows


def _table(names, need=None, applies=False) -> list[str]:
    """La tabla de una propuesta: una fila por etapa, con los textos para la persona."""
    return _TABLE_HEAD + [f"| {r['n']} | {r['alias']} | {r['why']} | {r['receives']} | {r['delivers']} |"
                          for r in _rows(names, need, applies)]


def _applies(version) -> bool:
    """Esa propuesta se armó con el permiso para aplicar cambios ya dado (`versions[].applies`, clave opcional)."""
    return (version or {}).get("applies") is True


def _prep_words(route, names) -> str:
    """La preparación sin IA de esas etapas, en palabras simples y sin repetir: «hace… , busca… y mide…»."""
    need = value_of(route, "necesitas")
    steps = {step for name in names if name in FICHAS for step in FICHAS[name]["prep"]}
    if names and names[0] in FICHAS and need in NEEDS:
        steps |= set(NEEDS[need]["prep"])
    said = [words for step, words in PREP_SAYS.items() if step in steps]
    return _and(said) if said else ""


def _terms_lines(route) -> list[str]:
    """Para qué es la propuesta y con qué condiciones: el objetivo, el alcance y los límites que siguen vigentes.

    Con esto dos propuestas con huella distinta se leen distintas (ver `reads_as`).
    """
    def A(qid):
        return value_of(route, qid)
    lines = [f"Objetivo: «{A('objetivo') or ''}»."]
    if A("alcance") == "parte":
        lines.append(f"Alcance: solo «{A('alcance-parte') or ''}».")
    elif A("alcance") == "completo":
        lines.append("Alcance: todo el sistema.")
    limits, kept = A("limites") or [], []
    if "no-tocar" in limits:
        kept.append(f"No se toca: {A('no-tocar-cuales')}." if A("no-tocar-cuales") else "Hay partes que no se tocan.")
    if "tecnologia" in limits:
        kept.append("La tecnología no se cambia.")
    if "corta" in limits:
        kept.append("Va la versión corta.")
    return lines + ([" ".join(kept)] if kept else [])


def _names_of(stages) -> str:
    """Quiénes hacen esas etapas, como se le dicen a la persona. Sin ninguna que el catálogo conozca: texto vacío."""
    known = [FICHA_TEXT[name]["alias"] for name in stages if name in FICHA_TEXT]
    return _and(known) if known else ""


def changed_line(route, version) -> str | None:
    """«Cambió respecto de la anterior: …» de una propuesta que sigue a un rechazo. `None` en la primera.

    Compara la huella de esa versión con la de la última que la persona rechazó antes: el objetivo, las etapas que
    salen o entran, lo que se recibe y las condiciones. Si no cambió nada de eso, es la salida «mismas etapas»: lo
    que cambia es que los agentes reciben el pedido con que ella rechazó (va en el encargo de cada etapa).
    """
    versions = route.get("versions") or []
    at = next((i for i, v in enumerate(versions) if v is version), len(versions))
    before = next((v for v in reversed(versions[:at]) if v.get("status") == "rechazada"), None)
    if before is None:
        return None
    was, now_ = before.get("inputs") or {}, version.get("inputs") or {}
    old, new = reads_as(was), reads_as(now_)
    parts = []
    if old["objective"] != new["objective"]:
        parts.append("el objetivo es otro")
    gone = [name for name in old["stages"] if name not in new["stages"]]
    come = [name for name in new["stages"] if name not in old["stages"]]
    for names, one, many in ((gone, "sale", "salen"), (come, "entra", "entran")):
        known = [name for name in names if name in FICHA_TEXT]
        if known:
            parts.append(f"{one if len(known) == 1 else many} {_names_of(known)}")
    if not gone and not come:
        parts.append("las etapas son las mismas" if old["stages"] == new["stages"] else "cambió el orden de las etapas")
    if was.get("kind") != now_.get("kind") and now_.get("kind") in KIND_SHORT:
        parts.append(f"ahora recibes {KIND_SHORT[now_['kind']]}")
    if (old["scope"], old["part"]) != (new["scope"], new["part"]) and new["scope"]:        # cuál parte: lo dice «Alcance»
        parts.append("ahora se ve todo el sistema" if new["scope"] != "parte" else
                     "ahora se ve otra parte" if old["scope"] == "parte" else "ahora se ve solo una parte")
    if (old["limits"], old["untouched"]) != (new["limits"], new["untouched"]):
        parts.append("cambió lo que hay que respetar")
    moved = bool(old["mode"] and new["mode"] and old["mode"] != new["mode"])
    if moved:
        parts.append("cambió cómo se recorre")
    # Se lee igual que la rechazada (lo que mira `same_as_rejected`): solo pudo armarse con la salida «mismas etapas»
    if not moved and all(old[k] == new[k] for k in ("stages", "objective", "scope", "part", "limits", "untouched")):
        reason = before.get("reason")
        parts.append(f"ahora los agentes reciben tu pedido: «{reason}»" if reason
                     else "ahora los agentes reciben tu pedido")
    return f"Cambió respecto de la anterior: {'; '.join(parts)}."


def render_proposal(route) -> str:
    """El bloque para pegar de la última propuesta: explicación, avisos, tabla y la pregunta de cierre (9.4)."""
    version = _version(route)
    if version is None:
        return ""
    names, need = version["stages"], value_of(route, "necesitas")
    known = [name for name in names if name in FICHA_TEXT]
    applies = _applies(version)
    lines = ["Te propongo esta ruta:",
             version.get("summary") or (_summary(known, need, applies) if known else ""), *_terms_lines(route)]
    changed = changed_line(route, version)
    if changed:
        lines.append(changed)
    lines += [f"Aviso: {_sentence(notice)}" for notice in notices_today(version)]
    if POR_DEFINIR in names:
        lines.append(CHOICE_LINE)
    lines += ["", *_table(names, need, applies), ""]
    prep = _prep_words(route, names)
    if prep:
        lines.append(f"Antes de empezar, EncoreLab revisa tu sistema con un programa, sin IA: {prep}.")
    mode = value_of(route, "modo")
    if mode in MODE_SAYS and len(names) >= 2:
        lines.append(MODE_SAYS[mode])
    lines.append("¿La aceptas, quieres que la cambie, o la dejamos?")
    return "\n".join(lines)


def _outcome_step(route, signed_open=False, root=None) -> str:
    """Los dos desenlaces sin propuesta (9.5): una de las seis rutas, o «todavía no tengo una ruta». `root`: el
    proyecto, para escribir el comando de la ruta recomendada como va en su asistente (`slash_of`)."""
    after = ("DESPUÉS", _NEW_ROUTE + (" --by human" if signed_open else ""))
    if route.get("outcome") == "recomendacion":
        from . import routes
        rec = route["recommendation"]
        name = rec["route"]
        why = str(PLAIN_WHY.get(name) or rec.get("why") or "").rstrip(".")
        need = _lower_first(_need_label(value_of(route, "necesitas")))
        return _step(
            "te conviene una de las seis rutas",
            ("PARA TI", "la ruta a la medida termina aquí y no bloquea nada. Si la persona está de acuerdo, sigue con "
                        f"el ciclo normal de /encorelab y dile a La Brújula que la ruta es «{name}». Si pide el detalle "
                        f"de esa ruta, se lo muestras con: encorelab rutas {name}"),
            ("PEGA ESTO", f"Para {need} no armo una ruta a la medida: ya hay una ruta completa que lo hace mejor.\n"
                          f"Te recomiendo la ruta «{name}»: {routes.SCENARIOS[name]['title']}. "
                          f"{why[:1].upper()}{why[1:]}.\n"
                          f"Se empieza con {slash_of(root, rec.get('command') or routes.start_command(name))}. "
                          "Si quieres ver el detalle de esa ruta, pídemelo."),
            after)
    no_route = route.get("no_route") or {}
    # «sin-ficha» se dice con el texto de hoy: el que guardó una versión anterior traía un comando de terminal
    said = NO_ROUTE_TEXT["sin-ficha"] if no_route.get("why") == "sin-ficha" else no_route.get("text")
    if isinstance(said, str):                       # un archivo que no pasó por `answer` trae la marca sin llenar
        said = said.replace(SLASH_MARK, SLASH_BOTH)
    return _step("todavía no tengo una ruta",
                 ("PARA TI", "díselo tal cual y no improvises una ruta por tu cuenta. Si pide ver las seis rutas "
                             "completas, se las muestras con: encorelab rutas"),
                 ("PEGA ESTO", said),
                 after)


def _setup_hint(root) -> str:
    """Lo que la persona dijo al preparar el proyecto (`setup.json`), si dijo algo."""
    data = _setup_read(root) or {}
    return " ".join(str(data.get("objective_hint") or data.get("idea") or "").split())


def _earlier_routes(root, route):
    """Las rutas anteriores de este proyecto que se pueden leer: la del archivo y después las archivadas, de la más
    nueva a la más antigua."""
    if route is not None:
        yield route
    try:
        found = [(re.match(r"(\d+)\.json$", p.name), p) for p in (Path(root) / ARCHIVE_REL).iterdir()]
    except OSError:
        return
    for _, path in sorted(((int(m.group(1)), p) for m, p in found if m), reverse=True):
        try:
            data = json.loads(_read_bytes(path))
        except (OSError, ValueError, RecursionError):
            continue
        if not shape_problems(data):
            yield data


def _goal_of(route) -> str:
    return " ".join(str(value_of(route, "objetivo") or "").split())


def _said_before(root, route, hint) -> bool:
    """Ese texto es el objetivo de una ruta anterior de este proyecto: la del archivo o una de las archivadas.

    `objective_hint` lo escribe la ruta al aceptarse, pero también `encorelab init`: por eso se mira de dónde viene.
    """
    return any(_goal_of(data) == hint for data in _earlier_routes(root, route))


def _given_back(root, route) -> str:
    """El objetivo de la última ruta aceptada, si `setup.json` sigue como ella lo dejó al terminar o al dejarse.

    Esa ruta repuso el `objective_hint` que había antes (ver `_give_back`), así que lo último que la persona dijo que
    quería ya no está en `setup.json`: está en el archivo de esa ruta. Si alguien cambió `setup.json` después
    (preparó el proyecto de nuevo), o ninguna ruta guardó lo que había, texto vacío.
    """
    data = _setup_read(root)
    for earlier in _earlier_routes(root, route):
        before = earlier.get("before")
        was = before.get("objective_hint") if isinstance(before, dict) else None
        if isinstance(was, dict):                   # la última ruta que tomó el objetivo del proyecto
            same = data is not None and _was(data, "objective_hint") == {"existed": bool(was.get("existed")),
                                                                         "value": was.get("value")}
            return _goal_of(earlier) if same else ""
    return ""


def _now_possible(root, route) -> bool:
    """A esa ruta le faltaban los archivos del sistema, o la base de datos, y ahora la carpeta trae más que entonces."""
    why = (route.get("no_route") or {}).get("why")
    if why not in ("faltan-archivos", "sin-base"):
        return False
    then, found = route["detected"], detect(root)
    if why == "sin-base":
        return bool(found["database"]) and not then.get("database")
    return found["code_files"] > int(then.get("code_files") or 0)


def _first_question(root, route, state, said=None) -> dict:
    """La pregunta 1 de una ruta nueva: sin ruta, o cuando la anterior ya terminó o se dejó.

    `said` es el objetivo de la ruta anterior, cuando se ofrece partir de nuevo con él (lo que le faltaba ya está).
    """
    signed_open = decides_alone(state)
    q = {"id": "objetivo", "num": 1, "kind": "texto", "text": QUESTIONS["objetivo"]["text"], "options": [], "form": None}
    earlier = said or _given_back(root, route)      # lo de la ruta anterior sale de esa ruta, no de `setup.json`
    hint = earlier or _setup_hint(root)
    if hint and (earlier or _said_before(root, route, hint)):
        q["text"] = f"La vez anterior dijiste: «{hint}». ¿Es eso lo que quieres lograr ahora, o lo cambio?"
    elif hint:
        q["text"] = f"Al preparar el proyecto dijiste: «{hint}». ¿Es eso lo que quieres lograr, o lo cambio?"
    lead = []
    if route is not None:
        ended = "se dejó" if route["status"] == "abandonada" else "terminó"
        lead.append(f"la ruta anterior {ended} el {when(route.get('finished_at'))[:10]}. Esta pregunta empieza una "
                    "ruta nueva; la anterior se archiva.")
    if said:
        lead.append("lo que faltaba la vez anterior ya está en esta carpeta: ahora la ruta se puede armar.")
    return {"step": "pregunta", "text": _question_step(route, q, signed_open, lead), "question": q,
            "signature": signed_open}


def _blocking_step(route) -> str | None:
    """El paso de una ruta `aceptada` o `en-curso` (tabla 5.6): `detenida`, `etapa`, `resumen` o `empezar`.

    Es la única función que lo decide: la usan `next` (que arma el texto) y `status`, `check` y `mode` (que solo lo
    nombran). `None`: no hay etapa en curso ni pendiente. Esa forma es un archivo escrito a mano, que `load` ya da
    por dañado (`shape_problems`): aquí solo llega una ruta que no pasó por `load`.
    """
    stages = route.get("stages") or []
    running = next((s for s in stages if s.get("status") == "en-curso"), None)
    current = running or next((s for s in stages if s.get("status") == "pendiente"), None)
    if current is None:
        return None
    if current.get("stopped"):
        return "detenida"
    if running is not None:
        return "etapa"
    between = route["status"] == "en-curso" and route.get("mode") == "por-etapas"
    return "resumen" if between and any(s.get("status") == "hecha" for s in stages) else "empezar"


def _step_of(route) -> str | None:
    """El nombre del paso que toca (tabla 5.6), sin armar su texto. `None`: a esa ruta ya no le queda ningún paso
    (terminó y la persona ya dijo si quedó bien). Lo que `next` ofrece después es abrir otra ruta, no un paso de esta."""
    if route is None:
        return "pregunta"
    status = route["status"]
    if status == "entrevista":
        if pending_question(route) is not None:
            return "pregunta"
        res = preview(route)
        same = None if _same_stages(route) else same_as_rejected(route, fingerprint(route, res["stages"], res["kind"]))
        return "sin-cambio" if res["why"] == "sin-etapas" or same is not None else "entendido"
    if status == "propuesta":
        return "pregunta" if pending_question(route) is not None else "propuesta"
    if status in ROUTE_BLOCKING:
        return _blocking_step(route)
    if _confirm_pending(route):
        return "confirmar"
    if status == "terminada" and route.get("outcome") in ("recomendacion", "sin-ruta"):
        return route["outcome"]
    return None if status == "terminada" else "pregunta"


_LEAVE_HINT = "Para dejar la ruta: encorelab medida leave --by human"
_STOPPED_WAYS = ("Hay dos caminos: resolver lo que falta y seguir desde donde quedó, o dejar la ruta aquí. Lo que ya se "
                 "hizo no se pierde. ¿Qué prefieres?")      # se suma a lo que se le pega a la persona con la ruta detenida
# Lo mismo cuando la etapa no empezó por un error inesperado del programa (`run_prep`): ahí no hay nada que la
# persona pueda resolver, y las dos salidas de verdad son intentarlo otra vez o dejar la ruta.
_PREP_UNEXPECTED = "EncoreLab tuvo un error inesperado al preparar"     # así empieza el motivo que guarda la etapa
# Y así sigue: lo que viene después es el mensaje del error, tal cual lo dio el programa. A la persona se le muestra
# el motivo hasta aquí; el mensaje técnico va al agente, en PARA TI, por si alguien lo pide para revisarlo.
_PREP_DETAIL = " El detalle técnico, para quien lo revise: "
_DETAIL_YOU = "El mensaje técnico del error no va en el bloque. Si alguien lo pide para revisarlo, es este:"
# Un paso de la preparación que falla por un error esperado (el disco lleno, un archivo sin permiso) guarda su motivo
# con el nombre interno del paso y el mensaje del sistema, que puede venir en inglés: `_PREP_FAILED`. A la persona se
# le dice en simple, con las palabras que la propuesta usó para ese paso (`PREP_SAYS`); el mensaje va en PARA TI.
_PREP_FAILED = "la preparación «{paso}» falló: "
_PREP_FAILED_RE = re.compile(r"la preparación «([\w-]+)» falló: (.*)", re.S)
_PREP_FAILED_SAYS = "falló la revisión que EncoreLab hace antes de empezar"
_ERROR_WAYS = ("Fue un error de EncoreLab al preparar la etapa: no es algo que tengas que resolver tú. Hay dos caminos: "
               "intentarlo de nuevo, o dejar la ruta aquí. Lo que ya se hizo no se pierde. ¿Qué prefieres?")
# Las decisiones que se tomaron sin preguntar se le muestran a la persona en palabras, sin su código. Los comandos
# para verlas todas y para cambiar una son del agente: van en PARA TI, nunca en lo que ella lee.
_DECISIONS_YOU = ("Las decisiones que se tomaron sin preguntarle, con su id, se ven con: encorelab decide list. Una se "
                  "cambia solo si ella lo pide: encorelab decide review <id> --change \"<lo que ella dijo>\" --by human.")
# Por etapas, el «continuar» que vale es el que la persona escribe después de ver el resumen de la etapa: uno escrito
# antes (el que empezó la etapa que recién se cerró) no alcanza para la siguiente, y abrir una conversación nueva tampoco.
_SUMMARY_YOU = ("Muéstrale esto y termina el turno. Si la etapa se cerró en este mismo turno, no sigas: espera su "
                "«continuar». Cuando la persona escriba «continuar» después de ver este resumen: encorelab medida start.")
_STOPPED_YOU = ("la ruta quedó detenida y lo que sigue lo decide la persona, también cuando las etapas iban seguidas. "
                "Muéstrale esto (si el motivo es un mensaje técnico, dilo en simple) y termina el turno: no elijas "
                "por ella.")


def _next_blocking(root, agents_root, route, state) -> dict:
    """El paso de una ruta `aceptada` o `en-curso`: empezar, etapa, resumen o detenida (tabla 5.6)."""
    stages = route.get("stages") or []
    total = len(stages)
    rule = ("REGLA", MODE_RULE.get(route.get("mode"), MODE_RULE["por-etapas"]))
    step = _blocking_step(route)
    if step is None:                                # abierta y sin etapa que toque: un archivo escrito a mano
        raise Rejected(M_ROTA, 1)
    running = next((s for s in stages if s.get("status") == "en-curso"), None)
    current = running or next(s for s in stages if s.get("status") == "pendiente")
    n, alias = current.get("n"), current.get("alias")
    if step == "detenida":
        why = current["stopped"].get("why")
        # Detenida, la ruta espera a la persona en los dos modos (el hook deja preguntar y el Stop no empuja): la regla
        # de «seguidas», que manda no preguntar y seguir con la etapa siguiente, aquí diría lo contrario y no va.
        halt = () if route.get("mode") == "seguidas" else (rule,)
        if running is not None:
            # El motivo lo escribió un agente: primero se le quitan los nombres internos y después se corta. Al revés
            # podía quedar un pedazo de comando al final.
            said = current["stopped"].get("why_full")
            said = _person_words(said if isinstance(said, str) and said else why or _NO_REASON, _own_words(root))
            text = _step(f"ruta detenida en la etapa {n} de {total}",
                         ("PARA TI", _STOPPED_YOU),
                         ("PEGA ESTO", f"La etapa {n} ({alias}) quedó detenida: "
                                       f"{_full_stop(_cut(said, STOP_REASON_MAX))}\n{_STOPPED_WAYS}"),
                         ("DESPUÉS", f"Cuando se resuelva: encorelab medida start (retoma la etapa). {_LEAVE_HINT}"),
                         *halt)
        else:
            error = str(why or "").startswith(_PREP_UNEXPECTED)
            again = "Si quiere intentarlo de nuevo: encorelab medida start." if error else \
                "Cuando se resuelva: encorelab medida start (lo intenta de nuevo)."
            shown, _, detail = str(why).partition(_PREP_DETAIL) if error else (why, "", "")
            failed = _PREP_FAILED_RE.fullmatch(str(why))
            if failed:                              # un error esperado: en simple, y el mensaje del sistema, aparte
                says, detail = PREP_SAYS.get(failed.group(1)), failed.group(2)
                shown = _PREP_FAILED_SAYS + (f" (la que {says})" if says else "")
            text = _step(f"ruta detenida antes de la etapa {n} de {total}",
                         ("PARA TI", _STOPPED_YOU + (f" {_DETAIL_YOU} {_sentence(detail)}" if detail else "")),
                         ("PEGA ESTO", f"La etapa {n} ({alias}) no pudo empezar: {_sentence(shown)}\n"
                                       f"{_ERROR_WAYS if error else _STOPPED_WAYS}"),
                         ("DESPUÉS", f"{again} {_LEAVE_HINT}"),
                         *halt)
        return {"step": "detenida", "text": text, "stage": n, "why": why}
    if step == "etapa":
        brief = stage_brief(route, running, _out_name(root))
        return {"step": "etapa", "text": brief, "stage": n, "total": total, "agent": running.get("agent"), "brief": brief}
    if step == "resumen":
        last = [s for s in stages if s.get("status") == "hecha"][-1]
        decided = f" {_DECISIONS_YOU}" if (last.get("card") or {}).get("decisions") else ""
        text = _step(f"etapa {last.get('n')} de {total} cerrada",
                     ("PARA TI", f"{_SUMMARY_YOU}{decided}"),
                     ("PEGA ESTO", f"{render_stage_summary(root, route, last)}\nSigue la etapa {n} de {total}: {alias}. "
                                   "Escribe «continuar» cuando quieras seguir."),
                     ("DESPUÉS", "Cuando diga «continuar»: encorelab medida start"), rule)
        return {"step": "resumen", "text": text, "stage": last.get("n"), "next_stage": n, "total": total}
    done = [s for s in stages if s.get("status") == "hecha"]
    closed = done[-1] if done and route["status"] == "en-curso" else None
    if closed is not None:                          # etapas seguidas: la tarjeta de la que se cerró va como aviso
        decided = f" {_DECISIONS_YOU}" if (closed.get("card") or {}).get("decisions") else ""
        text = _step(f"sigue la etapa {n} de {total}",
                     ("PARA TI", "muéstrale esto a la persona como un aviso y no esperes su respuesta. Primero "
                                 f"escribe el bloque en el chat; después corre encorelab medida start.{decided}"),
                     ("PEGA ESTO", f"{render_stage_summary(root, route, closed)}\nAhora sigue la etapa {n} de {total}: "
                                   f"{alias}."), rule)
    elif route["status"] == "en-curso":             # en curso y sin etapa hecha: no hay tarjeta que mostrar
        text = _step(f"sigue la etapa {n} de {total}",
                     ("PARA TI", "no esperes a la persona. Empieza la etapa siguiente ahora: encorelab medida start."),
                     rule)
    else:
        text = _step("ruta aceptada, falta empezar",
                     ("PARA TI", f"la persona ya aceptó. Empieza la etapa {n} de {total} ahora: encorelab medida start"),
                     rule)
    return {"step": "empezar", "text": text, "stage": n, "total": total,
            "closed": closed.get("n") if closed is not None else None}


def _next_confirm(root, agents_root, route, state) -> dict:
    """El paso `confirmar`: resumen final y la pregunta `exito-final` (9.8)."""
    q = _question(route, "exito-final")
    decided = f" {_DECISIONS_YOU}" if route_decisions(root, route) else ""
    text = _step("ruta terminada, falta la confirmación",
                 ("PARA TI", f"muéstrale el resumen y hazle la pregunta final. La respuesta es de ella.{decided}"),
                 ("PEGA ESTO", f"{render_final(root, route)}\n\n{q['text']}"),
                 ("DESPUÉS", "encorelab medida answer exito-final <si, en-parte o no> --by human"))
    return {"step": "confirmar", "text": text, "question": q}


def _load(root) -> dict | None:
    """Como `load`, para las acciones: un archivo dañado es un rechazo con el mensaje que dice cómo salir."""
    try:
        return load(root)
    except DamagedRoute:
        raise Rejected(M_ROTA, 1) from None


# ------------------------------------------------------------------ acciones (secciones 5.1, 5.5 y 5.6)
def _project_route(root) -> tuple[str, str] | None:
    """La ruta del ciclo que este proyecto ya lleva, con su porqué: la del estado, la del brief o la que se eligió al
    prepararlo. Es lo mismo que marca `encorelab rutas`. `None` si todavía no tiene ninguna."""
    from . import routes
    found = _state(root).get("route")
    for name in ("brief.json", "setup.json"):
        if found in routes.SCENARIOS:
            break
        try:
            data = json.loads((Path(root) / ENCORE_DIR / name).read_bytes())
        except (OSError, ValueError):
            continue
        found = data.get("route") if isinstance(data, dict) else None
    return (found, "es la ruta que este proyecto ya lleva") if found in routes.SCENARIOS else None


def guard(root, agents_root, action, qid=None) -> None:
    """La puerta común: corre antes de cualquier acción y lanza el primer rechazo que calce. No escribe nada."""
    root = Path(root)
    if not (root / ENCORE_DIR / "state.json").is_file():
        from .agents.installer import location_problem
        missing = M_NOINIT_STATUS if action == "status" else M_NOINIT
        raise Rejected(location_problem(root) or missing, 1, {"initialized": False})
    if action == "status":
        return
    if not registry_names(agents_root):
        if action == "leave" and (route_state(root) or {}).get("status") in ROUTE_OPEN:
            return                                  # dejar una ruta abierta no necesita agentes, y es la única salida
        from . import routes
        route, why = _project_route(root) or routes.recommend(detect(root)["code_files"] > 0)
        raise Rejected(M_NOCAT.format(ruta=route, por_que=why), 1)
    try:
        current = load(root)
    except DamagedRoute:
        if action == "leave":
            return
        raise Rejected(M_ROTA, 1) from None
    state = _state(root)
    if cycle_started(state) and action in ("next", "answer", "propose", "accept", "redo"):
        if current is not None and _confirm_pending(current) and \
                (action == "next" or (action == "answer" and qid == "exito-final")):
            return                                  # decir si quedó bien se puede aunque el ciclo ya haya empezado
        text = M_CICLO.format(fase=state.get("phase"))
        if current is not None and current["status"] in ROUTE_DRAFT:
            text += M_CICLO_DRAFT
        raise Rejected(text, 1)


def next_step(root, agents_root) -> dict:
    """El paso que toca, con el texto que el agente sigue y le pega a la persona. Nunca escribe."""
    root = Path(root)
    route, state = _load(root), _state(root)
    status = route["status"] if route else None
    signed_open = decides_alone(state)
    if status == "entrevista":
        allowed = edits_allowed(root)
        q = pending_question(route, allowed, slash_route(root))
        if q is not None:
            apart = q["id"] in _SUCCESS_ASKED and changes_kept_apart(route, allowed)
            extra = {"step": "pregunta", "text": _question_step(route, q, apart=apart), "question": q}
        else:
            res = preview(route, allowed)
            # Con `answer mismas si` la persona ya eligió seguir con las mismas etapas: el paso no se repite
            same = None if _same_stages(route) else same_as_rejected(route, fingerprint(route, res["stages"], res["kind"]))
            if res["why"] == "sin-etapas" or same is not None:
                form = "sin-etapas" if res["why"] == "sin-etapas" else "igual"
                topics, reason = change_topics(route), None
                if form == "igual":                 # la salida nueva va primera: mismas etapas, con su pedido
                    reason = (_rejected(route) or {}).get("reason")
                    topics = [{"topic": SAME, "values": ["si"], "can": same_offer(reason)}, *topics]
                extra = {"step": "sin-cambio", "text": _unchanged_step(form, same, topics), "form": form,
                         "version": same if form == "igual" else None, "topics": topics}
            else:
                extra = {"step": "entendido", "text": _understood_step(route, allowed),
                         "inputs": inputs_of(route, allowed), "preview": res}
    elif status == "propuesta":
        version, q = _proposed(route) or {}, pending_question(route)     # sin versión: un archivo escrito a mano
        number = version.get("n")
        if q is not None:
            extra = {"step": "pregunta", "text": _question_step(route, q), "question": q, "version": number}
        else:
            permission = "".join(f" {words}" for notice, words in PERMISSION_YOU.items()
                                 if notice in notices_today(version))
            text = _step(f"propuesta {number}" if number else "propuesta",
                         ("PARA TI", "muéstrale la propuesta completa, con la tabla. No la aceptes por ella."
                                     + permission),
                         ("PEGA ESTO", render_proposal(route)),
                         ("DESPUÉS", _PROPOSAL_NEXT),
                         ("REGLA", INTERVIEW_RULE))
            extra = {"step": "propuesta", "text": text, "version": number,
                     "rows": _rows(version.get("stages") or [], value_of(route, "necesitas"), _applies(version))}
    elif status in ROUTE_BLOCKING:
        extra = _next_blocking(root, agents_root, route, state)
    elif route is not None and _confirm_pending(route):
        extra = _next_confirm(root, agents_root, route, state)
    elif status == "terminada" and route.get("outcome") == "recomendacion":
        extra = {"step": "recomendacion", "text": _outcome_step(route, signed_open, root),
                 "recommendation": route["recommendation"]}
    elif status == "terminada" and route.get("outcome") == "sin-ruta" and not cycle_started(state) \
            and _now_possible(root, route):
        extra = _first_question(root, route, state, said=value_of(route, "objetivo"))
    elif status == "terminada" and route.get("outcome") == "sin-ruta":
        extra = {"step": "sin-ruta", "text": _outcome_step(route, signed_open), "no_route": route["no_route"]}
    else:
        extra = _first_question(root, route, state)
    return {"ok": True, "action": "next", "status": status, **extra}


def _shown(route, qid, value, edits=False) -> str:
    """Cómo se le repite al agente lo que quedó guardado: la etiqueta de la opción, o el texto. `edits`: como en
    `pending_question`."""
    if edits and value == "cambios" and qid in _RESULT_ASKED:
        return RESULT_APPLIED
    if qid == SAME:
        return _label(SAME_OPTIONS, value)
    if isinstance(value, list):
        if qid == "extras":
            return ", ".join(_label([(e[0], e[1]) for e in ADDABLE.get(value_of(route, "necesitas"), ())], v)
                             for v in value) or "nada"
        return ", ".join(_label(QUESTIONS[qid]["options"], v) for v in value)
    if qid in FOLLOWUPS:
        return FICHA_TEXT[value]["short"] if qid == "quitar" and value in FICHA_TEXT else \
            _label([*FOLLOWUPS[qid]["options"], *QUESTIONS["resultado"]["options"],
                    *((e[0], e[1]) for group in ADDABLE.values() for e in group)], value)
    if qid == "necesitas":
        return _need_label(value)
    if qid == "renovar-final":
        from . import routes
        return _label(routes.WANTS, value)
    return _label(QUESTIONS[qid]["options"], value) if QUESTIONS[qid]["options"] else str(value)


def do_answer(root, agents_root, qid, raw, deduced=False, by=None, via=None) -> dict:
    """Guarda una respuesta de la entrevista. `answer objetivo` sin ruta abierta archiva la anterior y abre una nueva."""
    root = Path(root)
    with _route_lock(root):
        route, state = _load(root), _state(root)
        status = route["status"] if route else None
        confirming = qid == "exito-final" and route is not None and _confirm_pending(route)
        if status in ROUTE_BLOCKING:
            raise _t(3)
        if status in ROUTE_DRAFT or confirming:
            allowed = edits_allowed(root)
            apart = bool(deduced) and qid in _SUCCESS_ASKED and changes_kept_apart(route, allowed)
            # ¿Es esta la respuesta con que se sabe que los cambios van a quedar sin aplicar? Se mira solo aquí, al
            # responder: un archivo de ruta que ya trae el criterio deducido sigue cargando como estaba.
            turns = status == "entrevista" and qid not in _SUCCESS_ASKED and not changes_kept_apart(route, allowed)
            res = record_answer(route, qid, raw, deduced, by, via, apart)
            if turns and route["status"] == "entrevista" and changes_kept_apart(route, allowed):
                # Si el agente ya había deducido cómo saber que quedó bien, eso deja de valer: con el sistema igual
                # que antes, la pregunta 7 se le hace a la persona (lo mismo que rechaza `T["31c"]`).
                gone = [q for q in _SUCCESS_ASKED if (answer_of(route, q) or {}).get("source") == "deducida"]
                for q in gone:
                    _drop(route, q)
                res["cleared"] = sorted({*res["cleared"], *gone}, key=_question_order)
        elif qid != "objetivo":
            raise _t(1) if route is None else _t(4, acabo=_ENDED[status])
        else:                                       # abre una ruta: todo se revisa antes de archivar la anterior
            if not str(raw or "").strip():
                raise _t(30, id=qid)
            if deduced:
                raise _t(31, id=qid)
            _clean_text(qid, raw)
            signed_open = decides_alone(state)
            if signed_open and by != "human":
                raise Rejected(M_SOLO_PERSONA.format(acto=ACTO["objetivo"]), 2)
            route = new_route(root, agents_root)
            if signed_open:
                route["events"][0].update(by="human", via=via)
            res = record_answer(route, qid, raw)
        if route.get("no_route") and isinstance(route["no_route"].get("text"), str):       # lo que el texto deja por llenar
            route["no_route"]["text"] = route["no_route"]["text"].replace("{salida}", _out_name(root)).replace(
                SLASH_MARK, slash_route(root))
        save(root, route)
    if qid == "exito-final":                        # la ruta quedó cerrada: se despide, y no hay paso siguiente
        text = (f"✓ anotado: {_shown(route, qid, res['value'])}\n\n"
                f"{farewell_step(route, res['value'], cycle_started(state), slash_route(root))}")
        return {"ok": True, "action": "answer", "status": route["status"], "step": "terminada", "text": text,
                "id": qid, "value": res["value"], "cleared": res["cleared"], "final": res["final"], "next": None}
    nxt = next_step(root, agents_root)
    text = f"✓ {qid}: {_shown(route, qid, res['value'], edits_allowed(root))}"
    # Todo lo que se borró, se vuelva a preguntar o no: qué se pregunta ahora lo dice el paso que sigue.
    if res["cleared"]:
        text += f"\n  Dejaron de valer estas respuestas, porque dependían de esta: {', '.join(res['cleared'])}."
        if any(q in _SIGNED for q in res["cleared"]):       # una firmada no se repite: si vuelve, la responde ella
            text += f"\n  {_ASK_AGAIN}"
    text += f"\n\n{nxt['text']}"
    return {"ok": True, "action": "answer", "status": route["status"], "step": nxt["step"], "text": text,
            "id": qid, "value": res["value"], "cleared": res["cleared"], "final": res["final"], "next": nxt}


_CLOSED_YOU = ("la ruta quedó cerrada. Muéstrale este bloque y termina el turno: no agregues comandos, rutas de archivo "
               "ni pasos tuyos.")
# Con el ciclo ya empezado no se puede armar otra ruta (`M_CICLO`): el bloque no la ofrece, y el agente sabe por qué
_CLOSED_CYCLE = ("El ciclo completo de este proyecto ya empezó: otra ruta a la medida se arma cuando el ciclo concluya. "
                 "Si después ella quiere seguir con el ciclo: encorelab resume")


def prepared_where(route) -> str | None:
    """Dónde quedaron los cambios que la ruta dejó preparados y sin aplicar, para decírselo a la persona:
    «<carpeta>/: <archivos>». `None` si no quedó ninguno."""
    diffs = list(dict.fromkeys(d for s in route.get("stages") or [] for d in _prepared_of(s)))
    if not diffs:
        return None
    try:
        folder = posixpath.commonpath([posixpath.dirname(d) for d in diffs])
    except ValueError:                              # rutas que no se pueden comparar: se nombran enteras
        folder = ""
    if not folder:
        return f"la carpeta del proyecto: {_and(diffs)}"
    return f"{folder}/: {_and(posixpath.relpath(d, folder) for d in diffs)}"


def farewell_step(route, met, cycle=False, slash=None) -> str:
    """El paso que despide la ruta cuando la persona ya dijo si quedó bien: lo que se le muestra, y nada más.

    `cycle`: el ciclo del proyecto ya empezó. Ahí otra ruta a la medida no se puede armar todavía, y el bloque no la
    ofrece. Sin criterio (se dejó para el final) la pregunta fue si le sirvió, y se anota con esas palabras.
    `slash`: el comando que abre otra ruta, como se escribe en el asistente del proyecto (`slash_route`).
    """
    slash = slash or SLASH_BOTH
    criterion = (route.get("success") or {}).get("criterion")
    noted = f"Anotado: {(_MET_WORDS if criterion else _SERVED_WORDS)[met]}."
    where = prepared_where(route)
    kept = [f"Los cambios siguen preparados en {where}. Tu código sigue igual hasta que alguien los aplique."] \
        if where else []
    if met == "si":
        lines = [f"{noted} La ruta quedó cerrada.", *kept]
        if not cycle:
            lines.append(f"Si quieres otra ruta a tu medida, escribe {slash}.")
    else:
        again = "" if cycle else f" Si quieres, te armo otra ruta con lo que faltó: escribe {slash} y cuéntame."
        lines = [noted, *kept, f"La ruta quedó cerrada.{again}"]
    return _step("ruta cerrada",
                 ("PARA TI", _CLOSED_YOU + (f" {_CLOSED_CYCLE}" if cycle else "")),
                 ("PEGA ESTO", "\n".join(lines)))


def _bad_sequence(reasons) -> Rejected:
    """T9: la secuencia pedida a mano no sirve, con una línea por razón."""
    code, head = T[9]
    return Rejected("\n".join([head, *(f"  - {r}" for r in reasons), STAGE_AGENTS]), code, {"reasons": list(reasons)})


def do_propose(root, agents_root, stages=None) -> dict:
    """Arma una versión de la ruta: la del motor o, después de un rechazo, la secuencia que pide el agente."""
    root = Path(root)
    with _route_lock(root):
        route = _load(root)
        _by_state("propose", route)
        allowed = edits_allowed(root)
        inp = inputs_of(route, allowed)
        if stages is not None and _rejected(route) is None:
            raise _t(8)
        pending = pending_question(route)
        if pending is not None:
            raise _t(6, id=pending["id"])
        if stages is not None:
            names, reasons = check_stages(stages, agents_root, inp["has_system"], inp["database"], manual=True,
                                          part=inp["part"])
            if reasons:
                raise _bad_sequence(reasons)
            fp = fingerprint(route, names, manual_kind(names))
            same = same_as_rejected(route, fp)
            if same is not None:
                raise _t("7m", n=same)
            notices = manual_notices(route, names, allowed)
            origin, rule, outcome = "agente", "manual", "ruta-con-aviso" if notices else "ruta"
        else:
            res = build_route(inp)
            if not res["stages"]:
                raise _t(33)
            names, reasons = check_stages(res["stages"], agents_root, inp["has_system"], inp["database"])
            if reasons:
                raise _t(35, razones="; ".join(reasons))
            fp = fingerprint(route, names, res["kind"])
            same = same_as_rejected(route, fp)
            if same is not None and not _same_stages(route):       # con `answer mismas si` sí se arma: ella lo eligió
                raise _t(7, n=same)
            origin, rule, outcome, notices = "motor", res["rule"], res["outcome"], res["notices"]
        # Con el permiso ya dado, el resumen y la tabla dicen «aplica», no «prepara» (lo mismo que avisa `N_APLICA`)
        applies = allowed and any(name in APPLY_TEXT for name in names)
        version = {"n": len(route["versions"]) + 1, "status": "propuesta", "origin": origin, "outcome": outcome,
                   "rule": rule, "stages": list(names), "inputs": fp, "notices": list(notices),
                   "summary": _summary(names, inp["need"], applies), "terms": _terms_lines(route),
                   "proposed_at": now(), "reason": None, "decided_at": None, "accepted_by": None,
                   "accepted_via": None, "rejected_by": None, "rejected_via": None}
        if applies:                                 # clave opcional: sin ella la tabla se lee como siempre
            version["applies"] = True
        route["versions"].append(version)
        route.update(status="propuesta", outcome=outcome)
        add_event(route, "proposed", version=version["n"], origin=origin)
        refresh(route)                              # lo que se omite se cuenta ahora con las etapas de esta versión
        version["inputs"]["mode"] = value_of(route, "modo")
        save(root, route)
    nxt = next_step(root, agents_root)
    return {"ok": True, "action": "propose", "status": route["status"], "step": nxt["step"],
            "text": f"✓ propuesta {version['n']} armada\n\n{nxt['text']}", "version": version["n"],
            "stages": version["stages"], "outcome": outcome, "notices": version["notices"], "next": nxt}


def _running(route) -> dict:
    """La etapa en curso; sin ruta, sin etapas o sin ninguna en curso, el rechazo de la tabla (T18, T17 o T11)."""
    _by_state("close", route)
    stage = next((s for s in route.get("stages") or [] if s.get("status") == "en-curso"), None)
    if stage is None:
        raise _t(18)
    return stage


def _check_close(root, agents_root, route, handoff) -> dict:
    """`check --handoff`: ensaya el cierre de la etapa en curso sin cerrarla."""
    stage = _running(route)
    h, _, problem = _read_handoff(root, handoff)
    reasons = [problem] if problem else close_reasons(root, route, stage, h)
    if reasons:
        text = "\n".join(["✗ el cierre no pasaría:", *(f"  - {r}" for r in reasons)])
    elif h.get("status") in _HALTING:               # no cerraría: dejaría la etapa detenida
        text = f"✓ el cierre pasaría: el handoff dice {h['status']}, así que la etapa quedaría detenida, no cerrada"
    else:
        text = "✓ el cierre pasaría"
    names = [s.get("agent") or POR_DEFINIR for s in route.get("stages") or []]
    out = {"ok": not reasons, "action": "check", "status": route["status"], "step": _step_of(route), "text": text,
           "stages": names, "weight": weight_of(names), "reasons": reasons}
    if reasons:
        out["code"] = 1
    return out


def do_check(root, agents_root, stages=None, handoff=None) -> dict:
    """Revisa, sin guardar nada: la ruta contra el catálogo de hoy, una secuencia pedida a mano o un cierre."""
    root = Path(root)
    route = _load(root)
    status = route["status"] if route else None
    if handoff is not None:
        return _check_close(root, agents_root, route, handoff)
    if stages is not None:                          # no necesita ruta: con una abierta usa sus respuestas
        if status in ROUTE_OPEN:
            inp = inputs_of(route)
            has_system, database, part = inp["has_system"], inp["database"], inp["part"]
        else:
            found = detect(root)
            has_system, database, part = found["code_files"] > 0, found["database"], None
        names, reasons = check_stages(stages, agents_root, has_system, database, manual=True, part=part)
        if reasons:
            raise _bad_sequence(reasons)
    else:
        _by_state("check", route)
        if status == "entrevista":
            asked = preview(route)["stages"]
        elif status == "propuesta":
            asked = (_proposed(route) or {}).get("stages") or []
        else:
            asked = [s.get("agent") or POR_DEFINIR for s in route.get("stages") or []]
        inp = inputs_of(route)
        names, reasons = check_stages(asked, agents_root, inp["has_system"], inp["database"])
        if not asked:
            reasons = ["todavía no hay ninguna etapa que revisar: mira el paso que toca con encorelab medida next"]
    if reasons:
        text = "\n".join(["✗ la ruta no calza con el catálogo de hoy:", *(f"  - {r}" for r in reasons)])
    else:
        text = (f"✓ la ruta calza con el catálogo de hoy: {count(len(names), 'una etapa', 'etapas')}, "
                f"{count(weight_of(names), 'un agente', 'agentes')}")
    out = {"ok": not reasons, "action": "check", "status": status, "step": _step_of(route), "text": text,
           "stages": names, "weight": weight_of(names), "reasons": reasons}
    if reasons:
        out["code"] = 1
    return out


REASON_MAX = 600                                # el motivo de `redo` y de `leave`: el mismo tope que el objetivo
SUMMARY_MAX = 400                               # lo que hizo una etapa, en su resumen: se corta con `_cut`
PREP_ERROR_MAX = 200                            # el detalle técnico de un error inesperado al preparar una etapa


def _reason(raw) -> str:
    """El motivo que escribió la persona, en una línea. Uno más largo que `REASON_MAX` se rechaza."""
    text = " ".join(writable(raw).split())
    if len(text) > REASON_MAX:
        raise Rejected(f"el motivo es muy largo ({len(text)} caracteres): resúmelo en {REASON_MAX} o menos", 2)
    return text


def do_redo(root, agents_root, reason, by, via) -> dict:
    """La persona pide otra propuesta: la versión queda rechazada con su motivo y empieza la vuelta siguiente."""
    root = Path(root)
    reason = _reason(reason)
    with _route_lock(root):
        route = _load(root)
        _by_state("redo", route)
        if not reason:
            raise _t(24)
        if by != "human":
            raise Rejected(M_SOLO_PERSONA.format(acto=ACTO["redo"]), 2)
        version = _proposed(route)
        if version is None:                         # estado `propuesta` sin versión: no hay nada que rechazar
            raise _t(12)
        version.update(status="rechazada", reason=reason, decided_at=now(), rejected_by="human", rejected_via=via)
        rounds = route.get("round")                 # un valor que no es un número vale como la primera vuelta
        route.update(status="entrevista", outcome=None, round=(rounds if type(rounds) is int else 1) + 1)
        route["interview"]["base"] = {"round": route["round"],
                                      "answers": {k: copy.deepcopy(answer_of(route, k)) for k in FOLLOWUP_KEYS}}
        add_event(route, "rejected", version=version["n"], by="human", via=via)
        refresh(route)
        save(root, route)
    nxt = next_step(root, agents_root)
    return {"ok": True, "action": "redo", "status": route["status"], "step": nxt["step"],
            "text": f"✓ versión {version['n']} rechazada: «{reason}»\n\n{nxt['text']}", "version": version["n"],
            "round": route["round"], "next": nxt}


def do_accept(root, agents_root, by, via) -> dict:
    """La persona acepta la propuesta: se suman los agentes que falten, queda el contexto y la ruta pasa a `aceptada`."""
    from . import decisions
    root = Path(root)
    with _route_lock(root):
        route = _load(root)
        _by_state("accept", route)
        if by != "human":
            raise Rejected(M_SOLO_PERSONA.format(acto=ACTO["accept"]), 2)
        version = _proposed(route)
        if version is None:                         # estado `propuesta` sin versión: no hay nada que aceptar
            raise _t(12)
        inp = inputs_of(route)
        names, reasons = check_stages(version["stages"], agents_root, inp["has_system"], inp["database"],
                                      manual=version.get("origin") == "agente", part=inp["part"])
        if reasons:
            raise Rejected("la propuesta ya no calza con el catálogo de hoy: " + "; ".join(reasons), 1)
        for before, today in zip(version["stages"], names):
            if before != today:
                add_event(route, "renamed", **{"from": before, "to": today})
        version["stages"] = list(names)
        modes = _modes(route)
        if len(names) < 2:
            mode = "por-etapas"
        elif len(modes) == 1:
            mode = modes[0]
        else:                                       # entre los dos modos elige la persona, nunca el kernel
            mode = value_of(route, "modo")
            if mode not in ROUTE_MODES:
                raise _t(37)
        wanted: list[str] = []
        for name in names:
            wanted += CHOICE_FROM if name == POR_DEFINIR else (name, *FICHAS[name]["includes"],
                                                               *FICHAS[name]["also_install"])
        try:
            installed = ensure_installed(root, agents_root, list(dict.fromkeys(wanted)))
        except OSError as e:
            raise Rejected(f"no pude instalar los agentes de la ruta: {e}", 1) from None
        version.update(status="aceptada", accepted_by="human", accepted_via=via, decided_at=now())
        route.update(accepted=version["n"], mode=mode, status="aceptada", outcome=version["outcome"])
        route["stages"] = materialize(route, names, _out_name(root))
        route["success"]["criterion"] = chosen_criterion(route, _applies(version))     # como lo dijo esa propuesta
        add_event(route, "accepted", version=version["n"], by="human", via=via)
        if installed:
            add_event(route, "installed", teams=installed)
        write_context_block(root, route)            # primero lo que puede rechazarse: todavía no se escribió nada
        was = set_objective_hint(root, value_of(route, "objetivo"))
        if was is not None:                         # lo que había en `setup.json`: se repone al terminar o al dejarla
            route["before"] = {"objective_hint": was}
        save(root, route)
        decisions._log(root, f"ruta a la medida aceptada: {_stage_names(route)}")
    nxt = next_step(root, agents_root)
    text = f"✓ ruta aceptada (versión {version['n']}): {count(len(names), 'una etapa', 'etapas')}"
    if len(names) >= 2:
        text += f" · cómo se recorre: {MODE_LABEL[mode]}"
    if installed:
        text += f"\n  Agentes instalados: equipo {', '.join(installed)}"
    return {"ok": True, "action": "accept", "status": route["status"], "step": nxt["step"],
            "text": f"{text}\n\n{nxt['text']}", "version": version["n"], "mode": mode, "installed": installed,
            "next": nxt}


def _prior_delivery(route, stage, names) -> str | None:
    """La entrega con uno de esos nombres de archivo que dejó la etapa anterior más cercana, como la anotó su tarjeta."""
    before = [s for s in route.get("stages") or [] if (s.get("n") or 0) < (stage.get("n") or 0)]
    for prior in reversed(before):
        for rel in (prior.get("card") or {}).get("artifacts") or []:
            if rel.rsplit("/", 1)[-1] in names:
                return rel
    return None


def _bug_to_fix(route, stage) -> str | None:
    """El `bug.md` que registró la etapa anterior, si esta etapa es la que lo corrige. Es el único que cuenta al cerrar."""
    if stage.get("agent") != "encore-debugger-fix":
        return None
    return _prior_delivery(route, stage, ("bug.md",))


def _prepare_stage(root, agents_root, route, stage, units) -> str | None:
    """Pasos 4 a 9 de `do_start` (8.2). Devuelve por qué la etapa no puede empezar, o `None` si quedó lista.

    Un rechazo de `units_for` sale tal cual: es un rechazo normal, que el agente resuelve con `--units`.
    """
    from .agents.registry import current_name
    root = Path(root)
    today = current_name(stage["agent"])
    if today != stage["agent"]:
        add_event(route, "renamed", **{"from": stage["agent"], "to": today})
        stage["agent"] = today
    ficha = FICHAS.get(today)
    if ficha is None or today not in registry_names(agents_root):
        return f"necesita a {today}, que ya no viene en este catálogo de EncoreLab"
    try:
        teams = ensure_installed(root, agents_root, [today, *ficha["includes"], *ficha["also_install"]])
    except OSError as e:
        return f"no pude instalar los agentes de la etapa: {e}"
    if teams:
        add_event(route, "installed", teams=teams)
    try:
        run_prep(root, route, stage)
    except Rejected as e:
        return e.message
    brief = stage["brief"]
    if any("{unidades}" in value for _, _, value in ficha["seed"]):
        stage["units"] = units_for(root, value_of(route, "alcance-parte"), units)
        brief = brief.replace("{unidades}", ", ".join(stage["units"]))
    if "{oportunidad}" in brief or "{contexto}" in brief:
        context, opportunity = _opportunity(root, stage)
        if opportunity is None and today == "encore-performance":
            brief = brief.replace(_PERF_WORK, _PERF_OWN)        # sin oportunidad de costo: la define desde el objetivo
        elif opportunity is None:
            return f"el inventario no trae ninguna oportunidad para {stage['alias']}"
        brief = brief.replace("{contexto}", context).replace("{oportunidad}", str(opportunity or ""))
    if "{bug}" in brief:
        found = _prior_delivery(route, stage, tuple(k for k in BUG_WORK if k))
        kind = found.rsplit("/", 1)[-1] if found else None
        brief = brief.replace("{bug}", BUG_WORK[kind].replace("{archivo}", found or ""))
    stage["brief"] = brief.replace("{permiso}", PERMISO_TEXT[edits_allowed(root)])
    had = progress_was(root, stage)                 # antes de sembrar: la siembra ya anota avance en `resume.json`
    seeded = seed(root, route, stage, stage["units"])
    state, out = _state(root), _out_name(root)
    changed = [_fill_path(data, out) for what, data in ficha["closes_with"] if what == "changed"]
    stage["before"] = {"forward": (root / str(state.get("forward_folder") or DEFAULT_FORWARD)).exists(),
                       "files": {rel: sha256_of(root / rel) for rel in changed},
                       "progress": had}             # lo que `resume` mostraba de sus agentes: se repone igual que lo sembrado
    if seeded:
        stage["before"]["seeds"] = seeded           # lo que había en `state.json`: se repone al terminar o al dejarla
    if any(what == "result" for what, _ in ficha["closes_with"]):
        stage["before"]["tree"] = tree_signature(root)      # la etapa puede cambiar código: se compara al cerrar
    return None


def do_start(root, agents_root, units=None) -> dict:
    """Empieza la etapa que toca: prepara sin IA, siembra lo que la ficha pide y devuelve el encargo (8.2)."""
    from . import decisions
    root = Path(root)
    with _route_lock(root):
        route = _load(root)
        _by_state("start", route)
        stages, out = route.get("stages") or [], _out_name(root)
        total = len(stages)
        stage = next((s for s in stages if s.get("status") == "en-curso"), None)
        repeated = stage is not None
        why = None
        if repeated:                                # el mismo encargo: no se prepara ni se siembra de nuevo
            if stage.get("stopped"):
                stage.update(stopped=None, resumed_at=now())
                add_event(route, "stage-resume", n=stage["n"])
                save(root, route)
        else:
            stage = next((s for s in stages if s.get("status") == "pendiente"), None)
            if stage is None:
                raise _t(17)
            if not stage.get("agent"):              # sin fijar: el cierre de la etapa anterior no pasó por el kernel
                raise Rejected(M_ROTA, 1)
            why = _prepare_stage(root, agents_root, route, stage, units or None)
            if why is None:
                stage.update(stopped=None, started_at=now(), status="en-curso")
                route["status"] = "en-curso"
                add_event(route, "stage-start", n=stage["n"], agent=stage["agent"])
            else:                                   # no es un rechazo: la ruta queda detenida y decide la persona
                stage["stopped"] = {"at": now(), "status": "no-empezo", "handoff": None, "why": why}
                add_event(route, "stage-stopped", n=stage["n"], status="no-empezo", handoff=None)
            save(root, route)
            if why is None:
                decisions._log(root, f"ruta a la medida: empieza la etapa {stage['n']} de {total} ({stage['agent']})")
    nxt = next_step(root, agents_root)
    res = {"ok": why is None, "action": "start", "status": route["status"], "step": nxt["step"], "text": "",
           "stage": stage["n"], "total": total, "agent": stage["agent"], "prep_done": list(stage.get("prep_done") or []),
           "repeated": repeated, "brief": None, "stopped": why is not None, "why": why, "next": nxt}
    if why is not None:                             # el paso «ruta detenida» va entero: el agente lo tiene a mano
        res.update(code=1, text=f"RUTA DETENIDA antes de empezar la etapa {stage['n']} de {total} ({stage['alias']}): "
                                f"{why}\n\n{nxt['text']}")
        return res
    prep = ", ".join(PREP_WORDS[step] for step in res["prep_done"] if step in PREP_WORDS)
    first = "Etapa ya empezada: este es el mismo encargo." if repeated else f"Preparación sin IA: {prep or 'ninguna'}"
    res["brief"] = stage_brief(route, stage, out)
    res["text"] = f"{first}\n\n{res['brief']}"
    return res


def _close_rejected(reasons) -> Rejected:
    """El cierre que no pasa: una línea por razón, igual que una secuencia que no sirve (T9)."""
    return Rejected("\n".join(["cierre rechazado:", *(f"  - {r}" for r in reasons)]), 1, {"reasons": list(reasons)})


def do_close(root, agents_root, handoff) -> dict:
    """Cierra la etapa en curso con su handoff: comprueba las entregas, o deja la ruta detenida (8.4)."""
    from . import decisions
    root = Path(root)
    if not str(handoff or "").strip():
        raise _t(25)
    with _route_lock(root):
        route = _load(root)
        stage = _running(route)
        h, path, problem = _read_handoff(root, handoff)
        reasons = [problem] if problem else close_reasons(root, route, stage, h)
        if reasons:
            raise _close_rejected(reasons)
        n, where, why, result = stage["n"], _rel(root, path), None, None
        if h.get("status") in _HALTING:             # no es un rechazo: la etapa sigue en curso, detenida
            why, said = _stop_reason(h), _stop_words(h)
            stage["stopped"] = {"at": now(), "status": h["status"], "handoff": where, "why": why}
            if said != why and why != _NO_REASON:   # no cupo: el bloque lo filtra entero antes de cortarlo
                stage["stopped"]["why_full"] = said
            add_event(route, "stage-stopped", n=n, status=h["status"], handoff=where)
        else:
            bug = _bug_to_fix(route, stage)
            result = code_result(root, stage, h, bug)[0]
            stage.update(status="hecha", finished_at=now(), handoff=where, stopped=None, result=result,
                         summary=_cut_whole(h.get("summary"), SUMMARY_MAX))
            add_event(route, "stage-done", n=n, agent=stage["agent"], result=result)
            prepared = prepared_files(root, stage, h, bug) if result == "preparado" else []
            stage["card"] = _card(root, stage, h, resolve_choice(root, route, n)["notes"], prepared)
            if not any(s.get("status") == "pendiente" for s in route["stages"]):
                route.update(status="terminada", finished_at=now())
                add_event(route, "finished")
                write_context_block(root, route)
        total = len(route["stages"])
        save(root, route)
        if route["status"] == "terminada":
            _give_back(root, route)
        if why is None:
            decisions._log(root, f"ruta a la medida: etapa {n} de {total} cerrada ({stage['agent']})")
    nxt = next_step(root, agents_root)
    res = {"ok": why is None, "action": "close", "status": route["status"], "step": nxt["step"], "text": "",
           "stage": n, "total": total, "closed": why is None, "stopped": why is not None, "result": result,
           "reasons": [], "finished": route["status"] == "terminada", "card": stage.get("card") if why is None else None,
           "next": nxt}
    if why is not None:                             # el paso «ruta detenida» va entero: el agente lo tiene a mano
        res.update(code=1, why=why,
                   text=f"RUTA DETENIDA en la etapa {n} de {total} ({stage['alias']}): {why}\n\n{nxt['text']}")
        return res
    # La tarjeta de la etapa no va suelta: lo que la persona tiene que ver va una sola vez y dentro del PEGA ESTO del
    # paso que sigue. Es el resumen de la etapa («etapa cerrada» por etapas, «sigue la etapa» con las etapas seguidas)
    # o, si era la última, el resumen final, que trae lo que su tarjeta decía. Como dato, la tarjeta va en `card`.
    res["text"] = f"✓ etapa {n} de {total} cerrada: {stage['alias']}\n\n{nxt['text']}"
    return res


def do_mode(root, agents_root, value, by, via) -> dict:
    """Sin valor, dice cómo se recorre la ruta. Con valor, lo cambia la persona."""
    root = Path(root)
    value = str(value or "").strip()
    if not value:                                   # solo muestra: no toma el candado ni escribe
        route = _load(root)
        _by_state("mode", route)
        mode = route.get("mode") if route.get("mode") in MODE_LABEL else "por-etapas"
        return {"ok": True, "action": "mode", "status": route["status"], "step": _step_of(route),
                "text": f"Ruta a la medida · cómo se recorre: {MODE_LABEL[mode]}", "mode": mode, "changed": False}
    with _route_lock(root):
        route = _load(root)
        _by_state("mode", route)
        if value not in ROUTE_MODES:
            raise _t(26, valor=value)
        if by != "human":
            raise Rejected(M_SOLO_PERSONA.format(acto=ACTO["mode"]), 2)
        if len(route.get("stages") or []) < 2:
            raise _t(20)
        allowed = _modes(route)
        if value not in allowed:
            raise _t(34, modo=_MODE_ONLY[allowed[0]])
        before = route.get("mode")
        changed = before != value
        if changed:
            route["mode"] = value
            add_event(route, "mode", **{"from": before, "to": value}, by="human", via=via)
            save(root, route)
    nxt = next_step(root, agents_root)
    return {"ok": True, "action": "mode", "status": route["status"], "step": nxt["step"],
            "text": f"✓ desde ahora la ruta se recorre así: {MODE_LABEL[value]}\n{MODE_RULE[value]}", "mode": value,
            "changed": changed, "next": nxt}


_SOUNDS_LIKE_I = re.compile(r"[\W_]*(?:h(?!ie))?[ií]", re.I)       # «impacto», «hilo», «índice»; no «hielo»


def _and(items) -> str:
    """Una lista en una frase: «a», «a y b», «a, b y c». Antes de una palabra que suena con «i» va «e»: «a e i»."""
    items = list(items)
    if len(items) == 1:
        return items[0]
    return f"{', '.join(items[:-1])} {'e' if _SOUNDS_LIKE_I.match(str(items[-1])) else 'y'} {items[-1]}"


def _or(items) -> str:
    """Como `_and`, con «o»: «a», «a o b», «a, b o c»."""
    items = list(items)
    return items[0] if len(items) == 1 else f"{', '.join(items[:-1])} o {items[-1]}"


_LEFT = "✓ ruta a la medida dejada. El proyecto queda libre: {ciclo} abre el ciclo normal."    # `slash_cycle`


def do_leave(root, agents_root, reason, by, via) -> dict:
    """La persona deja la ruta. No borra entregas ni desinstala nada; un archivo dañado se guarda aparte."""
    root = Path(root)
    reason = _reason(reason) or None
    signature = Rejected(M_SOLO_PERSONA.format(acto=ACTO["leave"]), 2)
    with _route_lock(root):
        try:
            route = load(root)
        except DamagedRoute:
            # ilegible, o sin la forma que el kernel sabe recorrer: se guarda aparte y el proyecto queda libre (2.3)
            if by != "human":
                raise signature from None
            _move_aside(root, ".roto.json")         # queda en `.encorelab/assisted/NN.roto.json`
            remove_context_block(root)              # si la ruta estaba aceptada, su bloque ya no dice la verdad
            return {"ok": True, "action": "leave", "status": None, "step": "pregunta",
                    "text": _LEFT.format(ciclo=slash_cycle(root)), "from": None, "done": []}
        _by_state("leave", route)
        if by != "human":
            raise signature
        was = route["status"]
        done = [s for s in route.get("stages") or [] if s.get("status") == "hecha"]
        listed = ", ".join(f"{s.get('n')}. {s.get('alias')}" for s in done)
        route.update(status="abandonada", finished_at=now())
        add_event(route, "left", by="human", via=via, reason=reason, **{"from": was})
        save(root, route)
        if was in ROUTE_BLOCKING:                   # después de guardar: si el guardado falla, nada queda a medias
            remove_context_block(root)
            _give_back(root, route)
        nxt = next_step(root, agents_root)
    text = _LEFT.format(ciclo=slash_cycle(root))
    if done:
        places = _delivery_places(route, _out_name(root))[0]
        text += f"\n  Lo que ya se hizo sigue en {_and(places)} (etapas hechas: {listed})"
    return {"ok": True, "action": "leave", "status": route["status"], "step": nxt["step"], "text": text, "from": was,
            "done": [s.get("n") for s in done], "next": nxt}


LEFT_BY_CYCLE = "se abrió el ciclo del proyecto"


def retire_draft(root) -> Path | None:
    """El ciclo del proyecto se abrió de verdad: la ruta que quedó a medio armar se archiva como dejada por el kernel.

    Devuelve dónde quedó (`.encorelab/assisted/NN.json`), o `None` si no había una ruta a medio armar. La llama
    `StateMachine.advance` con el estado ya guardado; si algo falla aquí, el avance vale igual.
    """
    root = Path(root)
    with _route_lock(root, wait=0):                 # el avance de fase no espera a nadie: si está tomado, no archiva
        route = load(root)
        if route is None or route["status"] not in ROUTE_DRAFT:
            return None
        was = route["status"]
        route.update(status="abandonada", finished_at=now())
        add_event(route, "left", by="kernel", via=None, reason=LEFT_BY_CYCLE, **{"from": was})
        save(root, route)
        return _move_aside(root, ".json")


# ------------------------------------------------------------------ estado, copia para leer y «rutas medida» (9.9 a 9.12)
EVENT_WORDS = {     # la bitácora de la copia para leer: tipo de evento -> cómo se le dice a la persona
    "created": "se abrió la ruta", "answer": "se guardó una respuesta",
    "proposed": "se armó la propuesta {version}", "rejected": "pediste otra propuesta: la {version} no te sirvió",
    "accepted": "aceptaste la propuesta {version}", "installed": "se instalaron los agentes que faltaban",
    "renamed": "un agente cambió de nombre en el catálogo", "facts": "se revisó qué hay en tu sistema",
    "stage-start": "empezó la etapa {n}", "stage-resume": "se retomó la etapa {n}",
    "stage-stopped": "la etapa {n} quedó detenida", "stage-done": "se cerró la etapa {n}",
    "choice": "el inventario definió quién hace la etapa {n}", "shortened": "la ruta se acortó: termina antes",
    "mode": "cambiaste cómo se recorre la ruta", "finished": "terminó la última etapa",
    "confirmed": "dijiste si quedó bien", "recommended": "te recomendé una de las seis rutas",
    "no-route": "no encontré una ruta para esto", "left": "dejaste la ruta"}
_STAGE_MARK = {"hecha": "✓", "en-curso": "▶", "pendiente": "○"}
_STAGE_WORDS = {"hecha": "hecha", "en-curso": "en curso", "pendiente": "pendiente"}
_MET_WORDS = {"si": "se cumplió", "en-parte": "se cumplió en parte", "no": "no se cumplió"}
_SERVED_WORDS = {"si": "te sirvió", "en-parte": "te sirvió en parte", "no": "no te sirvió"}
_CONFIRMED_WORDS = {"si": "dijiste que quedó bien", "en-parte": "dijiste que quedó bien en parte",
                    "no": "dijiste que no quedó bien"}       # la bitácora: lo que respondiste al final
_ANSWER_WORDS = {"persona": "respondiste", "deducida": "anoté sin preguntarte"}
_RESULT_WORDS = {"aplicado": "cambios aplicados",
                 "preparado": "cambios preparados, sin aplicar: tú decides si se aplican"}
_NO_ANSWER = "falta tu respuesta"
_STATUS_STEP = "(el paso que toca: encorelab medida next)"      # el comando, después de lo que escribe la persona
_STATUS_GO_ON = "Para seguir: escribe «continuar» en tu asistente"
_STATUS_MISSING = {     # paso -> lo que falta cuando la ruta espera una respuesta de la persona: «continuar» no lo es
    "pregunta": "Falta tu respuesta a la pregunta: respóndela en tu asistente",
    "entendido": "Falta que digas si lo que entendí está bien: díselo a tu asistente",
    "sin-cambio": "Falta que digas qué cambiamos en la ruta: díselo a tu asistente",
    "propuesta": "Falta que aceptes la propuesta o pidas otra: díselo a tu asistente",
    "detenida": "Falta que decidas cómo seguimos con la ruta detenida: díselo a tu asistente",
    "confirmar": "Falta que digas si quedó bien: díselo a tu asistente",
}


def status_view(root, agents_root) -> dict:
    """El estado de la ruta, para mostrar. Nunca escribe; con el archivo dañado lo dice y sigue."""
    from .hooks.check_policy import effective_mode
    root = Path(root)
    state = _state(root)

    def view_of(route, damaged):
        view = {"ok": True, "action": "status", "status": route["status"] if route else None,
                "step": None if damaged else _step_of(route), "text": "", "exists": damaged or route is not None,
                "damaged": damaged, "route": route, "cycle_started": cycle_started(state),
                "available": bool(registry_names(agents_root)), "effective_mode": effective_mode(root, state)}
        view["text"] = render_status(view, slash_route(root))
        return view

    try:
        route = load(root)
    except DamagedRoute:                            # ilegible, o sin la forma de 2.1: vale lo mismo
        return view_of(None, True)
    return view_of(route, False)


def _sentence(text) -> str:
    """Ese texto como frase: lleva punto final salvo que ya cierre con su propio signo (una pregunta, por ejemplo)."""
    text = str(text).rstrip()
    return text if text.endswith((".", "?", "!", "…")) else text + "."


def _stage_line(stage, over=False) -> str:
    """La línea de una etapa en `status`. Con `over` la ruta ya no se recorre: lo que quedó a medias no está en curso.
    Quién la hace va como se le dice a la persona, que es quien mira el estado: sin el nombre interno del agente."""
    status = stage.get("status")
    who = stage.get("alias") or ""
    if over and status == "en-curso":
        return f"  ○ {stage.get('n')}. {who} · sin terminar"
    since = when(stage.get("resumed_at") or stage.get("started_at"))[11:]
    words = f"en curso desde {since}" if status == "en-curso" and since else _STAGE_WORDS.get(status, str(status))
    line = f"  {_STAGE_MARK.get(status, '○')} {stage.get('n')}. {who} · {words}"
    why = (stage.get("stopped") or {}).get("why")
    if stage.get("stopped") and status == "en-curso":
        line += f" · detenida: {why}"
    elif stage.get("stopped") and status == "pendiente":
        line += f" · no pudo empezar: {why}"
    return line


def render_status(view, slash=None) -> str:
    """El texto de `encorelab medida status` (9.9). `slash`: el comando que abre la ruta en el asistente del proyecto
    (`slash_route`); sin él van las dos formas."""
    route = view.get("route")
    known, slash = slash not in (None, SLASH_BOTH), slash or SLASH_BOTH
    if view.get("damaged"):
        lines = [f"Ruta a la medida: {M_ROTA}"]
    elif route is None:
        lines = ["Ruta a la medida: este proyecto no lleva ninguna."]
        if view.get("available") and not view.get("cycle_started"):
            which = "" if known else " (Claude Code, Codex o Gemini)"
            lines.append(f"Para armar una, escribe {slash} en tu asistente{which}. En la terminal, encorelab medida "
                         "next muestra el paso que toca.")
    else:
        status, versions = route["status"], route.get("versions") or []
        # la última línea dice qué falta cuando la ruta espera una respuesta de la persona, y se dice una sola vez
        waits = (status in ROUTE_OPEN or _confirm_pending(route)) and \
            not (view.get("cycle_started") and not _confirm_pending(route))
        missing = _STATUS_MISSING.get(view.get("step")) if waits else None
        lines = [f"Ruta a la medida · {STATUS_WORDS[status]} · ruta {route.get('n')}"]
        if value_of(route, "objetivo"):
            lines.append(f"Objetivo: «{value_of(route, 'objetivo')}»")
        if status in ROUTE_DRAFT:
            q = pending_question(route)
            if q is not None and q.get("num") is None:
                lines.append(f"Segunda vuelta: vas en la pregunta {q['i']} de {q['k']}")
            elif q is not None:
                lines.append(f"Pregunta que falta: {q['num']} de 10")
            elif status == "entrevista" and not missing:
                lines.append("Falta revisar lo que entendí")
        if status == "propuesta" and _proposed(route) is not None:
            version = _proposed(route)
            lines.append(f"Propuesta {version['n']}: " + " → ".join(FICHA_TEXT[s]["alias"] for s in version["stages"]
                                                                    if s in FICHA_TEXT))
        lines += [_stage_line(s, status not in ROUTE_OPEN) for s in route.get("stages") or []]
        if status in ROUTE_BLOCKING:
            lines.append(f"Cómo se recorre: {MODE_LABEL.get(route.get('mode'), MODE_LABEL['por-etapas'])}")
        if status == "terminada" and route.get("outcome") in ("ruta", "ruta-con-aviso"):
            success = route.get("success") or {}
            if success.get("criterion"):
                lines.append(f"Criterio: «{success['criterion']}» · {_MET_WORDS.get(success.get('met'), _NO_ANSWER)}")
            else:                                   # sin criterio, la pregunta final fue «¿Te sirvió lo que recibiste?»
                lines.append("Cómo saber si quedó bien se dejó para el final · "
                             + _SERVED_WORDS.get(success.get("met"), _NO_ANSWER))
        if status == "terminada" and route.get("outcome") == "recomendacion":
            lines.append(f"Terminó con una recomendación: la ruta «{(route.get('recommendation') or {}).get('route')}»")
        if status == "terminada" and route.get("outcome") == "sin-ruta":
            lines.append(f"Terminó sin ruta: {(route.get('no_route') or {}).get('text')}")
        if versions:
            rejected = sum(1 for v in versions if v.get("status") == "rechazada")
            lines.append(f"Propuestas: {len(versions)}, rechazadas: {rejected}")
        # Las líneas finales le hablan a la persona, que es quien mira el estado: primero lo que escribe en su
        # asistente y, entre paréntesis, el comando que muestra el paso que toca.
        leave = "Para dejarla: pídeselo a tu asistente (en la terminal: encorelab medida leave --by human)"
        if view.get("cycle_started") and not _confirm_pending(route):
            if status in ROUTE_OPEN:                # con el ciclo empezado `medida next` se rechaza: no se ofrece
                lines.append(leave)
        elif waits:
            # «continuar» sirve cuando lo que sigue es trabajo del agente; si falta una respuesta suya, se dice cuál
            lines.append(f"{missing or _STATUS_GO_ON} {_STATUS_STEP}" + (f" · {leave}" if status in ROUTE_OPEN else ""))
        elif view.get("available"):                 # terminada o dejada: `next` ya no la sigue, abre otra
            lines.append(f"Para armar otra: escribe {slash} en tu asistente {_STATUS_STEP}")
    if view.get("cycle_started"):
        lines.append("El ciclo de este proyecto ya empezó: la ruta a la medida vuelve a estar disponible cuando concluya.")
        lines.append("Para seguir con el ciclo: pídeselo a tu asistente (el paso que toca: encorelab resume)")
    if not view.get("available"):
        lines.append("La ruta a la medida no está disponible aquí: este paquete no trae el catálogo de agentes.")
    return "\n".join(lines)


def _event_words(event) -> str:
    """Un evento de la bitácora, en español simple."""
    kind = event.get("type")
    if kind == "left" and event.get("by") == "kernel":
        return f"la ruta se archivó porque {event.get('reason') or LEFT_BY_CYCLE}"
    if kind == "left" and event.get("reason"):
        return f"{EVENT_WORDS[kind]}: «{event['reason']}»"
    if kind == "stage-stopped" and event.get("status") == "no-empezo":
        return f"la etapa {event.get('n')} no pudo empezar"
    qid, met = event.get("id"), event.get("met")
    if kind == "answer" and isinstance(qid, str) and qid in LOG_WORDS:            # cuál pregunta, y si se dedujo
        how = "deducida" if event.get("source") == "deducida" else "persona"
        return f"{_ANSWER_WORDS[how]}: {LOG_WORDS[qid]}"
    if kind == "confirmed" and isinstance(met, str) and met in _CONFIRMED_WORDS:
        return _CONFIRMED_WORDS[met]
    words = EVENT_WORDS.get(kind, "se anotó otro paso")
    return words.replace("{n}", str(event.get("n", ""))).replace("{version}", str(event.get("version", ""))).strip()


def _files_words(files, top=3) -> str:
    """Esos archivos en una frase: hasta `top` se nombran todos, y si son más, los primeros «y N más»."""
    files = list(files)
    if len(files) <= top:
        return _and(files) if files else ""
    return f"{', '.join(files[:top])} y {len(files) - top} más"


def _delivered_words(stage) -> str:
    """Qué entregó una etapa hecha, para la tabla de la copia para leer: sus archivos y, si cambiaba código, cómo
    quedaron los cambios. Sin hacer: texto vacío."""
    if stage.get("status") != "hecha":
        return ""
    parts = [_files_words(_delivered(stage)), _RESULT_WORDS.get(stage.get("result"), "")]
    return " · ".join(part for part in parts if part)


def render_readable(route, project="", root=None) -> str:
    """La copia para leer, `<salida>/ruta-a-la-medida.md` (9.12). Es para la persona: el kernel no la lee.

    Lo que escribió un agente (los riesgos y lo que quedó abierto de cada etapa) va sin nombres internos, como en los
    bloques; con `root` se quitan también los que dependen del proyecto (`_own_words`). El texto como llegó sigue en
    el archivo de ruta y en el handoff."""
    accepted = route.get("accepted") is not None
    success = route.get("success") or {}
    applies = _applies(_version(route, route.get("accepted")) if accepted else _version(route))
    criterion = success.get("criterion") or chosen_criterion(route, applies)
    met = success.get("met") if isinstance(success.get("met"), str) else None
    if met in _MET_WORDS:                           # ya lo confirmaste: el desenlace, con las palabras de `status`
        known = f"{criterion} · {_MET_WORDS[met]}" if criterion else f"se dejó para el final · {_SERVED_WORDS[met]}"
    else:
        known = criterion or "se pregunta al final"
    mode = route.get("mode") if accepted else (value_of(route, "modo") or route.get("mode"))
    over = route["status"] not in ROUTE_OPEN        # la ruta ya no se recorre: nada queda «en curso» ni «propuesta»
    lines = [f"# Ruta a la medida · {project or 'sin nombre'}", "",
             f"- Estado: {STATUS_WORDS[route['status']]}",
             f"- Objetivo: «{value_of(route, 'objetivo') or ''}»",
             f"- Cómo sabremos que quedó bien: {known}",
             f"- Cómo se recorre: {MODE_LABEL.get(mode, MODE_LABEL['por-etapas'])}", ""]
    understood = _understood_lines(route, mode if accepted else None, applies)
    if understood:
        lines += ["## Lo que entendí", "", *understood, ""]
    lines += ["## Propuestas", ""]
    need = value_of(route, "necesitas")
    for v in route.get("versions") or []:
        names = [s for s in v.get("stages") or [] if s in FICHA_TEXT]
        reason = f" · motivo: «{v['reason']}»" if v.get("reason") else ""
        answered = "sin respuesta" if over and v.get("status") == "propuesta" else v.get("status")
        lines += [f"### Versión {v.get('n')} · {answered}{reason}", "", v.get("summary") or "",
                  *(v.get("terms") or []), "", *_table(names, need, _applies(v)), ""]
    if route.get("stages"):
        lines += ["## Etapas", "", "| Etapa | Quién la hace | Estado | Empezó | Terminó | Qué entregó |",
                  "|---|---|---|---|---|---|"]

        def state_of(s):
            if over and s.get("status") == "en-curso":
                return "sin terminar"
            return _STAGE_WORDS.get(s.get("status"), s.get("status")) + (" (detenida)" if s.get("stopped") else "")

        lines += [f"| {s.get('n')} | {s.get('alias')} | {state_of(s)} | {when(s.get('started_at'))} | "
                  f"{when(s.get('finished_at'))} | {_delivered_words(s)} |" for s in route["stages"]]
        lines.append("")
        said = [s for s in route["stages"] if s.get("status") == "hecha" and s.get("card")]
        own = _own_words(root) if said and root is not None else ()
        pending = [f"- Etapa {s.get('n')} ({s.get('alias')}) · {line}" for s in said
                   for line in _pending_lines(s.get("card"), own=own)]
        if pending:                                 # lo que cada etapa dejó dicho en su tarjeta, para volver a verlo
            lines += ["## Riesgos y lo que quedó abierto", "", *pending, ""]
    events = route.get("events") or []
    if any(e.get("type") == "confirmed" for e in events):       # la confirmación final va en una sola línea: sobra
        events = [e for e in events                             # la de su respuesta, que diría lo mismo dos veces
                  if not (e.get("type") == "answer" and e.get("id") == "exito-final")]
    lines += ["## Bitácora", "", *(f"- {when(e.get('at'))} · {_event_words(e)}" for e in events)]
    return "\n".join(lines) + "\n"


_ABOUT_CAN = (       # lo que se puede armar hoy: (necesidad, quién lo hace)
    ("Revisar si es seguro", "El Sereno"),
    ("Revisar la base de datos", "El Bodeguero (si hay una base de datos)"),
    ("Entender qué hace", "El Sapo y la esencia del sistema"),
    ("Entender una parte", "El Sapo, El Viejo y El Sabueso, solo en esa parte"),
    ("Ordenar el código por dentro", "el inventario de calidad, y un especialista si pides los cambios"),
    ("Que funcione más rápido", "el inventario de calidad y el especialista en velocidad"),
    ("Arreglar algo que falla", "el registro de la falla, y su arreglo si pides los cambios"),
    ("Saber qué tan probado está (solo diagnóstico)", "El Sapo, y una inspección a fondo si es una parte"),
    ("Ordenar la idea", "el equipo de ideas"),
    ("Dejar escrito qué debe hacer", "el equipo de proyecto nuevo"),
)
_ABOUT_LIMITS = (
    "Los cambios quedan preparados y sin aplicar, salvo que pongas a mano allowLegacyEdits en true en "
    f".encorelab/config.json {_WHEN_READ}.",
    "«Qué tan probado está» es solo diagnóstico.",
    "«Que funcione más rápido» mide la mejora solo si el proyecto se puede ejecutar; si no, la deja dicha, sin medir.",
    "Se arma antes de empezar un ciclo, o cuando el ciclo concluye.",
    "No está disponible en el paquete de claude.ai.",
)


def render_about(available=True, slash=None) -> str:
    """El texto de `encorelab rutas medida` (9.11). Sin el catálogo de agentes no dice cómo empezar: dice que aquí no
    está. `slash`: el comando que abre la ruta en el asistente del proyecto (`slash_route`); sin él van las dos formas."""
    start = [f"  Cómo empezar: escribe {slash or SLASH_BOTH} en tu asistente.",
             "  En la terminal: encorelab medida (estado) · encorelab medida next (paso que toca)"]
    if not available:
        start = ["  Aquí no está disponible: este paquete no trae el catálogo de agentes. Usa una de las seis rutas:",
                 "  encorelab rutas"]
    return "\n".join([
        "Ruta a la medida: el camino se arma para lo que necesitas, con los agentes justos.",
        "",
        "  Sirve cuando quieres algo puntual (por ejemplo, saber si tu sistema es seguro) o no sabes qué ruta tomar.",
        "  Cómo funciona: hasta 10 preguntas, de a una; después ves lo que entendí y una propuesta de 1 a 3 etapas,",
        "  con quién hace cada una, por qué está, qué recibe y qué entrega. Tú la aceptas, pides otra o la dejas.",
        "",
        "  Lo que se puede armar hoy",
        *(f"    {need:<48}{who}" for need, who in _ABOUT_CAN),
        "",
        "  Lo que se deriva a una de las seis rutas",
        "    Dejarlo documentado: forge · Agregarle algo nuevo: mejora · Construirlo: nuevo",
        "    Renovarlo o pasarlo a otra tecnología: evoluciona, rebuild o shift",
        "",
        "  Límites de esta versión",
        *(f"    {line}" for line in _ABOUT_LIMITS),
        "",
        *start,
    ])


def about_data(agents_root) -> dict:
    """Lo mismo que `render_about`, como datos (para `encorelab rutas medida --json`)."""
    from . import routes
    seen = dict.fromkeys(v for v, _ in (*_NEED_WITH, *_NEED_WITHOUT) if v != "otra-cosa")
    return {"route": TYPE, "title": getattr(routes, "MEDIDA_TITLE", "Ruta a la medida"), "command": "encorelab medida",
            "available": bool(registry_names(agents_root)),
            "needs": [{"value": v, "label": _need_label(v), "outcome": "ruta" if v in NEEDS else "recomendacion"}
                      for v in seen],
            "agents": [{"name": name, "alias": FICHA_TEXT[name]["alias"]} for name in ORDER18],
            "limits": list(_ABOUT_LIMITS)}


# ------------------------------------------------------------------ etapa: instalar, preparar y sembrar (8.1 y 8.2)
def ensure_installed(root, agents_root, names) -> list[str]:
    """Suma al proyecto los equipos de esos agentes que falten y devuelve sus nombres.

    Instala por equipo, no por agente, porque varios leen archivos de un hermano. Hace lo mismo que
    `encorelab agents install --only <equipo>`: suma, no reemplaza.
    """
    from .agents.installer import install, manifest_status
    from .agents.registry import ENGINES, Registry
    m = manifest_status(root)
    if not m.get("installed"):
        return []                                   # proyecto sin agentes instalados: no hay dónde sumar
    have = set(m.get("agents") or [])
    reg = Registry(agents_root)
    teams = sorted({reg.agents[n].team for n in names if n in reg.agents and n not in have})
    if not teams:
        return []
    st = json.loads((Path(root) / ENCORE_DIR / "state.json").read_bytes())
    engines = [e for e in m.get("engines") or [] if e in ENGINES] or ["claude-code"]
    install(root, agents_root, engines, project=st.get("project") or "",
            output_folder=st.get("output_folder") or DEFAULT_OUTPUT,
            forward_folder=st.get("forward_folder") or DEFAULT_FORWARD, only=teams, claude_hook=None)
    return teams


def _odd_name(root) -> tuple[str, str] | None:
    """El primer archivo o carpeta del proyecto cuyo nombre no se puede escribir en UTF-8: `(qué es, dónde está)`.

    En Linux y macOS un nombre guardado con otra codificación (un «café.py» antiguo, en latin-1) se lee con letras
    que después no se pueden escribir en ningún archivo de EncoreLab, y la preparación falla. `dónde` es la carpeta
    que lo contiene, relativa al proyecto («» es la principal). `None`: no se encontró ninguno.
    """
    from .facts.languages import EXCLUDED_DIRS

    def odd(name) -> bool:
        try:
            name.encode("utf-8")
        except UnicodeEncodeError:
            return True
        return False

    root = Path(root)
    try:
        for here, folders, files in os.walk(root):
            folders[:] = sorted(d for d in folders if d not in EXCLUDED_DIRS and not d.startswith(".git"))
            for kind, names in (("carpeta", folders), ("archivo", sorted(files))):
                if any(odd(name) for name in names):
                    where = Path(here).relative_to(root).as_posix()
                    return kind, "" if where == "." else where
    except (OSError, ValueError):
        pass
    return None


def _odd_name_words(found) -> str:
    """Lo que se le dice a la persona cuando la preparación tropieza con un nombre así: qué es, dónde y qué hacer."""
    kind, where = found or ("archivo", None)
    what, out = ("una carpeta", "sácala") if kind == "carpeta" else ("un archivo", "sácalo")
    place = "" if where is None else f", en la carpeta {where}" if where else ", en la carpeta principal del proyecto"
    return (f"hay {what} cuyo nombre tiene letras que EncoreLab no puede leer{place}. Cámbiale el nombre o {out} de la "
            "carpeta")


def run_prep(root, route, stage) -> dict:
    """Corre la preparación sin IA de la etapa, en el orden de `stage["prep"]`, y anota en la etapa lo que hizo.

    Devuelve `{"done": [pasos], "scans": {…}}`. Si un paso falla lanza `Rejected`, y `do_start` deja la etapa sin
    empezar. Los hechos se calculan una sola vez por ruta (y de nuevo si `facts.json` falta o no se puede leer), e
    `inventory.md` no se rehace si ya existe: `encorelab facts` lo reescribe entero y borraría la lectura que El Sapo
    agrega al final.
    """
    root = Path(root)
    done: list[str] = []
    scans: dict[str, str] = {}
    for step in stage.get("prep") or []:
        try:
            if step == "facts":
                from .facts.scanner import build_facts, load_facts, save_facts
                from .render.markdown import render_inventory
                try:                                # un `facts.json` cortado o mal guardado cuenta como si faltara
                    known = route.get("facts_at") is not None and isinstance(load_facts(root), dict)
                except (OSError, ValueError):
                    known = False
                if known:
                    continue
                facts = build_facts(root)
                save_facts(root, facts)
                if not (output_dir(root) / "inventory.md").exists():
                    render_inventory(output_dir(root), facts)
                route["facts_at"] = now()
                add_event(route, "facts")
            elif step == "security":
                from . import security
                scans["security"] = security.run(root)["at"]
            elif step == "db":
                from . import db
                scans["db"] = db.run(root)["scanned_at"]
            elif step == "quality":
                from . import quality
                try:
                    measured = json.loads((root / ENCORE_DIR / "quality.json").read_text(encoding="utf-8-sig"))
                except (OSError, ValueError):
                    measured = None
                if isinstance(measured, dict) and "after" in measured:
                    continue                        # alguien ya midió antes y después: no se toca
                quality.save(root, {"before": quality.measure(root)})
            else:
                continue
        except Rejected:
            raise
        except UnicodeEncodeError:                  # un nombre de archivo que no se puede escribir en UTF-8
            raise Rejected(_odd_name_words(_odd_name(root)), 1) from None
        except (OSError, ValueError) as e:
            raise Rejected(f"{_PREP_FAILED.format(paso=step)}{e}", 1) from None
        except Exception as e:
            # Red amplia, a propósito. Esta frontera llama a cuatro módulos que no son de la ruta (facts, security, db
            # y quality) y a lo que ellos llaman: un error suyo que nadie previó no puede terminar en un traceback
            # delante de la persona. La ruta se detiene con el motivo en simple y el detalle para quien lo revise.
            detail = _cut(f"{type(e).__name__}: {e}", PREP_ERROR_MAX)
            raise Rejected(f"{_PREP_UNEXPECTED} {PREP_WORDS.get(step, step)}.{_PREP_DETAIL}{detail}", 1) from None
        done.append(step)
        stage["scans"] = {**(stage.get("scans") or {}), **scans}
        stage["prep_done"] = list(dict.fromkeys([*(stage.get("prep_done") or []), step]))
    return {"done": done, "scans": scans}


def units_for(root, part, units) -> list[str]:
    """Las unidades (módulos de `facts.json`) de esa parte, o las que vienen de `--units` ya comprobadas.

    Cuando la parte no calza con ninguna carpeta, el rechazo dice quién responde: las carpetas las elige el agente,
    con el inventario a la vista; a la persona se le pregunta solo lo que es suyo, y con sus palabras.
    """
    from .facts.scanner import load_facts
    modules = [m for m in load_facts(root).get("modules") or [] if isinstance(m, dict) and m.get("path")]
    listed = ", ".join("la carpeta principal (.)" if m["path"] == "(root)" else m["path"] for m in modules)
    say = "encorelab medida start --units <carpeta,carpeta>"
    seen = f"con el inventario a la vista ({_out_name(root)}/inventory.md)"
    if units:
        picked = []
        for raw in units:
            key = str(raw).strip().replace("\\", "/").rstrip("/")
            found = next((m["path"] for m in modules
                          if key in (m["path"], m.get("name")) or (key == "." and m["path"] == "(root)")), None)
            if found is None:
                raise Rejected(f"no conozco la carpeta «{raw}». Las que hay: {listed}. Repite con: {say}", 1)
            picked.append(found)
        return list(dict.fromkeys(picked))
    if len(modules) == 1:                           # no hay otra carpeta que elegir
        return [modules[0]["path"]]
    part = " ".join(str(part or "").split())
    if not part:
        raise Rejected("falta saber qué parte analizar. Pregúntale a la persona qué parte quiere ver, con sus "
                       f"palabras. Las carpetas las eliges tú {seen} y me las dices con: {say}. Las que hay: {listed}", 1)
    words = [w for w in re.findall(r"[a-z0-9]+", normalize(part)) if len(w) >= 4]
    words += [w[:-1] for w in words if w.endswith("s")]
    picked = [m["path"] for m in modules
              if any(w in normalize(m["path"]) or w in normalize(m.get("name")) for w in words)]
    if not picked:
        raise Rejected(f"no sé qué carpetas corresponden a «{part}». Elígelas tú {seen} y dímelas con: {say}. Las que "
                       f"hay: {listed}. A la persona pregúntale solo si dos carpetas calzan igual de bien, y con sus "
                       "palabras, no con nombres de carpetas.", 1)
    return picked


def _was(holder, key) -> dict:
    """Lo que ese diccionario trae en esa clave, para reponerlo después: si la clave existía, y su valor."""
    return {"existed": key in holder, "value": copy.deepcopy(holder.get(key))}


def seed(root, route, stage, units) -> list[dict]:
    """Deja en `state.json` los datos que la ficha siembra para el agente, como texto, igual que `state checkpoint`.

    Devuelve lo que cada clave traía antes de sembrarla (`agent`, `key`, `existed`, `value`): con eso `unseed` la
    repone cuando la ruta termina o se deja.
    """
    from .state.machine import StateMachine
    seeds = (FICHAS.get(stage.get("agent")) or {}).get("seed") or ()
    if not seeds:
        return []
    sm = StateMachine(root)
    had = []
    for agent, key, value in seeds:
        own = (sm.state.get("checkpoints") or {}).get(agent)
        had.append({"agent": agent, "key": key, **_was(own if isinstance(own, dict) else {}, key)})
        sm.checkpoint(agent, **{key: value.replace("{unidades}", ",".join(units or []))})
    sm.save()
    return had


def unseed(root, route) -> None:
    """Repone en `state.json` cada dato que la ruta sembró para sus agentes: el valor que había, o nada si no existía.

    Solo toca las claves que sembró el kernel (`stage["before"]["seeds"]`): lo que el agente anotó por su cuenta con
    `encorelab state checkpoint` queda como está. El registro de un agente que queda sin ningún dato se quita entero:
    lo había creado la siembra. Va de la última etapa a la primera, para que gane el valor más antiguo.
    """
    from .state.machine import StateMachine
    rows = [row for stage in reversed(route.get("stages") or [])
            for row in reversed((stage.get("before") or {}).get("seeds") or [])]
    if not rows:
        return
    sm = StateMachine(root)
    marks = sm.state.get("checkpoints")
    if not isinstance(marks, dict):
        return
    for row in rows:
        own = marks.get(row["agent"])
        if not isinstance(own, dict):
            continue
        if row["existed"]:
            own[row["key"]] = copy.deepcopy(row.get("value"))
            continue
        own.pop(row["key"], None)
        if not set(own) - {"updated_at"}:
            del marks[row["agent"]]
    sm.save()


def _stage_agents(stage) -> list[str]:
    """El agente de la etapa y los que él conduce dentro de ella: los que anotan avance mientras la etapa corre."""
    agent = stage.get("agent")
    return [agent, *(FICHAS.get(agent) or {}).get("includes", ())] if agent else []


def progress_was(root, stage) -> list[dict]:
    """El avance que `resume.json` guarda hoy de los agentes de esa etapa, una fila por agente (`agent`, `existed`,
    `value`): con eso `restore_progress` lo repone cuando la ruta termina o se deja. Se toma justo antes de sembrar.

    El avance de un agente es un objeto. Si `resume.json` trae otra cosa en su lugar (un archivo tocado a mano), vale
    como si no hubiera avance: guardarlo tal cual dejaría el archivo de ruta con una forma que `load` no acepta."""
    from . import memory
    saved = {agent: entry for agent, entry in memory.saved_progress(root).items() if isinstance(entry, dict)}
    return [{"agent": name, **_was(saved, name)} for name in _stage_agents(stage)]


def restore_progress(root, route) -> None:
    """Repone en `resume.json` el avance que tenían los agentes de la ruta antes de que empezara su etapa.

    Así `encorelab resume` muestra de ellos lo mismo que mostraría si la ruta nunca hubiera existido: el avance que
    había vuelve, y el que nació durante la ruta (lo sembrado y lo que anotó el agente) no queda como «en curso». Una
    etapa que no llegó a empezar no tocó nada, y no se toca. Una etapa empezada que no guardó lo que había (un archivo
    de ruta anterior a esta clave) olvida el avance de sus agentes, como hacía antes. Va de la última etapa a la
    primera, para que gane el valor más antiguo.
    """
    from . import memory
    entries: dict = {}
    for stage in reversed(route.get("stages") or []):
        if stage.get("status") == "pendiente":
            continue
        rows = (stage.get("before") or {}).get("progress")
        if not isinstance(rows, list):
            rows = [{"agent": name, "existed": False} for name in _stage_agents(stage)]
        for row in reversed(rows):
            if not isinstance(row, dict) or not isinstance(row.get("agent"), str):
                continue
            value = row.get("value")
            entries[row["agent"]] = copy.deepcopy(value) if row.get("existed") and isinstance(value, dict) else None
    if entries:
        memory.put_progress(root, entries)


def _refactor_checkpoint(root) -> dict:
    """Lo que encore-refactor dejó con `encorelab state checkpoint encore-refactor …`, o `{}`."""
    found = (_state(root).get("checkpoints") or {}).get("encore-refactor")
    return found if isinstance(found, dict) else {}


def _order_of(checkpoint) -> list[str]:
    return [x.strip() for x in str(checkpoint.get("order") or "").split(",") if x.strip()]


def _opportunity_file(root, context, oid) -> Path | None:
    """El archivo de esa oportunidad: `_encore_refactor/{context}/opportunities/{id}*.md`."""
    folder = Path(root) / "_encore_refactor" / str(context) / "opportunities"
    try:
        found = sorted(p for p in folder.iterdir() if p.name.startswith(oid) and p.suffix == ".md" and p.is_file())
    except OSError:
        return None
    return found[0] if found else None


def _verb_of(root, context, oid) -> str:
    path = _opportunity_file(root, context, oid)
    return front_matter(path).get("verb", "").lower() if path else ""


def _opportunity(root, stage) -> tuple[str, str | None]:
    """El contexto y la oportunidad que trabaja una etapa de calidad (8.2). Sin oportunidad para ella: `None`."""
    checkpoint = _refactor_checkpoint(root)
    context = str(checkpoint.get("context") or "")
    decided = (stage.get("choice") or {}).get("decided")
    if decided:                                     # la fijó el cierre del inventario
        return context, decided.get("opportunity")
    verbs = [verb for verb, agent in VERB_AGENT.items() if agent == stage.get("agent")]
    found = next((oid for oid in _order_of(checkpoint) if _verb_of(root, context, oid) in verbs), None)
    return context, found


_EXPLAIN_WORDS = {"simple": "en simple", "terminos": "con algunos términos técnicos", "detalle": "con todo el detalle"}
_ASK_PERSON = {"por-etapas": "A la persona pregúntale solo lo que de verdad decide ella.",
               "seguidas": "No le preguntes a la persona."}


def _deliveries(agent, out) -> str:
    """Lo que el cierre va a comprobar, en palabras."""
    words = []
    for what, data in (FICHAS.get(agent) or {}).get("closes_with", ()):
        if what in ("file", "changed", "glob"):
            words.append(_fill(data, out))
        elif what == "scan":
            words.append("el escaneo de seguridad al día" if data == "security" else "la lectura de la base al día")
        elif what == "claims":
            words.append(f"tus claims en {out}/claims/{agent}.jsonl, verificadas")
        elif what == "queue-empty":
            words.append("la cola de unidades vacía")
        elif what == "checkpoint":
            words.append("el dato del orden (state checkpoint encore-refactor)")
        elif what == "result":
            words.append("el cambio aplicado o, si no hay permiso, preparado")
    return " · ".join(words)


def handoff_name(route, stage, out=DEFAULT_OUTPUT) -> str:
    """El archivo de handoff que el encargo le nombra a la etapa: uno por ruta, etapa y agente.

    Es el nombre que se le dicta al agente, para que no lo invente; `close` y `check` siguen aceptando cualquier archivo.
    """
    return f"{out}/handoffs/ruta-{int(route.get('n') or 0):02d}-etapa-{stage.get('n')}-{stage.get('agent')}.json"


# Lo que las comillas dobles no protegen en una terminal: `$`, el acento grave, las mismas comillas dobles, `!` (el
# historial de una terminal abierta) y la barra invertida cuando va doble, antes de un salto de línea o al final.
_UNSAFE_IN_DOUBLE_QUOTES = re.compile(r'[$`"!]|\\(?:[\\\n]|\Z)')


def _command_word(text) -> str:
    """Ese nombre como va en un comando que se copia tal cual a la terminal.

    Sin signos, va suelto. Con un espacio u otro signo que la terminal parte (también una barra invertida suelta), va
    entre comillas dobles: es el caso simple, y sirve en toda terminal. Si trae algo que las comillas dobles no
    protegen, va entre comillas simples, que no interpretan nada; una comilla simple del nombre se escribe `'\''`,
    la forma de las terminales POSIX (sh, bash, zsh).
    """
    if re.fullmatch(r"[\w./-]+", text):
        return text
    if not _UNSAFE_IN_DOUBLE_QUOTES.search(text):
        return f'"{text}"'
    return "'" + text.replace("'", "'\\''") + "'"


# Líneas que el encargo suma según lo que la persona eligió, lo que la etapa hace con el código y quién la hace. Son
# para el agente: pueden nombrar comandos. Nacen de las corridas reales (informes con comandos para quien pidió «en
# simple», copias de prueba que quedaron fuera del proyecto, comandos de terminal para aplicar un cambio preparado).
# Va siempre, pida la persona la explicación que pida: el kernel copia esos textos a los bloques que ella lee (el
# resumen de la etapa, el resumen final, la ruta detenida). Nombra los campos como se llaman en el handoff y en
# `encorelab decide add`, que es donde el agente los escribe.
SHOWN_BRIEF = ("Lo que la persona lee tal cual sale de tu handoff (`summary`, `risks` y `open_questions`; si dejas la "
               "etapa detenida, el motivo es la primera de `open_questions` o, si no hay, el primero de `risks` o el "
               "`summary`) y de cada decisión que anotes con encorelab decide add (`--question` y `--chosen`): "
               "escríbelo en palabras simples, sin nombres de agentes, sin códigos, sin nombres de archivos internos y "
               "sin comandos.")
# Y esta se suma cuando pidió «en simple»: lo que no dice ya la línea anterior.
PLAIN_BRIEF = ("El documento principal va igual, en palabras simples, y nada de lo que ella lee lleva siglas ni palabras "
               "en inglés. Los detalles técnicos (comandos, citas ruta:línea, identificadores) van al final del "
               "documento, en una sección «Para quien lo arregle».")
APART_BRIEF = ("Prueba el cambio en una copia temporal fuera del proyecto y bórrala al cerrar. No le des a la persona "
               "comandos para aplicarlo: el resumen final le dice dónde quedó.")
AGENT_BRIEF = {     # agente -> línea que se suma al encargo de su etapa
    "encore-sereno": ("Si una duda cambia la gravedad (por ejemplo, si el sistema recibe datos de fuera): en una ruta "
                      "por etapas, pregúntasela a la persona en una frase simple; en una ruta seguida, toma el peor "
                      "caso y dilo en el informe."),
    "encore-brainstorm": ("Tus partes van seguidas, sin pedir «continuar» entre una y otra: detente solo para "
                          "preguntar lo decisivo."),
}
# Lo que la persona pidió al rechazar una propuesta de esta ruta va en el encargo de cada etapa (los tres motivos más
# recientes): es la única forma en que un pedido que no cambia las etapas llega a quien hace el trabajo.
REJECTED_BRIEF = ("La persona rechazó una propuesta anterior con este motivo: «{motivo}». Tenlo en cuenta en tu trabajo "
                  "y en lo que le expliques.")


def stage_brief(route, stage, out=DEFAULT_OUTPUT) -> str:
    """El encargo completo de una etapa (9.6). `out` es la carpeta de salida, como se escribe en los textos."""
    def A(qid):
        return value_of(route, qid)
    handoff = handoff_name(route, stage, out)
    agent, mode = stage.get("agent"), route.get("mode") if route.get("mode") in MODE_RULE else "por-etapas"
    limits = A("limites") or []
    lines = [f"RUTA A LA MEDIDA · etapa {stage.get('n')} de {len(route.get('stages') or [])}: {stage.get('alias')} "
             f"({agent})",
             f"PARA TI: lee el SKILL.md de {agent} (carpeta hermana del tuyo; si no está: encorelab agents show "
             f"{agent}) y haz su trabajo con este encargo. Donde el encargo y su SKILL.md no calcen, manda el encargo.",
             "ENCARGO:",
             f"- Objetivo de la persona: «{A('objetivo') or ''}»",
             f"- {stage.get('brief') or ''}"]
    if A("necesitas") in NEED_BRIEF:
        lines.append(f"- {NEED_BRIEF[A('necesitas')]}")
    if agent in AGENT_BRIEF:
        lines.append(f"- {AGENT_BRIEF[agent]}")
    if PERMISO_TEXT[False] in (stage.get("brief") or ""):       # prepara cambios y el proyecto no deja aplicarlos
        lines.append(f"- {APART_BRIEF}")
    if A("alcance"):
        lines.append("- Alcance: " + (f"solo «{A('alcance-parte') or ''}»" if A("alcance") == "parte" else "completo"))
    if "no-tocar" in limits and A("no-tocar-cuales"):
        lines.append(f"- No se toca: {A('no-tocar-cuales')}")
    if "tecnologia" in limits:
        lines.append("- La tecnología no se cambia.")
    if A("algo-mas") and A("algo-mas") != "nada":
        lines.append(f"- La persona agregó: «{A('algo-mas')}»")
    lines += [f"- {REJECTED_BRIEF.format(motivo=reason)}" for reason in rejection_reasons(route)]
    explain = A("explicacion") if A("explicacion") in _EXPLAIN_WORDS else "simple"
    lines += [f"- Explícale a la persona {_EXPLAIN_WORDS[explain]}.", f"- {SHOWN_BRIEF}"]
    if explain == "simple":
        lines.append(f"- {PLAIN_BRIEF}")
    lines += [
        f"- Si el SKILL.md de {agent} pide preguntar algo: respóndelo con lo que la persona ya dijo en la entrevista "
        f"(este encargo y {out}/inputs/contexto.md). Si no está ahí, toma el valor recomendado y anótalo con encorelab "
        f"decide add. {_ASK_PERSON[mode]}",
        f"- El kernel va a comprobar estas entregas: {_deliveries(agent, out)}",
        f"CIERRE: escribe el handoff en {handoff} con \"agent\": \"{agent}\", \"phase\": \"assisted\" y \"next\": "
        f"{{\"agent\": \"encorelab\"}}, y ciérralo con: encorelab medida close --handoff {_command_word(handoff)}",
        "No corras encorelab state advance: en esta ruta el ciclo no se abre y el kernel lo rechaza.",
        "Si no puedes terminar, deja el handoff con status blocked (o partial) y ciérralo igual: la ruta se detiene y "
        "decide la persona.",
        f"REGLA: {MODE_RULE[mode]}"]
    return "\n".join(lines)


# ------------------------------------------------------------------ cierre de una etapa (8.4 y 8.5)
_HALTING = ("blocked", "partial")                 # el handoff que detiene la etapa en vez de cerrarla
_NO_REASON = "sin motivo escrito"                 # el handoff que detiene la etapa y no dice por qué


def _rel(root, path) -> str:
    """La ruta como se guarda y se compara: relativa al proyecto y con `/` si está dentro de él; absoluta si no."""
    full = Path(path).resolve()
    try:
        return full.relative_to(Path(root).resolve()).as_posix()
    except ValueError:
        return str(full)


def _artifacts(root, h) -> list[str]:
    """Las entregas que nombra el handoff, como rutas relativas al proyecto, ordenadas con `_tidy` y sin repetir: un
    archivo que el handoff lista dos veces con dos escrituras (`a/b.md` y `./a/b.md`) es una sola entrega."""
    listed = h.get("artifacts")
    found = []
    for item in listed if isinstance(listed, list) else []:
        if not isinstance(item, str) or not item.strip():
            continue
        text = item.strip()
        if Path(text).is_absolute():
            found.append(_rel(root, text))
            continue
        text = _tidy(text)
        if text != ".." and not text.startswith("../"):      # una ruta que sale del proyecto no es una entrega suya
            found.append(text)
    return list(dict.fromkeys(found))


def _read_handoff(root, handoff):
    """`(handoff, dónde está, por qué no se pudo leer)`. Una ruta relativa se busca en la carpeta actual y, si ahí
    no existe, en la raíz del proyecto."""
    from .state.handoff import load_handoff
    path = Path(str(handoff))
    if not path.is_absolute() and not path.exists():
        path = Path(root) / path
    try:
        return load_handoff(path), path, None
    except (OSError, ValueError) as e:
        return None, path, f"no pude leer el handoff: {e}"


STOP_REASON_MAX = 300                               # lo que se muestra del motivo de una etapa detenida


def _stop_words(h) -> str:
    """Por qué se detiene la etapa, con las palabras del handoff y sin cortar: la primera pregunta abierta, el primer
    riesgo o el resumen. Sin nada escrito: texto vacío."""
    for key in ("open_questions", "risks"):
        if isinstance(h.get(key), list) and h[key]:
            found = h[key][0]
            break
    else:
        found = h.get("summary") or ""
    return " ".join(str(found).split())


def _stop_reason(h) -> str:
    """Ese motivo como se guarda y como lo lee el asistente: hasta `STOP_REASON_MAX` caracteres."""
    return _stop_words(h)[:STOP_REASON_MAX] or _NO_REASON


def front_matter(path) -> dict[str, str]:
    """La cabecera de un archivo de entrega: las claves del bloque entre las dos primeras líneas `---`.

    La sangría se ignora y el valor se corta en el primer ` #`, porque las plantillas traen comentarios en la misma
    línea. Archivo ausente, ilegible o sin bloque: `{}`. Quien compara un valor lo pasa antes a minúsculas.
    """
    try:
        lines = Path(path).read_text(encoding="utf-8-sig").splitlines()
    except (OSError, ValueError):
        return {}
    marks = [i for i, line in enumerate(lines) if line.strip() == "---"][:2]
    if len(marks) < 2:
        return {}
    found: dict[str, str] = {}
    for line in lines[marks[0] + 1:marks[1]]:
        line = line.strip()
        if not line or line.startswith("#") or ":" not in line:
            continue
        key, value = line.split(":", 1)
        value = value.strip().split(" #", 1)[0].strip().strip("'\"")
        found.setdefault(key.strip(), value)
    return found


def fresh(path, since_epoch) -> bool:
    """El archivo existe y es de esta etapa: su fecha de modificación es `>= since_epoch - FRESH_SLACK`."""
    try:
        return Path(path).stat().st_mtime >= float(since_epoch or 0.0) - FRESH_SLACK
    except OSError:
        return False


def sha256_of(path) -> str | None:
    """El sha256 del contenido, en hexadecimal; `None` si el archivo no existe o no se puede leer."""
    try:
        return hashlib.sha256(Path(path).read_bytes()).hexdigest()
    except OSError:
        return None


def tree_signature(root) -> str:
    """La firma del árbol del proyecto: el sha256 de la lista ordenada (ruta relativa, tamaño, fecha) de sus archivos.

    No sigue enlaces. Deja fuera `.git`, `.encorelab`, las carpetas donde escribe el kernel (la de salida, la de
    `forward_folder` y toda otra carpeta `_encore_*`) y las de dependencias o caché. La carpeta de la versión nueva
    (`next_folder`) sí cuenta, se llame como se llame: ahí vive código de verdad. Lo que no se puede leer se salta:
    la firma nunca lanza.
    """
    from .db import SKIP_DIRS
    root = Path(root)
    try:
        state = _state(root)
    except Exception:                               # sin estado legible quedan los nombres por omisión
        state = {}
    own = {_tidy(state.get(key) or default).strip("/")
           for key, default in (("output_folder", DEFAULT_OUTPUT), ("forward_folder", DEFAULT_FORWARD))}
    own |= {".git", ENCORE_DIR}                     # ni aunque el estado las nombre como carpeta de la versión nueva
    code = _tidy(state.get("next_folder") or DEFAULT_NEXT).strip("/")
    skip = set(SKIP_DIRS) | {".git", ENCORE_DIR}
    rows, pending = [], [""]
    while pending:
        folder = pending.pop()
        try:
            with os.scandir(root / folder if folder else root) as found:
                entries = list(found)
        except OSError:
            continue
        for entry in entries:
            rel = f"{folder}/{entry.name}" if folder else entry.name
            try:
                if entry.is_dir(follow_symlinks=False):
                    named = entry.name not in skip and not entry.name.startswith("_encore_")
                    if (named or rel == code) and rel not in own:
                        pending.append(rel)
                    continue
                info = entry.stat(follow_symlinks=False)
                rows.append((rel, info.st_size, info.st_mtime_ns))
            except OSError:
                continue
    return hashlib.sha256(json.dumps(sorted(rows)).encode("ascii")).hexdigest()


_SCAN_WORDS = {"security": ("at", "seguridad"), "db": ("scanned_at", "la base")}


def _scan_reasons(root, stage, which) -> list[str]:
    """El escaneo en disco tiene que ser el que corrió el kernel al preparar la etapa, o uno posterior."""
    key, words = _SCAN_WORDS[which]
    try:
        report = json.loads((Path(root) / PREP_FILES[which][0]).read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        report = None
    on_disk = _epoch(report.get(key)) if isinstance(report, dict) else None
    noted = _epoch((stage.get("scans") or {}).get(which))
    if on_disk is None or (noted is not None and on_disk < noted):
        return [f"el escaneo de {words} en disco falta o es anterior al que corrió el kernel al empezar la etapa: "
                f"vuelve a correrlo con encorelab {which}"]
    return []


def _claims_reasons(root, agent, since) -> list[str]:
    """Las claims de ese agente: de esta etapa, al menos una, y verificadas."""
    from .claims.store import ClaimStore
    from .claims.verify import verify_claims
    store = ClaimStore(output_dir(root))
    path = store.path(agent)
    try:
        claims = store.load(agent) if fresh(path, since) else []
    except (OSError, ValueError):
        claims = []
    if not claims:
        return [f"faltan las claims de esta etapa en {_rel(root, path)}"]
    report = verify_claims(root, claims)
    if not report["passed"]:
        found = count(len(report["violations"]), "un problema", "problemas")
        return [f"las claims de {agent} no pasan la verificación: {found}. El detalle: encorelab verify"]
    return []


def _waits_choice(route, n) -> bool:
    """Hay una etapa por definir que se fija al cerrar la etapa `n`."""
    return any((s.get("choice") or {}).get("decided_at_close_of") == n and not s["choice"].get("decided")
               for s in route.get("stages") or [])


def _checkpoint_reasons(root, route, stage, since) -> list[str]:
    """El dato del orden que deja encore-refactor: de esta etapa, con contexto, y cada oportunidad con su archivo."""
    checkpoint = _refactor_checkpoint(root)
    context = str(checkpoint.get("context") or "").strip()
    updated = _epoch(checkpoint.get("updated_at"))
    if not context or "order" not in checkpoint or updated is None or updated < since:
        return ["falta el dato del orden: encorelab state checkpoint encore-refactor context=<contexto> "
                "order=<id,id>"]
    order = _order_of(checkpoint)
    reasons = [f"la oportunidad {oid} del orden no tiene archivo en _encore_refactor/{context}/opportunities/"
               for oid in order if _opportunity_file(root, context, oid) is None]
    if order and not reasons and _waits_choice(route, stage.get("n")):
        verb = _verb_of(root, context, order[0])
        if verb not in VERB_AGENT and verb != "prune":
            reasons.append(f"la oportunidad {order[0]} trae un tipo que no conozco: {verb}")
    return reasons


def close_reasons(root, route, stage, h) -> list[str]:
    """Todas las comprobaciones del cierre (8.4, puntos 2 a 9). No escribe nada.

    Lista vacía: la etapa se puede cerrar o, si el handoff dice `blocked` o `partial`, dejar detenida.
    """
    from .agents.registry import current_name
    from .state.handoff import validate_handoff
    root = Path(root)
    agent, status = stage.get("agent"), h.get("status")
    # un handoff que detiene la etapa no tiene por qué traer entregas ni verificación
    reasons = [] if status in _HALTING else list(validate_handoff(root, h))
    if current_name(str(h.get("agent"))) != agent:  # proyectos con handoffs guardados antes de la 1.7.0
        reasons.append(f"esta entrega es de {h.get('agent')} y la etapa {stage.get('n')} es de {agent}")
    if h.get("phase") != "assisted":
        reasons.append(f'el handoff tiene que decir "phase": "assisted" (trae "{h.get("phase")}")')
    if status != "completed":
        return reasons
    since = _epoch(stage.get("started_at")) or 0.0
    out, artifacts = _out_name(root), _artifacts(root, h)
    checks = (FICHAS.get(agent) or {}).get("closes_with", ())
    for what, data in checks:
        data = _fill_path(data, out)
        if what in ("file", "changed"):
            if data not in artifacts:
                reasons.append(f"falta la entrega {data} en artifacts")
            elif not (root / data).exists():
                reasons.append(f"{data} no existe")
            elif what == "file" and not fresh(root / data, since):
                reasons.append(f"{data} es anterior al inicio de la etapa: la entrega tiene que ser de esta etapa")
            elif what == "changed" and sha256_of(root / data) == ((stage.get("before") or {}).get("files") or {}).get(data):
                reasons.append(f"{data} no cambió después del inicio de la etapa")
        elif what == "glob":
            if not any(fnmatch.fnmatch(a, data) and fresh(root / a, since) for a in artifacts):
                reasons.append(f"falta una entrega nueva que calce con {data}")
        elif what == "scan":
            reasons += _scan_reasons(root, stage, data)
        elif what == "claims":
            reasons += _claims_reasons(root, agent, since)
        elif what == "queue-empty":
            left = ((_state(root).get("checkpoints") or {}).get(data) or {}).get("modules_pending")
            left = [x.strip() for x in str(left or "").split(",") if x.strip()]
            if left:
                reasons.append(f"quedan unidades en la cola de {data}: {', '.join(left)}")
        elif what == "checkpoint":
            reasons += _checkpoint_reasons(root, route, stage, since)
    if any(what == "result" for what, _ in checks):
        bug = _bug_to_fix(route, stage)
        if bug and bug not in artifacts:
            reasons.append(f"esta etapa corrige el bug que registró la etapa anterior: falta {bug} en artifacts")
        reasons += code_result(root, stage, h, bug)[1]
    else:
        reasons += extra_deliveries(root, stage)
    return reasons


def extra_deliveries(root, stage) -> list[str]:
    """Entregas de más en una etapa que no cambia código: llegó al código, transformó o corrigió (8.4, punto 8)."""
    root = Path(root)
    since = _epoch(stage.get("started_at")) or 0.0
    forward = str(_state(root).get("forward_folder") or DEFAULT_FORWARD)
    reasons = []
    if (root / forward).exists() and not (stage.get("before") or {}).get("forward"):
        reasons.append(f"apareció la carpeta {forward}/: esta etapa no llega al código")
    for path in sorted((root / "_encore_refactor").rglob("transformation.md")):
        if fresh(path, since):
            reasons.append(f"hay un transformation.md nuevo ({_rel(root, path)}): esta etapa entrega un informe, no "
                           "cambios")
    bugs = root / "_encore_bugs"
    fixed = [p for p in sorted(bugs.glob("*/bugs/*/bug.md"))
             if fresh(p, since) and front_matter(p).get("status", "").lower() == "resolved"]
    fixed += [p for p in sorted(bugs.glob("*/bugs/*/DONE.md")) if fresh(p, since)]
    reasons += [f"hay un bug corregido en esta etapa ({_rel(root, p)}): esta etapa no corrige" for p in fixed]
    return reasons


M_SIN_CAMBIO = ("la entrega dice que aplicó cambios, pero ningún archivo del proyecto cambió desde que empezó la etapa: "
                "aplica el cambio o corrige la entrega para que diga que quedó preparado")


def _code_papers(root, stage, h, only=None) -> tuple[str | None, list[Path]]:
    """`(tipo, papeles)` de una etapa que cambia código. El papel es el `transformation.md` o el `bug.md` que su
    entrega nombra y que calza con el patrón de su ficha, sea o no de esta etapa: no cualquier archivo con ese
    nombre. Con `only`, de las entregas cuenta nada más que ese archivo. Una etapa que no cambia código: `(None, [])`.
    """
    root = Path(root)
    checks = (FICHAS.get(stage.get("agent")) or {}).get("closes_with", ())
    kind = next((data for what, data in checks if what == "result"), None)
    if kind is None:
        return None, []
    name = "transformation.md" if kind == "transformation" else "bug.md"
    patterns = [_fill_path(data, _out_name(root)) for what, data in checks if what == "glob"]
    return kind, [root / a for a in _artifacts(root, h)
                  if a.rsplit("/", 1)[-1] == name and any(fnmatch.fnmatch(a, pattern) for pattern in patterns)
                  and only in (None, a)]


def _new_diffs(kind, paper, since) -> list[Path]:
    """El cambio propuesto que acompaña a ese papel: sus `.diff` de esta etapa y con contenido."""
    found = paper.parent.glob("CHG-*.diff") if kind == "transformation" else (paper.parent / "fix").glob("*.diff")
    return [d for d in sorted(found) if fresh(d, since) and d.stat().st_size > 0]


def code_result(root, stage, h, only=None) -> tuple[str | None, list[str]]:
    """`(aplicado | preparado | None, razones)` de una etapa que cambia código. Se lee de los archivos de la entrega,
    no de lo que diga el handoff (8.4, punto 9). Con `only`, de las entregas cuenta nada más que ese archivo."""
    root = Path(root)
    kind, papers = _code_papers(root, stage, h, only)
    if kind is None:
        return None, []
    since = _epoch(stage.get("started_at")) or 0.0
    files = [p for p in papers if fresh(p, since)]  # solo cuentan los papeles de esta etapa
    heads = [{key: value.lower() for key, value in front_matter(p).items()} for p in files]
    if kind == "transformation":
        applied = any(fm.get("state") == "applied" and fm.get("green_after") == "true" for fm in heads)
        sample = "CHG-NNN.diff"
    else:
        applied = any(fm.get("status") == "resolved" and fm.get("resolution_kind") == "fixed" for fm in heads)
        sample = "fix/CHG-NNN.diff"
    if applied:
        if not edits_allowed(root):
            return "aplicado", ["la entrega dice que aplicó cambios, pero este proyecto no permite tocar el código "
                                "(.encorelab/config.json)"]
        before = (stage.get("before") or {}).get("tree")    # una etapa que empezó sin firma no se comprueba
        if before and before == tree_signature(root):
            return "aplicado", [M_SIN_CAMBIO]
        return "aplicado", []
    if any(_new_diffs(kind, p, since) for p in files):
        return "preparado", []
    # El cambio propuesto sí está y es nuevo, pero el papel de su carpeta no se tocó en esta etapa: se dice eso, y no
    # que la etapa no dejó ningún cambio.
    for paper in papers:
        diffs = _new_diffs(kind, paper, since) if paper not in files and paper.is_file() else []
        if diffs:
            return "preparado", [f"hay un cambio propuesto nuevo ({_rel(root, diffs[0])}), pero el {paper.name} de su "
                                 f"carpeta ({_rel(root, paper)}) es anterior al inicio de la etapa: actualízalo en esta "
                                 "etapa (su estado y qué cambio propone) y vuelve a cerrar"]
    return "preparado", [f"la etapa no aplicó cambios y tampoco dejó un cambio propuesto ({sample})"]


def prepared_files(root, stage, h, only=None) -> list[str]:
    """Los archivos del cambio que una etapa dejó preparado y sin aplicar (sus `.diff`), para nombrárselos a la
    persona. Son los mismos que `code_result` da por buenos."""
    kind, papers = _code_papers(root, stage, h, only)
    since = _epoch(stage.get("started_at")) or 0.0
    return list(dict.fromkeys(_rel(root, d) for p in papers if fresh(p, since) for d in _new_diffs(kind, p, since)))


_NOTE_EMPTY = "El inventario no encontró nada que ordenar: la ruta termina aquí."
_NOTE_PRUNE = ("La primera oportunidad es borrar código que parece no usarse. Eso no se hace sin ti: la ruta termina "
               "aquí y el inventario queda en _encore_refactor/{contexto}/.")


def resolve_choice(root, route, n) -> dict:
    """Fija la etapa por definir al cerrar la etapa `n` (8.5): la toma un especialista, o la ruta se acorta.

    Devuelve `{"notes", "agent", "shortened"}`; las notas van en la tarjeta de la etapa que se cierra. Sin etapa por
    definir que dependa de ese cierre no hace nada.
    """
    stages = route.get("stages") or []
    pending = next((s for s in stages if (s.get("choice") or {}).get("decided_at_close_of") == n
                    and not s["choice"].get("decided")), None)
    if pending is None:
        return {"notes": [], "agent": None, "shortened": None}
    checkpoint = _refactor_checkpoint(root)
    context, order = str(checkpoint.get("context") or ""), _order_of(checkpoint)
    verb = _verb_of(root, context, order[0]) if order else ""
    if not order or verb == "prune":               # borrar código nunca se hace sin la persona
        why = "prune" if order else "sin-oportunidades"
        route["stages"] = [s for s in stages if s is not pending]
        for number, stage in enumerate(route["stages"], 1):
            stage["n"] = number
        add_event(route, "shortened", why=why)
        note = _NOTE_PRUNE.replace("{contexto}", context) if order else _NOTE_EMPTY
        return {"notes": [note], "agent": None, "shortened": why}
    name = VERB_AGENT[verb]
    kind = ((_version(route, route.get("accepted")) or {}).get("inputs") or {}).get("kind")
    built = _build_stage(route, pending["n"], name, kind, [s for s in stages if s["n"] < pending["n"]],
                         _out_name(root))
    for key in ("agent", "alias", "why", "receives", "delivers", "receives_text", "delivers_text", "kind", "prep",
                "brief"):
        pending[key] = built[key]
    pending["choice"]["decided"] = {"opportunity": order[0], "verb": verb, "at": now()}
    add_event(route, "choice", n=pending["n"], agent=name, opportunity=order[0], verb=verb)
    notes = [f"La etapa {pending['n']} la hace {pending['alias']}: la primera oportunidad del inventario es "
             f"{VERB_WORDS[verb]} ({order[0]})."]
    if name == "encore-performance":               # ese límite se le dice a la persona en cuanto se sabe
        notes.append(f"{N_MEDIR[:1].upper()}{N_MEDIR[1:]}.")
    return {"notes": notes, "agent": name, "shortened": None}


def _card(root, stage, h, notes, prepared=()) -> dict:
    """La tarjeta de una etapa recién cerrada (9.7). Vive en el archivo de ruta, no en `cards.json`. `prepared` son
    los archivos del cambio que la etapa dejó sin aplicar (sus `.diff`), nombre o no nombre alguno su entrega."""
    from . import decisions
    since = _epoch(stage.get("started_at")) or 0.0

    def said(key):                                  # todos: los bloques muestran algunos y la copia para leer, todos
        return [" ".join(str(x).split()) for x in h[key]] if isinstance(h.get(key), list) else []
    made = [d["id"] for d in decisions.load(root) if d.get("id") and (_epoch(d.get("at")) or 0.0) >= since]
    # dónde quedan esas decisiones: el archivo que escribe `encorelab decide add`. A la persona ya no se le nombra
    report = _rel(root, decisions.report_path(root)) if made else None
    return {"n": stage.get("n"), "agent": stage.get("agent"), "alias": stage.get("alias"),
            "closed_at": stage.get("finished_at"), "summary": stage.get("summary"),
            "artifacts": _artifacts(root, h)[:12], "result": stage.get("result"), "risks": said("risks"),
            "open_questions": said("open_questions"), "decisions": made, "decisions_file": report,
            "prepared": list(prepared), "notes": list(notes)}


# ------------------------------------------------------------------ contexto de la ruta (8.3)
def _stage_names(route) -> str:
    """Las etapas en una línea: `1. alias (agente) · 2. alias (agente)`."""
    return " · ".join(f"{s.get('n')}. {s.get('alias')}" + (f" ({s['agent']})" if s.get("agent") else "")
                      for s in route.get("stages") or [])


def _context_block(route) -> str:
    """El bloque de la ruta para `inputs/contexto.md`, entre sus dos marcas."""
    def A(qid):
        return value_of(route, qid)
    limits = A("limites") or []
    scope = f"solo «{A('alcance-parte') or ''}»" if A("alcance") == "parte" else \
        "completo" if A("alcance") == "completo" else "no aplica"
    untouched = A("no-tocar-cuales") if "no-tocar" in limits and A("no-tocar-cuales") else "nada especial"
    if "tecnologia" in limits:
        untouched += " · la tecnología no se cambia"
    last = ("- **Aviso:** mientras dure esta ruta, la línea «Camino» de arriba no aplica. El trabajo lo guía "
            "`encorelab medida next`.")
    if route.get("status") == "terminada":
        last = (f"- **Estado:** ruta terminada el {when(route.get('finished_at'))[:10]}. La línea «Camino» de "
                "arriba vuelve a valer.")
    criterion = (route.get("success") or {}).get("criterion") or "se le pregunta a la persona al final"
    return "\n".join([CONTEXT_BEGIN, "## Ruta a la medida", "",
                      f"- **Objetivo:** {A('objetivo') or ''}",
                      f"- **Alcance:** {scope}",
                      f"- **Lo que no se toca:** {untouched}",
                      f"- **Cómo sabremos que quedó bien:** {criterion}",
                      f"- **Etapas:** {_stage_names(route)}",
                      last, CONTEXT_END])


def _context_file(root) -> Path:
    return output_dir(root) / "inputs" / "contexto.md"


def _context_read(root) -> tuple[bytes, str, str, tuple[int, int] | None]:
    """`contexto.md` tal como está guardado: sus bytes, su codificación, su fin de línea y dónde está el bloque.

    Ese archivo lo edita la persona con cualquier editor: UTF-8 con o sin BOM, UTF-16 o el de Windows. Se trabaja en
    bytes, como `setup_wizard.write_context`, para que lo que está fuera del bloque quede idéntico.
    """
    try:
        data = _context_file(root).read_bytes()
    except FileNotFoundError:
        data = b""
    if data[:2] in (b"\xff\xfe", b"\xfe\xff"):
        enc = "utf-16-le" if data[:2] == b"\xff\xfe" else "utf-16-be"
    else:
        enc = "latin-1"
        for name in ("utf-8", "cp1252"):
            with contextlib.suppress(UnicodeDecodeError):
                data.decode(name)
                enc = name
                break
    eol = "\r\n" if "\r\n".encode(enc) in data else "\n"
    begin, end = CONTEXT_BEGIN.encode(enc), CONTEXT_END.encode(enc)
    start = data.find(begin)
    stop = data.find(end, start) if start != -1 else -1
    return data, enc, eol, None if stop == -1 else (start, stop + len(end))


def _write_bytes(path, data) -> None:
    """Como `decisions._atomic_write`, en bytes: el archivo queda escrito entero o no se toca."""
    import stat
    import tempfile
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        mode = stat.S_IMODE(path.stat().st_mode)
    except OSError:
        mode = 0o644
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix=f".{path.name}.", suffix=".tmp")
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(data)
        with contextlib.suppress(OSError):
            os.chmod(tmp, mode)
        for attempt in range(60):                   # en Windows el reemplazo falla mientras otro proceso lee el destino
            try:
                os.replace(tmp, path)
                return
            except PermissionError:
                if attempt == 59:
                    raise
                time.sleep(0.05)
    finally:
        with contextlib.suppress(OSError):
            os.unlink(tmp)


def write_context_block(root, route) -> None:
    """Reemplaza su bloque en `<salida>/inputs/contexto.md`, o lo agrega al final. No toca nada fuera de él.

    El bloque se escribe con la codificación y el fin de línea que ya trae el archivo. Si el archivo no se puede leer
    o escribir, es un rechazo con el motivo: quien llama todavía no ha escrito nada.
    """
    path = _context_file(root)
    try:
        data, enc, eol, span = _context_read(root)

        def raw(text):
            return text.replace("\n", eol).encode(enc, "replace")

        if span is not None:
            data = data[:span[0]] + raw(_context_block(route)) + data[span[1]:]
        else:                                       # al final, después de una línea vacía
            data += (b"" if not data or data.endswith(raw("\n")) else raw("\n")) + (raw("\n") if data else b"") \
                + raw(_context_block(route) + "\n")
        _write_bytes(path, data)
    except OSError as e:
        where = path.relative_to(root).as_posix()
        raise Rejected(f"no pude anotar la ruta en {where} ({e}). Revisa que ese archivo se pueda abrir y guardar, y "
                       "repite el comando", 1) from None


def remove_context_block(root) -> None:
    """Quita su bloque y la línea vacía que lo precede. Sin archivo o sin las marcas no hace nada."""
    try:
        data, enc, _, span = _context_read(root)
        if span is None:
            return
        head, tail = data[:span[0]], data[span[1]:]
        ends = ("\r\n".encode(enc), "\n".encode(enc))
        cut = next((nl for nl in ends if tail.startswith(nl)), b"")
        tail = tail[len(cut):]
        cut = next((nl for nl in ends if head.endswith(nl + nl)), b"")
        head = head[:len(head) - len(cut)]
        _write_bytes(_context_file(root), head + tail)
    except OSError:                                 # dejar la ruta no se traba por este archivo
        return


def _setup_read(root) -> dict | None:
    """`setup.json` del proyecto, o `None` si falta, no se puede leer o no es un objeto."""
    try:
        data = json.loads((Path(root) / ENCORE_DIR / "setup.json").read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def _setup_write(root, data) -> None:
    from . import decisions
    decisions._atomic_write(Path(root) / ENCORE_DIR / "setup.json", json.dumps(data, indent=2, ensure_ascii=False) + "\n")


def set_objective_hint(root, text) -> dict | None:
    """Deja el objetivo donde lo lee `memory.brief_goal` (`setup.json`, `objective_hint`). Sin `setup.json`, nada.

    Devuelve lo que esa clave traía antes (ver `_was`), para reponerlo cuando la ruta termine o se deje. `None` si no
    escribió nada.
    """
    data = _setup_read(root)
    if data is None:
        return None
    was = _was(data, "objective_hint")
    data["objective_hint"] = str(text or "")
    _setup_write(root, data)
    return was


def restore_objective_hint(root, route) -> None:
    """Repone en `setup.json` el `objective_hint` que había antes de aceptar la ruta (`route["before"]`).

    Solo si lo que hay ahora sigue siendo el objetivo de la ruta: si alguien lo cambió entremedio (preparó el proyecto
    de nuevo, por ejemplo), ese es el que vale y no se pisa. Una ruta que no guardó lo que había no repone nada.
    """
    before = route.get("before")
    was = before.get("objective_hint") if isinstance(before, dict) else None
    data = _setup_read(root)
    if not isinstance(was, dict) or data is None:
        return
    if "objective_hint" not in data or data["objective_hint"] != str(value_of(route, "objetivo") or ""):
        return
    if _was(data, "objective_hint") == {"existed": bool(was.get("existed")), "value": was.get("value")}:
        return                                      # ya dice lo mismo que antes de la ruta
    if was.get("existed"):
        data["objective_hint"] = copy.deepcopy(was.get("value"))
    else:
        del data["objective_hint"]
    _setup_write(root, data)


def _give_back(root, route) -> None:
    """La ruta terminó o se dejó: lo que cambió en el proyecto para recorrerse vuelve a como estaba antes de ella.

    Son tres cosas: el `objective_hint` de `setup.json`, que tomó al aceptarse; los datos que sembró en `state.json`
    para los agentes de sus etapas; y el avance de esos agentes en `resume.json`, que es lo que `encorelab resume`
    muestra como «en curso». Así el ciclo normal no hereda nada de una ruta que ya no se recorre. Es un favor: si
    algo de esto falla, la ruta ya quedó guardada como terminada o dejada.
    """
    for undo in (restore_objective_hint, unseed, restore_progress):
        with contextlib.suppress(OSError, ValueError):
            undo(root, route)


# ------------------------------------------------------------------ resúmenes y `resume` (9.7, 9.8 y 9.10)
CARD_DECISIONS = 3                                  # las decisiones que detalla el resumen de una etapa
PENDING_TOP = 3                                     # los riesgos y lo abierto que un bloque muestra de cada etapa
_DATA_FILES = (".json", ".jsonl")                   # datos del kernel y de los agentes: no se le nombran a la persona


# Lo que un agente escribe en su entrega (qué hizo, un riesgo, algo que quedó abierto, una decisión, el motivo de una
# etapa detenida) se le muestra a la persona dentro de un bloque y en la copia para leer. Ahí no van los nombres
# internos que no dejan lugar a dudas: un comando de terminal de EncoreLab, un archivo interno (los de `.encorelab/` y
# los `.json` y `.jsonl` de una carpeta de salida), la carpeta `.encorelab/`, el permiso para aplicar cambios, el nombre
# de un agente y el código de una decisión que está en el registro del proyecto. Lo que puede ser del sistema de la
# persona no se toca: un `package.json`, un `datos/ventas.jsonl`, un código «D-123» que el registro no trae, una
# carpeta `encore-datos/`, una dirección web, un correo. Nunca se borra una oración: lo interno se cambia por palabras,
# junto con lo que suele decirse antes («el archivo x», «los tres archivos x, y y z», «mi decisión x»), para que la
# frase no quede con dos artículos ni con la palabra repetida.
#
# El texto se recorre una sola vez, de izquierda a derecha (`_filter` arma el patrón y `_reworded` dice qué va en lugar
# de cada calce): así una dirección web o un comando de la persona se saltan enteros, y un texto largo no demora.
_COMMAND_WORDS = "un comando de EncoreLab"
_FILE_WORDS = "un archivo interno de EncoreLab"
_CONFIG_WORDS = "la configuración de EncoreLab"
_FOLDER_WORDS = "la carpeta interna de EncoreLab"
_PERMISSION_WORDS = "permiso para aplicar cambios"  # con su artículo: «el permiso…», «del permiso…», «al permiso…»
_PERMISSION_ARTICLE = {"de": "del", "del": "del", "a": "al", "al": "al"}       # «de x» queda «del permiso…»
_DECISION_WORDS = "una decisión anotada"
_MANY = {"cmd": "comandos de EncoreLab", "file": "archivos internos de EncoreLab", "dec": "decisiones anotadas"}
_SOME_FILES = "unos archivos internos de EncoreLab"                # un comodín («claims/*.jsonl») nombra varios
_SEP = r"[/\\]"                                     # una ruta puede venir escrita al estilo de Windows
_PATH_START = r"(?<![\w/.\\~-])"                    # ahí empieza una ruta: no en medio de otra ni de una palabra
_PATH_HEAD = _PATH_START + rf"(?:[A-Za-z]:)?(?:[\w.~-]*{_SEP})*?"  # lo que trae antes de la carpeta interna (`./`, `C:\`)
_LINE = r"(?::\d+(?:[-:]\d+)?)?"                    # «x.json:12»: el número de línea se va con el archivo
_FILE_END = r"(?![\w-]|\.\w)" + _LINE               # ahí termina el nombre: «x.json5» y «x.jsonl.bak» son otra cosa
# Los niveles que se le miran a una ruta van con tope: sin él, una de miles de niveles se recorre entera desde cada uno
_DEEP = "{0,12}"
_DATA_TAIL = rf"{_SEP}(?:[\w.-]+{_SEP}){_DEEP}[\w.*-]*?\.jsonl?{_FILE_END}"       # un archivo de datos dentro de esa carpeta
# El nombre de un archivo de `.encorelab/` no termina a mitad de palabra: «.encorelab/respaldos/» es una carpeta
_DOT_FILE = rf"\.encorelab{_SEP}(?:(?:[\w.-]+|\*\*?){_SEP}){_DEEP}[\w*-]+(?:\.[\w*-]+)*(?![\w*-]|\.[\w*]|{_SEP}){_LINE}"
_DOT_FOLDER = rf"\.encorelab(?:(?:{_SEP}[\w.-]+){{1,12}}{_SEP}|{_SEP})?(?![\w*/\\-]|\.[\w*])"     # la carpeta, o una de adentro
_DOT_NAMED = rf"\.encorelab(?:{_SEP}[\w.-]*[\w-]){_DEEP}{_SEP}?(?![\w*/\\-]|\.[\w*])"      # después de «la carpeta»: sin su barra final
_IS_CONFIG = re.compile(rf"\.encorelab{_SEP}config\.json(?![\w-]|\.\w)")
_AGENT = r"encore-[a-z0-9]+(?:-[a-z0-9]+)*"
_TICKS = r"(?<!`)`+"                                # las comillas invertidas que abren un tramo, desde la primera
_BARE = r"[^\s`\"'<>«»]*[^\s`\"'<>«».,;:!?)]"       # un argumento suelto de un comando, sin el signo que cierra la frase
_VALUE = rf"(?:\"[^\"]*\"|'[^']*'|«[^»]*»|<[^<>]*>|{_BARE})"
# Lo que suele ir antes de algo interno y se va con ello, para que no queden dos artículos: «un», «este», «sus»…
_DETS = ("el|la|los|las|un|una|unos|unas|del|al|este|esta|estos|estas|ese|esa|esos|esas|aquel|aquella|su|sus|mi|mis|"
         "tu|tus|cada|otro|otra|otros|otras")
_NUMS = r"dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez|\d+"
_ARTICLES = frozenset(("", "el", "la", "los", "las", "un", "una", "unos", "unas", "del", "al"))
_CONTRACTED = {"del": "de ", "al": "a "}            # «del archivo x» pasa a «de un archivo interno…»
_LIST_SEP = r"(?:\s*,\s*|\s*,?\s+(?i:y|e|o|u)\s+)"  # entre dos cosas de una lista: «a, b y c»
_STOP_WORD = r"(?!(?i:y|e|o|u|ni|que|pero|para|cuando|luego|después|despues)(?![\w-]))"    # ahí sigue la frase
# Una palabra así antes de `encore-algo` dice que es algo de la persona (una carpeta, un repositorio), no un agente
_NOT_AN_AGENT = "carpeta|directorio|repositorio|repo|proyecto|paquete|rama|módulo|modulo|librería|libreria|biblioteca|tabla"
_ABBREVIATIONS = frozenset(("ej", "vs", "aprox", "pág", "págs", "pag", "pags", "art", "núm", "num", "nro", "cap", "fig",
                            "tel", "máx", "mín", "ref", "vol", "cf", "sr", "sra", "srta", "dr", "dra", "ud", "uds"))
_LAST_WORD = re.compile(r"([^\W\d_]+)\.$")
_BULLETS = "-*•·\u2013\u2014"                       # el signo de un ítem de una lista: un guion, corto o largo, o un punto
_OPENING, _CLOSING = "¿¡«“\"'([", "»”\"')]"
_ALREADY_NOTED = re.compile(r"\s+(?:\w+\s+){0,2}anotad")           # «…quedó anotada»: no se dice «anotada» dos veces
_TRAILING_COLONS = re.compile(r"(?:\s*:)+\s*\.?$")
_FILTERS: dict = {}                                 # los patrones de cada proyecto, armados una vez (`_filter`)
_COMMANDS: dict = {}                                # y los de los comandos, que son los mismos en todos


def _lead(p, nouns, before, after) -> str:
    """Lo que suele decirse antes de algo interno: «el archivo », «los tres comandos », «su archivo de configuración: ».
    `nouns` va en singular; el plural queda en el grupo `<p>pl`: con él, la lista que sigue se dice junta."""
    return (rf"\b(?:(?P<{p}det>(?i:{_DETS}))\s+)?(?:(?i:{_NUMS})\s+)?(?:(?i:{before})\s+)?"
            rf"(?P<{p}noun>(?i:{nouns}))(?P<{p}pl>(?i:s))?(?:\s+(?i:{after}))?\s*:?\s+")


def _ticked(name, pattern) -> str:
    """Eso mismo, entre comillas invertidas o sin ellas. Las comillas se van solo si vienen de a par: en `x: false` la
    que abre no es de `x`, y el tramo entero se mira por dentro (regla «tick» de `_filter`)."""
    return rf"(?P<{name}>{_TICKS})?{pattern}(?({name})(?P={name})(?!`))"


def _command(p) -> tuple[str, str]:
    """Cómo se reconoce un comando de terminal de EncoreLab: `(suelto, comienzo)`. Los subcomandos, sus acciones y sus
    opciones con valor salen del analizador de argumentos (`cli.command_shapes`); de `medida answer` y `medida mode`
    se conocen además las preguntas y sus respuestas cerradas. El nombre del producto («EncoreLab») y los comandos
    del asistente (`/encorelab`, `$encorelab medida`) no calzan: van con mayúscula o con su signo delante.

    Suelto, el comando llega hasta su último argumento reconocible: una acción, una opción con su valor, un texto
    entre comillas, una redirección, o algo que no es una palabra corriente (una ruta, `clave=valor`, un código, un
    agente). Una palabra corriente se va con el comando solo si justo después viene una opción o una redirección.
    Antes del subcomando pueden ir las opciones generales (`encorelab --root <carpeta> resume`), y una sin valor
    cierra el comando por sí sola (`encorelab --version`); también salen del analizador (`cli.general_options`).
    `p`: el prefijo de los grupos del patrón (uno por subcomando, para que cada uno acepte solo lo suyo)."""
    from .cli import command_shapes, general_options
    ahead = rf"(?=(?:\s+{_STOP_WORD}[^\W_][\w-]*)?\s+(?:--?[A-Za-z]|[\d&]?>|\|\s*[\w./]))"
    loose = [rf"--?[A-Za-z][\w-]*(?:={_VALUE})?(?![\w-])", r"-\d+(?![\w.-])", r"\"[^\"]*\"|'[^']*'|«[^»]*»|<[^<>]*>",
             rf"[\d&]?>>?(?:&\d|\s*{_BARE})", r"\|\s*[\w./-]+(?![\w-])", rf"(?=[^\s`]*[/_=\\]){_BARE}",
             r"[\w-]+(?:\.[\w-]+)+(?![\w-])", r"[A-Z]+-\d+(?![\w-])", rf"{_AGENT}(?![\w-])",
             rf"{_STOP_WORD}[^\W_][\w-]*{ahead}"]
    ids = "|".join(map(re.escape, sorted(_all_ids(), key=len, reverse=True)))
    closed = {value for q in (*QUESTIONS.values(), *FOLLOWUPS.values()) for value, _ in q["options"]}
    closed = "|".join(map(re.escape, sorted(closed | {value for value, _ in SAME_OPTIONS}, key=len, reverse=True)))
    known = {"medida": [rf"answer(?:\s+(?:{ids})(?![\w-])(?:\s+(?:{closed})(?![\w-]))?)?",
                        rf"mode(?:\s+(?:{'|'.join(ROUTE_MODES)})(?![\w-]))?"]}
    shapes = command_shapes()
    names, theirs = [], []
    for i, (name, (actions, valued)) in enumerate(shapes.items()):
        names.append(rf"(?P<{p}{i}>{re.escape(name)})")
        args = [rf"(?:{'|'.join(map(re.escape, valued))})(?:=|\s+){_STOP_WORD}{_VALUE}"] if valued else []
        args += known.get(name, [])
        args += [rf"(?:{'|'.join(map(re.escape, actions))})(?![\w-])"] if actions else []
        if args:                                    # lo que es de ese subcomando vale solo después de él
            theirs.append(rf"(?({p}{i})(?:{'|'.join(args)})|(?!))")
    # Lo que puede ir antes de `encorelab` y entre él y el subcomando va con tope: sin él, un texto que lo repite
    # miles de veces se mira entero desde cada repetición
    start = r"(?<![\w/$.\\@-])(?:[A-Za-z_][A-Za-z0-9_]*=[^\s`]{0,120}\s+){0,6}(?:python3?(?:\.\d+)?\s+-m\s+)?encorelab\s+"
    flags, options = general_options()
    flag = rf"(?:{'|'.join(map(re.escape, sorted(flags, key=len, reverse=True)))})(?![\w-])"
    option = rf"(?:{'|'.join(map(re.escape, options))})(?:=|\s+)(?:\"[^\"`]*\"|'[^'`]*'|[^\s`]+)"
    general = rf"(?:(?:{option}|{flag})\s+){{0,4}}"
    alone = rf"(?:{option}\s+){{0,4}}{flag}"             # `encorelab --version` no lleva subcomando
    return (rf"{start}(?:{general}(?:{'|'.join(names)})(?![\w-])(?:\s+(?:{'|'.join([*theirs, *loose])}))*|{alone})",
            rf"{start}(?:{general}(?:{'|'.join(map(re.escape, shapes))})(?![\w-])|{alone})")


def _command_item(p) -> str:
    """Un comando de EncoreLab, suelto o entre comillas invertidas. Entre comillas invertidas se va el tramo entero
    (`cd tienda && encorelab facts`), salvo que el comando venga citado dentro de otro, que es de la persona
    (`git commit -m "encorelab medida start"`)."""
    loose, begins = _command(p)
    before = r"(?:[^`\"']|\"[^\"`]*\"|'[^'`]*')*?"
    closes = rf"(?=[^`]+(?P={p}q)(?!`))"            # el tramo cierra: se mira una vez, antes de buscarle el comando
    return rf"(?:(?P<{p}q>{_TICKS}){closes}{before}{begins}[^`]*(?P={p}q)(?!`)|(?:{_TICKS})?{loose}`*)"


def _filter(own=()) -> dict:
    """Los patrones del filtro para un proyecto. `own` son sus datos (`_own_words`): el nombre de su carpeta de
    salida, cuando no se llama `_encore_…`, y los códigos de las decisiones que su registro trae. Sin `own` valen
    solo las reglas fijas: ningún código de decisión se toca."""
    out, ids = own or ("", ())
    found = _FILTERS.get((out, ids))
    if found is not None:
        return found
    agents = "|".join(sorted((re.escape(name) for name in FICHA_TEXT if name.startswith("encore-")), key=len, reverse=True))
    files = [rf"{_PATH_HEAD}(?:{_DOT_FILE}|_encore_[\w-]*{_DATA_TAIL})",
             rf"{_PATH_START}(?:[\w.]+-)*?(?:{agents})\.jsonl?{_FILE_END}"]        # el de un agente, sin su carpeta
    if out:                                         # la carpeta de salida con otro nombre: solo al comienzo de la ruta
        files.append(rf"{_PATH_START}(?:\.{_SEP})?{re.escape(out).replace('/', _SEP)}{_DATA_TAIL}")
    item = _ticked("fq", rf"(?:{'|'.join(files)})")
    file_lead = _lead("f", "archivo|fichero|ruta", "siguientes?|mism[oa]s?",
                      "de configuración|de estado|de datos|de EncoreLab|intern[oa]s?|JSONL?|llamad[oa]s?")
    command_lead = _lead("c", "comando", "siguientes?|mismos?|primer|último|nuevos?",
                         "de (?:la )?terminal|de consola|de EncoreLab|siguientes?|internos?")
    inner = [
        ("keep", rf"(?<![\w+.@-])(?:[A-Za-z][\w+.-]*://[^\s`<>\"'«»]+|[\w.+-]+@[\w-]+(?:\.[\w-]+)*)"
                 rf"|\b(?i:{_NOT_AN_AGENT})\s+`*{_AGENT}(?![\w-])`*"),
        ("file", rf"(?:{file_lead})?(?P<fitem>{item})"),
        ("dir", rf"\b(?:(?P<gdet>(?i:{_DETS}))\s+)?(?i:carpeta|subcarpeta|directorio)\s+"
                + _ticked("gq", _PATH_HEAD + _DOT_NAMED) + "|" + _ticked("gr", _PATH_HEAD + _DOT_FOLDER)),
        ("perm", r"(?:\b(?P<pfem>(?i:opción|opcion|bandera|clave|variable|propiedad))\s+|(?:\b(?P<pprep>(?i:de|a))\s+)?"
                 r"(?:\b(?P<pdet>(?i:el|del|al|un|este|ese))\s+(?:(?i:permiso|ajuste|campo|parámetro|parametro|flag)\s+)?)?)"
                 + _ticked("pq", r"\ballowLegacyEdits\b")),
        ("agent", rf"(?:\b(?P<adet>(?i:el|la|del|al|un|una|este|ese|otro))\s+)?(?:\b(?P<anoun>(?i:agente|subagente))\s+)?"
                  + _ticked("aq", rf"(?<![\w/.\\-])(?P<aname>{_AGENT})(?![\w/\\-])(?!\.\w)")),
    ]
    if ids:
        one = rf"(?<![\w/-])(?:{'|'.join(map(re.escape, ids))})(?![\w-]|/\w)"
        one = rf"(?:`{one}`|{one})"
        lead = (rf"(?:\b(?:(?P<ddet>(?i:{_DETS}))\s+)?(?:(?:(?i:{_NUMS})\s+)?(?P<dnoun>(?i:decisi(?:ón|on|ones)))"
                rf"(?:\s+(?i:anotadas?|registradas?|tomadas?))?(?:\s+(?i:número|numero|n\.?[º°]))?\s*:?\s+(?P<dpar>\(\s*)?)?)?")
        again = r"(?:(?i:la|el|las|los)\s+)?(?:(?i:decisi(?:ón|on|ones))\s+)?"       # «la D-001 y la decisión D-002»
        inner.append(("dec", rf"{lead}(?P<dlist>{one}(?:{_LIST_SEP}{again}{one})*)(?(dpar)\s*\))"))
    if not _COMMANDS:                               # lo de los comandos no depende del proyecto: se arma una vez
        _COMMANDS.update(first=_command_item("c"), more=re.compile(_command_item("n")))
    full = [inner[0], ("cmd", rf"(?:{command_lead})?{_COMMANDS['first']}"), *inner[1:],
            ("tick", rf"(?P<tk>{_TICKS})(?P<tin>[^`]+)(?P=tk)(?!`)")]
    if len(_FILTERS) >= 16:                         # un proceso largo con muchos proyectos: no se guardan todos
        _FILTERS.clear()
    found = _FILTERS[(out, ids)] = {
        "full": re.compile("|".join(f"(?P<{name}>{pattern})" for name, pattern in full)),
        "inner": re.compile("|".join(f"(?P<{name}>{pattern})" for name, pattern in inner)),      # dentro de `…`
        "item": re.compile(item), "command": _COMMANDS["more"], "sep": re.compile(_LIST_SEP),
        "maybe": re.compile("|".join(["encore", "allowLegacyEdits", *(["D-"] if ids else []),
                                      *([re.escape(out)] if out else [])]))}
    return found


def _own_words(root) -> tuple:
    """Lo que el filtro necesita saber de este proyecto: el nombre de su carpeta de salida, cuando no se llama
    `_encore_…` (sus archivos de datos son internos solo al comienzo de una ruta), y los códigos de las decisiones que
    su registro trae (`decisions.load`, el mismo que lee el resumen de etapa). Un código que no está en el registro
    puede ser de la persona y no se toca."""
    from . import decisions
    out = _out_name(root)
    ids = sorted({d["id"] for d in decisions.load(root)}, key=lambda code: (-len(code), code))
    return "" if re.fullmatch(r"_encore_[\w-]*", out) else out, tuple(ids)


def _opens(text, at) -> bool:
    """Lo que empieza en esa posición abre una oración (la primera o cualquier otra) o un ítem de una lista: ahí lo
    reemplazado parte con mayúscula. Después de una abreviatura («p. ej.», «vs.», «pág.») o de un punto que no cierra
    nada («X=. »), no."""
    while at and text[at - 1] in _OPENING:
        at -= 1
    if not at:
        return True
    end = at
    while end and text[end - 1].isspace():
        end -= 1
    if end == at or not end:
        return False
    mark, before = text[end - 1], end - 1
    if mark in _BULLETS and (not before or text[before - 1] == "\n"):      # «- », al comienzo de un ítem
        return True
    while end and text[end - 1] in _CLOSING:        # la comilla o el paréntesis que cierra la oración anterior
        end -= 1
    if not end or text[end - 1] not in ".!?…":
        digits = before                             # «2) », al comienzo de un ítem
        while mark == ")" and digits and text[digits - 1].isdigit():
            digits -= 1
        return mark == ")" and digits < before and (not digits or text[digits - 1] == "\n")
    if text[end - 1] != ".":
        return True
    if end == 1 or text[end - 2].isspace() or text[end - 2] in "=/\\":
        return False
    word = _LAST_WORD.search(text, max(0, end - 12), end)
    return word is None or word.group(1).lower() not in _ABBREVIATIONS


def _phrase(one, many, n, det="", same=True) -> str:
    """Las palabras que van en lugar de `n` cosas internas, con lo que traían antes: «del» y «al» dejan su «de» y su
    «a»; un artículo se va («el archivo x» queda «un archivo interno…»); «este», «su», «cada» u «otro» se quedan
    cuando lo reemplazado es la misma palabra que traía la frase (`same`): «su archivo interno de EncoreLab»."""
    low = det.lower()
    head = _CONTRACTED.get(low, "")
    keep = det if same and low not in _ARTICLES and low.endswith("s") == (n > 1) else ""
    if n > 1:
        return f"{head}{keep} {n} {many}" if keep else f"{head}{n} {many}"
    return f"{head}{keep} {one.split(' ', 1)[1]}" if keep else head + one


def _listed(text, at, end, rules, item) -> tuple[int, int]:
    """Cuántas cosas más de esa clase siguen en la lista que empezó («…, b y c») y dónde termina la lista."""
    n = 0
    while True:
        sep = rules["sep"].match(text, at, end)
        more = sep and rules[item].match(text, sep.end(), end)
        if not more:
            return n, at
        n, at = n + 1, more.end()


def _closes_emphasis(text, at, item, marks) -> bool:
    """Los asteriscos pegados al final de un archivo cierran una negrita o una cursiva, y no son un comodín: justo
    antes del archivo hay otros tantos («**x**»), o más atrás en la misma línea quedó abierto un tramo con esos mismos
    («**Nota: revisa x**»). `at`: dónde empieza el archivo; `item`: el archivo con sus asteriscos; `marks`: cuántos.

    Con un solo asterisco se mira con más cuidado, porque también es un comodín corriente: después de una barra
    («carpeta/*») lo es siempre, y lo que abre la cursiva tiene que ser una palabra, no otro comodín («*.json»)."""
    if text[max(0, at - marks):at] == "*" * marks:
        return True
    if marks == 1 and not item[-2:-1].isalnum():
        return False
    start = text.rfind("\n", 0, at) + 1
    line = text[max(start, at - 200):at]                           # con tope: un texto largo no se mira entero cada vez
    word = r"[^\W\d_][\w-]*[:,;]?(?:\s|$)" if marks == 1 else r"[\w.`(\[¿¡«\"']"
    opened = [m.start() for m in re.finditer(rf"(?<![*\w])\*{{{marks}}}(?={word})", line)]
    closed = [m.start() for m in re.finditer(rf"(?<=[^\s*])\*{{{marks}}}(?![*\w])", line)]
    if at - 200 > start:                         # el tope cortó la línea: se cuenta en orden, y un cierre sin nada
        depth, closes = 0, set(closed)           # abierto (de un tramo que quedó a medias) no cuenta
        for p in sorted(closes.union(opened)):
            if p not in closes:
                depth += 1
            elif depth:
                depth -= 1
        return depth > 0
    return len(opened) > len(closed)


def _reworded(m, end, rules) -> tuple[str, int]:
    """Lo que va en lugar de ese calce del filtro, y hasta dónde llega lo reemplazado (una lista después de «los
    archivos» o «los comandos» se va entera). Si abre una oración, parte con mayúscula."""
    kind, text, stop = m.lastgroup, m.string, m.end()
    if kind == "keep":                              # una dirección web, un correo, una carpeta de la persona
        return m.group(), stop
    if kind == "tick":                              # un tramo entre comillas invertidas que no es un comando de EncoreLab
        return f"{m.group('tk')}{_scan(text, rules, 'inner', m.start('tin'), m.end('tin'))}{m.group('tk')}", stop
    if kind == "cmd":
        more, stop = _listed(text, stop, end, rules, "command") if m.group("cpl") else (0, stop)
        new = _phrase(_COMMAND_WORDS, _MANY["cmd"], 1 + more, m.group("cdet") or "")
    elif kind == "file":
        det, head = m.group("fdet") or "", _CONTRACTED.get((m.group("fdet") or "").lower(), "")
        more, stop = _listed(text, stop, end, rules, "item") if m.group("fpl") else (0, stop)
        at, item = m.start("fitem"), text[m.start("fitem"):stop]
        marks = len(item) - len(item.rstrip("*"))
        if marks and _closes_emphasis(text, at, item, marks):
            stop, item = stop - marks, item[:-marks]                # son de la negrita, no un comodín, y se quedan
        if "*" in item:
            new = head + _SOME_FILES
        elif not more and _IS_CONFIG.search(item):
            new = head + _CONFIG_WORDS
        elif item.endswith(("/", "\\")):            # «**.encorelab/respaldos/**»: sin los asteriscos, es una carpeta
            new = head + _FOLDER_WORDS
        else:
            new = _phrase(_FILE_WORDS, _MANY["file"], 1 + more, det, (m.group("fnoun") or "").lower() == "archivo")
    elif kind == "dir":
        new = _CONTRACTED.get((m.group("gdet") or "").lower(), "") + _FOLDER_WORDS
    elif kind == "perm":
        if m.group("pfem"):                         # «la opción x»: la palabra se queda, para que lo demás concuerde
            new = f"{m.group('pfem')} del {_PERMISSION_WORDS}"
        else:
            low = (m.group("pprep") or m.group("pdet") or "").lower()
            new = f"{_PERMISSION_ARTICLE.get(low, 'el')} {_PERMISSION_WORDS}"
    elif kind == "agent":
        det = m.group("adet") or ""
        alias = FICHA_TEXT.get(m.group("aname"), {}).get("alias")
        if alias is None and m.group("anoun") and det.lower() not in _ARTICLES:
            new = f"{det} agente"                   # «ese agente encore-x»: «ese agente»
        else:
            new = _CONTRACTED.get(det.lower(), "") + (alias or "un agente")
    else:                                           # los códigos de decisión
        from . import decisions
        det, listed = m.group("ddet") or "", m.group("dlist")
        n = len(decisions.ID_RE.findall(listed))
        one, many = _DECISION_WORDS, _MANY["dec"]
        if _ALREADY_NOTED.match(text, stop, end):
            one, many = one.rsplit(" ", 1)[0], many.rsplit(" ", 1)[0]
        if n > 1 and re.search(r"\s[oOuU]\s", listed):          # «D-001 o D-002»: una de las dos
            new = f"{_CONTRACTED.get(det.lower(), '')}una de {n} {many}"
        else:
            new = _phrase(one, many, n, det, bool(m.group("dnoun")))
    return (new[:1].upper() + new[1:] if _opens(text, m.start()) else new), stop


def _scan(text, rules, which="full", start=0, end=None) -> str:
    """Ese tramo del texto con cada cosa interna cambiada por sus palabras (`_reworded`)."""
    end = len(text) if end is None else end
    parts, at = [], start
    while True:
        m = rules[which].search(text, at, end)
        if m is None:
            break
        new, stop = _reworded(m, end, rules)
        parts += (text[at:m.start()], new)
        at = stop
    parts.append(text[at:end])
    return "".join(parts)


def _person_words(text, own=()) -> str:
    """Ese texto de un agente, en una línea y sin nombres internos: un comando de EncoreLab, un archivo interno, la
    carpeta interna, el permiso para aplicar cambios y un agente van con palabras (cada agente con su alias; uno sin
    ficha, «un agente»). `own`: lo que el filtro sabe del proyecto (`_own_words`); sin eso no se tocan los códigos de
    decisión."""
    lines = (" ".join(line.split()) for line in str(text or "").splitlines())
    said = "\n".join(filter(None, lines))           # va en una línea; mientras se filtra, se recuerda dónde empezaba cada una
    rules = _filter(own)
    if rules["maybe"].search(said):
        said = _scan(said, rules)
    return said.replace("\n", " ")


def _full_stop(text) -> str:
    """Esa frase con su punto final. Si termina en dos puntos, el punto los reemplaza: nunca queda «:.»."""
    return _sentence(_TRAILING_COLONS.sub("", str(text).rstrip()))


def _agent_said(text, own=()) -> str:
    """Una frase de un agente como va en un bloque: sin nombres internos y con punto final. Sin texto: vacío."""
    text = _person_words(text, own)
    return _full_stop(text) if text else ""


def _chained(text, own=()) -> str:
    """Lo mismo para una frase que va encadenada con «·» a otras: sin su punto final, que lo lleva la línea."""
    text = _TRAILING_COLONS.sub("", _person_words(text, own))
    return text[:-1].rstrip() if text.endswith(".") and not text.endswith("..") else text


def _decision_words(d, own=()) -> str:
    """Una decisión como la lee la persona: lo que se habría preguntado y lo elegido. Sin su código y sin nombres
    internos."""
    return f"{_person_words(d.get('question'), own)} → {_person_words(d.get('chosen'), own)}"


def render_stage_summary(root, route, stage) -> str:
    """El resumen de una etapa cerrada, a partir de su tarjeta (9.7). Es para la persona: las decisiones van en
    palabras (hasta `CARD_DECISIONS`), y de los riesgos y de lo abierto, hasta `PENDING_TOP`; los demás están en la
    copia para leer."""
    from . import decisions
    card, own = stage.get("card") or {}, _own_words(root)
    did = _cut(_person_words(card.get("summary") or stage.get("summary"), own), SUMMARY_MAX)
    lines = [f"Etapa {stage.get('n')} de {len(route.get('stages') or [])} cerrada · {stage.get('alias')}",
             f"Hizo: {_full_stop(did) if did else ''}", _delivered_line(card)]
    if card.get("result"):
        lines.append(_result_line(card["result"]))
    made = card.get("decisions") or []
    if made:
        known = {d.get("id"): d for d in decisions.load(root)}
        found = [known[did] for did in made if did in known]
        if found:
            lines.append("Decidió sin preguntarte:")
            lines += [f"  · {_decision_words(d, own)}" for d in found[:CARD_DECISIONS]]
            rest = len(made) - len(found[:CARD_DECISIONS])
            lines += [f"  · y {rest} más"] if rest else []
        else:                                       # el registro de decisiones ya no las trae: se dice cuántas fueron
            lines.append(f"Decidió sin preguntarte: {count(len(made), 'una decisión', 'decisiones')}.")
    lines += [*_pending_lines(card, PENDING_TOP, readable_name(root), own), *(card.get("notes") or [])]
    return "\n".join(line for line in lines if line)


def _for_person(files) -> list[str]:
    """De esos archivos, los que se le nombran a la persona en un bloque. Los de datos (`.json`, `.jsonl`) no van:
    siguen en el archivo de ruta y en la copia para leer."""
    return [rel for rel in files if not rel.lower().endswith(_DATA_FILES)]


def _common_folder(files) -> str:
    """La carpeta que comparten esos archivos. Sin archivos, o sin carpeta común: texto vacío."""
    try:
        folder = posixpath.commonpath([posixpath.dirname(rel) for rel in files]) if files else ""
    except ValueError:                              # rutas que no se pueden comparar
        folder = ""
    return "" if folder in (".", "/") else folder


def _in_folder(files, top=None) -> tuple[str, str]:
    """Esos archivos, para nombrárselos a la persona sin repetir la carpeta: `(carpeta, nombres)`.

    Dos o más archivos bajo una misma carpeta: la carpeta va una vez y los nombres van relativos a ella («a.md, b.md
    y c.md»). Uno solo, o sin carpeta común: la carpeta queda vacía y los nombres van enteros. `top`: cuántos se
    nombran antes de «y N más».
    """
    files = list(files)
    folder = _common_folder(files) if len(files) > 1 else ""
    names = [posixpath.relpath(rel, folder) for rel in files] if folder else files
    if top is not None and len(names) > top:
        return folder, f"{', '.join(names[:top])} y {len(names) - top} más"
    return folder, _and(names) if names else ""


def _placed(files) -> str:
    """Dónde quedaron esos archivos, en una frase, con cada carpeta larga dicha una sola vez.

    Si todos comparten carpeta, es la regla de `_in_folder`: «A/: a.md y b.md». Si no, y dos o más están bajo una
    misma carpeta larga (dos niveles o más que si no se repetirían), esos van juntos y los demás, enteros:
    «A/: a.md y b.md, y en docs/c.md». Sin nada largo que repetir, los nombres van como en `_in_folder`.
    """
    files = list(files)
    folder, names = _in_folder(files)
    shared = {_common_folder([a, b]) for i, a in enumerate(files) for b in files[i + 1:]} - {"", folder}
    inside = {deep: [rel for rel in files if rel.startswith(f"{deep}/")] for deep in shared
              if "/" in (posixpath.relpath(deep, folder) if folder else deep)}
    if not inside:
        return f"{folder}/: {names}" if folder else names
    deep = max(inside, key=lambda d: (len(inside[d]), d.count("/")))
    rest = [rel for rel in files if rel not in inside[deep]]
    return f"{deep}/: {_and(posixpath.relpath(rel, deep) for rel in inside[deep])}, y en {_and(rest)}"


def _delivered_place(card, skip=()) -> str:
    """La carpeta donde quedó lo que nombra la línea «Entregó» de esa tarjeta: la que comparten sus archivos o, con
    uno solo, la suya."""
    files = [rel for rel in _for_person(_card_files(card)) if rel not in skip]
    return _in_folder(files)[0] or (posixpath.dirname(files[0]) if len(files) == 1 else "")


def _delivered_line(card, skip=(), after=None) -> str:
    """La línea «Entregó» de una tarjeta: hasta seis archivos y, si son más, cuántos faltan. La carpeta que comparten
    se nombra una sola vez. Sin archivos que nombrarle a la persona: texto vacío.

    Para el resumen final, que junta varias etapas en un bloque: `skip` son los archivos que ese bloque ya nombra en
    otra línea, y `after`, la carpeta de la línea «Entregó» anterior (si es la misma, se dice así y no se repite).
    """
    files = [rel for rel in _for_person(_card_files(card)) if rel not in skip]
    folder, names = _in_folder(files, 6)
    if not names:
        return ""
    if after and after == _delivered_place(card, skip):
        return f"Entregó, en la misma carpeta: {names if folder else posixpath.basename(files[0])}"
    return f"Entregó, en {folder}/: {names}" if folder else f"Entregó: {names}"


def _result_line(result) -> str:
    """La línea «Resultado» de una etapa que cambia código."""
    return f"Resultado: {_RESULT_WORDS.get(result, _RESULT_WORDS['preparado'])}"


_PENDING = (("Riesgos", "risks"), ("Quedó abierto", "open_questions"))


_SAME_FILE = "el mismo archivo"                     # la copia para leer, cuando el bloque ya la nombró una línea antes
_THE_DETAIL = "el detalle de la ruta"               # y en el resumen final, que la nombra en su última línea


def _more_words(left, where) -> str:
    """«y N más», con el archivo donde están todos."""
    return f"y {left} más, en {where}" if where else f"y {left} más"


def _pending_lines(card, top=None, where=None, own=()) -> list[str]:
    """Las líneas «Riesgos» y «Quedó abierto» de una tarjeta, cada una con lo suyo encadenado con «·»; la que no tiene
    nada que decir no sale. Van sin nombres internos (`_chained`; `own` son las reglas del proyecto) y terminan en
    punto. `top`: cuántos se muestran; si hay más, cierra con «y N más, en <where>» (la copia para leer, que los trae
    todos). Sin `top` van todos: así los escribe la copia para leer.

    El archivo `where` se nombra una sola vez; si las dos líneas traen más, la segunda dice «el mismo archivo».
    """
    lines, named = [], False
    for label, key in _PENDING:
        items = (card or {}).get(key) or []
        if not items:
            continue
        shown = [_chained(item, own) for item in (items if top is None else items[:top])]
        if top is not None and len(items) > top:
            shown.append(_more_words(len(items) - top, _SAME_FILE if named and where else where))
            named = True
        lines.append(f"{label}: {_sentence(' · '.join(shown))}")
    return lines


def _pending_block(card, top, where, own=()) -> list[str]:
    """Lo mismo para el resumen final: uno por línea, cada uno con su punto. Uno solo va junto a su rótulo."""
    lines = []
    for label, key in _PENDING:
        items = (card or {}).get(key) or []
        if len(items) == 1:
            lines.append(f"{label}: {_agent_said(items[0], own)}")
        elif items:
            lines += [f"{label}:", *(f"  · {_agent_said(item, own)}" for item in items[:top])]
            if len(items) > top:
                lines.append(f"  · {_more_words(len(items) - top, where)}.")
    return lines


def _cut(text, top) -> str:
    """Ese texto en una línea y con `top` caracteres como mucho. Si no cabe, se corta entre dos palabras y cierra con «…»."""
    text = " ".join(str(text or "").split())
    if len(text) <= top:
        return text
    head = text[:top - 1]
    if text[top - 1] != " " and " " in head:        # la última palabra quedó partida: se saca entera
        head = head[:head.rfind(" ")]
    return head.rstrip(" ,;:") + "…"


# Dónde termina una oración: su signo final (con la comilla o el paréntesis que la cierre) y después el fin del texto
# o un espacio seguido de algo que no es una letra minúscula. Así «p. ej. los cobros» y «bug.md» no cuentan.
_SENTENCE_END = re.compile(r"[.!?…]+[»”\"')\]]*(?=\s+[^a-zñáéíóúü\s]|\s*$)")


def _cut_whole(text, top, first=False) -> str:
    """Como `_cut`, sin partir una oración: quedan las oraciones enteras que caben en `top` caracteres.

    Si ni la primera cabe: con `first` va esa primera oración entera, aunque pase de `top`; sin `first`, el corte
    entre dos palabras de `_cut`. Un texto sin ninguna oración cerrada se corta como en `_cut`.
    """
    text = " ".join(str(text or "").split())
    if len(text) <= top:
        return text
    ends = [m.end() for m in _SENTENCE_END.finditer(text)]
    fit = [end for end in ends if end <= top]
    if fit:
        return text[:fit[-1]]
    return text[:ends[0]] if first and ends else _cut(text, top)


def _delivery_folders(route) -> list[str]:
    """Las carpetas de primer nivel donde quedaron las entregas de las etapas hechas, en el orden en que aparecen.
    Los archivos de datos no cuentan (`_for_person`): la carpeta del kernel no es un lugar que la persona abra."""
    seen: list[str] = []
    for stage in route.get("stages") or []:
        if stage.get("status") != "hecha":
            continue
        for rel in _for_person([*((stage.get("card") or {}).get("artifacts") or []), *(stage.get("delivers") or [])]):
            first, slash, _ = rel.partition("/")
            if slash and first not in ("", ".", "..") and ":" not in first and first not in seen:
                seen.append(first)
    return seen


def _card_files(card) -> list[str]:
    """Los archivos que anotó una tarjeta, cada uno una vez: un archivo escrito de dos formas (`a/b.md` y `./a/b.md`)
    es el mismo. Es la regla de la línea «Entregó» del resumen de etapa y de la columna «Qué entregó»."""
    listed = (card or {}).get("artifacts") or []
    return list(dict.fromkeys(_tidy(rel) for rel in listed if rel))


def _delivered(stage) -> list[str]:
    """Los archivos que entregó una etapa hecha, como los anotó su tarjeta. Sin hacer o sin tarjeta: ninguno."""
    if stage.get("status") != "hecha":
        return []
    return _card_files(stage.get("card"))


def _prepared_of(stage) -> list[str]:
    """Los archivos del cambio que una etapa dejó preparado y sin aplicar. Los anota su tarjeta; una tarjeta
    anterior a la quinta corrección no los trae, y entonces valen los `.diff` que su entrega nombró."""
    if stage.get("status") != "hecha" or stage.get("result") != "preparado":
        return []
    card = stage.get("card") or {}
    if isinstance(card.get("prepared"), list):
        return list(dict.fromkeys(_tidy(rel) for rel in card["prepared"] if rel))
    return [rel for rel in _card_files(card) if rel.endswith(".diff")]


def _delivery_places(route, out) -> tuple[list[str], bool]:
    """Dónde quedó lo que entregaron las etapas hechas, para decírselo a la persona: `(lugares, son archivos)`.

    Hasta tres archivos se nombran, sin repetir y en orden: es lo que la persona abre (los de datos no cuentan, ver
    `_for_person`). Si son más, o si las tarjetas no anotaron ninguno, van las carpetas (`_delivery_folders`) o, sin
    ninguna, la carpeta de salida `out`.
    """
    files = _for_person(dict.fromkeys(rel for stage in route.get("stages") or [] for rel in _delivered(stage)))
    if 1 <= len(files) <= 3:
        return files, True
    return [f"{name}/" for name in _delivery_folders(route)] or [f"{out}/"], False


def route_decisions(root, route) -> list[dict]:
    """Las decisiones que los agentes tomaron sin preguntar desde que la ruta se aceptó."""
    from . import decisions
    since = _epoch((_version(route, route.get("accepted")) or {}).get("decided_at")) or 0.0
    return [d for d in decisions.load(root) if (_epoch(d.get("at")) or 0.0) >= since]


FINAL_BRIEF = 160                                   # lo que hizo una etapa anterior, en el resumen final
FINAL_DECISIONS = 10                                # las decisiones que el resumen final detalla


def _decided_by(route, d) -> str:
    """Quién hacía la etapa en que se tomó esa decisión, como se le dice a la persona: el alias de la etapa cuya
    tarjeta la anotó al cerrar o, si ninguna la trae, el de la última que había empezado. El agente que la anotó puede
    no tener ficha (un subagente de la etapa): a ella se le nombra la etapa. Antes de la primera etapa: texto vacío."""
    at, owner = _epoch(d.get("at")) or 0.0, None
    for stage in route.get("stages") or []:
        if d.get("id") and d.get("id") in ((stage.get("card") or {}).get("decisions") or []):
            return str(stage.get("alias") or "")
    for stage in route.get("stages") or []:
        since = _epoch(stage.get("started_at"))
        if since is not None and since <= at:
            owner = stage
    return str((owner or {}).get("alias") or "")


_KEPT_APART = ("Los cambios quedaron preparados y tu código sigue igual: lo que pediste cambiar no cambia hasta que "
               "alguien los aplique.")
_SHOW_THEM = "Muéstraselos a quien mantiene tu sistema."


def render_final(root, route) -> str:
    """El resumen final de la ruta, para la persona (9.8).

    Trae también lo que decía la tarjeta de la última etapa, porque esa tarjeta no se muestra aparte: qué hizo
    (entero; el de las etapas anteriores va acortado al final de una oración, que su tarjeta ya se mostró), qué
    entregó, cómo quedaron los cambios, qué se decidió sin preguntar y sus notas. Los riesgos y lo que quedó abierto
    van bajo cada etapa, uno por línea. Nada de esto nombra agentes, códigos de decisión ni archivos de datos.
    La copia para leer se nombra una sola vez, en la línea «El detalle de la ruta está en…»: si una etapa trae más
    riesgos de los que se muestran, dice «y N más, en el detalle de la ruta».
    """
    root = Path(root)
    out, stages, readable = _out_name(root), route.get("stages") or [], readable_name(root)
    own = _own_words(root)
    done = [s for s in stages if s.get("status") == "hecha"]
    last = done[-1] if done else None
    places, files = _delivery_places(route, out)
    results = [s["result"] for s in stages if s.get("result")]
    mixed = len(set(results)) > 1                   # unas etapas aplicaron y otras prepararon: cada una dice lo suyo
    lines = [f"Ruta a la medida terminada · {count(len(stages), 'una etapa', 'etapas')}",
             f"Pediste: «{value_of(route, 'objetivo') or ''}»"]
    diffs = list(dict.fromkeys(d for s in stages for d in _prepared_of(s)))
    where = prepared_where(route)                   # dónde quedaron los cambios sin aplicar: se dice siempre, entero
    named, place = False, None                      # si alguna etapa ya nombró sus entregas, y en qué carpeta
    for s in stages:
        card = s.get("card") or {}
        did = _cut_whole(_person_words(s.get("summary"), own), SUMMARY_MAX) if s is last else \
            _cut_whole(_person_words(s.get("summary"), own), FINAL_BRIEF, True)
        lines.append(f"  {s.get('n')}. {s.get('alias')}: {_full_stop(did) if did else ''}")
        under = []
        if not files and _delivered(s):             # son muchos para la última línea: cada etapa nombra los suyos
            under.append(_delivered_line(card, diffs, place))       # (los cambios preparados van en su propia línea)
            if under[-1]:
                named, place = True, _delivered_place(card, diffs) or None
        if mixed and s.get("result"):
            under.append(_result_line(s["result"]))
        lines += [f"     {line}" for line in (*under, *_pending_block(card, PENDING_TOP, _THE_DETAIL, own)) if line]
    # Cada línea se entiende sola: la de los cambios preparados nombra su carpeta entera, sin mandar a buscarla en
    # otra línea del bloque. Si las pocas entregas de la ruta comparten una carpeta larga con esos cambios, van en
    # esa misma línea («En esa misma carpeta quedaron tus entregas: …»): así la carpeta se nombra una sola vez.
    mine = [rel for rel in places if rel not in diffs] if files else []
    beside = _common_folder([*mine, *diffs]) if where and mine else ""      # con `where`, su línea sale siempre
    also = ""
    if "/" in beside:
        where = f"{beside}/: {_and(posixpath.relpath(d, beside) for d in diffs)}"
        also = (f" En esa misma carpeta {'quedó tu entrega' if len(mine) == 1 else 'quedaron tus entregas'}: "
                f"{_and(posixpath.relpath(rel, beside) for rel in mine)}.")
    if results and not mixed and results[0] == "aplicado":
        lines.append("Los cambios quedaron aplicados.")
    elif results and not mixed:
        lines.append(f"{_KEPT_APART} Están en {where}. {_SHOW_THEM}{also}" if where else f"{_KEPT_APART} {_SHOW_THEM}")
    elif where:
        lines.append(f"Los cambios preparados están en {where}. {_SHOW_THEM}{also}")
    shortened = any(e.get("type") == "shortened" for e in route.get("events") or [])
    noted = stages if shortened else [last] if last is not None else []
    lines += [note for s in noted for note in (s.get("card") or {}).get("notes") or []]
    made = route_decisions(root, route)
    if made:
        lines.append("Se tomó 1 decisión sin preguntarte:" if len(made) == 1 else
                     f"Se tomaron {len(made)} decisiones sin preguntarte:")
        for d in made[:FINAL_DECISIONS]:
            who = _decided_by(route, d)
            lines.append(f"  · {who}: {_decision_words(d, own)}" if who else f"  · {_decision_words(d, own)}")
        if len(made) > FINAL_DECISIONS:
            lines.append(f"  · y {len(made) - FINAL_DECISIONS} más")
        lines.append("Si alguna no te calza, dímelo.")
    if files:                                       # los cambios preparados ya se nombraron arriba
        if mine and not also:                       # (y las entregas también, si comparten su carpeta)
            lines.append(f"{'Tu entrega quedó' if len(mine) == 1 else 'Tus entregas quedaron'} en {_placed(mine)}.")
    elif not named:                                 # la carpeta no se repite si cada etapa ya dijo dónde quedó lo suyo
        lines.append(f"Las entregas quedaron en {_and(places)}.")
    lines.append(f"El detalle de la ruta está en {readable}.")
    if cycle_started(_state(root)):                 # con el ciclo ya empezado otra ruta a la medida no se puede armar
        lines.append(f"Para seguir con el ciclo completo: {slash_cycle(root)}.")
    else:
        lines.append("Si quieres otra ruta a tu medida (por ejemplo, para trabajar lo que apareció aquí): "
                     f"{slash_route(root)}. Para rehacer o renovar el sistema completo: {slash_cycle(root)}.")
    return "\n".join(lines)


def render_cards(root, route) -> str:
    """El resumen de cada etapa hecha y cuántas van (para `recap` y `status`)."""
    stages = route.get("stages") or []
    done = [s for s in stages if s.get("status") == "hecha"]
    return "\n\n".join([*(render_stage_summary(root, route, s) for s in done),
                        f"Ruta a la medida · etapas hechas: {len(done)} de {len(stages)}"])


_RESUME_NEXT = "Para seguir: `encorelab medida next`."
_RESUME_LEAVE = "Para dejarla: `encorelab medida leave --by human`."


def resume_info(root, state) -> dict | None:
    """Lo que `encorelab resume` dice de la ruta (6.3 y 9.10), o `None` si no hay nada que decir.

    Un archivo de ruta que existe y no se puede leer, o que no tiene la forma de 2.1, se nombra siempre, mande o no:
    es lo mismo que dicen `encorelab medida` y `medida next`. El hook lo sigue leyendo con manga ancha (para él un
    archivo ilegible es «sin ruta»), así que el ciclo no se bloquea por eso.
    """
    from .hooks.check_policy import route_governs
    root = Path(root)
    try:
        route = load(root)
    except DamagedRoute:
        seen = route_state(root) or {}
        return {"open": False, "status": seen.get("status"), "label": "dañada",
                "lines": [f"Ruta a la medida: {M_ROTA}"]}
    if route_governs(root, state) is None:          # no manda: a lo más, una línea que se suma al `resume` del ciclo
        seen = route_state(root)
        if seen is not None and seen["confirm"]:
            line = ("La ruta a tu medida terminó. Falta que digas si quedó bien: `encorelab medida next`."
                    if not cycle_started(state) else
                    "La ruta a tu medida terminó y quedó pendiente decir si quedó bien. Cuando quieras: `encorelab "
                    "medida answer exito-final <si, en-parte o no> --by human`.")
            # `confirm`: quedó algo pendiente con la persona, y `resume` lo dice antes de preguntar cómo trabajar
            info = {"open": False, "status": "terminada", "label": "terminada", "lines": [line], "confirm": True}
            if route is not None and _ran(route) and not cycle_started(state):
                info.update(lines=[*_finished_lines(root, route), line], lead=True)
            return info
        if seen is not None and seen["status"] in ROUTE_DRAFT and cycle_started(state):
            return {"open": False, "status": seen["status"], "label": "a medio armar",
                    "lines": ["Quedó una ruta a la medida a medio armar que ya no aplica. Para quitarla: `encorelab "
                              "medida leave --by human`."]}
        if seen is not None and seen["status"] == "terminada" and not cycle_started(state):
            if route is not None and _ran(route):
                return {"open": False, "status": "terminada", "label": "terminada",
                        "lines": _finished_lines(root, route), "lead": True}
            return _resume_recommended(root)
        return None
    return None if route is None else _resume_open(route)


_FINISHED_YOU = ("Si la persona pregunta por ella, cuéntasela desde ese archivo, sin comandos. El modo de trabajo y el "
                 "Preflight son del ciclo completo: se preguntan cuando ella pida el ciclo, no por esta línea.")
_NOT_SAID = "Falta decir si quedó bien"


def _ran(route) -> bool:
    """Una ruta terminada que se recorrió: tuvo etapas (no es una recomendación ni un «todavía no tengo una ruta»)."""
    return route["status"] == "terminada" and route.get("outcome") in ("ruta", "ruta-con-aviso")


def _finished_lines(root, route) -> list[str]:
    """Lo que `resume` cuenta de una ruta terminada mientras el ciclo no empieza. Va antes de lo del ciclo (`lead`):
    quien retoma tiene que saber que hubo una ruta, cómo terminó y que el modo y el Preflight no se piden por ella."""
    success = route.get("success") or {}
    words = _MET_WORDS if success.get("criterion") else _SERVED_WORDS
    met = words.get(success.get("met"), _NOT_SAID)
    on, asked = when(route.get("finished_at"))[:10], value_of(route, "objetivo")
    lines = [f"Ruta a la medida: terminó{f' el {on}' if on else ''}.{f' Pediste: «{asked}».' if asked else ''} "
             f"{met[:1].upper()}{met[1:]}. El detalle: {readable_name(root)}."]
    where = prepared_where(route)
    if where:
        lines.append(f"Quedaron cambios preparados y sin aplicar en {where}.")
    return [*lines, _FINISHED_YOU]


def _resume_recommended(root) -> dict | None:
    """La última ruta terminó recomendando una de las seis y el ciclo todavía no empieza: quien retoma lo tiene que
    saber, porque la ruta por defecto del proyecto puede ser otra. Solo lee; no cambia `setup.json` ni el estado."""
    try:
        route = load(root)
    except DamagedRoute:
        return None
    rec = (route or {}).get("recommendation")
    if not rec or route.get("outcome") != "recomendacion":
        return None
    why = PLAIN_WHY.get(rec["route"]) or rec.get("why") or ""
    return {"open": False, "status": "terminada", "label": "terminada",
            "lines": [f"La ruta a tu medida terminó con una recomendación: la ruta «{rec['route']}» ({why}). Si estás "
                      "de acuerdo, el ciclo se empieza con esa ruta."]}


def _resume_open(route) -> dict:
    """Lo que `resume` dice de una ruta abierta que manda (9.10)."""
    status, mode = route["status"], route.get("mode") if route.get("mode") in MODE_RULE else "por-etapas"
    if status == "entrevista":
        q = pending_question(route)
        where = "falta revisar lo que entendí" if q is None else \
            f"segunda vuelta: vas en la pregunta {q['i']} de {q['k']}" if q.get("num") is None else \
            f"vas en la pregunta {q['num']}"
        label = "a medio armar"
        lines = [f"Ahora: tienes una ruta a tu medida a medio armar ({where}). {_RESUME_NEXT} {_RESUME_LEAVE}"]
    elif status == "propuesta":
        label = "propuesta, falta tu respuesta"
        lines = [f"Ahora: tienes una ruta a tu medida propuesta (versión {(_proposed(route) or {}).get('n')}) y falta "
                 f"tu respuesta. Para verla: `encorelab medida next`. {_RESUME_LEAVE}"]
    else:
        stages = route.get("stages") or []
        running = next((s for s in stages if s.get("status") == "en-curso"), None)
        current = running or next((s for s in stages if s.get("status") == "pendiente"), None) or {}
        stop = ""
        if current.get("stopped"):
            why = current["stopped"].get("why")
            stop = f" La etapa {'está detenida' if running is not None else 'no pudo empezar'}: {_sentence(why)}"
        if status == "aceptada":
            label = "aceptada, falta empezar"
            where = f"Ya está aceptada y falta empezar la etapa 1 de {len(stages)}."
        else:
            label = "en curso"
            who = f"{current.get('alias')}" + (f" ({current['agent']})" if current.get("agent") else "")
            where = f"Vas en la etapa {current.get('n')} de {len(stages)}: {who}."
        lines = [f"Este proyecto lleva una ruta armada a tu medida. {where}{stop} {_RESUME_NEXT} {_RESUME_LEAVE}"]
        if not (stop and mode == "seguidas"):       # detenida se espera a la persona: la regla de «seguidas» no va
            lines.append(MODE_RULE[mode])
    return {"open": True, "status": status, "mode": mode, "label": label, "lines": lines}
