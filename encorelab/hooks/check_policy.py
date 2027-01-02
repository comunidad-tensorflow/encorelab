#!/usr/bin/env python3
"""Hooks de EncoreLab para Claude Code: la regla no destructiva y los modos que no preguntan.

``policy`` (evento PreToolUse). Bloquea Write/Edit/MultiEdit/NotebookEdit fuera de las carpetas de EncoreLab salvo
que ``.encorelab/config.json`` lo permita. Dentro de un proyecto con EncoreLab falla cerrado: config ausente, JSON
inválido o tipo incorrecto equivalen a ``allowLegacyEdits: false``. También protege los registros que solo escribe el
kernel (``config.json``, ``state.json``, ``decisions.json``, ``hypotheses.json`` y los riesgos aceptados) y el archivo
donde la persona responde las dudas (``<salida>/memoria/decisiones-piloto.md``): un agente no contesta por ella. En una
carpeta sin ``.encorelab/`` no opina nunca: ahí no hay proyecto que cuidar (por ejemplo, después de desinstalar).

En piloto automático y en etapa autónoma (ver ``work_mode``) también bloquea las herramientas de pregunta
(``AskUserQuestion`` y sus equivalentes) mientras el ciclo no haya concluido: el agente no pregunta, decide y lo
registra con ``encorelab decide add``.

``stop`` (evento Stop). En piloto automático, con el ciclo en curso y sin un aterrizaje anotado desde el último
avance de fase, le pide al agente una sola vez que siga en lugar de terminar el turno esperando a la persona. En etapa
autónoma hace lo mismo solo a mitad de una etapa: al cerrarla, el turno termina.
Nunca insiste (``stop_hook_active``) y ante cualquier error deja terminar: no puede atrapar a nadie.

Registro en ``.claude/settings.json`` (lo crea ``encorelab init``; ``encorelab update`` lo renueva si nadie lo tocó):

    {"hooks": {"PreToolUse": [{"matcher": "Write|Edit|MultiEdit|NotebookEdit|AskUserQuestion",
      "hooks": [{"type": "command", "command": "encorelab hook policy"}]}],
      "Stop": [{"hooks": [{"type": "command", "command": "encorelab hook stop"}]}]}}

``encorelab hook <nombre>`` ejecuta este mismo módulo. Se llama al kernel, y no a ``python3 <ruta>``, para que el
mismo comando funcione en macOS, Linux y Windows (Git Bash o PowerShell) sin depender de cómo se llame el intérprete.
Un nombre de hook que esta versión no conoce termina en silencio con código 0: así un proyecto compartido no se
bloquea cuando alguien del equipo tiene un kernel más nuevo que registró otro hook.
Las instalaciones de la 1.4 (``python3 "${CLAUDE_PROJECT_DIR}/.encorelab/hooks/check_policy.py"``) siguen funcionando.
El plugin de Claude Code lo ejecuta con ``--plugin`` (o con la variable ``ENCORELAB_PLUGIN``).

Rutas y plataformas. La ruta pedida y los nombres protegidos o permitidos se comparan con la misma clave, la que usa
el disco: en macOS y Windows no se distinguen mayúsculas (``.encorelab/CONFIG.JSON`` es ``config.json``), en Linux sí.
En Windows además se leen las rutas al estilo Git Bash (``/c/Users/...``), se ignoran los puntos y espacios al final
de cada nombre y los flujos de NTFS (``config.json::$DATA``). Cuando una ruta admite más de una lectura, se bloquea si
cualquiera de ellas está bloqueada. Los globs de ``allowedPaths`` valen escritos con ``/`` o con ``\\``. Además de
comparar nombres se le pregunta al disco si la ruta es otra forma de llegar al proyecto o a un archivo protegido.

Idioma. Este archivo lleva adentro sus textos en español, inglés y portugués (``TEXTS``), porque corre sin el
paquete. El idioma lo decide solo (``hook_lang``), con el mismo orden del programa: el del proyecto (campo ``lang`` de
``.encorelab/state.json``; un proyecto preparado que no lo trae es español), después la variable ``ENCORELAB_LANG``,
después el del computador (``~/.encorelab/lang``) y, si no hay ninguno, español. Solo valen los idiomas publicados
(``PUBLISHED``, una copia de ``idioma.PUBLICADOS``): otro cuenta como que no está. El idioma se puede escribir con su
código o con su nombre (``English``, ``português``), como en el programa (``LANG_NAMES``, una copia de
``idioma.ALIAS``). Lo que lee del proyecto son claves (fases, estados, modos), iguales en los tres idiomas.

Limitación conocida: no inspecciona comandos de shell (``sed -i``, ``>``). Para eso,
revise ``git status`` después de cada fase o use el modo de permisos de Claude Code
que pide confirmación antes de ejecutar comandos.

Solo usa la biblioteca estándar; se copia tal cual a ``.encorelab/hooks/``.
"""
from __future__ import annotations

import json
import os
import re
import sys
import unicodedata
from datetime import datetime
from pathlib import Path, PurePosixPath, PureWindowsPath

CONFIG_REL = ".encorelab/config.json"
HYPOTHESES_REL = ".encorelab/hypotheses.json"
DECISIONS_REL = ".encorelab/decisions.json"
STATE_REL = ".encorelab/state.json"
SECURITY_ACCEPTED_REL = ".encorelab/security-accepted.json"
DB_ACCEPTED_REL = ".encorelab/db-accepted.json"
ASSISTED_REL = ".encorelab/assisted-route.json"
PROTECTED = (CONFIG_REL, HYPOTHESES_REL, DECISIONS_REL, STATE_REL, SECURITY_ACCEPTED_REL, DB_ACCEPTED_REL, ASSISTED_REL)
ANSWERS_NAME = "memoria/decisiones-piloto.md"   # dentro de la carpeta de salida: la escribe el kernel y la responde la persona
FIXED = (".encorelab", "_encore_next", "_encore_docs", "_encore_bugs", "_encore_refactor")
WRITE_TOOLS = {"Write", "Edit", "MultiEdit", "NotebookEdit"}
# Herramientas con las que un asistente le pregunta a la persona: Claude Code, Gemini CLI y Codex.
ASK_TOOLS = {"AskUserQuestion", "ask_user", "request_user_input"}
# El motivo lo lee el modelo, no la persona: dice qué hacer en vez de preguntar y no explica cómo quitar el bloqueo.
ASK_DENIED = ("EncoreLab está en piloto automático: no se le pregunta a la persona, ni con este menú ni escribiendo la "
              "pregunta en tu respuesta. Elige la opción que mejor sirve al objetivo del brief (en seguridad, dinero y "
              "datos, la conservadora), regístrala con `encorelab decide add --question \"…\" --option \"…\" "
              "--chosen \"…\" --why \"…\"` (agrega `--claim <id>` si resuelve un cacho) y sigue con la fase. La persona "
              "revisa las decisiones al final. El modo solo lo cambia la persona: no lo cambies tú.")
ASK_DENIED_STAGE = ("EncoreLab está en etapa autónoma: durante la etapa no se le pregunta a la persona, ni con este menú ni "
                    "escribiendo la pregunta en tu respuesta. Elige la opción que mejor sirve al objetivo del brief (en "
                    "seguridad, dinero y datos, la conservadora), regístrala con `encorelab decide add --question \"…\" "
                    "--option \"…\" --chosen \"…\" --why \"…\"` (agrega `--claim <id>` si resuelve un cacho) y sigue "
                    "hasta cerrar la etapa. Ahí te detienes, y la persona responde las dudas en el archivo de decisiones. "
                    "El modo solo lo cambia la persona: no lo cambies tú.")
ASK_DENIED_BORDER = ("EncoreLab está en etapa autónoma y la etapa {closed} acaba de cerrar: no hace falta preguntar si se sigue. "
                     "Si la persona escribió {command}, o si la etapa ya estaba cerrada al empezar este turno y pidió seguir "
                     "(/encorelab, «continuar»), corre {stage} completa sin preguntar: ante cada duda decide y regístralo con "
                     "`encorelab decide add`. Si no, termina aquí: muestra la tarjeta de la etapa que cerró (`encorelab "
                     "recap`) y di que la siguiente es {stage}, con {command}. El modo solo lo cambia la persona: no lo "
                     "cambies tú.")
STOP_REASON = ("Piloto automático: el ciclo sigue en «{phase}». Si ibas a preguntar o a esperar a la persona, decide tú, "
               "regístralo con encorelab decide add y continúa. Si la persona te pidió otra cosa en este turno o ya "
               "dejaste el aterrizaje anotado, termina.")
STOP_STAGE = ("Etapa autónoma: la etapa {stage} sigue abierta en «{phase}». Si ibas a preguntar o a esperar a la persona, "
              "decide tú, regístralo con encorelab decide add y continúa hasta cerrarla. Si la persona te pidió otra cosa "
              "en este turno o ya dejaste el aterrizaje anotado, termina.")
IDLE_PHASES = ("init", "concluido")            # antes de empezar y después de terminar no hay ciclo en curso
LANDED = ("blocked", "partial")                # handoff con el que un vuelo aterriza
# Ruta a la medida (`encorelab medida`): lo que el hook necesita saber de `.encorelab/assisted-route.json`.
ROUTE_SCHEMA = "encorelab.assisted-route/1"      # un archivo con otro esquema vale como «no hay ruta»
ROUTE_STATUSES = ("entrevista", "propuesta", "aceptada", "en-curso", "terminada", "abandonada")
ROUTE_DRAFT = ("entrevista", "propuesta")        # a medio armar: no bloquea el ciclo
ROUTE_BLOCKING = ("aceptada", "en-curso")        # aceptada por la persona: el ciclo no se abre y su modo manda
ROUTE_OPEN = ROUTE_DRAFT + ROUTE_BLOCKING
ROUTE_MODES = ("por-etapas", "seguidas")
ROUTE_MODE_AS = {"por-etapas": "paso", "seguidas": "etapa"}   # cómo se lee el modo de la ruta en el resto del kernel
ASK_DENIED_ROUTE = ("La ruta a la medida va con todas las etapas seguidas: no se le pregunta a la persona, ni con este "
                    "menú ni escribiendo la pregunta en tu respuesta. Elige la opción que mejor sirve al objetivo de la "
                    "ruta (en seguridad, dinero y datos, la conservadora), regístrala con `encorelab decide add "
                    "--question \"…\" --chosen \"…\" --why \"…\"` y sigue con la etapa. La persona revisa las "
                    "decisiones al final. Cómo se recorre la ruta solo lo cambia la persona: no lo cambies tú.")
STOP_ROUTE = ("Ruta a la medida con todas las etapas seguidas: falta la etapa {n} de {total}. Si ibas a preguntar o a "
              "esperar a la persona, decide tú, regístralo con encorelab decide add y sigue: encorelab medida next "
              "dice el paso. Si la persona te pidió otra cosa en este turno, la etapa quedó detenida con un handoff "
              "blocked o partial, o encorelab medida next dice que la ruta está detenida, termina.")
# Las etapas del ciclo: lo que la persona lanza con un comando y corre de principio a fin. Cada una agrupa sus fases.
STAGES = {
    "Preflight": ("/encorelab", ("init", "preflight")),
    "Idea": ("/encoreidea", ("ideacion",)),
    "Forja": ("/encoreforge", ("reconocimiento", "excavacion", "interpretacion", "datos", "generacion", "revision", "ronda")),
    "Giro": ("/encoreshift", ("arquitectura", "datos-objetivo")),
    "Oficio": ("/encorecraft", ("diseno",)),
    "Obra": ("/encorebuild", ("construccion", "control", "entrega")),
}
MODES = ("paso", "etapa", "piloto")

# ------------------------------------------------------------------ los textos, en los tres idiomas
# El bloqueo se copia suelto al proyecto y corre sin el paquete: no puede pedirle los textos a `encorelab/locales/`.
# Cada idioma trae las mismas claves y los mismos datos entre llaves; una prueba lo revisa. Los comandos, las opciones
# y los nombres de archivo van iguales en los tres. Los nombres en inglés y portugués salen de `i18n/GLOSARIO.md`.
LANGS = ("es", "en", "pt")                       # los que trae `TEXTS`
PUBLISHED = ("es",)                              # los que valen: los mismos de `encorelab/idioma.py`, `PUBLICADOS`
LANG_DEFAULT = "es"
LANG_ENV = "ENCORELAB_LANG"
LANG_REL = ".encorelab/lang"                    # dentro de la carpeta del usuario: el idioma del computador, en una línea
# Cómo escribe una persona el idioma, en minúsculas: una copia de `idioma.ALIAS`, para entender los mismos nombres.
LANG_NAMES = {
    "en": "en", "eng": "en", "english": "en", "ingles": "en", "inglés": "en", "inglês": "en",
    "es": "es", "esp": "es", "spa": "es", "espanol": "es", "español": "es", "spanish": "es", "castellano": "es",
    "espanhol": "es",
    "pt": "pt", "por": "pt", "ptbr": "pt", "portugues": "pt", "portugués": "pt", "português": "pt",
    "portuguese": "pt", "brasileiro": "pt", "brazilian": "pt",
}
TEXTS = {
    "es": {
        "ask_denied": ASK_DENIED,
        "ask_denied_stage": ASK_DENIED_STAGE,
        "ask_denied_border": ASK_DENIED_BORDER,
        "ask_denied_route": ASK_DENIED_ROUTE,
        "stop_reason": STOP_REASON,
        "stop_stage": STOP_STAGE,
        "stop_route": STOP_ROUTE,
        "protected_config": ("La política de EncoreLab prohíbe al agente crear o editar `{file}`: solo el usuario lo "
                             "modifica."),
        "protected_hypotheses": ("`{file}` solo se escribe con `encorelab hypothesis add|check|close`: el agente "
                                 "declara la hipótesis, el kernel mide el resultado."),
        "protected_state": ("`{file}` solo lo escribe el kernel. La fase avanza con `encorelab state advance "
                            "--handoff <archivo>`, el avance se anota con `encorelab state checkpoint <agente> "
                            "clave=valor`, la organización de las specs con `encorelab state specs --granularity "
                            "<valor>`, la carpeta de la nueva versión con `encorelab state set-next <carpeta>` y los "
                            "datos del proyecto con `encorelab state set campo=valor`. El modo de trabajo "
                            "(`encorelab mode`) lo cambia la persona."),
        "protected_accepted": ("`{file}` solo se escribe con `{command} <id> --note \"…\"`, y aceptar un riesgo es "
                               "solo de la persona: el agente corrige el hallazgo y vuelve a correr el escaneo."),
        "protected_answers": ("`{file}` lo escribe el kernel con `encorelab decide add`, y las respuestas las "
                              "escribe la persona: el agente no contesta por ella. Lo que ya respondió se aplica con "
                              "`encorelab decide review --from-file --by human`."),
        "protected_route": ("`{file}` solo lo escribe el kernel con `encorelab medida`: las respuestas se guardan "
                            "con `encorelab medida answer`, la etapa se cierra con `encorelab medida close --handoff "
                            "<archivo>`, y aceptar, rehacer o dejar la ruta (`accept`, `redo`, `leave`) es solo de "
                            "la persona."),
        "protected_decisions": ("`{file}` solo se escribe con `encorelab decide add`: el agente declara la decisión, "
                                "el kernel la deja escrita y la persona la revisa con `encorelab decide review`."),
        "no_config": ("EncoreLab bloquea escribir `{shown}`: `{config}` no existe (equivale a "
                      "allowLegacyEdits=false). Para permitirlo, el usuario edita `{config}`: {\"version\": 1, "
                      "\"allowLegacyEdits\": true, \"allowedPaths\": [\"<globs>\"]}."),
        "bad_config": "EncoreLab bloquea escribir `{shown}`: `{config}` es inválido ({error}); falla cerrada.",
        "not_allowed": ("EncoreLab bloquea escribir `{shown}`: allowLegacyEdits no es true. Para permitirlo, el "
                        "usuario edita `{config}`: {\"version\": 1, \"allowLegacyEdits\": true, \"allowedPaths\": "
                        "[\"<globs>\"]}."),
        "bad_patterns": ("EncoreLab bloquea escribir `{shown}`: todos los patrones de allowedPaths son inválidos "
                         "(absolutos o con ..)."),
        "no_match": ("EncoreLab bloquea escribir `{shown}`: no coincide con allowedPaths={patterns}. Añada el glob "
                     "en `{config}` si corresponde."),
        "unresolved": "EncoreLab bloquea escribir `{target}`: no se pudo resolver la ruta ({error}); falla cerrada.",
        "hook_failed": ("EncoreLab bloquea esta escritura: el bloqueo falló al revisarla ({error}); falla cerrada. "
                        "Corre `encorelab doctor` y avisa del error."),
    },
    "en": {
        "ask_denied": ("EncoreLab is on autopilot: the person is not asked, neither with this menu nor by writing the "
                       "question in your reply. Choose the option that best serves the goal in the brief (for "
                       "security, money, and data, the conservative one), record it with `encorelab decide add "
                       "--question \"…\" --option \"…\" --chosen \"…\" --why \"…\"` (add `--claim <id>` if it fills a "
                       "gap) and go on with the phase. The person reviews the decisions at the end. Only the person "
                       "changes the mode: do not change it yourself."),
        "ask_denied_stage": ("EncoreLab is in autonomous stage mode: during the stage the person is not asked, "
                             "neither with this menu nor by writing the question in your reply. Choose the option "
                             "that best serves the goal in the brief (for security, money, and data, the conservative "
                             "one), record it with `encorelab decide add --question \"…\" --option \"…\" --chosen "
                             "\"…\" --why \"…\"` (add `--claim <id>` if it fills a gap) and keep going until the "
                             "stage closes. You stop there, and the person answers the questions in the decisions "
                             "file. Only the person changes the mode: do not change it yourself."),
        "ask_denied_border": ("EncoreLab is in autonomous stage mode and the {closed} stage has just closed: there is "
                              "no need to ask whether to go on. If the person wrote {command}, or if the stage was "
                              "already closed when this turn started and they asked to go on (/encorelab, "
                              "\"continue\"), run the {stage} stage in full without asking: whenever you are in "
                              "doubt, decide and record it with `encorelab decide add`. Otherwise, finish here: show "
                              "the card of the stage that closed (`encorelab recap`) and say that the next one is "
                              "{stage}, with {command}. Only the person changes the mode: do not change it yourself."),
        "ask_denied_route": ("The tailored route runs with all stages in a row: the person is not asked, neither with "
                             "this menu nor by writing the question in your reply. Choose the option that best serves "
                             "the goal of the route (for security, money, and data, the conservative one), record it "
                             "with `encorelab decide add --question \"…\" --chosen \"…\" --why \"…\"` and go on with "
                             "the stage. The person reviews the decisions at the end. Only the person changes how the "
                             "route is run: do not change it yourself."),
        "stop_reason": ("Autopilot: the cycle is still in the \"{phase}\" phase. If you were going to ask or wait for "
                        "the person, decide yourself, record it with encorelab decide add and continue. If the person "
                        "asked you for something else in this turn, or you have already recorded the landing, finish."),
        "stop_stage": ("Autonomous stage: the {stage} stage is still open, in the \"{phase}\" phase. If you were "
                       "going to ask or wait for the person, decide yourself, record it with encorelab decide add and "
                       "continue until it closes. If the person asked you for something else in this turn, or you "
                       "have already recorded the landing, finish."),
        "stop_route": ("Tailored route with all stages in a row: stage {n} of {total} is still to be done. If you "
                       "were going to ask or wait for the person, decide yourself, record it with encorelab decide "
                       "add and go on: encorelab medida next tells you the step. If the person asked you for "
                       "something else in this turn, the stage was stopped with a blocked or partial handoff, or "
                       "encorelab medida next says the route is stopped, finish."),
        "protected_config": ("EncoreLab's policy does not let the agent create or edit `{file}`: only the person "
                             "changes it."),
        "protected_hypotheses": ("`{file}` is only written with `encorelab hypothesis add|check|close`: the agent "
                                 "states the hypothesis, the kernel measures the result."),
        "protected_state": ("Only the kernel writes `{file}`. The phase advances with `encorelab state advance "
                            "--handoff <file>`, progress is recorded with `encorelab state checkpoint <agent> "
                            "key=value`, how the specs are organized with `encorelab state specs --granularity "
                            "<value>`, the folder of the new version with `encorelab state set-next <folder>`, and "
                            "the project data with `encorelab state set field=value`. The work mode (`encorelab "
                            "mode`) is changed by the person."),
        "protected_accepted": ("`{file}` is only written with `{command} <id> --note \"…\"`, and only the person can "
                               "accept a risk: the agent fixes the finding and runs the scan again."),
        "protected_answers": ("The kernel writes `{file}` with `encorelab decide add`, and the person writes the "
                              "answers: the agent does not answer for them. What they have already answered is "
                              "applied with `encorelab decide review --from-file --by human`."),
        "protected_route": ("Only the kernel writes `{file}`, with `encorelab medida`: the answers are saved with "
                            "`encorelab medida answer`, the stage is closed with `encorelab medida close --handoff "
                            "<file>`, and only the person can accept, redo, or leave the route (`accept`, `redo`, "
                            "`leave`)."),
        "protected_decisions": ("`{file}` is only written with `encorelab decide add`: the agent states the decision, "
                                "the kernel records it, and the person reviews it with `encorelab decide review`."),
        "no_config": ("EncoreLab blocks writing `{shown}`: `{config}` does not exist (the same as "
                      "allowLegacyEdits=false). To allow it, the person edits `{config}`: {\"version\": 1, "
                      "\"allowLegacyEdits\": true, \"allowedPaths\": [\"<globs>\"]}."),
        "bad_config": "EncoreLab blocks writing `{shown}`: `{config}` is invalid ({error}); it fails closed.",
        "not_allowed": ("EncoreLab blocks writing `{shown}`: allowLegacyEdits is not true. To allow it, the person "
                        "edits `{config}`: {\"version\": 1, \"allowLegacyEdits\": true, \"allowedPaths\": "
                        "[\"<globs>\"]}."),
        "bad_patterns": ("EncoreLab blocks writing `{shown}`: every pattern in allowedPaths is invalid (absolute or "
                         "with ..)."),
        "no_match": ("EncoreLab blocks writing `{shown}`: it does not match allowedPaths={patterns}. Add the glob in "
                     "`{config}` if it belongs there."),
        "unresolved": "EncoreLab blocks writing `{target}`: the path could not be resolved ({error}); it fails closed.",
        "hook_failed": ("EncoreLab blocks this write: the write guard failed while checking it ({error}); it fails "
                        "closed. Run `encorelab doctor` and report the error."),
    },
    "pt": {
        "ask_denied": ("O EncoreLab está no piloto automático: não se pergunta à pessoa, nem com este menu nem "
                       "escrevendo a pergunta na sua resposta. Escolha a opção que melhor serve ao objetivo do "
                       "briefing (em segurança, dinheiro e dados, a conservadora), registre-a com `encorelab decide "
                       "add --question \"…\" --option \"…\" --chosen \"…\" --why \"…\"` (acrescente `--claim <id>` se "
                       "preencher uma lacuna) e siga com a fase. A pessoa revisa as decisões no final. Só a pessoa "
                       "muda o modo: não mude você."),
        "ask_denied_stage": ("O EncoreLab está em etapa autônoma: durante a etapa não se pergunta à pessoa, nem com "
                             "este menu nem escrevendo a pergunta na sua resposta. Escolha a opção que melhor serve "
                             "ao objetivo do briefing (em segurança, dinheiro e dados, a conservadora), registre-a "
                             "com `encorelab decide add --question \"…\" --option \"…\" --chosen \"…\" --why \"…\"` "
                             "(acrescente `--claim <id>` se preencher uma lacuna) e siga até encerrar a etapa. Aí "
                             "você para, e a pessoa responde às dúvidas no arquivo de decisões. Só a pessoa muda o "
                             "modo: não mude você."),
        "ask_denied_border": ("O EncoreLab está em etapa autônoma e a etapa {closed} acabou de ser encerrada: não é "
                              "preciso perguntar se continua. Se a pessoa escreveu {command}, ou se a etapa já estava "
                              "encerrada quando este turno começou e ela pediu para seguir (/encorelab, “continuar”), "
                              "rode a etapa {stage} inteira sem perguntar: a cada dúvida, decida e registre com "
                              "`encorelab decide add`. Se não, termine aqui: mostre o cartão da etapa encerrada "
                              "(`encorelab recap`) e diga que a próxima é {stage}, com {command}. Só a pessoa muda o "
                              "modo: não mude você."),
        "ask_denied_route": ("A rota sob medida vai com todas as etapas seguidas: não se pergunta à pessoa, nem com "
                             "este menu nem escrevendo a pergunta na sua resposta. Escolha a opção que melhor serve "
                             "ao objetivo da rota (em segurança, dinheiro e dados, a conservadora), registre-a com "
                             "`encorelab decide add --question \"…\" --chosen \"…\" --why \"…\"` e siga com a etapa. "
                             "A pessoa revisa as decisões no final. Só a pessoa muda o jeito de percorrer a rota: não "
                             "mude você."),
        "stop_reason": ("Piloto automático: o ciclo continua na fase “{phase}”. Se você ia perguntar ou esperar a "
                        "pessoa, decida você, registre com encorelab decide add e continue. Se a pessoa pediu outra "
                        "coisa neste turno ou você já registrou o pouso, termine."),
        "stop_stage": ("Etapa autônoma: a etapa {stage} continua aberta, na fase “{phase}”. Se você ia perguntar ou "
                       "esperar a pessoa, decida você, registre com encorelab decide add e continue até encerrá-la. "
                       "Se a pessoa pediu outra coisa neste turno ou você já registrou o pouso, termine."),
        "stop_route": ("Rota sob medida com todas as etapas seguidas: falta a etapa {n} de {total}. Se você ia "
                       "perguntar ou esperar a pessoa, decida você, registre com encorelab decide add e siga: "
                       "encorelab medida next diz o passo. Se a pessoa pediu outra coisa neste turno, a etapa ficou "
                       "parada com um handoff blocked ou partial, ou encorelab medida next diz que a rota está "
                       "parada, termine."),
        "protected_config": ("A política do EncoreLab proíbe o agente de criar ou editar `{file}`: só a pessoa o "
                             "modifica."),
        "protected_hypotheses": ("`{file}` só é escrito com `encorelab hypothesis add|check|close`: o agente declara "
                                 "a hipótese, o kernel mede o resultado."),
        "protected_state": ("Só o kernel escreve `{file}`. A fase avança com `encorelab state advance --handoff "
                            "<arquivo>`, o avanço é registrado com `encorelab state checkpoint <agente> chave=valor`, "
                            "a organização das specs com `encorelab state specs --granularity <valor>`, a pasta da "
                            "nova versão com `encorelab state set-next <pasta>` e os dados do projeto com `encorelab "
                            "state set campo=valor`. O modo de trabalho (`encorelab mode`) quem muda é a pessoa."),
        "protected_accepted": ("`{file}` só é escrito com `{command} <id> --note \"…\"`, e aceitar um risco cabe só à "
                               "pessoa: o agente corrige o achado e roda a varredura de novo."),
        "protected_answers": ("`{file}` é escrito pelo kernel com `encorelab decide add`, e as respostas quem escreve "
                              "é a pessoa: o agente não responde por ela. O que ela já respondeu é aplicado com "
                              "`encorelab decide review --from-file --by human`."),
        "protected_route": ("Só o kernel escreve `{file}`, com `encorelab medida`: as respostas são salvas com "
                            "`encorelab medida answer`, a etapa é encerrada com `encorelab medida close --handoff "
                            "<arquivo>`, e aceitar, refazer ou sair da rota (`accept`, `redo`, `leave`) cabe só à "
                            "pessoa."),
        "protected_decisions": ("`{file}` só é escrito com `encorelab decide add`: o agente declara a decisão, o "
                                "kernel a registra e a pessoa a revisa com `encorelab decide review`."),
        "no_config": ("O EncoreLab bloqueia a escrita em `{shown}`: `{config}` não existe (equivale a "
                      "allowLegacyEdits=false). Para permitir, a pessoa edita `{config}`: {\"version\": 1, "
                      "\"allowLegacyEdits\": true, \"allowedPaths\": [\"<globs>\"]}."),
        "bad_config": ("O EncoreLab bloqueia a escrita em `{shown}`: `{config}` é inválido ({error}); na dúvida, "
                       "fica bloqueado."),
        "not_allowed": ("O EncoreLab bloqueia a escrita em `{shown}`: allowLegacyEdits não é true. Para permitir, a "
                        "pessoa edita `{config}`: {\"version\": 1, \"allowLegacyEdits\": true, \"allowedPaths\": "
                        "[\"<globs>\"]}."),
        "bad_patterns": ("O EncoreLab bloqueia a escrita em `{shown}`: todos os padrões de allowedPaths são "
                         "inválidos (absolutos ou com ..)."),
        "no_match": ("O EncoreLab bloqueia a escrita em `{shown}`: não bate com allowedPaths={patterns}. Acrescente o "
                     "glob em `{config}` se for o caso."),
        "unresolved": ("O EncoreLab bloqueia a escrita em `{target}`: não foi possível resolver o caminho ({error}); "
                       "na dúvida, fica bloqueado."),
        "hook_failed": ("O EncoreLab bloqueia esta escrita: a trava de escrita falhou ao conferi-la ({error}); na "
                        "dúvida, fica bloqueado. Rode `encorelab doctor` e avise sobre o erro."),
    },
}
# El nombre con que se muestra cada etapa. La clave (`Forja`, `Giro`) es la que se guarda y no cambia; en español se
# muestra tal cual.
STAGE_SHOWN = {
    "en": {"Forja": "Forge", "Giro": "Shift", "Oficio": "Craft", "Obra": "Build"},
    "pt": {"Idea": "Ideia", "Giro": "Guinada", "Oficio": "Ofício"},
}
# Lo mismo para cada fase: los nombres de `routes.phase_name()`. En español se muestra la clave.
PHASE_SHOWN = {
    "en": {"init": "start", "ideacion": "ideation", "reconocimiento": "recon", "excavacion": "excavation",
           "interpretacion": "interpretation", "datos": "current database", "generacion": "spec writing",
           "revision": "review", "ronda": "security sweep", "arquitectura": "architecture",
           "datos-objetivo": "target database", "diseno": "design", "construccion": "construction",
           "control": "security check", "entrega": "delivery", "concluido": "completed"},
    "pt": {"init": "início", "ideacion": "ideação", "reconocimiento": "reconhecimento", "excavacion": "escavação",
           "interpretacion": "interpretação", "datos": "banco atual", "generacion": "geração das specs",
           "revision": "revisão", "ronda": "ronda de segurança", "arquitectura": "arquitetura",
           "datos-objetivo": "banco de destino", "diseno": "design", "construccion": "construção",
           "control": "controle de segurança", "concluido": "concluído"},
}
_DATA = re.compile(r"\{([A-Za-z_][A-Za-z0-9_]*)\}")


def _lang_code(value) -> str | None:
    """El código de un idioma escrito como sea, si está publicado (``PUBLISHED``). Otro valor: None.

    Entiende lo mismo que ``idioma.publicado()``: el código, con región o sin ella (``pt-BR``), y el nombre
    (``English``, ``português``), también con la tilde como carácter aparte.
    """
    if not isinstance(value, str):
        return None
    raw = unicodedata.normalize("NFC", value).strip().lower()
    head = re.split(r"[-_.@ ]", raw, maxsplit=1)[0]
    code = LANG_NAMES.get(raw) or LANG_NAMES.get(raw.replace("-", "").replace("_", "")) or LANG_NAMES.get(head)
    return code if code in PUBLISHED else None


def _saved_lang() -> str | None:
    """El idioma del computador: lo que dice ``~/.encorelab/lang``. La carpeta del usuario es ``ENCORELAB_HOME`` si está."""
    try:
        home = Path(os.environ.get("ENCORELAB_HOME") or Path.home()).expanduser()
        raw = (home / LANG_REL).read_bytes()[:200]
    except (OSError, ValueError, RuntimeError):
        return None
    utf16 = raw[:2] in (b"\xff\xfe", b"\xfe\xff")       # así guarda un texto PowerShell 5.1
    words = raw.decode("utf-16" if utf16 else "utf-8-sig", "replace").split()
    return _lang_code(words[0]) if words else None


def _project_lang(root: Path) -> str | None:
    """El idioma de un proyecto ya preparado. None si no lo está: no tiene ``state.json``.

    Lo dice el campo ``lang``. Sin el campo, o con un idioma que no está publicado, el proyecto es español:
    así sigue uno de la 1.7.0. Con el estado dañado vale el que anotó el registro de lo instalado (``manifest.json``).
    """
    enc = root / ".encorelab"
    if not (enc / "state.json").exists():
        return None
    for name in ("state.json", "manifest.json"):
        try:
            data = _load_json(enc / name)
        except (OSError, ValueError, RecursionError):
            continue
        if isinstance(data, dict):
            return _lang_code(data.get("lang")) or LANG_DEFAULT
    return LANG_DEFAULT


def hook_lang(root) -> str:
    """En qué idioma habla el bloqueo en este proyecto. No importa nada del paquete y nunca lanza.

    El mismo orden del programa. Manda el idioma del proyecto, si ya está preparado (``_project_lang``). Si no lo
    está, la variable ``ENCORELAB_LANG``; después el idioma del computador (``~/.encorelab/lang``); y si no hay
    ninguno, español. En la variable y en el computador, un idioma que no está publicado cuenta como
    que no está, y se mira el siguiente.
    """
    try:
        return (_project_lang(Path(root)) or _lang_code(os.environ.get(LANG_ENV)) or _saved_lang() or LANG_DEFAULT)
    except Exception:
        return LANG_DEFAULT


def say(lang: str, key: str, **data) -> str:
    """El texto de esa clave en ese idioma, con sus datos. Se reemplazan de una pasada y solo los que se entregan."""
    table = TEXTS.get(lang) or TEXTS[LANG_DEFAULT]
    text = table.get(key) or TEXTS[LANG_DEFAULT][key]
    return _DATA.sub(lambda m: str(data[m.group(1)]) if m.group(1) in data else m.group(0), text) if data else text


def stage_shown(lang: str, stage) -> str:
    """El nombre de una etapa como se muestra en ese idioma. La clave guardada no cambia."""
    return STAGE_SHOWN.get(lang, {}).get(stage, stage)


def phase_shown(lang: str, phase) -> str:
    """El nombre de una fase como se muestra en ese idioma. La clave guardada no cambia."""
    return PHASE_SHOWN.get(lang, {}).get(phase, phase)


def deny(reason: str) -> None:
    sys.stdout.write(json.dumps({"hookSpecificOutput": {
        "hookEventName": "PreToolUse",
        "permissionDecision": "deny",
        "permissionDecisionReason": reason,
    }}))
    sys.exit(0)


# ------------------------------------------------------------------ reglas por plataforma
# Funciones puras: reciben la plataforma (``sys.platform``) como parámetro, así las ramas de Windows y de Linux
# se prueban desde cualquier equipo.
def is_windows(platform: str) -> bool:
    """Python nativo de Windows: rutas con letra de unidad y ``\\``."""
    return platform.startswith("win")


def ignores_case(platform: str) -> bool:
    """macOS y Windows guardan ``Config.json`` y ``config.json`` como el mismo archivo; Linux no."""
    return platform == "darwin" or platform.startswith("win") or platform in ("cygwin", "msys")


def fold(text: str, platform: str) -> str:
    """Clave para comparar nombres como los compara el disco. Se aplica igual a la ruta pedida y al patrón."""
    if not ignores_case(platform):
        return text
    if platform == "darwin":             # APFS y HFS+ tampoco distinguen la é compuesta de la e seguida de su acento
        return unicodedata.normalize("NFC", unicodedata.normalize("NFD", text).casefold())
    return text.casefold()


def norm_pattern(pattern: str, platform: str) -> str:
    """Un glob de config.json o una carpeta de state.json en la forma de la ruta: con ``/``, sin ``./`` y con la clave del disco."""
    p = pattern.replace("\\", "/")
    while p.startswith("./"):
        p = p[2:]
    return fold(p, platform)


def _plain_windows(path: str) -> str:
    r"""``\\?\C:\x`` → ``C:\x`` y ``\\?\UNC\srv\rec\x`` → ``\\srv\rec\x``: el mismo archivo con el prefijo de ruta larga."""
    s = path.replace("/", "\\")
    if s[:8].upper() == "\\\\?\\UNC\\":
        return "\\\\" + s[8:]
    if s[:4] in ("\\\\?\\", "\\\\.\\"):
        return s[4:]
    return path


_GIT_BASH = re.compile(r"^/(?:mnt/|cygdrive/)?([A-Za-z])(?:/(.*))?$", re.S)
_DRIVE = re.compile(r"^([A-Za-z]):[\\/]+(.*)$", re.S)


def target_spellings(target: str, platform: str) -> list[str]:
    """Lecturas posibles de la ruta que pide el agente. Basta que una esté bloqueada para bloquear."""
    out = [target]
    if is_windows(platform):
        out.append(_plain_windows(target))
        m = _GIT_BASH.match(target)      # /c/Users/x, /mnt/c/Users/x y /cygdrive/c/Users/x son C:/Users/x
        if m:
            out.append(f"{m.group(1).upper()}:/{m.group(2) or ''}")
    elif platform in ("cygwin", "msys"):  # Python de Cygwin o MSYS: le llega C:\Users\x y él entiende /cygdrive/c o /c
        m = _DRIVE.match(_plain_windows(target))
        if m:
            drive, rest = m.group(1).lower(), m.group(2).replace("\\", "/")
            out += [f"/cygdrive/{drive}/{rest}", f"/{drive}/{rest}"]
    return list(dict.fromkeys(out))


def rel_inside(target: str, root: str, platform: str) -> str | None:
    """Ruta POSIX de ``target`` contada desde ``root``, o None si queda fuera. Las dos llegan absolutas y resueltas."""
    if is_windows(platform):
        t, r = PureWindowsPath(_plain_windows(target)).parts, PureWindowsPath(_plain_windows(root)).parts
    else:
        t, r = PurePosixPath(target).parts, PurePosixPath(root).parts
    if len(t) < len(r) or any(fold(a, platform) != fold(b, platform) for a, b in zip(t, r)):
        return None
    return "/".join(t[len(r):]) or "."


def rel_variants(rel: str, platform: str) -> list[str]:
    """La ruta tal cual y, en Windows, la que queda al quitar lo que el disco ignora."""
    out = [rel]
    if is_windows(platform):
        parts = []
        for seg in rel.split("/"):
            base = seg.split(":", 1)[0] or seg           # flujos de NTFS: `a.txt::$DATA` y `a.txt:x` escriben en a.txt
            parts.append(base.rstrip(". ") or base)      # Windows quita los puntos y espacios del final de cada nombre
        out.append("/".join(parts))
    return list(dict.fromkeys(out))


def protected_hit(rel: str, platform: str) -> str | None:
    """Archivo protegido del kernel al que apunta ``rel``, o None."""
    keys = {fold(rel, platform)}
    if ignores_case(platform):
        keys.add(fold(rel.upper(), platform))            # letras que solo coinciden al pasar a mayúsculas (ı, ſ)
    for prot in PROTECTED:
        if fold(prot, platform) in keys:
            return prot
    return None


def glob_to_regex(pattern: str) -> re.Pattern:
    s = re.escape(pattern).replace(r"\*\*", "\0").replace(r"\*", "[^/]*").replace(r"\?", "[^/]").replace("\0", ".*")
    return re.compile(f"^{s}$")


def valid_pattern(p) -> bool:
    """Glob relativo al proyecto: ni absoluto, ni con unidad, ni con ``..``, lo mismo escrito con ``/`` que con ``\\``."""
    if not isinstance(p, str) or not p:
        return False
    q = p.replace("\\", "/")
    return not q.startswith("/") and not re.match(r"^[A-Za-z]:", q) and ".." not in q.split("/")


# ------------------------------------------------------------------ lo que dice el disco
# Los nombres no bastan: el mismo archivo puede escribirse de más de una forma (mayúsculas, otro punto de montaje,
# un enlace). Estas funciones comparan identidades, no textos, y solo sirven para bloquear más, nunca para permitir.
def _stat(path):
    try:
        st = os.stat(path)
    except (OSError, ValueError):
        return None
    return st if st.st_ino else None                     # sin identificador fiable no hay comparación posible


def _same(a, b) -> bool:
    sa, sb = _stat(a), _stat(b)
    return bool(sa and sb and os.path.samestat(sa, sb))


def rel_on_disk(target: Path, root: Path) -> str | None:
    """Como ``rel_inside``, pero buscando la carpeta del proyecto entre las carpetas que contienen a ``target``."""
    sr = _stat(root)
    if sr is None:
        return None
    tail, cur = [], target
    while True:
        sc = _stat(cur)
        if sc is not None and os.path.samestat(sc, sr):
            return "/".join(reversed(tail)) or "."
        if cur.parent == cur:
            return None
        tail.append(cur.name)
        cur = cur.parent


def disk_ignores_case(path: Path) -> bool:
    """True si el disco abre ``path`` también con las mayúsculas cambiadas (pasa en Linux con discos de Windows)."""
    try:
        other = path.with_name(path.name.swapcase())
    except ValueError:
        return False
    return other.name != path.name and _same(path, other)


def protected_on_disk(target: Path, root: Path) -> str | None:
    """Archivo protegido al que llega ``target`` aunque esté escrito de otra forma, o None."""
    for prot in PROTECTED:
        if _same(target, root / prot):
            return prot
    enc = root / ".encorelab"                            # el protegido aún no existe: cuenta el nombre si el disco no distingue mayúsculas
    if _same(target.parent, enc) and (disk_ignores_case(enc / "state.json") or disk_ignores_case(enc)):
        names = {target.name.casefold(), target.name.upper().casefold()}
        for prot in PROTECTED:
            if prot.rsplit("/", 1)[1] in names:
                return prot
    return None


# ------------------------------------------------------------------ estado y configuración del proyecto
def _load_json(path: Path):
    """JSON de un archivo que pudo guardar una persona: UTF-8 con o sin BOM, o UTF-16 (Bloc de notas, PowerShell)."""
    return json.loads(path.read_bytes())


def _folder(value, default: str) -> str:
    if not isinstance(value, str):
        return default
    return value.replace("\\", "/").rstrip("/") or default


def encore_folders(root: Path) -> list[str]:
    out, fwd, nxt = "_encore_sdd", "_encore_forward", "_encore_next"
    try:
        st = _load_json(root / ".encorelab" / "state.json")
    except (OSError, ValueError):
        st = None
    if isinstance(st, dict):
        out = _folder(st.get("output_folder"), out)
        fwd = _folder(st.get("forward_folder"), fwd)
        cand = st.get("next_folder")
        # la carpeta de la nueva versión debe ser relativa y sin '..' (la fija el brief del usuario)
        if valid_pattern(cand) and "*" not in cand:
            nxt = _folder(cand, nxt)
    return [*FIXED, out, fwd, nxt]


def is_autopilot(state) -> bool:
    """Piloto automático encendido: el valor guardado es exactamente ``true``.

    Es la única definición del kernel (la usan el CLI, la memoria, las compuertas y este hook). Un valor que no sea
    booleano, como el texto ``"false"`` escrito a mano, cuenta como apagado en todas partes.
    """
    return isinstance(state, dict) and state.get("autopilot") is True


def work_mode(state) -> str:
    """Cómo trabaja la persona con EncoreLab. Es la única definición del kernel.

    - ``paso``: por etapas; el agente pregunta solo lo decisivo y lo demás lo decide y lo deja anotado.
    - ``etapa``: por etapas, sin preguntas; cada etapa corre sola, anota las dudas y se detiene al cerrar.
    - ``piloto``: todas las etapas seguidas, sin preguntas.

    Se guarda en dos campos que ya existían: ``autopilot`` y ``answer_mode`` (``file`` = las dudas se guardan).
    """
    if is_autopilot(state):
        return "piloto"
    if isinstance(state, dict) and state.get("answer_mode") == "file":
        return "etapa"
    return "paso"


def decides_alone(state) -> bool:
    """El agente decide y registra en vez de preguntar: piloto automático o etapa autónoma."""
    return work_mode(state) != "paso"


def stage_of(phase) -> str | None:
    """Nombre de la etapa a la que pertenece una fase (None en ``concluido`` o si no se conoce)."""
    return next((name for name, (_, phases) in STAGES.items() if phase in phases), None)


def command_of(phase) -> str | None:
    """El comando de la etapa a la que pertenece una fase (None en ``concluido`` o si no se conoce).

    Las fases ``datos``, ``datos-objetivo``, ``ronda`` y ``control`` tienen además un comando propio (``/encoredatos``,
    ``/encoresereno``) para correrlas sueltas, pero dentro del ciclo se llega a ellas con el comando de su etapa: es el
    que nombran ``encorelab resume`` y las tarjetas, para que la persona vea un solo comando por etapa.
    """
    stage = stage_of(phase)
    return STAGES[stage][0] if stage else None


def stage_open(state) -> str | None:
    """La etapa que está a medio camino: ya empezó en este ciclo y le falta cerrar.

    Empezó si cerró al menos una de sus fases, o si el agente de la fase actual anotó un avance
    (``encorelab state checkpoint``) después de cerrar la anterior. El de otro agente no cuenta: puede ser el último
    apunte de la etapa que cerró, y tomarlo por inicio haría empezar la siguiente sin que la persona la lance.
    """
    if not cycle_running(state):
        return None
    stage = stage_of(state.get("phase"))
    if stage and stage == stage_of(_last_done(state)):
        return stage
    events = state.get("events")
    for ev in reversed(events if isinstance(events, list) else []):
        if isinstance(ev, dict) and ev.get("type") in ("advance", "encore"):
            break
        if isinstance(ev, dict) and ev.get("type") == "checkpoint" and ev.get("own") is True:
            return stage
    return None


def _last_done(state) -> str | None:
    done = state.get("completed")
    last = done[-1] if isinstance(done, list) and done else None
    return last if isinstance(last, str) else None


def stage_closed(state) -> str | None:
    """La etapa que se acaba de cerrar, si la siguiente todavía no empieza. None a mitad de una etapa."""
    if not cycle_running(state) or stage_open(state):
        return None
    return stage_of(_last_done(state))


def cycle_running(state) -> bool:
    """El ciclo está en curso: ya salió de la fase inicial y todavía no concluye."""
    if not isinstance(state, dict):
        return False
    phase = state.get("phase")
    return isinstance(phase, str) and bool(phase) and phase not in IDLE_PHASES


def cycle_started(state) -> bool:
    """El ciclo ya empezó de verdad: está en curso y no es el ``preflight`` recién abierto, sin ninguna fase cerrada.

    Hace falta además de ``cycle_running``, que ya es verdadero en ``preflight`` aunque ``completed`` esté vacío (el
    estado que dejan el primer ``state advance`` y ``loop new``). Con ``None`` o basura: ``False``.
    """
    if not cycle_running(state):
        return False
    return not (state.get("phase") == "preflight" and not state.get("completed"))


def route_state(root: Path) -> dict | None:
    """Lectura mínima del archivo de la ruta a la medida. ``None`` si no hay ruta que se pueda leer. Nunca lanza.

    Vale como «no hay ruta» un archivo que no existe, que no se puede leer, que no es un objeto JSON, con otro esquema
    o con un estado que no existe: lo mismo que el CLI da por dañado. Cada dato se lee con cuidado: un tipo inesperado
    vale como ausente.
    """
    try:
        data = _load_json(Path(root) / ASSISTED_REL)
    except (OSError, ValueError, RecursionError):       # RecursionError: un JSON con demasiados niveles
        return None
    if not isinstance(data, dict) or data.get("schema") != ROUTE_SCHEMA:
        return None
    status = data.get("status")
    if not isinstance(status, str) or status not in ROUTE_STATUSES:
        return None
    mode = data.get("mode")
    stages = data.get("stages")
    stages = [s for s in stages if isinstance(s, dict)] if isinstance(stages, list) else []
    running = next((s for s in stages if s.get("status") == "en-curso"), None)
    # la etapa que toca: la que está en curso o, si no hay, la primera pendiente
    current = running or next((s for s in stages if s.get("status") == "pendiente"), None)
    n = current.get("n") if current else None
    # desde cuándo cuenta la etapa en curso: desde que se retomó, si se retomó; si no, desde que empezó
    times = (running.get("resumed_at"), running.get("started_at")) if running else ()
    since = next((t for t in times if isinstance(t, str) and t), None)
    success = data.get("success")
    met = success.get("met") if isinstance(success, dict) else None
    outcome = data.get("outcome")
    return {
        "status": status,
        "mode": mode if isinstance(mode, str) and mode in ROUTE_MODES else "por-etapas",
        "total": len(stages),
        "done": sum(1 for s in stages if s.get("status") == "hecha"),
        "current": n if isinstance(n, int) and not isinstance(n, bool) else None,
        "running": running is not None,
        "since": since,
        "stopped": bool(current and current.get("stopped")),
        "confirm": (status == "terminada" and isinstance(outcome, str) and outcome in ("ruta", "ruta-con-aviso")
                    and met is None),
    }


def route_governs(root: Path, state) -> dict | None:
    """La ruta a la medida que manda ahora, o ``None``: está abierta y el ciclo todavía no empieza."""
    if not isinstance(state, dict) or cycle_started(state):
        return None
    r = route_state(root)
    return r if r is not None and r["status"] in ROUTE_OPEN else None


def effective_mode(root: Path, state) -> str:
    """El modo que rige: el de la ruta a la medida aceptada o en curso y, si no manda ninguna, el del proyecto.

    Devuelve ``paso``, ``etapa`` o ``piloto``. La ruta nunca se lee como ``piloto``. No escribe nada.
    """
    r = route_governs(root, state)
    if r is not None and r["status"] in ROUTE_BLOCKING:
        return ROUTE_MODE_AS.get(r["mode"], "paso")
    return work_mode(state)


def route_landed(state, root: Path, route: dict) -> bool:
    """Variante de ``landed`` para la ruta a la medida: ¿la etapa que toca ya quedó detenida? Nunca lanza.

    Vale la marca de etapa detenida y, con una etapa en curso, un handoff ``blocked`` o ``partial`` de fase
    ``assisted`` escrito desde que la etapa empezó o se retomó (``since``). Uno anterior no cuenta.
    """
    if not isinstance(route, dict):
        return False
    if route.get("stopped"):
        return True
    since = _epoch(route.get("since")) if route.get("since") else None
    if since is None:
        return False
    raw = state.get("output_folder") if isinstance(state, dict) else None
    names = [_folder(raw, "_encore_sdd")]
    # Fuera de Windows la barra invertida es parte del nombre (`docs\salida` es una sola carpeta) y ahí escribe la ruta
    # sus handoffs; `_folder` la cambia por la normal. Se mira también la carpeta tal como está escrita en el estado.
    literal = raw.rstrip("/") if isinstance(raw, str) else ""
    if literal and literal not in names:
        names.append(literal)
    files = []
    for name in names:
        try:
            files += sorted((Path(root) / name / "handoffs").glob("*.json"))
        except (OSError, ValueError):
            continue
    for f in files:
        try:
            h = _load_json(f)
            recent = f.stat().st_mtime >= since
        except (OSError, ValueError):
            continue
        if recent and isinstance(h, dict) and h.get("status") in LANDED and h.get("phase") == "assisted":
            return True
    return False


def _state(root: Path):
    try:
        st = _load_json(root / ".encorelab" / "state.json")
    except (OSError, ValueError):
        return None
    return st if isinstance(st, dict) else None


def ask_denied(root: Path) -> str | None:
    """Motivo para no preguntar: modo sin preguntas y ciclo sin concluir. Ante la duda (sin estado o ilegible), None."""
    st = _state(root)
    r = route_governs(root, st)
    if r is not None:
        # ruta aceptada o en curso con todas las etapas seguidas: no se pregunta, salvo que la etapa esté detenida
        if r["status"] in ROUTE_BLOCKING and r["mode"] == "seguidas" and not r["stopped"]:
            return say(hook_lang(root), "ask_denied_route")
        return None                      # entrevista, propuesta, ruta por etapas o etapa detenida: se pregunta
    if not decides_alone(st) or st.get("phase") == "concluido":
        return None
    rr = route_state(root)
    if rr is not None and rr["confirm"] and not cycle_started(st):
        return None                      # falta la confirmación final del criterio: esa pregunta es de la persona
    lang = hook_lang(root)
    if is_autopilot(st):
        return say(lang, "ask_denied")
    closed, stage = stage_closed(st), stage_of(st.get("phase"))
    if closed and stage:
        return say(lang, "ask_denied_border", closed=stage_shown(lang, closed), stage=stage_shown(lang, stage),
                   command=STAGES[stage][0])
    return say(lang, "ask_denied_stage")


def answers_rel(root: Path) -> str:
    """El archivo donde la persona responde las dudas, relativo al proyecto."""
    return f"{_folder((_state(root) or {}).get('output_folder'), '_encore_sdd')}/{ANSWERS_NAME}"


def _protected_reason(prot: str, lang: str = LANG_DEFAULT) -> str:
    if prot == CONFIG_REL:
        return say(lang, "protected_config", file=prot)
    if prot == HYPOTHESES_REL:
        return say(lang, "protected_hypotheses", file=prot)
    if prot == STATE_REL:
        return say(lang, "protected_state", file=prot)
    if prot in (SECURITY_ACCEPTED_REL, DB_ACCEPTED_REL):
        cmd = "encorelab security accept" if prot == SECURITY_ACCEPTED_REL else "encorelab db accept"
        return say(lang, "protected_accepted", file=prot, command=cmd)
    if prot.endswith(ANSWERS_NAME):
        return say(lang, "protected_answers", file=prot)
    if prot == ASSISTED_REL:
        return say(lang, "protected_route", file=prot)
    return say(lang, "protected_decisions", file=DECISIONS_REL)


def decide_rel(rel: str, root: Path, platform: str, shown: str | None = None) -> str | None:
    """Motivo de bloqueo para una ruta POSIX relativa al proyecto, o None si se permite. ``shown`` es la que se muestra."""
    shown = shown or rel
    prot = protected_hit(rel, platform)
    if prot:
        return _protected_reason(prot, hook_lang(root))
    key = fold(rel, platform)
    answers = answers_rel(root)
    if key == fold(answers, platform):
        return _protected_reason(answers, hook_lang(root))
    for f in encore_folders(root):
        fk = norm_pattern(f, platform)
        if fk and (key == fk or key.startswith(fk + "/")):
            return None

    def blocked(text: str, **data) -> str:       # el idioma se mira recién cuando hay algo que decir
        return say(hook_lang(root), text, shown=shown, config=CONFIG_REL, **data)

    cfg_path = root / CONFIG_REL
    if not cfg_path.exists():
        return blocked("no_config")
    try:
        cfg = _load_json(cfg_path)
    except (OSError, ValueError) as e:
        return blocked("bad_config", error=e)
    if not isinstance(cfg, dict) or cfg.get("allowLegacyEdits") is not True:
        return blocked("not_allowed")
    raw = cfg.get("allowedPaths") or []
    if not isinstance(raw, list) or not raw:
        return None  # liberación total, decidida por el usuario
    pats = [p for p in raw if valid_pattern(p)]
    if not pats:
        return blocked("bad_patterns")
    if any(glob_to_regex(norm_pattern(p, platform)).match(key) for p in pats):
        return None
    return blocked("no_match", patterns=pats)


def decide(payload: dict, root: Path, platform: str | None = None) -> str | None:
    """Devuelve el motivo de bloqueo o None si la acción está permitida."""
    platform = platform or sys.platform
    tool = payload.get("tool_name")
    tool = tool if isinstance(tool, str) else ""
    if tool in ASK_TOOLS:
        return ask_denied(root)
    if tool not in WRITE_TOOLS:
        return None
    ti = payload.get("tool_input") or {}
    if not isinstance(ti, dict):
        return None
    # se revisan todas las rutas que traiga la llamada: si una no pasa, la escritura no pasa
    targets = [t for t in (ti.get("file_path"), ti.get("notebook_path")) if isinstance(t, str) and t]
    try:
        res_root = root.resolve()
    except (OSError, RuntimeError, ValueError):
        res_root = Path(os.path.abspath(root))
    for target in dict.fromkeys(targets):
        reason = _decide_target(target, root, res_root, platform)
        if reason:
            return reason
    return None


def _decide_target(target: str, root: Path, res_root: Path, platform: str) -> str | None:
    for spelling in target_spellings(target, platform):
        try:
            abs_t = Path(spelling) if os.path.isabs(spelling) else root / spelling
            res_t = abs_t.resolve()
        except (OSError, RuntimeError, ValueError) as e:
            return say(hook_lang(root), "unresolved", target=target, error=e)
        rel = rel_inside(str(res_t), str(res_root), platform)
        if rel is None:
            rel = rel_on_disk(res_t, res_root)
        if rel is None:
            # fuera del proyecto la política no opina, salvo que ese nombre sea en disco un archivo protegido
            # del proyecto (un enlace duro a `.encorelab/config.json` puesto en otra carpeta)
            prot = protected_on_disk(res_t, res_root)
            if prot:
                return _protected_reason(prot, hook_lang(root))
            continue
        for variant in rel_variants(rel, platform):
            reason = decide_rel(variant, root, platform, shown=rel)
            if reason:
                return reason
        prot = protected_on_disk(res_t, res_root)
        if prot:
            return _protected_reason(prot, hook_lang(root))
        answers = answers_rel(root)
        if _same(res_t, res_root / answers):
            return _protected_reason(answers, hook_lang(root))
    return None


# ------------------------------------------------------------------ hook Stop: el piloto no se queda esperando
def _epoch(text) -> float | None:
    try:
        return datetime.fromisoformat(str(text)).timestamp()
    except (TypeError, ValueError, OverflowError):
        return None


def landed(state: dict, root: Path) -> bool:
    """¿Hay un aterrizaje anotado desde el último avance de fase?

    Aterrizar es dejar un handoff con status ``blocked`` o ``partial``: cuenta el de la fase actual y el escrito
    después del último avance. Un checkpoint de avance no cuenta: el piloto los deja a cada rato sin detenerse.
    """
    events = state.get("events")
    since = 0.0
    for ev in events if isinstance(events, list) else []:
        if isinstance(ev, dict) and ev.get("type") in ("advance", "encore"):
            since = _epoch(ev.get("at")) or since
    folder = root / _folder(state.get("output_folder"), "_encore_sdd") / "handoffs"
    try:
        files = sorted(folder.glob("*.json"))
    except OSError:
        files = []
    for f in files:
        try:
            h = _load_json(f)
            recent = f.stat().st_mtime >= since
        except (OSError, ValueError):
            continue
        if not isinstance(h, dict) or h.get("phase") == "assisted":
            continue                             # el de una etapa de la ruta a la medida no es un aterrizaje del ciclo
        if h.get("status") in LANDED and (recent or h.get("phase") == state.get("phase")):
            return True
    return False


def stop_reason(payload: dict, root: Path) -> str | None:
    """Motivo para pedirle al agente que siga en vez de terminar el turno, o None si puede terminar."""
    if payload.get("stop_hook_active"):          # ya siguió una vez por este hook: no se insiste
        return None
    if not (root / ".encorelab").is_dir():
        return None
    st = _state(root)
    r = route_governs(root, st)
    if r is not None:                    # con una ruta abierta y el ciclo sin empezar, el Stop del ciclo no empuja
        if (r["status"] in ROUTE_BLOCKING and r["mode"] == "seguidas" and r["current"] is not None
                and not route_landed(st, root, r)):
            return say(hook_lang(root), "stop_route", n=r["current"], total=r["total"])
        return None
    if not decides_alone(st) or not cycle_running(st) or landed(st, root):
        return None
    rr = route_state(root)
    if rr is not None and rr["confirm"] and not cycle_started(st):
        return None                      # falta la confirmación final del criterio: se espera a la persona, como en ask_denied
    lang = hook_lang(root)
    if is_autopilot(st):
        return say(lang, "stop_reason", phase=phase_shown(lang, st.get("phase")))
    stage = stage_open(st)
    if not stage:
        return None
    return say(lang, "stop_stage", stage=stage_shown(lang, stage), phase=phase_shown(lang, st.get("phase")))


def project_root(raw: str, platform: str) -> Path:
    """Carpeta del proyecto. En Windows vale también escrita de la otra forma (``/c/Users/...``) si esa es la que existe."""
    first = Path(raw)
    if first.is_dir():
        return first
    for other in target_spellings(raw, platform)[1:]:
        if Path(other).is_dir():
            return Path(other)
    return first


def _read_event():
    """El evento que manda el asistente por la entrada estándar, o None si no es un objeto JSON."""
    try:                               # Claude Code envía UTF-8; en Windows la consola puede estar en otra página
        raw = sys.stdin.buffer.read().decode("utf-8-sig", "replace") if hasattr(sys.stdin, "buffer") else sys.stdin.read()
        payload = json.loads(raw or "{}")
    except ValueError:
        return None
    return payload if isinstance(payload, dict) else None


def _event_root(payload: dict) -> Path:
    cwd = payload.get("cwd")
    return project_root(os.environ.get("CLAUDE_PROJECT_DIR") or (cwd if isinstance(cwd, str) else "") or os.getcwd(),
                        sys.platform)


def stop_main() -> None:
    """Hook Stop. Cualquier fallo deja terminar el turno: este hook nunca atrapa a una persona."""
    try:
        payload = _read_event()
        reason = stop_reason(payload, _event_root(payload)) if payload is not None else None
        if reason:
            sys.stdout.write(json.dumps({"decision": "block", "reason": reason}))
    except Exception:
        pass
    sys.exit(0)


def main(argv=None) -> None:
    args = sys.argv[1:] if argv is None else list(argv)
    names = [x for x in args if isinstance(x, str) and not x.startswith("-")]
    name = names[0] if names else "policy"
    if name == "stop":
        stop_main()
    if name != "policy":               # un hook que registró una versión más nueva del kernel: esta no estorba
        sys.exit(0)
    payload = _read_event()
    if payload is None:
        sys.exit(0)
    root = _event_root(payload)
    # Sin `.encorelab/` no hay proyecto que vigilar: vale para el plugin (activo en todos los proyectos) y para un
    # `.claude/settings.json` que sobrevivió a la desinstalación o llegó con el repositorio.
    try:
        watched = (root / ".encorelab").is_dir()
    except (OSError, ValueError):
        watched = False
    if not watched:
        sys.exit(0)
    try:
        reason = decide(payload, root)
    except Exception as e:             # un fallo del propio bloqueo no deja pasar una escritura
        reason = None
        tool = payload.get("tool_name")
        if isinstance(tool, str) and tool in WRITE_TOOLS:
            reason = say(hook_lang(root), "hook_failed", error=f"{type(e).__name__}: {e}")
    if reason:
        deny(reason)
    sys.exit(0)


if __name__ == "__main__":
    main()
