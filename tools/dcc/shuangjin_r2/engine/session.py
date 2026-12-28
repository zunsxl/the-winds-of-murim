"""Runs inside the lab editor: takes the job file from lab.py and executes its steps in order.

A step is a module beside this one with run(job). It may be a generator. Each yield
lets the editor draw one frame. The first failure ends the session without SJ2_DONE.
"""
import importlib
import inspect
import json
import os
from pathlib import Path
import sys
import time
import traceback

import unreal as ue

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import core  # noqa: E402  It puts the first pass on the path, which has its own lab.py and verify.py.
sys.path.insert(0, str(HERE))
LAB = HERE.parents[3] / 'Saved' / 'ShuangjinR2' / 'Lab'


def work():
    project = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir())).resolve()
    if project != LAB.resolve():
        raise RuntimeError(f'Only the lab project may run these steps, not {project}')
    (LAB / 'Saved' / 'SJ2Stage.umap').unlink(missing_ok=True)       # the last session's empty level would block a new one
    job = json.loads(Path(os.environ['SJ2_JOB']).read_text(encoding='utf-8'))
    core.STAGE = Path(job.get('stage', core.STAGE))                  # where the delivered files are
    core.MAPS = Path(job.get('maps', core.MAPS))                    # use the same maps the capture command checked
    for name in job['steps']:
        start = time.monotonic()
        ue.log(f'SJ2_STEP {name}')
        result = importlib.import_module(name).run(job)
        if inspect.isgenerator(result):
            yield from result
        ue.log(f'SJ2_TIME {name} {time.monotonic() - start:.0f} s')
    ue.log('SJ2_DONE')


def tick(_):
    if frames.gi_running:   # Compiling shaders can pump the editor loop again.
        return
    try:
        next(frames)
        return
    except StopIteration:
        pass
    except Exception:
        ue.log_error(traceback.format_exc())
    ue.unregister_slate_post_tick_callback(handle)
    ue.EditorPythonScripting.set_keep_python_script_alive(False)


frames = work()
handle = ue.register_slate_post_tick_callback(tick)
ue.EditorPythonScripting.set_keep_python_script_alive(True)
