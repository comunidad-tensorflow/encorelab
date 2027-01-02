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
#
# In English:    ENCORELAB_LANG=en bash run_example.sh
# Em português:  ENCORELAB_LANG=pt bash run_example.sh
# Los documentos de agent-output/ están en español en los tres casos: son lo que escribieron los agentes en esa corrida.
set -euo pipefail

case "${ENCORELAB_LANG:-es}" in
  [Ee][Nn]|[Ee][Nn][-_]*|[Ee]nglish) L=en ;;
  [Pp][Tt]|[Pp][Tt][-_]*|[Pp]ortugu*) L=pt ;;
  *) L=es ;;
esac
export ENCORELAB_LANG="$L"
t() { case "$L" in en) printf '%s' "$2" ;; pt) printf '%s' "$3" ;; *) printf '%s' "$1" ;; esac; }   # español, inglés, portugués

for programa in python3 node; do
  if ! command -v "$programa" >/dev/null 2>&1; then
    echo "$(t "Este ejemplo necesita $programa y no está en tu PATH. Instálalo y vuelve a correr el ejemplo: la paridad ejecuta el legado (JavaScript, con node) y la versión nueva (Python), y sin los dos lados no pasa." \
      "This example needs $programa and it is not in your PATH. Install it and run the example again: the parity check runs the legacy system (JavaScript, with node) and the new version (Python), and without both sides it does not pass." \
      "Este exemplo precisa de $programa e ele não está no seu PATH. Instale e rode o exemplo de novo: a paridade executa o sistema legado (JavaScript, com node) e a versão nova (Python), e sem os dois lados não passa.")" >&2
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
pausa() { if [ -t 0 ] && [ -z "${NO_PAUSE:-}" ]; then printf '\033[2m   %s\033[0m' "$(t '[Enter para seguir]' '[Enter to continue]' '[Enter para continuar]')"; read -r _; fi; }

rm -rf "$WORK"; mkdir -p "$(dirname "$WORK")"
cp -R "$HERE/legacy" "$WORK"
cd "$WORK"
nota "$(t "carpeta de trabajo: $WORK" \
  "working folder: $WORK" \
  "pasta de trabalho: $WORK")"

# ───────────────────────────────────────────────────────── ACTO 0 · PREFLIGHT (/encorelab)
paso "$(t "1. Instalar EncoreLab en el proyecto legado (Claude Code + Codex, núcleo, con hook)" \
  "1. Install EncoreLab in the legacy project (Claude Code + Codex, core, with the hook)" \
  "1. Instalar o EncoreLab no projeto legado (Claude Code + Codex, núcleo, com o hook)")"
R agents install --engine claude-code --engine codex --buckets core --project pedidos --claude-hook
nota "$(t "creados: .encorelab/  .claude/skills/  .agents/skills/  CLAUDE.md  AGENTS.md  .claude/settings.json" \
  "created: .encorelab/  .claude/skills/  .agents/skills/  CLAUDE.md  AGENTS.md  .claude/settings.json" \
  "criados: .encorelab/  .claude/skills/  .agents/skills/  CLAUDE.md  AGENTS.md  .claude/settings.json")"
R state advance
pausa

paso "$(t "2. La Brújula → brief: qué se construye y por qué, antes de construir" \
  "2. The Compass → brief: what gets built and why, before building" \
  "2. A Bússola → briefing: o que se constrói e por quê, antes de construir")"
mkdir -p _encore_sdd/handoffs
cp "$HERE/agent-output/encorelab/brief.json" .encorelab/brief.json
cp "$AO/brief.md" _encore_sdd/
R brief validate
cp "$AO/handoffs/000-encore-strategist.json" _encore_sdd/handoffs/
R state advance --handoff _encore_sdd/handoffs/000-encore-strategist.json
R state show | python3 -c "import json,sys; s=json.load(sys.stdin); print('   ' + sys.argv[1], s['route'], '· ' + sys.argv[2], ' → '.join(s['plan']))" "$(t 'ruta:' 'route:' 'rota:')" "$(t 'plan:' 'plan:' 'plano:')"
pausa

# ───────────────────────────────────────────────────────── ACTO I · FORGE (/encoreforge)
paso "$(t "3. Hechos deterministas (sin IA) + El Sapo (Scout): 4 claims" \
  "3. Deterministic facts (no AI) + The Scout: 4 claims" \
  "3. Fatos determinísticos (sem IA) + O Olheiro (Scout): 4 claims")"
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
nota "$(t "decisiones del usuario tras el Scout: doc_level=completo, granularidad=module" \
  "the person's decisions after the Scout: doc_level=completo (full), granularity=module" \
  "decisões da pessoa depois do Scout: doc_level=completo, granularidade=module")"
R state advance --handoff _encore_sdd/handoffs/001-encore-scout.json
pausa

paso "$(t "4. El Viejo (Archaeologist) → 17 claims con evidencia línea a línea" \
  "4. The Old-Timer (Archaeologist) → 17 claims with line-by-line evidence" \
  "4. O Veterano (Archaeologist) → 17 claims com evidência linha a linha")"
cp "$AO/claims/encore-archaeologist.jsonl" _encore_sdd/claims/
cp "$AO/code-analysis.md" _encore_sdd/
R verify --stamp
R claims list --unit pricing
cp "$AO/handoffs/002-encore-archaeologist.json" _encore_sdd/handoffs/
R state advance --handoff _encore_sdd/handoffs/002-encore-archaeologist.json
pausa

paso "$(t "5. El Sabueso (Detective) + El Topógrafo (Cartographer) → porqué, estados, lagunas, arquitectura actual" \
  "5. The Bloodhound (Detective) + The Surveyor (Cartographer) → reasons, states, gaps, current architecture" \
  "5. O Farejador (Detective) + O Topógrafo (Cartographer) → porquês, estados, lacunas, arquitetura atual")"
cp "$AO/claims/encore-detective.jsonl" "$AO/claims/encore-cartographer.jsonl" _encore_sdd/claims/
cp "$AO/domain.md" "$AO/architecture.md" _encore_sdd/
cp "$AO/handoffs/003-encore-detective.json" "$AO/handoffs/004-encore-cartographer.json" _encore_sdd/handoffs/
R verify --stamp
R claims list --confidence gap
R state advance --handoff _encore_sdd/handoffs/004-encore-cartographer.json
pausa

paso "$(t "6. El Escribano (Writer) → specs por unidad (prosa del agente + bloque generado por el kernel)" \
  "6. The Scribe (Writer) → specs per unit (the agent writes the prose, the kernel generates a block)" \
  "6. O Escrivão (Writer) → specs por unidade (prosa do agente + bloco gerado pelo kernel)")"
mkdir -p _encore_sdd/units/pricing
cp "$AO/units/pricing/requirements.md" "$AO/units/pricing/tasks.md" _encore_sdd/units/pricing/
cp "$AO/esencia.md" _encore_sdd/
nota "$(t "esencia.md: propósito, capacidades, datos y qué conservar, cada línea con su claim" \
  "esencia.md (the essence): purpose, capabilities, data, and what to keep, each line with its claim" \
  "esencia.md (a essência): propósito, capacidades, dados e o que conservar, cada linha com sua claim")"
R render
cp "$AO/handoffs/005-encore-writer.json" _encore_sdd/handoffs/
R verify --stamp
R state advance --handoff _encore_sdd/handoffs/005-encore-writer.json
pausa

paso "$(t "7. Los Fiscales (Reviewer) → nueva claim, respuesta humana a una laguna, informe de confianza" \
  "7. The Examiners (Reviewer) → a new claim, a human answer to a gap, the confidence report" \
  "7. Os Fiscais (Reviewer) → nova claim, resposta humana a uma lacuna, relatório de confiança")"
nota "$(t "modo single en esta demo; con reviewers.mode=dual la compuerta exige 'encorelab review reconcile' de dos LLM" \
  "single mode in this demo; with reviewers.mode=dual the gate requires 'encorelab review reconcile' from two LLMs" \
  "modo single nesta demo; com reviewers.mode=dual o gate exige 'encorelab review reconcile' de dois LLMs")"
cp "$AO/claims/encore-reviewer.jsonl" _encore_sdd/claims/
R claims answer C-pricing-010 --confidence confirmed \
  --note "$(t "Finanzas: el despacho se cobra con IVA incluido; el cálculo actual es correcto" \
  "Finance: shipping is charged with tax included; the current calculation is correct" \
  "Financeiro: o frete é cobrado com imposto incluído; o cálculo atual está correto")"
R verify --stamp
R metrics
R render
cp "$AO/handoffs/006-encore-reviewer.json" _encore_sdd/handoffs/
R state advance --handoff _encore_sdd/handoffs/006-encore-reviewer.json
pausa

paso "$(t "7b. El Sereno (ronda) → seguridad del legado: alerta sin tocarlo" \
  "7b. The Night Watchman (sweep) → security of the legacy system: warns without touching it" \
  "7b. O Vigia (ronda) → segurança do sistema legado: alerta sem mexer nele")"
R security
mkdir -p _encore_sdd/seguridad
cp "$AO/seguridad/legado.md" _encore_sdd/seguridad/
cp "$AO/handoffs/006b-encore-sereno.json" _encore_sdd/handoffs/
R state advance --handoff _encore_sdd/handoffs/006b-encore-sereno.json
pausa

# ───────────────────────────────────────────────────────── ACTO II · SHIFT (/encoreshift)
paso "$(t "8. El Maestro (Architect) → arquitectura objetivo, plan y escenarios de paridad" \
  "8. The Architect → target architecture, plan, and parity scenarios" \
  "8. O Arquiteto (Architect) → arquitetura de destino, plano e cenários de paridade")"
mkdir -p _encore_sdd/target _encore_sdd/migration
cp "$AO/target/architecture.md" "$AO/target/plan.md" _encore_sdd/target/
cp "$AO/migration/parity.json" "$AO/migration/migration-brief.md" _encore_sdd/migration/
nota "$(t "29 escenarios derivados de las claims; deben pasar contra el legado ANTES de escribir código nuevo" \
  "29 scenarios derived from the claims; they must pass against the legacy system BEFORE any new code is written" \
  "29 cenários derivados das claims; precisam passar no sistema legado ANTES de escrever código novo")"
R parity --side legacy
nota "$(t "con --side es una comprobación parcial: la entrega exige 'encorelab parity' con los dos lados (paso 9)" \
  "with --side it is a partial check: delivery requires 'encorelab parity' with both sides (step 9)" \
  "com --side é uma verificação parcial: a entrega exige 'encorelab parity' com os dois lados (passo 9)")"
nota "$(t "Método Encore, tiempo 2: cada cambio importante es una apuesta que se puede refutar" \
  "The Encore Method, movement 2: every important change is a bet that can be proven wrong" \
  "Método Encore, tempo 2: cada mudança importante é uma aposta que pode ser refutada")"
R hypothesis add --si "$(t "separamos la cotización en funciones puras, una por regla" \
  "we split the quote into pure functions, one per rule" \
  "separarmos a cotação em funções puras, uma por regra")" \
  --entonces "$(t "la complejidad por función baja al menos 30 %" \
  "complexity per function drops by at least 30%" \
  "a complexidade por função cai pelo menos 30%")" --metric quality.cc_per_function --op "<=" --target -30% --by encore-architect
R hypothesis add --si "$(t "derivamos los escenarios de paridad de las claims antes de escribir código" \
  "we derive the parity scenarios from the claims before writing code" \
  "derivarmos os cenários de paridade das claims antes de escrever código")" \
  --entonces "$(t "la versión nueva pasa todos los escenarios del legado" \
  "the new version passes every scenario of the legacy system" \
  "a versão nova passa em todos os cenários do sistema legado")" --metric parity.ratio --op ">=" --target 1 --by encore-architect
cp "$AO/handoffs/007-encore-architect.json" _encore_sdd/handoffs/
R state advance --handoff _encore_sdd/handoffs/007-encore-architect.json
pausa

# ───────────────────────────────────────────────────────── ACTO IV · BUILD (/encorebuild)
paso "$(t "9. El Maestro Técnico (Developer) → Python desde las specs en _encore_next/, tareas ODD con evidencia" \
  "9. The Master Builder (Developer) → Python from the specs in _encore_next/, ODD tasks with evidence" \
  "9. O Mestre de Obras (Developer) → Python a partir das specs em _encore_next/, tarefas ODD com evidência")"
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

paso "$(t "9b. El Sereno (control) → el código nuevo no entra con riesgos críticos o altos" \
  "9b. The Night Watchman (security check) → new code does not get in with critical or high risks" \
  "9b. O Vigia (controle) → o código novo não entra com riscos críticos ou altos")"
R security --target
cp "$AO/seguridad/entrega.md" _encore_sdd/seguridad/
cp "$AO/handoffs/008b-encore-sereno.json" _encore_sdd/handoffs/
R state advance --handoff _encore_sdd/handoffs/008b-encore-sereno.json
pausa

paso "$(t "10. Los Fiscales (entrega) → acta, paridad obligatoria en ruta shift" \
  "10. The Examiners (delivery) → delivery report, parity is required on the shift route" \
  "10. Os Fiscais (entrega) → termo de entrega, paridade obrigatória na rota shift")"
cp "$AO/build/delivery-report.md" _encore_sdd/build/
cp "$AO/handoffs/009-encore-reviewer.json" _encore_sdd/handoffs/
R state advance --handoff _encore_sdd/handoffs/009-encore-reviewer.json
pausa

paso "$(t "11. La trampa que la paridad atrapa: redondeo bancario de Python" \
  "11. The trap that parity catches: Python's banker's rounding" \
  "11. A armadilha que a paridade pega: o arredondamento bancário do Python")"
cp _encore_next/shop/pricing.py "$WORK/.pricing_ok.py"
python3 - <<'PY'
p = "_encore_next/shop/pricing.py"; t = open(p).read()
open(p, "w").write(t.replace("return math.floor(x + 0.5)", "return round(x)  # versión ingenua"))
PY
nota "$(t "cambiamos round_half_up por round() de Python, como haría una traducción ingenua…" \
  "we replace round_half_up with Python's round(), as a naive translation would…" \
  "trocamos round_half_up pelo round() do Python, como faria uma tradução ingênua…")"
R parity --side target || true
cp "$WORK/.pricing_ok.py" _encore_next/shop/pricing.py; rm -f "$WORK/.pricing_ok.py"
R parity >/dev/null
nota "$(t "restaurado. P-009 y P-010 existen porque El Viejo registró C-pricing-007." \
  "restored. P-009 and P-010 exist because The Old-Timer recorded C-pricing-007." \
  "restaurado. P-009 e P-010 existem porque O Veterano registrou C-pricing-007.")"

# ───────────────────────────────────────────────────────── ENCORE (/encoreloop)
paso "$(t "12. Encore: el ciclo queda listo para otra vuelta" \
  "12. Encore: the cycle is ready for another round" \
  "12. Encore: o ciclo fica pronto para outra rodada")"
R loop status
nota "$(t "/encoreloop evolve abre el ciclo 2 (p.ej. corregir C-orders-008) conservando claims y specs" \
  "/encoreloop evolve opens cycle 2 (e.g., fixing C-orders-008) and keeps the claims and specs" \
  "/encoreloop evolve abre o ciclo 2 (por exemplo, corrigir C-orders-008) e conserva as claims e as specs")"

paso "$(t "Listo" \
  "Done" \
  "Pronto")"
fila() { printf '   %s %s\n' "$1" "$WORK/$2"; }
fila "$(t 'Brief:             ' 'Brief:             ' 'Briefing:          ')" _encore_sdd/brief.md
fila "$(t 'Specs:             ' 'Specs:             ' 'Specs:             ')" _encore_sdd/units/
fila "$(t 'Confianza:         ' 'Confidence:        ' 'Confiança:         ')" _encore_sdd/confidence-report.md
fila "$(t 'Plan:              ' 'Plan:              ' 'Plano:             ')" _encore_sdd/target/plan.md
fila "$(t 'Paridad:           ' 'Parity:            ' 'Paridade:          ')" _encore_sdd/migration/parity-report.md
fila "$(t 'Calidad:           ' 'Quality:           ' 'Qualidade:         ')" _encore_sdd/quality-report.md
fila "$(t 'Acta de entrega:   ' 'Delivery report:   ' 'Termo de entrega:  ')" _encore_sdd/build/delivery-report.md
fila "$(t 'Código nuevo:      ' 'New code:          ' 'Código novo:       ')" _encore_next/shop/
