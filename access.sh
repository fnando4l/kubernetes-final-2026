#!/usr/bin/env bash
set -euo pipefail
PROFILE="${MINIKUBE_PROFILE:-fg-final}"
k() { minikube -p "$PROFILE" kubectl -- --context="$PROFILE" -n final-project "$@"; }
children=()
trap 'kill "${children[@]}" 2>/dev/null || true' EXIT INT TERM
k port-forward --address=127.0.0.1 service/jenkins 18483:8080 & children+=("$!")
k port-forward --address=127.0.0.1 service/nexus 18481:8081 & children+=("$!")
k port-forward --address=127.0.0.1 service/webapp 18480:8080 & children+=("$!")
printf 'Jenkins: http://127.0.0.1:18483 | Nexus: http://127.0.0.1:18481 | App: http://127.0.0.1:18480\n'
printf 'Local credentials are in .runtime/credentials.json. Keep them private.\n'
wait
