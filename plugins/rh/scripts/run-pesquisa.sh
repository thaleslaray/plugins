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

PROMPT="/pesquisa -f ${QUERY}

DIRETIVA INVIOLÁVEL DE OUTPUT (rh-wrapper v0.2.0):
Quando terminar o funil completo, escreva APENAS o JSON do schema research.json em ${OUTPUT}. Não imprima markdown na conversa, não peça follow-up. Schema obrigatório:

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

Se o funil não conseguir cumprir os mínimos, escreva o JSON ainda assim mas marque os campos faltantes literalmente como \"INSUFICIENTE: <razão>\" — o verifier vai rejeitar e o aluno decide se segue ou refaz."

if ! claude -p "$PROMPT" --output-format text --dangerously-skip-permissions >/tmp/rh-pesquisa-${SLUG}.log 2>&1; then
  echo "FAIL claude -p exited non-zero. See /tmp/rh-pesquisa-${SLUG}.log" >&2
  exit 1
fi

if [[ ! -f "$OUTPUT" ]]; then
  echo "FAIL /pesquisa não escreveu $OUTPUT. Log em /tmp/rh-pesquisa-${SLUG}.log" >&2
  exit 1
fi

if ! python3 -c "import json,sys; json.load(open('${OUTPUT}'))" 2>/dev/null; then
  echo "FAIL output não é JSON válido. Veja $OUTPUT e /tmp/rh-pesquisa-${SLUG}.log" >&2
  exit 1
fi

echo "OK $OUTPUT"
exit 0
