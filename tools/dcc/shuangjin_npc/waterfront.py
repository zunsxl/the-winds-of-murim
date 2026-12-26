"""Walking equipment for Twin-Ford Wharves and Canal Market, in anchor metres."""

from math import cos, hypot, pi, sin, sqrt, tau


_TEA = "hemp:3E7572"
_EDGE = "cord:C4AE76"
_HIDE = "leather:593A2A"
_OX = "leather:382921"
_BRASS = "brass:AB8450"
_BARK = "wood:61402C"
_CANE = "bamboo:B68A53"
_LINE = "cord:AB8858"
_INK = "lacquer:322D28"


def _loft(m, name, mat, rows, n=16, origin=(0, 0, 0), tilt=0, smooth=True):
    """Oval stations (z, x radius, y radius[, x offset, y offset]), including bends."""
    verts, faces = [], []
    c, s = cos(tilt), sin(tilt)
    for j, row in enumerate(rows):
        z, rx, ry = row[:3]
        dx, dy = row[3:] if len(row) > 3 else (0, 0)
        for i in range(n):
            a = tau * (i + .5) / n
            x, y = dx + rx * cos(a), dy + ry * sin(a)
            verts.append((origin[0] + c*x + s*z, origin[1] + y, origin[2] + c*z - s*x))
            if j:
                k, l = j*n+i, j*n+(i+1) % n
                faces.append((k-n, l-n, l, k))
    last = (len(rows)-1)*n
    for i in range(1, n-1):
        faces.extend(((0, i+1, i), (last, last+i, last+i+1)))
    m.mesh(name, mat, verts, faces, smooth=smooth)


def _strap(m, name, mat, x, yz, width, thick=.003):
    """Flat webbing bent around a load. The path is closed, the width runs along X."""
    verts, faces = [], []
    for j, (y, z) in enumerate(yz):
        y0, z0 = yz[j-1]
        y1, z1 = yz[(j+1) % len(yz)]
        a, b = hypot(y-y0, z-z0), hypot(y1-y, z1-z)
        # Average unit tangents so even very short rounded corners keep their thickness.
        dy, dz = (y-y0)/a + (y1-y)/b, (z-z0)/a + (z1-z)/b
        t = .5*thick / hypot(dy, dz)
        for i, (u, v) in enumerate(((-1, -1), (1, -1), (1, 1), (-1, 1))):
            verts.append((x + u*width*.5, y + v*t*dz, z - v*t*dy))
            k, l = j*4+i, j*4+(i+1) % 4
            faces.append((k, l, (l+4) % (4*len(yz)), (k+4) % (4*len(yz))))
    m.mesh(name, mat, verts, faces, smooth=False)


def _belt(m, x=0, width=.025, mat=_HIDE):
    _strap(m, "Turned belt loop", mat, x,
           [(.002, -.045), (.002, .043), (-.004, .047), (-.011, .043),
            (-.014, -.041), (-.009, -.051), (-.002, -.051)], width, .004)
    m.ellipsoid("Peened stud", _BRASS, (x, -.014, -.025), (.004, .002, .004), 8, 4)


def _tea_lashing(m, x, yz, width):
    _strap(m, "Washed kingfisher webbing", _TEA, x, yz, width)
    m.tube("Rice straw selvedge", _EDGE, [(x + width*.29, y, z) for y, z in yz],
           .0021, 6, closed=True)


def _porter(m):
    m.anchor("back")
    m.box("Oiled liner", "hemp:604934", (0, .092, -.066), (.349, .137, .313), .007)
    boards = ("wood:93613E", "wood:A77648", "wood:885A39", "wood:966B45")
    for j in range(6):
        z = .064 - j*.052
        m.box("Tea chest plank", boards[j % 4], (0, .163, z), (.355, .012, .050), .002)
        for d in (-1, 1):
            m.box("Rebated end", boards[(j+1) % 4], (d*.178, .092, z),
                  (.012, .151, .050), .002)
    for d in (-1, 1):
        for y in (.016, .173):
            m.box("Corner stile", _BARK, (d*.171, y, -.066), (.036, .021, .332), .003)
        for z in (.080, -.212):
            m.box("Shouldered rail", "wood:69452E", (d*.187, .094, z),
                  (.012, .175, .031), .002)
            for y in (.028, .161):
                m.tube("Bamboo treenail", _CANE, [(d*.191, y, z), (d*.195, y, z)], .004, 8)
    for j in range(4):
        m.box("Lid slat", boards[j], ((j-1.5)*.094, .094, .096), (.093, .173, .015), .002)
    m.box("Reinforced floor", _BARK, (0, .094, -.229), (.376, .173, .016), .003)
    for z in (.073, -.204):
        m.box("Cleat", "wood:795032", (0, .176, z), (.315, .016, .029), .002)
    for x in (-.106, .106):
        _tea_lashing(m, x, [(.012, .096), (.022, .105), (.174, .105), (.185, .095),
                            (.186, .070), (.177, -.037), (.186, -.205), (.182, -.232),
                            (.171, -.239), (.021, -.239), (.012, -.229)], .030)
        m.box("Quilted bearing pad", "hemp:554736", (x, .008, -.070), (.059, .020, .302), .008)
    for j in (-1, 1):
        z = -.043 + j*.006
        m.tube("Double belly rope", _LINE,
               [(-.181, .009, z), (.181, .009, z), (.191, .019, z), (.191, .163, z),
                (.179, .183, z), (.11, .184, z), (.069, .187, z+j*.004),
                (-.108, .183, z), (-.179, .183, z), (-.191, .163, z), (-.191, .019, z)],
               .0055, 8, closed=True)
    m.lathe("Cambered tension key", "wood:503323", (.069, .185, -.043),
            [(.007, -.052), (.011, -.047), (.008, -.010), (.008, .010),
             (.012, .042), (.010, .047)], 10, rot=(0, .26, 0))
    m.tube("Hitch", _TEA, [(.044, .177, -.034), (.056, .178, -.050), (.069, .190, -.056),
                          (.083, .192, -.046), (.083, .185, -.035), (.069, .184, -.026),
                          (.055, .195, -.040),
                          (.040, .190, -.078), (.021, .185, -.097)], .005, 7)
    m.tube("Returned tail", _LINE, [(.078, .188, -.048), (.093, .190, -.068),
                                  (.088, .189, -.103), (.096, .183, -.119)],
           [.005, .005, .004, .006], 7)


def _pilot(m):
    m.anchor("back")
    # Two courses of a heavy hawser droop under the same short seizing.
    for j in range(9):
        layer, k = divmod(j, 5)
        rx, rz = .085 + k*.019 + layer*.009, .148 + k*.019 + layer*.009
        path = []
        for i in range(26):
            a = tau*i/26
            z = -.112 + rz*sin(a)
            path.append((rx*cos(a)*(1-.27*sin(a)) + .115*z,
                         .020 + layer*.020 + .004*sin(2*a+j*.36), z))
        m.tube("Tarred hauling warp", ("hemp:A78554", "hemp:B59666", "hemp:987448")[j % 3],
               path, .0104, 8, closed=True)
    for x in (-.025, 0, .025):
        _strap(m, "Sailcloth seizing", "cloth:824632", x,
               [(.007, .109), (.017, .124), (.039, .120), (.051, .105),
                (.054, .041), (.043, .027), (.017, .026), (.004, .039)], .024)
    m.lathe("Hand worn toggle", "wood:73482D", (0, .064, .069),
            [(.009, -.112), (.014, -.106), (.014, -.083), (.011, -.077), (.011, -.028),
             (.009, -.024), (.009, .024), (.013, .029), (.014, .098), (.010, .107)],
            12, rot=(0, pi/2, 0))
    for x in (-.017, -.006, .006, .017):
        _strap(m, "Toggle turns", _LINE, x, [(.050, .048), (.067, .051), (.077, .059),
               (.078, .076), (.069, .084), (.050, .089), (.046, .065)], .010)
    m.lathe("Lower stop", _BARK, (-.035, .059, -.299),
            [(.007, -.066), (.011, -.060), (.010, -.024), (.008, -.019),
             (.008, .019), (.012, .050), (.008, .056)], 10, rot=(0, 1.46, 0))
    for x in (-.043, -.030):
        _strap(m, "Stop tie", "cord:824632", x,
               [(.012, -.251), (.045, -.251), (.057, -.264), (.070, -.298),
                (.056, -.330), (.037, -.346), (.017, -.346), (.005, -.330),
                (.005, -.262)], .011)
    m.tube("Loose working end", "hemp:917042", [(-.10, .043, .009), (-.078, .047, -.018),
           (-.061, .058, -.082), (-.068, .058, -.137), (-.057, .061, -.177),
           (-.024, .061, -.196), (-.001, .061, -.180), (-.009, .060, -.157),
           (-.050, .060, -.142)], .0095, 8)
    m.lathe("End whipping", "cord:713B29", (-.065, .058, -.133),
            [(.012, -.015), (.013, -.011), (.012, .014)], 12)
    m.anchor("belt_l")
    _belt(m)
    m.lathe("Polished splicing fid", "wood:9C6439", (0, -.028, -.061),
            [(.002, -.153), (.005, -.133), (.012, -.054), (.014, -.012), (.014, .015),
             (.019, .021), (.018, .028), (.012, .031), (.012, .059), (.017, .065),
             (.017, .073), (.012, .079)], 12)
    for z in (-.059, -.043):
        m.lathe("Fid socket", _HIDE, (0, -.028, z), [(.016, -.009), (.018, -.007),
                (.018, .006), (.016, .009)], 12)
    m.ring("Horn inlay", "horn:352D25", (0, -.028, .004), .016, .002, 12)


def _shipwright(m):
    m.anchor("back")
    tilt = .545
    root = (.131, .061, .107)

    def at(x, z):
        return root[0] + cos(tilt)*x + sin(tilt)*z, root[1], root[2] + cos(tilt)*z - sin(tilt)*x

    _loft(m, "Bent ash haft", "wood:9D673D",
          [(-.624, .016, .014, .030, 0), (-.617, .022, .017, .030, 0),
           (-.596, .020, .016, .028, 0), (-.562, .016, .014, .021, 0),
           (-.463, .015, .014, .008, 0), (-.275, .016, .015, -.008, 0),
           (-.123, .018, .016), (-.054, .022, .017), (.029, .019, .015),
           (.035, .017, .013)], 12, root, tilt)
    # Across the eye, the forged blade sweeps back towards the hand. The edge
    # runs transverse to the handle and has a stitched leather travelling cap.
    blade = tilt - pi/2
    _loft(m, "Adze poll and flared iron", "iron:484744",
          [(-.058, .018, .017), (-.053, .021, .020), (-.036, .019, .018),
           (-.021, .027, .024), (.019, .027, .024), (.039, .017, .021),
           (.081, .011, .028, -.005, 0), (.122, .008, .040, -.020, 0),
           (.145, .002, .045, -.036, 0)], 8, root, blade, smooth=False)
    _loft(m, "Edge boot", _HIDE, [(.123, .010, .042, -.021, 0),
          (.129, .012, .045, -.025, 0), (.149, .008, .048, -.039, 0),
          (.154, .004, .045, -.040, 0)], 12, root, blade)
    for d in (-1, 1):
        x, y, z = at(-.139, -.032)
        m.tube("Boot ties", _LINE, [(x, y+d*.039, z), (x+.025, y+d*.032, z-.009),
               (root[0]-.044, y+d*.020, root[2]-.047), at(0, -.070)], .003, 6)
    for j in range(6):
        z = -.086 + j*.009
        m.lathe("Collar whipping", ("cord:593B27", _LINE)[j in (1, 4)], at(0, z),
                [(.021, -.005), (.022, -.003), (.022, .003), (.021, .005)], 12, rot=(0, tilt, 0))
    for z, dx in ((-.156, -.002), (-.391, .002)):
        x, y, h = at(dx, z)
        m.box("Hide bolster", _OX, (x, .023, h), (.069, .048, .066), .009, rot=(0, tilt, 0))
        for d in (-1, 1):
            m.tube("Crossed keeper", _HIDE, [(x-.030, .027, h+d*.014),
                   (x-.020, .061, h+d*.011), (x, .080, h), (x+.021, .061, h-d*.011),
                   (x+.030, .027, h-d*.014)], .007, 7)
    m.anchor("belt_r")
    _belt(m, width=.043)
    for j in range(5):
        x, y = .021*cos(j*tau/5), -.036 + .018*sin(j*tau/5)
        h = (.023, .012, .033, .018, .028)[j]
        m.lathe("Riven oak drift", ("wood:B98954", "wood:996738", "wood:C69960")[j % 3],
                (x, y, h), [(.005, -.184), (.010, -.164), (.011, -.010), (.009, 0)], 8)
    for z in (-.043, -.110):
        for dz in (-.005, .004):
            m.ring("Peg bundle", _LINE, (0, -.036, z+dz), .031, .005, 14, 6)
    m.tube("Bundle hitch", _HIDE, [(-.014, -.013, -.031), (0, -.015, -.046),
           (0, -.009, -.108), (.012, -.028, -.119)], .005, 6)


def _runner(m):
    m.anchor("hip_l")
    root = (.006, -.032, -.062)
    tilt = -.73

    def at(z):
        return root[0] + sin(tilt)*z, root[1], root[2] + cos(tilt)*z

    _loft(m, "Cloth covered knife case", "cloth:343A39",
          [(-.196, .006, .006, -.009, 0), (-.187, .014, .009, -.007, 0),
           (-.161, .020, .011, -.003, 0), (-.042, .023, .013),
           (-.006, .024, .013), (.004, .022, .012)], 12, root, tilt)
    _loft(m, "Horn haft", "horn:2B211F", [(-.002, .019, .011), (.016, .015, .010),
          (.070, .014, .010), (.092, .018, .012), (.097, .015, .010)], 12, root, tilt)
    for j in range(8):
        z = .011 + j*.010
        _loft(m, "Braided grip", ("cord:5C433B", "cord:473633")[j % 2],
              [(-.006, .015, .011), (-.004, .017, .012), (.004, .017, .012),
               (.006, .015, .011)], 10, at(z), tilt-.19)
    for j in range(7):
        z = -.156 + j*.023
        r = .021 + .00055*j
        _loft(m, "Oblique silk winding", ("cloth:414747", "cloth:383F3F")[j % 2],
              [(-.014, r, .013), (-.010, r+.001, .0145), (.011, r+.001, .014),
               (.013, r, .013)], 10, at(z), tilt+.20)
    for z, r in ((-.003, .025), (.090, .017)):
        _loft(m, "Smoked bronze ferrule", "brass:816443",
              [(-.006, r, .013), (.002, r+.001, .014), (.005, r, .013)], 12, at(z), tilt)
    for x, depth in ((-.027, -.051), (.048, -.116)):
        _belt(m, x, .018, _OX)
        _strap(m, "Knife frog", _OX, x, [(-.008, -.022), (-.009, depth-.013),
               (-.031, depth-.023), (-.051, depth), (-.049, depth+.018),
               (-.016, -.018)], .015)
    m.anchor("belt_r")
    _belt(m, width=.033, mat=_OX)
    o = (0, -.030, -.089)
    m.lathe("Oiled dispatch", "paper:C8AF87", o,
            [(.015, -.067), (.017, -.064), (.017, .066), (.015, .067)], 16)
    m.lathe("Weather sleeve", "lacquer:482E29", o,
            [(.017, -.071), (.020, -.068), (.020, -.059), (.019, -.057),
             (.019, .046), (.021, .049), (.021, .054)], 16)
    for z in (-.143, -.057, -.047):
        m.ring("Sealing cord", "cord:89493B", (0, -.030, z), .020, .0025, 14)
    m.ellipsoid("Seal bed", _OX, (0, -.049, -.073), (.015, .005, .018), 12, 6)
    # Paired breaking waves in dull wire, legible only at talking distance.
    for z in (-.077, -.070):
        m.tube("Twin tide inlay", "brass:92754D", [(-.011, -.053, z), (-.006, -.054, z+.003),
               (0, -.054, z), (.006, -.054, z-.003), (.011, -.053, z)], .0014, 5)
    m.tube("Folded top", "paper:99815B", [(.013*cos(a*.38), -.030+.013*sin(a*.38), -.022)
           for a in range(17)], .0014, 5)


def _factor(m):
    for d, key, color in ((-1, "belt_r", "lacquer:763F30"), (1, "belt_l", "lacquer:494535")):
        m.anchor(key)
        _belt(m, width=.034)
        h = .052 if d < 0 else .069
        r = .043 if d < 0 else .036
        y, z = -r-.009, -.073-h
        o = (0, y, z)
        m.lathe("Lacquer sample caddy", color, o, [(r-.007, -h), (r-.002, -h+.004),
                (r, -h+.013), (r, h-.023), (r-.002, h-.018), (r-.008, h-.010)], 20)
        for b in (-h+.009, h-.025):
            m.ring("Spun brass rim", _BRASS, (0, y, z+b), r-.001, .002, 20)
        m.lathe("Shouldered tea lid", _INK, o, [(r, h-.017), (r+.001, h-.015),
                (r+.001, h-.004), (r-.003, h), (.017, h+.003), (.011, h+.005)], 20)
        m.lathe("Lotus seed knob", _BRASS, (0, y, z+h), [(.010, .004), (.007, .008),
                (.010, .014), (.008, .018), (.004, .020)], 12)
        # A continuous sling cups the foot and returns through the belt tongue.
        _tea_lashing(m, 0, [(-.012, -.028), (-.024, -.043), (y-.009, z+h+.022),
                  (y-r+.006, z+h+.006), (y-r-.002, z+h-.004), (y-r-.002, z-h+.011),
                  (y-r+.005, z-h-.002), (y+r-.006, z-h-.002), (y+r+.001, z-h+.010),
                  (-.007, -.035)], .018)
        for b in (-h+.029, h-.036):
            m.ring("Caddy cross tie", _TEA, (0, y, z+b), r+.001, .003, 20)
        m.ellipsoid("Toggle seat", _OX, (0, y-r-.002, z+.003), (.013, .004, .014), 12, 5)
        m.lathe("Caddy key", _BRASS, (0, y-r-.007, z+.003), [(.003, -.019), (.005, -.015),
                (.004, 0), (.005, .015), (.003, .019)], 10, rot=(0, pi/2+.17*d, 0))
        m.tube("Keeper", _LINE, [(-.005, y-r-.003, z+.016), (0, y-r-.012, z+.002),
               (.004, y-r-.004, z-.010)], .0024, 6)


def _creel(m):
    m.anchor("back")
    # Alternating split willow courses dip behind the uprights. A dark lining
    # closes the small openings and folds back just below the rolled mouth.
    cy = .098
    rows = [(-.273, .118, .064), (-.266, .136, .073), (-.222, .162, .083),
            (-.148, .178, .090), (-.099, .176, .088), (-.048, .157, .080),
            (-.016, .119, .064), (.018, .096, .056), (.052, .102, .059)]
    _loft(m, "Pitch darkened creel lining", "straw:604126",
          [(z, rx-.004, ry-.004) for z, rx, ry in rows] +
          [(.053, .085, .045), (.006, .083, .043)], 28, (0, cy, 0))
    for i in range(14):
        a = tau*i/14
        m.tube("Willow stake", "bamboo:996633",
               [(rx*cos(a), cy+ry*sin(a), z) for z, rx, ry in rows[1:]], .005, 5)

    def contour(z):
        for (a, x, y), (b, u, v) in zip(rows, rows[1:]):
            if a <= z <= b:
                t = (z-a)/(b-a)
                return x+(u-x)*t, y+(v-y)*t

    for j in range(16):
        z = -.255 + j*.0195
        verts, faces = [], []
        for i in range(28):
            a = tau*i/28
            # One half step from a stake to the bay between stakes.
            rise = .006 * cos(pi*i/2 + pi*j)
            for k, (dz, dr) in enumerate(((-.009, -.001), (-.009, .002),
                                          (.009, .002), (.009, -.001))):
                rx, ry = contour(z+dz)
                verts.append(((rx+dr+rise)*cos(a), cy+(ry+dr+rise)*sin(a), z+dz))
                p, q = i*4+k, i*4+(k+1) % 4
                faces.append((p, (p+4) % 112, (q+4) % 112, q))
        mat = ("bamboo:956533", "straw:B28650", "bamboo:A6763F")[j % 3]
        m.mesh("Over under willow", mat, verts, faces, smooth=False)
    for z, rx, ry, r, mat in ((-.269, .131, .071, .009, _BARK), (-.142, .181, .093, .005, _LINE),
                              (.018, .100, .060, .005, _LINE), (.054, .102, .060, .009, _CANE)):
        m.tube("Creel wale", mat, [(rx*cos(i*tau/28), cy+ry*sin(i*tau/28), z)
               for i in range(28)], r, 5, closed=True)
    for d in (-1, 1):
        m.tube("Bridle loop", _HIDE, [(d*.122, .046, -.028), (d*.121, .026, -.004),
               (d*.092, .011, .007), (d*.068, .019, -.007), (d*.061, .044, -.035)],
               .010, 7)
    # A single forked tail showing through the mouth, with darker fin rays.
    _loft(m, "River silver", "food:73817A", [(.001, .043, .030), (.040, .031, .023),
          (.069, .016, .012, .006, 0), (.083, .015, .007, .011, 0)], 12, (.011, cy, 0))
    for d in (-1, 1):
        _loft(m, "Forked tail", "food:5F6D67",
              [(.072, .013, .007, .005*d, 0), (.093, .019, .005, .015*d, .003),
               (.118, .013, .004, .035*d, .007), (.140+d*.006, .002, .002, .053*d, .009)],
              8, (.021, cy, 0))
        for j in range(3):
            m.tube("Fin ray", "food:8B9380", [(.021+d*.008, cy+.006, .080),
                   (.021+d*(.011+.008*j), cy+.009, .101),
                   (.021+d*(.034+.007*j), cy+.011, .117+.009*j)], [.0017, .0014, .0007], 5)


def _dyer(m):
    m.anchor("back")
    for x in (-.112, .112):
        _strap(m, "Yoke sling", _HIDE, x, [(.003, -.084), (.002, .071), (.024, .084),
               (.072, .083), (.089, .065), (.081, .042), (.036, .037), (.019, -.085)], .023)
    m.lathe("Dyer's carrying bar", "bamboo:9A713D", (0, .065, .060),
            [(.010, -.201), (.015, -.196), (.015, -.185), (.012, -.179), (.012, .179),
             (.015, .185), (.015, .196), (.010, .201)], 14, rot=(0, pi/2, 0))
    for x in (-.172, .172):
        m.ring("Bar stop", _OX, (x, .065, .060), .014, .004, 12, 6, rot=(0, pi/2, 0))
    # Folded hanks fan out below each tie. Keep the air between the two
    # sides of each hank so that their weight still reads in profile.
    colors = (("cloth:304858", "cloth:405967", "cloth:293D4D"),
              ("cloth:9A573F", "cloth:AD664A", "cloth:83452F"),
              ("cloth:B1884F", "cloth:C7A064", "cloth:9F753E"),
              ("cloth:516C68", "cloth:597975", "cloth:425D59"))
    for j, (x, end, drift) in enumerate(((-.143, -.288, -.013), (-.050, -.371, -.007),
                                         (.035, -.302, .014), (.139, -.327, .008))):
        neck = -.037 - (j % 2)*.022
        for k in range(5):
            u = (k-2)*.015
            low = end + abs(u)*.46 + .004*sin(j+k*2)
            path = [(x+u, .045, .058), (x+u, .051, .077), (x+u, .065, .083),
                    (x+u, .081, .077), (x+u, .088, .058),
                    (x+u*.80, .093, .021), (x+u*.52, .079, neck),
                    (x+u*.79, .100, neck-.056), (x+drift+u, .119+.006*sin(k), low+.080),
                    (x+drift+u, .107, low+.026), (x+drift+u, .088, low+.006),
                    (x+drift+u, .067, low), (x+drift+u, .043, low+.016),
                    (x+drift+u, .031, low+.060), (x+drift*.5+u*.86, .029, neck-.071),
                    (x+u*.52, .052, neck), (x+u*.8, .039, .023)]
            m.tube("Dyed silk hank", colors[j][k % 3], path,
                   [.009, .009, .009, .009, .009, .009, .008, .009, .010, .010,
                    .010, .010, .010, .010, .009, .008, .009], 6, closed=True)
        for dz in (-.006, .005):
            m.ring("Bast tie", _EDGE, (x, .066, neck+dz), .025, .0055, 12, 5)
        m.tube("Cut tie", _LINE, [(x-.011, .089, neck+.008), (x+.007, .095, neck-.003),
               (x+.009, .098, neck-.026), (x+.022, .109, neck-.039)], .003, 5)
    # A pair of blunt paddles slipped through the middle hanks.
    for x, tilt in ((-.012, .108), (.010, .088)):
        _loft(m, "Stirring paddle", _CANE, [(-.173, .009, .006), (-.167, .013, .007),
              (-.102, .013, .007), (-.071, .007, .007), (.121, .007, .007), (.128, .005, .005)],
              10, (x, .092, .003), tilt)
        m.lathe("Madder stain", "wood:84412C", (x+sin(tilt)*.089, .092, .003+cos(tilt)*.089),
                [(.0075, 0), (.008, .013)], 10, rot=(0, tilt, 0))


def _lid(m, y, z):
    # The two runs interlace at each crossing. Trim ends under the bamboo rim.
    for way in (0, 1):
        for j in range(-5, 6):
            t = j*.013
            end = sqrt(.077**2 - t*t)
            stops = [-end] + [k*.013 for k in range(-5, 6) if abs(k*.013) < end-.003] + [end]
            verts, faces = [], []
            for i, u in enumerate(stops):
                h = z + .0018*cos(pi*u/.013 + pi*(j+way))
                for k, (v, w) in enumerate(((-.006, -.001), (.006, -.001),
                                           (.006, .001), (-.006, .001))):
                    x, dy = (u, t+v) if not way else (-t-v, u)
                    verts.append((x, y+dy, h+w))
                    if i:
                        p, q = i*4+k, i*4+(k+1) % 4
                        faces.append((p-4, q-4, q, p))
            n = len(verts)
            faces.extend(((3, 2, 1, 0), (n-4, n-3, n-2, n-1)))
            m.mesh("Split cane lid mat", ("straw:C8A16B", "bamboo:A77A47")[way],
                   verts, faces, smooth=False)


def _cook(m):
    m.anchor("back")
    cy = .105
    m.box("Carrier foot", "wood:74472B", (0, .101, -.268), (.217, .190, .019), .005)
    for d in (-1, 1):
        m.box("Bamboo carrier stile", "bamboo:80532D", (d*.075, .013, -.098),
              (.026, .025, .382), .006)
        m.box("Foot tenon", _BARK, (d*.075, .015, -.279), (.017, .018, .010), .002)
        m.tube("Braided foot stay", _LINE, [(d*.076, .014, -.119), (d*.106, .041, -.174),
               (d*.106, .168, -.258), (d*.097, .170, -.274)], .004, 6)
    m.box("Carrier bridge", _BARK, (0, .015, .057), (.188, .025, .033), .004)
    for j, color in enumerate(("bamboo:9B683A", "bamboo:AE7941", "bamboo:BB8A50")):
        z = -.2585 + j*.093
        m.lathe("Steamer tier", color, (0, cy, z),
                [(.084, 0), (.088, .004), (.088, .015), (.087, .018), (.087, .077),
                 (.090, .080), (.090, .090), (.088, .093)], 24)
        m.lathe("Smoke darkened join", "bamboo:724327", (0, cy, z),
                [(.089, .002), (.090, .004), (.090, .011), (.089, .014)], 24)
        m.ring("Bent rim", "bamboo:D1A268", (0, cy, z+.081), .089, .002, 24, 5)
        # Alternating laps sewn shut through the steamed bamboo.
        a = -.22 if j % 2 else .22
        for b in (.032, .046, .060):
            m.tube("Lacings at lap", _OX, [(.086*sin(a-.111), cy+.086*cos(a-.111), z+b),
                   (.090*sin(a-.078), cy+.090*cos(a-.078), z+b+.003),
                   (.090*sin(a+.078), cy+.090*cos(a+.078), z+b-.003),
                   (.086*sin(a+.111), cy+.086*cos(a+.111), z+b)], .0022, 5)
        for d in (-1, 1):
            m.tube("Folded ear", "bamboo:86572F", [(d*.085, cy-.024, z+.064),
                   (d*.096, cy-.024, z+.061), (d*.104, cy-.018, z+.038),
                   (d*.104, cy+.018, z+.038), (d*.096, cy+.024, z+.061),
                   (d*.085, cy+.024, z+.064)], .005, 6)
    m.lathe("Steamer cover", "bamboo:956331", (0, cy, .020),
            [(.089, 0), (.092, .004), (.092, .026), (.089, .030), (.076, .030),
             (.074, .027), (.074, .017)], 28)
    _lid(m, cy, .044)
    for x in (-.007, .007):
        _strap(m, "Lid pull", _CANE, x, [(cy-.031, .041), (cy-.031, .061),
               (cy-.020, .077), (cy+.020, .077), (cy+.031, .061), (cy+.031, .041)], .013)
    for x in (-.054, .054):
        _strap(m, "Load strap", "hemp:644732", x,
               [(.002, .038), (.016, .067), (.046, .054), (.171, .054),
                (.181, .044), (.183, .015), (.179, -.203), (.195, -.261),
                (.194, -.274), (.186, -.280), (.013, -.280), (.001, -.267)], .019, .004)
        m.box("Folded strap end", _HIDE, (x, .183, -.105), (.023, .005, .062), .002)
        for z in (-.086, -.115):
            m.ellipsoid("Strap rivet", _BRASS, (x, .186, z), (.004, .002, .004), 8, 4)


def build(m, i):
    """Equip one resident. Other districts have their own builders."""
    if 1 <= i <= 8:
        (_porter, _pilot, _shipwright, _runner, _factor, _creel, _dyer, _cook)[i-1](m)
