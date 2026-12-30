"""Clothes for Shuangjin, grouped by the model that wears them.

Read the resident's post and habit in Residents_D*.json alongside the cut in
tools/dcc/shuangjin_r2/cast/briefs.md. The comments identify cues from those
records. Visitor IDs fix a costume only. No roll or order of arrival selects it.
Edit here, then run python -B -m tools.shuangjin.population.looks --write.
"""

BLACK, BROWN, GREY = 1, 2, 3
KEPT, DUST, FADED, RUBBED = 0, 1, 2, 3

# A permanent lighter load, chosen with the post. A guesthouse host can
# carry an empty tray. A spinner has no orchard harvest on her back. The
# grip, its support and whatever the hand actually holds stay together.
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
    128, 145, 150, 163, 182, 198, 303,    # grower, fruit in the hamper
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

# Model -> (ID, main, layer, trim, hair, weathering, wear, height in percent)
OUTFITS = {
    1: (  # Porter. Work shirts against rope and the hide at the shoulder.
        (35, UMBER, RAIN, IRON, BROWN, 2, RUBBED, 101),  # rope maker, tarred twine
        (44, RAIN, SOOT, SAND, BLACK, 2, RUBBED, 103),  # stair loader, leather straps
        (55, PETROL, SAND, BISTRE, BLACK, 1, FADED, 98),  # quay porter
        (59, ASH, PETROL, FLAX, GREY, 0, KEPT, 99),  # scale hand, iron weights
        (72, OLIVE, FAWN, INK, BROWN, 2, DUST, 102),  # cart unloader
        (88, WINE, SMOKE, OAT, BLACK, -1, KEPT, 97),  # kettle carrier, dry hemp pads
        (125, CEDAR, SALT, REED, GREY, 1, RUBBED, 102),  # oil crocks, straw slings
        (147, INDIGO, NUT, FOG, BROWN, 0, DUST, 100),  # handcart man
        (152, BARK, IRON, FLAX, BLACK, 1, RUBBED, 101),  # firewood carrier
        (154, LICHEN, INK, PEARL, BLACK, 0, KEPT, 98),  # well water carrier
        (159, CLAY, PINE, TAR, BROWN, 2, RUBBED, 99),  # clay carrier
        (173, FIR, REED, SAND, GREY, 2, FADED, 103),  # fruit carrier, sack pads
        (251, STONE, PLUM, OCHRE, BROWN, 2, DUST, 97),  # visitor
        (252, MULBERRY, FOG, CORD, BLACK, 1, RUBBED, 101),  # visitor
    ),
    2: (  # Pilot. The reed cape and broad brim already catch the light.
        (45, TEAL, IRON, SAND, BLACK, 2, FADED, 102),  # market skiff pilot
        (87, MADDER, STONE, INK, BROWN, 1, KEPT, 97),  # teahouse ferry
        (231, LICHEN, UMBER, SEAL, GREY, 2, RUBBED, 100),  # harbour ferry
    ),
    3: (  # Shipwright. Keep the sleeves legible beside a dark leather apron.
        (40, RAIN, TAR, ASH, GREY, 2, FADED, 101),  # ash oars, quay
        (126, PINE, FLAX, SOOT, BLACK, 0, RUBBED, 99),  # frame joiner, pale cedar
        (131, SLATE, PINE, FAWN, BROWN, 0, KEPT, 103),  # lattice carpenter
        (137, INK, PEARL, IRON, BLACK, 1, RUBBED, 98),  # wet grindstone
        (165, OLIVE, STONE, INK, BROWN, 1, RUBBED, 102),  # bamboo ladders
        (203, RIVER, BARK, SALT, GREY, 1, RUBBED, 97),  # bucket mender, iron hoops
        (226, STONE, FIR, SILT, BROWN, 2, FADED, 101),  # lime plaster
        (246, WINE, REED, TAR, GREY, -1, KEPT, 98),  # boot mender, waxed linen
        (253, INDIGO, FAWN, OLIVE, BLACK, 1, DUST, 100),  # visitor
        (254, CLAY, SOOT, FLAX, BLACK, 2, DUST, 102),  # visitor
        (255, PLUM, BISTRE, PEARL, GREY, 2, FADED, 99),  # visitor
        (256, BARK, OAT, ASH, BROWN, 0, RUBBED, 103),  # visitor
        (257, MULBERRY, SLATE, SAND, BLACK, -1, KEPT, 97),  # visitor
    ),
    4: (  # Runner. Short cowls over the split tunic. Less wear indoors.
        (33, PINE, FAWN, ASH, BROWN, 1, DUST, 98),  # tea runner
        (34, WOAD, SMOKE, STONE, BLACK, -1, KEPT, 102),  # night runner, scarf
        (65, MULBERRY, SAND, IRON, BLACK, 0, DUST, 100),  # letter courier
        (77, PETROL, CLOUD, NIGHT, BROWN, 1, FADED, 103),  # east lane courier
        (104, WINE, SLATE, COPPER, BLACK, -2, KEPT, 97),  # brass tokens, copper clasp
        (120, DUSK, BISTRE, FLAX, BLACK, 0, KEPT, 99),  # tea room messenger
        (185, MOSS, INK, SAND, BROWN, 2, DUST, 101),  # hill road courier
        (224, SLATE, NIGHT, OCHRE, BLACK, 2, FADED, 102),  # headland wind
        (258, CEDAR, FOG, CLOVE, GREY, 1, DUST, 99),  # visitor
        (259, RAIN, CYPRESS, FLAX, BROWN, 2, FADED, 97),  # visitor
        (260, BARK, CYPRESS, SEAL, BLACK, 2, DUST, 103),  # visitor
        (261, TEAL, SOOT, SHELL, BLACK, 1, RUBBED, 101),  # visitor
        (262, OLIVE, CLOUD, PINE, GREY, 0, KEPT, 98),  # visitor
    ),
    5: (  # Tea factor. Contrast the silk jacket with the full skirt and small turned edges.
        (25, PETROL, CLOVE, FAWN, BLACK, -1, KEPT, 99),  # den, tallow flame
        (52, INDIGO, UMBER, PEARL, BROWN, 1, RUBBED, 102),  # warehouse, chalked cuffs
        (62, SMOKE, WINE, SAND, GREY, 0, KEPT, 97),  # hostel keeper
        (80, TEAL, OAT, CORD, BLACK, -1, KEPT, 103),  # teahouse gallery
        (83, CLAY, TEAL, FLAX, BROWN, -2, KEPT, 100),  # innkeeper, cedar tags
        (94, LICHEN, IRON, OAT, GREY, -1, KEPT, 98),  # physician, paper folds
        (105, ROSE, SOOT, PEARL, BLACK, -1, KEPT, 101),  # tea room keeper
        (119, RAIN, SMOKE, SAND, BROWN, 1, FADED, 98),  # well innkeeper
        (135, BARK, COAL, SAGE, BLACK, 1, RUBBED, 102),  # roaster, bamboo
        (183, PLUM, SALT, CLOVE, BROWN, -2, KEPT, 99),  # evening cups
        (229, STONE, MOSS, SEAL, GREY, 1, FADED, 100),  # pilgrim host
        (244, OLIVE, FLAX, CORD, GREY, 2, RUBBED, 101),  # herb seller, mugwort
        (263, INK, MOSS, OCHRE, BLACK, 1, DUST, 97),  # visitor
        (264, CEDAR, PEARL, WINE, BROWN, 0, KEPT, 103),  # visitor
    ),
    6: (  # Fish seller. Heavy apron under the creel line. Keep linen and damp work distinct.
        (30, MOSS, SOOT, FLAX, BROWN, 2, FADED, 99),  # greens hawker
        (74, INK, FAWN, PINE, BLACK, 2, RUBBED, 102),  # net knotter
        (84, SILT, WOAD, SAND, BROWN, -1, RUBBED, 98),  # guest rugs
        (149, RAIN, NIGHT, PEARL, BLACK, 1, KEPT, 101),  # washed shirts
        (172, REED, CYPRESS, SOOT, GREY, 1, RUBBED, 97),  # reed mat weaver
        (190, PINE, CLOUD, FOG, BROWN, 2, FADED, 103),  # well court greens
        (193, CEDAR, SAND, INK, BLACK, 0, KEPT, 100),  # brine crocks
        (235, INDIGO, CEDAR, SALT, GREY, 2, RUBBED, 98),  # net mender
        (265, LICHEN, CEDAR, FAWN, BROWN, 1, FADED, 103),  # visitor
        (266, UMBER, SMOKE, SEAL, GREY, 1, DUST, 102),  # visitor
        (267, WINE, CLOUD, FLAX, BLACK, 0, DUST, 99),  # visitor
        (268, RIVER, TAR, REED, BROWN, 2, FADED, 97),  # visitor
        (269, MULBERRY, OAK, OAT, BLACK, 1, RUBBED, 101),  # visitor
    ),
    7: (  # Dyer. Leave the hands and skeins alone. Use the apron to set off the dress.
        (38, RAIN, UMBER, PEARL, BROWN, 2, FADED, 102),  # sail cutter, chalked line
        (43, MADDER, INK, SAND, BLACK, 1, RUBBED, 97),  # drying bolts
        (162, RIVER, NIGHT, COPPER, BLACK, 0, KEPT, 100),  # rinsed blue silk
        (164, PETROL, COPPER, WOAD, BROWN, 1, RUBBED, 99),  # silk, indigo stains
        (171, STONE, PINE, SEAL, GREY, 0, FADED, 98),  # skein washer
        (180, PLUM, CYPRESS, ROSE, BLACK, 1, RUBBED, 103),  # kettle dyer
        (202, SLATE, OAT, BISTRE, BROWN, 2, FADED, 101),  # laundress
        (227, MOSS, TAR, FLAX, GREY, 1, RUBBED, 97),  # airing wool blankets
        (247, CEDAR, SMOKE, SAND, BLACK, -1, KEPT, 99),  # incense paste
        (270, MULBERRY, CLOUD, PEARL, BROWN, 0, DUST, 102),  # visitor
        (271, PINE, REED, FAWN, BLACK, 1, FADED, 101),  # visitor
        (272, UMBER, FOG, INK, GREY, 1, RUBBED, 98),  # visitor
        (273, IRIS, NIGHT, CLOVE, BLACK, 2, DUST, 103),  # visitor
    ),
    8: (  # Cook. Broad quilting and a washable apron behind the towel.
        (27, CLAY, INK, FLAX, GREY, 1, RUBBED, 103),  # bridge stew
        (51, OLIVE, SILT, TAR, BLACK, 1, RUBBED, 97),  # wok cook
        (63, STONE, CYPRESS, SOOT, GREY, 0, KEPT, 100),  # hostel cauldron
        (81, WINE, SAND, ASH, BLACK, -1, KEPT, 102),  # teahouse kitchen
        (86, PETROL, ASH, PEARL, BROWN, 0, RUBBED, 98),  # steaming bamboo
        (96, SILT, WINE, REED, GREY, -1, KEPT, 101),  # millet porridge
        (99, COAL, CLAY, FLAX, BROWN, 2, RUBBED, 99),  # charcoal brazier
        (113, INDIGO, FLAX, CORD, BLACK, 0, KEPT, 97),  # noodle cook
        (117, LICHEN, BISTRE, SAND, BROWN, 1, KEPT, 101),  # bun cook
        (187, DUSK, TAR, OAT, GREY, -1, RUBBED, 98),  # hostel kitchen
        (211, RAIN, INK, FAWN, GREY, 1, FADED, 102),  # lodge cook, flour
        (230, FIR, COAL, SAND, BLACK, 0, KEPT, 103),  # pilgrim soup
        (274, MULBERRY, ASH, SAND, BROWN, 1, DUST, 100),  # visitor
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
        (57, PETROL, OAT, CORD, BLACK, -1, KEPT, 101),  # ship register, ivory sleeves
        (66, PINE, SILT, SEAL, BROWN, 0, RUBBED, 98),  # parcel clerk, wax tags
        (68, PLUM, CLOUD, SOOT, BLACK, -1, KEPT, 99),  # pine soot, letters
        (75, SILT, PETROL, FLAX, GREY, 2, FADED, 103),  # wharf tallies
        (79, WINE, INDIGO, TAR, BLACK, -2, KEPT, 100),  # council secretary, bone pin
        (115, ASH, CLOVE, SHELL, BROWN, -1, KEPT, 97),  # doorway copy desk
        (199, MULBERRY, TEAL, BRICK, BLACK, 0, KEPT, 102),  # broker, vermilion seals
        (232, SAGE, NIGHT, SAND, GREY, 1, KEPT, 98),  # pilgrim registrar
        (280, INDIGO, ROSE, WINE, BLACK, 0, KEPT, 101),  # visitor
        (281, TEAL, OCHRE, FLAX, BROWN, 2, DUST, 103),  # visitor
        (282, STONE, OLIVE, SEAL, BROWN, -1, KEPT, 100),  # visitor
        (283, CEDAR, LICHEN, SALT, BLACK, 1, DUST, 99),  # visitor
        (284, MAUVE, SOOT, OAT, GREY, -1, KEPT, 97),  # visitor
    ),
    11: (  # Constable. Contrast the lower panels with the chest. Keep oxblood on the sash and vents.
        (47, BARK, REED, SEAL, BLACK, 1, RUBBED, 102),  # market patrol, iron bracer
        (49, PETROL, OAK, CORD, BROWN, 0, KEPT, 99),  # market at night, lacquer
        (76, RAIN, BISTRE, CORD, GREY, 2, FADED, 103),  # bridgehead, cart tracks
        (92, WOAD, SLATE, WINE, BLACK, -1, KEPT, 98),  # lantern street night patrol
        (143, SAGE, BARK, CORD, BLACK, 1, KEPT, 101),  # maroon sash
        (156, FIR, PETROL, SEAL, BROWN, 1, DUST, 100),  # lantern, muddy steps
        (161, CLAY, CLOVE, SEAL, GREY, 2, FADED, 97),  # terrace notices
        (216, INDIGO, NIGHT, WINE, BLACK, 2, RUBBED, 103),  # quay, maroon sash
        (234, MULBERRY, RAISIN, SEAL, BROWN, -1, KEPT, 98),  # night arch, shade
        (237, REED, INDIGO, CORD, BLACK, 2, FADED, 101),  # arch, salt grit
        (241, PLUM, NIGHT, WINE, BLACK, 1, RUBBED, 99),  # quay, mooring lines
        (285, OLIVE, MOSS, CORD, GREY, 1, DUST, 97),  # visitor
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
        (29, PETROL, PEARL, NIGHT, BLACK, -1, KEPT, 101),  # porcelain, pale glaze
        (36, MOSS, UMBER, OAT, GREY, 0, KEPT, 99),  # tea twists
        (41, INDIGO, CLOVE, SAND, BROWN, -2, KEPT, 98),  # tasting cups
        (64, INK, STONE, FAWN, BLACK, -1, KEPT, 103),  # hostel at night
        (95, BARK, FOG, FLAX, BROWN, 1, DUST, 100),  # saddle cloths, lodging
        (101, MAUVE, CYPRESS, SHELL, BROWN, 0, KEPT, 97),  # slope guesthouse
        (110, FIR, OAT, OCHRE, BLACK, -1, KEPT, 101),  # paper fans
        (114, WINE, OAK, FAWN, BROWN, 1, RUBBED, 102),  # noodle server
        (116, PLUM, SAGE, INK, GREY, -1, KEPT, 99),  # tailor, wool seams
        (136, LICHEN, COAL, PEARL, BLACK, 0, KEPT, 103),  # guesthouse linen
        (186, SILT, NIGHT, SAND, GREY, 1, RUBBED, 97),  # folded waist towel
        (222, PINE, RAIN, FLAX, BLACK, 2, FADED, 100),  # shelter tea
        (290, ROSE, ASH, SEAL, BROWN, 1, DUST, 98),  # visitor
    ),
    14: (  # Lantern maker. Work coats behind the lantern, the paper stays bright.
        (50, WINE, NUT, OAT, BROWN, 0, KEPT, 100),  # warm pewter
        (85, INK, OCHRE, ASH, BLACK, -1, KEPT, 98),  # night candles
        (89, PLUM, TAR, OCHRE, GREY, -2, KEPT, 101),  # storyteller, paper fan
        (91, SMOKE, INK, FLAX, GREY, 0, RUBBED, 97),  # brush tips, ash stick
        (93, REED, CLOVE, SALT, GREY, 1, RUBBED, 98),  # wick twister
        (108, PINE, SAND, CORD, BLACK, 1, RUBBED, 102),  # tea pan
        (111, RAIN, SILT, SEAL, GREY, 1, FADED, 99),  # parasols, bamboo stick
        (121, MULBERRY, SALT, SAND, BROWN, -1, KEPT, 103),  # waxed silk, bookbinder
        (134, PETROL, SILT, TAR, BLACK, 0, KEPT, 101),  # gate chain
        (212, INDIGO, CYPRESS, FLAX, GREY, -1, KEPT, 100),  # lodge at night
        (218, STONE, UMBER, CLOVE, GREY, 0, KEPT, 97),  # offering table
        (225, CEDAR, SLATE, FAWN, BROWN, 2, RUBBED, 102),  # street wicks
        (291, RIVER, BISTRE, INK, BLACK, 1, DUST, 103),  # visitor
    ),
    15: (  # Instructor. Contrasting wraps against the long coat.
        (70, FIR, LICHEN, SAND, BLACK, 0, KEPT, 101),  # parcel guard
        (82, SLATE, INK, FLAX, BROWN, 2, FADED, 99),  # yard drills
        (97, OLIVE, ASH, CLOVE, BLACK, 1, DUST, 103),  # caravan guard
        (122, CLOUD, PINE, SAND, GREY, -1, KEPT, 97),  # sword teacher, dust
        (132, PETROL, REED, SEAL, BLACK, 2, RUBBED, 102),  # drill teacher, red hair band
        (139, ROSE, NIGHT, PEARL, BROWN, -1, KEPT, 98),  # sword master
        (200, INDIGO, COAL, CORD, BROWN, 1, KEPT, 100),  # store guard, red hairband
        (204, SMOKE, OAT, IRON, BLACK, 2, FADED, 103),  # terrace, linen bindings
        (292, UMBER, SALT, SEAL, GREY, 2, DUST, 99),  # visitor
        (293, MULBERRY, MOSS, FLAX, BLACK, 0, KEPT, 101),  # visitor
        (294, SAGE, INDIGO, OCHRE, BROWN, 1, DUST, 97),  # visitor
        (295, WINE, FLAX, SOOT, BLACK, -1, KEPT, 102),  # visitor
        (296, TEAL, UMBER, FOG, GREY, 1, RUBBED, 98),  # visitor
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
        (78, CLAY, OLIVE, INDIGO, BROWN, 2, FADED, 101),  # west orchard, blue ribbon
        (128, BARK, CELADON, REED, GREY, 2, RUBBED, 97),  # herb beds, cherrywood stick
        (145, PLUM, COAL, WINE, BLACK, -1, KEPT, 102),  # spinning yarn
        (150, PETROL, SLATE, FLAX, BROWN, 1, RUBBED, 100),  # kitchen radishes
        (151, MULBERRY, SAGE, SAND, GREY, 0, KEPT, 98),  # persimmon peeler
        (157, RAIN, OLIVE, OAT, GREY, 2, FADED, 99),  # fork orchard, gravel
        (163, MOSS, IRON, FAWN, BLACK, 2, FADED, 103),  # reed mats, seedlings
        (166, SLATE, REED, BISTRE, GREY, 2, RUBBED, 97),  # high terrace
        (175, PINE, NIGHT, BRICK, BLACK, 1, KEPT, 101),  # chilli strings
        (176, LICHEN, CLOVE, SAND, BROWN, 1, FADED, 98),  # thyme at the waist
        (182, WINE, STONE, CLOVE, BLACK, -1, KEPT, 100),  # silk basin
        (198, INDIGO, OAT, CORD, GREY, 0, RUBBED, 99),  # silk reel
        (303, REED, SLATE, SOOT, BROWN, 2, DUST, 103),  # visitor
    ),
    18: (  # Weaver. Pick out the band between jacket and pleats.
        (112, IRIS, BISTRE, REED, BLACK, 0, KEPT, 103),  # woven tape
        (144, FIR, CYPRESS, OAT, BROWN, -1, RUBBED, 98),  # loom beam
        (153, SLATE, FAWN, SEAL, BLACK, 0, KEPT, 101),  # cotton bolts
        (160, UMBER, TEAL, FLAX, GREY, 1, RUBBED, 97),  # coarse hemp warp
        (169, WINE, SALT, COPPER, BLACK, 0, KEPT, 102),  # fringed sash
        (174, MOSS, NIGHT, SAND, BROWN, 2, FADED, 100),  # fruit screens
        (179, CEDAR, ASH, SALT, GREY, 1, RUBBED, 99),  # blanket nap
        (184, PINE, SALT, BRICK, BLACK, 1, FADED, 103),  # pinned selvedges
        (189, PLUM, OLIVE, PEARL, BROWN, -1, KEPT, 98),  # twisted silk
        (197, ROSE, IRON, CYPRESS, BROWN, 2, FADED, 101),  # hill blossoms
        (201, RIVER, SOOT, FOG, BLACK, -1, KEPT, 97),  # hemmed towels
        (205, OLIVE, CLAY, BISTRE, GREY, 1, RUBBED, 99),  # sacking strips
        (304, STONE, DUSK, OCHRE, GREY, 0, DUST, 102),  # visitor
    ),
    19: (  # Mender. Padded jackets behind the jar and tool, quiet seams.
        (26, SLATE, TAR, SAND, BROWN, 2, RUBBED, 103),  # sailmaker, brass grommets
        (32, REED, PINE, BISTRE, GREY, 1, RUBBED, 98),  # sail twine
        (39, INK, FLAX, FIR, BLACK, 0, KEPT, 101),  # indigo mending
        (54, FIR, CLOVE, SALT, GREY, 0, KEPT, 97),  # tea packer
        (69, PETROL, CLAY, IRON, BLACK, 1, RUBBED, 100),  # parcel cords
        (109, COAL, CELADON, CORD, GREY, -1, KEPT, 99),  # hilt fitter
        (118, BARK, NIGHT, FLAX, BROWN, 1, RUBBED, 102),  # kiln
        (158, RAIN, ASH, REED, GREY, 2, FADED, 98),  # clay drying racks
        (177, MULBERRY, STONE, FLAX, BROWN, 0, KEPT, 101),  # cotton dust
        (192, ROSE, FIR, TAR, GREY, 1, RUBBED, 100),  # straw sandals
        (196, LICHEN, SMOKE, BRICK, BLACK, 1, RUBBED, 103),  # bamboo splints
        (220, PLUM, RAIN, OAT, GREY, 2, FADED, 97),  # pine needles
        (305, STONE, CEDAR, INK, BROWN, 1, DUST, 99),  # visitor
    ),
    20: (  # Water carrier. The vest stays hide. Let the shirt define the shoulder.
        (53, OLIVE, NUT, IRON, BLACK, 1, RUBBED, 101),  # chest porter
        (61, ASH, WOAD, CORD, BROWN, 0, KEPT, 99),  # weighing hall, headband
        (73, BARK, CEDAR, SAND, BLACK, 1, RUBBED, 103),  # cedar stacks
        (103, RAIN, FIR, SALT, BROWN, -1, KEPT, 98),  # bath water
        (130, INK, BARK, FLAX, GREY, 1, DUST, 100),  # courier trunks
        (138, COAL, RAISIN, REED, BLACK, 0, RUBBED, 97),  # pot soot
        (146, PETROL, STONE, SEAL, BROWN, 2, FADED, 102),  # pier hoist
        (168, FIR, UMBER, PEARL, BLACK, 2, RUBBED, 99),  # sluice grate
        (195, MOSS, WINE, IRON, BLACK, 2, FADED, 103),  # drying poles
        (223, CEDAR, SILT, IRON, GREY, 1, RUBBED, 101),  # split oak
        (245, LICHEN, RAISIN, INK, BROWN, 2, FADED, 98),  # roof tiles
        (249, CLAY, SILT, CORD, BLACK, 1, DUST, 102),  # beacon logs
        (306, RAISIN, CYPRESS, SAND, GREY, 2, DUST, 97),  # visitor
    ),
    21: (  # Florist. Pull back the jacket colour beside the peonies.
        (28, MOSS, COAL, PEARL, BROWN, 1, RUBBED, 99),  # tea sorter
        (37, MAUVE, PINE, SHELL, BLACK, 2, FADED, 102),  # paper petals
        (102, PETROL, CELADON, CORD, BLACK, 0, KEPT, 100),  # lodge host
        (106, INDIGO, SHELL, PEARL, BROWN, -1, KEPT, 97),  # dumpling board
        (127, TEAL, COAL, OCHRE, BLACK, -1, KEPT, 103),  # painted silk
        (141, MULBERRY, SMOKE, OAT, BLACK, -2, KEPT, 101),  # teahouse night host
        (142, REED, DUSK, SALT, GREY, 0, RUBBED, 98),  # sesame cakes
        (155, UMBER, LICHEN, BRICK, BROWN, 1, FADED, 102),  # dried fruit
        (178, SAGE, WINE, SAND, BROWN, 2, FADED, 97),  # flower beds
        (181, PLUM, PEARL, COPPER, BLACK, 1, DUST, 100),  # cloth peddler
        (215, SILT, BISTRE, FLAX, GREY, 0, RUBBED, 101),  # sandalwood incense
        (238, CLOUD, SOOT, SEAL, BLACK, -1, KEPT, 99),  # folded paper
        (307, PINE, MAUVE, SAND, BROWN, 1, DUST, 103),  # visitor
    ),
    22: (  # Attendant. One calm robe with narrow bands below the bronze crown.
        (242, RAIN, CLOVE, FAWN, GREY, -1, KEPT, 103),  # sea tablets
        (243, CEDAR, OAT, OAK, BROWN, 1, DUST, 97),  # wayside censer
        (248, PINE, PEARL, SEAL, BLACK, 1, FADED, 100),  # headland altar
    ),
    23: (  # Signal keeper. A tunic against the cape, small ties near the flag.
        (206, PINE, MADDER, NIGHT, BROWN, 2, FADED, 101),  # hill relay
        (207, WINE, ASH, SAND, BLACK, 0, RUBBED, 99),  # tower shutters
        (208, STONE, COAL, SEAL, GREY, 2, RUBBED, 98),  # landing lamp
        (209, INDIGO, IRON, FLAX, BLACK, 2, FADED, 102),  # east bay
        (214, OLIVE, LICHEN, FOG, BROWN, 1, FADED, 103),  # point headscarf
        (217, MULBERRY, BARK, OAT, BLACK, -1, KEPT, 97),  # shrine lamps
        (233, TEAL, NIGHT, SAND, BROWN, 2, RUBBED, 100),  # landing arch
        (236, INK, INDIGO, BISTRE, GREY, 2, DUST, 99),  # sea path
        (240, RAIN, OAK, CORD, BLACK, 2, FADED, 101),  # cliff wind
        (250, CEDAR, MOSS, TAR, BLACK, 1, RUBBED, 98),  # resin oil
        (308, SAGE, SILT, OAT, GREY, 2, DUST, 103),  # visitor
        (309, SMOKE, BISTRE, PEARL, BROWN, 1, KEPT, 97),  # visitor
        (310, PLUM, PETROL, INK, BLACK, 0, DUST, 102),  # visitor
    ),
    24: (  # Watchman. Subdued coats below the lamellar and a dark red sash.
        (213, MOSS, OCHRE, WINE, BLACK, 1, RUBBED, 101),  # point watch
        (219, INDIGO, RIVER, CORD, BROWN, 0, KEPT, 97),  # tower watch
        (239, LICHEN, DUSK, SEAL, GREY, 2, FADED, 103),  # cliff watch
    ),
}
