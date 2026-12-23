# Plugin RH

RH automatizado pro Claude Code. Comando único: `/rh:contratar [cargo]`.

Em vez de criar agentes com descrições vagas tipo "você é um especialista em X", o plugin pesquisa **como esse cargo realmente trabalha hoje** (via `/pesquisa -f`) e gera um scorecard estruturado que você valida antes de virar agente.

## Para quem é

Aluno da imersão **Operação AutonomIA** que já fechou a Fase 5 (Squads) e quer escalar contratação de agentes sem repetir os erros do B6 — especialmente descrição vaga e skills não herdadas.

## Pré-requisito

Skill `/pesquisa` instalada (faz parte do Kit de Partida da Fase 1, Bloco 5).

Sem `/pesquisa`, o plugin não roda. É a fonte da pesquisa de mercado que diferencia esse RH do `/agents` nativo.

Verificar se está instalada:
```bash
ls ~/.claude/skills/pesquisa/SKILL.md
```

Se não retornar nada, baixar `pesquisa.skill` em https://operacaoautonomia.escoladeautomacao.com.br/#/f1/b5 e instalar.

## Como funciona

1. Você roda `/rh:contratar copywriter-de-lancamento` dentro de uma pasta do seu projeto.
2. Plugin faz 3 perguntas rápidas (contexto operacional, tipo de output, referências opcionais).
3. Roda `/pesquisa -f` por baixo (~30-60s) — busca práticas reais do cargo em 2025-2026, bilingue EN+PT-BR.
4. Mostra um **scorecard estruturado** pra você validar — USE QUANDO / NÃO USE QUANDO / ENTRA COM / SAI COM / FERRAMENTAS INTERNAS.
5. Você aprova/ajusta/descarta.
6. Plugin cria o agente em `.claude/agents/{slug}.md` com frontmatter completo (`name`, `description`, `tools`, `skills` sugeridas) e corpo com "Práticas de mercado (pesquisadas em YYYY-MM-DD)".
7. Quando seu projeto atinge 3 agentes, plugin oferece registrar o workflow do squad no `CLAUDE.md`.

## Exemplo

```
$ /rh:contratar copywriter-de-lancamento

🤝 Vou contratar copywriter-de-lancamento pra esse projeto.
   Primeiro, 3 perguntas rápidas pra orientar a pesquisa.

   1/3 — Em que contexto esse copywriter vai operar?
   [opções...]

   [...briefing...]

🔍 Pesquisando mercado real... (~30-60s)

📋 SCORECARD — copywriter-de-lancamento

   📌 USE QUANDO
     • [...]

   🚫 NÃO USE QUANDO
     • [...]

   [...]

   Aprovar / Ajustar / Descartar?
```

## Filosofia

- **Sofisticado por baixo, simples por cima** — pesquisa de mercado + scorecard estruturado por baixo, UX direto pro aluno por cima.
- **Scripts no próprio plugin:** a descoberta e a conferência usam scripts `python3`; a pesquisa em subprocesso usa `bash`.
- **Não substitui `/agents` nativo — complementa.** Pra agente que você sabe exatamente como descrever, `/agents` direto. Pra agente que precisa nascer de pesquisa real, `/rh:contratar`.

## Licença

MIT.
