# Rubrica de scoring — pre-curação (Stage 5.0)

**Quando aplicar:** após Stage 4 (discovery), antes de criar TaskCreate granular do Stage 5.

**Por quê existe:** sem pre-análise, o fundador recebe lista crua de N candidatos com nome + install count e tem que decidir item-a-item sem ler nenhum SKILL.md. Resultado: ou pula decisões importantes ("aprova tudo"), ou abre cada SKILL.md manualmente (sem ROI). A rubrica devolve uma recomendação curada com justificativa.

## Score composto 0–100

Cada candidato recebe 3 sub-scores que somam o total.

### Dimensão 1 — Cobertura do scorecard (peso 40)

Pra cada uma das N core_skills do scorecard aprovado:
- **Cobre completo** (≥2 hits de keywords da skill em `lower(SKILL.md)`) = `+5`
- **Cobre parcial** (1 hit) = `+2`
- **Não cobre** (0 hits) = `0`

Cap em 40 pontos.

### Dimensão 2 — Qualidade do SKILL.md (peso 35)

Sinais binários:

| Sinal | Pontos | Detecção |
|---|---|---|
| Lines ≥ 150 | 5 | `wc -l` no SKILL.md |
| Frontmatter tem trigger words específicos | 5 | regex `(trigger\|when to use\|use when\|TRIGGER)` em frontmatter |
| Cita autores anchor | 5 | regex em lower(body): schwartz, kennedy, cialdini, ogilvy, sugarman, halbert, carlton, hopkins, caples, hormozi |
| Tem exemplos/templates | 5 | regex `example\|exemplo\|## Example\|\`\`\`` |
| Tem `evals/` ou rubric | 5 | regex `evals?/evals.json\|evals/` |
| Tem anti-patterns | 3 | regex `anti-pattern\|anti pattern\|NÃO faça\|avoid` |
| Tem checklist | 2 | regex `checklist\|- \[ \]\|checkpoints` |
| Tem decision tree / "when to" headings | 5 | regex `decision tree\|if .* then\|### When to` |

Cap em 35.

### Dimensão 3 — Social proof / adoção (peso 25)

Faixa logarítmica de installs do skills.sh:

| Installs | Pontos |
|---|---|
| ≥ 50.000 | 25 |
| ≥ 10.000 | 20 |
| ≥ 1.000 | 15 |
| ≥ 100 | 10 |
| < 100 ou não no skills.sh | 5 |

## Buckets

| Score | Bucket | Ação |
|---|---|---|
| ≥ 65 | 🟢 ESSENCIAL | Entra direto no agente |
| 45–64 | 🟡 RECOMENDO | Entra se não houver overlap forte |
| 25–44 | 🟠 PULAR (overlap ou rasa) | Apresenta como "pulada por motivo X" |
| < 25 | 🔴 PULAR (fraca) | Apresenta como "pulada — material curto/genérico" |

## Regra de overlap

Quando 2 skills cobrem o mesmo core_skill e ambas têm score ≥ 45:
1. Mantém a de score maior
2. Marca a perdedora como `PULAR (overlap com X, score Y)`
3. Fundador override se quiser as duas

## Editorial overrides

| Override | Quando | Efeito |
|---|---|---|
| **Selo Anthropic** | repo path contém `anthropics/` | Floor qual em 30, total mín 50 |
| **Cobre gap único** | É a ÚNICA skill que cobre core_skill em toda discovery | Force pra 🟡/🟢 |
| **Autor canônico** | Slug ou body cita autor anchor E é skill ABOUT esse autor | `+5` em cov |
| **Realkimbarrett pattern** | SKILL.md ≤ 50 linhas mas operacionalmente tight (role + process + output) | Aplicar overrides com transparência |

Cada override registrado em `curation.json` com campo `override`.

## Output da Stage 5.0

Markdown table agrupada por bucket + recomendação final via AskUserQuestion única — não 1 por skill.

## Anti-pattern

Jogar lista crua pro fundador (problema que o `/matriz:contratar` v5.5.0 enfrentou e a v0.3.0 do `rh` herdou sem resolver). Sempre score primeiro, recomenda depois.
