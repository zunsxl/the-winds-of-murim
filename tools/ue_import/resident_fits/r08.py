"""08 Dumpling cook."""
WRIST = '''
    // The posed chopstick wrist folds in two rings across its whole width. Light its back as one even bend.
    // s runs along the bind arm from the sleeve to the knuckles, a around it from the back of the hand, in cm and radians.
    static const float3 turns[190] = {
    {-.000,.000,.000}, {-.000,.000,.000}, {-.000,.000,.000}, {-.000,.000,.000}, {-.000,.000,.000}, {-.000,.000,.000}, {-.000,.000,.000}, {.000,.000,.000}, {.000,.000,.000}, {.000,.000,.000},
    {-.000,.000,.000}, {-.001,.003,.003}, {-.001,.007,.009}, {-.000,.003,.003}, {-.000,.002,.000}, {-.002,-.005,-.005}, {-.005,-.002,-.005}, {-.002,.008,.005}, {.000,.000,.000}, {.000,.000,.000},
    {-.000,.000,.000}, {-.002,.001,.005}, {-.006,.006,.019}, {-.003,.003,.010}, {-.002,.012,.023}, {.010,.004,.016}, {.005,.056,-.005}, {-.040,.089,.007}, {.000,.000,.000}, {.000,.000,.000},
    {.000,.007,.007}, {-.004,.050,.077}, {-.002,.037,.079}, {.011,.029,.039}, {.005,.026,.058}, {.059,.101,.046}, {.058,.209,.017}, {-.096,.076,-.059}, {-.000,.000,.000}, {.000,.000,.000},
    {.002,.014,.012}, {.026,.140,.144}, {.052,.120,.087}, {.069,.128,.085}, {.102,.280,.204}, {.159,.297,.178}, {.153,.421,.071}, {-.167,.086,-.091}, {-.000,.000,.000}, {.000,.000,.000},
    {.002,.008,.004}, {.085,.234,.148}, {.142,.345,.193}, {.070,.157,.110}, {.125,.301,.207}, {.093,.189,.073}, {.046,.438,-.027}, {-.084,.125,-.023}, {-.000,.000,.000}, {.000,.000,.000},
    {.001,.003,.002}, {.061,.182,.109}, {.137,.357,.176}, {.128,.248,.133}, {.073,.231,.105}, {.206,.347,.227}, {.182,.438,.100}, {-.055,.064,-.045}, {.000,.000,.000}, {.000,.000,.000},
    {.001,.006,.006}, {.063,.212,.185}, {.141,.309,.157}, {.175,.329,.167}, {.095,.357,.263}, {.202,.395,.198}, {.083,.502,-.036}, {-.259,-.014,-.107}, {-.000,-.000,-.000}, {.000,.000,.000},
    {-.000,.009,.012}, {.007,.109,.160}, {.095,.219,.172}, {.173,.337,.164}, {.146,.318,.194}, {.150,.341,.244}, {.217,.433,.100}, {-.534,-.139,-.200}, {.006,-.011,.004}, {.000,.000,.000},
    {-.008,.000,.011}, {-.004,.104,.162}, {.053,.178,.200}, {.107,.168,.109}, {.102,.188,.163}, {.101,.219,.170}, {.069,.415,-.007}, {-.431,-.240,.000}, {.074,-.115,.079}, {.000,.000,.000},
    {-.027,.001,.031}, {-.048,.131,.259}, {.081,.095,.102}, {.038,.053,.085}, {.042,.101,.101}, {.197,.171,.181}, {-.027,.246,.027}, {-.474,-.126,.006}, {.154,-.157,.068}, {.000,.000,.000},
    {-.015,.010,.025}, {-.077,-.002,.074}, {-.077,-.032,.047}, {-.100,-.124,-.111}, {-.076,-.012,.255}, {.003,-.002,-.052}, {.130,.417,-.008}, {-.451,-.282,.161}, {.564,-.391,.101}, {.000,.000,.000},
    {-.011,.007,.027}, {.027,.037,.039}, {-.170,-.040,-.168}, {-.221,-.210,-.086}, {-.213,.119,.018}, {-.101,-.414,.188}, {.035,.206,-.126}, {-.504,-.047,.054}, {.510,-.446,.254}, {.000,.000,.000},
    {-.043,-.012,-.010}, {-.275,-.043,-.263}, {-.392,-.082,-.288}, {-.524,-.129,-.088}, {-.501,-.111,.040}, {-.209,.032,-.013}, {-.057,-.026,-.020}, {-.110,.223,.014}, {.129,-.199,.115}, {.000,.000,.000},
    {-.027,-.004,-.016}, {-.256,.001,-.185}, {-.111,-.005,-.063}, {-.070,-.016,-.015}, {-.301,-.118,-.041}, {-.472,-.161,.016}, {-.214,-.030,-.047}, {.123,.429,.056}, {.099,-.061,.089}, {.000,.000,.000},
    {-.000,-.000,-.000}, {-.000,-.000,-.000}, {-.000,-.000,-.000}, {.000,.000,.000}, {.004,.006,.008}, {-.284,.072,-.057}, {-.247,-.079,-.005}, {-.084,.098,.012}, {.096,.023,.057}, {.000,.000,.000},
    {.000,.000,.000}, {.000,.000,.000}, {.000,.000,.000}, {.000,.000,.000}, {.000,.000,.000}, {.041,.008,-.004}, {-.006,-.015,.004}, {-.004,.050,-.008}, {.039,.017,.016}, {.000,.000,.000},
    {.000,.000,.000}, {.000,.000,.000}, {.000,.000,.000}, {.000,.000,.000}, {.000,.000,.000}, {.000,-.000,.001}, {-.013,-.014,.004}, {-.013,-.012,-.000}, {.001,-.000,.001}, {.000,.000,.000},
    {.000,.000,.000}, {.000,.000,.000}, {.000,.000,.000}, {.000,.000,.000}, {.000,.000,.000}, {.000,.000,-.000}, {.000,.000,-.000}, {.000,.000,-.000}, {.000,-.000,.000}, {.000,.000,.000}};
    float3 arm = Rest - float3(-71.0000, 3.2000, 115.6000);
    float s = dot(arm, float3(-0.8804, 0.4202, -0.2201));
    float3 off = arm - s * float3(-0.8804, 0.4202, -0.2201);
    float a = atan2(dot(off, float3(0.4307, 0.9025, -0.0000)), dot(off, float3(-0.1986, 0.0948, 0.9755)));
    float fade = smoothstep(-7.0, -5.0, s) * (1 - smoothstep(3.0, 4.5, s)) * (1 - smoothstep(1.2326, 1.8326, abs(a)))
               * smoothstep(.5, .9, Msk.r) * (1 - smoothstep(6, 7, length(off)));
    if (Rest.x < -50 && fade > 0) {
        float2 at = float2((s - -7.0) / 0.700, (a + 1.8326) / 0.5236);
        int2 cell = clamp((int2)floor(at), 0, int2(16, 7));
        float2 f = at - cell;
        float2 w[3] = {.5 * (1 - f) * (1 - f), .5 + f - f * f, .5 * f * f};
        float3 turn = 0;
        for (int i = 0; i < 3; ++i) for (int j = 0; j < 3; ++j) turn += w[i].x * w[j].y * turns[10 * (cell.x + i) + cell.y + j];
        turn *= fade;
        n = normalize(n + Side * turn.x + Ahead * turn.y + Up * turn.z);
    }
'''
SHIRT = '''
    // The inner shirt edge beside the throat, seen from the person's right: how far a point lies behind a clean edge, in bind cm.
    float edge = .766 * Rest.x + .643 * Rest.y - 6.75 + .55 * (1 - smoothstep(132.8, 135.5, Rest.z));
    float inner = (1 - smoothstep(.0, .8, Rest.y - 7.3 - .48 * (139 - Rest.z))) * smoothstep(130.2, 131, Rest.z) * (1 - smoothstep(138.8, 140.2, Rest.z))
                * step(-1, Rest.x) * step(Rest.x, 6);
'''
BROWS = '''
    // How far a point lies from the middle line of a painted brow, bind cm.
    static const float2 row[8] = {float2(-5.75, 158.95), float2(-4.6, 159.85), float2(-3, 159.95), float2(-1.55, 160.45), float2(2.75, 160.35), float2(4, 160.05), float2(5.5, 159.6), float2(6.75, 158.95)};
    float apart = 9;
    if (Rest.z > 157.8 && Rest.z < 162 && Rest.y > 8) for (int b = 0; b < 7; ++b) {
        if (b == 3) continue;
        float2 q = Rest.xz - row[b], e = row[b + 1] - row[b];
        apart = min(apart, length(q - e * saturate(dot(q, e) / dot(e, e))));
    }
'''
BOUNCE = '''
    // Folds that look at the floor turned black under the lamp. They take a little of the light that comes back up.
    float under = saturate(-Up.z) * %s;
    n = normalize(n + Up * .55 * under);
'''
MATTE = dict(SkinLeast=.60, SkinShine=.45)      # the bright street drew a pale rim along the jaw and the nostrils
WOOD = dict(Coat=0., F0=.010, Gloss=1.5)      # the steamers mirrored the street as a grey veil thicker than their own colour
OWN = {'Cook': MATTE, 'Cook_Face': MATTE, 'Timber': WOOD, 'Leather': dict(F0=.008, Gloss=1.6), 'Hair': dict(WhiskerRoot=.68, WhiskerEven=1., GreyBlend=1., LockGrey=.75)}      # the strips start as dark as the painted beard under them, and no single strand of the nape flashes white
FIT = {
    'Cook': dict(
        # The delivered skin mask ends under the chin, so the throat was shaded like bare wood and showed the noise of the shade.
        mask=SHIRT + '''
    float weave = max(W.r, max(W.g, W.b));
    float throat = (1 - smoothstep(7.5, 9, abs(Rest.x))) * smoothstep(128.5, 130, Rest.z) * (1 - smoothstep(146, 149, Rest.z)) * smoothstep(-3, 0, Rest.y);
    float warm = smoothstep(.2, .42, 1 - D.g / max(.002, D.r)) * smoothstep(.008, .025, D.r);
    m.r = max(m.r, throat * warm * (1 - smoothstep(.03, .15, weave)) * (1 - smoothstep(.05, .3, m.b)));
    m.r *= 1 - inner * smoothstep(-.03, .03, edge);''',
        # Its painted border jumps between skin, pale and dark cloth in a sawtooth. One straight pale edge instead.
        paint=SHIRT + '''
    float3 linen = float3(.118, .102, .073) * (1 - .45 * (1 - smoothstep(0, .16, edge)));
    float cloth = inner * smoothstep(-.03, .03, edge);
    c = lerp(c, linen, cloth);
    r = lerp(r, .85, cloth);
    // A speck of beard paint on the bump where the beard ends at the right jaw.
    float speck = 1 - smoothstep(.35, .8, distance(Rest, float3(-5.85, 11.2, 145.35)));
    c = lerp(c, float3(.090, .040, .025), .85 * speck);
    // The left wrist is redder than its own hand and stops in a step. Match the hue, keep the tone.
    float wrist = smoothstep(46, 50, Rest.x) * (1 - smoothstep(63, 70, Rest.x)) * smoothstep(.5, .9, Msk.r);
    c *= lerp(1, float3(.97, 1.13, 1.12), wrist);''',
        move='''
    // The same bump catches the lamp below the jaw. Press it back into the cheek.
    o = float3(.62, -.62, .35) * (.28 * (1 - smoothstep(.25, 1.1, distance(Rest, float3(-5.85, 11.2, 145.3)))));''',
        bend='''
    // The turned-up fold of the head wrap broke into black dashes under the lamp. Its crease leans no further than 25 degrees.
    if (Rest.z > 160 && Msk.r < .5) {
        float2 lean = n.xy / max(n.z, .2);
        n = normalize(float3(lean * min(1, .46 / max(length(lean), .01)), 1));
    }''' + WRIST),
    # Stiff strips with blunt ends hung below the chin like icicles. Taper both ends and trim along the chin, each strand a little differently.
    # The brows keep their shape. Only their rim, hard as felt, thins out into single hairs.
    'Cook_Face': dict(paint=BROWS + '''
    float hairs = frac(sin(floor(Rest.x * 16 + Rest.z * 5) * 78.233) * 43758.5453);
    float dark = 1 - smoothstep(.06, .17, dot(c, float3(.2126, .7152, .0722)));
    float rim = smoothstep(.34, .78, apart + .24 * (hairs - .5)) * (1 - smoothstep(1.0, 1.4, apart)) * dark;
    c = lerp(c, float3(.36, .165, .100), .72 * rim);'''),
    'Hemp': dict(
        # Light shone through a slit between the shoulder strap and the jacket. The strap settles on the shoulder.
        move='''
    float2 chart = Detail - Main;
    if (all(abs(chart - float2(5.305, -.683)) < .4)) o = float3(0, 0, -.55) * (1 - smoothstep(3, 8, distance(Rest, float3(-15, -4.8, 147))));''',
        bend=BOUNCE % '(1 - smoothstep(150, 156, Rest.z))'),
    'Hair': dict(cut=BROWS + '''
    if (apart < 2) { float hairs = frac(sin(floor(Main.x * 1700) * 78.233) * 43758.5453); a *= 1 - .85 * smoothstep(.26, .72, apart + .16 * (hairs - .5)); }

    float strand = frac(sin(floor(Main.x * 340) * 12.9898) * 43758.5453);
    float way = Main.y < .5 ? 2 * Main.y : 4 * Main.y - 2;      // down the lane of a chin strip, root to tip
    if (Rest.y > 8 && Rest.z < 145.6 && Main.x > .757 && Main.y < .75) {
        float chin = 141.3 + .075 * (Rest.x - .7) * (Rest.x - .7);
        a *= smoothstep(-.3, .2, Rest.z - chin - .35 * (strand - .5));
        a *= smoothstep(.44, .60, way + .10 * (strand - .5)) * (1 - .8 * smoothstep(.74, .97, way + .16 * (strand - .5)));
    }'''),
}
