"""04 Den runner: repairs of single places."""

# The short cape above the raised right elbow, both layers. One corner follows the upper arm far more than its neighbours and
# folds two faces back to front: a black notch with bright cuts. Even its weights over 63 pairs of vertices around it.
# Each row is a place at rest and the way from there in the present stance, both in cm.
CAPE = '''
[branch] if (Rest.x < -10 && Rest.y < -3 && all(abs(Detail - Main - float2(1.538, -5.8)) < .02)) {
    static const float K[63][6] = {
    {-20.49,-10.44,130.03, -0.22,-2.26,1.51}, {-18.60,-10.94,125.57, -0.36,-1.30,0.98}, {-22.09,-9.98,131.75, -0.24,-1.31,0.96}, {-19.63,-10.11,129.25, -0.03,-1.41,0.78},
    {-21.24,-9.82,131.72, -0.11,-1.26,0.82}, {-21.50,-10.48,129.10, -0.36,-1.03,0.86}, {-18.29,-10.66,126.97, 0.01,-1.21,0.65}, {-19.29,-10.81,126.76, -0.21,-1.03,0.71},
    {-20.44,-9.62,131.52, -0.00,-1.04,0.58}, {-22.96,-10.28,131.40, -0.27,-0.88,0.73}, {-23.01,-9.87,131.24, -0.29,-0.81,0.68}, {-19.57,-9.37,131.41, 0.05,-0.89,0.46},
    {-14.21,-9.70,127.70, 0.35,-0.57,0.14}, {-16.38,-10.40,124.78, 0.03,-0.61,0.30}, {-20.50,-9.12,134.01, 0.04,-0.57,0.31}, {-18.64,-9.08,131.15, 0.08,-0.55,0.25},
    {-21.25,-9.21,133.99, 0.00,-0.51,0.30}, {-18.33,-9.68,128.45, 0.06,-0.51,0.20}, {-23.93,-10.35,130.78, -0.18,-0.38,0.35}, {-21.87,-9.52,134.04, -0.02,-0.42,0.27},
    {-22.42,-10.50,127.90, -0.22,-0.26,0.32}, {-21.90,-9.10,133.90, -0.03,-0.40,0.26}, {-19.84,-8.98,133.92, 0.05,-0.40,0.20}, {-22.56,-10.91,121.99, 0.19,0.29,-0.18},
    {-17.60,-8.79,131.10, 0.09,-0.39,0.15}, {-22.68,-9.63,133.99, -0.05,-0.34,0.25}, {-23.96,-9.94,130.62, -0.16,-0.26,0.28}, {-14.76,-8.86,129.50, 0.18,-0.34,0.10},
    {-24.28,-10.57,126.01, 0.12,0.28,-0.16}, {-22.72,-9.21,133.86, -0.06,-0.29,0.23}, {-22.20,-10.77,122.27, 0.16,0.29,-0.17}, {-16.51,-8.51,131.29, 0.11,-0.32,0.12},
    {-17.98,-10.53,123.44, -0.20,-0.16,0.22}, {-23.01,-9.41,133.98, -0.06,-0.27,0.22}, {-21.59,-11.11,123.12, 0.08,0.30,-0.14}, {-21.56,-10.69,122.94, 0.10,0.29,-0.13},
    {-16.27,-10.12,126.38, 0.08,-0.29,0.08}, {-21.04,-10.82,123.76, 0.02,0.30,-0.09}, {-17.83,-10.32,121.05, 0.06,0.27,-0.10}, {-22.36,-11.22,122.30, 0.12,0.22,-0.13},
    {-19.18,-8.80,133.78, 0.04,-0.24,0.10}, {-17.74,-10.37,122.12, -0.05,0.25,-0.04}, {-20.44,-10.78,124.71, -0.09,0.23,0.01}, {-13.24,-9.75,125.96, 0.14,-0.20,0.02},
    {-15.53,-9.67,122.73, -0.12,-0.15,0.14}, {-24.19,-10.88,126.20, 0.06,0.19,-0.10}, {-24.41,-10.26,130.47, -0.09,-0.10,0.14}, {-23.89,-10.44,126.29, 0.04,0.19,-0.08},
    {-18.69,-10.43,120.29, 0.05,0.15,-0.06}, {-15.75,-9.07,128.84, 0.06,-0.15,0.04}, {-14.00,-9.90,125.08, 0.07,-0.12,0.01}, {-19.65,-10.69,125.37, -0.09,0.07,0.06},
    {-23.14,-10.76,127.16, -0.09,0.02,0.08}, {-18.45,-8.59,133.72, 0.03,-0.11,0.03}, {-23.14,-10.35,126.95, -0.08,0.05,0.07}, {-16.91,-9.32,128.36, 0.04,-0.10,-0.01},
    {-15.38,-8.25,131.63, 0.04,-0.09,0.03}, {-24.34,-9.96,130.33, -0.06,0.03,0.07}, {-23.89,-10.85,126.50, -0.01,0.09,-0.01}, {-17.65,-8.36,133.76, 0.02,-0.06,0.02},
    {-12.72,-9.55,128.63, 0.04,-0.05,0.00}, {-19.31,-10.32,119.59, 0.03,0.05,-0.02}, {-16.77,-8.26,134.00, 0.02,-0.05,0.02}};
    [loop] for (int i = 0; i < 63; ++i) {
        float3 d = Rest - float3(K[i][0], K[i][1], K[i][2]);
        if (dot(d, d) < .0576) { o = float3(K[i][3], K[i][4], K[i][5]); break; }
    }
}
'''

# Beside the hairpin the cards leave a gap, and the smooth shell under them mirrors the sky like a bald spot.
TOPKNOT = '''
float bare = (1 - smoothstep(2, 3.4, distance(Rest, float3(-3, -8.2, 167.8)))) * smoothstep(.5, .9, Msk.b);
c *= lerp(1, .4, bare);
r = lerp(r, .9, bare);
'''
TURNED = '''
float bare = (1 - smoothstep(2, 3.4, distance(Rest, float3(-3, -8.2, 167.8)))) * smoothstep(.5, .9, Msk.b);
n = normalize(lerp(n, normalize(-Ahead - .5 * Up), .8 * bare));
'''

# The scalp is skin in three places where locks should cover it: a square notch in the hairline over the right temple, and pale
# spikes above and behind either ear. Let the painted hair run on there, softly and without a new edge on the forehead.
SCALP = '''
float notch = smoothstep(158.2, 159.1, Rest.z + .5 * (abs(Rest.x + 3.9) - .9)) * smoothstep(-5.6, -5, Rest.x) * (1 - smoothstep(-2.9, -2.3, Rest.x)) * smoothstep(5, 6, Rest.y);
float ear = smoothstep(5.5, 6.2, abs(Rest.x)) * (1 - smoothstep(7.95, 8.15, abs(Rest.x))) * smoothstep(-4, -3, Rest.y) * (1 - smoothstep(3.2, 4, Rest.y));
ear *= max(smoothstep(154.3, 154.9, Rest.z), (1 - smoothstep(-1.3, -.7, Rest.y)) * smoothstep(150.8, 151.8, Rest.z));
float hair = max(notch, .95 * ear) * (1 - smoothstep(162, 163, Rest.z));
'''
GROWN = SCALP + 'm = lerp(m, float3(0, 0, 1), hair);'
DYED = SCALP + 'c = lerp(c, min(c, float3(.012, .012, .012)), hair);'

# From behind, the bare wrist glows among shaded cloth. Cape and glove shade it: same skin, less light.
WRIST = '''
float wrist = smoothstep(-70, -67, Rest.x) * (1 - smoothstep(-60, -58, Rest.x)) * Msk.r;
c *= 1 - .4 * wrist;
'''

# One fold in the front of the skirt turns so far from the lamp that it is a black blot.
FOLD = '''
float3 q = (Rest - float3(-5.1, 13.4, 76.4)) / float3(4.5, 6, 9);
n = normalize(lerp(n, normalize(Ahead + .2 * Up), .65 * (1 - smoothstep(.35, 1, length(q)))));
'''

# The delivered UVs bend the threads of the skirt into rings, so show less of the single thread, as on 20.
OWN = {'Hemp': dict(Thread=.3, TileMean=.66)}
FIT = {'Hemp': dict(move=CAPE, bend=FOLD), 'Runner': dict(mask=GROWN, paint=TOPKNOT + DYED + WRIST, bend=TURNED),
       'Runner_Face': dict(mask=GROWN, paint=DYED),
       'Hair': dict(cut='''
// The lock before either ear is one flat blade. Let its strands end one by one.
[branch] if (abs(Rest.x) > 4.5 && Rest.y > 3 && Rest.z < 154) {
    float end = 143.5 + 7 * frac(sin(floor(Main.x * 300) * 12.9898) * 43758.547);
    a *= smoothstep(end - .5, end + 1, Rest.z);
}
''')}
