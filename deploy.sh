#!/usr/bin/env bash
set -euo pipefail
source "$(dirname "$0")/env.sh"

minikube version
mk start --driver=docker --cpus=4 --memory="${HW3_MEMORY:-4608mb}" \
    --nodes=2 --kubernetes-version=v1.35.2
k wait --for=condition=Ready nodes --all --timeout=240s
mk addons enable metrics-server

./build.sh
mk image load hw3-sentiment:1.0.0 --overwrite=true
k apply -f k8s/namespace.yaml
helm upgrade --install traefik oci://ghcr.io/traefik/helm/traefik \
    --version 37.4.0 --kube-context hw3-sentiment --namespace hw3-ingress \
    --create-namespace -f monitoring/traefik-values.yaml --wait --timeout 6m
k apply -f k8s/app.yaml
k -n hw3 rollout restart deployment/sentiment
k -n hw3 rollout status deployment/sentiment --timeout=240s

helm repo add prometheus-community https://prometheus-community.github.io/helm-charts --force-update
helm upgrade --install hw3-monitoring prometheus-community/kube-prometheus-stack \
    --version 94.2.2 --kube-context hw3-sentiment --namespace hw3-monitoring \
    --create-namespace -f monitoring/prometheus-values.yaml --wait --timeout 8m
k -n hw3-monitoring create configmap sentiment-dashboard \
    --from-file=sentiment.json=monitoring/dashboard.json --dry-run=client -o yaml |
    k label --local -f - grafana_dashboard=1 -o yaml |
    k apply -f -
k apply -f k8s/pod-monitor.yaml
k wait --for=condition=Available apiservice/v1beta1.metrics.k8s.io --timeout=240s
k -n hw3 get deployment,pods,svc,ingress,hpa
