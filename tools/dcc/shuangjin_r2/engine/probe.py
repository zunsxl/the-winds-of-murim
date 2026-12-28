"""Record which renderer settings are really active, and which material nodes Python can reach."""
import json

import unreal as ue

CVARS = ('r.Substrate', 'r.Substrate.ProjectGBufferFormat', 'r.Substrate.ProjectClosuresPerPixel',
         'r.Substrate.BytesPerPixel', 'r.Substrate.Glints', 'r.DynamicGlobalIlluminationMethod',
         'r.ReflectionMethod', 'r.Shadow.Virtual.Enable', 'r.AntiAliasingMethod', 'r.ScreenPercentage',
         'r.Lumen.DiffuseIndirect.Allow', 'r.Lumen.Reflections.Allow', 'r.SSR.Quality', 'r.VolumetricFog', 'r.SSS.Scale',
         'r.AmbientOcclusionLevels', 'r.Lumen.HardwareRayTracing', 'r.Lumen.Reflections.DownsampleFactor',
         'r.Lumen.ScreenProbeGather.DownsampleFactor', 'r.SSS.Quality', 'r.SSS.Burley.Quality', 'r.SSS.HalfRes',
         'r.AnisotropicMaterials', 'r.Tonemapper.Sharpen', 'r.BloomQuality', 'r.GenerateMeshDistanceFields',
         'r.SSS.Burley.NumSamplesOverride', 'r.SkeletalMeshLODBias', 'r.SkinCache.CompileShaders', 'r.MorphTarget.Mode', 'r.ContactShadows', 'r.VirtualTextures')


def values(names=CVARS):
    return {n: round(ue.SystemLibrary.get_console_variable_float_value(n), 4) for n in names}


def run(job):
    nodes = [n for n in dir(ue) if n.startswith('MaterialExpressionSubstrate') or 'Hair' in n and 'Expression' in n]
    data = dict(engine=ue.SystemLibrary.get_engine_version(), cvars=values(), nodes=nodes,
                shading=[n for n in dir(ue.MaterialShadingModel) if n.startswith('MSM')],
                sss=[n for n in dir(ue.MaterialSubSurfaceType) if n.startswith('MSS')]
                if hasattr(ue, 'MaterialSubSurfaceType') else None,
                profile=[n for n in dir(ue) if 'SubsurfaceProfile' in n],
                scalability=[n for n in dir(ue) if 'calability' in n])
    ue.log('SJ2_PROBE ' + json.dumps(data))
