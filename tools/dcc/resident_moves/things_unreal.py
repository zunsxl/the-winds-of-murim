"""Start one of the things_*.py scripts inside Unreal and tell whether it came to its end. Unreal itself always exits with 0."""
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[3]


def run(script, job, log, *flags):
    """The script finds its job in THINGS_JOB, reports in lines with [THINGS] and ends with COMPLETE. Waits for its turn."""
    log.parent.mkdir(parents=True, exist_ok=True)
    env = {**os.environ, 'THINGS_JOB': json.dumps(job), 'PYTHONDONTWRITEBYTECODE': '1'}
    with log.open('w', encoding='utf8', errors='replace') as out:
        subprocess.run([sys.executable, '-B', str(ROOT / 'tools/shuangjin/common/dcc.py'), 'ue', '/Engine/Maps/Templates/Template_Default',
                        f'-ExecutePythonScript={Path(script).resolve().as_posix()}', '-unattended', '-nop4', '-nosplash', '-nosound',
                        '-stdout', '-FullStdOutLogOutput', *flags], cwd=ROOT, env=env, stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT)
    lines = log.read_text(encoding='utf8', errors='replace').splitlines()
    marks = '[THINGS]', 'LogPython: Error', 'FBXImport: Warning', 'LogFbx: Error', 'Failed to compile'
    told = [line[:400] for line in lines if any(mark in line for mark in marks) and 'No smoothing group' not in line]      # normals are imported
    print(*told[-60:], sep='\n', flush=True)
    return any('[THINGS] COMPLETE' in line for line in lines)


def inside(work):
    """Runs in Unreal: gives `work` the job, and tells `run` how it ended."""
    import traceback
    import unreal as ue
    try:
        work(json.loads(os.environ['THINGS_JOB']))
        ue.log('[THINGS] COMPLETE')
    except Exception:  # Unreal exits with 0 here, so the launcher reads the log
        ue.log_error('[THINGS] failed\n' + traceback.format_exc())
