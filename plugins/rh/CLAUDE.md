# Plugin RH — Regras Operacionais

Regras que valem em toda sessão onde este plugin está ativo. Não são instruções de roteamento — a skill cuida disso via description.

## 1. Idioma

- Comandos slash (`/rh:contratar`) e copy user-facing em **português**
- Paths e código em **inglês** (segue convenção Unix)
- Pesquisa externa **bilingue EN + PT-BR** (cargos com particularidade BR priorizam PT-BR)

## 2. Human-in-the-loop

- Decisões usam `AskUserQuestion` — nunca texto solto pedindo input livre
- Mostrar **preview do scorecard** antes de criar arquivo do agente
- Se descobrir algo inesperado (cargo não-canônico, `/pesquisa` ausente, CLAUDE.md já tem squad workflow editado), **PARAR e perguntar** antes de agir

## 3. Pré-requisito hard: /pesquisa

- Skill `/pesquisa` é dependência inviolável — sem ela, plugin aborta com erro educativo
- Detecção via filesystem: `~/.claude/skills/pesquisa/SKILL.md` OU `~/.claude/plugins/cache/*/pesquisa*`
- Fallback: nenhum. Sem `/pesquisa`, sem pesquisa de mercado, sem produto

## 4. Boundary plugin vs projeto

- **Plugin** (este repo): código + docs do plugin
- **Projeto do aluno** (cwd onde aluno rodou o comando): `.claude/agents/{slug}.md`, `.claude/agents/.rh-state.json`, `CLAUDE.md` com bloco entre marcadores `<!-- rh:squad-workflow-start --> ... <!-- rh:squad-workflow-end -->`
- **Nunca** o plugin escreve fora do `cwd` do projeto do aluno

## 5. Honestidade epistêmica

- Datar pesquisas — `## Práticas de mercado (pesquisadas em YYYY-MM-DD)` no corpo do agente
- Cargo sem referência profissional clara: avisar e perguntar antes de pesquisar
- Confiar no que `/pesquisa -f` retornou — não inventar bullets pra completar campos
- Se `/pesquisa` retornar resultado fraco (poucos achados, fontes ruins): mostrar isso pro fundador antes de virar scorecard

## 6. Frontmatter completo, sempre

Ao criar `.claude/agents/{slug}.md`, frontmatter **deve** incluir:
- `name` (slug em kebab-case)
- `description` (USE QUANDO + NÃO USE QUANDO em prosa, mín. 3 linhas)
- `model: inherit`
- `tools` (lista mínima necessária)
- `skills` (sugeridas pela pesquisa — ataca Sintoma 8 do B6 do guia)

**Nunca** criar agente com `description: "Você é um especialista em X"` (Erro 1 do B6).
