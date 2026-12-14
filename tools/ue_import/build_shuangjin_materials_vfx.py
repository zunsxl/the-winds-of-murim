"""ARCH-008. Real-RHI Template_Default after import_shuangjin_assets.py.

Reopen on the template with -SJPreviewOnly for independent serialized readback.
Then run MurimTools.RenderUiPreviewSheet and --stitch <mirror>/Saved/Previews on WSL.
Only this fresh process can certify the swatches. -SJVfxOnly rebuilds the 18
systems after native builder repairs; it also requires a separate readback.
"""
from __future__ import annotations

import itertools
import math
import sys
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
    'TimberWrap':'Architecture/Arch_TimberWeathered', 'PlasterWrap':'Architecture/Arch_PlasterLimewash',
    'StoneWrap':'Architecture/Arch_StoneAshlar', 'RoofTileWrap':'Architecture/Arch_RoofClayTile',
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
LOCAL = {'Floaters':('AutumnLeaf',128), 'Chimney':('Mist',96), 'Cooking':('Mist',64), 'Incense':('Mist',48),
         'Dust':('SunlitMote',64), 'Drip':('Rain',48), 'Drain':('Rain',80), 'Splash':('RainRipple',96)}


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
    mpc = load_or_create_asset('/Game/Core', 'MPC_SJMotion', ue.MaterialParameterCollection,
                               ue.MaterialParameterCollectionFactoryNew())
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
        params = []
        for name, value in defaults.items():
            param = existing.get(name) or cls()
            param.set_editor_property('parameter_name', name)
            param.set_editor_property('default_value', value)
            params.append(param)
        mpc.set_editor_property(key, params)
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
    mel.update_material_function(mf)
    batch.save(mf)
    return mf


def material(path):
    folder, name = path.rsplit('/',1)
    if not batch.owned(path):
        raise ValueError(path)
    m = load_or_create_asset(folder, name, ue.Material, ue.MaterialFactoryNew())
    graph._clear_material_expressions(m)
    if folder == '/Game/Core' and not name.endswith('Landscape'):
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
    if (P.x > -14000.) amp = lerp(Amp0.w,Amp0.z,smoothstep(Speed0.w,Speed0.z,speed));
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


def water(layout, motion):
    m = local_copy(CORE+'M_MurimWater', WATER)
    nodes = graph._iter_asset_expressions(m)
    # Preserve the original transmission, depth, RVT and foam branches.
    # Replace all legacy time taps, including the ripple layer, only on the copy.
    for node in nodes:
        if isinstance(node, ue.MaterialExpressionCollectionParameter) and str(node.get_editor_property('parameter_name')) == 'WindTime':
            node.set_editor_property('collection', motion)
            node.set_editor_property('parameter_name', 'PhaseSec')
    if not any(isinstance(n, ue.MaterialExpressionCustom) and n.get_editor_property('description') == 'Berth heave' for n in nodes):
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
        waves = graph._shader_math(m,'Pier divergence and step lap','FLOAT3',dict(common,N=normal),'''
            float2 dir=normalize(Flow.rg*2.-1.+.00001);
            float2 side=float2(-dir.y,dir.x);
            float v=dot(P.xy,side);
            float whirl=saturate((1.-C.g)*C.a*2.);
            float lap=1.-smoothstep(.05,.20,C.r);
            float a=6.2831853*T/4.;
            float b=6.2831853*T/2.5;
            float2 slope=dir*cos(a+dot(P.xy,float2(.003456,.001571)))*.052;
            slope+=side*cos(b+dot(P.xy,float2(-.001885,.004084)))*.027;
            float twist=sin(C.g*17.-a+sin(v*.027+b));
            slope+=whirl*(side*twist+dir*cos(C.g*11.+b))*.095;
            slope+=dir*lap*.084*sin(C.r*29.-b);
            return normalize(float3(N.xy+slope*(1.-.4*C.b),N.z));
        ''',1300,500)
        output(waves,mp.MP_NORMAL)
        base = mel.get_material_property_input_node(m,mp.MP_BASE_COLOR)
        foam = graph._shader_math(m,'Leeward aeration','FLOAT3',dict(common,Albedo=base),'''
            float2 f=normalize(Flow.rg*2.-1.+.00001);
            float2 d=float2(ddx(C.g),ddy(C.g));
            float2 dp=float2(dot(ddx(P.xy),f),dot(ddy(P.xy),f));
            float wake=saturate(.45+.55*dot(normalize(d+.00001),normalize(dp+.00001)));
            float theta=T*6.2831853/2.5;
            float froth=smoothstep(.41,.92,sin(C.g*19.-theta+sin(P.y*.081))+sin(P.x*.034+theta)*.3);
            return Albedo+float3(.24,.32,.31)*wake*froth*C.a*(1.-smoothstep(.15,1.,C.g));
        ''',1500,700)
        output(foam,mp.MP_BASE_COLOR)
    finish(m)
    for kind in ('Estuary','Canal'):
        mi = instance(CITY+'Water/MI_Water_Shuangjin'+kind,m,{
            'FlowMap':load(CITY+'Water/T_Shuangjin_WaterFlowMap'), 'ContactMap':load(CITY+'Water/'+batch.CONTACT)},
            {'HarborShelter':.5, 'FlowCycleFrequency':.125,
             'NearRoughness':.125,'FarDistanceRoughness':.28125},
            {'FlowMapBoundsMinMax':ue.LinearColor(-50400.,-50400.,50400.,50400.),
             'WaterScattering':ue.LinearColor(.015625,.046875,.0390625,1.)})
        height = load(CORE+'RVT_Shuangjin_Height')
        mel.set_material_instance_runtime_virtual_texture_parameter_value(mi,'RiverbedHeight',height)
        if mel.get_material_instance_runtime_virtual_texture_parameter_value(mi,'RiverbedHeight') != height:
            raise RuntimeError(f'{kind}: rejected local riverbed RVT')
        mel.update_material_instance(mi)
        batch.save(mi)


def pbr_types():
    return (('D',st.SAMPLERTYPE_COLOR),('N',st.SAMPLERTYPE_NORMAL),('ORM',st.SAMPLERTYPE_MASKS))


def weather_slab(m, fn, metal=None, basin=None):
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
    rough = graph._shader_math(m,'Weather GGX alpha','FLOAT1',inputs,code+'return sqrt(saturate(alpha));',700,480)
    f0 = graph._lerp(m,graph._const3(m,.04,.04,.04),'',graph._const3(m,.02,.02,.02),'',coat)
    slab = graph._node(m,ue.MaterialExpressionSubstrateSlabBSDF)
    if metal is None:
        connect(fn,'OutBaseColor',slab,'Diffuse Albedo')
    else:
        diffuse = graph._mul(m,fn,'OutBaseColor',graph._one_minus(m,metal))
        connect(diffuse,'',slab,'Diffuse Albedo')
        f0 = graph._lerp(m,f0,'',fn,'OutBaseColor',metal)
    connect(f0,'',slab,'F0')
    connect(fn,'OutNormal',slab,'Normal')
    connect(rough,'',slab,'Roughness')
    return slab


def build_landscape(mf):
    for suffix in ('Surface','Height'):
        load(CORE+'RVT_Shuangjin_'+suffix)
    m = material(CORE+'M_MurimShuangjinLandscape')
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
                                snow_scale_node=graph._const(m,.48),wet_rough_min_node=graph._const(m,.43))
    output(weather_slab(m,fn),mp.MP_FRONT_MATERIAL)
    output(graph._mask(m,orm,'',r=True),mp.MP_AMBIENT_OCCLUSION)
    finish(m)


def sway(m, world, motion, fabric):
    inputs = {'P':graph._node(m,ue.MaterialExpressionWorldPosition),
              'T':graph._mpc_param(m,motion,'PhaseSec'), 'Gust':graph._mpc_param(m,motion,'Gust012'),
              'Wind':graph._mpc_param(m,world,'WindStrength'), 'Direction':graph._mpc_param(m,world,'WindDirection'),
              'Wet':graph._mpc_param(m,world,'Wetness'), 'Indoor':scalar(m,'ShelteredInterior',3),
              'Turns':variation(m,'PhaseTurns',2)}
    if fabric:
        inputs['Weights'] = graph._node(m,ue.MaterialExpressionVertexColor)
        code = '''
        float freeEnd=Weights.r*(1.-.45*Wet*Weights.b);
        float phase=6.2831853*(T*43./120.+Turns+Weights.g*.1);
        float offset=freeEnd*(Wind+Gust.x)*3.8*(sin(phase)+.22*sin(phase*3.+P.z*.03));
        '''
    else:
        inputs['Pivot'] = graph._node(m,ue.MaterialExpressionActorPositionWS)
        inputs['Swing'] = scalar(m,'LanternSwing')
        code = '''
        float freeEnd=saturate((Pivot.z-P.z)/90.);
        float offset=Swing*freeEnd*(Wind+Gust.y)*3.5*sin(6.2831853*(T*31./120.+Turns));
        '''
    code += 'return float3(Direction.xy*offset*(1.-saturate(Indoor)),0.);'
    output(graph._shader_math(m,'Weighted suspension','FLOAT3',inputs,code,600,800),mp.MP_WORLD_POSITION_OFFSET)


def emission(m, world, motion, family, albedo):
    if family == 'WindowGlow':
        mask = graph._mask(m,albedo,'A',r=True)
        tint = (.212,.098,.033,1.)
    else:
        texture = load(CITY+'Lighting/T_Light_LanternEmissive_MSK')
        mask = graph._mask(m,graph._tex_sample(m,texture,st.SAMPLERTYPE_MASKS,clamp=True),'',r=True)
        tint = (1.85,.78,.205,1.)
    return graph._shader_math(m,'Paper transmission','FLOAT3',{
        'Amber':graph._vector_param(m,'BaseWarmAmber',tint),'Weight':graph._mpc_param(m,world,'UrbanLightWeight'),
        'MaskValue':mask,'T':graph._mpc_param(m,motion,'PhaseSec'),'Turns':variation(m,'PhaseTurns',2)},
        'return Amber.rgb*MaskValue*Weight*' + ('(.24+.76*Turns);' if family=='WindowGlow' else
        '(.94+.06*sin(6.2831853*(T*46./120.+Turns)));'),900,200)


def urban_master(family, world, motion, mf, defaults):
    m = material(CORE+'M_Murim'+family)
    maps = []
    for suffix,sampler in pbr_types():
        n = graph._tex_param(m,suffix,defaults[suffix],sampler)
        n.set_editor_property('sampler_source',ue.SamplerSourceMode.SSM_FROM_TEXTURE_ASSET)
        maps.append(n)
    albedo, normal, orm = maps
    inputs = {'ColorIn':albedo,'Variation':variation(m,'Variation',0),'Wear':variation(m,'Wear',1),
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
    controls = graph._shader_math(m,'Tile beds and worn edges','FLOAT2',{
        'H':graph._mask(m,albedo,'A',r=True),'Cavity':graph._mask(m,orm,'RGB',r=True)},
        'return float2(.78-.22*smoothstep(.39,.65,H),0.);' if roof else
        'return float2(.12+.47*(1.-smoothstep(.46,.72,H)),.54*(1.-Cavity)*smoothstep(.39,.54,H)*(1.-smoothstep(.57,.69,H)));',100,560)
    fn = graph._call_weather_fn(m,mf,base,'',orm,'G',normal,'RGB',
        snow_scale_node=graph._mask(m,controls,'',r=True),wet_rough_min_node=graph._const(m,.46 if roof else .43),
        bias_node=graph._const(m,.29 if roof else 0.))
    basin = graph._mask(m,controls,'',g=True) if wet else None
    slab = weather_slab(m,fn,graph._mask(m,orm,'RGB',b=True),basin)
    if family in ('WindowGlow','LanternEmissive'):
        connect(emission(m,world,motion,family,albedo),'',slab,'Emissive Color')
    if family in ('LanternEmissive','Fixture','StreetFabric'):
        sway(m,world,motion,family=='StreetFabric')
    if family == 'StreetFabric':
        m.set_editor_property('blend_mode',ue.BlendMode.BLEND_MASKED)
        m.set_editor_property('two_sided',True)
        output(albedo,mp.MP_OPACITY_MASK,'A')
    output(slab,mp.MP_FRONT_MATERIAL)
    output(orm,mp.MP_AMBIENT_OCCLUSION,'R')
    return finish(m)


def binding(row, slot):
    if slot == 'WaterWrap':
        return CITY+'Water/MI_Water_Shuangjin'+row['category'], None, None, None
    dry = slot.endswith('Dry')
    key = slot.removesuffix('Dry')
    folder,plate = PLATES[key].split('/')
    family = {'RoofTileWrap':'RoofTile','LatticeClamp':'WindowGlow','WharfTimberWrap':'CoastalBank',
              'CanalMasonryWrap':'CoastalBank','LanternFixturesClamp':'Fixture',
              'LanternEmissiveClamp':'LanternEmissive'}.get(key,'InteriorProp' if dry else 'Architecture')
    swing = row['category']=='StreetLantern'
    if row.get('fabric') and key in ('StreetDressingClamp','VesselsCanvasClamp'):
        family = 'StreetFabric'
    exposed = (family=='RoofTile' or row['pivot']=='Waterline' or row['artId']=='ART-024' and not dry or
               row['id'].endswith('SignalTower_Int'))
    if exposed:
        dry = False
    suffix = '_Exposed' if exposed else '_Dry' if dry else ''
    if swing:
        suffix += '_Swing'
    name = 'MI_SJ_'+family+'_'+key+suffix
    values = {'bIsInteriorDry':float(dry),'ForceExposed':float(exposed), 'Capillary':float(family=='CoastalBank')}
    if family in ('Fixture','LanternEmissive'):
        values['LanternSwing'] = float(swing)
    return CITY+folder+'/'+name, family, CITY+folder+'/T_'+plate, values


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
        instances[path] = instance(path,masters[family],maps,values)
    if set(masters) != set(batch.MASTERS)-{'ShuangjinLandscape'}:
        raise RuntimeError('Incomplete city master coverage')
    return instances


def axes(box):
    return tuple(zip(box.min.to_tuple(), box.max.to_tuple()))


def pin_silhouette(data, reduced, original):
    """Pin QEM's outermost rings back to the six LOD0 support planes.

    Attenuate inward, keeping the interior stationary and the mapping strictly
    monotonic (no collapsed triangles). Coincident UV splits move together;
    topology, vertex colours, sockets, collision and LOD0 are untouched.
    """
    _, positions, gaps = ue.GeometryScript_MeshQueries.get_all_vertex_positions(data, False)
    if gaps:
        raise ValueError('Noncompact render buffer')
    points = list(ue.GeometryScript_List.convert_vector_list_to_array(positions))
    for axis, (lo, hi), (left, right) in zip('xyz', axes(reduced), axes(original)):
        if hi <= lo or right <= left:
            raise ValueError(f'Degenerate reduction on {axis}')
        # Ease an overshoot back over at least twice the lost support depth.
        band = min((hi-lo)*.5, max((hi-lo)*.08, 2*abs(lo-left), 2*abs(hi-right)))
        for p in points:
            v = getattr(p, axis)
            if 2*max(left-lo, hi-right) >= hi-lo:
                # Very thin relief with no stationary interior left. Interpolate
                # between supports instead of folding the two bands over.
                setattr(p, axis, left+(v-lo)*(right-left)/(hi-lo))
            elif v < lo+band:
                setattr(p, axis, v+(left-lo)*(1-(v-lo)/band))
            elif v > hi-band:
                setattr(p, axis, v+(right-hi)*(1-(hi-v)/band))
    vectors = ue.GeometryScript_List.convert_array_to_vector_list(points)
    ue.GeometryScript_MeshEdits.set_all_mesh_vertex_positions(data, vectors)


def face_normal(face):
    a, b, c = face
    x,y,z = (u-v for u,v in zip(b,a))
    i,j,k = (u-v for u,v in zip(c,a))
    return y*k-z*j, z*i-x*k, x*j-y*i


def collapse_cost(faces, start, end, supports):
    """Prefer short edges at shallow angles. Never flip a surviving face."""
    loss = 0.
    for face in faces:
        if end in face:
            continue
        old = face_normal(face)
        new = face_normal([end if v==start else v for v in face])
        dot = sum(a*b for a,b in zip(old,new))
        if dot <= 0.:
            return math.inf
        loss += math.hypot(*old)-dot/math.hypot(*new)
    # Penalize losing a silhouette plane, including the base of the support.
    penalty = sum(a in bounds and a!=b for a,b,bounds in zip(start,end,supports))
    return (1+8*penalty)*(math.dist(start,end)**2+loss)


def reduce_small_mesh(data, limit):
    """Finish the engine's 64-triangle minimum on tiny rigid props only.

    Move coincident wedges together but never weld their UV/normal seams.
    Collapse existing edges, not spatial neighbours across an opening.
    """
    query = ue.GeometryScript_MeshQueries
    _, positions, gaps = query.get_all_vertex_positions(data, False)
    if gaps or data.get_triangle_count() > 64:
        raise ValueError('Expected compact small-mesh reduction')
    points = [v.to_tuple() for v in ue.GeometryScript_List.convert_vector_list_to_array(positions)]
    faces = {}
    for i in range(data.get_triangle_count()):
        ids, valid = query.get_triangle_indices(data, i)
        if not valid:
            raise ValueError('Missing render triangle')
        faces[i] = (ids.x, ids.y, ids.z)
    while len(faces) > limit:
        supports = [(min(v),max(v)) for v in zip(*points)]
        fans = {}
        for indices in faces.values():
            face = tuple(points[i] for i in indices)
            for p in face:
                fans.setdefault(p, []).append(face)
        cost, start, end = min((collapse_cost(fan,p,q,supports),p,q) for p,fan in fans.items()
                               for q in {v for face in fan for v in face if v!=p})
        if not math.isfinite(cost):
            raise ValueError('No non-inverting edge contraction')
        points = [end if v==start else v for v in points]
        for key, indices in list(faces.items()):
            if len({points[i] for i in indices}) < 3:
                ue.GeometryScript_MeshEdits.delete_triangle_from_mesh(data, key)
                del faces[key]
    vectors = ue.GeometryScript_List.convert_array_to_vector_list([ue.Vector(*v) for v in points])
    ue.GeometryScript_MeshEdits.set_all_mesh_vertex_positions(data, vectors)
    ue.GeometryScript_MeshRepair.remove_unused_vertices(data)
    ue.GeometryScript_MeshRepair.compact_mesh(data)
    return query.get_mesh_bounding_box(data)


def bake_lod(mesh, index, data):
    # Use material IDs, not section indices: a reduced LOD may omit a section.
    opts = ue.GeometryScriptCopyMeshToAssetOptions(emit_transaction=False, enable_recompute_tangents=True)
    target = ue.GeometryScriptMeshWriteLOD(lod_index=index)
    _, result = ue.GeometryScript_AssetUtils.copy_mesh_to_static_mesh(data, mesh, opts, target, False)
    if result != ue.GeometryScriptOutcomePins.SUCCESS:
        raise RuntimeError(f'{mesh.get_name()}: failed to write LOD{index}')
    editor = ue.get_editor_subsystem(ue.StaticMeshEditorSubsystem)
    settings = editor.get_lod_reduction_settings(mesh, index)
    if settings.percent_triangles != 1. or settings.base_lod_model != index or settings.welding_threshold:
        settings.base_lod_model = index
        settings.percent_triangles = 1.
        settings.welding_threshold = 0.
        editor.set_lod_reduction_settings(mesh, index, settings)


def verify_nanite(mesh, row, scratch, repair):
    # UE exposes the Nanite fallback as render LOD0. Independently verify
    # the unreduced source, then constrain fallback edges if necessary.
    batch.check_bounds(row, axes(batch.read_lod(mesh, 0, scratch, source=True)))
    def check_fallback():
        batch.check_bounds(row, axes(batch.read_lod(mesh, 0, scratch)))
        batch.check_bounds(row, axes(mesh.get_bounding_box()))
    try:
        check_fallback()
    except ValueError:
        if not repair:
            raise
        # Auto can discard the ends of rafters even with RelativeError=0.
        # Retain full triangles only on actual failures; keep Nanite enabled.
        editor = ue.get_editor_subsystem(ue.StaticMeshEditorSubsystem)
        settings = editor.get_nanite_settings(mesh)
        settings.set_editor_property('fallback_target', ue.NaniteFallbackTarget.PERCENT_TRIANGLES)
        settings.set_editor_property('fallback_percent_triangles', 1.)
        editor.set_nanite_settings(mesh, settings, apply_changes=True)
        check_fallback()
        batch.save(mesh)
        ue.log(f"[SJ] Full Nanite fallback: {row['id']}")


def tune_reduction(mesh, row, nanite, scratch, repair):
    """Read built buffers, not the union across LODs reported by StaticMesh."""
    full = mesh.get_num_triangles(0)
    if nanite:
        return verify_nanite(mesh, row, scratch, repair)
    original = batch.read_lod(mesh, 0, scratch)
    batch.check_bounds(row, axes(original))
    if row['pivot'] == 'World':
        return
    changed = False
    envelope = axes(original)
    for index, cap in ((1, .5), (2, .2)):
        reduced = batch.read_lod(mesh, index, scratch)
        over_limit = mesh.get_num_triangles(index) > full*cap
        try:
            batch.check_bounds(row, axes(reduced))
            combined = [(min(a,c), max(b,d)) for (a,b),(c,d) in zip(envelope, axes(reduced))]
            batch.check_bounds(row, combined)
            outside = False
        except ValueError:
            if not repair:
                raise
            outside = True
        if repair and (outside or over_limit):
            if over_limit:
                reduced = reduce_small_mesh(scratch, int(full*cap))
            pin_silhouette(scratch, reduced, original)
            bake_lod(mesh, index, scratch)
            actual = batch.read_lod(mesh, index, scratch)
            batch.check_bounds(row, axes(actual))
            changed = True
        else:
            envelope = combined
        count = mesh.get_num_triangles(index)
        if not 0 < count <= full*cap:
            raise ValueError(f"{row['id']} LOD{index}: {count}/{full} exceeds {cap}")
    batch.check_bounds(row, axes(mesh.get_bounding_box()))
    if changed:
        batch.save(mesh)
        ue.log(f"[SJ] Constrained LODs: {row['id']}")


def bind_meshes(meshes, instances=None):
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
            tune_reduction(asset, row, nanite, scratch, instances is not None)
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
    uv = graph._shader_math(m,'Leaf quadrant','FLOAT2',{'UV':coord,'Leaf':scalar(m,'Leaf')},
                            'return lerp(UV,.5*UV,Leaf);',-100,0)
    connect(uv,'',plate,'UVs')
    output(graph._mul(m,plate,'RGB',color,'RGB'),mp.MP_EMISSIVE_COLOR)
    output(graph._mul(m,plate,'A',color,'A'),mp.MP_OPACITY)
    finish(m)
    result = {}
    for key,stem in (('Mist','MistWisp'),('SunlitMote','SunlitMote'),('Rain','RainStreak'),('AutumnLeaf','AutumnLeaf')):
        result[key] = instance(MOTION+'MI_SJ_'+stem,m,{'SourcePlate':load(VFX+'T_VFX_'+stem+'_D')},
                               {'Leaf':float(key=='AutumnLeaf')})
    result['RainRipple'] = load(VFX+'MI_VFX_RainRipple')
    return result


def build_vfx(world):
    load(VFX+'M_MurimVfxSprite')
    load(VFX+'M_VFX_RainSplashRipple')
    for name,(kind,sprite,cap) in OUTDOOR.items():
        secondary = load(VFX+'MI_VFX_RainRipple') if kind=='RainWithRipples' else None
        system(VFX+'NS_'+name,kind,load(VFX+'MI_VFX_'+sprite),cap,secondary)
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
    output(graph._mul(flame,sprite,'RGB',graph._const(flame,2.4)),mp.MP_EMISSIVE_COLOR)
    fade = graph._mul(flame,graph._node(flame,ue.MaterialExpressionParticleColor),'A',light)
    output(graph._mul(flame,sprite,'A',fade),mp.MP_OPACITY)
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
        stats(load(CORE+'M_Murim'+name))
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
    bind_meshes(meshes)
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
        comp.set_variable_vec3('User.SourceCenter',ue.Vector(*position))
        radius = 450 if name=='Floaters' else 120
        comp.set_variable_vec3('User.SourceExtent',ue.Vector(radius,radius,220))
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
    for label,grid in (*controls,('absent',None),('empty',([],[],[])),
                       ('short',(boxes,cells[:-1],flat)),('cut',(boxes,cells,flat))):
        system_name = label if label in LOCAL or label=='BeaconFlame' else 'RainPrecipitation'
        if label=='Outside':
            system_name = 'Cooking'
        actor = preview_particles(world,actors,system_name,(0,0,1670),grid)
        comp = actor.niagara_component
        if label=='Outside':
            comp.set_variable_vec3('User.SourceCenter',ue.Vector(50000,0,1670))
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
        if system_name != 'RainPrecipitation':
            emitter = 'SJ_'+system_name if system_name in LOCAL else label
            points = cache.read_position_attribute('Position',emitter,True,0)
            ue.log(f'[SJ] T-ENG-16 {emitter} {label}: live={len(points)}')
            if (not points)!=(label=='Outside') or (label=='Cooking' and any(abs(p.x)>120 or abs(p.y)>120 or abs(p.z-1670)>220 for p in points)):
                failures.append((emitter,label))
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
        raise ValueError(f'Failed shelter controls: {failures}')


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
        water_comp.set_editor_property('reverse_culling',True)
        water_comp.set_cast_shadow(False)
    place(CITY+'Waterfront/SM_Port_FreightPier_01',(-19500,-16150,0))
    place(CITY+'Props/SM_Vessel_Sampan_01',(-18500,-16800,0))
    tree = place('/Game/Environment/Assets/Foliage/SM_Tree_Deciduous_03',(-18300,-15900,150))
    tree.set_custom_primitive_data_float(1,1.)
    place(plane,(8000,-25000,100),(18,18,1),stone)
    place(CITY+'Lighting/SM_Light_HearthEmbers_01',(8120,-25110,100)).set_custom_primitive_data_float(3,1.)
    place(CITY+'Lighting/SM_Light_SignalBeacon_01',(7930,-25000,100))
    place(plane,(12000,11600,399),(18,9,1),stone)
    place(CITY+'Architecture/SM_Kit_D4_01',(12000,12500,400)).set_custom_primitive_data_float(2,.72)
    place(CITY+'Props/SM_Trade_Sign_01',(11700,12054,726))
    place(CITY+'Lighting/SM_Light_StreetLantern_01',(12300,12054,726))


VIEWS = {
    'sill':((-12280,10140,438),(-12280,10500,242)), 'lamp':((-5000,-25480,248),(-5000,-24975,207)),
    'water':((-18500,-17650,270),(-18500,-16600,112)), 'flames':((8000,-25750,320),(8000,-25050,222)),
    'arcade':((11900,11020,575),(12000,12100,682)),
}
PASSES = ('lit','basecolor','worldnormal','roughness','subsurface')
STATES = ('dry','rain','snow','night')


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
        'rain':[('RainPrecipitation',(-12280,10500,1740)),('Drip',(12200,12054,738))],
        'snow':[('SnowPrecipitation',(-12280,10500,1150))],
        'night':[('HearthFlame',(8120,-25110,134)),('BeaconFlame',(7930,-25000,164))],
    }
    library = getattr(ue,'MaterialLibrary',getattr(ue,'KismetMaterialLibrary',None))
    for label,values,tint in (
        ('dry',dict(SpringBlossomWeight=1.),(1.06,1.14,.72,1.)),
        ('rain',dict(SeasonIndex=1.,RainIntensity=1.,Wetness=1.,PuddleFill=.72),(.84,1.02,.72,1.)),
        ('snow',dict(SeasonIndex=3.,SnowCover=1.,FrostLevel=1.,SnowIntensity=1.,DeciduousBareness=1.),(.78,.76,.66,1.)),
        ('night',dict(SeasonIndex=2.,UrbanLightWeight=1.),(1.3,.64,.24,1.)),
    ):
        graph._set_mpc_state(world,mpc,dict(WindTime=2.,WindStrength=.85,**values),{'SeasonalFoliageTint':tint})
        library.set_scalar_parameter_value(world,mpc,'UrbanLightWeight',values.get('UrbanLightWeight',0.))
        library.set_scalar_parameter_value(world,motion,'Runoff01',values.get('RainIntensity',0.))
        library.set_vector_parameter_value(world,motion,'Gust012',ue.LinearColor(.8,.6,.4,0.))
        sun.set_intensity(1.35 if label=='night' else 5.)
        fill.set_intensity(.36 if label=='night' else 1.9)
        sun.set_light_color(ue.LinearColor(.53,.68,1.,1.) if label=='night' else ue.LinearColor(1.,.94,.84,1.))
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
            if key in ('water','arcade') and label=='rain':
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
    folder = previews/'ARCH-008/RHI'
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
    sheet('motion',('water','arcade'),['rain-'+p for p in ('lit','motion1','motion2','motion3')])
    frame = previews/'UI/v020-ui-layout-fallback.png'
    marker = folder/'complete' if (folder/'complete').is_file() else folder/'tiles-ready'
    if frame.stat().st_mtime < marker.stat().st_mtime:
        raise RuntimeError('Stale UI sheet; run MurimTools.RenderUiPreviewSheet')
    Image.open(frame).save(batch.AUDIT/'ui.png')
    def probe(tile,x,y):
        with Image.open(folder/(tile+'.png')) as image:
            return ImageStat.Stat(image.convert('RGB').crop((x-8,y-8,x+8,y+8))).median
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
        batch.begin_editor_step()
        batch.protected_hashes()
        reopened = False
        for shared in ('M_MurimFoliage','M_MurimLanternWardVista'):
            load(CORE+shared)
        if '-SJProbeOnly' in args:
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
        elif '-SJSurfacesOnly' in args:
            _,meshes = batch.manifest()
            build_landscape(load(WEATHER))
            bind_meshes(meshes,urban_instances(meshes,load(graph.MPC_PATH),load(CLOCK),load(WEATHER)))
            batch.protected_hashes()
        elif '-SJSwatchesOnly' in args:
            ue.log('[SJ] Diagnostic swatches only')
        else:
            build()
        if '-SJBuildOnly' not in args and '-SJProbeOnly' not in args:
            run_preview(render_swatches(reopened))
