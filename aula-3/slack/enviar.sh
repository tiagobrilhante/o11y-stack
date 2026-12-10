#!/usr/bin/env bash
# Envia um arquivo de texto ao Slack. Uso: slack/enviar.sh analise.md
set -euo pipefail
pasta="$(cd "$(dirname "$0")/.." && pwd)"
arquivo="${1:?informe o arquivo com a análise}"
set -a; source "$pasta/.env"; set +a

# jq monta o JSON e escapa aspas e quebras de linha
jq -n --rawfile analise "$arquivo" --arg aluno "${GITHUB_USER:-aluno}" \
  '{text: ("🤖 *[" + $aluno + "] Análise do Copilot*\n\n" + $analise)}' |
  curl -sS --fail-with-body -X POST -H 'Content-type: application/json' --data @- "$SLACK_WEBHOOK_URL"
echo
