"""Contact under the residents' planted shoes. The importer calls build and verify after lab()."""
import hashlib
from pathlib import Path

PATH = '/Game/Characters/Residents/Surfaces/M_SJ2_Contact'
STAMP = 'SJ2ContactSource'
# These are slots on the small receiver box, independent of the skeletal mesh's slots.
CHANNELS = ('HeelLX', 'HeelLY', 'ToeLX', 'ToeLY', 'RadiusL',
            'HeelRX', 'HeelRY', 'ToeRX', 'ToeRY', 'RadiusR', 'SoleZ', 'ContactGain')
VIEW = dict(FrontWS='WorldPosition', CameraWS='CameraPositionWS', FrontZ='PixelDepth', BehindZ='SceneDepth')

COVERAGE = """
// Follow the perspective ray through the front of the box to the nearest opaque surface.
// Both depths are linear view Z. All positions and radii are in world centimetres.
float3 q = FrontWS + (FrontWS - CameraWS) * ((BehindZ - FrontZ) / max(FrontZ, .01));
float3 n = cross(ddx(q), ddy(q));
float level = smoothstep(.45, .82, abs(n.z) * rsqrt(max(dot(n, n), 1e-12)));

// Drawn boards and tiles can stand up to 1.5 cm above the collision floor.
// A lower receiver softens the edge and loses contact before the bottom of the box.
float gap = SoleZ - q.z;
// At the sole the quad can straddle the silhouette. Both the bottom rim of the
// shoe and the board inside this thin band are in contact, regardless of slope.
level = max(level, 1 - smoothstep(1.45, 2.2, abs(gap)));
float grounded = smoothstep(-2.4, -1.5, gap) * (1 - smoothstep(.35, 3.8, gap));
float lift = max(0, gap);

float2 left = q.xy - float2(HeelLX, HeelLY);
float2 right = q.xy - float2(HeelRX, HeelRY);
float2 a = float2(ToeLX - HeelLX, ToeLY - HeelLY);
float2 b = float2(ToeRX - HeelRX, ToeRY - HeelRY);
float dl = length(left - a * saturate(dot(left, a) / max(dot(a, a), .01))) - RadiusL;
float dr = length(right - b * saturate(dot(right, b) / max(dot(b, b), .01))) - RadiusR;

// A tight core at the measured edge and a weaker penumbra beyond it.
// Take the nearer edge so close heels never double the attenuation.
float edge = min(dl, dr);
float aa = min(.75, .5 * fwidth(edge));
float tight = 1 - smoothstep(-.15 - aa, 2.35 + aa + lift, edge);
float soft = 1 - smoothstep(-.5, 8.1 + lift, edge);
float outer = 1 - smoothstep(0, 13., edge);
return saturate(ContactGain * level * grounded * (.41 * tight + .33 * soft + .08 * outer));
"""


def source_hash():
    return hashlib.sha256(Path(__file__).read_text(encoding='utf-8-sig').encode()).hexdigest()


def build(force=False):
    """One translucent pass. No light, weather parameter, texture or decal buffer is required."""
    import unreal as ue
    from graph import Graph

    lib, stamp = ue.EditorAssetLibrary, source_hash()
    mat = lib.load_asset(PATH) if lib.does_asset_exist(PATH) else None
    if force or mat is None or lib.get_metadata_tag(mat, STAMP) != stamp:
        g = Graph(PATH, blend_mode=ue.BlendMode.BLEND_TRANSLUCENT, shading_model=ue.MaterialShadingModel.MSM_UNLIT,
                  translucency_pass=ue.MaterialTranslucencyPass.MTP_BEFORE_DOF, use_translucency_vertex_fog=False,
                  two_sided=False, disable_depth_test=False)
        pins = {name: g.node_wire(kind) for name, kind in VIEW.items()}
        for index, name in enumerate(CHANNELS):
            pins[name] = g.scalar(name, 0., 'Soles', use_custom_primitive_data=True, primitive_data_index=index)
        weight = g.code('Sole coverage', 1, COVERAGE, **pins)
        # The default unlit transmittance is white. Explicitly absorb the covered fraction.
        shade = g.closure('UnlitBSDF', {
            pin: g.node_wire('Constant3Vector', constant=ue.LinearColor(0., 0., 0., 1.))
            for pin in ('Emissive Color', 'Transmittance Color')})
        g.out(g.closure('Weight', {'A': shade, 'Weight': weight}), 'FRONT_MATERIAL')
        lib.set_metadata_tag(g.mat, STAMP, stamp)
        mat = g.finish()
    if ue.MaterialEditingLibrary.get_statistics(mat).num_pixel_shader_instructions <= 0:
        raise RuntimeError('Resident sole contact did not compile')
    return mat


def verify(need):
    """Read the connected graph from the fresh session, including pin order and primitive data slots."""
    import unreal as ue

    lib, edit = ue.EditorAssetLibrary, ue.MaterialEditingLibrary
    mat = lib.load_asset(PATH) if lib.does_asset_exist(PATH) else None
    if not isinstance(mat, ue.Material):
        need(False, 'Missing resident contact material')
        return {}
    stats, stamp = edit.get_statistics(mat), lib.get_metadata_tag(mat, STAMP)
    need(stats.num_pixel_shader_instructions > 0, 'Resident contact did not compile')
    need(stamp == source_hash(), 'Stale contact material. Rebuild surfaces')
    need(mat.get_editor_property('blend_mode') == ue.BlendMode.BLEND_TRANSLUCENT
         and mat.get_editor_property('translucency_pass') == ue.MaterialTranslucencyPass.MTP_BEFORE_DOF
         and not any(mat.get_editor_property(k) for k in ('two_sided', 'disable_depth_test', 'use_translucency_vertex_fog')),
         'Resident contact must blend once, depth tested, before DOF')

    def inputs(node):
        return [n for n in edit.get_inputs_for_material_expression(mat, node) if n is not None]

    root = edit.get_material_property_input_node(mat, ue.MaterialProperty.MP_FRONT_MATERIAL)
    pair = inputs(root) if isinstance(root, ue.MaterialExpressionSubstrateWeight) else []
    if (len(pair) != 2 or not isinstance(pair[0], ue.MaterialExpressionSubstrateUnlitBSDF)
            or not isinstance(pair[1], ue.MaterialExpressionCustom)):
        need(False, 'Resident contact has lost the weighted unlit surface')
        return {}
    black, field = inputs(pair[0]), pair[1]
    need(len(black) == 2 and all(isinstance(n, ue.MaterialExpressionConstant3Vector)
                                 and not any(getattr(n.get_editor_property('constant'), c) for c in 'rgb') for n in black),
         'Resident contact must emit and transmit zero on the covered fraction')
    need(field.get_editor_property('code').replace('\r\n', '\n') == COVERAGE, 'Stale sole coverage code')
    names = tuple(str(p.get_editor_property('input_name')) for p in field.get_editor_property('inputs'))
    feeds = inputs(field)
    if names != (*VIEW, *CHANNELS) or len(feeds) != len(names):
        need(False, 'Missing or reordered sole coverage inputs')
        return {}
    for (name, kind), node in zip(VIEW.items(), feeds):
        need(isinstance(node, getattr(ue, 'MaterialExpression' + kind)) and not inputs(node),
             f'Wrong resident contact depth or position source for {name}')
    for index, (name, node) in enumerate(zip(CHANNELS, feeds[len(VIEW):])):
        need(isinstance(node, ue.MaterialExpressionScalarParameter)
             and str(node.get_editor_property('parameter_name')) == name and node.get_editor_property('default_value') == 0
             and node.get_editor_property('use_custom_primitive_data') and node.get_editor_property('primitive_data_index') == index,
             f'Resident contact needs {name} on primitive data channel {index}')
    return dict(asset=PATH, instructions=stats.num_pixel_shader_instructions, samplers=stats.num_samplers,
                channels=list(CHANNELS), sourceSha256=stamp)
