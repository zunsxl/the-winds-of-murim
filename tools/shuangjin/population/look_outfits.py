"""Clothes for Shuangjin, grouped by the model that wears them.

Read the resident's post and habit in Residents_D*.json alongside the cut in
tools/dcc/shuangjin_r2/cast/briefs.md. The comments identify cues from those
records. Visitor IDs fix a costume only. No roll or order of arrival selects it.
Edit here, then run python -B -m tools.shuangjin.population.looks --write.
"""

BLACK, BROWN, GREY = 1, 2, 3
KEPT, DUST, FADED, RUBBED = 0, 1, 2, 3

# A permanent lighter load, chosen with the post. A guesthouse host can
# carry an empty tray. A broker can leave the account book behind.
# The grip, its support and whatever the hand actually holds stay together.
WITHOUT_LOAD = (
    87, 231,                               # pilot, belt fid
    137, 203, 226, 246, 254, 257,          # shipwright, pegs
    33, 65, 104, 120, 224, 259, 261,       # runner, knife case
    25, 62, 83, 94, 119, 229, 244, 264,   # factor, sample tin
    38, 171, 202, 227, 247, 270, 273,     # dyer, paddles
    31, 71, 148, 167, 194, 277, 278,      # inspector, case
    66, 68, 115, 199, 280, 282,           # scribe, roll
    46, 60, 98, 133, 191, 210, 288,       # broker, ledger and tally
    29, 64, 95, 110, 114, 116, 186, 290,  # host, tea service
    85, 89, 108, 134, 212, 218, 291,      # lantern maker, pouch
    144, 169, 174, 189, 197, 201, 304,    # weaver, sewing kit
    54, 69, 118, 158, 177, 196, 220,      # mender, tool roll
    28, 102, 106, 127, 141, 142, 155, 181, 215, 307,  # florist, basket of flowers
    243,                                   # attendant, incense
)

# Local bolts shared across the city. Dry sRGB thread targets before weave.
INK, INDIGO, RAIN = "323b4e", "3e5579", "53748b"
PINE, FIR, SAGE = "1c4234", "345e46", "617559"
PETROL, TEAL, RIVER = "104148", "235f63", "337774"
WINE, MADDER, ROSE = "5a2e38", "794847", "926367"
MULBERRY, PLUM, MAUVE = "4b334a", "6f4b68", "83687b"
UMBER, BARK, CLAY = "48382c", "6a4a31", "8e6851"
OLIVE, MOSS, REED = "3a3d22", "505a34", "786e48"
COAL, ASH, STONE = "343d3a", "595050", "776e69"
SLATE, WOAD, IRIS = "415660", "36385b", "666b8e"
CEDAR, RAISIN, SILT = "593025", "6c4850", "605743"
OAK, DUSK, LICHEN = "645330", "595368", "5d756e"
SMOKE, NUT, CLOUD = "45564b", "7d695e", "6b6d76"
SAND, FLAX, OAT = "92856c", "a2917b", "ad9e8b"
PEARL, FOG, SALT = "9a9991", "808b90", "88908a"
FAWN, OCHRE, COPPER = "9a7f68", "947751", "8f634b"
SHELL, CELADON = "a38480", "758c7a"
TAR, IRON, SOOT = "30261f", "25282d", "4a3a38"
BISTRE, NIGHT, CLOVE, CYPRESS = "39221a", "20273c", "352028", "182a22"
CORD, SEAL, BRICK = "59282a", "733b36", "8a514b"
DAMSON, LAC, HEMLOCK = "463152", "714050", "254b30"
DEEP_INDIGO, STRAW, PEWTER = "173d5e", "72633d", "62616f"
MUGWORT, JUNIPER = "42451f", "245751"

# Model -> (ID, main, layer, trim, hair, weathering, wear, height in percent)
OUTFITS = {
    1: (  # Porter. Work shirts against rope and the hide at the shoulder.
        (35, TEAL, RAIN, IRON, BROWN, 2, RUBBED, 101),  # rope maker, tarred twine
        (44, RAIN, BISTRE, JUNIPER, BLACK, 2, RUBBED, 103),  # stair loader, leather straps
        (55, PETROL, SAND, COPPER, BLACK, 1, FADED, 98),  # quay porter
        (59, ASH, PETROL, RAIN, GREY, 0, KEPT, 99),  # scale hand, iron weights
        (72, OLIVE, FAWN, PINE, BROWN, 2, DUST, 102),  # cart unloader
        (88, WINE, CLOVE, DEEP_INDIGO, BLACK, -1, KEPT, 97),  # kettle carrier, dry hemp pads
        (125, REED, SAND, BISTRE, GREY, 1, RUBBED, 102),  # oil crocks, straw slings
        (147, INDIGO, NUT, FOG, BROWN, 0, DUST, 100),  # handcart man
        (152, BARK, IRON, FLAX, BLACK, 1, RUBBED, 101),  # firewood carrier
        (154, LICHEN, INK, WINE, BLACK, 0, KEPT, 98),  # well water carrier
        (159, CLAY, PINE, TAR, BROWN, 2, RUBBED, 99),  # clay carrier
        (173, HEMLOCK, CYPRESS, FAWN, GREY, 2, FADED, 103),  # fruit carrier, sack pads
        (251, STONE, PLUM, OCHRE, BROWN, 2, DUST, 97),  # visitor
        (252, MULBERRY, FOG, CORD, BLACK, 1, RUBBED, 101),  # visitor
    ),
    2: (  # Pilot. The reed cape and broad brim already catch the light.
        (45, TEAL, IRON, SAND, BLACK, 2, FADED, 102),  # market skiff pilot
        (87, MADDER, STONE, INK, BROWN, 1, KEPT, 97),  # teahouse ferry
        (231, REED, NIGHT, CLOVE, GREY, 2, RUBBED, 100),  # harbour ferry
    ),
    3: (  # Shipwright. Keep the sleeves legible beside a dark leather apron.
        (40, RAIN, TAR, FIR, GREY, 2, FADED, 101),  # ash oars, quay
        (126, OLIVE, LICHEN, CLOVE, BLACK, 0, RUBBED, 99),  # frame joiner, pale cedar
        (131, PETROL, LICHEN, FAWN, BROWN, 0, KEPT, 103),  # lattice carpenter
        (137, WOAD, CYPRESS, PINE, BLACK, 1, RUBBED, 98),  # wet grindstone
        (165, REED, SHELL, DEEP_INDIGO, BROWN, 1, RUBBED, 102),  # bamboo ladders
        (203, FIR, MAUVE, SALT, GREY, 1, RUBBED, 97),  # bucket mender, iron hoops
        (226, STONE, FIR, CORD, BROWN, 2, FADED, 101),  # lime plaster
        (246, WINE, SHELL, TAR, GREY, -1, KEPT, 98),  # boot mender, waxed linen
        (253, TEAL, NUT, IRON, BLACK, 1, DUST, 100),  # visitor
        (254, CLAY, SOOT, FLAX, BLACK, 2, DUST, 102),  # visitor
        (255, SAGE, CYPRESS, OCHRE, GREY, 2, FADED, 99),  # visitor
        (256, PLUM, NUT, COPPER, BROWN, 0, RUBBED, 103),  # visitor
        (257, MULBERRY, CLOVE, SHELL, BLACK, -1, KEPT, 97),  # visitor
    ),
    4: (  # Runner. Short cowls over the split tunic. Less wear indoors.
        (33, MADDER, FAWN, ASH, BROWN, 1, DUST, 98),  # tea runner
        (34, DEEP_INDIGO, CYPRESS, STONE, BLACK, -1, KEPT, 102),  # night runner, scarf
        (65, MULBERRY, SAND, IRON, BLACK, 0, DUST, 100),  # letter courier
        (77, PETROL, CLOUD, NIGHT, BROWN, 1, FADED, 103),  # east lane courier
        (104, CLAY, RAISIN, MAUVE, BLACK, -2, KEPT, 97),  # brass tokens, copper clasp
        (120, FIR, SAGE, FLAX, BLACK, 0, KEPT, 99),  # tea room messenger
        (185, MAUVE, JUNIPER, TAR, BROWN, 2, DUST, 101),  # hill road courier
        (224, REED, CLOVE, PINE, BLACK, 2, FADED, 102),  # headland wind
        (258, CEDAR, RAIN, CLAY, GREY, 1, DUST, 99),  # visitor
        (259, RAIN, CYPRESS, FLAX, BROWN, 2, FADED, 97),  # visitor
        (260, BARK, CYPRESS, SEAL, BLACK, 2, DUST, 103),  # visitor
        (261, TEAL, MULBERRY, SHELL, BLACK, 1, RUBBED, 101),  # visitor
        (262, MOSS, MAUVE, FAWN, GREY, 0, KEPT, 98),  # visitor
    ),
    5: (  # Tea factor. Contrast the silk jacket with the full skirt and small turned edges.
        (25, PETROL, CLOVE, FAWN, BLACK, -1, KEPT, 99),  # den, tallow flame
        (52, INDIGO, UMBER, DEEP_INDIGO, BROWN, 1, RUBBED, 102),  # warehouse, chalked cuffs
        (62, SMOKE, WINE, SAND, GREY, 0, KEPT, 97),  # hostel keeper
        (80, TEAL, OAT, CORD, BLACK, -1, KEPT, 103),  # teahouse gallery
        (83, CLAY, CLOVE, FLAX, BROWN, -2, KEPT, 100),  # innkeeper, cedar tags
        (94, LICHEN, PETROL, CLOVE, GREY, -1, KEPT, 98),  # physician, paper folds
        (105, PINE, LICHEN, WOAD, BLACK, -1, KEPT, 101),  # tea room keeper
        (119, RAIN, SMOKE, CELADON, BROWN, 1, FADED, 98),  # well innkeeper
        (135, BARK, PETROL, COPPER, BLACK, 1, RUBBED, 102),  # roaster, bamboo
        (183, MAUVE, CLOVE, IRON, BROWN, -2, KEPT, 99),  # evening cups
        (229, STONE, MOSS, SEAL, GREY, 1, FADED, 100),  # pilgrim host
        (244, OLIVE, COPPER, SHELL, GREY, 2, RUBBED, 101),  # herb seller, mugwort
        (263, INK, RAIN, OCHRE, BLACK, 1, DUST, 97),  # visitor
        (264, CEDAR, MAUVE, PINE, BROWN, 0, KEPT, 103),  # visitor
    ),
    6: (  # Fish seller. Heavy apron under the creel line. Keep linen and damp work distinct.
        (30, SAGE, CELADON, CLOVE, BROWN, 2, FADED, 99),  # greens hawker
        (74, INK, FAWN, PINE, BLACK, 2, RUBBED, 102),  # net knotter
        (84, PLUM, BISTRE, FIR, BROWN, -1, RUBBED, 98),  # guest rugs
        (149, RAIN, NIGHT, DEEP_INDIGO, BLACK, 1, KEPT, 101),  # washed shirts
        (172, REED, CYPRESS, SOOT, GREY, 1, RUBBED, 97),  # reed mat weaver
        (190, PINE, CLOUD, FOG, BROWN, 2, FADED, 103),  # well court greens
        (193, CEDAR, SAND, INK, BLACK, 0, KEPT, 100),  # brine crocks
        (235, INDIGO, PINE, SALT, GREY, 2, RUBBED, 98),  # net mender
        (265, LICHEN, RAISIN, FAWN, BROWN, 1, FADED, 103),  # visitor
        (266, UMBER, CYPRESS, SEAL, GREY, 1, DUST, 102),  # visitor
        (267, MADDER, CLOUD, FLAX, BLACK, 0, DUST, 99),  # visitor
        (268, FIR, TAR, SHELL, BROWN, 2, FADED, 97),  # visitor
        (269, MULBERRY, MAUVE, COPPER, BLACK, 1, RUBBED, 101),  # visitor
    ),
    7: (  # Dyer. Leave the hands and skeins alone. Use the apron to set off the dress.
        (38, RAIN, UMBER, FIR, BROWN, 2, FADED, 102),  # sail cutter, chalked line
        (43, CLAY, NIGHT, PINE, BLACK, 1, RUBBED, 97),  # drying bolts
        (162, LAC, NIGHT, COPPER, BLACK, 0, KEPT, 100),  # rinsed blue silk
        (164, PETROL, COPPER, WOAD, BROWN, 1, RUBBED, 99),  # silk, indigo stains
        (171, STONE, PINE, SEAL, GREY, 0, FADED, 98),  # skein washer
        (180, COAL, CYPRESS, DEEP_INDIGO, BLACK, 1, RUBBED, 103),  # kettle dyer
        (202, MAUVE, SHELL, BISTRE, BROWN, 2, FADED, 101),  # laundress
        (227, MOSS, TAR, FLAX, GREY, 1, RUBBED, 97),  # airing wool blankets
        (247, OAK, MAUVE, CELADON, BLACK, -1, KEPT, 99),  # incense paste
        (270, MULBERRY, CLOUD, SHELL, BROWN, 0, DUST, 102),  # visitor
        (271, PINE, REED, FAWN, BLACK, 1, FADED, 101),  # visitor
        (272, UMBER, FOG, INK, GREY, 1, RUBBED, 98),  # visitor
        (273, LICHEN, NIGHT, CLOVE, BLACK, 2, DUST, 103),  # visitor
    ),
    8: (  # Cook. Broad quilting and a washable apron behind the towel.
        (27, CLAY, INK, FLAX, GREY, 1, RUBBED, 103),  # bridge stew
        (51, OLIVE, SILT, TAR, BLACK, 1, RUBBED, 97),  # wok cook
        (63, STONE, CYPRESS, DEEP_INDIGO, GREY, 0, KEPT, 100),  # hostel cauldron
        (81, WOAD, CLOVE, RAIN, BLACK, -1, KEPT, 102),  # teahouse kitchen
        (86, PETROL, RAIN, CELADON, BROWN, 0, RUBBED, 98),  # steaming bamboo
        (96, SILT, WINE, REED, GREY, -1, KEPT, 101),  # millet porridge
        (99, COAL, CLAY, FLAX, BROWN, 2, RUBBED, 99),  # charcoal brazier
        (113, INDIGO, PETROL, CORD, BLACK, 0, KEPT, 97),  # noodle cook
        (117, MADDER, RAIN, IRON, BROWN, 1, KEPT, 101),  # bun cook
        (187, DUSK, SAGE, COPPER, GREY, -1, RUBBED, 98),  # hostel kitchen
        (211, TEAL, BISTRE, CLOVE, GREY, 1, FADED, 102),  # lodge cook, flour
        (230, LICHEN, JUNIPER, FAWN, BLACK, 0, KEPT, 103),  # pilgrim soup
        (274, MULBERRY, CYPRESS, SAND, BROWN, 1, DUST, 100),  # visitor
    ),
    9: (  # Inspector. Plain coats with quiet borders behind the brass balance.
        (31, PETROL, NUT, CORD, BLACK, 1, KEPT, 101),  # market collector, brass tags
        (48, WOAD, FOG, OAK, GREY, 0, KEPT, 99),  # bonded goods, wax seals
        (71, OLIVE, CLOVE, FLAX, BROWN, 2, DUST, 103),  # cart inspector
        (100, MULBERRY, SILT, SAND, BLACK, -2, KEPT, 98),  # guest register
        (129, SMOKE, PINE, SEAL, GREY, 1, FADED, 102),  # tax assessor
        (148, INDIGO, SOOT, PEARL, BROWN, 2, RUBBED, 100),  # wharf steelyard
        (167, LICHEN, SOOT, INK, BLACK, 2, FADED, 97),  # rill steward
        (194, WINE, CYPRESS, OCHRE, BLACK, -1, KEPT, 101),  # weights, polished brass
        (275, RAIN, PINE, OAT, GREY, 1, DUST, 99),  # visitor
        (276, BARK, SALT, CLOVE, BROWN, 0, KEPT, 102),  # visitor
        (277, STONE, NIGHT, FAWN, BLACK, -1, KEPT, 97),  # visitor
        (278, CLAY, OAK, INK, BROWN, 2, DUST, 103),  # visitor
        (279, FIR, NIGHT, SAND, BLACK, 0, KEPT, 98),  # visitor
    ),
    10: (  # Scribe. Put the value change at the writing sleeve.
        (57, LICHEN, CORD, DEEP_INDIGO, BLACK, -1, KEPT, 101),  # ship register, ivory sleeves
        (66, PINE, NUT, FLAX, BROWN, 0, RUBBED, 98),  # parcel clerk, wax tags
        (68, PLUM, CLOUD, IRON, BLACK, -1, KEPT, 99),  # pine soot, letters
        (75, SILT, PETROL, CLOVE, GREY, 2, FADED, 103),  # wharf tallies
        (79, WINE, INDIGO, JUNIPER, BLACK, -2, KEPT, 100),  # council secretary, bone pin
        (115, MADDER, BISTRE, FIR, BROWN, -1, KEPT, 97),  # doorway copy desk
        (199, ASH, OCHRE, PINE, BLACK, 0, KEPT, 102),  # broker, vermilion seals
        (232, SAGE, NIGHT, SAND, GREY, 1, KEPT, 98),  # pilgrim registrar
        (280, COAL, BRICK, WINE, BLACK, 0, KEPT, 101),  # visitor
        (281, PETROL, FIR, CLAY, BROWN, 2, DUST, 103),  # visitor
        (282, STONE, OLIVE, COPPER, BROWN, -1, KEPT, 100),  # visitor
        (283, CEDAR, LICHEN, SALT, BLACK, 1, DUST, 99),  # visitor
        (284, MAUVE, PLUM, SHELL, GREY, -1, KEPT, 97),  # visitor
    ),
    11: (  # Constable. Contrast the lower panels with the chest. Keep oxblood on the sash and vents.
        (47, BARK, REED, SEAL, BLACK, 1, RUBBED, 102),  # market patrol, iron bracer
        (49, PETROL, OAK, CORD, BROWN, 0, KEPT, 99),  # market at night, lacquer
        (76, PLUM, CLOVE, SEAL, GREY, 2, FADED, 103),  # bridgehead, cart tracks
        (92, INDIGO, CLAY, CEDAR, BLACK, -1, KEPT, 98),  # lantern street night patrol
        (143, SAGE, FIR, CORD, BLACK, 1, KEPT, 101),  # maroon sash
        (156, FIR, PETROL, CEDAR, BROWN, 1, DUST, 100),  # lantern, muddy steps
        (161, CLAY, MADDER, BISTRE, GREY, 2, FADED, 97),  # terrace notices
        (216, SMOKE, CORD, BISTRE, BLACK, 2, RUBBED, 103),  # quay, maroon sash
        (234, MULBERRY, PLUM, SEAL, BROWN, -1, KEPT, 98),  # night arch, shade
        (237, REED, OLIVE, CLOVE, BLACK, 2, FADED, 101),  # arch, salt grit
        (241, MADDER, CYPRESS, CLOVE, BLACK, 1, RUBBED, 99),  # quay, mooring lines
        (285, WOAD, LICHEN, WINE, GREY, 1, DUST, 97),  # visitor
        (286, CLOUD, DUSK, WINE, BROWN, 0, KEPT, 102),  # visitor
    ),
    12: (  # Broker. A single field of silk with narrow edges near the counting hand.
        (42, REED, INK, PEARL, GREY, 1, KEPT, 101),  # grain factor, husk dust
        (46, RAIN, BARK, CLOVE, BROWN, 0, RUBBED, 99),  # cedar measures
        (56, PETROL, SALT, OCHRE, BLACK, -2, KEPT, 102),  # guild master, jade clasp
        (58, WOAD, SHELL, CORD, GREY, -1, KEPT, 98),  # pine soot ink
        (60, SAGE, UMBER, CLOVE, BLACK, 0, RUBBED, 100),  # soapstone dust
        (98, PLUM, FLAX, TAR, BROWN, -2, KEPT, 103),  # broad silk, guesthouse
        (124, BARK, TAR, FAWN, BLACK, 1, KEPT, 97),  # glazed oil jugs
        (133, ROSE, SLATE, OAT, BROWN, 0, KEPT, 101),  # embroidered curtains
        (170, RIVER, CLOVE, SHELL, BLACK, -1, KEPT, 99),  # silk over the wrist
        (191, OLIVE, SALT, SHELL, GREY, 1, FADED, 98),  # airing quilts
        (210, FIR, CLOUD, CLOVE, GREY, 0, RUBBED, 102),  # lodge cloaks
        (287, INDIGO, FOG, COPPER, BLACK, 1, DUST, 103),  # visitor
        (288, WINE, FIR, PEARL, BROWN, 0, KEPT, 97),  # visitor
        (289, DUSK, UMBER, PEARL, BLACK, -1, KEPT, 100),  # visitor
    ),
    13: (  # Tea host. The jacket frames a lacquered tray. Keep the towel distinct.
        (29, PETROL, PLUM, IRON, BLACK, -1, KEPT, 101),  # porcelain, pale glaze
        (36, MOSS, CORD, CLOVE, GREY, 0, KEPT, 99),  # tea twists
        (41, TEAL, OLIVE, SAGE, BROWN, -2, KEPT, 98),  # tasting cups
        (64, INK, STONE, FAWN, BLACK, -1, KEPT, 103),  # hostel at night
        (95, SAGE, DUSK, FLAX, BROWN, 1, DUST, 100),  # saddle cloths, lodging
        (101, MAUVE, BISTRE, SHELL, BROWN, 0, KEPT, 97),  # slope guesthouse
        (110, SMOKE, COPPER, PINE, BLACK, -1, KEPT, 101),  # paper fans
        (114, WINE, MADDER, FAWN, BROWN, 1, RUBBED, 102),  # noodle server
        (116, PLUM, SAGE, INK, GREY, -1, KEPT, 99),  # tailor, wool seams
        (136, LICHEN, FIR, TAR, BLACK, 0, KEPT, 103),  # guesthouse linen
        (186, SILT, NIGHT, RAIN, GREY, 1, RUBBED, 97),  # folded waist towel
        (222, PINE, RAIN, FLAX, BLACK, 2, FADED, 100),  # shelter tea
        (290, CLAY, PETROL, SEAL, BROWN, 1, DUST, 98),  # visitor
    ),
    14: (  # Lantern maker. Work coats behind the lantern, the paper stays bright.
        (50, MADDER, MAUVE, CLOVE, BROWN, 0, KEPT, 100),  # warm pewter
        (85, CLOUD, JUNIPER, IRON, BLACK, -1, KEPT, 98),  # night candles
        (89, NUT, WINE, FIR, GREY, -2, KEPT, 101),  # storyteller, paper fan
        (91, DAMSON, LICHEN, PINE, GREY, 0, RUBBED, 97),  # brush tips, ash stick
        (93, REED, PETROL, MADDER, GREY, 1, RUBBED, 98),  # wick twister
        (108, SMOKE, CLAY, RAIN, BLACK, 1, RUBBED, 102),  # tea pan
        (111, RAIN, SILT, COPPER, GREY, 1, FADED, 99),  # parasols, bamboo stick
        (121, INK, MADDER, OCHRE, BROWN, -1, KEPT, 103),  # waxed silk, bookbinder
        (134, PETROL, REED, TAR, BLACK, 0, KEPT, 101),  # gate chain
        (212, INDIGO, CYPRESS, FLAX, GREY, -1, KEPT, 100),  # lodge at night
        (218, WINE, NIGHT, JUNIPER, GREY, 0, KEPT, 97),  # offering table
        (225, CEDAR, SLATE, FAWN, BROWN, 2, RUBBED, 102),  # street wicks
        (291, TEAL, CLOVE, DEEP_INDIGO, BLACK, 1, DUST, 103),  # visitor
    ),
    15: (  # Instructor. Contrasting wraps against the long coat.
        (70, WOAD, NUT, CLOVE, BLACK, 0, KEPT, 101),  # parcel guard
        (82, PLUM, IRON, DEEP_INDIGO, BROWN, 2, FADED, 99),  # yard drills
        (97, MUGWORT, IRON, PINE, BLACK, 1, DUST, 103),  # caravan guard
        (122, PEWTER, SAND, OCHRE, GREY, -1, KEPT, 97),  # sword teacher, dust
        (132, PETROL, CYPRESS, IRON, BLACK, 2, RUBBED, 102),  # drill teacher, red hair band
        (139, MADDER, NIGHT, SHELL, BROWN, -1, KEPT, 98),  # sword master
        (200, INDIGO, IRON, SALT, BROWN, 1, KEPT, 100),  # store guard, red hairband
        (204, OAK, SAND, DAMSON, BLACK, 2, FADED, 103),  # terrace, linen bindings
        (292, SOOT, CYPRESS, SHELL, GREY, 2, DUST, 99),  # visitor
        (293, CLAY, SEAL, SAGE, GREY, 0, KEPT, 101),  # visitor
        (294, LICHEN, PINE, DEEP_INDIGO, BROWN, 1, DUST, 97),  # visitor
        (295, CEDAR, RAISIN, BISTRE, BLACK, -1, KEPT, 102),  # visitor
        (296, FIR, NUT, SAGE, GREY, 1, RUBBED, 98),  # visitor
    ),
    16: (  # Escort. Split panels and travel wraps, reserve ochre for a few scarves.
        (67, WOAD, FAWN, TAR, BLACK, 2, DUST, 103),  # dispatches, oiled wraps
        (90, SAGE, SOOT, FLAX, BLACK, 0, KEPT, 101),  # senior student
        (107, PINE, SAGE, OAT, GREY, 1, RUBBED, 98),  # whitewood staff
        (123, DUSK, CLOUD, SAND, BROWN, -1, KEPT, 97),  # sword student
        (140, WINE, DUSK, FLAX, BLACK, 1, RUBBED, 100),  # training partner
        (188, INDIGO, BISTRE, OCHRE, BROWN, 2, DUST, 102),  # hill road, ochre scarf
        (221, OLIVE, PEARL, SOOT, GREY, 2, FADED, 99),  # steep stone
        (228, RAIN, PETROL, REED, BLACK, 2, DUST, 103),  # pilgrim road
        (297, CEDAR, FLAX, INK, BROWN, 1, RUBBED, 98),  # visitor
        (298, OAK, WOAD, INK, GREY, 2, FADED, 100),  # visitor
        (299, PLUM, SHELL, TAR, BLACK, 0, KEPT, 97),  # visitor
        (300, UMBER, SLATE, SHELL, GREY, 2, DUST, 102),  # visitor
        (301, RIVER, COAL, OAT, BROWN, 1, FADED, 101),  # visitor
        (302, STONE, TEAL, CORD, BLACK, 1, DUST, 99),  # visitor
    ),
    17: (  # Orchard grower. Sun on shoulders, ties against the broad straw brim.
        (78, CLAY, BISTRE, INDIGO, BROWN, 2, FADED, 101),  # west orchard, blue ribbon
        (128, INK, CYPRESS, FIR, GREY, 2, RUBBED, 97),  # herb beds, cherrywood stick
        (145, PLUM, NIGHT, WINE, BLACK, -1, KEPT, 102),  # spinning yarn
        (150, PETROL, SLATE, FLAX, BROWN, 1, RUBBED, 100),  # kitchen radishes
        (151, BARK, MAUVE, SHELL, GREY, 0, KEPT, 98),  # persimmon peeler
        (157, SLATE, SAGE, CELADON, GREY, 2, FADED, 99),  # fork orchard, gravel
        (163, MOSS, PINE, FAWN, BLACK, 2, FADED, 103),  # reed mats, seedlings
        (166, TEAL, MAUVE, PINE, GREY, 2, RUBBED, 97),  # high terrace
        (175, PINE, NIGHT, BRICK, BLACK, 1, KEPT, 101),  # chilli strings
        (176, LICHEN, CLOVE, SAND, BROWN, 1, FADED, 98),  # thyme at the waist
        (182, WINE, STONE, CLOVE, BLACK, -1, KEPT, 100),  # silk basin
        (198, INDIGO, MAUVE, CORD, GREY, 0, RUBBED, 99),  # silk reel
        (303, REED, SLATE, IRON, BROWN, 2, DUST, 103),  # visitor
    ),
    18: (  # Weaver. Pick out the band between jacket and pleats.
        (112, INDIGO, NIGHT, REED, BLACK, 0, KEPT, 103),  # woven tape
        (144, FIR, CYPRESS, CLOVE, BROWN, -1, RUBBED, 98),  # loom beam
        (153, SLATE, RAIN, IRON, BLACK, 0, KEPT, 101),  # cotton bolts
        (160, UMBER, CLOVE, JUNIPER, GREY, 1, RUBBED, 97),  # coarse hemp warp
        (169, PETROL, SAGE, RAIN, BLACK, 0, KEPT, 102),  # fringed sash
        (174, MAUVE, RAISIN, DEEP_INDIGO, BROWN, 2, FADED, 100),  # fruit screens
        (179, CEDAR, NUT, FLAX, GREY, 1, RUBBED, 99),  # blanket nap
        (184, PINE, RAISIN, BRICK, BLACK, 1, FADED, 103),  # pinned selvedges
        (189, PLUM, CYPRESS, CORD, BROWN, -1, KEPT, 98),  # twisted silk
        (197, CLAY, IRON, CYPRESS, BROWN, 2, FADED, 101),  # hill blossoms
        (201, REED, JUNIPER, FOG, BLACK, -1, KEPT, 97),  # hemmed towels
        (205, OLIVE, CLAY, BISTRE, GREY, 1, RUBBED, 99),  # sacking strips
        (304, STONE, DUSK, OCHRE, GREY, 0, DUST, 102),  # visitor
    ),
    19: (  # Mender. Padded jackets behind the jar and tool, quiet seams.
        (26, DAMSON, NUT, DEEP_INDIGO, BROWN, 2, RUBBED, 103),  # sailmaker, brass grommets
        (32, REED, PINE, RAIN, GREY, 1, RUBBED, 98),  # sail twine
        (39, TEAL, CYPRESS, PINE, BLACK, 0, KEPT, 101),  # indigo mending
        (54, FIR, CLOVE, SALT, GREY, 0, KEPT, 97),  # tea packer
        (69, PETROL, RAISIN, INDIGO, BLACK, 1, RUBBED, 100),  # parcel cords
        (109, COAL, CELADON, CORD, GREY, -1, KEPT, 99),  # hilt fitter
        (118, BARK, NIGHT, FLAX, BROWN, 1, RUBBED, 102),  # kiln
        (158, PINE, SHELL, OCHRE, GREY, 2, FADED, 98),  # clay drying racks
        (177, DEEP_INDIGO, CLOVE, COPPER, BROWN, 0, KEPT, 101),  # cotton dust
        (192, DUSK, PETROL, TAR, GREY, 1, RUBBED, 100),  # straw sandals
        (196, LICHEN, SMOKE, BRICK, BLACK, 1, RUBBED, 103),  # bamboo splints
        (220, PLUM, MAUVE, CELADON, GREY, 2, FADED, 97),  # pine needles
        (305, STONE, CEDAR, INK, BROWN, 1, DUST, 99),  # visitor
    ),
    20: (  # Water carrier. The vest stays hide. Let the shirt define the shoulder.
        (53, MAUVE, NIGHT, PINE, BLACK, 1, RUBBED, 101),  # chest porter
        (61, TEAL, PETROL, BISTRE, BROWN, 0, KEPT, 99),  # weighing hall, headband
        (73, BARK, SHELL, LICHEN, BLACK, 1, RUBBED, 103),  # cedar stacks
        (103, RAIN, FIR, SALT, BROWN, -1, KEPT, 98),  # bath water
        (130, DAMSON, MAUVE, FLAX, GREY, 1, DUST, 100),  # courier trunks
        (138, INK, CLOVE, DEEP_INDIGO, BLACK, 0, RUBBED, 97),  # pot soot
        (146, PETROL, STONE, SEAL, BROWN, 2, FADED, 102),  # pier hoist
        (168, FIR, UMBER, SHELL, BLACK, 2, RUBBED, 99),  # sluice grate
        (195, OLIVE, CYPRESS, COPPER, BLACK, 2, FADED, 103),  # drying poles
        (223, CEDAR, SILT, IRON, GREY, 1, RUBBED, 101),  # split oak
        (245, LICHEN, SHELL, CLOVE, BROWN, 2, FADED, 98),  # roof tiles
        (249, CLAY, SILT, CORD, BLACK, 1, DUST, 102),  # beacon logs
        (306, RAISIN, CYPRESS, SAND, GREY, 2, DUST, 97),  # visitor
    ),
    21: (  # Florist. Pull back the jacket colour beside the peonies.
        (28, MOSS, PETROL, SHELL, BROWN, 1, RUBBED, 99),  # tea sorter
        (37, MAUVE, CYPRESS, WOAD, BLACK, 2, FADED, 102),  # paper petals
        (102, PETROL, MADDER, DEEP_INDIGO, BLACK, 0, KEPT, 100),  # lodge host
        (106, INDIGO, CLOUD, CYPRESS, BROWN, -1, KEPT, 97),  # dumpling board
        (127, TEAL, INK, CLOVE, BLACK, -1, KEPT, 103),  # painted silk
        (141, INK, FIR, PINE, BLACK, -2, KEPT, 101),  # teahouse night host
        (142, SILT, CLAY, TAR, GREY, 0, RUBBED, 98),  # sesame cakes
        (155, UMBER, RAIN, BRICK, BROWN, 1, FADED, 102),  # dried fruit
        (178, SAGE, WINE, IRON, BROWN, 2, FADED, 97),  # flower beds
        (181, PLUM, REED, COPPER, BLACK, 1, DUST, 100),  # cloth peddler
        (215, COAL, CLOVE, FLAX, GREY, 0, RUBBED, 101),  # sandalwood incense
        (238, CLOUD, SOOT, OCHRE, BLACK, -1, KEPT, 99),  # folded paper
        (307, PINE, MAUVE, SAND, BROWN, 1, DUST, 103),  # visitor
    ),
    22: (  # Attendant. One calm robe with narrow bands below the bronze crown.
        (242, RAIN, CLOVE, FAWN, GREY, -1, KEPT, 103),  # sea tablets
        (243, CEDAR, OAT, OAK, BROWN, 1, DUST, 97),  # wayside censer
        (248, PINE, PEARL, SEAL, BLACK, 1, FADED, 100),  # headland altar
    ),
    23: (  # Signal keeper. A tunic against the cape, small ties near the flag.
        (206, HEMLOCK, MAUVE, IRON, BROWN, 2, FADED, 101),  # hill relay
        (207, WINE, RAIN, SAND, BLACK, 0, RUBBED, 99),  # tower shutters
        (208, CLAY, COAL, SEAL, GREY, 2, RUBBED, 98),  # landing lamp
        (209, INDIGO, LICHEN, FLAX, BLACK, 2, FADED, 102),  # east bay
        (214, MADDER, CLOVE, PINE, BROWN, 1, FADED, 103),  # point headscarf
        (217, MULBERRY, CLAY, SHELL, BLACK, -1, KEPT, 97),  # shrine lamps
        (233, TEAL, NIGHT, WOAD, BROWN, 2, RUBBED, 100),  # landing arch
        (236, RAIN, JUNIPER, BISTRE, GREY, 2, DUST, 99),  # sea path
        (240, MAUVE, MADDER, CLOVE, BLACK, 2, FADED, 101),  # cliff wind
        (250, CEDAR, SAGE, TAR, BLACK, 1, RUBBED, 98),  # resin oil
        (308, SAGE, SILT, CELADON, GREY, 2, DUST, 103),  # visitor
        (309, SMOKE, BISTRE, FAWN, BROWN, 1, KEPT, 97),  # visitor
        (310, PLUM, PETROL, RAIN, BLACK, 0, DUST, 102),  # visitor
    ),
    24: (  # Watchman. Subdued coats below the lamellar and a dark red sash.
        (213, STRAW, PETROL, MADDER, BLACK, 1, RUBBED, 101),  # point watch
        (219, DEEP_INDIGO, RAISIN, WINE, BROWN, 0, KEPT, 97),  # tower watch
        (239, LAC, BISTRE, CORD, GREY, 2, FADED, 103),  # cliff watch
    ),
}
