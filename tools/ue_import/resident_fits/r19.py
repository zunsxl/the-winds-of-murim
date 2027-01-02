"""19 Pot mender: repairs of single places."""

# The underside of the padded brows faces the ground. Under the low lamps, which cast no shadow, it is a black bar below one
# grey brow. Let the downward part of the ridge face forward more. Up.z is how far the surface itself looks up.
BROW = '''
float under = smoothstep(.3, .85, -Up.z) * step(9.5, Rest.y);
under *= smoothstep(153.8, 154.3, Rest.z) * (1 - smoothstep(155.6, 156.2, Rest.z));
n = normalize(lerp(n, normalize(Ahead + .15 * Up), .65 * under));
'''

# The face map carries broad painted light: temples and jaw pale and greyish, cheeks brown. A smooth curve over the head (log of the
# painted light per colour) takes out 60 % of it on both charts. Pores, spots and wrinkles stay.
EVEN = '''
{
    float3 q = Rest - float3(-1.85, 9.62, 152.25), p = (q - float3(0, -3, -2)) / float3(7, 7, 9);
    float zone = smoothstep(-14, -11.5, q.z) * (1 - smoothstep(6.5, 9, q.z)) * smoothstep(-9.5, -6.5, q.y)
               * (1 - smoothstep(.62, .74, c.g / max(c.r, .001)));       // skin only
    [branch] if (zone > 0) {
        float3 lit = float3(-1.02, -1.79, -2.3) + float3(0.175, -0.033, -0.171) * p.z + float3(-0.321, -0.015, 0.138) * p.z * p.z + float3(-0.249, 0.095, 0.27) * p.z * p.z * p.z
        + float3(0.17, -0.046, -0.113) * p.y + float3(-0.424, -0.445, -0.465) * p.y * p.z + float3(-0.046, 0.202, 0.242) * p.y * p.z * p.z + float3(-0.846, -1.06, -1.2) * p.y * p.y
        + float3(0.58, 0.897, 1.19) * p.y * p.y * p.z + float3(0.865, 1.18, 1.47) * p.y * p.y * p.y + float3(0.246, 0.284, 0.361) * p.x + float3(-0.043, 0.015, 0.069) * p.x * p.z
        + float3(-0.13, -0.162, -0.23) * p.x * p.z * p.z + float3(0.007, -0.017, -0.011) * p.x * p.y + float3(0.335, 0.339, 0.341) * p.x * p.y * p.z + float3(-0.531, -0.593, -0.673) * p.x * p.y * p.y
        + float3(0.059, 0.126, 0.233) * p.x * p.x + float3(0.763, 1.09, 1.33) * p.x * p.x * p.z + float3(-0.41, -0.446, -0.432) * p.x * p.x * p.y + float3(-0.111, -0.106, -0.141) * p.x * p.x * p.x;      // log of the painted light
        c *= lerp(1, exp(clamp(0.6 * (log(float3(0.342, 0.13, 0.0782)) - lit), -1.1, .3)), zone);
    }
}
'''

FIT = {'Mender': dict(paint=EVEN), 'Mender_Face': dict(bend=BROW, paint=EVEN)}
