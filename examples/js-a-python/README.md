<p align="center"><a href="https://github.com/comunidad-tensorflow/encorelab/blob/main/examples/js-a-python/README.en.md"><img src="https://img.shields.io/badge/English-6B7280?style=for-the-badge" alt="English"></a> <a href="https://github.com/comunidad-tensorflow/encorelab/blob/main/examples/js-a-python/README.md"><img src="https://img.shields.io/badge/Espa%C3%B1ol-22C55E?style=for-the-badge" alt="Español"></a> <a href="https://github.com/comunidad-tensorflow/encorelab/blob/main/examples/js-a-python/README.pt.md"><img src="https://img.shields.io/badge/Portugu%C3%AAs-6B7280?style=for-the-badge" alt="Português"></a></p>

# Ejemplo: de JavaScript a Python pasando por specs

Un sistema de pedidos legado en **JavaScript** (IVA 19 %, tramos de descuento, cupón de primera compra, despacho
por región, validación de RUT módulo 11, máquina de estados con aprobación) se documenta con EncoreLab, se
especifica como contrato y se **regenera en Python** desde las specs. Una batería de paridad prueba que ambos
se comportan igual, y atrapa el error clásico de una migración: el redondeo.

```
legacy/ (JS) ─/encorelab─► brief ─/encoreforge─► claims + specs ─/encoreshift─► plan + 29 escenarios
             ─/encorebuild─► _encore_next/ (Python) ── encorelab parity ✓ 29/29 ── entrega ─/encoreloop─► ciclo 2
```

## Opción A — verlo en 2 minutos, sin LLM

```bash
bash examples/js-a-python/run_example.sh                 # pausa entre pasos; NO_PAUSE=1 para correr de corrido
bash examples/js-a-python/run_example.sh ~/demo-pedidos  # o elige dónde dejar el resultado
```

El script habla en español. Para verlo en inglés o en portugués, escribe `ENCORELAB_LANG=en` o `ENCORELAB_LANG=pt`
delante del comando. Los documentos que trae `agent-output/` están en español.

Requisitos: Python ≥ 3.9 y `node`, los dos. El legado es JavaScript y la paridad ejecuta los dos lados; desde la 1.5
una paridad con un lado sin correr queda en rojo y no pasa la entrega, así que sin `node` el script se detiene al
empezar y te lo dice. El script copia `legacy/` a una carpeta de trabajo y ejecuta el kernel de verdad; lo que haría
cada agente (brief, claims, prosa, handoffs, plan, escenarios, código Python, actas) lo toma de `agent-output/` y
`target/`.

| Paso | Resultado |
|---|---|
| 1–2 · Acto 0 | instalación con hook · brief validado: ola 1, ruta `shift`, sin UI |
| 3–7 · Forge | 28 claims (22 🟢 · 3 🟡 · 3 🔴), cinco fases cerradas por compuerta; una laguna respondida por "finanzas" |
| 8 · Shift | arquitectura y plan; 29 escenarios de paridad en verde **contra el legado** antes de escribir código (`--side legacy`: comprobación parcial) |
| 9 · Build | Python en `_encore_next/`, documento ODD con 4 tareas y evidencia, paridad 29/29 en ambos lados, calidad antes/después |
| 10 · Entrega | la compuerta exige ODD íntegro y paridad en verde (ruta `shift`) → `concluido` |
| 11 · La trampa | con `round()` de Python fallan P-009 y P-010: un peso de diferencia por redondeo bancario |
| 12 · Encore | `encorelab loop status`: listo para el ciclo 2 (corregir C-orders-008) |

## Opción B — el flujo real con agentes

```bash
cp -R examples/js-a-python/legacy ~/pedidos && cd ~/pedidos
git init -q && git add -A && git commit -qm "legado"
encorelab agents install --engine claude-code --engine codex --project pedidos --claude-hook
claude          # y escribe /encorelab
```

Responde el brief como en `agent-output/encorelab/brief.json` (o con tus propias decisiones) y sigue el manual
(`docs/MANUAL.md`). Compara al final tus claims con las de `agent-output/`: deberían aparecer el redondeo
(C-pricing-007) y la laguna bloqueante de aprobación sobre 1.000.000 CLP (C-orders-008).

## Qué hay en esta carpeta

```
legacy/                      el sistema original (JS, sin dependencias)
  cli.js                     contrato: {"op": quote|place|transition|validate_rut} por stdin → JSON
  src/pricing/pricing.js     cotización (IVA, tramos, cupón, despacho, redondeo)
  src/orders/orders.js       validación, aprobación, máquina de estados
  src/customers/rut.js       RUT módulo 11
agent-output/encorelab/brief.json  el brief (Acto 0)
agent-output/_encore_sdd/   lo que producen los agentes
  claims/*.jsonl             28 claims (scout, archaeologist, detective, cartographer, reviewer)
  handoffs/*.json            10 handoffs, uno por agente y fase
  target/ · build/           arquitectura, plan, documento ODD y acta de entrega
  code-analysis.md · domain.md · architecture.md · units/pricing/{requirements,tasks}.md
  migration/parity.json      29 escenarios (Inspector) · migration-brief.md
target/shop/                 la reimplementación en Python (va a _encore_next/), cada función cita sus claims
run_example.sh               la opción A
```

## Para adaptarlo a otro par de lenguajes

Lo único que el kernel exige de cada lado es: **recibir JSON por stdin y responder JSON por stdout**. Para COBOL,
ABAP, Java o C#, escribe un adaptador mínimo (un `main` que lea stdin y llame a la lógica existente) y declara su
comando en `sides`. El resto (claims, specs, escenarios, cobertura) no cambia.

```json
"sides": {
  "legacy": {"cmd": ["java", "-cp", "build", "LegacyAdapter"]},
  "target": {"cmd": ["go", "run", "./cmd/shop"], "cwd": "target"}
}
```
