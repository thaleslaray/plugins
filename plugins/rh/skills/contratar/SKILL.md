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

<INVIOLABLE>

Esta skill é **self-enforcing** — não confia na disciplina do LLM. Quatro regras mecânicas:

1. **State machine em disco.** Cada stage atualiza `.claude/rh-state.json`. Hook `PreToolUse` em `Write` lê esse arquivo e **bloqueia** qualquer `Write` em `.claude/agents/*.md` que aconteça com Stage 3 (pesquisa) ou Stage 4 (scorecard) incompletos. Não é convenção — é hard stop. Se você vê `BLOCKED:` no stderr de Write, **não tente contornar**: volte ao stage que falhou.

2. **Tool aninhada retornou instruções em vez de executar = ABORTE.** Se invocar uma tool e ela responder com o conteúdo do seu próprio `SKILL.md` (sinal de que carregou mas não executou autonomamente nessa harness), **NÃO substitua a tool por chamadas próprias** (ex: rodar `perplexity_search` direto quando deveria ser `/pesquisa`). Isso é o anti-pattern "executar internamente" documentado na `/pesquisa` v3.1. Aborte o stage, marque `status: aborted` no rh-state.json com `abort_reason`, e avise o fundador. Improvisar = violação.

3. **Blocos `<LITERAL_DO_NOT_ADAPT>` são verbatim.** As opções de `AskUserQuestion` marcadas com esse bloco são **copiadas literalmente** — labels e descriptions exatamente como escritos. Não adapte ao cargo. Não traduza. Não "melhore" pro contexto. Se você sente que o cargo pede opções diferentes, **aborte e pergunte ao fundador antes** — não improvise pra "ficar útil".

4. **Confiança ALTA exige verifier externo.** Stage 3 só pode marcar `verifier_verdict: pass` quando um `Agent({subagent_type: Explore})` independente valida o JSON da pesquisa contra `schema/research.json`. Sem verifier rodado, máximo reportável é "MÉDIA". Hook M3 também bloqueia se verdict != pass.

</INVIOLABLE>

Contrata um agente pro projeto atual com pesquisa de mercado por baixo.

**Audiência:** aluno da imersão Operação AutonomIA T1+ que fechou a Fase 5
(Squads) e quer escalar contratação sem cair nos erros do B6 (descrição vaga,
skills não herdadas, papéis sobrepostos).

**Pré-requisito hard:** skill `/pesquisa` instalada. Sem ela, skill aborta com
erro educativo apontando pra F1 B5 do guia.

**Resultado esperado:** 1 arquivo `.claude/agents/{slug}.md` criado +
opcionalmente `CLAUDE.md` atualizado com workflow de squad (quando
agent_count >= 3) + `.claude/rh-state.json` com trilha auditável dos 6 stages.

## Artefatos em disco (state machine)

| Arquivo | Quando aparece | Quem escreve |
|---|---|---|
| `.claude/rh-state.json` | Início do Stage 1 | LLM (a cada transição de stage) |
| `.claude/rh-research/{slug}-{YYYY-MM-DD}.json` | Fim do Stage 3 | Wrapper `scripts/run-pesquisa.sh` |
| `.claude/rh-research/{slug}-{YYYY-MM-DD}.verifier.json` | Stage 3 verifier | Subagent Explore |
| `.claude/agents/{slug}.md` | Stage 5 | LLM — **bloqueado por hook se rh-state.json não validar** |
| `.claude/rh-violations.log` | Sempre que hook bloqueia | Hook (telemetria) |

## Documentos de referência (carregados sob demanda)

- `references/scorecard-format.md` — formato visual do scorecard + mapeamento pro `.md` do agente
- `references/claudemd-merge.md` — marcadores HTML, lógica de merge do Stage 6

(O conteúdo de "briefing prévio" e "query template" foi **inlinead** neste SKILL.md a partir da v0.2.0 — `references/prompt-pesquisa.md` mantido só pro template da query do Stage 3.)

## Fluxo — 6 stages

```
Stage 1 — Pré-flight (detectar /pesquisa, validar argumentos, inicializar rh-state.json)
   ↓ write rh-state.json: stages.1.status=complete
Stage 2 — Briefing (3 AskUserQuestion LITERAIS)
   ↓ write rh-state.json: stages.2 com briefing
Stage 3 — Pesquisa (wrapper Bash → JSON) + Verifier externo
   ↓ write rh-state.json: stages.3 com verifier_verdict
Stage 4 — Scorecard (apresentar, aprovar/ajustar)
   ↓ write rh-state.json: stages.4.approved_at
Stage 5 — Criação (Write em .claude/agents/{slug}.md — hook valida)
   ↓ write rh-state.json: stages.5.status=complete
Stage 6 — Squad workflow (opcional, se agent_count >= 3)
```

---

## Stage 1 — Pré-flight

### 1.1 Detectar `/pesquisa` instalado

```bash
if [ -f "$HOME/.claude/skills/pesquisa/SKILL.md" ]; then
  echo "FOUND_USER"
elif [ -n "$(find "$HOME/.claude/plugins" -path '*/pesquisa/SKILL.md' -type f 2>/dev/null | head -1)" ]; then
  echo "FOUND_PLUGIN"
else
  echo "NOT_FOUND"
fi
```

**Se `NOT_FOUND`:** abortar com erro educativo (texto exato abaixo). Não inicializar `rh-state.json`.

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
```

### 1.2 Validar argumento

| Argumento | Ação |
|---|---|
| Vazio | AskUserQuestion: "Qual cargo você quer contratar?" — texto livre |
| Kebab-case válido | Usar direto como slug |
| Descrição livre | Normalizar pra kebab-case, mostrar pra confirmar |
| Com acentos | Remover acentos, mostrar pra confirmar |

### 1.3 Validar slug único

```bash
if [ -f ".claude/agents/${slug}.md" ]; then echo "EXISTS"; else echo "FREE"; fi
```

Se `EXISTS`: AskUserQuestion (Sobrescrever / Sufixo v2 / Cancelar). Se Cancelar, abortar IMEDIATAMENTE.

### 1.4 Inicializar `rh-state.json`

```bash
mkdir -p .claude/agents .claude/rh-research
```

Escrever `.claude/rh-state.json` com:

```json
{
  "version": "0.2.0",
  "slug": "<slug-final>",
  "started_at": "<ISO8601 now>",
  "current_stage": 1,
  "stages": {
    "1": {"status": "complete", "completed_at": "<now>"},
    "2": {"status": "pending"},
    "3": {"status": "pending"},
    "4": {"status": "pending"},
    "5": {"status": "pending"},
    "6": {"status": "pending"}
  }
}
```

Validar com `python3 $CLAUDE_PLUGIN_ROOT/scripts/validate-stage.py state .claude/rh-state.json` — se exit != 0, abortar.

### 1.5 Anunciar

```
🤝 Vou contratar {cargo}. State machine inicializada (.claude/rh-state.json).
   Primeiro, 3 perguntas LITERAIS de briefing.
```

---

## Stage 2 — Briefing

**Antes de cada AskUserQuestion**, marcar `stages.2.status = "in_progress"` no rh-state.json.

### 2.1 Pergunta 1 — Contexto operacional

<LITERAL_DO_NOT_ADAPT>
```yaml
question: "Em que contexto esse {cargo} vai operar?"
header: "Contexto"
multiSelect: false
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
</LITERAL_DO_NOT_ADAPT>

**REGRA:** copiar verbatim. Substituir apenas `{cargo}` no `question`. Não trocar labels nem descriptions. Não adicionar nem remover opções.

### 2.2 Pergunta 2 — Tipo de output

<LITERAL_DO_NOT_ADAPT>
```yaml
question: "Que tipo de output você espera que esse agente produza?"
header: "Output"
multiSelect: false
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
</LITERAL_DO_NOT_ADAPT>

### 2.3 Pergunta 3 — Referência (opcional)

<LITERAL_DO_NOT_ADAPT>
```yaml
question: "Tem alguém que você admira fazendo esse cargo? (opcional)"
header: "Referência"
multiSelect: false
options:
  - label: "Não tenho referência específica"
    description: "Plugin pesquisa o estado da arte sem âncora."
  - label: "Sim, vou descrever"
    description: "Pode citar nome de pessoa, empresa, framework, escola — texto livre."
```
</LITERAL_DO_NOT_ADAPT>

Se "Sim", pedir texto livre via mensagem follow-up.

### 2.4 Self-check de cargo não-canônico

Heurísticas:
- Contém "assistente"/"ajudante"/"helper" sem qualificador
- É função emocional/abstrata
- É animal/personagem/objeto
- Hiperespecífico (3+ qualificadores raros)

Se qualquer flag:

<LITERAL_DO_NOT_ADAPT>
```yaml
question: "O cargo '{cargo}' não tem referência profissional clara no mercado. Posso pesquisar mesmo assim, mas o resultado pode ser genérico. Como prefere?"
header: "Cargo atípico"
multiSelect: false
options:
  - label: "Pesquisar mesmo assim"
    description: "Plugin tenta — se vier genérico, vamos refinar juntos no scorecard."
  - label: "Quero reformular o cargo"
    description: "Que profissão real mais se parece com o que você quer? (ex: coach, mentor, consultor)"
  - label: "Cancelar contratação"
    description: "Não criar agente agora."
```
</LITERAL_DO_NOT_ADAPT>

### 2.5 Persistir briefing no rh-state.json

```json
{
  "stages": {
    "2": {
      "status": "complete",
      "completed_at": "<now>",
      "briefing": {
        "contexto_operacional": "<label exato escolhido>",
        "tipo_output": "<label exato>",
        "referencia": "<texto livre ou vazio>",
        "options_signature": "LITERAL_v1"
      }
    }
  },
  "current_stage": 3
}
```

`options_signature: "LITERAL_v1"` é **assinatura de conformidade** — declaração de que você usou as opções literais. Se você adaptou, deve marcar `"options_signature": "ADAPTED"` e o verifier do Stage 3 vai rejeitar.

---

## Stage 3 — Pesquisa + Verifier externo

**Marcar `stages.3.status = "in_progress"`.**

### 3.1 Montar query

Aplicar template de `references/prompt-pesquisa.md §3` substituindo cargo, contexto, tipo de output, referência. Salvar em `/tmp/rh-query-{slug}.txt`.

### 3.2 Invocar wrapper isolado

**NÃO use `Skill(pesquisa)` direto.** Use o wrapper:

```bash
$CLAUDE_PLUGIN_ROOT/scripts/run-pesquisa.sh \
  --slug "<slug>" \
  --query-file /tmp/rh-query-<slug>.txt \
  --output .claude/rh-research/<slug>-<date>.json
```

**Resultados possíveis:**

| Output | Significado | Ação |
|---|---|---|
| `OK <path>` | Wrapper rodou `/pesquisa` em subprocess isolado e o JSON foi escrito | Prosseguir 3.3 |
| `FAIL claude CLI not available...` | Wrapper não pode delegar | **ABORTE.** Marcar `stages.3.status = aborted`, `abort_reason = "CLI indisponível — não posso improvisar"`. Avisar fundador. |
| `FAIL output não é JSON válido` | `/pesquisa` rodou mas não respeitou schema | Tentar novamente (max 2x). Se persistir, abortar com mesma regra. |

**Regra 2 do `<INVIOLABLE>` se aplica aqui:** se o wrapper falhar, **não rode `perplexity_search` direto** pra "resolver". Aborte.

### 3.3 Validar schema do JSON

```bash
python3 $CLAUDE_PLUGIN_ROOT/scripts/validate-stage.py research .claude/rh-research/<slug>-<date>.json
```

Se exit != 0: AskUserQuestion ao fundador:

<LITERAL_DO_NOT_ADAPT>
```yaml
question: "A pesquisa não cumpriu o schema mínimo. Como prefere?"
header: "Pesquisa fraca"
multiSelect: false
options:
  - label: "Repetir pesquisa"
    description: "Plugin tenta de novo (custa mais 30-60s)."
  - label: "Refinar query"
    description: "Você sugere o que adicionar/mudar na pesquisa, plugin refaz."
  - label: "Cancelar"
    description: "Aborta sem criar agente."
```
</LITERAL_DO_NOT_ADAPT>

**Não há opção "Seguir mesmo assim"** — schema é hard requirement.

### 3.4 Verifier externo (OBRIGATÓRIO)

```
Agent({
  description: "RH Stage 3 verifier",
  subagent_type: "Explore",
  prompt: "Você é verifier INDEPENDENTE pra /rh:contratar Stage 3.

  Read .claude/rh-research/<slug>-<date>.json.
  Read $CLAUDE_PLUGIN_ROOT/skills/contratar/schema/research.json.

  Audite e produza JSON em .claude/rh-research/<slug>-<date>.verifier.json:

  {
    \"verifier_model\": \"<seu modelo>\",
    \"timestamp\": \"<ISO8601>\",
    \"checklist\": [
      {\"id\":\"C1\",\"check\":\"core_responsibilities >= 5 com verbos de ação\",\"status\":\"pass|fail\",\"evidence\":\"...\"},
      {\"id\":\"C2\",\"check\":\"anti_patterns >= 3 concretos (não chavões)\",\"status\":\"...\",\"evidence\":\"...\"},
      {\"id\":\"C3\",\"check\":\"fontes >= 2 com tier A/B em domínios distintos\",\"status\":\"...\",\"evidence\":\"...\"},
      {\"id\":\"C4\",\"check\":\"CRAAP de cada fonte tem evidence textual (>= 20 chars, não 'N/A')\",\"status\":\"...\",\"evidence\":\"...\"},
      {\"id\":\"C5\",\"check\":\"date == today (<date>)\",\"status\":\"...\",\"evidence\":\"...\"}
    ],
    \"verdict\": \"pass|fail\",
    \"required_fixes\": [\"...\"]
  }

  Output APENAS o JSON acima escrito via Write em .claude/rh-research/<slug>-<date>.verifier.json. Não escreva nada na conversa."
})
```

Após verifier:
- Ler `.claude/rh-research/<slug>-<date>.verifier.json`
- Se `verdict == "fail"`: mostrar `required_fixes` ao fundador, oferecer "Repetir pesquisa" ou "Cancelar"
- Se `verdict == "pass"`: prosseguir

### 3.5 Persistir resultado no rh-state.json

```json
{
  "stages": {
    "3": {
      "status": "complete",
      "completed_at": "<now>",
      "research_path": ".claude/rh-research/<slug>-<date>.json",
      "verifier_report_path": ".claude/rh-research/<slug>-<date>.verifier.json",
      "verifier_verdict": "pass",
      "fontes_independentes_count": <int>
    }
  },
  "current_stage": 4
}
```

### 3.6 Anunciar

```
✅ Pesquisa validada por verifier independente. Montando o scorecard.
```

---

## Stage 4 — Scorecard

**Marcar `stages.4.status = "in_progress"`.**

### 4.1 Montar scorecard

Aplicar `references/scorecard-format.md §1` lendo `stages.3.research_path` do rh-state.json.

### 4.2 Anti-patterns

Aplicar `references/scorecard-format.md §4`. Se anti-pattern detectado, corrigir via AskUserQuestion antes de apresentar.

### 4.3 Apresentar visual ao fundador

Render do scorecard. **Nada escondido.**

### 4.4 Aprovar / Ajustar / Cancelar

<LITERAL_DO_NOT_ADAPT>
```yaml
question: "Esse scorecard vira o agente {slug}. Aprova?"
header: "Aprovação"
multiSelect: false
options:
  - label: "Aprovar e criar agente"
    description: "Plugin escreve .claude/agents/{slug}.md agora."
  - label: "Ajustar uma seção"
    description: "Você diz qual seção e o que mudar. Plugin atualiza e reapresenta."
  - label: "Cancelar"
    description: "Aborta. Sub-pergunta: refazer pesquisa do zero ou descartar tudo?"
```
</LITERAL_DO_NOT_ADAPT>

Loop de ajuste: máx 5 iterações.

### 4.5 Persistir aprovação no rh-state.json

Só se aluno escolheu "Aprovar":

```json
{
  "stages": {
    "4": {
      "status": "complete",
      "completed_at": "<now>",
      "approved_at": "<now>",
      "scorecard_hash": "sha256:<hash do scorecard final>"
    }
  },
  "current_stage": 5
}
```

`scorecard_hash`: `echo -n "<conteudo>" | shasum -a 256 | awk '{print "sha256:"$1}'`

---

## Stage 5 — Criação do agente

**Marcar `stages.5.status = "in_progress"`.**

### 5.1 Montar conteúdo do `.md`

Aplicar `references/scorecard-format.md §2`. Ler campos do `stages.3.research_path` e `stages.4.scorecard_hash`.

### 5.2 `Write` em `.claude/agents/<slug>.md`

```
Write(file_path=".claude/agents/<slug>.md", content=<conteudo>)
```

**Importante:** o hook `PreToolUse` em Write vai ler `.claude/rh-state.json` e bloquear se Stages 3 ou 4 não estiverem complete/approved. Se você ver `BLOCKED:` no stderr:

- **Não** tente reescrever path
- **Não** tente desabilitar hook
- **Volte** ao stage que falhou (a mensagem do hook diz qual)

### 5.3 Persistir no rh-state.json

```json
{
  "stages": {
    "5": {
      "status": "complete",
      "completed_at": "<now>"
    }
  },
  "current_stage": 6
}
```

### 5.4 Confirmar criação

```
✅ Agente criado: .claude/agents/<slug>.md

  📌 Frontmatter: name=<slug>, skills=<lista>, tools=<lista>
  📅 Pesquisado em <date> · Verifier verdict: pass
  📁 Trilha auditável: .claude/rh-state.json + .claude/rh-research/<slug>-<date>.json

  Pra testar: @<slug> <tarefa de exemplo>
```

---

## Stage 6 — Squad Workflow (opcional)

Mantém-se igual à v0.1.0 — ler `references/claudemd-merge.md`.

Após Stage 6 (ou pulado se `agent_count < 3`):

```json
{
  "stages": {
    "6": {"status": "complete" ou "skipped"}
  }
}
```

---

## Telemetria de violação

Se durante a sessão você vir `BLOCKED:` ou tiver que abortar um stage, o hook M3 já escreveu em `.claude/rh-violations.log`. Não delete esse log — é a evidência que permite a v0.3.0 endurecer mais ainda os pontos onde a v0.2.0 ainda deixa brecha.
