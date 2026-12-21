#!/usr/bin/env bash
# Ejemplo completo del ciclo EncoreLab: legado JavaScript → brief → Forge (specs con evidencia) → Shift
# (arquitectura y plan) → Build (Python, ODD verificado) → entrega con paridad → encore.
#
# Reproduce sin LLM lo que hacen los agentes: agent-output/ y target/ son exactamente lo que producen
# /encorelab (La Brújula), /encoreforge, /encoreshift y /encorebuild. El kernel (facts, verify, metrics,
# render, state, parity, odd, quality) corre de verdad sobre el código y decide si cada fase pasa.
#
# Uso:   bash run_example.sh [carpeta-de-trabajo]       (por defecto, una carpeta temporal)
# Requisitos: python3 ≥ 3.9 y node. El legado es JavaScript y la paridad compara los dos lados: sin node no hay
# con qué comparar, y desde la 1.5 una paridad con un lado sin correr queda en rojo y no pasa la entrega.
set -euo pipefail

for programa in python3 node; do
  if ! command -v "$programa" >/dev/null 2>&1; then
    echo "Este ejemplo necesita $programa y no está en tu PATH. Instálalo y vuelve a correr el ejemplo: la paridad ejecuta el legado (JavaScript, con node) y la versión nueva (Python), y sin los dos lados no pasa." >&2
    exit 1
  fi
done

HERE="$(cd "$(dirname "$0")" && pwd)"
ENCORE_ROOT="$(cd "$HERE/../.." && pwd)"
export PYTHONPATH="$ENCORE_ROOT${PYTHONPATH:+:$PYTHONPATH}"
R() { python3 -m encorelab "$@"; }
AO="$HERE/agent-output/_encore_sdd"
WORK="${1:-$(mktemp -d)/pedidos}"

paso() { printf '\n\033[1;36m━━ %s\033[0m\n' "$*"; }
nota() { printf '\033[2m   %s\033[0m\n' "$*"; }
pausa() { if [ -t 0 ] && [ -z "${NO_PAUSE:-}" ]; then printf '\033[2m   [Enter para seguir]\033[0m'; read -r _; fi; }

rm -rf "$WORK"; mkdir -p "$(dirname "$WORK")"
cp -R "$HERE/legacy" "$WORK"
cd "$WORK"
nota "carpeta de trabajo: $WORK"

# ───────────────────────────────────────────────────────── ACTO 0 · PREFLIGHT (/encorelab)
paso "1. Instalar EncoreLab en el proyecto legado (Claude Code + Codex, núcleo, con hook)"
R agents install --engine claude-code --engine codex --buckets core --project pedidos --claude-hook
nota "creados: .encorelab/  .claude/skills/  .agents/skills/  CLAUDE.md  AGENTS.md  .claude/settings.json"
R state advance
pausa

paso "2. La Brújula → brief: qué se construye y por qué, antes de construir"
mkdir -p _encore_sdd/handoffs
cp "$HERE/agent-output/encorelab/brief.json" .encorelab/brief.json
cp "$AO/brief.md" _encore_sdd/
R brief validate
cp "$AO/handoffs/000-encore-strategist.json" _encore_sdd/handoffs/
R state advance --handoff _encore_sdd/handoffs/000-encore-strategist.json
R state show | python3 -c "import json,sys; s=json.load(sys.stdin); print('   ruta:', s['route'], '· plan:', ' → '.join(s['plan']))"
pausa

# ───────────────────────────────────────────────────────── ACTO I · FORGE (/encoreforge)
paso "3. Hechos deterministas (sin IA) + El Sapo (Scout): 4 claims"
R facts
mkdir -p _encore_sdd/claims
cp "$AO/claims/encore-scout.jsonl" _encore_sdd/claims/
R verify --stamp
cp "$AO/handoffs/001-encore-scout.json" _encore_sdd/handoffs/
python3 - <<'PY'
import json; p = ".encorelab/state.json"; s = json.load(open(p))
s["specs"].update(granularity="module", decided_at="2026-10-24T00:00:00Z"); s["doc_level"] = "completo"
json.dump(s, open(p, "w"), indent=2, ensure_ascii=False)
PY
nota "decisiones del usuario tras el Scout: doc_level=completo, granularidad=module"
R state advance --handoff _encore_sdd/handoffs/001-encore-scout.json
pausa

paso "4. El Viejo (Archaeologist) → 17 claims con evidencia línea a línea"
cp "$AO/claims/encore-archaeologist.jsonl" _encore_sdd/claims/
cp "$AO/code-analysis.md" _encore_sdd/
R verify --stamp
R claims list --unit pricing
cp "$AO/handoffs/002-encore-archaeologist.json" _encore_sdd/handoffs/
R state advance --handoff _encore_sdd/handoffs/002-encore-archaeologist.json
pausa

paso "5. El Sabueso (Detective) + El Topógrafo (Cartographer) → porqué, estados, lagunas, arquitectura actual"
cp "$AO/claims/encore-detective.jsonl" "$AO/claims/encore-cartographer.jsonl" _encore_sdd/claims/
cp "$AO/domain.md" "$AO/architecture.md" _encore_sdd/
cp "$AO/handoffs/003-encore-detective.json" "$AO/handoffs/004-encore-cartographer.json" _encore_sdd/handoffs/
R verify --stamp
R claims list --confidence gap
R state advance --handoff _encore_sdd/handoffs/004-encore-cartographer.json
pausa

paso "6. El Escribano (Writer) → specs por unidad (prosa del agente + bloque generado por el kernel)"
mkdir -p _encore_sdd/units/pricing
cp "$AO/units/pricing/requirements.md" "$AO/units/pricing/tasks.md" _encore_sdd/units/pricing/
cp "$AO/esencia.md" _encore_sdd/
nota "esencia.md: propósito, capacidades, datos y qué conservar, cada línea con su claim"
R render
cp "$AO/handoffs/005-encore-writer.json" _encore_sdd/handoffs/
R verify --stamp
R state advance --handoff _encore_sdd/handoffs/005-encore-writer.json
pausa

paso "7. Los Fiscales (Reviewer) → nueva claim, respuesta humana a una laguna, informe de confianza"
nota "modo single en esta demo; con reviewers.mode=dual la compuerta exige 'encorelab review reconcile' de dos LLM"
cp "$AO/claims/encore-reviewer.jsonl" _encore_sdd/claims/
R claims answer C-pricing-010 --confidence confirmed \
  --note "Finanzas: el despacho se cobra con IVA incluido; el cálculo actual es correcto"
R verify --stamp
R metrics
R render
cp "$AO/handoffs/006-encore-reviewer.json" _encore_sdd/handoffs/
R state advance --handoff _encore_sdd/handoffs/006-encore-reviewer.json
pausa

paso "7b. El Sereno (ronda) → seguridad del legado: alerta sin tocarlo"
R security
mkdir -p _encore_sdd/seguridad
cp "$AO/seguridad/legado.md" _encore_sdd/seguridad/
cp "$AO/handoffs/006b-encore-sereno.json" _encore_sdd/handoffs/
R state advance --handoff _encore_sdd/handoffs/006b-encore-sereno.json
pausa

# ───────────────────────────────────────────────────────── ACTO II · SHIFT (/encoreshift)
paso "8. El Maestro (Architect) → arquitectura objetivo, plan y escenarios de paridad"
mkdir -p _encore_sdd/target _encore_sdd/migration
cp "$AO/target/architecture.md" "$AO/target/plan.md" _encore_sdd/target/
cp "$AO/migration/parity.json" "$AO/migration/migration-brief.md" _encore_sdd/migration/
nota "29 escenarios derivados de las claims; deben pasar contra el legado ANTES de escribir código nuevo"
R parity --side legacy
nota "con --side es una comprobación parcial: la entrega exige 'encorelab parity' con los dos lados (paso 9)"
nota "Método Encore, tiempo 2: cada cambio importante es una apuesta que se puede refutar"
R hypothesis add --si "separamos la cotización en funciones puras, una por regla" \
  --entonces "la complejidad por función baja al menos 30 %" --metric quality.cc_per_function --op "<=" --target -30% --by encore-architect
R hypothesis add --si "derivamos los escenarios de paridad de las claims antes de escribir código" \
  --entonces "la versión nueva pasa todos los escenarios del legado" --metric parity.ratio --op ">=" --target 1 --by encore-architect
cp "$AO/handoffs/007-encore-architect.json" _encore_sdd/handoffs/
R state advance --handoff _encore_sdd/handoffs/007-encore-architect.json
pausa

# ───────────────────────────────────────────────────────── ACTO IV · BUILD (/encorebuild)
paso "9. El Maestro Técnico (Developer) → Python desde las specs en _encore_next/, tareas ODD con evidencia"
cp -R "$HERE/target" ./_encore_next
mkdir -p _encore_sdd/build/tasks
cp "$AO/build/tasks/cotizacion.md" _encore_sdd/build/tasks/
R odd check
R parity
R quality
R hypothesis check
cp "$AO/handoffs/008-encore-developer.json" _encore_sdd/handoffs/
R state advance --handoff _encore_sdd/handoffs/008-encore-developer.json
pausa

paso "9b. El Sereno (control) → el código nuevo no entra con riesgos críticos o altos"
R security --target
cp "$AO/seguridad/entrega.md" _encore_sdd/seguridad/
cp "$AO/handoffs/008b-encore-sereno.json" _encore_sdd/handoffs/
R state advance --handoff _encore_sdd/handoffs/008b-encore-sereno.json
pausa

paso "10. Los Fiscales (entrega) → acta, paridad obligatoria en ruta shift"
cp "$AO/build/delivery-report.md" _encore_sdd/build/
cp "$AO/handoffs/009-encore-reviewer.json" _encore_sdd/handoffs/
R state advance --handoff _encore_sdd/handoffs/009-encore-reviewer.json
pausa

paso "11. La trampa que la paridad atrapa: redondeo bancario de Python"
cp _encore_next/shop/pricing.py "$WORK/.pricing_ok.py"
python3 - <<'PY'
p = "_encore_next/shop/pricing.py"; t = open(p).read()
open(p, "w").write(t.replace("return math.floor(x + 0.5)", "return round(x)  # versión ingenua"))
PY
nota "cambiamos round_half_up por round() de Python, como haría una traducción ingenua…"
R parity --side target || true
cp "$WORK/.pricing_ok.py" _encore_next/shop/pricing.py; rm -f "$WORK/.pricing_ok.py"
R parity >/dev/null
nota "restaurado. P-009 y P-010 existen porque El Viejo registró C-pricing-007."

# ───────────────────────────────────────────────────────── ENCORE (/encoreloop)
paso "12. Encore: el ciclo queda listo para otra vuelta"
R loop status
nota "/encoreloop evolve abre el ciclo 2 (p.ej. corregir C-orders-008) conservando claims y specs"

paso "Listo"
cat <<EOF
   Brief:              $WORK/_encore_sdd/brief.md
   Specs:              $WORK/_encore_sdd/units/
   Confianza:          $WORK/_encore_sdd/confidence-report.md
   Plan:               $WORK/_encore_sdd/target/plan.md
   Paridad:            $WORK/_encore_sdd/migration/parity-report.md
   Calidad:            $WORK/_encore_sdd/quality-report.md
   Acta de entrega:    $WORK/_encore_sdd/build/delivery-report.md
   Código nuevo:       $WORK/_encore_next/shop/
EOF
