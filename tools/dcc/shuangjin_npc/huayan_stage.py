"""Stage only the maps used by the unarmed Shuangjin traveller. Run with Python."""
from pathlib import Path
import shutil

from PIL import Image
import numpy as np

import huayan_fibres
import huayan_groom
import huayan_pearl_edge
import huayan_nape
import huayan_silk
import huayan_jaw

ROOT = Path(__file__).resolve().parents[3]
SOURCE = ROOT / 'ArtSource/Characters/CHAR_PeachVale_HuaYan/clean'
LOCAL = ROOT / 'Saved/ShuangjinNPC/huayan'
MAPS = ROOT / 'Staging/Characters/Shuangjin/HuaYan/Textures'


def prepare():
    MAPS.mkdir(parents=True,exist_ok=True)
    with np.load(LOCAL/'body.npz') as body:
        target = tuple(body[k] for k in ('v','tri','uv','mat'))
    jaw = huayan_jaw.chart(*target)
    for family,folder in [('Body',LOCAL/'face'),
                          ('Jewelry',SOURCE), ('HairCard',SOURCE)]:
        for tag in ['D','N','ORM']:
            name = f'T_HuaYan_{family}_{tag}.png'
            src = folder/name
            if family=='HairCard' and tag=='D':
                with Image.open(src) as colour, Image.open(SOURCE/'T_HuaYan_HairCard_A.png') as mask:
                    assert colour.mode=='RGBA' and colour.getchannel('A').tobytes()==mask.tobytes()
            if family=='Body':
                with Image.open(src) as source:
                    pixels = huayan_fibres.repair(*target,np.array(source),tag)
                if tag=='D':
                    pixels = huayan_groom.repair(pixels)
                pixels = huayan_pearl_edge.repair(*target,pixels,tag)
                pixels = huayan_nape.repair(*target,pixels,tag)
                if tag=='D':
                    silk = huayan_silk.prepare(*target,pixels)
                pixels = huayan_jaw.blend(jaw, silk(pixels,tag), tag)
                Image.fromarray(pixels).save(MAPS/name,compress_level=4)
            else:
                shutil.copyfile(src,MAPS/name)
    # Store the same scale that we apply in Blender for KHR_materials_specular.
    name = 'T_HuaYan_Body_MSK.png'
    mask = Image.open(LOCAL/'face'/name).convert('RGB')
    eye = np.array(mask.getchannel('G')).astype('f') / 255.
    mask.putalpha(Image.fromarray(np.rint(510*(.24 - .07*eye)).astype('uint8')))
    mask = huayan_jaw.blend(jaw, np.array(mask), 'MSK')
    Image.fromarray(mask).save(MAPS/name,compress_level=4)


if __name__ == '__main__':
    prepare()
