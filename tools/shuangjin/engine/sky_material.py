"""The city's cloud layer: high loose banks in clear weather, a soft closed sheet in rain that is brightest round the
hidden sun, nothing at night. Keep the banks near round: stretched along the wind they fan out like motion blur."""
from __future__ import annotations

import hashlib

import unreal as ue

from ue_util import FALLBACKS, assets, create, load, log, props, save

FIELD = '''
float2 wind = WindDir.xy / max(length(WindDir.xy), 1e-3);
float2 km = P.xy * 1e-5;
float2 q = float2(dot(km, wind) - WindTime * 0.004, dot(km, float2(-wind.y, wind.x)));
q += float2(0.5, 0.15) * H;  // Sheared with height, or the edges stand up as vertical curtains.
float cover = saturate((Cover - 0.15) / 0.85);
float calm = 1.0 - 0.85 * cover;  // A closed rain sheet has no curls, only slow broad masses.
float2 warp = (Noise.SampleLevel(NoiseSampler, q * 0.017 + 0.31, 0).rg - 0.5) * calm;
float broad  = Noise.SampleLevel(NoiseSampler, q * float2(0.022, 0.036) + warp * 0.30, 0).r;
float streak = Noise.SampleLevel(NoiseSampler, q * float2(0.075, 0.105) + warp * 0.55, 0).g;
float wisp   = Noise.SampleLevel(NoiseSampler, q * float2(0.200, 0.280) + warp * 0.90, 0).b;
float n = broad * 0.56 + streak * 0.30 + wisp * 0.14;
float edge = lerp(0.50, 0.10, cover);
Sheet = float3(0, 0, 0);
edge += lerp(0.55, 0.15, cover) * abs(H - 0.35);  // Thin toward the top and the base.
float body = smoothstep(edge, edge + lerp(0.34, 0.45, cover), n);
float profile = smoothstep(0.0, 0.3, H) * (1.0 - smoothstep(0.45, 1.0, H));
float up = smoothstep(-0.22, 0.08, Sun.z);
float extinction = body * profile * up * lerp(0.0032, 0.011, cover);
// Under a closed sheet the sun reaches nothing, so the cloud carries its own overcast light: cool, banded, darker low.
float mass = Noise.SampleLevel(NoiseSampler, q * float2(0.0060, 0.0075) + 0.17, 2).r;
float bands = smoothstep(0.30, 0.70, mass * 0.85 + broad * 0.15);
float level = lerp(0.070, 0.62, smoothstep(-0.14, 0.42, Sun.z));
// Thin cloud is brightest round the hidden sun, most of all when it is low. That leaves a pale opening in one direction.
float facing = smoothstep(-0.2, 1.0, dot(km, Sun.xy) / (max(length(Sun.xy), 1e-3) * (length(km) + 12.0)));
level *= 1.0 + facing * lerp(0.9, 0.3, smoothstep(0.0, 0.4, Sun.z));
Sheet = extinction * cover * cover * level * lerp(0.60, 1.25, bands) * lerp(float3(0.84, 0.93, 1.05), float3(0.95, 1.0, 1.03), bands);
return extinction;
'''


def build():
    digest = hashlib.sha256(FIELD.encode()).hexdigest()[:16]
    mat = create(FALLBACKS, "M_CityCloud", ue.Material, ue.MaterialFactoryNew())
    if assets.get_metadata_tag(mat, "SJXSource") == digest:
        return mat
    edit = ue.MaterialEditingLibrary
    edit.delete_all_material_expressions(mat)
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
        "Noise": (node(ue.MaterialExpressionTextureObjectParameter, -700, 300, parameter_name="CloudNoise",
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
    edit.connect_material_property(albedo, "", ue.MaterialProperty.MP_BASE_COLOR)
    edit.connect_material_property(field, "", ue.MaterialProperty.MP_SUBSURFACE_COLOR)
    edit.connect_material_property(field, "Sheet", ue.MaterialProperty.MP_EMISSIVE_COLOR)
    edit.recompile_material(mat)
    assets.set_metadata_tag(mat, "SJXSource", digest)
    save(mat)
    log("built the city cloud material")
    return mat
