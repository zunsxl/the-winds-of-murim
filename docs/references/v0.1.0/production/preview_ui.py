"""Exact-size static composition using the source assets, not a runtime UI."""
from pathlib import Path
import math
from PIL import Image,ImageDraw,ImageFont
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[3];ART=ROOT/'ArtSource/v0.1.0/UI';OUT=HERE/'previews';OUT.mkdir(exist_ok=True)
INK=(45,48,45)
def font(size,bold=False):return ImageFont.truetype(str(ART/'Fonts'/('EBGaramond-Bold.ttf' if bold else 'EBGaramond-Regular.ttf')),size)
def asset(name):return Image.open(ART/('T_UI_'+name+'.png')).convert('RGBA')
def nine(name,w,h,margin):
    src=asset(name);sw,sh=src.size;dst=Image.new('RGBA',(w,h))
    sx=[0,margin,sw-margin,sw];sy=[0,margin,sh-margin,sh]
    dx=[0,margin,w-margin,w];dy=[0,margin,h-margin,h]
    for y in range(3):
        for x in range(3):
            tile=src.crop((sx[x],sy[y],sx[x+1],sy[y+1])).resize((dx[x+1]-dx[x],dy[y+1]-dy[y]),Image.Resampling.LANCZOS)
            dst.alpha_composite(tile,(dx[x],dy[y]))
    return dst
def clock(paused=False):
    im=nine('ClockFrame',920,124,24);d=ImageDraw.Draw(im)
    im.alpha_composite(asset('DialFace').resize((88,88),Image.Resampling.LANCZOS),(16,18))
    a=math.pi*.28;mx=16+44-30*math.cos(a);my=18+58-30*math.sin(a)
    im.alpha_composite(asset('DialMoon' if paused else 'DialSun').resize((20,20),Image.Resampling.LANCZOS),(round(mx-10),round(my-10)))
    text='Year 999999 · Autumn · Day 6' if paused else 'Year 1 · Spring · Day 1'
    f=font(26,True);box=f.getbbox(text);line=Image.new('RGBA',(math.ceil(f.getlength(text))+2,34))
    ImageDraw.Draw(line).text((0,-box[1]),text,font=f,fill=INK)
    if line.width>376:line=line.resize((376,34),Image.Resampling.LANCZOS)
    im.alpha_composite(line,(120,16))
    weather='Snow' if paused else 'Clear'
    im.alpha_composite(asset('Weather_'+weather).resize((32,32),Image.Resampling.LANCZOS),(120,66))
    d.text((160,66),weather,font=font(22),fill=INK)
    d.text((300,68),'Paused · Fastest' if paused else 'Ordinary',font=font(20,True),fill=INK)
    for i,label in enumerate(['Pause','Ordinary','Fast','Fastest']):
        selected=i==(0 if paused else 1);x=512+i*100
        im.alpha_composite(nine('Button_Selected' if selected else 'Button_Normal',92,36,12),(x,16))
        f=font(18,selected);d.text((x+(92-f.getlength(label))/2,23),label,font=f,fill=INK)
    text='F1 · Controls';f=font(18);d.text((904-f.getlength(text),84),text,font=f,fill=INK)
    return im
im=Image.new('RGBA',(1100,520),(243,246,246,255));d=ImageDraw.Draw(im)
d.rectangle((0,260,1100,520),fill=(12,20,30,255))
d.text((20,20),'Source composition at 1080p reference sizes — bright snow background',font=font(22),fill=INK)
im.alpha_composite(clock(),(90,70))
d.text((20,280),'Paused state and longest date — dark night background',font=font(22),fill=(230,230,220))
im.alpha_composite(clock(True),(90,330))
im.convert('RGB').save(OUT/'ui-clock-proof.png')
# Menu and keycap/pictogram source-size samples, including all button looks.
im=Image.new('RGBA',(1100,380),(225,229,220));d=ImageDraw.Draw(im)
d.text((20,14),'Source-size controls and marks — no interaction or runtime validation',font=font(22),fill=INK)
for i,name in enumerate(['Normal','Hover','Pressed','Selected']):
    x=24+i*165;im.alpha_composite(nine('Button_'+name,140,42,12),(x,65))
    d.text((x+30,72),name,font=font(20,name=='Selected'),fill=INK)
for i,name in enumerate(['Wheel','MiddleDrag','LeftClick','ScreenEdge']):
    x=24+i*165;im.alpha_composite(asset('Picto_'+name).resize((24,24),Image.Resampling.LANCZOS),(x,155))
    d.text((x,190),name,font=font(20),fill=INK)
for i,name in enumerate(['Clear','Overcast','Rain','Mist','Snow']):
    x=24+i*130;im.alpha_composite(asset('Weather_'+name).resize((32,32),Image.Resampling.LANCZOS),(x,260))
    d.text((x,300),name,font=font(20),fill=INK)
im.alpha_composite(nine('MenuSheet',290,270,24),(780,70))
for i,name in enumerate(['Resume','Quit']):
    im.alpha_composite(nine('MenuButton_Normal',230,56,12),(810,110+i*100))
    d.text((925-font(24).getlength(name)/2,122+i*100),name,font=font(24),fill=INK)
im.convert('RGB').save(OUT/'ui-controls-proof.png')
