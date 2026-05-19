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

4. **5 HITLs inviolável.** Mesmo em modo automático, 5 pontos exigem `AskUserQuestion` real (não pode auto-responder): briefing, aprovação do scorecard, curadoria item-a-item (TaskCreate), ênfase, aprovação final do agente.

5. **Confiança HIGH exige verifier externo.** Stage 6 só pode marcar `verifier_verdict: pass` quando `Agent({subagent_type: Explore})` ou `claude -p` subprocess independente valida o JSON. Sem verifier rodado, máximo é MÉDIA.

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
python3 $CLAUDE_PLUGIN_ROOT/scripts/fetch-external-skills.py \
  --search "<top keyword>" --json > /tmp/rh-github-<slug>.json
```

(Roda 1x por keyword principal; cache local em `references/external-skills-cache.json`.)

### 4.3 Registries comunitários (3 fontes)

```bash
python3 $CLAUDE_PLUGIN_ROOT/scripts/fetch-registries.py \
  --from-cache --search "<top keyword>" --json > /tmp/rh-registries-<slug>.json
```

### 4.4 MCPs (locais + curated catalog)

```bash
python3 $CLAUDE_PLUGIN_ROOT/scripts/fetch-mcps.py \
  --search "<keywords csv>" --json > /tmp/rh-mcps-<slug>.json
```

### 4.5 Aggregate via scorecard-filter

```bash
python3 $CLAUDE_PLUGIN_ROOT/scripts/scorecard-filter.py \
  --scorecard-items "<core_skills csv>" --top 20 --json \
  > .claude/rh-research/<slug>-<date>.discovery.json
```

### 4.6 Persistir

```json
{"stages": {"4": {"status": "complete", "discovery_path": "...", "candidates": {"local": <N>, "github": <N>, "registries": <N>, "mcps": <N>}}}, "current_stage": 5}
```

---

## Stage 5 — Curadoria via TaskCreate (HITL #3 — INVIOLÁVEL)

Marcar `stages.5.status = "in_progress"`.

**Por que TaskCreate granular** (v5.5.0 do matriz, aprendizado HELENA 2026-05-08): AskUserQuestion em batch colapsa decisão. TaskCreate item-a-item força o fundador a ver cada candidate individualmente.

### 5.1 Criar 1 task por candidate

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
cat > /tmp/rh-query-<slug>.txt <<EOF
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
  --query-file /tmp/rh-query-<slug>.txt \
  --output .claude/rh-research/<slug>-<date>.gaps.json
```

Se FAIL: regra 2 do `<INVIOLABLE>` aplica — aborte, não improvise.

### 6.3 Validar schema

```bash
python3 $CLAUDE_PLUGIN_ROOT/scripts/validate-stage.py research .claude/rh-research/<slug>-<date>.gaps.json
```

### 6.4 Verifier externo

Via `Agent({subagent_type: Explore})` OU `claude -p` subprocess (quando Agent indisponível):

```
Você é verifier INDEPENDENTE. Read-only audit do JSON contra schema. Checklist C1-C5 conforme schema/research.json. Output APENAS JSON via Write em .claude/rh-research/<slug>-<date>.verifier.json.
```

### 6.5 Persistir

```json
{"stages": {"6": {"status": "complete", "gaps_path": "...", "verifier_path": "...", "verifier_verdict": "pass"}}, "current_stage": 7}
```

---

## Stage 7 — Criação do agente (HITL #4 — ênfase + aprovação)

Marcar `stages.7.status = "in_progress"`.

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

### 7.3 Write em `.claude/agents/<slug>.md`

```
Write(file_path=".claude/agents/<slug>.md", content=<conteudo>)
```

**Hook PreToolUse valida** rh-state.json:
- Stage 3 complete + approved_at
- Stage 5 complete + (approved_count + skipped_count > 0)
- Stage 6 complete + verifier_verdict=pass

Se hook bloqueia: volte ao stage que falhou (mensagem do hook diz qual).

### 7.4 Persistir

```json
{"stages": {"7": {"status": "complete", "completed_at": "<now>"}}, "current_stage": 8}
```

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
