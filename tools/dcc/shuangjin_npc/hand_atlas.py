"""Fit the replacement hand UVs into free space in each resident's existing atlas."""
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from figure import step


EDGE = 2048
GUTTER = 7
ROOT = Path(__file__).resolve().parents[3]
WORK = ROOT / 'Saved' / 'ShuangjinNPC'
TEXTURES = ROOT / 'Staging' / 'Characters' / 'Shuangjin' / 'Textures'

# Work and exposure, in roster order by district. The second number controls
# variation in pigmentation independently of the dry ridges of a working hand.
WEAR = (
    (.91,.42), (.94,.77), (1.,.81), (.42,.16),
    (.37,.27), (.93,.58), (.56,.19), (.75,.52),
    (.42,.41), (.14,.10), (.51,.21), (.23,.25),
    (.24,.11), (.82,.96), (.72,.61), (.84,.41),
    (.92,.95), (.78,.73), (1.,1.), (.94,.46),
    (.52,.22), (.33,.44), (.89,.60), (.75,.54),
)


def allocate(uv):
    # Conservative coverage in 4x4-texel cells. The source UVs, including
    # every triangle being replaced, stay clear of the new islands.
    size = EDGE // 4
    image = Image.new('L', (size, size))
    draw = ImageDraw.Draw(image)
    for tri in (uv.reshape(-1, 6) * size).astype('i').tolist():
        draw.polygon(tri, fill=1)
    grid = np.pad(np.asarray(image), 1, constant_values=1)
    islands = {}
    for part, (w, h) in enumerate(((184, 55), (64, 61), (72, 90), (74, 92), (70, 84), (62, 76))):
        for sign in (1, -1):
            sat = np.pad(np.cumsum(np.cumsum(grid, axis=0, dtype='i'), axis=1), ((1, 0), (1, 0)))
            best = None
            for factor in (1., .94, .86, .8, .725, .675, .60, .55, .50, .45, .40):
                width, height = (int(np.ceil((x * factor + 2 * GUTTER) / 4)) for x in (w, h))
                for swap in (False, True):
                    a, b = (height, width) if swap else (width, height)
                    covered = sat[b:, a:] - sat[b:, :-a] - sat[:-b, a:] + sat[:-b, :-a]
                    empty = np.flatnonzero(covered == 0)
                    if len(empty):
                        y, x = np.unravel_index(empty[0], covered.shape)
                        best = (int(x), int(y), a, b, swap)
                        break
                if best:
                    break
            if not best:
                raise ValueError('No free atlas patch')
            x, y, a, b, swap = best
            grid[y:y+b, x:x+a] = 1
            islands[sign, part] = Patch(4 * (x-1), 4 * (y-1), 4*a, 4*b, swap, part)
    return islands


class Patch:
    def __init__(self, x, y, w, h, swap, part):
        self.x, self.y = x, y
        self.w, self.h = w, h
        self.swap, self.part = swap, part
        self.tone = None
        self.seam = None
        self.wear = (.5,.3)

    def uv(self, uv):
        coords = np.array(uv, dtype='d')
        if self.swap:
            coords = coords[..., ::-1]
        dims = np.array((self.w, self.h)) - 2 * GUTTER
        return ((self.x, self.y) + GUTTER * np.ones(2) + dims * coords) / EDGE


def files(p, directory):
    return {suffix: directory / p.key / f'T_SJ_{p.key}_{suffix}.png'
            for suffix in ('D', 'N', 'ORM', 'MSK')}


# Green taken from the hands of those whose cheeks are warmest.
FLUSH = {5: .022, 6: .040, 10: .018, 12: .016, 13: .026, 18: .022, 19: .036, 20: .016,
         21: .050, 23: .034}
# Lift where dark sleeves or tools had shaded the source.
LIFT = {1: (1.086, 1.109, 1.105), 2: (1.135, 1.12, 1.116), 3: (1.077, 1.078, 1.027),
        4: (1.13, 1.225, 1.222), 5: (1.199, 1.273, 1.292), 6: (.965, .955, .94),
        7: (1.077, 1.017, .948), 8: (1.099, 1.127, 1.137), 9: (1.077, 1.062, 1.032),
        10: (1.161, 1.213, 1.249), 11: (1.091, 1.112, 1.094), 12: (1.081, 1.11, 1.113),
        13: 1.13, 14: 1.1, 17: (1.34, 1.44, 1.47), 20: (1.13, 1.165, 1.15),
        21: (1.161, 1.213, 1.244), 24: (1.2, 1.222, 1.2)}

# Bare forearm above the wrist, in hand lengths, up to a rolled sleeve.
BARE = {1: -1.02, 2: -1.02, 3: -.84, 6: -.86, 7: -1.50, 8: -.90, 20: -1.75}


def balance(figure, data, charts, pixels, tone):
    """Remove fixed dark palm shadows where the two original arms faced down."""
    from finish import raster
    from scipy.ndimage import distance_transform_edt
    v, tri, uv = data['v'], data['tri'], data['uv']
    n = len(pixels)
    tints = []
    for side in (1,-1):
        u, col = charts[side,0].seam
        tints.append(np.median(col[(u>.314)&(u<.686)], axis=0))
    wear, spots = WEAR[figure.p.i-1]
    # Face and hands share one complexion. Work and weather deepen it slightly.
    flush = FLUSH.get(figure.p.i, .006)
    hue = tone * LIFT.get(figure.p.i, 1.) * (1.012-.016*wear, .994-flush-.026*wear, .994-flush*.7-.030*wear)
    def settle(rgb, tone):
        black = step(.869,.387,rgb.mean(axis=-1) / tone.mean())
        delta = rgb - tone
        # Source palms may be near black where they touched equipment.
        # Keep a little value variation, but suppress the blue cast there.
        bias = delta.mean(axis=-1,keepdims=True)
        retain = .34 if figure.p.i in (6,20) else 1.
        return tone + retain*(bias*(.28-.248*black[...,None]) + (delta-bias)*.17)
    for side, sample in zip((1,-1),tints):
        shade = hue + .03 * np.clip(sample-np.mean(tints,axis=0),-22.,22.)
        for k in range(6):
            patch = charts[side,k]
            patch.tone = shade
            patch.wear = wear, spots
            if patch.seam:
                x, c = patch.seam
                patch.seam = (x,settle(c,shade))
        wr,tip = figure.arms[side][-2:]
        u = (v-wr) @ (tip-wr) / np.dot(tip-wr,tip-wr)
        bare = figure.p.i in (1,2,3,5,6,7,8,14,17,19,20,21)
        start = -.417 if bare else .007
        if figure.p.i in (1,2,3,6,7,8,20,21):
            start = min(-.94,BARE.get(figure.p.i,0.)-.06)
        if figure.p.i in (4,11,14,15,16,18,22,23,24):
            start = .081
        if figure.p.i in (14,18,19,23):
            start = -.417
        valid = (u>start-.035) & (u<1.19)
        reach = np.linalg.norm(tip-wr)
        valid &= (np.linalg.norm(v-wr,axis=1) < reach*max(1.23,.15-start))
        # Long bare arms pass the thigh, which keeps its own distance.
        valid &= (u>-.94) | (np.linalg.norm(v-wr-u[:,None]*(tip-wr),axis=1) < reach*(.95 if figure.p.i==20 else .5))
        if figure.p.i in (12,22):
            valid &= v[:,2] > .633
        mask = valid[tri].all(axis=1)
        # Guard all neighbouring charts, excluding the triangles being painted
        # so their subpixel edges can be extended as well.
        used = Image.new('1',(n,n))
        draw = ImageDraw.Draw(used)
        for poly in (uv[~mask] * [n,-n] + [-.5,n-.5]).reshape(-1,6).round().astype('i').tolist():
            draw.polygon(poly,fill=1)
        occupied = np.asarray(used)
        t = u[tri[mask]]
        xy = uv[mask] * [n,-n] + [-.5,n-.5]
        painted = np.zeros((n,n),bool)
        if figure.p.i in BARE:
            # Usual lightness of the painted forearm, to carry its muscles over.
            at = np.clip(xy.mean(axis=1).round().astype(int),0,n-1)
            arm = pixels[at[:,1],at[:,0],:3].astype('d')
            mid = t.mean(axis=1)
            arm = arm[(mid<-.3) & (mid>BARE[figure.p.i]) & (arm[:,0]>arm[:,2]+14.)]
            usual = np.median(arm.mean(axis=1))
        for idx,y,x,w in raster(xy,n):
            along = np.einsum('ij,ij->i',t[idx],w)
            rgb = pixels[y,x,:3].astype('d')
            a = step(start,.166 if start<0 else .255,along)
            # Leave exposed cuffs intact even when their edges are irregular.
            a *= np.maximum(step(.093,.204,along),step(-2,14,rgb[:,0]-rgb[:,2]))
            # Confine the extended forearm transition to warm skin pixels.
            a *= np.maximum(step(-.43,-.29,along),
                            step(14.,34.,rgb[:,0]-rgb[:,2])*step(6.,22.,rgb[:,0]-rgb[:,1]))
            if figure.p.i in (14,18,19,23):
                a *= np.maximum(step(.01,.09,along),step(148.,190.,rgb[:,0]))
            if figure.p.i in BARE:
                # Sky light bleached the bare forearms. Cream and teal sleeves
                # are brighter or bluer, and none comes nearer than this.
                edge = BARE[figure.p.i]
                cloth = step(208.,184.,rgb.mean(axis=1))*step(-16.,2.,rgb[:,0]-rgb[:,2])
                open_ = np.maximum(cloth,step(edge+.05,edge+.17,along))
                a = np.maximum(a,step(edge-.06,edge+.20,along)*open_)
            target = settle(rgb,shade)
            if figure.p.i in BARE:
                # Shade between the muscles stays. Bleached patches do not.
                form = np.clip(rgb.mean(axis=1)/usual,.5,1.08)**.8
                target = target*(1.+step(-.08,-.45,along)*(form-1.))[:,None]
            result = rgb + a[:,None]*(target-rgb)
            pixels[y,x,:3] = np.rint(np.clip(result,0.,255.))
            painted[y,x] = a>.1
        # Extend into the original chart's unused gutters for bilinear filtering.
        # Work in small tiles because a single palm can span the whole sheet.
        pad = 2*n//EDGE
        for top,left in np.unique(np.argwhere(painted)//256,axis=0)*256:
            tile = np.s_[max(0,top-pad):top+256+pad,max(0,left-pad):left+256+pad]
            dist, (yy,xx) = distance_transform_edt(~painted[tile],return_indices=True)
            fill = (dist<=pad) & ~painted[tile] & ~occupied[tile]
            pixels[tile][fill] = pixels[tile][yy[fill],xx[fill]]


def detail(sheet, patch, key, scale, seed):
    """A wrapped skin patch including the nail bed, cuticle, folds and wear."""
    w,h = patch.w*scale,patch.h*scale
    dy,dx = np.mgrid[0:h,0:w] + .5
    s = GUTTER*scale
    u = (dx-s)/(w-2*s)
    v = (h-dy-s)/(h-2*s)
    if patch.swap:
        u,v = v,u
    v = v.clip(0,1)
    u = u % 1.
    rng = np.random.default_rng(seed)
    fleck = rng.normal(size=u.shape)
    wear, spots = patch.wear
    phase = rng.uniform(0.,2*np.pi,5)
    angle = 2*np.pi*u
    # Periodic across the palmar seam, with mottling at two spatial scales.
    marbling = (np.sin(4*angle+9*v+phase[0])*np.sin(3*angle-16*v+phase[1])
                + .56*np.sin(9*angle+25*v+phase[2])*np.cos(5*angle-12*v+phase[3]))
    r = patch.part
    # One texture around the surface. The seam runs along the finger pad.
    upper = .5-.5*np.cos(2*np.pi*u)
    lower = 1.-upper
    creases = np.zeros_like(u)
    nail = np.zeros_like(u)
    edge = nail
    white = nail
    nailbed = nail
    warmth = .153*upper
    relief = np.zeros_like(u)
    stain = np.zeros_like(u)
    dryness = np.zeros_like(u)
    if r:
        thumb = r==1
        lateral = (u-(.25 if thumb else .5)+.5)%1.-.5
        length = (.35 if thumb else .229) * (1.-.11*wear)
        center = .946 - .5*length + .019*np.cos(lateral*18.)
        a = (v-center) / (.485*length)
        b = lateral/(.121 if thumb else .113)
        metric = (np.abs(a)**3.2 + np.abs(b)**2.64)**(1/3.1)
        nail = step(1.045,.908,metric) * step(.988,.964,v)
        edge = np.exp(-((metric-1.046)/.085)**2) * step(.992,.921,v)
        nailbed = nail * np.exp(-((a+.837)/.155)**2)
        white = nail * step(.641,.797,a)
        joints = [.449] if thumb else [.359,.689]
        for j in joints:
            t = v-j+.009*np.cos(angle)-.005*np.sin(3*angle+phase[0])
            t += .003*np.sin(7*angle+phase[1])
            creases += .52*np.exp(-((t-.034)/.010)**2) + np.exp(-(t/.014)**2)
            creases += .69*np.exp(-((t+.026+.006*np.sin(2*angle))/.01)**2)
            joint = np.exp(-(t/.079)**2)
            warmth += .76*joint
            dryness += joint*upper
            relief += .27*joint*upper
        creases *= (.2+.8*np.cos(angle)**2)*(.92+.23*marbling)
        warmth += .793*step(.71,.993,v)
        dryness += .5*lower*step(.64,.86,v)
    else:
        # Four metacarpals fan from the wrist toward the finger webs.
        for offset, head in zip((-.161,-.054,.052,.157),(.67,.70,.63,.55)):
            d = u-.5-offset*(.66+.34*v)
            ridge = np.exp(-(d/.027)**2)
            joint = np.exp(-(d/.045)**2-((v-head)/.18)**2)
            relief += (.52*ridge+.4*joint)*np.sin(np.pi*v)
            creases += (.19-.35*ridge)*np.sin(np.pi*v)*np.exp(-((u-.5)/.22)**4)
            creases += .53*joint*np.exp(-((v-head-.025*np.cos(62*d))/.031)**2)
            warmth += .88*joint
            dryness += joint
        creases += lower**3*(.79*np.exp(-((v-.68+.145*np.cos(angle))/.026)**2)
                             + .62*np.exp(-((v-.35+.15*np.sin(angle))/.022)**2))
        # Scattered small sun spots concentrated on the backs of older hands.
        for _ in range(round(19*spots)):
            du = (u-rng.uniform(.28,.72))/rng.uniform(.005,.014)
            dv = (v-rng.uniform(.12,.87))/rng.uniform(.018,.053)
            stain += rng.uniform(.4,1.)*np.exp(-du*du-dv*dv)
    creases *= .72+.74*wear
    shine = .036*lower + .011*np.cos(5*angle+v*4.)
    if key == 'D':
        rgb = patch.tone*(1.+shine[...,None])
        rgb += warmth[...,None]*np.array([3.5,-4.7,-5.1])
        rgb -= stain[...,None]*np.array([19.,24.,21.])
        grain = (2.+3.6*wear)*marbling + (2.3+1.8*wear)*fleck
        rgb += (grain - creases*17.62 - edge*18. + 3.5*relief)[...,None]
        target = patch.tone*[.975,.90,.88]+np.array([13.,18.,20.])
        striae = 1.4*np.sin(208*lateral+phase[3]) if r else 0.
        target = target + (white*(26.-8.*wear)+nailbed*9.+striae+fleck)[...,None]
        rgb = rgb*(1.-nail[...,None])+target*nail[...,None]
        if patch.seam:
            pu,c = patch.seam
            seam = np.stack([np.interp(u,pu,t,period=1.) for t in c.T],axis=2)
            blend = step(.0,.50,v)**.67
            rgb = rgb*blend[...,None]+seam*(1.-blend[...,None])
        values = rgb
    elif key == 'N':
        relief += -.263*creases-.155*edge+.245*nail
        relief += ((.026+.025*wear)*fleck + .054*marbling)*(1.-nail)
        gy,gx = np.gradient(relief)
        normal = np.stack((-gx*scale,gy*scale,np.ones_like(u)),axis=2)
        normal /= np.linalg.norm(normal,axis=2,keepdims=True)
        values = (normal+1.)*127.5
    elif key == 'ORM':
        shadow = 1.-.047*creases-.147*edge
        if r>1:
            shadow -= .162*(1.-step(.015,.213,v))
        rough = .522 + .087*wear + .046*dryness + .026*creases + .02*fleck
        rough += .026*marbling - .024*lower
        rough += nail*(.318+.057*wear+.037*white-rough)
        values = 255.*np.stack((shadow,rough,np.zeros_like(u)),axis=2)
    else:
        values = 255.*np.stack((1.-nail,np.zeros_like(u),np.zeros_like(u)),axis=2)
    x,y = patch.x*scale,len(sheet)-(patch.y+patch.h)*scale
    sheet[y:y+h,x:x+w] = np.rint(values.clip(0,255)).astype('uint8')


def bake(figure, data, base, charts, diffuse):
    import skin_tone
    dest = files(figure.p,TEXTURES)
    maps = {key: diffuse if key=='D' else np.array(Image.open(path).convert('RGB'))
            for key,path in base.items()}
    i = figure.p.i
    tone = skin_tone.measure(i,figure,data,WORK/'base_maps')
    skin_tone.greying(i,figure,data,diffuse)
    settled, _, _ = skin_tone.settle(i,figure,data,diffuse,tone)
    diffuse[...,:3] = np.rint(settled)
    balance(figure,data,charts,diffuse,skin_tone.decode(tone))
    for key,array in maps.items():
        for (side,part),patch in charts.items():
            detail(array,patch,key,len(array)//EDGE,73*figure.p.i+7*side+part)
        Image.fromarray(array).save(dest[key], compress_level=3)
