<p align="center"><a href="https://github.com/comunidad-tensorflow/encorelab/blob/main/docs/en/EN-4-PASOS.md"><img src="https://img.shields.io/badge/English-6B7280?style=for-the-badge" alt="English"></a> <a href="https://github.com/comunidad-tensorflow/encorelab/blob/main/docs/EN-4-PASOS.md"><img src="https://img.shields.io/badge/Espa%C3%B1ol-22C55E?style=for-the-badge" alt="Español"></a> <a href="https://github.com/comunidad-tensorflow/encorelab/blob/main/docs/pt/EN-4-PASOS.md"><img src="https://img.shields.io/badge/Portugu%C3%AAs-6B7280?style=for-the-badge" alt="Português"></a></p>

# EncoreLab en 4 pasos

EncoreLab se instala una sola vez en tu computador y después se usa carpeta por carpeta: cada carpeta es un proyecto.
Son cuatro pasos. El 2 es una comprobación corta que conviene hacer siempre y el 3 es opcional.

```mermaid
flowchart LR
    subgraph C["Una vez por computador"]
        P1["1 · Instalar"] --> P2["2 · Comprobar<br/>encorelab doctor"]
    end
    subgraph P["En cada carpeta"]
        P3["3 · Dar los datos del proyecto<br/>encorelab init (opcional)"] --> P4["4 · Trabajar con tu asistente<br/>/encorelab o /encoreauto"]
    end
    P2 --> P3
    P2 -. directo .-> P4
```

Los pasos 1 y 2 se hacen una sola vez. Cuando empieces otro proyecto, entra a su carpeta y parte en el paso 3, o
directo en el 4.

Vas a escribir en dos lugares distintos:

- **En la terminal** van los comandos que empiezan con `encorelab`, como `encorelab doctor` o `encorelab init`.
- **Dentro de tu asistente de código** (Claude Code, Codex CLI o Gemini CLI) van los que empiezan con barra, como
  `/encorelab` o `/encoreauto`. En Codex empiezan con `$`: `$encorelab`.

## Paso 1 · Instalar (una vez por computador)

Antes necesitas Claude Code, Codex CLI o Gemini CLI instalado y con tu sesión iniciada.

### Forma recomendada: una línea

Hace todo el paso 1. No necesitas instalar Python ni pipx antes.

En macOS y Linux, en la terminal:

```bash
curl -fsSL https://raw.githubusercontent.com/comunidad-tensorflow/encorelab/main/install.sh | sh
```

En Windows, en PowerShell:

```powershell
powershell -ExecutionPolicy ByPass -c "irm https://raw.githubusercontent.com/comunidad-tensorflow/encorelab/main/install.ps1 | iex"
```

Primero te pregunta el idioma: inglés, español o portugués. Enter acepta el marcado. Si después quieres otro, es
`encorelab lang en`, `encorelab lang es` o `encorelab lang pt`.

Después instala el comando `encorelab` y corre por ti `encorelab setup`, que deja `/encorelab`, `/encoreauto` y
`/encoreidea` dentro de tu asistente, en todas tus carpetas. Si termina con «Abre una terminal nueva», ábrela y sigue
con el paso 2.

### Otra forma: a mano

Úsala solo si prefieres instalar cada pieza tú. Primero, Python y pipx según tu sistema:

| Sistema | Qué corres |
|---|---|
| macOS con Homebrew | `brew install pipx` y después `pipx ensurepath`. Homebrew trae Python |
| Windows | Instala Python 3.11 o superior desde [python.org](https://www.python.org/downloads/). Después `py -m pip install --user pipx` y `py -m pipx ensurepath` |
| Ubuntu y Debian | `sudo apt update && sudo apt install -y pipx` y después `pipx ensurepath` |

Después abre una terminal nueva y corre estos dos comandos, en este orden:

```bash
pipx install encorelab
encorelab setup
```

El primero deja solo el comando `encorelab` en tu terminal: tu asistente todavía no conoce `/encorelab`. El segundo es
el que se lo enseña: te pregunta el idioma y se corre una sola vez en ese computador. El detalle por sistema está en la
[guía de instalación](INSTALACION.md).

## Paso 2 · Comprobar (una vez por computador)

Abre una terminal nueva, en cualquier carpeta, y corre:

```bash
encorelab doctor
```

Muestra varias líneas. Mira estas tres:

| Línea | Qué debe mostrar |
|---|---|
| `encorelab` | El número de versión, por ejemplo `1.5.1` |
| `Asistentes` | Tu asistente con ✓, por ejemplo `Claude Code ✓` |
| `Comandos de usuario` | ✓ y la versión. Si dice «no instalados», corre `encorelab setup` |

Un ✗ es algo que debes arreglar antes de seguir. Un ! es un aviso que conviene leer. Si la terminal no encuentra
`encorelab`, abre otra y repite. Si sigue igual, revisa los [problemas frecuentes](INSTALACION.md#problemas-frecuentes).

## Paso 3 · Dar los datos del proyecto (opcional, una vez por carpeta)

`encorelab init` te hace siete preguntas sobre el proyecto de esa carpeta. Nunca es obligatorio: si te lo saltas,
EncoreLab prepara la carpeta con valores por defecto la primera vez que la usas.

### ¿Lo corro o me lo salto?

| Tu caso | ¿Corres `encorelab init`? |
|---|---|
| Solo quieres probar EncoreLab | No |
| Vas por etapas y te sirven los valores por defecto | No. Al empezar, La Brújula (el agente que arma el plan contigo) te pregunta cómo prefieres trabajar y lo decisivo |
| Vas en piloto automático y lo que quieres cabe en una frase | No. Escribe la frase junto a `/encoreauto` |
| Vas en piloto automático o por etapas sin preguntas, y quieres dar más contexto | Sí. Después nadie te pregunta: lo que no digas aquí ni en la frase, lo decide solo y lo deja anotado |
| Quieres dejar escritos la empresa, el rubro y el país | Sí. Solo se preguntan aquí |
| Quieres un nivel distinto de `completo` | Sí |

Si dudas, córrelo: son siete preguntas y Enter acepta el valor propuesto.

### Si lo corres

Hazlo en la terminal, dentro de la carpeta del proyecto y antes de abrir tu asistente:

```bash
cd /ruta/a/tu/proyecto
encorelab init
```

Si partes de una idea y todavía no tienes nada, crea una carpeta vacía y entra en ella. En tu carpeta de usuario no
funciona.

| Pregunta | Qué te pide | Qué queda si te saltas el paso 3 |
|---|---|---|
| 1. El proyecto | El nombre y qué hace el sistema | El nombre de la carpeta |
| 2. ¿Desde dónde partes? | Uno de los cinco caminos de la tabla siguiente y, si partes de una idea, la idea. Si no sabes cuál, elige «No sé: recomiéndame una ruta» | El camino que se desprende de lo que pediste. Si no queda claro, `rebuild` si hay código y `nuevo` si no |
| 3. La empresa | Empresa, rubro, país y qué quieres lograr | Vacío |
| 4. Modelo primario | Quién hace el trabajo: Claude Code, Codex o Gemini CLI | El asistente que estás usando |
| 5. Modelo secundario | Si un segundo asistente revisa el trabajo | Ninguno con `/encorelab`. Con `/encoreauto`, el segundo que tengas instalado |
| 6. Nivel de trabajo | `ligero` (rápido y barato), `completo` o `detallado` (más evidencia) | `completo` |
| 7. Cómo prefieres trabajar | Qué hacemos con las dudas que aparezcan en el camino: [tres formas](#tres-formas-de-trabajar) | Con `/encorelab` te lo pregunta La Brújula al empezar. Con `/encoreauto`, piloto automático |

Los cinco caminos de la pregunta 2:

| Camino | Partes de | Quieres |
|---|---|---|
| `nuevo` | Una idea | Construir algo nuevo |
| `mejora` | Una idea | Mejorar un sistema que ya tienes, en una copia aparte |
| `forge` | Un sistema | Entenderlo y documentarlo |
| `evoluciona` | Un sistema | Evolucionarlo en su misma tecnología |
| `rebuild` | Un sistema | Reconstruirlo con mejor tecnología |

Si eliges «No sé: recomiéndame una ruta», te hace hasta tres preguntas (si ya existe un sistema, qué quieres tener al
final y, si lo reconstruyes, si debe hacer exactamente lo mismo) y te propone una. Al terminar la entrevista ves **tu
ruta completa**: las etapas que vienen y el comando de cada una. En cualquier momento, `encorelab rutas` muestra los
seis escenarios, y la página de [rutas recomendadas](RUTAS.md) los explica con ejemplos.

Si quieres algo puntual, o ninguna te calza, no hace falta elegir aquí. Deja el camino propuesto y, en el paso 4,
escribe `/encorelab medida`: EncoreLab te arma una [ruta a tu medida](RUTAS.md#la-ruta-a-la-medida).

Antes de presionar Enter mira dos valores propuestos: el país viene como Chile y, si tienes un segundo asistente
instalado, viene elegido como modelo secundario. Al final te pregunta también por el bloqueo que protege tu código en
Claude Code y por los 64 agentes extendidos. Ahí puedes dejar lo propuesto. Qué hace cada agente está en la
[guía de los 96 agentes](AGENTES.md).

Tres cosas más:

- Córrelo tú en la terminal. Si se lo pides a tu asistente, no te pregunta nada y prepara la carpeta con valores por
  defecto.
- Se corre una vez por carpeta. Si ya está preparada, te avisa y no cambia nada.
- Si entraste directo o quieres cambiar una respuesta, corre `encorelab init --force`. Conserva el avance y te propone
  lo que ya habías respondido. El nivel y la forma de trabajar cambian de inmediato. Si el plan del ciclo ya está
  cerrado, el camino y el objetivo nuevos quedan anotados y entran en el ciclo siguiente: te lo dice en pantalla. Si el
  ciclo va en piloto automático, la forma de trabajar se cambia aparte, con `encorelab mode paso --by human` o
  `encorelab mode etapa --by human`.

## Tres formas de trabajar

Es la pregunta 7. Una **etapa** es lo que corre un comando: el plan inicial (el brief), entender el sistema, diseñar la
versión nueva, diseñar las pantallas y construir.

| | Por etapas, preguntando | Por etapas, sin preguntas | Piloto automático |
|---|---|---|---|
| **Avanza** | Una etapa y se detiene | Una etapa y se detiene | Todas las etapas seguidas |
| **Te pregunta** | Solo lo decisivo: lo que cambia el camino y no está escrito en ninguna parte | Nada | Nada |
| **Las dudas que pueden esperar** | Las decide y las anota | Las decide y las anota | Las decide y las anota |
| **Cuándo respondes** | Lo decisivo en el momento, el resto cuando quieras | Todo junto, al cierre de cada etapa | Todo junto, al final |
| **Para elegirla** | `encorelab mode paso --by human` | `encorelab mode etapa --by human` | `/encoreauto` o `encorelab mode piloto` |

`--by human` dice que el cambio lo pides tú. Sin esa parte, EncoreLab no te deja salir del piloto automático a mitad de un
ciclo.

En las tres, lo que EncoreLab decide sin preguntarte queda en un solo archivo, con la opción elegida y el motivo.

### Responder las dudas en el archivo

1. Abre `_encore_sdd/memoria/decisiones-piloto.md` con cualquier editor. Cada decisión por revisar tiene una línea «Tu
   respuesta».
2. Escribe ahí `ok` si estás de acuerdo o, si no, lo que corresponde. Puedes usar varias líneas y listas. Las que dejes
   vacías, o respondas con «no sé» o «pendiente», siguen pendientes.
3. Guarda el archivo y escribe `/encorelab` en tu asistente: aplica tus respuestas y sigue. También puedes aplicarlas tú,
   en la terminal, con `encorelab decide review --from-file --by human`.

Si trabajas por etapas, lo que corriges se aplica antes de seguir con la etapa siguiente, y el ciclo no se cierra mientras
quede una corrección tuya sin aplicar. En piloto automático no rehace lo ya hecho: tus correcciones entran en el ciclo
siguiente, que abres en tu asistente con `/encoreloop evolve`. Ese comando también toma lo que escribiste en el archivo.

## Paso 4 · Trabajar con tu asistente (en cada carpeta)

Abre tu asistente dentro de la carpeta del proyecto. Con Codex o Gemini CLI, escribe `codex` o `gemini` en lugar de
`claude`:

```bash
cd /ruta/a/tu/proyecto
claude
```

Ahí escribes uno de estos comandos:

| Quieres | Claude Code y Gemini CLI | Codex |
|---|---|---|
| Piloto automático | `/encoreauto` | `$encoreauto` |
| Por etapas | `/encorelab` | `$encorelab` |
| Por etapas, desde una idea nueva | `/encoreidea` | `$encoreidea` |
| Algo puntual, o no sabes por dónde empezar | `/encorelab medida` | `$encorelab medida` |

`/encoreauto` deja la carpeta en piloto automático. Desde ahí `/encorelab` también avanza sin preguntarte, hasta que
vuelvas a otra forma de trabajar. Lo mismo pasa si elegiste piloto automático en `encorelab init`.

### Opción 1: confío, piloto automático

1. Escribe `/encoreauto` con tu objetivo en la misma frase. Ejemplo:
   `/encoreauto quiero reconstruir este sistema en Python para bajar el costo de mantención`.
2. Si corriste `encorelab init`, usa lo que respondiste. Si no, prepara la carpeta por su cuenta. En los dos casos arma
   el plan inicial y avanza por todas las etapas sin preguntarte. Tu asistente sí puede pedirte permiso para correr
   comandos, según cómo lo tengas configurado.
3. Lo irreversible no lo hace: borrar lo que ya existía, tocar bases o datos reales, aceptar riesgos de seguridad. Lo
   deja preparado y anotado para ti.
4. Al pasar de una etapa a otra muestra una tarjeta con lo que hizo, sin detenerse. Al terminar muestra la tarjeta
   del ciclo: una fila por etapa, dónde quedó el producto, cómo ejecutarlo y cuál es el siguiente paso de tu ruta.
   [Responde sus decisiones en el archivo](#responder-las-dudas-en-el-archivo) y abre el ciclo siguiente con
   `/encoreloop evolve`.

Si no puede avanzar, se detiene sin preguntarte y te dice qué falta. Pasa, por ejemplo, si el proyecto es nuevo y no
escribiste la idea, o si queda un riesgo grave que no pudo corregir. Lo resuelves y retomas con `/encoreauto`.

### Opción 2: quiero revisar, por etapas

1. Escribe `/encorelab`, con lo que quieres lograr si ya lo sabes.
2. Si no corriste `encorelab init`, prepara la carpeta por su cuenta y te pregunta cómo prefieres trabajar.
3. La Brújula arma el plan inicial: objetivo, métricas de éxito, camino y si un segundo modelo revisa. Si elegiste que te
   pregunte, consulta solo lo que no se puede deducir y lo demás te lo propone para que lo confirmes de una vez. Con tu
   confirmación empieza también la etapa siguiente. Si elegiste sin preguntas, lo completa y lo deja anotado.
4. Al cerrar cada etapa se detiene y te muestra una tarjeta: qué hizo, qué archivos dejó, cuántas dudas esperan tu
   respuesta y con qué comando sigue la etapa siguiente. Tú revisas.
5. Para seguir, escribe `/encorelab` o «continuar», ese día u otro: retoma donde quedó.
6. Al terminar la última etapa te muestra la tarjeta del ciclo, con el siguiente paso de tu ruta. Otro ciclo se abre
   con `/encoreloop evolve`.

### Opción 3: algo puntual, una ruta a tu medida

Sirve cuando no quieres rehacer el sistema y necesitas una sola cosa, o cuando no sabes por dónde empezar.

1. Escribe `/encorelab` con lo que necesitas, o `/encorelab medida`. Ejemplo:
   `/encorelab tengo código fuente y solo quiero revisar la seguridad`.
2. Te hace hasta 10 preguntas simples, de a una. En ese ejemplo quedan a lo más cuatro, y son cortas.
3. Te muestra lo que entendió y te propone una ruta corta, de 1 a 3 etapas. En el ejemplo es una sola: El Sereno
   revisa la seguridad y te deja un informe.
4. Tú la aceptas, pides otra o la dejas. Nada se ejecuta antes de que aceptes.
5. Si la ruta tiene más de una etapa, eliges cómo recorrerla. Por etapas: al cerrar cada una ves un resumen y sigues
   con «continuar». Todas seguidas: avanza sola hasta el final. Al final ves el resumen de la ruta y te pregunta si
   se cumplió lo que querías.

Si se interrumpe, `/encorelab` o «continuar» retoman donde quedó. Qué puede armar y sus límites están en
[la ruta a la medida](RUTAS.md#la-ruta-a-la-medida).

## Después: cambiar de modo y retomar

| Quieres | Qué haces |
|---|---|
| Ver en qué modo está la carpeta | `encorelab mode` en la terminal |
| Pasar a piloto automático | `/encoreauto` en tu asistente |
| Trabajar por etapas, sin preguntas | `encorelab mode etapa --by human` en la terminal |
| Volver a que te pregunte | `encorelab mode paso --by human` en la terminal. Solo puedes hacerlo tú: el asistente no vuelve por su cuenta |
| Retomar otro día | `/encorelab` en tu asistente, en la misma carpeta |
| Ver qué se hizo y qué sigue | `encorelab resume` en la terminal |
| Volver a ver el resumen de una etapa o del ciclo | `encorelab recap` en la terminal (`--cycle` para el ciclo completo) |
| Ver qué ruta conviene y en qué orden van los comandos | `encorelab rutas` en la terminal |
| Cambiar cómo se recorre tu ruta a la medida, o dejarla | Pídeselo a tu asistente. En la terminal: `encorelab medida mode por-etapas --by human`, `encorelab medida mode seguidas --by human` o `encorelab medida leave --by human` |
| Cambiar lo que respondiste en el paso 3 | `encorelab init --force` en la terminal. La forma de trabajar, con las filas de arriba |

Los comandos de terminal de esta tabla se corren dentro de la carpeta del proyecto.

Si `/encorelab` no aparece en Claude Code, falta `encorelab setup`. Córrelo una vez y vuelve a abrir Claude Code.

## Actualizar EncoreLab

Primero actualizas el programa, una vez por computador. Después pones al día cada proyecto que ya tenías preparado.

### 1. El programa

En la terminal, en cualquier carpeta:

```bash
encorelab upgrade
```

Revisa si hay una versión nueva y la instala con la misma herramienta que usaste al principio (pipx o uv). Si ya tienes
la última, te lo dice y no cambia nada. Para revisar sin instalar, usa `encorelab upgrade --check`.

En Windows revisa la versión y te muestra la línea que tienes que copiar, porque ahí un programa no se puede reemplazar
mientras está en uso.

**Si tienes la 1.5.0 o una anterior**, ese comando todavía no existe. Por esta vez, corre de nuevo la línea del paso 1:
reconoce la herramienta con la que instalaste y actualiza. Desde la 1.5.1 te basta con `encorelab upgrade`.

### 2. Tus proyectos

En la terminal, dentro de cada proyecto que ya tenías preparado:

```bash
encorelab update
```

Renueva los agentes y las reglas de ese proyecto. No toca el avance, la memoria ni tus documentos. La única excepción es
`decisiones-piloto.md`: si viene de una versión anterior, le agrega la línea «Tu respuesta» para que puedas responder ahí.
