"""The isolated Unreal 5.8 lab: a content-only project with the game's own renderer settings.

    python -B lab.py probe                 boot once and record the settings that are really active

The lab lives in Saved/ShuangjinR2/Lab. It copies the renderer, shader and system
sections of Config/DefaultEngine.ini and the whole of Config/DefaultScalability.ini
on every start, so it cannot drift from the game. The game's Content is never opened.
Every start goes through slot.py, runs one batch of steps and closes the editor.
"""
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
if str(HERE.parent) not in sys.path:
    sys.path.insert(0, str(HERE.parent))
import core  # noqa: E402

ROOT = core.ROOT
LAB = core.WORK / 'Lab'
PROJECT = LAB / 'SJ2Lab.uproject'
OUT = core.WORK / 'engine'
COPIED = ('/Script/Engine.RendererSettings', '/Script/WindowsTargetPlatform.WindowsTargetSettings',
          'SystemSettings')
OWN = """[/Script/EngineSettings.GameMapsSettings]
EditorStartupMap=/Engine/Maps/Entry
GameDefaultMap=/Engine/Maps/Entry

[ConsoleVariables]
Interchange.FeatureFlags.Import.FBX=0
Interchange.FeatureFlags.Import.Texture=0
"""
USER = """[/Script/UnrealEd.EditorPerformanceSettings]
bThrottleCPUWhenNotForeground=False
bShowFrameRateAndMemory=False
"""


def sections(text):
    """The ini file as {section: its lines}, in order."""
    out, name = {}, None
    for line in text.splitlines():
        if line.startswith('[') and line.rstrip().endswith(']'):
            name = line.strip()[1:-1]
            out.setdefault(name, [])
        elif name is not None:
            out[name].append(line)
    return out


def prepare():
    for folder in ('Config', 'Content', 'Saved/Config/WindowsEditor'):
        (LAB / folder).mkdir(parents=True, exist_ok=True)
    game = sections((ROOT / 'Config' / 'DefaultEngine.ini').read_text(encoding='utf-8'))
    missing = [name for name in COPIED if name not in game]
    if missing:
        raise ValueError(f'The game no longer has {missing} in DefaultEngine.ini')
    parts = [OWN] + [f'[{name}]\n' + '\n'.join(game[name]).strip() + '\n' for name in COPIED]
    write(LAB / 'Config' / 'DefaultEngine.ini', '\n'.join(parts))
    write(LAB / 'Config' / 'DefaultScalability.ini',
          (ROOT / 'Config' / 'DefaultScalability.ini').read_text(encoding='utf-8'))
    user = LAB / 'Saved' / 'Config' / 'WindowsEditor' / 'EditorPerProjectUserSettings.ini'
    if not user.exists():
        write(user, USER)
    plugins = ('PythonScriptPlugin', 'EditorScriptingUtilities')
    write(PROJECT, json.dumps(dict(
        FileVersion=3, EngineAssociation='5.8', Category='', Description='Shuangjin R2 look development',
        Plugins=[dict(Name=name, Enabled=True) for name in plugins]), indent=2) + '\n')


def write(path, text):
    if not path.exists() or path.read_text(encoding='utf-8') != text:
        path.write_text(text, encoding='utf-8')


def failures(lines):
    """Materials that fell back to the grey default. A graph being rebuilt fails until its final compile."""
    final, bad = set(), {}
    for n, line in enumerate(lines):
        if 'SJ2_FINAL ' in line:
            final.add(line.split('SJ2_FINAL ')[1].strip())
        elif 'Failed to compile Material' in line:
            name = re.split(r'[\\/]', line.split(': Failed')[0])[-1].split('.')[0]
            if name in final or not any('SJ2_FINAL ' + name in s for s in lines):
                bad[name] = lines[n + 1:n + 6]
    return bad


def video_memory():
    """Megabytes in use on the graphics card by every program, and the size of the card."""
    try:
        used, total = subprocess.run(['nvidia-smi', '--query-gpu=memory.used,memory.total', '--format=csv,noheader,nounits'],
                                     capture_output=True, text=True, timeout=20).stdout.splitlines()[0].split(',')
        return int(used), int(total)
    except (OSError, IndexError, ValueError, subprocess.TimeoutExpired):
        return 0, 0


def room(steps):
    """Wait until the card can hold this session too. slot.py counts programs, and two editors can fill 16 GB."""
    start = said = time.time()
    while True:
        used, total = video_memory()
        if total - used >= min(8000 if 'shoot' in steps else 4500, .6 * total):
            return
        if time.time() - said > 60:
            said = time.time()
            print(f'Waiting for video memory, {used} of {total} MB in use, {said - start:.0f} s', flush=True)
        time.sleep(3.)


def watch(command, log, env, timeout):
    """Run one session and return its exit code, its seconds and the most video memory seen.

    The clock starts with the editor's first line, because the wait for other Unreal jobs can take hours.
    """
    start, peak = None, 0
    with log.open('wb') as f:
        job = subprocess.Popen(command, cwd=ROOT, stdout=f, stderr=subprocess.STDOUT, env=env)
        while job.poll() is None:
            time.sleep(3.)
            if start is None:
                with log.open('rb') as g:
                    start = time.time() if b'\nLog' in g.read(65536) else None
                continue
            peak = max(peak, video_memory()[0])
            if time.time() - start > timeout:       # /T takes this session's own editor along, or it would stay open.
                subprocess.run(['taskkill', '/PID', str(job.pid), '/T', '/F'], stdout=subprocess.DEVNULL)
                raise RuntimeError(f'The lab session took longer than {timeout} s and was closed. See {log}')
    return job.returncode, time.time() - (start or time.time()), peak


def launch(steps, job=None, label=None, timeout=1500):
    """Run in-editor steps in one offscreen editor session and return its log lines."""
    prepare()
    room(steps)
    OUT.mkdir(parents=True, exist_ok=True)
    label, job = label or '_'.join(steps), dict(job or {}, steps=list(steps))
    if 'stage' in job:
        job['stage'] = str(Path(job['stage']).resolve())     # the editor runs in a folder of its own
    ticket = OUT / f'job_{label}.json'
    ticket.write_text(json.dumps(job, indent=1), encoding='utf-8')
    log = OUT / f'lab_{label}.log'
    command = [sys.executable, '-B', str(HERE.parent / 'slot.py'), 'unreal', str(PROJECT),
               f'-ExecutePythonScript={HERE / "session.py"}', '-RenderOffscreen', '-MurimNoCursorWarp', '-unattended', '-NoSplash',
               '-NoSound', '-NoP4', '-NoAnalytics', '-NoRestore', '-NoLiveCoding', '-NoCrashDialog',
               '-dx12', '-sm6', '-NoLogTimes', '-stdout', '-FullStdOutLogOutput']
    code, seconds, peak = watch(command, log, dict(os.environ, SJ2_JOB=str(ticket)), timeout)
    lines = log.read_text(encoding='utf-8', errors='replace').splitlines()
    print(f'{label}: editor ran {seconds:.0f} s, exit {code}, video memory up to {peak} MB', flush=True)
    if not any('SJ2_DONE' in line for line in lines):
        shown = [s for s in lines if 'LogPython: Error' in s or 'Fatal error' in s or 'Failed to compile' in s
                 or 'ut of video memory' in s]
        print('\n'.join(shown[-40:]))
        raise RuntimeError(f'The lab session failed. See {log}')
    if failures(lines):
        raise RuntimeError(f'Materials did not compile: {json.dumps(failures(lines), indent=1)}')
    return lines


if __name__ == '__main__':
    for text in launch(sys.argv[1:] or ['probe']):
        if 'SJ2_' in text:
            print(text)
