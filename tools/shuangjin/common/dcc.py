"""Serialised launcher for Blender and Unreal. One heavyweight tool runs at a time in this checkout.

  python tools/shuangjin/common/dcc.py blender <script.py> [args...]
  python tools/shuangjin/common/dcc.py ue <UnrealEditor-Cmd arguments...>      (the .uproject is added for you)

Reads tool paths from .env.local. Queues on Saved/dcc.lock. Unreal first waits, without the lock, for other checkouts'
editors, because two editors do not fit in this machine's video memory. Never wrap this in a shell timeout.
"""
from __future__ import annotations

import ctypes
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
LOCK = ROOT / "Saved" / "dcc.lock"
QUEUE = ROOT / "Saved" / "dcc.queue"
FOREIGN_WAIT_SEC = 1500


def env_local() -> dict[str, str]:
    values: dict[str, str] = {}
    path = ROOT / ".env.local"
    if path.is_file():
        for raw in path.read_text(encoding="utf-8").splitlines():
            if "=" in raw and not raw.lstrip().startswith("#"):
                key, value = raw.split("=", 1)
                values[key.strip()] = value.strip().strip('"')
    return values


def live_editors() -> set[int]:
    """Running Unreal editors. Windows can keep listing one that has already exited, so ask HasExited."""
    query = ("Get-Process UnrealEditor,UnrealEditor-Cmd -ErrorAction SilentlyContinue | "
             "Where-Object { -not $_.HasExited } | ForEach-Object { $_.Id }")
    out = subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", query],
                         capture_output=True, text=True, stdin=subprocess.DEVNULL, check=False).stdout
    return {int(token) for token in out.split() if token.isdigit()}


def alive(pid: int) -> bool:
    """True while the process runs. A process that has exited but is still listed counts as dead."""
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.OpenProcess.restype = ctypes.c_void_p
    handle = kernel.OpenProcess(0x1000, False, pid)
    if not handle:
        return ctypes.get_last_error() == 5  # access denied means it exists
    code = ctypes.c_ulong()
    kernel.GetExitCodeProcess(ctypes.c_void_p(handle), ctypes.byref(code))
    kernel.CloseHandle(ctypes.c_void_p(handle))
    return code.value == 259


def discard(path: Path) -> None:
    """Delete if possible. Another waiter may be deleting or reading the same file, which Windows reports as an error."""
    try:
        path.unlink(missing_ok=True)
    except OSError:
        pass  # still there: the next round tries again


class Lock:
    """First come, first served. Each waiter holds a ticket; the oldest live ticket may take the lock."""

    def __enter__(self):
        QUEUE.mkdir(parents=True, exist_ok=True)
        self.ticket = QUEUE / f"{time.time_ns():020d}_{os.getpid()}"
        self.ticket.touch()
        told = False
        while True:
            if self.first() and self.take():
                return self
            if not told:
                print(f"[dcc] queued behind pid {self.owner()}", flush=True)
                told = True
            time.sleep(2)

    def first(self) -> bool:
        for ticket in sorted(QUEUE.iterdir()):
            if ticket == self.ticket:
                return True
            if alive(int(ticket.name.split("_")[1])):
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


def wait_foreign_editors() -> bool:
    """Wait outside the lock so Blender jobs keep moving. False once the wait limit has passed."""
    start = time.monotonic()
    while live_editors():
        if time.monotonic() - start > FOREIGN_WAIT_SEC:
            print("[dcc] proceeding beside another editor after the wait limit", flush=True)
            return False
        print("[dcc] another editor is running, waiting without the lock", flush=True)
        time.sleep(20)
    return True


def main(argv: list[str]) -> int:
    if len(argv) < 2 or argv[0] not in ("blender", "ue"):
        print(__doc__)
        return 2
    env = env_local()
    run_env = os.environ.copy()
    if argv[0] == "blender":
        cmd = [env["BLENDER_BIN"], "--background", "--factory-startup", "--python-exit-code", "1",
               "--python-expr", "import bpy; bpy.ops.wm.read_factory_settings(use_empty=True)", "--python", argv[1], "--", *argv[2:]]
    else:
        cmd = [env["UE_EDITOR_CMD"], str(ROOT / "TheWindsOfMurim.uproject"), *argv[1:]]
        if env.get("TWOM_UE_DDC_DIR"):
            run_env["UE-LocalDataCachePath"] = env["TWOM_UE_DDC_DIR"].replace("/", "\\")
    respect = argv[0] == "ue"
    while True:
        if respect:
            respect = wait_foreign_editors()
        with Lock():
            if respect and live_editors():
                continue
            return subprocess.run(cmd, cwd=ROOT, env=run_env, stdin=subprocess.DEVNULL, check=False).returncode


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
