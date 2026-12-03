"""Acquire the documented ambientCG CC0 dense-turf material, retaining inputs."""
from pathlib import Path
import urllib.request,json,zipfile,io,hashlib
HERE=Path(__file__).resolve().parent;FID=HERE/'fidelity-candidates';OUT=FID/'library'
def get(url):return urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'TheWindsOfMurim-ArtSourcing/0.1'}),timeout=90).read()
if __name__=='__main__':
    license_url='https://docs.ambientcg.com/license/'
    policy=get(license_url).decode();assert 'CC0' in policy and 'raw files' in policy
    asset=json.loads(get('https://ambientcg.com/api/v2/full_json?id=Grass004&include=downloadData'))['foundAssets'][0]
    choice=next(d for d in asset['downloadFolders']['default']['downloadFiletypeCategories']['zip']['downloads'] if d['attribute']=='1K-PNG')
    data=get(choice['downloadLink']);assert len(data)==choice['size'];z=zipfile.ZipFile(io.BytesIO(data));records=[]
    for channel in ['Color','NormalDX']:
        name=next(n for n in z.namelist() if n.endswith('_'+channel+'.png'));p=OUT/Path(name).name;p.write_bytes(z.read(name))
        records.append({'asset':'Grass004','source_file':str(p.relative_to(HERE)),'source_url':choice['downloadLink'],
                        'source_sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'archive_sha256':hashlib.sha256(data).hexdigest(),
                        'archive_member':name,'origin':'ambientCG / Grass 004','asset_url':asset['shortLink'],'license':'CC0 1.0','license_url':license_url})
        print(p.name)
    (FID/'dense-turf-sources.json').write_text(json.dumps(records,indent=2)+'\n')
