"""D1 shade at the ferry, wharf and back lanes. Units are UE cm.

Keep the soil, its seat and any growing plant in one local frame. The
shallow ashlar below each bed follows the local landscape. The final
two displays sit together on the return at lot 052.
"""

from math import cos, radians, sin, tau


# Measured from the outside of the bottom stones. Each length includes
# 4 cm for the arris on either side. The first well has eight faces.
PLINTHS = ((298,298), (230,230), (254,272), (218,218), (242,232), (216,82), (179,104))

# The numbered assemblies use a bottom-centre pivot. Carry each offset
# relative to the well centre to keep the soil directly under the root.
CENTERS = ((0,0), (1.84,0), (-2.429,0), (0,-2.655), (0,-.224), (0,-3.858), (-2.677,-2.719))

# Name, variant, stone X, Y, level, furniture yaw. Bay numbers indicate
# the houses growing the plants on the public side of their walls.
BEDS = (
    ("Backyard03", 5, -13840, -20296, 200, 16),
    ("Watch01", 3, -15892, -15994, 195, 42),
    ("Watch02", 2, -16108, -17002, 192, 80),
    ("Watch03", 1, -15892, -10231, 194, 172),
    ("Watch04", 2, -15892, -9694, 192, -65),
    ("Watch05", 3, -14902, -9802, 197, -84),
    ("Cradle01", 4, -13696, -13906, 203, 70),
    ("Cradle02", 5, -12904, -10000, 210, 84),
    ("Cradle03", 4, -13786, -12106, 202, -89),
    ("Cradle04", 4, -12058, -8758, 217, -90),
    ("Cradle05", 1, -10204, -13492, 222, 274),
    ("Cradle06", 2, -10798, -7858, 220, 172),
    ("Cradle07", 5, -11608, -18010, 219, -76),
    ("Pier01", 2, -14794, -4996, 198, 159),
    ("Pier02", 3, -15802, -5104, 191, 178),
    ("Pier03", 1, -15604, 2798, 195, -74),
    ("Pier04", 2, -16000, 1700, 193, 95),
    ("Pier06", 4, -13768, 6200, 205, 35),
    ("Pantry01", 2, -12400, 5300, 214, 12),
    ("Pantry02", 4, -13804, -3196, 203, 157),
    ("Pantry03", 5, -13804, -1108, 196, 9),
    ("Pantry04", 5, -12292, 2096, 216, -93),
    ("Pantry05", 4, -11194, -3196, 221, 181),
    ("Pantry06", 4, -10798, 908, 225, 12),
    ("Pantry07", 5, -9304, -1900, 228, 9),
    ("Pantry08", 4, -13138, -5122, 209, 4),
    ("Landing02", 4, -14902, 9404, 200, 92),
    ("Landing06", 3, -10978, 9548, 188, 15),
    ("Landing07", 5, -10708, 8594, 222, 198),
    ("Landing08", 1, -10600, 11096, 194, 61),
    ("Landing09", 4, -10996, 13706, 215, 204),
    # Smaller displays for the shallow ends of the lanes.
    ("Bay001", 7, -9240, -4540, 229, 353),
    ("Bay022", 6, -11313, -8319, 219, 174),
    ("Bay024", 7, -12771, -3773, 206, 85),
    ("Bay027", 6, -16107, -4564, 189, 9),
    ("Bay048", 7, -15849, -17574, 191, 173),
    ("Bay051", 6, -13498, -13537, 203, 353),
    ("Bay059", 7, -12413, -18862, 210, 4),
    ("Bay062", 6, -12563, 1470, 209, 272),
    ("Bay063", 6, -12159, 6499, 215, 178),
    ("Bay064", 7, -9070, 8819, 230, 358),
    ("Bay065", 6, -9127, 13623, 230, 184),
    ("Bay077", 7, -14369, -25407, 198, 86),
    ("Bay079", 6, -12115, -25659, 211, 92),
    ("Bay082", 6, -10990, -24050, 223, 185),
    ("Bay089", 6, -11325, -19990, 220, 272),
    ("Bay090", 7, -9898, -22958, 229, 266),
    ("Bay096", 7, -11613, -14047, 217, 182),
    ("Bay097", 6, -9143, -16055, 230, 186),
    ("Bay100", 6, -12654, -12228, 210, 186),
    ("Bay107", 7, -12769, -10511, 209, 179),
    ("Bay109", 6, -9811, -12465, 230, 354),
    ("Bay112", 7, -15682, -7872, 192, 180),
    ("Bay114", 6, -12736, -7818, 212, 92),
    ("Bay115", 7, -11411, -7946, 219, 88),
    ("Bay116", 7, -9986, -8048, 225, 272),
    ("Bay119", 7, -12455, -1931, 213, 271),
    ("Bay121", 7, -13223, -1317, 205, 191),
    ("Bay122", 6, -13119, -654, 204, 89),
    ("Bay123", 7, -11570, 2, 219, 180),
    ("Bay125", 6, -9236, -1463, 230, 1),
    ("Bay130", 6, -15595, 4301, 192, 178),
    ("Bay134", 7, -9462, 12524, 231, 275),
    ("Vine052", 6, -15452, -10794, 195, 267),
    ("Pots052", 7, -15458, -10579, 195, 274),
)


def footings(m, stone):
    """Give each piece a level bearing without disturbing the surrounding grade."""
    for _,n,x,y,z,turn in BEDS:
        with m.frame((x,y,z),turn):
            w,d = PLINTHS[n-1]
            if n == 1:
                def ring(r,h):
                    return [(r*cos(tau*(i+.5)/8), r*sin(tau*(i+.5)/8), h) for i in range(8)]
                m.loft([ring(149,-27),ring(149,-1.2),ring(147.8,0)],stone)
                m.block((0,0,-12),(194,194,24))
                for sign in (-1,1):
                    m.block((sign*116,0,-12),(44,122,24))
                    m.block((0,sign*116,-12),(122,44,24))
            else:
                m.box(stone,(0,0,-13.5),(w,d,27),1.15,solid=True)


def fit(plan):
    place = plan.site_items(1, "WharfGarden", "Street_D1", "Street_D1_Connections")
    for name,n,x,y,z,turn in BEDS:
        u,v = CENTERS[n-1]
        c,s = cos(radians(turn)),sin(radians(turn))
        place(name, f"Trade_WharfGarden_{n:02}", (x+c*u-s*v,y+s*u+c*v,z),turn)
