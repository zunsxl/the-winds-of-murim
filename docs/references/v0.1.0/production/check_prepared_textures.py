"""Source semantics and inspection sheets for prepared botanical materials."""
from pathlib import Path
import json,hashlib
import numpy as np
from PIL import Image,ImageDraw
HERE=Path(__file__).resolve().parent;FID=HERE/'fidelity-candidates';TEX=FID/'prepared';OUT=FID/'prepared-previews';OUT.mkdir(exist_ok=True)
rows=json.loads((FID/'prepared-textures.json').read_text());checks=[]
assert len(rows)==47 and len({r['path'] for r in rows})==47
for row in rows:
    p=HERE/row['path'];im=Image.open(p);im.load();a=np.asarray(im)
    assert hashlib.sha256(p.read_bytes()).hexdigest()==row['sha256'],p
    side=2048 if p.parent.name in ['Trees','Rock'] and 'Boulder' not in p.name else 1024
    assert im.size==(side,side),(p,im.size)
    expected='RGBA' if p.parent.name in ['Trees','Undergrowth'] and '_N.' not in p.name else 'RGB'
    assert im.mode==expected,(p,im.mode)
    if '_N.' in p.name:
        n=a.astype(float)/127.5-1;err=np.abs(np.linalg.norm(n,axis=2)-1)
        assert np.quantile(err,.99)<.018,(p,float(np.quantile(err,.99)))
    check={'file':str(p.relative_to(HERE)),'mode':im.mode,'size':im.size,'sha256':row['sha256']}
    if im.mode=='RGBA':
        alpha=im.getchannel('A');check['alpha_coverage_by_mip']={}
        if p.parent.name=='Trees':alpha=alpha.crop((1024,0,2048,2048))
        for level in range(6):
            mip=alpha.resize((max(1,alpha.width>>level),max(1,alpha.height>>level)),Image.Resampling.BOX)
            check['alpha_coverage_by_mip'][str(level)]=float((np.asarray(mip)>=128).mean())
        assert not np.any(np.asarray(alpha)[:,0]),p
        assert not np.any(np.asarray(alpha)[:,-1]),p
    checks.append(check)
for kind in ['Gold','Red','Blossom']:
    arrays={s:np.asarray(Image.open(TEX/'Trees'/f'T_Tree{kind}_{s}_D.png')) for s in ['Spring','Summer','Autumn','Winter']}
    for s,a in arrays.items():assert np.array_equal(a[:,:1024],arrays['Summer'][:,:1024]),(kind,s,'bark changed')
    assert not arrays['Winter'][:,1024:,3].any()
    assert np.array_equal(arrays['Autumn'][:,1024:,3],arrays['Summer'][:,1024:,3])
    if kind!='Blossom':assert np.array_equal(arrays['Spring'][:,1024:,3],arrays['Summer'][:,1024:,3])
    else:assert np.all(arrays['Spring'][:,1024:,3]>=arrays['Summer'][:,1024:,3])
for p in (TEX/'Ground').glob('*.png'):
    a=np.asarray(Image.open(p));assert np.array_equal(a[0],a[-1]) and np.array_equal(a[:,0],a[:,-1]),p
def sheet(paths,path,cols,width,height):
    out=Image.new('RGB',(cols*width,((len(paths)+cols-1)//cols)*height),(42,51,58));d=ImageDraw.Draw(out)
    for i,p in enumerate(paths):
        x=i%cols*width;y=i//cols*height;im=Image.open(p).convert('RGBA');im.thumbnail((width-12,height-30),Image.Resampling.LANCZOS)
        d.text((x+4,y+5),p.stem.replace('T_',''),fill='white');out.paste(im,(x+(width-im.width)//2,y+28),im)
    out.save(path)
sheet([TEX/'Trees'/f'T_Tree{k}_{s}_D.png' for k in ['Gold','Red','Blossom'] for s in ['Spring','Summer','Autumn','Winter']]+[TEX/'Trees/T_TreePine_D.png'],OUT/'tree-atlases.png',4,330,350)
sheet([TEX/'Undergrowth'/f'T_{k}_{s}_D.png' for k in ['TallGrass','Shrub','Wildflower','Reed'] for s in ['Spring','Summer','Autumn','Winter'] if (TEX/'Undergrowth'/f'T_{k}_{s}_D.png').exists()],OUT/'undergrowth-atlases.png',4,300,330)
sheet(sorted((TEX/'Ground').glob('*_D.png')),OUT/'ground-seasons.png',4,300,330)
# Contrasting backgrounds and downsampling expose fringe and coverage loss.
out=Image.new('RGB',(1440,720));d=ImageDraw.Draw(out)
for row,k in enumerate(['Gold','Red','Blossom','Pine']):
    p=TEX/'Trees'/(f'T_Tree{k}_D.png' if k=='Pine' else f'T_Tree{k}_Summer_D.png');im=Image.open(p).crop((1024,0,2048,2048))
    for col,bg in enumerate([(15,18,22),(235,235,225),(95,115,135)]):
        x=col*480;y=row*180;d.rectangle((x,y,x+480,y+180),fill=bg);d.text((x+8,y+5),k+' / 128, 64, 32 px',fill=(190,130,90))
        for j,size in enumerate([128,64,32]):
            thumb=im.resize((size//2,size),Image.Resampling.LANCZOS);out.paste(thumb,(x+30+j*140,y+35),thumb)
out.save(OUT/'alpha-mips.png')
(FID/'prepared-checks.json').write_text(json.dumps({'status':'PASS','scope':'47 prepared source textures only; not visual or runtime acceptance','checks':checks},indent=2)+'\n')
print('47 texture checks passed; inspection sheets written')
