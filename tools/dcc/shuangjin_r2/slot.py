"""Run one Blender, Unreal, or Gaea job inside this host's shared engine and DCC slots.

    python -B tools/dcc/shuangjin_r2/slot.py blender build.py -- --ids 24
    python -B tools/dcc/shuangjin_r2/slot.py unreal <project.uproject> <editor arguments>
    python -B tools/dcc/shuangjin_r2/slot.py gaea <Gaea.Swarm arguments>

Waits for a free slot, counts engine and DCC processes started elsewhere, then
runs the job below normal priority and returns its exit code.

Per-host slot caps (from .agents/orchestrator.json workspace.toolConcurrency or built-in defaults):
  - DESKTOP-R78U3KH: 4 concurrent Blender/Unreal/Gaea processes
  - DESKTOP-17M6601: 3 concurrent Blender/Unreal/Gaea processes
  - Default elsewhere: 3
On DESKTOP-17M6601 this queue runs one job at a time and starts none while another
Blender or Unreal runs. That computer froze twice under load on 26 December 2026.
Send anything longer to the render station.

The next slot goes to the agent with the fewest running jobs, then to the oldest
request. An Unreal job goes first while no other Lab Unreal runs in this checkout
(and on 10 GB hosts with < 4 slots, while no other Unreal runs on the host).
Nothing stops a job once it runs, so keep it to a few minutes. MURIM_FIRST=1 puts a
Blender job before the others. Only for jobs that the coordinator has named.
"""
import ctypes
from ctypes import wintypes
import json
import msvcrt
import os
from pathlib import Path
import socket
import subprocess
import sys
import time
import zlib

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
# One queue for the whole computer, so that several worktrees take turns.
LOCKS = Path(os.getenv('LOCALAPPDATA') or Path.home()) / 'TheWindsOfMurim' / 'ShuangjinR2' / 'slots'
QUEUE = LOCKS / 'queue'     # <time>-<pid>-<owner>-<kind>.wait or .run
DEFAULT_SLOTS = 3
HOST_SLOTS = {
    'DESKTOP-R78U3KH': 4,
    'DESKTOP-17M6601': 3,
}
OWN_SLOTS = {'DESKTOP-17M6601': 1}
ALONE = {'DESKTOP-17M6601'}           # no job starts there beside a Blender or Unreal from elsewhere


def host_name():
    return (os.getenv('COMPUTERNAME') or socket.gethostname() or '').strip().upper()


def host_slots():
    for env_key in ('MURIM_DCC_SLOTS', 'TWOM_DCC_MAX_CONCURRENT'):
        raw = os.getenv(env_key, '').strip()
        if raw:
            try:
                parsed = int(raw)
                if parsed >= 1:
                    return parsed
            except ValueError:
                pass
    host = host_name()
    cfg_path = ROOT / '.agents' / 'orchestrator.json'
    if cfg_path.is_file():
        try:
            cfg = json.loads(cfg_path.read_text(encoding='utf-8'))
            tc = (cfg.get('workspace') or {}).get('toolConcurrency')
            if isinstance(tc, dict):
                hosts = tc.get('hosts')
                if isinstance(hosts, dict):
                    for key, value in hosts.items():
                        if isinstance(key, str) and key.strip().upper() == host and type(value) is int and value >= 1:
                            return value
                default = tc.get('default')
                if type(default) is int and default >= 1:
                    return default
        except (OSError, ValueError, TypeError):
            pass
    return HOST_SLOTS.get(host, DEFAULT_SLOTS)


SLOTS = host_slots()
OWN = min(SLOTS, OWN_SLOTS.get(host_name(), SLOTS))      # what this queue may take of it
BLENDER = Path(os.getenv('MURIM_BLENDER',
                         r'C:\Program Files\Blender Foundation\Blender 5.2\blender.exe'))
UNREAL = Path(os.getenv('MURIM_UNREAL', Path.home() / 'Epic Games' / 'UE_5.8' / 'Engine'
                        / 'Binaries' / 'Win64' / 'UnrealEditor-Cmd.exe'))
GAEA = os.getenv('GAEA_SWARM', '')
UNREALS = {'unrealeditor.exe', 'unrealeditor-cmd.exe'}
NAMES = UNREALS | {'blender.exe', 'gaea.exe', 'gaea.swarm.exe'}


class Process(ctypes.Structure):
    """PROCESSENTRY32W"""
    _fields_ = [('size', wintypes.DWORD), ('usage', wintypes.DWORD), ('pid', wintypes.DWORD),
                ('heap', ctypes.c_size_t), ('module', wintypes.DWORD), ('threads', wintypes.DWORD),
                ('parent', wintypes.DWORD), ('priority', wintypes.LONG), ('flags', wintypes.DWORD),
                ('name', wintypes.WCHAR * 260)]


def processes():
    """{pid: name} for this computer. Takes milliseconds, where tasklist took up to 17 s under load."""
    k = ctypes.WinDLL('kernel32', use_last_error=True)
    k.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
    for call in (k.Process32FirstW, k.Process32NextW):
        call.argtypes = (wintypes.HANDLE, ctypes.POINTER(Process))
    k.CloseHandle.argtypes = (wintypes.HANDLE,)
    snapshot = k.CreateToolhelp32Snapshot(2, 0)
    if snapshot in (None, wintypes.HANDLE(-1).value):
        raise ctypes.WinError(ctypes.get_last_error())
    entry, found = Process(size=ctypes.sizeof(Process)), {}
    try:
        more = k.Process32FirstW(snapshot, ctypes.byref(entry))
        while more:
            found[entry.pid] = entry.name.lower()
            more = k.Process32NextW(snapshot, ctypes.byref(entry))
    finally:
        k.CloseHandle(snapshot)
    return found


def held():
    """How many of our own slots are taken. The caller holds the gate."""
    count = 0
    for n in range(SLOTS):
        with open(LOCKS / f'{n}.lock', 'a+b') as f:
            f.seek(0)
            try:
                msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
                f.seek(0)
                msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)
            except OSError:
                count += 1
    return count


def enter(gate):
    """Wait for the gate. LK_LOCK alone gives up after ten seconds in a queue."""
    while True:
        try:
            return msvcrt.locking(gate.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError:
            time.sleep(.2)


def tickets(alive):
    """Every waiting and running job, oldest first. Tickets of dead processes go."""
    line = []
    for f in sorted(QUEUE.iterdir()):
        parts = f.stem.split('-')
        if len(parts) != 4 or not parts[1].isdigit():
            continue
        _, pid, owner, kind = parts
        if int(pid) in alive:
            line.append((f.stem, owner, kind, f.suffix == '.run'))
        else:
            f.unlink(missing_ok=True)
    return line


def chosen(line, free, unreal_busy):
    """The jobs that may start now."""
    busy = {}
    for _, owner, kind, started in line:
        busy[owner] = busy.get(owner, 0) + started
        unreal_busy |= started and kind == 'unreal'
    waiting, out = [job for job in line if not job[3]], []
    while free > 0 and waiting:
        able = [job for job in waiting if job[2] != 'unreal' or not unreal_busy]
        if not able:
            break
        job = min(able, key=lambda j: (j[2] != 'unreal', j[2] != 'first', busy[j[1]], j[0]))
        waiting.remove(job)
        out.append(job[0])
        busy[job[1]] += 1
        unreal_busy |= job[2] == 'unreal'
        free -= 1
    return out


def acquire(kind='blender'):
    """Queue up, wait for our turn and return the open lock and the ticket."""
    QUEUE.mkdir(parents=True, exist_ok=True)
    who = os.getenv('T3CODE_THREAD_ID') or os.getenv('CLAUDE_CODE_SESSION_ID') or str(os.getppid())
    ticket = QUEUE / f'{time.time_ns()}-{os.getpid()}-{zlib.crc32(who.encode()):08x}-{kind}.wait'
    ticket.touch()
    start = said = time.time()
    while True:
        with open(LOCKS / 'gate.lock', 'a+b') as gate:
            gate.seek(0)
            enter(gate)
            try:
                ticket.touch()          # A lost ticket would mean waiting for ever.
                alive = processes()
                line, names = tickets(alive), list(alive.values())
                mine = held()
                running = sum(n in NAMES for n in names)
                free = min(OWN - mine, SLOTS - max(mine, running))
                if host_name() in ALONE and running > mine:
                    free = 0
                foreign_unreal = any(n in UNREALS for n in names) if SLOTS < 4 else False
                if ticket.stem in chosen(line, free, foreign_unreal):
                    for n in range(SLOTS):
                        f = open(LOCKS / f'{n}.lock', 'a+b')
                        f.seek(0)
                        try:
                            msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
                            return f, ticket.rename(ticket.with_suffix('.run'))
                        except OSError:
                            f.close()
            finally:
                gate.seek(0)
                msvcrt.locking(gate.fileno(), msvcrt.LK_UNLCK, 1)
        if time.time() - said > 60:
            said = time.time()
            print(
                f'Waiting for a slot (limit {OWN}), {said - start:.0f} s, '
                f'{sum(not j[3] for j in line)} in the queue',
                flush=True,
            )
        time.sleep(1.5)


def run(command):
    """Run below normal priority. If this process is stopped, Windows stops the job with it."""
    k = ctypes.WinDLL('kernel32', use_last_error=True)
    k.CreateJobObjectW.restype = wintypes.HANDLE
    k.SetInformationJobObject.argtypes = (wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD)
    k.AssignProcessToJobObject.argtypes = (wintypes.HANDLE, wintypes.HANDLE)
    k.CloseHandle.argtypes = (wintypes.HANDLE,)
    group = k.CreateJobObjectW(None, None)
    limits = (ctypes.c_byte * 144)()                            # JOBOBJECT_EXTENDED_LIMIT_INFORMATION, 64-bit
    ctypes.c_uint32.from_buffer(limits, 16).value = 0x2000      # KILL_ON_JOB_CLOSE
    if not group or not k.SetInformationJobObject(group, 9, limits, len(limits)):
        if group:
            k.CloseHandle(group)
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        hidden = subprocess.STARTUPINFO()
        hidden.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        hidden.wShowWindow = subprocess.SW_HIDE
        flags = subprocess.BELOW_NORMAL_PRIORITY_CLASS | subprocess.CREATE_NO_WINDOW
        job = subprocess.Popen(command, creationflags=flags, startupinfo=hidden,
                               stdin=subprocess.DEVNULL, stdout=sys.stdout, stderr=sys.stderr)
        if not k.AssignProcessToJobObject(group, int(job._handle)):
            print('The job will not stop with this process', flush=True)
        return job.wait()
    finally:
        k.CloseHandle(group)


def main():
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    kind, *rest = sys.argv[1:]
    if kind == 'blender':
        script, *args = rest
        path = Path(script)
        if not path.is_file():
            path = HERE / script
        if args and args[0] == '--':
            args = args[1:]
        command = [str(BLENDER), '-b', '--factory-startup', '--disable-autoexec', '-noaudio',
                   '--python-exit-code', '1', '--python', str(path.resolve()), '--', *args]
    elif kind == 'unreal':
        command = [str(UNREAL), *rest]
    elif kind == 'gaea':
        if not GAEA:
            raise SystemExit('GAEA_SWARM is not configured')
        command = [GAEA, *rest]
    else:
        raise SystemExit(__doc__)
    lock, ticket = acquire('first' if kind == 'blender' and os.getenv('MURIM_FIRST') == '1' else kind)
    try:
        return run(command)
    finally:
        ticket.unlink(missing_ok=True)
        lock.close()


if __name__ == '__main__':
    sys.exit(main())
