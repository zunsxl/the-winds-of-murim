# 01 Freight porter
# Hair: a few loose locks in front of each ear lay as black commas on the cropped sideburn. The painted sideburn under
# them is whole and fades softly, so the locks in front of the ears go.
# Porter: deep dents in the normal map of the coat's front read as black holes under the lamp. Their slope is limited,
# the creases stay. A sliver of the shirt's collar corner stood out over the bare chest and is laid back on the collar.
# The headcloth's creases read as black cuts for the same reason and are opened to soft folds. Hands: less wet, as on 10 and 11.
OWN = {'Porter': dict(HandGloss=1.2, HandLeast=.64, HandShine=.42)}
FIT = {
    'Hair': dict(cut="""
    a *= 1 - smoothstep(6.2, 6.6, abs(Rest.x)) * smoothstep(2.4, 2.9, Rest.y) * (1 - smoothstep(10, 10.6, Rest.y)) * smoothstep(161, 162, Rest.z);"""),
    'Porter': dict(move="""
    // The sliver has charts of its own at the left edge of the atlas.
    if (Main.x < .03 && distance(Rest, float3(1.95, 12.42, 139.08)) < .85)
        o = float3(.25 + .55 * (1 - smoothstep(2, 2.55, Rest.x)), -.15, 0);""",
        bend="""
    float front = smoothstep(-14, -11, Rest.x) * (1 - smoothstep(17, 20, Rest.x)) * smoothstep(8, 10, Rest.y)
                * smoothstep(118, 122, Rest.z) * (1 - smoothstep(140, 143, Rest.z)) * (1 - Msk.r);
    float2 slope = n.xy / max(n.z, .2);
    n = normalize(float3(slope / lerp(1, max(1, length(slope) / lerp(.42, .25, smoothstep(2.5, 4, Rest.x) * (1 - smoothstep(9, 11, Rest.x)))), front), 1));
    float wrap = smoothstep(162, 164, Rest.z) * (1 - Msk.r) * (1 - Msk.b);
    n = normalize(float3(n.xy / max(n.z, .2) / lerp(1, max(1, length(slope) / .2), wrap), 1));"""),
}
