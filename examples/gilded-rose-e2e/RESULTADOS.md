<p align="center"><a href="https://github.com/comunidad-tensorflow/encorelab/blob/main/examples/gilded-rose-e2e/RESULTADOS.en.md"><img src="https://img.shields.io/badge/English-6B7280?style=for-the-badge" alt="English"></a> <a href="https://github.com/comunidad-tensorflow/encorelab/blob/main/examples/gilded-rose-e2e/RESULTADOS.md"><img src="https://img.shields.io/badge/Espa%C3%B1ol-22C55E?style=for-the-badge" alt="Español"></a> <a href="https://github.com/comunidad-tensorflow/encorelab/blob/main/examples/gilded-rose-e2e/RESULTADOS.pt.md"><img src="https://img.shields.io/badge/Portugu%C3%AAs-6B7280?style=for-the-badge" alt="Português"></a></p>

# Prueba de punta a punta · Gilded Rose (JavaScript → Python, dos ciclos)

**Qué es.** Una corrida real de EncoreLab sobre un sistema legado que no estaba en el framework: la versión
JavaScript de la kata *Gilded Rose* (Emily Bache, licencia MIT, `LICENSE-kata.txt`), el ejemplo clásico de código
legado: 67 líneas, un método con cinco niveles de `if`, tests que no protegen nada y un documento de requisitos de 2006.

**Cómo se corrió (léelo antes de las cifras).**
- Los agentes los ejecutó Claude dentro de Claude Code, siguiendo las skills instaladas en el proyecto. El kernel
  (`encorelab`) decidió cada compuerta.
- El segundo fiscal fue **Codex CLI de verdad** (`encorelab review run --engine codex`, `review delivery --engine codex`).
- `claude -p` (Claude Code sin interfaz) no se pudo usar porque la sesión OAuth del CLI estaba vencida. Por eso el fiscal A
  fue la misma sesión de Claude que escribió las claims. Eso sesga a favor, y es justamente la razón de tener un fiscal de
  otro proveedor.
- Las decisiones que en una corrida normal toma la persona (brief, stack, propuestas, lagunas) las tomó Claude como
  **usuario de prueba**, con criterio conservador. Quedan registradas en el brief y en las respuestas de las claims.

## Resultado

| Ciclo | Qué | Evidencia |
|---|---|---|
| 1 · shift | Forge: 33 claims (16 🟢 · 14 🟡 · 4 🔴 al cierre) sobre 67 líneas | `encorelab verify` sin violaciones |
| 1 · shift | Fiscales duales Claude + Codex | acuerdo 35 % → **70 %**, alucinación 0 %, 9 claims bajadas a 🟡 |
| 1 · shift | Paridad legado ↔ Python | **20/20** (18 escritos desde las specs, grilla de 112 bordes y 30 días de golden master) |
| 1 · shift | Calidad | complejidad por función **7,0 → 2,31 (−67 %)** |
| 1 · shift | Entrega con Codex | 1 hallazgo alto, corregido → 0 |
| 2 · encore | Conjured (la tarea de la kata) | TDD rojo → verde, paridad **25/25**, el Forge del ciclo 1 se reutilizó (`reuse_forge`) |
| 2 · encore | Entrega con Codex | 2 hallazgos medios corregidos; 1 deuda baja registrada (`max_rounds = 1`) |
| Ambos | Legado | `git diff` vacío: el código original no se tocó |

## Lo que se aprendió (y ya se corrigió en el framework)

1. **El kernel atrapó una alucinación de Claude.** El Scout citó `test/texttest_fixture.js:1-31`, pero el archivo tiene
   28 líneas. `encorelab verify` rechazó la claim y la bajó a 🟡 hasta corregir la cita. Es la tesis funcionando: *el
   agente declara, el kernel verifica*.
2. **Codex vio un defecto del método, no solo de las claims.** En la ronda 1, el 80 % de sus veredictos fueron
   "parcial" porque el extracto de evidencia no mostraba bajo qué `if` corría la línea citada (¿a qué artículo aplica?).
   Se mejoró el kernel: el paquete de los Fiscales ahora incluye las **líneas que encierran** cada evidencia (funciones,
   bucles y condiciones), calculadas de forma determinista. Con eso y con 9 claims compuestas corregidas, el acuerdo
   subió de 35 % a 70 %.
3. **Codex encontró una regla falsa que nadie había visto.** "La quality nunca es negativa" solo vale para enteros: con
   0,5 el legado deja −0,5. Quedó como laguna (C-inventario-024) y como escenario de paridad P-017.
4. **El test TDD fijó un error y el segundo modelo lo atrapó.** El port renombró `sellIn` a `sell_in`, lo que viola la
   restricción "no modificar Item". El test escrito antes del código *afirmaba* `sell_in`, así que los tests pasaban.
   La ronda de entrega de Codex lo marcó como hallazgo alto. Ningún test lo habría atrapado.
5. **No es una máquina de quemar tokens.** Cada ronda de Codex tardó unos 30 segundos. Con `max_rounds = 1`, el tercer
   hallazgo del ciclo 2 (nombres no hashables, riesgo bajo) quedó como deuda registrada en vez de abrir otra ronda.

## Mejoras al framework que salieron de esta prueba

- `review.py`: contexto que encierra la evidencia (`scope_chain`) y nuevo `encorelab review delivery` (Fiscales sobre el
  código nuevo).
- `encorelab quality`: detección de métodos de clase en JS, TS, Java y C#.
- `state`: `reuse_forge` en un encore (ciclo ≥ 2 salta a arquitectura si las claims siguen verificadas).
- `parity`: `sides` por escenario, para cambios intencionales (P-014 y P-020 quedan solo para el legado).
- Instalador: no reporta como "omitidos" los skills de `.agents/skills` compartidos; `facts` ignora lo que instaló EncoreLab;
  `handoffs/` y `claims/` existen desde la primera fase.

## Dónde mirar

| Archivo | Qué es |
|---|---|
| `_encore_sdd/brief.md` | Brief de los dos ciclos |
| `_encore_sdd/units/inventario/requirements.md` | Spec con escenarios Gherkin y bloque verificado |
| `_encore_sdd/fiscales-report.md` · `.encorelab/review/` | Veredictos de Claude y Codex, propuestas aceptadas |
| `_encore_sdd/migration/parity.json` · `parity-report.md` | 25 escenarios y resultado |
| `_encore_sdd/build/tasks/*.md` | Documentos ODD con evidencia por tarea |
| `_encore_sdd/build/delivery-report.md` | Actas de entrega de ambos ciclos |
| `_encore_sdd/quality-report.md` | Calidad antes y después |
| `_encore_next/` | La nueva versión en Python (`python3 -m unittest discover -s tests`) |
| `.encorelab/cycles/01/` | Ciclo 1 archivado por `/encoreloop` |

Los `commit:` de los documentos ODD apuntan al repositorio git local de `_encore_next/`, que no se copió aquí.
