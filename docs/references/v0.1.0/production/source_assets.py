"""Acquire documented CC0 textures and OFL fonts for the approved art contract.

Source images are not retouched. PNG encoding is normalized to the contract's
8-bit RGB format when necessary; no resize, recolour, or semantic edits.
"""
from pathlib import Path
import urllib.request
import hashlib
import json
import io
from PIL import Image
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
ART=ROOT/'ArtSource/v0.1.0'
HEADERS={'User-Agent':'TheWindsOfMurim-ArtSourcing/0.1'}

def get(url):
    with urllib.request.urlopen(urllib.request.Request(url,headers=HEADERS),timeout=90) as r:
        return r.read()

def main():
    licenses=ART/'Licenses';licenses.mkdir(parents=True,exist_ok=True)
    policy=get('https://polyhaven.com/license').decode()
    if 'CC0' not in policy:raise RuntimeError('Poly Haven asset licence could not be verified')
    legal=get('https://creativecommons.org/publicdomain/zero/1.0/legalcode.txt')
    (licenses/'CC0-1.0.txt').write_bytes(legal)
    catalog=json.loads(get('https://api.polyhaven.com/assets?t=textures'))
    records=[]
    # Seasonal ground/vegetation require coherent authored atlases; these dry
    # mineral surfaces use the approved licensed-library sourcing path.
    requests=[('brown_mud_dry','Ground','Earth',1024),
              ('rocky_terrain','Ground','Scree',1024),
              ('gravel','Ground','Gravel',1024),
              ('rock_boulder_dry','Rock','CliffFace',2048),
              ('rock_boulder_dry','Rock','Outcrop',2048),
              ('rock_boulder_dry','Rock','Boulder',1024)]
    for asset,folder,stem,size in requests:
        if asset not in catalog:raise RuntimeError(f'Unknown library asset {asset}')
        metadata=json.loads(get('https://api.polyhaven.com/files/'+asset))
        for channel,suffix in [('Diffuse','D'),('nor_dx','N')]:
            info=metadata[channel][f'{size//1024}k']['png']
            data=get(info['url'])
            im=Image.open(io.BytesIO(data))
            if im.size!=(size,size):raise RuntimeError(f'Wrong dimensions: {asset}')
            dst=ART/folder/f'T_{stem}_{suffix}.png';dst.parent.mkdir(parents=True,exist_ok=True)
            # Colour-space interpretation remains an import setting, not a bake.
            im.convert('RGB').save(dst)
            records.append({'path':str(dst.relative_to(ROOT)),
                            'origin':f'Poly Haven / {catalog[asset]["name"]}',
                            'authors':catalog[asset].get('authors',{}),
                            'asset_url':'https://polyhaven.com/a/'+asset,
                            'download_url':info['url'],'source_sha256':hashlib.sha256(data).hexdigest(),
                            'license':'CC0 1.0','license_url':'https://polyhaven.com/license',
                            'license_file':str((licenses/'CC0-1.0.txt').relative_to(ROOT)),
                            'processing':'8-bit RGB PNG encoding; image dimensions and appearance retained',
                            'sha256':hashlib.sha256(dst.read_bytes()).hexdigest()})
            print(dst.name,flush=True)
    fonturl='https://raw.githubusercontent.com/google/fonts/main/ofl/ebgaramond/EBGaramond%5Bwght%5D.ttf'
    oflurl='https://raw.githubusercontent.com/google/fonts/main/ofl/ebgaramond/OFL.txt'
    fontdata=get(fonturl);ofl=get(oflurl)
    fontdir=ART/'UI/Fonts';fontdir.mkdir(parents=True,exist_ok=True)
    for name,weight in [('Regular',400),('Bold',700)]:
        font=instantiateVariableFont(TTFont(io.BytesIO(fontdata)),{'wght':weight},inplace=False)
        font['OS/2'].usWeightClass=weight
        font['OS/2'].fsSelection=(font['OS/2'].fsSelection&~(1|32|64))|(32 if weight==700 else 64)
        font['head'].macStyle=1 if weight==700 else 0
        for nid,val in [(1,'EB Garamond'),(2,name),(4,'EB Garamond '+name),(6,'EBGaramond-'+name),(16,'EB Garamond'),(17,name)]:
            for platform,encoding,language in [(3,1,0x409),(1,0,0)]:
                font['name'].setName(val,nid,platform,encoding,language)
        dst=fontdir/f'EBGaramond-{name}.ttf';font.save(dst)
        license_file=dst.with_name(dst.stem+'-LICENSE.txt');license_file.write_bytes(ofl)
        assert 'fvar' not in font
        assert set(range(32,127))|{183} <= set(font.getBestCmap())
        records.append({'path':str(dst.relative_to(ROOT)),'origin':'EB Garamond / EB Garamond Project Authors',
                        'download_url':fonturl,'source_sha256':hashlib.sha256(fontdata).hexdigest(),
                        'license':'SIL Open Font License 1.1','license_url':oflurl,
                        'license_file':str(license_file.relative_to(ROOT)),
                        'processing':f'Static instance of wght={weight}; static naming and style metadata set; glyph design unchanged',
                        'sha256':hashlib.sha256(dst.read_bytes()).hexdigest()})
        print(dst.name,flush=True)
    (HERE/'licensed-sources.json').write_text(json.dumps(records,indent=2)+'\n')

if __name__=='__main__':main()
