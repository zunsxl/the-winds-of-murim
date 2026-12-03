from pathlib import Path
import json, hashlib, io
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
pdfmetrics.registerFont(TTFont("Portfolio", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"))
pdfmetrics.registerFont(TTFont("PortfolioBold", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"))
from reportlab.pdfgen import canvas
from reportlab.lib.colors import HexColor
from reportlab.lib.utils import ImageReader
from PIL import Image
R=Path(__file__).resolve().parents[5];P=R/'docs/references/v0.1.0/production';F=P/'fidelity-candidates';V=F/'prepared-previews';B=P/'previews';T=R/'docs/references/v0.1.0/terrain-production';O=Path(__file__).resolve().parent
W,H=1600,1080
c=canvas.Canvas(str(O/'The-Winds-of-Murim-Art-Portfolio.pdf'),pagesize=(W,H))
c.setTitle('The Winds of Murim — v0.1.0 artwork portfolio')
c.setAuthor('The Winds of Murim — Designer')
items=[];page_num=0
def text(x,y,t,size=18,color='#ece8de',font='Helvetica'):
 font = 'PortfolioBold' if font == 'Helvetica-Bold' else 'Portfolio'
 size=min(size,size*(W-x-35)/max(1,pdfmetrics.stringWidth(t,font,size)))
 c.setFillColor(HexColor(color));c.setFont(font,size);c.drawString(x,H-y,t)
def start(title,subtitle):
 global page_num
 page_num+=1;c.setFillColor(HexColor('#151d20'));c.rect(0,0,W,H,fill=1,stroke=0)
 text(48,45,'THE WINDS OF MURIM   /   v0.1.0',15,'#b9b29f')
 text(48,96,title,37,font='Helvetica-Bold');text(48,130,subtitle,18,'#c0c9c6')
 c.setStrokeColor(HexColor('#3b4948'));c.line(48,H-153,W-48,H-153)
 text(48,H-30,'SOURCE ART + BLENDER PREVIEWS  /  Unreal appearance unverified  /  Original designs; no copied WWM assets',14,'#a1b4ac')
 text(W-90,H-30,f'{page_num:02d}',17,'#d2bd8a')
def panel(path,label,x,y,w,h,caption=''):
 path=Path(path);c.setFillColor(HexColor('#222e32'));c.roundRect(x,H-y-h,w,h,8,fill=1,stroke=0)
 text(x+16,y+29,label,19,'#e7d5a5','Helvetica-Bold')
 reserve=65 if caption else 48
 ix,iy,iw,ih=x+12,y+43,w-24,h-reserve-8
 im=Image.open(path);s=min(iw/im.width,ih/im.height);dw,dh=im.width*s,im.height*s
 im.thumbnail((int(iw*1.5),int(ih*1.5)),Image.Resampling.LANCZOS)
 rgba=im.convert('RGBA'); flat=Image.new('RGB',im.size,'#222e32');flat.paste(rgba,mask=rgba.getchannel('A'))
 buf=io.BytesIO();flat.save(buf,format='JPEG',quality=93,subsampling=0);buf.seek(0)
 c.drawImage(ImageReader(buf),ix+(iw-dw)/2,H-(iy+(ih-dh)/2)-dh,width=dw,height=dh)
 if caption:text(x+16,y+h-15,caption,13,'#bbc7c5')
 items.append({'page':page_num,'label':label,'path':str(path.relative_to(R)),'sha256':hashlib.sha256(path.read_bytes()).hexdigest()})
def end():c.showPage()
start('Crescent Meadow / landscape studies','122 delivered sources: 101 textures, 19 meshes and 2 fonts. Seven original botanical image-generation inputs.')
panel(V/'combined-ordinary-candidate.png','Ordinary camera / terrain, trees and turf',48,178,960,810,'Diagnostic composition; water, final rock placement, weather and lighting still require Unreal.')
panel(V/'combined-close-candidate.png','Close view / foliage detail',1032,178,520,430,'Path-traced source preview; visible render noise.')
panel(T/'terrain-perspective.png','Terrain form',1032,632,520,356)
end()
start('Landform / Crescent Meadow','Original heightfield, surface weights, water mask and outer-land continuity. ART-001 and ART-017.')
panel(T/'terrain-overview.png','Valley overview',48,178,740,510)
panel(T/'terrain-detail.png','Meadow and channels',812,178,740,510)
panel(T/'outer-land.png','Outer land',48,712,740,290)
panel(T/'terrain-perspective.png','Relief study',812,712,740,290)
end()
start('Trees / four seasons','Gold, red, blossom and pine families. Original procedural geometry and generated botanical atlases. ART-004.')
for i,season in enumerate(['spring','summer','autumn','winter']):
 panel(V/f'trees-{season}.png',season.title(),48+i%2*764,178+i//2*420,740,396)
end()
start('Ground cover / seasonal materials','Grass, shrubs, flowers and reeds; prepared botanical cutouts and CC0 photographic ground materials. ART-002/005.')
for i,(f,label) in enumerate([('undergrowth-summer.png','Summer undergrowth'),('undergrowth-winter.png','Winter undergrowth'),('undergrowth-atlases.png','Prepared botanical cutouts'),('ground-seasons.png','Ground surfaces / four seasons')]):
 panel(V/f,label,48+i%2*764,178+i//2*420,740,396)
end()
start('Rock families / surface and silhouette','Adapted CC0 Poly Haven scans with matched textures. Source heights: cliff 30 m, outcrop 8 m, boulder 2 m. ART-003.')
for i,(f,label) in enumerate([('cliffface-orbit.png','Cliff masses'),('outcrop-orbit.png','Outcrops'),('boulder-orbit.png','Boulders')]):
 panel(V/f,label,48,178+i*278,1504,256,'Views normalized for inspection; not shown at mutual world scale.' if i==2 else '')
end()
start('Distant ranges / horizon studies','Original irregular mountain geometry and four seasonal surface textures. ART-007.')
panel(F/'previews/ranges-fidelity-skyline-0.png','Skyline / first facing',48,178,1504,260)
panel(F/'previews/ranges-fidelity-skyline-180.png','Skyline / opposite facing',48,462,1504,260)
panel(F/'previews/ranges-fidelity-ring.png','Range geometry',48,746,740,256)
panel(B/'ranges-textures.png','Seasonal range textures',812,746,740,256)
end()
start('Water, sky and atmosphere / source textures','Original procedural water, clouds, stars, moon, rain, snow and leaves. ART-006/008/010/011; lighting awaits engine tuning.')
panel(B/'water-textures.png','Water normal, rain ripples and foam',48,178,1504,260)
panel(B/'sky-textures.png','Moon, stars and cloud masks',48,462,1504,260)
panel(B/'fx-textures.png','Rain, snow and falling leaves',48,746,1504,256)
end()
start('Paper slip / interface compositions','Original interface artwork with OFL EB Garamond typography. Static layout proofs; behavior is not implemented.')
panel(B/'ui-clock-proof.png','Clock and calendar / layout stress tests',48,178,1504,405,'These compositions illustrate layout states, not valid runtime weather/calendar combinations.')
panel(B/'ui-controls-proof.png','Key-reference panel',48,607,1504,395)
end()
start('Interface / components and typography','Clock, controls, menu and loading-mark sources, plus font glyph proof. ART-012 through ART-016.')
panel(B/'ui-textures.png','Interface texture inventory',48,178,1000,824)
panel(B/'font-proof.png','EB Garamond / 400 and 700',1072,178,480,824,'Licensed OFL typography, not a generated font.')
end()
start('Original botanical artwork / generation inputs','Seven retained original image-generation sources. Prepared derivatives appear in the production pack; raw images do not ship.')
raw=[('gold-summer-atlas-generated.png','Gold-tree atlas'),('red-summer-atlas-generated.png','Red-tree atlas'),('blossom-summer-atlas-generated.png','Blossom-tree atlas'),('pine-summer-atlas-generated.png','Pine atlas'),('blossom-spring-sprig-generated.png','Blossom sprig'),('wildflower-clump-generated.png','Wildflower clump'),('reed-clump-generated.png','Reed clump')]
for i,(f,label) in enumerate(raw):panel(F/f,label,48+i%4*382,178+i//4*420,358,396)
text(1210,663,'Production provenance',21,'#e7d5a5','Helvetica-Bold')
for i,line in enumerate(['Original generated botanicals','Original procedural art / meshes','CC0 materials and rock scans','OFL font sources','','122 contracted source files','Source checks: PASS','In-engine style score: unmeasured']):text(1210,704+i*28,line,16,'#c0c9c6')
end();c.save()
(O/'portfolio-image-index.json').write_text(json.dumps(items,indent=2)+'\n')
print('Created 10-page PDF with',len(items),'preview panels; PDF bytes:',(O/'The-Winds-of-Murim-Art-Portfolio.pdf').stat().st_size)
