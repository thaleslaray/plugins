# Changelog

Formato [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/), versionamento [SemVer](https://semver.org/lang/pt-BR/).

## [Unreleased]

## [0.4.2] - 2026-12-23

### Security
- **`run-pesquisa.sh` não pula mais as permissões.** O `claude -p` da pesquisa lê páginas da web e rodava com `--dangerously-skip-permissions`. Agora recebe só busca, leitura de páginas, skills e subagente; comandos, leitura e escrita de arquivo ficam fora. Quem grava o JSON é o wrapper. Liberados por MCP: `perplexity` e o `scrape`/`map` do `firecrawl`, com esses nomes; com outros nomes, a pesquisa usa só a busca do próprio Claude.
- **Log e arquivo de consulta** saem de nomes previsíveis em `/tmp`.
- **Caminho de saída** não vira mais código Python.

## [0.4.1] - 2026-05-19

### Added
- **Stage 7.6 — Aviso de reload (obrigatório)**: toda contratação termina avisando o fundador pra rodar `/reload-plugins` (ou reiniciar a sessão) antes de invocar o agente. O `Task` tool monta a lista de subagents no início da sessão e não re-escaneia durante; sem reload, `/{shortname}` falha com "Agent type not found" mesmo com o arquivo no disco.

### Why
Dogfood 2026-05-19 (teste real do agente `copywriter` recém-criado): o slash-command `/lancamento` apareceu imediatamente (Skill tool revalida dinâmico), mas o `Task({subagent_type: "copywriter"})` por trás dele falhou com "Agent type 'copywriter' not found" — a lista de subagents do Task estava congelada do início da sessão. Após `/reload-plugins` (44 agents recarregados), funcionou end-to-end. Sem o aviso, o fundador interpreta como falha da contratação.

## [0.4.0] - 2026-05-19

### Added
- **`scripts/fetch-skillssh.py`** — 5ª fonte de discovery (Stage 4.4). Hit direto na API `https://www.skills.sh/api/search?q=KEYWORD`. Cada skill retorna `installs` (social proof real, não só stars). Suporta `--keyword`, `--keywords`, `--keywords-file`, `--min-installs`, `--top`.
- **`references/scoring-rubric.md`** — rubrica de scoring 0–100 (cov 40% + qual 35% + sp 25% + editorial overrides) usada no novo Stage 5.0.
- **Stage 5.0 — Pre-curação com score + bucket + recomendação** (HITL #3 reescrito). Fetch SKILL.md de todos candidatos em paralelo, aplica rubrica, agrupa em 4 buckets (🟢 ESSENCIAL ≥65 / 🟡 RECOMENDO 45–64 / 🟠 PULAR-overlap / 🔴 PULAR-fraca), apresenta tabela markdown + recomendação final via AskUserQuestion ÚNICA. TaskCreate granular vira fallback apenas se fundador pedir "ajustar".
- **Stage 7.0 — HITL #5 escopo do agente** (global vs projeto). Decisão persiste em `state.decisions.agent_scope`. Stages 7.3 e 7.4 leem desse campo.
- **Stage 7.4 — HITL #6 slash-command alias**. Toda contratação termina criando `commands/{shortname}.md` que dispara o subagent via `Task`. Validação de colisão antes do Write. Escopo casa com `agent_scope`.
- **Verifier order obrigatória** (Stage 6.4): `Agent({subagent_type: "Explore"})` PRIMEIRO (subscription, custo zero), `claude -p` apenas fallback quando Agent falha 2x (consome API).

### Changed
- **`<INVIOLABLE>` regra #4:** 5 → **7 HITLs invioláveis** (briefing, scorecard, **recomendação curada**, ênfase, **escopo**, alias, aprovação final).
- **`<INVIOLABLE>` regra #5:** verifier externo agora especifica ORDEM (Agent primeiro, claude -p fallback).
- **Stage 4.2:** doc warning explícito — matcher do `fetch-external-skills.py` é literal; rodar 1 chamada por keyword individual (anti-pattern documentado).
- **Stage 7.3:** preservar campos críticos (`approved_at`, `verifier_verdict`) ao re-escrever rh-state.json. Bug recorrente documentado.
- **plugin.json description:** menciona skills.sh + 7 HITLs + verifier order.

### Why
Dogfood 2026-05-19 (após v0.3.x) acumulou 9 aprendizados não-codificados:
1. **Pre-análise ausente** — Stage 5 jogava 30+ tasks crus pro fundador; ele não tinha como julgar sem ler cada SKILL.md
2. **Rubrica de scoring improvisada** — sem doc, próxima contratação re-improvisa
3. **Escopo global vs projeto** — sem pergunta explícita; resultado: skills global mas agente projeto sem o fundador escolher
4. **`claude -p` queimou API** quando subscription estava disponível
5. **`openclaw/skills` é repo fantasma** (404) — referenciado nas docs do matriz herdadas mas inexistente
6. **`fetch-external-skills.py` matcher literal** retornava vazio com query composta
7. **State.json rewrites perdiam `approved_at`** — hook bloqueia
8. **Realkimbarrett pattern** (SKILL.md curtos mas tight) score baixo — rubrica precisa de override editorial
9. **Slash-command alias ausente** (já fechado em v0.3.2, agora reformalizado em v0.4.0)

A v0.4.0 codifica todos os 9 — pipeline reproduzível sem improvisar.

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
