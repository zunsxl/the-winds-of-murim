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

usage() {
    cat <<'EOF'
Usage: bash tools/verify-all.sh [--suite <core|engine|art|build>] [--filter <expr>] [--require-all] [--skip-launch-smoke]

Options:
  --suite <name>       Run a single verification suite: core, engine, art, or build.
                       If omitted, runs all four suites in order.
  --filter <expr>      Optional Automation test prefix (for core/engine) or ART-ID list (for art).
  --require-all        Fail instead of skipping when tests or ArtSource/v* are absent; rejects --skip-launch-smoke.
  --skip-launch-smoke  Skip T-BLD-04 Shipping launch smoke check (local headless iteration only; invalid with --require-all).
  -h, --help           Show this help text.

Environment variables:
  UE_ROOT          Root directory of Unreal Engine 5.8 (required for build; fallback for UE_EDITOR_CMD).
  UE_EDITOR_CMD    Path to UnrealEditor-Cmd executable (required for core and engine suites).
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
        core|engine|art|build) ;;
        *)
            echo "Error: invalid suite '${SUITE}'. Expected one of: core, engine, art, build." >&2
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
    "${run_uat}" BuildCookRun \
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
    esac
}

if [[ -n "${SUITE}" ]]; then
    run_selected_suite "${SUITE}"
    exit $?
fi

SUMMARY_LOG="${VERIFY_DIR}/${GIT_SHA}-all.log"
write_log_header "${SUMMARY_LOG}" "all"

for s in core engine art build; do
    echo ">>> Running suite: ${s}" | tee -a "${SUMMARY_LOG}"
    run_selected_suite "${s}"
    echo ">>> Completed suite: ${s}" | tee -a "${SUMMARY_LOG}"
done

echo "RESULT: PASS (all suites)" | tee -a "${SUMMARY_LOG}"
