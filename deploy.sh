#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
PROFILE="${MINIKUBE_PROFILE:-fg-final}"
export MINIKUBE_PROFILE="$PROFILE"
command -v minikube >/dev/null
command -v python3 >/dev/null
mkdir -p .runtime evidence
chmod 700 .runtime
exec > >(tee -a evidence/deploy.log) 2>&1
printf 'Final project deployment started: %s\n' "$(date -u +%FT%TZ)"
minikube -p "$PROFILE" start --driver=docker --cpus=4 --memory=6500 --kubernetes-version=v1.35.0 --container-runtime=containerd
k() { minikube -p "$PROFILE" kubectl -- --context="$PROFILE" -n final-project "$@"; }
# Set SKIP_IMAGE_BUILD=1 only when final-jenkins:1 was already built in this cluster.
if [[ "${SKIP_IMAGE_BUILD:-0}" != 1 ]]; then
  minikube -p "$PROFILE" image build -t final-jenkins:1 -f jenkins/Dockerfile .
fi
for manifest in namespace.yaml pv.yaml pvc.yaml mysql-configmap.yaml service.yaml mysql-deployment.yaml nexus-deployment.yaml; do
  printf '\nApplying %s\n' "$manifest"
  k apply -f "$manifest"
done
k rollout status deployment/mysql --timeout=600s
k rollout status deployment/nexus --timeout=900s
python3 tools/bootstrap.py
printf '\nFinal resource checks\n'
k get configmaps
k get deployments
k get services
k get pods -o wide
k get pv,pvc
printf '\nFinal deployment and application checks succeeded.\n'
printf 'Open local access when needed: ./access.sh\n'
