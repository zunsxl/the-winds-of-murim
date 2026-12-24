"""ARCH-009. Real-RHI Template_Default after import_shuangjin_assets.py.

Carry -SJCitySurfaces through every editor invocation for a Core-read-only run.
Reopen on the template with -SJPreviewOnly for independent serialized readback.
Run -SJMovieOnly -EnablePlugins=MovieRenderPipeline on the same template for MRQ.
Then run MurimTools.RenderUiPreviewSheet and --stitch <mirror>/Saved/Previews on WSL.
Only this fresh process can certify the swatches. -SJVfxOnly rebuilds the 18
systems after native builder repairs; it also requires a separate readback.
"""
from __future__ import annotations

import itertools
import math
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT/'tools/ue_import'))
import import_shuangjin_assets as batch

ue = batch.ue
if ue:
    import build_materials_vfx as graph
    from ue_common import load_or_create_asset
    mel = ue.MaterialEditingLibrary
    mp = ue.MaterialProperty
    st = ue.MaterialSamplerType

CITY = batch.CITY
CORE = '/Game/Core/'
VFX = '/Game/VFX/'
MOTION = batch.MOTION
SETTINGS = ('OpenEstuary','ShelteredHarbor','MainCanal','NarrowResidentialCanal','BridgeCrossing','ShallowShore')
CLOCK = CORE+'MPC_SJMotion'
WATER = MOTION+'M_SJ_Water'
WEATHER = MOTION+'MF_SJ_WeatherSurface'
LAYERS = {'WharfTimber':'WharfDirt', 'CanalFlagstone':'CanalFlagstone', 'CivicPlinth':'CivicSlate',
          'TeahouseStone':'TeahousePaver', 'TerraceAlley':'TerraceCobble', 'ShrineHeadland':'ShrineStone'}
# FBX slot -> exact registered plate. Do not infer a material from slot order:
# FBX SDK can sort slots by first face, in particular on the turned vessels.
PLATES = {
    **{name+'Clamp':'Connectives/SJ_'+name for name in
       ('ConnectiveStone','WeatheredPlaster','CurvedFlagstone','BazaarCloth')},
    'SoilWrap':'Ground/ShuangjinGround_WharfDirt',
    'TimberWrap':'Architecture/Arch_TimberWeathered', 'PlasterWrap':'Architecture/Arch_PlasterLimewash',
    'StoneWrap':'Architecture/Arch_StoneAshlar', 'RoofTileWrap':'Architecture/Arch_RoofClayTile',
    'LimestoneWrap':'Architecture/Arch_PaleShrineStone',
    'JoineryClamp':'Detail/SJ_Joinery', 'TradeClamp':'Detail/SJ_Trade', 'HouseholdClamp':'Detail/SJ_Household',
    'LetteringClamp':'Detail/SJ_Lettering', 'TextileClamp':'Detail/SJ_Textile', 'ContactClamp':'Detail/SJ_Contact',
    'WharfTimberWrap':'Waterfront/Waterfront_WharfTimber', 'CanalMasonryWrap':'Waterfront/Waterfront_CanalMasonry',
    'HardwareClamp':'Doors/Door_HardwareTrim', 'FurnitureWoodWrap':'Interiors/Interior_FurnitureWood',
    'TextilesCeramicsClamp':'Interiors/Interior_TextilesCeramics', 'VesselsCanvasClamp':'Props/Props_VesselsCanvas',
    'StreetDressingClamp':'Props/Props_StreetDressing', 'LanternFixturesClamp':'Lighting/Light_LanternFixtures',
    'LanternEmissiveClamp':'Lighting/Light_LanternFixtures', 'LatticeClamp':'Architecture/Arch_LatticeScreen',
}
OUTDOOR = {
    'ValleyMist':('Mist', 'Mist', 500), 'RainPrecipitation':('RainWithRipples', 'Rain', 5000),
    'SnowPrecipitation':('Snow', 'Snow', 4000), 'AutumnLeaves':('AutumnLeaves2x2SubUV', 'AutumnLeaf', 1200),
    'SpringBlossomPetals':('BlossomPetals2x2SubUV', 'BlossomPetal', 1200), 'SunlitMotes':('SunlitMotes', 'SunlitMote', 900),
    'Fireflies':('Fireflies', 'Firefly', 450), 'WindGustStreaks':('WindGustStreaks', 'WindStreak', 220),
}
# The native rates are per district, not per site. Give the 56+ outlets
# enough live drops to form curtains within the single GPU source batch.
LOCAL = {'Floaters':('AutumnLeaf',128), 'Chimney':('Mist',96), 'Cooking':('Mist',256), 'Incense':('Mist',48),
         'Dust':('SunlitMote',64), 'Drip':('Rain',320), 'Drain':('Rain',80), 'Splash':('RainRipple',96)}


def load(path):
    asset = ue.EditorAssetLibrary.load_asset(path)
    if not asset:
        raise RuntimeError(f'Missing asset: {path}')
    return asset


def connect(src, out, dst, pin):
    if not mel.connect_material_expressions(src, out, dst, pin):
        raise RuntimeError(f'Cannot wire {src.get_name()}.{out} -> {dst.get_name()}.{pin}')


def output(src, prop, pin=''):
    if not mel.connect_material_property(src, pin, prop):
        raise RuntimeError(f'Cannot connect {src.get_name()}.{pin} -> {prop}')


def local_copy(source, target):
    if not target.startswith(MOTION):
        raise ValueError(target)
    load(source)
    if not ue.EditorAssetLibrary.does_asset_exist(target):
        if not ue.EditorAssetLibrary.duplicate_asset(source, target):
            raise RuntimeError(f'Could not derive {target}')
    return load(target)


def build_motion(layout):
    world = load(graph.MPC_PATH)
    if (len(world.get_editor_property('scalar_parameters')), len(world.get_editor_property('vector_parameters'))) != (26,5):
        raise RuntimeError('Unexpected shared world-state ABI')
    mpc = load(CLOCK) if batch.CITY_SURFACES else load_or_create_asset(
        '/Game/Core', 'MPC_SJMotion', ue.MaterialParameterCollection, ue.MaterialParameterCollectionFactoryNew())
    config = layout['Motion']
    vectors = {'Gust012':[0.]*4, 'WaveParams':config['wavePeriodsSec']+config['waveWeights']}
    for prefix, source in (('Speed','speedCmSec'), ('Amp','amplitudeCm')):
        vectors[prefix+'0'] = config[source][:4]
        vectors[prefix+'1'] = config[source][4:]+[0.,0.]
    for key, cls, defaults in (
        ('scalar_parameters', ue.CollectionScalarParameter, {'PhaseSec':0., 'Runoff01':0.}),
        ('vector_parameters', ue.CollectionVectorParameter, {k:ue.LinearColor(*v) for k,v in vectors.items()}),
    ):
        existing = {str(p.get_editor_property('parameter_name')):p for p in mpc.get_editor_property(key)}
        if batch.CITY_SURFACES:
            if set(existing) != set(defaults):
                raise RuntimeError('Shared MPC_SJMotion parameter mismatch')
            for name,value in defaults.items():
                actual = existing[name].get_editor_property('default_value')
                if actual != value:
                    raise RuntimeError(f'MPC_SJMotion {name} requires a Core-owned rebuild')
            continue
        params = []
        for name, value in defaults.items():
            param = existing.get(name) or cls()
            param.set_editor_property('parameter_name', name)
            param.set_editor_property('default_value', value)
            params.append(param)
        mpc.set_editor_property(key, params)
    if not batch.CITY_SURFACES:
        batch.save(mpc)
    return world, mpc


def scalar(m, name, index=None):
    n = graph._scalar_param(m, name, 0.)
    if index is not None:
        n.set_editor_property('use_custom_primitive_data', True)
        n.set_editor_property('primitive_data_index', index)
    return n


def variation(m, name, index):
    # ISM data where supplied, CPD for ordinary components. UE's instance
    # custom data node accepts the non-instanced fallback on DefaultValue.
    n = graph._node(m, ue.MaterialExpressionPerInstanceCustomData)
    n.set_editor_property('data_index', index)
    connect(scalar(m, name, index), '', n, '')
    return n


def weather_function():
    # The v020 shared MF already has the nearest roof tap, CPD 3, and a tile
    # override. Only change our local function; keep input/output GUIDs intact.
    mf = local_copy(graph.MF_WEATHER_PATH, WEATHER)
    params = {str(n.get_editor_property('parameter_name')):n for n in graph._iter_asset_expressions(mf)
              if isinstance(n, ue.MaterialExpressionScalarParameter)}
    if 'ExteriorTile' in params:
        params['ExteriorTile'].set_editor_property('parameter_name', 'ForceExposed')
    elif 'ForceExposed' not in params:
        raise RuntimeError('Missing explicit exposure override')
    if not {'bIsInteriorDry','ShelteredInterior'} <= params.keys():
        raise RuntimeError('Missing split dry cut')
    # Reuse the decoded roof height + CPD cut, including the exterior roof
    # override. Do not test a second, differently filtered dry texture.
    nodes = graph._iter_asset_expressions(mf)
    roof_tap, = [n for n in nodes if isinstance(n,ue.MaterialExpressionTextureSample)
                 and n.get_editor_property('texture') and n.get_editor_property('texture').get_name()==batch.DRY]
    roof_tap.set_editor_property('texture',load(batch.DRY_PATH))
    if not any(isinstance(n,ue.MaterialExpressionFunctionOutput) and
               str(n.get_editor_property('output_name'))=='OutExposure' for n in nodes):
        exposure, = [n for n in nodes if isinstance(n,ue.MaterialExpressionCustom)
                     and 'max(Weather, Tile' in n.get_editor_property('code')]
        pin = graph._node(mf,ue.MaterialExpressionFunctionOutput,2120,850,is_func=True)
        pin.set_editor_property('output_name','OutExposure')
        connect(exposure,'',pin,'')
    mel.update_material_function(mf)
    batch.save(mf)
    return mf


def material(path):
    folder, name = path.rsplit('/',1)
    if not batch.owned(path):
        raise ValueError(path)
    m = load_or_create_asset(folder, name, ue.Material, ue.MaterialFactoryNew())
    graph._clear_material_expressions(m)
    if folder+'/' == batch.MASTER_ROOT and not name.endswith('Landscape'):
        graph._set_usage(m, 'MATUSAGE_INSTANCED_STATIC_MESHES')
        graph._set_usage(m, 'MATUSAGE_NANITE')
    return m


def stats(m):
    name = m.get_name()
    limits = (900,14) if name.endswith('Landscape') else (2300,14) if name == 'M_SJ_Water' else (
        (360,8) if name.startswith('M_VFX') or name=='M_SJ_SourceSprite' else (520,12))
    measured = graph._log_material_stats(m, name)
    if measured['ps'] <= 0 or measured['samplers'] < 0:
        raise RuntimeError(f'{name}: missing compiled SM6 permutation: {measured}')
    if measured['ps'] > limits[0] or measured['samplers'] > limits[1]:
        raise RuntimeError(f'[SJ] BUDGET CONFLICT {name} {measured} vs {limits}')
    return measured


def finish(m):
    mel.layout_material_expressions(m)
    mel.recompile_material(m)
    stats(m)
    batch.save(m)
    return m


def instance(path, parent, maps, values=None, colors=None):
    if not batch.owned(path):
        raise ValueError(path)
    mi = graph._create_mi(*path.rsplit('/',1), parent)
    for kind, params in (('texture',maps), ('scalar',values), ('vector',colors)):
        for param, value in (params or {}).items():
            getattr(mel, f'set_material_instance_{kind}_parameter_value')(mi, param, value)
            if getattr(mel, f'get_material_instance_{kind}_parameter_value')(mi, param) != value:
                raise RuntimeError(f'{path}: rejected parameter {param}')
    mel.update_material_instance(mi)
    batch.save(mi)
    return mi


def wave_kernel(layout):
    # Map-speed bands give way to the exact berth setting across the last
    # two metres. At the root and its surrounding 1.0/1.25 m mesh vertices
    # use the same two turns as FMurimMotionModel::EvaluateWaveHeightCm.
    code = '''
    float speed = Flow.b*100.;
    float amp = lerp(Amp0.y,Amp0.x,smoothstep(Speed0.y,Speed0.x,speed));
    float canal = lerp(Amp0.w,Amp0.z,smoothstep(Speed0.w,Speed0.z,speed));
    amp = lerp(amp,canal,smoothstep(-14900.,-13100.,P.x));
    amp = lerp(Amp1.y,amp,smoothstep(Speed1.y,Speed0.y,speed));
    float best = 160000.; float target = amp;
    '''
    for berth in layout['Berths']:
        x,y,_ = berth['centerCm']
        idx = SETTINGS.index(berth['waterSetting'])
        code += (f'{{float2 v=P.xy-float2({x}.,{y}.); float d=dot(v,v);'
                 f' if(d<best){{best=d;target=Amp{idx//4}.{"xyzw"[idx%4]};}}}}\n')
    return code+'''
    amp = lerp(target,amp,smoothstep(160.,360.,sqrt(best)));
    float2 turns = T / Waves.xy + float2(dot(P.xy,float2(.00055,.00025)),dot(P.xy,float2(-.00030,.00065)));
    return float3(0.,0.,amp*clamp(dot(sin(turns*6.283185307),Waves.zw),-1.,1.));
    '''


def advect(m,nodes,common):
    """Keep the inherited two-phase blend but remove the valley's pool-vector override.

    A six-second displacement interval would require an inexact 1/6 scalar.
    Eight seconds gives exactly 15 wraps/day-cycle, and 4 seconds per half.
    """
    flow_samples = []
    for n in nodes:
        if isinstance(n,ue.MaterialExpressionConstant):
            rate = n.get_editor_property('r')
            if abs(rate-1.13)<1e-5 or abs(rate-1.49)<1e-5:
                n.set_editor_property('r',round(rate*120)/120)
        if not isinstance(n,ue.MaterialExpressionTextureSample):
            continue
        inputs = mel.get_inputs_for_material_expression(m,n)
        if any(isinstance(v,ue.MaterialExpressionTextureObjectParameter) and
               str(v.get_editor_property('parameter_name'))=='WaterFlowNormal' for v in inputs):
            flow_samples.append(n)
        if isinstance(n,ue.MaterialExpressionTextureSampleParameter2D) and str(n.get_editor_property('parameter_name'))=='WaterRippleNormal':
            uv = graph._shader_math(m,'Oblique detail','FLOAT2',common,'''
                float2 p=P.xy*0.0018310546875;
                return float2(dot(p,float2(.8,-.6)),dot(p,float2(.6,.8)))+T*float2(-13.,11.)/120.;
            ''',-660,250)
            connect(uv,'',n,'UVs')
    if len(flow_samples)!=2:
        raise RuntimeError('Missing dual water phases')
    blend, = [n for n in nodes if isinstance(n,ue.MaterialExpressionLinearInterpolate)
              and mel.get_inputs_for_material_expression(m,n)[0] in flow_samples]
    first = mel.get_inputs_for_material_expression(m,blend)[0]
    for sample in flow_samples:
        code = '''
            float2 f=normalize(2.*Flow.rg-1.+.00001);
            float2 s=float2(-f.y,f.x);
            float2 delta=float2(ddx(C.g),ddy(C.g));
            float2 along=float2(dot(ddx(P.xy),s),dot(ddy(P.xy),s));
            float crossSlope=dot(delta,along)/max(.01,dot(along,along));
            float2 steer=normalize(f+s*clamp(crossSlope*190.,-.82,.82)*(1.-C.g));
            float2 drift=steer*Flow.b*100.;
            float2 warp=.04*sin(P.yx*.0031+sin(P.xy*.0018));
        '''
        if sample==first:
            code += 'return (P.xy-drift*(frac(T*.125)-.5)*8.)*.0006103515625+warp;'
        else:
            code += '''
                float2 p=(P.xy-drift*(frac(T*.125+.5)-.5)*8.)*.0006103515625;
                return float2(dot(p,float2(.8,-.6)),dot(p,float2(.6,.8)))*1.19+float2(.43,.27)+warp;
            '''
        uv = graph._shader_math(m,'Tangent advection','FLOAT2',common,code,-700,0)
        connect(uv,'',sample,'UVs')


def macro_swell(m, kernels, pos, phase):
    """Three overlapping hex supports per octave; offsets never enter mip derivatives."""
    code = '''
        float2 sum = 0.;
        float2 uv = P.xy / 33670.;
        float2 turn = float2(.7944146,.6073758); // 37.4 degrees
        [unroll] for (int octave=0; octave<2; ++octave) {
            float2 axis = octave == 0 ? float2(1,0) : turn;
            float2 side = float2(-axis.y,axis.x);
            float2 q = float2(dot(uv,axis),dot(uv,side)) * (octave == 0 ? 1. : 1.7321);
            // Split an equilateral lattice at the short diagonal. Vertex
            // neighbourhoods form hexagons. Squared weights give zero slope
            // to a retiring neighbour, even at a cell boundary.
            float2 h = float2(q.x-q.y*.57735027,q.y*1.15470054)*1.618034;
            float2 cell = floor(h), f = frac(h);
            float flip = step(1.,f.x+f.y);
            float3 weights = float3(abs(1.-f.x-f.y),abs(f-flip));
            weights *= weights;
            weights *= rsqrt(dot(weights,weights));
            float2 slope = 0.;
            float2 dx=ddx(q), dy=ddy(q);
            float2 advected=q+float2(1.,-1.)*(T/120.);
            [unroll] for (int i=0; i<3; ++i) {
                float2 site=cell+(i==0 ? flip.xx : i==1 ? float2(1.-flip,flip) : float2(flip,1.-flip));
                float2 jitter=frac(float2(dot(site,float2(.75487767,.56984029)),
                                          dot(site,float2(-.61803399,.41421356)))+octave*.38196601);
                jitter=frac((jitter+19.19)*jitter.yx*23.17);
                float2 n=Texture2DSampleGrad(Swell,SwellSampler,advected+jitter,dx,dy).rg*2.-1.;
                slope+=weights[i]*n;
            }
            sum+=(axis*slope.x+side*slope.y)*(octave == 0 ? .82 : .57);
        }
        return sum;
    '''
    label = 'Stochastic hex macro swell'
    if label in kernels:
        kernels[label].set_editor_property('code',code)
        return kernels[label]
    texture = graph._tex_obj_param(m,'SwellNormal',load('/Game/Environment/Assets/Water/T_Water_Flow_N'),
                                   st.SAMPLERTYPE_NORMAL)
    return graph._shader_math(m,label,'FLOAT2',dict(P=pos,T=phase,Swell=texture),code,500,450)


def water(layout, motion):
    m = local_copy(CORE+'M_MurimWater', WATER)
    nodes = graph._iter_asset_expressions(m)
    # Preserve the original transmission, depth, RVT and foam branches.
    # Replace all legacy time taps, including the ripple layer, only on the copy.
    for node in nodes:
        if isinstance(node, ue.MaterialExpressionCollectionParameter) and str(node.get_editor_property('parameter_name')) == 'WindTime':
            node.set_editor_property('collection', motion)
            node.set_editor_property('parameter_name', 'PhaseSec')
    kernels = {n.get_editor_property('description'):n for n in nodes if isinstance(n,ue.MaterialExpressionCustom)}
    heave = kernels.get('Berth heave')
    if heave:
        # The local copy survives subsequent delta imports. Refresh the 84
        # heave centers and replace, rather than layer over, the old normals.
        heave.set_editor_property('code',wave_kernel(layout))
        old = kernels.get('Estuary slopes') or kernels['Pier divergence and step lap']
        pos,phase,flow,contact4,normal = mel.get_inputs_for_material_expression(m,old)[:5]
        common = dict(P=pos,T=phase,Flow=flow,C=contact4)
    else:
        pos = graph._node(m, ue.MaterialExpressionWorldPosition)
        area, = [n for n in nodes if isinstance(n, ue.MaterialExpressionVectorParameter)
                 and str(n.get_editor_property('parameter_name')) == 'FlowMapBoundsMinMax']
        uv = graph._shader_math(m, 'Contact UV', 'FLOAT2', {'P':pos,'BoundsXY':graph._append(m,area,'',area,'A')},
                                'return (P.xy-BoundsXY.xy)/(BoundsXY.zw-BoundsXY.xy);', -1000,-700)
        flow, = [n for n in nodes if isinstance(n,ue.MaterialExpressionTextureSampleParameter2D)
                 and str(n.get_editor_property('parameter_name'))=='FlowMap']
        flow.set_editor_property('texture',load(CITY+'Water/T_Shuangjin_WaterFlowMap'))
        flow.set_editor_property('mip_value_mode',ue.TextureMipValueMode.TMVM_MIP_LEVEL)
        connect(uv,'',flow,'UVs')
        contact = graph._tex_param(m,'ContactMap',load(CITY+'Water/'+batch.CONTACT),st.SAMPLERTYPE_LINEAR_COLOR,True)
        connect(uv,'',contact,'UVs')
        phase = graph._mpc_param(m,motion,'PhaseSec')
        args = {k:graph._mpc_param(m,motion,k) for k in ('Amp0','Amp1','Speed0','Speed1')}
        args.update(T=phase,P=pos,Flow=flow,Waves=graph._mpc_param(m,motion,'WaveParams'))
        heave = graph._shader_math(m,'Berth heave','FLOAT3',args,wave_kernel(layout),500,600)
        output(heave,mp.MP_WORLD_POSITION_OFFSET)
        normal = mel.get_material_property_input_node(m,mp.MP_NORMAL)
        common = dict(P=pos,T=phase,Flow=flow,C=graph._append(m,contact,'RGB',contact,'A'))
        advect(m,nodes,common)
    # XY = surface slopes, Z = aeration, W = ice. All time frequencies
    # close at 120 s. Keep CPU-matched geometric heave independent of LOD.
    code = '''
        float range=length(P-CameraWS);
        float fine=1.-smoothstep(12000.,28000.,range);
        float a=1.57079633*T, b=2.51327412*T;
        float2 f=normalize(Flow.rg*2.-1.+.00001), s=float2(-f.y,f.x);
        float2 p=P.xy;
        float2 swell=sin(p.yx*.00043+sin(p*.00071)+T*.05235988);
        float2 q=p+530.*swell+230.*sin(p*.00137+swell.yx*2.);
        float3 trains=sin(float3(dot(q,float2(.00421,.00137))+a,
            dot(q,float2(-.00215,.00711))-b,dot(q,float2(.00907,-.00539))+T*1.93731547));
        float2 waves=trains.x*float2(.028,.01)+trains.y*float2(-.009,.019)+trains.z*float2(.014,-.008);
        float lace=Macro.z;
        float phase=sin(dot(p,float2(.041,.026))+q.y*.005)+.72*sin(dot(p,float2(.009,-.061))+3.*lace);
        float wave=C.g*27.-b+phase*1.7+3.*lace;
        float2 grad=float2(ddx(C.g),ddy(C.g));
        float2 along=float2(dot(ddx(p),f),dot(ddy(p),f));
        float lee=saturate(.45+.55*dot(normalize(grad+.00001),normalize(along+.00001)));
        float nearPin=(1.-smoothstep(.08,1.,C.g))*C.a;
        float collar=(1.-smoothstep(.03,.21,C.g))*C.a;
        float lap=1.-smoothstep(.045,.19,C.r);
        float wash=sin(34.*C.r-a+phase);
        float crest=sin(wave+sin(dot(p,s)*.055+a));
        float2 eddy=s*crest+f*cos(wave*.5+phase);
        float2 contact=(nearPin*(.065+.18*lee)+.095*collar)*eddy+.155*lap*wash*f;
        float foam=saturate((.53*collar+.47*nearPin*lee)*smoothstep(-.37,.79,crest+.36*phase)
                            +lap*.43*smoothstep(.36,.94,wash))*(.12+.88*lace);
        float ice=max(Frost,Snow)*(1.-smoothstep(.065,.18,C.r+.054*phase+.13*N.x-.11*lace))*(.68+.32*lace);
        // Jittered drops. Max radius plus jitter fits inside the cell even
        // at full expansion; no clipped rings or synchronous restart.
        float2 grid=float2(dot(p,float2(.8,.6)),dot(p,float2(-.6,.8)))/57.;
        float3 h=frac(floor(grid).xyx*float3(.1031,.1030,.0973));
        h+=dot(h,h.yzx+33.33);
        h=frac((h.xxy+h.yzz)*h.zyx);
        float2 d=frac(grid)-.5+.32*(h.xy-.5);
        float t=frac(1.25*T+h.z);
        float ring=length(d)-.31*t;
        float pulse=(Rain>.01 ? Rain : 0.)*4.*t*(1.-t)*(1.-smoothstep(2400.,6100.,range));
        float impact=pulse*(1.-smoothstep(.008,.044,abs(ring)));
        float trough=pulse*(1.-smoothstep(.006,.036,abs(ring+.043)));
        float2 radial=normalize(float2(.8*d.x-.6*d.y,.6*d.x+.8*d.y)+.00001);
        float downstream=sin(dot(p,f)*.072-T*6.2831853+2.*lace+.8*sin(dot(p,s)*.033));
        float2 slope=Macro.xy*.135+fine*(N.xy*.81+(1.-.42*C.b)*waves+contact
                     +.042*downstream*f*Flow.b+.32*(impact-trough)*radial);
        return float4(slope*(1.-.78*ice),saturate(fine*foam*.77+.36*impact),ice);
    '''
    macro = macro_swell(m,kernels,pos,phase)
    if 'Estuary slopes' in kernels:
        waves = kernels['Estuary slopes']
        waves.set_editor_property('code',code)
    else:
        world = load(graph.MPC_PATH)
        params = dict(common,N=normal,Macro=macro,CameraWS=graph._node(m,ue.MaterialExpressionCameraPositionWS),
                      Rain=graph._mpc_param(m,world,'RainIntensity'),Snow=graph._mpc_param(m,world,'SnowCover'),
                      Frost=graph._mpc_param(m,world,'FrostLevel'))
        waves = graph._shader_math(m,'Estuary slopes','FLOAT4',params,code,1300,500)
        surface = graph._shader_math(m,'Reflection normal','FLOAT3',{'S':waves},
                                     'return normalize(float3(S.xy,1.));',1550,500)
        output(surface,mp.MP_NORMAL)
        base = mel.get_material_property_input_node(m,mp.MP_BASE_COLOR)
        if 'Leeward aeration' in kernels:
            base = mel.get_inputs_for_material_expression(m,base)[-1]
        # SingleLayerWater ignores the color at zero surface opacity.
        for prop,src,label,width,expr in (
                (mp.MP_BASE_COLOR,base,'Broken crests','FLOAT3','lerp(B,float3(.76,.87,.89),saturate(S.z*2.+S.w))'),
                (mp.MP_OPACITY,None,'Surface cover','FLOAT1','max(B,max(S.z,.95*S.w))'),
                (mp.MP_ROUGHNESS,None,'Rime roughness','FLOAT1','lerp(B,.63,max(S.z,S.w))')):
            data = dict(S=waves,B=src or mel.get_material_property_input_node(m,prop))
            output(graph._shader_math(m,label,width,data,'return '+expr+';',1500,700),prop)
        if 'Moonlit sky return' in kernels:
            connect(surface,'',kernels['Moonlit sky return'],'WaveN')
        for key in ('Pier divergence and step lap','Leeward aeration'):
            if key in kernels:
                mel.delete_material_expression(m,kernels[key])
    # Fade the inherited sky fill rather than painting over scene reflections.
    # Keep the same SingleLayerWater path, depth and frost inputs on both sheets.
    response = {
        'Moonlit sky return': '''float g=1.-saturate(dot(ViewWS,WaveN));
            return float3(.006,.012,.017)*(.25+.75*g*g)*MoonUp*Shore*(1.-Cover);''',
        'Broken crests': 'return lerp(B*float3(.35,.64,.44),float3(.76,.87,.89),saturate(S.z*1.45+S.w));',
        'Surface cover': 'return saturate(max(B*.46,max(S.z,.95*S.w)));',
        'Rime roughness': 'return lerp(min(B,.15),.51,saturate(max(.63*S.z,S.w)));',
    }
    for node in graph._iter_asset_expressions(m):
        if isinstance(node,ue.MaterialExpressionCustom):
            label = node.get_editor_property('description')
            if label in response:
                node.set_editor_property('code',response[label])
    if 'Contact lace' in kernels:
        packed = mel.get_inputs_for_material_expression(m,waves)[5]
        connect(macro,'',packed,'A')
        if 'Broad swell' in kernels:
            old_uv = kernels['Broad swell']
            for node in nodes:
                if isinstance(node,ue.MaterialExpressionTextureSample) and old_uv in mel.get_inputs_for_material_expression(m,node):
                    mel.delete_material_expression(m,node)
            mel.delete_material_expression(m,old_uv)
    else:
        # Use a separately advected alpha to break up the smooth distance
        # isolines, without adding another sampler state.
        coord = graph._shader_math(m,'Contact lace','FLOAT2',common,'''
            float2 q=P.xy*.00413;
            return q+.082*sin(q.yx*3.9+sin(q*1.63))-T*float2(9.,7.)/120.;
        ''',300,850)
        lace = graph._tex_sample(m,load('/Game/Environment/Assets/Water/T_Water_BoulderFoam_D'),st.SAMPLERTYPE_COLOR)
        connect(coord,'',lace,'UVs')
        connect(graph._append(m,macro,'',lace,'A'),'',waves,'Macro')
    finish(m)
    for kind in ('Estuary','Canal'):
        mi = instance(CITY+'Water/MI_Water_Shuangjin'+kind,m,{
            'FlowMap':load(CITY+'Water/T_Shuangjin_WaterFlowMap'), 'ContactMap':load(CITY+'Water/'+batch.CONTACT)},
            {'HarborShelter':.5, 'FlowCycleFrequency':.125, 'ShoreFoamStrength':.125,
             'NearRoughness':.0625,'FarDistanceRoughness':.1875,'WaterBaseSpecular':.5625},
            {'FlowMapBoundsMinMax':ue.LinearColor(-50400.,-50400.,50400.,50400.),
             'WaterScattering':ue.LinearColor(.0029296875,.01171875,.0068359375,1.),
             'WaterAbsorption':ue.LinearColor(.28125,.109375,.1640625,1.)})
        height = load(CORE+'RVT_Shuangjin_Height')
        mel.set_material_instance_runtime_virtual_texture_parameter_value(mi,'RiverbedHeight',height)
        if mel.get_material_instance_runtime_virtual_texture_parameter_value(mi,'RiverbedHeight') != height:
            raise RuntimeError(f'{kind}: rejected local riverbed RVT')
        mel.update_material_instance(mi)
        batch.save(mi)


def pbr_types():
    return (('D',st.SAMPLERTYPE_COLOR),('N',st.SAMPLERTYPE_NORMAL),('ORM',st.SAMPLERTYPE_MASKS))


def weather_slab(m, fn, metal=None, basin=None, snow=False):
    """Parameter-blend dry, water and ice before Substrate closure packing.

    UE 5.8's second specular lobe alone switches even a constant slab from
    259 to 1058 SM6 instructions. Match the blended GGX alpha (roughness²)
    instead. Keep the local MF's snow glints, shelter, film IOR and normals.
    """
    def channel(pin):
        return graph._mask(m, fn, pin, r=True)
    coat = channel('OutWaterCoatWeight')
    inputs = {'Dry':channel('OutRoughness'), 'Film':channel('OutWaterCoatRoughness'),
              'Coverage':coat, 'Glints':channel('OutSparkle')}
    code = '''
        float alpha = lerp(Dry*Dry, Film*Film, .72*Coverage);
        alpha = lerp(alpha, .015*.015, .88*Glints);
    '''
    if basin is not None:
        # Paved details use their own joint relief rather than duplicating
        # the Landscape's two rain-normal fields. Dry coverage gates both.
        inputs.update(Bed=basin, Fill=graph._mpc_param(m,load(graph.MPC_PATH),'PuddleFill'),
                      Up=graph._node(m,ue.MaterialExpressionVertexNormalWS))
        code += 'alpha=lerp(alpha,.015*.015,saturate(Bed*Fill*Coverage)*saturate(10.*Up.z-9.));'
    base, pin = fn, 'OutBaseColor'
    if basin is not None:
        # Wetness is continuous through drying. Dew darkens polished stone at
        # Night without manufacturing rain, runoff or puddles on a clear day.
        world = load(graph.MPC_PATH)
        film = graph._shader_math(m,'Exposed stone water film','FLOAT1',{
            'Wet':graph._mpc_param(m,world,'Wetness'),'Night':graph._mpc_param(m,world,'UrbanLightWeight'),
            'Face':inputs['Up'],'Exposure':channel('OutExposure'),'Bed':basin},'''
            float horizontal=saturate((Face.z-.35)/.35);
            return saturate(Exposure*horizontal*max(Wet, Night*Bed*.72));
        ''',470,520)
        base = graph._mul(m,fn,pin,graph._lerp(m,graph._const(m,1.),'',graph._const(m,.48),'',film))
        pin = ''
        inputs['WetFilm'] = film
        code += 'alpha=lerp(alpha,.095*.095,smoothstep(.0,.94,WetFilm));'
    if snow:
        # The stitched awning grids are wound from the underside. VertexNormalWS
        # is unflipped on a backface even though its lit world normal faces up.
        face = (graph._node(m,ue.MaterialExpressionTwoSidedSign) if m.get_editor_property('two_sided')
                else graph._const(m,1.))
        cover = graph._shader_math(m,'W07 exposed clay and canvas','FLOAT1',{
            'Up':graph._node(m,ue.MaterialExpressionVertexNormalWS), 'Exposure':channel('OutExposure'),
            'Facing':face,'Snow':graph._mpc_param(m,load(graph.MPC_PATH),'SnowCover')},
            'return saturate(Snow)*saturate((Facing*Up.z-.35)/.35)*Exposure;',460,640)
        base = graph._lerp(m,base,pin,graph._const3(m,.86,.89,.94),'',cover)
        pin = ''
        inputs.update(Cover=cover)
        code += 'alpha=lerp(alpha,.28*.28,Cover);'
    rough = graph._shader_math(m,'Weather GGX alpha','FLOAT1',inputs,code+'return sqrt(saturate(alpha));',700,480)
    f0 = graph._lerp(m,graph._const3(m,.04,.04,.04),'',graph._const3(m,.02,.02,.02),'',coat)
    slab = graph._node(m,ue.MaterialExpressionSubstrateSlabBSDF)
    if metal is None:
        connect(base,pin,slab,'Diffuse Albedo')
    else:
        diffuse = graph._mul(m,base,pin,graph._one_minus(m,metal))
        connect(diffuse,'',slab,'Diffuse Albedo')
        f0 = graph._lerp(m,f0,'',base,pin,metal)
    connect(f0,'',slab,'F0')
    connect(fn,'OutNormal',slab,'Normal')
    connect(rough,'',slab,'Roughness')
    return slab


def build_landscape(mf):
    for suffix in ('Surface','Height'):
        load(CORE+'RVT_Shuangjin_'+suffix)
    m = material(batch.MASTER_ROOT+'M_MurimShuangjinLandscape')
    graph._set_usage(m,'MATUSAGE_LANDSCAPE')
    coords = graph._node(m,ue.MaterialExpressionLandscapeLayerCoords)
    coords.set_editor_property('mapping_scale',5.)
    layers = []
    for key in LAYERS:
        layer = ue.LayerBlendInput()
        layer.set_editor_property('layer_name',key)
        layer.set_editor_property('blend_type',ue.LandscapeLayerBlendType.LB_HEIGHT_BLEND)
        layer.set_editor_property('preview_weight',float(key=='CanalFlagstone'))
        layers.append(layer)
    blends = [graph._node(m,ue.MaterialExpressionLandscapeLayerBlend) for _ in range(4)]
    for blend in blends:
        blend.set_editor_property('layers',layers)
    for key,tile in LAYERS.items():
        for blend,(suffix,sampler) in zip(blends,pbr_types()):
            sample = graph._tex_sample(m,load(CITY+'Ground/T_ShuangjinGround_'+tile+'_'+suffix),sampler)
            connect(coords,'',sample,'UVs')
            connect(sample,'RGB',blend,'Layer '+key)
            if suffix=='D':
                connect(sample,'A',blends[3],'Layer '+key)
                for target in blends:
                    connect(sample,'A',target,'Height '+key)
    base,normal,orm,relief = blends
    normal = graph._norm(m,normal)
    rough = graph._mask(m,orm,'',g=True)
    rvt = graph._node(m,ue.MaterialExpressionRuntimeVirtualTextureOutput)
    pos = graph._node(m,ue.MaterialExpressionWorldPosition)
    for src,pin in ((base,'BaseColor'),(rough,'Roughness'),(normal,'Normal'),(graph._mask(m,pos,'',b=True),'WorldHeight')):
        connect(src,'',rvt,pin)
    puddle = graph._tex_sample(m,load(CITY+'Ground/T_Shuangjin_Mask_Puddle'),st.SAMPLERTYPE_LINEAR_GRAYSCALE,True)
    uv = graph._shader_math(m,'Landscape vertex centres','FLOAT2',{'P':pos},'return (P.xy+50450.)/100900.;',-500,200)
    connect(uv,'',puddle,'UVs')
    basin = graph._shader_math(m,'Dressed paving beds','FLOAT1',{'H':relief,'Basin':puddle},
                               'return Basin.r*smoothstep(.39,.54,H)*(1.-smoothstep(.57,.69,H))*.54;',100,560)
    fn = graph._call_weather_fn(m,mf,base,'',rough,'',normal,'',enable_puddles=True,puddle_mask_node=basin,
                                snow_scale_node=graph._const(m,0.),wet_rough_min_node=graph._const(m,.19))
    output(weather_slab(m,fn,basin=basin,snow=True),mp.MP_FRONT_MATERIAL)
    output(graph._mask(m,orm,'',r=True),mp.MP_AMBIENT_OCCLUSION)
    finish(m)


def sway(m, world, motion, fabric):
    inputs = {'P':graph._node(m,ue.MaterialExpressionWorldPosition),
              'T':graph._mpc_param(m,motion,'PhaseSec'), 'Gust':graph._mpc_param(m,motion,'Gust012'),
              'Wind':graph._mpc_param(m,world,'WindStrength'), 'Direction':graph._mpc_param(m,world,'WindDirection'),
              'Wet':graph._mpc_param(m,world,'Wetness'), 'Indoor':scalar(m,'ShelteredInterior',3),
              'Turns':variation(m,'PhaseTurns',2), 'Weights':graph._node(m,ue.MaterialExpressionVertexColor)}
    if fabric:
        code = '''
        float freeEnd=Weights.r*(1.-.45*Wet*Weights.b);
        float phase=6.2831853*(T*43./120.+Turns+Weights.g);
        float offset=freeEnd*(Wind+Gust.x)*3.8*(sin(phase)+.22*sin(phase*3.+P.z*.03));
        '''
    else:
        inputs['Pivot'] = graph._node(m,ue.MaterialExpressionActorPositionWS)
        inputs['Swing'] = scalar(m,'LanternSwing')
        code = '''
        float freeEnd=Swing>1.5 ? Weights.r*(1.-.45*Wet*Weights.b) : saturate((Pivot.z-P.z)/90.);
        float offset=saturate(Swing)*freeEnd*(Wind+Gust.y)*3.5*sin(6.2831853*(T*31./120.+Turns+Weights.g));
        '''
    code += 'return float3(Direction.xy*offset*(1.-saturate(Indoor)),0.);'
    output(graph._shader_math(m,'Weighted suspension','FLOAT3',inputs,code,600,800),mp.MP_WORLD_POSITION_OFFSET)


def emission(m, world, motion, family, albedo):
    if family == 'WindowGlow':
        mask = graph._mask(m,albedo,'A',r=True)
        # CPD[1] carries the raw six-bit lot mask. Split by floor and
        # frontage half in object space, not by a moving screen-space hash.
        local = graph._node(m,ue.MaterialExpressionTransformPosition)
        local.set_editor_property('transform_source_type',ue.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_WORLD)
        local.set_editor_property('transform_type',ue.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_LOCAL)
        connect(graph._node(m,ue.MaterialExpressionWorldPosition),'',local,'')
        mask = graph._shader_math(m,'Lit window mask','FLOAT1',{
            'Paper':mask,'Bits':variation(m,'WindowLitMask',1),'Pos':local},'''
            uint bit=(uint)clamp(floor(Pos.z/360.),0.,2.)*2u+uint(Pos.x>0.);
            return Paper*float((uint(round(Bits))>>bit)&1u);
        ''',600,180)
        tint = (14.,4.125,.875,1.)
    else:
        texture = load(CITY+'Lighting/T_Light_LanternEmissive_MSK')
        mask = graph._mask(m,graph._tex_sample(m,texture,st.SAMPLERTYPE_MASKS,clamp=True),'',r=True)
        # 12.5 cd/m² source behind the oiled paper. Keep the warm and
        # cool channels apart through the ACES shoulder, not an RGB white.
        tint = (38.,6.125,.375,1.)
    return graph._shader_math(m,'Paper transmission','FLOAT3',{
        'Amber':graph._vector_param(m,'BaseWarmAmber',tint),'Weight':graph._mpc_param(m,world,'UrbanLightWeight'),
        'MaskValue':mask,'T':graph._mpc_param(m,motion,'PhaseSec'),'Turns':variation(m,'PhaseTurns',2),
        'Paper':albedo,'Coord':graph._node(m,ue.MaterialExpressionTextureCoordinate)},
        'return Amber.rgb*MaskValue*Weight*' + ('(.60+.22*Turns)*(.55+.45*Paper.g);' if family=='WindowGlow' else
        '''(.96+.04*sin(6.2831853*(T*46./120.+Turns))) *
           lerp(1.,(.08+.92*pow(saturate(MaskValue),4.))*saturate(.17+1.2*Paper.g)*
           (.54+.46*smoothstep(.10,.31,abs(frac(Coord.y*15.)-.5))),step(Coord.x,.5));'''),900,200)


def cloth_overlay(m, maps):
    # Only the 18 stall assemblies carry BazaarCloth UV1. Unrelated fabric
    # without a second channel must not accidentally sample UV0 as UV1.
    uv = graph._node(m,ue.MaterialExpressionTextureCoordinate)
    uv.set_editor_property('coordinate_index',1)
    use = graph._shader_math(m,'LD2 trim sentinel','FLOAT1',{'Trim':uv,'Enabled':scalar(m,'UseBazaarCloth')},
                             'return Trim.x>0. ? Enabled : 0.;',-550,50)
    for index,(suffix,sampler) in enumerate(pbr_types()):
        cloth = graph._tex_sample(m,load(CITY+'Connectives/T_SJ_BazaarCloth_'+suffix),sampler)
        cloth.set_editor_property('sampler_source',ue.SamplerSourceMode.SSM_FROM_TEXTURE_ASSET)
        connect(uv,'',cloth,'UVs')
        maps[index] = graph._lerp(m,maps[index],'RGB',cloth,'RGB',use)
    return use


# Keep all three source slots and their LOD0 bindings. On the two shared
# instances below, rigid LOD1/2 triangles can select the same textures with
# a flat corner tag. This saves two draw submissions per complete section set.
PROP_SECTIONS = {
    'Architecture':('TradeClamp','TimberWrap','StreetDressingClamp'),
    'InteriorProp':('HouseholdClampDry','FurnitureWoodWrapDry','TextilesCeramicsClampDry'),
}
PROP_SWITCH = 'UsePropSections'


def section_sample_code(suffix):
    # LOD0 and unpacked draws have no tags. Keep the extra texture reads
    # inside the branches, with gradients evaluated before lanes diverge.
    decode = 'UnpackNormalMap(value)' if suffix=='N' else 'value'
    return '''
        float2 dx = ddx(UV) * View.MaterialTextureDerivativeMultiply;
        float2 dy = ddy(UV) * View.MaterialTextureDerivativeMultiply;
        [branch] if (!any(Tags)) return Base.rgb;
        float4 value;
        [branch] if (Tags.x > .5)
            value = Texture2DSampleGrad(Wood, WoodSampler, UV, dx, dy);
        else
            value = Texture2DSampleGrad(Trim, TrimSampler, UV, dx, dy);
        return ''' + decode + '.rgb;'


def section_maps(m, family, maps):
    if not batch.CITY_SURFACES or family not in PROP_SECTIONS:
        return maps
    attr = graph._node(m,ue.MaterialExpressionVertexColor)
    opacity = graph._mask(m,attr,'A',r=True)
    # Black, red and green label whole faces. White (no color buffer) and
    # painted wind weights on other users of the instance select the base.
    codes = graph._shader_math(m,'Rigid prop section','FLOAT2',{'V':attr,'Coverage':opacity},
        'return step(.999, Coverage) * step(.999, V.rg - V.gr - V.bb);',-600,0)
    uv = graph._node(m,ue.MaterialExpressionTextureCoordinate)
    merged = []
    for (suffix,kind),base in zip(pbr_types(),maps,strict=True):
        inputs = {'Base':base,'UV':uv,'Tags':codes}
        for label,slot in zip(('Wood','Trim'),PROP_SECTIONS[family][1:],strict=True):
            folder,plate = PLATES[slot.removesuffix('Dry')].split('/')
            tex = load(CITY+folder+'/T_'+plate+'_'+suffix)
            node = graph._node(m,ue.MaterialExpressionTextureObject)
            node.set_editor_property('texture',tex)
            node.set_editor_property('sampler_type',kind)
            inputs[label] = node
        selected = graph._shader_math(m,'Tagged prop '+suffix,'FLOAT3',inputs,section_sample_code(suffix),-300,0)
        sw = graph._node(m,ue.MaterialExpressionStaticSwitchParameter)
        sw.set_editor_property('parameter_name',PROP_SWITCH)
        sw.set_editor_property('default_value',False)
        connect(selected,'',sw,'True')
        connect(base,'RGB',sw,'False')
        merged.append(sw)
    return merged


def urban_master(family, world, motion, mf, defaults):
    m = material(batch.MASTER_ROOT+'M_Murim'+family)
    maps = []
    for suffix,sampler in pbr_types():
        n = graph._tex_param(m,suffix,defaults[suffix],sampler)
        n.set_editor_property('sampler_source',ue.SamplerSourceMode.SSM_FROM_TEXTURE_ASSET)
        maps.append(n)
    fabric = family=='StreetFabric'
    raw = maps[0]
    alpha = graph._mask(m,raw,'A',r=True)
    if fabric:
        m.set_editor_property('two_sided',True)
        alpha = graph._lerp(m,alpha,'',graph._const(m,1.),'',cloth_overlay(m,maps))
    albedo, normal, orm = section_maps(m,family,maps)
    ao = graph._mask(m,orm,'',r=True)
    roughness = graph._mask(m,orm,'',g=True)
    inputs = {'ColorIn':albedo,'Variation':variation(m,'Variation',0),'Wear':variation(m,'Wear',2),
              'P':graph._node(m,ue.MaterialExpressionWorldPosition),'Capillary':scalar(m,'Capillary'),
              'Runoff':graph._mpc_param(m,motion,'Runoff01')}
    code = '''
        float3 timber=ColorIn*lerp(float3(.96,.97,1.),float3(1.04,1.01,.95),Variation);
        timber *= 1.-.13*Wear;
        timber *= 1.-(.34+.12*Runoff)*Capillary*(1.-smoothstep(-6.,45.,P.z));
    '''
    if family == 'CoastalBank':
        # Existing protected meadow MI has Capillary=0. Retain its distant grade.
        m.set_editor_property('two_sided',True)
        code += '''
            float2 p=P.xy*.0012;
            float grove=.5+.25*sin(p.x*.47+p.y*.72)+.25*sin(p.y*1.35-p.x*.94);
            float3 foliage=lerp(float3(.045,.103,.057),float3(.18,.242,.088),grove);
            if(Capillary<.5) timber=lerp(float3(.29,.225,.15),foliage,smoothstep(75.,550.,P.z))*(.65+ColorIn.g*2.);
        '''
    base = graph._shader_math(m,'Salt line and finish','FLOAT3',inputs,code+'return timber;',100,-300)
    roof = family == 'RoofTile'
    wet = family in ('Architecture','CoastalBank')
    # W07 owns the exposed-cover slope test; do not double-build the
    # inherited soft snow colour on those surfaces.
    controls = graph._shader_math(m,'Tile beds and worn edges','FLOAT2',{
        'H':alpha,'Cavity':ao,'Stone':scalar(m,'Paving')},
        'return float2(0.,0.);' if roof or fabric or not wet else
        'return float2(0.,Stone*saturate(.76+.24*(1.-Cavity)-.38*smoothstep(.56,.86,H)));',100,560)
    fn = graph._call_weather_fn(m,mf,base,'',roughness,'',normal,'',
        snow_scale_node=graph._mask(m,controls,'',r=True),wet_rough_min_node=graph._const(m,.24 if roof else .19))
    basin = graph._mask(m,controls,'',g=True) if wet else None
    slab = weather_slab(m,fn,graph._mask(m,orm,'',b=True),basin,roof or fabric or wet)
    if family in ('InteriorProp','Architecture'):
        # Small albedo-proportional return in dry rooms. No independent glow
        # on an outside wall, no emission on wet stone under an open sky.
        bounce = graph._shader_math(m,'Interior diffuse return','FLOAT3',{
            'Light':graph._mpc_param(m,world,'UrbanLightWeight'),'Dry':scalar(m,'bIsInteriorDry'),
            'Wood':albedo,'Room':scalar(m,'ShelteredInterior',3)},
            'return Wood*max(Dry,Room)*lerp(float3(.36,.27,.19),float3(.21,.12,.055),Light);',650,350)
        connect(bounce,'',slab,'Emissive Color')
    if family in ('WindowGlow','LanternEmissive'):
        connect(emission(m,world,motion,family,albedo),'',slab,'Emissive Color')
    if family in ('LanternEmissive','Fixture','StreetFabric'):
        sway(m,world,motion,family=='StreetFabric')
    if family == 'StreetFabric':
        m.set_editor_property('blend_mode',ue.BlendMode.BLEND_MASKED)
        output(alpha,mp.MP_OPACITY_MASK)
    output(slab,mp.MP_FRONT_MATERIAL)
    if fabric:
        ao = graph._mul(m,ao,'',graph._node(m,ue.MaterialExpressionVertexColor),'A')
    output(ao,mp.MP_AMBIENT_OCCLUSION)
    return finish(m)


def binding(row, slot):
    if slot == 'WaterWrap':
        return CITY+'Water/MI_Water_Shuangjin'+row['category'], None, None, None
    dry = slot.endswith('Dry')
    key = slot.removesuffix('Dry')
    # The sanctuary's tide scrolls are modeled relief with wrapping UVs,
    # not the four clamped CarvedRelief bands. Keep their carved silhouettes.
    if row['category']=='HarborShrine' and key=='StoneWrap':
        key = 'LimestoneWrap'
    folder,plate = PLATES[key].split('/')
    family = {'RoofTileWrap':'RoofTile','LatticeClamp':'WindowGlow','WharfTimberWrap':'CoastalBank',
              'CanalMasonryWrap':'CoastalBank','LanternFixturesClamp':'Fixture',
              'LanternEmissiveClamp':'LanternEmissive'}.get(key,'InteriorProp' if dry else 'Architecture')
    swing = {'StreetLantern':1, 'LanternGarland':2}.get(row['category'],0)
    if row.get('fabric') and key in ('StreetDressingClamp','VesselsCanvasClamp','BazaarClothClamp'):
        family = 'StreetFabric'
    exposed = (family=='RoofTile' or row['pivot']=='Waterline' or row['artId']=='ART-024' and not dry or
               row['id'].endswith('SignalTower_Int'))
    if exposed:
        dry = False
    suffix = '_Exposed' if exposed else '_Dry' if dry else ''
    overlay = family=='StreetFabric' and row['category']=='Stall'
    if overlay:
        suffix += '_LD2'
    if swing:
        suffix += '_Swing' if swing==1 else '_Garland'
    shop_light = family=='LanternEmissive' and row['category']=='InteriorLamp'
    if shop_light:
        suffix += '_Shop'
    name = 'MI_SJ_'+family+'_'+key+suffix
    values = {'bIsInteriorDry':float(dry),'ForceExposed':float(exposed), 'Capillary':float(family=='CoastalBank')}
    if family in ('Architecture','CoastalBank'):
        values['Paving'] = float(key in ('StoneWrap','CurvedFlagstoneClamp','LimestoneWrap','CanalMasonryWrap'))
    if family=='StreetFabric':
        values['UseBazaarCloth'] = float(overlay)
    if family in ('Fixture','LanternEmissive'):
        values['LanternSwing'] = float(swing)
    return CITY+folder+'/'+name, family, CITY+folder+'/T_'+plate, values


def audit_atlases(meshes):
    counted = [r for _,_,r in meshes.values() if r['counted']]
    paths = {binding(r,slot)[0] for r in counted for slot in r['slots']}
    if len(counted)!=batch.sj.EXPECTED_COUNTED or len(paths)>24:
        raise ValueError(f'Prop atlas budget: {len(counted)} objects, {len(paths)} instances')
    return len(paths)


def urban_instances(meshes, world, motion, mf):
    masters, instances = {}, {}
    requests = [(row,slot) for _,_,row in meshes.values() for slot in row['slots']]
    for row,slot in requests:
        path,family,plate,values = binding(row,slot)
        if path in instances:
            continue
        if not family:
            instances[path] = load(path)
            continue
        maps = {k:load(plate+'_'+k) for k,_ in pbr_types()}
        if family not in masters:
            masters[family] = urban_master(family,world,motion,mf,maps)
        # Linear luminance before mask: shop papers ~12, street papers ~19 cd/m².
        colors = {'BaseWarmAmber':ue.LinearColor(29.,5.25,.5,1.)} if path.endswith('_Shop') else None
        instances[path] = instance(path,masters[family],maps,values,colors)
    if set(masters) != set(batch.MASTERS)-{'ShuangjinLandscape'}:
        raise RuntimeError('Incomplete city master coverage')
    return instances


# UE's LOD rebuild welds different half-precision UVs at coincident
# positions on these cloth seams. Keep their original render buffers.
PROP_UV_SEAMS = frozenset({
    'SM_Trade_Domestic_15','SM_Trade_Domestic_23',
    'SM_Trade_Sign_03','SM_Trade_Sign_18','SM_Trade_Sign_38',
})


def prop_section_slots(row, family):
    # Fabric uses its own wind, alpha and roughness. Only the timber
    # and fittings are rigid. Lettering always keeps a separate draw.
    return PROP_SECTIONS[family][:2] if row.get('fabric') else PROP_SECTIONS[family]


def prop_section_family(row):
    if row['category']=='Garden' or row['id'] in PROP_UV_SEAMS:
        return None
    if row['artId']=='ART-026':
        family = 'InteriorProp'
    elif row['artId']=='ART-027' and row['id'].startswith('SM_Trade_'):
        family = 'Architecture'
    else:
        return None
    expected = set(PROP_SECTIONS[family])
    if row['category'] in ('Sign', 'CrestSign'):
        expected.add('LetteringClamp')
    if set(row['slots'])!=expected or len(row['slots'])!=len(expected):
        return None
    # A shared pass must never cross an exposure, wetness or shader boundary.
    bindings = [binding(row,s) for s in prop_section_slots(row,family)]
    if any(f!=family or values!=bindings[0][3] for _,f,_,values in bindings):
        raise ValueError(f"{row['id']}: incompatible material sections")
    return family


def enable_prop_sections(meshes, repair):
    """Upgrade only city-local materials. Reopening is strictly read-only."""
    targets = {}
    for _,_,row in meshes.values():
        family = prop_section_family(row)
        if family:
            path = binding(row,PROP_SECTIONS[family][0])[0]
            if targets.setdefault(family,path)!=path:
                raise ValueError(f'{family}: conflicting shared prop instances')
    for family,path in targets.items():
        master = load(batch.MASTER_ROOT+'M_Murim'+family)
        mi = load(path)
        if mi.get_editor_property('parent')!=master:
            raise ValueError(f'{path}: wrong prop master')
        # Migrate existing switches that still sample every atlas before lerping.
        kernels = {n.get_editor_property('description'):n.get_editor_property('code')
                   for n in graph._iter_asset_expressions(master) if isinstance(n,ue.MaterialExpressionCustom)}
        if (PROP_SWITCH not in {str(n) for n in mel.get_static_switch_parameter_names(master)} or
                any(kernels.get('Tagged prop '+k)!=section_sample_code(k) for k,_ in pbr_types())):
            if not repair:
                raise ValueError(f'{path}: run sj-rebind before assembly')
            defaults = {k:mel.get_material_default_texture_parameter_value(master,k) for k,_ in pbr_types()}
            urban_master(family,load(graph.MPC_PATH),load(CLOCK),load(WEATHER),defaults)
        enable = not mel.get_material_instance_static_switch_parameter_value(mi,PROP_SWITCH)
        if enable:
            if not repair:
                raise ValueError(f'{path}: section selection disabled')
            graph._set_static_switch(mi,PROP_SWITCH,True)
            mel.update_material_instance(mi)
            if not mel.get_material_instance_static_switch_parameter_value(mi,PROP_SWITCH):
                raise ValueError(f'{path}: failed to enable section selection')
        # The default master permutation compiles out the tagged samples.
        # Check the actual packed shader on upgrade and serialized readback.
        stats(mi)
        if enable:
            batch.save(mi)


def section_ids(data):
    _,ids,valid = ue.GeometryScript_Materials.get_all_triangle_material_i_ds(data)
    if not valid:
        raise ValueError('Missing material IDs')
    return list(ue.GeometryScript_List.convert_index_list_to_array(ids))


def pack_prop_lods(mesh, row, slots, data, repair):
    family = prop_section_family(row)
    if not family:
        return 0
    label = row['id']
    order = [slots.index(s) for s in prop_section_slots(row,family)]
    colors = ((0.,0.,0.,1.),(1.,0.,0.,1.),(0.,1.,0.,1.))[:len(order)]
    queries = ue.GeometryScript_MeshQueries
    packed,changed = 0,False
    for lod in (1,2):
        batch.read_lod(mesh,lod,data)
        ids = section_ids(data)
        original = Counter(ids)
        # A reduction can already have dropped a source section. Leave
        # incomplete sets alone instead of shifting their material IDs.
        writing = set(order)<=original.keys()
        if writing:
            if not repair or (queries.get_has_vertex_colors(data) and not row.get('fabric')):
                raise ValueError(f'{label} LOD{lod}: unexpected source sections or paint')
            for slot,rgba in zip(order,colors,strict=True):
                _,faces = ue.GeometryScript_MeshSelection.select_mesh_elements_by_material_id(data,slot)
                ue.GeometryScript_VertexColors.set_mesh_selection_vertex_color(
                    data,faces,ue.LinearColor(*rgba),ue.GeometryScriptColorFlags(),True)
                if slot!=order[0]:
                    ue.GeometryScript_Materials.remap_material_i_ds(data,slot,order[0])
            batch.bake_lod(mesh,lod,data)
            batch.read_lod(mesh,lod,data)
            ids = section_ids(data)
            changed = True
        elif len(original)==2 and len(order)==len(slots)==3 and not queries.get_has_vertex_colors(data):
            continue
        if (order[0] not in ids or set(order[1:]).intersection(ids)
                or not queries.get_has_vertex_colors(data)):
            raise ValueError(f'{label} LOD{lod}: lost prop faces or palette')
        decoded = Counter()
        for i,slot in enumerate(ids):
            if slot!=order[0]:
                decoded[slot] += 1
                continue
            _,a,b,c,valid = queries.get_triangle_vertex_colors(data,i)
            tag = (a.r,a.g,a.b,a.a)
            if not valid or a!=b or a!=c or tag not in colors:
                raise ValueError(f'{label} LOD{lod} face {i}: invalid or interpolated material ID')
            decoded[order[colors.index(tag)]] += 1
        if set(decoded)!=set(range(len(slots))) or (writing and original!=decoded):
            raise ValueError(f'{label} LOD{lod}: material distribution changed')
        packed += 1
    if changed:
        batch.save(mesh)
    return packed


def bind_meshes(meshes, instances=None):
    ue.log(f'[SJ] shared atlases={audit_atlases(meshes)}/24 for {batch.sj.EXPECTED_COUNTED} variants')
    packed = 0
    if batch.CITY_SURFACES:
        enable_prop_sections(meshes,instances is not None)
    conflicts = []
    scratch = ue.DynamicMesh()
    for number, (name, (item,nanite,row)) in enumerate(sorted(meshes.items())):
        if number and number % 32 == 0:
            ue.SystemLibrary.collect_garbage()
        asset = load(item.ue_package_dir+'/'+name)
        slots = batch.legacy.get_static_mesh_slot_names(asset)
        targets = [binding(row,slot)[0] for slot in slots]
        if instances is not None and any(asset.get_material(i)!=instances[p] for i,p in enumerate(targets)):
            bindings = list(asset.get_editor_property('static_materials'))
            for slot,path in zip(bindings,targets,strict=True):
                slot.set_editor_property('material_interface',instances[path])
            asset.set_editor_property('static_materials',bindings)
            batch.save(asset)
        targets = [p+'.'+p.rsplit('/',1)[-1] for p in targets]
        try:
            batch.tune_reduction(asset, row, nanite, scratch, instances is not None)
            if batch.CITY_SURFACES and not nanite:
                packed += pack_prop_lods(asset,row,slots,scratch,instances is not None)
            batch.sj.validate_editor_readback(asset,row=row,materials=targets)
        except ValueError as exc:
            ue.log_warning(f'[SJ] BIND CONFLICT {exc}')
            conflicts.append(name)
            continue
        if instances is None:
            hulls,_ = batch.geometry(row)
            batch.check_mesh(asset,item,nanite,row,hulls)
    if conflicts:
        raise RuntimeError(f'Binding/readback failed for {len(conflicts)} meshes: {conflicts}')
    batch.check_windows(meshes)
    ue.log(f'[SJ] {packed} prop LODs with shared rigid sections verified')
    ue.log(f'[SJ] {len(meshes)} mesh bindings verified')
    scratch.reset()
    ue.SystemLibrary.collect_garbage()


def system(path,kind,primary,cap,secondary=None):
    if not batch.owned(path):
        raise ValueError(path)
    batch.audit_dirty()  # Native builder saves the system package itself.
    asset = ue.MurimVfxBuilderLibrary.build_weather_niagara_system(path,kind,primary,secondary,cap)
    if not isinstance(asset,ue.NiagaraSystem) or asset.get_path_name().split('.')[0] != path:
        raise RuntimeError(f'Native Niagara build failed: {kind}')
    batch.save(asset)
    ue.log(f'[SJ] Niagara {path} {kind} cap={cap}')


def local_sprites():
    # The shared weather sprite applies a roof clip and long near fade. Both
    # are wrong for steam and incense. Containment lives in the native local
    # spawn/update module, not a camera mask. Use its own premultiplier here.
    m = material(MOTION+'M_SJ_SourceSprite')
    m.set_editor_property('blend_mode',ue.BlendMode.BLEND_TRANSLUCENT)
    m.set_editor_property('shading_model',ue.MaterialShadingModel.MSM_UNLIT)
    m.set_editor_property('two_sided',True)
    graph._set_usage(m,'MATUSAGE_NIAGARA_SPRITES')
    color = graph._node(m,ue.MaterialExpressionParticleColor)
    plate = graph._tex_param(m,'SourcePlate',load(VFX+'T_VFX_MistWisp_D'),st.SAMPLERTYPE_COLOR,True)
    coord = graph._node(m,ue.MaterialExpressionTextureCoordinate)
    leaf = scalar(m,'Leaf')
    uv = graph._shader_math(m,'Leaf quadrant','FLOAT2',{'UV':coord,'Leaf':leaf},
                            'return lerp(UV,.5*UV,Leaf);',-100,0)
    connect(uv,'',plate,'UVs')
    # Also tint surviving particles across a skip before the next spawn.
    hue = graph._shader_math(m,'Seasonal flotsam','FLOAT3',{
        'D':plate,'Leaf':leaf,'Season':graph._mpc_param(m,load(graph.MPC_PATH),'SeasonIndex')},
        'return lerp(D,D.r*float3(.46,.62,.33),Leaf*saturate(abs(Season-2.)));',100,120)
    output(graph._mul(m,hue,'',color,'RGB'),mp.MP_EMISSIVE_COLOR)
    alpha = graph._shader_math(m,'Mist and runoff opacity','FLOAT1',{
        'Alpha':graph._mask(m,plate,'A',r=True),'Gain':scalar(m,'SourceGain'),
        'Fade':graph._mask(m,color,'A',r=True)},'return saturate(Alpha*Fade*Gain);',100,220)
    output(alpha,mp.MP_OPACITY)
    finish(m)
    result = {}
    for key,stem in (('Mist','MistWisp'),('SunlitMote','SunlitMote'),('Rain','RainStreak'),('AutumnLeaf','AutumnLeaf')):
        result[key] = instance(MOTION+'MI_SJ_'+stem,m,{'SourcePlate':load(VFX+'T_VFX_'+stem+'_D')},
                               {'Leaf':float(key=='AutumnLeaf'), 'SourceGain':{'Mist':2.25,'Rain':2.}.get(key,1.)})
    result['RainRipple'] = load(VFX+'MI_VFX_RainRipple')
    return result


def street_weather_sprites():
    # The valley fades everything closer than 4.8–5.2 m. Retain its depth
    # fade, shelter clip and MPC gates, but make the near side of a 3 m
    # alley visible. Do not change the valley's own preset materials.
    master = local_copy(VFX+'M_MurimVfxSprite',MOTION+'M_SJ_WeatherSprites')
    tap, = [n for n in graph._iter_asset_expressions(master)
            if isinstance(n,ue.MaterialExpressionTextureSample) and n.get_editor_property('texture')
            and n.get_editor_property('texture').get_name()==batch.DRY]
    tap.set_editor_property('texture',load(batch.DRY_PATH))
    mel.recompile_material(master)
    stats(master)
    batch.save(master)
    result = {}
    for name,(_,sprite,_) in OUTDOOR.items():
        parent = load(VFX+'MI_VFX_'+sprite)
        mi = local_copy(parent.get_path_name().split('.')[0],MOTION+'MI_SJ_Weather_'+sprite)
        mel.set_material_instance_parent(mi,master)
        if sprite in ('Rain','Snow'):
            values = {'NearFadeStartCm':55.,'NearFadeEndCm':165.,'SpriteSizeScale':1.125,
                      'OpacityScale':.875 if sprite=='Rain' else .9375,'AlphaBoost':1.625}
            for key,value in values.items():
                mel.set_material_instance_scalar_parameter_value(mi,key,value)
                if mel.get_material_instance_scalar_parameter_value(mi,key) != value:
                    raise RuntimeError(f'{sprite} rejected {key}')
        mel.update_material_instance(mi)
        batch.save(mi)
        result[name] = mi
    return result


def build_vfx(world):
    sprites = street_weather_sprites()
    load(VFX+'M_VFX_RainSplashRipple')
    for name,(kind,sprite,cap) in OUTDOOR.items():
        secondary = load(VFX+'MI_VFX_RainRipple') if kind=='RainWithRipples' else None
        system(VFX+'NS_'+name,kind,sprites[name],cap,secondary)
    sources = local_sprites()
    for kind,(sprite,cap) in LOCAL.items():
        system(MOTION+'NS_SJ_'+kind,'SJ_'+kind,sources[sprite],cap)
    flame = material(VFX+'M_VFX_ShuangjinFlame')
    flame.set_editor_property('blend_mode',ue.BlendMode.BLEND_ADDITIVE)
    flame.set_editor_property('shading_model',ue.MaterialShadingModel.MSM_UNLIT)
    flame.set_editor_property('two_sided',True)
    graph._set_usage(flame,'MATUSAGE_NIAGARA_SPRITES')
    sprite = graph._node(flame,ue.MaterialExpressionParticleSubUV)
    sprite.set_editor_property('texture',load(CITY+'Lighting/T_VFX_FlameFlipbook_D'))
    light = graph._mpc_param(flame,world,'UrbanLightWeight')
    # The native beacon and hearth emitters carry velocity, SubUV and age.
    # Contract old particles into ember flecks rather than a second CPU actor.
    age = graph._node(flame,ue.MaterialExpressionParticleRelativeTime)
    coord = graph._node(flame,ue.MaterialExpressionTextureCoordinate)
    flame_color = graph._shader_math(flame,'Incandescent core','FLOAT3',{'Heat':sprite,'Age':age},
        'return lerp(Heat.rgb*4.,float3(4.,.8,.09),smoothstep(.58,.85,Age));',250,0)
    output(flame_color,mp.MP_EMISSIVE_COLOR)
    fade = graph._mul(flame,graph._node(flame,ue.MaterialExpressionParticleColor),'A',light)
    shape = graph._shader_math(flame,'Rising embers','FLOAT1',{
        'UV':coord,'Age':age,'Flame':graph._mask(flame,sprite,'A',r=True)},'''
        float fleck=1.-smoothstep(.009,.029,length((UV-.5)*float2(1.,.62)));
        return lerp(Flame,fleck,smoothstep(.55,.82,Age));''',250,200)
    output(graph._mul(flame,shape,'',fade),mp.MP_OPACITY)
    finish(flame)
    for kind,cap in (('HearthFlame',128),('BeaconFlame',256)):
        system(VFX+'NS_'+kind,kind,flame,cap)


def build():
    _,meshes = batch.manifest()
    layout = batch.sj.load_layout()
    world,motion = build_motion(layout)
    mf = weather_function()
    build_landscape(mf)
    water(layout,motion)
    instances = urban_instances(meshes,world,motion,mf)
    build_vfx(world)
    bind_meshes(meshes,instances)
    batch.audit_dirty()
    batch.protected_hashes()
    ue.log('[SJ] Build complete')


def probe_berths(meshes):
    """Exercise real saved hulls on AMurimBerthActor, not T-ENG-28's transient fixture."""
    actors = ue.get_editor_subsystem(ue.EditorActorSubsystem)
    layout = batch.sj.load_layout()
    for berth in layout['Berths']:
        name = berth['design']
        item,_,row = meshes[name]
        mesh = load(item.ue_package_dir+'/'+name)
        actor = actors.spawn_actor_from_class(ue.MurimBerthActor,ue.Vector(*berth['centerCm']),
                                               ue.Rotator(yaw=berth['yawDeg']))
        try:
            setting = SETTINGS.index(berth['waterSetting'])
            length,beam,height = row['spanCm']
            actor.configure_berth(berth['id'],setting,length/2,beam/2,height,
                                  ue.Vector(*berth['shoreACm']),ue.Vector(*berth['shoreBCm']))
            actor.clear_explicit_socket_overrides()
            actor.assign_hull_mesh(mesh)
            hull = actor.get_component_by_class(ue.StaticMeshComponent)
            solid = actor.get_component_by_class(ue.BoxComponent)
            if (hull.static_mesh != mesh or hull.get_collision_enabled()!=ue.CollisionEnabled.NO_COLLISION or
                    str(solid.get_collision_profile_name())!='BlockAll'):
                raise ValueError(f'{name}: invalid moving or stationary collision')
            for key,point in (('LineA',actor.get_line_a_socket_local_location()),
                              ('LineB',actor.get_line_b_socket_local_location()),
                              ('RigRoot',actor.get_rig_root_local_location())):
                if math.dist(point.to_tuple(),row['sockets'][key])>1:
                    raise ValueError(f'{name}: detached {key}')
            center = solid.get_editor_property('relative_location').to_tuple()
            extent = solid.get_unscaled_box_extent().to_tuple()
            box = mesh.get_bounding_box()
            axes = list(zip(box.min.to_tuple(),box.max.to_tuple()))
            amp = layout['Motion']['amplitudeCm'][setting]
            for pitch,roll,z in itertools.product((-1.5,1.5),(-1.5,1.5),(-amp,amp)):
                rot = ue.Rotator(pitch=pitch,roll=roll)
                for corner in itertools.product(*axes):
                    p = ue.Vector(*corner).rotate(rot).to_tuple()
                    if any(abs(v+offset-c)>e+.01 for v,offset,c,e in zip(p,(0,0,z),center,extent)):
                        raise ValueError(f'{name}: envelope misses swept corner')
        finally:
            actors.destroy_actor(actor)
    ue.log('[SJ] T-ENG-28 imported probes: 84 berths, 252 sockets, 5376 swept corners')


def readback():
    textures,meshes = batch.manifest()
    batch.check_placements(meshes)
    batch.check_imports(textures,meshes)
    for key in LOCAL:
        load(MOTION+'NS_SJ_'+key)
    for key in (*OUTDOOR,'HearthFlame','BeaconFlame'):
        load(VFX+'NS_'+key)
    for name in batch.MASTERS:
        stats(load(batch.MASTER_ROOT+'M_Murim'+name))
    stats(load(WATER))
    stats(load(VFX+'M_VFX_ShuangjinFlame'))
    stats(load(MOTION+'M_SJ_SourceSprite'))
    # DEC-071 diagnostic only: report engine overhead without subtracting it
    # from any contracted ceiling or substituting an unlit production pass.
    for name, dual in (('Empty', False), ('DualRoughness', True)):
        control = ue.new_object(ue.Material, name='M_PreviewSJ'+name)
        graph._clear_material_expressions(control)
        slab = graph._node(control, ue.MaterialExpressionSubstrateSlabBSDF)
        if dual:
            connect(graph._const(control,.26),'',slab,'Second Roughness')
            connect(graph._const(control,.34),'',slab,'Second Roughness Weight')
        output(slab,mp.MP_FRONT_MATERIAL)
        mel.recompile_material(control)
        graph._log_material_stats(control, name+' Substrate control')
    stats(load(MOTION+'M_SJ_WeatherSprites'))
    bind_meshes(meshes)
    batch.check_stall_uvs(meshes)
    probe_berths(meshes)
    batch.protected_hashes()
    batch.audit_dirty()
    ue.log('[SJ] Serialized readback complete')


def preview_particles(world, actors, name, position, grid):
    local = name in LOCAL
    asset = load((MOTION+'NS_SJ_' if local else VFX+'NS_')+name)
    ue.SystemLibrary.execute_console_command(world,'Editor.AsyncAssetCompilationFinishAll')
    actor = actors.spawn_actor_from_class(ue.NiagaraActor,ue.Vector(*position))
    comp = actor.niagara_component
    comp.set_force_solo(True)
    comp.set_editor_property('allow_scalability',False)
    comp.set_asset(asset)
    comp.set_variable_float('User.SpawnRateScale',1.)
    comp.set_variable_float('User.SimulationSpeed',1.)
    comp.set_variable_float('User.UrbanLightWeight',float(name.endswith('Flame')))
    if local:
        radius = 450 if name=='Floaters' else 120
        lib = ue.NiagaraDataInterfaceArrayFunctionLibrary
        sites = [ue.Vector(*position),ue.Vector(position[0]+3*radius,position[1],position[2])]
        lib.set_niagara_array_position(comp,'User.SourceLocations',sites)
        lib.set_niagara_array_vector(comp,'User.SourceExtents',[ue.Vector(radius,radius,220)]*len(sites))
    if name in OUTDOOR and grid is not None:
        lib = ue.NiagaraDataInterfaceArrayFunctionLibrary
        lib.set_niagara_array_vector4(comp,'User.ShelterRoofBoxes',grid[0])
        lib.set_niagara_array_int32(comp,'User.ShelterCells',grid[1])
        lib.set_niagara_array_int32(comp,'User.ShelterIndices',grid[2])
        # Runtime supplies direction times normalized gust, not cm/s. The
        # Niagara recipe already multiplies by the emitter-specific speed.
        comp.set_variable_vec3('User.WindVector',ue.Vector(.78,.18,0.))
    comp.activate(True)
    return actor


def probe_rain(world, actors):
    """Read the two actual rain emitters back from the RHI, before renderer clipping.

    A diagnostic negative-X half-space cuts across the spawn box. With no
    grid/empty/truncated cells BOTH halves must survive; with complete cells
    only the exposed positive half survives. Use a fresh instance per run.
    """
    boxes = [ue.Vector4(-26400,-28800,0,28800),ue.Vector4(-6000,6000,0,0)]
    cells = list(range(4609))
    flat = [0]*4608
    lib = ue.NiagaraSimCacheFunctionLibrary
    failures = []
    controls = [(k,None) for k in ('BeaconFlame',*LOCAL,'Outside')]
    # Independent GPU sim-cache evidence for all four T-ENG-13 recipes.
    # GetParticleData().GetCurrentData() alone reads the CPU-side dataset.
    airborne = {'SnowPrecipitation':'Snowflakes', 'AutumnLeaves':'AutumnLeaves',
                'SpringBlossomPetals':'BlossomPetals'}
    controls.extend((name,(boxes,cells,flat)) for name in airborne)
    winds = {kind+str(sign):(kind,sign) for kind in ('RainPrecipitation','SnowPrecipitation') for sign in (-1,1)}
    for label,grid in (*controls,('absent',None),('empty',([],[],[])),
                       ('short',(boxes,cells[:-1],flat)),('cut',(boxes,cells,flat)),
                       *((key,([],[],[])) for key in winds)):
        system_name = label if label in LOCAL or label in airborne or label=='BeaconFlame' else 'RainPrecipitation'
        if label=='Outside':
            system_name = 'Cooking'
        if label in winds:
            system_name, sign = winds[label]
        actor = preview_particles(world,actors,system_name,(0,0,1670),grid)
        comp = actor.niagara_component
        if label in winds:
            comp.set_variable_vec3('User.WindVector',ue.Vector(sign,0,0))
        if label=='Outside':
            # Exercise the bounded legacy fallback with no multi-source data.
            arrays = ue.NiagaraDataInterfaceArrayFunctionLibrary
            arrays.set_niagara_array_position(comp,'User.SourceLocations',[])
            arrays.set_niagara_array_vector(comp,'User.SourceExtents',[])
            comp.set_variable_vec3('User.SourceCenter',ue.Vector(50000,0,1670))
            comp.set_variable_vec3('User.SourceExtent',ue.Vector(120,120,220))
        for _ in range(30):
            yield
        comp.reinitialize_system()
        comp.activate(True)
        comp.set_paused(False)
        for _ in range(48):
            comp.advance_simulation(1,1./30.)
            yield
        cache = lib.create_niagara_sim_cache(world)
        result = lib.capture_niagara_sim_cache_immediate(cache,ue.NiagaraSimCacheCreateParameters(),comp,True,1./30.)
        if not result:
            raise RuntimeError(f'Niagara sim cache capture failed: {label}')
        for _ in range(8):
            yield
        if cache.get_num_frames()!=1 or not comp.is_active():
            raise RuntimeError(f'Inactive Niagara probe: {label}')
        if label in winds:
            emitter = 'RainStreaks' if system_name=='RainPrecipitation' else 'Snowflakes'
            velocity = cache.read_vector_attribute('Velocity',emitter,0)
            vx = sum(v.x for v in velocity)/max(1,len(velocity))
            vz = sum(v.z for v in velocity)/max(1,len(velocity))
            ue.log(f'[SJ] W10 {label}: n={len(velocity)} mean velocity X/Z {vx:.1f}/{vz:.1f} cm/s')
            if not (vx*sign>abs(vz)*.01746 and vz<0):
                failures.append((emitter,label))
            actors.destroy_actor(actor)
            continue
        if label in airborne:
            points = cache.read_position_attribute('Position',airborne[label],True,0)
            covered = sum(p.x<=0 for p in points)
            ue.log(f'[SJ] T-ENG-13 {label} cut: covered={covered} exposed={len(points)-covered}')
            if not points or covered:
                failures.append((label,covered,len(points)))
            actors.destroy_actor(actor)
            continue
        if system_name != 'RainPrecipitation':
            emitter = 'SJ_'+system_name if system_name in LOCAL else label
            points = cache.read_position_attribute('Position',emitter,True,0)
            ue.log(f'[SJ] T-ENG-16 {emitter} {label}: live={len(points)}')
            if (not points)!=(label=='Outside'):
                failures.append((emitter,label))
            if label in LOCAL:
                r = 450 if label=='Floaters' else 120
                counts = [sum(abs(p.x-x)<=r and abs(p.y)<=r and abs(p.z-1670)<=220 for p in points)
                          for x in (0,3*r)]
                ue.log(f'[SJ] {label} two-site GPU readback: {counts}')
                if not all(counts) or sum(counts)!=len(points):
                    failures.append((emitter,counts))
            actors.destroy_actor(actor)
            continue
        for emitter in ('RainStreaks','SplashRipples'):
            points = cache.read_position_attribute('Position',emitter,True,0)
            covered = sum(p.x<=0 for p in points)
            exposed = len(points)-covered
            ue.log(f'[SJ] T-ENG-13 {emitter} {label}: covered={covered} exposed={exposed}')
            if not exposed or (label=='cut') != (covered==0):
                failures.append((emitter,label))
        actors.destroy_actor(actor)
    if failures:
        raise ValueError(f'Failed Niagara controls: {failures}')


def rig(world, actors):
    for actor in list(actors.get_all_level_actors()):
        actors.destroy_actor(actor)
    for cmd in ('r.TextureStreaming 0','r.AntiAliasingMethod 4','Editor.AsyncTextureCompilation 0'):
        ue.SystemLibrary.execute_console_command(world,cmd)
    spawn = actors.spawn_actor_from_class
    def directional(pitch,yaw,primary):
        lamp = spawn(ue.DirectionalLight,ue.Vector(0,0,800),ue.Rotator(pitch=pitch,yaw=yaw))
        comp = lamp.get_component_by_class(ue.DirectionalLightComponent)
        comp.set_mobility(ue.ComponentMobility.MOVABLE)
        comp.set_editor_property('atmosphere_sun_light',primary)
        comp.set_cast_shadows(primary)
        return comp
    sun = directional(-45.,58.,True)
    fill = directional(-28.,-100.,False)
    fill.set_light_color(ue.LinearColor(.76,.88,1.,1.))
    spawn(ue.SkyAtmosphere,ue.Vector())
    sky = spawn(ue.SkyLight,ue.Vector(0,0,700)).get_component_by_class(ue.SkyLightComponent)
    sky.set_mobility(ue.ComponentMobility.MOVABLE)
    sky.set_editor_property('real_time_capture',True)
    # Shadowed bounce at the street, entrance, stair turn and upper gallery.
    lights = []
    for pos,radius in (((11900,11640,675),1100.),((12100,12360,628),560.),
                       ((11940,12725,710),570.),((12040,12300,970),580.)):
        light = spawn(ue.PointLight,ue.Vector(*pos)).light_component
        light.set_mobility(ue.ComponentMobility.MOVABLE)
        light.set_cast_shadows(True)
        light.set_editor_property('intensity_units',ue.LightUnits.CANDELAS)
        light.set_editor_property('attenuation_radius',radius)
        light.set_editor_property('source_radius',36.)
        lights.append(light)
    camera = spawn(ue.SceneCapture2D,ue.Vector(-500,0,175))
    rt = ue.RenderingLibrary.create_render_target2d(world,960,540,ue.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
    cap = camera.capture_component2d
    graph._configure_preview_capture(cap,rt,49.)
    pps = cap.get_editor_property('post_process_settings')
    # Scene captures opt out of the project's Lumen bounce by default.
    pps.set_editor_property('override_dynamic_global_illumination_method',True)
    pps.set_editor_property('dynamic_global_illumination_method',ue.DynamicGlobalIlluminationMethod.LUMEN)
    for limit in ('min','max'):
        name = 'auto_exposure_'+limit+'_brightness'
        pps.set_editor_property('override_'+name,True)
        pps.set_editor_property(name,1.)
    cap.set_editor_property('post_process_settings',pps)
    return camera,sun,fill,sky,rt,lights


def preview_scene(actors):
    def place(path,xyz,scale=(1.,1.,1.),override=None):
        actor = actors.spawn_actor_from_class(ue.StaticMeshActor,ue.Vector(*xyz))
        comp = actor.static_mesh_component
        comp.set_mobility(ue.ComponentMobility.MOVABLE)
        mesh = load(path)
        mesh.get_num_vertices(0)
        comp.set_static_mesh(mesh)
        actor.set_actor_scale3d(ue.Vector(*scale))
        if override:
            comp.set_material(0,load(override))
        return comp
    # Left of screen faces the covered side of the Den's actual western cut.
    plane = '/Engine/BasicShapes/Plane'
    timber = CITY+'Architecture/MI_SJ_Architecture_TimberWrap'
    stone = CITY+'Waterfront/MI_SJ_CoastalBank_CanalMasonryWrap'
    for x in (-12380,-12180):
        place(plane,(x,10500,200),(2,4,1),timber)
    place(CITY+'Lighting/SM_Light_StreetLantern_01',(-12280,10570,338))
    place(plane,(-5000,-25000,100),(15,15,1),stone)
    place(CITY+'Doors/SM_Door_SlidingLattice_01',(-5000,-24900,100))
    place(CITY+'Lighting/SM_Light_StreetLantern_01',(-5110,-24985,275))
    place(CITY+'Lighting/SM_Light_InteriorLamp_01',(-4910,-24985,100))
    place(plane,(-18500,-16700,-160),(65,65,1),stone)
    # Match assemble_shuangjin's one-sided FBX sheet winding, not a two-sided
    # material or a negative placement scale.
    for name in ('EstuaryWater','CanalNetwork'):
        water_comp = place(CITY+'Water/SM_Shuangjin'+name,(0,0,0))
        water_comp.set_editor_property('reverse_culling',False)
        water_comp.set_cast_shadow(False)
    # Match a fitted berth in the contact field rather than offsetting the
    # model relative to the texture for a convenient framing.
    for r in batch.sj.read_table(batch.STAGE/'Placement_D1.json'):
        if r['layer']=='Vessel' or r['variant'].startswith('SM_Port_FreightPier_'):
            folder = 'Props/' if r['layer']=='Vessel' else 'Waterfront/'
            obj = place(CITY+folder+r['variant'],r['locationCm'])
            obj.get_owner().set_actor_rotation(ue.Rotator(yaw=r['yawDeg']),False)
    place(CITY+'Ground/SM_Street_D1_Connections',(0,0,0))
    for part in ('Ext','Int'):
        place(CITY+'Landmarks/SM_Landmark_HarborShrine_'+part,(0,21000,430))
    place(CITY+'Water/SM_LanternWard_Skyline',(-120000,0,0))
    tree = place('/Game/Environment/Assets/Foliage/SM_Tree_Deciduous_03',(-18300,-15900,150))
    tree.set_custom_primitive_data_float(1,1.)
    place(plane,(8000,-25000,100),(18,18,1),stone)
    place(CITY+'Lighting/SM_Light_HearthEmbers_01',(8120,-25110,100)).set_custom_primitive_data_float(3,1.)
    place(CITY+'Lighting/SM_Light_SignalBeacon_01',(7930,-25000,100))
    place(plane,(12000,11600,399),(18,9,1),stone)
    shop = place(CITY+'Architecture/SM_Kit_D4_05',(12000,12500,400))
    shop.set_custom_primitive_data_float(1,27.)
    shop.set_custom_primitive_data_float(2,.72)
    place(CITY+'Doors/SM_Storefront_ArcadeBay_01',(12000,12150,400))
    place(CITY+'Lighting/SM_Light_LanternGarland_03',(12000,11920,899))
    place(plane,(5000,-22000,99),(18,18,1),CITY+'Connectives/MI_SJ_Architecture_CurvedFlagstoneClamp')
    place(CITY+'Props/SM_Trade_Stall_01',(4800,-22000,100))
    place(CITY+'Props/SM_Trade_Stall_08',(5200,-22000,100))
    place(CITY+'Props/SM_Trade_Goods_49',(5000,-22000,100))
    place(CITY+'Connectives/SM_Conn_OverheadSpan_01',(5000,-21600,100))
    place(CITY+'Props/SM_Trade_Sign_01',(11700,12054,726))
    place(CITY+'Lighting/SM_Light_StreetLantern_01',(12300,12054,726))


VIEWS = {
    'sill':((-12280,10140,438),(-12280,10500,242)), 'lamp':((-5000,-25480,248),(-5000,-24975,207)),
    'water':((-18650,-16790,154),(-18200,-17350,24)), 'flames':((8000,-25750,320),(8000,-25050,222)),
    'arcade':((11900,11020,575),(12000,12100,682)),
    'tile':((11800,11360,1690),(12000,12260,1220)),
    'canvas':((4980,-22990,625),(5000,-21950,305)),
    'garland':((11850,11040,795),(11990,12020,830)),
    'shrine':((-750,19330,620),(-500,20600,637)),
    # Look towards BRTH_002 from the open side of FreightPier_01.
    'mooring':((-17690,-20960,181),(-18452,-21720,75)),
    'shore':((-17400,-21200,181),(-16800,-21550,16)),
    'estuary':((-20300,-17500,2850),(-48000,-17000,-4200)),
}
PASSES = ('lit','basecolor','worldnormal','roughness','subsurface')
STATES = ('dry','rain','snow','night')
MOTION_VIEWS = ('water','arcade','mooring','estuary','canvas','garland')


def render_swatches(reopened):
    folder = batch.AUDIT/'RHI'
    folder.mkdir(parents=True,exist_ok=True)
    editor = ue.get_editor_subsystem(ue.UnrealEditorSubsystem)
    world = editor.get_editor_world()
    actors = ue.get_editor_subsystem(ue.EditorActorSubsystem)
    camera,sun,fill,sky,rt,lights = rig(world,actors)
    cap = camera.capture_component2d
    mpc,motion = load(graph.MPC_PATH),load(CLOCK)
    gbuffer = graph._build_gbuffer_pp_materials()
    preview_scene(actors)
    grid = batch.make_grid()
    ue.SystemLibrary.execute_console_command(world,'Editor.AsyncAssetCompilationFinishAll')
    effects = {
        'dry':[('Cooking',(8120,-25110,143))],
        'rain':[('RainPrecipitation',(-12280,10500,1740)),('Drip',(12200,12054,738)),
                ('Drain',(12200,12054,482)),('Splash',(12200,12054,410)),('Floaters',(-17000,-21600,14))],
        'snow':[('SnowPrecipitation',(-12280,10500,1150)),('SnowPrecipitation',(12000,12500,1920))],
        'night':[('HearthFlame',(8120,-25110,134)),('BeaconFlame',(7930,-25000,164))],
    }
    library = getattr(ue,'MaterialLibrary',getattr(ue,'KismetMaterialLibrary',None))
    for label,values,tint in (
        ('dry',dict(SpringBlossomWeight=1.),(1.06,1.14,.72,1.)),
        ('rain',dict(SeasonIndex=1.,RainIntensity=1.,Wetness=1.,PuddleFill=.72),(.84,1.02,.72,1.)),
        ('snow',dict(SeasonIndex=3.,SnowCover=1.,FrostLevel=1.,SnowIntensity=1.,DeciduousBareness=1.),(.78,.76,.66,1.)),
        ('night',dict(SeasonIndex=2.,UrbanLightWeight=1.,Wetness=.82),(1.3,.64,.24,1.)),
    ):
        graph._set_mpc_state(world,mpc,dict(WindTime=2.,WindStrength=.85,**values),{'SeasonalFoliageTint':tint})
        library.set_scalar_parameter_value(world,mpc,'UrbanLightWeight',values.get('UrbanLightWeight',0.))
        library.set_scalar_parameter_value(world,motion,'Runoff01',values.get('RainIntensity',0.))
        library.set_vector_parameter_value(world,motion,'Gust012',ue.LinearColor(.8,.6,.4,0.))
        sun.set_intensity(.28 if label=='night' else 5.)
        sky.set_intensity(.045 if label=='night' else 1.)
        fill.set_intensity(.32 if label=='night' else 1.9)
        sun.set_light_color(ue.LinearColor(.48,.62,.92,1.) if label=='night' else ue.LinearColor(1.,.94,.84,1.))
        night = label=='night'
        for i,light in enumerate(lights):
            light.set_intensity((36.,14.,12.,10.)[i] if night else (54.,18.,20.,14.)[i])
            tint = (1.,.61,.3) if night else (1.,.88,.74)
            light.set_light_color(ue.LinearColor(*((.64,.77,1.) if i==0 else tint),1.))
        sky.recapture_sky()
        particles = [preview_particles(world,actors,*recipe,grid) for recipe in effects[label]]
        for _ in range(45):
            yield
        for actor in particles:
            comp = actor.niagara_component
            comp.activate(True)
            comp.advance_simulation(90,1./30.)
            ue.log(f'[SJ] {comp.get_asset().get_name()} preview active={comp.is_active()}')
        for key,(origin,target) in VIEWS.items():
            loc = ue.Vector(*origin)
            rot = ue.MathLibrary.find_look_at_rotation(loc,ue.Vector(*target))
            camera.set_actor_location_and_rotation(loc,rot,False,False)
            editor.set_level_viewport_camera_info(loc,rot)
            library.set_scalar_parameter_value(world,motion,'PhaseSec',2.)
            for _ in range(24):
                yield
            passes = list(PASSES)
            if key in MOTION_VIEWS and label=='rain':
                passes += ['motion1','motion2','motion3']
            for channel in passes:
                if channel.startswith('motion'):
                    library.set_scalar_parameter_value(world,motion,'PhaseSec',2.+.5*int(channel[-1]))
                post = gbuffer.get(channel)
                graph._apply_pp_blendable(cap,post)
                for _ in range(12):
                    cap.capture_scene()
                    yield
                filename = f'{key}-{label}-{channel}.png'
                tile = folder/filename
                tile.unlink(missing_ok=True)
                ue.RenderingLibrary.export_render_target(world,rt,str(folder),filename)
                if not tile.is_file() or not tile.stat().st_size:
                    raise RuntimeError(f'RHI export failed: {filename}')
                graph._apply_pp_blendable(cap,None,post)
                ue.log(f'[SJ] RHI capture {filename}')
        for actor in particles:
            actors.destroy_actor(actor)
    # Keep failed runs inspectable, but never mark them complete. The stitch
    # command also fails closed after exporting those diagnostic sheets.
    (folder/'tiles-ready').write_text('RHI images exported',encoding='utf8')
    yield from probe_rain(world,actors)
    batch.audit_dirty()
    batch.protected_hashes()
    if reopened:
        (folder/'complete').write_text('RHI tiles complete',encoding='utf8')
    else:
        ue.log('[SJ] Reopen Template_Default with -SJPreviewOnly before stitching')


def movie_swatches():
    """Render a second pass through MRQ/PIE. No map or sequence is saved."""
    editor = ue.get_editor_subsystem(ue.UnrealEditorSubsystem)
    world = editor.get_editor_world()
    actors = ue.get_editor_subsystem(ue.EditorActorSubsystem)
    capture,sun,fill,sky,_,lights = rig(world,actors)
    exposure = capture.capture_component2d.get_editor_property('post_process_settings')
    preview_scene(actors)
    post = []
    for name in ('BaseColor','WorldNormal','Roughness','SubsurfaceColor'):
        entry = ue.MoviePipelinePostProcessPass()
        entry.set_editor_property('enabled',True)
        entry.set_editor_property('name',name)
        entry.set_editor_property('material',load('/Engine/BufferVisualization/'+name))
        post.append(entry)
    seq = ue.AssetToolsHelpers.get_asset_tools().create_asset('LS_SJSwatch',MOTION.rstrip('/'),
                                                             ue.LevelSequence,ue.LevelSequenceFactoryNew())
    seq.set_playback_start(0)
    seq.set_playback_end(len(VIEWS))
    cuts = seq.add_track(ue.MovieSceneCameraCutTrack)
    for i,(key,(origin,target)) in enumerate(VIEWS.items()):
        loc = ue.Vector(*origin)
        rotation = ue.MathLibrary.find_look_at_rotation(loc,ue.Vector(*target))
        camera = actors.spawn_actor_from_class(ue.CameraActor,loc,rotation)
        camera.camera_component.set_field_of_view(49.)
        camera.camera_component.set_editor_property('post_process_settings',exposure)
        camera.camera_component.set_editor_property('post_process_blend_weight',1.)
        camera.set_actor_label(key)
        binding = seq.add_possessable(camera)
        cut = cuts.add_section()
        cut.set_range(i,i+1)
        cut.set_camera_binding_id(seq.get_binding_id(binding))
    subsystem = ue.get_editor_subsystem(ue.MoviePipelineQueueSubsystem)
    queue = subsystem.get_queue()
    if queue.get_jobs():
        raise RuntimeError('MRQ requires an empty disposable queue')
    for label,values in [('dry',{}),('rain',dict(SeasonIndex=1.,RainIntensity=1.,Wetness=1.,PuddleFill=.72)),
                         ('snow',dict(SeasonIndex=3.,SnowCover=1.,FrostLevel=1.)),
                         ('night',dict(SeasonIndex=2.,UrbanLightWeight=1.,Wetness=.82))]:
        night = label=='night'
        sun.set_intensity(.28 if night else 5.)
        sun.set_light_color(ue.LinearColor(.48,.62,.92,1.) if night else ue.LinearColor(1.,.94,.84,1.))
        fill.set_intensity(.32 if night else 1.9)
        sky.set_intensity(.045 if night else 1.)
        for lamp in lights:
            lamp.set_intensity(20.)
            lamp.set_light_color(ue.LinearColor(1.,.61,.3,1.) if night else ue.LinearColor(1.,.88,.74,1.))
        job = queue.allocate_new_job(ue.MoviePipelineExecutorJob)
        job.map = ue.SoftObjectPath(world.get_path_name())
        job.sequence = ue.SoftObjectPath(seq.get_path_name())
        config = job.get_configuration()
        output_dir = batch.AUDIT/'MRQ'/label
        output_dir.mkdir(parents=True,exist_ok=True)
        for path in output_dir.glob('SJ_*.png'):
            path.unlink()
        settings = config.find_or_add_setting_by_class(ue.MoviePipelineOutputSetting)
        settings.output_directory = ue.DirectoryPath(str(output_dir))
        settings.output_resolution = ue.IntPoint(960,540)
        settings.file_name_format = 'SJ_{render_pass}_{frame_number}'
        settings.override_existing_output = True
        config.find_or_add_setting_by_class(ue.MoviePipelineImageSequenceOutput_PNG)
        deferred = config.find_or_add_setting_by_class(ue.MoviePipelineDeferredPassBase)
        deferred.set_editor_property('additional_post_process_materials',post)
        aa = config.find_or_add_setting_by_class(ue.MoviePipelineAntiAliasingSetting)
        aa.set_editor_property('engine_warm_up_count',12)
        aa.set_editor_property('render_warm_up_count',8)
        mpc = load(graph.MPC_PATH)
        executor = subsystem.render_queue_with_executor(ue.MoviePipelinePIEExecutor)
        for _ in range(12000):
            yield
            pie = editor.get_game_world()
            if pie:
                graph._set_mpc_state(pie,mpc,values)
                library = getattr(ue,'MaterialLibrary',getattr(ue,'KismetMaterialLibrary',None))
                library.set_scalar_parameter_value(pie,mpc,'UrbanLightWeight',float(night))
            if not subsystem.is_rendering():
                break
        else:
            executor.cancel_all_jobs()
            raise RuntimeError(f'MRQ timed out: {label}')
        queue.delete_job(job)
        count = len(list(output_dir.glob('SJ_*.png')))
        ue.log(f'[SJ] MovieRenderPipeline {label}: {count} frames')
        if count != len(VIEWS)*len(PASSES):
            raise RuntimeError(f'Incomplete MovieRenderPipeline outputs: {label}')
    batch.audit_dirty()
    batch.protected_hashes()


def run_preview(frames):
    def advance(_dt):
        if frames.gi_running:
            return
        try:
            next(frames)
            return
        except StopIteration:
            ue.log('[SJ] Preview complete')
        except Exception:
            import traceback
            ue.log_error(traceback.format_exc())
        ue.unregister_slate_post_tick_callback(handle)
        ue.EditorPythonScripting.set_keep_python_script_alive(False)
    handle = ue.register_slate_post_tick_callback(advance)
    ue.EditorPythonScripting.set_keep_python_script_alive(True)


def stitch(previews):
    from PIL import Image, ImageDraw, ImageFont, ImageStat
    folder = previews/batch.AUDIT.name/'RHI'
    if not (folder/'tiles-ready').is_file():
        raise ValueError('Incomplete RHI tiles; inspect the editor log')
    font = ImageFont.truetype(str(ROOT/'Staging/UI/Fonts/MurimBody.ttf'),24)
    batch.AUDIT.mkdir(parents=True,exist_ok=True)
    def sheet(label,columns,rows):
        out = Image.new('RGB',(960*len(columns),578*len(rows)),'#1E1C1A')
        draw = ImageDraw.Draw(out)
        for x,key in enumerate(columns):
            for y,state in enumerate(rows):
                tile = Image.open(folder/f'{key}-{state}.png').convert('RGB')
                if tile.size != (960,540):
                    raise ValueError(f'Invalid RHI tile: {tile.size}')
                out.paste(tile,(960*x,578*y+38))
                draw.text((960*x+14,578*y+3),f'{key} / {state}',font=font,fill='#F3ECE0')
        out.save(batch.AUDIT/(label+'.jpg'),quality=96)
    for label in STATES:
        sheet(label,VIEWS,[label+'-'+p for p in PASSES])
        # MRQ writes unused alpha=0 in visualization passes. Drop it before
        # resizing so the preview doesn't premultiply valid GBuffer RGB to black.
        movie = Image.new('RGB',(480*len(VIEWS),270*len(PASSES)))
        for col,key in enumerate(VIEWS):
            for row,channel in enumerate(('', 'BaseColor','WorldNormal','Roughness','SubsurfaceColor')):
                path = folder.parent/'MRQ'/label/f'SJ_FinalImage{channel}_{col:04}.png'
                with Image.open(path) as tile:
                    if tile.size != (960,540):
                        raise ValueError(f'Invalid MRQ frame: {label}/{key}/{channel}')
                    movie.paste(tile.convert('RGB').resize((480,270)),(480*col,270*row))
        movie.save(batch.AUDIT/f'MRQ-{label}.jpg',quality=96)
    sheet('motion',MOTION_VIEWS,['rain-'+p for p in ('lit','motion1','motion2','motion3')])
    frame = previews/'UI/v020-ui-layout-fallback.png'
    marker = folder/'complete' if (folder/'complete').is_file() else folder/'tiles-ready'
    if frame.stat().st_mtime < marker.stat().st_mtime:
        raise RuntimeError('Stale UI sheet; run MurimTools.RenderUiPreviewSheet')
    Image.open(frame).save(batch.AUDIT/'ui.png')
    def probe(tile,x,y):
        with Image.open(folder/(tile+'.png')) as image:
            return ImageStat.Stat(image.convert('RGB').crop((x-8,y-8,x+8,y+8))).median
    # The three horizontal patches are formal indigo, working flax and clay.
    # Compare decoded linear GBuffer albedo, independent of scene exposure.
    for key,x,y in (('canvas',265,284),('canvas',675,238),('tile',480,240)):
        dry = probe(key+'-dry-basecolor',x,y)
        snow = probe(key+'-snow-basecolor',x,y)
        print(f'[SJ] W07 {key}@{x},{y}: {dry} -> {snow}')
        if min(snow)<=max(dry) or any(abs((v/255.)**2.2-target)>.04 for v,target in zip(snow,(.86,.89,.94))):
            raise ValueError(f'Missing exposed snow on {key} at {x},{y}')
    # Sample the solid lower rail and lit paper, not the aperture.
    front = probe('lamp-rain-worldnormal',480,318)
    inside = probe('sill-rain-roughness',260,430)[0]
    outside = probe('sill-rain-roughness',700,430)[0]
    day = probe('sill-dry-lit',480,80)
    night = probe('sill-night-lit',480,80)
    print(f'[SJ] RHI samples: normal={front}, roughness inside/outside={inside}/{outside}, lamp={day} -> {night}')
    if front[1]>=128 or inside<=outside or night[0]<=day[0] or night[0]<=night[2]:
        raise ValueError('Invalid lattice normal, sill shelter or night emission')
    if not (folder/'complete').is_file():
        raise RuntimeError('Diagnostic sheets only: RHI probes incomplete; inspect the editor log')


if __name__ == '__main__':
    if not ue:
        if len(sys.argv)!=3 or sys.argv[1]!='--stitch':
            raise SystemExit('Use --stitch <Saved/Previews> outside UE')
        stitch(Path(sys.argv[2]))
    else:
        args = ue.SystemLibrary.get_command_line()
        batch.begin_editor_step(invalidate='-SJMovieOnly' not in args)
        batch.protected_hashes()
        reopened = False
        for shared in ('M_MurimFoliage','M_MurimLanternWardVista'):
            load(CORE+shared)
        if '-SJMovieOnly' in args:
            run_preview(movie_swatches())
        elif '-SJProbeOnly' in args:
            world = ue.get_editor_subsystem(ue.UnrealEditorSubsystem).get_editor_world()
            run_preview(probe_rain(world,ue.get_editor_subsystem(ue.EditorActorSubsystem)))
        elif '-SJPreviewOnly' in args:
            readback()
            reopened = True
        elif '-SJVfxOnly' in args or '-SJRebind' in args:
            if '-SJVfxOnly' in args:
                build_vfx(load(graph.MPC_PATH))
            if '-SJRebind' in args:
                _, meshes = batch.manifest()
                paths = {binding(r,s)[0] for _,_,r in meshes.values() for s in r['slots']}
                bind_meshes(meshes,{p:load(p) for p in sorted(paths)})
            batch.audit_dirty()
            batch.protected_hashes()
        elif '-SJWaterOnly' in args:
            water(batch.sj.load_layout(),load(CLOCK))
            batch.audit_dirty()
            batch.protected_hashes()
        elif '-SJPaperOnly' in args:
            # Iterate the lamp and screen response without reimporting meshes.
            world,motion,mf = load(graph.MPC_PATH),load(CLOCK),load(WEATHER)
            for family,key in (('LanternEmissive','LanternEmissiveClamp'),('WindowGlow','LatticeClamp')):
                folder,stem = PLATES[key].split('/')
                maps = {k:load(CITY+folder+'/T_'+stem+'_'+k) for k,_ in pbr_types()}
                master = urban_master(family,world,motion,mf,maps)
                if family=='LanternEmissive':
                    path,_,_,values = binding(batch.sj.load_catalog()['SM_Light_InteriorLamp_01'],key)
                    instance(path,master,maps,values,{'BaseWarmAmber':ue.LinearColor(29.,5.25,.5,1.)})
            batch.audit_dirty()
            batch.protected_hashes()
        elif '-SJFabricOnly' in args:
            maps = {k:load(CITY+'Props/T_Props_StreetDressing_'+k) for k,_ in pbr_types()}
            urban_master('StreetFabric',load(graph.MPC_PATH),load(CLOCK),load(WEATHER),maps)
            batch.audit_dirty()
            batch.protected_hashes()
        elif '-SJSurfacesOnly' in args:
            _,meshes = batch.manifest()
            build_landscape(load(WEATHER))
            bind_meshes(meshes,urban_instances(meshes,load(graph.MPC_PATH),load(CLOCK),load(WEATHER)))
            batch.protected_hashes()
        elif '-SJSwatchesOnly' in args:
            ue.log('[SJ] Diagnostic swatches only')
        else:
            build()
        if not any(flag in args for flag in ('-SJBuildOnly','-SJProbeOnly','-SJMovieOnly')):
            run_preview(render_swatches(reopened))
