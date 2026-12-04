from pathlib import Path
from PIL import Image,ImageDraw
import importlib.util
ROOT=Path(__file__).resolve().parent.parent
OUT=Path(__file__).resolve().parent.parent;ART=next(p for p in Path(__file__).resolve().parents if (p/'ArtSource/v0.2.0').is_dir())/'ArtSource/v0.2.0'
# Extend the exact original UI drawing vocabulary rather than painting imitation UI.
baseui=Path(__file__).resolve().parent/'paint_ui_base.py'
if not baseui.exists():baseui=ROOT/'work/repo/docs/references/v0.1.0/production/paint_ui.py'
spec=importlib.util.spec_from_file_location('baseui',baseui)
ui=importlib.util.module_from_spec(spec);spec.loader.exec_module(ui)
ui.OUT=ART/'UI';ui.OUT.mkdir(parents=True,exist_ok=True)
C=ui.Canvas;INK=ui.INK;PAPER=ui.PAPER;RED=ui.RED;EDGE=ui.EDGE
def panel(name,n=96):
    c=C(n);c.rect((2,2,n-3,n-3),fill=PAPER,outline=EDGE,width=1)
    c.line([(6,n-7),(n-7,n-7)],fill='#C9BFA5',width=.7);c.save(name+'.png')
for name in ['BuildBar','SelectPanel','Dialog']:panel('T_UI_'+name)
def button(prefix,state):
    c=C(64);fill={'Normal':PAPER,'Hover':'#EAE0C8','Pressed':'#C9BDA4','Selected':'#E4D4B6','InHand':'#E4D4B6','Unavailable':'#DDD6C5'}[state]
    c.rect((2,2,61,61),fill=fill,outline=INK,width=1)
    if state=='Hover':c.rect((5,5,58,58),outline='#9E8D71',width=.6)
    if state=='Pressed':c.line([(4,59),(4,4),(59,4)],width=2)
    if state=='Selected':c.rect((5,5,9,9),fill=INK)
    if state=='InHand':c.line([(5,8),(7,10),(10,5)],width=1.3)
    if state=='Unavailable':c.line([(5,5),(10,10)],width=1.4);c.line([(5,10),(10,5)],width=1.4)
    if prefix in ('Demolish','DialogConfirm'):
        c.line([(5,5),(10,10)],fill=RED,width=1.3);c.line([(10,5),(5,10)],fill=RED,width=1.3)
    c.save('T_UI_'+prefix+'_'+state+'.png')
for prefix,states in [('BuildTab',['Normal','Hover','Pressed','Selected']),('BuildEntry',['Normal','Hover','Pressed','InHand','Unavailable']),('Demolish',['Normal','Hover','Pressed']),('DialogConfirm',['Normal','Hover','Pressed']),('DialogButton',['Normal','Hover','Pressed'])]:
    for s in states:button(prefix,s)
for name,fill in [('Track','#D4C9B0'),('Fill',INK)]:
    im=Image.new('RGBA',(128,64));dr=ImageDraw.Draw(im)
    dr.rectangle((4,4,123,59),fill=fill,outline=EDGE,width=4)
    im.resize((32,16),Image.Resampling.LANCZOS).save(ui.OUT/('T_UI_Progress_'+name+'.png'))
c=C(64);ui.mouse(c,'LeftClick')
# Recreate the mouse without the left fill, using the same source drawing primitives.
c=C(64);c.ellipse((19,8,45,57),outline=INK,width=1.8);c.line([(20,28),(44,28)],width=1.2);c.line([(32,9),(32,27)],width=1.2);c.rect((35,14,42,24),fill=RED);c.save('T_UI_Picto_RightClick.png')

def roof(c,x,y,w,h):
    c.poly([(x-w/2,y+h),(x,y),(x+w/2,y+h),(x+w/2-5,y+h+4),(x-w/2+5,y+h+4)],INK)
def house(c,x=48,y=18,w=64,h=22):
    roof(c,x,y,w,h);c.line([(x-w/2+9,y+h+4),(x-w/2+9,78),(x+w/2-9,78),(x+w/2-9,y+h+4)],width=4)
def symbol(kind):
    c=C(96)
    if kind=='Road':
        c.line([(27,82),(26,62),(44,47),(57,30),(56,14)],width=6);c.line([(46,82),(45,65),(61,51),(73,32),(72,14)],width=6)
    elif kind=='Well':
        roof(c,48,14,72,20);c.line([(25,38),(25,65)],width=4);c.line([(71,38),(71,65)],width=4)
        c.ellipse((25,55,71,73),outline=INK,width=4);c.line([(25,64),(25,80),(71,80),(71,64)],width=4)
    elif kind=='MountainGate':
        roof(c,48,15,80,22)
        for x in (25,71):c.rect((x-3,40,x+3,80),fill=INK)
        c.line([(22,47),(74,47)],width=5)
    elif kind in ('MarketSquare','TrainingCourt'):
        c.line([(17,42),(17,81),(79,81),(79,42)],width=4)
        if kind=='MarketSquare':
            for x in (25,71):roof(c,x,20,30,14);c.line([(x-10,38),(x-10,61),(x+10,61),(x+10,38)],width=3)
        else:roof(c,48,14,44,17);c.line([(34,33),(34,46)],width=3);c.line([(62,33),(62,46)],width=3);c.line([(29,65),(67,65)],width=3)
    else:
        house(c,w=76 if kind in ('MainHall','DisciplesQuarters') else 64)
        if kind=='MainHall':
            c.line([(14,85),(82,85)],width=4)
            for x in (28,41,55,68):c.line([(x,48),(x,76)],width=3)
        elif kind=='DisciplesQuarters':
            for x in (23,44,65):c.rect((x,55,x+9,76),outline=INK,width=3)
        elif kind=='Storehouse':c.rect((31,51,65,77),outline=INK,width=4);c.line([(48,52),(48,77)],width=3)
        elif kind=='Workshop':c.line([(23,56),(73,56)],width=4);c.line([(28,57),(28,77)],width=4)
        elif kind=='EldersResidence':roof(c,64,42,37,15);c.line([(52,60),(52,78),(76,78)],width=3)
        else:c.rect((42,56,55,78),outline=INK,width=3)
    c.save('T_UI_Symbol_'+kind+'.png')
for k in ['Dwelling','Storehouse','Workshop','Well','MarketSquare','MountainGate','MainHall','TrainingCourt','DisciplesQuarters','EldersResidence','Road']:symbol(k)

ui.OUT=ART/'Ghost';ui.OUT.mkdir(parents=True,exist_ok=True)
for kind in ['Valid','Refused']:
    c=C(256)
    if kind=='Valid':c.line([(96,128),(119,151),(162,98)],fill='#F4EDDB',width=9)
    else:c.line([(102,102),(154,154)],fill='#F4EDDB',width=9);c.line([(154,102),(102,154)],fill='#F4EDDB',width=9)
    c.save('T_Ghost_'+kind+'.png')
for kind in ['Village','Sect']:
    c=C(512)
    for x in (64,192,320,448):
        for y in (64,192,320,448):
            if kind=='Village':c.ellipse((x-5,y-5,x+5,y+5),fill='#F4EDDB')
            else:c.line([(x-12,y+12),(x+12,y-12)],fill='#F4EDDB',width=5)
    c.save('T_Overlay_'+kind+'.png')
c=C(256);c.line([(12,100),(12,12),(100,12)],fill='#F4EDDB',width=10);c.save('T_World_SelectCorner.png')
panel('T_UI_ReasonLabel',48)
