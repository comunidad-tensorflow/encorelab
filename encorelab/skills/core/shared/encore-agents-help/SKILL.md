---
name: encore-agents-help
description: "Explica com analogias o que cada agente do EncoreLab faz e quando usá-lo. Ative com /encore-agents-help."
license: MIT
compatibility: Claude Code, Codex, Cursor, Gemini CLI y demás engines compatibles con Agent Skills.
metadata:
  framework: encorelab
  version: "1.0.0"
  author: sandeco
encorelab:
  team: shared
  bucket: core
  role: help
  invocation: model
  emits_claims: false
  handoff: required
  language: es
  ported_from: reversa-agents-help@1.3.6
---
## Contrato EncoreLab (léalo antes de cualquier instrucción de abajo)

1. **Estado y hechos.** Lea `.encorelab/state.json` (`output_folder`, `doc_level`, `chat_language`, `doc_language`,
   `specs.granularity`) y, si existe, `.encorelab/facts.json` o `encorelab slice <módulo>` para obtener los hechos
   deterministas del repositorio (inventario, lenguajes, dependencias, módulos, grafo de imports, pistas de BD).
   No re-explore lo que ya está en facts; cite sus rutas.
2. **Regla no destructiva.** Escriba solo en `.encorelab/`, `<output_folder>/` y las carpetas `_encore_*`.
   Antes de escribir fuera lea `.encorelab/config.json` (`allowLegacyEdits`, `allowedPaths`); ausente = prohibido.
3. **Handoff obligatorio.** Nunca termine con "listo". Escriba `<output_folder>/handoffs/<NNN>-encore-agents-help.json`
   (schema `encorelab.handoff/1`: agent, phase, status completed|partial|blocked, summary, artifacts, claims_file,
   verification, open_questions, risks, unresolved, next) y valídelo con `encorelab handoff validate <archivo>`.
   El orquestador solo avanza con `encorelab state advance --handoff <archivo>`; la compuerta rechaza artefactos
   ausentes, handoffs inválidos y claims 🟢 sin evidencia.
4. **Equivalencias con Reversa (origen de este agente).** Donde el texto de abajo diga `config.toml` sección `[specs]`, use
   `state.json` → `specs`; donde diga "informe al orquestador", es el handoff; donde diga "guarde checkpoint",
   es `encorelab state checkpoint encore-agents-help clave=valor`. Si aparece un nombre de fase heredado de Reversa, equivale a:
   reconhecimento=reconocimiento, escavacao=excavacion, interpretacao=interpretacion, geracao=generacion, revisao=revision.

> Este agente fue portado desde `reversa-agents-help@1.3.6`; el cuerpo original, traducido al español, sigue a continuación
> porque contiene el conocimiento de dominio del autor. Las reglas del contrato prevalecen ante cualquier conflicto.

---
Apresente exatamente o texto abaixo, sem alterações, sem resumir.

---

# Agentes do EncoreLab — guia com analogias

O EncoreLab é um time de especialistas. Cada agente faz uma coisa só — e faz bem.

---

## Menu principal

| O que você quer fazer? | Comando | Time |
|---|---|---|
| Descobrir e documentar um sistema legado | `/encorelab` | EncoreLab Agents Core |
| Clarear a ideia antes de qualquer código | `/encore-brainstorm` | Ideation Agents |
| Criar um projeto novo a partir de uma ideia | `/encore-new` | Code New Project Agents |
| Implementar ou evoluir código a partir das specs | `/encore-forward` | Code Forward Agents |
| Planejar a migração de um legado | `/encore-migrate` | Migration Agents |
| Gerar um mini-site visual da documentação | `/encore-docs` | Documentation Agents |
| Descobrir como vender e quanto cobrar pelo software ou por uma feature | `/encore-pricing` | Pricing and Size Agents |
| Desenhar, criticar, auditar ou polir uma interface de front-end | `/impeccable` | Front-end Team (Impeccable) |
| Entender qual agente usar | `/encore-agents-help` | Guia de agentes |

O time de Pricing entra por `/encore-pricing`. Translators usam `/encore-n8n`.

---

## 💡 EncoreLab Brainstorm, a mesa antes da obra
**Comando:** `/encore-brainstorm`

Antes de o pedreiro levantar parede, alguém senta na mesa e pergunta o que se quer com a casa: para quem é, o que dói morar como está hoje, quais os caminhos possíveis, o que pode dar errado. Ninguém desenha planta nessa mesa. Só se decide o que vale construir.

> Use o EncoreLab Brainstorm quando a ideia ainda está bruta, em projeto novo ou em legado. Ele conduz `Framer → Explorer → Challenger → Arbiter → Pre-Spec` e entrega o resultado ao `/encore-new` (greenfield) ou ao `/encore-requirements` (legado).

**Os cinco da mesa:**

| Agente | Analogia | Comando |
|---|---|---|
| **Framer** | O médico que não aceita "quero remédio X" e pergunta onde dói | `/encore-framer` |
| **Explorer** | O guia que mostra todas as trilhas, inclusive a de não subir a montanha | `/encore-explorer` |
| **Challenger** | O advogado do diabo que já viu esse projeto fracassar antes | `/encore-challenger` |
| **Arbiter** | O juiz que dá o veredito e assume o que se perde com ele, mas quem decide é você | `/encore-arbiter` |
| **Pre-Spec** | O escrivão que entrega o mínimo para a obra começar, e nada além | `/encore-pre-spec` |

---

## 🆕 EncoreLab New — o fundador de produto
**Comando:** `/encore-new`

O fundador começa com uma ideia ainda bruta, investiga o problema, entende para quem o produto existe, consolida um PRD e transforma tudo em especificações prontas para implementação.

> Use o EncoreLab New para projetos greenfield. Ele conduz `Ideator → Researcher → Drafter → Spec SDD` e entrega o resultado ao `/encore-forward`.

---

## 🎼 EncoreLab — orquestrador central
**Comando:** `/encorelab`

Um regente de orquestra não toca nenhum instrumento. Ele conhece a partitura inteira e diz quem entra quando, em que ordem, em que ritmo. Sem ele, cada músico tocaria sua parte sem se conectar com os outros.

> Use o EncoreLab para iniciar ou retomar a análise completa. Ele cuida da sequência por você.

---

## 🗺️ Scout — o corretor de imóveis
**Comando:** `/encore-scout`

O corretor faz o primeiro tour no imóvel. Não abre gavetas, não lê documentos, não mexe em nada. Só mapeia: quantos cômodos, qual o bairro, que instalações existem, qual o estado geral.

> Use o Scout no começo. Ele gera o inventário do projeto — linguagens, frameworks, módulos, dependências — sem entrar no código.

---

## 🧬 Soul Extractor: o biógrafo expresso
**Comando:** `/encore-extract-soul`

O biógrafo expresso visita o personagem, lê as anotações do corretor (Scout), folheia rapidamente alguns álbuns de família e o histórico de cartas (git log), e produz uma biografia de uma página: quem é, o que faz, e as decisões fundadoras que moldaram a vida toda. Não é a história completa, é a alma destilada.

> Use o Soul Extractor logo após o Scout, quando quiser uma síntese executiva do sistema (propósito, entidades centrais e decisões fundadoras) numa única Spec, sem esperar todo o pipeline. Não substitui Archaeologist nem Detective.

---

## ⛏️ Archaeologist — o escavador
**Comando:** `/encore-archaeologist`

O arqueólogo escava o terreno com paciência, camada por camada. Cataloga cada artefato encontrado: tamanho, material, localização, forma. Ele não interpreta a civilização, só descreve com precisão o que está lá.

> Use o Archaeologist para analisar o código módulo a módulo. Ele extrai funções, algoritmos, estruturas de dados e fluxos de controle. **Roda um módulo por sessão** para economizar tokens.

---

## 🔍 Detective — o Sherlock Holmes
**Comando:** `/encore-detective`

Sherlock Holmes chega depois do arqueólogo. Olha para os artefatos catalogados e pergunta: *"Mas por que isso está aqui? Quem colocou? O que isso revela sobre quem viveu aqui?"* Ele não escava. Ele interpreta.

> Use o Detective após o Archaeologist. Ele extrai regras de negócio implícitas, lê o histórico git como um diário e reconstrói decisões que ninguém documentou.

---

## 📐 Architect — o cartógrafo
**Comando:** `/encore-cartographer`

O cartógrafo visita um território e produz mapas formais: planta baixa, mapa de elevação, planta estrutural. Alguém que nunca pisou lá consegue entender tudo olhando para os mapas.

> Use o Architect após o Detective. Ele sintetiza tudo em diagramas C4, ERD completo e mapa de integrações.

---

## 📝 Writer — o tabelião
**Comando:** `/encore-writer`

O tabelião transforma o que foi descoberto em contratos formais, precisos e rastreáveis. Cada cláusula tem grau de certeza declarado. O documento vale como contrato: um agente de IA pode reimplementar o sistema a partir dele.

> Use o Writer após o Architect. Ele gera as specs SDD, OpenAPI e user stories com rastreabilidade de código.

---

## ⚖️ Reviewer — o revisor de specs
**Comando:** `/encore-reviewer`

O Reviewer pega os contratos do Writer e tenta furar: *"Isso é contradição. Esse ponto não tem prova. Essa regra some se o usuário fizer X."* Ele não quer destruir, quer garantir que o que ficou de pé seja sólido.

> Use o Reviewer após o Writer. Ele revisa criticamente as specs, reclassifica confiança e levanta perguntas para validação humana.

---

## 🖼️ Visor — o ilustrador forense
**Comando:** `/encore-visor`

O ilustrador forense trabalha só com imagens. Recebe screenshots do sistema e reconstrói fielmente a interface: telas, formulários, fluxos de navegação. Não precisa que o sistema esteja rodando — só das fotos.

> Use o Visor quando tiver screenshots disponíveis. Ele documenta a UI sem precisar de acesso ao sistema.

---

## 🗄️ El Bodeguero — DBA experto
**Comando:** `/encoredatos`

Conoce cada rincón de la bodega: motor, esquema, reglas que viven en la base, volumen y riesgos, en cualquier familia
(relacional, documental, clave-valor, búsqueda, analítica, vectorial, grafos). Primero entiende la base actual (fase
`datos`) y después diseña la nueva con su migración y vuelta atrás (fase `datos-objetivo`). Nunca pide datos reales.

---

## 🎨 Design System — o estilista
**Comando:** `/encore-design-system`

O estilista cataloga o guarda-roupa: paleta de cores, tipografia, espaçamentos, tokens de design. As "regras de moda" que governam a aparência do sistema — o que pode e o que não pode ser combinado.

> Use o Design System quando houver arquivos CSS, temas ou screenshots de interface. Ele extrai os tokens visuais do projeto.

---

## 💰 EncoreLab Pricing: o consultor de preço
**Comando:** `/encore-pricing`

Um bom consultor de preço não começa pelo número. Antes, ele pergunta como você quer vender: por encomenda para um cliente, como licença, aluguel, assinatura ou numa loja de apps. Só depois de saber o modelo ele chama cada especialista: quem pesquisa o mercado, quem anota como você cobra, quem mede a obra, quem monta o orçamento e quem calcula quantos clientes pagam a conta. No fim, você nunca recebe um número só: recebe faixas, cenários e o que cada preço exige.

> Use o EncoreLab Pricing quando quiser saber quanto cobrar pelo software ou por uma feature, seja você iniciante ou experiente. Ele detecta onde você parou em `_pricing/` e conduz `Advisor → Profile → Product` (produto) ou `Size → Estimate` (serviço, por feature). O Research entra quando você prefere pesquisar em vez de informar.

**Os seis especialistas:**

| Agente | Analogia | Comando |
|---|---|---|
| **Advisor** | O consultor que pergunta como você quer vender antes de falar em número | `/encore-pricing-advisor` |
| **Research** | O pesquisador que vai ao mercado e volta com faixa, fonte e data | `/encore-pricing-research` |
| **Profile** | O contador que anota como você cobra, ou pesquisa por você | `/encore-pricing-profile` |
| **Size** | O engenheiro que mede a obra pela planta, não pelo tijolo | `/encore-pricing-size` |
| **Estimate** | O orçamentista que entrega três cenários, nunca um número só | `/encore-pricing-estimate` |
| **Product** | O planejador que diz quantos clientes pagam a conta em cada preço | `/encore-pricing-product` |

---

## 🎨 Impeccable: o diretor de arte do front-end
**Comando:** `/impeccable`

Um diretor de arte premiado não aceita o template que todo mundo usa. Ele olha a tela que você já tem, pergunta para quem ela existe e o que o visitante precisa conseguir fazer, e só então decide: deixar mais ousada, mais quieta, mais clara, mais rápida. Ele trabalha com 24 comandos de design (`critique`, `audit`, `polish`, `bolder`, `quieter`, `animate`, `typeset`, `layout`, `harden`, entre outros) e verifica o resultado olhando a tela renderizada, não só o código.

> Use o Impeccable quando a interface precisa de design de verdade: site, landing page, dashboard, formulário, componente ou tela nativa. Rode `/impeccable init` uma vez por projeto e depois `/impeccable <comando> <alvo>`. É o framework [Impeccable](https://github.com/pbakaus/impeccable) criado por Paul Bakaus ([site](https://impeccable.style)), entregue junto com o EncoreLab sob a licença Apache 2.0, com todos os créditos ao autor.

---

## Sequência recomendada

```
Projeto legado: /encorelab → descoberta e especificações
Projeto novo:   /encore-new → PRD e specs → /encore-forward
Migração:       /encorelab → /encore-migrate → /encore-forward
Precificar:     /encore-pricing → advisor → profile → product | size → estimate
Front-end:      /impeccable init → /impeccable <comando> <alvo>

Pipeline legado manual:
Scout → Archaeologist (N sessões) → Detective → Architect → Writer → Reviewer

Opcionais em qualquer fase:
Soul Extractor · Visor · Data Master · Design System · EncoreLab Docs
```
