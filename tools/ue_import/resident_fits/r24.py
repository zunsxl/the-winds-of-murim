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
