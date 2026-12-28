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
PRESETS = {"epic": ("Epic", 2560, 1440), "low": ("Low", 1920, 1080)}
SCRIPT_PASS, SCRIPT_FAIL = "Playtest script finished: PASS", "Playtest script finished: FAIL"
QUICK_TOUR, QUICK_CHANGED = 4, 3
VIEWS_PER_DISTRICT = 3
STALLED_MINUTES = 25
MAX_LOG_FINDINGS = 20
MAX_QUOTED = 600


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


def kill_tree(proc: subprocess.Popen[bytes]) -> None:
    """End this process and everything it started. Only our own tree, never another session's engine."""
    if os.name == "nt":
        subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"], capture_output=True, check=False, timeout=60)
    else:
        with contextlib.suppress(ProcessLookupError):
            os.killpg(proc.pid, 9)
    with contextlib.suppress(subprocess.TimeoutExpired):
        proc.wait(timeout=60)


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
    r"LogEditorDataStorageUI: |LogConsoleManager: Warning: Setting the console variable|"
    r"Playtest assertion failed: wait_ready "  # The host was still building shaders. The launch is repeated instead.
)
# Pattern, check, severity, what it means, what to do. The first match decides.
LOG_RULES: tuple[tuple[re.Pattern[str], str, str, str, str], ...] = tuple(
    (re.compile(pattern), check, severity, message, fix)
    for pattern, check, severity, message, fix in (
        (r"Ensure condition failed", "PT-ENSURE", "HIGH", "The game broke one of its own rules",
         "Find why the condition does not hold and fix the cause. Do not remove the check."),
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


def judge_launch(game: Game, name: str, log: str, code: int) -> None:
    """Raise when the game did not run to its end. A failed check inside a finished run is not judged here."""
    # A long tour is several scripts, so one that passed does not prove that the game lived to the end.
    if (SCRIPT_PASS in log or SCRIPT_FAIL in log) and not FATAL_RE.search(log):
        return
    if fault := HOST_FAULTS.search(log):
        raise HostProblem(f"The game stopped on a limit of this host: {quote(fault[0], game.checkout)}")
    if "LogInit" not in log:
        raise HostProblem(f"Unreal did not start for {name}. Exit code {code}.")
    if f"Load map complete {GAME_MAP}" not in log:
        raise BrokenCommit("The game does not reach the city.", crash_findings(log, game.checkout, "The game does not load the city"))
    raise BrokenCommit("The game stops before its end.", crash_findings(log, game.checkout, "The game stopped while it was played"))


def launch(game: Game, name: str, command: list[str], log_name: str) -> tuple[str, list[dict[str, Any]]]:
    """Run the game once more if it dies or was still building shaders. Only a fault that repeats blames the commit."""
    crash: BrokenCommit | None = None
    for attempt in (1, 2):
        (game.checkout / GAME_LOGS / log_name).unlink(missing_ok=True)
        try:
            code, output = game.run(name, command)
        except TimeUp:
            judge_timeout(game, game.keep_log(log_name))
            raise
        log = game.keep_log(log_name)
        if "refusing to" in output and not log:
            raise HostProblem(f"The capture tools refused to start: {quote(output, game.checkout)}")
        try:
            judge_launch(game, name, log, code)
        except BrokenCommit as exc:
            if attempt == 2:
                raise
            crash = exc
            continue
        if attempt == 1 and "Playtest assertion failed: wait_ready" in log:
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


def _clear_stills(
    game: Game, views: list[str], conditions: list[str]
) -> tuple[dict[tuple[str, str], Path], dict[tuple[str, str], Path]]:
    ready = {(v, c): game.checkout / SHOTS / "crossings" / game.preset / f"{v}__{c}.png" for v in views for c in conditions}
    raw = {(v, c): game.checkout / SHOTS / f"XC-{game.preset}-{v}__{c}.png" for v in views for c in conditions}
    for path in (*ready.values(), *raw.values()):
        path.unlink(missing_ok=True)
    return ready, raw


def _collect_stills(
    game: Game,
    ready: dict[tuple[str, str], Path],
    raw: dict[tuple[str, str], Path],
    folder: str,
    log_name: str,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    refused = dict(re.findall(r"^XC-\w+?-(\S+)\.png: (.+)$", read_text(game.out / "logs" / f"{log_name}.log"), re.MULTILINE))
    captures: list[dict[str, Any]] = []
    findings: list[dict[str, Any]] = []
    for (view, condition), source in ready.items():
        name = f"{view}__{condition}"
        source = source if source.is_file() else raw[view, condition]
        if not source.is_file():
            findings.append(finding("PT-PICTURE", "MEDIUM", f"{ENGINE}/views.py", f"The game took no picture of {name}.",
                                    "Run capture.py with this view and condition and follow its message."))
            continue
        kept = keep_picture(source, game.out / folder / f"{name}.png")
        captures.append({"file": str(kept), "view": view, "condition": condition, "preset": game.preset})
        findings += picture_findings(kept, name)
        if name in refused and "black frame" not in refused[name]:
            findings.append(finding("PT-PICTURE", "MEDIUM", f"{ENGINE}/views.py",
                                    f"The capture check refuses {name}: {quote(refused[name], game.checkout)}",
                                    "Find out whether the camera, a door or the weather is wrong.", [str(kept)]))
    return captures, findings


def take_stills(game: Game, views: list[str], conditions: list[str], folder: str = "stills") -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Captures and findings. Pictures that the capture tool rejects are kept too, because they show the defect."""
    ready, raw = _clear_stills(game, views, conditions)
    command = python(f"{ENGINE}/capture.py", "--views", ",".join(views), "--conditions", ",".join(conditions), "--preset", game.preset)
    log, findings = launch(game, folder, command, f"capture-{game.preset}.log")
    findings += log_findings(log, game.checkout)
    captures, still_findings = _collect_stills(game, ready, raw, folder, folder)
    return captures, findings + still_findings


def keep_picture(source: Path, target: Path) -> Path:
    """Move a picture and the record beside it into the run's folder."""
    target.parent.mkdir(parents=True, exist_ok=True)
    for suffix in (".json", ".meta.json"):
        if (side := source.with_suffix(suffix)).is_file():
            shutil.move(side, target.with_suffix(".json"))
    return Path(shutil.move(source, target))


def picture_findings(path: Path, name: str) -> list[dict[str, Any]]:
    """A picture that holds nothing. Everything finer is for the art auditor."""
    from PIL import Image, ImageStat

    try:
        with Image.open(path) as image:
            stats = ImageStat.Stat(image.convert("L"))
    except OSError:
        return [finding("PT-PICTURE", "HIGH", "", f"The picture {name} cannot be read.", "Take it again.", [str(path)])]
    if stats.mean[0] >= 2.0 and stats.stddev[0] >= 1.5:
        return []
    kind = "black" if stats.mean[0] < 2.0 else "one flat colour"
    return [finding("PT-BLACK", "HIGH", "", f"The game shows {kind} instead of {name}.",
                    "Check that the lights, the camera and the materials of this place load.", [str(path)])]


def contact_sheets(captures: list[dict[str, Any]], folder: Path) -> list[str]:
    """One small overview for each kind of picture. Defects are judged on the pictures themselves."""
    from PIL import Image, ImageDraw

    sheets = []
    for condition in dict.fromkeys(shot["condition"] for shot in captures):
        shots = [shot for shot in captures if shot["condition"] == condition]
        board = Image.new("RGB", (4 * 640, 360 * math.ceil(len(shots) / 4)))
        for index, shot in enumerate(shots):
            with Image.open(shot["file"]) as image:
                tile = image.convert("RGB").resize((640, 360))
            ImageDraw.Draw(tile).text((8, 6), shot["view"], fill=(255, 240, 120))
            board.paste(tile, (index % 4 * 640, index // 4 * 360))
        folder.mkdir(parents=True, exist_ok=True)
        board.save(folder / f"sheet-{condition}.jpg", quality=88)
        sheets.append(str(folder / f"sheet-{condition}.jpg"))
    return sheets


# ---------------------------------------------------------------------------
# The walk: Hua Yan, controlled with the player's own keys and seen from the real shoulder camera
# ---------------------------------------------------------------------------

FPS = 30
SHOT_FRAMES = 7  # The hook holds the script this long for a picture. She keeps moving meanwhile.
# Street ST-06 from the start on the wharf, 3 m wide and checked by tools/shuangjin/engine/traversal.py. Centimetres.
STREET = ((-16500.0, -1600.0), (-12700.0, -1800.0), (-10500.0, 1000.0))
GAITS = {"walk": {"alt": True}, "jog": {}, "sprint": {"flag": True}}
STUCK_SHARE, STUCK_MIN_CM = 0.35, 150.0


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

    def shoot(self, name: str, what: str) -> None:
        self.shots.append({"name": name, "what": what, "x": self.x, "y": self.y})
        self.do("capture_screenshot", output=f"XC-walk-{name}.png")
        self.advance(SHOT_FRAMES)

    def go(self, gait: str) -> None:
        self.do("inject_key", forward=1, **GAITS[gait])
        self.speed = float(self.hero[f"{gait}SpeedCmPerSec"])

    def stop(self) -> None:
        self.do("inject_key", forward=0)
        self.speed = 0.0
        self.wait(FPS)

    def aim(self, corner: tuple[float, float]) -> None:
        self.look(math.degrees(math.atan2(corner[1] - self.y, corner[0] - self.x)))

    def until(self, corner: tuple[float, float], short_cm: float = 0.0) -> None:
        left = math.dist((self.x, self.y), corner) - short_cm
        self.wait(int(left / self.speed * FPS))


def walk_steps(hero: dict[str, Any], camera: dict[str, Any], preset: str) -> Walk:
    """Title, start, walk, jog, turn, sprint, stop, a look at her from the front and from the side, then the menus."""
    walk = Walk(hero, camera)
    noon = {"year": 1, "season": 0, "day": 3, "tickInDay": 21600, "speed": 1, "flag": False}
    walk.do("ui_set_graphics_preset", target=PRESETS[preset][0], upscaler="TSR", renderScale=100.0, sharpness=0.35)
    walk.do("show_layer", target="engine_messages", flag=False)
    walk.do("wait_ready")
    walk.do("wait_frames", frames=90)
    walk.shoot("01-title", "Title screen")
    walk.do("start_session")
    walk.do("set_play_mode", target="hero")
    walk.do("force_weather", speed=0, flag=True)
    for frames in (180, 90):
        walk.do("force_clock", **noon)
        walk.do("wait_frames", frames=frames)
        walk.do("wait_ready")
    walk.shoot("02-start", "She stands at the start, with the HUD")
    first, second, third = STREET
    walk.aim(first)
    walk.go("walk")
    walk.wait(3 * FPS)
    walk.shoot("03-walk", "She walks along the wharf, with the HUD")
    walk.do("toggle_hud")
    walk.go("jog")
    walk.until(first, 500)
    walk.shoot("04-jog", "She jogs")
    walk.until(first)
    walk.aim(second)
    walk.wait(8)
    walk.shoot("05-turn", "She turns a corner at a jog")
    walk.wait(4 * FPS)
    walk.shoot("06-street", "She jogs up the street")
    walk.go("sprint")
    walk.wait(2 * FPS)
    walk.shoot("07-sprint", "She sprints")
    walk.until(second, 100)
    walk.stop()
    walk.shoot("08-stand", "She has stopped")
    heading = walk.yaw
    walk.look(heading + 180)
    walk.wait(FPS)
    walk.shoot("09-front", "The view goes round to her face")
    walk.look(heading + 90)
    walk.wait(FPS)
    walk.shoot("10-side", "Her side")
    walk.aim(third)
    walk.go("jog")
    walk.until(third, 1200)
    walk.shoot("11-lane", "She jogs down the lane to the market")
    walk.until(third, 300)
    walk.stop()
    walk.shoot("12-end", "She stands at the end of the walk")
    walk.do("toggle_hud")
    walk.do("open_pause_menu")
    walk.wait(FPS)
    walk.shoot("13-pause", "Pause menu")
    walk.do("open_settings_modal")
    walk.wait(FPS)
    walk.shoot("14-settings", "Settings")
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


def _collect_walk(game: Game, walk: Walk) -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[str, Any]]:
    captures, findings, records = [], [], []
    for shot in walk.shots:
        source = game.checkout / SHOTS / f"XC-walk-{shot['name']}.png"
        if not source.is_file():
            findings.append(finding("PT-PICTURE", "MEDIUM", HOOK_CPP, f"The walk took no picture {shot['name']}.",
                                    "Run the walk again and follow the log."))
            continue
        kept = keep_picture(source, game.out / "walk" / f"{shot['name']}.png")
        captures.append({"file": str(kept), "view": f"walk-{shot['name']}", "condition": "walk", "preset": game.preset, "what": shot["what"]})
        findings += picture_findings(kept, f"walk-{shot['name']}")
        side = kept.with_suffix(".json")
        records.append({**shot, "file": str(kept), "meta": json.loads(side.read_text(encoding="utf-8-sig")) if side.is_file() else {}})
    measured, problems = judge_walk(records)
    return captures, findings + problems, measured


def play_walk(game: Game) -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[str, Any]]:
    """Captures, findings and the measured walk."""
    walk, script = _prepare_walk(game)
    _, width, height = PRESETS[game.preset]
    arguments = [
        GAME_MAP, "-game", f"-PlaytestScript={script.relative_to(game.checkout).as_posix()}", "-ForceSeed=20260101",
        "-MurimPlaytestIni=Saved/Playtest/verification_walk.ini", "-RenderOffscreen", "-MurimNoCursorWarp",
        "-Windowed", f"-ResX={width}", f"-ResY={height}", "-ForceRes", "-nosound", "-nosplash", "-unattended",
        "-usefixedtimestep", f"-fps={FPS}", "-Deterministic", "-devlog", "-stdout", "-FullStdOutLogOutput",
        f"-PlaytestRunId={uuid.uuid4().hex}",
    ]
    log, findings = launch(game, "walk", python("-c", LAUNCH, json.dumps(arguments), "walk.log", SCRIPT_PASS), "walk.log")
    findings += log_findings(log, game.checkout)
    captures, walk_findings, measured = _collect_walk(game, walk)
    return captures, findings + walk_findings, measured


def capture_supports_prepend(checkout: Path) -> bool:
    """True when this checkout's capture.py supports --prepend-script for combined single-launch batches."""
    capture_py = checkout / ENGINE / "capture.py"
    return capture_py.is_file() and "--prepend-script" in read_text(capture_py)


def play_walk_and_stills(
    game: Game, views: list[str], conditions: list[str], folder: str = "stills"
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[str, Any]]:
    """Run the hero walk and city stills in one single Unreal launch via capture.py --prepend-script."""
    walk, script = _prepare_walk(game)
    ready, raw = _clear_stills(game, views, conditions)
    command = python(
        f"{ENGINE}/capture.py",
        "--views", ",".join(views),
        "--conditions", ",".join(conditions),
        "--preset", game.preset,
        "--prepend-script", script.relative_to(game.checkout).as_posix(),
    )
    log, findings = launch(game, "walk-and-stills", command, f"capture-{game.preset}.log")
    findings += log_findings(log, game.checkout)
    walk_captures, walk_findings, measured = _collect_walk(game, walk)
    still_captures, still_findings = _collect_stills(game, ready, raw, folder, "walk-and-stills")
    return walk_captures + still_captures, findings + walk_findings + still_findings, measured


_DEFAULT_PLAY_WALK = play_walk
_DEFAULT_TAKE_STILLS = take_stills


def judge_walk(records: list[dict[str, Any]]) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Compare where she stood in each picture with where her keys should have taken her."""
    steps, findings, before = [], [], None
    for record in records:
        body = record["meta"].get("actorPose") or {}
        if body.get("kind") != "hero":
            continue
        step = {
            "name": record["name"], "feetCm": [round(body[key], 1) for key in ("xCm", "yCm", "zCm")],
            "speedCmPerSec": round(body["speedCmPerSec"], 1), "grounded": body["grounded"], "rescues": body["rescues"],
            "offPlanCm": round(math.dist((body["xCm"], body["yCm"]), (record["x"], record["y"]))),
            "movedCm": 0, "plannedCm": 0,
        }
        if before:
            step["movedCm"] = round(math.dist(step["feetCm"][:2], before["step"]["feetCm"][:2]))
            step["plannedCm"] = round(math.dist((record["x"], record["y"]), (before["x"], before["y"])))
        findings += step_findings(step, before["step"] if before else None, record["file"], body, record["meta"])
        before = {"step": step, "x": record["x"], "y": record["y"]}
        steps.append(step)
    if not steps:
        findings.append(finding("PT-WALK", "HIGH", HOOK_CPP, "The player never controlled Hua Yan in the city.",
                                "Check that a session on this map gives the hero to the player."))
    total = sum(step["movedCm"] for step in steps)
    return {"steps": steps, "distanceCm": total, "fell": any(step["rescues"] for step in steps)}, findings


def step_findings(
    step: dict[str, Any], before: dict[str, Any] | None, file: str, body: dict[str, Any], meta: dict[str, Any]
) -> list[dict[str, Any]]:
    """What one picture of the walk proves to be wrong."""
    name, found = step["name"], []
    if step["rescues"] > (before["rescues"] if before else 0):
        found.append(finding("PT-FALL", "HIGH", HERO_CPP, f"Hua Yan fell out of the street and was put back before {name}.",
                             "Check the collision of the ground along ST-06 and her movement on it.", [file]))
    elif not step["grounded"]:
        found.append(finding("PT-FALL", "MEDIUM", HERO_CPP, f"Hua Yan does not stand on the ground in {name}, though she never jumped.",
                             "Check the collision of the ground and her step handling at this place.", [file]))
    if step["plannedCm"] >= STUCK_MIN_CM and step["movedCm"] < STUCK_SHARE * step["plannedCm"]:
        found.append(finding(
            "PT-STUCK", "HIGH", HERO_CPP, f"Hua Yan is stuck. She moved {step['movedCm']} of {step['plannedCm']} cm before {name}, "
            f"near {step['feetCm']}.", "Find what blocks her there or why her keys no longer move her.", [file]))
    if not body["hasBody"]:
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
    return scope_mod.analyze_diff_scope(changed, quick=quick, configured_conditions=settings["conditions"])


def _playtest_timeout(
    cfg: dict[str, Any], settings: dict[str, Any], quick: bool, scope: dict[str, Any] | None = None
) -> float:
    night = cfg.get("verificationPipeline", cfg)
    timeouts = night.get("timeouts") if isinstance(night, dict) else None
    base = float(settings["timeoutMinutes"])
    if isinstance(timeouts, dict):
        heavy = scope_mod.is_heavy_cpp_scope(scope)
        if quick:
            key = "fullReverifyMinutes" if (heavy and timeouts.get("fullReverifyMinutes")) else "reverifyMinutes"
        else:
            key = "fullPlaytestMinutes" if (heavy and timeouts.get("fullPlaytestMinutes")) else "playtestMinutes"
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
    views: list[str] = []
    conditions = list(scope.get("stillsConditions") or [])
    if needs_stills:
        known = list_views(game)
        views = pick_views(settings, known, changed, dt.date.today().toordinal(), quick, scope=scope)
        if not conditions:
            conditions = list(settings["conditions"])[:1 if quick else None]
    if needs_walk and needs_stills and views and conditions and _can_combine_walk_stills(game.checkout):
        # capture.py requires an up-to-date inspection stamp; inspect_map() reuses the last pass while its inputs are the same.
        refused = inspect_map(game)
        result["findings"] += refused
        if not refused:
            captures, findings, result["walk"] = play_walk_and_stills(game, views, conditions)
        else:
            captures, findings, result["walk"] = play_walk(game)
        result["captures"] += captures
        result["findings"] += findings
        return
    if needs_walk:
        captures, findings, result["walk"] = play_walk(game)
        result["captures"] += captures
        result["findings"] += findings
    refused = inspect_map(game) if (needs_inspect or needs_stills) else []
    result["findings"] += refused
    if needs_stills and not refused and views and conditions:
        captures, findings = take_stills(game, views, conditions)
        result["captures"] += captures
        result["findings"] += findings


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
        f"conditions={scope.get('stillsConditions') or 'none'}",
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
