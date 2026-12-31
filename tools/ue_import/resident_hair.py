"""DEC-176 strand and painted hair colour for the Lock and Body parents.

All selectors use the same bind-space coordinates for every level of detail.
Leave originals, eyes, lids, headgear and the warm ground of the face alone.
"""

# Insert in the Lock expression after the individual dark and silver
# thresholds, before the original depth, variation and wet response.
LOCK_SPAN = '''
        float2 lockDx = ddx(Atlas) * 4096.;
        float2 lockDy = ddy(Atlas) * 4096.;
        float lockSpan = sqrt(max(dot(lockDx, lockDx), dot(lockDy, lockDy)));'''

# Keep a little of the original grey on the three older faces, even
# in the dark ranges. Cards, underpaint and the repaired beard agree.
PIGMENT = '''
        float3 pigment = Mode == 2 ? float3(.097,.045,.026) : float3(.016,.013,.012);
        if (Mode == 2 && Model == 19) pigment *= float3(1.30,1.22,1.15);
        // Lift the mean on the dark heads where the silver disappears at the
        // player lens. 05, 13, 16 and 20 have no grey in their vertex dye. 19 starts
        // with pale fibres but almost no grey share on the chin. Apply the
        // same offset to painted beds and to locks before filtering strand IDs.
        bool shaded = Model == 1 || Model == 2 || Model == 4 || Model == 6 || Model == 7
                   || Model == 10 || Model == 11 || Model == 21 || Model == 23;
        bool darkHead = Model == 5 || Model == 13 || Model == 16 || Model == 20;
        float silverLift = Model == 19 ? .28 : (darkHead ? .23 : (shaded ? .155 : 0));
        // The warm ground on 16 turns pale tips to straw in direct light.
        float3 silverTone = Model == 16 ? float3(.31,.365,.445) : float3(.46,.455,.425);
        // 05's near-neutral silver balances the warmer dark fibres in the mean.
        if (Model == 5) silverTone = float3(.454,.46,.461);
        if (Model == 20) silverTone = float3(.39,.46,.55);
        if (shaded || Model == 13) silverTone = float3(.445,.46,.475);
        float salt = Model == 3 ? .035 : (Model == 14 || Model == 19 ? .085 : 0);
        if (Mode == 1 || Mode == 2) pigment = lerp(pigment, float3(.46,.455,.425), salt);'''

# Shared by Body and Lock. Only these dye ranges need both the painted
# arch and the short cards above it. 03 already has a silver ground.
ARCHES = '''
        bool coolArch = Mode == 3 && (Model == 1 || Model == 4 || Model == 11 || Model == 21);
        bool darkArch = coolArch || (Mode == 2 && Model == 11) || (Mode == 1 && Model == 12)
                     || (Mode == 3 && (Model == 5 || Model == 13 || Model == 18))
                     || ((Mode == 2 || Mode == 3) && (Model == 16 || Model == 20 || Model == 24))
                     || ((Mode == 1 || Mode == 3) && Model == 23);'''

LOCK = PIGMENT + ARCHES + '''
        // The brow lane has its own painted backing and short strands.
        bool brow = shortLane > 0 && Atlas.y >= 3584. / 4096.;
        if (brow && Mode >= 1 && Mode <= 3) {
            // A brow stays darker than the length of a lock. Keep the old
            // highlight and vary the short strands without tinting the lid.
            bool silverBrow = Model == 3 || Model == 19;
            float3 dye = Mode == 3 ? float3(.136,.129,.117) : (Mode == 1 ? .86 * pigment : pigment);
            float grain = clamp(.76 + .24 * sqrt(max(0,tone) / .06), .78, 1.24);
            if (darkArch || (Mode == 3 && Model == 3)) {
                // These sparse cards lie over painted strokes. Carry some
                // pigment through the silver and taper along the brow lane.
                dye = float3(.226,.224,.210);
                if (Model == 3) dye = float3(.272,.269,.251);
                if (Model == 5) dye = .52 * float3(.39,.46,.55); // keep the fitted brow
                if (coolArch) dye = .60 * silverTone;
                if (Model == 16) dye = .69 * silverTone;
                if (Model == 18) dye = float3(.417,.362,.305);
                if (Model == 20) dye = float3(.256,.255,.248);
                if (Model == 24) dye = float3(.283,.268,.243);
                if (Mode == 2) dye = float3(.160,.076,.043);
                if (Mode == 1) dye = .86 * pigment;
                float taper = 1-.17*smoothstep(.935,.997,Atlas.y);
                c = lerp(c,dye * grain * taper,.94);
            }
            else if (silverBrow) {
                // Warm chestnut over 03's fine silver rim.
                if (Model == 3 && Mode == 2) dye = float3(.117,.049,.026);
                c = lerp(c, dye * grain, Mode == 3 ? .78 : .95);
            }
            else if (Model == 9 || (Mode == 3 && shaded)) {
                // 09's fitted TipTone is .34. Normalise it here as on the
                // beard, retaining the depth and the ratio of root to tip.
                if (Model == 9) shade /= max(.45, Tip);
                if (Mode == 3) dye = .34 * silverTone;
                c = lerp(c, dye * grain, Model == 9 ? .92 : .63);
            }
            else if (Mode == 2 || Mode == 3)
                c = lerp(c, dye * grain, Mode == 2 ? .57 : .24);
        }
        if (Mode >= 1 && Mode <= 3 && !brow) {
            float value = clamp(.72 + .28 * sqrt(max(tone, 0) / .06), .85, 1.21);
            c = value * pigment;
            // Keep 06's original softer black where the lip cards meet the painted whiskers.
            if (Model == 6 && Mode == 1 && whisker > 0) c *= 1.55;
            if (Mode == 3) {
                // Strand IDs average towards .5 in smaller mips. Preserve
                // a lock's share of silver as individual strands disappear.
                // 09's moustache and fine temple strands sit in the short lanes
                // below the beard in the atlas. Keep the lighter goatee as is.
                if (Model == 9 && shortLane > 0 && Atlas.y >= .5) silverLift = .20;
                // 11 uses the whisker lane only at the temples. The next
                // lane also carries nape wisps, so leave its share alone.
                if (Model == 11 && whisker > 0) silverLift += .25;
                // 24's head and beard share lanes. The locks under the brim
                // have dark vertex dye (about .035 vs .12 on the beard).
                if (Model == 24) silverLift = .235 * (1-smoothstep(.05,.083,tone));
                float silver = min(.78, .17 + .36 * Share + .19 * smoothstep(.025, .155, tone) + silverLift);
                float strand = smoothstep(-.06, .06, silver - id);
                float detail = (Model == 5 ? .80 : .64) * (1 - smoothstep(1.5, 8., lockSpan));
                detail *= (1 - GreyBlend * whisker) * (1 - LockGrey * (1 - shortLane));
                float fraction = lerp(silver, strand, detail);
                // Deepen 05's dark roots along the artist's strand length.
                // Filter the contrast with the same fraction as the dye.
                if (Model == 5) shade *= 1 - .38 * (1-fraction) * (1-smoothstep(.02,.32,Hrt.r));
                c = lerp(c, silverTone, fraction);
            }
            // Retain the original root-to-tip ratio, even on 09's dark beard.
            shade /= max(.45, Tip);
        }'''

# Body and Face include painted hair under the cards. The complexion and
# collar repairs can legitimately reclassify some of it as skin. Work from
# the original hair painter's paired MSK and ORM signature, after those fits.
# Each row gives eye centre in bind cm and (bed luminance, card gain, silver
# fraction) for head, moustache and beard. The last two default to the head.
# Use the same dry pigments and mean silver as the locks at a distance.
BEDS = {
    1: ((0.7097, 11.6699, 165.0851), (0.0095, 0.4027, 0.1944)),
    2: ((1.0394, 6.2290, 153.9061), (0.0103, 0.4034, 0.2041)),
    3: ((1.1802, 15.8302, 155.7570), (0.0965, 0.4808, 0.5361), (0.0733, 0.4425, 0.4874), (0.0642, 0.4587, 0.5042)),
    4: ((-0.0143, 8.1111, 152.2564), (0.0103, 0.4078, 0.2060)),
    5: ((-0.0088, 11.1155, 147.2644), (0.0103, 0.4056, 0.1989)),
    6: ((0.0818, 7.2486, 161.7261), (0.0084, 0.3953, 0.1999), (0.0094, 0.3591, 0.1835), (0.0094, 0.3591, 0.1835)),
    7: ((1.9986, 7.8769, 150.7442), (0.0103, 0.4041, 0.2066)),
    8: ((0.5815, 13.5629, 157.1447), (0.0140, 0.4108, 0.3381), (0.0251, 0.2271, 0.2220), (0.0388, 0.2544, 0.2403)),
    9: ((-0.3500, 8.0143, 167.9869), (0.0118, 0.3031, 0.1569), (0.0358, 0.3097, 0.2137), (0.0440, 0.3761, 0.3041)),
    10: ((0.8744, 7.4121, 150.5398), (0.0103, 0.4004, 0.2015)),
    11: ((-0.1181, 10.2740, 166.3496), (0.0092, 0.4027, 0.1917)),
    12: ((-3.4346, 5.7568, 153.9629), (0.0498, 0.4853, 0.4198)),
    13: ((-1.8421, 7.4549, 153.8579), (0.0040, 0.4034, 0.2002)),
    14: ((-0.2570, 10.6596, 154.5535), (0.1949, 0.5052, 0.3759), (0.2246, 0.4911, 0.3655), (0.2246, 0.5022, 0.3740)),
    15: ((-0.0195, 7.7838, 163.1111), (0.0238, 0.4535, 0.4169)),
    16: ((0.1191, 8.6355, 165.3201), (0.0040, 0.4056, 0.2051)),
    17: ((1.0322, 7.1038, 146.9990), (0.0442, 0.4543, 0.4065)),
    18: ((0.4106, 7.5933, 145.4552), (0.0222, 0.4631, 0.4196)),
    19: ((-1.8531, 9.8857, 152.2494), (0.3033, 0.5184, 0.5711), (0.3496, 0.5081, 0.3782), (0.3494, 0.5192, 0.3868)),
    20: ((0.8494, 9.9097, 166.2665), (0.0040, 0.3997, 0.2017)),
    21: ((-0.4565, 8.0552, 154.5702), (0.0040, 0.4078, 0.2068)),
    22: ((0.1129, 8.6329, 162.6547), (0.1564, 0.5015, 0.4390), (0.0435, 0.4152, 0.3349), (0.0537, 0.4285, 0.3779)),
    23: ((-0.1166, 6.7832, 162.8298), (0.0040, 0.4204, 0.2144)),
    24: ((-1.1592, 6.6184, 167.0429), (0.0119, 0.3931, 0.1961), (0.0384, 0.4122, 0.3025), (0.0466, 0.4543, 0.3758)),
}


# 17. Grey roots visible between the straw brim and the temple.
BRIM = '''
        if (Model == 17 && (Mode == 1 || Mode == 2) && Rest.y > 1.25 && Rest.z > 143.8 && Rest.z < 155.4) {
            float temple = smoothstep(5.84,6.28,abs(Rest.x-1.0322));
            float rim = max(smoothstep(149.82,150.22,Rest.z),
                            smoothstep(149.30,149.65,Rest.z) * (1-smoothstep(7.05,7.65,Rest.y)));
            float place = max(temple,rim) * smoothstep(1.25,2.15,Rest.y)
                        * (1-smoothstep(10,10.65,length(Rest.xy))) * smoothstep(143.8,144.6,Rest.z)
                        * (1-smoothstep(154.85,155.4,Rest.z));
            float hair17 = smoothstep(.61,.76,min(DetailMSK.b,1-DetailMSK.r))
                         * smoothstep(.735,.805,DetailORM.g) * (1-smoothstep(.655,.735,DetailORM.r));
            float2 tint17 = DetailD.gb / max(.001,DetailD.r);
            float cool17 = smoothstep(.675,.74,tint17.x) * smoothstep(.50,.575,tint17.y)
                         * (1-smoothstep(1.04,1.12,tint17.x));
            // The left temple (+X) has smoother roots on Body. Keep the dark
            // gaps, the warmer border and the same coarse and material guards.
            float3 left17 = 1 - smoothstep(float3(.55,.90,1.05),float3(.85,1.10,1.30),
                                            abs(Rest-float3(7.65,4.60,147.70)));
            float strand17 = left17.x * left17.y * left17.z * smoothstep(.68,.73,min(DetailMSK.b,1-DetailMSK.r))
                           * smoothstep(.54,.58,DetailORM.g) * (1-smoothstep(.76,.81,DetailORM.r))
                           * smoothstep(.70,.73,tint17.x) * smoothstep(.014,.025,dot(DetailD,float3(.21,.72,.07)));
            hair17 = max(hair17,strand17);
            float2 coarse17 = Source.gb / max(.001,Source.r);
            float support17 = smoothstep(.30,.57,min(Raw.b,1-Raw.r))
                            * smoothstep(.57,.68,coarse17.x) * smoothstep(.365,.48,coarse17.y);
            // Face inherits solid Hemp_CLS with Cloth disabled. Allow its right temple only.
            bool face17 = Hemp > .999 && all(abs(Rest-float3(-6.3,6.4,146.8)) < float3(1.2,2.7,2.5));
            float safe17 = (face17 ? 1 : 1-smoothstep(.001,.01,Hemp))
                         * (1-smoothstep(0,.02,max(max(Raw.g,Orm.b),max(DetailMSK.g,DetailORM.b))));
            // Full-blue hair under the hat has a smoother highlight than the mixed
            // temple paint. Match the cards' low reflectance there as well.
            float cap17 = smoothstep(.87,.96,min(DetailMSK.b,1-DetailMSK.r))
                        * smoothstep(.535,.60,DetailORM.g) * (1-smoothstep(.64,.74,DetailORM.r))
                        * smoothstep(.55,.76,min(Raw.b,1-Raw.r)) * smoothstep(149.84,150.18,Rest.z);
            w = max(w, place * max(cap17, hair17 * cool17 * support17) * safe17);
        }
'''

# Cool and dark painted strokes below the brow cards. Keep skin shading.
BROWS = '''
            if (Model == 19 && clean > 0 && Rest.z > 154.35 && Rest.z < 156.18) {
                float a = abs(Rest.x + 2.25);
                float zone = smoothstep(1.8,2.25,a) * (1-smoothstep(5.8,6.2,a)) * smoothstep(9.9,10.5,Rest.y)
                           * smoothstep(154.35,154.65,Rest.z) * (1-smoothstep(155.95,156.18,Rest.z));
                float silver = smoothstep(.62,.705,gr0) * smoothstep(.50,.62,br0)
                             * smoothstep(.52,.62,gr) * smoothstep(.365,.50,br);
                float amount = zone * silver * clean * (1-smoothstep(.82,.90,max(Raw.r,DetailMSK.r)))
                             * smoothstep(.046,.105,dot(DetailD,float3(.21,.72,.07)));
                float3 glaze = Mode == 2 ? float3(.33,.195,.138) : float3(.165,.16,.155);
                if (Mode == 3) glaze = float3(.50,.485,.47);
                if (amount > 0) return float4(C * lerp(1,glaze,.945 * amount),0);
            }
            // 03's +X tip carries nearly full skin red, including the silver
            // above its cards. Follow the rising rim in bind cm and require
            // cool pigment at both scales. Exclude the blue hemp band above.
            if (Mode != 3 && Model == 3 && clean > 0 && Rest.z > 156.42 && Rest.z < 158.43) {
                float x = Rest.x;
                float right = smoothstep(-4.12,-3.72,x) * (1-smoothstep(-3.02,-2.50,x))
                            * smoothstep(157.36,157.62,Rest.z) * smoothstep(.05,.18,DetailMSK.b);
                float rise = Rest.z - (155.55 + .35*x);
                // The last cool strokes curl back under the chestnut cards.
                float curl = Mode == 2 ? smoothstep(4.95,5.85,x) * smoothstep(.41,.49,br0)
                           * smoothstep(.12,.26,DetailD.r) : 0;
                float left = smoothstep(3.84,4.82,x) * (1-smoothstep(6.67+.13*curl,7.34,x))
                           * smoothstep(-.32,.03,rise+.37*curl) * (1-smoothstep(.58,.91,rise));
                float zone = max(right,left) * smoothstep(17.08,17.52,Rest.y)
                           * smoothstep(156.8,157.03,Rest.z) * (1-smoothstep(158.28,158.43,Rest.z));
                float silver = smoothstep(.53,.625,gr0) * smoothstep(.391,.494,br0)
                             * smoothstep(.46,.55,gr) * smoothstep(.315,.415,br);
                // A thin brighter stroke continues towards the nose on +X.
                // Its warm edge crosses full skin red. Only take the pale
                // fibres along the ridge, clear of the lid and its crease.
                float stroke = smoothstep(2.78,3.42,x) * (1-smoothstep(4.63,5.13,x))
                             * smoothstep(-.23,-.03,rise) * (1-smoothstep(.35,.56,rise))
                             * smoothstep(156.42,156.66,Rest.z) * smoothstep(18.1,18.36,Rest.y)
                             * smoothstep(.50,.59,gr0) * smoothstep(.342,.425,br0)
                             * smoothstep(.42,.49,gr) * smoothstep(.26,.33,br) * smoothstep(.43,.74,DetailD.r);
                float amount = max(zone * silver,.84 * stroke) * clean * smoothstep(.027,.059,dot(DetailD,float3(.21,.72,.07)))
                             * (1-smoothstep(.70,.78,DetailORM.g)) * (1-smoothstep(.73,.86,br0));
                float3 glaze = Mode == 2 ? float3(.49,.27,.17) : float3(.32,.225,.175);
                if (amount > 0) return float4(C * lerp(1,glaze,.96 * amount),0);
            }
            // 09 has dark brown paint beneath the sparse brow cards.
            if (clean > 0 && Model == 9 && Mode != 2) {
                float a = abs(q.x);
                float crest = 169.38 + .64 * smoothstep(.8,5.55,a);
                float zone = smoothstep(1.03,1.54,a) * (1-smoothstep(5.77,6.25,a))
                           * smoothstep(7.95,8.67,Rest.y)
                           * (1-smoothstep(.20,.59,abs(Rest.z-crest)));
                float3 L = float3(.21,.72,.07);
                float dark = 1-smoothstep(.044,.098,max(dot(DetailD,L),dot(Source,L)));
                float amount = zone * clean * dark * (1-smoothstep(.65,.74,DetailORM.g));
                float y = dot(C,L);
                float grey = .033+.61*y;
                float3 hair = Mode == 1 ? y * float3(.75,.67,.62) : grey * float3(.98,1,1.01);
                if (amount > 0) return float4(lerp(C,hair,.90*amount),0);
            }
            // The opposite arches can be full skin red and almost full
            // hair blue. Follow the painted ridges in bind cm. Require
            // dark strokes at both scales, clear of the eyes and lids.
            if (clean > 0 && darkArch) {
                float a = abs(q.x);
                float crest = 155.53 + .36*smoothstep(1.25,3.7,a);
                float span = 4.58, front = 7.57, width = .40, ao = .88;
                float above = smoothstep(1.04,1.32,q.z);
                if (Model == 1 || Model == 4 || Model == 5 || Model == 12 || Model == 20 || Model == 23) {
                    // Heights above eye centre at 1.45 and 4.30 cm from
                    // the middle, plus the measured difference per side.
                    float3 ridge = float3(1.67,2.15,.09);
                    front = eye.y + .45;
                    span = 4.38;
                    width = .34;
                    if (Model == 1) {
                        ridge = float3(1.57,2.13,-.10);
                        span = 5.30;
                        width = .58;
                        ao = .85;
                        front = eye.y + 2.45 - 2.1*smoothstep(2.6,6.15,a);
                        if (q.x < 0) above *= smoothstep(1.6,1.9,a);
                    }
                    if (Model == 4) {
                        // The inner end is below the usual lid clearance.
                        // Require the forward slope of the ridge there.
                        ridge = float3(.82,1.60,.045);
                        span = 4.46;
                        ao = .77;
                        front = eye.y + 2.02 - 1.45*smoothstep(2.55,4.5,a);
                        above = smoothstep(.57,.80,q.z);
                    }
                    if (Model == 12) {
                        // The -X strokes sit higher through the middle
                        // and carry full skin red. Both ends turn down.
                        ridge = float3(1.57,2.01-.20*smoothstep(4.35,5.15,a),0);
                        if (q.x < 0) ridge.y += .15*(1-smoothstep(3,4,a));
                        span = 4.55;
                        width = .42;
                        ao = .87;
                    }
                    if (Model == 20) {
                        ridge = float3(1.34,1.96,.065);
                        span = 5.75;
                        width = .73;
                        ao = .79;
                        above = smoothstep(.90,1.21,q.z);
                    }
                    if (Model == 23) {
                        ridge = float3(1.53,2.16,.17*smoothstep(1.84,3.72,a)-.08);
                        span = 4.51;
                        width = .45;
                        ao = .82;
                    }
                    crest = eye.z + lerp(ridge.x,ridge.y,saturate((a-1.45)/2.85)) + ridge.z*sign(q.x);
                }
                if (Model == 11) {
                    // The paint rises symmetrically about bind X=0. The
                    // inner strokes sit ahead of a dark upper lid crease.
                    a = abs(Rest.x);
                    crest = min(168.38,166.82+.32*a);
                    span = 5.20;
                    front = 12.33-2.25*smoothstep(3.45,6.1,a);
                    width = .53;
                    ao = .76;
                    above = smoothstep(.55,.88,q.z);
                }
                if (Model == 16) {
                    // The arch rises from just .4 cm above eye centre. At
                    // the inner end the ridge projects ahead of the lid.
                    crest = eye.z + min(1.93,.40+.44*(a-1.45)+.10*sign(q.x));
                    span = 5.23;
                    front = eye.y + 2.43 - 2.72*smoothstep(2.55,5.48,a);
                    width = .46;
                    ao = .83;
                    above = smoothstep(.28,.54,q.z);
                    if (q.x < 0) above *= smoothstep(1.32,1.70,a);
                }
                if (Model == 18) {
                    crest = q.x < 0 ? 147.26 + .22*smoothstep(2,4.6,a)
                                    : 147.21 + .64*smoothstep(1.12,3.18,a);
                    span = 3.99;
                    front = 8.05;
                    width = .44;
                    ao = .85;
                }
                if (Model == 21) {
                    // The -X tail recedes onto Body. The opposite tail
                    // falls farther. Both still have blue in the fine mask.
                    float recess = q.x < 0 ? smoothstep(4.15,5.4,a) : 0;
                    crest = eye.z + 2.11 + .24*smoothstep(1.5,3.35,a) - .08*sign(q.x)
                          - (q.x < 0 ? .16 : .48)*smoothstep(4.6,6,a);
                    span = 5.30;
                    front = eye.y + .45 - 1.25*recess;
                    ao = .84 - .24*recess;
                    above *= smoothstep(.10,.25,DetailMSK.b);
                }
                if (Model == 24) {
                    crest = 168.23 + .222*min(a,5.35) - (q.x < 0 ? .07 : 0);
                    span = q.x < 0 ? 5.11 : 5.84;
                    front = 6.75;
                    width = .68;
                }
                float zone = smoothstep(.91,1.54,a) * (1-smoothstep(span,span+.94,a))
                           * smoothstep(front,front+.63,Rest.y) * above
                           * (1-smoothstep(.30*width,width,abs(Rest.z-crest)));
                float3 L = float3(.21,.72,.07);
                float dark = 1-smoothstep(.049,Model == 23 ? .108 : .128,max(dot(DetailD,L),dot(Source,L)));
                float amount = clean * zone * dark * smoothstep(ao,ao+.05,DetailORM.r)
                             * (1-smoothstep(Model == 21 ? .69 : .65,.74,DetailORM.g));
                // Retain the brush texture through the middle of the arch.
                // A flat grey floor loses it in the shade of 18's fringe.
                float value = sqrt(max(0,dot(C,L)));
                // Dense backing can fall below .003 in the centre.
                // Lift those strokes more gently towards the bright edges.
                if (Model == 1 || Model == 11 || Model == 20) value *= 2.05/(1+4.6*value);
                float3 tint = coolArch || Model == 5 || Model == 16 ? float3(.94,1,1.08) : float3(1.055,1,.94);
                float3 hair = (.016+.36*value) * tint;
                if (Model == 18) {
                    amount *= smoothstep(146.94,147.20,Rest.z) * (1-smoothstep(.43,.50,gr0));
                    hair = (.024+.60*value) * float3(1.23,1,.81);
                }
                if (Mode == 2) hair = (.012+.20*value) * float3(1.72,.86,.51);
                if (Mode == 1) hair = dot(C,L) * float3(.72,.65,.60);
                if (amount > 0) return float4(lerp(C,hair,.90*amount),0);
            }
            // 20 and 23 have a smoother strip of dark paint between the
            // temple cards and the headwrap. Exclude both wraps and warm
            // skin. Use the same root colour and shading as the full bed.
            if (clean > 0 && ((Model == 20 && Mode != 1) || (Model == 23 && Mode == 3))) {
                float place = smoothstep(5.9,6.48,abs(q.x)) * (1-smoothstep(2.,2.65,abs(q.z)))
                            * smoothstep(3.,3.7,Rest.y) * (1-smoothstep(7.35,8.2,Rest.y));
                float root = smoothstep(.78,.93,min(DetailMSK.b,1-DetailMSK.r))
                           * smoothstep(.65,.81,min(Raw.b,1-Raw.r))
                           * smoothstep(.55,.605,DetailORM.g) * (1-smoothstep(.84,.90,DetailORM.r));
                float colour = smoothstep(.46,.63,min(gr0,gr)) * smoothstep(.34,.54,min(br0,br))
                             * (1-smoothstep(.98,1.34,max(br0,br))) * (1-smoothstep(.016,.04,max(DetailD.r,Source.r)));
                w = max(w, .75 * clean * place * root * colour);
            }
'''

# 14. The lowered brows have no cards. The beard has its own fitted paint.
LANTERN_MAKER = '''
            if (Model == 14 && clean > 0) {
                float ax = abs(Rest.x), z = Rest.z;
                // r14.BROW moves the pad and r14.Hair removes the cards on all three meshes.
                // This is delivered colour. The brow paint itself often carries skin red.
                if (z > 156.08 && z < 157.98) {
                    float front = Rest.y + .88 * max(0, ax - 4.7);
                    float shape = smoothstep(1.54,1.88,ax) * (1 - smoothstep(6.24,6.78,ax))
                                * smoothstep(12.52,13.04,front) * smoothstep(156.08,156.34,z)
                                * (1 - smoothstep(157.76,157.98,z));
                    float light = dot(Source, float3(.21,.72,.07));
                    // The rim has a warmer ground than the centres. Test both samples
                    // so the highlight stays continuous down to the outer tip.
                    float silver = smoothstep(.58,.685,gr) * smoothstep(.385,.537,br)
                                 * (1 - smoothstep(1.08,1.22,gr)) * smoothstep(.018,.044,light);
                    float amount = clean * shape * silver * (1 - smoothstep(.855,.94,max(Raw.r,DetailMSK.r)));
                    amount *= smoothstep(.58,.665,gr0) * smoothstep(.395,.49,br0);
                    // Glaze the painted silver strands, retaining the darker gaps between them.
                    float3 glaze = Mode == 2 ? float3(.34,.19,.126) : float3(.165,.16,.15);
                    if (Mode == 3) glaze = float3(.425,.41,.395);
                    if (amount > 0) return float4(C * lerp(1, glaze, .97 * amount), 0);
                }
                // The silver forehead fringe is on Body. Mixed roots have little or no
                // skin red even on the warm side, so bound the dye above the hairline
                // in bind cm as well as testing the finest resident colour and masks.
                if ((Mode == 1 || Mode == 2) && ax < 4.2 && Rest.y > 8.5 && z > 161 && z < 163.5) {
                    float x = Rest.x;
                    float left14 = 161.54 + .15 * clamp(-x - .92, 0, 1.45) + .07 * smoothstep(-.86, -.26, x);
                    float right14 = min(162.00, 161.25 + .76*x) + .55 * saturate((x - 1.70) / .85)
                                  - .36 * saturate(x - 2.98);
                    float line14 = lerp(left14, right14, smoothstep(0, .075, x));
                    float place = smoothstep(line14, line14 + .04, z) * (1 - smoothstep(3.65, 4.2, ax))
                                * smoothstep(8.5, 9.3, Rest.y) * (1 - smoothstep(163.05, 163.5, z));
                    float root = smoothstep(.08, .33, min(DetailMSK.b, 1 - DetailMSK.r))
                               * smoothstep(.66, .75, DetailORM.g) * (1 - smoothstep(.87, .96, DetailORM.r));
                    float cool = smoothstep(.60, .70, gr0) * smoothstep(.42, .54, br0)
                               * smoothstep(.48, .61, gr) * smoothstep(.30, .415, br);
                    w = max(w, clean * place * root * cool);
                }
                // r14.HAIR mixes skin * (.30,.135,.078) and fibre * (.33,.325,.305).
                // Replace only the fibre summand. Guard its third component in case the fit changes.
                // Skip the partial perimeter and the lip. No second recolouring of this output.
                if (Rest.y >= 9.5 && ax < 8 && z > 132 && z <= 150.8 && gr >= .70 && gr0 >= .67 && br0 > .45 &&
                    min(Raw.b,DetailMSK.b) >= .35 && max(Raw.r,DetailMSK.r) < .65) {
                    float fibre = (C.g - .45*C.r) / (.325 - .45*.33);
                    float skin = (C.r - .33*fibre) / .30;
                    if (fibre > .005 && fibre <= 1.451 && skin >= -.002 && skin <= 1.0 &&
                        abs(C.b - (.078*skin + .305*fibre)) < .0006) {
                        float3 colour = Mode == 3 ? lerp(pigment, float3(.46,.455,.425), chin.z) : pigment;
                        float3 strand = max(0, C - fibre * float3(.33,.325,.305)) + fibre * (.50/.90) * colour;
                        return float4(lerp(C, strand, clean), clean * saturate(1 - skin));
                    }
                }
            }
'''

# Three original pigments meet the skin on the coated chart.
MIXED_ROOTS = '''
                // Mixed roots. Require the painted AO/roughness ramp or stricter cool hair colour
                // in both a hair-heavy mixed texel and a corresponding detailed mask sample.
                float h = min(Raw.b, 1 - Raw.r);
                float2 expected = float2(255 - 150 * Raw.b, 150 + 100 * Raw.b) / 255.;
                float2 errorRG = abs(Orm.rg - expected);
                float signature = 1 - smoothstep(.025,.085,max(errorRG.x,errorRG.y));
                float painted = signature * smoothstep(.60,.80,h) * smoothstep(.60,.70,gr) * smoothstep(.41,.55,br);
                float mixed = smoothstep(.665,.87,h) * smoothstep(.71,.82,gr) * smoothstep(.51,.64,br)
                            * smoothstep(.67,.78,Orm.g) * (1 - smoothstep(.73,.84,Orm.r));
                float beard = smoothstep(3,4,-q.z) * smoothstep(-5,-3.4,q.y)
                            * (1 - smoothstep(6,7.5,abs(q.x))) * (1 - smoothstep(18,20,-q.z));
                float side = smoothstep(5.8,6.25,abs(q.x)) * (1 - smoothstep(9.8,11,abs(q.x)))
                           * (1 - smoothstep(8,10,abs(q.z)));
                if (Model == 3 || Model == 19) side *= smoothstep(-1.8,-1,q.y); // outside the hat
                if (Model == 22) side *= smoothstep(-6,-5,q.y); // outside the collar
                float edge = max(beard,side) * max(painted,mixed);
                if (Model == 19) {
                    // Pale tip on the Body chart has strong blue and the older roughness.
                    float tip = (1 - smoothstep(.72,1.05,abs(Rest.x+2))) * smoothstep(12.1,12.5,Rest.y)
                              * smoothstep(137,137.45,Rest.z) * (1 - smoothstep(138.95,139.45,Rest.z));
                    edge = max(edge, tip * smoothstep(.70,.88,h) * smoothstep(.74,.83,gr) * smoothstep(.57,.67,br));
                }
                edge *= smoothstep(.55,.60,gr0) * smoothstep(.36,.41,br0);
                w = max(w, clean * edge * smoothstep(.60,.71,min(DetailMSK.b,1 - DetailMSK.r)));
                // Above 03's band the neutral paint continues past the blue hair mask. Keep the hemp.
                if (Model == 3 && Rest.z > 163.5 && Rest.z < 166.75) {
                    float rim = smoothstep(163.5,164,Rest.z) * (1-smoothstep(166.2,166.75,Rest.z))
                              * smoothstep(2,3,Rest.y);
                    float silverRim = smoothstep(.64,.77,gr0) * smoothstep(.51,.63,br0);
                    float bareRim = (1-smoothstep(.004,.01,Hemp)) * (1-smoothstep(0,.02,DetailMSK.r));
                    w = max(w, clean * bareRim * rim * silverRim);
                }
'''

# 22. Follow the peak of the original forehead paint.
ATTENDANT = '''
                // 22's painted temple crosses both charts. The central silver fringe is on
                // Body with much higher AO than a full hair bed. Use the finest resident MSK,
                // colour and roughness together. Leave the underlying skin and brows alone.
                if (Model == 22 && Rest.z > 165.1 && Rest.z < 171.45 && Rest.y > 3.4) {
                    float ax = abs(q.x);
                    // Trace the asymmetric peak, even when streaming leaves only coarse detail.
                    float bend22 = max(0,ax-3.95);
                    float line22 = 169.15 + .89*smoothstep(.01,1.32,q.x)
                                 - .13*max(0,ax-2.1) - .93*bend22*bend22;
                    float arc = max(smoothstep(line22-.10,line22+.13,Rest.z),smoothstep(5.50,5.87,ax))
                              * smoothstep(165.1,165.55,Rest.z);
                    arc *= smoothstep(3.4,4.2,Rest.y) * (1-smoothstep(7.1,7.7,ax))
                         * (1-smoothstep(170.75,171.45,Rest.z));
                    float fine22 = min(DetailMSK.b,1-DetailMSK.r);
                    float root22 = smoothstep(.16,.45,fine22) * smoothstep(.58,.66,DetailORM.g)
                                 * (1-smoothstep(.54,.68,DetailMSK.r));
                    float cool22 = smoothstep(.616,.69,gr0) * smoothstep(.422,.53,br0)
                                 * smoothstep(.54,.62,gr) * smoothstep(.345,.43,br);
                    w = max(w,clean * arc * root22 * cool22 * (.68 + .32*fine22));
                }
'''

# 19. Separate silver from the warm ground at the chin.
MENDER = '''
                if (Model == 19 && Rest.z > 137.9 && Rest.z < 146.85) {
                    // 19 has silver mixed into the warm ground at the outer edge of the chin.
                    // Body uses 4k D/ORM versus 2k MSK. Infer fine coverage only where the
                    // two independent ORM channels agree and MSK corroborates a mixed edge.
                    float aoFur = saturate((1-DetailORM.r)*255./150.);
                    float fine = (1-smoothstep(140.6,141.2,Rest.z)) * smoothstep(.25,.4,DetailMSK.b)
                               * (1-smoothstep(.21,.34,abs(aoFur-DetailMSK.b)))
                               * (1-smoothstep(.012,.036,abs(DetailORM.g-(150+100*aoFur)/255.)));
                    fur19 = lerp(DetailMSK.b,aoFur,fine);
                    float2 dev = abs(DetailORM.rg - float2(255-150*fur19,150+100*fur19)/255.);
                    float err = max(max(dev.x,dev.y),abs(DetailMSK.r+DetailMSK.b-1));
                    float hueError = max(abs(gr0-(.432+.48*fur19)),abs(br0-(.24+.54*fur19)));
                    float dx = abs(Rest.x+2.35);
                    float jaw = smoothstep(137.9,138.75,Rest.z) * (1-smoothstep(146.5,146.85,Rest.z))
                              * smoothstep(7.8,8.7,Rest.y) * (1-smoothstep(5.4,6,dx));
                    float lipGuard = (1-smoothstep(2.75,3.15,dx)) * smoothstep(142.35,142.70,Rest.z)
                                   * (1-smoothstep(144.96,145.27,Rest.z));
                    float match19 = clean * jaw * (1-lipGuard) * (1-smoothstep(.025,.055,err))
                                  * (1-smoothstep(.045,.08,hueError)) * smoothstep(.30,.49,fur19)
                                  * smoothstep(.53,.61,gr0) * smoothstep(.335,.43,br0);
                    beardMix19 = match19 * (1-smoothstep(.68,.80,fur19));
                    w = max(w, match19 * fur19);
                    // Separate Body chart. The last 0.8 cm of the tip has the older ORM.
                    float goatee = (1-smoothstep(.64,.86,abs(Rest.x+2))) * smoothstep(12.55,12.81,Rest.y)
                                 * smoothstep(138.3,138.6,Rest.z) * (1-smoothstep(139.46,139.75,Rest.z));
                    goatee *= clean * smoothstep(.30,.54,DetailMSK.b) * (1-smoothstep(.36,.47,DetailMSK.r))
                            * smoothstep(.82,.88,gr0) * smoothstep(.68,.75,br0)
                            * smoothstep(.15,.23,dot(DetailD,float3(.21,.72,.07)));
                    w = max(w,goatee);
                }
'''


def beds():
    lines = ['''
        if (Mode < 1 || Mode > 3 || Model < 1 || Model > 24) return float4(C, 0);
        // hair_maps.bake paints full beds blue with ORM (105,250,0).
        // Reject warm skin and require the same protection at the finest
        // resident mip. The ordinary sample alone can leak across a lip.
        float w = smoothstep(.70, .91, min(Raw.b, 1 - Raw.r))
                * smoothstep(.83, .91, Orm.g) * (1 - smoothstep(.54, .64, Orm.r))
                * (1 - smoothstep(0, .02, max(Raw.g, Orm.b)))
                * smoothstep(.58, .66, Source.g / max(.001, Source.r));
        w *= smoothstep(.70, .84, min(DetailMSK.b, 1 - DetailMSK.r))
           * (1 - smoothstep(0, .02, max(DetailMSK.g, DetailORM.b)));
        ''' + BRIM + ARCHES + '''
        bool painted = Model == 14 || Model == 19 || (Mode != 3 && (Model == 3 || Model == 22))
                    || (Model == 9 && Mode != 2) || darkArch;
        if (w <= 0 && !painted) return float4(C, 0);
        float3 eye = 0, head = 0, lip = 0, chin = 0;''']
    for model, (eye, head, *beard) in BEDS.items():
        lower = f'lip = float3{beard[0]}; chin = float3{beard[1]};' if beard else 'lip = chin = head;'
        lines.append(f'if (Model == {model}) {{ eye = float3{eye}; head = float3{head}; {lower} }}')
    return '\n'.join(lines) + PIGMENT + '''
        float3 q = Rest - eye;
        float temple = 0, beardMix19 = 0, fur19 = 0;
        if (painted) {
            float gr = Source.g / max(.001, Source.r), br = Source.b / max(.001, Source.r);
            float gr0 = DetailD.g / max(.001, DetailD.r), br0 = DetailD.b / max(.001, DetailD.r);
            float clean = 1 - smoothstep(0, .02, max(max(Raw.g, Orm.b), max(DetailMSK.g, DetailORM.b)));
            ''' + BROWS + LANTERN_MAKER + '''
            // At the shoulder lens the headcloth or cap mixes into the
            // temple paint. 01's loose locks here are trimmed by r01.
            // Recover only a full hair bed corroborated by the coarse mip.
            if ((Model == 1 || Model == 11) && Mode == 3) {
                temple = smoothstep(5.85,6.45,abs(q.x)) * smoothstep(2.5,4.5,Rest.y)
                       * (1-smoothstep(2.35,3.35,abs(q.z)));
                float bed = smoothstep(.90,.98,min(DetailMSK.b,1-DetailMSK.r))
                          * smoothstep(.92,.97,DetailORM.g) * (1-smoothstep(.45,.52,DetailORM.r))
                          * smoothstep(.68,.76,gr0);
                // 01's crop is warmer, especially where the mip includes cheek.
                float coarseHue = Model == 1 ? smoothstep(.48,.60,gr) : smoothstep(.59,.70,gr);
                float support = smoothstep(.55,.75,min(Raw.b,1-Raw.r)) * smoothstep(.75,.84,Orm.g)
                              * (1-smoothstep(.58,.68,Orm.r)) * coarseHue;
                w = max(w, clean * temple * bed * support);
            }
            if (Mode != 3 && Model != 9 && !darkArch) {
                ''' + MIXED_ROOTS + ATTENDANT + MENDER + '''
            }
        }
        if (w <= 0) return float4(C, 0);
        if (q.z <= -23 || abs(q.x) >= 14 || (abs(q.x) < 5.8 && abs(q.z) < 2.4 && q.y > -3.5))
            return float4(C, 0);
        // The mender has dark hair at the nape.
        if (Model == 19) head.x = lerp(.086, head.x, smoothstep(-8, -6, q.y));
        float lower = smoothstep(-4, -3, q.y) * smoothstep(3.5, 4.5, -q.z) * (1 - smoothstep(6, 7, abs(q.x)));
        float3 p = lerp(head, lerp(lip, chin, smoothstep(8.75, 10.25, -q.z)), lower);
        float3 L = float3(.21, .72, .07);
        float Y = max(.001, dot(Source, L));
        float grain = clamp(1 + .32 * log2(Y / max(.001, p.x)), .65, 1.35);
        float fit = clamp(dot(C, L) / Y, 0, 1.12);
        float3 target = p.y * pigment;
        if (Mode == 3) {
            // r09 trims the loose cards in front of the ears. Most of the
            // visible temple is this painted layer. Keep its strand variation.
            if (Model == 9) silverLift = .20 * (1-lower*smoothstep(8.75,10.25,-q.z));
            silverLift += .25 * temple;
            // r24 removes the sparse cards at the left ear. Give the exposed
            // roots and the bed under the brim the head's share of silver.
            if (Model == 24) silverLift = .235 * (1-lower);
            target = lerp(target, .40 * silverTone, min(.78,p.z + silverLift));
        }
        float3 bedColour = target * grain * fit;
        float3 combined = lerp(C,bedColour,w);
        if (beardMix19 > 0) {
            // Approximate original silver fraction per channel. Retain shading from the skin fit.
            float3 oldSilver = saturate(fur19 * DetailD.r * float3(1,.91,.785) / max(.001,DetailD));
            combined = lerp(combined, C * (1-oldSilver) + fur19 * bedColour, beardMix19);
        }
        return float4(combined,w);'''
