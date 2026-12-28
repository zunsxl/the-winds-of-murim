"""One table for every slot: physical tile size, master material and response. Shared by the importer, builder and docs."""

DEFAULTS = dict(
    Macro=.13,          # brightness drift between areas, share of albedo
    Hue=.035,           # warm and cool drift
    Porous=.6,          # 0 sealed, 1 soaks up water and darkens
    Streak=.10,         # weathering that exposed walls carry without any paint
    Tide=1.0,           # 0 for things that never stand in the water
    MossGain=1.0, MossBase=0.0,
    WearRough=-.10,     # roughness change where vertex G is 1
    Detail=.55,         # strength of the fine tooth
    Metal=0.0, RoughAdd=0.0, AOPower=1.0,
    Spec=.5,            # reflectance at normal incidence, lower for fibres and leaves that hide it
    PuddleGain=1.0,
    Relief=1.0,         # strength of the texture's own normal
    Cover=22.0,         # cm a thing may lie below the highest surface and still count as open. Tiles and stones need relief, a rafter none
    SwayCm=0.0,
    LampReach=0.0,      # cm. Nearer to a street lantern's lamp than this, take no more light than at this distance
)
GRIME = (.33, .305, .26)


def s(master, size, **p):
    wear = p.pop("wear", (1.35, 1.33, 1.28))
    grime = p.pop("grime", GRIME)
    return dict(master=master, size=size, wear=wear, grime=grime, p={**DEFAULTS, **p})


SLOTS = {
    # timber: V along the grain
    "Timber_Dark": s("Surface", (1.2, 2.4), Cover=4, Relief=.35, Runs=.25, Porous=.55, wear=(1.9, 1.75, 1.6), WearRough=-.16, Streak=.10, grime=(.42, .37, .32), LampReach=80),
    "Timber_Worn": s("Surface", (1.2, 2.4), Cover=4, Runs=.25, Porous=.8, wear=(1.3, 1.26, 1.2), Streak=.2, FreshGrain=1.0),
    "Timber_Pale": s("Surface", (.8, 1.6), Cover=4, Runs=.25, Porous=.7, wear=(.86, .80, .72), Streak=.12),
    "Timber_Lacquer": s("Surface", (.8, 1.6), Cover=4, Runs=.25, Porous=.1, wear=(2.6, 2.4, 2.2), WearRough=.22, MossGain=.4, Detail=.15, Streak=.08),
    # walls
    "Plaster_Lime": s("Plaster", (2.4, 2.4), Porous=.75, Macro=.10, Streak=.11, CoreBase=.018, wear=(.90, .87, .80), WearRough=.03),
    "Plaster_Damp": s("Plaster", (2.4, 2.4), Porous=.9, Macro=.16, Streak=.20, CoreBase=.06, MossBase=.03, wear=(.88, .86, .80), WearRough=.03),
    "Stone_Ashlar": s("Surface", (2.0, 2.0), Runs=.2, Porous=.55, Streak=.15, MossBase=0, grime=(.40, .39, .35), wear=(1.18, 1.17, 1.14), WearRough=-.18),
    "Stone_Rubble": s("Surface", (2.4, 2.4), Runs=0, Porous=.6, Streak=.14, MossBase=0, wear=(1.15, 1.14, 1.1)),
    "Stone_Pale": s("Ground", (1.4, 1.4), DrainDepth=0, Slab=.9, Runs=.3, PuddleGain=.8, vista=(.26, .25, .22), Porous=.85, Streak=.12, wear=(1.06, 1.05, 1.03), WearRough=-.2),
    "Brick_Grey": s("Surface", (.96, .96), Porous=.85, Streak=.14, MossBase=0),
    "Tile_Roof": s("Surface", (2.0, 2.0), Runoff=.86, Spec=.34, Porous=.6, Macro=.24, MossBase=.03, Streak=.05, Tide=0, grime=(.5, .48, .44)),
    "Tile_Ridge": s("Surface", (1.0, 1.0), Runoff=0.98, Spec=.34, Porous=.45, Macro=.2, MossBase=.03, Streak=.1, Tide=0, grime=(.5, .48, .44)),
    # underfoot
    "Stone_Paver": s("Ground", (2.0, 2.0), DrainDepth=0, Slab=1.0, Runs=.1, Porous=.92, Macro=.17, MossBase=0, grime=(.46, .45, .42), wear=(1.22, 1.21, 1.18), WearRough=-.24),
    "Stone_Step": s("Ground", (1.6, 1.6), TreadScour=.62, Slab=.8, Runs=.1, Streak=.03, Porous=.90, MossBase=0, grime=(.46, .45, .41), wear=(1.16, 1.15, 1.12), WearRough=-.28, PuddleGain=.6),
    "Earth": s("Ground", (2.5, 2.5), Film=0.1, Spec=.28, Porous=.95, Macro=.22, wear=(1.18, 1.14, 1.08), PuddleGain=.62, Detail=.4, vista=(.085, .078, .052)),
    "Gravel": s("Ground", (1.6, 1.6), DrainDepth=0, Film=0.22, Spec=.38, Porous=.82, Macro=.15, PuddleGain=1., Detail=.3, vista=(.115, .110, .098)),
    "Turf": s("Ground", (1.8, 1.8), Film=0.0, Spec=.03, Porous=.80, Macro=.26, Hue=.07, MossGain=.3, PuddleGain=.12, Detail=0, Tide=.8, vista=(.062, .072, .032), Season=.45),
    "Mud_Tidal": s("Ground", (3.0, 3.0), Film=0.9, Porous=.7, Macro=.2, MossGain=.6, PuddleGain=1.3, Tide=.25, Detail=.2, vista=(.070, .066, .054)),
    "Moss": s("Ground", (.8, .8), Film=0.0, Spec=.03, Porous=.8, Macro=.25, Hue=.07, MossGain=.2, PuddleGain=0, Tide=.5, Detail=0, vista=(.026, .037, .020), Season=.12),
    "Rock_Cliff": s("Ground", (4.0, 4.0), Film=0.6, Porous=.5, Macro=.22, Streak=.35, MossBase=.07, PuddleGain=.5, Detail=.8, vista=(.100, .104, .098)),
    # trades and rooms
    "Bamboo": s("Surface", (.30, .90), Runs=.2, Porous=.35, Macro=.16, MossGain=.6, wear=(1.2, 1.16, 1.08), LampReach=130),
    "Wicker": s("Surface", (.32, .32), Runs=.2, Porous=.6, Macro=.18, MossGain=.4, Detail=.2),
    "Iron": s("Surface", (.50, .50), Porous=.0, Metal=1, MossGain=.2, wear=(1.9, 1.9, 1.9), WearRough=-.2, Detail=.2, Streak=.05),
    "Bronze": s("Surface", (.50, .50), Porous=.0, Metal=1, MossGain=.3, wear=(1.35, 1.3, 1.2), WearRough=-.16, Detail=.2, Streak=.05),
    "Ceramic_Celadon": s("Surface", (.30, .30), Porous=.0, Macro=.08, MossGain=.2, WearRough=.15, Detail=0, Tide=0, Streak=0),
    "Ceramic_Brown": s("Surface", (.60, .60), Porous=.1, Macro=.12, MossGain=.4, WearRough=.2, Detail=.1, Streak=.05),
    "Lacquer_Cinnabar": s("Surface", (.80, .80), Cover=4, Porous=.1, Macro=.16, MossGain=.3, wear=(.42, .62, .70), WearRough=.2, Detail=.1, Streak=.12, LampReach=100),
    "Ink_Black": s("Surface", (.30, .30), Porous=.2, Macro=.05, MossGain=0, wear=(2.5, 2.4, 2.3), Detail=0, Streak=0, Tide=0),
    "Food_Mixed": s("Surface", (.48, .48), Porous=.4, Macro=.05, MossGain=0, Detail=0, Streak=0, Tide=0),
    # things that move
    "Bark": s("Bark", (.80, 1.60), Runs=.2, Spec=.3, Porous=.8, Macro=.18, MossBase=.10, Streak=.1, SwayCm=16, WindChannelB=0, Fibre=0),
    "Rope": s("Bark", (.10, .20), Runs=.2, Porous=.7, Macro=.12, MossGain=0, Detail=0, Streak=0, SwayCm=6, WindChannelB=1, Fibre=1, LampReach=130),
    "Straw": s("Bark", (.80, .80), Runs=.2, Spec=.3, Porous=.6, Macro=.06, MossGain=0, Detail=0, Streak=.05, SwayCm=4, WindChannelB=1, Fibre=1),
    "Cloth_Flax": s("Cloth", (.36, .36), Runs=.2, Spec=.3, Porous=.9, Macro=.12, MossGain=0, Detail=0, Streak=.12, Tide=0, SwayCm=13, wear=(1.18, 1.16, 1.12), Through=.32),
    "Cloth_Indigo": s("Cloth", (.36, .36), Runs=.2, Spec=.3, Porous=.8, Macro=.15, MossGain=0, Detail=0, Streak=.08, Tide=0, SwayCm=13, wear=(1.35, 1.40, 1.45), Through=.30),
    "Cloth_Ochre": s("Cloth", (.36, .36), Runs=.2, Spec=.3, Porous=.85, Macro=.13, MossGain=0, Detail=0, Streak=.1, Tide=0, SwayCm=13, wear=(1.25, 1.22, 1.2), Through=.32, LampReach=130),
    "Cloth_Sail": s("Cloth", (.60, .60), Runs=.2, Spec=.3, Porous=.85, Macro=.24, MossGain=0, Detail=0, Streak=.35, Tide=0, SwayCm=9, wear=(1.25, 1.24, 1.2), Through=.22),
    # paper
    "Paper_Window": s("Paper", (.80, .80), Glow=.24, tint=(1.0, .70, .40), Daylight=1.6),
    "Paper_Plain": s("Surface", (.50, .50), Porous=.8, Macro=.05, MossGain=0, Detail=0, Streak=.1, Tide=0, wear=(.85, .8, .7)),
    "Paper_Lantern": s("Lantern", (.32, .32), Glow=.62, tint=(1.0, .62, .30)),
    "Paper_Lantern_Red": s("Lantern", (.32, .32), Glow=.60, tint=(1.0, .125, .040), NearGlow=4.5),
    "Ember": s("Ember", (.40, .40), Glow=5.0, tint=(1.0, .26, .045)),
    # Leaves use atlas UVs. Tree attachments follow Bark. Flexible stems pin the roots at weight zero.
    "Leaf_Broad": s("Leaf", (1, 1), PinRoot=1, SwayCm=16, Gloss=.30, Season=.12, Fall=0.0, Flutter=1.0, Through=1.0),
    "Leaf_Willow": s("Leaf", (1, 1), SwayCm=16, Gloss=.16, Season=.75, Fall=.9, Flutter=.15, Through=.85),
    "Leaf_Pine": s("Leaf", (1, 1), PinRoot=1, SwayCm=16, Gloss=.18, Season=.05, Fall=0.0, Flutter=.3, Through=.5),
    "Leaf_Bamboo": s("Leaf", (1, 1), PinRoot=1, SwayCm=9, Supple=1, Gloss=.20, Season=.15, Fall=0.0, Flutter=1.6, Through=.9),
    "Leaf_Persimmon": s("Leaf", (1, 1), PinRoot=1, SwayCm=16, Gloss=.34, Season=.85, Fall=.92, Flutter=.9, Through=1.0),
    "Leaf_Maple": s("Leaf", (1, 1), PinRoot=1, SwayCm=16, Gloss=.18, Season=1.0, Fall=.9, Flutter=1.2, Through=.95),
    "Grass_Blade": s("Leaf", (1, 1), SwayCm=30, Supple=1, Gloss=.05, Season=.45, Fall=0.0, Flutter=1.2, Through=.9, Stand=1),
    "Reed": s("Leaf", (1, 1), SwayCm=12, Gloss=.05, Season=.6, Fall=0.0, Flutter=1.0, Through=.9),
    "Water": s("Water", (1, 1)),
}
# Instances outside the slot list. Ground_Blend goes on slot Earth of group Terrain: vertex G gravel, B turf, earth the rest.
# Rubble_Wall goes on slot Stone_Rubble of group Houses: flat sheets that need the joints drawn on them.
EXTRA = {"Rubble_Wall": s("Surface", (2.4, 2.4), tex="Rubble_Wall", Runs=0, Porous=.6, Streak=.14, wear=(1.15, 1.14, 1.1)),
         "Ground_Blend": s("Blend", (2.5, 2.5), Macro=.22, MossGain=.0, Tide=.9)}
SHARED = {"Macro": "BC7", "Streaks": "MASKS", "Rain": "BC7", "Detail": "MASKS", "Water": "BC7", "Foam": "MASKS", "Lamps": "TABLE"}
NO_TEXTURE = ("Ember", "Water")
EXTRA_SETS = ("Plaster_Core", "Rubble_Wall")
CORE_SIZE = (1.92, 1.92)
