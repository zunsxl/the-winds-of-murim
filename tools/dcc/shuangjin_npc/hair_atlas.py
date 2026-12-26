"""Combed hair for the shared resident dye and alpha texture.

Groom.ribbon maps .038 to .962 of each quarter to a card, with roots at v=0.
The fourth quarter is reserved for the existing woven rain-cape fringe.
"""
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from PIL import Image

import surfaces


_NAME = 'T_SJ_Fibres_DA.png'
_WIDTH = 512
_HEIGHT = 2048

# Centre at root, centre at tip, sideways bow, number of fibres, approximate
# tip height. The ribbon already narrows and turns along its rails.
_GUIDES = (
    # Loose wisps along the hairline and the edges of facial hair.
    ((.24,.31,.018,3,.79), (.31,.37,.037,5,.90),
     (.45,.46,-.028,6,.97), (.53,.49,.025,4,.87),
     (.56,.59,.028,6,.94), (.70,.62,-.017,4,.83),
     (.81,.68,-.028,2,.74)),
    # Longer, more closely aligned locks on the crown.
    ((.17,.28,.023,5,.83), (.27,.32,.046,7,.90),
     (.33,.41,.012,8,.94), (.44,.38,.024,6,.81),
     (.48,.45,.056,9,.97), (.56,.56,.028,8,.91),
     (.62,.62,.002,7,.86), (.69,.67,.031,8,.95),
     (.79,.72,.011,5,.84)),
    # Short chin hairs, whiskers and the softer sections of long beards.
    ((.19,.32,.033,4,.84), (.32,.41,.032,6,.92),
     (.39,.36,-.009,7,.79), (.44,.49,.024,9,.96),
     (.54,.56,-.027,7,.88), (.57,.59,.035,7,.94),
     (.72,.64,-.039,6,.87), (.79,.72,.023,4,.78)),
)


def _ease(x):
    a = np.clip(x, 0., 1.)
    return a*a*(3.-2.*a)


def _lane(lane):
    rng = np.random.default_rng(581097+lane)
    uniform = rng.uniform
    alpha = np.zeros((_HEIGHT, _WIDTH), dtype='f')
    colour = np.zeros_like(alpha)
    t = 1. - (np.arange(_HEIGHT)+.5)/_HEIGHT
    tau = 2.*np.pi
    paths = []
    for start, end, bow, count, length in _GUIDES[lane]:
        guide = start+(end-start)*_ease(t) + bow*np.sin(np.pi*t)
        wave = uniform(.011,.024) * (1.6,.82,1.74)[lane]
        guide += wave*np.sin(uniform(0.,tau) + tau*uniform(.93,1.84)*t)
        pitch = uniform(.011,.018)
        dye = uniform(150.,198.)
        sheen = uniform(.27,.64)
        for k in range(count):
            # Sister strands split from the same guide and comb back into
            # it. A few very fine flyaways continue past the shorter tips.
            stray = k == 0 or (k == count-1 and count > 6)
            offset = pitch*(k-.5*(count-1)+uniform(-.24,.24))
            drift = uniform(-.028,.028) * (2. if stray else 1.)
            path = guide + offset*(1.-.68*_ease(t)) + drift*t
            path += uniform(.002,.010)*(2. if stray else 1.) * np.sin(
                uniform(0.,tau) + tau*uniform(1.1,2.3)*t)
            path += uniform(.0009,.0028)*np.sin(uniform(0.,tau)+tau*uniform(3.,5.)*t)
            a = uniform(.03,.19)
            b = min(.983, length+uniform(-.127,.07))
            u = np.clip((t-a)/(b-a),0.,1.)
            diameter = uniform(3.4,4.4) if stray else uniform(4.6,7.8)
            diameter *= (.76,.80,.94)[lane]
            # Vary both opacity and physical width to keep a pointed end
            # with the engine's .32 cutout as well as smooth alpha.
            taper = _ease(u/uniform(.09,.24))*_ease((1.-u)/uniform(.21,.42))
            radius = .5*diameter*taper**.4*(1.05-.22*u)
            strength = uniform(.67,.95)*taper**.35
            glint = np.exp(-((t-sheen-uniform(-.06,.06))/uniform(.06,.16))**2)
            tone = dye+uniform(-50.,47.)+uniform(9.,27.)*glint
            tone += (-11.,9.,-2.)[lane]
            tone += 6.*np.sin(t*tau*uniform(1.,2.)+uniform(0.,tau))
            paths.append((path*_WIDTH, radius, strength, tone))

    rows = np.arange(_HEIGHT)[:,None]
    rng.shuffle(paths)
    for x, radius, strength, tone in paths:
        # Integrate a narrow horizontal cross-section at each scanline.
        # Blend in premultiplied space so a crossing never punches a hole.
        cols = np.floor(x).astype(int)[:,None] + np.arange(-7,8)
        if cols.min() < 0 or cols.max() >= _WIDTH:
            raise ValueError(f'Guide leaves hair lane {lane}')
        distance = cols+.5-x[:,None]
        # This soft edge keeps narrow flyaways connected after the first
        # mip reduction while retaining single-hair gaps at the cutout.
        cover = (_ease((distance + radius[:,None] + 2.6)/5.2) -
                 _ease((distance - radius[:,None] + 2.6)/5.2))
        cover *= strength[:,None]
        cover *= _ease((np.minimum(cols,_WIDTH-1-cols)-25.)/18.)
        value = tone[:,None] + 11.*np.exp(-((distance+.65)/1.4)**2)
        alpha[rows,cols] += (1.-alpha[rows,cols])*cover
        colour[rows,cols] = colour[rows,cols]*(1.-cover) + value*cover

    # Straight RGB, with neutral dye under fully transparent pixels to
    # avoid black seams in independently filtered colour and alpha mips.
    light = np.divide(colour,alpha,out=np.full_like(alpha,181.),where=alpha>0.)
    # Keep the mean opacity close to the old material on layered cards.
    rgba = np.stack((light,light,light,238.*alpha),axis=2)
    return Image.fromarray(np.rint(rgba.clip(0.,255.)).astype('uint8'))


def atlas(scratch=None):
    """Build the 2K RGBA image, preserving the old fourth lane in isolation."""
    with TemporaryDirectory(dir=scratch) as temp:
        surfaces.strands(Path(temp))
        with Image.open(Path(temp)/_NAME) as original:
            rain = original.crop((768,0,1024,1024))
    image = Image.new('RGBA', (_WIDTH*4,_HEIGHT))
    for lane in range(3):
        image.paste(_lane(lane), (lane*_WIDTH,0))
    rain = Image.merge('RGBA', [band.resize((_WIDTH,_HEIGHT), Image.Resampling.BILINEAR)
                                for band in rain.split()])
    image.paste(rain, (3*_WIDTH,0))
    return image


def strands(folder=surfaces.TEXTURES):
    folder = Path(folder)
    folder.mkdir(parents=True,exist_ok=True)
    atlas(folder).save(folder/_NAME)
