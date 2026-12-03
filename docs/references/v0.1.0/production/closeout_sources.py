"""Inventory, hashes, source import handoff and source-specific semantic checks.

Does not manufacture Unreal import evidence or the final art-review verdict.
"""
from pathlib import Path
import sys,json,hashlib,dataclasses
from collections import Counter
import numpy as np
from PIL import Image
from fontTools.ttLib import TTFont
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[3];ART=ROOT/'ArtSource/v0.1.0'
sys.path.insert(0,str(ROOT/'quality-gates'))
from gates.art_quality_gate import parse_art_contract
contract=parse_art_contract((ROOT/'docs/specs/v0.1.0-technical.md').read_text())
licensed={r['path']:r for r in json.loads((HERE/'licensed-sources.json').read_text())}
fidelity_path=HERE/'fidelity-sources.json'
fidelity={r['path']:r for r in json.loads(fidelity_path.read_text())} if fidelity_path.exists() else {}
records=[];checks=[]
scripts={'Landform':'../terrain-production/generate_landform.py','Ground':'paint_textures.py','Trees':'paint_textures.py','Undergrowth':'paint_textures.py','Water':'paint_textures.py','Sky':'paint_textures.py','FX':'paint_textures.py','Ranges':'paint_textures.py','UI':'paint_ui.py'}
for d in contract.deliverables:
    paths=sorted((ROOT/d.rel_path).glob('*.ttf')) if d.kind=='font' else [ROOT/d.rel_path]
    for path in paths:
        assert path.is_file(),str(path)
        rel=str(path.relative_to(ROOT));sha=hashlib.sha256(path.read_bytes()).hexdigest()
        record={'art_id':d.art_id,'path':rel,'kind':d.kind,'bytes':path.stat().st_size,'sha256':sha,'unreal_destination':d.ue_package_dir}
        if rel in fidelity:
            src=fidelity[rel];assert sha==src['sha256'];record.update({k:v for k,v in src.items() if k not in ['path','sha256']})
        elif rel in licensed:
            src=licensed[rel];assert sha==src['sha256'];record.update({k:v for k,v in src.items() if k not in ['path','sha256']})
        else:
            script='build_meshes.py' if path.suffix=='.fbx' else scripts[path.relative_to(ART).parts[0]]
            record.update(origin='Made for The Winds of Murim; original procedural source art',license='Original project source; no third-party art input',authoring_script=script)
        rule=d.texture_rule or d.model_rule
        if rule:record['contract_import_settings']=rule.import_settings
        records.append(record)
assert len(records)==122,len(records)
for kind in ['Gold','Red','Blossom']:
    a=np.asarray(Image.open(ART/'Trees'/f'T_Tree{kind}_Winter_D.png'))
    assert np.all(a[:,:1024,3]==255) and np.all(a[:,1024:,3]==0)
checks.append({'check':'winter atlas split','result':'PASS','evidence':'3 deciduous atlases: bark opaque, leaf half entirely transparent'})
rain=np.asarray(Image.open(ART/'Water/T_WaterRain_N.png'));frames=[]
for i in range(16):
    y,x=divmod(i,4);a=rain[y*256:(y+1)*256,x*256:(x+1)*256]
    assert np.array_equal(a[0],a[-1]) and np.array_equal(a[:,0],a[:,-1]);frames.append(a.astype(float))
diffs=[float(abs(frames[(i+1)%16]-frames[i]).mean()) for i in range(16)]
assert diffs[-1]<=max(diffs[:-1])*1.35
checks.append({'check':'rain flipbook','result':'PASS','frame_border_equal':16,'adjacent_frame_mean_differences':diffs,'loop_step_mean_difference':diffs[-1]})
for weight,name in [(400,'Regular'),(700,'Bold')]:
    f=TTFont(ART/'UI/Fonts'/f'EBGaramond-{name}.ttf')
    assert 'fvar' not in f and f['OS/2'].usWeightClass==weight
    assert (set(range(32,127))|{183})<=set(f.getBestCmap())
checks.append({'check':'font weights and glyphs','result':'PASS','evidence':'Static 400/700; U+0020–007E and U+00B7'})
checks.append({'check':'runtime import and visual review','result':'NOT RUN','evidence':'No Unreal project or imported assets; source checks cannot establish PT-27'})
(HERE/'source-manifest.json').write_text(json.dumps({'asset_count':len(records),'counts_by_art_id':dict(Counter(r['art_id'] for r in records)),'assets':records},indent=2)+'\n')
(HERE/'semantic-checks.json').write_text(json.dumps(checks,indent=2)+'\n')
lines=['# Source credit handoff for v0.1.0','','Prepared for the documentation owner to incorporate into `ArtSource/ART_README.md`. This reference does not replace that required file. The Designer profile reserves it to the documentation owner.','','All source assets below are production-source candidates. They are not Unreal imports or owner art-review approvals. Detailed download URLs, source/output hashes and processing records are in `licensed-sources.json` and `source-manifest.json`.','','| File | ART ID | Origin | Licence |','|---|---|---|---|']
for r in records:
    origin=r['origin']
    if 'asset_url' in r:origin=f'[{origin}]({r["asset_url"]})'
    elif r.get('inputs'):
        credits=[]
        for src in r['inputs']:
            name=src.get('origin','Original project input')
            if src.get('asset_url'):name=f'[{name}]({src["asset_url"]})'
            if src.get('authors'):name+=' — '+', '.join(src['authors'])
            if name not in credits:credits.append(name)
        origin+='; '+ '; '.join(credits)
    lines.append(f'| `{r["path"]}` | {r["art_id"]} | {origin} | {r["license"]} |')
for path in sorted(ART.rglob('*.txt')):
    artid='ART-015' if 'Fonts' in path.parts else 'ART-002, ART-003'
    origin='EB Garamond licence sidecar' if 'Fonts' in path.parts else 'Creative Commons CC0 legal text'
    lines.append(f'| `{path.relative_to(ROOT)}` | {artid} | {origin} | Licence text, retained with covered sources |')
(HERE/'credits-handoff.md').write_text('\n'.join(lines)+'\n')
print('122 source assets inventoried; semantic checks passed; credits prepared for documentation owner')
