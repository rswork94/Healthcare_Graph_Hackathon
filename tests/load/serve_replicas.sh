#!/usr/bin/env bash
# Start N replicas of the API in mock mode for a load test, the way Azure Container Apps runs N
# replicas behind its ingress: one process each, each with its own var/ directory (SRE ladder,
# telemetry and incidents are per replica, as in the deployment; the caches are shared through
# Redis when HCGRAPH_REDIS_URL is set). k6 and JMeter spread their users over the replicas
# (BASE_URL with several origins; -Jreplicas for JMeter).
#
# Usage: tests/load/serve_replicas.sh [replicas] [first port] [scratch dir]
#   defaults: 4 replicas on 8101..8104, scratch /tmp/hcgraph-load
# Environment: HCGRAPH_MOCK_LLM_LATENCY_MS (default 2500), the simulated model answer time;
#   HCGRAPH_REDIS_URL (optional), one Redis every replica shares for its caches. Its database is
#   flushed first so each run starts cold. Unset, each replica keeps an in-process cache.
#
# The replicas share one key file. Three test keys are created with `hcgraph key create` and
# written (mode 0600) to <scratch>/keys.env as KEY_HOSP_ALPHA, KEY_HOSP_BETA and KEY_OPERATOR for k6
# and the collectors, and to <scratch>/keys.properties for JMeter. The load targets in the Makefile
# read them. They exist only while the replicas run: Ctrl-C stops all and deletes them.
set -euo pipefail

replicas=${1:-4}
first_port=${2:-8101}
scratch=${3:-/tmp/hcgraph-load}
latency_ms=${HCGRAPH_MOCK_LLM_LATENCY_MS:-2500}
keys_file="$scratch/api_keys.yaml"
keys_env="$scratch/keys.env"
keys_props="$scratch/keys.properties"

mkdir -p "$scratch"
if [[ -n "${HCGRAPH_REDIS_URL:-}" ]]; then
  redis-cli -u "$HCGRAPH_REDIS_URL" ping >/dev/null 2>&1 ||
    { echo "no Redis at $HCGRAPH_REDIS_URL: run make redis-up, or set LOAD_REDIS_URL= for in-process caches" >&2; exit 1; }
  redis-cli -u "$HCGRAPH_REDIS_URL" flushdb >/dev/null
  export HCGRAPH_REDIS_URL
  cache="one shared Redis"
else
  unset HCGRAPH_REDIS_URL
  cache="in process per replica"
fi
rm -f "$keys_file" "$keys_env" "$keys_props"
rm -rf "$scratch"/replica-* "$scratch/cli-var"

export HCGRAPH_ENV_FILE= HCGRAPH_MOCK_LLM=true HCGRAPH_MOCK_LLM_LATENCY_MS="$latency_ms"
export HCGRAPH_LOAD_PROFILE=load_test HCGRAPH_DEMO_MODE=false HCGRAPH_API_KEYS_FILE="$keys_file"

new_key() { # tenant role label -> prints the key, or fails
  local out key
  out=$(HCGRAPH_VAR_DIR="$scratch/cli-var" .venv/bin/hcgraph key create --tenant "$1" --role "$2" --label "$3")
  key=$(sed -n 's/^key    : //p' <<<"$out")
  [[ -n "$key" ]] || { echo "could not create a $2 key for $1" >&2; exit 1; }
  echo "$key"
}
alpha=$(new_key hosp_alpha viewer load:alpha_viewer)
beta=$(new_key hosp_beta viewer load:beta_viewer)
operator=$(new_key hosp_alpha operator load:operator)
umask 077
printf 'export KEY_HOSP_ALPHA=%s\nexport KEY_HOSP_BETA=%s\nexport KEY_OPERATOR=%s\n' \
  "$alpha" "$beta" "$operator" >"$keys_env"
printf 'key_hosp_alpha=%s\nkey_hosp_beta=%s\n' "$alpha" "$beta" >"$keys_props"
umask 022

pids=()
stop() {
  trap - EXIT INT TERM
  kill "${pids[@]}" 2>/dev/null || true
  wait 2>/dev/null || true
  rm -f "$keys_file" "$keys_env" "$keys_props"
}
trap stop EXIT INT TERM

urls=()
for ((i = 0; i < replicas; i++)); do
  port=$((first_port + i))
  dir="$scratch/replica-$port"
  mkdir -p "$dir"
  HCGRAPH_VAR_DIR="$dir/var" .venv/bin/hcgraph serve --port "$port" >"$dir/server.log" 2>&1 &
  pids+=($!)
  urls+=("http://127.0.0.1:$port")
done

for url in "${urls[@]}"; do
  for _ in $(seq 1 180); do
    if curl -fs "$url/readyz" >/dev/null 2>&1; then
      break
    fi
    sleep 1
  done
  curl -fs "$url/readyz" >/dev/null || { echo "$url did not become ready; see $scratch/replica-*/server.log" >&2; exit 1; }
done

joined=$(IFS=,; echo "${urls[*]}")
echo "ready: $replicas replica(s) at $joined (mock model, ${latency_ms} ms simulated latency, caches: $cache)"
echo "keys:  $keys_env and $keys_props; logs: $scratch/replica-*/server.log; Ctrl-C stops them"
wait
