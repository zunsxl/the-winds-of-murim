"""Stage only the maps used by the unarmed Shuangjin traveller. Run with Python."""
from concurrent.futures import ThreadPoolExecutor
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
import huayan_heal

ROOT = Path(__file__).resolve().parents[3]
SOURCE = ROOT / 'ArtSource/Characters/CHAR_PeachVale_HuaYan/clean'
LOCAL = ROOT / 'Saved/ShuangjinNPC/huayan'
MAPS = ROOT / 'Staging/Characters/Shuangjin/HuaYan/Textures'


def prepare():
    MAPS.mkdir(parents=True,exist_ok=True)
    with np.load(LOCAL/'body.npz') as body:
        target = tuple(body[k] for k in ('v','tri','uv','mat'))
    jaw = huayan_jaw.chart(*target)
    body = {}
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
                body[tag] = huayan_jaw.blend(jaw, silk(pixels,tag), tag)
            else:
                shutil.copyfile(src,MAPS/name)
    # Store the same scale that we apply in Blender for KHR_materials_specular.
    name = 'T_HuaYan_Body_MSK.png'
    mask = Image.open(LOCAL/'face'/name).convert('RGB')
    eye = np.array(mask.getchannel('G')).astype('f') / 255.
    mask.putalpha(Image.fromarray(np.rint(510*(.24 + .26*eye)).astype('uint8')))
    body['MSK'] = huayan_jaw.blend(jaw, np.array(mask), 'MSK')
    source = {}
    for tag in ('D','ORM','MSK'):
        with Image.open(SOURCE/f'T_HuaYan_Body_{tag}.png') as sheet:
            source[tag] = np.array(sheet.convert('RGB'))
    huayan_heal.repair(*target,body,source)

    def save(tag):
        Image.fromarray(body[tag]).save(MAPS/f'T_HuaYan_Body_{tag}.png',compress_level=4)
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(save,body))


if __name__ == '__main__':
    prepare()
