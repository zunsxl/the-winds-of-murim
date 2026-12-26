#!/usr/bin/env bash
# SHA-stamped focused and full verification wrapper for The Winds of Murim.
# See quality-gates/README.md.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
cd "${REPO_ROOT}"

# Load optional machine-local binary path overrides (never committed)
if [[ -f "${REPO_ROOT}/.env.local" ]]; then
  set -a
  # shellcheck disable=SC1091
  source "${REPO_ROOT}/.env.local"
  set +a
fi

# Resolve Python interpreter (.env.local PYTHON_VENV -> .venv -> python3 -> python)
resolve_python() {
  if [[ -n "${PYTHON_VENV:-}" && -x "${PYTHON_VENV}" ]]; then
    printf '%s\n' "${PYTHON_VENV}"
    return 0
  fi
  if [[ -x "${REPO_ROOT}/.venv/bin/python" ]]; then
    printf '%s\n' "${REPO_ROOT}/.venv/bin/python"
    return 0
  fi
  if [[ -x "${REPO_ROOT}/.venv/Scripts/python.exe" ]]; then
    printf '%s\n' "${REPO_ROOT}/.venv/Scripts/python.exe"
    return 0
  fi
  if command -v python3 >/dev/null 2>&1; then
    command -v python3
    return 0
  fi
  if command -v python >/dev/null 2>&1; then
    command -v python
    return 0
  fi
  echo "ERROR: Python 3.11+ not found. Create .venv or set PYTHON_VENV in .env.local." >&2
  return 2
}

SUITE=""
FILTER=""
SPEC_PATH=""
BASE_REF=""
HEAD_REF="HEAD"
USE_MIRROR="${TWOM_USE_WIN_MIRROR:-0}"
NO_BATCH=0
CANDIDATE_MODE=0
STRICT_BASELINE=0
TIER_HOST=""
JOIN_EVIDENCE=0
SMOKE_MODE=0
UE_PLAYTEST_CONFIG="${UE_PLAYTEST_CONFIG:-Development}"

usage() {
  cat <<'EOF'
Usage: bash tools/verify-all.sh --suite <name> [options]

Suites:
  gates     Run deterministic quality-gates unit tests and repo security/code checks
  core      Run headless MurimCore C++ tests (T-CORE-*) and core quality gates
  engine    Run UE5 Automation / Functional tests (T-ENG-*) via UnrealEditor-Cmd
  art       Run staging art lint (LINT-ART-*) and art-quality gate
  playtest  Run packaged Test-build scripted playtests (PT-*)
  all       Run all verification suites sequentially

Options:
  --filter <expr>   Optional test filter expression (default: Murim)
  --spec <path>     Optional spec path (product spec docs/specs/vX.Y.Z.md or technical spec docs/specs/vX.Y.Z-technical-spec.md)
  --base <sha>      Optional base git revision for diff-scoped gates
  --head <sha>      Optional head git revision (default: HEAD)
  --use-mirror      Sync worktree to TWOM_WIN_MIRROR_DIR and run UE5 on local NTFS
  --no-batch        Disable batch playtest execution in run_playtests.py
  --candidate       Forward --candidate to run_playtests.py (allow unbaselined new captures)
  --strict-baseline Forward --strict-baseline to run_playtests.py
  --tier-host <h>     Forward --tier-host <epic|low> to run_playtests.py
  --join-evidence     Forward --join-evidence to run_playtests.py
  --smoke             Forward --smoke fast playtest tier (PT-30 + diff-scoped routes)
  -h, --help          Show this help
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --suite)
      SUITE="${2:-}"
      shift 2
      ;;
    --filter)
      FILTER="${2:-}"
      shift 2
      ;;
    --spec)
      SPEC_PATH="${2:-}"
      shift 2
      ;;
    --base)
      BASE_REF="${2:-}"
      shift 2
      ;;
    --head)
      HEAD_REF="${2:-}"
      shift 2
      ;;
    --use-mirror)
      USE_MIRROR="1"
      shift
      ;;
    --no-batch)
      NO_BATCH=1
      shift
      ;;
    --candidate)
      CANDIDATE_MODE=1
      shift
      ;;
    --strict-baseline)
      STRICT_BASELINE=1
      shift
      ;;
    --tier-host)
      TIER_HOST="${2:-}"
      shift 2
      ;;
    --join-evidence)
      JOIN_EVIDENCE=1
      shift
      ;;
    --smoke)
      SMOKE_MODE=1
      shift
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      echo "ERROR: Unknown argument: $1" >&2
      usage >&2
      exit 2
      ;;
  esac
done

if [[ -z "${SUITE}" ]]; then
  echo "ERROR: --suite is required." >&2
  usage >&2
  exit 2
fi

# Convert POSIX path to Windows path when invoking Windows .exe tools from WSL2
to_ue_path() {
  local target_path="$1"
  if [[ "${UE_EDITOR_CMD:-}" == *.exe ]] && command -v wslpath >/dev/null 2>&1; then
    wslpath -w "${target_path}"
  else
    printf '%s\n' "${target_path}"
  fi
}

# A pass must stand for the source on disk. build_cpp.py leaves the receipt that ties the modules to it.
require_compiled_source() {
  local tree="$1"
  if ! "${PYTHON_BIN}" "${REPO_ROOT}/tools/shuangjin/engine/compiled.py" "${tree}" >&2; then
    echo "BLOCKED: the engine tests would run modules that were not compiled from this source." >&2
    return 2
  fi
}

# Run UE5 Automation tests; supports warm NTFS build mirror (TWOM_WIN_MIRROR_DIR) and shared DDC
# (TWOM_UE_DDC_DIR), falling back to temporary pushd drive mapping on WSL2 UNC paths.
run_ue_automation_tests() {
  local test_filter="$1"
  if [[ ! "${test_filter}" =~ ^[A-Za-z0-9_.*+\ -]+$ ]]; then
    echo "ERROR: Invalid characters in --filter '${test_filter}'." >&2
    return 2
  fi
  local ddc_win=""
  if [[ -n "${TWOM_UE_DDC_DIR:-}" ]]; then
    if [[ "${TWOM_UE_DDC_DIR}" =~ ^[A-Za-z]:[/\\] ]]; then
      ddc_win="${TWOM_UE_DDC_DIR//\//\\}"
    elif command -v wslpath >/dev/null 2>&1; then
      ddc_win="$(wslpath -w "${TWOM_UE_DDC_DIR}")"
    else
      ddc_win="${TWOM_UE_DDC_DIR}"
    fi
  fi
  if [[ "${UE_EDITOR_CMD:-}" == *.exe ]] && command -v wslpath >/dev/null 2>&1; then
    local win_ue_cmd
    win_ue_cmd="$(wslpath -w "${UE_EDITOR_CMD}")"
    if [[ "${USE_MIRROR}" == "1" && -n "${TWOM_WIN_MIRROR_DIR:-}" && -x "${REPO_ROOT}/tools/sync_win_mirror.sh" ]]; then
      bash "${REPO_ROOT}/tools/sync_win_mirror.sh" push --worktree "${REPO_ROOT}" --mirror "${TWOM_WIN_MIRROR_DIR}"
      require_compiled_source "$(wslpath -u "${TWOM_WIN_MIRROR_DIR}")" || return 2
      local mirror_win="${TWOM_WIN_MIRROR_DIR//\//\\}"
      local wslenv_vars="MURIM_UE_CMD:MURIM_TEST_FILTER:MURIM_UPROJECT"
      if [[ -n "${ddc_win}" ]]; then
        wslenv_vars="${wslenv_vars}:UE-LocalDataCachePath"
      fi
      UE_LOCAL_DDC="${ddc_win}" \
      MURIM_UE_CMD="${win_ue_cmd}" \
      MURIM_TEST_FILTER="${test_filter}" \
      MURIM_UPROJECT="${mirror_win}\\TheWindsOfMurim.uproject" \
      WSLENV="${wslenv_vars}" \
      env ${ddc_win:+"UE-LocalDataCachePath=${ddc_win}"} \
      powershell.exe -NoProfile -NonInteractive -Command \
        '& $env:MURIM_UE_CMD $env:MURIM_UPROJECT "-ExecCmds=Automation RunTests $env:MURIM_TEST_FILTER; Quit" "-TestExit=Automation Test Queue Empty" -unattended -nullrhi -nosound -nosplash -stdout; exit $LASTEXITCODE' < /dev/null
      return $?
    fi
    require_compiled_source "${REPO_ROOT}" || return 2
    local win_repo
    win_repo="$(wslpath -w "${REPO_ROOT}")"
    if [[ "${win_repo}" == \\\\* ]]; then
      local wslenv_vars="MURIM_WIN_REPO:MURIM_UE_CMD:MURIM_TEST_FILTER"
      if [[ -n "${ddc_win}" ]]; then
        wslenv_vars="${wslenv_vars}:UE-LocalDataCachePath"
      fi
      MURIM_WIN_REPO="${win_repo}" \
      MURIM_UE_CMD="${win_ue_cmd}" \
      MURIM_TEST_FILTER="${test_filter}" \
      WSLENV="${wslenv_vars}" \
      env ${ddc_win:+"UE-LocalDataCachePath=${ddc_win}"} \
      powershell.exe -NoProfile -NonInteractive -Command \
        'cmd.exe /v:on /c "pushd ""%MURIM_WIN_REPO%"" && ""%MURIM_UE_CMD%"" !CD!\TheWindsOfMurim.uproject ""-ExecCmds=Automation RunTests %MURIM_TEST_FILTER%; Quit"" ""-TestExit=Automation Test Queue Empty"" -unattended -nullrhi -nosound -nosplash -stdout & set RC=!ERRORLEVEL! & popd & exit /b !RC!"' < /dev/null
      return $?
    fi
  fi
  require_compiled_source "${REPO_ROOT}" || return 2
  local uproject_arg
  uproject_arg="$(to_ue_path "${REPO_ROOT}/TheWindsOfMurim.uproject")"
  env ${ddc_win:+"UE-LocalDataCachePath=${ddc_win}"} \
  "${UE_EDITOR_CMD}" "${uproject_arg}" \
    "-ExecCmds=Automation RunTests ${test_filter}; Quit" \
    -TestExit="Automation Test Queue Empty" \
    -unattended -nullrhi -nosound -nosplash -stdout < /dev/null
}

PYTHON_BIN="$(resolve_python)"
HEAD_SHA="$(git rev-parse --short HEAD 2>/dev/null || echo 'no-git')"
echo "=== The Winds of Murim Verification ==="
echo "Suite:  ${SUITE}"
echo "Commit: ${HEAD_SHA}"
echo "Python: ${PYTHON_BIN}"

stage_release_notices() {
  local target_root="$1"
  if [[ -z "${target_root}" ]]; then
    echo "ERROR: stage_release_notices requires a target root directory." >&2
    return 2
  fi
  if [[ ! -f "${REPO_ROOT}/Build/Notices/NOTICES.txt" ]] || [[ ! -d "${REPO_ROOT}/Build/Notices/ThirdPartyNotices" ]]; then
    echo "ERROR: Build/Notices/NOTICES.txt or ThirdPartyNotices/ missing." >&2
    return 2
  fi
  mkdir -p "${target_root}/ThirdPartyNotices"
  cp -f "${REPO_ROOT}/Build/Notices/NOTICES.txt" "${target_root}/NOTICES.txt"
  cp -rf "${REPO_ROOT}/Build/Notices/ThirdPartyNotices/." "${target_root}/ThirdPartyNotices/"
}

run_gates_suite() {
  echo ""
  echo "--- [gates] Quality Gate, Issues Pipeline and Release Pipeline Unit Tests ---"
  "${PYTHON_BIN}" -m unittest discover -s quality-gates/tests -v
  "${PYTHON_BIN}" -m unittest discover -s .agents/skills/issues-pipeline/scripts -v
  "${PYTHON_BIN}" -m unittest discover -s .agents/skills/release-pipeline/scripts -v
  "${PYTHON_BIN}" -m unittest discover -s .agents/skills/workflow/scripts -v

  if [[ -f "${REPO_ROOT}/tools/art/verify_release_notices.py" ]]; then
    echo ""
    echo "--- [gates] Release Notice Gate Unit Tests (T-TOOL-06) ---"
    "${PYTHON_BIN}" -m unittest "${REPO_ROOT}/tools/art/verify_release_notices.py" -v
  fi

  if [[ -d "${REPO_ROOT}/tests/playtest/evidence" ]]; then
    echo ""
    echo "--- [gates] Playtest Evidence Validator Unit Tests (T-TOOL-09) ---"
    "${PYTHON_BIN}" -m unittest discover -s "${REPO_ROOT}/tests/playtest/evidence" -v
  fi

  echo ""
  echo "--- [gates] Parallel Deterministic Release Pipeline Gates ---"
  local fast_gates=(
    repo-hygiene
    config-integrity
    security-privacy
    python-quality
    ue5-cpp-safety
    code-quality
    correctness-maintainability
    data-integrity
  )
  if [[ -n "${BASE_REF}" ]]; then
    "${PYTHON_BIN}" quality-gates/run_gates.py "${fast_gates[@]}" test-impact \
      --repo "${REPO_ROOT}" --base "${BASE_REF}" --head "${HEAD_REF}" --jobs auto
  else
    "${PYTHON_BIN}" quality-gates/run_gates.py "${fast_gates[@]}" \
      --repo "${REPO_ROOT}" --jobs auto
  fi

  if [[ -n "${SPEC_PATH}" ]]; then
    echo ""
    echo "--- [gates] Spec Gates (${SPEC_PATH}) ---"
    if [[ "${SPEC_PATH}" == *-technical-spec.md || "${SPEC_PATH}" == *-technical.md ]]; then
      "${PYTHON_BIN}" quality-gates/run_gates.py requirements-architecture security-privacy \
        --repo "${REPO_ROOT}" --spec "${SPEC_PATH}" --jobs auto
    else
      "${PYTHON_BIN}" quality-gates/run_gates.py product-spec art-inventory \
        --repo "${REPO_ROOT}" --spec "${SPEC_PATH}" --jobs auto
    fi
  fi
}

run_core_suite() {
  echo ""
  echo "--- [core] Core Code Quality & Correctness Gates ---"
  local gate_args=(--repo "${REPO_ROOT}")
  if [[ -n "${BASE_REF}" ]]; then
    gate_args+=(--base "${BASE_REF}" --head "${HEAD_REF}")
  fi
  if [[ -n "${SPEC_PATH}" ]]; then
    gate_args+=(--spec "${SPEC_PATH}")
  fi
  "${PYTHON_BIN}" quality-gates/run_gates.py code-quality correctness-maintainability --run-tests "${gate_args[@]}"

  # Prefer headless native MurimCore C++ test runner (avoids multi-minute UE5 boot) when present.
  if [[ -d "${REPO_ROOT}/tests/core" && -x "${REPO_ROOT}/tests/core/run_core_tests.sh" ]]; then
    local core_args=()
    if [[ -n "${FILTER}" ]]; then
      core_args=(--filter "${FILTER}")
    fi
    echo ""
    echo "--- [core] Native Headless MurimCore C++ Tests ---"
    bash "${REPO_ROOT}/tests/core/run_core_tests.sh" "${core_args[@]}"
  elif [[ -x "${REPO_ROOT}/Binaries/Win64/MurimCoreTests.exe" ]]; then
    echo ""
    echo "--- [core] Native Headless MurimCoreTests.exe ---"
    "${REPO_ROOT}/Binaries/Win64/MurimCoreTests.exe" ${FILTER:+--filter="${FILTER}"}
  elif [[ -x "${REPO_ROOT}/Binaries/Linux/MurimCoreTests" ]]; then
    echo ""
    echo "--- [core] Native Headless MurimCoreTests ---"
    "${REPO_ROOT}/Binaries/Linux/MurimCoreTests" ${FILTER:+--filter="${FILTER}"}
  elif [[ -f "${REPO_ROOT}/TheWindsOfMurim.uproject" && -n "${UE_EDITOR_CMD:-}" && -x "${UE_EDITOR_CMD}" ]]; then
    local test_filter="${FILTER:-MurimCore}"
    echo ""
    echo "--- [core] UE Automation Tests (${test_filter}) [fallback: no native MurimCoreTests binary] ---"
    run_ue_automation_tests "${test_filter}"
  else
    echo "BLOCKED: Core test executable not configured (missing native MurimCoreTests runner or UE_EDITOR_CMD in .env.local)." >&2
    return 2
  fi
}

run_engine_suite() {
  echo ""
  echo "--- [engine] UE5 Automation / Functional Tests ---"
  if [[ ! -f "${REPO_ROOT}/TheWindsOfMurim.uproject" ]]; then
    echo "BLOCKED: TheWindsOfMurim.uproject not found at repository root." >&2
    return 2
  fi
  if [[ -z "${UE_EDITOR_CMD:-}" || ! -x "${UE_EDITOR_CMD}" ]]; then
    echo "BLOCKED: UE_EDITOR_CMD is not set or executable. Configure it in .env.local." >&2
    return 2
  fi
  local test_filter="${FILTER:-Murim}"
  run_ue_automation_tests "${test_filter}"
}

run_art_suite() {
  echo ""
  echo "--- [art] Art Staging Lint & Art Quality Gate ---"
  local effective_spec="${SPEC_PATH}"
  if [[ -z "${effective_spec}" && -f "${REPO_ROOT}/docs/specs/v0.2.2-technical-spec.md" ]]; then
    effective_spec="docs/specs/v0.2.2-technical-spec.md"
  elif [[ -z "${effective_spec}" && -f "${REPO_ROOT}/docs/specs/v0.2.1-technical-spec.md" ]]; then
    effective_spec="docs/specs/v0.2.1-technical-spec.md"
  elif [[ -z "${effective_spec}" && -f "${REPO_ROOT}/docs/specs/v0.2.0-technical-spec.md" ]]; then
    effective_spec="docs/specs/v0.2.0-technical-spec.md"
  fi
  if [[ -f "${REPO_ROOT}/tools/art/lint_art.py" ]]; then
    local lint_args=()
    if [[ -n "${effective_spec}" ]]; then
      lint_args+=(--spec "${effective_spec}")
      if [[ "${effective_spec}" == *"v0.1.3"* ]]; then
        lint_args+=(--allow-legacy-fill)
      fi
    fi
    if [[ -n "${FILTER}" ]]; then
      lint_args+=(--filter "${FILTER}")
    fi
    if [[ ${#lint_args[@]} -gt 0 ]]; then
      "${PYTHON_BIN}" "${REPO_ROOT}/tools/art/lint_art.py" "${lint_args[@]}"
    else
      "${PYTHON_BIN}" "${REPO_ROOT}/tools/art/lint_art.py"
    fi
  fi
  if [[ -n "${effective_spec}" ]]; then
    local art_args=(--repo "${REPO_ROOT}" --spec "${effective_spec}")
    if [[ -n "${BASE_REF}" ]]; then
      art_args+=(--base "${BASE_REF}" --head "${HEAD_REF}")
    fi
    "${PYTHON_BIN}" quality-gates/run_gates.py art-quality "${art_args[@]}"
  else
    echo "BLOCKED: Pass --spec docs/specs/vX.Y.Z-technical-spec.md to run the art-quality gate." >&2
    return 2
  fi
}

run_playtest_suite() {
  echo ""
  echo "--- [playtest] Packaged Test-Build Automated Playtests (PT-*) ---"
  local playtest_args=()
  if [[ -n "${FILTER}" ]]; then
    playtest_args+=(--filter "${FILTER}")
  fi
  if [[ -x "${REPO_ROOT}/tests/playtest/run_playtests.sh" ]]; then
    bash "${REPO_ROOT}/tests/playtest/run_playtests.sh" "${playtest_args[@]}"
  elif [[ -f "${REPO_ROOT}/tests/playtest/run_playtests.py" ]]; then
    if [[ -n "${SPEC_PATH}" ]]; then
      playtest_args+=(--spec "${SPEC_PATH}")
    fi
    if (( NO_BATCH == 1 )); then
      playtest_args+=(--no-batch)
    fi
    if (( CANDIDATE_MODE == 1 )); then
      playtest_args+=(--candidate)
    fi
    if (( STRICT_BASELINE == 1 )); then
      playtest_args+=(--strict-baseline)
    fi
    if [[ -n "${TIER_HOST}" ]]; then
      playtest_args+=(--tier-host "${TIER_HOST}")
    fi
    if (( JOIN_EVIDENCE == 1 )); then
      playtest_args+=(--join-evidence)
    fi
    if (( SMOKE_MODE == 1 )); then
      playtest_args+=(--smoke)
      if [[ -n "${BASE_REF}" ]]; then
        playtest_args+=(--diff-base "${BASE_REF}")
      fi
    fi
    "${PYTHON_BIN}" "${REPO_ROOT}/tests/playtest/run_playtests.py" "${playtest_args[@]}"
  else
    echo "BLOCKED: Playtest runner not yet implemented under tests/playtest/." >&2
    return 2
  fi
}

run_build_suite() {
  echo ""
  echo "--- [build] Stage & Verify Release Notices (C-P0-3 / T-TOOL-06) ---"
  if [[ -n "${PACKAGE_STAGE_DIR:-}" ]]; then
    stage_release_notices "${PACKAGE_STAGE_DIR}"
  fi
  if [[ -n "${RELEASE_ZIP_PATH:-}" ]]; then
    "${PYTHON_BIN}" "${REPO_ROOT}/tools/art/verify_release_notices.py" --zip "${RELEASE_ZIP_PATH}"
  elif [[ -n "${PACKAGE_STAGE_DIR:-}" ]]; then
    local tmp_zip
    tmp_zip="$(mktemp /tmp/murim_notices_XXXXXX.zip)"
    "${PYTHON_BIN}" -c "
import pathlib, sys, zipfile
root = pathlib.Path(sys.argv[1])
with zipfile.ZipFile(sys.argv[2], 'w') as zf:
    for p in root.rglob('*'):
        if p.is_file():
            zf.write(p, p.relative_to(root).as_posix())
" "${PACKAGE_STAGE_DIR}" "${tmp_zip}"
    "${PYTHON_BIN}" "${REPO_ROOT}/tools/art/verify_release_notices.py" --zip "${tmp_zip}"
    rm -f "${tmp_zip}"
  else
    "${PYTHON_BIN}" -m unittest "${REPO_ROOT}/tools/art/verify_release_notices.py" -v
  fi
}

case "${SUITE}" in
  gates)
    run_gates_suite
    ;;
  core)
    run_core_suite
    ;;
  engine)
    run_engine_suite
    ;;
  art)
    run_art_suite
    ;;
  playtest)
    run_playtest_suite
    ;;
  build)
    run_build_suite
    ;;
  all)
    run_gates_suite
    run_core_suite
    run_art_suite
    run_engine_suite
    run_playtest_suite
    ;;
  *)
    echo "ERROR: Unknown suite '${SUITE}'. Expected: gates, core, engine, art, playtest, build, all." >&2
    exit 2
    ;;
esac
