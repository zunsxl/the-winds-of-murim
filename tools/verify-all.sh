#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
cd "${REPO_ROOT}"

PROJECT_FILE="${REPO_ROOT}/TheWindsOfMurim.uproject"
VERIFY_DIR="${REPO_ROOT}/Saved/Verify"

SUITE=""
FILTER=""
REQUIRE_ALL=0
SKIP_LAUNCH_SMOKE=0
REQUIRE_BASELINES=0

usage() {
    cat <<'EOF'
Usage: bash tools/verify-all.sh [--suite <core|engine|art|build|playtest>] [--filter <expr>] [--require-all] [--skip-launch-smoke] [--require-baselines]

Options:
  --suite <name>       Run a single verification suite: core, engine, art, build, or playtest.
                       If omitted, runs all five suites in order.
  --filter <expr>      Optional test prefix (core/engine), ART-ID list (art), or playtest IDs/names (playtest).
  --require-all        Fail instead of skipping when tests or ArtSource/v* are absent; rejects --skip-launch-smoke.
  --skip-launch-smoke  Skip T-BLD-04 Shipping launch smoke check (local headless iteration only; invalid with --require-all).
  --require-baselines  Fail playtest suite if any capture lacks an approved PNG baseline in tests/playtest/baselines/.
  -h, --help           Show this help text.

Environment variables:
  UE_ROOT              Root directory of Unreal Engine 5.8 (required for build/playtest; fallback for UE_EDITOR_CMD).
  UE_EDITOR_CMD        Path to UnrealEditor-Cmd executable (required for core and engine suites).
  MURIM_PLAYTEST_CONFIG  Playtest client build config (Development or Test; defaults to Development for installed UE 5.8).
EOF
}

while [[ $# -gt 0 ]]; do
    case "$1" in
        --suite)
            if [[ $# -lt 2 ]]; then
                echo "Error: --suite requires a value" >&2
                exit 2
            fi
            SUITE="$2"
            shift 2
            ;;
        --filter)
            if [[ $# -lt 2 ]]; then
                echo "Error: --filter requires a value" >&2
                exit 2
            fi
            FILTER="$2"
            shift 2
            ;;
        --require-all)
            REQUIRE_ALL=1
            shift
            ;;
        --skip-launch-smoke)
            SKIP_LAUNCH_SMOKE=1
            shift
            ;;
        --require-baselines)
            REQUIRE_BASELINES=1
            shift
            ;;
        -h|--help)
            usage
            exit 0
            ;;
        *)
            echo "Error: unknown argument '$1'" >&2
            usage >&2
            exit 2
            ;;
    esac
done

if [[ ${SKIP_LAUNCH_SMOKE} -eq 1 && ${REQUIRE_ALL} -eq 1 ]]; then
    echo "Error: --skip-launch-smoke is not permitted when --require-all is set." >&2
    exit 2
fi

if [[ -n "${SUITE}" ]]; then
    case "${SUITE}" in
        core|engine|art|build|playtest) ;;
        *)
            echo "Error: invalid suite '${SUITE}'. Expected one of: core, engine, art, build, playtest." >&2
            exit 2
            ;;
    esac
fi

mkdir -p "${VERIFY_DIR}"

GIT_SHA="$(git rev-parse --short=12 HEAD 2>/dev/null || echo "nogit")"
UTC_NOW="$(date -u +"%Y-%m-%dT%H:%M:%SZ")"

to_native_path() {
    local p="$1"
    if command -v cygpath >/dev/null 2>&1; then
        cygpath -w "$p"
    elif command -v wslpath >/dev/null 2>&1; then
        wslpath -w "$p"
    else
        printf '%s\n' "$p"
    fi
}

to_python_path() {
    local py_bin="$1"
    local p="$2"
    local py_plat
    py_plat="$("${py_bin}" -c "import sys; print(sys.platform)")"
    case "${py_plat}" in
        win32)
            to_native_path "$p"
            ;;
        *)
            printf '%s\n' "$p"
            ;;
    esac
}

find_python() {
    if command -v python >/dev/null 2>&1; then
        printf 'python\n'
    elif command -v python3 >/dev/null 2>&1; then
        printf 'python3\n'
    else
        echo "Error: Python 3 is required but neither 'python' nor 'python3' was found in PATH." >&2
        return 1
    fi
}

resolve_editor_cmd() {
    if [[ -n "${UE_EDITOR_CMD:-}" ]]; then
        printf '%s\n' "${UE_EDITOR_CMD}"
        return 0
    fi
    if [[ -n "${UE_ROOT:-}" ]]; then
        local win_exe="${UE_ROOT}/Engine/Binaries/Win64/UnrealEditor-Cmd.exe"
        local unix_exe="${UE_ROOT}/Engine/Binaries/Linux/UnrealEditor-Cmd"
        if [[ -f "${win_exe}" ]]; then
            printf '%s\n' "${win_exe}"
            return 0
        fi
        if [[ -f "${unix_exe}" ]]; then
            printf '%s\n' "${unix_exe}"
            return 0
        fi
    fi
    return 1
}

run_uat_cli() {
    local run_uat_path="$1"
    shift
    if [[ "${run_uat_path}" == *.bat ]] || [[ "${run_uat_path}" == *.BAT ]]; then
        local py_bin run_uat_win
        py_bin="$(find_python)"
        run_uat_win="$(to_native_path "${run_uat_path}")"
        "${py_bin}" - "${run_uat_win}" "$@" <<'PY'
import subprocess
import sys


def quote_cmd_arg(arg: str) -> str:
    if not arg:
        return '""'
    if any(ch in arg for ch in (' ', '\t', '"', '&', '|', '<', '>', '^', '%')):
        return '"' + arg.replace('"', '\\"') + '"'
    return arg


bat_path = sys.argv[1]
args_str = " ".join(quote_cmd_arg(a) for a in sys.argv[2:])
cmd_line = f'cmd.exe /s /c ""{bat_path}" {args_str}"'
sys.exit(subprocess.run(cmd_line).returncode)
PY
    else
        "${run_uat_path}" "$@"
    fi
}

read_project_version() {
    local ini_path="${REPO_ROOT}/Config/DefaultGame.ini"
    if [[ -f "${ini_path}" ]]; then
        local ver
        ver="$(sed -n 's/^ProjectVersion=\([0-9][0-9.]*\).*/\1/p' "${ini_path}" | head -n 1)"
        if [[ -n "${ver}" ]]; then
            printf '%s\n' "${ver}"
            return 0
        fi
    fi
    printf '0.1.0\n'
}

write_log_header() {
    local log_file="$1"
    local suite_name="$2"
    {
        echo "=== The Winds of Murim Verification ==="
        echo "Timestamp: ${UTC_NOW}"
        echo "Commit:    ${GIT_SHA}"
        echo "Suite:     ${suite_name}"
        echo "Filter:    ${FILTER:-<default>}"
        echo "RequireAll:${REQUIRE_ALL}"
        echo "======================================="
    } > "${log_file}"
}

run_automation_suite() {
    local suite_name="$1"
    local default_prefix="$2"
    local rhi_flag="$3"
    local tests_dir="$4"
    local log_file="${VERIFY_DIR}/${GIT_SHA}-${suite_name}.log"
    local test_prefix="${FILTER:-${default_prefix}}"

    write_log_header "${log_file}" "${suite_name}"

    local editor_cmd=""
    if ! editor_cmd="$(resolve_editor_cmd)"; then
        echo "FAIL: UE_EDITOR_CMD is not set and could not be resolved from UE_ROOT." | tee -a "${log_file}" >&2
        return 1
    fi
    if [[ ! -f "${editor_cmd}" && ! -x "${editor_cmd}" ]]; then
        echo "FAIL: UnrealEditor-Cmd not found at '${editor_cmd}'." | tee -a "${log_file}" >&2
        return 1
    fi

    local has_test_files=0
    if [[ -d "${tests_dir}" ]] && find "${tests_dir}" -type f \( -name '*.cpp' -o -name '*.h' \) | grep -q .; then
        has_test_files=1
    fi

    local project_native
    project_native="$(to_native_path "${PROJECT_FILE}")"

    local cmd_exit=0
    set +e
    "${editor_cmd}" "${project_native}" \
        -ExecCmds="Automation RunTests ${test_prefix}; Quit" \
        -TestExit="Automation Test Queue Empty" \
        -unattended "${rhi_flag}" -nosound -nosplash -stdout -FullStdOutLogOutput \
        >> "${log_file}" 2>&1
    cmd_exit=$?
    set -e

    if [[ ${cmd_exit} -ne 0 ]]; then
        echo "FAIL: UnrealEditor-Cmd exited with code ${cmd_exit}. See ${log_file}" >&2
        return "${cmd_exit}"
    fi

    if grep -Eq 'Result=\{Fail\}|Automation Test.*Failed|LogAutomationController: Error:' "${log_file}"; then
        echo "FAIL: Automation test failure detected in ${log_file}" >&2
        return 1
    fi

    if grep -Eiq 'Found 0 automation tests|0 tests found|No automation tests matched' "${log_file}"; then
        if [[ ${REQUIRE_ALL} -eq 1 ]]; then
            echo "FAIL: 0 tests registered for '${test_prefix}' with --require-all." | tee -a "${log_file}" >&2
            return 1
        fi
        if [[ ${has_test_files} -eq 1 ]]; then
            echo "FAIL: Test files exist under ${tests_dir}, but 0 tests ran for '${test_prefix}'." | tee -a "${log_file}" >&2
            return 1
        fi
        echo "RESULT: SKIP (0 registered tests for '${test_prefix}')" | tee -a "${log_file}"
        return 0
    fi

    if ! grep -Eq 'Test Completed\. Result=\{Success\}' "${log_file}"; then
        echo "FAIL: Did not observe any passing automation test ('Test Completed. Result={Success}') in ${log_file}" >&2
        return 1
    fi

    echo "RESULT: PASS" | tee -a "${log_file}"
    return 0
}

run_art_suite() {
    local log_file="${VERIFY_DIR}/${GIT_SHA}-art.log"
    write_log_header "${log_file}" "art"

    local art_root="${REPO_ROOT}/ArtSource"
    local -a art_dirs=()
    if [[ -d "${art_root}" ]]; then
        while IFS= read -r dir_path; do
            art_dirs+=("${dir_path}")
        done < <(find "${art_root}" -mindepth 1 -maxdepth 1 -type d -name 'v*' | LC_ALL=C sort)
    fi

    if [[ ${#art_dirs[@]} -eq 0 ]]; then
        if [[ ${REQUIRE_ALL} -eq 1 ]]; then
            echo "FAIL: No ArtSource/v* directories found with --require-all." | tee -a "${log_file}" >&2
            return 1
        fi
        echo "RESULT: SKIP (no ArtSource/v* directories)" | tee -a "${log_file}"
        return 0
    fi

    local py_bin
    py_bin="$(find_python)"

    # T-ART-01: Run art-quality gate against every committed ArtSource/v* directory.
    local art_dir
    for art_dir in "${art_dirs[@]}"; do
        local version_tag spec_path spec_py
        version_tag="$(basename "${art_dir}")"
        spec_path="${REPO_ROOT}/docs/specs/${version_tag}-technical.md"
        if [[ ! -f "${spec_path}" ]]; then
            echo "FAIL: Technical spec missing for ${version_tag}: ${spec_path}" | tee -a "${log_file}" >&2
            return 1
        fi

        spec_py="$(to_python_path "${py_bin}" "${spec_path}")"
        local cmd=("${py_bin}" "quality-gates/run_gates.py" "art-quality" "--spec" "${spec_py}" "--require-imported")
        if [[ -n "${FILTER}" ]]; then
            read -r -a art_ids <<< "${FILTER}"
            cmd+=("--art-id" "${art_ids[@]}")
        fi

        echo "--- T-ART-01 (${version_tag}) ---" >> "${log_file}"
        local gate_exit=0
        set +e
        "${cmd[@]}" >> "${log_file}" 2>&1
        gate_exit=$?
        set -e

        if [[ ${gate_exit} -ne 0 ]]; then
            echo "FAIL: art-quality gate for ${version_tag} failed with exit code ${gate_exit}. See ${log_file}" >&2
            return "${gate_exit}"
        fi
    done

    # T-ART-02: Validate ArtSource/ART_README.md covers every file under ArtSource/v*.
    local repo_py
    repo_py="$(to_python_path "${py_bin}" "${REPO_ROOT}")"
    local readme_exit=0
    set +e
    "${py_bin}" - "${repo_py}" <<'PY' >> "${log_file}" 2>&1
import re
import sys
from pathlib import Path

repo = Path(sys.argv[1])
art_root = repo / "ArtSource"
readme_path = art_root / "ART_README.md"

if not readme_path.is_file():
    print("FAIL: T-ART-02: ArtSource/ART_README.md does not exist.")
    sys.exit(1)

rows = {}
for raw_line in readme_path.read_text(encoding="utf-8", errors="replace").splitlines():
    line = raw_line.strip()
    if not line.startswith("|"):
        continue
    cells = [c.strip() for c in line.strip("|").split("|")]
    if len(cells) < 4:
        continue
    file_cell = cells[0].strip("`").strip().replace("\\", "/")
    if not file_cell or file_cell.lower() == "file" or set(file_cell) <= {"-", ":"}:
        continue
    rows[file_cell] = (cells[1].strip(), cells[2].strip(), cells[3].strip())

errors = []
art_files = []
for ver_dir in sorted(p for p in art_root.iterdir() if p.is_dir() and p.name.startswith("v")):
    for fp in sorted(ver_dir.rglob("*")):
        if fp.is_file():
            art_files.append(fp)

if not art_files:
    errors.append("T-ART-02: no files found under ArtSource/v*")

for fp in art_files:
    rel = fp.relative_to(repo).as_posix()
    entry = rows.get(rel)
    if not entry:
        errors.append(f"T-ART-02: missing ArtSource/ART_README.md row for {rel}")
        continue
    art_id, origin, licence = entry
    if not re.search(r"\bART-\d{3}\b", art_id):
        errors.append(f"T-ART-02: row for {rel} missing valid ART ID (got {art_id!r})")
    if not origin:
        errors.append(f"T-ART-02: row for {rel} has empty Origin")
    if not licence:
        errors.append(f"T-ART-02: row for {rel} has empty Licence")
    if fp.suffix.lower() in {".ttf", ".otf"}:
        sidecar = fp.with_name(f"{fp.stem}-LICENSE.txt")
        if not sidecar.is_file():
            errors.append(f"T-ART-02: missing font licence sidecar {sidecar.relative_to(repo).as_posix()}")

if errors:
    for err in errors:
        print(f"FAIL: {err}")
    sys.exit(1)

print(f"T-ART-02 passed: verified {len(art_files)} ArtSource file(s) in ArtSource/ART_README.md.")
PY
    readme_exit=$?
    set -e

    if [[ ${readme_exit} -ne 0 ]]; then
        echo "FAIL: T-ART-02 ART_README validation failed. See ${log_file}" >&2
        return "${readme_exit}"
    fi

    echo "RESULT: PASS" | tee -a "${log_file}"
    return 0
}

run_build_suite() {
    local log_file="${VERIFY_DIR}/${GIT_SHA}-build.log"
    write_log_header "${log_file}" "build"

    if [[ -z "${UE_ROOT:-}" ]]; then
        echo "FAIL: UE_ROOT environment variable is not set." | tee -a "${log_file}" >&2
        return 1
    fi
    if [[ ! -d "${UE_ROOT}" ]]; then
        echo "FAIL: UE_ROOT directory does not exist: '${UE_ROOT}'." | tee -a "${log_file}" >&2
        return 1
    fi

    local run_uat=""
    if [[ -f "${UE_ROOT}/Engine/Build/BatchFiles/RunUAT.bat" ]]; then
        run_uat="${UE_ROOT}/Engine/Build/BatchFiles/RunUAT.bat"
    elif [[ -f "${UE_ROOT}/Engine/Build/BatchFiles/RunUAT.sh" ]]; then
        run_uat="${UE_ROOT}/Engine/Build/BatchFiles/RunUAT.sh"
    else
        echo "FAIL: RunUAT not found under UE_ROOT='${UE_ROOT}'." | tee -a "${log_file}" >&2
        return 1
    fi

    local archive_dir="${VERIFY_DIR}/Package-${GIT_SHA}"
    rm -rf "${archive_dir}"
    mkdir -p "${archive_dir}"

    local project_native archive_native
    project_native="$(to_native_path "${PROJECT_FILE}")"
    archive_native="$(to_native_path "${archive_dir}")"

    local uat_exit=0
    set +e
    run_uat_cli "${run_uat}" BuildCookRun \
        -project="${project_native}" \
        -noP4 \
        -platform=Win64 \
        -clientconfig=Shipping \
        -serverconfig=Shipping \
        -cook -build -stage -pak -archive \
        -nodebuginfo \
        -archivedirectory="${archive_native}" \
        -utf8output -unattended \
        >> "${log_file}" 2>&1
    uat_exit=$?
    set -e

    if [[ ${uat_exit} -ne 0 ]]; then
        echo "FAIL: BuildCookRun exited with code ${uat_exit}. See ${log_file}" >&2
        return "${uat_exit}"
    fi

    local py_bin
    py_bin="$(find_python)"

    local unreal_pak="${UE_ROOT}/Engine/Binaries/Win64/UnrealPak.exe"
    if [[ ! -f "${unreal_pak}" ]]; then
        unreal_pak="${UE_ROOT}/Engine/Binaries/Linux/UnrealPak"
    fi
    if [[ ! -f "${unreal_pak}" ]]; then
        echo "FAIL: UnrealPak not found under UE_ROOT='${UE_ROOT}'." | tee -a "${log_file}" >&2
        return 1
    fi

    local pak_lists_dir="${VERIFY_DIR}/PakLists-${GIT_SHA}"
    rm -rf "${pak_lists_dir}"
    mkdir -p "${pak_lists_dir}"

    local idx=0
    while IFS= read -r -d '' container_file; do
        local container_native list_exit=0
        container_native="$(to_native_path "${container_file}")"
        if [[ "$(basename "${container_file}")" == "global.utoc" ]]; then
            local info_out=""
            info_out="$("${unreal_pak}" "${container_native}" -Info 2>&1)" || true
            if echo "${info_out}" | grep -Eq 'Indexed:[[:space:]]*0' && echo "${info_out}" | grep -Eq 'Id:[[:space:]]*0xFFFFFFFFFFFFFFFF'; then
                echo "Skipping unindexed IoStore global metadata container: $(basename "${container_file}")" >> "${log_file}"
                continue
            fi
        fi
        set +e
        "${unreal_pak}" "${container_native}" -List > "${pak_lists_dir}/container_${idx}.txt" 2>&1
        list_exit=$?
        set -e
        if [[ ${list_exit} -ne 0 ]]; then
            echo "FAIL: UnrealPak -List failed (exit ${list_exit}) on '${container_file}'." | tee -a "${log_file}" >&2
            return "${list_exit}"
        fi
        idx=$((idx + 1))
    done < <(find "${archive_dir}" -type f \( -name '*.pak' -o -name '*.utoc' \) -print0)

    if [[ ${idx} -eq 0 ]]; then
        echo "FAIL: No .pak or .utoc containers found in '${archive_dir}'." | tee -a "${log_file}" >&2
        return 1
    fi

    local repo_py archive_py pak_lists_py
    repo_py="$(to_python_path "${py_bin}" "${REPO_ROOT}")"
    archive_py="$(to_python_path "${py_bin}" "${archive_dir}")"
    pak_lists_py="$(to_python_path "${py_bin}" "${pak_lists_dir}")"

    local check_exit=0
    set +e
    "${py_bin}" - "${repo_py}" "${archive_py}" "${pak_lists_py}" "${REQUIRE_ALL}" <<'PY' >> "${log_file}" 2>&1
import json
import re
import struct
import subprocess
import sys
from pathlib import Path

repo = Path(sys.argv[1])
archive = Path(sys.argv[2])
pak_lists = Path(sys.argv[3])
require_all = sys.argv[4] == "1"

errors = []

# T-BLD-01: Scan packaged binaries for Shipping-forbidden developer and playtest strings
forbidden = [
    "Murim.SetTime",
    "Murim.SetWeather",
    "Murim.SetSurface",
    "Murim.ClockRate",
    "Murim.DebugHud",
    "Murim.ReloadLook",
    "MurimSeed",
    "Murim.Playtest",
    "MurimPlaytest",
]
binaries = [p for p in archive.rglob("*") if p.is_file() and p.suffix.lower() in {".exe", ".dll"}]
exes = [p for p in binaries if p.suffix.lower() == ".exe"]
if not exes:
    errors.append("T-BLD-01: no packaged .exe found in archive")

for bin_path in binaries:
    data = bin_path.read_bytes()
    for term in forbidden:
        if term.encode("ascii") in data or term.encode("utf-16le") in data:
            errors.append(f"T-BLD-01: forbidden string '{term}' found in {bin_path.name}")

# T-BLD-02: ProjectVersion, EngineAssociation, DefaultEngine SM6, clean archive, Content/Data JSONs, IoStore manifest, Splash.bmp
uproject = json.loads((repo / "TheWindsOfMurim.uproject").read_text(encoding="utf-8"))
if uproject.get("EngineAssociation") != "5.8":
    errors.append(f"T-BLD-02: EngineAssociation is {uproject.get('EngineAssociation')!r}, expected '5.8'")

default_game_ini = (repo / "Config" / "DefaultGame.ini").read_text(encoding="utf-8").replace("\r\n", "\n")
if not re.search(r"^ProjectVersion=0\.1\.1[ \t]*$", default_game_ini, re.MULTILINE):
    errors.append("T-BLD-02: Config/DefaultGame.ini missing ProjectVersion=0.1.1")

default_engine_ini = (repo / "Config" / "DefaultEngine.ini").read_text(encoding="utf-8").replace("\r\n", "\n")
committed_engine_ini = default_engine_ini
git_head_engine = subprocess.run(
    ["git", "-C", str(repo), "show", "HEAD:Config/DefaultEngine.ini"],
    capture_output=True,
    text=True,
    encoding="utf-8",
    errors="replace",
)
if git_head_engine.returncode == 0 and git_head_engine.stdout:
    committed_engine_ini = git_head_engine.stdout.replace("\r\n", "\n")
if "androidfileservereditor" in committed_engine_ini.lower():
    errors.append("T-BLD-02: committed Config/DefaultEngine.ini contains forbidden AndroidFileServerEditor section")

win_settings_lines = []
in_win_settings = False
for line in default_engine_ini.splitlines():
    stripped = line.strip()
    if stripped.startswith("[") and stripped.endswith("]"):
        in_win_settings = stripped == "[/Script/WindowsTargetPlatform.WindowsTargetSettings]"
        continue
    if in_win_settings and stripped and not stripped.startswith(";"):
        win_settings_lines.append(stripped)

if "DefaultGraphicsRHI=DefaultGraphicsRHI_DX12" not in win_settings_lines:
    errors.append("T-BLD-02: DefaultEngine.ini missing DefaultGraphicsRHI=DefaultGraphicsRHI_DX12")
if "+D3D12TargetedShaderFormats=PCD3D_SM6" not in win_settings_lines:
    errors.append("T-BLD-02: DefaultEngine.ini missing +D3D12TargetedShaderFormats=PCD3D_SM6")
if "-D3D12TargetedShaderFormats=PCD3D_SM5" not in win_settings_lines:
    errors.append("T-BLD-02: DefaultEngine.ini missing -D3D12TargetedShaderFormats=PCD3D_SM5")
if "-D3D11TargetedShaderFormats=PCD3D_SM5" not in win_settings_lines:
    errors.append("T-BLD-02: DefaultEngine.ini missing -D3D11TargetedShaderFormats=PCD3D_SM5")
if "+D3D12TargetedShaderFormats=PCD3D_SM5" in win_settings_lines or "+D3D11TargetedShaderFormats=PCD3D_SM5" in win_settings_lines:
    errors.append("T-BLD-02: DefaultEngine.ini still targets PCD3D_SM5")

for item in archive.rglob("*"):
    if not item.is_file():
        continue
    low_name = item.name.lower()
    rel_posix = item.relative_to(archive).as_posix().lower()
    if item.suffix.lower() == ".pdb":
        errors.append(f"T-BLD-02: debug symbol file present in archive: {item.name}")
    if low_name.startswith("manifest_debugfiles_") and low_name.endswith(".txt"):
        errors.append(f"T-BLD-02: debug manifest present in archive: {item.name}")
    if low_name == "d3d12sdklayers.dll" and not rel_posix.endswith("d3d12/x64/d3d12sdklayers.dll"):
        errors.append(f"T-BLD-02: stray d3d12SDKLayers.dll outside D3D12/x64 in archive: {rel_posix}")
    if "thewindsofmurim-pcd3d_sm5" in low_name:
        errors.append(f"T-BLD-02: SM5 shader asset info present in archive: {item.name}")

splash_path = repo / "Build" / "Windows" / "Resources" / "Splash.bmp"
if not splash_path.is_file():
    errors.append("T-BLD-02: missing Build/Windows/Resources/Splash.bmp")
else:
    bmp = splash_path.read_bytes()
    if len(bmp) < 54 or bmp[:2] != b"BM":
        errors.append("T-BLD-02: Splash.bmp invalid BMP signature")
    else:
        bf_off = struct.unpack_from("<I", bmp, 10)[0]
        bi_size, bi_w, bi_h, bi_planes, bi_bpp, bi_comp = struct.unpack_from("<IiiHHI", bmp, 14)
        if (bi_w, abs(bi_h), bi_planes, bi_bpp, bi_comp) != (600, 200, 1, 24, 0):
            errors.append(f"T-BLD-02: Splash.bmp unexpected header {(bi_w, bi_h, bi_planes, bi_bpp, bi_comp)}")
        row_stride = ((bi_w * 3 + 3) // 4) * 4
        expected_row = b"\xdb\xed\xf4" * bi_w + b"\x00" * (row_stride - bi_w * 3)
        expected_pixels = expected_row * abs(bi_h)
        if bmp[bf_off : bf_off + len(expected_pixels)] != expected_pixels:
            errors.append("T-BLD-02: Splash.bmp pixel data is not uniform #F4EDDB")

staged_data_dirs = sorted(
    p
    for p in archive.rglob("Data")
    if p.is_dir() and p.parent.name == "Content" and p.parent.parent.name == "TheWindsOfMurim"
)
repo_data_dir = repo / "Content" / "Data"
expected_jsons = ["clock.json", "weather.json", "camera.json", "look.json"]

if not staged_data_dirs:
    errors.append("T-BLD-02: no staged Content/Data directory in archive")
else:
    for fname in expected_jsons:
        candidate = staged_data_dirs[0] / fname
        if not candidate.is_file():
            errors.append(f"T-BLD-02: missing staged Content/Data/{fname}")

if repo_data_dir.is_dir():
    for src_json in sorted(repo_data_dir.glob("*.json")):
        if not staged_data_dirs or not (staged_data_dirs[0] / src_json.name).is_file():
            errors.append(f"T-BLD-02: repo Content/Data/{src_json.name} not staged loose in archive")

for sdir in staged_data_dirs:
    for jf in sorted(sdir.glob("*.json")):
        if jf.stat().st_size > 65536:
            errors.append(f"T-BLD-02: staged {jf.name} exceeds 64 KiB")
        try:
            obj = json.loads(jf.read_text(encoding="utf-8"))
            if not isinstance(obj, dict) or obj.get("schemaVersion") != 1:
                errors.append(f"T-BLD-02: staged {jf.name} missing schemaVersion == 1")
        except Exception as exc:
            errors.append(f"T-BLD-02: staged {jf.name} invalid JSON: {exc}")

container_lists = sorted(pak_lists.glob("container_*.txt"))
if not container_lists:
    errors.append("T-BLD-02: no container manifests generated for packaged build")

sound_re = re.compile(r"(?:/sound/|/sounds/|/audio/|\.(?:wav|ogg|opus)$|soundwave|soundcue|metasound)")


def is_project_content(path_str: str) -> bool:
    norm = path_str.replace("\\", "/").lower()
    if "engine/content/" in norm or "engine/plugins/" in norm:
        return False
    return "thewindsofmurim/content/" in norm or "/game/" in norm


all_manifest_lines = []
for container_list in container_lists:
    text = container_list.read_text(encoding="utf-8", errors="replace")
    if not text.strip():
        errors.append(f"T-BLD-02: empty container manifest {container_list.name}")
        continue
    for line in text.splitlines():
        low = line.replace("\\", "/").lower()
        all_manifest_lines.append(low)
        if "thewindsofmurim-pcd3d_sm5" in low:
            errors.append(f"T-BLD-02: SM5 shader asset info in {container_list.name}: {line.strip()}")
        if not is_project_content(line):
            continue
        if "/maps/tests/" in low:
            errors.append(f"T-BLD-02: test map asset packaged in {container_list.name}: {line.strip()}")
        if sound_re.search(low):
            errors.append(f"T-BLD-02: sound asset packaged in {container_list.name}: {line.strip()}")

required_runtime_assets = [
    "maps/boot.umap",
    "maps/homevalley.umap",
    "world/mpc_world.uasset",
    "ui/wbp_loading.uasset",
    "ui/wbp_clockpanel.uasset",
    "ui/wbp_keyreference.uasset",
    "ui/wbp_escmenu.uasset",
    "ui/fonts/f_interface.uasset",
    "input/imc_murim.uasset",
    "input/ia_home.uasset",
    "input/ia_keyreference.uasset",
    "input/ia_look.uasset",
    "input/ia_menu.uasset",
    "input/ia_orbit.uasset",
    "input/ia_pan.uasset",
    "input/ia_panfast.uasset",
    "input/ia_speed1.uasset",
    "input/ia_speed2.uasset",
    "input/ia_speed3.uasset",
    "input/ia_togglepause.uasset",
    "input/ia_turn.uasset",
    "input/ia_zoom.uasset",
    "environment/materials/m_landscape.uasset",
    "sky/m_clouds.uasset",
]

manifest_blob = "\n".join(all_manifest_lines)
for req_asset in required_runtime_assets:
    needle = f"thewindsofmurim/content/{req_asset}"
    if needle not in manifest_blob:
        errors.append(f"T-BLD-02: required runtime asset missing from IoStore manifests: {needle}")

cooked_dir = repo / "Saved" / "Cooked"
if cooked_dir.is_dir():
    for item in cooked_dir.rglob("*"):
        item_posix = item.as_posix()
        if not is_project_content(item_posix):
            continue
        low = item_posix.lower()
        if "/maps/tests/" in low:
            errors.append(f"T-BLD-02: test map asset cooked: {item.name}")
        if sound_re.search(low):
            errors.append(f"T-BLD-02: sound asset cooked: {item.name}")

if errors:
    for err in errors:
        print(f"FAIL: {err}")
    sys.exit(1)

print("T-BLD-01 and T-BLD-02 inspection passed.")
PY
    check_exit=$?
    set -e

    if [[ ${check_exit} -ne 0 ]]; then
        echo "FAIL: Package inspection failed. See ${log_file}" >&2
        return "${check_exit}"
    fi

    # T-BLD-04: Windows Shipping launch smoke check.
    if [[ ${SKIP_LAUNCH_SMOKE} -eq 1 ]]; then
        echo "T-BLD-04: SKIP (--skip-launch-smoke)" | tee -a "${log_file}"
    else
        local smoke_py="${py_bin}"
        local smoke_archive_py="${archive_py}"
        if command -v python.exe >/dev/null 2>&1 && [[ "$("${py_bin}" -c "import sys; print(sys.platform)")" != "win32" ]]; then
            smoke_py="python.exe"
            smoke_archive_py="$(to_native_path "${archive_dir}")"
        fi
        local smoke_exit=0
        set +e
        "${smoke_py}" - "${smoke_archive_py}" <<'PY' >> "${log_file}" 2>&1
import os
import subprocess
import sys
import time
from pathlib import Path

if sys.platform != "win32":
    print("FAIL: T-BLD-04: Win64 Shipping launch smoke requires Windows (pass --skip-launch-smoke on non-Windows).")
    sys.exit(1)

import ctypes
from ctypes import wintypes

archive = Path(sys.argv[1])
shipping_exe = archive / "Windows" / "TheWindsOfMurim" / "Binaries" / "Win64" / "TheWindsOfMurim-Win64-Shipping.exe"
if not shipping_exe.is_file():
    print(f"FAIL: T-BLD-04: Shipping executable not found at {shipping_exe}")
    sys.exit(1)

local_appdata = os.environ.get("LOCALAPPDATA")
if local_appdata:
    crashes_dir = Path(local_appdata) / "TheWindsOfMurim" / "Saved" / "Crashes"
else:
    crashes_dir = Path.home() / "AppData" / "Local" / "TheWindsOfMurim" / "Saved" / "Crashes"

before_crashes = set()
if crashes_dir.is_dir():
    before_crashes = {p.name for p in crashes_dir.iterdir() if p.is_dir()}

user32 = ctypes.windll.user32
GW_OWNER = 4
WM_CLOSE = 0x0010
WNDENUMPROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)


def find_main_hwnd(target_pid: int) -> int:
    preferred = []
    fallback = []

    @WNDENUMPROC
    def _enum_cb(hwnd, _lparam):
        pid = wintypes.DWORD(0)
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if pid.value != target_pid:
            return True
        if not user32.IsWindowVisible(hwnd) or user32.GetWindow(hwnd, GW_OWNER) != 0:
            return True
        cls_buf = ctypes.create_unicode_buffer(256)
        user32.GetClassNameW(hwnd, cls_buf, 256)
        cls_name = cls_buf.value
        if cls_name == "UnrealWindow":
            preferred.append(hwnd)
        elif cls_name:
            fallback.append(hwnd)
        return True

    user32.EnumWindows(_enum_cb, 0)
    if preferred:
        return preferred[0]
    if fallback:
        return fallback[0]
    return 0


proc = subprocess.Popen(
    [str(shipping_exe), "-NoSound"],
    cwd=str(shipping_exe.parent),
    stdin=subprocess.DEVNULL,
    stdout=subprocess.DEVNULL,
    stderr=subprocess.DEVNULL,
    creationflags=subprocess.CREATE_NEW_PROCESS_GROUP,
)

try:
    hwnd = 0
    deadline = time.monotonic() + 25.0
    while time.monotonic() < deadline:
        exit_code = proc.poll()
        if exit_code is not None:
            print(f"FAIL: T-BLD-04: Shipping executable exited prematurely (code {exit_code}) before HWND appeared.")
            sys.exit(1)
        hwnd = find_main_hwnd(proc.pid)
        if hwnd:
            break
        time.sleep(0.1)

    if not hwnd:
        print("FAIL: T-BLD-04: Main OS HWND did not appear within 25 s.")
        sys.exit(1)

    steady_deadline = time.monotonic() + 5.0
    while time.monotonic() < steady_deadline:
        exit_code = proc.poll()
        if exit_code is not None:
            print(f"FAIL: T-BLD-04: Shipping executable exited prematurely (code {exit_code}) during 5 s steady run.")
            sys.exit(1)
        time.sleep(0.1)

    live_hwnd = find_main_hwnd(proc.pid) or hwnd
    if not user32.PostMessageW(live_hwnd, WM_CLOSE, 0, 0):
        print("FAIL: T-BLD-04: Failed to post WM_CLOSE to main HWND.")
        sys.exit(1)

    try:
        rc = proc.wait(timeout=15.0)
    except subprocess.TimeoutExpired:
        print("FAIL: T-BLD-04: Process did not exit within 15 s after WM_CLOSE.")
        sys.exit(1)

    if rc != 0:
        print(f"FAIL: T-BLD-04: Shipping executable exited with non-zero code {rc}.")
        sys.exit(1)
finally:
    if proc.poll() is None:
        proc.kill()
        proc.wait()

after_crashes = set()
if crashes_dir.is_dir():
    after_crashes = {p.name for p in crashes_dir.iterdir() if p.is_dir()}
new_crashes = sorted(after_crashes - before_crashes)
if new_crashes:
    print(f"FAIL: T-BLD-04: New crash folder(s) created under Saved/Crashes: {', '.join(new_crashes)}")
    sys.exit(1)

print("T-BLD-04 launch smoke passed (HWND appeared, 5 s steady run, WM_CLOSE exit 0, 0 crash folders).")
PY
        smoke_exit=$?
        set -e

        if [[ ${smoke_exit} -ne 0 ]]; then
            echo "FAIL: T-BLD-04 launch smoke failed. See ${log_file}" >&2
            return "${smoke_exit}"
        fi
    fi

    echo "RESULT: PASS" | tee -a "${log_file}"
    return 0
}

run_playtest_suite() {
    local log_file="${VERIFY_DIR}/${GIT_SHA}-playtest.log"
    write_log_header "${log_file}" "playtest"

    if [[ -z "${UE_ROOT:-}" ]]; then
        echo "FAIL: UE_ROOT environment variable is not set." | tee -a "${log_file}" >&2
        return 1
    fi
    if [[ ! -d "${UE_ROOT}" ]]; then
        echo "FAIL: UE_ROOT directory does not exist: '${UE_ROOT}'." | tee -a "${log_file}" >&2
        return 1
    fi

    local run_uat=""
    if [[ -f "${UE_ROOT}/Engine/Build/BatchFiles/RunUAT.bat" ]]; then
        run_uat="${UE_ROOT}/Engine/Build/BatchFiles/RunUAT.bat"
    elif [[ -f "${UE_ROOT}/Engine/Build/BatchFiles/RunUAT.sh" ]]; then
        run_uat="${UE_ROOT}/Engine/Build/BatchFiles/RunUAT.sh"
    else
        echo "FAIL: RunUAT not found under UE_ROOT='${UE_ROOT}'." | tee -a "${log_file}" >&2
        return 1
    fi

    local playtest_config="${MURIM_PLAYTEST_CONFIG:-Development}"
    case "${playtest_config}" in
        Development|Test) ;;
        *)
            echo "FAIL: MURIM_PLAYTEST_CONFIG must be 'Development' or 'Test' (got '${playtest_config}')." | tee -a "${log_file}" >&2
            return 1
            ;;
    esac

    local project_ver
    project_ver="$(read_project_version)"
    local git_full_sha
    git_full_sha="$(git rev-parse HEAD 2>/dev/null || echo "${GIT_SHA}")"

    local playtest_archive_dir="${VERIFY_DIR}/PlaytestBuild-${GIT_SHA}"
    local playtest_out_dir="${VERIFY_DIR}/${GIT_SHA}-playtest"
    local gauntlet_tmp_root="${VERIFY_DIR}/GauntletTmp-${GIT_SHA}"
    rm -rf "${playtest_archive_dir}" "${playtest_out_dir}" "${gauntlet_tmp_root}"
    mkdir -p "${playtest_archive_dir}" "${playtest_out_dir}/captures" "${playtest_out_dir}/metrics" "${gauntlet_tmp_root}"

    local project_native archive_native out_native
    project_native="$(to_native_path "${PROJECT_FILE}")"
    archive_native="$(to_native_path "${playtest_archive_dir}")"
    out_native="$(to_native_path "${playtest_out_dir}")"

    echo "Playtest config: ${playtest_config}" | tee -a "${log_file}"

    local build_exit=0
    set +e
    run_uat_cli "${run_uat}" BuildCookRun \
        -project="${project_native}" \
        -noP4 \
        -platform=Win64 \
        -clientconfig="${playtest_config}" \
        -serverconfig="${playtest_config}" \
        -cook -build -stage -pak -archive \
        -archivedirectory="${archive_native}" \
        -utf8output -unattended \
        >> "${log_file}" 2>&1
    build_exit=$?
    set -e

    if [[ ${build_exit} -ne 0 ]]; then
        echo "FAIL: Playtest BuildCookRun (${playtest_config}) exited with code ${build_exit}. See ${log_file}" >&2
        return "${build_exit}"
    fi

    local run_pass1=1
    local run_pass2=0
    if [[ -z "${FILTER}" ]]; then
        run_pass1=1
        run_pass2=1
    else
        if echo "${FILTER}" | grep -Eiq '(^|,)[[:space:]]*(PT-?25|Murim\.Playtest\.PT25)'; then
            run_pass2=1
        fi
        # If filter is strictly PT-25 only, skip Pass 1.
        if echo "${FILTER}" | grep -Eiq '^[[:space:]]*(PT-?25|Murim\.Playtest\.PT25[^,]*)[[:space:]]*$'; then
            run_pass1=0
        fi
    fi

    if [[ ${run_pass1} -eq 1 ]]; then
        local pass1_tmp="${gauntlet_tmp_root}/pass1"
        local pass1_logs="${gauntlet_tmp_root}/pass1_logs"
        mkdir -p "${pass1_tmp}" "${pass1_logs}"
        local pass1_tmp_native pass1_logs_native
        pass1_tmp_native="$(to_native_path "${pass1_tmp}")"
        pass1_logs_native="$(to_native_path "${pass1_logs}")"

        local filter_arg=""
        if [[ -n "${FILTER}" ]]; then
            if [[ "${FILTER}" =~ [[:space:]\"\'\&\|\;\<\>\^\`] ]]; then
                echo "FAIL: --filter for playtest must not contain whitespace or shell metacharacters: ${FILTER}" >&2
                return 2
            fi
            filter_arg=" -MurimPlaytestFilter=${FILTER}"
        fi

        echo "--- Pass 1 (Main Gauntlet session) ---" >> "${log_file}"
        local p1_exit=0
        set +e
        run_uat_cli "${run_uat}" RunUnreal \
            -project="${project_native}" \
            -build="${archive_native}" \
            -platform=Win64 \
            -configuration="${playtest_config}" \
            -test=DefaultTest \
            -WindowMode=WindowedFullscreen \
            -ResX=1920 -ResY=1080 \
            -unattended \
            -MaxDuration=1200 \
            -TempDir="${pass1_tmp_native}" \
            -LogDir="${pass1_logs_native}" \
            -args="-gauntlet=MurimPlaytestController -MurimPlaytestOutDir=${out_native} -MurimPlaytestRequireScenarios -ResX=1920 -ResY=1080 -WindowedFullscreen -NoSound -NoVSync${filter_arg}" \
            >> "${log_file}" 2>&1
        p1_exit=$?
        set -e

        if [[ ${p1_exit} -ne 0 ]]; then
            echo "FAIL: Gauntlet Pass 1 exited with code ${p1_exit}. See ${log_file}" >&2
            return "${p1_exit}"
        fi
    fi

    if [[ ${run_pass2} -eq 1 ]]; then
        echo "--- Pass 2 (PT-25 4-launch seed isolation) ---" >> "${log_file}"
        local -a pt25_tags=("unseeded_1" "unseeded_2" "seeded_1" "seeded_2")
        local -a pt25_seeds=("" "" "-MurimSeed=1337" "-MurimSeed=1337")
        local idx
        for idx in 0 1 2 3; do
            local tag="${pt25_tags[$idx]}"
            local seed_arg="${pt25_seeds[$idx]}"
            local p2_out="${playtest_out_dir}/pt25_${tag}"
            local p2_tmp="${gauntlet_tmp_root}/pt25_${tag}"
            local p2_logs="${gauntlet_tmp_root}/pt25_${tag}_logs"
            mkdir -p "${p2_out}" "${p2_tmp}" "${p2_logs}"
            local p2_out_native p2_tmp_native p2_logs_native
            p2_out_native="$(to_native_path "${p2_out}")"
            p2_tmp_native="$(to_native_path "${p2_tmp}")"
            p2_logs_native="$(to_native_path "${p2_logs}")"

            local extra_seed=""
            if [[ -n "${seed_arg}" ]]; then
                extra_seed=" ${seed_arg}"
            fi

            echo "Running PT-25 session: ${tag}" >> "${log_file}"
            local p2_exit=0
            set +e
            run_uat_cli "${run_uat}" RunUnreal \
                -project="${project_native}" \
                -build="${archive_native}" \
                -platform=Win64 \
                -configuration="${playtest_config}" \
                -test=DefaultTest \
                -WindowMode=WindowedFullscreen \
                -ResX=1920 -ResY=1080 \
                -unattended \
                -MaxDuration=240 \
                -TempDir="${p2_tmp_native}" \
                -LogDir="${p2_logs_native}" \
                -args="-gauntlet=MurimPlaytestController -MurimPlaytestMode=PT25 -MurimPlaytestFilter=PT-25 -MurimPlaytestTag=${tag} -MurimPlaytestOutDir=${p2_out_native} -MurimPlaytestRequireScenarios -ResX=1920 -ResY=1080 -WindowedFullscreen -NoSound -NoVSync${extra_seed}" \
                >> "${log_file}" 2>&1
            p2_exit=$?
            set -e

            if [[ ${p2_exit} -ne 0 ]]; then
                echo "FAIL: Gauntlet PT-25 (${tag}) exited with code ${p2_exit}. See ${log_file}" >&2
                return "${p2_exit}"
            fi
            if [[ -f "${p2_out}/pt25_${tag}.json" ]]; then
                cp "${p2_out}/pt25_${tag}.json" "${playtest_out_dir}/pt25_${tag}.json"
            fi
        done
    fi

    local py_bin
    py_bin="$(find_python)"
    local repo_py out_py
    repo_py="$(to_python_path "${py_bin}" "${REPO_ROOT}")"
    out_py="$(to_python_path "${py_bin}" "${playtest_out_dir}")"

    local eval_exit=0
    set +e
    "${py_bin}" - "${repo_py}" "${out_py}" "${project_ver}" "${GIT_SHA}" "${git_full_sha}" "${UTC_NOW}" "${playtest_config}" "${run_pass1}" "${run_pass2}" "${FILTER}" "${REQUIRE_BASELINES}" <<'PY' >> "${log_file}" 2>&1
import json
import struct
import sys
import zlib
from pathlib import Path

repo = Path(sys.argv[1])
out_dir = Path(sys.argv[2])
project_ver = sys.argv[3]
short_sha = sys.argv[4]
full_sha = sys.argv[5]
utc_now = sys.argv[6]
playtest_config = sys.argv[7]
ran_pass1 = sys.argv[8] == "1"
ran_pass2 = sys.argv[9] == "1"
filter_expr = sys.argv[10].strip()
require_baselines = sys.argv[11] == "1"

errors = []


def paeth_predictor(a: int, b: int, c: int) -> int:
    p = a + b - c
    pa = abs(p - a)
    pb = abs(p - b)
    pc = abs(p - c)
    if pa <= pb and pa <= pc:
        return a
    if pb <= pc:
        return b
    return c


def decode_png_rgb(png_path: Path):
    raw = png_path.read_bytes()
    if raw[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError(f"Invalid PNG signature: {png_path.name}")
    pos = 8
    width = height = bit_depth = color_type = interlace = 0
    idat_parts = []
    while pos + 8 <= len(raw):
        length, ctype = struct.unpack_from(">I4s", raw, pos)
        pos += 8
        data = raw[pos : pos + length]
        pos += length + 4  # skip CRC
        if ctype == b"IHDR":
            width, height, bit_depth, color_type, comp, filt, interlace = struct.unpack(">IIBBBBB", data)
            if comp != 0 or filt != 0 or interlace != 0:
                raise ValueError(f"Unsupported PNG compression/filter/interlace in {png_path.name}")
        elif ctype == b"IDAT":
            idat_parts.append(data)
        elif ctype == b"IEND":
            break

    if width <= 0 or height <= 0 or bit_depth != 8 or color_type not in (2, 6, 0, 4):
        raise ValueError(f"Unsupported PNG format ({width}x{height} bpp={bit_depth} ct={color_type}) in {png_path.name}")

    bpp = {0: 1, 2: 3, 4: 2, 6: 4}[color_type]
    stride = width * bpp
    decompressed = zlib.decompress(b"".join(idat_parts))
    expected_len = height * (1 + stride)
    if len(decompressed) != expected_len:
        raise ValueError(f"Unexpected decompressed PNG size in {png_path.name}")

    rgb = bytearray(width * height * 3)
    prev_row = bytearray(stride)
    src = 0
    dst = 0
    for _ in range(height):
        ftype = decompressed[src]
        src += 1
        row = bytearray(decompressed[src : src + stride])
        src += stride
        if ftype == 1:
            for i in range(bpp, stride):
                row[i] = (row[i] + row[i - bpp]) & 0xFF
        elif ftype == 2:
            for i in range(stride):
                row[i] = (row[i] + prev_row[i]) & 0xFF
        elif ftype == 3:
            for i in range(stride):
                left = row[i - bpp] if i >= bpp else 0
                row[i] = (row[i] + ((left + prev_row[i]) >> 1)) & 0xFF
        elif ftype == 4:
            for i in range(stride):
                a = row[i - bpp] if i >= bpp else 0
                b = prev_row[i]
                c = prev_row[i - bpp] if i >= bpp else 0
                row[i] = (row[i] + paeth_predictor(a, b, c)) & 0xFF
        elif ftype != 0:
            raise ValueError(f"Unknown PNG filter {ftype} in {png_path.name}")

        if color_type == 2:
            rgb[dst : dst + width * 3] = row
            dst += width * 3
        elif color_type == 6:
            for x in range(0, stride, 4):
                rgb[dst] = row[x]
                rgb[dst + 1] = row[x + 1]
                rgb[dst + 2] = row[x + 2]
                dst += 3
        elif color_type == 0:
            for x in range(stride):
                v = row[x]
                rgb[dst] = v
                rgb[dst + 1] = v
                rgb[dst + 2] = v
                dst += 3
        elif color_type == 4:
            for x in range(0, stride, 2):
                v = row[x]
                rgb[dst] = v
                rgb[dst + 1] = v
                rgb[dst + 2] = v
                dst += 3
        prev_row = row

    return width, height, rgb


def compare_png_ssim_mae(cand_path: Path, base_path: Path):
    w1, h1, rgb1 = decode_png_rgb(cand_path)
    w2, h2, rgb2 = decode_png_rgb(base_path)
    if (w1, h1) != (w2, h2):
        raise ValueError(f"Resolution mismatch for {cand_path.name}: {w1}x{h1} vs {w2}x{h2}")

    npix = w1 * h1
    sum_abs = [0, 0, 0]
    y1 = [0.0] * npix
    y2 = [0.0] * npix
    for i in range(npix):
        p = i * 3
        r1, g1, b1 = rgb1[p], rgb1[p + 1], rgb1[p + 2]
        r2, g2, b2 = rgb2[p], rgb2[p + 1], rgb2[p + 2]
        sum_abs[0] += abs(r1 - r2)
        sum_abs[1] += abs(g1 - g2)
        sum_abs[2] += abs(b1 - b2)
        y1[i] = 0.2126 * r1 + 0.7152 * g1 + 0.0722 * b1
        y2[i] = 0.2126 * r2 + 0.7152 * g2 + 0.0722 * b2

    max_mae = max(s / (npix * 255.0) for s in sum_abs)

    # Wang et al. 8x8 non-overlapping block luminance SSIM (L=255, C1=6.5025, C2=58.5225)
    c1 = 6.5025
    c2 = 58.5225
    blocks_x = w1 // 8
    blocks_y = h1 // 8
    ssim_sum = 0.0
    block_count = blocks_x * blocks_y
    for by in range(blocks_y):
        y_off = by * 8
        for bx in range(blocks_x):
            x_off = bx * 8
            s1 = 0.0
            s2 = 0.0
            for dy in range(8):
                row_idx = (y_off + dy) * w1 + x_off
                for dx in range(8):
                    idx = row_idx + dx
                    s1 += y1[idx]
                    s2 += y2[idx]
            mu1 = s1 / 64.0
            mu2 = s2 / 64.0
            v1 = 0.0
            v2 = 0.0
            cov = 0.0
            for dy in range(8):
                row_idx = (y_off + dy) * w1 + x_off
                for dx in range(8):
                    idx = row_idx + dx
                    d1 = y1[idx] - mu1
                    d2 = y2[idx] - mu2
                    v1 += d1 * d1
                    v2 += d2 * d2
                    cov += d1 * d2
            v1 /= 63.0
            v2 /= 63.0
            cov /= 63.0
            num = (2.0 * mu1 * mu2 + c1) * (2.0 * cov + c2)
            den = (mu1 * mu1 + mu2 * mu2 + c1) * (v1 + v2 + c2)
            ssim_sum += (num / den) if den != 0.0 else 1.0

    mean_ssim = (ssim_sum / block_count) if block_count > 0 else 0.0
    return mean_ssim, max_mae


scenarios_by_id = {}
quit_requested_by_scenario = False

if ran_pass1:
    manifest_path = out_dir / "playtest_results.json"
    if not manifest_path.is_file():
        errors.append(f"Missing Pass 1 results manifest: {manifest_path.name}")
    else:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        quit_requested_by_scenario = bool(manifest.get("quit_requested_by_scenario", False))
        for item in manifest.get("scenarios", []):
            sid = item.get("id", "")
            scenarios_by_id[sid] = item
            if item.get("status") != "PASS":
                errs = "; ".join(item.get("errors", []))
                errors.append(f"{sid} ({item.get('name')}) failed: {errs}")
        if not filter_expr:
            expected_pass1 = [f"PT-{i}" for i in range(1, 31) if i != 25]
            missing = [sid for sid in expected_pass1 if sid not in scenarios_by_id]
            if missing:
                errors.append(f"Pass 1 missing expected scenarios: {', '.join(missing)}")
            if not quit_requested_by_scenario:
                errors.append("Pass 1 PT-22 did not record quit_requested_by_scenario=true")

pt25_summary = {}
if ran_pass2:
    tags = ["unseeded_1", "unseeded_2", "seeded_1", "seeded_2"]
    pt25_data = {}
    for tag in tags:
        p = out_dir / f"pt25_{tag}.json"
        if not p.is_file():
            errors.append(f"PT-25 missing output JSON: {p.name}")
            continue
        obj = json.loads(p.read_text(encoding="utf-8"))
        pt25_data[tag] = obj
        if (obj.get("year"), obj.get("season"), obj.get("day"), obj.get("weather"), obj.get("speed")) != (
            1,
            "Spring",
            1,
            "Clear",
            "Ordinary",
        ):
            errors.append(f"PT-25 {tag} did not start at Year 1 Spring Day 1 Clear Ordinary: {obj}")
        if obj.get("save_file_count", -1) != 0:
            errors.append(f"PT-25 {tag} reported non-zero save_file_count: {obj.get('save_file_count')}")

    if len(pt25_data) == 4:
        u1, u2 = pt25_data["unseeded_1"], pt25_data["unseeded_2"]
        s1, s2 = pt25_data["seeded_1"], pt25_data["seeded_2"]
        if u1.get("schedule_hash_30d") == u2.get("schedule_hash_30d") or u1.get("spells_30d") == u2.get("spells_30d"):
            errors.append(
                f"PT-25 unseeded sessions did not diverge (hash1={u1.get('schedule_hash_30d')} hash2={u2.get('schedule_hash_30d')})"
            )
        if s1.get("seed") != 1337 or s2.get("seed") != 1337:
            errors.append(f"PT-25 seeded runs had unexpected seeds: {s1.get('seed')}, {s2.get('seed')}")
        if s1.get("schedule_hash_30d") != s2.get("schedule_hash_30d") or s1.get("spells_30d") != s2.get("spells_30d"):
            errors.append("PT-25 seeded (-MurimSeed=1337) 30-day weather schedules were not bit-identical")

        pt25_ok = not any(e.startswith("PT-25") for e in errors)
        pt25_summary = {
            "unseeded_seeds": [u1.get("seed"), u2.get("seed")],
            "unseeded_hashes": [u1.get("schedule_hash_30d"), u2.get("schedule_hash_30d")],
            "seeded_hash": s1.get("schedule_hash_30d"),
            "status": "PASS" if pt25_ok else "FAIL",
        }
        scenarios_by_id["PT-25"] = {
            "id": "PT-25",
            "name": "Murim.Playtest.PT25_FreshStartSeedIsolation",
            "kind": "Assert",
            "status": "PASS" if pt25_ok else "FAIL",
            "duration_s": 0.0,
            "captures": [],
            "notes": [
                f"unseeded hashes {u1.get('schedule_hash_30d')[:8]} != {u2.get('schedule_hash_30d')[:8]}; "
                f"seeded(1337) hash {s1.get('schedule_hash_30d')[:8]} identical; 0 saves"
            ],
        }

# Verify performance telemetry files & thresholds for PT-28, PT-29, PT-30 (and PT-18 CSV presence).
metrics_dir = out_dir / "metrics"
perf_summaries = {}
for pid in ("PT-18", "PT-28", "PT-29", "PT-30"):
    if pid not in scenarios_by_id:
        continue
    csv_path = metrics_dir / f"{pid}.csv"
    sum_path = metrics_dir / f"{pid}_summary.json"
    if not csv_path.is_file() or not sum_path.is_file():
        errors.append(f"{pid} missing metrics CSV or summary JSON")
        continue
    summary = json.loads(sum_path.read_text(encoding="utf-8"))
    perf_summaries[pid] = summary
    if pid == "PT-28":
        if summary.get("avg_ms", 999.0) > 16.7:
            errors.append(f"PT-28 avg_ms {summary.get('avg_ms'):.3f} > 16.7")
        if summary.get("p99_ms", 999.0) > 22.0:
            errors.append(f"PT-28 p99_ms {summary.get('p99_ms'):.3f} > 22.0")
        if summary.get("avg_gpu_ms", 999.0) > 15.5:
            errors.append(f"PT-28 avg_gpu_ms {summary.get('avg_gpu_ms'):.3f} > 15.5")
        if summary.get("avg_game_ms", 999.0) > 8.0:
            errors.append(f"PT-28 avg_game_ms {summary.get('avg_game_ms'):.3f} > 8.0")
    elif pid == "PT-29":
        if summary.get("avg_ms", 999.0) > 22.0:
            errors.append(f"PT-29 avg_ms {summary.get('avg_ms'):.3f} > 22.0")
        if summary.get("p99_ms", 999.0) > 28.0:
            errors.append(f"PT-29 p99_ms {summary.get('p99_ms'):.3f} > 28.0")
        if summary.get("avg_gpu_ms", 999.0) > 20.5:
            errors.append(f"PT-29 avg_gpu_ms {summary.get('avg_gpu_ms'):.3f} > 20.5")
    elif pid == "PT-30":
        if summary.get("hitch_count", 999) > 0:
            errors.append(f"PT-30 hitch_count {summary.get('hitch_count')} > 0")
        if summary.get("peak_draws", 999999) > 2500:
            errors.append(f"PT-30 peak_draws {summary.get('peak_draws')} > 2500")
        if summary.get("mem_drift_mib", 999.0) > 50.0:
            errors.append(f"PT-30 mem_drift_mib {summary.get('mem_drift_mib'):.2f} > 50.0")
        if summary.get("peak_vram_mib", 999999.0) > 5500.0:
            errors.append(f"PT-30 peak_vram_mib {summary.get('peak_vram_mib'):.2f} > 5500.0")

# Compare captures against tests/playtest/baselines/v<project_ver>/
captures_dir = out_dir / "captures"
baselines_dir = repo / "tests" / "playtest" / "baselines" / f"v{project_ver}"
capture_files = sorted(captures_dir.glob("*.png")) if captures_dir.is_dir() else []

capture_results = []
needs_visual_review_count = 0
baseline_pass_count = 0

for cap_path in capture_files:
    try:
        cw, ch, _ = decode_png_rgb(cap_path)
    except Exception as exc:
        errors.append(f"Invalid PNG capture {cap_path.name}: {exc}")
        capture_results.append((cap_path.name, "FAIL", "-", "-", str(exc)))
        continue

    base_path = baselines_dir / cap_path.name
    if not base_path.is_file():
        needs_visual_review_count += 1
        capture_results.append((cap_path.name, "NEEDS_VISUAL_REVIEW", "-", "-", f"{cw}x{ch}; no approved baseline"))
        if require_baselines:
            errors.append(f"Missing approved baseline (--require-baselines): {base_path.as_posix()}")
        continue

    try:
        ssim, mae = compare_png_ssim_mae(cap_path, base_path)
    except Exception as exc:
        errors.append(f"Baseline comparison error for {cap_path.name}: {exc}")
        capture_results.append((cap_path.name, "FAIL", "-", "-", str(exc)))
        continue

    ok = (ssim >= 0.96) and (mae <= 6.0 / 255.0)
    status = "PASS" if ok else "FAIL"
    if ok:
        baseline_pass_count += 1
    else:
        errors.append(f"Visual regression for {cap_path.name}: SSIM={ssim:.4f} (min 0.96), MAE={mae:.5f} (max {6.0/255.0:.5f})")
    capture_results.append((cap_path.name, status, f"{ssim:.4f}", f"{mae*255.0:.2f}/255", f"{cw}x{ch}"))

if not filter_expr and len(capture_files) < 40:
    errors.append(f"Expected >= 40 playtest capture PNGs, found {len(capture_files)}")

visual_overall_status = "PASS"
if any(r[1] == "FAIL" for r in capture_results):
    visual_overall_status = "FAIL"
elif needs_visual_review_count > 0:
    visual_overall_status = "NEEDS_VISUAL_REVIEW"

# Write tests/playtest/v<project_ver>.md when running full unfiltered playtest suite.
if not filter_expr:
    report_path = repo / "tests" / "playtest" / f"v{project_ver}.md"
    report_path.parent.mkdir(parents=True, exist_ok=True)
    lines = [
        f"# The Winds of Murim — v{project_ver} Automated Playtest Report (`DEC-063`)",
        "",
        "| Field | Value |",
        "|---|---|",
        f"| **Version** | `{project_ver}` |",
        f"| **Specs** | `docs/specs/v0.1.0.md`, `docs/specs/v{project_ver}-technical.md` (§3.3.4, §3.4.3, §3.4.4, §6.5) |",
        f"| **Verified Code Commit** | `{full_sha}` (`{short_sha}`) |",
        f"| **Build Configuration** | `Win64 {playtest_config}` (Gauntlet `UMurimPlaytestController`) |",
        f"| **Execution Timestamp (UTC)** | `{utc_now}` |",
        f"| **Visual Review Status** | `{visual_overall_status}` ({baseline_pass_count} baseline-matched, {needs_visual_review_count} awaiting Designer baseline approval in `tests/playtest/baselines/v{project_ver}/`) |",
        f"| **Candidate Captures Path** | `Saved/Verify/{short_sha}-playtest/captures/` ({len(capture_files)} PNGs @ `1920x1080`) |",
        "",
        "---",
        "",
        "## Playtest Scenarios (`PT-1`–`PT-30`)",
        "",
        "| ID | Name | Kind | Status | Duration (s) | Captures / Notes |",
        "|---|---|---|---|---|---|",
    ]
    for idx in range(1, 31):
        sid = f"PT-{idx}"
        rec = scenarios_by_id.get(sid)
        if not rec:
            lines.append(f"| `{sid}` | `<missing>` | - | FAIL | 0.00 | Missing from run |")
            continue
        caps = ", ".join(rec.get("captures", []))
        notes = "; ".join(rec.get("notes", []))
        detail = "; ".join(part for part in (caps, notes) if part) or "-"
        lines.append(
            f"| `{sid}` | `{rec.get('name')}` | {rec.get('kind')} | {rec.get('status')} | {rec.get('duration_s', 0.0):.2f} | {detail} |"
        )

    lines.extend(
        [
            "",
            "---",
            "",
            "## Performance Telemetry (`§3.3.4`, `PT-28`–`PT-30`)",
            "",
            "| Scenario | Samples | Avg Frame (ms) | P99 Frame (ms) | Avg GPU (ms) | Avg Game (ms) | Hitches (>50 ms) | Peak Draws | Mem Drift (MiB) | Peak VRAM (MiB) | Budget |",
            "|---|---|---|---|---|---|---|---|---|---|---|",
        ]
    )
    budgets = {
        "PT-28": "Avg<=16.7, P99<=22.0, GPU<=15.5, Game<=8.0",
        "PT-29": "Avg<=22.0, P99<=28.0, GPU<=20.5",
        "PT-30": "Hitches==0, Draws<=2500, Drift<=50.0, VRAM<=5500",
    }
    for pid in ("PT-28", "PT-29", "PT-30"):
        s = perf_summaries.get(pid, {})
        lines.append(
            f"| `{pid}` | {s.get('sample_count', 0)} | {s.get('avg_ms', 0.0):.3f} | {s.get('p99_ms', 0.0):.3f} | "
            f"{s.get('avg_gpu_ms', 0.0):.3f} | {s.get('avg_game_ms', 0.0):.3f} | {s.get('hitch_count', 0)} | "
            f"{s.get('peak_draws', 0)} | {s.get('mem_drift_mib', 0.0):.2f} | {s.get('peak_vram_mib', 0.0):.2f} | {budgets[pid]} |"
        )

    if pt25_summary:
        lines.extend(
            [
                "",
                "---",
                "",
                "## Seed Isolation (`PT-25`)",
                "",
                f"- **Unseeded launch seeds:** `{pt25_summary['unseeded_seeds'][0]}` vs `{pt25_summary['unseeded_seeds'][1]}`",
                f"- **Unseeded 30-day weather hashes:** `{pt25_summary['unseeded_hashes'][0]}` != `{pt25_summary['unseeded_hashes'][1]}`",
                f"- **Seeded (`-MurimSeed=1337`) 30-day hash (2 launches):** `{pt25_summary['seeded_hash']}` (bit-identical)",
                "- **Save files on disk:** `0`",
            ]
        )

    lines.extend(
        [
            "",
            "---",
            "",
            "## Visual Captures (`DEC-068`)",
            "",
            "| Capture | Status | SSIM (>= 0.96) | Max Channel MAE (<= 6/255) | Notes |",
            "|---|---|---|---|---|",
        ]
    )
    for cname, cstatus, ssim_s, mae_s, cnote in capture_results:
        lines.append(f"| `{cname}` | {cstatus} | {ssim_s} | {mae_s} | {cnote} |")

    report_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Wrote playtest report: {report_path.as_posix()}")

if errors:
    for err in errors:
        print(f"FAIL: {err}")
    sys.exit(1)

print(
    f"Playtest verification passed ({len(scenarios_by_id)} scenarios, {len(capture_files)} captures, visual={visual_overall_status})."
)
PY
    eval_exit=$?
    set -e

    if [[ ${eval_exit} -ne 0 ]]; then
        echo "FAIL: Playtest verification/comparison failed. See ${log_file}" >&2
        return "${eval_exit}"
    fi

    echo "RESULT: PASS" | tee -a "${log_file}"
    return 0
}

run_selected_suite() {
    local s="$1"
    case "${s}" in
        core)
            run_automation_suite "core" "Murim.Core" "-nullrhi" "${REPO_ROOT}/Source/MurimCore/Private/Tests"
            ;;
        engine)
            run_automation_suite "engine" "Murim.Game" "-RenderOffscreen" "${REPO_ROOT}/Source/MurimGame/Private/Tests"
            ;;
        art)
            run_art_suite
            ;;
        build)
            run_build_suite
            ;;
        playtest)
            run_playtest_suite
            ;;
    esac
}

if [[ -n "${SUITE}" ]]; then
    run_selected_suite "${SUITE}"
    exit $?
fi

SUMMARY_LOG="${VERIFY_DIR}/${GIT_SHA}-all.log"
write_log_header "${SUMMARY_LOG}" "all"

for s in core engine art build playtest; do
    echo ">>> Running suite: ${s}" | tee -a "${SUMMARY_LOG}"
    run_selected_suite "${s}"
    echo ">>> Completed suite: ${s}" | tee -a "${SUMMARY_LOG}"
done

echo "RESULT: PASS (all suites)" | tee -a "${SUMMARY_LOG}"
