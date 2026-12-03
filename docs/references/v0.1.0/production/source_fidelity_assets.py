"""Acquire CC0 photographic/scan inputs for the fidelity revision.

These are preserved raw inputs under the reference work area, not additional
contract deliverables. No downloaded image is edited by this acquisition step.
"""
from pathlib import Path
import urllib.request,json,hashlib,sys
HERE=Path(__file__).resolve().parent;OUT=HERE/'fidelity-candidates/library';OUT.mkdir(parents=True,exist_ok=True)
HEADERS={'User-Agent':'TheWindsOfMurim-ArtSourcing/0.1'}
def get(u):return urllib.request.urlopen(urllib.request.Request(u,headers=HEADERS),timeout=90).read()
def main():
    catalogs={}
    for kind in ['textures','models']:catalogs.update(json.loads(get('https://api.polyhaven.com/assets?t='+kind)))
    requests=[('boulder_01','2k',['fbx','Diffuse','nor_dx']),('rock_09','2k',['fbx','Diffuse','nor_dx']),('rock_face_01','2k',['fbx','Diffuse','nor_dx']),('rock_face_02','2k',['fbx','Diffuse','nor_dx']),('rock_07','1k',['fbx','Diffuse','nor_dx']),
              ('rock_boulder_dry','2k',['Diffuse','nor_dx']),('grass_ground','1k',['Diffuse','nor_dx']),('leafy_grass','1k',['Diffuse','nor_dx']),('forest_floor','1k',['Diffuse','nor_dx']),
              ('grass_medium_01','1k',['Diffuse','Alpha','dry_diff']),('shrub_01','1k',['Diffuse','Alpha'])]
    records=[]
    if '--only' in sys.argv:
        selected=set(sys.argv[sys.argv.index('--only')+1].split(','));requests=[r for r in requests if r[0] in selected]
        records=[r for r in json.loads((HERE/'fidelity-candidates/library-sources.json').read_text()) if r['asset'] not in selected]
    for asset,size,channels in requests:
        meta=json.loads(get('https://api.polyhaven.com/files/'+asset))
        for channel in channels:
            ext='fbx' if channel=='fbx' else 'png';info=meta[channel][size].get(ext)
            if not info:ext='jpg';info=meta[channel][size][ext]
            dst=OUT/f'{asset}_{channel}_{size}.{ext}'
            if not dst.exists():dst.write_bytes(get(info['url']))
            data=dst.read_bytes();assert hashlib.md5(data).hexdigest()==info['md5']
            records.append({'asset':asset,'channel':channel,'resolution':size,'source_file':str(dst.relative_to(HERE)),
                            'source_url':info['url'],'source_sha256':hashlib.sha256(data).hexdigest(),
                            'origin':'Poly Haven / '+catalogs[asset]['name'],'authors':catalogs[asset].get('authors',{}),
                            'asset_url':'https://polyhaven.com/a/'+asset,'license':'CC0 1.0','license_url':'https://polyhaven.com/license'})
            print(dst.name,flush=True)
    (HERE/'fidelity-candidates/library-sources.json').write_text(json.dumps(records,indent=2)+'\n')
if __name__=='__main__':main()
