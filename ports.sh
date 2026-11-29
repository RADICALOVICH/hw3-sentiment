#!/usr/bin/env bash
set -euo pipefail
source "$(dirname "$0")/env.sh"

pids=()
cleanup() {
    if (( ${#pids[@]} > 0 )); then
        kill "${pids[@]}" 2>/dev/null || true
        wait "${pids[@]}" 2>/dev/null || true
    fi
}
trap cleanup EXIT
trap 'exit 0' INT TERM
forward() {
    kubectl --context hw3-sentiment -n "$1" port-forward --address 127.0.0.1 "$2" "$3" &
    pids+=("$!")
}
forward hw3-ingress svc/traefik "$HW3_INGRESS_PORT:80"
forward hw3-monitoring svc/hw3-monitoring-grafana "$HW3_GRAFANA_PORT:80"
forward hw3-monitoring svc/hw3-monitoring-kube-promet-prometheus "$HW3_PROMETHEUS_PORT:9090"

# Stop the companion forwards if any child exits. Compatible with macOS Bash 3.
while :; do
    for pid in "${pids[@]}"; do
        kill -0 "$pid" 2>/dev/null || exit 1
    done
    sleep 1
done
