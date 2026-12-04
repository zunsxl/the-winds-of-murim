from pathlib import Path
import json,hashlib,re,math,shutil
from PIL import Image,ImageDraw,ImageFont
import numpy as np
ROOT=Path(__file__).resolve().parent.parent;OUT=ROOT/'outputs/v0.2.0-production-gallery';ART=next(p for p in Path(__file__).resolve().parents if (p/'ArtSource/v0.2.0').is_dir())/'ArtSource/v0.2.0';P=OUT/'sources'
OUT=Path(__file__).resolve().parent.parent;ART=next(p for p in Path(__file__).resolve().parents if (p/'ArtSource/v0.2.0').is_dir())/'ArtSource/v0.2.0';P=OUT/'sources'
issues=[];checks=[];assets=[]
def check(ok,detail):
    checks.append({'pass':bool(ok),'check':detail})
    if not ok:issues.append(detail)
expected={}
def add(folder,stem,n,mode='RGB'):expected[folder+'/'+stem+'.png']=((n,n) if isinstance(n,int) else n,mode)
for folder,stem,n in [('Village','VillageKit',4096),('Sect','SectKit',4096),('Bridges','BridgeEarth',2048),('Bridges','BridgePaved',2048),('Stages','MarkedOutline',1024),('Terraces','Terrace',1024),('Terraces','Footing',1024),('Roads','RoadEarth',1024),('Roads','RoadPaved',1024),('Roads','RoadSteps',1024)]:
    for suffix in ['D','N']:add(folder,'T_'+stem+'_'+suffix,n,'RGBA' if stem in ('RoadEarth','RoadPaved') and suffix=='D' else 'RGB')
for name,n in [('Ghost_Valid',256),('Ghost_Refused',256),('Overlay_Village',512),('Overlay_Sect',512),('World_SelectCorner',256),('UI_ReasonLabel',48)]:add('Ghost','T_'+name,n,'RGBA')
for n in ['BuildBar','SelectPanel','Dialog']:add('UI','T_UI_'+n,96,'RGBA')
for prefix,states in [('BuildTab',['Normal','Hover','Pressed','Selected']),('BuildEntry',['Normal','Hover','Pressed','InHand','Unavailable']),('Demolish',['Normal','Hover','Pressed']),('DialogConfirm',['Normal','Hover','Pressed']),('DialogButton',['Normal','Hover','Pressed'])]:
    for s in states:add('UI','T_UI_'+prefix+'_'+s,64,'RGBA')
for k in ['Dwelling','Storehouse','Workshop','Well','MarketSquare','MountainGate','MainHall','TrainingCourt','DisciplesQuarters','EldersResidence','Road']:add('UI','T_UI_Symbol_'+k,96,'RGBA')
add('UI','T_UI_Picto_RightClick',64,'RGBA')
for n in ['Track','Fill']:add('UI','T_UI_Progress_'+n,(32,16),'RGBA')
check(len(expected)==61,'61 contracted PNGs enumerated')
actual={str(f.relative_to(ART)).replace('\\','/') for f in ART.rglob('*.png')};check(actual==set(expected),'PNG filename coverage exactly matches contract')
for name,(size,mode) in expected.items():
    f=ART/name
    if not f.exists():check(False,name+' exists');continue
    im=Image.open(f);check(im.size==size and im.mode==mode,name+' dimensions and channels')
    a=np.array(im)
    if 'Overlay_' in name:check(float((a[:,:,3]==0).mean())>=.5,name+' at least half fully transparent')
    if 'RoadEarth_D' in name or 'RoadPaved_D' in name:
        check(np.max(a[[0,-1],:,3])==0,name+' outer rows transparent')
        check(np.min(a[128:-128,:,3])==255,name+' full alpha within outer eighth')
    if name.startswith(('Terraces/','Roads/','Stages/T_')):
        errx=np.abs(a[:,0].astype(float)-a[:,-1].astype(float)).max()
        check(errx<=2,name+' seamless left/right (<=2 levels)')
        if 'RoadEarth' not in name and 'RoadPaved' not in name:
            erry=np.abs(a[0].astype(float)-a[-1].astype(float)).max();check(erry<=2,name+' seamless top/bottom (<=2 levels)')
    if name.endswith('_N.png'):check(a[:,:,2].min()>127,name+' tangent normals point outward')

reports=json.loads((P/'mesh-build-report.json').read_text())
check(len(reports)==41,'41 contracted FBX meshes')
technical=Path(__file__).resolve().parent/'art-contract.md'
if not technical.exists():technical=ROOT/'work/repo/docs/specs/v0.2.0-technical.md'
if technical.exists():
    contract=technical.read_text(encoding='utf-8').split('## 4. Art delivery contracts',1)[1].split('\n## 5.',1)[0]
    expected_meshes=set(re.findall(r'SM_[A-Za-z0-9_]+\.fbx',contract))
    check({f.name for f in ART.rglob('*.fbx')}==expected_meshes,'FBX filenames exactly match independent technical contract')
for r in reports:
    name=r['file'];l=r['limits'];bounds=r['bounds_m']
    check(r['triangles']<=l['budget'],name+' triangle budget')
    check(r['material_slots']==1 and r['uv_layers']==1,name+' one material and UV0')
    check((ART/name).read_bytes().startswith(b'Kaydara FBX Binary'),name+' binary FBX')
    if 'width' in l:
        check(bounds[0][0]>=-l['depth']/2-.001 and bounds[0][1]<=l['depth']/2+.001 and bounds[1][0]>=-l['width']/2-.001 and bounds[1][1]<=l['width']/2+.001,name+' footprint')
        check(bounds[2][0]<=-.599 and bounds[2][0]>=-.601,name+' 0.6m buried base')
        check(r['radius_m']<=l['radius']+.001,name+' plan radius')
    if l.get('stage')==3:check(abs(bounds[2][1]/l['height']-1)<=.1001,name+' finished height tolerance')
    else:check(bounds[2][1]<=l['height']*1.1+.001,name+' maximum height')
    if name.endswith('SM_MainHall.fbx'):check(bounds[2][1]<=14.001,name+' 14m hard limit')
    if l.get('bridge'):check(abs(bounds[2][0]+4)<.001 and bounds[0][0]>=-2.001 and bounds[0][1]<=2.001,name+' 4m module and 4m supports')

def art_ids(f):
    folder=f.parent.name;n=f.stem
    if folder=='Village':return ['ART-018','ART-020'] if n.startswith('T_') else ['ART-018']
    if folder=='Sect':return ['ART-019','ART-020'] if n.startswith('T_') else ['ART-019']
    if folder in ['Stages','Terraces','Roads','Bridges']:return [{'Stages':'ART-020','Terraces':'ART-021','Roads':'ART-022','Bridges':'ART-023'}[folder]]
    if folder=='Ghost':return ['ART-026' if 'Overlay' in n else 'ART-027' if 'SelectCorner' in n else 'ART-025']
    return ['ART-013' if 'Picto' in n else 'ART-030' if 'Dialog' in n else 'ART-029' if any(s in n for s in ['SelectPanel','Progress','Demolish']) else 'ART-028']
for f in sorted(ART.rglob('*')):
    if f.is_file():assets.append({'path':str(f.relative_to(ART.parents[1])).replace('\\','/'),'art_ids':art_ids(f),'bytes':f.stat().st_size,'sha256':hashlib.sha256(f.read_bytes()).hexdigest(),'origin':'Made for The Winds of Murim; authored geometry, baked original paint sources and shader materials, or project-native UI drawing source. See paint-provenance.json and included authoring scripts.','third_party_art':False})
check(len(assets)==102,'102 shipping source files total')
(P/'source-validation.json').write_text(json.dumps({'status':'PASS' if not issues else 'FAIL','checks':checks,'failures':issues,'scope':'Source files only; not Unreal import or playtest acceptance.'},indent=2))
(P/'source-manifest.json').write_text(json.dumps({'contract_commit':'e77ef60f6d3d6f252888a42f985997c0f05bf0f2','asset_count':len(assets),'assets':assets,'license_note':'Original project-made art; no third-party art pack or reference extracts. No new license grant is asserted. UI source follows existing repository source terms. Technical Writer must add the per-file provenance to ArtSource/ART_README.md.'},indent=2))
for script in ['build_final.py','render_final.py','check_final_delivery.py','check_final_roundtrip.py']:
    f=ROOT/'work'/script
    if f.exists():shutil.copy2(f,P/script)
baseui=ROOT/'work/repo/docs/references/v0.1.0/production/paint_ui.py'
if baseui.exists():shutil.copy2(baseui,P/'paint_ui_base.py')
imports=[]
for a in assets:
    path=a['path'];name=Path(path).name;folder=Path(path).parent.name
    target='/Game/UI/Art' if folder=='UI' else '/Game/Built/'+folder
    entry={'source':path,'target':target,'art_ids':a['art_ids']}
    if name.endswith('.fbx'):entry.update(nanite=True,import_materials=False,one_material_slot=True,units='centimetres',up='Z',front='+X')
    else:
        isui=folder=='UI' or name=='T_UI_ReasonLabel.png';normal=name.endswith('_N.png')
        size,mode=expected[folder+'/'+name]
        seamless=folder in ['Roads','Terraces'] or 'MarkedOutline' in name or 'Overlay' in name or 'T_Ghost_' in name
        entry.update(size=size,channels=mode,compression='UserInterface2D' if isui else 'Normalmap' if normal else 'Default',srgb=not normal,mipmaps=not isui,texture_group='UI' if isui else 'World',address_x='Wrap' if seamless else 'Clamp',address_y='Clamp' if ('RoadEarth' in name or 'RoadPaved' in name) else 'Wrap' if seamless else 'Clamp')
    imports.append(entry)
(P/'import-settings.json').write_text(json.dumps(imports,indent=2))
print(json.dumps({'checks':len(checks),'failures':issues,'files':len(assets)},indent=2))
