#!/usr/bin/env bash
# Ensure local Agent Workflow Monitor is running on 127.0.0.1 and open the browser
# directly to the repository + detected PR launch panel.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/../.." && pwd)"
REPO_NAME="$(basename "${REPO_ROOT}")"
SCAN_ROOT="$(dirname "${REPO_ROOT}")"

# Read optional non-secret config from gitignored .env.local
if [[ -f "${REPO_ROOT}/.env.local" ]]; then
  while IFS='=' read -r k v; do
    k="$(echo "${k}" | xargs 2>/dev/null || true)"
    case "${k}" in
      WORKFLOW_MONITOR_DIR|WORKFLOW_MONITOR_PORT)
        v="${v%\"}" ; v="${v#\"}" ; v="${v%\'}" ; v="${v#\'}"
        export "${k}=${v}"
        ;;
    esac
  done < <(grep -E '^[[:space:]]*(WORKFLOW_MONITOR_DIR|WORKFLOW_MONITOR_PORT)=' "${REPO_ROOT}/.env.local" 2>/dev/null || true)
fi

PORT="${WORKFLOW_MONITOR_PORT:-8765}"
PR_NUM=""
VERSION=""
NO_OPEN=0

while [[ $# -gt 0 ]]; do
  case "$1" in
    --pr) PR_NUM="$2"; shift 2 ;;
    --version) VERSION="$2"; shift 2 ;;
    --port) PORT="$2"; shift 2 ;;
    --no-open) NO_OPEN=1; shift ;;
    *) echo "Unknown argument: $1" >&2; exit 2 ;;
  esac
done

resolve_monitor_dir() {
  if [[ -n "${WORKFLOW_MONITOR_DIR:-}" && -f "${WORKFLOW_MONITOR_DIR}/server.py" ]]; then
    echo "${WORKFLOW_MONITOR_DIR}"
    return 0
  fi
  for cand in \
    "${SCAN_ROOT}/agent-workflow-monitor" \
    "${HOME}/Projects/agent-workflow-monitor" \
    "${HOME}/projects/agent-workflow-monitor"; do
    if [[ -f "${cand}/server.py" ]]; then
      echo "${cand}"
      return 0
    fi
  done
  return 1
}

is_monitor_up() {
  python3 - "$PORT" <<'PY' >/dev/null 2>&1
import sys, urllib.request
port = sys.argv[1]
with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/projects", timeout=1.5) as resp:
    sys.exit(0 if resp.status == 200 else 1)
PY
}

if ! is_monitor_up; then
  MONITOR_DIR="$(resolve_monitor_dir || true)"
  if [[ -z "${MONITOR_DIR}" ]]; then
    echo "ERROR: Could not locate agent-workflow-monitor/server.py. Set WORKFLOW_MONITOR_DIR in .env.local or clone zunsxl/agent-workflow-monitor beside this repo." >&2
    exit 1
  fi
  LOG_DIR="${REPO_ROOT}/Saved/Logs/orchestrator"
  mkdir -p "${LOG_DIR}"
  nohup python3 "${MONITOR_DIR}/server.py" \
    --host 127.0.0.1 \
    --port "${PORT}" \
    --scan-root "${SCAN_ROOT}" \
    >> "${LOG_DIR}/monitor.log" 2>&1 < /dev/null &
  disown 2>/dev/null || true

  for _ in $(seq 1 20); do
    if is_monitor_up; then
      break
    fi
    sleep 0.25
  done
  if ! is_monitor_up; then
    echo "ERROR: Agent Workflow Monitor failed to start on http://127.0.0.1:${PORT}. Check ${LOG_DIR}/monitor.log" >&2
    exit 1
  fi
fi

URL="http://localhost:${PORT}/?project=${REPO_NAME}"
if [[ -n "${PR_NUM}" ]]; then
  URL="${URL}&pr=${PR_NUM}"
fi
if [[ -n "${VERSION}" ]]; then
  URL="${URL}&version=${VERSION}"
fi

echo "Agent Workflow Monitor ready: ${URL}"

if [[ "${NO_OPEN}" -eq 0 ]]; then
  if command -v cmd.exe >/dev/null 2>&1; then
    cmd.exe /c start "" "${URL}" < /dev/null >/dev/null 2>&1 || true
  elif command -v xdg-open >/dev/null 2>&1; then
    xdg-open "${URL}" >/dev/null 2>&1 &
  fi
fi
