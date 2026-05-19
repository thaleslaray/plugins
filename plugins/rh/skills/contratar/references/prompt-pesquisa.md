# Prompt da Pesquisa

Documento de referência lido pela SKILL.md no Stage 3 (pesquisa de mercado).

## 1. Briefing prévio — 3 AskUserQuestion obrigatórias

Antes de chamar `/pesquisa -f`, coletar:

### Pergunta 1 — Contexto operacional

```yaml
question: "Em que contexto esse {cargo} vai operar?"
header: "Contexto"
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

(Se nenhuma encaixar, aluno pode marcar "Outro" e descrever.)

### Pergunta 2 — Tipo de output esperado

```yaml
question: "Que tipo de output você espera que esse agente produza?"
header: "Output"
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

### Pergunta 3 — Referências (opcional)

```yaml
question: "Tem alguém que você admira fazendo esse cargo? (opcional)"
header: "Referência"
options:
  - label: "Não tenho referência específica"
    description: "Plugin pesquisa o estado da arte sem âncora."
  - label: "Sim, vou descrever"
    description: "Pode citar nome de pessoa, empresa, framework, escola — texto livre."
```

Se aluno escolher "Sim", segunda AskUserQuestion ou input texto livre.

## 2. Cargo não-canônico — detecção

Antes de pesquisar, fazer self-check rápido (pré-pesquisa):

**Lista de heurísticas pra cargo não-canônico:**
- Cargo contém palavras genéricas tipo "assistente", "ajudante", "helper" sem qualificador profissional
- Cargo é uma função emocional/abstrata ("psicólogo do meu time", "motivador", "amigo")
- Cargo é um animal/personagem/objeto ("dragão do código", "ninja", "guru")
- Cargo é tão específico que provavelmente não tem corpus público ("revisor de copy de yoga prenatal evangélica")

**Se qualquer heurística disparar:**

```yaml
question: "O cargo '{cargo}' não tem referência profissional clara no mercado.
Posso pesquisar mesmo assim, mas o resultado pode ser genérico. Como prefere?"
header: "Cargo atípico"
options:
  - label: "Pesquisar mesmo assim"
    description: "Plugin tenta — se vier genérico, vamos refinar juntos no scorecard."
  - label: "Quero reformular o cargo"
    description: "Que profissão real mais se parece com o que você quer? (ex: coach, mentor, consultor)"
  - label: "Cancelar contratação"
    description: "Não criar agente agora."
```

## 3. Query template — bilingue, 6 campos

Após briefing validado, montar query e invocar `/pesquisa -f` via Skill tool:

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

## 4. Validação do resultado da pesquisa

Antes de virar scorecard, validar que `/pesquisa -f` retornou:

- [ ] Pelo menos 5 bullets em CORE RESPONSIBILITIES
- [ ] Pelo menos 3 bullets em ENTREGÁVEIS TÍPICOS
- [ ] Pelo menos 3 bullets em ANTI-PATTERNS
- [ ] Data presente no output
- [ ] Pelo menos 2 fontes citadas

**Se algum critério falhar:**
- Mostrar ao fundador o que veio
- AskUserQuestion: "pesquisa veio fraca — repetir, refinar query, ou seguir mesmo assim?"

## 5. Mapeamento pesquisa → scorecard

| Campo da pesquisa | Vai pra que parte do scorecard |
|---|---|
| CORE RESPONSIBILITIES | Base do "USE QUANDO" (verbos + situações) |
| ENTREGÁVEIS TÍPICOS | Vira "SAI COM" |
| INPUT TÍPICO | Vira "ENTRA COM" |
| ANTI-PATTERNS | Vira "NÃO USE QUANDO" |
| FRAMEWORKS / METODOLOGIAS | Vira "Práticas de mercado" no corpo do agente |
| FERRAMENTAS / SKILLS COMPLEMENTARES | Vira "FERRAMENTAS INTERNAS" + frontmatter `skills:` e `tools:` |

A LLM faz a tradução semântica (não é regex) — pesquisa "CORE RESPONSIBILITIES = lê contratos, busca jurisprudência, devolve resumo" vira USE QUANDO "Buscar jurisprudência STJ/STF sobre cláusulas problemáticas" + "Consolidar fontes em resumo estruturado".
