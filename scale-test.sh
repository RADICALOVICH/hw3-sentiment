#!/usr/bin/env bash
set -euo pipefail
source "$(dirname "$0")/env.sh"

snapshot() {
    date '+%Y-%m-%d %H:%M:%S %Z'
    k -n hw3 get hpa sentiment
    k -n hw3 get deployment sentiment
}
snapshot
read -r replicas ready < <(k -n hw3 get deployment sentiment \
    -o 'jsonpath={.spec.replicas}{" "}{.status.readyReplicas}{"\n"}')
if [[ "$replicas/$ready" != 3/3 ]]; then
    printf 'Wait until the baseline is 3/3 ready replicas.\n' >&2
    exit 1
fi
python3 demo/load.py --port "$HW3_INGRESS_PORT" \
    --seconds "${HW3_LOAD_SECONDS:-130}" --workers "${HW3_LOAD_WORKERS:-24}" &
load_pid=$!
trap 'kill "$load_pid" 2>/dev/null || true' EXIT
trap 'exit 130' INT TERM
scaled=0
was_ready=0
while kill -0 "$load_pid" 2>/dev/null; do
    sleep 10
    snapshot
    read -r replicas ready < <(k -n hw3 get deployment sentiment \
        -o 'jsonpath={.spec.replicas}{" "}{.status.readyReplicas}{"\n"}')
    (( replicas > 3 )) && scaled=$replicas
    (( ready > 3 )) && was_ready=$ready
done
wait "$load_pid"
if (( scaled <= 3 || was_ready <= 3 )); then
    printf 'HPA scale-out with ready replicas was not observed.\n' >&2
    exit 1
fi
printf '\nLoad stopped. Waiting for scale-down to three replicas.\n'
for (( attempt=0; attempt<30; attempt++ )); do
    snapshot
    read -r replicas ready < <(k -n hw3 get deployment sentiment \
        -o 'jsonpath={.spec.replicas}{" "}{.status.readyReplicas}{"\n"}')
    if [[ "$replicas/$ready" == 3/3 ]]; then
        printf 'Verified HPA scale-out and recovery.\n'
        k -n hw3 get events --field-selector involvedObject.kind=HorizontalPodAutoscaler,involvedObject.name=sentiment
        exit 0
    fi
    sleep 10
done
printf 'HPA did not return to three ready replicas within the observation window.\n' >&2
exit 1
