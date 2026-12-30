"""24 Headland watchman. The backing no longer comes through the chest plates, and the temple has no loose black specks."""
# The plates were nearly white in the sun.
OWN = {'Iron': dict(WearBright=1.4, Tone=.75, Gloss=1.3)}
FIT = {
    # The leather sheet under the lamellae bulges through between two plates beside the shoulder wrap. Ease it in there.
    'Leather': dict(move="""
            [branch] if (all(abs(Detail - Main - float2(1.849, -5.706)) < .02)) {
                float near = 1 - smoothstep(2.5, 6, distance(Rest, float3(9.2, 15.5, 122.5)));
                o.y = -.9 * near;
            }"""),
    # Before his left ear a few sparse cards leave black grains on the hair painted underneath, which is even by itself.
    'Hair': dict(cut="""
            float3 q = abs(Rest - float3(7.8, .4, 167.2)) / float3(2.4, 3.6, 5);
            a *= smoothstep(.8, 1, max(q.x, max(q.y, q.z)));"""),
}
# The delivered maps carry painted light: the brow and the lower jaw are pale beside the brown cheek. `lit` is that broad light
# as a smooth curve over the head, per colour channel. 60 % of it is taken out on both charts, for skin only.
FACE = '''
{
    float3 q = Rest - float3(-1.15, 6.36, 167.05), p = (q - float3(0, -3, -2)) / float3(7, 7, 9);
    float zone = smoothstep(-14, -11.5, q.z) * (1 - smoothstep(6.5, 9, q.z)) * smoothstep(-9.5, -6.5, q.y)
               * (1 - smoothstep(.62, .74, c.g / max(c.r, .001)));       // skin only
    [branch] if (zone > 0) {
        float3 lit = float3(-0.647, -1.32, -1.79) + float3(0.253, 0.329, 0.399) * p.z + float3(-0.063, -0.049, -0.031) * p.z * p.z + float3(0.422, 0.558, 0.616) * p.z * p.z * p.z
        + float3(0.058, -0.142, -0.206) * p.y + float3(-0.098, -0.157, -0.243) * p.y * p.z + float3(-0.506, -0.25, -0.16) * p.y * p.z * p.z + float3(-0.494, -0.656, -0.736) * p.y * p.y
        + float3(0.123, 0.184, 0.115) * p.y * p.y * p.z + float3(0.286, 0.462, 0.64) * p.y * p.y * p.y + float3(-0.577, -0.536, -0.562) * p.x + float3(0.126, 0.036, 0.034) * p.x * p.z
        + float3(-0.252, -0.376, -0.414) * p.x * p.z * p.z + float3(0.263, 0.219, 0.223) * p.x * p.y + float3(0.118, 0.035, -0.011) * p.x * p.y * p.z + float3(0.113, -0.024, -0.061) * p.x * p.y * p.y
        + float3(-0.35, -0.304, -0.161) * p.x * p.x + float3(-0.398, -0.594, -0.647) * p.x * p.x * p.z + float3(0.115, 0.216, 0.222) * p.x * p.x * p.y + float3(0.249, 0.248, 0.289) * p.x * p.x * p.x;      // log of the painted light
        c *= lerp(1, exp(clamp(0.6 * (log(float3(0.423, 0.178, 0.112)) - lit), -1.1, .3)), zone);
    }
}
'''
FIT['Watchman'] = FIT['Watchman_Face'] = dict(paint=FACE)
