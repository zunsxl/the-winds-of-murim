"""Contact sheets of actual supplied PNGs and font proofs for source review."""
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
import math
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[3];ART=ROOT/'ArtSource/v0.1.0';OUT=HERE/'previews';OUT.mkdir(exist_ok=True)
FONT='/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'
font=ImageFont.truetype(FONT,16)
def checker(w,h):
    im=Image.new('RGB',(w,h),(214,215,209));d=ImageDraw.Draw(im)
    for y in range(0,h,16):
        for x in range(0,w,16):
            if (x//16+y//16)%2:d.rectangle((x,y,x+15,y+15),fill=(191,195,187))
    return im.convert('RGBA')
for family,columns in [('Ground',6),('Rock',6),('Trees',5),('Undergrowth',4),('Sky',5),('Water',3),('Ranges',4),('FX',3),('UI',5)]:
    paths=sorted((ART/family).glob('*.png'));cell=256;rowh=296
    sheet=Image.new('RGB',(columns*cell,math.ceil(len(paths)/columns)*rowh+42),(242,238,226));d=ImageDraw.Draw(sheet)
    d.text((12,12),family+' — actual source textures; thumbnails, not engine captures',font=font,fill=(35,40,35))
    for i,p in enumerate(paths):
        x=(i%columns)*cell;y=42+(i//columns)*rowh
        im=Image.open(p).convert('RGBA');im.thumbnail((240,240),Image.Resampling.LANCZOS)
        bg=checker(240,240);bg.alpha_composite(im,((240-im.width)//2,(240-im.height)//2));sheet.paste(bg,(x+8,y))
        label=p.stem.removeprefix('T_').removeprefix('UI_')
        d.text((x+8,y+244),label,font=font,fill=(35,40,35))
    sheet.save(OUT/(family.lower()+'-textures.png'))
im=Image.new('RGB',(1100,330),(244,237,219));d=ImageDraw.Draw(im)
for j,weight in enumerate(['Regular','Bold']):
    f=ImageFont.truetype(str(ART/'UI/Fonts'/f'EBGaramond-{weight}.ttf'),24)
    for k,s in enumerate([f'EB Garamond {weight} — static font, 24 px','Year 999999 · Autumn · Day 6   Ordinary   Fast   Fastest   Pause', 'ABCDEFGHIJKLMNOPQRSTUVWXYZ  abcdefghijklmnopqrstuvwxyz', '0123456789  !"#$%&\'()*+,-./:;<=>?@[\\]^_`{|}~']):
        d.text((24,12+j*160+k*34),s,font=f,fill=(45,48,45))
im.save(OUT/'font-proof.png')
