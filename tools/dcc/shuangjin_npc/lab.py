"""Run the Unreal mesh checks in a local, content-only sandbox, outside the game."""
import argparse
import json
import os
from pathlib import Path
import subprocess

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
WORK = ROOT / 'Saved' / 'ShuangjinNPC'
LAB = WORK / 'Lab'
PROJECT = LAB / 'SJStudy.uproject'
DEFAULT_ENGINE = Path.home() / 'Epic Games' / 'UE_5.8' / 'Engine' / 'Binaries' / 'Win64' / 'UnrealEditor-Cmd.exe'
CONFIG = """[/Script/EngineSettings.GameMapsSettings]
EditorStartupMap=/Engine/Maps/Entry
GameDefaultMap=/Engine/Maps/Entry

[ConsoleVariables]
Interchange.FeatureFlags.Import.FBX=0

[/Script/Engine.RendererSettings]
r.DefaultFeature.AutoExposure=False
"""


def prepare():
    for directory in ('Config', 'Content'):
        (LAB / directory).mkdir(parents=True, exist_ok=True)
    if not PROJECT.exists():
        data = dict(FileVersion=3, EngineAssociation='5.8', Category='',
                    Description='Local skeletal mesh inspection',
                    Plugins=[dict(Name=p, Enabled=True)
                             for p in ('PythonScriptPlugin', 'EditorScriptingUtilities')])
        PROJECT.write_text(json.dumps(data, indent=2) + '\n', encoding='utf-8')
    config = LAB / 'Config' / 'DefaultEngine.ini'
    if not config.exists():
        config.write_text(CONFIG, encoding='utf-8')


def record_complete_test():
    from roster import PEOPLE
    phases = ('imported', 'reopened', 'shaded', 'verified')
    records = [json.loads((WORK / f'ue_{step}.json').read_text(encoding='utf-8')) for step in phases]
    final = records[-1]
    if [item['asset'] for item in final['residents']] != [p.stem for p in PEOPLE]:
        raise ValueError('Incomplete Unreal batch')
    for step, data in zip(phases, records):
        if (data['validation'] != step or data['engine'] != final['engine']
                or data['residents'] != final['residents']):
            raise ValueError('Inconsistent Unreal results during ' + step)
    if records[-2]['textures'] != final['textures']:
        raise ValueError('Textures changed after reopening')
    report = ROOT / 'ArtSource' / 'Characters' / 'Shuangjin' / 'unreal.json'
    report.write_text(json.dumps(final, indent=2) + '\n', encoding='utf8')
    print('Full import and material verification recorded')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('phase', choices=('import', 'reopen', 'materials', 'verify',
                                      'pose', 'compare', 'light', 'hero', 'hero-reopen', 'hero-light'))
    ap.add_argument('ids', type=int, nargs='*', help='Optional resident numbers from 1 to 24')
    ap.add_argument('--editor', type=Path, default=DEFAULT_ENGINE)
    args = ap.parse_args()
    if any(i not in range(1, 25) for i in args.ids):
        ap.error('Resident numbers range from 1 to 24')
    if not args.editor.is_file():
        ap.error('Use --editor to specify the installed UnrealEditor-Cmd executable')
    prepare()
    check = args.phase in ('reopen', 'verify', 'compare', 'hero-reopen')
    if args.phase in ('light','hero-light'):
        script = HERE / 'engine_light.py'
    elif args.phase in ('hero', 'hero-reopen'):
        script = HERE / 'engine_hero.py'
    elif args.phase in ('pose', 'compare'):
        script = HERE / 'engine_pose.py'
    elif args.phase in ('materials', 'verify'):
        script = HERE / 'engine_materials.py'
    else:
        script = HERE / 'engine_check.py'
    if not script.is_file():
        raise FileNotFoundError(script)
    cmd = [str(args.editor), str(PROJECT), '-run=pythonscript', '-script=' + str(script),
           '-unattended', '-NoSplash', '-NoSound', '-NoP4', '-NoAnalytics',
           '-NoLogTimes', '-stdout', '-FullStdOutLogOutput']
    if args.phase in ('light','hero-light'):
        cmd[2:4] = ['-ExecutePythonScript=' + str(script)]
        cmd.extend(['-NoRestore', '-RenderOffscreen', '-NoTextureStreaming',
                    '-NoLiveCoding', '-NoCrashDialog'])
    else:
        cmd.extend(['-NullRHI', '-NoShaderCompile'])
    env = dict(os.environ, SJ_SELECT=' '.join(map(str, args.ids)), SJ_REOPEN=str(int(check)))
    env['SJ_HERO_PHOTO'] = str(int(args.phase=='hero-light'))
    log = WORK / ('lab_' + args.phase + '.log')
    with log.open('wb') as f:
        result = subprocess.run(cmd, cwd=ROOT, env=env, stdout=f, stderr=subprocess.STDOUT)
    records = log.read_text(encoding='utf-8', errors='replace').splitlines()
    status = [line for line in records if 'SJ_OK' in line]
    if result.returncode or not status:
        for line in records:
            if 'LogPython: Error' in line or 'Fatal error:' in line:
                print(line)
        raise RuntimeError(f'UE check failed. See {log}')
    print(status[-1])
    if args.phase == 'verify' and not args.ids:
        record_complete_test()
    if args.phase == 'hero-reopen':
        data = json.loads((WORK/'ue_hero_reopened.json').read_text(encoding='utf-8'))
        report = ROOT / 'ArtSource/Characters/Shuangjin/HuaYan/unreal.json'
        report.write_text(json.dumps(data, indent=2)+'\n', encoding='utf-8')
    if args.phase == 'compare' and not args.ids:
        read = lambda f: json.loads((WORK / f'ue_pose_{f}.json').read_text(encoding='utf8'))
        first, second = read('import'), read('reopen')
        if len(first) != 24 or first != second:
            raise ValueError('Reference pose mismatch on reload')
        report = ROOT / 'ArtSource' / 'Characters' / 'Shuangjin' / 'poses.json'
        report.write_text(json.dumps(second, indent=2)+'\n', encoding='utf8')


if __name__ == '__main__':
    main()
