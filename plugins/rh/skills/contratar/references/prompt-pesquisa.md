# Prompt da Pesquisa

Documento de referência lido pela SKILL.md no Stage 3 (pesquisa de mercado).

> **v0.2.0** — As seções "Briefing prévio" (§1) e "Cargo não-canônico" (§2) foram **inlined** no `SKILL.md` em blocos `<LITERAL_DO_NOT_ADAPT>`. Esse arquivo agora carrega apenas o template da query e a checklist de validação — partes longas que poluem o SKILL.md mas são lidas só uma vez no Stage 3.

## 1. Query template — bilingue, 6 campos

Após briefing validado (`stages.2.briefing.options_signature == "LITERAL_v1"` em `rh-state.json`), montar query e gravar em `.claude/rh-research/{slug}.query.txt` antes de chamar `scripts/run-pesquisa.sh`.

```
Pesquisa profunda sobre o cargo "{cargo}" no contexto "{contexto_operacional}",
em 2025-2026, com foco em PRÁTICAS REAIS e atualizadas — não definições genéricas.

Output esperado pelo agente: {tipo_de_output}
{Se houver referência: Referência citada pelo fundador: {referencia}}

Investigar e retornar em formato estruturado:

1. CORE RESPONSIBILITIES (5-8 bullets) — o que esse cargo EFETIVAMENTE faz no
   dia a dia profissional em 2026. Verbos de ação, não atributos.

2. ENTREGÁVEIS TÍPICOS (3-5 bullets) — outputs concretos que esse cargo produz
   (formato, granularidade, tamanho).

3. FRAMEWORKS / METODOLOGIAS DOMINANTES (3-5 bullets) — métodos atuais que
   profissionais sêniores usam. Diferenciar contexto BR vs internacional
   quando aplicável.

4. ANTI-PATTERNS (3-5 bullets) — o que esse cargo NÃO faz, ou faz mal quando
   tenta. Útil pra "NÃO USE QUANDO" do agente.

5. INPUT TÍPICO (2-3 bullets) — o que esse cargo PRECISA receber pra
   trabalhar bem.

6. FERRAMENTAS / SKILLS COMPLEMENTARES (3-5 bullets) — o que esse cargo
   costuma usar como apoio. Quando possível, sugerir skills do Claude Code:
   /pesquisa (pesquisa adicional), /etl-ocr (PDFs), /etl-audio (transcrição),
   WebSearch, Read.

Idioma: bilingue (EN + PT-BR). Priorizar PT-BR quando o cargo tem
particularidade brasileira (controller BR ≠ US, copywriter de lançamento BR
≠ US copywriter, advogado BR ≠ US lawyer).

Datar a consulta no output final (DATE: YYYY-MM-DD).
```

> O wrapper `scripts/run-pesquisa.sh` **anexa** uma diretiva inviolável de output ao final dessa query exigindo que `/pesquisa` escreva o JSON conforme `schema/research.json` em `.claude/rh-research/{slug}-{date}.json`. Sem JSON válido, wrapper falha → Stage 3 aborta (não improvisar).

## 2. Validação do resultado (automatizada)

Validação é programática a partir da v0.2.0:

```bash
python3 $CLAUDE_PLUGIN_ROOT/scripts/validate-stage.py research .claude/rh-research/{slug}-{date}.json
```

Critérios (todos hard requirements):
- `core_responsibilities` >= 5 itens, cada um >= 10 chars
- `entregaveis_tipicos` >= 3 itens
- `anti_patterns` >= 3 itens
- `input_tipico` >= 2 itens
- `fontes` >= 2, com pelo menos 2 em tier A/B **em domínios distintos**
- Cada fonte com CRAAP tem `craap.evidence` >= 20 chars (anti-inflation)
- `date` no formato `YYYY-MM-DD`

Se falhar: AskUserQuestion (Repetir / Refinar / Cancelar) — **sem opção "seguir mesmo assim"**.

## 3. Mapeamento pesquisa → scorecard

| Campo da pesquisa (research.json) | Vai pra que parte do scorecard |
|---|---|
| `core_responsibilities[]` | Base do "USE QUANDO" (verbos + situações) |
| `entregaveis_tipicos[]` | Vira "SAI COM" |
| `input_tipico[]` | Vira "ENTRA COM" |
| `anti_patterns[]` | Vira "NÃO USE QUANDO" |
| `frameworks[]` | Vira "Práticas de mercado" no corpo do agente |
| `ferramentas[]` | Vira "FERRAMENTAS INTERNAS" + frontmatter `skills:` e `tools:` |
| `fontes[]` (top 3 tier A/B) | Vira "Fontes consultadas" no corpo |

A LLM faz tradução semântica — não copia 1-to-1. Ex: `core_responsibilities: "lê contratos, busca jurisprudência, devolve resumo"` vira USE QUANDO "Buscar jurisprudência STJ/STF sobre cláusulas problemáticas" + "Consolidar fontes em resumo estruturado".
