#!/usr/bin/env bash
# Incremental WSL2 <-> Windows NTFS warm build mirror sync for Unreal Engine 5.8 worktrees.
# Preserves warm Binaries/, Intermediate/, Saved/Cooked/, and DerivedDataCache/ on local NTFS
# while syncing only changed source/config/content files from the active Git worktree.
# Configure TWOM_WIN_MIRROR_DIR and optional TWOM_UE_DDC_DIR in gitignored .env.local (SP-2).

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DEFAULT_REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"

load_env_local() {
  local wt_dir="$1"
  local candidate
  for candidate in "${wt_dir}/.env.local" "${DEFAULT_REPO_ROOT}/.env.local"; do
    if [[ -f "${candidate}" ]]; then
      set -a
      # shellcheck disable=SC1090
      source "${candidate}"
      set +a
      return 0
    fi
  done
  return 0
}

usage() {
  cat <<'EOF'
Usage:
  bash tools/sync_win_mirror.sh push --worktree <dir> [--mirror <win-or-posix-dir>] [--profile <full|test|build>]
  bash tools/sync_win_mirror.sh pull --worktree <dir> --paths <rel1,rel2,...> [--mirror <win-or-posix-dir>]
  bash tools/sync_win_mirror.sh status [--worktree <dir>] [--mirror <win-or-posix-dir>]

Environment (.env.local):
  TWOM_WIN_MIRROR_DIR   Persistent Windows NTFS mirror path (e.g., C:/twom-build/mirror)
  TWOM_UE_DDC_DIR       Optional shared UE5 Local DerivedDataCache path (e.g., C:/twom-build/DDC)
EOF
}

to_win_path() {
  local raw="$1"
  if [[ "${raw}" =~ ^[A-Za-z]:[/\\] ]]; then
    printf '%s\n' "${raw//\//\\}"
  elif command -v cygpath >/dev/null 2>&1; then
    cygpath -w "${raw}"
  elif command -v wslpath >/dev/null 2>&1; then
    wslpath -w "${raw}"
  else
    printf '%s\n' "${raw}"
  fi
}

to_posix_path() {
  local raw="$1"
  if [[ "${raw}" =~ ^[A-Za-z]:[/\\] ]]; then
    if command -v cygpath >/dev/null 2>&1; then
      cygpath -u "${raw}"
    elif command -v wslpath >/dev/null 2>&1; then
      wslpath -u "${raw}"
    else
      printf '%s\n' "${raw}"
    fi
  else
    printf '%s\n' "${raw}"
  fi
}

run_robocopy_checked() {
  local src_win="$1"
  local dst_win="$2"
  shift 2
  local rc=0
  # robocopy returns 0..7 for success (bitmask of copied/extra/mismatched files) and >=8 on real failure.
  MSYS_NO_PATHCONV=1 MSYS2_ARG_CONV_EXCL='*' robocopy.exe "${src_win}" "${dst_win}" "$@" < /dev/null || rc=$?
  if (( rc >= 8 )); then
    echo "ERROR: robocopy.exe failed with exit code ${rc} (${src_win} -> ${dst_win})" >&2
    return "${rc}"
  fi
  return 0
}

if [[ $# -lt 1 ]]; then
  usage >&2
  exit 2
fi

ACTION="$1"
shift

WORKTREE="${DEFAULT_REPO_ROOT}"
MIRROR_RAW=""
PULL_PATHS=""
PROFILE="full"

while [[ $# -gt 0 ]]; do
  case "$1" in
    --worktree)
      WORKTREE="${2:-}"
      shift 2
      ;;
    --mirror)
      MIRROR_RAW="${2:-}"
      shift 2
      ;;
    --paths)
      PULL_PATHS="${2:-}"
      shift 2
      ;;
    --profile)
      PROFILE="${2:-}"
      shift 2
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

case "${PROFILE}" in
  full|test|build) ;;
  *)
    echo "ERROR: Unknown --profile '${PROFILE}'. Expected: full, test, build." >&2
    usage >&2
    exit 2
    ;;
esac

WORKTREE="$(cd "${WORKTREE}" && pwd)"
load_env_local "${WORKTREE}"

MIRROR_RAW="${MIRROR_RAW:-${TWOM_WIN_MIRROR_DIR:-}}"
if [[ -z "${MIRROR_RAW}" ]]; then
  echo "ERROR: Mirror directory not set. Pass --mirror or configure TWOM_WIN_MIRROR_DIR in .env.local." >&2
  exit 2
fi

MIRROR_WIN="$(to_win_path "${MIRROR_RAW}")"
MIRROR_POSIX="$(to_posix_path "${MIRROR_RAW}")"
WORKTREE_WIN="$(to_win_path "${WORKTREE}")"

case "${ACTION}" in
  push)
    mkdir -p "${MIRROR_POSIX}"
    if [[ -n "${TWOM_UE_DDC_DIR:-}" ]]; then
      mkdir -p "$(to_posix_path "${TWOM_UE_DDC_DIR}")"
    fi
    wt_win_base="${WORKTREE_WIN%\\}"
    # Anchor top-level non-build exclusions to worktree root so nested Source/*/Private/Tests dirs stay synced.
    xd_args=(
      Binaries Intermediate Saved DerivedDataCache .git .venv .pi .vs .idea __pycache__
      "${wt_win_base}\\docs"
      "${wt_win_base}\\output"
      "${wt_win_base}\\tests"
      "${wt_win_base}\\quality-gates"
      "${wt_win_base}\\.agents"
      "${wt_win_base}\\.claude"
      "${wt_win_base}\\.github"
    )
    rsync_excludes=(
      --exclude='Binaries/' --exclude='Intermediate/' --exclude='Saved/'
      --exclude='DerivedDataCache/' --exclude='.git/' --exclude='.venv/'
      --exclude='.pi/' --exclude='.vs/' --exclude='.idea/' --exclude='__pycache__/'
      --exclude='/docs/' --exclude='/output/' --exclude='/tests/'
      --exclude='/quality-gates/' --exclude='/.agents/' --exclude='/.claude/' --exclude='/.github/'
      --exclude='.env.local' --exclude='.git'
    )
    if [[ "${PROFILE}" == "test" ]]; then
      # Automation tests (T-ENG-16) inspect Staging/Meshes/**.fbx, so keep Staging/ synced while excluding ArtSource/ and tools/.
      xd_args+=(
        "${wt_win_base}\\ArtSource"
        "${wt_win_base}\\tools"
      )
      rsync_excludes+=(
        --exclude='/ArtSource/'
        --exclude='/tools/'
      )
    elif [[ "${PROFILE}" == "build" ]]; then
      xd_args+=(
        "${wt_win_base}\\ArtSource"
        "${wt_win_base}\\Staging"
        "${wt_win_base}\\tools"
      )
      rsync_excludes+=(
        --exclude='/ArtSource/'
        --exclude='/Staging/'
        --exclude='/tools/'
      )
    fi
    if command -v robocopy.exe >/dev/null 2>&1; then
      run_robocopy_checked "${WORKTREE_WIN}" "${MIRROR_WIN}" \
        /MIR /XJ /MT:32 /R:2 /W:2 /NFL /NDL /NJH /NJS /NP \
        /XD "${xd_args[@]}" \
        /XF .env.local .git
    elif command -v rsync >/dev/null 2>&1; then
      rsync -a --delete "${rsync_excludes[@]}" "${WORKTREE}/" "${MIRROR_POSIX}/"
    else
      echo "ERROR: Neither robocopy.exe nor rsync is available to sync mirror." >&2
      exit 2
    fi
    echo "MIRROR_PUSH_OK worktree=${WORKTREE} mirror=${MIRROR_WIN} profile=${PROFILE}"
    ;;

  pull)
    if [[ -z "${PULL_PATHS}" ]]; then
      echo "ERROR: pull requires --paths <rel1,rel2,...> to prevent pulling unowned files." >&2
      exit 2
    fi
    IFS=',' read -r -a REL_LIST <<< "${PULL_PATHS}"
    for rel in "${REL_LIST[@]}"; do
      rel="${rel#/}"
      rel="${rel%/}"
      if [[ -z "${rel}" || "${rel}" == *".."* ]]; then
        echo "ERROR: Unsafe relative pull path '${rel}'." >&2
        exit 2
      fi
      src_p="${MIRROR_POSIX}/${rel}"
      dst_p="${WORKTREE}/${rel}"
      if [[ ! -e "${src_p}" ]]; then
        echo "ERROR: Pull source does not exist in mirror: ${rel}" >&2
        exit 1
      fi
      if [[ -d "${src_p}" ]]; then
        mkdir -p "${dst_p}"
        if command -v robocopy.exe >/dev/null 2>&1; then
          run_robocopy_checked "$(to_win_path "${src_p}")" "$(to_win_path "${dst_p}")" \
            /MIR /XJ /MT:32 /R:2 /W:2 /NFL /NDL /NJH /NJS /NP
        else
          rsync -a --delete "${src_p}/" "${dst_p}/"
        fi
      else
        mkdir -p "$(dirname "${dst_p}")"
        cp -f "${src_p}" "${dst_p}"
      fi
    done
    echo "MIRROR_PULL_OK worktree=${WORKTREE} paths=${PULL_PATHS}"
    ;;

  status)
    has_mirror=0
    has_inter=0
    has_cooked=0
    has_ddc=0
    [[ -d "${MIRROR_POSIX}" ]] && has_mirror=1
    [[ -d "${MIRROR_POSIX}/Intermediate" ]] && has_inter=1
    [[ -d "${MIRROR_POSIX}/Saved/Cooked" ]] && has_cooked=1
    if [[ -n "${TWOM_UE_DDC_DIR:-}" && -d "$(to_posix_path "${TWOM_UE_DDC_DIR}")" ]]; then
      has_ddc=1
    elif [[ -d "${MIRROR_POSIX}/DerivedDataCache" ]]; then
      has_ddc=1
    fi
    echo "MIRROR_STATUS mirror=${MIRROR_WIN} exists=${has_mirror} warm_intermediate=${has_inter} warm_cooked=${has_cooked} warm_ddc=${has_ddc} playtest_config=${UE_PLAYTEST_CONFIG:-Development}"
    ;;

  *)
    echo "ERROR: Unknown action '${ACTION}'. Expected: push, pull, status." >&2
    usage >&2
    exit 2
    ;;
esac
