"""Shuangjin's cloud layer. A break in the overcast follows the sun and moon over the estuary."""
from __future__ import annotations

import hashlib

import unreal as ue

from ue_util import FALLBACKS, assets, create, load, log, props, save

FIELD = '''
Sheet = float3(0, 0, 0);
float profile = smoothstep(0.0, 0.3, H) * (1.0 - smoothstep(0.45, 1.0, H));
if (profile < 1e-4) return 0.0;
float2 wind = WindDir.xy / max(length(WindDir.xy), 1e-3);
float2 km = P.xy * 1e-5;
float cover = saturate((Cover - 0.15) / 0.85);
float up = smoothstep(-0.22, 0.08, Sun.z);
float body = 0.0;
[branch] if (up > 1e-4) {
    float2 q = float2(dot(km, wind) - WindTime * 0.004, dot(km, float2(-wind.y, wind.x)));
    q += float2(0.5, 0.15) * H;  // Sheared with height, or the edges stand up as vertical curtains.
    float calm = 1.0 - 0.85 * cover;  // A closed rain sheet has no curls, only slow broad masses.
    float2 warp = (Noise.SampleLevel(NoiseSampler, q * 0.017 + 0.31, 0).rg - 0.5) * calm;
    float broad  = Noise.SampleLevel(NoiseSampler, q * float2(0.022, 0.036) + warp * 0.30, 0).r;
    float streak = Noise.SampleLevel(NoiseSampler, q * float2(0.075, 0.105) + warp * 0.55, 0).g;
    float wisp   = Noise.SampleLevel(NoiseSampler, q * float2(0.200, 0.280) + warp * 0.90, 0).b;
    float n = broad * 0.56 + streak * 0.30 + wisp * 0.14;
    float edge = lerp(0.50, 0.10, cover);
    edge += lerp(0.55, 0.15, cover) * abs(H - 0.35);  // Thin toward the top and the base.
    body = smoothstep(edge, edge + lerp(0.34, 0.45, cover), n);
}
float night = 1.0 - smoothstep(-0.38, -0.13, Sun.z);
// Empty-air early-out: when both daytime cloud density and night sheet weight are zero, extinction is 0
// so fold/bank/detail/deck fetches and lighting math are skipped completely.
float baseDensity = body * up + night;
[branch] if (baseDensity <= 1e-5) return 0.0;
// Project the 7 km cloud base onto a disc centred on the port. In a flat XY projection the last
// few degrees above a roof would squeeze many kilometres of cloud into horizontal streaks.
float3 fromPort = normalize(float3(km, 7.0 + 0.7 * H));
// Compress the banks vertically toward the horizon, with a finite scale even at grazing angles.
float2 uv = fromPort.xy / (1.0 + 2.15 * fromPort.z) - wind * WindTime * 0.00014;
float2 fold = Noise.SampleLevel(NoiseSampler, uv * 0.8 + 0.31, 2).rb - 0.5;
float4 bank = Noise.SampleLevel(NoiseSampler, uv * 1.25 + 0.12 * fold + 0.17, 1);
float detail = Noise.SampleLevel(NoiseSampler, uv * 2.7 + 0.19 * fold, 1).b;
float thin = smoothstep(0.29, 0.72, 0.64 * bank.r + 0.21 * bank.a + 0.15 * detail);
float nightBody = lerp(1.0 - 0.96 * smoothstep(0.08, 0.78, thin), 1.0, cover);
float storm = 0.0;
float depthScale = 1.0;
float mass = 0.52 * (1.0 - thin);
[branch] if (Rain > 1e-3 && cover > 0.45 && Sun.z > -0.22) {
    // In rain a slower, broader bank crosses the existing smaller folds. Keep both in port space.
    float2 deckUV = (uv + wind * WindTime * 0.000045) * 0.63 + 0.08 * fold + float2(0.32, 0.68);
    float2 deck = Noise.SampleLevel(NoiseSampler, deckUV, 2).ra;
    float column = smoothstep(0.33, 0.67, dot(deck, float2(0.60, 0.40)));
    mass = 0.52 * (1.0 - thin) + 0.48 * column;
    // Retain the long, hazy grazing path and most of the upper hemisphere's diffuse fill.
    float relief = smoothstep(0.045, 0.26, fromPort.z) * (1.0 - smoothstep(0.32, 0.82, fromPort.z));
    storm = saturate(Rain) * smoothstep(0.45, 0.95, cover) * smoothstep(-0.22, -0.08, Sun.z) * relief;
    depthScale = lerp(1.0, lerp(0.82, 1.22, mass), storm);
}
float extinction = profile * (body * up * lerp(0.0032, 0.011, cover) * depthScale + nightBody * night * 0.004);
// The overcast remains continuous. Thin banks transmit more light and pick out a silver edge.
float level = lerp(0.070, 0.62, smoothstep(-0.14, 0.42, Sun.z));
float facing = dot(fromPort, Sun.xyz);
float opening = smoothstep(0.25, 0.96, facing);
float3 daylight = lerp(float3(0.17, 0.25, 0.33), float3(1.24, 1.40, 1.43), thin * thin);
daylight *= level * cover * cover * (0.71 + opening * (0.65 + thin));
[branch] if (storm > 1e-4) {
    // Less light reaches the underside of deep columns. Forward scattering lifts the thinner ones.
    float forwardLobe = smoothstep(0.44, 0.98, facing);
    float transmitted = 0.90 * exp2(-1.62 * mass) + 0.65 * forwardLobe * (1.0 - 0.85 * mass);
    daylight *= lerp(1.0, transmitted, storm);
}
// The simulation places the moon opposite the sun. Leave the shared night dome visible in the gaps.
float moon = smoothstep(0.1, 0.94, -facing);
// Keep the rim toward the moon. Wide thin patches elsewhere should recede behind lit windows.
float3 silver = float3(0.038, 0.078, 0.15) * (0.26 + thin * (0.45 + 0.66 * moon));
Sheet = extinction * lerp(daylight, silver, night);
return extinction;
'''


def build():
    digest = hashlib.sha256(FIELD.encode()).hexdigest()[:16]
    mat = create(FALLBACKS, "M_CityCloud", ue.Material, ue.MaterialFactoryNew())
    if assets.get_metadata_tag(mat, "SJXSource") == digest:
        return mat
    edit = ue.MaterialEditingLibrary
    # UE 5.8's bulk deletion mutates the array it iterates. Remove the outputs first
    # from a snapshot so an older scattering output cannot survive a rebuild.
    for expression in reversed(list(edit.get_material_expressions(mat))):
        edit.delete_material_expression(mat, expression)
    if edit.get_num_material_expressions(mat):
        raise RuntimeError("could not clear the city cloud material")
    props(mat, material_domain=ue.MaterialDomain.MD_VOLUME, blend_mode=ue.BlendMode.BLEND_ADDITIVE,
          used_with_volumetric_cloud=True)
    world = load("/Game/Core/MPC_MurimWorldState")

    def node(cls, x, y, **fields):
        made = edit.create_material_expression(mat, cls, x, y)
        props(made, **fields)
        return made

    def shared(name, y):
        return node(ue.MaterialExpressionCollectionParameter, -700, y, collection=world, parameter_name=name)

    sources = {
        "P": (node(ue.MaterialExpressionWorldPosition, -700, -300), ""),
        "H": (node(ue.MaterialExpressionCloudSampleAttribute, -700, -200), "NormAltitudeInLayer"),
        "Cover": (shared("CloudCoverage", -100), ""), "WindTime": (shared("WindTime", 0), ""),
        "WindDir": (shared("WindDirection", 100), ""), "Sun": (shared("SunDirection", 200), ""),
        "Rain": (shared("RainIntensity", 300), ""),
        "Noise": (node(ue.MaterialExpressionTextureObjectParameter, -700, 400, parameter_name="CloudNoise",
                       texture=load("/Game/VFX/T_Sky_CloudNoise"),
                       sampler_type=ue.MaterialSamplerType.SAMPLERTYPE_MASKS), ""),
    }
    pins = []
    for name in sources:
        pin = ue.CustomInput()
        props(pin, input_name=name)
        pins.append(pin)
    field = node(ue.MaterialExpressionCustom, -300, 0, description="City cloud field", code=FIELD, inputs=pins,
                 output_type=ue.CustomMaterialOutputType.CMOT_FLOAT1)
    sheet = ue.CustomOutput()
    props(sheet, output_name="Sheet", output_type=ue.CustomMaterialOutputType.CMOT_FLOAT3)
    props(field, additional_outputs=[sheet])
    for name, (source, pin) in sources.items():
        if not edit.connect_material_expressions(source, pin, field, name):
            raise RuntimeError(f"cloud input {name} did not connect")
    albedo = node(ue.MaterialExpressionConstant3Vector, -100, -200, constant=ue.LinearColor(.96, .97, .99, 1))
    advanced = node(ue.MaterialExpressionVolumetricAdvancedMaterialOutput, 0, 300)
    props(advanced, const_phase_g=.5, const_phase_g2=-.3, const_phase_blend=.45, const_multi_scattering_contribution=.8,
          multi_scattering_approximation_octave_count=1, const_multi_scattering_occlusion=.35,
          const_multi_scattering_eccentricity=.5, gray_scale_material=True, ray_march_volume_shadow=True)
    for source, output, target in ((albedo, "", ue.MaterialProperty.MP_BASE_COLOR),
                                   (field, "", ue.MaterialProperty.MP_SUBSURFACE_COLOR),
                                   (field, "Sheet", ue.MaterialProperty.MP_EMISSIVE_COLOR)):
        if not edit.connect_material_property(source, output, target):
            raise RuntimeError(f"cloud output {target} did not connect")
    errors = edit.recompile_material(mat)
    if errors:
        raise RuntimeError(f"city cloud compile errors: {list(errors)}")
    assets.set_metadata_tag(mat, "SJXSource", digest)
    save(mat)
    log("built the city cloud material")
    return mat


def main():
    """Refresh weather in place, including the outlets bound when the city loads."""
    import assemble
    import tables
    data, problems = tables.read()
    if problems:
        raise RuntimeError(f"Cannot refresh weather with {len(problems)} placement faults: {problems[0]}")
    assemble.weather_assets(data["effects"])
