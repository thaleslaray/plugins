---
name: contratar
description: >
  Contrata um novo agente pro projeto atual via pipeline de 6 stages —
  briefing curto, pesquisa de mercado real do cargo (via /pesquisa -f
  bilingue), scorecard estruturado validado pelo fundador, e criação do
  arquivo .claude/agents/{slug}.md com frontmatter completo (description,
  tools, skills sugeridas). Quando atinge 3 agentes, oferece registrar
  workflow do squad no CLAUDE.md do projeto via marcadores HTML preservando
  conteúdo existente.

  TRIGGER when: aluno quer contratar agente COM pesquisa de mercado real
  embutida — "contrata um copywriter com pesquisa primeiro", "monta um agente
  baseado em prática real", "quero um agente bem feito, não genérico",
  "preciso de um agente com scorecard validado", "contrata pesquisador que
  faz pesquisa de cargo antes". Também quando aluno mencionar que quer
  agente novo PARA UM SQUAD (não isolado) ou pediu por "RH automatizado".

  DO NOT TRIGGER when: aluno quer criar agente RÁPIDO sem pesquisa de mercado
  (use /agents nativo do Claude Code — mais direto), quer EDITAR agente
  existente (use /agents), quer rodar uma tarefa pontual sem contratar
  agente (use a skill apropriada direto), ou já tem o cargo definido e só
  quer um agente com description simples sem o overhead de scorecard.
user-invocable: true
argument-hint: "[cargo em kebab-case ou descrição livre]"
---

# /rh:contratar

Contrata um agente pro projeto atual com pesquisa de mercado por baixo.

**Audiência:** aluno da imersão Operação AutonomIA T1+ que fechou a Fase 5
(Squads) e quer escalar contratação sem cair nos erros do B6 (descrição vaga,
skills não herdadas, papéis sobrepostos).

**Pré-requisito:** skill `/pesquisa` instalada. Sem ela, skill aborta com
erro educativo apontando pra F1 B5 do guia.

**Resultado esperado:** 1 arquivo `.claude/agents/{slug}.md` criado +
opcionalmente `CLAUDE.md` atualizado com workflow de squad (quando
agent_count >= 3).

## Documentos de referência

Os 3 arquivos em `references/` são lidos sob demanda durante o fluxo. **Não**
inlinear conteúdo deles aqui — manter SKILL.md focada no fluxo.

- `references/scorecard-format.md` — formato visual do scorecard + mapeamento
  pro arquivo .md do agente
- `references/prompt-pesquisa.md` — briefing prévio (3 perguntas), query
  bilingue, detecção de cargo não-canônico
- `references/claudemd-merge.md` — marcadores HTML, lógica de merge, estado
  em .rh-state.json

## Fluxo — 6 stages

```
Stage 1 — Pré-flight (detectar /pesquisa, validar argumentos)
   ↓
Stage 2 — Briefing (3 AskUserQuestion: contexto/output/referência)
   ↓
Stage 3 — Pesquisa (/pesquisa -f bilingue, validar retorno)
   ↓
Stage 4 — Scorecard (apresentar visual, aprovar/ajustar/descartar)
   ↓
Stage 5 — Criação (.claude/agents/{slug}.md + .rh-state.json)
   ↓
Stage 6 — Squad workflow (opcional, se agent_count >= 3)
```

Cada stage é seção dedicada abaixo.

## Stage 1 — Pré-flight

### 1.1 Detectar /pesquisa instalado

Executar via Bash:

```bash
# Detecção robusta — valida SKILL.md presente, não só substring no path
if [ -f "$HOME/.claude/skills/pesquisa/SKILL.md" ]; then
  echo "FOUND_USER"
elif [ -n "$(find "$HOME/.claude/plugins" -path '*/pesquisa/SKILL.md' -type f 2>/dev/null | head -1)" ]; then
  echo "FOUND_PLUGIN"
else
  echo "NOT_FOUND"
fi
```

**Notas:**
- Usar `find -path '*/pesquisa/SKILL.md'` em vez de `compgen -G "*/pesquisa*"` — o glob anterior dava false positive (qualquer plugin com substring "pesquisa" no nome) e não validava existência do `SKILL.md`.
- Suprimir stderr (`2>/dev/null`) — pasta `plugins/` pode não existir em instalações novas.
- `head -1` corta cedo — não precisa enumerar todas as cópias.

**Se output = `NOT_FOUND`:** abortar com erro educativo (texto exato abaixo)
e encerrar a skill. **Não continuar** sob nenhuma circunstância.

**Erro educativo:**

```
⚠ Plugin RH precisa da skill /pesquisa pra funcionar.

A skill /pesquisa é o motor de pesquisa de mercado por baixo — sem ela,
o agente nasceria do que você acha sobre o cargo, não do que o cargo é no
mundo real. É justamente isso que diferencia esse RH do /agents nativo.

📦 Como instalar:
  1. Baixe pesquisa.skill em:
     https://operacaoautonomia.escoladeautomacao.com.br/#/f1/b5
  2. Salve em ~/.claude/skills/
  3. Rode /rh:contratar novamente

Se você é aluno da imersão Operação AutonomIA, isso é o Kit de Partida
da Fase 1, Bloco 5.
```

### 1.2 Validar argumento

O argumento da skill é o cargo (kebab-case ou descrição livre).

**Cenários:**

| Argumento | Ação |
|---|---|
| Vazio | AskUserQuestion: "Qual cargo você quer contratar?" — texto livre |
| Kebab-case válido (`copywriter-de-lancamento`) | Usar direto como slug |
| Descrição livre (`um copywriter pra lançamento`) | Normalizar pra kebab-case via LLM (remover stopwords, baixar caixa, hífens) e mostrar pra confirmar: "Vou usar slug `copywriter-de-lancamento`. OK?" |
| Caracteres especiais (`pesquisador-jurídico`) | Remover acentos, mostrar slug normalizado pra confirmar |

### 1.3 Validar slug único no projeto

```bash
if [ -f ".claude/agents/${slug}.md" ]; then
  echo "EXISTS"
else
  echo "FREE"
fi
```

**Se `EXISTS`:**

```yaml
question: "Já existe um agente chamado '{slug}' nesse projeto. O que fazer?"
header: "Slug em uso"
options:
  - label: "Sobrescrever (perco o agente atual)"
    description: "Plugin pesquisa de novo e substitui o .md. Estado anterior se perde."
  - label: "Criar com sufixo v2"
    description: "Plugin cria como {slug}-v2.md. Aluno fica com 2 agentes."
  - label: "Cancelar"
    description: "Aborta sem mexer em nada."
```

**Se aluno escolher "Cancelar", abortar IMEDIATAMENTE** — não passar ao 1.4. Plugin não cria `.claude/agents/` se contratação foi cancelada (evita lixo no projeto).

### 1.4 Garantir `.claude/agents/` existe

Roda **apenas** se 1.3 confirmou continuação (FREE, ou EXISTS + Sobrescrever, ou EXISTS + sufixo v2).

```bash
mkdir -p .claude/agents
```

Idempotente. Se já existir, no-op.

### 1.5 Anunciar próximo stage

Output curto pro chat:

```
🤝 Vou contratar {cargo} pra esse projeto.
   Primeiro, 3 perguntas rápidas pra orientar a pesquisa de mercado.
```

Seguir pra Stage 2.

## Stage 2 — Briefing

Ler `references/prompt-pesquisa.md` seção 1 ("Briefing prévio") antes de
executar este stage.

### 2.1 Pergunta 1 — Contexto operacional

Invocar `AskUserQuestion` com as 4 opções listadas em
`references/prompt-pesquisa.md §1 Pergunta 1`. Salvar resposta como
`contexto_operacional`.

### 2.2 Pergunta 2 — Tipo de output esperado

Invocar `AskUserQuestion` com as 4 opções listadas em
`references/prompt-pesquisa.md §1 Pergunta 2`. Salvar como `tipo_output`.

### 2.3 Pergunta 3 — Referência (opcional)

Invocar `AskUserQuestion` com 2 opções (sem referência / vou descrever).

Se aluno escolher "vou descrever", pedir texto livre via mensagem
follow-up: "Pode digitar — pessoa, empresa, framework, escola, qualquer
âncora que te ajuda a definir o que você quer."

Salvar como `referencia` (string, pode ser vazia).

### 2.4 Self-check de cargo não-canônico

Aplicar heurísticas de `references/prompt-pesquisa.md §2`:

- Cargo contém "assistente"/"ajudante"/"helper" sem qualificador?
- Cargo é função emocional/abstrata?
- Cargo é animal/personagem/objeto?
- Cargo é hiperespecífico (combina 3+ qualificadores raros)?

**Se qualquer flag dispara:** executar AskUserQuestion de "Cargo atípico"
de `references/prompt-pesquisa.md §2`. Tratar resposta:

| Resposta | Ação |
|---|---|
| Pesquisar mesmo assim | Continuar Stage 3 normalmente |
| Reformular cargo | Voltar ao Stage 1.2 com novo cargo |
| Cancelar | Abortar skill |

### 2.5 Anunciar próximo stage

Output curto pro chat:

```
🔍 Briefing OK. Vou pesquisar mercado real do cargo agora.
   Isso leva ~30-60s. Aguarda...
```

## Stage 3 — Pesquisa de Mercado

Ler `references/prompt-pesquisa.md` seção 3 ("Query template") antes deste
stage.

### 3.1 Montar query

Aplicar template de `references/prompt-pesquisa.md §3` substituindo:

- `{cargo}` → slug do Stage 1
- `{contexto_operacional}` → resposta da Pergunta 1 do Stage 2
- `{tipo_de_output}` → resposta da Pergunta 2
- Se houver referência: adicionar bloco "Referência citada: ..."

### 3.2 Invocar /pesquisa

A Skill tool não passa flags CLI — recebe `skill` + `args` (string livre). A flag `-f` (full auto, sem perguntas) do `/pesquisa` é interpretada **pela skill `/pesquisa` ao ler o início de `args`**. Antes de chamar:

1. Verificar o contrato da `/pesquisa` instalada lendo `~/.claude/skills/pesquisa/SKILL.md` (ou path equivalente do plugin cache) pra confirmar o formato esperado.
2. Se o contrato confirma flag CLI no `args`: passar `args="-f\n\n{query}"`.
3. Se o contrato pede instrução natural: prepend no topo da query a frase **"MODO FULL-AUTO: rode pesquisa profunda sem fazer perguntas intermediárias ao usuário, retorne resultado consolidado direto. ---"** e passar `args="{query_com_prefixo}"`.

```
Skill(skill="pesquisa", args=query_final_com_modo_full_auto)
```

**Esperar resultado.** Pode levar 30-60s. **Não** mostrar mensagem
"esperando" durante — usuário já foi avisado no fim do Stage 2.

**Edge case:** se `/pesquisa` ignorar a instrução e abrir interactive mode (perguntar algo), abortar a invocação e mostrar ao fundador: "A versão da sua skill /pesquisa não suporta modo automático. Posso continuar manualmente — me responde as perguntas dela e eu sigo com o scorecard." Não bloqueia o produto, mas avisa.

### 3.3 Validar retorno da pesquisa

Aplicar checklist de `references/prompt-pesquisa.md §4`:

- Pelo menos 5 bullets em CORE RESPONSIBILITIES
- Pelo menos 3 bullets em ENTREGÁVEIS TÍPICOS
- Pelo menos 3 bullets em ANTI-PATTERNS
- Data presente
- Pelo menos 2 fontes citadas

**Se falhar algum critério:**

Apresentar AskUserQuestion:

```yaml
question: "A pesquisa veio fraca em {campo_que_falhou}. Como prefere?"
header: "Pesquisa fraca"
options:
  - label: "Repetir pesquisa"
    description: "Plugin tenta de novo (custa mais 30-60s)."
  - label: "Refinar query"
    description: "Você sugere o que adicionar/mudar na pesquisa, plugin refaz."
  - label: "Seguir mesmo assim"
    description: "Plugin avança pra scorecard com o que veio. Pode ficar genérico."
  - label: "Cancelar"
    description: "Aborta sem criar agente."
```

### 3.4 Persistir pesquisa em memória (não em disco)

Salvar resultado da pesquisa como variável de contexto da sessão. **Não**
criar arquivo separado — pesquisa vai ser incorporada no `.md` do agente
no Stage 5.

### 3.5 Anunciar próximo stage

```
✅ Pesquisa concluída. Montando o scorecard agora.
```

## Stage 4 — Scorecard

Ler `references/scorecard-format.md` antes deste stage.

### 4.1 Montar scorecard a partir da pesquisa

Aplicar mapeamento de `references/scorecard-format.md §2` (tabela
"pesquisa → scorecard"):

| Campo da pesquisa | Campo do scorecard |
|---|---|
| CORE RESPONSIBILITIES | USE QUANDO (3-5 bullets, verbos de ação) |
| ANTI-PATTERNS | NÃO USE QUANDO (2-3 bullets) |
| INPUT TÍPICO | ENTRA COM (2-3 bullets concretos) |
| ENTREGÁVEIS TÍPICOS | SAI COM (2-3 bullets concretos) |
| FERRAMENTAS / SKILLS | FERRAMENTAS INTERNAS (lista curta) |
| FRAMEWORKS | (vai pro corpo do agente em Stage 5) |

Fazer tradução semântica — não copiar 1-to-1. Ex: "lê contratos, busca
jurisprudência" (CORE) vira "Buscar jurisprudência STJ/STF sobre cláusulas
problemáticas" (USE QUANDO).

### 4.2 Aplicar anti-patterns de scorecard

Checar contra `references/scorecard-format.md §4`:

- USE QUANDO sem verbo de ação? → refinar
- ENTRA COM com substantivo abstrato ("informações relevantes")? → refinar
- SAI COM sem qualificar ("análise", "resultado")? → refinar
- NÃO USE QUANDO vazio? → AskUserQuestion: "qual situação esse agente NÃO deveria pegar?"
- FERRAMENTAS = lista de TODAS skills do aluno? → filtrar pelas que pesquisa indicou

Se algum anti-pattern detectado e não corrigível automaticamente, perguntar
ao fundador.

### 4.3 Apresentar scorecard visual

Renderizar exatamente o formato de `references/scorecard-format.md §1`.

**Importante:** este é o momento crítico de transparência. O aluno está vendo
**tudo** que vai virar agente. Não esconder nada.

### 4.4 Aprovar / Ajustar / Cancelar

```yaml
question: "Esse scorecard vira o agente {slug}. Aprova?"
header: "Aprovação"
options:
  - label: "Aprovar e criar agente"
    description: "Plugin escreve .claude/agents/{slug}.md agora."
  - label: "Ajustar uma seção"
    description: "Você diz qual seção (USE QUANDO, NÃO USE, ENTRA, SAI, FERRAMENTAS) e o que mudar. Plugin atualiza e reapresenta."
  - label: "Cancelar"
    description: "Aborta. Sub-pergunta: refazer pesquisa do zero ou descartar tudo?"
```

Se aluno escolher "Cancelar", AskUserQuestion follow-up:

```yaml
question: "Como cancelar?"
header: "Cancelar"
options:
  - label: "Refazer pesquisa do zero"
    description: "Volta ao Stage 3 — útil se a pesquisa veio com vício."
  - label: "Descartar tudo"
    description: "Cancela sem criar agente. Pesquisa não salva em disco."
```

**Por que dividir em dois prompts:** "Refazer pesquisa" e "Descartar" são ambos cancelamentos com destinos diferentes — colocar como opções iguais à "Aprovar" e "Ajustar" sobrecarregava o prompt e confundia o leigo. Sub-pergunta isola a decisão de cancelamento.

### 4.5 Loop de ajuste

Se aluno escolheu "Ajustar uma seção":

1. AskUserQuestion: qual seção?
2. Texto livre: o que mudar
3. Plugin aplica via LLM
4. Re-apresenta scorecard completo
5. Volta ao 4.4

Limite de 5 iterações — depois plugin avisa "muitos ajustes seguidos. Quer
descartar e começar de novo, ou aceitar o que está?"

## Stage 5 — Criação do Agente

### 5.1 Montar conteúdo do .md

Aplicar template de `references/scorecard-format.md §2`. Preencher:

**Frontmatter:**
- `name`: slug do Stage 1
- `description`: prosa fluida combinando USE QUANDO + NÃO USE QUANDO (mín. 3 linhas) — **nunca** "Você é um especialista em X"
- `model: inherit`
- `tools`: lista mínima — Read, Write sempre; outros conforme pesquisa indicou (WebSearch, Bash, Glob, Edit)
- `skills`: skills do aluno sugeridas pela pesquisa (mapeadas em `references/prompt-pesquisa.md §5`)

**Corpo:**
- `# {Cargo em Título}`
- Linha de identificação ("Você é um agente especializado em ..., contratado por /rh:contratar em {YYYY-MM-DD}")
- `## O que você recebe (entra com)` — bullets do ENTRA COM
- `## O que você entrega (sai com)` — bullets do SAI COM
- `## Práticas de mercado (pesquisadas em {YYYY-MM-DD})` — top 5-8 bullets do campo FRAMEWORKS/METODOLOGIAS da pesquisa
- `## O que você NÃO faz` — bullets do NÃO USE QUANDO em formato imperativo
- `## Fontes consultadas` — top 3 fontes citadas pela pesquisa

### 5.2 Escrever arquivo

```
Write(file_path=".claude/agents/{slug}.md", content=conteudo_montado)
```

### 5.3 Confirmar criação

```
✅ Agente criado: .claude/agents/{slug}.md

  📌 Frontmatter:
     name: {slug}
     skills sugeridas: {lista}
     tools: {lista}

  📅 Pesquisado em {YYYY-MM-DD}

  Pra testar agora: digite @{slug} no Claude Code seguido do que você quer
  que ele faça.
```

### 5.4 Seguir pra Stage 6

Stage 6 só roda se condições atendidas (próximo task explica). Se não atender,
skill encerra com resumo final.

## Stage 6 — Squad Workflow (opcional)

Ler `references/claudemd-merge.md` antes deste stage.

### 6.1 Contar agentes

Contar apenas arquivos `.md` com frontmatter válido (campo `name:` no topo) — filtra READMEs, rascunhos e qualquer `.md` não-agente que o aluno tenha jogado em `.claude/agents/`.

```bash
agent_count=$(grep -l "^name:" .claude/agents/*.md 2>/dev/null | wc -l | tr -d ' ')
```

**Edge case:** se `.claude/agents/` não existir ou estiver vazio, `grep` retorna nada, `wc -l` retorna `0`. OK.

**Se `agent_count < 3`:** pular Stage 6. Encerrar skill com resumo final:

```
✅ Contratação concluída.

  Você tem {agent_count} agente(s) no projeto. Quando atingir 3, eu posso
  registrar o workflow do squad no CLAUDE.md.

  Próximos passos sugeridos:
    • Teste o agente: @{slug} {tarefa de exemplo}
    • Contrate o próximo: /rh:contratar {sugestão de cargo complementar}
```

**Se `agent_count >= 3`:** continuar 6.2.

### 6.2 Oferecer workflow

Invocar AskUserQuestion conforme `references/claudemd-merge.md §1`.

Se aluno escolher "Não agora": encerrar com resumo final (skill termina).

Se aluno escolher "Sim, registra agora" ou "Mostra preview primeiro":
continuar 6.3.

### 6.3 Gerar bloco do workflow

Aplicar `references/claudemd-merge.md §2` (template) + §7 (inferência de
regras gerais e workflow):

1. **Ler todos os `.md` em `.claude/agents/`:** Read em cada arquivo.
2. **Extrair descriptions curtas** (primeira linha do campo `description` do frontmatter).
3. **Inferir regras gerais:** bullets que aparecem em 2+ agentes (seções "Práticas de mercado" ou "O que você NÃO faz").
4. **Inferir ordem do workflow:**
   - Tentar matching SAI COM → ENTRA COM entre agentes
   - Se conseguir → ordem inferida
   - Se não → AskUserQuestion pedindo ordenação manual

5. **Montar bloco** entre marcadores HTML.

### 6.4 Preview (se aluno escolheu)

Renderizar o bloco completo no chat. AskUserQuestion:

```yaml
question: "Esse é o bloco que vou escrever no CLAUDE.md. Aprova?"
header: "Preview"
options:
  - label: "Aprovar e escrever"
  - label: "Ajustar (texto livre)"
  - label: "Cancelar"
```

### 6.5 Merge no CLAUDE.md

Aplicar lógica de `references/claudemd-merge.md §4`:

1. Read `CLAUDE.md` da raiz do projeto (não `.claude/CLAUDE.md` — convenção Claude Code).
2. Se não existe → Write apenas com o bloco entre marcadores.
3. Se existe → Grep pelos marcadores:
   - Não acha → append no final (com linha em branco antes do START)
   - Acha → **sempre** mostrar diff antes de Edit (P0.3 — não confiar em hash):
     a. Extrair conteúdo atual entre marcadores
     b. Gerar diff: `diff -u <(echo "$old") <(echo "$new") | head -30` via Bash, OU resumo em prosa de 3 linhas via LLM ("removeu: X linhas; adicionou: Y linhas; principais mudanças: ...")
     c. Mostrar diff no chat
     d. Comparar hash com `.rh-state.json`:
        - Hashes iguais → AskUserQuestion simples: "Atualizo o bloco?" (Sim/Não) — diff já mostrado dá contexto
        - Hashes diferentes → Stage 6.5 conflict flow (`references/claudemd-merge.md §5`)

**Por que sempre diff:** hash collision falsa positiva pode acontecer se `.rh-state.json` corromper ou se aluno editou e depois desfez. Mostrar diff é barato (1 Bash + 1 AskUserQuestion) e elimina qualquer risco de sobrescrever silenciosamente trabalho do aluno.

### 6.6 Atualizar .rh-state.json

```json
{
  "version": "0.1.0",
  "last_squad_workflow": {
    "generated_at": "{ISO8601 now}",
    "agents_included": ["slug1", "slug2", "slug3", ...],
    "content_hash": "sha256:..."
  }
}
```

Calcular hash via Bash:

```bash
echo -n "{conteudo_entre_marcadores}" | shasum -a 256 | awk '{print $1}'
```

Write `.claude/agents/.rh-state.json`.

### 6.7 Resumo final

```
✅ Squad registrado no CLAUDE.md.

  Agentes no workflow: {lista}
  Ordem inferida: {1 → 2 → 3}

  Próximo passo: abre uma conversa nova e pede em português ("analisa o
  contrato X", "fecha o mês de junho") — o Claude vai ler o CLAUDE.md,
  identificar o trigger, e disparar o squad sozinho. Sem precisar mencionar
  os nomes dos agentes.

  Se rodar /rh:contratar novamente, plugin atualiza o workflow.
```

Skill encerra aqui.
