#!/usr/bin/env bash
# Install local Git pre-commit quality-gate hook without overriding Git LFS hooks.

set -euo pipefail

FORCE=0
if [[ $# -eq 1 && "$1" == "--force" ]]; then
  FORCE=1
elif [[ $# -gt 0 ]]; then
  echo "Usage: $0 [--force]" >&2
  exit 2
fi

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"

if ! git -C "${REPO_ROOT}" rev-parse --git-dir >/dev/null 2>&1; then
  echo "ERROR: ${REPO_ROOT} is not a Git repository." >&2
  exit 2
fi

CONFIGURED_HOOKS_PATH="$(git -C "${REPO_ROOT}" config --get core.hooksPath 2>/dev/null || true)"
if [[ -n "${CONFIGURED_HOOKS_PATH}" ]]; then
  echo "ERROR: core.hooksPath is configured ('${CONFIGURED_HOOKS_PATH}'). Refusing to overwrite hooks in an externally configured directory." >&2
  exit 2
fi

GIT_COMMON_DIR="$(git -C "${REPO_ROOT}" rev-parse --path-format=absolute --git-common-dir)"
HOOKS_DIR="${GIT_COMMON_DIR}/hooks"
if [[ -L "${HOOKS_DIR}" ]]; then
  echo "ERROR: Refusing to install into symlinked hooks directory: ${HOOKS_DIR}" >&2
  exit 2
fi
mkdir -p "${HOOKS_DIR}"
HOOK_PATH="${HOOKS_DIR}/pre-commit"

MANAGED_MARKER="# Managed-By: tools/install-git-hooks.sh"
if [[ -e "${HOOK_PATH}" || -L "${HOOK_PATH}" ]]; then
  if [[ -L "${HOOK_PATH}" ]] || ! grep -Fq "${MANAGED_MARKER}" "${HOOK_PATH}" 2>/dev/null; then
    if (( FORCE == 0 )); then
      echo "ERROR: Existing unmanaged pre-commit hook at ${HOOK_PATH}. Refusing to overwrite (pass --force to replace)." >&2
      exit 2
    fi
  fi
fi

TMP_HOOK="$(mktemp "${HOOKS_DIR}/.pre-commit.XXXXXX")"
trap 'rm -f -- "${TMP_HOOK}"' EXIT

cat <<'EOF' > "${TMP_HOOK}"
#!/usr/bin/env bash
# Managed-By: tools/install-git-hooks.sh
# Pre-commit deterministic security-privacy & quality-gates check.

set -euo pipefail

REPO_ROOT="$(git rev-parse --show-toplevel)"
cd "${REPO_ROOT}"

PYTHON_BIN=""
if [[ -x "${REPO_ROOT}/.venv/bin/python" ]]; then
  PYTHON_BIN="${REPO_ROOT}/.venv/bin/python"
elif [[ -x "${REPO_ROOT}/.venv/Scripts/python.exe" ]]; then
  PYTHON_BIN="${REPO_ROOT}/.venv/Scripts/python.exe"
elif command -v python3 >/dev/null 2>&1; then
  PYTHON_BIN="$(command -v python3)"
elif command -v python >/dev/null 2>&1; then
  PYTHON_BIN="$(command -v python)"
else
  echo "ERROR: Python 3 not found for quality-gates pre-commit hook." >&2
  exit 2
fi

mapfile -d '' -t STAGED_FILES < <(git -c core.quotepath=false diff --cached --name-only --no-renames -z --diff-filter=ACMR)
wait "$!"
mapfile -d '' -t DELETED_FILES < <(git -c core.quotepath=false diff --cached --name-only --no-renames -z --diff-filter=D)
wait "$!"
if [[ ${#STAGED_FILES[@]} -eq 0 && ${#DELETED_FILES[@]} -eq 0 ]]; then
  exit 0
fi

# Clear Git hook environment variables so temp-repo unit tests cannot write into the real staged index.
unset GIT_DIR GIT_WORK_TREE GIT_INDEX_FILE GIT_PREFIX GIT_COMMON_DIR

if [[ ${#STAGED_FILES[@]} -gt 0 ]]; then
  GATE_PATHS=()
  for f in "${STAGED_FILES[@]}"; do
    if [[ "${f}" == -* ]]; then
      GATE_PATHS+=("./${f}")
    else
      GATE_PATHS+=("${f}")
    fi
  done

  "${PYTHON_BIN}" quality-gates/run_gates.py \
    repo-hygiene config-integrity security-privacy python-quality ue5-cpp-safety \
    --repo "${REPO_ROOT}" \
    --jobs auto \
    --paths "${GATE_PATHS[@]}"
fi

RUN_DELETE_INTEGRITY=0
for f in "${DELETED_FILES[@]}"; do
  case "${f}" in
    VERSION|TheWindsOfMurim.uproject|Config/*|Build/Notices/*|.agents/*|.claude/*|Source/*)
      RUN_DELETE_INTEGRITY=1
      ;;
  esac
done

if (( RUN_DELETE_INTEGRITY == 1 )); then
  "${PYTHON_BIN}" quality-gates/run_gates.py \
    repo-hygiene config-integrity \
    --repo "${REPO_ROOT}" \
    --jobs auto
fi

RUN_QG_TESTS=0
RUN_AGENT_TESTS=0
for f in "${STAGED_FILES[@]}" "${DELETED_FILES[@]}"; do
  if [[ "${f}" == quality-gates/* ]]; then
    RUN_QG_TESTS=1
  elif [[ "${f}" == .agents/* || "${f}" == .claude/* || "${f}" == .github/workflows/issues-pipeline-trigger.yml ]]; then
    RUN_AGENT_TESTS=1
  fi
done

if (( RUN_QG_TESTS == 1 )); then
  "${PYTHON_BIN}" -m unittest discover -s quality-gates/tests -q
fi
if (( RUN_AGENT_TESTS == 1 )); then
  "${PYTHON_BIN}" -m unittest discover -s .agents/skills/issues-pipeline/scripts -q
  "${PYTHON_BIN}" -m unittest discover -s .agents/skills/release-pipeline/scripts -q
  "${PYTHON_BIN}" -m unittest discover -s .agents/skills/workflow/scripts -q
fi
EOF

chmod +x "${TMP_HOOK}"
mv -fT "${TMP_HOOK}" "${HOOK_PATH}"
trap - EXIT
echo "Installed pre-commit quality-gate hook at ${HOOK_PATH}"
