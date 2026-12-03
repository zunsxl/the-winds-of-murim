"""Promote the reviewed prepared source set and preserve detailed provenance.

This performs no Git publication or Unreal import. Run only after source review.
"""
from pathlib import Path
import json,hashlib,shutil
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[3];FID=HERE/'fidelity-candidates';ART=ROOT/'ArtSource/v0.1.0'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    assert json.loads((FID/'prepared-checks.json').read_text())['status']=='PASS'
    assert json.loads((FID/'model-checks.json').read_text())['status']=='PASS'
    rows=[];library={str((HERE/r['source_file']).resolve()):r for r in json.loads((FID/'library-sources.json').read_text())+json.loads((FID/'dense-turf-sources.json').read_text())}
    for r in json.loads((FID/'prepared-textures.json').read_text()):
        src=HERE/r['path'];assert sha(src)==r['sha256'];dst=ART/src.parent.name/src.name
        inputs=[];licensed=False;generated=False
        for s in r['sources']:
            p=HERE/s['path'];assert sha(p)==s['sha256'];item={'path':str(p.relative_to(ROOT)),'sha256':s['sha256']}
            if str(p.resolve()) in library:
                licensed=True;item.update(library[str(p.resolve())])
            else:generated=True;item.update(origin='Original OpenAI image_gen source for The Winds of Murim',license='Original project art; no third-party image input')
            inputs.append(item)
        shutil.copyfile(src,dst)
        origin=('Original project artwork with licensed CC0 botanical inputs' if generated and licensed else
                'Licensed CC0 material derivative' if licensed else 'Original project artwork from retained image-generated botanical sources')
        rows.append({'path':str(dst.relative_to(ROOT)),'sha256':sha(dst),'origin':origin,
                     'license':'Original project artwork; third-party inputs CC0 1.0' if generated and licensed else 'CC0 1.0 inputs; project-authored processing' if licensed else 'Original project art; no third-party image input',
                     'authoring_script':'prepare_fidelity_textures.py','processing':r['processing'],'inputs':inputs})
    for r in json.loads((FID/'model-checks.json').read_text())['models']:
        src=ROOT/r['file'];assert sha(src)==r['sha256'];dst=ART/src.parent.name/src.name;shutil.copyfile(src,dst)
        row={'path':str(dst.relative_to(ROOT)),'sha256':sha(dst),'authoring_script':'build_fidelity_meshes.py',
             'origin':'Original project geometry','license':'Original project artwork; no third-party mesh input'}
        if src.parent.name=='Rock':
            asset='boulder_01' if 'CliffFace' in src.name else 'rock_09' if 'Outcrop' in src.name else 'rock_07'
            inputs=[a for a in library.values() if a['asset']==asset and a.get('channel')=='fbx']
            assert len(inputs)==1;row.update(origin='CC0 scanned rock with project-authored mesh preparation',license='CC0 1.0 inputs; project-authored geometry changes',inputs=inputs,
                processing='One highest-detail closed scan LOD retained; UV-preserving budget reduction, moderate form/variant scaling, contract dimensions and base-centre pivot; no synthetic scan closure')
        rows.append(row)
    assert len(rows)==66
    (HERE/'fidelity-sources.json').write_text(json.dumps(rows,indent=2)+'\n')
    print('Promoted 47 textures and 19 meshes; wrote per-file provenance. No Git or Unreal action.')
if __name__=='__main__':main()
