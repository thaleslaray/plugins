---
name: contratar
description: >
  Contrata novo agente pro projeto atual via pipeline de 8 stages com
  scorecard-first: briefing → inferência cruzando cargo + inventário local
  + .claude/agents/ + prompt → descoberta paralela de skills (locais,
  GitHub canonical, registries, MCPs) → curadoria item-a-item via
  TaskCreate → pesquisa externa apenas nos gaps via /pesquisa em
  subprocess isolado → verifier independente → criação em
  .claude/agents/{slug}.md com frontmatter completo. Hook PreToolUse
  bloqueia Write prematuro.

  TRIGGER when: aluno quer contratar agente COM pesquisa de mercado real
  + curadoria do inventário real de skills. "contrata um copywriter
  aproveitando minhas skills", "monta agente baseado em prática real e
  no que eu tenho instalado", "preciso de RH automatizado com
  inferência".

  DO NOT TRIGGER when: aluno quer agente RÁPIDO sem curadoria (use
  /agents nativo), quer EDITAR agente existente, ou tarefa pontual sem
  contratar agente.
user-invocable: true
argument-hint: "[cargo em kebab-case ou descrição livre]"
---

# /rh:contratar

<INVIOLABLE>

Esta skill é **self-enforcing**. Cinco regras mecânicas:

1. **State machine em disco.** Cada stage atualiza `.claude/rh-state.json`. Hook `PreToolUse` em `Write` bloqueia Write em `.claude/agents/*.md` se Stages 3-7 não estiverem complete + scorecard approved + curation resolved + verifier pass.

2. **Tool aninhada retornou instruções em vez de executar = ABORTE.** Se uma tool responde com seu próprio SKILL.md (sinal de carregamento sem execução autônoma), NÃO substitua por chamadas próprias. Aborte o stage, marque `status: aborted` com `abort_reason`, avise o fundador.

3. **Blocos `<LITERAL_DO_NOT_ADAPT>` são verbatim.** Opções de AskUserQuestion marcadas são copiadas literalmente. Adaptar = violação.

4. **7 HITLs inviolável** (v0.4.0). Mesmo em modo automático: briefing (3 perguntas), aprovação do scorecard, **aprovação da recomendação curada (Stage 5.0, NÃO item-a-item — apresenta tabela com scores e fundador aprova bloco)**, ênfase do agente, **escopo do agente (global vs projeto)**, slash-command alias, aprovação final.

5. **Confiança HIGH exige verifier externo.** Stage 6 só pode marcar `verifier_verdict: pass` quando verifier independente valida o JSON. **Ordem obrigatória:** `Agent({subagent_type: Explore})` primeiro (subscription, custo zero). `claude -p` apenas como fallback quando Agent falha 2x (consome API). Sem verifier rodado, máximo é MÉDIA.

</INVIOLABLE>

Contrata um agente pro projeto atual via pipeline scorecard-first portado do `/matriz:contratar` 5.5.0 e adaptado pro contexto de projeto-qualquer (sem brand/, sem company.md, sem employees.json).

**Audiência:** aluno da imersão Operação AutonomIA T1+ que quer escalar contratação com curadoria do inventário real de skills, não suposições do LLM.

**Pré-requisito hard:** skill `/pesquisa` instalada (para o Stage 6 — pesquisa externa de gaps).

**Resultado:** 1 arquivo `.claude/agents/{slug}.md` + `.claude/rh-state.json` com trilha auditável de 8 stages + `.claude/rh-research/{slug}-{date}.json` (research) + `.claude/rh-research/{slug}-{date}.verifier.json` (verifier report).

## Artefatos em disco

| Arquivo | Quando | Quem escreve |
|---|---|---|
| `.claude/rh-state.json` | Stage 1 | LLM (atualiza a cada transição) |
| `.claude/rh-research/{slug}-{date}.scorecard.json` | Stage 3 | scorecard-inference.py + LLM |
| `.claude/rh-research/{slug}-{date}.discovery.json` | Stage 4 | fetch-* + scorecard-filter |
| `.claude/rh-research/{slug}-{date}.curation.json` | Stage 5 | TaskCreate granular → LLM consolida |
| `.claude/rh-research/{slug}-{date}.gaps.json` | Stage 6 | wrapper run-pesquisa.sh + verifier |
| `.claude/rh-research/{slug}-{date}.verifier.json` | Stage 6 | claude -p subprocess INDEPENDENTE |
| `.claude/agents/{slug}.md` | Stage 7 | LLM — hook bloqueia se rh-state.json incompleto |
| `.claude/rh-violations.log` | Sempre que hook bloqueia | Hook (telemetria) |

## Fluxo — 8 stages

```
1. Pré-flight (detect /pesquisa, slug, init state machine)
2. Briefing (3 AskUserQuestion LITERAIS) — HITL #1
3. Scorecard (inference + LLM completa slots + aprovação) — HITL #2
4. Discovery paralela (local + github + registries + mcps)
5. Curadoria item-a-item via TaskCreate — HITL #3
6. Gaps research (wrapper isolado /pesquisa + verifier externo)
7. Criação do agente (Write em .claude/agents/ — hook protege) — HITL #4 (ênfase)
8. Squad workflow (opcional, se agent_count >= 3)
```

## Documentos de referência (carregados sob demanda)

- `references/scorecard-format.md` — formato do scorecard final + mapeamento pro frontmatter
- `references/claudemd-merge.md` — marcadores HTML e lógica de merge do Stage 8

---

## Stage 1 — Pré-flight

### 1.1 Detectar `/pesquisa`

```bash
if [ -f "$HOME/.claude/skills/pesquisa/SKILL.md" ]; then echo "FOUND_USER"
elif [ -n "$(find "$HOME/.claude/plugins" -path '*/pesquisa/SKILL.md' -type f 2>/dev/null | head -1)" ]; then echo "FOUND_PLUGIN"
else echo "NOT_FOUND"; fi
```

Se `NOT_FOUND`: abortar com erro educativo apontando pra F1 B5 da imersão.

### 1.2 Validar argumento

Vazio → AskUserQuestion "qual cargo?". Kebab-case → usar direto. Descrição livre → normalizar e confirmar. Acentos → remover e confirmar.

### 1.3 Validar slug único

```bash
[ -f ".claude/agents/${slug}.md" ] && echo "EXISTS" || echo "FREE"
```

EXISTS → AskUserQuestion (Sobrescrever / Sufixo v2 / Cancelar). Cancelar = abort imediato.

### 1.4 Inicializar state machine

```bash
mkdir -p .claude/agents .claude/rh-research
```

Escrever `.claude/rh-state.json`:

```json
{
  "version": "0.3.0",
  "slug": "<slug>",
  "started_at": "<ISO8601>",
  "current_stage": 1,
  "stages": {
    "1": {"status": "complete"},
    "2": {"status": "pending"},
    "3": {"status": "pending"},
    "4": {"status": "pending"},
    "5": {"status": "pending"},
    "6": {"status": "pending"},
    "7": {"status": "pending"},
    "8": {"status": "pending"}
  }
}
```

Validar via `python3 $CLAUDE_PLUGIN_ROOT/scripts/validate-stage.py state .claude/rh-state.json`.

---

## Stage 2 — Briefing (HITL #1)

Marcar `stages.2.status = "in_progress"`.

### 2.1 Pergunta 1 — Contexto operacional

<LITERAL_DO_NOT_ADAPT>
```yaml
question: "Em que contexto esse {cargo} vai operar?"
header: "Contexto"
multiSelect: false
options:
  - label: "Infoproduto / curso / mentoria"
    description: "Negócio digital de educação/conteúdo pago. Hotmart, Kiwify, lançamentos."
  - label: "Ecommerce / produto físico"
    description: "Loja online, marketplace, Shopify, dropshipping."
  - label: "Serviço B2B / agência / consultoria"
    description: "Vende serviço pra outra empresa. Ticket alto, ciclo longo."
  - label: "Serviço B2C local"
    description: "Advocacia, contabilidade, saúde, fitness — pessoa atendendo pessoa."
```
</LITERAL_DO_NOT_ADAPT>

### 2.2 Pergunta 2 — Tipo de output

<LITERAL_DO_NOT_ADAPT>
```yaml
question: "Que tipo de output você espera que esse agente produza?"
header: "Output"
multiSelect: false
options:
  - label: "Texto longo (página, parecer, plano)"
    description: "Documento completo, 500-3000 palavras, estruturado em seções."
  - label: "Lista de itens / bullets"
    description: "Recomendações, anti-patterns, lista de tarefas — formato escaneável."
  - label: "Dados estruturados (JSON/YAML/tabela)"
    description: "Output programático, pra ser consumido por outro agente ou script."
  - label: "Análise / diagnóstico"
    description: "Avaliação qualitativa com prós, contras, recomendação."
```
</LITERAL_DO_NOT_ADAPT>

### 2.3 Pergunta 3 — Referência

<LITERAL_DO_NOT_ADAPT>
```yaml
question: "Tem alguém que você admira fazendo esse cargo? (opcional)"
header: "Referência"
multiSelect: false
options:
  - label: "Não tenho referência específica"
    description: "Plugin pesquisa o estado da arte sem âncora."
  - label: "Sim, vou descrever"
    description: "Pode citar nome de pessoa, empresa, framework, escola — texto livre."
```
</LITERAL_DO_NOT_ADAPT>

### 2.4 Persistir

```json
{"stages": {"2": {"status": "complete", "briefing": {"contexto_operacional": "...", "tipo_output": "...", "referencia": "...", "options_signature": "LITERAL_v1"}}}, "current_stage": 3}
```

---

## Stage 3 — Scorecard Inference (HITL #2)

Marcar `stages.3.status = "in_progress"`.

### 3.1 Rodar script mecânico

```bash
python3 $CLAUDE_PLUGIN_ROOT/scripts/scorecard-inference.py \
  --cargo "<slug>" \
  --prompt "<briefing consolidado dos 3 stages anteriores>" \
  --project-root "$(pwd)" \
  > .claude/rh-research/<slug>-<date>.scorecard-draft.json
```

O script extrai mecanicamente:
- `team_state_mechanical`: agentes em `.claude/agents/` (descriptions + skills declaradas)
- `local_skills_inventory`: skills em `~/.claude/skills/` + plugin caches
- `prompt_analysis_mechanical`: keywords/priorities/constraints

E deixa slots `[INFER_LLM]` em: `core_skills`, `candidate_local_skills`, `external_search_keywords`, `gaps_vs_team`, `confidence`.

### 3.2 LLM completa slots semânticos

Ler o draft + domain knowledge do cargo + briefing. Preencher cada slot conforme `*_instructions`:

- `core_skills`: 5-8 skills universais do cargo com verbos de ação
- `candidate_local_skills`: do `local_skills_inventory.with_descriptions`, identificar candidatas que cobrem ≥1 core_skill. **NÃO inventar** — só citar skills que estão no inventory.
- `external_search_keywords`: 5-10 keywords (EN + PT-BR) pra alimentar fetch-* no Stage 4
- `gaps_vs_team`: classificar cada core_skill como "já coberto" / "parcial" / "gap" comparando com agents existentes
- `confidence`: HIGH/MEDIUM/LOW

Salvar resultado completo em `.claude/rh-research/<slug>-<date>.scorecard.json` (com slots preenchidos).

### 3.3 Apresentar pro fundador (HITL #2 — INVIOLÁVEL)

Render do scorecard inferido + apresentar via `AskUserQuestion`:

<LITERAL_DO_NOT_ADAPT>
```yaml
question: "Aprova esse scorecard inferido?"
header: "Aprovação scorecard"
multiSelect: false
options:
  - label: "Aprovar e seguir pra discovery"
    description: "Stage 4 dispara as 4 buscas paralelas com as keywords inferidas."
  - label: "Ajustar item específico"
    description: "Você diz qual core skill / keyword / gap mudar. LLM atualiza e reapresenta."
  - label: "Refazer scorecard"
    description: "Volta ao 3.1 com novo prompt ou contexto."
  - label: "Cancelar"
    description: "Aborta contratação."
```
</LITERAL_DO_NOT_ADAPT>

### 3.4 Persistir

```json
{"stages": {"3": {"status": "complete", "scorecard_path": ".claude/rh-research/<slug>-<date>.scorecard.json", "core_skills_count": <N>, "confidence": "HIGH|MEDIUM|LOW", "approved_at": "<now>"}}, "current_stage": 4}
```

---

## Stage 4 — Discovery paralela

Marcar `stages.4.status = "in_progress"`.

Disparar **4 buscas em paralelo** com as keywords aprovadas no Stage 3:

### 4.1 Local skills (já feito no Stage 3)

`local_skills_inventory` do scorecard já tem todas as skills locais. Pra Stage 4, filtrar essa lista pelas keywords aprovadas + ranquear por correspondência ao `core_skills`.

### 4.2 GitHub canonical (7 repos)

```bash
# Matcher é LITERAL — query composta ("launch copywriting") frequentemente
# retorna vazio. Rodar 1 chamada por keyword individual.
for kw in copywriting launch landing email direct-response; do
  python3 $CLAUDE_PLUGIN_ROOT/scripts/fetch-external-skills.py \
    --search "$kw" --json >> /tmp/rh-github-<slug>.ndjson
done
```

Cache local em `references/external-skills-cache.json` (285 skills em 7 repos canônicos).

**Anti-pattern:** rodar uma só vez com keyword composta e declarar "sem resultados".

### 4.3 Registries comunitários (3 fontes)

```bash
python3 $CLAUDE_PLUGIN_ROOT/scripts/fetch-registries.py \
  --from-cache --search "<top keyword>" --json > /tmp/rh-registries-<slug>.json
```

### 4.4 skills.sh (API com install counts — OBRIGATÓRIO)

```bash
python3 $CLAUDE_PLUGIN_ROOT/scripts/fetch-skillssh.py \
  --keywords "<keywords csv>" --min-installs 100 --json \
  > /tmp/rh-skillssh-<slug>.json
```

Fonte com install counts reais (não só stars). Endpoint estável `https://www.skills.sh/api/search?q=KEYWORD`. Cobre repos NÃO indexados no cache canônico. **Sempre rodar** — install counts são input crítico pro scoring do Stage 5.0.

### 4.6 MCPs (locais + curated catalog)

```bash
python3 $CLAUDE_PLUGIN_ROOT/scripts/fetch-mcps.py \
  --search "<keywords csv>" --json > /tmp/rh-mcps-<slug>.json
```

### 4.7 Aggregate via scorecard-filter

```bash
python3 $CLAUDE_PLUGIN_ROOT/scripts/scorecard-filter.py \
  --scorecard-items "<core_skills csv>" --top 20 --json \
  > .claude/rh-research/<slug>-<date>.discovery.json
```

### 4.8 Persistir

```json
{"stages": {"4": {"status": "complete", "discovery_path": "...", "candidates": {"local": <N>, "github": <N>, "registries": <N>, "skillssh": <N>, "mcps": <N>}}}, "current_stage": 5}
```

---

## Stage 5 — Curadoria via TaskCreate (HITL #3 — INVIOLÁVEL)

Marcar `stages.5.status = "in_progress"`.

**v0.4.0 atualizou o modelo:** TaskCreate item-a-item gerava decision fatigue quando havia 30+ candidatos. Sem pre-análise, o fundador não tem como julgar `mechanism-builder` vs `dan-kennedy-copy` sem ler ambos os SKILL.md. A v0.4.0 adiciona **Stage 5.0 — score + recomendação** ANTES do TaskCreate. Tasks ficam como tooling de execução, não substituto pra análise.

### 5.0 Pre-curação — score + bucket + recomendação (HITL #3 — OBRIGATÓRIO)

Carregar sob demanda: `references/scoring-rubric.md`.

Pipeline:

1. **Fetch SKILL.md de todos os candidates em paralelo** (locais via `cp`, externas via `gh api repos/.../contents/.../SKILL.md` com timeout 20s). Salvar em `/tmp/rh-scoring/md/{id}.md`.

2. **Aplicar rubrica** (cov 40% + qual 35% + sp 25%) → score 0–100 por candidato. Detalhes em `references/scoring-rubric.md`. Persistir em `/tmp/rh-scoring/scores.json`.

3. **Bucket:** 🟢 ESSENCIAL (≥65) / 🟡 RECOMENDO (45–64) / 🟠 PULAR-overlap (25–44) / 🔴 PULAR-fraca (<25).

4. **Editorial overrides** (selo Anthropic, gap único, autor canônico) — registrar em curation.json com campo `override`.

5. **Resolver overlaps:** quando 2+ skills cobrem o mesmo core_skill com score ≥ 45, manter a maior; marcar perdedoras como `PULAR (overlap com X, score Y)`.

6. **Apresentar tabela markdown** agrupada por bucket + recomendação final ("aprovar essas N skills") via AskUserQuestion ÚNICA:

<LITERAL_DO_NOT_ADAPT>
```yaml
question: "Aprova essa recomendação de {N} skills?"
header: "Aprovação curadoria"
multiSelect: false
options:
  - label: "Aprovar lista como está"
    description: "Sigo com as {N} skills recomendadas. Skip tudo abaixo do threshold."
  - label: "Ajustar — incluir/tirar itens"
    description: "Você diz o que adicionar do bucket PULAR ou tirar do RECOMENDO."
  - label: "Refazer análise"
    description: "Volta ao Stage 4 — discovery insuficiente."
  - label: "Cancelar"
    description: "Aborta contratação."
```
</LITERAL_DO_NOT_ADAPT>

Se aprovado: pular pra 5.4 (persistir). TaskCreate granular vira batch de `[completed]` pras aprovadas + `[deleted]` pras puladas. Sem item-a-item.

Se "ajustar": apresentar perguntas pontuais por skill divergente (até 5). Re-apresentar tabela ajustada.

**Anti-pattern (regra mecânica):** apresentar lista crua de candidatos via TaskCreate SEM aplicar a rubrica antes. Foi o problema da v0.3.x — fundador recebia 38 tasks sem score e não conseguia julgar.

### 5.1 TaskCreate granular (apenas se HITL #3 for "ajustar")

Quando o fundador escolhe ajustar, criar `TaskCreate` apenas pras candidatas em disputa (até 10 tasks), não pra todas.

Para cada candidate (locais + externas + MCPs do Stage 4), criar `TaskCreate`:

```
TaskCreate({
  subject: "[SKILL-LOCAL] landing-page-copywriter — coverage 67% — Tier alto",
  description: "Skill em ~/.claude/skills/landing-page-copywriter. Cobre 'página de vendas' e 'long-form copy' do scorecard. Aprovar adiciona ao frontmatter skills: do agente."
})
```

Prefixos obrigatórios (no `subject`):
- `[SKILL-LOCAL]` — adicionar ao frontmatter `skills:` do agente
- `[SKILL-EXTERNAL]` — clonar pra `~/.claude/skills/` + adicionar
- `[MCP-EXISTING]` — adicionar ao `tools:` do agente
- `[MCP-NEW]` — editar `~/.claude/.mcp.json` (confirmação dupla)
- `[REFERENCE]` — salvar em `references/` do agente (futuro)

### 5.2 Apresentar resumo (uma mensagem)

```
🎯 Criei {N} tasks de curadoria. Quebradas por categoria:

  Skills locais:   {n_local}
  Skills externas: {n_external}
  MCPs novos:      {n_mcp_new}
  MCPs existentes: {n_mcp_existing}

Vai item-a-item. Pra cada uma:
  • "aprova"  → eu adiciono ao agente
  • "skip"    → marco como dispensado
  • "adia"    → registro como sugestão pra depois

Batch atalhos:
  • "aprova tudo de local"
  • "skipa tudo de mcp novo"

Quando todas resolvidas, sigo pro Stage 6.
```

### 5.3 Regra de avanço

NÃO avançar pro Stage 6 enquanto houver task `pending` da categoria SCORE-2 (`subject` começando com `[SKILL-` ou `[MCP-`).

Cada task resolvida vira:
- `completed` + ação técnica (adicionar ao frontmatter, clonar repo, etc)
- `deleted` (status `cancelled` não suportado direto — usar deleted com nota)

### 5.4 Persistir resultado

Ao fim, escrever `.claude/rh-research/<slug>-<date>.curation.json`:

```json
{
  "approved_skills_local": ["..."],
  "approved_skills_external": ["..."],
  "approved_mcps_existing": ["..."],
  "approved_mcps_new": ["..."],
  "skipped": ["..."]
}
```

E rh-state.json:

```json
{"stages": {"5": {"status": "complete", "curation_path": "...", "approved_count": <N>, "skipped_count": <N>}}, "current_stage": 6}
```

---

## Stage 6 — Gaps research (wrapper isolado + verifier)

Marcar `stages.6.status = "in_progress"`.

Apenas itens classificados como `gap` no scorecard alimentam pesquisa externa. Itens cobertos por skills aprovadas no Stage 5 NÃO são repesquisados.

### 6.1 Montar query de gaps

```bash
GAPS=$(jq -r '.gaps[] | select(.status=="gap") | .name' .claude/rh-research/<slug>-<date>.scorecard.json | tr '\n' ',')
cat > .claude/rh-research/<slug>.query.txt <<EOF
Pesquisa profunda sobre os seguintes gaps do scorecard de "{cargo}" no contexto "{contexto_operacional}", em 2025-2026:

GAPS: $GAPS

Retorne JSON conforme schema/gaps-research.json com: para_cada_gap (>=2 fontes Tier A/B, evidência prática, frameworks aplicáveis, anti-patterns específicos).

Idioma: bilingue (EN + PT-BR). Citar fontes verificáveis.
EOF
```

### 6.2 Wrapper isolado

```bash
$CLAUDE_PLUGIN_ROOT/scripts/run-pesquisa.sh \
  --slug "<slug>" \
  --query-file .claude/rh-research/<slug>.query.txt \
  --output .claude/rh-research/<slug>-<date>.gaps.json
```

Se FAIL: regra 2 do `<INVIOLABLE>` aplica — aborte, não improvise.

### 6.3 Validar schema

```bash
python3 $CLAUDE_PLUGIN_ROOT/scripts/validate-stage.py research .claude/rh-research/<slug>-<date>.gaps.json
```

### 6.4 Verifier externo — PREFER Agent(Explore), fallback APENAS se falhar

Ordem **obrigatória** (regra v0.4.0):

1. **Primeira tentativa:** `Agent({subagent_type: "Explore"})` — usa a MESMA subscription/quota da sessão atual. Custo zero adicional.
2. **Fallback APENAS se Agent retorna "Prompt is too long" OU falha 2x:** `claude -p` subprocess. Este consome API (cobra por token) se `ANTHROPIC_API_KEY` está set.

Anti-pattern: pular pro `claude -p` direto em sessão com subscription — queima dinheiro sem necessidade.

Prompt minimal pro Agent(Explore) — manter curto pra evitar "Prompt is too long":

```
Verifier independente, read-only. Leia os 3 JSON em /tmp/.../rh-research/ (scorecard, curation, gaps). Valide cobertura, gaps reais, mitigations, escopo, ornamentos. Escreva verifier.json no mesmo path. Seja crítico.
```

### 6.5 Persistir

```json
{"stages": {"6": {"status": "complete", "gaps_path": "...", "verifier_path": "...", "verifier_verdict": "pass"}}, "current_stage": 7}
```

---

## Stage 7 — Criação do agente (HITL #4 ênfase + #5 escopo + #6 alias)

Marcar `stages.7.status = "in_progress"`.

### 7.0 Pergunta de escopo (HITL #5 — INVIOLÁVEL)

Onde o agente vai morar — global (reutilizável em todos projetos) ou projeto (sob medida pra esta pasta). Decisão afeta também onde o slash-command alias (7.4) é escrito.

Regra geral (apresentar ao fundador se indeciso):
- **Skills → default global** (conhecimento é reutilizável)
- **Agentes → default projeto** (identidade é contextual)
- Exceções: agentes utilitários sem opinião de negócio (code-reviewer, commit-writer) → global

<LITERAL_DO_NOT_ADAPT>
```yaml
question: "Onde o agente {slug} deve ficar instalado?"
header: "Escopo do agente"
multiSelect: false
options:
  - label: "Projeto (.claude/agents/ daqui)"
    description: "Só visível neste projeto. Padrão recomendado pra agentes específicos do negócio/cliente."
  - label: "Global (~/.claude/agents/)"
    description: "Visível em todos seus projetos. Use só se o agente é genérico/reutilizável sem contexto de projeto."
```
</LITERAL_DO_NOT_ADAPT>

Persistir em `state.decisions.agent_scope`. Stage 7.3 e 7.4 leem desse campo.

### 7.1 Pergunta de ênfase (HITL #4 — INVIOLÁVEL)

<LITERAL_DO_NOT_ADAPT>
```yaml
question: "Tem algo que esse cargo deve priorizar ACIMA DE TUDO? Vira regra inviolável no SKILL.md final."
header: "Ênfase"
multiSelect: false
options:
  - label: "Não, equilibrado"
    description: "Sem regra inviolável extra. Agente segue scorecard padrão."
  - label: "Sim, vou descrever"
    description: "Você digita uma frase curta. Vai pro topo do agente como 'REGRA INVIOLÁVEL #1'."
```
</LITERAL_DO_NOT_ADAPT>

### 7.2 Montar conteúdo do `.md`

Aplicar `references/scorecard-format.md §2`. Skills do frontmatter vêm de `curation.approved_skills_local` (NÃO da pesquisa). MCPs viram entradas em `tools:`.

### 7.3 Write do agente

Path baseado em `state.decisions.agent_scope` (do 7.0):
- `agent_scope = "projeto"` → `.claude/agents/<slug>.md`
- `agent_scope = "global"` → `~/.claude/agents/<slug>.md`

```
Write(file_path="<path resolvido>", content=<conteudo>)
```

**Hook PreToolUse valida** rh-state.json:
- Stage 3 complete + approved_at
- Stage 5 complete + (approved_count + skipped_count > 0)
- Stage 6 complete + verifier_verdict=pass

Se hook bloqueia: volte ao stage que falhou (mensagem do hook diz qual).

**Cuidado com state updates:** ao re-escrever rh-state.json em qualquer stage, preservar campos críticos (`approved_at` do Stage 3, `verifier_verdict` do Stage 6). Hook valida esses campos. Bug recorrente: reescrever state.json sem ler antes perde campos e bloqueia o pipeline.

### 7.4 Slash-command alias (HITL #6 — INVIOLÁVEL)

Agente sem alias é agente que ninguém invoca. Toda contratação termina criando um `/{shortname} <briefing>` que dispara o subagent direto.

<LITERAL_DO_NOT_ADAPT>
```yaml
question: "Qual nome de slash-command pro atalho do agente {slug}?"
header: "Atalho"
multiSelect: false
options:
  - label: "/{primeira-palavra-do-slug}"
    description: "Curto. Risco de colisão se você contratar variações depois."
  - label: "/{slug-inteiro}"
    description: "Sem colisão. Mais longo de digitar."
  - label: "/{abreviação custom}"
    description: "Você digita o nome (texto livre)."
  - label: "Pular — sem atalho"
    description: "Agente acessível só via Task explícito ou linguagem natural."
```
</LITERAL_DO_NOT_ADAPT>

Antes do Write, validar colisão:

```bash
SHORTNAME="<resposta>"
TARGET_DIR="$([ "$AGENT_SCOPE" = "global" ] && echo "$HOME/.claude/commands" || echo "./.claude/commands")"
[ -f "$TARGET_DIR/$SHORTNAME.md" ] && echo "COLLISION" || echo "FREE"
```

Se COLLISION → reapresentar com aviso. Se FREE → escrever:

```markdown
---
description: Atalho pro subagent {slug}. Briefing via $ARGUMENTS.
argument-hint: "<briefing do lançamento>"
---

Dispatch o subagent `{slug}` com o briefing:

Task({subagent_type: "{slug}", prompt: "$ARGUMENTS"})
```

Escopo do `commands/` casa com `agent_scope` (mesmo path semântico que o agente).

### 7.5 Persistir

```json
{"stages": {"7": {"status": "complete", "agent_path": "...", "alias_path": "...", "shortname": "/{shortname}", "completed_at": "<now>"}}, "current_stage": 8}
```

### 7.6 Aviso de reload (OBRIGATÓRIO)

O `Task` tool monta a lista de subagents UMA vez no início da sessão — não re-escaneia `~/.claude/agents/` nem `.claude/agents/` durante a sessão. Logo, o agente recém-criado **não é invocável até reload**, mesmo com o arquivo no disco. (O `Skill` tool revalida dinâmico, então o slash-command alias aparece na hora — mas o Task por trás dele falha com "Agent type não encontrado".)

Toda contratação DEVE terminar com este aviso ao fundador (verbatim, adaptando o shortname):

```
✅ Agente criado. Pra ele ficar invocável, recarregue os plugins:

   /reload-plugins      (ou reinicie a sessão / Cmd+R)

Depois: /{shortname} <briefing>   — ou Task({subagent_type: "{slug}", ...})

Sem reload, o Task não enxerga o agente novo (lista de subagents é montada no início da sessão).
```

Não pular esse aviso — sem ele o fundador acha que a contratação falhou quando o primeiro `/{shortname}` der "Agent type not found".

---

## Stage 8 — Squad workflow (opcional)

Mantém-se igual à v0.2.0. Conta agentes via `grep -l "^name:" .claude/agents/*.md`. Se ≥ 3, oferecer registrar workflow no CLAUDE.md via `references/claudemd-merge.md`.

---

## Telemetria

`.claude/rh-violations.log` registra cada Write bloqueado pelo hook. Não deletar — evidência pra v0.4.0 endurecer mais.

## Comparação v0.2.0 → v0.3.0

| | v0.2.0 | v0.3.0 |
|---|---|---|
| Stages | 6 | 8 |
| Skills do frontmatter | LLM da `/pesquisa` chuta | **Curadoria do inventário real via TaskCreate** |
| Descoberta de skills externas | ❌ | ✅ (GitHub canonical + 3 registries) |
| MCPs | ❌ | ✅ (locais + curated catalog) |
| Pesquisa externa | scorecard inteiro | **Apenas gaps não cobertos** |
| HITLs invioláveis | 2 | 5 |
| Scripts Python | 2 (validate, wrapper) | **6** (inference, 3 fetchers, filter, validate, wrapper) |
