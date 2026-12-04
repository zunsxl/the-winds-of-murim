"""Original U-A Paper slip source artwork, drawn at 4x and exported to contract sizes."""
from pathlib import Path
import math
from PIL import Image,ImageDraw

ROOT=Path(__file__).resolve().parents[4]
OUT=ROOT/'ArtSource/v0.1.0/UI'
INK='#2D302D';PAPER='#F4EDDB';RED='#934C3D';EDGE='#8D846D'
S=4

class Canvas:
    def __init__(self,n):self.n=n;self.im=Image.new('RGBA',(n*S,n*S));self.d=ImageDraw.Draw(self.im)
    def rect(self,b,fill=None,outline=None,width=1):self.d.rectangle(tuple(v*S for v in b),fill=fill,outline=outline,width=max(1,int(width*S)))
    def line(self,p,fill=INK,width=1):self.d.line([(x*S,y*S) for x,y in p],fill=fill,width=max(1,int(width*S)),joint='curve')
    def ellipse(self,b,fill=None,outline=None,width=1):self.d.ellipse(tuple(v*S for v in b),fill=fill,outline=outline,width=max(1,int(width*S)))
    def arc(self,b,start,end,fill=INK,width=1):self.d.arc(tuple(v*S for v in b),start,end,fill=fill,width=max(1,int(width*S)))
    def poly(self,p,fill):self.d.polygon([(x*S,y*S) for x,y in p],fill=fill)
    def save(self,name):OUT.mkdir(parents=True,exist_ok=True);self.im.resize((self.n,self.n),Image.Resampling.LANCZOS).save(OUT/name)

def sun(c,cx,cy,r):
    c.ellipse((cx-r*.45,cy-r*.45,cx+r*.45,cy+r*.45),outline=INK,width=1.4)
    for i in range(8):
        a=i*math.pi/4
        c.line([(cx+math.cos(a)*r*.68,cy+math.sin(a)*r*.68),(cx+math.cos(a)*r,cy+math.sin(a)*r)],width=1.4)

def moon(c,cx,cy,r):
    pts=[]
    for i in range(41):
        a=math.radians(55+i*250/40);pts.append((cx+math.cos(a)*r,cy+math.sin(a)*r))
    for i in range(41):
        a=math.radians(280-i*200/40);pts.append((cx+r*.56+math.cos(a)*r*.84,cy+math.sin(a)*r*.84))
    c.poly(pts,INK)

def cloud(c,y=31):
    c.line([(11,y+10),(8,y+7),(8,y+1),(12,y-3),(18,y-3),(21,y-10),(28,y-12),
            (35,y-10),(39,y-4),(45,y-4),(49,y),(55,y+2),(57,y+6),(53,y+10),(11,y+10)],width=1.7)

def mouse(c,mode):
    c.ellipse((19,8,45,57),outline=INK,width=1.8)
    c.line([(20,28),(44,28)],width=1.2);c.line([(32,9),(32,27)],width=1.2)
    if mode=='LeftClick':c.rect((22,14,29,24),fill=RED)
    elif mode=='MiddleDrag':
        c.rect((30,15,34,24),fill=RED)
        for sign in [-1,1]:
            x=32+sign*28;c.line([(x,35),(x-sign*11,35)],width=1.5)
            c.line([(x-sign*4,31),(x,35),(x-sign*4,39)],width=1.5)
        c.line([(50,13),(50,25)],width=1.4)
        c.line([(47,16),(50,13),(53,16)],width=1.4)
        c.line([(47,22),(50,25),(53,22)],width=1.4)
    else:
        c.rect((30,15,34,23),outline=RED,width=1.1)
        c.line([(10,21),(10,45)],width=1.5)
        c.line([(6,26),(10,21),(14,26)],width=1.5)
        c.line([(6,40),(10,45),(14,40)],width=1.5)

def main():
    for name in ['ClockFrame','KeyRefSheet','MenuSheet']:
        c=Canvas(96);c.rect((2,2,93,93),fill=PAPER,outline=EDGE,width=1)
        c.line([(6,89),(89,89)],fill='#C9BFA5',width=.7)
        c.save(f'T_UI_{name}.png')
    for prefix in ['Button','MenuButton']:
        for state in (['Normal','Hover','Pressed','Selected'] if prefix=='Button' else ['Normal','Hover','Pressed']):
            c=Canvas(64)
            fill={'Normal':PAPER,'Hover':'#EAE0C8','Pressed':'#C9BDA4','Selected':'#E4D4B6'}[state]
            c.rect((2,2,61,61),fill=fill,outline=RED if prefix=='Button' else INK,width=1)
            if state=='Hover':c.rect((5,5,58,58),outline='#9E8D71',width=.6)
            if state=='Pressed':c.line([(4,59),(4,4),(59,4)],width=2)
            if state=='Selected':
                c.rect((5,5,9,9),fill=INK);c.line([(5,58),(58,58)],fill=RED,width=2)
            c.save(f'T_UI_{prefix}_{state}.png')
    c=Canvas(176)
    c.arc((28,56,148,176),180,360,fill='#94866A',width=2)
    c.arc((28,56,148,176),180,202.5,fill='#B58047',width=7)
    c.arc((28,56,148,176),337.5,360,fill='#9C654F',width=7)
    c.line([(18,116),(158,116)],width=2)
    for a in [202.5,337.5]:
        x=88+math.cos(math.radians(a))*60;y=116+math.sin(math.radians(a))*60
        c.line([(88+(x-88)*.9,116+(y-116)*.9),(88+(x-88)*1.1,116+(y-116)*1.1)],width=1.2)
    c.save('T_UI_DialFace.png')
    for name in ['Sun','Moon']:
        c=Canvas(48)
        if name=='Sun':sun(c,24,24,17)
        else:moon(c,23,24,15)
        c.save(f'T_UI_Dial{name}.png')
    for name in ['Clear','Overcast','Rain','Mist','Snow']:
        c=Canvas(64)
        if name=='Clear':sun(c,32,32,23)
        elif name in ['Overcast','Rain']:
            cloud(c,27 if name=='Rain' else 31)
            if name=='Rain':
                for x in [19,32,45]:c.line([(x,43),(x-4,53)],width=1.8)
        elif name=='Mist':
            for y,x0,x1 in [(21,10,54),(32,6,58),(43,15,49)]:c.line([(x0,y),(x1,y)],width=2)
        else:
            for i in range(6):
                a=i*math.pi/3;v=(math.cos(a),math.sin(a));p=(32+v[0]*22,32+v[1]*22)
                c.line([(32,32),p],width=1.6)
                for sign in [-1,1]:
                    q=(32+v[0]*14,32+v[1]*14)
                    c.line([q,(q[0]-v[1]*sign*5-v[0]*3,q[1]+v[0]*sign*5-v[1]*3)],width=1.4)
        c.save(f'T_UI_Weather_{name}.png')
    c=Canvas(48);c.rect((2,2,45,45),fill='#EEE5CF',outline=EDGE,width=1)
    c.line([(5,40),(42,40)],fill='#B4AA91',width=1);c.save('T_UI_KeyCap.png')
    for name in ['Wheel','MiddleDrag','LeftClick']:
        c=Canvas(64);mouse(c,name);c.save(f'T_UI_Picto_{name}.png')
    c=Canvas(64);c.rect((7,12,56,49),outline=INK,width=1.5)
    c.poly([(51,27),(40,34),(45,35),(47,42)],INK);c.line([(57,18),(57,43)],fill=RED,width=2)
    c.save('T_UI_Picto_ScreenEdge.png')
    c=Canvas(128)
    for i in range(90):
        a=math.radians(20+i*3);b=math.radians(20+(i+1)*3)
        c.line([(64+33*math.cos(a),64+33*math.sin(a)),(64+33*math.cos(b),64+33*math.sin(b))],
               fill=INK,width=1+5*i/89)
    c.save('T_UI_LoadingMark.png')

if __name__=='__main__':main()
