"""Prepare reviewable art sources. Python image editing authorized in chat.

Raw generated/library inputs are retained. Outputs stay in prepared/ until
reviewed. Diffuse-derived tree normals are restrained approximations, not scans.
"""
from pathlib import Path
import json,hashlib,math,sys
import numpy as np
from scipy import ndimage as ndi
from PIL import Image,ImageDraw

HERE=Path(__file__).resolve().parent;FID=HERE/'fidelity-candidates';LIB=FID/'library';OUT=FID/'prepared'
RECORDS=[];SEASONS=['Spring','Summer','Autumn','Winter']
def rgba(path):return np.asarray(Image.open(path).convert('RGBA')).copy()
def save(folder,name,a,sources,processing):
    p=OUT/folder/name;p.parent.mkdir(parents=True,exist_ok=True)
    temp=p.with_name(p.stem+'.pending.png');Image.fromarray(np.uint8(np.clip(a,0,255))).save(temp);temp.replace(p)
    RECORDS.append({'path':str(p.relative_to(HERE)),'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),
        'sources':[{'path':str(s.relative_to(HERE)),'sha256':hashlib.sha256(s.read_bytes()).hexdigest()} for s in sources],
        'processing':processing,'status':'Prepared candidate; visual review required'})
def cleaned(a,low=.32,high=.66):
    a=a.copy();alpha=a[...,3]/255.
    t=np.clip((alpha-low)/(high-low),0,1);a[...,3]=np.rint(t*t*(3-2*t)*255)
    labels,count=ndi.label(a[...,3]>64);sizes=np.bincount(labels.ravel());keep=sizes>=6;keep[0]=False
    a[...,3]*=keep[labels]
    return a
def bleed(a):
    a=a.copy();opaque=a[...,3]>128
    if opaque.any():
        indices=ndi.distance_transform_edt(~opaque,return_distances=False,return_indices=True)
        rgb=a[...,:3];rgb[~opaque]=rgb[tuple(indices[:,~opaque])]
    return a
def fit(a,w,h,pad=24):
    mask=a[...,3]>32;yy,xx=np.where(mask)
    assert len(xx),'empty cutout'
    im=Image.fromarray(a[min(yy):max(yy)+1,min(xx):max(xx)+1]);scale=min((w-2*pad)/im.width,(h-2*pad)/im.height)
    im=im.resize((round(im.width*scale),round(im.height*scale)),Image.Resampling.LANCZOS)
    out=Image.new('RGBA',(w,h));out.paste(im,((w-im.width)//2,h-pad-im.height))
    return bleed(np.asarray(out))
def periodic(a,band=32):
    a=a.astype(float).copy()
    for axis in [0,1]:
        b=np.moveaxis(a,axis,0)
        for k in range(band):
            weight=(1-k/band)**2*.5;left=b[k].copy();right=b[-1-k].copy()
            b[k]=left*(1-weight)+right*weight;b[-1-k]=right*(1-weight)+left*weight
        b[-1]=b[0]
    return a
def normal(rgb,strength=.45,alpha=None):
    lum=np.dot(rgb.astype(float)/255,[.2126,.7152,.0722]);height=ndi.gaussian_filter(lum,1.2)
    dx=ndi.sobel(height,axis=1,mode='wrap')*strength;dy=ndi.sobel(height,axis=0,mode='wrap')*strength
    v=np.dstack((-dx,dy,np.ones_like(dx)));v/=np.linalg.norm(v,axis=2,keepdims=True)
    a=(v*.5+.5)*255
    if alpha is not None:a[alpha<128]=[128,128,255]
    return a
def season(a,season,family='leaf',kind='Gold'):
    b=a.astype(float).copy();rgb=b[...,:3]/255;value=np.max(rgb,axis=2)
    green=np.clip((rgb[...,1]-rgb[...,0]+.035)*8,0,1)*np.clip((rgb[...,1]-rgb[...,2])*7,0,1)
    if family=='ground':green=np.maximum(green,.30)
    if season=='Spring':
        target=np.dstack((value*.74,value*1.04,value*.42));amount=green*.33
    elif season=='Autumn':
        ratios=(1.12,.35,.16) if kind=='Red' else (1.15,.78,.22)
        target=value[...,None]*ratios;amount=green*.92
    elif season=='Winter':
        target=value[...,None]*[.86,.76,.56];amount=np.maximum(green,.65)*.85
    else:return a.copy()
    b[...,:3]=np.clip(rgb*(1-amount[...,None])+target*amount[...,None],0,1)*255
    return np.uint8(b)
def tree_sources():
    for kind in ['Gold','Red','Blossom','Pine']:
        source=FID/f'{kind.lower()}-summer-atlas-generated.png';raw=rgba(source);mid=raw.shape[1]//2
        bark=np.asarray(Image.fromarray(raw[:,:mid,:3]).resize((1024,2048),Image.Resampling.LANCZOS))
        bark=np.uint8(periodic(bark,48));leaves=fit(cleaned(raw[:,mid:]),1024,2048,40)
        atlas=np.zeros((2048,2048,4),np.uint8);atlas[:,:1024,:3]=bark;atlas[:,:1024,3]=255;atlas[:,1024:]=leaves
        seasons=['Summer'] if kind=='Pine' else SEASONS
        for s in seasons:
            result=atlas.copy();result[:,1024:]=season(leaves,s,kind=kind)
            sources=[source]
            if s=='Winter':result[:,1024:,3]=0
            if kind=='Blossom' and s=='Spring':
                flower_source=FID/'blossom-spring-sprig-generated.png'
                if flower_source.exists():
                    result[:,1024:]=flowered(leaves,flower_source);sources.append(flower_source)
                else:raise FileNotFoundError(flower_source)
            filename=f'T_Tree{kind}_D.png' if kind=='Pine' else f'T_Tree{kind}_{s}_D.png'
            save('Trees',filename,result,sources,'2048 RGBA atlas; bark periodic and opaque; common registered summer sprig, padded alpha cleanup and RGB dilation; seasonal leaf colour only; winter foliage alpha zero; spring blossom overlays retain shared woody branch')
        n=np.zeros((2048,2048,3),np.uint8);n[:,:1024]=normal(bark,.65)
        # Shared foliage normal remains flat: avoids treating diffuse shadows
        # or season-specific blossom positions as permanent surface relief.
        n[:,1024:]=[128,128,255]
        save('Trees',f'T_Tree{kind}_N.png',n,[source],'DirectX normal; restrained diffuse-derived bark relief, neutral shared foliage normal; no claim of measured geometry')
def flowered(leaves,source):
    raw=cleaned(rgba(source));rgb=raw[...,:3].astype(float);mx=rgb.max(2);mn=rgb.min(2)
    mask=(raw[...,3]>160)&(mn>115)&((mx-mn)<100)&(rgb[...,0]>rgb[...,1]*.95)
    mask=ndi.binary_fill_holes(ndi.binary_closing(mask,iterations=2))
    labels,n=ndi.label(mask);sizes=np.bincount(labels.ravel());choices=[]
    for i in np.argsort(sizes[1:])[::-1]+1:
        if sizes[i]<120:continue
        yy,xx=np.where(labels==i);w=max(xx)-min(xx)+1;h=max(yy)-min(yy)+1
        if max(w,h)>raw.shape[0]*.28 or min(w,h)<12:continue
        tile=raw[min(yy):max(yy)+1,min(xx):max(xx)+1].copy();component=ndi.binary_dilation(labels==i,iterations=2)[min(yy):max(yy)+1,min(xx):max(xx)+1]
        tile[...,3]*=component;choices.append(Image.fromarray(tile))
        if len(choices)==12:break
    assert len(choices)>=3,'Need distinct detailed flower cutouts'
    result=Image.fromarray(season(leaves,'Spring'));rng=np.random.default_rng(517)
    yy,xx=np.where(leaves[...,3]>220)
    for i in range(42):
        p=int(rng.integers(len(xx)));flower=choices[i%len(choices)].copy();size=int(rng.integers(55,98));flower.thumbnail((size,size),Image.Resampling.LANCZOS)
        flower=flower.rotate(float(rng.uniform(-180,180)),resample=Image.Resampling.BICUBIC,expand=True)
        result.alpha_composite(flower,(int(np.clip(xx[p]-flower.width//2,40,984-flower.width)),int(np.clip(yy[p]-flower.height//2,40,2008-flower.height))))
    return bleed(np.asarray(result))
def ground():
    for family,asset in [('Turf','leafy_grass'),('ForestFloor','forest_floor')]:
        src=LIB/f'{asset}_Diffuse_1k.png';n=LIB/f'{asset}_nor_dx_1k.png';a=rgba(src)
        if family=='Turf':
            src=LIB/'Grass004_1K-PNG_Color.png';n=LIB/'Grass004_1K-PNG_NormalDX.png'
            # The licensed patch measures 1.4 m. Repeat it three times within
            # the contracted 4 m tile to retain plausible blade scale.
            a=np.asarray(Image.fromarray(np.tile(rgba(src),(3,3,1))).resize((1024,1024),Image.Resampling.LANCZOS))
        # Seasonal colour stays registered to the same photographed relief.
        for s in SEASONS:
            b=season(a,s,'ground');save('Ground',f'T_{family}_{s}_D.png',periodic(b[...,:3],12),[src],'Photographic 1024 RGB seasonal colour; common source coordinates and matched scan relief; narrow periodic edge blend')
        raw_normal=rgba(n)[...,:3]
        if family=='Turf':raw_normal=np.asarray(Image.fromarray(np.tile(raw_normal,(3,3,1))).resize((1024,1024),Image.Resampling.LANCZOS))
        norm=periodic(raw_normal,12);v=norm/127.5-1;v/=np.maximum(.01,np.linalg.norm(v,axis=2,keepdims=True))
        save('Ground',f'T_{family}_N.png',(v*.5+.5)*255,[n],'Matched photographic DirectX normal, RGB8 conversion and normalized periodic borders')
def library_cutout(asset,box):
    src=LIB/f'{asset}_Diffuse_1k.png';alpha=LIB/f'{asset}_Alpha_1k.png'
    a=rgba(src);a[...,3]=np.asarray(Image.open(alpha).convert('L'));a=a[box[1]:box[3],box[0]:box[2]].copy()
    labels,n=ndi.label(a[...,3]>127);sizes=np.bincount(labels.ravel());sizes[0]=0;a[...,3]*=labels==np.argmax(sizes)
    return cleaned(a,.15,.85),[src,alpha]
def shrub_sprig():
    leaf,sources=library_cutout('shrub_01',(445,15,725,365))
    rgb=leaf[...,:3].astype(float);green=(rgb[...,1]>rgb[...,0]*1.025)&(rgb[...,1]>rgb[...,2]*1.15)
    green=ndi.binary_fill_holes(green);leaf[...,3]*=green;leaf=Image.fromarray(leaf)
    im=Image.new('RGBA',(1024,1024));d=ImageDraw.Draw(im)
    d.line([(505,975),(520,680),(490,400),(510,90)],fill=(83,76,43,255),width=9)
    for i,(x,y,angle) in enumerate([(335,750,42),(690,650,-43),(350,480,48),(680,390,-40),(510,225,8)]):
        stamp=leaf.copy();stamp.thumbnail((250,330),Image.Resampling.LANCZOS)
        a=np.asarray(stamp)[...,3];yy,xx=np.where(a>128);root_y=max(yy);root_x=float(np.mean(xx[yy>root_y-5]))
        dx=root_x-stamp.width/2;dy=root_y-stamp.height/2;t=math.radians(angle)
        stamp=stamp.rotate(angle,Image.Resampling.BICUBIC,expand=True)
        rx=math.cos(t)*dx+math.sin(t)*dy+stamp.width/2;ry=-math.sin(t)*dx+math.cos(t)*dy+stamp.height/2
        d.line([(510,y+100),(x,y)],fill=(84,81,46,255),width=6);im.alpha_composite(stamp,(round(x-rx),round(y-ry)))
    return fit(np.asarray(im),1024,1024,30),sources
def undergrowth():
    grass,gs=library_cutout('grass_medium_01',(195,772,510,918));grass=fit(grass,1024,1024,32)
    shrub,ss=shrub_sprig()
    entries=[('TallGrass',grass,gs),('Shrub',shrub,ss)]
    for kind,file in [('Wildflower','wildflower-clump-generated.png'),('Reed','reed-clump-generated.png')]:
        src=FID/file;raw=cleaned(rgba(src))
        if kind=='Wildflower':raw[int(raw.shape[0]*.84):,:,3]=0 # remove photographed roots below the stem base
        entries.append((kind,fit(raw,1024,1024,32),[src]))
    for kind,a,sources in entries:
        for s in SEASONS if kind!='Wildflower' else ['Spring','Summer']:
            b=season(a,s,kind='Gold')
            save('Undergrowth',f'T_{kind}_{s}_D.png',bleed(b),sources,'1024 RGBA isolated botanical card; registered seasonal colour, alpha cleanup, transparent margin and RGB edge dilation; source atlas islands extracted before card composition')
def rock_textures():
    for kind,asset,size in [('CliffFace','boulder_01','2k'),('Outcrop','rock_09','2k'),('Boulder','rock_07','1k')]:
        for channel,suffix in [('Diffuse','D'),('nor_dx','N')]:
            src=LIB/f'{asset}_{channel}_{size}.png';a=rgba(src)[...,:3];sources=[src]
            process='Scan texture RGB8 normalization, unchanged UV layout and dimensions; DirectX convention retained'
            if suffix=='N':
                v=a.astype(float)/127.5-1;v[v[...,2]<=0]=[0,0,1];v/=np.maximum(.01,np.linalg.norm(v,axis=2,keepdims=True));a=np.rint((v*.5+.5)*255)
                process+='; normal vectors renormalized after resampling, unused nonpositive-Z padding made neutral'
            save('Rock',f'T_{kind}_{suffix}.png',a,sources,process)
if __name__=='__main__':
    groups={'Trees':tree_sources,'Ground':ground,'Undergrowth':undergrowth,'Rock':rock_textures}
    selected=sys.argv[sys.argv.index('--only')+1] if '--only' in sys.argv else None
    if selected:
        RECORDS.extend(r for r in json.loads((FID/'prepared-textures.json').read_text()) if Path(r['path']).parent.name!=selected)
        groups[selected]()
    else:
        for run in groups.values():run()
    (FID/'prepared-textures.json').write_text(json.dumps(RECORDS,indent=2)+'\n')
    print(f'{len(RECORDS)} prepared texture candidates')
