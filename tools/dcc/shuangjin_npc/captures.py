"""Package the Unreal district captures only after validating the full set."""
import hashlib
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import SimpleNamespace

from PIL import Image

from roster import PEOPLE

ROOT = Path(__file__).resolve().parents[3]
ART = ROOT / 'ArtSource/Characters/Shuangjin'
SRC = ROOT / 'Saved/ShuangjinNPC/lit'
DST = ART / 'previews/engine'


def digest(path):
    with path.open('rb') as fp:
        return hashlib.file_digest(fp,'sha256').hexdigest()


def validate(record, engine, suffix, base):
    if record['engine'] != engine or len(record['views']) != 18:
        raise ValueError('Incomplete set of Unreal captures')
    seen = set()
    for i,item in enumerate(record['views']):
        district, level = divmod(i,3)
        name = f'D{district+1}_LOD{level}.{suffix}'
        path = base / name
        if (item['image'] != name or item['models'] != 4 or item['level'] != level
            or not 0 <= item['max_hand_error_mm'] <= 1 or not path.is_file()
            or digest(path) != item['sha256'] or item['sha256'] in seen):
            raise ValueError('Invalid Unreal inspection image ' + name)
        seen.add(item['sha256'])
        with Image.open(path) as im:
            if im.size != (2304,1296):
                raise ValueError('Unexpected image size ' + name)
            im.load()

    portraits = record['portraits']
    cast = [*PEOPLE,SimpleNamespace(i=25,stem='SK_HuaYan_Shuangjin')]
    if len(portraits)!=len(cast):
        raise ValueError('Incomplete Unreal portraits')
    for p,item in zip(cast,portraits):
        path = base / f'face_{p.i:02d}.{suffix}'
        if (item['asset'] != p.stem or item['level'] != 0 or item['image'] != path.name
                or item['sha256'] in seen or digest(path) != item['sha256']):
            raise ValueError('Unexpected Unreal portrait for '+p.stem)
        seen.add(item['sha256'])
        with Image.open(path) as im:
            if im.size != (1152,1152):
                raise ValueError('Unexpected portrait size for '+p.stem)
            im.load()


def package(item):
    path = SRC / item['image']
    target = DST / (path.stem + '.webp')
    with Image.open(path) as im:
        im.convert('RGB').save(target,quality=96,method=5)
    return dict(item,image=target.name,sha256=digest(target))


def main():
    engine = json.loads((ART/'unreal.json').read_text(encoding='utf-8'))['engine']
    data = json.loads((SRC/'captures.json').read_text(encoding='utf-8'))
    hero = json.loads((SRC/'hero.json').read_text(encoding='utf-8'))
    if hero['engine']!=engine:
        raise ValueError('Unexpected engine build for Hua Yan')
    data['portraits'].append(hero['portrait'])
    validate(data,engine,'png',SRC)
    DST.mkdir(exist_ok=True,parents=True)
    with ThreadPoolExecutor(max_workers=3) as pool:
        for name in ['views','portraits']:
            data[name] = list(pool.map(package,data[name]))
    validate(data,engine,'webp',DST)
    (DST/'captures.json').write_text(json.dumps(data,indent=2)+'\n',encoding='utf-8')
    print('Checked 18 Unreal frames and 25 Unreal portraits, 6 districts, 3 levels')


if __name__ == '__main__':
    main()
