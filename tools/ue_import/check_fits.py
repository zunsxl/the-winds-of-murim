"""Compile the repairs in resident_fits with the Windows SDK's HLSL compiler, without Unreal.

  python -B tools/ue_import/check_fits.py [NN ...]
"""
from __future__ import annotations

import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import import_residents as res  # noqa: E402

ALL = {'Rest': 'float3', 'Main': 'float2', 'Detail': 'float2', 'D': 'float3', 'Msk': 'float3', 'Level': 'float', 'Depth': 'float', 'W': 'float4',
       'Side': 'float3', 'Ahead': 'float3', 'Up': 'float3', 'Shut': 'float'}
READS = {'move': ('Rest', 'Main', 'Detail'), 'mask': ('Rest', 'Main', 'D', 'W'), 'cut': ('Rest', 'Main', 'Depth'),
         'paint': ('Rest', 'Main', 'Detail', 'Msk', 'W', 'Level', 'Depth', 'Shut'),
         'bend': ('Rest', 'Main', 'Detail', 'Msk', 'W', 'Level', 'Depth', 'Shut', 'Side', 'Ahead', 'Up')}
MADE = {'move': 'float3 o = 0;', 'mask': 'float3 m = Rest;', 'paint': 'float3 c = Rest; float r = Rest.x;', 'bend': 'float3 n = Rest;', 'cut': 'float a = Rest.x;'}
GIVES = {'move': 'float4(o, 1)', 'mask': 'float4(m, 1)', 'paint': 'float4(c, r)', 'bend': 'float4(n, 1)', 'cut': 'a.xxxx'}


def compiler():
    found = sorted(Path('C:/Program Files (x86)/Windows Kits/10/bin').glob('10.*/x64/dxc.exe'))
    return found[-1] if found else None


def program(stage, text):
    """One repair as a whole shader. Only `move` runs on vertices, where there are no derivatives."""
    reads = READS[stage]
    inputs = ', '.join(f'{ALL[name]} {name} : TEXCOORD{k}' for k, name in enumerate(reads))
    return (f'bool GetShadowReplaceState() {{ return false; }}\n'     # true in the engine while it draws shadows
            f'float4 main({inputs}) : {"SV_Position" if stage == "move" else "SV_Target"} {{\n{MADE[stage]}\n#line 1 "{stage}"\n'
            f'{text}\nreturn {GIVES[stage]};\n}}\n')


def fault(tool, stage, text):
    """What the compiler says, or nothing."""
    if 'return' in text:
        return 'A repair may not return: ' + stage
    with tempfile.TemporaryDirectory() as folder:
        source = Path(folder) / 'fit.hlsl'
        source.write_text(program(stage, text), encoding='utf8')
        run = subprocess.run([str(tool), '-T', 'vs_6_0' if stage == 'move' else 'ps_6_0', '-E', 'main', '-Fo', str(source.with_suffix('.o')), str(source)],
                             capture_output=True, text=True)
    return run.stderr if run.returncode else ''


def main(arguments):
    tool, wrong = compiler(), 0
    if tool is None:
        raise SystemExit('dxc.exe of the Windows SDK is not here')
    for (person, slot), stages in sorted(res.read_fits()[0].items()):
        if arguments and str(person) not in {a.lstrip('0') for a in arguments}:
            continue
        for stage, text in stages.items():
            said = fault(tool, stage, text)
            wrong += bool(said)
            print(f'{person:02d} {slot} {stage}: {said or "ok"}')
    return 1 if wrong else 0


if __name__ == '__main__':
    raise SystemExit(main(sys.argv[1:]))
