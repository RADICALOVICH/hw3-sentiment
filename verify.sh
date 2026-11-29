#!/usr/bin/env bash
set -euo pipefail
source "$(dirname "$0")/env.sh"

k -n hw3 get deployment,pods,svc,ingress,hpa
python3 demo/verify.py --ingress-port "$HW3_INGRESS_PORT" \
    --prometheus-port "$HW3_PROMETHEUS_PORT" \
    --prometheus-timeout "${HW3_METRICS_TIMEOUT:-120}"
