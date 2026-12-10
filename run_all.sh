#!/usr/bin/env bash

set -euo pipefail

if [[ "${1:-}" == "experiment" ]]; then
    shift
    exec python3 /app/scripts/run_experiments.py "$@"
fi

if [[ "${1:-}" == "analyze" ]]; then
    shift
    exec python3 /app/scripts/analyze_results.py "$@"
fi

echo "Starting os-ken controller on 0.0.0.0:6653..."
python3 /app/osken_manager.py --ofp-tcp-listen-port=6653 priority_ryu_controller &
CONTROLLER_PID=$!

cleanup() {
    kill "${CONTROLLER_PID}" 2>/dev/null || true
    wait "${CONTROLLER_PID}" 2>/dev/null || true
}

trap cleanup EXIT INT TERM

echo "Controller PID=${CONTROLLER_PID}"

TOPOLOGY_ARGS=()
case "${QOS_ENABLED:-0}" in
    1|true|TRUE|yes|YES|on|ON) TOPOLOGY_ARGS+=(--qos) ;;
esac

python3 /app/ryu_topo.py "${TOPOLOGY_ARGS[@]}"
