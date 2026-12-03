"""Original texture art for coherent seasonal atlases and computed-look inputs.

No external images are read or retouched by this script. Licensed mineral
textures are acquired separately by source_assets.py and left untouched here.
"""
from pathlib import Path
import math
import numpy as np
from scipy import ndimage
from PIL import Image, ImageDraw, ImageFilter

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
ART=ROOT/'ArtSource/v0.1.0'
SEASONS=['Spring','Summer','Autumn','Winter']

def noise(n,seed=1):
    rng=np.random.default_rng(seed)
    field=np.zeros((n,n),np.float32)
    for spacing,weight in [(128,1),(64,.6),(32,.35),(16,.2),(8,.1),(2,.04)]:
        coarse=rng.random((max(2,n//spacing),)*2,dtype=np.float32)
        yy,xx=np.mgrid[:n,:n].astype(np.float32)/spacing
        field+=ndimage.map_coordinates(coarse,[yy,xx],order=3,mode='grid-wrap')*weight
    return (field-field.mean())/max(.01,field.std())

def seamless(a,lr_only=False):
    a=a.copy();a[:,-1]=a[:,0]
    if not lr_only:a[-1]=a[0]
    return a

def save(folder,name,a,tile=False,lr=False):
    p=ART/folder/name;p.parent.mkdir(parents=True,exist_ok=True)
    if isinstance(a,Image.Image):a=np.asarray(a)
    a=np.clip(a,0,255).astype(np.uint8)
    if tile or lr:a=seamless(a,lr)
    Image.fromarray(a).save(p)
    print(name,flush=True)

def normals(height,strength=1.0):
    dx=(np.roll(height,-1,1)-np.roll(height,1,1))*.5*strength
    dy=(np.roll(height,-1,0)-np.roll(height,1,0))*.5*strength
    v=np.dstack((-dx,dy,np.ones_like(height)))
    v/=np.linalg.norm(v,axis=2,keepdims=True)
    return np.rint((v*.5+.5)*255)

def leaf(draw,centre,length,angle,color,kind='oval',width=None):
    cx,cy=centre;w=width or length*.38
    points=[]
    for t in np.linspace(0,2*np.pi,28,endpoint=False):
        r=1 if kind=='oval' else 1+.26*np.cos(5*t)
        # Pointed tip, irregular serration and restrained surface variation.
        edge=1+.035*np.sin(t*27+length)
        px=np.cos(t)*abs(np.cos(t))**.4*w*r*edge;py=np.sin(t)*length*.5*r
        points.append((cx+px*np.cos(angle)-py*np.sin(angle),cy+px*np.sin(angle)+py*np.cos(angle)))
    x0=math.floor(min(p[0] for p in points))-1;y0=math.floor(min(p[1] for p in points))-1
    x1=math.ceil(max(p[0] for p in points))+2;y1=math.ceil(max(p[1] for p in points))+2
    mask=Image.new('L',(x1-x0,y1-y0));ImageDraw.Draw(mask).polygon([(x-x0,y-y0) for x,y in points],fill=255)
    yy,xx=np.mgrid[y0:y1,x0:x1];lx=(xx-cx)*np.cos(angle)+(yy-cy)*np.sin(angle)
    ly=-(xx-cx)*np.sin(angle)+(yy-cy)*np.cos(angle)
    rng=np.random.default_rng(int(length*113+abs(angle)*89)%65536)
    shade=.88+.19*np.cos(lx/w*1.9)+.07*lx/w+.045*rng.normal(size=lx.shape)
    shade-=.06*np.sin(ly/max(2,length/15)+abs(lx)*.11)**8
    rgb=np.clip(np.array(color[:3])*shade[...,None],0,255).astype(np.uint8)
    stamp=Image.fromarray(rgb);draw._image.paste(stamp,(x0,y0),mask)
    # Paste into RGB/RGBA leaves an opaque leaf interior while preserving the
    # transparent atlas around the shape; veins are drawn into the same image.
    vein=tuple(max(0,int(c*.72)) for c in color[:3])+((color[3],) if len(color)==4 else ())
    v=np.array([-np.sin(angle),np.cos(angle)])*length*.44
    draw.line([(cx-v[0],cy-v[1]),(cx+v[0],cy+v[1])],fill=vein,width=max(1,int(length/55)))
    for f in [-.5,-.15,.2,.5]:
        q=np.array([cx,cy])+v*f
        for sign in [-1,1]:
            e=q+np.array([np.cos(angle),np.sin(angle)])*w*.7*sign-v*.23
            draw.line([tuple(q),tuple(e)],fill=vein,width=1)

def seasonal_ground():
    n=1024;grain=noise(n,21)
    turf_base={'Spring':(79,94,44),'Summer':(58,75,36),'Autumn':(92,84,46),'Winter':(103,98,76)}
    soil_base={'Spring':(69,58,39),'Summer':(61,50,33),'Autumn':(82,57,33),'Winter':(66,59,47)}
    for family,bases in [('Turf',turf_base),('ForestFloor',soil_base)]:
        relief=np.clip(grain*.18+.5,0,1)
        for season in SEASONS:
            rgb=np.clip(np.array(bases[season])+grain[...,None]*8,0,255).astype(np.uint8)
            im=Image.fromarray(rgb);d=ImageDraw.Draw(im)
            rng=np.random.default_rng(133 if family=='Turf' else 144)
            count=13000 if family=='Turf' else 1300
            for k in range(count):
                x,y=rng.uniform(0,n,2);angle=rng.uniform(0,2*np.pi)
                if family=='Turf':
                    size=rng.uniform(3,18);shade=rng.uniform(.65,1.55)
                    col=tuple(int(np.clip(c*shade,0,255)) for c in bases[season])
                    dx,dy=np.cos(angle)*size,np.sin(angle)*size
                    for ox in [-n,0,n]:
                        for oy in [-n,0,n]:
                            if -20<x+ox<n+20 and -20<y+oy<n+20:
                                d.line([(x+ox,y+oy),(x+ox+dx,y+oy+dy)],fill=col,width=1)
                else:
                    size=rng.uniform(8,34)
                    palettes={'Spring':[(103,91,48),(79,70,39),(125,102,62)],'Summer':[(84,73,39),(108,89,52),(58,66,35)],'Autumn':[(157,101,43),(117,66,33),(173,127,53)],'Winter':[(89,75,52),(110,98,72),(74,66,49)]}
                    col=palettes[season][k%3]
                    for ox in [-n,0,n]:
                        for oy in [-n,0,n]:
                            if -35<x+ox<n+35 and -35<y+oy<n+35:leaf(d,(x+ox,y+oy),size,angle,col,'lobed' if k%4==0 else 'oval')
            save('Ground',f'T_{family}_{season}_D.png',im,tile=True)
        # Shared normal field retains the same ground microrelief through blends.
        fine=np.random.default_rng(55).normal(0,.035,(n,n))
        save('Ground',f'T_{family}_N.png',normals(relief+fine,2.2),tile=True)
    snow=noise(n,318);micro=np.random.default_rng(319).normal(0,1,(n,n))
    clean=np.clip(np.array((224,230,233))+snow[...,None]*3+micro[...,None]*1.1,0,255)
    save('Ground','T_Snow_D.png',clean,tile=True)
    save('Ground','T_Snow_N.png',normals(snow*.03+micro*.022,1.3),tile=True)

def branch_atlas(kind,season):
    n=2048;half=n//2
    b=noise(n,58)
    yy,xx=np.mgrid[:n,:half]
    bark=.50+.14*np.sin(xx*.085+np.sin(yy*.008)*3)+.10*np.sin(xx*.24+yy*.003)+b[:,:half]*.075
    base={'Gold':(100,90,68),'Red':(86,79,68),'Blossom':(87,61,48),'Pine':(105,76,51)}[kind]
    a=np.zeros((n,n,4),np.uint8)
    a[:,:half,:3]=np.clip(np.array(base)+(b[:,:half,None]*10)+(bark[...,None]-.5)*85,0,255)
    a[:,:half,3]=255
    # Sprig geometry matches the leaf cards; bark remains opaque in winter.
    im=Image.fromarray(a);d=ImageDraw.Draw(im)
    rng=np.random.default_rng({'Gold':40,'Red':41,'Blossom':42,'Pine':43}[kind])
    if season!='Winter' or kind=='Pine':
        stem=(half+half*.5,n*.93)
        tip=(half+half*.48,n*.08)
        d.line([stem,tip],fill=(*base,255),width=9)
        palettes={'Spring':(102,133,55),'Summer':(62,99,39),'Autumn':(188,137,44),'Winter':(91,100,56)}
        color=palettes[season]
        if kind=='Red' and season=='Autumn':color=(159,58,39)
        if kind=='Pine':color=(58,84,53)
        for i in range(15):
            y=n*(.13+.048*i);side=1 if i%2 else -1
            x=half+half*.5+side*(220+45*np.sin(i))
            d.line([(half+half*.5,y+100),(x,y)],fill=(*base,255),width=5)
            if kind=='Pine':
                for j in range(42):
                    q=j/42;px=(1-q)*(half+half*.5)+q*x;py=y+100*(1-q)
                    for s in [-1,1]:
                        d.line([(px,py),(px+s*48,py-65)],fill=(*tuple(int(c*rng.uniform(.8,1.2)) for c in color),255),width=4)
            else:
                for j in range(3):
                    px=x+rng.uniform(-55,55);py=y+rng.uniform(-55,55)
                    shade=rng.uniform(.85,1.18)
                    col=tuple(int(c*shade) for c in color)+(255,)
                    leaf(d,(px,py),rng.uniform(130,220),side*.65+rng.uniform(-.4,.4),col,'lobed' if kind=='Red' else 'oval')
                    if kind=='Blossom' and season=='Spring':
                        for k in range(5):
                            angle=k*2*np.pi/5
                            ex=px+np.cos(angle)*31;ey=py+np.sin(angle)*31
                            d.ellipse((ex-24,ey-24,ex+24,ey+24),fill=(235,215,210,255))
                        d.ellipse((px-9,py-9,px+9,py+9),fill=(178,136,61,255))
    return im,bark,b

def vegetation():
    for kind in ['Gold','Red','Blossom','Pine']:
        seasons=['Summer'] if kind=='Pine' else SEASONS
        for season in seasons:
            im,bark,b=branch_atlas(kind,season)
            filename=f'T_Tree{kind}_D.png' if kind=='Pine' else f'T_Tree{kind}_{season}_D.png'
            save('Trees',filename,im)
            if season=='Summer':summer_alpha=np.asarray(im)[...,3].astype(np.float32)/255
        relief=np.zeros((2048,2048),np.float32);relief[:,:1024]=bark
        alpha=summer_alpha
        # Normal atlas stays stable across seasons; leaf cards use a subtle camber.
        relief[:,1024:]=ndimage.gaussian_filter(alpha[:,1024:],3)*.08
        save('Trees',f'T_Tree{kind}_N.png',normals(relief,2))
    palette={'Spring':(100,125,57),'Summer':(74,102,43),'Autumn':(144,119,62),'Winter':(124,114,83)}
    for kind in ['TallGrass','Shrub','Wildflower','Reed']:
        for season in (SEASONS[:2] if kind=='Wildflower' else SEASONS):
            im=Image.new('RGBA',(1024,1024));d=ImageDraw.Draw(im)
            rng=np.random.default_rng({'TallGrass':60,'Shrub':61,'Wildflower':62,'Reed':63}[kind])
            base=palette[season]
            if kind in ['TallGrass','Reed']:
                for i in range(28 if kind=='TallGrass' else 10):
                    bx=rng.uniform(120,900);tx=bx+rng.uniform(-150,150);top=rng.uniform(50,450)
                    w=rng.uniform(8,20) if kind=='TallGrass' else rng.uniform(5,10)
                    col=tuple(int(c*rng.uniform(.8,1.2)) for c in base)+(255,)
                    d.polygon([(bx-w,1000),(bx+w,1000),(tx+8,top+120),(tx,top),(tx-10,top+150)],fill=col)
                    d.line([(bx,1000),(tx,top+20)],fill=tuple(min(255,c+25) for c in col[:3])+(255,),width=2)
                    if kind=='Reed':
                        for k in range(8):
                            y=top+30+k*8
                            d.line([(tx,y+50),(tx+(-1 if k%2 else 1)*(20+k*3),y)],fill=(137,112,73,230),width=6)
            else:
                for i in range(24 if kind=='Shrub' else 12):
                    x=rng.uniform(120,900);y=rng.uniform(80,800)
                    d.line([(512,1008),(x,y)],fill=(90,71,44,255),width=7 if kind=='Shrub' else 4)
                    for j in range(5):
                        px=x+rng.uniform(-50,50);py=y+rng.uniform(-50,50)
                        col=tuple(int(c*rng.uniform(.8,1.2)) for c in base)+(255,)
                        leaf(d,(px,py),rng.uniform(50,110),rng.uniform(-2,2),col)
                    if kind=='Wildflower' or (kind=='Shrub' and season=='Spring'):
                        colors=[(226,215,179,255),(175,170,204,255),(211,189,113,255)]
                        for a in np.linspace(0,2*np.pi,6,endpoint=False):
                            px=x+np.cos(a)*18;py=y+np.sin(a)*18
                            d.ellipse((px-13,py-13,px+13,py+13),fill=colors[i%3])
                        d.ellipse((x-6,y-6,x+6,y+6),fill=(160,128,42,255))
            save('Undergrowth',f'T_{kind}_{season}_D.png',im)

def water_and_sky():
    n=1024;y,x=np.mgrid[:n,:n]/(n-1)
    wave=.4*np.sin(2*np.pi*(x*9+y*3))+.2*np.sin(2*np.pi*(x*17-y*7))+.08*np.sin(2*np.pi*(x*31+y*19))
    save('Water','T_Water_N.png',normals(wave,4),tile=True)
    sheet=np.zeros((1024,1024,3),np.uint8)
    rng=np.random.default_rng(99);drops=rng.random((16,3))
    y,x=np.mgrid[:256,:256]/255
    for frame in range(16):
        height=np.zeros((256,256))
        for cx,cy,start in drops:
            age=(frame/16-start)%1
            dx=np.minimum(abs(x-cx),1-abs(x-cx));dy=np.minimum(abs(y-cy),1-abs(y-cy))
            radius=np.hypot(dx,dy)
            height+=np.cos((radius-age*.28)*110)*np.exp(-((radius-age*.28)/.045)**2)*np.sin(np.pi*age)**2
        normal=seamless(np.clip(normals(height,.8),0,255).astype(np.uint8))
        row,col=divmod(frame,4);sheet[row*256:(row+1)*256,col*256:(col+1)*256]=normal
    save('Water','T_WaterRain_N.png',sheet)
    f=noise(1024,80)
    foam=np.clip((.75-abs(f))*.9,0,1)*np.clip((noise(1024,81)+1.4)/2,0,1)
    save('Water','T_WaterFoam_D.png',np.repeat((foam*255)[...,None],3,axis=2),tile=True)
    for kind,base,contrast in [('Fair',.12,.25),('Deck',.75,.12),('Precip',.62,.09)]:
        field=noise(2048,{'Fair':88,'Deck':89,'Precip':90}[kind])
        coverage=np.clip(base+field*contrast,0,1)
        save('Sky',f'T_Cloud_{kind}.png',np.repeat((coverage*255)[...,None],3,axis=2),tile=True)
    n=512;y,x=np.mgrid[:n,:n];r=np.hypot(x-255.5,y-255.5)/238
    lum=184+noise(n,94)*12
    rng=np.random.default_rng(96)
    for i in range(85):
        cx,cy=rng.uniform(40,472,2);rr=rng.uniform(3,30)
        d=np.hypot(x-cx,y-cy)/rr
        lum-=22*np.exp(-(d/.8)**4);lum+=13*np.exp(-((d-1)/.14)**2)
    a=np.clip((1-r)*80,0,1)*255
    moon=np.dstack((lum,lum*.99,lum*.95,a));save('Sky','T_Sky_Moon.png',moon)
    stars=Image.new('RGB',(4096,2048));d=ImageDraw.Draw(stars)
    for i in range(4200):
        px=rng.uniform(0,4096);py=np.arccos(rng.uniform(-1,1))/np.pi*2047
        bright=int(rng.uniform(80,230));size=1 if i%40 else 2
        d.ellipse((px-size*.5,py-size*.5,px+size*.5,py+size*.5),fill=(bright,bright,int(bright*.96)))
    save('Sky','T_Sky_Stars.png',stars,lr=True)
    # Longitudinal palette bands for the surrounding mesh: its UV.v rises outward.
    w,h=4096,1024;yy,xx=np.mgrid[:h,:w];v=yy/(h-1)
    theta=xx/(w-1)*2*np.pi
    detail=np.sin(theta*17+np.sin(yy/29))*.025+np.cos(theta*8-yy/47)*.035
    for season in SEASONS:
        low=np.array({'Spring':(79,108,96),'Summer':(64,95,86),'Autumn':(104,109,88),'Winter':(133,147,146)}[season])
        high=np.array((152,172,178) if season!='Winter' else (207,215,216))
        mix=np.clip(1-v,0,1)[...,None]
        rgb=low*(1-mix)+high*mix+detail[...,None]*70
        save('Ranges',f'T_DistantRanges_{season}_D.png',rgb,lr=True)

def effects():
    y,x=np.mgrid[:256,:64];a=np.exp(-((x-31.5)/3.4)**2)*np.sin(np.pi*y/255)**1.5*190
    save('FX','T_FX_RainStreak.png',np.dstack([np.full_like(a,220)]*3+[a]))
    im=Image.new('RGBA',(128,128));d=ImageDraw.Draw(im)
    for i in range(4):
        cx=32+(i%2)*64;cy=32+(i//2)*64
        for k in range(6):
            ang=k*np.pi/3+i*.13
            ex=cx+np.cos(ang)*(10+i*2);ey=cy+np.sin(ang)*(10+i*2)
            d.line([(cx,cy),(ex,ey)],fill=(235,241,245,220),width=2)
        d.ellipse((cx-3,cy-3,cx+3,cy+3),fill=(245,247,249,255))
    save('FX','T_FX_Snowflake.png',im.filter(ImageFilter.GaussianBlur(.6)))
    im=Image.new('RGBA',(256,256));d=ImageDraw.Draw(im)
    for i,color in enumerate([(185,139,43,255),(210,161,62,255),(153,63,38,255),(179,79,47,255)]):
        leaf(d,(64+(i%2)*128,64+(i//2)*128),82,i*.4,color,'oval' if i<2 else 'lobed')
    save('FX','T_FX_Leaves.png',im)

if __name__=='__main__':
    seasonal_ground();vegetation();water_and_sky();effects()
