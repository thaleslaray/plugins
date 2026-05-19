# Changelog

Formato [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/), versionamento [SemVer](https://semver.org/lang/pt-BR/).

## [Unreleased]

## [0.3.0] - 2026-05-19

### Added
- **Pipeline scorecard-first portado do `/matriz:contratar` 5.5.0**, adaptado pra projeto qualquer (sem brand/, sem company.md, sem employees.json).
- **8 stages** (era 6): Pré-flight → Briefing → **Scorecard** (NOVO) → **Discovery paralela** (NOVO) → **Curadoria via TaskCreate** (NOVO) → Gaps research → Criação → Squad workflow.
- **`scripts/scorecard-inference.py`** (adaptado): cruza cargo + `.claude/agents/*.md` (team state) + `~/.claude/skills/` + plugin caches (inventário local de skills) + prompt do fundador. Gera draft com slots `[INFER_LLM]` pro LLM completar.
- **`scripts/fetch-external-skills.py`** (copiado direto): scan dos 7 repos GitHub canônicos (~285 skills indexadas, cache `external-skills-cache.json` com 2.177 linhas).
- **`scripts/fetch-registries.py`** (copiado direto): scan de 3 registries comunitários (aiskillstore, agentskill, aiagentsdirectory), cache `registries-cache.json`.
- **`scripts/fetch-mcps.py`** (copiado direto): MCPs locais (`~/.claude/.mcp.json`) + curated catalog externo.
- **`scripts/scorecard-filter.py`** (copiado direto): combina caches + filtra por items do scorecard + ranqueia.
- **Stage 5 (Curadoria via TaskCreate granular)** — adaptação do SCORE-2 do matriz v5.5.0. 1 task por candidate (`[SKILL-LOCAL]`, `[SKILL-EXTERNAL]`, `[MCP-EXISTING]`, `[MCP-NEW]`). Fundador resolve item-a-item. Atalhos batch (`"aprova tudo de local"`). Aprendizado HELENA 2026-05-08 documentado.
- **5 HITLs invioláveis** (era 2): briefing + aprovação do scorecard + curadoria item-a-item + ênfase + aprovação final.
- **Pesquisa externa apenas nos gaps** (Stage 6), não no scorecard inteiro. Itens cobertos por skills do Stage 5 não viram dupla-pesquisa.
- **Hook expandido** pra checar Stages 3 (scorecard approved_at), 5 (curation complete), 6 (verifier_verdict=pass). Mensagem de violação inclui "Próximo passo" específico do stage.

### Changed
- **Schema `state.json`**: 8 stages (era 6), campos novos por stage.
- **Validador `validate-stage.py`**: aceita versions 0.2.0 e 0.3.0, ranges de current_stage adaptáveis.
- **SKILL.md**: reescrita completa refletindo o novo fluxo (~280 linhas). Mantém `<INVIOLABLE>` (5 regras agora) + `<LITERAL_DO_NOT_ADAPT>` (5 blocos).

### Why
Dogfood 2026-05-19 com `copywriter-de-lancamento` (após v0.2.0): LLM da `/pesquisa` chutou skills genéricas (`/pesquisa`, `/etl-audio`, `/etl-ocr`) sem inspecionar o inventário real do fundador. Skills mais alinhadas ao cargo (`copywriting`, `direct-response-copy`, `landing-page-copywriter`, `marketing-psychology`) — todas instaladas localmente — não foram mencionadas.

Esse é exatamente o problema que o `/matriz:contratar` 5.5.0 já resolveu desde v3.21.0 (abril/2026) com scorecard-inference + descoberta paralela + curadoria granular via TaskCreate. A v0.3.0 do `rh` traz paridade total adaptada pro escopo "projeto qualquer".

## [0.2.0] - 2026-05-19

### Added
- **State machine em disco** (`.claude/rh-state.json`) atualizada a cada stage. Schema em `skills/contratar/schema/state.json`.
- **JSON schema rígido** pra output do Stage 3 (`skills/contratar/schema/research.json`) — substitui markdown livre.
- **Hook `PreToolUse`** em `hooks/block-premature-agent-write.py` que bloqueia `Write` em `.claude/agents/*.md` quando Stages 3 ou 4 não estão `complete` + `verifier_verdict: pass` + `approved_at`. Registrado no `plugin.json`.
- **Wrapper isolado pra `/pesquisa`** (`scripts/run-pesquisa.sh`) — executa `/pesquisa` em subprocess via `claude -p`, anexa diretiva inviolável de output, retorna apenas path do JSON. Substitui `Skill(pesquisa)` aninhado.
- **Verifier externo obrigatório entre Stage 3 e 4** via `Agent({subagent_type: Explore})` produzindo `.claude/rh-research/{slug}-{date}.verifier.json`.
- **Validador programático** (`scripts/validate-stage.py`) pra `rh-state.json` e `research.json`. Inclui anti-CRAAP-inflation (rejeita evidência < 20 chars).
- **Telemetria de violação** (`.claude/rh-violations.log`) — toda tentativa de Write bloqueado é registrada com timestamp + razão + state dump.
- **Bloco `<INVIOLABLE>`** no topo do `SKILL.md` com 4 regras mecânicas (state machine, abort-don't-improvise, LITERAL_DO_NOT_ADAPT, verifier obrigatório).
- **Blocos `<LITERAL_DO_NOT_ADAPT>`** inline no SKILL.md pras 5 AskUserQuestion críticas — opções copiadas verbatim, não adaptadas ao cargo.

### Changed
- `references/prompt-pesquisa.md` reduzido: §1 (briefing) e §2 (cargo não-canônico) movidos pro corpo do `SKILL.md` em blocos LITERAL. Mantém só query template, validação automatizada e mapeamento.
- Frontmatter de `plugin.json` agora declara `hooks.PreToolUse[Write]`.

### Why
Dogfood em 2026-05-19 (caso `copywriter-de-lancamento`) revelou que o LLM:
1. Customizava opções de `AskUserQuestion` "pra ficar útil" em vez de copiar verbatim
2. Substituía `Skill(pesquisa)` por `perplexity_search` direto quando a tool aninhada retornava instruções em vez de executar — exatamente o anti-pattern "executar internamente" da `/pesquisa` v3.1
3. Reportava confiança ALTA sem rodar verifier independente, com CRAAP inflado

A v0.1.0 era markdown descritivo — "pedia obediência". A v0.2.0 torna desvio **mecanicamente impossível** via hook PreToolUse + state machine + verifier externo.

## [0.1.0] - 2026-05-19

### Added
- Skill `/rh:contratar [cargo]` — fluxo de 6 stages (pré-flight, briefing, pesquisa, scorecard, criação, squad workflow opcional).
- Pesquisa de mercado via `/pesquisa -f` bilingue EN+PT-BR.
- Scorecard estruturado no formato USE QUANDO / NÃO USE QUANDO / ENTRA COM / SAI COM / FERRAMENTAS.
- Detecção automática de squad emergente (3+ agentes) + offer de registro no `CLAUDE.md` via marcadores HTML.
- Pré-flight check de `/pesquisa` instalado com erro educativo.
