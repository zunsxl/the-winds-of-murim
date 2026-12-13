"""ARCH-006 • Shuangjin materials, native Niagara and RHI look development.

1. Run import_shuangjin_assets.py on /Engine/Maps/Templates/Template_Default.
2. Run this script with -ExecutePythonScript (real RHI, -RenderOffscreen).
   -SJBuildOnly skips rendering. -SJBindOnly updates just the bindings and
   static mesh build settings. -SJPreviewOnly does not modify packages.
3. Run Automation RunTests MurimTools.RenderUiPreviewSheet (also real RHI).
4. Run with project Python --stitch PATH_TO_MIRROR/Saved/Previews.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools/ue_import'))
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
BOUNDS = (-26400., -28800., 24800., 28800.)
LAYERS = {'WharfTimber': 'WharfDirt', 'CanalFlagstone': 'CanalFlagstone', 'CivicPlinth': 'CivicSlate',
          'TeahouseStone': 'TeahousePaver', 'TerraceAlley': 'TerraceCobble', 'ShrineHeadland': 'ShrineStone'}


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


def build_world_state():
    # Preserve parameter IDs (including on repeat runs) for all valley consumers.
    mpc = load(graph.MPC_PATH)
    for key, cls, name, value, count in (
        ('scalar_parameters', ue.CollectionScalarParameter, 'UrbanLightWeight', 0., 26),
        ('vector_parameters', ue.CollectionVectorParameter, 'ShelterBoundsMinMax', ue.LinearColor(*BOUNDS), 5),
    ):
        params = {str(p.get_editor_property('parameter_name')): p for p in mpc.get_editor_property(key)}
        param = params.setdefault(name, cls())
        param.set_editor_property('parameter_name', name)
        param.set_editor_property('default_value', value)
        if len(params) != count:
            raise ValueError(f'{key}: expected {count}, found {list(params)}')
        mpc.set_editor_property(key, list(params.values()))
    batch.save(mpc)
    ue.log('[SJ] MPC_MurimWorldState: 26 scalars, 5 vectors')
    return mpc


def scalar(owner, name, index=None):
    node = graph._node(owner, ue.MaterialExpressionScalarParameter, -1720, 1100, isinstance(owner, ue.MaterialFunction))
    node.set_editor_property('parameter_name', name)
    node.set_editor_property('default_value', 0.)
    if index is not None:
        node.set_editor_property('use_custom_primitive_data', True)
        node.set_editor_property('primitive_data_index', index)
    return node


def consumers(owner, expressions, src):
    """Read pin names before splicing: don't regenerate GUIDs on existing MF inputs/outputs."""
    get = (mel.get_inputs_for_material_function_expression if isinstance(owner, ue.MaterialFunction)
           else mel.get_inputs_for_material_expression)
    links = []
    for dst in expressions:
        inputs = list(get(owner, dst))
        if src in inputs:
            names = list(mel.get_material_expression_input_names(dst))
            for idx, node in enumerate(inputs):
                if node == src:
                    links.append((dst, '' if names[idx] == 'None' else names[idx]))
    if not links:
        raise RuntimeError(f'Unconnected contract input {src.get_name()}')
    return links


def exposure(owner, mpc, surface=True):
    """One nearest, uncompressed tap. Shared:Clamp would silently override point filtering."""
    pos = graph._node(owner, ue.MaterialExpressionWorldPosition, -2800, 900, surface)
    bounds = graph._mpc_param(owner, mpc, 'ShelterBoundsMinMax', -2800, 1100, surface)
    uv = graph._shader_math(owner, 'Roof footprint', 'FLOAT2', {'P': pos, 'BoxXY': bounds},
                            'return (P.xy - BoxXY.xy) / (BoxXY.zw - BoxXY.xy);', -2550, 900, surface)
    sample = graph._node(owner, ue.MaterialExpressionTextureSample, -2300, 900, surface)
    sample.set_editor_property('texture', load(CORE + batch.DRY))
    sample.set_editor_property('sampler_type', st.SAMPLERTYPE_LINEAR_COLOR)
    connect(uv, '', sample, 'UVs')
    inputs = {'P': pos, 'DryMask': sample}
    if surface:
        inputs.update(Interior=scalar(owner, 'bIsInteriorDry'), IndoorFlag=scalar(owner, 'ShelteredInterior', 3))
    mask = 'max(Interior, max(step(0.5, IndoorFlag), Roof))' if surface else 'Roof'
    return graph._shader_math(owner, 'Shuangjin exposure', 'FLOAT1', inputs, '''
        float ElevCm = dot(DryMask.gb, float2(65280.,255.)) * (6000./65535.);
        float Roof = DryMask.r * step(P.z, ElevCm - 20.);
        return 1. - ''' + mask + ';', -1490, 830, surface)


def weather_function(mpc):
    mf = load(graph.MF_WEATHER_PATH)
    nodes = graph._iter_asset_expressions(mf)
    params = {str(n.get_editor_property('parameter_name')): n for n in nodes
              if isinstance(n, ue.MaterialExpressionCollectionParameter)}
    if 'ShelterBoundsMinMax' not in params:
        exposed = exposure(mf, mpc)
        # RainIntensity also drives the inherited wetness floor and ripple strength.
        for i, key in enumerate(('Wetness', 'RainIntensity', 'PuddleFill', 'SnowCover', 'FrostLevel')):
            src = params[key]
            links = consumers(mf, nodes, src)
            effective = graph._mul(mf, src, '', exposed, '', -990, -700 + 230*i, True)
            for dst, pin in links:
                connect(effective, '', dst, pin)
        nodes = graph._iter_asset_expressions(mf)
    # A roof footprint stores a single height (the ridge). Low, swept tile
    # courses are exterior even below it. Never override the two indoor flags.
    exposed, = [n for n in nodes if isinstance(n, ue.MaterialExpressionCustom)
                and n.get_editor_property('description') == 'Shuangjin exposure']
    if not any(isinstance(n, ue.MaterialExpressionScalarParameter) and
               str(n.get_editor_property('parameter_name')) == 'ExteriorTile' for n in nodes):
        links = consumers(mf, nodes, exposed)
        tile = scalar(mf, 'ExteriorTile')
        dry = {str(n.get_editor_property('parameter_name')): n for n in nodes
               if isinstance(n, ue.MaterialExpressionScalarParameter)}
        coverage = graph._shader_math(mf, 'Exposed eave courses', 'FLOAT1',
            {'Weather': exposed, 'Tile': tile, 'Indoor': dry['ShelteredInterior'], 'Dry': dry['bIsInteriorDry']},
            'return max(Weather, Tile * (1. - step(.5, max(Indoor,Dry))));', -1250, 970, True)
        for dst, pin in links:
            connect(coverage, '', dst, pin)
        mel.update_material_function(mf)
        batch.save(mf)
    return mf


def material(name, folder='/Game/Core'):
    m = load_or_create_asset(folder, name, ue.Material, ue.MaterialFactoryNew())
    graph._clear_material_expressions(m)
    if folder == '/Game/Core' and not name.endswith('Landscape'):
        graph._set_usage(m, 'MATUSAGE_INSTANCED_STATIC_MESHES')
        graph._set_usage(m, 'MATUSAGE_NANITE')
    return m


def finish(m):
    mel.layout_material_expressions(m)
    mel.recompile_material(m)
    batch.save(m)
    if '-nullrhi' not in ue.SystemLibrary.get_command_line().lower():
        validate_stats(m)
    return m


def instance(folder, name, parent, maps=None, values=None, colors=None):
    mi = graph._create_mi(folder, name, parent)
    # 5.8 MaterialEditingLibrary setters return false even on success. Verify reads.
    for kind, params in (('texture', maps), ('scalar', values), ('vector', colors)):
        for param, value in (params or {}).items():
            getattr(mel, f'set_material_instance_{kind}_parameter_value')(mi, param, value)
            if getattr(mel, f'get_material_instance_{kind}_parameter_value')(mi, param) != value:
                raise RuntimeError(f'{name}: rejected parameter {param}')
    mel.update_material_instance(mi)
    batch.save(mi)
    return mi


def riverbed_parameter(m, nodes):
    """Keep the valley's terrain-height default; foam must sample the local bed."""
    sample, = [n for n in nodes if isinstance(n, ue.MaterialExpressionRuntimeVirtualTextureSample)]
    if isinstance(sample, ue.MaterialExpressionRuntimeVirtualTextureSampleParameter):
        return False
    links = consumers(m, nodes, sample)
    bed = graph._node(m, ue.MaterialExpressionRuntimeVirtualTextureSampleParameter)
    bed.set_editor_property('parameter_name', 'RiverbedHeight')
    for prop in ('virtual_texture', 'material_type', 'mip_value_mode'):
        bed.set_editor_property(prop, sample.get_editor_property(prop))
    for src, pin in zip(mel.get_inputs_for_material_expression(m, sample),
                        mel.get_material_expression_input_names(sample)):
        if src:
            connect(src, mel.get_input_node_output_name_for_material_expression(sample, src) or '', bed, pin)
    for dst, pin in links:
        connect(bed, mel.get_input_node_output_name_for_material_expression(dst, sample) or 'WorldHeight', dst, pin)
    mel.delete_material_expression(m, sample)
    return True


def break_water_repetition(m, nodes):
    """Warp the inherited paired flow phases together, before normal sampling.

    Keep the flow map, frost, RVT and paused WindTime advection in their own
    coordinates. Zero gain leaves non-port instances on the original response.
    """
    if any(isinstance(n, ue.MaterialExpressionScalarParameter) and
           str(n.get_editor_property('parameter_name')) == 'HarborShelter' for n in nodes):
        return False
    shelter = scalar(m, 'HarborShelter')
    world = graph._node(m, ue.MaterialExpressionWorldPosition)
    warp = graph._shader_math(m, 'Cross-current refraction', 'FLOAT2', {'P': world, 'Gain': shelter}, '''
        float2 p = P.xy * .00037;
        float2 twist = sin(float2(dot(p,float2(.86,.51)),dot(p,float2(-.62,.78))));
        return step(.01,Gain)*(.29*twist + .073*sin(p.yx*3.47 + twist));
    ''', -720, -680)
    count = 0
    for sample in nodes:
        if not isinstance(sample, ue.MaterialExpressionTextureSample):
            continue
        inputs = list(mel.get_inputs_for_material_expression(m, sample))
        if not any(isinstance(n, ue.MaterialExpressionTextureObjectParameter) and
                   str(n.get_editor_property('parameter_name')) == 'WaterFlowNormal' for n in inputs) and not (
                isinstance(sample, ue.MaterialExpressionTextureSampleParameter2D) and
                str(sample.get_editor_property('parameter_name')) == 'WaterRippleNormal'):
            continue
        coords = inputs[0]
        connect(graph._add(m, coords, '', warp), '', sample, 'UVs')
        count += 1
    if count != 3:
        raise RuntimeError(f'Expected two flow phases and one ripple layer, got {count}')
    normal = mel.get_material_property_input_node(m, mp.MP_NORMAL)
    # At grazing angles the normal-map mip chain converges to axial bands.
    # Transfer energy to longer, oblique wind waves before the far bank.
    filtered = graph._shader_math(m, 'Fetch and distance attenuation', 'FLOAT3',
        {'Waves': normal, 'Gain': shelter, 'DepthCm': graph._node(m, ue.MaterialExpressionPixelDepth),
         'P': world, 'TimeWind': graph._mpc_param(m, load(graph.MPC_PATH), 'WindTime')}, '''
        float fetch = smoothstep(1800., 14500., DepthCm);
        float2 p = P.xy * .01;
        float2 chop = sin(float2(dot(p,float2(.58,.37)),dot(p,float2(-.23,.47))) + TimeWind*.53);
        float2 crest = sin(float2(dot(p,float2(1.96,.41)),dot(p,float2(-1.34,.89)))
                          + chop.yx*2.6 + TimeWind*float2(1.8,-1.4));
        float2 swell = float2(.038,.018)*(crest+.45*chop);
        float2 n = lerp(Waves.xy, swell, .96*fetch)*(1.-Gain);
        return normalize(float3(lerp(Waves.xy,n,step(.01,Gain)), Waves.z));
    ''', 1640, -120)
    output(filtered, mp.MP_NORMAL)
    return True


def water():
    m = load(CORE + 'M_MurimWater')
    changed = riverbed_parameter(m, graph._iter_asset_expressions(m))
    nodes = graph._iter_asset_expressions(m)
    if not any(isinstance(n, ue.MaterialExpressionVectorParameter) and
               str(n.get_editor_property('parameter_name')) == 'FlowMapBoundsMinMax' for n in nodes):
        valley = load('/Game/Environment/Assets/Water/T_Water_FlowMap')
        old, = [n for n in nodes if isinstance(n, ue.MaterialExpressionTextureSample)
                and n.get_editor_property('texture') == valley]
        bounds = graph._vector_param(m, 'FlowMapBoundsMinMax', (-126000., -126000., 126000., 126000.))
        xyzw = graph._append(m, bounds, '', bounds, 'A')
        xy = graph._node(m, ue.MaterialExpressionWorldPosition)
        uv = graph._shader_math(m, 'Flow map extent', 'FLOAT2', {'P': xy, 'Area': xyzw},
                                'return (P.xy - Area.xy) / (Area.zw - Area.xy);', -1200, -510)
        new = graph._tex_param(m, 'FlowMap', valley, st.SAMPLERTYPE_LINEAR_COLOR, True)
        connect(uv, '', new, 'UVs')
        for dst, pin in consumers(m, nodes, old):
            channel = mel.get_input_node_output_name_for_material_expression(dst, old)
            connect(new, channel or '', dst, pin)
        mel.delete_material_expression(m, old)
        changed = True
    if break_water_repetition(m, graph._iter_asset_expressions(m)) or changed:
        finish(m)
    folder = CITY + 'Water'
    waters = {}
    height = load(CORE + 'RVT_Shuangjin_Height')
    for key in ('Estuary', 'Canal'):
        mi = instance(folder, 'MI_Water_Shuangjin' + key, m,
                      {'FlowMap': load(folder + '/T_Shuangjin_WaterFlowMap')},
                      values={'HarborShelter': .6875 if key == 'Canal' else .5,
                              'WorldFlowScale': 5/8192, 'WorldRippleScale': 15/8192,
                              'NearRoughness': .125, 'FarDistanceRoughness': .28125},
                      colors={'FlowMapBoundsMinMax': ue.LinearColor(-50400., -50400., 50400., 50400.),
                              'WaterScattering': ue.LinearColor(.015625, .046875, .0390625, 1.)})
        mel.set_material_instance_runtime_virtual_texture_parameter_value(mi, 'RiverbedHeight', height)
        if mel.get_material_instance_runtime_virtual_texture_parameter_value(mi, 'RiverbedHeight') != height:
            raise RuntimeError(f'{key}: rejected local riverbed RVT')
        mel.update_material_instance(mi)
        batch.save(mi)
        waters[key] = mi
    return waters


def stone_weather(m, height, catchment, roof=False):
    # The registered linear _D.A medians are .48 (clay) and .59 (stone).
    # Keep relief at mortar lines and wear through ridges instead of erasing
    # the albedo. The MF applies slope, PuddleNoise and dry-volume gating.
    weather = graph._shader_math(m, 'Tile beds' if roof else 'Worn tread edges', 'FLOAT2',
        {'H': height, 'Basin': catchment}, '''
        float snow = .78 - .22*smoothstep(.39,.65,H);
        return float2(snow,0.);
        ''' if roof else '''
        float snow = .12 + .47 * (1.-smoothstep(.46,.72,H));
        float bed = smoothstep(.39,.54,H) * (1.-smoothstep(.57,.69,H));
        return float2(snow, Basin * bed * .54);
        ''', 100, 560)
    return dict(snow_scale_node=graph._mask(m, weather, '', r=True),
                wet_rough_min_node=graph._const(m, .46 if roof else .43),
                bias_node=graph._const(m, .29 if roof else 0.),
                puddle_mask_node=graph._mask(m, weather, '', g=True))


def build_landscape(mf):
    for suffix in ('Surface', 'Height'):
        target = CORE + 'RVT_Shuangjin_' + suffix
        if not ue.EditorAssetLibrary.does_asset_exist(target):
            batch.save(ue.EditorAssetLibrary.duplicate_asset(CORE + 'RVT_HomeValley_' + suffix, target))
    m = material('M_MurimShuangjinLandscape')
    graph._set_usage(m, 'MATUSAGE_LANDSCAPE')
    coords = graph._node(m, ue.MaterialExpressionLandscapeLayerCoords)
    coords.set_editor_property('mapping_scale', 5.)
    layers = []
    for key in LAYERS:
        layer = ue.LayerBlendInput()
        layer.set_editor_property('layer_name', key)
        layer.set_editor_property('blend_type', ue.LandscapeLayerBlendType.LB_HEIGHT_BLEND)
        layer.set_editor_property('preview_weight', float(key == 'CanalFlagstone'))
        layers.append(layer)
    blends = [graph._node(m, ue.MaterialExpressionLandscapeLayerBlend) for _ in range(4)]
    for blend in blends:
        blend.set_editor_property('layers', layers)
    for key, tile in LAYERS.items():
        for blend, (suffix, sampler) in zip(blends, pbr_types()):
            tex = load(CITY + 'Ground/T_ShuangjinGround_' + tile + '_' + suffix)
            sample = graph._tex_sample(m, tex, sampler)
            connect(coords, '', sample, 'UVs')
            connect(sample, 'RGB', blend, 'Layer ' + key)
            if suffix == 'D':
                connect(sample, 'A', blends[3], 'Layer ' + key)
                for target in blends:
                    connect(sample, 'A', target, 'Height ' + key)
    base, normal, orm, relief = blends
    normal = graph._norm(m, normal)
    rough = graph._mask(m, orm, '', g=True)
    rvt = graph._node(m, ue.MaterialExpressionRuntimeVirtualTextureOutput)
    world = graph._node(m, ue.MaterialExpressionWorldPosition)
    for src, pin in ((base, 'BaseColor'), (rough, 'Roughness'), (normal, 'Normal'),
                     (graph._mask(m, world, '', b=True), 'WorldHeight')):
        connect(src, '', rvt, pin)
    puddle = graph._tex_sample(m, load(CITY + 'Ground/T_Shuangjin_Mask_Puddle'), st.SAMPLERTYPE_LINEAR_GRAYSCALE, True)
    uv = graph._shader_math(m, 'Landscape vertex centres', 'FLOAT2', {'P': world},
                            'return (P.xy + 50450.) / 100900.;', -500, 200)
    connect(uv, '', puddle, 'UVs')
    fn = graph._call_weather_fn(m, mf, base, '', rough, '', normal, '', enable_puddles=True,
                                **stone_weather(m, relief, graph._mask(m, puddle, 'RGB', r=True)))
    weather_outputs(fn)
    output(graph._mask(m, orm, '', r=True), mp.MP_AMBIENT_OCCLUSION)
    return finish(m)


def weather_outputs(fn):
    output(fn, mp.MP_FRONT_MATERIAL, 'OutSubstrate')


def pbr_types():
    return (('D', st.SAMPLERTYPE_COLOR), ('N', st.SAMPLERTYPE_NORMAL), ('ORM', st.SAMPLERTYPE_MASKS))


def emission(m, mpc, family, albedo):
    weight = graph._mpc_param(m, mpc, 'UrbanLightWeight')
    if family == 'WindowGlow':
        strength = graph._mul(m, albedo, 'A', weight)
    else:
        path = ('Water/T_LanternWard_Glow_MSK' if family == 'LanternWardVista'
                else 'Lighting/T_Light_LanternEmissive_MSK')
        mask = graph._tex_sample(m, load(CITY + path), st.SAMPLERTYPE_MASKS, clamp=True)
        strength = graph._mul(m, mask, 'R', weight)
    if family == 'LanternEmissive':
        phase = graph._mul(m, graph._mpc_param(m, mpc, 'WindTime'), '', graph._const(m, .38))
        sine = graph._node(m, ue.MaterialExpressionSine)
        sine.set_editor_property('period', 1.)
        connect(graph._add(m, phase, '', scalar(m, 'FlickerPhase', 2)), '', sine, '')
        pulse = graph._add(m, graph._const(m, .94), '', graph._mul(m, sine, '', graph._const(m, .06)))
        strength = graph._mul(m, strength, '', pulse)
    amber = graph._vector_param(m, 'BaseWarmAmber', (1.85, .78, .205, 1.))
    return graph._mul(m, amber, '', strength)


def sway(m, mpc, fabric):
    pos = graph._node(m, ue.MaterialExpressionWorldPosition)
    time = graph._mpc_param(m, mpc, 'WindTime')
    wind = graph._mpc_param(m, mpc, 'WindStrength')
    if fabric:
        red = graph._mask(m, graph._node(m, ue.MaterialExpressionVertexColor), '', r=True)
        # Static dressing shares this atlas but has no vertex colours (defaults to white).
        factor = graph._mul(m, red, '', scalar(m, 'ClothSway'))
    else:
        factor = scalar(m, 'LanternSwing')
    offset = graph._shader_math(m, 'Harbor sway', 'FLOAT3', {'P': pos, 'Phase': time, 'Wind': wind, 'Free': factor},
                                'return float3(0,1,0) * Free * Wind * 2.1 * sin(Phase * 1.8 + P.x*.002);', 560, 800)
    output(offset, mp.MP_WORLD_POSITION_OFFSET)


def urban_master(family, mpc, mf, defaults):
    m = material('M_Murim' + family)
    # Per-texture samplers retain X-only wrap on Song trim and Clamp on atlases.
    maps = []
    for (suffix, sampler), texture in zip(pbr_types(), defaults):
        node = graph._tex_param(m, suffix, texture, sampler)
        node.set_editor_property('sampler_source', ue.SamplerSourceMode.SSM_FROM_TEXTURE_ASSET)
        maps.append(node)
    albedo, normal, orm = maps
    pos = graph._node(m, ue.MaterialExpressionWorldPosition)
    tint = {'ColorIn': albedo, 'Wear': scalar(m, 'Wear', 0), 'P': pos, 'Capillary': scalar(m, 'Capillary')}
    code = '''
        float3 wood = ColorIn * lerp(float3(.96,.97,1.),float3(1.04,1.01,.95),Wear);
        wood *= 1. - .34 * Capillary * (1. - smoothstep(-6., 45., P.z));
    '''
    if family == 'RoofTile':
        tint['Lichen'] = scalar(m, 'Lichen', 2)
        code += 'wood *= lerp(1.,float3(.87,.98,.8), Lichen * saturate(1.-ColorIn.r*3.));'
    elif family == 'Architecture':
        tint['Cinnabar'] = scalar(m, 'Cinnabar', 1)
        code += 'wood.r *= 1. + .13 * Cinnabar * saturate(8.*(wood.r - wood.g));'
    elif family == 'CoastalBank':
        # The horizon and the skyline's new meadow slot are both open sheets,
        # but the latter also contains closed pavilions. Cull per material.
        m.set_editor_property('two_sided', True)
        code += '''
            float2 p = P.xy * .0012;
            float grove = .5 + .25*sin(p.x*.47+p.y*.72) + .25*sin(p.y*1.35-p.x*.94);
            float3 foliage = lerp(float3(.045,.103,.057),float3(.18,.242,.088),grove);
            wood = lerp(float3(.29,.225,.15),foliage,smoothstep(75.,550.,P.z)) * (.65 + ColorIn.g*2.);
        '''
    elif family in ('Fixture', 'LanternEmissive'):
        tint['Alloy'] = graph._mask(m, orm, 'RGB', b=True)
        code += 'wood = lerp(wood, max(wood,float3(.31,.165,.064)), Alloy*.78);'
    base = graph._shader_math(m, 'Salt line and finish', 'FLOAT3', tint, code + 'return wood;', 100, -300)
    puddles = family == 'Architecture'
    controls = {'snow_scale_node': graph._const(m, .48)}
    if puddles or family == 'RoofTile':
        h = graph._mask(m, albedo, 'A', r=True)
        controls = stone_weather(m, h, graph._const(m, 1.), family == 'RoofTile')
    fn = graph._call_weather_fn(m, mf, base, '', orm, 'G', normal, 'RGB', enable_puddles=puddles, **controls)
    metal = graph._mask(m, orm, 'RGB', b=True)
    diffuse = graph._mul(m, fn, 'OutBaseColor', graph._one_minus(m, metal))
    dielectric = graph._lerp(m, graph._const3(m, .04, .04, .04), '', graph._const3(m, .02, .02, .02), '',
                             fn, 'OutWaterCoatWeight')
    f0 = graph._lerp(m, dielectric, '', fn, 'OutBaseColor', metal)
    slab = graph._node(m, ue.MaterialExpressionSubstrateSlabBSDF)
    connect(diffuse, '', slab, 'Diffuse Albedo')
    connect(f0, '', slab, 'F0')
    for source, dest in (('OutNormal', 'Normal'), ('OutRoughness', 'Roughness'),
                         ('OutWaterCoatWeight', 'Second Roughness Weight'), ('OutWaterCoatRoughness', 'Second Roughness')):
        connect(fn, source, slab, dest)
    if family in ('WindowGlow', 'LanternEmissive', 'LanternWardVista'):
        connect(emission(m, mpc, family, albedo), '', slab, 'Emissive Color')
    if family in ('LanternEmissive', 'Fixture', 'StreetFabric'):
        sway(m, mpc, family == 'StreetFabric')
    if family == 'StreetFabric':
        m.set_editor_property('blend_mode', ue.BlendMode.BLEND_MASKED)
        m.set_editor_property('two_sided', True)
        output(albedo, mp.MP_OPACITY_MASK, 'A')
    output(slab, mp.MP_FRONT_MATERIAL)
    output(orm, mp.MP_AMBIENT_OCCLUSION, 'R')
    return finish(m)


def urban_instances(textures, mpc, mf):
    families = {'Arch_RoofClayTile': 'RoofTile', 'Arch_LatticeScreen': 'WindowGlow',
                'LanternWard_Vista': 'LanternWardVista', 'Light_LanternFixtures': 'Fixture',
                'Interior_FurnitureWood': 'InteriorProp', 'Interior_TextilesCeramics': 'InteriorProp',
                'Props_StreetDressing': 'StreetFabric'}
    masters, instances = {}, {}
    maps = {s: load('/Game/Environment/Assets/Ground/T_Ground_Meadow_' + s) for s, _ in pbr_types()}
    coast = urban_master('CoastalBank', mpc, mf, maps.values())
    instances['MI_Ground_Meadow'] = instance(CITY + 'Ground', 'MI_Ground_Meadow', coast, maps)
    for stem, item in textures.items():
        if not stem.endswith('_ORM') or item.art_id == 'ART-020':
            continue
        folder = item.ue_package_dir
        key = stem[2:-4]
        maps = {k: load(f'{folder}/T_{key}_{k}') for k, _ in pbr_types()}
        variants = {'': families.get(key, 'Architecture')}
        if key == 'Props_StreetDressing':
            variants['_Moving'] = 'StreetFabric'
        if key == 'Arch_TimberWeathered':
            variants['_Interior'] = 'Architecture'
        if key == 'Light_LanternFixtures':
            variants.update(_Emissive='LanternEmissive', _Swing='Fixture', _Emissive_Swing='LanternEmissive')
        for suffix, family in variants.items():
            if family not in masters:
                masters[family] = urban_master(family, mpc, mf, maps.values())
            values = {'bIsInteriorDry': float(suffix == '_Interior')}
            if family == 'RoofTile':
                values['ExteriorTile'] = 1.
            if key.startswith('Waterfront_'):
                values['Capillary'] = 1.
            if suffix == '_Moving':
                values['ClothSway'] = 1.
            if suffix.endswith('_Swing'):
                values['LanternSwing'] = 1.
            colors = {'BaseWarmAmber': ue.LinearColor(.212, .098, .033, 1.)} if family == 'WindowGlow' else {}
            name = 'MI_' + key + suffix
            instances[name] = instance(folder, name, masters[family], maps, values, colors)
    soil = {s: load(CITY + 'Ground/T_ShuangjinGround_WharfDirt_' + s) for s, _ in pbr_types()}
    instances['MI_WharfSoil'] = instance(CITY + 'Ground', 'MI_WharfSoil', masters['Architecture'], soil)
    return instances


# Calibrated after slot binding and basis correction. Penalize long edges on
# these coarse Nanite clusters without scaling placements or clamping bounds.
EDGE_LIMITED = {
    'SM_Kit_D4_TeahouseBalcony_01', 'SM_Kit_D5_CourtyardResidence_01', 'SM_Kit_D5_TerraceAlleyWall_01',
    'SM_Wharf_TimberPier_01', 'SM_Wharf_TimberQuay_01', 'SM_Canal_ArchBridge_01',
    'SM_Landmark_BlackMarketDen_Ext', 'SM_Landmark_PortGuildhall_Ext', 'SM_Landmark_GrandTeahouse_Ext',
    'SM_Landmark_MartialHall_Ext', 'SM_Landmark_HarborShrine_Ext', 'SM_Landmark_SignalTower_Ext',
}


def validate_bound_mesh(mesh, item, nanite, hulls):
    # Material slot edits trigger a fresh Nanite reduction. Its simplified
    # clusters can overshoot the roof even though the imported LOD0 passed.
    editor = ue.get_editor_subsystem(ue.StaticMeshEditorSubsystem)
    # FbxFactory reflects positions but not all imported split normals under
    # the city basis conversion. Rebuild from final winding and hard edges:
    # a south-looking capture must see -Y, not +Y, on a north-facing door.
    settings = editor.get_lod_build_settings(mesh, 0)
    if not settings.get_editor_property('recompute_normals'):
        settings.set_editor_property('recompute_normals', True)
        settings.set_editor_property('recompute_tangents', True)
        editor.set_lod_build_settings(mesh, 0, settings)
        batch.save(mesh)
    if mesh.get_name() in EDGE_LIMITED:
        settings = editor.get_nanite_settings(mesh)
        if settings.get_editor_property('max_edge_length_factor') < 1.:
            settings.set_editor_property('max_edge_length_factor', 1.)
            if mesh.get_name() == 'SM_Wharf_TimberPier_01':
                settings.set_editor_property('fallback_relative_error', 1.)
            editor.set_nanite_settings(mesh, settings, apply_changes=True)
            batch.save(mesh)
    mesh.get_num_vertices(0)  # Block until the post-binding build has completed.
    if nanite:
        target = item.model_rule.height_m * 100
        # Long horizontal beams may extrapolate beyond the original end caps
        # at coarse reductions. Rebuild with stricter edge costs, never clip
        # bounds or change the collision. Fail the normal audit if none fit.
        for factor in (2., 4., 8., 16., .5, .125):
            z = mesh.get_bounding_box().max.z
            if abs(z-target) <= target*.1:
                break
            settings = editor.get_nanite_settings(mesh)
            ue.log(f'[SJ] {mesh.get_name()} reduction Z={z:.1f} cm; rebuilding edge factor {factor}')
            settings.set_editor_property('max_edge_length_factor', factor)
            editor.set_nanite_settings(mesh, settings, apply_changes=True)
            mesh.get_num_vertices(0)
            batch.save(mesh)
    batch.check_mesh(mesh, item, nanite, hulls, editor)


def bind_meshes(meshes, instances, waters):
    instances.update(MI_Leaf_Bamboo=load('/Game/Environment/Assets/Foliage/MI_Foliage_Bamboo'),
                     MI_Rock_Mountain=load('/Game/Environment/Assets/Rocks/MI_Rock_Mountain'))
    interiors = 0
    for name, (item, nanite, kind) in meshes.items():
        mesh = load(item.ue_package_dir + '/' + name)
        hulls = batch.expected_hulls(ROOT / item.rel_path, kind)
        slots = batch.legacy.get_static_mesh_slot_names(mesh)
        bindings = list(mesh.get_editor_property('static_materials'))
        changed = False
        for i, slot in enumerate(slots):
            key = slot.replace('_Clamp', '').removesuffix('_Wrap')
            if key == 'MI_Water_Shuangjin':
                mi = waters['Canal' if 'Canal' in name else 'Estuary']
            else:
                if key == 'MI_Props_StreetDressing' and name.startswith(('SM_Prop_D4_', 'SM_Prop_D5_')):
                    key += '_Moving'
                if name == 'SM_Light_StreetLantern_01':
                    key += '_Swing'
                mi = instances[key]
            if mesh.get_material(i) != mi:
                bindings[i].set_editor_property('material_interface', mi)
                changed = True
            interiors += int(name.startswith('SM_Kit_') and key.endswith('_Interior'))
        if changed:
            # Invalidate Nanite and distance fields once, not once per slot.
            mesh.set_editor_property('static_materials', bindings)
            batch.save(mesh)
        validate_bound_mesh(mesh, item, nanite, hulls)
        for i, binding in enumerate(bindings):
            if mesh.get_material(i) != binding.get_editor_property('material_interface'):
                raise RuntimeError(f'{name} slot {i} rejected {slots[i]}')
    if interiors != 7:
        raise RuntimeError(f'Expected seven standing dry kit slots; got {interiors}')
    ue.log(f'[SJ] Bound {len(meshes)} meshes, {interiors} standing dry kits')


def winter_canopy(mpc):
    # Dormant canopy WPO switches off with distance. Also reject masked
    # fragments on every LOD, preserving evergreen and groundcover controls.
    m = load(CORE + 'M_MurimFoliage')
    mask = mel.get_material_property_input_node(m, mp.MP_OPACITY_MASK)
    if isinstance(mask, ue.MaterialExpressionCustom) and mask.get_editor_property('description') == 'Winter abscission':
        return
    params = {str(n.get_editor_property('parameter_name')): n for n in graph._iter_asset_expressions(m)
              if isinstance(n, ue.MaterialExpressionScalarParameter)}
    cutoff = graph._shader_math(m, 'Winter abscission', 'FLOAT1', {
        'Coverage': mask, 'Respond': params['BarenessResponse'], 'Evergreen': params['bEvergreen'],
        'Drop': graph._mpc_param(m, mpc, 'DeciduousBareness'), 'Season': graph._mpc_param(m, mpc, 'SeasonIndex')},
        'return (Evergreen < .5 && Respond > .5 && (Season > 2.5 || Drop >= .999)) ? 0. : Coverage;', 980, 680)
    output(cutoff, mp.MP_OPACITY_MASK)
    finish(m)


def build_vfx(mpc):
    # The particle renderer also clips the final shaded position at eaves. This
    # supplements, but cannot replace, simulation-side ArrayFloat4 kill modules.
    for name in ('M_MurimVfxSprite', 'M_VFX_RainSplashRipple'):
        mat = load('/Game/VFX/' + name)
        clips = [n for n in graph._iter_asset_expressions(mat) if isinstance(n, ue.MaterialExpressionCustom)
                 and n.get_editor_property('description') == 'Shuangjin exposure']
        if not clips:
            old = mel.get_material_property_input_node(mat, mp.MP_OPACITY)
            channel = mel.get_material_property_input_node_output_name(mat, mp.MP_OPACITY)
            clips = [exposure(mat, mpc, False)]
            output(graph._mul(mat, old, channel, clips[0]), mp.MP_OPACITY)
        # Particles, unlike surface weather, have no 20 cm tile allowance.
        clips[0].set_editor_property('code', '''
            float roof = dot(DryMask.gb, float2(65280.,255.)) * (6000./65535.);
            return 1. - step(.5,DryMask.r) * step(P.z,roof+.05);
        ''')
        finish(mat)
    sprites = {p.stem: load('/Game/VFX/' + p.stem) for p in (ROOT / 'Content/VFX').glob('MI_VFX_*.uasset')}
    for key, opacity, size in (('Rain', .68, .59), ('Snow', .91, .53),
                               ('BlossomPetal', 1., 1.18), ('AutumnLeaf', 1., .91)):
        mi = sprites['MI_VFX_' + key]
        cfg = dict(graph.VFX_SPRITE_MI_CONFIGS[mi.get_name()], opac=opacity, size_scale=size,
                   near_start=135., near_end=390.)
        graph._apply_vfx_sprite_mi_config(mi, cfg)
        mel.update_material_instance(mi)
        batch.save(mi)
    graph.build_niagara_systems(sprites)
    flame = material('M_VFX_ShuangjinFlame', '/Game/VFX')
    flame.set_editor_property('blend_mode', ue.BlendMode.BLEND_ADDITIVE)
    flame.set_editor_property('shading_model', ue.MaterialShadingModel.MSM_UNLIT)
    flame.set_editor_property('two_sided', True)
    graph._set_usage(flame, 'MATUSAGE_NIAGARA_SPRITES')
    sprite = graph._node(flame, ue.MaterialExpressionParticleSubUV)
    sprite.set_editor_property('texture', load(CITY + 'Lighting/T_VFX_FlameFlipbook_D'))
    light = graph._mpc_param(flame, mpc, 'UrbanLightWeight')
    output(graph._mul(flame, sprite, 'RGB', graph._const(flame, 2.4)), mp.MP_EMISSIVE_COLOR)
    fade = graph._mul(flame, graph._node(flame, ue.MaterialExpressionParticleColor), 'A', light)
    output(graph._mul(flame, sprite, 'A', fade), mp.MP_OPACITY)
    finish(flame)
    for kind, cap in (('HearthFlame', 128), ('BeaconFlame', 256)):
        system = ue.MurimVfxBuilderLibrary.build_weather_niagara_system('/Game/VFX/NS_' + kind, kind, flame, None, cap)
        if not isinstance(system, ue.NiagaraSystem):
            raise RuntimeError(f'Niagara build failed: {kind}')
        batch.save(system)
    ue.log('[SJ] Rebuilt eight outdoor systems and two flames via MurimVfxBuilderLibrary')
    ue.log_warning('[SJ] ART-009/019: native builder exposes User.ShelterRoofBoxes but lacks particle '
                   'spawn/update kill modules. Renderer clipping is not simulation-side validation.')


def build():
    textures, meshes = batch.manifest()
    if '-SJWaterOnly' in ue.SystemLibrary.get_command_line():
        water()
        graph.audit_material_invariants()
        return
    if '-SJBindOnly' in ue.SystemLibrary.get_command_line():
        instances = {p.stem: load(CITY + p.parent.name + '/' + p.stem)
                     for p in (ROOT / 'Content/Environment/Shuangjin').rglob('MI_*.uasset')}
        waters = {k: instances['MI_Water_Shuangjin' + k] for k in ('Estuary', 'Canal')}
        bind_meshes(meshes, instances, waters)
        graph.audit_material_invariants()
        return
    mpc = build_world_state()
    mf = weather_function(mpc)
    build_landscape(mf)
    waters = water()
    instances = urban_instances(textures, mpc, mf)
    winter_canopy(mpc)
    build_vfx(mpc)
    bind_meshes(meshes, instances, waters)
    graph.audit_material_invariants()


def rig(world, actors):
    for actor in list(actors.get_all_level_actors()):
        actors.destroy_actor(actor)
    for cmd in ('r.TextureStreaming 0', 'r.AntiAliasingMethod 4', 'Editor.AsyncTextureCompilation 0'):
        ue.SystemLibrary.execute_console_command(world, cmd)
    spawn = actors.spawn_actor_from_class
    sun = spawn(ue.DirectionalLight, ue.Vector(0, 0, 800), ue.Rotator(pitch=-45., yaw=58.))
    key = sun.get_component_by_class(ue.DirectionalLightComponent)
    key.set_mobility(ue.ComponentMobility.MOVABLE)
    key.set_editor_property('atmosphere_sun_light', True)
    # Soft unshadowed bounce on the rig, independent of sky capture timing.
    bounce = spawn(ue.DirectionalLight, ue.Vector(100, 0, 800), ue.Rotator(pitch=-28., yaw=-100.))
    fill = bounce.get_component_by_class(ue.DirectionalLightComponent)
    fill.set_mobility(ue.ComponentMobility.MOVABLE)
    fill.set_cast_shadows(False)
    fill.set_editor_property('atmosphere_sun_light', False)
    fill.set_light_color(ue.LinearColor(.76, .88, 1., 1.))
    spawn(ue.SkyAtmosphere, ue.Vector())
    sky = spawn(ue.SkyLight, ue.Vector(0, 0, 700)).get_component_by_class(ue.SkyLightComponent)
    sky.set_mobility(ue.ComponentMobility.MOVABLE)
    sky.set_editor_property('real_time_capture', True)
    camera = spawn(ue.SceneCapture2D, ue.Vector(-500, 0, 175))
    rt = ue.RenderingLibrary.create_render_target2d(world, 960, 540, ue.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
    cap = camera.capture_component2d
    graph._configure_preview_capture(cap, rt, 49.)
    pps = cap.get_editor_property('post_process_settings')
    for limit in ('min', 'max'):
        name = 'auto_exposure_' + limit + '_brightness'
        pps.set_editor_property('override_' + name, True)
        pps.set_editor_property(name, 1.)
    cap.set_editor_property('post_process_settings', pps)
    return camera, key, fill, sky, rt


def preview_scene(actors):
    def place(path, xyz, scale=(1., 1., 1.), override=None):
        actor = actors.spawn_actor_from_class(ue.StaticMeshActor, ue.Vector(*xyz))
        comp = actor.static_mesh_component
        comp.set_mobility(ue.ComponentMobility.MOVABLE)
        mesh = load(path)
        mesh.get_num_vertices(0)
        comp.set_static_mesh(mesh)
        actor.set_actor_scale3d(ue.Vector(*scale))
        if override:
            comp.set_material(0, load(override))
        return comp

    # Looking south at the Black Market Den's western roof boundary. Screen
    # right (-X) is exposed. Screen left (+X) is sheltered at 200 cm.
    plane = '/Engine/BasicShapes/Plane'
    for x in (-12800, -12600):
        place(plane, (x, 10500, 200), (2, 4, 1), CITY + 'Architecture/MI_Arch_TimberWeathered')
    for x in (-12865, -12535):
        place('/Engine/BasicShapes/Cube', (x, 10630, 330), (.23, .3, 2.6), CITY + 'Architecture/MI_Arch_TimberLacquered')
    place(CITY + 'Lighting/SM_Light_StreetLantern_01', (-12700, 10570, 206))
    place(plane, (-5000, -25000, 100), (15, 15, 1), CITY + 'Waterfront/MI_Waterfront_CanalMasonry')
    place(CITY + 'Doors/SM_Door_SlidingLattice_01', (-5000, -24900, 100))
    place(CITY + 'Lighting/SM_Light_StreetLantern_01', (-5110, -24985, 100))
    place(CITY + 'Lighting/SM_Light_InteriorLamp_01', (-4910, -24985, 100))
    place(plane, (-18500, -16700, -160), (65, 65, 1), CITY + 'Waterfront/MI_Waterfront_CanalMasonry')
    place(plane, (-18500, -16700, 0), (60, 60, 1), CITY + 'Water/MI_Water_ShuangjinEstuary')
    place(CITY + 'Waterfront/SM_Wharf_TimberPier_01', (-18500, -15950, 0))
    place(CITY + 'Props/SM_Vessel_CanalSampan_01', (-18500, -16800, 0))
    tree = place('/Game/Environment/Assets/Foliage/SM_Tree_Deciduous_03', (-18300, -15400, 150))
    tree.set_custom_primitive_data_float(1, 1.)
    place(plane, (8000, -25000, 100), (18, 18, 1), CITY + 'Architecture/MI_Arch_StoneAshlar')
    place(CITY + 'Lighting/SM_Light_HearthEmbers_01', (8120, -25110, 100)).set_custom_primitive_data_float(3, 1.)
    place(CITY + 'Lighting/SM_Light_SignalBeacon_01', (7930, -25000, 100))


def preview_particles(world, actors, name, position):
    # Isolate each system for deterministic warm-up after the registration tick.
    system = load('/Game/VFX/NS_' + name)
    ue.SystemLibrary.execute_console_command(world, 'Editor.AsyncAssetCompilationFinishAll')
    actor = actors.spawn_actor_from_class(ue.NiagaraActor, ue.Vector(*position))
    comp = actor.niagara_component
    comp.set_force_solo(True)
    comp.set_editor_property('allow_scalability', False)
    comp.set_asset(system)
    comp.set_variable_float('User.SpawnRateScale', 1.)
    comp.set_variable_float('User.SimulationSpeed', 1.)
    comp.set_variable_float('User.UrbanLightWeight', float(name.endswith('Flame')))
    comp.activate(True)
    ue.log(f'[SJ] Registered preview system {name}')
    return actor


def validate_stats(mat):
    stats = graph._log_material_stats(mat, mat.get_name())
    if mat.get_name() == 'M_MurimShuangjinLandscape' and stats['samplers'] > 14:
        raise RuntimeError(f'Landscape sampler ceiling exceeded: {stats}')


def preview_stats():
    # Force SM6 compilation even when the package construction pass used NullRHI.
    for path in sorted((ROOT / 'Content/Core').glob('M_Murim*.uasset')):
        validate_stats(load(CORE + path.stem))
    for path in sorted((ROOT / 'Content/Environment/Shuangjin').rglob('MI_*.uasset')):
        mel.get_statistics(load(CITY + path.parent.name + '/' + path.stem))
    for name in ('M_MurimVfxSprite', 'M_VFX_RainSplashRipple', 'M_VFX_ShuangjinFlame'):
        graph._log_material_stats(load('/Game/VFX/' + name), name)


def run_preview(frames, label):
    """Advance on distinct editor ticks for Nanite, Niagara and skylight updates."""
    def advance(_dt):
        if frames.gi_running:
            return
        try:
            next(frames)
            return
        except StopIteration:
            ue.log(f'[{label}] Preview complete')
        except Exception:
            import traceback
            ue.log_error(traceback.format_exc())
        ue.unregister_slate_post_tick_callback(handle)
        ue.EditorPythonScripting.set_keep_python_script_alive(False)

    handle = ue.register_slate_post_tick_callback(advance)
    ue.EditorPythonScripting.set_keep_python_script_alive(True)


def render_swatches():
    preview_stats()
    folder = ROOT / 'Saved/Previews/Materials/Shuangjin'
    folder.mkdir(parents=True, exist_ok=True)
    (folder / 'complete').unlink(missing_ok=True)
    ue.get_editor_subsystem(ue.LevelEditorSubsystem).load_level('/Engine/Maps/Templates/Template_Default')
    world = ue.get_editor_subsystem(ue.UnrealEditorSubsystem).get_editor_world()
    actors = ue.get_editor_subsystem(ue.EditorActorSubsystem)
    camera, sun, fill, sky, rt = rig(world, actors)
    cap = camera.capture_component2d
    mpc = load(graph.MPC_PATH)
    gbuffer = graph._build_gbuffer_pp_materials()
    preview_scene(actors)
    # SceneCapture runs within one editor tick: wait for the actual BCn/BGRA8
    # resources, not just their material permutations, before the first frame.
    ue.SystemLibrary.execute_console_command(world, 'Editor.AsyncAssetCompilationFinishAll')
    views = {
        'sill': ((-12700, 10140, 438), (-12700, 10500, 242)),
        'lamp': ((-5000, -25480, 248), (-5000, -24975, 207)),
        'water': ((-18500, -18000, 350), (-18500, -16600, 145)),
        'flames': ((8000, -25750, 320), (8000, -25050, 222)),
    }
    effects = {
        'rain': [('RainPrecipitation', (-18500, -16700, 1850))],
        'snow': [('SnowPrecipitation', (-18500, -16700, 1100))],
        'night': [('HearthFlame', (8120, -25110, 126)), ('BeaconFlame', (7930, -25000, 180))],
    }
    for label, values, tint in (
        ('dry', dict(SpringBlossomWeight=1.), (1.06, 1.14, .72, 1.)),
        ('rain', dict(SeasonIndex=1., RainIntensity=1., Wetness=1., PuddleFill=.72), (.84, 1.02, .72, 1.)),
        ('snow', dict(SeasonIndex=3., SnowCover=1., FrostLevel=1., SnowIntensity=1., DeciduousBareness=1.),
         (.78, .76, .66, 1.)),
        ('night', dict(SeasonIndex=2., UrbanLightWeight=1.), (1.3, .64, .24, 1.)),
    ):
        graph._set_mpc_state(world, mpc, dict(WindTime=2., **values), {'SeasonalFoliageTint': tint})
        library = getattr(ue, 'MaterialLibrary', getattr(ue, 'KismetMaterialLibrary', None))
        library.set_scalar_parameter_value(world, mpc, 'UrbanLightWeight', values.get('UrbanLightWeight', 0.))
        sun.set_intensity(1.35 if label == 'night' else 5.)
        fill.set_intensity(.36 if label == 'night' else 1.9)
        sun.set_light_color(ue.LinearColor(.53, .68, 1., 1.) if label == 'night' else ue.LinearColor(1., .94, .84, 1.))
        sky.recapture_sky()
        particles = [preview_particles(world, actors, *recipe) for recipe in effects.get(label, ())]
        for _ in range(45):
            yield
        for actor in particles:
            comp = actor.niagara_component
            comp.activate(True)
            comp.advance_simulation(90, 1. / 30.)
            ue.log(f'[SJ] {comp.get_asset().get_name()} preview active={comp.is_active()}')
        for key, (origin, target) in views.items():
            loc = ue.Vector(*origin)
            rotation = ue.MathLibrary.find_look_at_rotation(loc, ue.Vector(*target))
            camera.set_actor_location_and_rotation(loc, rotation, False, False)
            ue.get_editor_subsystem(ue.UnrealEditorSubsystem).set_level_viewport_camera_info(loc, rotation)
            for _ in range(24):
                yield
            passes = ('lit', 'basecolor', 'worldnormal', 'roughness') if label == 'rain' else ('lit',)
            for channel in passes:
                post = gbuffer.get(channel)
                graph._apply_pp_blendable(cap, post)
                for _ in range(12):
                    cap.capture_scene()
                    yield
                filename = f'{key}-{label}-{channel}.png'
                ue.RenderingLibrary.export_render_target(world, rt, str(folder), filename)
                graph._apply_pp_blendable(cap, None, post)
                ue.log(f'[SJ] RHI capture {filename}')
        for actor in particles:
            actors.destroy_actor(actor)
    (folder / 'complete').write_text('28 RHI tiles', encoding='utf-8')


def export_ui():
    # Read back the imported resources, not ArtSource or fallback brush images.
    folder = ROOT / 'Saved/Previews/UI/Shuangjin'
    folder.mkdir(parents=True, exist_ok=True)
    for group in ('HUD', 'Panels', 'States'):
        for source in sorted((ROOT / 'Staging/UI' / group).glob('*.png')):
            task = ue.AssetExportTask()
            task.object = load(f'/Game/UI/Textures/{group}/{source.stem}')
            task.filename = str(folder / source.name)
            task.exporter = ue.TextureExporterPNG()
            task.automated = task.replace_identical = True
            task.prompt = False
            if not ue.Exporter.run_asset_export_task(task):
                raise RuntimeError(f'Cannot export {source.name} for UI readback')


def ui_sheet(directory):
    """Keep the real Slate frame intact. Label additional atlas states separately."""
    from PIL import Image, ImageDraw, ImageFont
    frame = directory / 'v020-ui-layout-fallback.png'  # fixed filename in MurimTools.RenderUiPreviewSheet
    assets = directory / 'Shuangjin'
    if frame.stat().st_mtime < (directory.parents[2] / 'Content/UI/Textures/HUD/T_UI_HudBarFrame.uasset').stat().st_mtime:
        raise RuntimeError('Stale UI sheet: rerun MurimTools.RenderUiPreviewSheet with real RHI')
    sheet = Image.new('RGB', (2400, 2250), '#1E1C1A')
    sheet.paste(Image.open(frame).convert('RGB'))
    draw = ImageDraw.Draw(sheet)
    body = ImageFont.truetype(str(ROOT / 'Staging/UI/Fonts/MurimBody.ttf'), 22)
    header = ImageFont.truetype(str(ROOT / 'Staging/UI/Fonts/MurimDisplay.ttf'), 23)

    def label(x, y, text, face=body, anchor='lm', color='#F3ECE0'):
        draw.text((x, y), text, anchor=anchor, font=face, fill=color)

    def sprite(name, x, y, w, h):
        im = Image.open(assets / f'T_UI_{name}.png').convert('RGBA').resize((w, h), Image.Resampling.LANCZOS)
        sheet.paste(im, (x, y), im)

    label(32, 1450, 'Imported texture checks   /   additional states, not widget captures', header)
    for i, (season, phase, weather) in enumerate((('Spring', 'Dawn', 'Mist'), ('Summer', 'Day', 'Rain'),
                                                  ('Autumn', 'Dusk', 'Clear'), ('Winter', 'Night', 'Snow'))):
        x = 32 + 590*i
        sprite('HudBarFrame', x, 1470, 512, 96)
        sprite('SunMoonDialBg', x+16, 1478, 80, 80)
        needle = Image.open(assets / 'T_UI_SunMoonDialNeedle.png').convert('RGBA').resize((80, 80))
        needle = needle.rotate(-90 * (i+1))
        sheet.paste(needle, (x+16, 1478), needle)
        sprite('Icon_Season_' + season, x+110, 1483, 32, 32)
        sprite('Icon_Weather_' + weather, x+110, 1521, 32, 32)
        label(x+155, 1499, f'Year 1 · {season} · Day 1')
        label(x+155, 1536, f'{phase} · {weather}')
    districts = ('Twin-Ford Wharves & Timber Docks', 'Canal Market & Arch Bridges',
                 'Guild & Maritime Customs Quarter', 'Lantern & Grand Teahouse Street',
                 'Terraced Residential Lanes', 'Harbor Shrine & Signal Tower')
    for i, district in enumerate(districts):
        x, y = 32 + (i % 3) * 788, 1584 + (i // 3) * 103
        sprite('CompassRibbonFrame', x, y, 750, 48)
        sprite('CompassTicks', x + 15, y + 4, 720, 14)
        for j, direction in enumerate(('W', 'NW', 'N', 'NE', 'E')):
            label(x+55+160*j, y+30, direction, body, 'mm', '#E05240' if direction == 'N' else '#F3ECE0')
        sprite('CompassCenterMark', x + 366, y + 40, 18, 18)
        label(x + 375, y + 72, district, header, 'mm')
    for i, state in enumerate(('Idle', 'Hover', 'Pressed', 'Selected', 'Disabled')):
        x = 34 + 225*i
        sprite('State_' + state, x, 1810, 210, 80)
        label(x+105, 1850, state, body, 'mm')
    for i, verb in enumerate(('', '[E] Open Door', '[E] Close Door')):
        x = 1220 + i*380
        sprite('Reticle_Target' if verb else 'Reticle_Idle', x, 1818, 64, 64)
        if verb:
            sprite('InteractPromptFrame', x+82, 1818, 256, 64)
            label(x+210, 1850, verb, body, 'mm')
    for i, (tab, rows) in enumerate((('Graphics', ('Low    /    Medium    /    High    /    Epic    /    Cinematic',
                                                  'Upscaler / Anti-Aliasing', 'Render Scale', 'Upscaler Sharpness')),
                                     ('Camera', ('Mouse Look Sensitivity', 'Invert Look Y-Axis', 'Base Flight Speed')))):
        x = 36 + 1180*i
        sprite('ModalFrame', x, 1914, 1130, 320)
        label(x+76, 1964, tab, header)
        for j, text in enumerate(rows):
            y = 2014 + 50*j
            label(x+76, y, text)
            if i and j == 1:
                sprite('Checkbox_Off', x+940, y-18, 36, 36)
            elif i or j > 1:
                sprite('SliderTrack', x+690, y-16, 300, 32)
                sprite('SliderThumb', x+822, y-20, 40, 40)
            else:
                sprite('DropdownArrow', x+940, y-16, 32, 32)
    out = ROOT / 'Saved/Previews/UI'
    out.mkdir(parents=True, exist_ok=True)
    sheet.save(out / 'v020-ui-textured-state-sheets.png')


def check_swatches(folder):
    """Catch default checkerboards, reflected normals and masked-out lamps before handoff."""
    from PIL import Image, ImageStat

    def probe(tile, x, y):
        with Image.open(folder / (tile + '.png')) as image:
            patch = image.convert('RGB').crop((x-8, y-8, x+8, y+8))
            return ImageStat.Stat(patch).median

    front = probe('lamp-rain-worldnormal', 480, 202)
    if front[1] >= 128:
        raise ValueError(f'North-facing lattice has positive Y normal: {front}')
    inside = probe('sill-rain-roughness', 260, 430)[0]
    outside = probe('sill-rain-roughness', 700, 430)[0]
    if inside <= outside:
        raise ValueError(f'Sill should be rougher inside than outside: {inside} vs {outside}')
    day = probe('sill-dry-lit', 480, 202)
    night = probe('sill-night-lit', 480, 202)
    if night[0] <= day[0] or night[0] <= night[2]:
        raise ValueError(f'Lantern did not brighten amber at night: {day} vs {night}')
    print(f'[SJ] RHI samples: normal={front}, roughness inside/outside={inside}/{outside}, lamp={day} -> {night}')


def stitch(previews):
    from PIL import Image, ImageDraw, ImageFont
    directory = previews / 'Materials'
    if not (directory / 'Shuangjin/complete').is_file():
        raise ValueError('Incomplete RHI run; inspect the editor log')
    check_swatches(directory / 'Shuangjin')
    font = ImageFont.truetype(str(ROOT / 'Staging/UI/Fonts/MurimBody.ttf'), 24)
    sheet = Image.new('RGB', (4*960, 7*578), '#1E1C1A')
    draw = ImageDraw.Draw(sheet)
    for x, key in enumerate(('sill', 'lamp', 'water', 'flames')):
        for y, state in enumerate(('dry-lit', 'rain-lit', 'snow-lit', 'night-lit', 'rain-basecolor',
                                   'rain-worldnormal', 'rain-roughness')):
            image = Image.open(directory / 'Shuangjin' / f'{key}-{state}.png').convert('RGB')
            if image.size != (960, 540):
                raise ValueError(f'Invalid RHI tile: {image.size}')
            sheet.paste(image, (960*x, 578*y+38))
            draw.text((960*x+14, 578*y+3), f'{key}   /   {state}', font=font, fill='#F3ECE0')
    out = ROOT / 'Saved/Previews/Materials'
    out.mkdir(parents=True, exist_ok=True)
    sheet.save(out / 'v020-shuangjin-lookdev-swatches.png')
    if '--materials-only' not in sys.argv:
        ui_sheet(previews / 'UI')


if __name__ == '__main__':
    if not ue:
        if len(sys.argv) < 3 or sys.argv[1] != '--stitch':
            raise SystemExit('Use --stitch <Saved/Previews> outside UE')
        stitch(Path(sys.argv[2]))
    else:
        if '-SJPreviewOnly' not in ue.SystemLibrary.get_command_line():
            build()
        if '-SJBuildOnly' not in ue.SystemLibrary.get_command_line():
            if '-SJMaterialsOnly' not in ue.SystemLibrary.get_command_line():
                export_ui()
            run_preview(render_swatches(), 'SJ')
