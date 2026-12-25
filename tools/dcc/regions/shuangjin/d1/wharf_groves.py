"""Planting positions in D1. The street wells and the sheltered banks
share species but have different soil levels. Do not reseed the other
districts when adding a court tree or shifting a cluster of rushes.
"""

from random import Random
from math import ceil, cos, floor, sin, tau


# Preserve the parent plant's orientation independently of the stone curb.
# Saplings follow the measured Soil socket on the garden assembly.
WELLS = {
    "Backyard03": ("Bamboo_Grove_01", 197),
    "Watch01": ("Tree_Deciduous_01", 245),
    "Watch02": ("Tree_Deciduous_02", 33),
    "Watch03": ("Tree_Deciduous_03", 0),
    "Watch04": ("Tree_Deciduous_01", 303),
    "Watch05": ("Tree_Deciduous_02", 352),
    "Cradle01": ("Bamboo_Grove_02", 200),
    "Cradle02": ("Bamboo_Grove_01", 140),
    "Cradle03": ("Bamboo_Grove_01", 350),
    "Cradle04": ("Bamboo_Grove_01", 136),
    "Cradle05": ("Tree_Deciduous_02", 311),
    "Cradle06": ("Tree_Deciduous_02", 309),
    "Cradle07": ("Bamboo_Grove_02", 63),
    "Pier01": ("Tree_Deciduous_01", 264),
    "Pier02": ("Tree_Deciduous_02", 37),
    "Pier03": ("Tree_Deciduous_01", 253),
    "Pier04": ("Tree_Deciduous_03", 300),
    "Pier06": ("Bamboo_Grove_01", 35),
    "Pantry01": ("Tree_Deciduous_02", 44),
    "Pantry02": ("Bamboo_Grove_01", 267),
    "Pantry03": ("Bamboo_Grove_02", 116),
    "Pantry04": ("Bamboo_Grove_01", 122),
    "Pantry05": ("Bamboo_Grove_02", 276),
    "Pantry06": ("Bamboo_Grove_01", 91),
    "Pantry07": ("Bamboo_Grove_01", 321),
    "Pantry08": ("Bamboo_Grove_01", 184),
    "Landing02": ("Bamboo_Grove_01", 272),
    "Landing06": ("Tree_Deciduous_01", 202),
    "Landing07": ("Bamboo_Grove_01", 17),
    "Landing08": ("Tree_Deciduous_03", 30),
    "Landing09": ("Bamboo_Grove_01", 193),
}

# Each cluster terminates a view between workshops. Leave the breaks
# opposite the slip, freight hoists and long axes of both bridges.
# Label, family, X, Y, yaw. The last number accounts for ground fall
# across each root disk, in addition to the cut at the base of the trunk.
BANKS = (
    ("Breakwind01", "Tree_Pine_01", -16000, -26794, 280, 3),
    ("Breakwind02", "Tree_Deciduous_01", -16108, -23302, 358, 1),
    ("Breakwind03", "Bamboo_Grove_02", -16396, -24994, 195, 1),
    ("Breakwind04", "Bamboo_Grove_01", -15100, -27712, 296, 7),
    ("Backyard01", "Tree_Deciduous_02", -13300, -24094, 21, 2),
    ("Backyard02", "Tree_Deciduous_02", -13804, -22798, 239, 1),
    ("Backyard04", "Bamboo_Grove_02", -13606, -21394, 192, 1),
    ("Backyard05", "Bamboo_Grove_01", -13192, -27694, 305, 2),
    ("Backyard06", "Bamboo_Grove_01", -11194, -23698, 97, 1),
    ("Backyard07", "Bamboo_Grove_01", -10906, -27738, 318, 1),
    ("Backyard08", "Bamboo_Grove_01", -13858, -23338, 278, 1),
    ("Backyard09", "Bamboo_Grove_02", -13210, -24706, 299, 1),
    ("Brickfield01", "Tree_Pine_01", -8270, -27496, 74, 2),
    ("Brickfield02", "Tree_Pine_02", -8584, -26794, 71, 2),
    ("Brickfield03", "Bamboo_Grove_02", -8782, -27406, 230, 3),
    ("Brickfield04", "Tree_Deciduous_01", -8404, -25696, 35, 7),
    ("Brickfield05", "Bamboo_Grove_01", -8692, -24400, 37, 2),
    ("Brickfield06", "Tree_Deciduous_02", -8458, -24886, 170, 7),
    ("Brickfield07", "Tree_Pine_02", -8240, -24112, 210, 1),
    ("Brickfield08", "Tree_Deciduous_03", -8476, -21826, 22, 2),
    ("Brickfield09", "Bamboo_Grove_01", -8296, -21196, 261, 3),
    ("Brickfield10", "Tree_Deciduous_02", -8206, -18208, 81, 5),
    ("Brickfield11", "Tree_Deciduous_01", -9322, -18208, 76, 2),
    ("Brickfield12", "Tree_Pine_01", -8998, -17506, 295, 3),
    ("Brickfield13", "Bamboo_Grove_02", -8422, -17272, 271, 7),
    ("Watch06", "Bamboo_Grove_01", -16288, -9208, 32, 7),
    ("Fruit01", "Tree_Pine_01", -8220, -15292, 223, 4),
    ("Fruit02", "Tree_Deciduous_03", -8692, -14896, 276, 3),
    ("Fruit03", "Tree_Pine_02", -9034, -14086, 356, 2),
    ("Fruit04", "Tree_Deciduous_01", -8180, -14194, 18, 1),
    ("Fruit05", "Bamboo_Grove_01", -8998, -12304, 284, 2),
    ("Fruit06", "Tree_Deciduous_02", -8170, -11908, 25, 1),
    ("Fruit07", "Tree_Deciduous_01", -8692, -11206, 179, 2),
    ("Fruit08", "Bamboo_Grove_02", -9178, -11764, 309, 2),
    ("Fruit09", "Bamboo_Grove_01", -8170, -11368, 126, 2),
    ("Fruit10", "Bamboo_Grove_02", -8206, -8902, 80, 3),
    ("Fruit11", "Tree_Deciduous_02", -8602, -8398, 284, 2),
    ("Fruit12", "Tree_Willow_01", -8180, -7696, 170, 1),
    ("Pier05", "Tree_Willow_01", -14254, 6416, 66, 1),
    ("Hives01", "Tree_Willow_01", -8206, -4996, 224, 3),
    ("Hives02", "Tree_Deciduous_01", -8404, -4294, 245, 3),
    ("Hives03", "Bamboo_Grove_02", -8206, -3502, 267, 3),
    ("Hives04", "Bamboo_Grove_01", -8782, -2062, 283, 1),
    ("Hives05", "Tree_Deciduous_02", -8170, -1666, 295, 1),
    ("Hives06", "Tree_Deciduous_03", -8206, 1196, 345, 2),
    ("Hives07", "Bamboo_Grove_02", -9052, 1628, 310, 2),
    ("Hives08", "Tree_Pine_01", -8220, 2096, 199, 1),
    ("Hives09", "Bamboo_Grove_02", -8296, 4904, 182, 2),
    ("Hives10", "Tree_Deciduous_01", -8296, 5894, 14, 3),
    ("Hives11", "Tree_Willow_02", -9502, 6092, 354, 2),
    ("Hives12", "Bamboo_Grove_01", -8998, 5408, 1, 1),
    ("Landing01", "Tree_Deciduous_02", -15190, 8558, 21, 2),
    ("Landing03", "Tree_Deciduous_02", -14398, 12140, 206, 7),
    ("Landing04", "Bamboo_Grove_02", -14506, 11294, 52, 5),
    ("Landing05", "Tree_Deciduous_02", -13120, 9080, 288, 7),
    ("Landing10", "Tree_Pine_01", -9502, 14300, 186, 9),
    ("Landing11", "Tree_Deciduous_01", -8206, 13598, 114, 2),
    ("Landing12", "Bamboo_Grove_01", -8160, 12698, 323, 1),
    ("Landing13", "Tree_Deciduous_02", -8170, 9998, 5, 1),
    ("Landing14", "Tree_Willow_02", -8170, 8594, 110, 1),
)

# An inclined base can leave one side of the trunk above ground even
# with its lowest point buried. Cover the entire rim of each issued FBX.
DEPTH = {
    "Tree_Deciduous_01": 20, "Tree_Deciduous_02": 5, "Tree_Deciduous_03": 20,
    "Tree_Pine_01": 12, "Tree_Pine_02": 12, "Tree_Willow_01": 4, "Tree_Willow_02": 4,
    "Bamboo_Grove_01": 3, "Bamboo_Grove_02": 3,
}


def canopy(rows, catalog, transform, ground):
    for name,(family,yaw) in WELLS.items():
        bed = rows["WharfGarden_"+name]
        socket = catalog[bed["variant"]]["sockets"]["Soil"]
        x,y,soil = transform(socket,bed["locationCm"],bed["yawDeg"])
        yield dict(id="Wharf_"+name, family=family,
                   point=[round(x,3),round(y,3),round(soil-DEPTH[family],3),yaw])
    for name,family,x,y,yaw,fall in BANKS:
        root = ground(x,y)-DEPTH[family]-fall
        yield dict(id="Wharf_"+name, family=family, point=[x,y,round(root,2),yaw])


def _low_grade(ground, x, y, radius):
    """Bound both H16 diagonals under the entire skirt, including tile seams."""
    levels = [ground(i*100, j*100)
              for i in range(floor((x-radius)/100), ceil((x+radius)/100)+1)
              for j in range(floor((y-radius)/100), ceil((y+radius)/100)+1)]
    return min(levels), max(levels)


def understory(draws, ground, clearance, space, seed, plants):
    """Split the crowded northern nursery between the new pockets of soil.

    Reuse the existing tufts, seeds and yaw angles. Move only low plants
    inside D1 after the full shoreline draw, leaving the count, orientation
    and neighbours of every other district independent of the new sites.
    """
    anchors = [(x,y) for _,_,x,y,_,_ in BANKS]
    patches = {}

    def crowded(x,y,r):
        return any((x-a)**2+(y-b)**2 < (.31*(r+other))**2
                   for i in (-1,0,1) for j in (-1,0,1)
                   for a,b,other in patches.get((x//150+i,y//150+j),()))
    # Leave light between the groves. Favour short grass further from the
    # tree, and the broadest leaves and ferns in its shade.
    rng = Random(f"{seed}/Wharf")
    for x,y in anchors:
        space.add([(x,y)],65)
    for item in draws:
        key = item["family"]
        x,y,_,yaw = item["point"]
        if (key.startswith(("Groundcover_", "Debris_")) and "Reed" not in key
                and -16700 <= x <= -11300 and -27900 <= y < -21300
                and int(item["id"].split("_")[-1]) % 6):
            radius = plants[key][1]*100
            shade = "Fern" in key or "Shrub" in key
            # The narrow belt behind the shophouses needs a second
            # choice of grove more often than the open northern bank.
            for _ in range(60):
                u,v = rng.choice(anchors)
                angle = rng.random()*tau
                distance = rng.uniform(155, 435 if shade else 655)
                tx = round(u+distance*cos(angle))
                ty = round(v+distance*sin(angle))
                # Keep each entire planting radius in Twin-Ford, west
                # of the 2 m strip separating it from the canal district.
                if not (-16550+radius < tx < -8100-radius and -27800+radius < ty < 14500-radius):
                    continue
                if tx < -11300 and (ty < -21300 or "FallenLog" in key):
                    continue
                if clearance[504+round(ty/100),504+round(tx/100)] <= 71+radius:
                    continue
                if crowded(tx,ty,radius) or space.occupied(tx,ty,radius):
                    continue
                low,high = _low_grade(ground,tx,ty,radius)
                if low < 145 or high-low > (6 if "Turf" in key else 9):
                    continue
                item = dict(item, point=[tx,ty,round(low-.8,2),yaw])
                patches.setdefault((tx//150,ty//150),[]).append((tx,ty,radius))
                break
        yield item
