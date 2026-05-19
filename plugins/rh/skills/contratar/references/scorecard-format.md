# Scorecard Format

Documento de referência lido pela SKILL.md no Stage 4 (apresentação do scorecard) e Stage 5 (criação do .md do agente).

## 1. Apresentação visual ao fundador (Stage 4)

Formato exibido no chat (não escrito em arquivo):

```
📋 SCORECARD — {slug-do-cargo}

📌 USE QUANDO
  • {bullet 1 — verbo de ação no infinitivo}
  • {bullet 2}
  • {bullet 3}
  • {bullet 4 opcional}
  • {bullet 5 opcional}

🚫 NÃO USE QUANDO
  • {anti-pattern 1}
  • {anti-pattern 2}
  • {anti-pattern 3 opcional}

📥 ENTRA COM
  • {input 1 — descrição concreta do que o agente precisa receber}
  • {input 2}
  • {input 3 opcional}

📤 SAI COM
  • {output 1 — descrição concreta do que o agente devolve}
  • {output 2}
  • {output 3 opcional}

🔧 FERRAMENTAS INTERNAS
  • {skill ou tool 1} — {motivo curto}
  • {skill ou tool 2} — {motivo curto}
  • {skill ou tool 3 opcional}

📅 Pesquisado em {YYYY-MM-DD} com /pesquisa -f
   Top 3 fontes consultadas:
   • {fonte 1}
   • {fonte 2}
   • {fonte 3}
```

**Regras de qualidade:**
- USE QUANDO: 3-5 bullets, verbos de ação, situações concretas
- NÃO USE QUANDO: 2-3 bullets, gancho explícito (delimita escopo)
- ENTRA COM / SAI COM: substantivos concretos, não adjetivos vagos ("briefing estruturado com produto/oferta/persona", não "informações relevantes")
- FERRAMENTAS INTERNAS: skills do Claude Code do aluno (`/pesquisa`, `/etl-ocr`, `/etl-audio`) ou tools nativos (`WebSearch`, `Read`) — só listar o que a pesquisa indicou como apoio real

## 2. Mapeamento pro arquivo do agente (Stage 5)

Após validação, o scorecard vira `.claude/agents/{slug}.md` no seguinte formato:

```markdown
---
name: {slug}
description: >
  Use este agente quando {USE_QUANDO em prosa fluida, 2-3 linhas combinando
  os bullets em frases naturais}. Recebe {ENTRA_COM consolidado} e devolve
  {SAI_COM consolidado}.

  NÃO use para {NAO_USE_QUANDO em prosa, 1-2 linhas}.
model: inherit
tools:
  - Read
  - Write
  - WebSearch
  {- outros conforme pesquisa indicou}
skills:
  - {skill-1}
  - {skill-2}
  {- outras sugeridas pela pesquisa}
---

# {Cargo em Título}

Você é um agente especializado em {função}, contratado por /rh:contratar em {YYYY-MM-DD}.

## O que você recebe (entra com)

- {bullet ENTRA_COM 1}
- {bullet ENTRA_COM 2}
- {bullet ENTRA_COM 3 opcional}

## O que você entrega (sai com)

- {bullet SAI_COM 1}
- {bullet SAI_COM 2}
- {bullet SAI_COM 3 opcional}

## Práticas de mercado (pesquisadas em {YYYY-MM-DD})

{Top 5-8 achados da pesquisa /pesquisa -f, em bullets. Cada bullet curto
(1-2 linhas), focado em prática real, não definição genérica. Datada pra
permitir auditoria futura via /rh:atualizar (v2).}

- {bullet 1}
- {bullet 2}
- {bullet 3}
- {bullet 4}
- {bullet 5}

## O que você NÃO faz

- {anti-pattern 1}
- {anti-pattern 2}
- {anti-pattern 3 opcional}

## Fontes consultadas

- {fonte 1}
- {fonte 2}
- {fonte 3}
```

## 3. Regras de slug

- Slug do cargo em kebab-case (`copywriter-de-lancamento`, não `copywriter_lancamento` nem `CopywriterLancamento`)
- Acentos removidos (`pesquisador-juridico`, não `pesquisador-jurídico`)
- Cedilhas viram `c` (`negociacao`, não `negociaçao`)
- Máximo 40 chars — se exceder, encurtar substantivos longos
- Único no projeto — se já existir agente com mesmo slug, plugin pergunta: sobrescrever, renomear com sufixo `-v2`, ou abortar

## 4. Anti-patterns de scorecard (bloquear antes de virar agente)

Se a pesquisa retornou qualquer um destes padrões, refazer ou abortar:

| Anti-pattern | Sintoma | Ação |
|---|---|---|
| USE QUANDO genérico ("ajudar com X", "trabalhar com Y") | Sem verbo de ação concreto | Pedir pra pesquisa refinar |
| ENTRA COM = "qualquer informação relevante" | Sem substantivo concreto | Refinar manualmente com fundador via AskUserQuestion |
| SAI COM = "análise" / "resultado" / "relatório" sem qualificar | Output abstrato | Pedir tipo/formato/granularidade do output |
| NÃO USE QUANDO vazio | Sem delimitação de escopo | Forçar mínimo 2 bullets — perguntar fundador |
| FERRAMENTAS INTERNAS = todas as skills do aluno | Sem critério | Filtrar: só skills com motivo claro da pesquisa |
