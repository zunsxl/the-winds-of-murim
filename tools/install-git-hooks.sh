#!/usr/bin/env bash
# Install local Git pre-commit quality-gate hook without overriding Git LFS hooks.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
HOOK_PATH="${REPO_ROOT}/.git/hooks/pre-commit"

if [[ ! -d "${REPO_ROOT}/.git/hooks" ]]; then
  echo "ERROR: .git/hooks not found under ${REPO_ROOT}" >&2
  exit 2
fi

cat <<'EOF' > "${HOOK_PATH}"
#!/usr/bin/env bash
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

mapfile -t STAGED_FILES < <(git diff --cached --name-only --diff-filter=ACMR)
if [[ ${#STAGED_FILES[@]} -eq 0 ]]; then
  exit 0
fi

"${PYTHON_BIN}" quality-gates/run_gates.py security-privacy \
  --repo "${REPO_ROOT}" \
  --paths "${STAGED_FILES[@]}"

for f in "${STAGED_FILES[@]}"; do
  if [[ "${f}" == quality-gates/* ]]; then
    "${PYTHON_BIN}" -m unittest discover -s quality-gates/tests -v
    break
  fi
done
EOF

chmod +x "${HOOK_PATH}"
echo "Installed pre-commit quality-gate hook at .git/hooks/pre-commit"
