"""19 Pot mender: repairs of single places."""

# The underside of the padded brows faces the ground. Under the low lamps, which cast no shadow, it is a black bar below one
# grey brow. Let the downward part of the ridge face forward more. Up.z is how far the surface itself looks up.
BROW = '''
float under = smoothstep(.3, .85, -Up.z) * step(9.5, Rest.y);
under *= smoothstep(153.8, 154.3, Rest.z) * (1 - smoothstep(155.6, 156.2, Rest.z));
n = normalize(lerp(n, normalize(Ahead + .15 * Up), .65 * under));
'''

FIT = {'Mender_Face': dict(bend=BROW)}
