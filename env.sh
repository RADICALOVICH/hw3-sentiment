#!/usr/bin/env bash
# Shared by the project scripts.
cd "$(dirname "${BASH_SOURCE[0]}")"
HW3_STATE_DIR=${HW3_STATE_DIR:-/tmp/hw3-sentiment}
mkdir -p "$HW3_STATE_DIR/minikube"
export MINIKUBE_HOME="$HW3_STATE_DIR/minikube"
export KUBECONFIG="$HW3_STATE_DIR/kubeconfig"
export PATH="$HW3_STATE_DIR/bin:$PATH"
export HELM_CONFIG_HOME="$HW3_STATE_DIR/helm-config"
export HELM_CACHE_HOME="$HW3_STATE_DIR/helm-cache"
export HELM_DATA_HOME="$HW3_STATE_DIR/helm-data"
export HW3_INGRESS_PORT=${HW3_INGRESS_PORT:-18088}
export HW3_GRAFANA_PORT=${HW3_GRAFANA_PORT:-13003}
export HW3_PROMETHEUS_PORT=${HW3_PROMETHEUS_PORT:-19093}

k() { kubectl --context hw3-sentiment "$@"; }
mk() { minikube -p hw3-sentiment "$@"; }
