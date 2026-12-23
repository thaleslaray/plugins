#!/usr/bin/env bash
# run-pesquisa.sh — wrapper isolado pra /pesquisa.
#
# Por que existe: invocar Skill(pesquisa) direto da skill /rh:contratar
# pode retornar o conteúdo do SKILL.md de /pesquisa ao LLM pai, e o LLM
# pai improvisa rodando perplexity_search manual (anti-pattern documentado
# na /pesquisa v3.1 — "executar internamente"). Esse wrapper força a
# pesquisa a rodar num subprocess isolado, captura output bruto, e
# devolve apenas o path do arquivo onde o LLM pai deve ler.
#
# Uso:
#   run-pesquisa.sh --slug <slug> --query-file <path> --output <path-json>
#
# Output:
#   - Sucesso: imprime "OK <output-path>" em stdout, exit 0
#   - Falha:   imprime "FAIL <razão>" em stderr, exit 1
#
# Estratégia de execução:
#   1. Lê query do --query-file
#   2. Tenta executar `claude -p` em subprocess isolado (sem herdar contexto)
#   3. Se `claude` CLI indisponível, sinaliza FAIL — LLM pai deve abortar
#      Stage 3 e avisar o aluno (NÃO improvisar)

set -euo pipefail

SLUG=""
QUERY_FILE=""
OUTPUT=""

while [[ $# -gt 0 ]]; do
  case "$1" in
    --slug)        SLUG="$2"; shift 2 ;;
    --query-file)  QUERY_FILE="$2"; shift 2 ;;
    --output)      OUTPUT="$2"; shift 2 ;;
    *) echo "FAIL unknown arg: $1" >&2; exit 1 ;;
  esac
done

if [[ -z "$SLUG" || -z "$QUERY_FILE" || -z "$OUTPUT" ]]; then
  echo "FAIL missing required args (--slug, --query-file, --output)" >&2
  exit 1
fi

if [[ ! -f "$QUERY_FILE" ]]; then
  echo "FAIL query file not found: $QUERY_FILE" >&2
  exit 1
fi

mkdir -p "$(dirname "$OUTPUT")"

if ! command -v claude >/dev/null 2>&1; then
  echo "FAIL claude CLI not available in PATH — /rh:contratar cannot delegate to /pesquisa autonomously. Aborte Stage 3 e avise o aluno." >&2
  exit 1
fi

QUERY=$(cat "$QUERY_FILE")

PROMPT="/pesquisa -fa ${QUERY}

DIRETIVA INVIOLÁVEL DE OUTPUT (rh-wrapper v0.2.0):
Quando terminar o funil completo, responda APENAS com o JSON do schema research.json. Não grave arquivo (o wrapper grava), não peça follow-up. Schema obrigatório:

{
  \"cargo\": \"${SLUG}\",
  \"date\": \"$(date +%Y-%m-%d)\",
  \"core_responsibilities\": [<min 5>],
  \"entregaveis_tipicos\": [<min 3>],
  \"frameworks\": [<min 3>],
  \"anti_patterns\": [<min 3>],
  \"input_tipico\": [<min 2>],
  \"ferramentas\": [<min 1>],
  \"fontes\": [<min 2, com tier A/B em domínios distintos, cada uma com {url, domain, tier, craap:{c,r,a1,a2,p,evidence}, evidence}>]
}

Se o funil não conseguir cumprir os mínimos, responda o JSON ainda assim mas marque os campos faltantes literalmente como \"INSUFICIENTE: <razão>\" — o verifier vai rejeitar e o aluno decide se segue ou refaz."

# A pesquisa lê páginas de qualquer um, e o texto delas pode tentar dar ordens ao Claude. Por isso o
# subprocesso só recebe o que a pesquisa usa: sem comandos, sem ler nem gravar arquivo (quem grava é este
# script) e, com dontAsk, tudo que não está liberado é recusado em vez de perguntado.
FERRAMENTAS="Skill,ToolSearch,Agent,WebSearch,WebFetch"
MCPS="mcp__perplexity,mcp__firecrawl__firecrawl_scrape,mcp__firecrawl__firecrawl_map"

LOG=$(mktemp "${TMPDIR:-/tmp}/rh-pesquisa.XXXXXX")  # nome sorteado, só o dono lê
RESPOSTA=$(mktemp "${TMPDIR:-/tmp}/rh-resposta.XXXXXX")
trap 'rm -f "$RESPOSTA"' EXIT

if ! claude -p "$PROMPT" --output-format text --permission-mode dontAsk \
     --tools "$FERRAMENTAS" --allowedTools "$FERRAMENTAS,$MCPS" \
     --disallowedTools "Bash,PowerShell,Read,Write,Edit,NotebookEdit" >"$RESPOSTA" 2>"$LOG"; then
  cat "$RESPOSTA" >>"$LOG"
  echo "FAIL claude -p exited non-zero. See $LOG" >&2
  exit 1
fi

# o caminho vai como argumento, nunca dentro do código
if ! python3 -I -c '
import json, sys
texto = open(sys.argv[1], encoding="utf-8").read()
dados = json.loads(texto[texto.index("{"):texto.rindex("}") + 1])
open(sys.argv[2], "w", encoding="utf-8").write(json.dumps(dados, ensure_ascii=False, indent=2) + "\n")
' "$RESPOSTA" "$OUTPUT" 2>/dev/null; then
  cat "$RESPOSTA" >>"$LOG"
  echo "FAIL /pesquisa não devolveu JSON válido. Veja $LOG" >&2
  exit 1
fi

rm -f "$LOG"
echo "OK $OUTPUT"
exit 0
