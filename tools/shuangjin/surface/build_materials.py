"""Unreal step: build every master and MI_<Slot> under /Game/Shuangjin/Materials. Idempotent.

Texture sampling and collection parameters stay in the graph. The arithmetic of each response sits in one HLSL kernel, so
it can be read in order: surface, age, tide, then weather (soaked, film, pool, snow). Run through surface/run.py.
"""
import os
import sys
from pathlib import Path

import unreal as ue

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from tools.shuangjin.surface import lamps  # noqa: E402
from tools.shuangjin.surface.slots import CORE_SIZE, EXTRA, SLOTS, s as slot_spec  # noqa: E402

MAT, TEX = "/Game/Shuangjin/Materials", "/Game/Shuangjin/Textures"
WORLD = "/Game/Core/MPC_MurimWorldState"
MOTION = "/Game/Core/MPC_SJMotion"
EAL, MEL, MP = ue.EditorAssetLibrary, ue.MaterialEditingLibrary, ue.MaterialProperty
ST, OT = ue.MaterialSamplerType, ue.CustomMaterialOutputType
WIDTH = {1: OT.CMOT_FLOAT1, 2: OT.CMOT_FLOAT2, 3: OT.CMOT_FLOAT3, 4: OT.CMOT_FLOAT4}
NANITE_USAGE = ("MATUSAGE_INSTANCED_STATIC_MESHES", "MATUSAGE_NANITE")


def load(path):
    a = EAL.load_asset(path)
    if a is None:
        raise RuntimeError(f"Missing asset {path}")
    return a


def create(name, cls, factory):
    path = f"{MAT}/{name}"
    if EAL.does_asset_exist(path):
        return load(path)
    a = ue.AssetToolsHelpers.get_asset_tools().create_asset(name, MAT, cls, factory)
    if a is None:
        raise RuntimeError(f"Could not create {path}")
    return a


class Graph:
    def __init__(self, name, usage=NANITE_USAGE, **props):
        self.name = name
        self.m = create(name, ue.Material, ue.MaterialFactoryNew())
        # Water refuses to compile until its output node exists, so the shading model goes on last.
        self.shading = props.pop("shading_model", ue.MaterialShadingModel.MSM_DEFAULT_LIT)
        self.m.set_editor_property("shading_model", ue.MaterialShadingModel.MSM_DEFAULT_LIT)
        for _ in range(12):
            if MEL.get_num_material_expressions(self.m) == 0:
                break
            MEL.delete_all_material_expressions(self.m)
        for k, v in props.items():
            self.m.set_editor_property(k, v)
        for u in usage:
            (MEL.set_base_material_usage if hasattr(MEL, "set_base_material_usage") else MEL.set_material_usage)(self.m, getattr(ue.MaterialUsage, u))
        self.y = 0
        self.cache = {}

    def node(self, cls, **props):
        self.y += 60
        n = MEL.create_material_expression(self.m, getattr(ue, "MaterialExpression" + cls), -1400 + (self.y % 900), self.y)
        for k, v in props.items():
            n.set_editor_property(k, v)
        return n

    def wire(self, src, dst, pin=""):
        n, out = src if isinstance(src, tuple) else (src, "")
        if not MEL.connect_material_expressions(n, out, dst, pin) and not (  # some nodes leave their colour pin unnamed
                out == "RGB" and MEL.connect_material_expressions(n, "", dst, pin)):
            raise RuntimeError(f"{self.name}: cannot wire {n.get_name()}.{out} -> {dst.get_name()}.{pin} of "
                               f"{[str(x) for x in MEL.get_material_expression_input_names(dst)]}")

    def out(self, src, prop):
        n, out = src if isinstance(src, tuple) else (src, "")
        if not MEL.connect_material_property(n, out, getattr(MP, "MP_" + prop)):
            raise RuntimeError(f"{self.name}: cannot wire {n.get_name()}.{out} -> {prop}")

    def scalar(self, name, value):
        if "s" + name not in self.cache:
            self.cache["s" + name] = self.node("ScalarParameter", parameter_name=name, default_value=float(value))
        return self.cache["s" + name]

    def colour(self, name, rgb):
        n = self.node("VectorParameter", parameter_name=name, default_value=ue.LinearColor(*rgb, 1))
        return n, "RGB"

    def mpc(self, name, collection=WORLD):
        if name not in self.cache:
            self.cache[name] = self.node("CollectionParameter", collection=load(collection), parameter_name=name)
        return self.cache[name]

    def dry(self):
        """Contract row `dry`: custom primitive data 3 on the instanced component."""
        if "dry" not in self.cache:
            self.cache["dry"] = self.node("ScalarParameter", parameter_name="ShelteredInterior", default_value=0.0,
                                          use_custom_primitive_data=True, primitive_data_index=3)
        return self.cache["dry"]

    def vacant(self):
        """Custom primitive data 1: 1 when nobody is home after dark, written per building by the assembly."""
        return self.node("ScalarParameter", parameter_name="Vacant", default_value=0.0, use_custom_primitive_data=True, primitive_data_index=1)

    def tex(self, name, asset, uv, sampler, param=True, mip=None, obj=False):
        if obj:
            n = self.node("TextureObjectParameter" if param else "TextureObject", texture=load(f"{TEX}/{asset}"),
                          sampler_type=getattr(ST, "SAMPLERTYPE_" + sampler))
            if param:
                n.set_editor_property("parameter_name", name)
            return n
        n = self.node("TextureSampleParameter2D" if param else "TextureSample", texture=load(f"{TEX}/{asset}"),
                      sampler_type=getattr(ST, "SAMPLERTYPE_" + sampler), sampler_source=ue.SamplerSourceMode.SSM_WRAP_WORLD_GROUP_SETTINGS)
        if param:
            n.set_editor_property("parameter_name", name)
        if mip is not None:
            n.set_editor_property("mip_value_mode", ue.TextureMipValueMode.TMVM_MIP_LEVEL)
            n.set_editor_property("const_mip_value", mip)
        self.wire(uv, n, "UVs")
        return n

    def rgba(self, n):
        a = self.node("AppendVector")
        self.wire((n, "RGB"), a, "A")
        self.wire((n, "A"), a, "B")
        return a

    def code(self, label, width, inputs, code, outputs=None):
        n = self.node("Custom", description=label, output_type=WIDTH[width], code=code)
        pins = []
        for key in inputs:
            p = ue.CustomInput()
            p.set_editor_property("input_name", key)
            pins.append(p)
        n.set_editor_property("inputs", pins)
        extra = []
        for key, w in (outputs or {}).items():
            o = ue.CustomOutput()
            o.set_editor_property("output_name", key)
            o.set_editor_property("output_type", WIDTH[w])
            extra.append(o)
        if extra:
            n.set_editor_property("additional_outputs", extra)
        for key, src in inputs.items():
            self.wire(src, n, key)
        return n

    def origin(self):
        """World position of the instanced component, which the assembly places at the building."""
        n = self.node("TransformPosition", transform_source_type=ue.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_LOCAL,
                      transform_type=ue.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_WORLD)
        self.wire(self.node("Constant3Vector", constant=ue.LinearColor(0, 0, 0, 0)), n)
        return n


    def world(self, moving=True):
        """Absolute world position. moving=False leaves the wind out, for anything that itself computes the wind."""
        key = "P" if moving else "P0"
        if key not in self.cache:
            self.cache[key] = self.node("WorldPosition") if moving else self.node(
                "WorldPosition", world_position_shader_offset=ue.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS)
        return self.cache[key]

    def glow(self, src, hold=.90, day=None):
        """Emission that follows the eye part of the way, so a lamp is dim at dusk and never burns out at night."""
        n = self.node("EyeAdaptationInverse")
        value, alpha = [str(x) for x in MEL.get_material_expression_input_names(n)]
        self.wire(src, n, value)
        self.wire(self.node("Constant", r=hold), n, alpha)
        if day is not None:
            n = self.code("Lamp and daylight", 3, {"A": n, "B": day}, "return A + B;")
        self.out(n, "EMISSIVE_COLOR")

    def finish(self):
        self.m.set_editor_property("shading_model", self.shading)
        MEL.layout_material_expressions(self.m)
        MEL.recompile_material(self.m)
        st = MEL.get_statistics(self.m)
        ps, vs, sm = st.num_pixel_shader_instructions, st.num_vertex_shader_instructions, st.num_samplers
        ue.log(f"[SJS] {self.name}: PS {ps} VS {vs} samplers {sm} texture samples {st.num_pixel_texture_samples}")
        if ps <= 0:
            raise RuntimeError(f"{self.name}: no compiled shader. See the log for the HLSL error")
        if not EAL.save_loaded_asset(self.m, only_if_is_dirty=False):
            raise RuntimeError(f"Could not save {self.name}")
        return self.m


# -- shared kernels ---------------------------------------------------------------------------------------------
# Wind. The same function moves bark, leaves, cloth and rope, so equal weights stay attached. Periods divide 120 s.
WIND = """
float T = Phase*6.2831853;
float2 d = normalize(WindDir.xy + 1e-4);
float reach = Wind*.75 + Gust.x*.55;
float travel = dot(P.xy, d)*.0011;
float lean = .5 + .5*sin(T*(27./120.) - travel*6.28);
float beat = .34*sin(T*(74./120.) - travel*17. + P.z*.004) + .16*sin(T*(161./120.) - travel*39.);
float amp = Weight*Weight*Sway*reach*(1. - saturate(Shelter));
float3 o = float3(d*(lean*.8 + beat), -.18*lean*Weight)*amp;
o.xy += float2(-d.y, d.x)*amp*.22*sin(T*(53./120.) + P.z*.006 + travel*21.);
"""

PRELUDE = """
float3 Ng = normalize(VN);
float up = saturate(Ng.z), wall = 1. - abs(Ng.z);
float dist = distance(P, Cam);
// Rain falls straight down on the baked map of the highest surface (surface/shelter.py). Paint decides outside its square.
// A wall asks for the air a step in front of it, not for its own column.
float2 airAt = P.xy + Ng.xy*38.;
#if SJ_GROUND
airAt += (M2.rg - .5)*20.*up;                                        // drips and wind carry the edge of a dry strip about on the ground
#endif
float2 roofUV = airAt/60000. + .5;
float mapped = step(max(abs(roofUV.x - .5), abs(roofUV.y - .5)), .498);
const float2 step_[5] = {float2(0., 0.), float2(34., 13.), float2(-13., 34.), float2(-34., -13.), float2(13., -34.)};
float shelter = Dry > .99 ? 1. : saturate(max(VC.a, Dry));
float uneven = 0.;
[branch] if (Dry <= .99 && mapped >= .5) {
#if SJ_GROUND
    // 5-tap cardinal gather only on near ground pixels that can hold puddles (down to bevel up > .12) or flat wet/snow ground.
    [branch] if (dist > 4000. || !((Puddle > .001 && PuddleGain > .001 && up > .12) || ((Wet > .001 || Snow > .001) && up > .7))) {
        float2 at_ = roofUV, part_ = frac(at_*4096. - .498);
        float4 over_ = Roof.GatherRed(RoofSampler, at_) - P.z;
        float4 bare_ = 1. - smoothstep(Cover, Cover*2.75, over_);
        float open_ = lerp(lerp(bare_.w, bare_.z, part_.x), lerp(bare_.x, bare_.y, part_.x), part_.y);
        float4 off_ = abs(over_)*step(over_, Cover);
        uneven = max(uneven, max(max(off_.x, off_.y), max(off_.z, off_.w)));
        shelter = 1. - open_;
    } else {
        float open_ = 0.;
        [unroll] for (int i_ = 0; i_ < 5; ++i_) {
            // Each of the four texels answers for itself and the answers are blended. A blended height jumps from ground to roof within
            // a finger's breadth, and five such jumps drew five straight overlapping bands along every eave.
            float2 at_ = roofUV + step_[i_]/60000., part_ = frac(at_*4096. - .498);
            float4 over_ = Roof.GatherRed(RoofSampler, at_) - P.z;
            float4 bare_ = 1. - smoothstep(Cover, Cover*2.75, over_);          // Cover: how far a thing may lie below the top and still be it
            open_ += lerp(lerp(bare_.w, bare_.z, part_.x), lerp(bare_.x, bare_.y, part_.x), part_.y);
            float4 off_ = abs(over_)*step(over_, Cover);                           // a roof overhead says nothing about the ground
            uneven = max(uneven, max(max(off_.x, off_.y), max(off_.z, off_.w)));
        }
        shelter = 1. - open_*.2;
    }
#else
    // Walls, roofs, timber, cloth, bark and props never pool water, so 1 GatherRed suffices even in rain/snow (-16 R16F texels/px).
    float2 at_ = roofUV, part_ = frac(at_*4096. - .498);
    float4 over_ = Roof.GatherRed(RoofSampler, at_) - P.z;
    float4 bare_ = 1. - smoothstep(Cover, Cover*2.75, over_);
    float open_ = lerp(lerp(bare_.w, bare_.z, part_.x), lerp(bare_.x, bare_.y, part_.x), part_.y);
    shelter = 1. - open_;
#endif
}
// The drip line wanders over a hand's breadth. Speckle belongs to a wall, on a floor it would tear the edge into bright flakes.
float expo = smoothstep(.12, .88, 1. - shelter + (M2.a - .5)*.26 + (M2.b - .5)*lerp(.30, .05, saturate(up*1.6)));
// Ground that is level for a step all round. A rail, a tread's nose, a coping or a kerb has something lower or higher beside it.
float levelGround = 1. - smoothstep(5., 9., uneven)*mapped;
"""

UV_WALL = """
float3 n = abs(VN);
float2 side = n.x > n.y ? float2(P.y, -P.z) : float2(P.x, -P.z);
return n.z > .62 ? P.xy : side;
"""

SURFACE = PRELUDE + """
float2 deDx = ddx(DeUV), deDy = ddy(DeUV);
float3 De = float3(.5, .5, .5);
[branch] if (dist < 520.) {
    De = DeTex.SampleGrad(GetMaterialSharedSampler(DeTexSampler, View.MaterialTextureBilinearWrapedSampler), DeUV, deDx, deDy).rgb;
}
float3 alb = D.rgb*AlbedoTint;
float H = D.a, ao = ORM.r, rough = ORM.g + RoughAdd;
float metal = ORM.b*Metal;
float3 nt = float3(N.xy*Relief, N.z);                               // under a lamp that grazes a board, full relief is gold wire on black

#if SJ_CORE
float2 cDx = ddx(CUV), cDy = ddy(CUV);
// Each building has its own history. About one in six is neglected and shows its core where it is dirty and worn.
// The rest keep whole, quiet lime with soft stains. Origin is the building's own, Hood drifts over 25 m for long walls.
float2 own = frac(sin(float2(dot(floor(Origin.xy*.02), float2(12.99, 78.23)), dot(floor(Origin.xy*.02), float2(39.35, 11.14))))*4375.85);
float neglect = smoothstep(.71, .78, own.x*.55 + Hood*.45);
float room = smoothstep(.90, .99, shelter);                          // indoors a wall gets soot and hands, never a bare core
alb *= 1. + (own.y - .5)*.20;
alb *= lerp(float3(1.015, 1., .97), float3(.985, 1., 1.025), own.x);
// Limewash fallen away: the flake field holds an equal share of area per unit, so the threshold is the area lost.
// Whole walls stay whole. Loss starts where paint, damp or a leaking edge says so.
float worst = VC.g*smoothstep(.22, .60, VC.r + .5*VC.b);             // worn and dirty together: a foot, a corner, a leak
float lose = saturate(lerp(.55*smoothstep(.55, 1., VC.g)*smoothstep(.3, .6, VC.r), CoreBase*VC.r*1.2 + worst*.55, neglect)*(1. - room));
float gone = 0.;
H = .55 + .45*H;
[branch] if (lose > 0.004) {
    float thr = lose*1.04;
    gone = saturate((thr - ORM.b)/.012)*step(.004, thr);
    float near = saturate(1. - abs(thr - ORM.b)/.030)*step(.004, thr);
    [branch] if (gone > 0.0001) {
        float4 CD = CDTex.SampleGrad(GetMaterialSharedSampler(CDTexSampler, View.MaterialTextureBilinearWrapedSampler), CUV, cDx, cDy);
        float3 CN = UnpackNormalMap(CNTex.SampleGrad(GetMaterialSharedSampler(CNTexSampler, View.MaterialTextureBilinearWrapedSampler), CUV, cDx, cDy)).xyz;
        float3 CORM = CORMTex.SampleGrad(GetMaterialSharedSampler(CORMTexSampler, View.MaterialTextureBilinearWrapedSampler), CUV, cDx, cDy).rgb;
        alb = lerp(alb*(1. - .10*near), CD.rgb*(1. - .34*near), gone);
        nt = lerp(nt, CN, gone);
        rough = lerp(rough, CORM.g, gone);
        ao = lerp(ao, CORM.r*(1. - .45*near), gone);
        H = lerp(H, .5*CD.a, gone);
    } else {
        alb *= 1. - .10*near;
    }
}
float wear = VC.g*(1. - gone)*.4;
#else
float wear = VC.g;
#endif

// Drift between areas: value, temperature and polish, so no two walls repeat.
#if SJ_GROUND
// Drift a metre wide runs straight across the joints of a floor laid from separate slabs. There the slab carries the tone,
// and traffic (vertex G) wears a lane whose drift is walked away. Around .15 is an ordinary slab, .3 and over a walked lane.
float laidStone = saturate(Slab*1.2);
float trod = smoothstep(.20, .52, VC.g + (M2.g - .5)*.14)*laidStone;
alb *= 1. + Macro*(M1.r + .6*lerp(M2.g, .5, .75*laidStone) - .8)*1.25*(1. - .5*trod);
#else
alb *= 1. + Macro*(M1.r + .6*M2.g - .8)*1.25;
#endif
#if SJ_CORE
// Broad soft damp memory instead of holes: a tone or two over metres, darker low down and under the eaves.
float memory = smoothstep(.35, .95, M1.a*.6 + M1.g*.4)*(.5 + .9*VC.r);
alb = lerp(alb, alb*float3(.70, .68, .62), saturate(memory)*lerp(.40, .60, neglect));
#endif
#if SJ_GROUND
// Each slab has its own tone, from the dirt that infra/stone.py paints evenly over the whole of it. The normal must not decide:
// it is rounded toward every arris, so it put the same light corner and dark corner on every slab in the city.
float laid = clamp((.16 - VC.r)*7., -1., 1.)*smoothstep(.985, .998, up)*Slab;
alb *= (1. + .24*laid)*lerp(float3(1., 1., 1.), float3(1. + .03*laid, 1., 1. - .035*laid), 1.);
#endif
alb *= lerp(float3(1. + Hue, 1., 1. - Hue), float3(1. - Hue, 1., 1. + Hue), M1.g);
rough += (M2.g - .5)*.10;

// Wear: high points first, then the whole face.
float rub = saturate(wear*1.7 - (1. - H)*.8);
alb = lerp(alb, alb*WearTint, rub);
rough = lerp(rough, rough + WearRough, saturate(wear*1.2));
nt.xy *= 1. - .45*wear;
#if SJ_JOINERY
// A rounded edge worn through the dark surface exposes the lighter fibres.
// Keep the broad face, dirty ends and burnished floorboards in their old finish.
float bare = FreshGrain*smoothstep(.90, .99, wear)*(1. - smoothstep(.012, .090, VC.r));
bare *= 1. - smoothstep(.965, .999, abs(Ng.z));
float3 grain = (alb*1.35 + float3(.14, .092, .044))*(.82 + .30*H);
alb = lerp(alb, min(grain, float3(.52, .42, .33)), bare);
#endif

// Grime: a soft film with faint runs in it on walls, silt in hollows on floors. Paint decides how much.
#if SJ_CORE
float old = lerp(.7, 1.5, neglect);
#else
float old = 1.;
#endif
float g = saturate(VC.r*1.05 + Streak*old*wall*(.35 + .9*M1.g)*(1. - .8*shelter));
float thread = smoothstep(.42, .95, S.g);
#if SJ_CORE
// joinery.skin fades red down from real eaves, beams and sills. Landmark sheets paint the sill vertices.
// Keep splash at the foot separate. The repeating tile supplies fine grain, never the start of a plaster run.
float upright = smoothstep(.70, .95, wall);
float head = smoothstep(.35, .65, VC.r)*smoothstep(25., 65., P.z - Origin.z);
head *= upright*(1. - room)*(1. - saturate(Dry));
// infra.kit.city_row places world-space screens at zero. Their red already includes damp above a raised
// stone base and authored drips (infra.walls.plaster). Keep that broad grime, skip extra fine threads.
head *= step(1., dot(Origin, Origin));                               // within 1 cm of the world origin
float run = head*(.10 + .80*thread);
// Preserve average rain uptake on plain lime. S.g is equalised, so the mean of its smoothstep is .315.
thread = lerp(thread, .315, upright*(1. - head));
#else
float run = smoothstep(1. - g, 1.75 - g, S.r);                       // wide on purpose: a run fades in, it has no cut edge
#endif
float sit = smoothstep(1.15 - g*1.1, 1.75 - g*1.1, M2.g*.6 + (1. - H)*.75);
float foot = smoothstep(.75 - g, 1.85 - g, S.b*.25 + M2.b*.25 + M2.g*.50);
float mark = lerp(foot*.6, max(run*.62, foot*.45), Runs);
#if SJ_CORE
mark *= .55;                                                         // lime stays the quiet plane that a figure reads against
#endif
#if SJ_GROUND
sit *= 1. - .60*laidStone*(1. - smoothstep(.45, .75, VC.r));         // clouds of dirt belong in a gutter, not on every slab
#endif
#if SJ_FIBRE
sit *= .25;                                                           // dust sinks evenly between strands, it does not lie in clouds
#elif SJ_FIBRE_PARAM
sit *= lerp(1., .25, Fibre);
#endif
float dirt = saturate(g*.42 + lerp(sit*.7, mark, saturate(wall*1.6 - .3)));
#if SJ_GROUND
dirt *= 1. - .55*trod;                                               // feet keep a lane clean
#endif
alb = lerp(alb, alb*GrimeTint, dirt);
rough = lerp(rough, max(rough, .82), dirt*.6*(1. - metal));
#if SJ_CORE
// Repeated wetting carries salts to the edge of a drying patch. At a house, use the
// worn lime near its own floor. Raised courtyard walls already mark the damp foot in B.
// Fine threads enter only from a painted ledge. Keep intact panels and repairs quiet.
float lowCoat = (1. - smoothstep(14., 84., P.z - Origin.z))*step(1., dot(Origin, Origin));
float wick = max(1.85*VC.b, lowCoat*smoothstep(.07, .33, VC.g));
wick = saturate(max(wick, .82*run));
float coat = upright*(1. - gone)*(1. - room)*(1. - saturate(Dry))*smoothstep(.09, .30, wick);
float stain = wick + .25*(M2.g - .5) + .24*(M2.b - .5) + .15*(ORM.b - .5);
float wash = coat*smoothstep(.39, .79, stain);
float chalk = coat*saturate(1. - abs(stain - .43)*6.)*smoothstep(.25, .8, M2.r + .34*(S.b - .5));
chalk *= 1. - .75*Wet*expo;                                         // darkens and dissolves in a shower
alb *= lerp(float3(1., 1., 1.), float3(.73, .72, .65), wash);
alb = lerp(alb, float3(.54, .52, .46), .30*chalk);
rough = lerp(rough, .94, .44*chalk);
#endif
#if SJ_GROUND
// Silt washes off the lane and stays in joints and pits. Vertex R rises toward every joint and in every gutter.
float silt = laidStone*(1. - .85*trod)*smoothstep(.24, .62, VC.r + (M2.b - .5)*.22 + (.5 - H)*.26);
alb = lerp(alb, float3(.098, .083, .062)*(.8 + .4*De.b), silt*.55);
rough = lerp(rough, .90, silt*.7);
// Repeated footfall exposes the high grains of dirty stone. Leave the riser and mossy joints dark.
float scour = TreadScour*smoothstep(.33, .62, wear)*smoothstep(.74, .96, up);
scour *= smoothstep(.48, .64, VC.r)*(1. - smoothstep(.14, .26, VC.b));
alb *= 1. + scour*lerp(.68, 1., H);
// Scuffs lie in the free blue channel of the packed map, and only show underfoot.
float scuff = ORM.b*laidStone*trod;
alb = lerp(alb, alb*1.5 + .012, scuff*.40);
rough += scuff*.10;
#endif

// Moss: hollows and joints first.
float mo = saturate(VC.b + MossBase*expo*smoothstep(.45, .95, M1.b*.55 + M2.r*.45)*2.)*MossGain;
float bedAt = M2.b*.42 + (1. - H)*.50 + saturate(1. - ao)*.35;        // where a spore would find water
#if SJ_GROUND
// On dressed stone the sole scours high grains bare while small colonies
// survive in pits. Scuffing has little reach in the low, shaded pores.
float treadFace = laidStone*smoothstep(.78, .98, up);
float pore = saturate((.64 - H)*.94 + (1. - ao)*1.9);
float tuftGrain = (M2.r - .5)*.085 + (De.b - .5)*saturate(1. - dist/500.)*.38;
float scrub = smoothstep(.12, .56, VC.g)*(1. - .62*pore);
bedAt += treadFace*(tuftGrain + .11*pore - .008 - .20*scrub);
#endif
float mk = smoothstep(1.02 - mo*1.08, 1.24 - mo*1.08, bedAt)*step(.02, mo);
#if SJ_GROUND
mk *= 1. - treadFace*scrub*.38;
#endif
float3 mcol = lerp(float3(.017, .022, .010), float3(.052, .057, .024), saturate(M2.b*.8 + H*.3));
alb = lerp(alb, mcol*(.7 + .5*M2.g), mk*.92);
rough = lerp(rough, .95, mk);
metal *= 1. - mk;
nt = lerp(nt, normalize(float3((De.rg*2. - 1.)*1.6 + nt.xy*.4, 1.)), mk*.8);

// Fine tooth near the camera.
float close = saturate(1. - dist/520.);
nt.xy += (De.rg*2. - 1.)*Detail*close*(1. - mk);
rough += (De.b - .5)*.10*Detail*close;

// The river: algae below, a wet band, then a pale salt and silt line. Water level is world Z 0.
float under = 0., damp = 0.;
[branch] if (Tide > 0.001 && Dry < 0.99 && P.z < 260.) {
    float zt = P.z + (M2.g - .5)*30. + (M1.r - .5)*22. - 9.*S.g;
    float tideOn = Tide*(1. - Dry);
    under = (1. - smoothstep(30., 58., zt))*tideOn;
    damp = (1. - smoothstep(62., 118., zt))*tideOn;
    float line_ = exp(-pow((zt - 112.)/13., 2.))*tideOn;
    alb = lerp(alb, lerp(float3(.018, .021, .012), float3(.052, .056, .028), saturate(H*.7 + M2.b*.5)), under*.84);
    alb *= 1. - .42*damp*(1. - under);
    alb = lerp(alb, float3(.36, .335, .28), line_*.34*smoothstep(.35, .8, M2.b*.5 + H*.6));
    rough = lerp(rough, lerp(.42, .62, H), damp*.8);
    metal *= 1. - under;
}

#if SJ_GROUND
float2 rDx = ddx(RUV), rDy = ddy(RUV);
float4 R = float4(0., .5, .5, 0.);
[branch] if (Rain > 0.001 && dist < 2600.) {
    R = RTex.SampleGrad(GetMaterialSharedSampler(RTexSampler, View.MaterialTextureBilinearWrapedSampler), RUV, rDx, rDy);
}
float4 V = float4(.5, .5, .5, .5);
[branch] if (dist > 25000.) {
    V = VTex.SampleLevel(GetMaterialSharedSampler(VTexSampler, View.MaterialTextureBilinearWrapedSampler), VUV, 5.);
}
#endif

// ---- weather ----
float hit = expo*lerp(.50 + .28*thread + .22*M1.g, 1., saturate(up*1.9))*(1. - smoothstep(.15, .55, -Ng.z));
float wet = saturate(Wet*hit);
float soak = 0., film = 0., spec = Spec;
#if SJ_GROUND
[branch] if (Wet > 0.001 || Rain > 0.001 || Puddle > 0.001 || damp > 0.001) {
#else
[branch] if (Wet > 0.001 || damp > 0.001) {
#endif
// 1. soaked: water in the pores darkens and warms the colour, with little shine.
soak = wet*lerp(Porous, 1., mk);                                      // moss is a sponge, a dry tuft in a wet floor glares under a lamp
float3 deep = alb*alb/(max(dot(alb, float3(.3, .55, .15)), .02) + .001);
#if SJ_GROUND
// Open ground receives up to twice the light of ground under a roof. The stone has to lose more than that before it reads as wet.
soak = lerp(soak, wet, saturate(Slab*1.2));                          // laid stone in the open is soaked through
// Moss between loose stones dries from the top and stays a dull green. As dark as soaked stone it looked like scraps of black leaf.
alb = lerp(alb, lerp(alb, deep, .35*(1. - mk))*lerp(.32, .52, mk*(1. - laidStone)), soak);
#else
alb = lerp(alb, lerp(alb, deep, .35)*.46, soak*.86);
#endif
#if SJ_GROUND || SJ_FIBRE
// Water that has gone in leaves the face as rough as it was. Filled pores reflect less than dry stone or thread, never more.
// Any extra gloss here mirrors the whole overcast sky at a walking angle, and gives back all the darkening.
rough = lerp(rough, rough*.95, soak);
spec = lerp(Spec, min(Spec, .02), soak);
#elif SJ_FIBRE_PARAM
float flat_ = smoothstep(.55, .92, up)*saturate(Porous*1.5)*(1. - Metal);
rough = lerp(rough, rough*lerp(lerp(.80, .95, flat_), .95, Fibre), soak);
spec = lerp(Spec, min(Spec, .02), lerp(wet*flat_, soak, Fibre));
alb *= 1. - .34*wet*flat_*(1. - Fibre);
#else
// A level board or tile is seen at the same walking angle as a floor. Walls and posts keep their sheen.
float flat_ = smoothstep(.55, .92, up)*saturate(Porous*1.5)*(1. - Metal);
rough = lerp(rough, rough*lerp(.80, .95, flat_), soak);
spec = lerp(Spec, min(Spec, .02), wet*flat_);
alb *= 1. - .34*wet*flat_;                                           // open boards take the same light as open stone
#endif
// 2. film: a thin skin on what cannot soak, broken by height and by the runs.
float glaze = 0.;
film = saturate(wet*1.5 - .42)*(1. - .62*Porous)*smoothstep(1.25, .05, H*.70 + (M2.g - .5)*.25);
#if SJ_GROUND
// At a walking angle even half a skin returns more sky than dry stone returns light, so a filmed lane would look dry. Drawn as
// thin threads it was a white hairline web. Only earth, gravel and mud keep a broad faint shine. Laid stone shines in its pools.
film = saturate(wet*1.4 - .35)*smoothstep(.80, .97, up)*smoothstep(.45, .80, M1.g*.5 + M2.g*.5)*.25*Film*(1. - laidStone)*(1. - mk);
#elif SJ_FIBRE
film = 0.;                                                           // cloth, straw and rope take water in, no skin lies on them
#else
film = saturate(film + saturate(wet*1.3 - .3)*.55*(1. - .5*Porous)*saturate(up*1.4)*smoothstep(-.35, 1.2, M1.g*.35 + (1. - H)*.6));
film *= 1. - .96*flat_*smoothstep(.02, .22, H + (M2.g - .5)*.20);     // it drains into the grain and the joints of a board
// A thin sheet of runoff catches the sky as it rolls over curved tile. Exclude the flat crest,
// the vertical face and the dry returns under the eaves. roofs._strip adds .16 wear at each
// lower edge. Use that gradient to keep the highlight narrow on the pans and let it break at moss.
float crown = smoothstep(.28, .58, up)*(1. - smoothstep(.84, .985, up));
glaze = Runoff*crown*smoothstep(.15, .245, VC.g)*(1. - mk)*smoothstep(.35, .88, wet);
// Across a courtyard a whole course is a few pixels deep and every wet lip lands on the same rows. The pitch then
// breaks into pale blocks that read as snow. Keep the bright edge for the eaves overhead and let the far roof settle.
glaze *= lerp(1., .20, smoothstep(1400., 3200., dist));
film = max(film, glaze*(.83 + .17*M2.g));
film *= smoothstep(.45, .90, expo);                                    // a few blown drops under an eave make no skin
#if SJ_FIBRE_PARAM
film *= 1. - Fibre;
#endif
#endif
film = max(film, damp*.35);
rough = lerp(rough, .20 + .05*M2.g, film*.86);
rough = lerp(rough, min(rough, .15 + .085*M2.g), glaze*film);
alb *= 1. - .22*film;
nt.xy *= 1. - .45*film;
#if SJ_GROUND
spec = lerp(spec, .30, film);
#else
spec = lerp(spec, .42, film);
#endif
#if SJ_GROUND
// 3. pooled: only level, open ground, lowest places first. Joints fill, then dishes, never the whole street.
float catchment = smoothstep(.975, .997, up)*smoothstep(.5, .95, expo);
float level = catchment*PuddleGain;
// The ground sinks in broad shallow basins that take no notice of joints. A slab's own level only nudges the edge.
// Dirt and level affect basin depth. Neither can create a pool under a roof or on a vertical face.
float basin = M1.a*.66 + M2.a*.22 + H*.05;
// A shallower hollow interrupts the broad pool. Keep the same world-space height
// on the laid flags and the grit between them. Raise the bed a little to compensate
// for the dished path below. Leave cut drains at their own depth.
float plain = 1. - smoothstep(0., .34, DrainDepth);
basin += (.034 + .110*(M2.g - .5) + .012*(M2.b - .5))*plain;
// Only a cut drain should collect a ribbon of water. Grime on the edge of every slab and the gravel beneath
// it also paint R above .42, even at the top of a crown. Let those take water from the basin alone.
float gutter = smoothstep(.42, .58, VC.r)*DrainDepth;
// A dished walking line collects the first skin. Raised veins interrupt its
// shallow margin. On an arris the grit, bevel and stone must share a waterline.
float flag = plain*laidStone*smoothstep(.988, .999, up)*(1. - smoothstep(.62, .80, VC.r));
float dish = smoothstep(.18, .58, VC.g);
// Every slab sits a little higher or lower than the next and rises toward its arris. infra/stone.py paints one red over a whole
// slab and more along its edge, so the same channel gives both. On a street that red runs from .16 to .55. The tone above ends at .30,
// where nearly every slab had the same level and one sheet of water lay over them all. A cut drain keeps its own depth.
float seat = clamp((.34 - VC.r)*1.5, -.24, .16)*laidStone*lerp(1. - smoothstep(.36, .50, VC.r), 1., plain);
// Keep the lean on the grain small. Any stronger, it tears the margin of a pool into pale flakes like spilled flour.
float nudge = .02*laid*(1. - plain) + seat + flag*(.058*dish + .050*(.5 - H));
float deepness = Puddle*.50*level + gutter + nudge - basin - .06;
deepness = min(deepness, Puddle*1.5 - .06);                          // no rain, no pools, whatever the lean
float pool = catchment*smoothstep(.0, .13, deepness)*(1. - mk*.2);
float rim = smoothstep(-.20, .03, deepness)*level*saturate(Puddle*4.);
rough = lerp(rough, rough*.70, rim*(1. - pool));
alb *= 1. - .22*rim*(1. - pool);
// The bevel between two flooded slabs is under water too. Left dry it draws a bright dotted line round every slab in a pool.
// Only on level ground: a stair rail and the nose of a tread have the same tilt, and no water stands on them.
float sunk = Puddle*.50*PuddleGain*smoothstep(.5, .95, expo) + gutter + seat - basin - .06;
float drowned = smoothstep(.0, .11, min(sunk, Puddle*1.5 - .06))*smoothstep(.5, .95, expo)*smoothstep(.12, .34, up)
              *(1. - smoothstep(.990, .999, up))*saturate(Slab*1.2)*levelGround;
pool = max(pool, drowned*(1. - mk*.2));
// The map of drops repeats every metre. The basin's own slow noise staggers them and picks which fall, or every
// flagstone shows the same marks at the same moment.
float stagger = 2.4*M1.r;
float spell = .5 + .5*sin((M1.g*1.6 + M1.a*2.2 + Phase*(13./120.))*6.2831853);
float t1 = frac(Phase*1.25 + R.a + stagger), t2 = frac(Phase*1.25 + R.a + .53 + stagger);
float2 dir = R.gb*2. - 1.;
float f1 = saturate(.25 + .75*Rain - t1)*R.r*sin(clamp((t1 - 1. + R.r)*9., 0., 3.)*3.14159);
float f2 = saturate(.15 + .60*Rain - t2)*R.r*sin(clamp((t2 - 1. + R.r)*9., 0., 3.)*3.14159);
f1 *= 1.25*smoothstep(.35, .75, spell);
f2 *= 1.25*smoothstep(.35, .75, 1. - spell);
float2 ring = dir*(f1 + f2)*Rain*saturate(1.3 - dist/2600.)*(1. - smoothstep(2000., 2600., dist));
float2 shiver = (De.rg*2. - 1.)*.10*Wind*(1. - smoothstep(240., 520., dist));
// A puddle a few millimetres deep lies still between drops. Do not add a running wave here: seen from
// standing height its crests line up as evenly spaced bars across the paving.
alb = lerp(alb, alb*.52, pool);
// The shallow edge turns smooth before it turns to mirror. Half smooth and half mirror it is too rough for the scene's own
// reflection and shows the open sky instead, a white rim round every pool.
rough = lerp(rough, .045 + .05*Rain, smoothstep(0., .45, pool));
// Reflect the same sky across a basin. Both gravity and the expanding rings live in world space, even
// where adjacent stones tilt or their UV islands run in opposite directions.
float3 waterN = normalize(mul((MaterialFloat3x3)Parameters.TangentToWorld, float3(ring*.85 + shiver, 1.)));
nt = lerp(nt, waterN, pool);
nt.xy += ring*.18*film*(1. - pool);
// The water in a joint lies below the crowns, between two upright sides that hide the sky. It stays dark and draws the edge of
// each slab through the pool. infra/streets.py paints the grit under the paving with red .55 and over.
float slot = max(laidStone*levelGround*(1. - smoothstep(.975, .992, up)), plain*(1. - laidStone)*smoothstep(.46, .55, VC.r));
spec = lerp(spec, lerp(.255, .035, slot), smoothstep(.40, 1., pool));
alb *= 1. - .35*slot*wet;
ao = lerp(ao, 1., pool*.8*(1. - slot));
#endif
}

// 4. snow lies where something holds it: whole on level ground, in bands down a roof's pans and crowns, as a line on every
// stone or brick edge that looks up. Relief in world space decides, and only broad soft noise varies the depth.
float white = 0.;
[branch] if (Snow > 0.001 || Frost > 0.001) {
    float ledge = mul(nt, (MaterialFloat3x3)Parameters.TangentToWorld).z;
    float held = lerp(ledge, Ng.z, .55) + .14*VC.b + .05*(1. - H);
    float drift = (M1.a - .5)*.22 + (M2.a - .5)*.16;
    float under_ = smoothstep(.10, .85, 1. - shelter + (M2.a - .5)*.25);     // a soft drip edge, not a torn one
    float start = lerp(1.10, .52, Snow);
    float sn = smoothstep(start - .16, start + .26, held + drift)*saturate(Snow*3.)*under_;
    sn = lerp(sn, under_, smoothstep(.93, .985, Ng.z)*smoothstep(.45, .95, Snow));
    // A dusting clings to upward edges on a wall, thinner than its own colour.
    float dust = smoothstep(.16, .62, ledge)*(1. - smoothstep(.35, .70, Ng.z))*Snow*under_*.42;
    // Feet and carts press the worn line into thin grey slush. It fades out over a stride, with no hard flakes.
    float slush = smoothstep(.22, .75, VC.g + (M1.g - .5)*.25)*(1. - .35*M2.r);
    white = max(sn*(1. - .62*slush*(.75 + .25*H)), dust);
    float rime = Frost*under_*(1. - white)*smoothstep(.25, 1.1, H*.8 + M2.g*.3)*(.30 + .4*up);
    alb = lerp(alb, alb*1.35 + float3(.050, .056, .066), rime*.8);           // frost greys a surface, it does not repaint it
    rough = lerp(rough, .62, rime*.6);
    alb = lerp(alb, float3(.72, .755, .81)*(.84 + .14*M2.g + .10*De.b), white);
    rough = lerp(rough, .72 - .10*De.b, white);
    metal *= 1. - white;
    spec = lerp(spec, .4, white);
    nt = lerp(nt, normalize(float3(nt.xy*.30 + (De.rg*2. - 1.)*.45*close, 1.)), white);
    ao = lerp(ao, 1., white*.7);
}

#if SJ_GROUND
// Far country: one tile covers tens of metres there, so give way to a quiet canopy or field tone.
float far_ = smoothstep(25000., 70000., dist);
float clump = V.r*.55 + V.b*.45;
// Above the wooded foothills, one face can span tens of metres. Blend the existing moss and cliff
// tones along the continuous slope and rock grain. A slot boundary is not a break in the rock.
float highland = smoothstep(26000., 52000., P.z);
// The top-down canopy map stretches into stripes on steep and high faces. Keep
// the full woodland variation on the foothills and let the rock carry its form.
clump = lerp(clump, .5, max(.80*highland, .95*(1. - smoothstep(.45, .75, up))));
float outcrop = smoothstep(.30, .91, 1. - up + .48*(clump - .5) + .35*(.65 - VC.b));
outcrop = lerp(outcrop, .68, .16*highland*(1. - smoothstep(.14, .63, up)));
float3 ridgeTone = lerp(float3(.026, .037, .020), float3(.100, .104, .098), outcrop);
float3 land = lerp(Vista, ridgeTone, highland)*lerp(.55, 1.45, smoothstep(.15, .85, clump))*(1. - .45*VC.r)*(1. + .35*VC.g);
land = lerp(land, land*float3(.78, 1.08, .70), VC.b*.6);
land = lerp(land, float3(.60, .64, .70), Snow*smoothstep(.45, .9, Ng.z)*(.45 + .4*clump));
alb = lerp(alb, land, far_);
rough = lerp(rough, .93, far_);
nt = lerp(nt, float3(0., 0., 1.), far_);                              // relief from a small tile combs a hillside into waves
ao = lerp(ao, 1., far_);
spec = lerp(spec, .25, far_);
#endif
#if SJ_SEASON
float leafTint = Season;
#if SJ_GROUND
leafTint = lerp(leafTint, .12*(1. - outcrop), highland*far_);
#endif
alb *= lerp(float3(1., 1., 1.), Tint.rgb/max(dot(Tint.rgb, float3(.3, .5, .2)), .01)*.94, leafTint*(1. - white));
#endif

ORough = clamp(rough, .04, .97);
ONormal = normalize(nt);
OAO = saturate(pow(max(ao, .02), AOPower));
OMetal = saturate(metal);
OSpec = spec;
OWet = saturate(max(wet, damp));
return saturate(alb);
"""


SOIL = """
// Earth is what the paint leaves over. The tallest grain wins at an edge, so stones lie on earth and blades close over both.
float g = saturate(VC.g), b = saturate(VC.b), e = saturate(1. - g - b);
float2 dEx = ddx(UVE), dEy = ddy(UVE);
float2 dGx = ddx(UVG), dGy = ddy(UVG);
float2 dTx = ddx(UVT), dTy = ddy(UVT);
float4 DE = float4(0., 0., 0., 0.), DG = float4(0., 0., 0., 0.), DT = float4(0., 0., 0., 0.);
[branch] if (e > 0.015) {
    DE = DETex.SampleGrad(GetMaterialSharedSampler(DETexSampler, View.MaterialTextureBilinearWrapedSampler), UVE, dEx, dEy);
}
[branch] if (g > 0.015) {
    DG = DGTex.SampleGrad(GetMaterialSharedSampler(DGTexSampler, View.MaterialTextureBilinearWrapedSampler), UVG, dGx, dGy);
}
[branch] if (b > 0.015) {
    DT = DTTex.SampleGrad(GetMaterialSharedSampler(DTTexSampler, View.MaterialTextureBilinearWrapedSampler), UVT, dTx, dTy);
}
float rag = (M2.b - .5)*.34;
float3 s = float3(e + .30*DE.a, g + .42*DG.a + rag, b + .36*DT.a - rag);
s = lerp(float3(-9., -9., -9.), s, step(.015, float3(e, g, b)));
float3 w = max(s - max(s.x, max(s.y, s.z)) + .16, 0.);
w /= w.x + w.y + w.z;
float3 NE = float3(0., 0., 1.), NG = float3(0., 0., 1.), NT = float3(0., 0., 1.);
float3 ME = float3(1., .8, 0.), MG = float3(1., .8, 0.), MT = float3(1., .8, 0.);
[branch] if (w.x > 0.001) {
    NE = UnpackNormalMap(NETex.SampleGrad(GetMaterialSharedSampler(NETexSampler, View.MaterialTextureBilinearWrapedSampler), UVE, dEx, dEy)).xyz;
    ME = METex.SampleGrad(GetMaterialSharedSampler(METexSampler, View.MaterialTextureBilinearWrapedSampler), UVE, dEx, dEy).rgb;
}
[branch] if (w.y > 0.001) {
    NG = UnpackNormalMap(NGTex.SampleGrad(GetMaterialSharedSampler(NGTexSampler, View.MaterialTextureBilinearWrapedSampler), UVG, dGx, dGy)).xyz;
    MG = MGTex.SampleGrad(GetMaterialSharedSampler(MGTexSampler, View.MaterialTextureBilinearWrapedSampler), UVG, dGx, dGy).rgb;
}
[branch] if (w.z > 0.001) {
    NT = UnpackNormalMap(NTTex.SampleGrad(GetMaterialSharedSampler(NTTexSampler, View.MaterialTextureBilinearWrapedSampler), UVT, dTx, dTy)).xyz;
    MT = MTTex.SampleGrad(GetMaterialSharedSampler(MTTexSampler, View.MaterialTextureBilinearWrapedSampler), UVT, dTx, dTy).rgb;
}
OD = DE*w.x + DG*w.y + DT*w.z;
OORM = ME*w.x + MG*w.y + MT*w.z;
OVista = VE*w.x + VG*w.y + VT*w.z;
OResp = RE*w.x + RG*w.y + RT*w.z;
OTurf = w.z;
OFilm = dot(w, float3(FE, FG, FT));
return normalize(NE*w.x + NG*w.y + NT*w.z);
"""


def soil(g, uv0, ins):
    """Replace the single texture set by earth, gravel and turf mixed from vertex G and B. Terrain only."""
    mix = {"VC": ins["VC"], "M2": ins["M2"]}
    for key, slot in (("E", "Earth"), ("G", "Gravel"), ("T", "Turf")):
        row = SLOTS[slot]
        uv = g.code(f"{slot} tile", 2, {"UV": uv0}, f"return UV/float2({row['size'][0]}, {row['size'][1]});")
        mix["UV" + key] = uv
        mix["D" + key + "Tex"] = g.tex("", f"T_{slot}_D", None, "COLOR", False, obj=True)
        mix["N" + key + "Tex"] = g.tex("", f"T_{slot}_N", None, "NORMAL", False, obj=True)
        mix["M" + key + "Tex"] = g.tex("", f"T_{slot}_ORM", None, "MASKS", False, obj=True)
        p = row["p"]
        v = p["vista"]
        mix["V" + key] = g.code(f"{slot} far", 3, {"A": uv}, f"return float3({v[0]}, {v[1]}, {v[2]});")
        mix["R" + key] = g.code(f"{slot} response", 4, {"A": uv}, f"return float4({p['Porous']}, {p['PuddleGain']}, {p.get('Season', 0)}, {p['Spec']});")
        mix["F" + key] = g.code(f"{slot} film", 1, {"A": uv}, f"return {p['Film']};")
    k = g.code("Soil mix", 3, mix, SOIL, dict(OD=4, OORM=3, OVista=3, OResp=4, OTurf=1, OFilm=1))
    ins.update(D=(k, "OD"), N=k, ORM=(k, "OORM"), Vista=(k, "OVista"),
               VC=g.code("Soil paint", 4, {"C": ins["VC"]}, "return float4(C.r, 0., 0., C.a);"))
    for i, name in enumerate(("Porous", "PuddleGain", "Season", "Spec")):
        ins[name] = g.code(name + " of soil", 1, {"R": (k, "OResp")}, f"return R.{'xyzw'[i]};")
    ins["Film"] = (k, "OFilm")
    ins["Detail"] = g.code("Tooth of soil", 1, {"T": (k, "OTurf")}, "return .35*(1. - T);")


# The spill lamp of a lantern hangs in the open beside it, and light falls off with the square of the distance: a blind, a cap or
# a tassel a hand's breadth away would outshine the paper that is meant to light it. T_SJ_Lamps tells where the lamp is, and such
# a thing takes no more light than it would get LampReach away.
LAMPLIT = """
#if !defined(LUMEN_CARD_CAPTURE)
[branch] if (Reach > 0. && Urban > .001) {
    const float cell = LAMP_SPAN/LAMP_PX;
    int2 at = clamp(int2((P.xy/LAMP_SPAN + .5)*LAMP_PX), 0, LAMP_PX - 1);
    float4 q = round(Lamps.Load(int3(at, 0))*255.);
    float3 lamp = float3((at + .5)*cell - LAMP_SPAN*.5 + (q.xy - 128.)*LAMP_STEP, (q.z*256. + q.w)*LAMP_RISE + LAMP_FLOOR);
    float gap = saturate(distance(P, lamp)/Reach);
    float shade = dot(C, float3(.35, .5, .15));
    // A blind can hang 4 cm from the lamp. Below .0018 a colour has too few steps left in the 8-bit buffer, and rounding each
    // channel by itself turns it red or green. Stop there, let all wood share one brown near that level, and dither the steps.
    float hold = lerp(1., max(gap*gap, min(.0018/max(shade, .02), 1.)), smoothstep(.0, .30, Urban));
    C *= hold;
    float faint = (1. - smoothstep(.002, .006, shade*hold))*saturate((1. - hold)*4.);
    float grain = InterleavedGradientNoise(Parameters.SvPosition.xy, View.StateFrameIndexMod8) - .5;
    C = max(lerp(C, shade*hold*float3(1.18, .96, .70), faint) + grain*faint*.0003, 0.);
    OSpec = Spec*hold;
    return C;
}
#endif
OSpec = Spec;
return C;
"""


def lamplit(g, k):
    """The colour and the sheen of a kernel, held back beside a street lantern where the slot sets LampReach (cm)."""
    code = LAMPLIT
    for name, value in lamps.SHADER.items():
        code = code.replace(name, f"{value}")
    return g.code("Beside a lantern", 3, {"C": k, "Spec": (k, "OSpec"), "P": g.world(), "Reach": g.scalar("LampReach", 0),
                                          "Urban": g.mpc("UrbanLightWeight"), "Lamps": g.tex("", "T_SJ_Lamps", None, "LINEAR_COLOR", False, obj=True)},
                  code, dict(OSpec=1))


def surface(g, ground=False, core=False, sway=None, season=False, sheet=False, blend=False, joinery=False):
    """The shared opaque response. Returns the colour node and the kernel node with its extra outputs."""
    uv0, size = g.node("TextureCoordinate"), g.node("VectorParameter", parameter_name="TileMetres", default_value=ue.LinearColor(1, 1, 0, 0))
    uv = g.code("UV in tiles", 2, {"UV": uv0, "Size": (size, "RGB")}, "return UV/Size.xy;")
    P, VN = g.world(), g.node("VertexNormalWS")
    if sheet:                                                     # a sheet has two faces, and the lit one may be the back
        VN = g.code("Lit face", 3, {"N": VN, "Side": g.node("TwoSidedSign")}, "return N*Side;")
    flat = g.code("Wall projection", 2, {"P": P, "VN": VN}, UV_WALL)

    # Both macro maps supply the water level. A bevel that can be submerged must take its level
    # from the paving on either side. The side projection samples a different basin on every joint.
    basin_uv = flat
    if ground:
        slab = g.scalar("Slab", 0)
        basin_uv = g.code("Basin projection", 2, {"P": P, "VN": VN, "WallUV": flat, "Slab": slab},
                          "return Slab > 0. && normalize(VN).z > .12 ? P.xy : WallUV;")

    def scaled(cm, rot=False):
        return g.code("World tile", 2, {"Q": basin_uv}, f"return {'float2(Q.x*.7986 - Q.y*.6018, Q.x*.6018 + Q.y*.7986)' if rot else 'Q'}/{cm};")

    d = g.tex("Albedo", "T_Stone_Paver_D", uv, "COLOR")
    detail_uv = g.code("Detail tile", 2, {"UV": uv0}, "return UV/.35;")
    macro = "T_SJ_Macro"
    ins = {
        "D": g.rgba(d), "N": (g.tex("Normal", "T_Stone_Paver_N", uv, "NORMAL"), "RGB"), "ORM": (g.tex("Packed", "T_Stone_Paver_ORM", uv, "MASKS"), "RGB"),
        "M1": g.rgba(g.tex("", macro, scaled("1370."), "LINEAR_COLOR", False)), "M2": g.rgba(g.tex("", macro, scaled("293.", True), "LINEAR_COLOR", False)),
        "S": (g.tex("", "T_SJ_Streaks", g.code("Run tile", 2, {"Q": flat}, "return Q/float2(200., 400.);"), "MASKS", False), "RGB"),
        "DeTex": g.tex("", "T_SJ_Detail", None, "MASKS", False, obj=True), "DeUV": detail_uv,
        "VC": g.rgba(g.node("VertexColor")), "P": P, "VN": VN, "Cam": g.node("CameraPositionWS"), "Dry": g.dry(),
        "Wet": g.mpc("Wetness"), "Rain": g.mpc("RainIntensity"), "Snow": g.mpc("SnowCover"), "Frost": g.mpc("FrostLevel"),
        "AlbedoTint": g.colour("AlbedoTint", (1, 1, 1)),
        "WearTint": g.colour("WearTint", (1.2, 1.2, 1.2)), "GrimeTint": g.colour("GrimeTint", (.3, .27, .22)),
        **{k: g.scalar(k, v) for k, v in dict(Runs=1, Macro=.13, Hue=.035, Porous=.6, Streak=.18, Tide=1, MossGain=1, MossBase=0, WearRough=-.1, Spec=.5,
                                              Detail=.55, Metal=0, RoughAdd=0, AOPower=1, Cover=22, Relief=1).items()},
    }
    ins["Roof"] = g.node("TextureObject", texture=load(f"{TEX}/T_SJ_Shelter"), sampler_type=ST.SAMPLERTYPE_LINEAR_COLOR)
    if core:
        cuv = g.code("Core tile", 2, {"UV": uv0}, f"return UV/float2({CORE_SIZE[0]}, {CORE_SIZE[1]});")
        ins.update(CDTex=g.tex("CoreAlbedo", "T_Plaster_Core_D", None, "COLOR", obj=True),
                   CNTex=g.tex("CoreNormal", "T_Plaster_Core_N", None, "NORMAL", obj=True),
                   CORMTex=g.tex("CorePacked", "T_Plaster_Core_ORM", None, "MASKS", obj=True),
                   CUV=cuv, CoreBase=g.scalar("CoreBase", .05), Origin=g.origin(),
                   Hood=(g.tex("", macro, g.code("Quarter tile", 2, {"P": P}, "return (P.xy + P.z*float2(.4, .7))/5200. + float2(.31, .77);"), "LINEAR_COLOR", False), "R"))
    if ground:
        ruv = g.code("Rain tile", 2, {"P": P}, "return P.xy/100.;")
        # Seen from above. A lean of .69 matched the pitch of the high rock and drew its noise out into falling streaks.
        vuv = g.code("Vista tile", 2, {"P": P}, "return P.xy/23000.;")
        ins.update(RTex=g.tex("", "T_SJ_Rain", None, "LINEAR_COLOR", False, obj=True), RUV=ruv,
                   VTex=g.tex("", macro, None, "LINEAR_COLOR", False, mip=5, obj=True), VUV=vuv,  # patches of 7 m and more
                   Puddle=g.mpc("PuddleFill"), Phase=g.mpc("PhaseSec", MOTION), Wind=g.mpc("WindStrength"),
                   Vista=g.colour("Vista", (.1, .1, .09)), Slab=slab, Film=g.scalar("Film", 1),
                   PuddleGain=g.scalar("PuddleGain", 1), DrainDepth=g.scalar("DrainDepth", .34),
                   TreadScour=g.scalar("TreadScour", 0))
    if not ground and sway != "b":
        ins["Runoff"] = g.scalar("Runoff", 0)
    if sway == "rb":
        ins["Fibre"] = g.scalar("Fibre", 0)
    if season:
        ins.update(Tint=(g.mpc("SeasonalFoliageTint")), Season=g.scalar("Season", 0))
    if blend:
        soil(g, uv0, ins)
    if sway == "rb":                                              # bark uses R for wind, rope/straw use B
        ins["VC"] = g.code("Age without the wind channel", 4, {"C": ins["VC"], "UseB": g.scalar("WindChannelB", 0)},
                           "return float4(C.r*UseB, C.g, C.b*(1. - UseB), C.a);")
    elif sway:                                                    # these vertices use R (bark) or B (cloth) for the wind
        ins["VC"] = g.code("Age without the wind channel", 4, {"C": ins["VC"]},
                           "return float4(0., C.gba);" if sway == "r" else "return float4(C.rg, 0., C.a);")
    if joinery:
        ins["FreshGrain"] = g.scalar("FreshGrain", 0)
    code = (f"#define SJ_JOINERY {int(joinery)}\n#define SJ_CORE {int(core)}\n#define SJ_GROUND {int(ground)}\n#define SJ_SEASON {int(season)}\n"
            f"#define SJ_FIBRE {int(sway == 'b')}\n#define SJ_FIBRE_PARAM {int(sway == 'rb')}\n") + SURFACE
    k = g.code("Surface, age and weather", 3, ins, code, dict(ORough=1, ONormal=3, OAO=1, OMetal=1, OSpec=1, OWet=1))
    base = k if ground or core else lamplit(g, k)
    for src, prop in ((base, "BASE_COLOR"), ((k, "ORough"), "ROUGHNESS"), ((k, "ONormal"), "NORMAL"), ((k, "OAO"), "AMBIENT_OCCLUSION"),
                      ((k, "OMetal"), "METALLIC"), ((base, "OSpec"), "SPECULAR")):
        g.out(src, prop)
    if sway:
        wind(g, sway)
    return base, k


def wind(g, channel, leaf_uv=None):
    vc = g.node("VertexColor")
    if channel == "rb":
        weight = g.code("Wind weight channel", 1, {"R": (vc, "R"), "B": (vc, "B"), "UseB": g.scalar("WindChannelB", 0)},
                        "return lerp(R, B, UseB);")
    else:
        weight = (vc, channel.upper())
    ins = {"P": g.world(False), "Weight": weight, "Shelter": g.code("Still air", 1, {"A": (vc, "A"), "Dry": g.dry()}, "return max(A, Dry);"),
           "Sway": g.scalar("SwayCm", 12), "Wind": g.mpc("WindStrength"), "WindDir": g.mpc("WindDirection"), "Gust": g.mpc("Gust012", MOTION),
           "Phase": g.mpc("PhaseSec", MOTION)}
    code = WIND
    if leaf_uv is not None:
        ins.update(Flutter=g.scalar("Flutter", 1), Id=(vc, "G"), VN=g.node("VertexNormalWS"),
                   UV=leaf_uv, PinRoot=g.scalar("PinRoot", 0), Supple=g.scalar("Supple", 0))
        # A blade answers the lightest air and is already laid over in a strong one. Wood needs the strong one.
        code = code.replace("float travel", "reach = pow(reach, 1. - .5*Supple);\nfloat travel", 1)
        code += """
// Upright sprigs occupy one atlas row. A twig may sway, but leaf flutter
// starts above the join. Long grass and linked willow strands span rows.
float freeTip = lerp(1., smoothstep(.045, .90, 1. - frac(UV.y*4.)), PinRoot);
float q = T*(372./120.) + Id*44. + dot(P, float3(.041, .037, .053));
o += VN*Flutter*freeTip*Weight*reach*(1. - saturate(Shelter))*(.9*sin(q) + .5*sin(q*(632./372.) + 1.3));
"""
    k = g.code("Wind", 3, ins, code + "return o;")
    g.out(k, "WORLD_POSITION_OFFSET")


# -- masters ----------------------------------------------------------------------------------------------------
def m_surface():
    g = Graph("M_SJ_Surface")
    surface(g, joinery=True)
    return g.finish()


def m_plaster():
    g = Graph("M_SJ_Plaster")
    surface(g, core=True)
    return g.finish()


def m_ground():
    g = Graph("M_SJ_Ground")
    surface(g, ground=True, season=True)
    return g.finish()


def m_blend():
    g = Graph("M_SJ_Blend")
    surface(g, ground=True, season=True, blend=True)
    return g.finish()


def m_bark():
    g = Graph("M_SJ_Bark", max_world_position_offset_displacement=30.0)
    surface(g, sway="rb")
    return g.finish()


def m_cloth():
    g = Graph("M_SJ_Cloth", two_sided=True, shading_model=ue.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE,
              max_world_position_offset_displacement=25.0)
    base, k = surface(g, sway="b", sheet=True)
    through = g.code("Light through the weave", 3, {"C": base, "W": (k, "OWet"), "Through": g.scalar("Through", .3)}, "return C*Through*(1. - .35*W);")
    g.out(through, "SUBSURFACE_COLOR")
    return g.finish()


LEAF = """
float expo = 1. - saturate(max(VC.a, Dry));
float age = VC.g;
float3 c = D.rgb*1.25*(1. + .30*(M.r - .5) + .16*(age - .5));
float3 season = Tint.rgb/max(dot(Tint.rgb, float3(.30, .52, .18)), .01);
c *= lerp(float3(1., 1., 1.), season*lerp(.96, 1.12, M.g), saturate(Season*(.55 + .75*age)));
c *= lerp(1., .42, VC.b)*lerp(float3(1., 1., 1.), float3(.86, .98, 1.06), VC.b);
float wet = 0.;
ORough = clamp(ORM.g + .05, .25, .95);
[branch] if (Wet > 0.001) {
    wet = Wet*expo;
    c *= 1. - .24*wet;
    ORough = lerp(ORough, lerp(.66, .50, saturate(Gloss*2.6)), wet*.75);
}
float away = saturate(distance(P, Cam)/3500.);                      // far leaves are smaller than a pixel, their glints only sparkle
ORough = lerp(ORough, max(ORough, .80), away);
OSpec = Gloss*lerp(1., .55, wet)*lerp(1., .22, away);                                   // drops bead and roll off, they do not coat a leaf like glass
// Moonlight is faint and colourless to the eye. Full transmission under it makes a tree glow.
// Colour lasts through dusk: the eye loses it when the sun is some ten degrees down, not when it sets.
float day = smoothstep(-.30, -.13, SunDir.z);
c = lerp(dot(c, float3(.25, .60, .15)).xxx*float3(.86, .98, 1.10), c, lerp(.42, 1., day));
float3 dPx = ddx(P), dPy = ddy(P);
float white = 0.;
[branch] if (Snow > 0.001 || Frost > 0.001) {
    float lie = smoothstep(.30, .80, VN.z)*Snow*expo;
    // Every blade of a tuft carries an upward normal, so by that alone it would be white from root to tip. Ask the card itself:
    // snow lies along the part that has bent over and catches on the tips, and the standing stems keep their colour.
    float3 card = cross(dPx, dPy);
    float flat_ = abs(card.z)/max(length(card), 1e-6);
    float tip = 1. - saturate(VC.b*2.6);
    lie *= lerp(1., smoothstep(.17, .77, .62*flat_ + .52*tip*tip + (M.r - .5)*.18 + (ORM.r - .5)*.16), Stand);
    white = smoothstep(.15, .75, lie + (M.g - .5)*.35*Snow);      // whole sprays carry it, not specks
    c = lerp(c, float3(.72, .76, .82), white*.88);
    ORough = lerp(ORough, .75, white);
    c = lerp(c, float3(.50, .54, .58), Frost*expo*.18*(1. - white)*M.b);
}
OAO = ORM.r*lerp(1., .38, VC.b);
// Light through a leaf is greener than light off it, but only a little: strong red and green with weak blue reads as lime.
float3 inner = lerp(dot(c, float3(.25, .60, .15)).xxx, c, .82);
OThrough = saturate(inner*float3(1.12, 1.28, .98)*ORM.b*Through*(1. - .8*white)*lerp(1., .55, VC.b)*lerp(.22, 1., day));
// Bare trees: whole sprigs drop together, oldest first.
// Column and age only: a willow strand spans three rows, and must fall as one.
float order = frac(floor(UV.x*4.)*.618 + age*5.3)*.55 + (1. - age)*.45;
OAlpha = D.a - step(order, Bare*Fall*1.04 - .001)*2.;
// Groundcover cull fade: dissolve smoothly across StartCullDistance..EndCullDistance using spatial dither.
// Instances without StartCullDistance receive Fade = 1.0 and remain bit-identical.
[branch] if (Fade < .999) {
    float dither = InterleavedGradientNoise(Parameters.SvPosition.xy, 0.);
    OAlpha = min(OAlpha, Fade - dither + .379);
}
// The mesh gives both faces of a leaf an upward normal on purpose. The engine turns it round on a back face, which would then
// be lit from below. Turning it first cancels that.
ONormal = float3(N.xy*(1. - .5*white), N.z)*Side;
return saturate(c);
"""


def m_leaf():
    g = Graph("M_SJ_Leaf", two_sided=True, shading_model=ue.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE, blend_mode=ue.BlendMode.BLEND_MASKED,
              opacity_mask_clip_value=.38, max_world_position_offset_displacement=50.0)
    uv, P = g.node("TextureCoordinate"), g.world()
    mac = g.tex("", "T_SJ_Macro", g.code("World tile", 2, {"P": P}, "return P.xy/900. + P.z*float2(.0007, .0011);"), "LINEAR_COLOR", False)
    ins = {"D": g.rgba(g.tex("Albedo", "T_Leaf_Broad_D", uv, "COLOR")), "N": (g.tex("Normal", "T_Leaf_Broad_N", uv, "NORMAL"), "RGB"),
           "ORM": (g.tex("Packed", "T_Leaf_Broad_ORM", uv, "MASKS"), "RGB"), "M": (mac, "RGB"), "UV": uv, "VC": g.rgba(g.node("VertexColor")),
           "VN": g.node("VertexNormalWS"), "Dry": g.dry(), "Wet": g.mpc("Wetness"), "Snow": g.mpc("SnowCover"), "Frost": g.mpc("FrostLevel"),
           "Tint": g.mpc("SeasonalFoliageTint"), "Bare": g.mpc("DeciduousBareness"), "Season": g.scalar("Season", .5), "Fall": g.scalar("Fall", 0),
           "Through": g.scalar("Through", 1), "Gloss": g.scalar("Gloss", .35), "Stand": g.scalar("Stand", 0), "SunDir": g.mpc("SunDirection"),
           "P": P, "Cam": g.node("CameraPositionWS"), "Side": g.node("TwoSidedSign"), "Fade": g.node("PerInstanceFadeAmount")}
    k = g.code("Leaf", 3, ins, LEAF, dict(OSpec=1, ORough=1, OAO=1, OThrough=3, OAlpha=1, ONormal=3))
    for src, prop in ((k, "BASE_COLOR"), ((k, "ORough"), "ROUGHNESS"), ((k, "OAO"), "AMBIENT_OCCLUSION"), ((k, "OThrough"), "SUBSURFACE_COLOR"),
                      ((k, "OAlpha"), "OPACITY_MASK"), ((k, "ONormal"), "NORMAL")):
        g.out(src, prop)
    g.out((k, "OSpec"), "SPECULAR")
    wind(g, "r", leaf_uv=uv)
    return g.finish()


FAR_LEAF = """
// Opaque horizon canopy for 300-1350 m SM_FarTree_* meshes: zero OpacityMask and zero WPO so Nanite uses its
// fast fixed-function rasterizer across all 24,102 horizon trees (26M tris) while matching M_SJ_Leaf tone and seasons.
float age = VC.g;
float3 c = D.rgb*1.25*(1. + .30*(M.r - .5) + .16*(age - .5));
float3 season = Tint.rgb/max(dot(Tint.rgb, float3(.30, .52, .18)), .01);
c *= lerp(float3(1., 1., 1.), season*lerp(.96, 1.12, M.g), saturate(Season*(.55 + .75*age)));
c *= lerp(1., .42, VC.b)*lerp(float3(1., 1., 1.), float3(.86, .98, 1.06), VC.b);
// Blend transparent card margins smoothly into deep inner-crown shade over the ragged Moss core.
c *= lerp(.52, 1., smoothstep(.12, .52, D.a));
float wet = 0.;
ORough = max(clamp(ORM.g + .05, .25, .95), .80);
[branch] if (Wet > 0.001) {
    wet = Wet;
    c *= 1. - .24*wet;
}
OSpec = Gloss*lerp(1., .55, wet)*.22;
float day = smoothstep(-.30, -.13, SunDir.z);
c = lerp(dot(c, float3(.25, .60, .15)).xxx*float3(.86, .98, 1.10), c, lerp(.42, 1., day));
float white = 0.;
[branch] if (Snow > 0.001 || Frost > 0.001) {
    float lie = smoothstep(.30, .80, VN.z)*Snow;
    white = smoothstep(.15, .75, lie + (M.g - .5)*.35*Snow);
    c = lerp(c, float3(.72, .76, .82), white*.88);
    ORough = lerp(ORough, .75, white);
    c = lerp(c, float3(.50, .54, .58), Frost*.18*(1. - white)*M.b);
}
OAO = ORM.r*lerp(1., .38, VC.b);
ONormal = float3(N.xy*(1. - .5*white), N.z)*Side;
return saturate(c);
"""


def m_far_leaf():
    g = Graph("M_SJ_FarLeaf", two_sided=True, blend_mode=ue.BlendMode.BLEND_OPAQUE)
    uv, P = g.node("TextureCoordinate"), g.world()
    mac = g.tex("", "T_SJ_Macro", g.code("World tile", 2, {"P": P}, "return P.xy/900. + P.z*float2(.0007, .0011);"), "LINEAR_COLOR", False)
    ins = {"D": g.rgba(g.tex("Albedo", "T_Leaf_Broad_D", uv, "COLOR")), "N": (g.tex("Normal", "T_Leaf_Broad_N", uv, "NORMAL"), "RGB"),
           "ORM": (g.tex("Packed", "T_Leaf_Broad_ORM", uv, "MASKS"), "RGB"), "M": (mac, "RGB"), "VC": g.rgba(g.node("VertexColor")),
           "VN": g.node("VertexNormalWS"), "Wet": g.mpc("Wetness"), "Snow": g.mpc("SnowCover"), "Frost": g.mpc("FrostLevel"),
           "Tint": g.mpc("SeasonalFoliageTint"), "Season": g.scalar("Season", .5), "Gloss": g.scalar("Gloss", .30),
           "SunDir": g.mpc("SunDirection"), "Side": g.node("TwoSidedSign")}
    k = g.code("Far leaf", 3, ins, FAR_LEAF, dict(OSpec=1, ORough=1, OAO=1, ONormal=3))
    for src, prop in ((k, "BASE_COLOR"), ((k, "ORough"), "ROUGHNESS"), ((k, "OAO"), "AMBIENT_OCCLUSION"),
                      ((k, "ONormal"), "NORMAL"), ((k, "OSpec"), "SPECULAR")):
        g.out(src, prop)
    return g.finish()


PAPER = """
float expo = 1. - saturate(max(VC.a, Dry));
float3 c = D.rgb*(1. + .20*(M.r - .5));
float dirt = saturate(VC.r*.8 + .20*M.g);
c = lerp(c, c*float3(.55, .46, .34), dirt);
float wet = Wet*expo*.7;
c *= 1. - .30*wet;
ORough = lerp(ORM.g, .42, wet);
float pass_ = saturate(ORM.b*1.5)*(1. - .45*dirt);
float3 tone = c/max(max(c.r, c.g), .05);
#if LANTERN_KIND
float3 V = normalize(Cam - P);
float facing = saturate(dot(normalize(VN), V));
// The flame sits low in the middle, so the skin is brightest where we look through its centre and falls off at the rim.
float body = lerp(.16, 1., pow(facing, 1.35))*lerp(1.12, .62, saturate(VN.z*.5 + .5));
float flick = 1. + .05*sin(Phase*6.2831853*(94./120.) + dot(P, float3(.013, .017, .011))) + .04*sin(Phase*6.2831853*(227./120.) + P.x*.021);
float lit = smoothstep(.0, .75, Urban)*(1. - saturate(VC.b))*flick*body;
#else
// Rooms are lit in patches about a house wide. Each pane also has its own hot and dark part.
float home = smoothstep(.40, .62, M.r + (M.g - .5)*.18 - VC.b);
float pool = lerp(.42, 1.18, M2.a*.6 + M2.r*.4);
float lit = smoothstep(.05, .85, Urban)*lerp(.05, 1., home)*pool*(1. - saturate(Vacant));
#endif
OGlow = Tint*lerp(tone, dot(tone, float3(.35, .5, .15)).xxx, LANTERN_KIND ? .30 : .70)*lit*Glow*lerp(.35, 1.1, pass_);
// Daylight soaking through the sheet, in scene units. Lumen carries it into the room, empty or not.
float high = smoothstep(-.02, .42, SunDir.z)*(.35 + .65*smoothstep(.10, .55, SunDir.z));
float veil = lerp(1., .45, max(saturate((Cloud - .15)/.85), Rain));
float grain_ = saturate(ORM.b*1.5)*dot(D.rgb, float3(.3, .5, .2))*2.1;
ODay = float3(1., .93, .82)*Daylight*high*veil*lerp(.8, 1.1, M2.a)*(1. - .45*dirt);
#if !defined(LUMEN_CARD_CAPTURE)
ODay *= .12*lerp(.35, 1.15, grain_)*tone;                            // the room gets it all, the eye sees fibres and laps
OGlow *= .75;
#endif
// A real lamp burns a hand's breadth behind a lantern skin. Its light is already in the glow, so little may pass here.
#if LANTERN_KIND
// A pasted lantern has a liner under the oiled outer leaf. Both layers
// attenuate the nearby point source along the thicker fibres and hoops.
// Keep the authored emission and the light that falls on the timber.
OThrough = c*pass_*pass_*.011;
#else
OThrough = c*pass_*.28;
// Render the 5 tiny procedural paper tears as dark ink/shadow instead of opacity-mask cutout,
// keeping M_SJ_Paper opaque so Nanite skips programmable raster across 201 Houses & 7 Landmarks.
float tear = 1. - smoothstep(.35, .65, D.a);
c = lerp(c, float3(.012, .011, .010), tear);
ORough = lerp(ORough, .95, tear);
OThrough *= 1. - tear;
OGlow *= 1. - tear*.85;
ODay *= 1. - tear*.85;
#endif
#if LANTERN_KIND
// The lamp that stands for the flame also strikes the outside of the skin, and its light there is many times the glow of the
// paper: it shows the pulp as a dark web at night and burns it white in rain. An eye held close would adapt to it and see the
// flame through the sheet. Near a lit lantern take that light back and let the paper glow by itself.
// The lamps burn at half weight in a rainy dusk, so ask only whether they are lit. From the street the skin keeps all of it.
float alight = smoothstep(.0, .30, Urban)*(1. - saturate(VC.b));
float held = (1. - smoothstep(330., 650., distance(P, Cam)))*alight;
#if defined(LUMEN_CARD_CAPTURE)
held = 0.;                                                           // the room still gets its bounce
#endif
float calm = lerp(.66, saturate(ORM.b*1.5), .45);                    // fibre and pulp stay quiet, the hoops carry dirt and stay dark
float heart = lerp(.05, 1., pow(facing, 2.3))*lerp(1.10, .75, saturate(VN.z*.5 + .5));
float3 amber = lerp(float3(1., .74, .48), float3(1., 1., 1.), saturate(heart)); // a slanting look goes through more oil and pulp
OGlow = lerp(OGlow, Tint*tone*amber*alight*flick*heart*Glow*NearGlow*lerp(.35, 1.1, calm)*(1. - .62*dirt), held);
float skin = pow(.003, held);                                        // even steps for the eye on the way in
c *= skin;
OThrough *= skin;
OSpec = .5*skin;                                                     // the sheen of the oil outshines a skin this dark
#endif
ONormal = N;
return saturate(c);
"""


def paper(name, lantern):
    props = dict(two_sided=True, blend_mode=ue.BlendMode.BLEND_OPAQUE,
                 shading_model=ue.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE)
    g = Graph(name, **props)
    uv0, size = g.node("TextureCoordinate"), g.node("VectorParameter", parameter_name="TileMetres", default_value=ue.LinearColor(1, 1, 0, 0))
    uv = g.code("UV in tiles", 2, {"UV": uv0, "Size": (size, "RGB")}, "return UV/Size.xy;")
    P = g.world()
    house = g.code("House tile", 2, {"P": P}, "return float2(P.x + P.z*.35, P.y - P.z*.6)/2900.;")
    pane = g.code("Pane tile", 2, {"P": P}, "return float2(P.x*.7 + P.y*.7, P.z + (P.x - P.y)*.2)/610.;")
    d = g.tex("Albedo", "T_Paper_Window_D", uv, "COLOR")
    ins = {"D": g.rgba(d), "N": (g.tex("Normal", "T_Paper_Window_N", uv, "NORMAL"), "RGB"), "ORM": (g.tex("Packed", "T_Paper_Window_ORM", uv, "MASKS"), "RGB"),
           "M": (g.tex("", "T_SJ_Macro", house, "LINEAR_COLOR", False), "RGB"), "M2": g.rgba(g.tex("", "T_SJ_Macro", pane, "LINEAR_COLOR", False)),
           "VC": g.rgba(g.node("VertexColor")), "Dry": g.dry(), "Wet": g.mpc("Wetness"), "Urban": g.mpc("UrbanLightWeight"),
           "Phase": g.mpc("PhaseSec", MOTION), "P": P, "VN": g.node("VertexNormalWS"), "Cam": g.node("CameraPositionWS"),
           "Tint": g.colour("GlowTint", (1, .6, .27)), "Glow": g.scalar("Glow", .4)}
    if lantern:
        ins["NearGlow"] = g.scalar("NearGlow", 6.5)
    else:
        ins["Vacant"] = g.vacant()
    ins.update(SunDir=g.mpc("SunDirection"), Cloud=g.mpc("CloudCoverage"), Rain=g.mpc("RainIntensity"), Daylight=g.scalar("Daylight", 0))
    k = g.code("Paper", 3, ins, PAPER.replace("LANTERN_KIND", "1" if lantern else "0"), dict(ORough=1, OGlow=3, OThrough=3, ONormal=3, ODay=3, **(dict(OSpec=1) if lantern else {})))
    if lantern:
        g.out((k, "OSpec"), "SPECULAR")
    for src, prop in ((k, "BASE_COLOR"), ((k, "ORough"), "ROUGHNESS"), ((k, "OThrough"), "SUBSURFACE_COLOR"),
                      ((k, "ONormal"), "NORMAL")):
        g.out(src, prop)
    g.glow((k, "OGlow"), day=(k, "ODay"))
    return g.finish()


def m_paper():
    return paper("M_SJ_Paper", False)


def m_lantern():
    return paper("M_SJ_Lantern", True)


def m_ember():
    g = Graph("M_SJ_Ember")
    uv = g.code("Coal tile", 2, {"UV": g.node("TextureCoordinate")}, "return UV/.40;")
    m = g.rgba(g.tex("", "T_SJ_Macro", uv, "LINEAR_COLOR", False))
    foam = g.tex("", "T_SJ_Foam", g.code("Crack tile", 2, {"UV": g.node("TextureCoordinate")}, "return UV/.75;"), "MASKS", False)
    k = g.code("Ember", 3, {"M": m, "F": (foam, "RGB"), "Phase": g.mpc("PhaseSec", MOTION), "Tint": g.colour("GlowTint", (1, .26, .045)), "Glow": g.scalar("Glow", 5),
                            "P": g.world()}, """
float T = Phase*6.2831853;
float breath = .80 + .14*sin(T*(17./120.) + M.r*6.) + .08*sin(T*(61./120.) + M.g*11. + P.x*.02);
float heat = saturate(M.b*.45 + F.r*.85 + (M.r - .5)*.7)*breath;
float ash = smoothstep(.55, .9, M.g)*.75;
OGlow = Tint*Glow*pow(heat, 3.2)*(1. - ash)*lerp(float3(1., .55, .4), float3(1., 1.35, 2.2), smoothstep(.6, 1.05, heat));
return lerp(float3(.012, .010, .009), float3(.23, .215, .20), ash);
""", dict(OGlow=3))
    g.out(k, "BASE_COLOR")
    g.glow((k, "OGlow"), .55)
    g.out(g.node("Constant", r=.93), "ROUGHNESS")
    return g.finish()


# -- water ------------------------------------------------------------------------------------------------------
# Scroll distances are whole tiles per 120 s cycle, so the phase wrap is invisible.
WATER_UV = {
    "ChopA": "return (float2(P.x*.956 + P.y*.292, -P.x*.292 + P.y*.956))/500. - float2(4., 1.)*Phase/120.;",
    "ChopB": "return (float2(P.x*.531 - P.y*.847, P.x*.847 + P.y*.531))/1130. - float2(1., -2.)*Phase/120.;",
    "Swell": "return (float2(P.x*.956 + P.y*.292, -P.x*.292 + P.y*.956))/2900. - float2(1., 0.)*Phase/120.;",
    "Patch": "return P.xy/8700. + float2(.13, .61);",
    "Foam": "return P.xy/240. + .035*sin(P.yx*.013 + Phase*.0523598*float2(1., 2.)) - float2(1., 0.)*Phase/120.;",
    "RainA": "return P.xy/100.;",
    "RainB": "return float2(P.x*.8 - P.y*.6, P.x*.6 + P.y*.8)/143. + float2(.37, .11);",
}
HEAVE_PHASE = """
float2 turns = Phase/float2(4., 2.5) + float2(dot(P.xy, float2(.00055, .00025)), dot(P.xy, float2(-.00030, .00065)));
float amp = lerp(HeaveCm, OpenHeaveCm, smoothstep(26000., 60000., length(P.xy)));
"""
HEAVE = HEAVE_PHASE + """
return float3(0., 0., amp*clamp(dot(sin(turns*6.2831853), float2(.7, .3)), -1., 1.));
"""


WATER = """
float dist = distance(P, Cam);
float3 V = normalize(Cam - P);
float2 a = A.rg*2. - 1., b = B.rg*2. - 1., s = S.ba*2. - 1., s2 = B.ba*2. - 1.;
// Turn each layer's slopes back into world axes.
a = float2(a.x*.956 - a.y*.292, a.x*.292 + a.y*.956)*.52;
b = float2(b.x*.531 + b.y*.847, -b.x*.847 + b.y*.531)*.52;
s = float2(s.x*.956 - s.y*.292, s.x*.292 + s.y*.956)*.37;
// Cat's paws: wind touches the sheet in broad patches, and the lee stays glassy. This keeps repetition out of sight.
float paw = smoothstep(.22, .80, Pt.r*.60 + Pt.g*.40);
float breeze = saturate(.30 + .55*Wind + .30*Gust.x);
float rough_ = breeze*lerp(.30, 1.15, paw);
float fade = 1./(1. + dist/3600.);
float2 slope = (a*.55*lerp(.35, 1., fade) + b*.60 + s*.60*(1. - .4*fade))*rough_*WaveGain;
slope += s2*.05;
// The sheet already heaves. Reflect the sky from the same moving slopes,
// especially beyond the last visible ripples. Attenuate each train as its
// projected wavelength approaches two pixels. P.xy is unchanged by heave.
""" + HEAVE_PHASE + """
float2 resolved = 1. - smoothstep(.20, .52, fwidth(turns));
float2 tilt = -6.2831853*amp*float2(.7, .3)*cos(turns*6.2831853)*resolved;
slope += tilt.x*float2(.00055, .00025) + tilt.y*float2(-.00030, .00065);


float bed = max(Bed - Pix, 0.)*saturate(abs(V.z) + .12);          // rough vertical depth at this pixel, cm
float edge = min(bed, Near);
float shore = 1. - smoothstep(4., 58., edge);
float touch = 1. - smoothstep(1., 13., edge);
slope *= lerp(1., .45, touch);

float2 r1Dx = ddx(R1UV), r1Dy = ddy(R1UV), r2Dx = ddx(R2UV), r2Dy = ddy(R2UV);
slope *= 1. - .10*Rain;
[branch] if (Rain > 0.001 && dist < 3000.) {
    float4 R1 = RTex.SampleGrad(GetMaterialSharedSampler(RTexSampler, View.MaterialTextureBilinearWrapedSampler), R1UV, r1Dx, r1Dy);
    float4 R2 = RTex.SampleGrad(GetMaterialSharedSampler(RTexSampler, View.MaterialTextureBilinearWrapedSampler), R2UV, r2Dx, r2Dy);
    float2 d1 = R1.gb*2. - 1., d2 = R2.gb*2. - 1.;
    d2 = float2(d2.x*.8 + d2.y*.6, -d2.x*.6 + d2.y*.8);
    float t1 = frac(Phase*1.25 + R1.a), t2 = frac(Phase*1.05 + R2.a);
    float f1 = saturate(.3 + .7*Rain - t1)*R1.r*sin(clamp((t1 - 1. + R1.r)*9., 0., 3.)*3.14159);
    float f2 = saturate(.3 + .7*Rain - t2)*R2.r*sin(clamp((t2 - 1. + R2.r)*9., 0., 3.)*3.14159);
    float rainNear = Rain*saturate(1.25 - dist/3200.);
    slope += (d1*f1 + d2*f2)*rainNear*.62;
}

float lace = F.r*(.35 + .65*F.g) + F.b*.35;
float lap = .5 + .5*sin(edge*.115 - Phase*6.2831853*(34./120.) + Pt.b*9.);
float foam = shore*smoothstep(.30, .85, lace + lap*.35 - (1. - shore)*.40)*.80 + touch*.34*F.g;
foam += smoothstep(.72, .95, Pt.g)*F.b*F.b*.07*(1. - shore);        // thin scum lines drifting in the current
foam = saturate(foam*FoamGain);
// The estuary is salt and tidal. Snow leaves a thin grey slush in lee patches, never a white line round every hull and pier.
float ice = Frost*Snow*shore*smoothstep(.62, .88, Pt.r*.6 + F.g*.4)*.30;

OAlpha = saturate(foam*.72 + ice*.9);
ORough = clamp(.055 + .10*rough_*(1. - fade) + .13*(1. - fade)*breeze + .10*Rain*saturate(dist/3000.) + foam*.45 + ice*.4, .04, .8);
// A steep facet seen at a low angle would mirror the river bed. Light there really bounces on to the next wave and the sky.
float3 wn = normalize(float3(slope, 1.));
float3 back = reflect(-V, wn);
back.z = abs(back.z) + .025;
ONormal = normalize(V + normalize(back));
// Low has only the mirror of the screen. The engine fades it out over the last tenth of the picture and puts open sky there,
// so a pale band followed the screen's edge along every bridge and quay. Walk the mirrored ray over the city's height map. If
// something stands in its way and the engine cannot show it, take away the sky it would show instead.
OSpec = .255;                                                         // F0 0.02
// From a height the far sheet is seen at a few degrees. A flat one mirrors the whole sky there and cannot be told from the haze above
// it. On real water the near sides of the waves turn away from the sky and show the dark body, and only the crests catch the light.
// The two heave trains carry the bright places along, the wide chop breaks them into short strokes. Within a hundred metres the
// normals already show the waves, so a boat keeps most of its mirror.
float graze = 1. - smoothstep(.07, .30, abs(V.z));
float2 roll = sin(turns*6.2831853)*resolved;
float crest = .44 + dot(b*.62 + s*.80, normalize(V.xy + 1e-4)) + .13*roll.x + .09*roll.y + .30*(paw - .5);
float deepen = lerp(.45, .06, smoothstep(6000., 18000., dist));
float strokes = smoothstep(.37, .73, crest);
OSpec *= lerp(1., lerp(deepen, 1., strokes), graze*saturate(.35 + breeze));
[branch] if (Gust.w > .5) {                                          // the game sets it on Low
    float2 here = abs(SvPositionToScreenPosition(Parameters.SvPosition).xy);
    [branch] if (max(here.x, here.y + .15) > .72 && dist < 12000.
                 && abs(P.x) < 26000. && abs(P.y) < 29000.) {
        float3 ray = normalize(lerp(float3(-V.xy, abs(V.z)), back, .35));
        float jitter = InterleavedGradientNoise(Parameters.SvPosition.xy, View.StateFrameIndexMod8);
        float hid = 0.;
        float3 hit = P + ray*7500.;
        // 10 adaptive accelerating steps (320 cm fine steps beside bridges/quays up to 7.5 m reach) with UV bounds exit.
        float march = jitter*320.;
        [loop] for (int i = 0; i < 10; ++i) {
            float3 q = P + ray*march;
            float2 uv = q.xy/60000. + .5;
            if (any(abs(uv - .5) > .498)) break;
            float block = smoothstep(-60., 20., Roof.SampleLevel(RoofSampler, uv, 0.).r - q.z);
            if (block > hid) { hid = block; hit = q; }
            if (hid > .95) break;
            march += 320. + i*96.;
        }
        float4 clip = mul(float4(hit - Cam, 1.), ResolvedView.TranslatedWorldToClip);
        float2 rim_ = saturate(abs(clip.xy/max(clip.w, 1.))*5. - 4.);
        float seen = saturate(1. - dot(rim_, rim_));                 // share of the engine's own mirror that is left here
        // Bridges and walls send about a twentieth of a dusk sky's light. Scale the mix of both to come out there.
        OSpec *= lerp(1., .05/(seen*.05 + 1. - seen), hid);
    }
}
float body = smoothstep(0., 160., bed);
OAbsorb = Absorb*.01*lerp(.55, 1., body);
OScatter = Scatter*.01*lerp(.5, 1., body)*lerp(1., 1.15, Rain);
OBehind = lerp(float3(.62, .64, .58), float3(.40, .44, .40), body)*(1. - OAlpha);
return lerp(float3(.0015, .0035, .003), float3(.42, .43, .39), OAlpha);
"""
def m_water():
    g = Graph("M_SJ_Water", usage=("MATUSAGE_INSTANCED_STATIC_MESHES",), tangent_space_normal=False, blend_mode=ue.BlendMode.BLEND_OPAQUE,
              shading_model=ue.MaterialShadingModel.MSM_SINGLE_LAYER_WATER)
    P, phase = g.world(), g.mpc("PhaseSec", MOTION)
    uv = {k: g.code(k + " tile", 2, {"P": P, "Phase": phase} if "Phase" in c else {"P": P}, c) for k, c in WATER_UV.items()}
    W = "T_SJ_Water"

    def s(key, asset, sampler="LINEAR_COLOR"):
        return g.tex("", asset, uv[key], sampler, False)

    ins = {"A": g.rgba(s("ChopA", W)), "B": g.rgba(s("ChopB", W)), "S": g.rgba(s("Swell", W)), "Pt": (s("Patch", "T_SJ_Macro"), "RGB"),
           "F": (s("Foam", "T_SJ_Foam", "MASKS"), "RGB"),
           "RTex": g.tex("", "T_SJ_Rain", None, "LINEAR_COLOR", False, obj=True), "R1UV": uv["RainA"], "R2UV": uv["RainB"],
           "P": P, "Cam": g.node("CameraPositionWS"), "Phase": phase, "Wind": g.mpc("WindStrength"), "Gust": g.mpc("Gust012", MOTION),
           "Rain": g.mpc("RainIntensity"), "Snow": g.mpc("SnowCover"), "Frost": g.mpc("FrostLevel"),
           "Roof": g.node("TextureObject", texture=load(f"{TEX}/T_SJ_Shelter"), sampler_type=ST.SAMPLERTYPE_LINEAR_COLOR),
           "Bed": g.node("SceneDepthWithoutWater"), "Pix": g.node("PixelDepth"), "Near": g.node("DistanceToNearestSurface"),
           "Absorb": g.colour("AbsorbPerMetre", (.80, .59, .61)), "Scatter": g.colour("ScatterPerMetre", (.0185, .0245, .0225)),
           "WaveGain": g.scalar("WaveGain", 1), "FoamGain": g.scalar("FoamGain", 1)}
    heave = {"HeaveCm": g.scalar("HeaveCm", 3), "OpenHeaveCm": g.scalar("OpenHeaveCm", 12)}
    ins.update(heave)
    k = g.code("Estuary", 3, ins, WATER, dict(OAlpha=1, ORough=1, ONormal=3, OAbsorb=3, OScatter=3, OBehind=3, OSpec=1))
    out = g.node("SingleLayerWaterMaterialOutput")
    g.wire((k, "OScatter"), out, "ScatteringCoefficients")
    g.wire((k, "OAbsorb"), out, "AbsorptionCoefficients")
    g.wire(g.node("Constant", r=.1), out, "PhaseG")
    g.wire((k, "OBehind"), out, "ColorScaleBehindWater")
    for src, prop in ((k, "BASE_COLOR"), ((k, "OAlpha"), "OPACITY"), ((k, "ORough"), "ROUGHNESS"), ((k, "ONormal"), "NORMAL"),
                      ((k, "OSpec"), "SPECULAR")):
        g.out(src, prop)
    g.out(g.code("Heave", 3, {"P": g.world(False), "Phase": phase, **heave}, HEAVE),
          "WORLD_POSITION_OFFSET")
    return g.finish()


MASTERS = {k[2:].title(): f for k, f in globals().items() if k.startswith("m_")}
MASTERS["FarLeaf"] = MASTERS.pop("Far_Leaf")


EXTRA_INSTANCES = {
    "Water_Container": slot_spec(
        "Surface", (.30, .30), tex="Ink_Black", albedo_tint=(.45, .90, .85), RoughAdd=-.46, Spec=.65, Relief=.05,
        Porous=.0, Macro=.04, Hue=.02, Streak=.0, Runs=.0, Tide=.0, MossGain=.0, Detail=.0, WearRough=.0,
        wear=(1.0, 1.0, 1.0), grime=(1.0, 1.0, 1.0),
    ),
    "FarLeaf_Broad": slot_spec("FarLeaf", (1, 1), tex="Leaf_Broad", Gloss=.30, Season=.12),
    "FarLeaf_Pine": slot_spec("FarLeaf", (1, 1), tex="Leaf_Pine", Gloss=.18, Season=.05),
}


# -- instances --------------------------------------------------------------------------------------------------
def instance(slot, row, parent):
    mi = create(f"MI_{slot}", ue.MaterialInstanceConstant, ue.MaterialInstanceConstantFactoryNew())
    MEL.clear_all_material_instance_parameters(mi)
    MEL.set_material_instance_parent(mi, parent)
    have = {str(n) for n in MEL.get_scalar_parameter_names(parent)}, {str(n) for n in MEL.get_vector_parameter_names(parent)}, \
        {str(n) for n in MEL.get_texture_parameter_names(parent)}
    p = row["p"]
    scalars = {k: v for k, v in p.items() if k in have[0]}
    size = row["size"]
    vectors = {"TileMetres": (size[0], size[1], 0), "WearTint": row["wear"], "GrimeTint": row["grime"],
               "Vista": p.get("vista"), "GlowTint": p.get("tint"), "AlbedoTint": p.get("albedo_tint")}
    name = p.get("tex", slot)
    textures = {"Albedo": f"T_{name}_D", "Normal": f"T_{name}_N", "Packed": f"T_{name}_ORM"}
    for k, v in scalars.items():
        MEL.set_material_instance_scalar_parameter_value(mi, k, float(v))
    for k, v in vectors.items():
        if v is not None and k in have[1]:
            MEL.set_material_instance_vector_parameter_value(mi, k, ue.LinearColor(*v, 1))
    for k, v in textures.items():
        if k in have[2] and (slot not in EXTRA or "tex" in p):
            MEL.set_material_instance_texture_parameter_value(mi, k, load(f"{TEX}/{v}"))
    MEL.update_material_instance(mi)
    if not EAL.save_loaded_asset(mi, only_if_is_dirty=False):
        raise RuntimeError(f"Could not save MI_{slot}")


def main():
    only = [x for x in os.environ.get("SJS_ONLY", "").split(",") if x]
    from tools.shuangjin.surface import shelter
    shelter.ensure()
    parents, broken = {}, []
    rows = {**SLOTS, **EXTRA, **EXTRA_INSTANCES}
    for name in sorted({r["master"] for r in rows.values()}):
        path = f"{MAT}/M_SJ_{name}"
        try:
            parents[name] = MASTERS[name]() if not only or name in only or not EAL.does_asset_exist(path) else load(path)
        except Exception as e:                                     # report every broken master in one run
            broken.append(f"{name}: {e}")
            ue.log_error(f"[SJS] {name}: {e}")
    for slot, row in rows.items():
        if row["master"] in parents and (not only or row["master"] in only or not EAL.does_asset_exist(f"{MAT}/MI_{slot}")):
            instance(slot, row, parents[row["master"]])
    if broken:
        raise RuntimeError(f"{len(broken)} masters failed: " + "; ".join(broken))
    if not only and EAL.does_asset_exist(f"{MAT}/M_SJ_Hung"):
        EAL.delete_asset(f"{MAT}/M_SJ_Hung")
    ue.log(f"[SJS] {len(parents)} masters, {len(rows)} instances ready")
