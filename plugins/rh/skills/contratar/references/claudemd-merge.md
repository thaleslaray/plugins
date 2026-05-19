# CLAUDE.md Merge

Documento de referência lido pela SKILL.md no Stage 6 (squad workflow opcional).

## 1. Quando o Stage 6 dispara

Após Stage 5 (agente criado em `.claude/agents/{slug}.md`):

```bash
# Contar arquivos .md em .claude/agents/ com frontmatter válido (campo name:)
agent_count=$(grep -l "^name:" .claude/agents/*.md 2>/dev/null | wc -l | tr -d ' ')
```

Se `agent_count >= 3`, oferecer registrar workflow:

```yaml
question: "Você tem {N} agentes em .claude/agents/. Quer que eu registre o
workflow do squad no CLAUDE.md do projeto? (Isso ensina o orquestrador a
chamar os agentes na ordem certa sem você precisar pedir toda vez.)"
header: "Squad workflow"
options:
  - label: "Sim, registra agora"
    description: "Plugin lê os 3 agentes, escreve seção entre marcadores HTML, preserva resto do CLAUDE.md."
  - label: "Mostra preview primeiro"
    description: "Plugin gera o conteúdo proposto, mostra no chat, e aí você decide."
  - label: "Não agora"
    description: "Pula. Você pode rodar /rh:contratar de novo depois e responder sim."
```

Se `agent_count < 3`, **não oferecer** — silenciosamente continuar (informar ao fundador no resumo final: "Você tem N agente(s). Quando atingir 3, ofereço registrar workflow.").

## 2. Marcadores HTML

Bloco do plugin no `CLAUDE.md` é sempre delimitado por:

```markdown
<!-- rh:squad-workflow-start -->
## Squad — workflow registrado por /rh:contratar

> Gerado em {YYYY-MM-DD}. Você pode editar entre os marcadores HTML —
> mas se quiser que o plugin atualize, ele vai pedir confirmação antes de
> sobrescrever.

### Agentes disponíveis

- {agent-slug-1} — {description curta extraída do frontmatter}
- {agent-slug-2} — {description curta}
- {agent-slug-3} — {description curta}

### Regras gerais

- {bullet 1 — derivado das práticas de mercado comuns aos 3 agentes}
- {bullet 2}
- {bullet 3}

### Workflow

Quando {contexto operacional comum aos 3 agentes — inferido} chegar:

1. {agent-slug-1} → {ação principal extraída do USE QUANDO do agent 1}
2. {agent-slug-2} → {ação extraída do USE QUANDO do agent 2}
3. {agent-slug-3} → {ação extraída do USE QUANDO do agent 3}
<!-- rh:squad-workflow-end -->
```

## 3. Estado interno — .claude/agents/.rh-state.json

Plugin salva estado em `.claude/agents/.rh-state.json` (no projeto do aluno, **não** no plugin):

```json
{
  "version": "0.1.0",
  "last_squad_workflow": {
    "generated_at": "2026-05-19T14:32:18-03:00",
    "agents_included": ["pesquisador-juridico", "redator-parecer", "revisor-clareza"],
    "content_hash": "sha256:abc123..."
  }
}
```

O `content_hash` é hash SHA256 do conteúdo entre os marcadores `<!-- rh:squad-workflow-start -->` e `<!-- rh:squad-workflow-end -->` na última geração feita pelo plugin.

## 4. Lógica de merge (Stage 6 — quando aluno aprovou)

```
1. Ler ~/.claude.md do projeto:
   - Se não existir → criar com APENAS o bloco entre marcadores (preserva minimalismo)
   - Se existir → próximo passo

2. Procurar marcadores via Grep:
   START="<!-- rh:squad-workflow-start -->"
   END="<!-- rh:squad-workflow-end -->"

3. Se marcadores NÃO existem:
   - Append no final do CLAUDE.md (com linha em branco antes do START)
   - Salvar content_hash + agents_included no .rh-state.json

4. Se marcadores EXISTEM:
   a. Extrair conteúdo atual entre marcadores (Read + Grep)
   b. Calcular hash SHA256 do conteúdo atual
   c. **SEMPRE renderizar diff** (resumo de 3 linhas via prosa OU `diff -u | head -30` via Bash) antes de qualquer Edit — não confiar só em hash
   d. Comparar com last_squad_workflow.content_hash do .rh-state.json:
      - Hashes iguais → AskUserQuestion confirmando atualização (Sim/Não) com diff já visível
      - Hashes diferentes → Stage 6.5 conflict flow (abaixo)

5. Após write, atualizar .rh-state.json:
   - last_squad_workflow.generated_at = now
   - last_squad_workflow.agents_included = [slugs dos 3+]
   - last_squad_workflow.content_hash = hash do novo conteúdo
```

## 5. Stage 6.5 — Conflito (aluno editou entre marcadores)

```yaml
question: "Você editou o bloco do squad entre os marcadores HTML no CLAUDE.md.
O que prefere?"
header: "Conflito"
options:
  - label: "Substituir pelo novo workflow"
    description: "Plugin sobrescreve. Sua edição vira novo conteúdo. (Veja diff abaixo antes de decidir.)"
  - label: "Preservar minha edição"
    description: "Plugin não toca no bloco. Estado interno fica desatualizado, mas seu conteúdo vence."
  - label: "Mostrar diff completo primeiro"
    description: "Plugin renderiza side-by-side: o que está lá vs o que ele quer escrever."
```

Antes da AskUserQuestion, mostrar no chat um **resumo de 3 linhas** do diff: "Você adicionou: X. Plugin propõe: Y. Linhas alteradas: N."

## 6. Edge cases

- **`.claude/` não existe no projeto:** plugin cria `.claude/agents/` antes de criar o agente (Stage 5). CLAUDE.md fica em `./CLAUDE.md` (raiz do projeto), não em `.claude/CLAUDE.md` — segue convenção do Claude Code.
- **CLAUDE.md tem múltiplos pares de marcadores (raro):** plugin avisa "encontrei N blocos rh:squad-workflow no CLAUDE.md, esperava 1. Pode consolidar manualmente e rodar novamente?". Não tenta mesclar automaticamente.
- **Hash incompatível mas conteúdo "parece" igual (whitespace difference):** ainda dispara o flow de conflito. Honestidade > conveniência.
- **`.rh-state.json` corrompido ou inexistente:** trata como primeiro registro — `agents_included = []`, `content_hash = ""`. Mostra diff de qualquer bloco existente entre marcadores como "edição manual".

## 7. Inferindo "Regras gerais" e "Workflow" pros 3 agentes

Plugin lê os 3 (ou mais) arquivos `.claude/agents/*.md` e extrai:

**Regras gerais** — bullets que aparecem nas seções "Práticas de mercado" ou "O que você NÃO faz" de **2 ou mais** dos agentes. Ex: se 3 agentes jurídicos têm "linguagem clara, sem latim" → vira regra geral do squad.

**Workflow** — ordem inferida via heurística:
1. Agente cuja "SAI COM" pode servir de "ENTRA COM" de outro → vem antes
2. Agente sem dependência clara de outro → primeiro
3. Agente cujo SAI COM é "versão final" / "revisado" / "pronto pra entrega" → último

Se a ordem não puder ser inferida com confiança (todos os agentes parecem independentes), mostrar AskUserQuestion: "Não consegui inferir ordem do squad. Você ordena?" — apresenta os 3 e aluno escolhe sequência via texto.
