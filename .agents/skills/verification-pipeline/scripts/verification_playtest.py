#!/usr/bin/env python3
"""Play one commit of the game on this host and report what a machine can see. Also briefs and checks the art auditor.

  python -B verification_playtest.py play --repo R --sha S --run-dir D --label before [--changed-files F.json] [--quick]
  python -B verification_playtest.py look --run-dir D --views tower,shrine --conditions noon,night

`play` writes D/playtest-<label>.json last, so its existence means finished. Three outcomes are possible:
  played       the game ran. Findings can still hold what went wrong in it.
  broken       this commit does not compile, boot, load the city or finish. It stops a merge, so it needs proof.
  unavailable  this host could not play. It says nothing about the commit.
The game runs in a Git worktree of its own that stays warm between nights. The engine tools of the played commit start
Unreal, and they queue for the host's shared slots by themselves.
"""

from __future__ import annotations

import sys

sys.dont_write_bytecode = True

import argparse
import contextlib
import datetime as dt
import hashlib
import json
import math
import os
import re
import shutil
import subprocess
import time
import uuid
from pathlib import Path
from typing import Any, Callable, Iterator

SCRIPT_DIR = Path(__file__).resolve().parent
RELEASE_SCRIPTS = SCRIPT_DIR.parents[1] / "release-pipeline" / "scripts"
for _folder in (SCRIPT_DIR, RELEASE_SCRIPTS):
    if str(_folder) not in sys.path:
        sys.path.insert(0, str(_folder))

import release_pipeline_flow as flow  # noqa: E402
import release_pipeline_state as state_mod  # noqa: E402
import verification_scope as scope_mod  # noqa: E402
import verification_visual_checks as visual_checks  # noqa: E402

SCHEMA = 1
GATE = "playtest"
AUDIT_GATE = "art-audit"
DEFAULT_DDC_DIR = "~/.t3/murim-ue-ddc"
WARM_CACHE_DIRS = ("Binaries",)
WARM_CACHE_FILES = ("Saved/Crossings/editor_build.json", "Saved/Crossings/inspected.txt")
GAME_MAP = "/Game/Maps/L_ShuangjinCrossings"
ENGINE = "tools/shuangjin/engine"
# What the map inspection reads besides the map and the assets. The engine's own stamp covers only those two.
INSPECTION_INPUTS = (
    "Staging/Crossings/Manifest/*.json", "Staging/Crossings/Placements/*.json", "tools/shuangjin/common/frame.py",
    *(f"{ENGINE}/{name}.py" for name in ("inspect_map", "run", "session", "tables", "ue_util")),
)
INSPECTED_INPUTS = Path("Saved/Crossings/inspected_inputs.txt")
HOOK_CPP = "Source/MurimGame/Private/Automation/MurimPlaytestHookSubsystem.cpp"
HERO_CPP = "Source/MurimGame/Private/Hero/MurimHeroMovementComponent.cpp"
HERO_CAMERA_CPP = "Source/MurimGame/Private/Hero/MurimHeroCameraComponent.cpp"
SHOTS = Path("Saved/PlaytestCaptures")
GAME_LOGS = Path("Saved/Crossings/logs")
WALK_SETTINGS = "Saved/Playtest/verification_walk.ini"
PRESETS = {"epic": ("Epic", 2560, 1440), "low": ("Low", 1920, 1080)}
SCRIPT_PASS, SCRIPT_FAIL = "Playtest script finished: PASS", "Playtest script finished: FAIL"
BATCH_FINISH_RE = re.compile(r"Playtest batch finished:\s*(PASS|FAIL)\s*\((\d+)/(\d+)\)")
TRACEBACK_RE = re.compile(r"Traceback \(most recent call last\):")
SJX_NONZERO_EXIT_RE = re.compile(r"\[SJX\] FAILED exit=(?!0\b)(-?\d+)\b")
WAIT_READY_RE = re.compile(r"Playtest assertion failed: wait_ready\b")
QUICK_TOUR, QUICK_CHANGED = 4, 3
VIEWS_PER_DISTRICT = 3
STALLED_MINUTES = 25
MAX_LOG_FINDINGS = 20
MAX_QUOTED = 600
EXPECTED_FOV_DEG = 75.0
FOV_TOLERANCE_DEG = 0.5


class HostProblem(RuntimeError):
    """This host cannot play now. The commit is not to blame."""


class BrokenCommit(RuntimeError):
    """The commit itself does not build, boot, load the city or finish."""

    def __init__(self, reason: str, findings: list[dict[str, Any]]) -> None:
        super().__init__(reason)
        self.findings = findings


class TimeUp(RuntimeError):
    """The time for this playtest is used up."""


class Clock:
    """The one deadline that every step shares."""

    def __init__(self, minutes: float) -> None:
        self.minutes = minutes
        self.end = time.monotonic() + minutes * 60

    def left(self) -> float:
        seconds = self.end - time.monotonic()
        if seconds <= 0:
            raise TimeUp(f"The playtest used up its {self.minutes:g} minutes.")
        return seconds


def finding(check: str, severity: str, location: str, message: str, fix: str, evidence: list[str] | None = None) -> dict[str, Any]:
    made: dict[str, Any] = flow.make_finding(GATE, check, severity, location, message, fix)
    return {**made, "evidence": evidence} if evidence else made


# ---------------------------------------------------------------------------
# Processes: every one has a log and a deadline, and none outlives it
# ---------------------------------------------------------------------------


kill_tree = flow.kill_tree


def _ddc_env(cwd: Path, extra_env: dict[str, str] | None = None) -> dict[str, str]:
    env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1", "PYTHONUNBUFFERED": "1", "PYTHONIOENCODING": "utf-8"}
    if extra_env:
        env.update(extra_env)
    has_ddc = any(key.upper() == "UE-LOCALDATACACHEPATH" and value.strip() for key, value in env.items())
    if not has_ddc:
        local_env = cwd / ".env.local"
        if local_env.is_file():
            ddc = read_env(local_env).get("TWOM_UE_DDC_DIR", "").strip()
            if ddc:
                env["UE-LocalDataCachePath"] = ddc.replace("/", "\\") if os.name == "nt" else ddc
    return env


def _windows_background_kwargs() -> dict[str, int]:
    if os.name != "nt":
        return {}
    flags = getattr(subprocess, "BELOW_NORMAL_PRIORITY_CLASS", 0) | getattr(subprocess, "CREATE_NO_WINDOW", 0)
    return {"creationflags": flags} if flags else {}


def run_logged(
    command: list[str], cwd: Path, log: Path, clock: Clock, extra_env: dict[str, str] | None = None
) -> tuple[int, str]:
    """Exit code and output. Raises TimeUp after killing the whole tree."""
    log.parent.mkdir(parents=True, exist_ok=True)
    limit = clock.left()
    env = _ddc_env(cwd, extra_env)
    with log.open("wb") as out:
        proc = subprocess.Popen(
            command, cwd=cwd, stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT, env=env,
            start_new_session=os.name != "nt", **_windows_background_kwargs(),
        )
        try:
            code = proc.wait(timeout=limit)
        except subprocess.TimeoutExpired as exc:
            kill_tree(proc)
            raise TimeUp(f"{log.stem} was still running after {clock.minutes:g} minutes.") from exc
        except BaseException:
            kill_tree(proc)
            raise
    return code, read_text(log)


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace") if path.is_file() else ""


# ---------------------------------------------------------------------------
# The persistent checkout
# ---------------------------------------------------------------------------


@contextlib.contextmanager
def checkout_lock(checkout: Path, clock: Clock) -> Iterator[None]:
    """Two plays never share the checkout. The system frees the lock when its holder dies."""
    checkout.parent.mkdir(parents=True, exist_ok=True)
    with open(checkout.with_name(checkout.name + ".lock"), "a+b") as handle:
        while True:
            try:
                state_mod._lock_fd(handle.fileno())
                break
            except OSError as exc:
                if time.monotonic() + 2 >= clock.end:
                    raise HostProblem("Another playtest kept the game checkout for the whole time.") from exc
                time.sleep(2)
        try:
            yield
        finally:
            state_mod._unlock_fd(handle.fileno())


def git_dir(repo: Path) -> Path:
    return Path(flow.git(repo, "rev-parse", "--path-format=absolute", "--git-common-dir").stdout.strip()).resolve()


def main_worktree(repo: Path) -> Path:
    first = flow.git(repo, "worktree", "list", "--porcelain").stdout.splitlines()[0]
    return Path(first.removeprefix("worktree ").strip())


def read_env(path: Path) -> dict[str, str]:
    pairs = (line.split("=", 1) for line in read_text(path).splitlines() if "=" in line and not line.lstrip().startswith("#"))
    return {key.strip(): value.strip().strip('"') for key, value in pairs}


def require_host(repo: Path, checkout: Path, min_free_gb: float) -> Path:
    """Everything a play needs from this machine. Returns the .env.local to copy."""
    env_file = main_worktree(repo) / ".env.local"
    if not env_file.is_file():
        raise HostProblem("The main worktree has no .env.local, so the engine paths are unknown.")
    env = read_env(env_file)
    for key in ("UE_ROOT", "UE_EDITOR_CMD"):
        if not env.get(key) or not Path(env[key]).exists():
            raise HostProblem(f"{key} in .env.local does not lead to an installed Unreal Engine.")
    try:
        import PIL  # noqa: F401
    except ImportError as exc:
        raise HostProblem("This Python has no Pillow, which the capture tools need.") from exc
    place = next(p for p in (checkout, *checkout.parents) if p.exists())
    free = shutil.disk_usage(place).free / 1e9
    if free < min_free_gb:
        raise HostProblem(f"Only {free:.0f} GB are free for the game checkout. {min_free_gb:g} are required.")
    return env_file


def _cache_cfg(cfg: dict[str, Any] | None) -> dict[str, Any]:
    if not isinstance(cfg, dict):
        return {}
    night = cfg.get("verificationPipeline", cfg)
    cache = night.get("cache") if isinstance(night, dict) else None
    return cache if isinstance(cache, dict) else {}


def seed_warm_caches(repo: Path, checkout: Path, env_file: Path, *, enabled: bool = True) -> bool:
    """Seed compiled binaries and receipts into a fresh checkout from the win mirror or main worktree."""
    if not enabled or (checkout / "Binaries/Win64/UnrealEditor.modules").is_file():
        return False
    candidates: list[Path] = []
    env = read_env(env_file) if env_file.is_file() else {}
    if mirror := env.get("TWOM_WIN_MIRROR_DIR", "").strip():
        candidates.append(Path(mirror).expanduser())
    with contextlib.suppress(RuntimeError, OSError, IndexError):
        candidates.append(main_worktree(repo))
    target = checkout.resolve()
    source = next(
        (
            cand for cand in candidates
            if cand.is_dir() and cand.resolve() != target and (cand / "Binaries/Win64/UnrealEditor.modules").is_file()
        ),
        None,
    )
    if source is None:
        return False
    for folder in WARM_CACHE_DIRS:
        if (src_dir := source / folder).is_dir():
            shutil.copytree(src_dir, checkout / folder, dirs_exist_ok=True)
    for rel in WARM_CACHE_FILES:
        if (src_file := source / rel).is_file():
            dst_file = checkout / rel
            dst_file.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src_file, dst_file)
    return True


def ensure_shared_ddc(cfg: dict[str, Any], checkout: Path, env_file: Path) -> Path:
    """Resolve and create the persistent shared UE5 DDC directory and wire it into checkout/.env.local."""
    env = read_env(env_file) if env_file.is_file() else {}
    raw = env.get("TWOM_UE_DDC_DIR", "").strip() or str(_cache_cfg(cfg).get("ddcDir", "")).strip() or DEFAULT_DDC_DIR
    ddc_dir = Path(raw).expanduser()
    ddc_dir.mkdir(parents=True, exist_ok=True)
    target_env = checkout / ".env.local"
    if checkout.is_dir():
        existing = read_env(target_env) if target_env.is_file() else {}
        if not existing.get("TWOM_UE_DDC_DIR"):
            prior = read_text(target_env)
            prefix = "" if not prior or prior.endswith("\n") else "\n"
            target_env.write_text(f"{prior}{prefix}TWOM_UE_DDC_DIR={ddc_dir.as_posix()}\n", encoding="utf-8", newline="\n")
    return ddc_dir


def _checkout_clean_at(checkout: Path, sha: str, clock: Clock) -> bool:
    head = flow.git(checkout, "rev-parse", "HEAD", check=False, timeout=int(clock.left())).stdout.strip()
    if head != sha:
        return False
    return not flow.git(checkout, "status", "--porcelain", check=False, timeout=int(clock.left())).stdout.strip()


def prepare_checkout(
    repo: Path, checkout: Path, sha: str, env_file: Path, clock: Clock, cfg: dict[str, Any] | None = None
) -> None:
    """Put this commit with its real art into the checkout. Compiled modules and caches of the last night stay."""
    try:
        created = not (checkout / ".git").exists()
        if created:
            if checkout.exists() and any(checkout.iterdir()):
                raise HostProblem("The folder for the game checkout holds something else.")
            flow.git(repo, "worktree", "add", "--force", "--detach", "--no-checkout", str(checkout), sha)
        elif git_dir(checkout) != git_dir(repo):
            raise HostProblem("The game checkout belongs to another repository.")
        own = Path(flow.git(checkout, "rev-parse", "--path-format=absolute", "--git-dir").stdout.strip())
        (own / "index.lock").unlink(missing_ok=True)  # We hold the checkout, so its owner is dead.
        if created or not _checkout_clean_at(checkout, sha, clock):
            flow.git(checkout, "checkout", "--detach", "--force", sha, timeout=int(clock.left()), env={"GIT_LFS_SKIP_SMUDGE": "0"})
            # A leftover source file would compile into a build that no commit contains.
            flow.git(checkout, "clean", "-fdq", "--", "Source", "Config", "Content", "tools")
        listed = flow.git(checkout, "lfs", "ls-files", timeout=int(clock.left())).stdout.splitlines()
    except subprocess.TimeoutExpired as exc:
        raise TimeUp("Git did not finish the game checkout in time.") from exc
    except RuntimeError as exc:
        if isinstance(exc, (HostProblem, TimeUp)):
            raise
        raise HostProblem(f"Git could not check the commit out with its art: {exc}") from exc
    pointers = [line.split(" - ", 1)[1] for line in listed if " - " in line[:16]]
    if pointers:
        raise HostProblem(f"{len(pointers)} art files are still Git LFS pointers, for example {pointers[0]}.")
    shutil.copyfile(env_file, checkout / ".env.local")
    cache_cfg = _cache_cfg(cfg)
    seed_warm_caches(repo, checkout, env_file, enabled=bool(cache_cfg.get("warmBuildSeed", True)))
    ensure_shared_ddc(cfg or {}, checkout, env_file)


# ---------------------------------------------------------------------------
# Reading the compiler and the engine
# ---------------------------------------------------------------------------

STAMP_RE = re.compile(r"^(?:\[[\d.:\-]+\])?(?:\[\s*\d+\])?")
CPP_ERROR_RE = re.compile(r"^\s*(?P<path>[^()\n]+?)\((?P<line>\d+)(?:,\d+)?\)\s*:\s*(?:fatal )?error\b:?\s*(?P<text>.*)$", re.MULTILINE)
LINK_ERROR_RE = re.compile(r"^.*\berror LNK\d+:.*$", re.MULTILINE)
SOURCE_PLACE_RE = re.compile(r"(?P<path>(?:Source|Plugins)[\\/][\w\\/.\-]+\.\w+)(?:\W{1,4}(?:Line:?\s*)?(?P<line>\d+))?")
ASSET_RE = re.compile(r"/Game/([\w/\-]+)")
# The machine ran out of something. The same commit can build and run an hour later.
HOST_FAULTS = re.compile(
    r"out of heap space|C1060|C1076|C3859|paging file is too small|not enough space on the disk|no space left on device|"
    r"LNK1104: cannot open file '[^']*\.(?:dll|pdb|exe|exp)'|LNK1201|LNK1318|OutOfMemoryException|Ran out of memory allocating|Out of video memory|"
    r"DXGI_ERROR_DEVICE_\w+|D3D12?_?\w* device removed|GPU crash|Failed to (?:create|find) (?:a )?(?:D3D|DirectX|suitable)|"
    r"Visual Studio .{0,60}(?:not found|must be installed)|Windows SDK .{0,40}not (?:found|installed)|"
    r"is not configured in \.env\.local",
    re.IGNORECASE,
)
# The build tool's own complaints about module rules and the project file. build_cpp.py does not print them.
RULES_ERROR_RE = re.compile(
    r"^.*(?:Could not find definition for module|Unable to find (?:plugin|module)|Unable to instantiate|"
    r"Expecting to find a type to be declared|Circular dependency|is not a valid (?:project|plugin) descriptor).*$", re.MULTILINE)
FATAL_RE = re.compile(r"Fatal error[:!]|Unhandled Exception|(?<!Playtest )Assertion failed:|=== Critical error: ===", re.IGNORECASE)
# What a healthy run of the city prints. Matched before the rules below.
HARMLESS = re.compile(
    r"LogEditorDataStorageUI: |LogConsoleManager: Warning: Setting the console variable"
)
# Pattern, check, severity, what it means, what to do. The first match decides.
LOG_RULES: tuple[tuple[re.Pattern[str], str, str, str, str], ...] = tuple(
    (re.compile(pattern), check, severity, message, fix)
    for pattern, check, severity, message, fix in (
        (r"Ensure condition failed", "PT-ENSURE", "HIGH", "The game broke one of its own rules",
         "Find why the condition does not hold and fix the cause. Do not remove the check."),
        (r"Playtest assertion failed: wait_ready\b", "PT-READY", "HIGH",
         "The game took pictures before shaders, meshes, or streaming settled",
         "Inspect why render asset compilation or streaming did not complete within wait_ready."),
        (r"Playtest assertion failed: ", "PT-ASSERT", "HIGH", "A check inside the running game failed",
         "Find what the playtest step expected and restore it."),
        (r"City atmosphere rejected", "PT-ATMOSPHERE", "HIGH", "The city's lighting file was refused, so the old lighting shows",
         "Correct Content/Data/Crossings/Atmosphere.json."),
        (r"Hero mesh .* is not here yet", "PT-ASSET", "HIGH", "Hua Yan has no body", "Restore her mesh. Do not change it."),
        (r"used on Nanite static mesh|missing usage flag|Failed to compile Material|Default ?Material will be used",
         "PT-MATERIAL", "HIGH", "A material cannot be drawn and shows as the grey default", "Repair the material in the script that builds it."),
        (r"(?:Failed to (?:load|find)|Can't find|Couldn't find|Could not find|does not exist|SkipPackage|Unable to load).*/Game/",
         "PT-ASSET", "HIGH", "An asset is missing", "Restore the asset or correct the reference to it."),
        (r"LogMurim\w*: Error: ", "PT-LOG", "HIGH", "The game logged an error", "Fix the cause of the error."),
        (r"^\w+: Error: ", "PT-LOG", "MEDIUM", "The engine logged an error", "Find what in the project triggers it."),
    )
)


def quote(text: str, checkout: Path) -> str:
    """A log line that may stand in a public pull request."""
    plain = STAMP_RE.sub("", text.strip())
    for root in {str(checkout), checkout.as_posix()}:
        plain = re.sub(re.escape(root) + r"[\\/]?", "", plain, flags=re.IGNORECASE)
    return str(state_mod.sanitize_inline_text(plain))[:MAX_QUOTED]


def repo_place(text: str, checkout: Path) -> str:
    """The project file that a log line names, or nothing. Never an engine file."""
    for match in SOURCE_PLACE_RE.finditer(text):
        path = match["path"].replace("\\", "/")
        if (checkout / path).is_file():
            return f"{path}:{match['line']}" if match["line"] else path
    for asset in ASSET_RE.findall(text):
        for suffix in (".uasset", ".umap"):
            if (checkout / f"Content/{asset}{suffix}").is_file():
                return f"Content/{asset}{suffix}"
    return ""


def compile_findings(output: str, checkout: Path) -> list[dict[str, Any]]:
    """One finding per place in the project that the compiler refuses."""
    found: dict[str, dict[str, Any]] = {}
    for match in CPP_ERROR_RE.finditer(output):
        place = repo_place(f"{match['path']}:{match['line']}", checkout)
        if place and place not in found:
            found[place] = finding("PT-BUILD", "CRITICAL", place, f"The game does not compile: {quote(match['text'], checkout)}",
                                   "Correct the source so that the editor target builds.")
    if not found:
        for line in LINK_ERROR_RE.findall(output)[:3]:
            text = quote(line, checkout)
            found[text] = finding("PT-BUILD", "CRITICAL", "", f"The game does not link: {text}", "Define or export the missing symbol.")
    return list(found.values())[:MAX_LOG_FINDINGS]


def log_findings(log: str, checkout: Path) -> list[dict[str, Any]]:
    """Lines of an engine log that mean a defect, one finding for each kind of line."""
    found: dict[str, dict[str, Any]] = {}
    for raw in log.splitlines():
        line = STAMP_RE.sub("", raw.strip())
        if not line or HARMLESS.search(line):
            continue
        rule = next((r for r in LOG_RULES if r[0].search(line)), None)
        if rule is None:
            continue
        _, check, severity, meaning, fix = rule
        text = quote(line, checkout)
        found.setdefault(re.sub(r"\d+", "#", text), finding(check, severity, repo_place(line, checkout), f"{meaning}: {text}", fix))
    ranked = sorted(found.values(), key=lambda f: flow.SEVERITY_RANK[f["severity"]])
    return ranked[:MAX_LOG_FINDINGS]


def crash_findings(log: str, checkout: Path, meaning: str) -> list[dict[str, Any]]:
    """The first fatal line with what follows it, placed in the project's own code where the call stack names it."""
    lines = log.splitlines()
    start = next((i for i, line in enumerate(lines) if FATAL_RE.search(line)), None)
    if start is None:
        errors = [line for line in lines if re.search(r"\bError: ", line) and not HARMLESS.search(line)]
        block = errors[-6:] or lines[-6:]
    else:
        block = lines[start:start + 40]
    told = " | ".join(text for line in block[:8] if (text := quote(line, checkout)))
    return [finding("PT-CRASH", "CRITICAL", repo_place("\n".join(block), checkout), f"{meaning}: {told}"[:1500],
                    "Reproduce it with the same map and fix the cause.")]


# ---------------------------------------------------------------------------
# Starting the game
# ---------------------------------------------------------------------------

# run.launch checks the build receipt, waits for the host's queue and removes what the editor writes into the config.
LAUNCH = (
    f"import json, sys; sys.path.insert(0, '{ENGINE}'); import run; "
    "raise SystemExit(run.launch(json.loads(sys.argv[1]), sys.argv[2], {}, success=sys.argv[3]))"
)
IS_INSPECTED = f"import sys; sys.path.insert(0, '{ENGINE}'); import run; raise SystemExit(0 if run.map_is_inspected() else 1)"
WAIT_FOR_ENGINE = "import sys; sys.path.insert(0, '.'); from tools.shuangjin.common.dcc import Lock\nwith Lock(): pass"
LIST_VIEWS = (
    f"import json, sys; sys.path.insert(0, '{ENGINE}'); import views; "
    "print(json.dumps({'walk': list(views.VIEWS), 'studies': list(views.STUDIES)}))"
)


def python(*args: str) -> list[str]:
    return [sys.executable, "-B", *args]


class Game:
    """The checkout with one commit in it, and everything that this play writes."""

    def __init__(
        self, checkout: Path, out: Path, preset: str, clock: Clock, extra_env: dict[str, str] | None = None
    ) -> None:
        self.checkout, self.out, self.preset, self.clock = checkout, out, preset, clock
        self.extra_env: dict[str, str] = dict(extra_env or {})
        self.logs: list[str] = []
        self.minutes: dict[str, float] = {}
        self.last_run_id: str | None = None
        self.last_exit_code: int | None = None

    def run(self, name: str, command: list[str]) -> tuple[int, str]:
        started = time.monotonic()
        log = self.out / "logs" / f"{name}.log"
        self.logs[:] = dict.fromkeys([*self.logs, str(log)])
        try:
            return run_logged(command, self.checkout, log, self.clock, extra_env=self.extra_env or None)
        finally:
            self.minutes[name] = round((time.monotonic() - started) / 60, 1)

    def keep_log(self, name: str) -> str:
        """The engine's own log of a launch, copied out before the next launch replaces it."""
        source = self.checkout / GAME_LOGS / name
        if not source.is_file():
            return ""
        kept = self.out / "logs" / f"engine-{name}"
        kept.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, kept)
        self.logs[:] = dict.fromkeys([*self.logs, str(kept)])
        return read_text(kept)

    def minutes_silent(self) -> float:
        """How long the running game has given no sign of life: no line in its log and no new picture."""
        files = [*(self.checkout / "Saved/Logs").glob("*.log"), *(self.checkout / SHOTS).glob("*.png")]
        newest = max((path.stat().st_mtime for path in files), default=0.0)
        return (time.time() - newest) / 60


def build(game: Game) -> None:
    """Compile only when the modules on disk do not stand for this commit's source."""
    if game.run("compiled", python(f"{ENGINE}/compiled.py"))[0] == 0:
        return
    code, output = game.run("build", python(f"{ENGINE}/build_cpp.py"))
    if code and "build_cpp.py --fresh" in output:
        code, output = game.run("build", python(f"{ENGINE}/build_cpp.py", "--fresh"))
    if not code:
        return
    if fault := HOST_FAULTS.search(output):
        raise HostProblem(f"The build ran into a limit of this host: {quote(fault[0], game.checkout)}")
    findings = compile_findings(output, game.checkout) or rules_findings(game)
    if not findings:
        raise HostProblem(f"The build stopped without naming an error in the project. Exit code {code}, see build.log.")
    raise BrokenCommit("The game does not compile.", findings)


def rules_findings(game: Game) -> list[dict[str, Any]]:
    """Ask the build tool itself why it stopped before it compiled anything."""
    batch = Path(read_env(game.checkout / ".env.local").get("UE_ROOT", "")) / "Engine/Build/BatchFiles/Build.bat"
    project = game.checkout / "TheWindsOfMurim.uproject"
    if not batch.is_file():
        return []
    _, output = game.run("build-detail", [str(batch), "TheWindsOfMurimEditor", "Win64", "Development", f"-Project={project}", "-WaitMutex"])
    named = dict.fromkeys(quote(line, game.checkout) for line in RULES_ERROR_RE.findall(output))
    return compile_findings(output, game.checkout) or [
        finding("PT-BUILD", "CRITICAL", repo_place(line, game.checkout), f"The build rules are wrong: {line}",
                "Correct the module rules, the plugin list or the project file.") for line in list(named)[:3]]


def _planned_batch_scripts(checkout: Path) -> int | None:
    """Return the exact script count written to Saved/Crossings/scripts/batch.json for the active launch."""
    batch_file = checkout / "Saved/Crossings/scripts/batch.json"
    if not batch_file.is_file():
        return None
    with contextlib.suppress(OSError, ValueError):
        data = json.loads(batch_file.read_text(encoding="utf-8-sig"))
        scripts = data.get("scripts") if isinstance(data, dict) else None
        if isinstance(scripts, list) and scripts:
            return len(scripts)
    return None


def _batch_summary_mismatch(log: str, required: int) -> str | None:
    if required <= 1:
        return None
    matches = BATCH_FINISH_RE.findall(log)
    if not matches:
        return None
    _, done_s, total_s = matches[-1]
    done, total = int(done_s), int(total_s)
    if done < total or total != required:
        return f"Playtest batch summary reported {done}/{total} scripts (expected {required}/{required})"
    return None


def judge_launch(
    game: Game,
    name: str,
    log: str,
    code: int,
    *,
    expected_scripts: int | None = None,
    output: str = "",
    allow_capture_exit: bool = False,
) -> None:
    """Raise when the game or capture wrapper did not run every expected script cleanly to its end."""
    if TRACEBACK_RE.search(output):
        raise BrokenCommit(
            f"The capture runner raised an unhandled exception during {name}.",
            [finding(
                "PT-CAPTURE", "CRITICAL", f"{ENGINE}/capture.py",
                f"Python traceback during {name}: {quote(output[-400:], game.checkout)}",
                "Inspect the runner log and fix the unhandled exception.",
            )],
        )
    planned = _planned_batch_scripts(game.checkout)
    required = max(1, expected_scripts) if expected_scripts is not None else (planned if (planned and planned > 1) else 1)
    completed = log.count(SCRIPT_PASS) + log.count(SCRIPT_FAIL)
    summary_err = _batch_summary_mismatch(log, required)
    if completed >= required and not summary_err and not FATAL_RE.search(log):
        if match := SJX_NONZERO_EXIT_RE.search(output):
            ue_code = int(match.group(1))
            raise BrokenCommit(
                f"Unreal exited with code {ue_code} after finishing {name}.",
                crash_findings(log, game.checkout, f"Unreal exited with code {ue_code} during {name} teardown"),
            )
        if code != 0 and not allow_capture_exit and SCRIPT_FAIL not in log:
            if "[SJX] FAILED exit=0 " in output and log_findings(log, game.checkout):
                return
            raise BrokenCommit(
                f"The game exited with code {code} after finishing {name}.",
                crash_findings(log, game.checkout, f"Unreal exited with code {code} during {name} teardown"),
            )
        return
    if fault := HOST_FAULTS.search(log):
        raise HostProblem(f"The game stopped on a limit of this host: {quote(fault[0], game.checkout)}")
    if "LogInit" not in log:
        raise HostProblem(f"Unreal did not start for {name}. Exit code {code}.")
    if f"Load map complete {GAME_MAP}" not in log:
        raise BrokenCommit("The game does not reach the city.", crash_findings(log, game.checkout, "The game does not load the city"))
    if summary_err and not FATAL_RE.search(log):
        raise BrokenCommit(summary_err, crash_findings(log, game.checkout, summary_err))
    if 0 < completed < required and not FATAL_RE.search(log):
        raise BrokenCommit(
            f"Only {completed} of {required} playtest scripts finished.",
            crash_findings(log, game.checkout, f"The playtest batch stopped after {completed} of {required} scripts"),
        )
    raise BrokenCommit("The game stops before its end.", crash_findings(log, game.checkout, "The game stopped while it was played"))


def launch(
    game: Game,
    name: str,
    command: list[str],
    log_name: str,
    *,
    expected_scripts: int | None = None,
    allow_capture_exit: bool = False,
    cmd_for_run_id: Callable[[str], list[str]] | None = None,
    before_retry: Callable[[], None] | None = None,
) -> tuple[str, list[dict[str, Any]]]:
    """Run the game once more if it dies or was still building shaders. Only a fault that repeats blames the commit."""
    crash: BrokenCommit | None = None
    batch_file = game.checkout / "Saved/Crossings/scripts/batch.json"
    for attempt in (1, 2):
        (game.checkout / GAME_LOGS / log_name).unlink(missing_ok=True)
        batch_file.unlink(missing_ok=True)
        if attempt == 2 and before_retry is not None:
            before_retry()
        if cmd_for_run_id is not None:
            attempt_run_id = uuid.uuid4().hex
            attempt_cmd = cmd_for_run_id(attempt_run_id)
            game.last_run_id = attempt_run_id
        else:
            attempt_cmd = command
        try:
            code, output = game.run(name, attempt_cmd)
        except TimeUp:
            judge_timeout(game, game.keep_log(log_name))
            raise
        game.last_exit_code = code
        log = game.keep_log(log_name)
        if "refusing to" in output and not log:
            raise HostProblem(f"The capture tools refused to start: {quote(output, game.checkout)}")
        try:
            judge_launch(
                game, name, log, code,
                expected_scripts=expected_scripts, output=output, allow_capture_exit=allow_capture_exit,
            )
        except BrokenCommit as exc:
            if attempt == 2:
                raise
            crash = exc
            continue
        if attempt == 1 and WAIT_READY_RE.search(log):
            continue
        break
    once = [{**f, "severity": "HIGH", "message": f"Only the first of two runs: {f['message']}"} for f in crash.findings] if crash else []
    return log, once


def effective_stalled_minutes(clock: Clock) -> float:
    """Scale hang silence detection to the playtest budget so real hangs always fire PT-HANG before timeout."""
    if clock.minutes >= STALLED_MINUTES * 2:
        return float(STALLED_MINUTES)
    return max(3.0, min(float(STALLED_MINUTES), round(clock.minutes * 0.4, 1)))


def judge_timeout(game: Game, log: str) -> None:
    """A game that hangs is the commit's fault. A slow or busy host is not."""
    waiting = max(log.rfind("Waiting for render data"), log.rfind("[dcc] waiting"))
    playing = log.rfind(f"Load map complete {GAME_MAP}")
    stalled = effective_stalled_minutes(game.clock)
    if playing > waiting and game.minutes_silent() >= stalled:
        raise BrokenCommit("The game hangs.", [finding(
            "PT-HANG", "CRITICAL", "", f"The city was loaded, then the game gave no sign of life for {stalled:g} minutes: "
            + quote(" | ".join(log.splitlines()[-4:]), game.checkout), "Find the loop or the wait that never ends.")])


def engine_tests(game: Game, test_filter: str = "Murim") -> list[dict[str, Any]]:
    """The game's own C++ tests, optionally scoped to exact UE Automation filter prefixes."""
    if not (game.checkout / ENGINE / "tests.py").is_file():
        raise HostProblem(f"The C++ test runner {ENGINE}/tests.py is missing from the game checkout.")
    effective_filter = (test_filter or "Murim").strip() or "Murim"
    code, output = game.run("engine-tests", python(f"{ENGINE}/tests.py", effective_filter, "--log", "tests.log"))
    log = game.keep_log("tests.log")
    if not code:
        return []
    failed = re.findall(r"^FAIL (\S.*)$", output, re.MULTILINE)
    if not failed and (fault := HOST_FAULTS.search(log)):
        raise HostProblem(f"The C++ tests ran into a limit of this host: {quote(fault[0], game.checkout)}")
    errors = [quote(line, game.checkout) for line in log.splitlines() if "LogAutomationController: Error:" in line]
    # The message names only the test, so the same failure is recognised in the next run. The details go with the fix.
    found = [finding(
        "PT-TEST", "HIGH", repo_place(" ".join(own := [e for e in errors if name in e]), game.checkout), f"The C++ test {name} fails.",
        f"Find what broke it and fix that, not the test. {' | '.join(own[:3])}"[:1200],
    ) for name in map(str.strip, failed)]
    if not found:
        why = " | ".join(quote(line, game.checkout) for line in output.splitlines() if "RUN NOT" in line)
        found = [finding("PT-TEST", "HIGH", repo_place(log, game.checkout) if FATAL_RE.search(log) else "",
                         "The C++ tests did not run to a valid end.", f"Run {ENGINE}/tests.py and find out why. {why}"[:1200])]
    return found[:MAX_LOG_FINDINGS]


def inspection_inputs(checkout: Path) -> str:
    """One digest of the placement tables, the manifests and the inspection's own code."""
    digest = hashlib.sha256()
    for path in sorted(path for pattern in INSPECTION_INPUTS for path in checkout.glob(pattern)):
        digest.update(f"{path.relative_to(checkout).as_posix()} {hashlib.sha256(path.read_bytes()).hexdigest()}\n".encode())
    return digest.hexdigest()


def inspect_map(game: Game) -> list[dict[str, Any]]:
    """The capture tool only accepts a map that the project's own inspection has passed. A stamp keeps the last pass.

    That stamp holds only the map and the assets, and a fresh checkout gets it from another one. So a pass counts here
    only while the tables and the inspection itself are also the ones it was made with.
    """
    record, inputs = game.checkout / INSPECTED_INPUTS, inspection_inputs(game.checkout)
    if read_text(record).strip() == inputs and game.run("inspected", python("-c", IS_INSPECTED))[0] == 0:
        return []
    code, _ = game.run("inspect", python(f"{ENGINE}/run.py", "inspect"))
    if not code:
        record.parent.mkdir(parents=True, exist_ok=True)
        record.write_text(inputs + "\n", encoding="utf-8", newline="\n")
        return []
    log = game.keep_log("inspect.log")
    if fault := HOST_FAULTS.search(log):
        raise HostProblem(f"The map inspection ran into a limit of this host: {quote(fault[0], game.checkout)}")
    if "LogInit" not in log:
        raise HostProblem(f"Unreal did not start for the map inspection. Exit code {code}.")
    errors = [quote(line, game.checkout) for line in log.splitlines() if "LogPython: Error" in line or FATAL_RE.search(line)]
    return [finding("PT-MAP", "HIGH", "Content/Maps/L_ShuangjinCrossings.umap",
                    "The city fails its own inspection, so no view of it could be taken: " + (" | ".join(errors[:6])[:1200] or "see inspect.log"),
                    "Correct the placement table or the mesh it names, then run tools/shuangjin/engine/run.py assemble,inspect.")]


# ---------------------------------------------------------------------------
# Still pictures of the city
# ---------------------------------------------------------------------------


changed_districts = scope_mod.changed_districts


def pick_views(
    cfg: dict[str, Any],
    known: dict[str, list[str]],
    changed: list[str],
    day: int,
    quick: bool,
    scope: dict[str, Any] | None = None,
) -> list[str]:
    """The fixed tour, the districts that changed, then a slice of all other views that moves on every night."""
    names = [*known["walk"], *known["studies"]]
    tour = [view for view in cfg["tourViews"] if view in names]
    districts = changed_districts(changed)
    near = [view for district in districts
            for view in [name for name in known["walk"] if f"-{district}-" in name][:VIEWS_PER_DISTRICT]]
    if quick:
        return list(dict.fromkeys([*tour[:QUICK_TOUR], *near[:QUICK_CHANGED]]))
    scoped_max = cfg.get("diffScopedMaxViews")
    if scoped_max and districts:
        effective = scope if scope is not None else scope_mod.analyze_diff_scope(
            changed, quick=quick, configured_conditions=cfg.get("conditions", ("noon", "rain")),
        )
        if not effective.get("globalVisualChange", True):
            limit = min(int(cfg["maxViews"]), int(scoped_max))
            return list(dict.fromkeys([*near, *tour]))[:limit]
    chosen = list(dict.fromkeys([*tour, *near]))
    rest, count = [name for name in names if name not in chosen], int(cfg["rotatingViews"])
    if rest and count:
        start = day * count % len(rest)
        chosen += [*rest, *rest][start:start + min(count, len(rest))]
    return chosen[:int(cfg["maxViews"])]


def list_views(game: Game) -> dict[str, list[str]]:
    code, output = game.run("views", python("-c", LIST_VIEWS))
    if code:
        raise BrokenCommit("The camera list does not load.", [finding(
            "PT-VIEWS", "CRITICAL", f"{ENGINE}/views.py", f"The camera list does not load: {quote(output[-MAX_QUOTED:], game.checkout)}",
            "Correct the camera list.")])
    known: dict[str, list[str]] = json.loads(output.splitlines()[-1])
    return known


def pick_extra_lighting_plan(
    cfg: dict[str, Any],
    known: dict[str, list[str]],
    day: int,
    quick: bool,
    scope: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    """Anchor lighting views across dawn, night, and a nightly rotating weather/time condition."""
    if quick:
        return []
    effective = scope or {}
    extra_conds = list(effective.get("extraLightingConditions") or [])
    if not extra_conds:
        return []
    names = {*known["walk"], *known["studies"]}
    views = [view for view in cfg.get("lightingViews", []) if view in names]
    if not views:
        return []
    rotating = [cond for cond in cfg.get("rotatingConditions", []) if isinstance(cond, str) and cond.strip()]
    if rotating:
        pick = rotating[day % len(rotating)]
        if pick not in extra_conds:
            extra_conds.append(pick)
    return [{"views": views, "conditions": extra_conds}]


def pick_low_parity_plan(
    cfg: dict[str, Any],
    known: dict[str, list[str]],
    quick: bool,
    scope: dict[str, Any] | None = None,
) -> tuple[list[str], list[str]]:
    """Compact Low-preset (1920x1080) anchor views for DEC-161 preset parity verification."""
    if quick or cfg.get("preset") != "epic" or not (scope or {}).get("needsLowPreset", False):
        return [], []
    names = {*known["walk"], *known["studies"]}
    views = [view for view in cfg.get("lowParityViews", []) if view in names]
    conditions = [cond for cond in cfg.get("lowParityConditions", []) if isinstance(cond, str) and cond.strip()]
    return (views, conditions) if (views and conditions) else ([], [])


def _expected_still_pairs(
    views: list[str], conditions: list[str], extra_plan: list[dict[str, Any]] = ()
) -> list[tuple[str, str]]:
    pairs: list[tuple[str, str]] = []
    seen: set[tuple[str, str]] = set()
    groups = [{"views": views, "conditions": conditions}, *extra_plan]
    for group in groups:
        for cond in group.get("conditions", ()):
            for view in group.get("views", ()):
                pair = (view, cond)
                if pair not in seen:
                    seen.add(pair)
                    pairs.append(pair)
    return pairs


def _clear_stills(
    game: Game, views: list[str], conditions: list[str], *, preset: str | None = None, extra_plan: list[dict[str, Any]] = ()
) -> tuple[dict[tuple[str, str], Path], dict[tuple[str, str], Path]]:
    active_preset = preset or game.preset
    pairs = _expected_still_pairs(views, conditions, extra_plan)
    ready = {(v, c): game.checkout / SHOTS / "crossings" / active_preset / f"{v}__{c}.png" for v, c in pairs}
    raw = {(v, c): game.checkout / SHOTS / f"XC-{active_preset}-{v}__{c}.png" for v, c in pairs}
    for path in (*ready.values(), *raw.values()):
        path.unlink(missing_ok=True)
        for suffix in (".json", ".meta.json"):
            path.with_suffix(suffix).unlink(missing_ok=True)
    return ready, raw


def _read_sidecar_json(picture: Path) -> dict[str, Any] | None:
    side = picture.with_suffix(".json")
    if not side.is_file():
        return None
    try:
        parsed = json.loads(side.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return None
    return parsed if isinstance(parsed, dict) else None


def _batch_script_count_findings(checkout: Path, log: str) -> list[dict[str, Any]]:
    planned = _planned_batch_scripts(checkout)
    if planned is None or planned <= 1:
        return []
    completed = log.count(SCRIPT_PASS) + log.count(SCRIPT_FAIL)
    if completed < planned:
        return [finding(
            "PT-BATCH", "HIGH", HOOK_CPP,
            f"Only {completed} of {planned} scripts in PlaytestBatch finished.",
            "Inspect the engine log to find which script aborted early.",
        )]
    if mismatch := _batch_summary_mismatch(log, planned):
        return [finding("PT-BATCH", "HIGH", HOOK_CPP, f"{mismatch}.", "Inspect the engine log for partial batch completion.")]
    return []


def _collect_stills(
    game: Game,
    ready: dict[tuple[str, str], Path],
    raw: dict[tuple[str, str], Path],
    folder: str,
    log_name: str,
    *,
    preset: str | None = None,
    expected_run_id: str | None = None,
    analyzed: list[dict[str, Any]] | None = None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    active_preset = preset or game.preset
    refused = dict(re.findall(r"^XC-\w+?-(\S+)\.png: (.+)$", read_text(game.out / "logs" / f"{log_name}.log"), re.MULTILINE))
    captures: list[dict[str, Any]] = []
    findings: list[dict[str, Any]] = []
    for (view, condition), promoted_path in ready.items():
        name = f"{view}__{condition}"
        promoted = promoted_path.is_file()
        source = promoted_path if promoted else raw[view, condition]
        if not source.is_file():
            findings.append(finding("PT-PICTURE", "HIGH", f"{ENGINE}/views.py", f"The game took no picture of {name} ({active_preset}).",
                                    "Run capture.py with this view and condition and follow its message."))
            continue
        kept = keep_picture(source, game.out / folder / f"{name}.png")
        captures.append({"file": str(kept), "view": view, "condition": condition, "preset": active_preset})
        pic_findings, stats = _inspect_picture(kept, f"{active_preset}:{name}")
        findings += pic_findings
        meta = _read_sidecar_json(kept)
        if not promoted:
            if name in refused:
                if "black frame" not in refused[name]:
                    findings.append(finding("PT-PICTURE", "HIGH", f"{ENGINE}/views.py",
                                            f"The capture check refuses {name} ({active_preset}): {quote(refused[name], game.checkout)}",
                                            "Find out whether the camera, a door or the weather is wrong.", [str(kept)]))
            else:
                findings.append(finding("PT-CAPTURE", "HIGH", f"{ENGINE}/capture.py",
                                        f"capture.py did not validate or promote {name} ({active_preset}); raw fallback is unverified.",
                                        "Check capture.py logs for early exit, batch abort, or build drift.", [str(kept)]))
        findings += visual_checks.check_sidecar_integrity(
            meta, name=f"{active_preset}:{name}", file=str(kept), preset=active_preset,
            make_finding_fn=flow.make_finding, expected_run_id=expected_run_id,
        )
        if analyzed is not None:
            analyzed.append({"file": str(kept), "view": view, "condition": condition, "preset": active_preset,
                             "stats": stats, "meta": meta})
    return captures, findings


def capture_supports_flag(checkout: Path, flag: str) -> bool:
    """True when this checkout's capture.py advertises a given CLI option."""
    capture_py = checkout / ENGINE / "capture.py"
    return capture_py.is_file() and flag in read_text(capture_py)


def _write_extra_plan_file(checkout: Path, extra_plan: list[dict[str, Any]]) -> Path:
    path = checkout / "Saved/Crossings/scripts/verification_extra_plan.json"
    flow.write_json(path, extra_plan)
    return path


def _unexplained_capture_exit_findings(
    game: Game, folder: str, log: str, existing_findings: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    if game.last_exit_code in (0, None) or SCRIPT_FAIL in log or existing_findings:
        return []
    return [finding(
        "PT-CAPTURE", "HIGH", f"{ENGINE}/capture.py",
        f"capture.py exited with code {game.last_exit_code} during {folder} without recording a specific still failure.",
        f"Inspect logs/{folder}.log to find why capture.py returned non-zero.",
    )]


def take_stills(
    game: Game,
    views: list[str],
    conditions: list[str],
    folder: str = "stills",
    *,
    preset: str | None = None,
    extra_plan: list[dict[str, Any]] = (),
    analyzed: list[dict[str, Any]] | None = None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Captures and findings. Pictures that the capture tool rejects are kept too, because they show the defect."""
    active_preset = preset or game.preset
    use_extra = list(extra_plan) if (extra_plan and capture_supports_flag(game.checkout, "--extra-plan")) else []
    ready, raw = _clear_stills(game, views, conditions, preset=active_preset, extra_plan=use_extra)
    base_command = python(f"{ENGINE}/capture.py", "--views", ",".join(views), "--conditions", ",".join(conditions), "--preset", active_preset)
    if use_extra:
        plan_path = _write_extra_plan_file(game.checkout, use_extra)
        base_command += ["--extra-plan", plan_path.relative_to(game.checkout).as_posix()]
    supports_run_id = capture_supports_flag(game.checkout, "--run-id")
    initial_run_id = uuid.uuid4().hex if supports_run_id else None
    command = [*base_command, "--run-id", initial_run_id] if initial_run_id else list(base_command)
    game.last_run_id, game.last_exit_code = None, None
    log, findings = launch(
        game,
        folder,
        command,
        f"capture-{active_preset}.log",
        allow_capture_exit=True,
        cmd_for_run_id=(lambda rid: [*base_command, "--run-id", rid]) if supports_run_id else None,
        before_retry=lambda: _clear_stills(game, views, conditions, preset=active_preset, extra_plan=use_extra),
    )
    active_run_id = (game.last_run_id or initial_run_id) if supports_run_id else None
    batch_findings = _batch_script_count_findings(game.checkout, log)
    log_errs = log_findings(log, game.checkout)
    captures, still_findings = _collect_stills(
        game, ready, raw, folder, folder, preset=active_preset, expected_run_id=active_run_id, analyzed=analyzed
    )
    exit_findings = _unexplained_capture_exit_findings(game, folder, log, batch_findings + log_errs + still_findings)
    return captures, findings + batch_findings + log_errs + still_findings + exit_findings


def keep_picture(source: Path, target: Path) -> Path:
    """Move a picture and the record beside it into the run's folder."""
    target.parent.mkdir(parents=True, exist_ok=True)
    for suffix in (".json", ".meta.json"):
        if (side := source.with_suffix(suffix)).is_file():
            shutil.move(side, target.with_suffix(".json"))
    return Path(shutil.move(source, target))


def _inspect_picture(path: Path, name: str) -> tuple[list[dict[str, Any]], dict[str, Any] | None]:
    """Run picture_findings (honoring unit-test mocks) and collect visual stats when readable."""
    if picture_findings is not _DEFAULT_PICTURE_FINDINGS:
        return picture_findings(path, name), None
    stats, found = visual_checks.evaluate_image_findings(path, name, flow.make_finding)
    return found, stats


def picture_findings(path: Path, name: str) -> list[dict[str, Any]]:
    """Detect unreadable, black/crushed, flat, blown-whiteout, or missing-magenta-shader pictures."""
    _, found = visual_checks.evaluate_image_findings(path, name, flow.make_finding)
    return found


_DEFAULT_PICTURE_FINDINGS = picture_findings


def contact_sheets(captures: list[dict[str, Any]], folder: Path) -> list[str]:
    """One small overview per (preset, condition). Defects are judged on the pictures themselves."""
    from PIL import Image, ImageDraw

    sheets = []
    groups = list(dict.fromkeys((shot.get("preset", "epic"), shot["condition"]) for shot in captures))
    for preset, condition in groups:
        shots = [shot for shot in captures if shot.get("preset", "epic") == preset and shot["condition"] == condition]
        board = Image.new("RGB", (4 * 640, 360 * math.ceil(len(shots) / 4)))
        for index, shot in enumerate(shots):
            with Image.open(shot["file"]) as image:
                tile = image.convert("RGB").resize((640, 360))
            label = f"{shot['view']} [{preset}]" if preset != "epic" else shot["view"]
            ImageDraw.Draw(tile).text((8, 6), label, fill=(255, 240, 120))
            board.paste(tile, (index % 4 * 640, index // 4 * 360))
        folder.mkdir(parents=True, exist_ok=True)
        filename = f"sheet-{condition}.jpg" if preset == "epic" else f"sheet-{preset}-{condition}.jpg"
        board.save(folder / filename, quality=88)
        sheets.append(str(folder / filename))
    return sheets


# ---------------------------------------------------------------------------
# The walk: Hua Yan, controlled with the player's own keys and seen from the real shoulder camera
# ---------------------------------------------------------------------------

FPS = 30
SHOT_FRAMES = 7  # The hook holds the script this long for a picture. She keeps moving meanwhile.
# Street ST-06 from the start on the wharf, 3 m wide and checked by tools/shuangjin/engine/traversal.py. Centimetres.
STREET = ((-16500.0, -1600.0), (-12700.0, -1800.0), (-10500.0, 1000.0))
D2_14_STREET = (-10694.0, 1727.0)
D2_14_DOOR = (-11229.0, 1635.0)
D2_14_APPROACH = (-10980.0, 1678.0)
D2_14_INSIDE = (-11480.0, 1545.0)
D2_14_DOOR_ID = "D2-14_Door_01"
BRIDGE_APPROACH = ((-11300.0, 4000.0), (-8000.0, 4300.0), (-6300.0, 5000.0))
BRIDGE_MID = (-5996.0, 5913.0)
BRIDGE_CROWN = (-5637.0, 6990.0)
BRIDGE_DESCENT = (-6050.0, 5750.0)
GAITS = {"walk": {"alt": True}, "jog": {}, "sprint": {"flag": True}}
STUCK_SHARE, STUCK_MIN_CM = 0.35, 150.0
MIN_JUMP_LIFT_CM = 10.0
MIN_STAIR_CLIMB_CM = 250.0
MIN_STAIR_DESCENT_CM = 70.0
MAX_HOME_OFFSET_CM = 200.0
MIN_RESUME_MOVE_CM = 80.0
MAX_ROOM_DISTANCE_CM = 325.0


class Walk:
    """Writes the steps of a walk and keeps book of where she should be, so that the pictures can prove it."""

    def __init__(self, hero: dict[str, Any], camera: dict[str, Any]) -> None:
        self.hero, self.per_count = hero, float(camera["mouseDegPerCount"])
        self.x, self.y = (float(v) for v in hero["startFeetCm"][:2])
        self.yaw, self.speed = float(hero["startYawDeg"]), 0.0
        self.steps: list[dict[str, Any]] = []
        self.shots: list[dict[str, Any]] = []

    def do(self, op: str, **fields: Any) -> None:
        self.steps.append({"op": op, **fields})

    def wait(self, frames: int) -> None:
        if frames > 0:
            self.do("wait_frames", frames=frames)
            self.advance(frames)

    def advance(self, frames: int) -> None:
        way = self.speed * frames / FPS
        self.x += way * math.cos(math.radians(self.yaw))
        self.y += way * math.sin(math.radians(self.yaw))

    def look(self, yaw: float, pitch: float = 0.0) -> None:
        """Turn the view with mouse counts. She walks where it points."""
        turn = math.remainder(yaw - self.yaw, 360)
        self.do("inject_look", x=round(turn / self.per_count, 3), y=round(pitch / self.per_count, 3))
        self.yaw = yaw

    def shoot(self, name: str, what: str, **checks: Any) -> None:
        shot: dict[str, Any] = {"name": name, "what": what, "x": self.x, "y": self.y}
        if checks:
            shot["checks"] = checks
        self.shots.append(shot)
        self.do("capture_screenshot", output=f"XC-walk-{name}.png")
        self.advance(SHOT_FRAMES)

    def go(self, gait: str) -> None:
        self.do("inject_key", forward=1, **GAITS[gait])
        self.speed = float(self.hero[f"{gait}SpeedCmPerSec"])

    def stop(self, frames: int = 20) -> None:
        self.do("inject_key", forward=0)
        self.speed = 0.0
        self.wait(frames)

    def aim(self, corner: tuple[float, float]) -> None:
        self.look(math.degrees(math.atan2(corner[1] - self.y, corner[0] - self.x)))

    def until(self, corner: tuple[float, float], short_cm: float = 0.0) -> None:
        if self.speed <= 0:
            return
        left = math.dist((self.x, self.y), corner) - short_cm
        self.wait(max(0, int(left / self.speed * FPS)))

    def reset_to_start(self) -> None:
        self.x, self.y = (float(v) for v in self.hero["startFeetCm"][:2])
        self.yaw, self.speed = float(self.hero["startYawDeg"]), 0.0


def _walk_locomotion_and_camera(walk: Walk) -> None:
    """Exercise walk, jump + walk-toggle persistence, jog, corner turn, sprint, shoulder swap, 180 pivot, and orbits."""
    first, second, _ = STREET
    walk.aim(first)
    walk.go("walk")
    walk.wait(2 * FPS)
    walk.shoot("03-walk", "Walking along the wharf with HUD",
               session="LiveCity", hudHidden=False, expectWalkToggled=True, minSpeed=80.0, maxSpeed=200.0)
    walk.do("hero_jump")
    walk.wait(7)
    walk.shoot("04-jump", "Mid-air jump while walk-toggled",
               session="LiveCity", hudHidden=False, expectAirborne=True, expectWalkToggled=True, skipMovedCheck=True)
    walk.wait(22)
    walk.shoot("05-land", "Landed cleanly with walk toggle preserved",
               session="LiveCity", hudHidden=False, expectLanded=True, expectWalkToggled=True, skipMovedCheck=True)
    walk.do("toggle_hud")
    walk.go("jog")
    walk.until(first, 500)
    walk.shoot("06-jog", "Jogging along wharf without HUD",
               session="LiveCity", hudHidden=True, expectWalkToggled=False, minSpeed=240.0)
    walk.until(first)
    walk.aim(second)
    walk.wait(8)
    walk.shoot("07-turn", "Turning corner onto street ST-06", session="LiveCity", hudHidden=True)
    walk.wait(2 * FPS)
    walk.shoot("08-street", "Jogging up street ST-06", session="LiveCity", hudHidden=True, minSpeed=240.0)
    walk.go("sprint")
    walk.wait(2 * FPS)
    walk.shoot("09-sprint", "Sprinting along ST-06 at locked 75 deg FOV",
               session="LiveCity", hudHidden=True, minSpeed=430.0, shoulder="right", recordYaw="sprint")
    walk.do("hero_shoulder_swap")
    walk.wait(18)
    walk.shoot("10-shoulder", "Left-shoulder camera swap while moving",
               session="LiveCity", hudHidden=True, shoulder="left")
    walk.do("hero_shoulder_swap")
    walk.until(second, 300)
    heading = walk.yaw
    walk.look(heading + 180)
    walk.wait(10)
    walk.shoot("11-pivot", "180-degree sprint reversal pivot",
               session="LiveCity", hudHidden=True, expectPivot=True, skipMovedCheck=True)
    walk.wait(20)
    walk.look(heading)
    walk.stop()
    walk.shoot("12-stand", "Stopped cleanly after reversal",
               session="LiveCity", hudHidden=True, maxSpeed=35.0, skipMovedCheck=True)
    walk.look(heading + 180)
    walk.wait(20)
    walk.shoot("13-front", "Front camera orbit on Hua Yan", session="LiveCity", hudHidden=True, maxSpeed=35.0)
    walk.look(heading + 90)
    walk.wait(20)
    walk.shoot("14-side", "Side profile camera orbit on Hua Yan", session="LiveCity", hudHidden=True, maxSpeed=35.0)


def _walk_weather_door_and_interior(walk: Walk) -> None:
    """Transition live weather to rainy dusk, open shop D2-14, verify indoor shelter and Room camera, and exit."""
    _, second, third = STREET
    walk.aim(second)
    walk.go("jog")
    walk.until(second)
    walk.aim(third)
    walk.go("sprint")
    walk.until(third)
    walk.aim(D2_14_STREET)
    walk.go("jog")
    walk.until(D2_14_STREET)
    walk.stop()
    rain_dusk = {"year": 1, "season": 0, "day": 3, "tickInDay": 33300, "speed": 1, "flag": False}
    walk.do("force_clock", **rain_dusk)
    walk.do("force_weather", speed=2, flag=True)
    walk.wait(45)
    walk.do("wait_ready")
    walk.aim(D2_14_DOOR)
    walk.wait(10)
    walk.shoot("15-rain-outside", "Live rainy dusk outside shop D2-14",
               session="LiveCity", hudHidden=True, expectWeather="Rain", expectSheltered=False, skipMovedCheck=True)
    walk.go("walk")
    walk.until(D2_14_APPROACH)
    walk.stop()
    walk.do("interact_door")
    walk.do("wait_seconds", durationSec=1.0)
    walk.do("assert_state", target="door_fully_open", output=D2_14_DOOR_ID, flag=True)
    walk.aim(D2_14_INSIDE)
    walk.go("walk")
    walk.until(D2_14_INSIDE)
    walk.stop(25)
    walk.shoot("16-interior", "Inside furnished shop D2-14 sheltered from rain",
               session="LiveCity", hudHidden=True, expectWeather="Rain", expectSheltered=True,
               expectOpenDoor=D2_14_DOOR_ID, expectRoomCamera=True, skipMovedCheck=True)
    walk.aim(D2_14_STREET)
    walk.go("walk")
    walk.until(D2_14_STREET)
    walk.stop()
    walk.shoot("17-exit-rain", "Exited shop D2-14 back into rain",
               session="LiveCity", hudHidden=True, expectWeather="Rain", expectSheltered=False,
               stairRole="base", skipMovedCheck=True)


def _walk_stairs_home_and_modals(walk: Walk) -> None:
    """Recover clear dawn, climb/descend South Arch stairs, return home, cycle all modals, and prove post-modal resume."""
    dawn = {"year": 1, "season": 0, "day": 3, "tickInDay": 13050, "speed": 1, "flag": False}
    walk.do("force_clock", **dawn)
    walk.do("force_weather", speed=0, flag=True)
    walk.go("sprint")
    for corner in BRIDGE_APPROACH:
        walk.aim(corner)
        walk.until(corner)
    walk.go("jog")
    walk.aim(BRIDGE_CROWN)
    walk.until(BRIDGE_MID)
    walk.shoot("18-stairs-up", "Climbing South Arch bridge stairs",
               session="LiveCity", hudHidden=True, expectWeather="Clear", stairRole="climb")
    walk.until(BRIDGE_CROWN)
    walk.stop()
    walk.shoot("19-bridge-crown", "Standing at South Arch bridge crown",
               session="LiveCity", hudHidden=True, stairRole="crown")
    walk.aim(BRIDGE_APPROACH[-1])
    walk.go("jog")
    walk.until(BRIDGE_DESCENT)
    walk.shoot("20-stairs-down", "Descending South Arch bridge stairs",
               session="LiveCity", hudHidden=True, stairRole="descent")
    walk.stop()
    walk.do("return_home")
    walk.reset_to_start()
    walk.wait(25)
    walk.shoot("21-home", "Returned to wharf start via Home key",
               session="LiveCity", hudHidden=True, expectHome=True, skipMovedCheck=True)
    walk.do("toggle_hud")
    walk.do("open_pause_menu")
    walk.do("assert_session_state", target="PauseMenu")
    walk.wait(20)
    walk.shoot("22-pause", "Pause menu", session="PauseMenu", live=False)
    walk.do("open_settings_modal")
    walk.do("assert_session_state", target="SettingsModal")
    walk.wait(20)
    walk.shoot("23-settings", "Settings modal", session="SettingsModal", live=False)
    walk.do("close_settings_modal")
    walk.do("close_pause_menu")
    walk.do("assert_session_state", target="LiveCity")
    walk.do("open_pass_time")
    walk.do("assert_session_state", target="PassTimeModal")
    walk.wait(20)
    walk.shoot("24-passtime", "Pass Time modal", session="PassTimeModal", live=False)
    walk.do("close_pass_time")
    walk.do("assert_session_state", target="LiveCity")
    walk.aim(STREET[0])
    walk.go("jog")
    walk.wait(int(1.2 * FPS))
    walk.stop()
    walk.shoot("25-resumed", "Controls and locomotion resumed cleanly after modals",
               session="LiveCity", hudHidden=False, expectResumed=True, skipMovedCheck=True)


def walk_steps(hero: dict[str, Any], camera: dict[str, Any], preset: str) -> Walk:
    """Full live gameplay tour: title, material audit, gaits, jump, shoulder swap, pivot, rain door/interior, stairs, home, modals."""
    walk = Walk(hero, camera)
    noon = {"year": 1, "season": 0, "day": 3, "tickInDay": 21600, "speed": 1, "flag": False}
    walk.do("ui_set_graphics_preset", target=PRESETS[preset][0], upscaler="TSR", renderScale=100.0, sharpness=0.35)
    walk.do("show_layer", target="engine_messages", flag=False)
    walk.do("assert_session_state", target="TitleScreen")
    walk.do("wait_ready")
    walk.do("wait_frames", frames=60)
    walk.shoot("01-title", "Title screen", session="TitleScreen", live=False)
    walk.do("start_session")
    walk.do("assert_session_state", target="LiveCity")
    walk.do("set_play_mode", target="hero")
    walk.do("force_weather", speed=0, flag=True)
    for frames in (150, 60):
        walk.do("force_clock", **noon)
        walk.do("wait_frames", frames=frames)
        walk.do("wait_ready")
    walk.do("audit_materials", flag=True)
    walk.shoot("02-start", "Hua Yan at wharf start with HUD",
               session="LiveCity", hudHidden=False, checkMaterials=True, maxSpeed=35.0)
    _walk_locomotion_and_camera(walk)
    _walk_weather_door_and_interior(walk)
    _walk_stairs_home_and_modals(walk)
    walk.do("assert_hero", minValue=5000.0, speed=0, requireGrounded=True)
    walk.do("quit_app")
    return walk


def _prepare_walk(game: Game) -> tuple[Walk, Path]:
    data = game.checkout / "Content/Data"
    try:
        walk = walk_steps(state_mod.load_json(data / "HeroMovement.json"), state_mod.load_json(data / "HeroCamera.json"), game.preset)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise BrokenCommit("The hero's data does not load.", [finding(
            "PT-DATA", "CRITICAL", "Content/Data/HeroMovement.json", f"The hero's data does not load: {quote(str(exc), game.checkout)}",
            "Restore the keys that the game reads.")]) from exc
    _, width, height = PRESETS[game.preset]
    script = game.checkout / "Saved/Crossings/scripts/verification_walk.json"
    flow.write_json(script, {
        "schemaVersion": 1, "id": "XC-walk", "kind": "Capture" if game.preset == "epic" else "Measure",
        "resolution": [width, height], "evidence": [f"XC-walk-{shot['name']}.png" for shot in walk.shots], "steps": walk.steps,
    })
    for old in (game.checkout / SHOTS).glob("XC-walk-*"):
        old.unlink()
    return walk, script


def _collect_walk(
    game: Game,
    walk: Walk,
    *,
    expected_run_id: str | None = None,
    analyzed: list[dict[str, Any]] | None = None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[str, Any]]:
    captures, findings, records = [], [], []
    for shot in walk.shots:
        source = game.checkout / SHOTS / f"XC-walk-{shot['name']}.png"
        if not source.is_file():
            findings.append(finding("PT-PICTURE", "HIGH", HOOK_CPP, f"The walk took no picture {shot['name']}.",
                                    "Run the walk again and follow the log."))
            continue
        kept = keep_picture(source, game.out / "walk" / f"{shot['name']}.png")
        captures.append({"file": str(kept), "view": f"walk-{shot['name']}", "condition": "walk", "preset": game.preset, "what": shot["what"]})
        pic_findings, stats = _inspect_picture(kept, f"walk-{shot['name']}")
        findings += pic_findings
        meta = _read_sidecar_json(kept)
        checks = shot.get("checks") or {}
        findings += visual_checks.check_sidecar_integrity(
            meta, name=f"walk-{shot['name']}", file=str(kept), preset=game.preset,
            make_finding_fn=flow.make_finding, expected_run_id=expected_run_id,
            check_lens=bool(checks.get("live", True)),
        )
        if analyzed is not None:
            analyzed.append({"file": str(kept), "view": f"walk-{shot['name']}", "condition": "walk",
                             "preset": game.preset, "stats": stats, "meta": meta})
        records.append({**shot, "file": str(kept), "meta": meta or {}})
    start_feet = tuple(float(v) for v in walk.hero["startFeetCm"][:2])
    measured, problems = judge_walk(records, start_feet_cm=start_feet)
    return captures, findings + problems, measured


def _clear_walk_outputs(checkout: Path) -> None:
    for old in (checkout / SHOTS).glob("XC-walk-*"):
        old.unlink(missing_ok=True)


def _start_on_the_right(settings: Path) -> None:
    """The walk expects her over the right shoulder first, but the game keeps the side of the last run in this file.

    capture.py does the same for its own runs. The played commit may hold an older copy of it, so it is not used here.
    """
    section, key = "[/Script/MurimGame.MurimUserSettings]", "bHeroLeftShoulder"
    lines = settings.read_text(encoding="utf-8-sig").splitlines() if settings.is_file() else []
    lines = [line for line in lines if line.partition("=")[0].strip() != key]
    if section not in lines:
        lines.append(section)
    lines.insert(lines.index(section) + 1, f"{key}=False")
    settings.parent.mkdir(parents=True, exist_ok=True)
    settings.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")


def play_walk(
    game: Game, *, analyzed: list[dict[str, Any]] | None = None
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[str, Any]]:
    """Captures, findings and the measured walk."""
    walk, script = _prepare_walk(game)
    _, width, height = PRESETS[game.preset]
    base_args = [
        GAME_MAP, "-game", f"-PlaytestScript={script.relative_to(game.checkout).as_posix()}", "-ForceSeed=20260101",
        f"-MurimPlaytestIni={WALK_SETTINGS}", "-RenderOffscreen", "-MurimNoCursorWarp",
        "-Windowed", f"-ResX={width}", f"-ResY={height}", "-ForceRes", "-nosound", "-nosplash", "-unattended",
        "-usefixedtimestep", f"-fps={FPS}", "-Deterministic", "-devlog", "-stdout", "-FullStdOutLogOutput",
    ]
    initial_run_id = uuid.uuid4().hex
    cmd_builder = lambda rid: python("-c", LAUNCH, json.dumps([*base_args, f"-PlaytestRunId={rid}"]), "walk.log", SCRIPT_PASS)
    game.last_run_id, game.last_exit_code = None, None

    def _reset_walk() -> None:
        _clear_walk_outputs(game.checkout)
        _start_on_the_right(game.checkout / WALK_SETTINGS)

    _start_on_the_right(game.checkout / WALK_SETTINGS)
    log, findings = launch(
        game, "walk", cmd_builder(initial_run_id), "walk.log",
        cmd_for_run_id=cmd_builder,
        before_retry=_reset_walk,
    )
    active_run_id = game.last_run_id or initial_run_id
    findings += log_findings(log, game.checkout)
    captures, walk_findings, measured = _collect_walk(game, walk, expected_run_id=active_run_id, analyzed=analyzed)
    return captures, findings + walk_findings, measured


def capture_supports_prepend(checkout: Path) -> bool:
    """True when this checkout's capture.py supports --prepend-script for combined single-launch batches."""
    return capture_supports_flag(checkout, "--prepend-script")


def play_walk_and_stills(
    game: Game,
    views: list[str],
    conditions: list[str],
    folder: str = "stills",
    *,
    extra_plan: list[dict[str, Any]] = (),
    analyzed: list[dict[str, Any]] | None = None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[str, Any]]:
    """Run the hero walk, primary city stills, and extra lighting anchors in one single Unreal launch."""
    walk, script = _prepare_walk(game)
    use_extra = list(extra_plan) if (extra_plan and capture_supports_flag(game.checkout, "--extra-plan")) else []
    ready, raw = _clear_stills(game, views, conditions, extra_plan=use_extra)
    base_command = python(
        f"{ENGINE}/capture.py",
        "--views", ",".join(views),
        "--conditions", ",".join(conditions),
        "--preset", game.preset,
        "--prepend-script", script.relative_to(game.checkout).as_posix(),
    )
    if use_extra:
        plan_path = _write_extra_plan_file(game.checkout, use_extra)
        base_command += ["--extra-plan", plan_path.relative_to(game.checkout).as_posix()]
    supports_run_id = capture_supports_flag(game.checkout, "--run-id")
    initial_run_id = uuid.uuid4().hex if supports_run_id else None
    command = [*base_command, "--run-id", initial_run_id] if initial_run_id else list(base_command)
    game.last_run_id, game.last_exit_code = None, None

    def _reset_combined_outputs() -> None:
        _clear_walk_outputs(game.checkout)
        _clear_stills(game, views, conditions, extra_plan=use_extra)

    log, findings = launch(
        game,
        "walk-and-stills",
        command,
        f"capture-{game.preset}.log",
        allow_capture_exit=True,
        cmd_for_run_id=(lambda rid: [*base_command, "--run-id", rid]) if supports_run_id else None,
        before_retry=_reset_combined_outputs,
    )
    active_run_id = (game.last_run_id or initial_run_id) if supports_run_id else None
    batch_findings = _batch_script_count_findings(game.checkout, log)
    log_errs = log_findings(log, game.checkout)
    walk_captures, walk_findings, measured = _collect_walk(
        game, walk, expected_run_id=active_run_id, analyzed=analyzed
    )
    still_captures, still_findings = _collect_stills(
        game, ready, raw, folder, "walk-and-stills", expected_run_id=active_run_id, analyzed=analyzed
    )
    exit_findings = _unexplained_capture_exit_findings(
        game, "walk-and-stills", log, batch_findings + log_errs + walk_findings + still_findings
    )
    return walk_captures + still_captures, findings + batch_findings + log_errs + walk_findings + still_findings + exit_findings, measured


_DEFAULT_PLAY_WALK = play_walk
_DEFAULT_TAKE_STILLS = take_stills


def _is_finite_num(value: Any) -> bool:
    return type(value) in (int, float) and math.isfinite(value)


def _angle_diff_deg(a: float, b: float) -> float:
    return abs(((a - b + 180.0) % 360.0) - 180.0)


def _check_ui_and_frame_id(
    record: dict[str, Any], prev_frame_id: int | None
) -> tuple[int | None, list[dict[str, Any]]]:
    name, file, meta = record["name"], record["file"], record["meta"]
    checks = record.get("checks") or {}
    found: list[dict[str, Any]] = []
    frame_id = meta.get("frameId")
    if type(frame_id) is not int:
        found.append(finding(
            "PT-META", "HIGH", HOOK_CPP,
            f"Missing or non-integer frameId in walk capture {name} (got {frame_id!r}).",
            "Ensure every walk capture sidecar records a valid integer frameId.", [file],
        ))
    else:
        if prev_frame_id is not None and frame_id <= prev_frame_id:
            found.append(finding(
                "PT-FROZEN", "HIGH", HOOK_CPP,
                f"Walk frameId did not advance on {name} ({frame_id} <= {prev_frame_id}).",
                "Ensure the game advances live frames between every walk capture.", [file],
            ))
        prev_frame_id = frame_id
    want_session = checks.get("session")
    actual_session = meta.get("sessionState")
    if want_session and actual_session != want_session:
        found.append(finding(
            "PT-UI", "HIGH", "Source/MurimGame/Private/UI/",
            f"Expected sessionState {want_session!r} in {name}, got {actual_session!r}.",
            "Verify menu/modal state transitions and session state reporting.", [file],
        ))
    want_hud = checks.get("hudHidden")
    actual_hud = meta.get("hudHidden")
    if want_hud is not None and actual_hud is not want_hud:
        found.append(finding(
            "PT-UI", "HIGH", "Source/MurimGame/Private/UI/",
            f"Expected hudHidden={want_hud} in {name}, got {actual_hud!r}.",
            "Verify HUD visibility toggle handling and sidecar reporting.", [file],
        ))
    if checks.get("checkMaterials"):
        missing_mats = meta.get("missingMaterialCount")
        if type(missing_mats) is not int or missing_mats != 0:
            found.append(finding(
                "PT-MATERIAL", "HIGH", "",
                f"World material audit failed or did not run at {name} (missingMaterialCount={missing_mats!r}, expected 0).",
                "Ensure audit_materials runs cleanly and repair every missing or default material slot.", [file],
            ))
    return prev_frame_id, found


def _check_pivot_reversal(
    name: str, file: str, body: dict[str, Any], state: dict[str, Any]
) -> list[dict[str, Any]]:
    yaw = body.get("yawDeg")
    phase = body.get("phase")
    sprint_yaw = state.get("sprintYawDeg")
    if not _is_finite_num(yaw) or not isinstance(phase, str) or not phase:
        return [finding(
            "PT-WALK", "HIGH", HERO_CPP,
            f"Missing hero yaw or movement phase during reversal pivot in {name} (yawDeg={yaw!r}, phase={phase!r}).",
            "Ensure actorPose.yawDeg and actorPose.phase are emitted during sprint reversal.", [file],
        )]
    if sprint_yaw is None:
        return [finding(
            "PT-WALK", "HIGH", HERO_CPP,
            f"Missing sprint heading anchor before reversal pivot in {name}.",
            "Ensure 09-sprint records a valid actorPose.yawDeg prior to 11-pivot.", [file],
        )]
    turned = _angle_diff_deg(float(yaw), float(sprint_yaw))
    if phase != "Pivot" and turned < 120.0:
        return [finding(
            "PT-WALK", "HIGH", HERO_CPP,
            f"180-degree sprint reversal did not trigger in {name} (phase={phase!r}, turned={turned:.1f} deg).",
            "Check 180-degree sprint pivot detection and yaw turn rate.", [file],
        )]
    return []


def _check_scenario_invariants(
    step: dict[str, Any],
    before: dict[str, Any] | None,
    record: dict[str, Any],
    body: dict[str, Any],
    state: dict[str, Any],
) -> list[dict[str, Any]]:
    name, file, meta = step["name"], record["file"], record["meta"]
    checks = record.get("checks") or {}
    found: list[dict[str, Any]] = []
    if checks.get("recordYaw") == "sprint" and _is_finite_num(body.get("yawDeg")):
        state["sprintYawDeg"] = float(body["yawDeg"])
    if checks.get("expectAirborne"):
        prev_z = before["feetCm"][2] if before else step["feetCm"][2]
        if step["grounded"] or step["feetCm"][2] < prev_z + MIN_JUMP_LIFT_CM:
            found.append(finding(
                "PT-JUMP", "HIGH", HERO_CPP,
                f"Jump did not lift Hua Yan airborne in {name} (grounded={step['grounded']}, z={step['feetCm'][2]}, prevZ={prev_z}).",
                "Check hero jump input, upward impulse, and ground-leave detection.", [file],
            ))
    if checks.get("expectLanded") and not step["grounded"]:
        found.append(finding("PT-JUMP", "HIGH", HERO_CPP, f"Hua Yan did not land cleanly by {name}.",
                             "Check jump gravity, air time, and landing detection.", [file]))
    want_walk = checks.get("expectWalkToggled")
    if want_walk is not None and body.get("walkToggled") is not want_walk:
        found.append(finding("PT-WALK", "HIGH", HERO_CPP,
                             f"Walk toggle state mismatch in {name}: expected {want_walk}, got {body.get('walkToggled')!r}.",
                             "Ensure Alt walk toggle survives jumps and toggles cleanly.", [file]))
    if (min_spd := checks.get("minSpeed")) is not None and step["speedCmPerSec"] < min_spd:
        found.append(finding("PT-WALK", "HIGH", HERO_CPP,
                             f"Hua Yan moved too slowly in {name} ({step['speedCmPerSec']} < {min_spd} cm/s).",
                             "Check gait speed acceleration and collision clearance.", [file]))
    if (max_spd := checks.get("maxSpeed")) is not None and step["speedCmPerSec"] > max_spd:
        found.append(finding("PT-WALK", "HIGH", HERO_CPP,
                             f"Hua Yan failed to stop or cap speed in {name} ({step['speedCmPerSec']} > {max_spd} cm/s).",
                             "Check stop deceleration and gait speed ceiling.", [file]))
    if checks.get("expectPivot"):
        found += _check_pivot_reversal(name, file, body, state)
    found += _check_camera_weather_door_invariants(step, record, body, meta, state)
    return found


def _check_camera_invariants(
    name: str, file: str, checks: dict[str, Any], body: dict[str, Any], meta: dict[str, Any]
) -> list[dict[str, Any]]:
    found: list[dict[str, Any]] = []
    cam_pose = meta.get("cameraPose") if isinstance(meta.get("cameraPose"), dict) else {}
    fov = cam_pose.get("fovDeg")
    if not _is_finite_num(fov) or abs(float(fov) - EXPECTED_FOV_DEG) > FOV_TOLERANCE_DEG:
        found.append(finding("PT-CAMERA", "HIGH", HERO_CAMERA_CPP,
                             f"Camera FOV missing or drifted to {fov!r} deg in {name} (DEC-170 locks {EXPECTED_FOV_DEG:.0f} deg).",
                             "Ensure cameraPose.fovDeg is reported and locked at 75 deg across all movement states.", [file]))
    want_side = checks.get("shoulder")
    if want_side in ("right", "left"):
        side_offset = body.get("shoulderSideOffsetCm")
        if not _is_finite_num(side_offset):
            found.append(finding("PT-CAMERA", "HIGH", HERO_CAMERA_CPP,
                                 f"Missing or non-finite shoulderSideOffsetCm in {name} (got {side_offset!r}).",
                                 "Ensure HeroCameraComponent reports shoulderSideOffsetCm.", [file]))
        elif want_side == "right" and float(side_offset) <= 0:
            found.append(finding("PT-CAMERA", "HIGH", HERO_CAMERA_CPP,
                                 f"Expected right-shoulder offset > 0 in {name}, got {side_offset:.1f} cm.",
                                 "Check default shoulder side initialization.", [file]))
        elif want_side == "left" and float(side_offset) >= 0:
            found.append(finding("PT-CAMERA", "HIGH", HERO_CAMERA_CPP,
                                 f"Shoulder swap (Q) did not move lens to left shoulder in {name} (offset={side_offset:.1f} cm).",
                                 "Check hero_shoulder_swap input and shoulder easing.", [file]))
    if checks.get("expectRoomCamera"):
        shoulder_dist = meta.get("shoulderDistanceCm")
        if not _is_finite_num(shoulder_dist) or float(shoulder_dist) > MAX_ROOM_DISTANCE_CM:
            found.append(finding("PT-CAMERA", "HIGH", HERO_CAMERA_CPP,
                                 f"Room camera did not pull in indoors at {name} (shoulderDistanceCm={shoulder_dist!r} > {MAX_ROOM_DISTANCE_CM}).",
                                 "Check indoor Room framing distance (250 cm) in HeroCamera.json and MurimHeroCameraComponent.", [file]))
    return found


def _check_world_and_home_invariants(
    step: dict[str, Any], file: str, checks: dict[str, Any], meta: dict[str, Any], state: dict[str, Any]
) -> list[dict[str, Any]]:
    name, found = step["name"], []
    want_weather = checks.get("expectWeather")
    weather = meta.get("weather") if isinstance(meta.get("weather"), dict) else {}
    if want_weather and weather.get("state") != want_weather:
        found.append(finding("PT-LIGHTING", "HIGH", "Content/Data/Crossings/Atmosphere.json",
                             f"Live weather state was {weather.get('state')!r} instead of {want_weather!r} in {name}.",
                             "Verify live weather transition on the playable hero.", [file]))
    want_shelter = checks.get("expectSheltered")
    if want_shelter is not None and meta.get("sheltered") is not want_shelter:
        found.append(finding("PT-SHELTER", "HIGH", "Source/MurimGame/Private/World/",
                             f"Expected sheltered={want_shelter} in {name}, got {meta.get('sheltered')!r}.",
                             "Check interior shelter volume / shelter mask at D2-14.", [file]))
    want_door = checks.get("expectOpenDoor")
    if want_door:
        open_doors = meta.get("openDoors")
        opened = [d for d in open_doors if isinstance(d, dict) and d.get("id") == want_door and d.get("open") == 1] if isinstance(open_doors, list) else []
        if not opened:
            found.append(finding("PT-DOOR", "HIGH", "Source/MurimGame/Private/World/MurimDoorActor.cpp",
                                 f"Door {want_door} was not confirmed fully open in {name} (openDoors={open_doors!r}).",
                                 "Check player door reach trace, interact_door handling, and openDoors reporting.", [file]))
    if checks.get("expectHome"):
        if not state.get("startFeetCm"):
            found.append(finding("PT-HOME", "HIGH", HERO_CPP, f"Missing startFeetCm anchor for return_home check in {name}.",
                                 "Provide startFeetCm from HeroMovement.json.", [file]))
        else:
            home_dist = math.dist(step["feetCm"][:2], state["startFeetCm"])
            if home_dist > MAX_HOME_OFFSET_CM:
                found.append(finding("PT-HOME", "HIGH", HERO_CPP,
                                     f"return_home left Hua Yan {home_dist:.0f} cm from wharf start in {name}.",
                                     "Check Home key teleport destination and floor snap.", [file]))
        state["homeFeetCm"] = step["feetCm"][:2]
    if checks.get("expectResumed"):
        anchor = state.get("homeFeetCm") or state.get("startFeetCm")
        if not anchor:
            found.append(finding("PT-RESUME", "HIGH", HERO_CPP,
                                 f"Cannot verify post-modal resume in {name}: both 21-home and startFeetCm anchors are missing.",
                                 "Ensure 21-home captured cleanly before opening modals.", [file]))
        else:
            resumed_dist = math.dist(step["feetCm"][:2], anchor)
            if resumed_dist < MIN_RESUME_MOVE_CM:
                found.append(finding("PT-RESUME", "HIGH", HERO_CPP,
                                     f"Hua Yan moved only {resumed_dist:.0f} cm after closing Pause/Settings/PassTime modals in {name}.",
                                     "Verify input and movement simulation resume cleanly after modal close (EC-6).", [file]))
    return found


def _check_camera_weather_door_invariants(
    step: dict[str, Any],
    record: dict[str, Any],
    body: dict[str, Any],
    meta: dict[str, Any],
    state: dict[str, Any],
) -> list[dict[str, Any]]:
    checks = record.get("checks") or {}
    return _check_camera_invariants(step["name"], record["file"], checks, body, meta) + _check_world_and_home_invariants(
        step, record["file"], checks, meta, state
    )


def _check_stairs_summary(state: dict[str, Any]) -> list[dict[str, Any]]:
    found: list[dict[str, Any]] = []
    roles = state.get("expectedStairRoles") or set()
    base_z, crown_z, down_z = state.get("stairBaseZ"), state.get("stairCrownZ"), state.get("stairDownZ")
    crown_file = state.get("stairCrownFile") or ""
    down_file = state.get("stairDownFile") or ""
    if {"base", "crown"} <= roles:
        if base_z is None or crown_z is None:
            found.append(finding(
                "PT-STAIRS", "HIGH", HERO_CPP,
                "Missing stair base or bridge-crown elevation telemetry for South Arch bridge climb.",
                "Ensure 17-exit-rain and 19-bridge-crown capture valid hero coordinates.",
                [crown_file] if crown_file else None,
            ))
        elif (crown_z - base_z) < MIN_STAIR_CLIMB_CM:
            found.append(finding(
                "PT-STAIRS", "HIGH", HERO_CPP,
                f"Hua Yan gained only {crown_z - base_z:.1f} cm climbing South Arch bridge stairs (expected >= {MIN_STAIR_CLIMB_CM:.0f} cm).",
                "Check stair step-up height and South Arch collision along LNK_ST-58a.", [crown_file] if crown_file else None,
            ))
    if {"crown", "descent"} <= roles:
        if crown_z is None or down_z is None:
            found.append(finding(
                "PT-STAIRS", "HIGH", HERO_CPP,
                "Missing bridge-crown or descent elevation telemetry for South Arch bridge descent.",
                "Ensure 19-bridge-crown and 20-stairs-down capture valid hero coordinates.",
                [down_file] if down_file else None,
            ))
        elif (crown_z - down_z) < MIN_STAIR_DESCENT_CM:
            found.append(finding(
                "PT-STAIRS", "HIGH", HERO_CPP,
                f"Hua Yan descended only {crown_z - down_z:.1f} cm going down South Arch stairs (expected >= {MIN_STAIR_DESCENT_CM:.0f} cm).",
                "Check stair descent snapping and collision along LNK_ST-58a.", [down_file] if down_file else None,
            ))
    if ({"climb", "descent"} & roles) and not state.get("everOnStairs"):
        found.append(finding(
            "PT-STAIRS", "HIGH", HERO_CPP,
            "Hero stair probe never reported onStairs=true during South Arch bridge stair climb or descent.",
            "Check MurimHeroStairProbe thresholds and South Arch tread geometry.", [crown_file] if crown_file else None,
        ))
    return found


def _parse_hero_step(record: dict[str, Any], body: dict[str, Any]) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
    coords = [body.get(key) for key in ("xCm", "yCm", "zCm")]
    speed, grounded, rescues, has_body = (
        body.get("speedCmPerSec"), body.get("grounded"), body.get("rescues"), body.get("hasBody")
    )
    if (
        not all(_is_finite_num(v) for v in coords)
        or not _is_finite_num(speed)
        or not isinstance(grounded, bool)
        or type(rescues) is not int
        or not isinstance(has_body, bool)
    ):
        return None, finding(
            "PT-META", "HIGH", HOOK_CPP,
            f"Malformed or incomplete actorPose telemetry in walk shot {record['name']}.",
            "Ensure actorPose emits finite xCm/yCm/zCm/speedCmPerSec and boolean grounded/hasBody plus int rescues.",
            [record["file"]],
        )
    stuck_raw = body.get("stuckEvents")
    stuck_events = stuck_raw if type(stuck_raw) is int else 0
    return {
        "name": record["name"], "feetCm": [round(float(v), 1) for v in coords],
        "speedCmPerSec": round(float(speed), 1), "grounded": grounded, "rescues": rescues,
        "stuckEvents": stuck_events,
        "offPlanCm": round(math.dist((float(coords[0]), float(coords[1])), (record["x"], record["y"]))),
        "movedCm": 0, "plannedCm": 0,
    }, None


def _record_stair_state(
    state: dict[str, Any], role: Any, step: dict[str, Any], file: str, body: dict[str, Any]
) -> None:
    if role == "base":
        state["stairBaseZ"] = step["feetCm"][2]
    elif role == "crown":
        state["stairCrownZ"], state["stairCrownFile"] = step["feetCm"][2], file
    elif role == "descent":
        state["stairDownZ"], state["stairDownFile"] = step["feetCm"][2], file
    if role in ("climb", "descent") and body.get("onStairs") is True:
        state["everOnStairs"] = True


def judge_walk(
    records: list[dict[str, Any]], *, start_feet_cm: tuple[float, float] | None = None
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Compare where she stood in each picture with where her keys and gameplay actions should have taken her."""
    steps, findings, before, prev_frame_id = [], [], None, None
    expected_stair_roles = {
        str(role) for r in records if (role := (r.get("checks") or {}).get("stairRole"))
    }
    state: dict[str, Any] = {
        "startFeetCm": start_feet_cm, "expectedStairRoles": expected_stair_roles, "everOnStairs": False,
    }
    for record in records:
        prev_frame_id, ui_findings = _check_ui_and_frame_id(record, prev_frame_id)
        findings += ui_findings
        checks = record.get("checks") or {}
        if not checks.get("live", True):
            continue
        body = record["meta"].get("actorPose") if isinstance(record.get("meta"), dict) else None
        if not isinstance(body, dict) or body.get("kind") != "hero":
            findings.append(finding("PT-WALK", "HIGH", HOOK_CPP,
                                    f"Expected playable hero in live shot {record['name']}, got actorPose.kind={body.get('kind') if isinstance(body, dict) else None!r}.",
                                    "Ensure the session stays in Hero mode throughout the live walk.", [record["file"]]))
            continue
        step, parse_err = _parse_hero_step(record, body)
        if parse_err is not None or step is None:
            if parse_err is not None:
                findings.append(parse_err)
            continue
        if before and not checks.get("skipMovedCheck"):
            step["movedCm"] = round(math.dist(step["feetCm"][:2], before["step"]["feetCm"][:2]))
            step["plannedCm"] = round(math.dist((record["x"], record["y"]), (before["x"], before["y"])))
        _record_stair_state(state, checks.get("stairRole"), step, record["file"], body)
        findings += step_findings(step, before["step"] if before else None, record["file"], body, record["meta"], checks=checks)
        findings += _check_scenario_invariants(step, before["step"] if before else None, record, body, state)
        before = {"step": step, "x": record["x"], "y": record["y"]}
        steps.append(step)
    findings += _check_stairs_summary(state)
    if not steps:
        findings.append(finding("PT-WALK", "HIGH", HOOK_CPP, "The player never controlled Hua Yan in the city.",
                                "Check that a session on this map gives the hero to the player."))
    total = sum(step["movedCm"] for step in steps)
    return {"steps": steps, "distanceCm": total, "fell": any(step["rescues"] for step in steps)}, findings


def step_findings(
    step: dict[str, Any],
    before: dict[str, Any] | None,
    file: str,
    body: dict[str, Any],
    meta: dict[str, Any],
    *,
    checks: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    """What one picture of the walk proves to be wrong."""
    name, found = step["name"], []
    expect_airborne = bool((checks or {}).get("expectAirborne"))
    if step["rescues"] > (before["rescues"] if before else 0):
        found.append(finding("PT-FALL", "HIGH", HERO_CPP, f"Hua Yan fell out of the street and was put back before {name}.",
                             "Check the collision of the ground along ST-06 and her movement on it.", [file]))
    elif not step["grounded"] and not expect_airborne:
        found.append(finding("PT-FALL", "MEDIUM", HERO_CPP, f"Hua Yan does not stand on the ground in {name}, though she never jumped.",
                             "Check the collision of the ground and her step handling at this place.", [file]))
    if step["plannedCm"] >= STUCK_MIN_CM and step["movedCm"] < STUCK_SHARE * step["plannedCm"]:
        found.append(finding(
            "PT-STUCK", "HIGH", HERO_CPP, f"Hua Yan is stuck. She moved {step['movedCm']} of {step['plannedCm']} cm before {name}, "
            f"near {step['feetCm']}.", "Find what blocks her there or why her keys no longer move her.", [file]))
    prev_stuck = before.get("stuckEvents", 0) if before else 0
    if step.get("stuckEvents", 0) > prev_stuck:
        found.append(finding("PT-STUCK", "HIGH", HERO_CPP,
                             f"Hero watchdog recorded {step['stuckEvents'] - prev_stuck} new stuck event(s) by {name} near {step['feetCm']}.",
                             "Find what stalled Hua Yan while movement input was held.", [file]))
    if not body.get("hasBody"):
        found.append(finding("PT-ASSET", "HIGH", "", f"Hua Yan has no body in {name}.", "Restore her mesh. Do not change it.", [file]))
    if meta.get("nearPlaneHitDistanceCm") == 0:
        found.append(finding("PT-CAMERA", "MEDIUM", HERO_CAMERA_CPP, f"The shoulder camera is inside something solid in {name}.",
                             "Check the camera's sweep at this place.", [file]))
    return found


# ---------------------------------------------------------------------------
# play and look
# ---------------------------------------------------------------------------


def playtest_cfg(cfg: dict[str, Any]) -> dict[str, Any]:
    """Accepts the nightly block or the whole configuration file."""
    night = cfg.get("verificationPipeline", cfg)
    settings: dict[str, Any] = night["artAudit"]["playtest"]
    if settings["preset"] not in PRESETS:
        raise ValueError(f"Unknown preset {settings['preset']}")
    return settings


def result_path(run_dir: Path, label: str) -> Path:
    if not re.fullmatch(r"[\w.\-]{1,60}", label):
        raise ValueError(f"Unsuitable label {label!r}")
    return run_dir / f"playtest-{label}.json"


def _resolve_scope(
    cfg: dict[str, Any], changed: list[str], quick: bool, scope: dict[str, Any] | None
) -> dict[str, Any]:
    if scope is not None:
        return dict(scope)
    settings = playtest_cfg(cfg)
    lighting_conds = settings.get("lightingConditions", ("dawn", "night"))
    return scope_mod.analyze_diff_scope(
        changed, quick=quick, configured_conditions=settings["conditions"], configured_lighting_conditions=lighting_conds
    )


def _playtest_timeout(
    cfg: dict[str, Any], settings: dict[str, Any], quick: bool, scope: dict[str, Any] | None = None
) -> float:
    night = cfg.get("verificationPipeline", cfg)
    timeouts = night.get("timeouts") if isinstance(night, dict) else None
    base = float(settings["timeoutMinutes"])
    if isinstance(timeouts, dict):
        if quick:
            heavy = scope_mod.is_heavy_cpp_scope(scope)
            key = "fullReverifyMinutes" if (heavy and timeouts.get("fullReverifyMinutes")) else "reverifyMinutes"
        else:
            extended = scope_mod.needs_extended_playtest_budget(scope)
            key = "fullPlaytestMinutes" if (extended and timeouts.get("fullPlaytestMinutes")) else "playtestMinutes"
        if timeouts.get(key):
            return min(base, float(timeouts[key]))
    return base


def _can_combine_walk_stills(checkout: Path) -> bool:
    return (
        play_walk is _DEFAULT_PLAY_WALK
        and take_stills is _DEFAULT_TAKE_STILLS
        and capture_supports_prepend(checkout)
    )


def _wire_ddc_env(cfg: dict[str, Any], checkout: Path, env_file: Path, game: Game) -> None:
    if env_file.is_file():
        ddc = ensure_shared_ddc(cfg, checkout, env_file)
        game.extra_env["UE-LocalDataCachePath"] = str(ddc).replace("/", "\\") if os.name == "nt" else str(ddc)


def _call_walk(game: Game, analyzed: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[str, Any]]:
    if play_walk is _DEFAULT_PLAY_WALK:
        return play_walk(game, analyzed=analyzed)
    return play_walk(game)


def _call_stills(
    game: Game,
    views: list[str],
    conditions: list[str],
    folder: str,
    *,
    preset: str | None,
    extra_plan: list[dict[str, Any]],
    analyzed: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    if take_stills is _DEFAULT_TAKE_STILLS:
        return take_stills(game, views, conditions, folder, preset=preset, extra_plan=extra_plan, analyzed=analyzed)
    if preset and preset != game.preset:
        return take_stills(game, views, conditions, folder)
    return take_stills(game, views, conditions)


def _call_combined(
    game: Game,
    views: list[str],
    conditions: list[str],
    extra_plan: list[dict[str, Any]],
    analyzed: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[str, Any]]:
    if play_walk_and_stills is _DEFAULT_PLAY_WALK_AND_STILLS:
        return play_walk_and_stills(game, views, conditions, extra_plan=extra_plan, analyzed=analyzed)
    return play_walk_and_stills(game, views, conditions)


_DEFAULT_PLAY_WALK_AND_STILLS = play_walk_and_stills


def _run_visual_steps(
    game: Game,
    settings: dict[str, Any],
    changed: list[str],
    quick: bool,
    scope: dict[str, Any],
    result: dict[str, Any],
) -> None:
    needs_walk = bool(scope.get("needsWalk", True))
    needs_inspect = bool(scope.get("needsInspect", True))
    needs_stills = bool(scope.get("needsStills", True))
    today = dt.date.today().toordinal()
    views: list[str] = []
    conditions = list(scope.get("stillsConditions") or [])
    extra_plan: list[dict[str, Any]] = []
    low_views: list[str] = []
    low_conditions: list[str] = []
    if needs_stills:
        known = list_views(game)
        views = pick_views(settings, known, changed, today, quick, scope=scope)
        if not conditions:
            conditions = list(settings["conditions"])[:1 if quick else None]
        extra_plan = pick_extra_lighting_plan(settings, known, today, quick, scope=scope)
        low_views, low_conditions = pick_low_parity_plan(settings, known, quick, scope=scope)

    analyzed: list[dict[str, Any]] = []
    map_refused: list[dict[str, Any]] = []
    try:
        if needs_walk and needs_stills and views and conditions and _can_combine_walk_stills(game.checkout):
            # capture.py requires an up-to-date inspection stamp; inspect_map() reuses the last pass while its inputs are the same.
            map_refused = inspect_map(game)
            result["findings"] += map_refused
            if not map_refused:
                captures, findings, result["walk"] = _call_combined(game, views, conditions, extra_plan, analyzed)
            else:
                captures, findings, result["walk"] = _call_walk(game, analyzed)
            result["captures"] += captures
            result["findings"] += findings
        else:
            if needs_walk:
                captures, findings, result["walk"] = _call_walk(game, analyzed)
                result["captures"] += captures
                result["findings"] += findings
            map_refused = inspect_map(game) if (needs_inspect or needs_stills) else []
            result["findings"] += map_refused
            if needs_stills and not map_refused and views and conditions:
                captures, findings = _call_stills(
                    game, views, conditions, "stills", preset=None, extra_plan=extra_plan, analyzed=analyzed
                )
                result["captures"] += captures
                result["findings"] += findings

        if needs_stills and not map_refused and low_views and low_conditions:
            low_captures, low_findings = _call_stills(
                game, low_views, low_conditions, "stills-low", preset="low", extra_plan=[], analyzed=analyzed
            )
            result["captures"] += low_captures
            result["findings"] += low_findings
    finally:
        if analyzed:
            result["findings"] += visual_checks.cross_frame_findings(analyzed, flow.make_finding)


def play_commit(
    cfg: dict[str, Any],
    repo: Path,
    sha: str,
    out: Path,
    changed: list[str],
    quick: bool,
    result: dict[str, Any],
    scope: dict[str, Any] | None = None,
    known_finding_ids: set[str] | None = None,
) -> None:
    """Fill the result step by step, so that a late failure keeps the pictures taken before it."""
    settings = playtest_cfg(cfg)
    effective_scope = _resolve_scope(cfg, changed, quick, scope)
    result["scope"] = effective_scope
    clock = Clock(_playtest_timeout(cfg, settings, quick, effective_scope))
    checkout = Path(settings["checkout"]).expanduser()
    env_file = require_host(repo, checkout, float(settings["minFreeGb"]))
    game = Game(checkout, out, settings["preset"], clock)
    result["logs"], result["minutes"] = game.logs, game.minutes
    needs_build = bool(effective_scope.get("needsBuild", True))
    needs_cpp = bool(effective_scope.get("needsCppTests", True))
    needs_walk = bool(effective_scope.get("needsWalk", True))
    needs_stills = bool(effective_scope.get("needsStills", True))
    cpp_filter = str(effective_scope.get("cppTestFilter") or "Murim")
    with checkout_lock(checkout, clock):
        started = time.monotonic()
        if (checkout / "tools/shuangjin/common/dcc.py").is_file():
            game.run("queue", python("-c", WAIT_FOR_ENGINE))  # An engine that a killed play left behind
        prepare_checkout(repo, checkout, sha, env_file, clock, cfg=cfg)
        _wire_ddc_env(cfg, checkout, env_file, game)
        game.minutes["checkout"] = round((time.monotonic() - started) / 60, 1)
        if needs_build or needs_walk or needs_stills or needs_cpp:
            build(game)
        if quick and needs_cpp:
            cpp_findings = engine_tests(game, cpp_filter)
            result["findings"] += cpp_findings
            has_new_blocker = any(
                f["severity"] in flow.BLOCKING
                and (known_finding_ids is None or flow.finding_id(f) not in known_finding_ids)
                for f in cpp_findings
            )
            if has_new_blocker:
                result["fastFailed"] = True
                result["visualStepsSkipped"] = bool(needs_walk or needs_stills)
                result["status"] = "played"
                return
        _run_visual_steps(game, settings, changed, quick, effective_scope, result)
        if not quick and needs_cpp:
            result["findings"] += engine_tests(game, cpp_filter)
        result["status"] = "played"


def unique_findings(findings: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """The walk and the stills can report the same line."""
    kept = {(f["check"], f["location"], re.sub(r"\d+", "#", f["message"])): f for f in reversed(findings)}
    return sorted(kept.values(), key=lambda f: (flow.SEVERITY_RANK[f["severity"]], f["check"], f["location"]))


def play(
    cfg: dict[str, Any],
    repo: Path,
    sha: str,
    run_dir: Path,
    label: str,
    changed: list[str],
    quick: bool,
    scope: dict[str, Any] | None = None,
    known_finding_ids: set[str] | None = None,
) -> dict[str, Any]:
    """Play one commit. Always writes and returns a result, whatever happens."""
    target, out = result_path(run_dir, label), run_dir / "playtest" / label
    target.unlink(missing_ok=True)
    result: dict[str, Any] = {
        "schemaVersion": SCHEMA, "sha": sha, "label": label, "status": "unavailable", "reason": "", "quick": quick,
        "findings": [], "captures": [], "sheets": [], "logs": [], "walk": {}, "minutes": {},
    }
    started = time.monotonic()
    try:
        if not state_mod.is_valid_sha(sha):
            raise ValueError("Expected a full commit hash.")
        effective_scope = _resolve_scope(cfg, changed, quick, scope)
        result["scope"] = effective_scope
        if not effective_scope.get("needsPlaytest", True):
            result.update(
                status="skipped",
                reason=str(effective_scope.get("reason") or "Skipped playtest (no game changes)."),
                findings=[],
                captures=[],
                sheets=[],
                minutes={"total": 0.0},
                finishedAt=state_mod.iso_after(state_mod.utc_now()),
            )
            flow.write_json(target, result)
            return result
        if out.exists():
            shutil.rmtree(out)
        play_commit(
            cfg, repo, sha, out, changed, quick, result,
            scope=effective_scope, known_finding_ids=known_finding_ids,
        )
    except BrokenCommit as exc:
        result.update(status="broken", reason=str(exc), findings=[*exc.findings, *result["findings"]])
    except (HostProblem, TimeUp) as exc:
        # After the walk the game did run, and the audit can use what there is. Mark partial so the watermark
        # does not advance past skipped C++ tests or stills. A check of fixes has to be complete.
        partial = bool(result["walk"] and not quick)
        status, missing = ("played", "Part of the playtest is missing. ") if partial else ("unavailable", "")
        result.update(status=status, partial=partial, reason=missing + str(state_mod.sanitize_inline_text(exc))[:1500])
    except Exception as exc:  # The night goes on without a game. The reason must reach the report.
        result.update(status="unavailable", reason=str(state_mod.sanitize_inline_text(f"{type(exc).__name__}: {exc}"))[:1500])
    result["findings"] = unique_findings(result["findings"])
    with contextlib.suppress(Exception):
        result["sheets"] = contact_sheets(result["captures"], out)
    result["minutes"]["total"] = round((time.monotonic() - started) / 60, 1)
    result["finishedAt"] = state_mod.iso_after(state_mod.utc_now())
    flow.write_json(target, result)
    return result


def latest_result(run_dir: Path) -> dict[str, Any]:
    """The newest finished play of this run that has pictures."""
    found = sorted(run_dir.glob("playtest-*.json"), key=lambda path: path.stat().st_mtime)
    played = [data for path in found if (data := state_mod.load_json(path))["status"] == "played"]
    if not played:
        raise HostProblem("The game was not played in this run, so there is nothing to look at more closely.")
    return played[-1]


def look(cfg: dict[str, Any], run_dir: Path, views: list[str], conditions: list[str], repo: Path) -> list[dict[str, Any]]:
    """More pictures of the commit that was played, for whoever wants to see a place again."""
    settings, result = playtest_cfg(cfg), latest_result(run_dir)
    clock, checkout = Clock(float(settings["timeoutMinutes"])), Path(settings["checkout"]).expanduser()
    env_file = require_host(repo, checkout, float(settings["minFreeGb"]))
    stamp = dt.datetime.now().strftime("%H%M%S")
    game = Game(checkout, run_dir / "playtest" / result["label"] / f"look-{stamp}", settings["preset"], clock)
    with checkout_lock(checkout, clock):
        prepare_checkout(repo, checkout, result["sha"], env_file, clock, cfg=cfg)
        _wire_ddc_env(cfg, checkout, env_file, game)
        build(game)
        known = list_views(game)
        names = [*known["walk"], *known["studies"]]
        if unknown := [view for view in views if view not in names]:
            raise ValueError(f"Unknown view {', '.join(unknown)}. Known: {', '.join(names)}")
        if refused := inspect_map(game):
            raise HostProblem(refused[0]["message"])
        captures, _ = take_stills(game, views, conditions, "pictures")
    return captures


# ---------------------------------------------------------------------------
# The art auditor
# ---------------------------------------------------------------------------

ART_FOLDERS = scope_mod.ART_FOLDERS
SEVERITIES = ("CRITICAL", "HIGH", "MEDIUM", "LOW")
TEXT_LIMITS = {"check": (3, 60), "message": (20, 1500), "fix": (10, 1000)}


def _format_scope_lines(scope: dict[str, Any], timeouts: dict[str, Any]) -> str:
    lines = [
        f"- Diff scope: {scope.get('reason', 'Full scope.')}",
        f"- Scope flags: playtest={scope.get('needsPlaytest', True)}, walk={scope.get('needsWalk', True)}, "
        f"stills={scope.get('needsStills', True)}, districts={scope.get('changedDistricts') or 'all'}, "
        f"conditions={scope.get('stillsConditions') or 'none'}, "
        f"extraLighting={scope.get('extraLightingConditions') or 'none'}, "
        f"lowParity={bool(scope.get('needsLowPreset', False))}",
    ]
    if audit_minutes := timeouts.get("artAuditMinutes"):
        lines.append(f"- Strict time budget: finish and submit within {audit_minutes} minutes after the playtest ends.")
    return "\n".join(lines)


def write_auditor_brief(cfg: dict[str, Any], run_dir: Path, context: dict[str, Any]) -> dict[str, Any]:
    """What the coordinator passes to delegate_task for the agent that looks at the pictures."""
    night = cfg.get("verificationPipeline", cfg)
    slot = night["artAudit"]["auditor"]
    role = read_text(Path(context["trustedRoot"]) / slot["rolePrompt"])
    if not role:
        raise ValueError(f"The role prompt {slot['rolePrompt']} is missing.")
    art = [path for path in context["changedFiles"] if path.startswith(ART_FOLDERS)]
    changed = run_dir / "changed-art.txt"
    state_mod.atomic_write_text(changed, "\n".join(art) + "\n")
    conditions = night["artAudit"]["playtest"].get("conditions", ("noon", "rain"))
    scope = context.get("scope") or scope_mod.analyze_diff_scope(context.get("changedFiles"), configured_conditions=conditions)
    timeouts = night.get("timeouts") if isinstance(night.get("timeouts"), dict) else {}
    scope_lines = _format_scope_lines(scope, timeouts)
    script, tools = context["script"], Path(__file__).resolve()
    brief = run_dir / "brief-art-auditor.md"
    state_mod.atomic_write_text(brief, f"""{role.rstrip()}

## This night

- Commits under audit: `{context['baseSha']}` to `{context['headSha']}`, {len(context['commits'])} in all.
- Repository at that commit, read-only for you: `{context['repo']}`
- Changed art files, {len(art)} in all, one path a line: `{changed}`
- Folder of this run: `{run_dir}`
{scope_lines}

1. Start inspecting `{changed}` (changed source art, previews, and guides) immediately while the playtest runs in the
   background, then wait for the playtest to finish. Exit code 3 means it is still running: call the same command again.

   `python -B "{script}" wait --delegate --run-dir "{run_dir}" --stage playtest`

2. Read `{run_dir / 'playtest-before.json'}`. `captures` lists the pictures, `sheets` the overviews, `walk` where she
   stood, and `findings` what the machine found. Do not repeat those. With status `skipped`, `broken`, or `unavailable`,
   judge whatever pictures exist and the changed source art in `{changed}`, and say so in the summary.

3. To see a place again, by another light or from another camera, name views and conditions of the capture tool. It
   takes some minutes and prints the new files. Run it in the background if your shell stops long commands.

   `python -B "{tools}" --config "{context['config']}" look --run-dir "{run_dir}" --repo "{context['repo']}" --views tower,shrine --conditions noon,night`

4. Write your report as UTF-8 JSON to `{run_dir / 'art-audit-draft.json'}` and submit it promptly before the timeout.
   If it is refused, correct what the message lists and submit again.

   `python -B "{script}" submit --run-dir "{run_dir}" --stage art-audit --file "{run_dir / 'art-audit-draft.json'}"`
""")
    return {
        "title": "Art audit of the running game",
        "target": {key: slot[key] for key in ("providerInstanceId", "model", "options")},
        "fallback": slot.get("fallback"),
        "task": f"Read {brief} in full and do exactly what it asks.",
    }


def check_audit_finding(item: Any, where: str, repo: Path | None, problems: list[str]) -> dict[str, Any] | None:
    """One finding of the auditor in the shared shape. Adds every fault to the list."""
    if not isinstance(item, dict):
        problems.append(f"{where}: must be an object.")
        return None
    before = len(problems)
    for key, (low, high) in TEXT_LIMITS.items():
        text = item.get(key)
        if not isinstance(text, str) or not low <= len(text.strip()) <= high:
            problems.append(f"{where}: `{key}` must be text of {low} to {high} characters.")
    if item.get("severity") not in SEVERITIES:
        problems.append(f"{where}: `severity` must be one of {', '.join(SEVERITIES)}.")
    if not isinstance(item.get("owner", False), bool):
        problems.append(f"{where}: `owner` must be true or false.")
    location = item.get("location", "")
    if not isinstance(location, str) or re.match(r"[/\\]|[A-Za-z]:|.*\.\.", location):
        problems.append(f"{where}: `location` must be a path inside the repository, or empty.")
    elif location and repo and not (repo / re.sub(r":\d+$", "", location)).exists():
        problems.append(f"{where}: `location` {location} does not exist in the repository.")
    evidence = item.get("evidence")
    if not isinstance(evidence, list) or not evidence:
        problems.append(f"{where}: `evidence` must list at least one picture.")
    else:
        for file in evidence:
            if not isinstance(file, str) or not Path(file).is_absolute() or not Path(file).is_file():
                problems.append(f"{where}: `evidence` {file!r} is not the absolute path of an existing file.")
    if len(problems) > before:
        return None
    text = {key: state_mod.sanitize_inline_text(item[key]) for key in TEXT_LIMITS}
    made: dict[str, Any] = flow.make_finding(
        AUDIT_GATE, text["check"], item["severity"], location.replace("\\", "/"), text["message"], text["fix"])
    return {**made, "evidence": evidence, **({"owner": True} if item.get("owner") else {})}


def unseen_pictures(run_dir: Path, seen: Any, problems: list[str]) -> list[str]:
    """Pictures of the night that the auditor does not claim to have opened."""
    if not isinstance(seen, list) or not all(isinstance(name, str) for name in seen):
        problems.append("`pictures` must list the pictures you opened at full size.")
        return []
    result = run_dir / "playtest-before.json"
    captures = state_mod.load_json(result).get("captures", []) if result.is_file() else []
    opened = {os.path.normcase(os.path.normpath(name)) for name in seen}
    return [shot["file"] for shot in captures if os.path.normcase(os.path.normpath(shot["file"])) not in opened]


def submit_audit(run_dir: Path, file: Path) -> Path:
    """Check the auditor's report and save it as art-audit.json. A ValueError lists every problem at once."""
    try:
        data = json.loads(Path(file).read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as exc:
        raise ValueError(f"{file} is not readable UTF-8 JSON: {exc}") from exc
    if not isinstance(data, dict) or not isinstance(data.get("findings"), list):
        raise ValueError('Expected {"summary": "...", "pictures": [...], "findings": [...]}.')
    if not (run_dir / "playtest-before.json").is_file():
        raise ValueError("The game is still being played. Wait for the playtest as your brief says, then look at its pictures.")
    problems: list[str] = []
    if not isinstance(data.get("summary"), str) or len(data["summary"].strip()) < 20:
        problems.append("`summary` must say in at least 20 characters what you looked at and what you found.")
    if unseen := unseen_pictures(run_dir, data.get("pictures"), problems):
        problems.append(f"You have not opened {len(unseen)} pictures: {', '.join(unseen[:60])}")
    context = run_dir / "context.json"
    repo = Path(state_mod.load_json(context)["repo"]) if context.is_file() else None
    checked = [check_audit_finding(item, f"findings[{i}]", repo, problems) for i, item in enumerate(data["findings"])]
    if problems:
        raise ValueError("\n".join(problems))
    target = run_dir / "art-audit.json"
    flow.write_json(target, {
        "schemaVersion": SCHEMA, "summary": state_mod.sanitize_inline_text(data["summary"]), "pictures": data["pictures"], "findings": checked,
    })
    return target


# ---------------------------------------------------------------------------
# Command line
# ---------------------------------------------------------------------------


def cmd_play(args: argparse.Namespace) -> int:
    changed = json.loads(args.changed_files.read_text(encoding="utf-8-sig")) if args.changed_files else []
    scope = json.loads(args.scope.read_text(encoding="utf-8-sig")) if args.scope else None
    result = play(
        state_mod.load_json(args.config), args.repo.resolve(), args.sha, args.run_dir.resolve(),
        args.label, changed, args.quick, scope=scope,
    )
    brief = {key: result[key] for key in ("status", "reason", "minutes")}
    flow.emit({**brief, "captures": len(result["captures"]), "findings": len(result["findings"]),
               "file": str(result_path(args.run_dir.resolve(), args.label))})
    return {"played": 0, "skipped": 0, "broken": 1}.get(result["status"], 2)


def cmd_look(args: argparse.Namespace) -> int:
    views, conditions = ([part for part in text.split(",") if part] for text in (args.views, args.conditions))
    captures = look(state_mod.load_json(args.config), args.run_dir.resolve(), views, conditions, args.repo.resolve())
    for shot in captures:
        print(shot["file"])
    return 0 if captures else 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--config", type=Path, default=flow.TRUSTED_ROOT / ".agents" / "orchestrator.json")
    commands = parser.add_subparsers(dest="command", required=True)
    one = commands.add_parser("play")
    one.set_defaults(run=cmd_play)
    one.add_argument("--repo", type=Path, required=True)
    one.add_argument("--sha", required=True)
    one.add_argument("--run-dir", type=Path, required=True)
    one.add_argument("--label", required=True)
    one.add_argument("--changed-files", type=Path, help="JSON list of repository paths")
    one.add_argument("--scope", type=Path, help="Optional JSON file holding a precomputed diff scope")
    one.add_argument("--quick", action="store_true", help="Boot, the walk and a handful of views")
    more = commands.add_parser("look")
    more.set_defaults(run=cmd_look)
    more.add_argument("--run-dir", type=Path, required=True)
    more.add_argument("--repo", type=Path, default=Path("."))
    more.add_argument("--views", required=True)
    more.add_argument("--conditions", default="noon")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    action: Callable[[argparse.Namespace], int] = args.run
    try:
        return action(args)
    except (HostProblem, BrokenCommit, TimeUp, ValueError, OSError) as exc:
        print(f"Stopped: {state_mod.sanitize_inline_text(exc)}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
