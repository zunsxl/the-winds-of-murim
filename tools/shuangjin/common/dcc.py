"""Bounded launcher for Blender, Unreal, and Gaea respecting per-host concurrency limits.

  python tools/shuangjin/common/dcc.py blender <script.py> [args...]
  python tools/shuangjin/common/dcc.py ue <UnrealEditor-Cmd arguments...>      (the .uproject is added for you)
  python tools/shuangjin/common/dcc.py gaea <Gaea.Swarm arguments...>

Reads tool paths from .env.local and per-host concurrency limits from .agents/orchestrator.json
(workspace.toolConcurrency: 4 on DESKTOP-R78U3KH, 3 on DESKTOP-17M6601, default 3 elsewhere).
Enforces the host-wide cap across all Blender, Unreal, and Gaea processes via a shared FIFO slot pool
in ~/.t3/murim-dcc-slots, while keeping per-checkout Unreal/build operations serialized on Saved/dcc.lock.
Never wrap this in a shell timeout.
"""
from __future__ import annotations

import contextlib
import ctypes
from ctypes import wintypes
import json
import os
import socket
import subprocess
import sys
import time
import uuid
from pathlib import Path

if os.name == "nt":
    import msvcrt
else:
    import fcntl

ROOT = Path(__file__).resolve().parents[3]
LOCK = ROOT / "Saved" / "dcc.lock"
QUEUE = ROOT / "Saved" / "dcc.queue"
FOREIGN_WAIT_SEC = 1500

DEFAULT_CONCURRENCY = 3
HOST_CONCURRENCY: dict[str, int] = {
    "DESKTOP-R78U3KH": 4,
    "DESKTOP-17M6601": 3,
}
UNREAL_PROCESS_NAMES = frozenset({"unrealeditor.exe", "unrealeditor-cmd.exe"})
TOOL_PROCESS_NAMES = UNREAL_PROCESS_NAMES | frozenset({"blender.exe", "gaea.exe", "gaea.swarm.exe"})


def env_local(root: Path | None = None) -> dict[str, str]:
    values: dict[str, str] = {}
    path = (root or ROOT) / ".env.local"
    if path.is_file():
        for raw in path.read_text(encoding="utf-8").splitlines():
            if "=" in raw and not raw.lstrip().startswith("#"):
                key, value = raw.split("=", 1)
                values[key.strip()] = value.strip().strip('"')
    return values


def host_name() -> str:
    raw = os.environ.get("COMPUTERNAME") or socket.gethostname() or ""
    return raw.strip().upper()


def host_tool_limit(hostname: str | None = None, root: Path | None = None) -> int:
    """Resolve the concurrent Blender/Unreal/Gaea process cap for this machine."""
    for env_key in ("TWOM_DCC_MAX_CONCURRENT", "MURIM_DCC_SLOTS"):
        raw_override = os.environ.get(env_key, "").strip()
        if raw_override:
            try:
                parsed = int(raw_override)
                if parsed >= 1:
                    return parsed
            except ValueError:
                pass

    host = (hostname if hostname is not None else host_name()).strip().upper()
    cfg_path = (root or ROOT) / ".agents" / "orchestrator.json"
    if cfg_path.is_file():
        try:
            cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
            tc = (cfg.get("workspace") or {}).get("toolConcurrency")
            if isinstance(tc, dict):
                hosts = tc.get("hosts")
                if isinstance(hosts, dict):
                    for key, value in hosts.items():
                        if isinstance(key, str) and key.strip().upper() == host and type(value) is int and value >= 1:
                            return value
                default = tc.get("default")
                if type(default) is int and default >= 1:
                    return default
        except (OSError, ValueError, TypeError):
            pass

    return HOST_CONCURRENCY.get(host, DEFAULT_CONCURRENCY)


def host_slots_dir() -> Path:
    override = os.environ.get("TWOM_DCC_SLOTS_DIR", "").strip()
    return Path(override) if override else (Path.home() / ".t3" / "murim-dcc-slots")


def resolve_ddc_dir(env: dict[str, str] | None = None, root: Path | None = None) -> Path:
    """Resolve the shared Unreal Derived Data Cache directory with deterministic fallback."""
    for key, value in os.environ.items():
        if key.casefold() == "ue-localdatacachepath" and value.strip():
            return Path(value.strip()).expanduser()

    raw_override = os.environ.get("TWOM_UE_DDC_DIR", "").strip()
    if not raw_override and env:
        raw_override = str(env.get("TWOM_UE_DDC_DIR", "")).strip()
    if raw_override:
        return Path(raw_override).expanduser()

    cfg_path = (root or ROOT) / ".agents" / "orchestrator.json"
    if cfg_path.is_file():
        try:
            cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
            ddc_cfg = ((cfg.get("verificationPipeline") or {}).get("cache") or {}).get("ddcDir")
            if isinstance(ddc_cfg, str) and ddc_cfg.strip():
                return Path(ddc_cfg.strip()).expanduser()
        except (OSError, ValueError, TypeError, AttributeError):
            pass

    return Path.home() / ".t3" / "murim-ue-ddc"


def uba_cache_endpoint(ue_root: Path | str | None, ddc_dir: Path | None) -> str:
    """Return loopback `127.0.0.1:<port>` for UE 5.8's local UbaCacheService, launching it if needed."""
    if os.name != "nt" or not ue_root or ddc_dir is None or os.environ.get("TWOM_DISABLE_UBA_CACHE") == "1":
        return ""
    service = Path(ue_root) / "Engine/Binaries/Win64/UnrealBuildAccelerator/x64/UbaCacheService.exe"
    if not service.is_file():
        return ""
    try:
        port = int(os.environ.get("TWOM_UBA_CACHE_PORT", "1347"))
    except ValueError:
        port = 1347
    endpoint = f"127.0.0.1:{port}"
    with contextlib.suppress(OSError):
        with socket.create_connection(("127.0.0.1", port), timeout=0.15):
            return endpoint
    store = ddc_dir / "UbaCache"
    with contextlib.suppress(OSError):
        store.mkdir(parents=True, exist_ok=True)
        flags = background_creationflags(no_window=True) | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
        subprocess.Popen(
            [str(service), f"-dir={store}", f"-port={endpoint}", "-capacity=20", "-notips"],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=flags,
            close_fds=True,
        )
        deadline = time.monotonic() + 2.5
        while time.monotonic() < deadline:
            try:
                with socket.create_connection(("127.0.0.1", port), timeout=0.1):
                    return endpoint
            except OSError:
                time.sleep(0.1)
    return ""


if os.name == "nt":
    class _ProcessEntry32W(ctypes.Structure):
        _fields_ = [
            ("dwSize", wintypes.DWORD),
            ("cntUsage", wintypes.DWORD),
            ("th32ProcessID", wintypes.DWORD),
            ("th32DefaultHeapID", ctypes.c_size_t),
            ("th32ModuleID", wintypes.DWORD),
            ("cntThreads", wintypes.DWORD),
            ("th32ParentProcessID", wintypes.DWORD),
            ("pcPriClassBase", wintypes.LONG),
            ("dwFlags", wintypes.DWORD),
            ("szExeFile", wintypes.WCHAR * 260),
        ]


def live_processes() -> dict[int, str]:
    """Return {pid: exe_lower} across this machine using a fast Win32 snapshot."""
    if os.name != "nt":
        return {}
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
    kernel.CreateToolhelp32Snapshot.argtypes = (wintypes.DWORD, wintypes.DWORD)
    kernel.Process32FirstW.argtypes = (wintypes.HANDLE, ctypes.POINTER(_ProcessEntry32W))
    kernel.Process32FirstW.restype = wintypes.BOOL
    kernel.Process32NextW.argtypes = (wintypes.HANDLE, ctypes.POINTER(_ProcessEntry32W))
    kernel.Process32NextW.restype = wintypes.BOOL
    kernel.CloseHandle.argtypes = (wintypes.HANDLE,)
    kernel.CloseHandle.restype = wintypes.BOOL
    snapshot = kernel.CreateToolhelp32Snapshot(0x2, 0)
    invalid = wintypes.HANDLE(-1).value
    if not snapshot or snapshot == invalid:
        return {}
    entry = _ProcessEntry32W(dwSize=ctypes.sizeof(_ProcessEntry32W))
    found: dict[int, str] = {}
    try:
        more = kernel.Process32FirstW(snapshot, ctypes.byref(entry))
        while more:
            found[int(entry.th32ProcessID)] = entry.szExeFile.lower()
            more = kernel.Process32NextW(snapshot, ctypes.byref(entry))
    finally:
        kernel.CloseHandle(snapshot)
    return found


def alive(pid: int) -> bool:
    """True while the process runs. A process that has exited but is still listed counts as dead."""
    if pid <= 0:
        return False
    if os.name != "nt":
        try:
            os.kill(pid, 0)
            return True
        except OSError:
            return False
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.OpenProcess.restype = ctypes.c_void_p
    handle = kernel.OpenProcess(0x1000, False, pid)
    if not handle:
        return ctypes.get_last_error() == 5  # access denied means it exists
    code = ctypes.c_ulong()
    kernel.GetExitCodeProcess(ctypes.c_void_p(handle), ctypes.byref(code))
    kernel.CloseHandle(ctypes.c_void_p(handle))
    return code.value == 259


def live_editors() -> set[int]:
    """Running Unreal editors. Excludes exited processes still cached by Windows."""
    return {pid for pid, name in live_processes().items() if name in UNREAL_PROCESS_NAMES and alive(pid)}


def live_tool_count() -> int:
    """Running Blender, Unreal, and Gaea processes across this machine."""
    return sum(1 for pid, name in live_processes().items() if name in TOOL_PROCESS_NAMES and alive(pid))


def discard(path: Path) -> None:
    """Delete if possible. Another waiter may be deleting or reading the same file, which Windows reports as an error."""
    try:
        path.unlink(missing_ok=True)
    except OSError:
        pass  # still there: the next round tries again


def _try_lock_file(handle) -> bool:
    handle.seek(0)
    if os.name == "nt":
        try:
            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
            return True
        except OSError:
            return False
    try:
        fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        return True
    except OSError:
        return False


def _unlock_file(handle) -> None:
    try:
        handle.seek(0)
        if os.name == "nt":
            msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
        else:
            fcntl.flock(handle.fileno(), fcntl.LOCK_UN)
    except OSError:
        pass


class Lock:
    """Per-checkout exclusive lock. First come, first served via ticket files."""

    def __enter__(self):
        QUEUE.mkdir(parents=True, exist_ok=True)
        self.ticket = QUEUE / f"{time.time_ns():020d}_{os.getpid()}"
        self.ticket.touch()
        told = False
        while True:
            if self.first() and self.take():
                return self
            if not told:
                print(f"[dcc] queued behind checkout pid {self.owner()}", flush=True)
                told = True
            time.sleep(2)

    def first(self) -> bool:
        for ticket in sorted(QUEUE.iterdir()):
            if ticket == self.ticket:
                return True
            parts = ticket.name.split("_")
            if len(parts) >= 2 and parts[1].isdigit() and alive(int(parts[1])):
                return False
            discard(ticket)
        self.ticket.touch()
        return False

    @staticmethod
    def owner() -> int:
        try:
            return int(LOCK.read_text() or 0)
        except (OSError, ValueError):
            return 0

    def take(self) -> bool:
        owner = self.owner()
        if owner and not alive(owner):  # only the first ticket gets here, so one waiter clears a dead lock
            discard(LOCK)
        try:
            fd = os.open(LOCK, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except (FileExistsError, PermissionError):
            return False
        os.write(fd, str(os.getpid()).encode())
        os.close(fd)
        return True

    def __exit__(self, *_):
        if self.owner() == os.getpid():
            discard(LOCK)
        discard(self.ticket)


class HostSlot:
    """Host-wide bounded FIFO semaphore across Blender, Unreal, and Gaea processes."""

    def __init__(
        self,
        kind: str = "blender",
        limit: int | None = None,
        slots_root: Path | None = None,
        poll_sec: float = 1.5,
    ):
        self.kind = kind
        self.limit = limit if limit is not None else host_tool_limit()
        self.slots_root = slots_root or host_slots_dir()
        self.queue_dir = self.slots_root / "queue"
        self.poll_sec = poll_sec
        self._slot_handle = None
        self.ticket: Path | None = None

    def _enter_gate(self, gate) -> None:
        while not _try_lock_file(gate):
            time.sleep(0.1)

    def _held_slots(self) -> int:
        count = 0
        for idx in range(self.limit):
            with open(self.slots_root / f"{idx}.lock", "a+b") as handle:
                if _try_lock_file(handle):
                    _unlock_file(handle)
                else:
                    count += 1
        return count

    def _waiting_tickets(self) -> list[Path]:
        waiting: list[Path] = []
        for entry in sorted(self.queue_dir.iterdir()):
            parts = entry.stem.split("_")
            pid = int(parts[1]) if len(parts) >= 2 and parts[1].isdigit() else 0
            if not alive(pid):
                discard(entry)
                continue
            if entry.suffix == ".wait":
                waiting.append(entry)
        return waiting

    def _my_turn(self) -> bool:
        """Whether a slot is free for this ticket. Only while the gate is held."""
        waiting = self._waiting_tickets()
        if self.ticket not in waiting:
            self.ticket.touch()
            waiting = self._waiting_tickets()
        used = max(self._held_slots(), live_tool_count())
        return self.ticket in waiting[:max(0, self.limit - used)]

    def _take_slot(self) -> bool:
        """Lock the first free slot and mark the ticket as running. Only while the gate is held."""
        for idx in range(self.limit):
            handle = open(self.slots_root / f"{idx}.lock", "a+b")
            if _try_lock_file(handle):
                self._slot_handle = handle
                try:
                    self.ticket = self.ticket.rename(self.ticket.with_suffix(".run"))
                except OSError:
                    pass
                return True
            handle.close()
        return False

    def __enter__(self):
        self.queue_dir.mkdir(parents=True, exist_ok=True)
        self.ticket = self.queue_dir / f"{time.time_ns():020d}_{os.getpid()}_{uuid.uuid4().hex[:8]}_{self.kind}.wait"
        self.ticket.touch()
        start = said = time.monotonic()
        told = False
        while True:
            with open(self.slots_root / "gate.lock", "a+b") as gate:
                self._enter_gate(gate)
                try:
                    if self._my_turn() and self._take_slot():
                        return self
                finally:
                    _unlock_file(gate)
            now = time.monotonic()
            if not told or now - said >= 60:
                told = True
                said = now
                print(
                    f"[dcc] waiting for host slot on {host_name() or 'host'} "
                    f"(limit {self.limit}, elapsed {now - start:.0f}s)",
                    flush=True,
                )
            time.sleep(self.poll_sec)

    def __exit__(self, *_):
        if self.ticket is not None:
            discard(self.ticket)
            self.ticket = None
        if self._slot_handle is not None:
            _unlock_file(self._slot_handle)
            self._slot_handle.close()
            self._slot_handle = None


def wait_foreign_editors() -> bool:
    """Wait outside the lock for other Unreal editors. False once the wait limit has passed."""
    start = time.monotonic()
    while live_editors():
        if time.monotonic() - start > FOREIGN_WAIT_SEC:
            print("[dcc] proceeding beside another editor after the wait limit", flush=True)
            return False
        print("[dcc] another editor is running, waiting without the lock", flush=True)
        time.sleep(20)
    return True


def hidden_startupinfo():
    """Return a Windows STARTUPINFO configured to keep background windows hidden."""
    if os.name != "nt":
        return None
    info = subprocess.STARTUPINFO()
    info.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    info.wShowWindow = 0  # SW_HIDE
    return info


def background_creationflags(*, no_window: bool = True) -> int:
    """Return Windows process flags for low-priority background execution without console popups."""
    if os.name != "nt":
        return 0
    flags = getattr(subprocess, "BELOW_NORMAL_PRIORITY_CLASS", 0)
    if no_window:
        flags |= getattr(subprocess, "CREATE_NO_WINDOW", 0)
    return flags


def _output_is_tty() -> bool:
    for stream in (sys.stdout, sys.stderr):
        isatty = getattr(stream, "isatty", None)
        if callable(isatty):
            try:
                if isatty():
                    return True
            except (OSError, ValueError):
                pass
    return False


def run_child(cmd: list[str], cwd: Path, env: dict[str, str]) -> int:
    """Run tool below normal priority; on 64-bit Windows stop it if the launcher stops."""
    if os.name != "nt" or ctypes.sizeof(ctypes.c_void_p) != 8:
        return subprocess.run(cmd, cwd=cwd, env=env, stdin=subprocess.DEVNULL, check=False).returncode

    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CreateJobObjectW.restype = wintypes.HANDLE
    kernel.CreateJobObjectW.argtypes = (ctypes.c_void_p, wintypes.LPCWSTR)
    kernel.SetInformationJobObject.argtypes = (wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD)
    kernel.SetInformationJobObject.restype = wintypes.BOOL
    kernel.AssignProcessToJobObject.argtypes = (wintypes.HANDLE, wintypes.HANDLE)
    kernel.AssignProcessToJobObject.restype = wintypes.BOOL
    kernel.CloseHandle.argtypes = (wintypes.HANDLE,)
    kernel.CloseHandle.restype = wintypes.BOOL

    group = kernel.CreateJobObjectW(None, None)
    if group:
        limits = (ctypes.c_byte * 144)()  # JOBOBJECT_EXTENDED_LIMIT_INFORMATION (x64)
        ctypes.c_uint32.from_buffer(limits, 16).value = 0x2000  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
        if not kernel.SetInformationJobObject(group, 9, limits, len(limits)):
            kernel.CloseHandle(group)
            group = None
    try:
        headless_io = not _output_is_tty()
        popen_kwargs: dict[str, object] = {
            "creationflags": background_creationflags(no_window=headless_io),
        }
        if headless_io:
            info = hidden_startupinfo()
            if info is not None:
                popen_kwargs["startupinfo"] = info
        proc = subprocess.Popen(
            cmd,
            cwd=cwd,
            env=env,
            stdin=subprocess.DEVNULL,
            **popen_kwargs,
        )
        if group:
            kernel.AssignProcessToJobObject(group, int(proc._handle))
        return proc.wait()
    finally:
        if group:
            kernel.CloseHandle(group)


def main(argv: list[str]) -> int:
    if len(argv) < 2 or argv[0] not in ("blender", "ue", "gaea"):
        print(__doc__)
        return 2
    kind = argv[0]
    env = env_local()
    run_env = os.environ.copy()
    if kind == "blender":
        blender_bin = os.environ.get("BLENDER_BIN") or env.get("BLENDER_BIN", "")
        if not blender_bin:
            print("[dcc] BLENDER_BIN is not configured in .env.local or environment", file=sys.stderr)
            return 2
        cmd = [
            blender_bin, "--background", "--factory-startup", "--python-exit-code", "1",
            "--python-expr", "import bpy; bpy.ops.wm.read_factory_settings(use_empty=True)",
            "--python", argv[1], "--", *argv[2:],
        ]
        with HostSlot(kind="blender"):
            return run_child(cmd, ROOT, run_env)

    if kind == "gaea":
        gaea_bin = os.environ.get("GAEA_SWARM") or env.get("GAEA_SWARM", "")
        if not gaea_bin:
            print("[dcc] GAEA_SWARM is not configured in .env.local or environment", file=sys.stderr)
            return 2
        cmd = [gaea_bin, *argv[1:]]
        with HostSlot(kind="gaea"):
            return run_child(cmd, ROOT, run_env)

    ue_bin = os.environ.get("UE_EDITOR_CMD") or env.get("UE_EDITOR_CMD", "")
    if not ue_bin:
        print("[dcc] UE_EDITOR_CMD is not configured in .env.local or environment", file=sys.stderr)
        return 2
    cmd = [ue_bin, str(ROOT / "TheWindsOfMurim.uproject"), *argv[1:]]
    ddc_path = resolve_ddc_dir(env, ROOT)
    with contextlib.suppress(OSError):
        ddc_path.mkdir(parents=True, exist_ok=True)
    existing_ddc = next((k for k in run_env if k.casefold() == "ue-localdatacachepath" and run_env[k].strip()), None)
    if existing_ddc is None:
        for stale_key in [k for k in run_env if k.casefold() == "ue-localdatacachepath"]:
            run_env.pop(stale_key, None)
        ddc_str = str(ddc_path)
        run_env["UE-LocalDataCachePath"] = ddc_str.replace("/", "\\") if os.name == "nt" else ddc_str
    # Lock the checkout first so build_cpp.py/package.py and same-checkout UE runs never collide
    # while holding a machine-wide slot, then claim a host-wide concurrency slot.
    with Lock(), HostSlot(kind="ue"):
        return run_child(cmd, ROOT, run_env)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
