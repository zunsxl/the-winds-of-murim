"""Run the official Khronos glTF validator on every delivered GLB and write khronos.json in the form of the first pass.

    python -B check_khronos.py [--art FOLDER --stage FOLDER]

Needs Node and the package gltf-validator (the first pass used 2.0.0-dev.3.10). MURIM_GLTF_VALIDATOR names its folder.
Otherwise the npm cache and the global packages are searched. The exit code is 1 on any error or warning.
"""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import core  # noqa: E402

SCRIPT = '''
const io = await import('node:fs/promises')
const { createHash } = await import('node:crypto')
const { basename } = await import('node:path')
const [entry, ...paths] = process.argv.slice(1)
const validator = await import(entry)
const files = []
for (const path of paths) {
    const bytes = new Uint8Array(await io.readFile(path))
    const { issues } = await validator.validateBytes(bytes, { uri: basename(path), format: 'glb', maxIssues: 350 })
    files.push({ file: basename(path), sha256: createHash('sha256').update(bytes).digest('hex'), errors: issues.numErrors,
        warnings: issues.numWarnings, info: issues.numInfos, issues: [...new Set(issues.messages.map(issue => issue.code))] })
}
console.log(JSON.stringify({ validator: 'Khronos glTF Validator', version: validator.version(), files }))
'''


def package():
    named = os.getenv('MURIM_GLTF_VALIDATOR')
    places = [Path(named)] if named else []
    if not named:
        for cache in (os.getenv('LOCALAPPDATA'), Path.home()):
            if cache:
                places += sorted(Path(cache).glob('npm-cache/_npx/*/node_modules/gltf-validator'))
                places += sorted(Path(cache).glob('.npm/_npx/*/node_modules/gltf-validator'))
        npm = shutil.which('npm')
        if npm:
            places.append(Path(subprocess.run([npm, 'root', '-g'], capture_output=True, text=True).stdout.strip()) / 'gltf-validator')
    found = next((p / 'module.mjs' for p in places if (p / 'module.mjs').is_file()), None)
    if found is None:
        raise SystemExit('gltf-validator was not found. Set MURIM_GLTF_VALIDATOR to its folder')
    return found


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--art', type=Path, default=core.ART)
    ap.add_argument('--stage', type=Path, default=core.STAGE)
    args = ap.parse_args()
    files = sorted((args.stage / 'GLB').glob('*.glb'))
    if not files:
        raise SystemExit(f'No GLB in {args.stage / "GLB"}')
    done = subprocess.run([shutil.which('node') or 'node', '--input-type=module', '-e', SCRIPT, package().resolve().as_uri(),
                           *map(str, files)], capture_output=True, text=True, encoding='utf-8')
    if done.returncode:
        raise SystemExit(done.stderr[-2000:])
    data = json.loads(done.stdout)
    args.art.mkdir(parents=True, exist_ok=True)
    (args.art / 'khronos.json').write_text(json.dumps(data, indent=2) + '\n', encoding='utf-8', newline='\n')
    for row in data['files']:
        print(row['file'], row['errors'], 'errors', row['warnings'], 'warnings', *row['issues'])
    sys.exit(any(r['errors'] or r['warnings'] for r in data['files']))


if __name__ == '__main__':
    main()
