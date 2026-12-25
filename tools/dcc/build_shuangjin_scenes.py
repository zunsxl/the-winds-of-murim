"""ARCH-008: compile SJ022 street beats and hub pitches, no sibling FBXs.

Scenes.json and Stalls.json retain the v3 supplier/seed records. Item poses
are relative to the *seed*, not their supports. workAnchorCm is the back
edge of the fitted pitch, facing local -Y. Use the resolved steam and cover
coordinates for the batched city effects, not the unfitted hub seed boxes.
"""
import argparse
from collections import Counter, defaultdict
from math import atan2, ceil, cos, degrees, floor, hypot, radians, sin
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'city'))
import shuangjin_common as sj
import shuangjin_street_levels as street
import shuangjin_v3_geom as geo

OUTPUT = sj.ROOT/'Staging/City/Scenes'
STREETS = {'street','quay','alley','stair_street'}
TRADE = dict(S='Stall', G='Goods', F='Freight', N='Fishing', A='Amenity', D='Domestic',
             P='Garden', R='Ritual')
TRACE = dict(C='Ceramic', O='Document', M='Meal', T='Textile', I='Personal', H='Medicine')

# One beat per SCN, in supplier order. Colon lists sit on the preceding
# counter/bench. Distinct tasks, not the cyclic placeholder seed items.
WORK = (
    ( # D1: inbound tea through fish landing and shipwrights' repairs
        'CheckInboundTea S3 F1 A2:G4,O1 F2',
        'DrySailPatches D3 A1 N4 N3',
        'BlessFirstCargo R2 F3 A5:G1,C1',
        'SortSparStock N7 F6 A5:I1,O2 N8',
        'UnloadCuringTubs F7 N2 A4 G3 F4',
        'RestringNet N1 N12 A9:T4,I3 N6',
        'SellSailCloth D2 S2:G6,G12 F8',
        'TeaAtDispatch A6:G5,C2 F9 A3 F10',
        'TagFishTraps N10 S2:O3,G2 N14 F11',
        'RinseNets N5 D1 D7 N16',
        'MarkFreightForShrine F12 A10:O4,G7 R3 F14',
        'SpliceSweeps N11 N20 F15 A13:I4 N9',
        'UnrollTowline N24 A7 F33 N13',
        'PatchWickerTraps N26 N18 A25:T9,I12',
        'PairSculls N15 A17:T17 N19',
        'TieDownTea F34 F35 A21:O2,I8 N22',
        'LoadBarrow F36 N21 F37 G8',
        'CoilBowLines A11 N17 N25 A29:I10',
        'DrySaltFish S26:G49,G53,G56 N23 N2',
        'SealSampanCrates F38 A14:G14,O6 N3',
        'LashTimber N7 A19 N20 F39',
        'LoadHampers F40 F3 G15 N14 D8',
        'RepairBridle N1 A23 D4 A9:T22,I16',
        'ProvisionFerry A27 N8 S34:G19,G51,C8 F25',
    ),
    ( # D2: spice, porcelain, tea, silk and market packing
        'FitSpiceDrawers S6:G8,G11,O5 F16 A7',
        'OpenStarAnise S7 F5 G12 N18',
        'BindGrainHampers S27 N13 F19 G17',
        'CutIndigoBolts S8 D6 A17',
        'TeaBesideFolio S10:G4,C3,O6 P1 G9',
        'WeighTeaOnAccount S15 F1 A14:O7,G1 F18',
        'DryBookCloth D11 A5:T8,O8 P2 F20',
        'LayOutVotiveSilk S12 R4 G18 F21',
        'RepairSilkFrame S11 D10 G24 N15',
        'DecantRice S31 F23 A8 G23 F22',
        'LashGlazeCrates N17 F24 S14:C4,C5,G15',
        'SortSealedPots S12 G21 G27 A12',
        'WrapSubscription S18:O9,G13,C6 F25 P3',
        'MeasureSashSamples S19 D14 G30 F26',
        'SteamDyeLengths D15 S16 G36 D5',
        'SetOutDriedBuds S19 R6 G29 P4',
        'RationTeaBricks S22:G20,G25 G26 F11 P25',
        'LoadHandcart F32 G22 G28 G37 D25',
        'StringPeppers S30:G50,G52 G54 F17 G5',
        'RackDriedHerbs S26:G55,G49,H4 P26 A28',
        'OfferColdPlums S35 G41 G47 P27',
        'FoldHemp D27 S14:T18,T2 F14',
        'GrindSpice A24 A26:H5,G43 D28',
        'WashCeladon D13 A22:C20,C22,C24 A16 P28',
        'PressTeaCakes S3 S10:G38,G39,O12 F31',
        'BoilStarch D26 G34 S23 F3',
        'CrateFruit F29 S2:G31,G32,G35 D12',
        'StackRiceMeasures S28 G42 A12 G46',
        'CheckWeaverInvoice D22 A30:O14,G24 F24',
        'RefillPickleJars G33 G45 A20 D9 P29',
        'LoadTeaScales F13 S15 G40 G44 P30',
        'SetBrocadeSamples S32 S18:T3,T7 D3',
    ),
    ( # D3: bonded cargo and silver exchange
        'AssayAtCounter S22:G14,O10,I5 F27 A11',
        'ReconcileTeaManifest A18:G4,C7 F1 G19 F28',
        'NotarizeTea S3 A2:O11,G4 F1 G25 F29',
        'AirDocumentCovers D19 A9:O12,T9 P5',
        'DispatchVotivePapers R1 F30 A6:O13 G26',
        'RefitCourierChest F13 F31 N19 A15',
        'OpenBondedStock F17 S23 G20 F32',
        'RebindInspectionNet N21 S2:O14,G31 N22 A16',
        'CollectHarborDues F21 S34:O15,O17,G10 A26:C14',
        'SealBullion F30 A10:O22,I7 F26',
        'WeighSilver F34 S15 A22:G4,O23 P8',
        'AuditSpiceBales S10:O4,G17 F20 F7 G35',
        'RecordTaxReceipts A14:O9,I9 F33 A17:T5',
        'DispatchGuildRunner F36 A9:G1,O3 P4',
    ),
    ( # D4: kitchen deliveries and street dining
        'ServeNewTea S20 A10:G35,C9,M3 P8',
        'PourFirstWine R10 G33 P6 A20',
        'RefitInnBenches A13:T12,I7 D18 F4 A19',
        'StackGuestSupplies F16 S16 G37 G39',
        'MendServingSlings N24 D22 A17:T13,I8',
        'SellBoundAlbums S20 G38 P7 A2:O15,I9',
        'DryKitchenLinen D23 D9 A1:M1,C8 G32',
        'CheckKitchenTallies F22 S6:O16,G41,M4 D13',
        'RackWineCloths D7 A14:G45,C10 D17 P9',
        'PrepareFestivalWine R7 D4 A5:G43,M5',
        'RepairStageFrames N23 D2 S10:T16,I10',
        'UnpackInnMeals S28 A18',
        'ServeSoup A21 A22:C23,M12,C13 P2',
        'PlateScallions S18',
        'AirGuestBedding D27 A1:T22,T12 P9',
        'BottleRiceWine G21 S14:G9,C17,G15 A24',
        'ServeLateSupper A25 A26:M20,C28 G3 D5',
        'BankKitchenStores F27 A10:G13,M9 D20',
        'SteepOolong P4 A6:C5,C6,M10 A5:T2',
        'StackSweetBuns S35 A14:M7,M2 D1',
        'OfferNightTea A29 A30:C16,M17,C25 P3',
        'LiftShutters D14 A9:I16,T4 F21 N4',
        'PostGuestAccounts A2:O20,I12 G43 F31 R9',
        'LayTeahouseTrays S26:C31,M11,C26,M5 A17 P6',
    ),
    ( # D5: household work between wells and garden walls
        'DeliverPaperBales F2 A1:O17,G46 P10',
        'PatchCarryingNet N5 D8 A5:T17,I11 P11',
        'SetOutSewing D6 A9:T20,G48 D12',
        'SetGardenTea P12 A2:C12,M7 G47 P13',
        'TallySeedOrder P14 F14 A13:O18,G40',
        'RinseGardenAprons D11 P15 D16 D1',
        'FamilyOffering R8 P16 A17:M8,C13',
        'PatchLoomFrame D10 N3 D20 G42',
        'DivideNewStores F11 D21 A6:G34,M9',
        'DarnWovenSling D15 N8 A10:T21,I12 D24',
        'ReceiveScrollSeller P17 A14:O19,G28 F18',
        'VisitElders P18 A18:C14,G5,M10 A9',
        'InspectTailoring D18 A5:T24,O20 G22 P19',
        'HangRinsedCloth P20 D19 D5 P21',
        'RenewHomeAltar R9 G16 A13:C15,M11',
        'RepairGardenBench A17:I13,T1 P22 N11 D22',
        'RinseRootBalls P26 D25 P29 D28',
        'DryScholarRobes D27 D26 A21:O4,T10',
        'FetchWellWater D1 A16 D9 P12',
        'FrameEmbroidery D14 A29:T18,I12 P24',
        'SplitWinterStores F12 D20 A25:G10,G23',
        'PairPlanterStands P20 P25 D2 A17:I6',
        'TieBamboo P3 D10 A1:T8,G6 D8',
        'DressCourtyard P30 R21 D13 P23',
    ),
    ( # D6: processional offerings and incense
        'SetVotiveTea R11 A2:G11,C16 R12',
        'CountKitchenGifts F25 A6:O21,M12 G10 P23',
        'WashOfferingBowls D23 A1:C17,C18 D17 R14',
        'ReplenishIncense R13 R15 A10:O22,I14 G1',
        'RefitBellStand R16 N7 F6 P24',
        'UnpackScripture F9 A14:O23,G13 R5 F28',
        'TieIncenseBundles N12 G6 R7 A9:I15,O24',
        'SellVotivePackets S19 A18:G7,H1 R2 G12',
        'HangPrayers R17 S4 R18 P7',
        'RefreshProcession R19 A21:C18,M20 R22 D4',
        'TrimAltarLamps R20 A26:I6,G7 P29',
        'StagePilgrimGifts R21 R22 S12 F35',
    ),
)


# Offsets from the centre of each support, with the customer at -Y. Keep the
# place settings together when a pitch turns relative to its supplier.
PLACE_SETTINGS = {
    # The sailmaker leaves the patch at the drying end, a sewing roll
    # open at the near edge, a thread dish and a standing spool behind.
    ('SCN_D1_02', 'A1'): (
        ('T1', -34, 1, 3), ('I18', 9, -9, -6), ('I4', 13, 9, 4),
        ('I7', 51, 8, 0), ('I2', 46, -9, 2),
    ),
    # Two folded dye samples, with the working thread left between them.
    ('SCN_D2_04', 'A17'): (
        ('T5', -40, 0, -6), ('I7', -5, 8, 0), ('I11', 14, 8, 0),
        ('I14', 6, -11, 5), ('T8', 49, -2, 0),
    ),
    # Two sizes of drying frame behind the fresh crop. Leave the baskets
    # near the buyer and the handled storage jar on the merchant's side.
    ('STL_D2_013_Stock', 'S22'): (
        ('G51', -62, 18, -3), ('G50', -2, 17, 0), ('G39', 62, 18, 6),
        ('G31', -61, -23, 4), ('G41', -16, -21, -7),
        ('G37', 27, -23, 0), ('G35', 68, -22, 4),
    ),
    # Opposite the balance, a parcel lies open beside the last hot serving.
    ('STL_D2_021_Stock', 'S6'): (
        ('G32', -48, 17, 3), ('G51', 14, 18, 0), ('C4', 60, 17, 12),
        ('G47', -60, -23, -8), ('M4', -21, -22, 5), ('M2', 22, -18, -9),
        ('C22', 60, -17, 58), ('C1', 76, 0, 0),
    ),
    ('STL_D2_045_Stock', 'S2'): (
        ('G45', -60, 15, 5), ('G56', 3, 17, 0), ('G41', 63, 15, -4),
        ('G43', -50, -23, 1), ('G37', 4, -24, -4), ('M12', 54, -21, 9),
    ),
    # Middle arch, north side. The order at the end of the drying rack
    # is still open. Keep the scoop and the bowls on the customer side.
    ('STL_D2_049_Stock', 'S18'): (
        ('G51', -61, 19, 0), ('G32', 0, 18, 0), ('G33', 61, 18, -7),
        ('G43', -59, -23, -4), ('C2', -14, -21, 0),
        ('C6', 8, -23, 74), ('M16', 41, -22, 6), ('C1', 74, -22, 0),
    ),
    # Opposite the steps the clerk left the brush across the account.
    # Keep the tied stock behind the register and one parcel within reach.
    ('STL_D2_053_Stock', 'S30'): (
        ('G39', -62, 18, 0), ('G8', -1, 19, 0), ('G47', 61, 18, -6),
        ('G4', -51, -20, 4), ('T8', 8, -22, 0), ('M8', 61, -22, -5),
    ),
    # A tied order beside the open account book.
    ('STL_D4_016', 'A2'): (('G8', 14, 3, 0), ('O3', -33, -6, 86)),
    # The inn has opened one of the tied parcels from the awning shelves.
    ('SCN_D4_12', 'A18'): (
        ('M6', 21, -15, -8), ('C11', -25, -15, -6),
        ('G7', -25, 15, 3), ('M12', 21, 15, -6),
    ),
    # One bowl cleared, the other still full. Leave the tied cloth at the
    # vacant end of the bench and the handles within reach of the diners.
    ('STL_D4_022', 'S22'): (
        ('C22', 43, -28, -12), ('M2', -44, -18, 9), ('C29', -26, 10, 7),
        ('M7', -11, -11, -8), ('C2', 46, -2, 0), ('C9', 21, -10, 0),
        ('C1', -70, -11, 0), ('C4', 17, 17, 32),
    ),
    ('STL_D4_022', 'A21'): (('T4', 50, 1, -6),),
    # A drying rack and fresh ingredients behind the two finished servings.
    # The last empty plate has come off the bench to the front of the pass.
    ('SCN_D4_14', 'S18'): (
        ('M13', -15, -19, -7), ('G29', -16, 15, 6), ('M18', 38, -18, 11),
        ('C19', -61, -23, 5), ('G51', -61, 19, 0), ('G41', 30, 16, -9),
        ('C6', 70, -9, 79),
    ),
}

# Side stock sits on its own flagstone course. Local X side (-1/+1) or
# behind the pitch (0), gap in cm. Keep a porter's space at the cart handles.
DINING_RETURNS = {
    'SCN_D4_12': ('F8 G44', -1, 32),
    # The tub and waiting seat share the next course. Enter the serving
    # bay through the opening between the counter and the seat.
    'SCN_D4_14': ('D21 A9', -1, 80),
    'STL_D4_019': ('P3 G3', 0, 8),
    'STL_D4_022': ('P2', 0, 5),
    'STL_D4_025': ('A2:C2,M3,G5', 1, 60),
}

# Keep the v3 stall design, steam flag and serving street at these pitches.
LANTERN_STALLS = {
    'STL_D4_016': 'Produce S16 A2',
    'STL_D4_019': 'Produce S19 A1:G37,G31,G41',
    'STL_D4_022': 'StreetDining S22 A21',
    'STL_D4_025': 'Hawker S25',
}

# HUB_D3_01 Customs Weighing Yard odd stalls: bespoke maritime customs recipes
# replacing identical Produce + cloned A2:O3,O4 square tables.
CUSTOMS_STALLS = {
    'STL_D3_001': 'BulkDisplay S1 F9 G12',
    'STL_D3_003': 'Produce S3 G45 G3',
    'STL_D3_005': 'BulkDisplay S5 F6 G19',
    'STL_D3_007': 'Produce S7 G19 G15',
    'STL_D3_009': 'BulkDisplay S9 G39 G41',
    'STL_D3_011': 'Produce S11 F7 G41',
    'STL_D3_013': 'BulkDisplay S13 F12 G25',
    'STL_D3_015': 'Produce S15 G33 G7',
}

CUSTOMS_STOCK = {
    'STL_D3_001': 'A5:T8,O4',
    'STL_D3_003': 'A1:O11,C3',
    'STL_D3_005': 'F2',
    'STL_D3_007': 'F8',
    'STL_D3_009': 'A6:O10,G4',
    'STL_D3_011': 'F11',
    'STL_D3_013': 'P5',
    'STL_D3_015': 'A9:T4,O7',
}

# Registered span, offset along the link, companion X, lower flagstone Z.
# Pull the eastern header back from the fixed crossing lanterns at -3100.
BAZAAR_SHADES = (('CONN_D2_028', 0, -4510, 285.75),
                 ('CONN_D2_034', -25, -3577, 288.09375))

# Cart apron and its independent display strip (recipe, centre X/Y, yaw).
# Alternate street-side cooking with counters backed by a cart serving the
# outer aisle. Keep the cross-lane open between the two pairs of trestles.
BAZAAR_PITCHES = {
    'STL_D2_001': (('S1', -5085, -430, 0), ('F19 S7 G39', -5065, -135, 180)),
    # Face the supply bench out to West Loop, clear of its lantern mast.
    'STL_D2_005': (('S5', -5054, 493, 0), ('A1:G44,G45', -5200, 675, 270)),
    'STL_D2_009': (('S9 G39', -4737, -186, 169), ('S10:G51,G45,G50 S7', -4740, -442, 0)),
    'STL_D2_013': (('S13', -4740, 678, 180), ('S22 S19', -4740, 465, 0)),
    'STL_D2_017': (('S17', -4402, -444, 7), ('F1 S15', -4380, -171, 180)),
    'STL_D2_021': (('S21', -4380, 679, 180), ('S6', -4380, 461, 0)),
    'STL_D2_025': (('S25 F27', -4031, -200, 180), ('S27 A2:G43,G47', -4050, -412, 0)),
    'STL_D2_029': (('S29', -4045, 493, 0), ('S11 A2:G51,G47 F23', -4021, 691, 180)),
    'STL_D2_033': (('S33', -3731, -377, 0), ('S19 A2:G4,M4', -3732, -137, 180)),
    'STL_D2_037': (('S1', -3710, 677, 180), ('S10:G32,G39,G41', -3738, 465, 0)),
    'STL_D2_041': (('S5', -3426, -194, 180), ('S7 G39', -3420, -394, 0)),
    'STL_D2_045': (('S9', -3426, 677, 184), ('S2 G45', -3426, 456, 0)),
    # Leave the middle arch landing and both returns entirely clear.
    'STL_D2_049': (('S13 S36', -3295, -1113, 263), ('S18 S31', -3258, -628, 270)),
    'STL_D2_053': (('S17 S32', -2907, 899, 0), ('S30', -3163, 548, 23)),
}

# Refills within reach on the split-cane lower shelves. Heights are the
# measured upper faces in the finished FBXs, after the catalog fit. Keep
# the rear open for loading and leave the drawer pulls above the baskets.
BAZAAR_SHELVES = {
    ('STL_D2_001_Stock', 'S7'): (24.719496, (('G1', -24, -6, 0), ('G37', 23, -8, 3))),
    ('STL_D2_013_Stock', 'S19'): (23.767926, (('G31', -24, -9, 2), ('G7', 23, -5, -6))),
    ('STL_D2_021_Stock', 'S6'): (21, (('G44', -37, -10, 0), ('G35', 16, -18, 0), ('G41', 54, -12, 6))),
    ('STL_D2_033_Stock', 'S19'): (23.767926, (('G43', 16, -7, -5),)),
    ('STL_D2_049_Stock', 'S18'): (21, (('G44', -27, -6, 0), ('G35', 37, -11, 4))),
    ('STL_D2_049_Stock', 'S31'): (24.719496, (('G31', -25, -9, 0), ('G37', 23, -6, 4))),
    ('STL_D2_053_Stock', 'S30'): (21, (('G2', -31, -9, 0), ('G7', 34, -12, 0))),
}


def variant(token):
    letter, number = token[0], int(token[1:])
    prefix, category = ('Trade',TRADE[letter]) if letter in TRADE else ('Trace',TRACE[letter])
    return f'SM_{prefix}_{category}_{number:02}'


def stall_task(seed, district):
    if seed['id'] in BAZAAR_PITCHES:
        return 'Hawker '+BAZAAR_PITCHES[seed['id']][0][0]
    if seed['id'] in LANTERN_STALLS:
        return LANTERN_STALLS[seed['id']]
    if seed['id'] in CUSTOMS_STALLS:
        return CUSTOMS_STALLS[seed['id']]
    n = int(seed['id'][-3:])-1
    design = int(seed['design'][-2:])
    main = f'S{design}'
    if design%4 == 2:
        if district == 4:
            return f'StreetDining {main}:C{1+n%32},M{1+n%20},C{1+(n+7)%32},M{1+(n+5)%20} A{1+4*(n//4%8)}'
        if district == 6:
            return f'PrayerCounter {main}:G4,G7,O{1+n%24} R{1+n%22}'
        return f'BulkDisplay {main}:G{49+n%8},G{31+6*(n%2)},G{49+(n+3)%8} G{1+n%48}'
    if seed['steamSource']:
        return f'Hawker {main} G{31+n%12}'
    if district == 1:
        return f'WharfMarket {main} N{1+n%26}'
    if district == 6:
        return f'PilgrimMarket {main} R{1+n%22}'
    return f'Produce {main} G{31+n%12} G{1+n%8}'


def _unpack_hook_spec(spec):
    """Normalize a Wave 2 subzone stall/scene recipe (str or dict)."""
    if spec is None:
        return None, None, None, None, None
    if isinstance(spec, str):
        return spec, None, None, None, None
    if isinstance(spec, dict):
        return (
            spec.get('recipe'),
            spec.get('pitch'),
            spec.get('place_settings'),
            spec.get('back_stock'),
            spec.get('ground_bearings'),
        )
    raise ValueError(f'Unsupported subzone recipe type: {type(spec).__name__}')


def compose(key, recipe, catalog, extra_place_settings=None, *, is_hook_override=False):
    """Pack stations along the curb. Hold each support at actual top Z."""
    task,*tokens = recipe.split()
    items = []
    def add(name,x,y,z,support='Ground',turn=0):
        layer = 'Incidental' if name.startswith('SM_Trace_') else 'Functional' if items else 'Primary'
        items.append(dict(id=f'{key}_Item_{len(items)}', variant=name, offsetCm=[x,y,z],
                          yawDeg=turn, supportId=support, layer=layer))
    width = depth = 0
    for index,token in enumerate(tokens):
        name,_,goods = token.partition(':')
        model = variant(name)
        w,d,h = catalog[model]['spanCm']
        # A dining bench faces its table rather than extending the counter.
        bench = task=='StreetDining' and index==1
        if key=='STL_D2_049' and index==1:
            # A porter can lift the shafts between the cart and the booth.
            width += 88
        x = items[0]['offsetCm'][0] if bench else width+ceil(w/2)+5
        y = depth+ceil(d/2)+8 if bench else ceil(d/2)+6+index%3*6
        add(model,x,-y,0)
        depth = max(depth,y+ceil(d/2)+5)
        width = max(width,x+ceil(w/2)+5)
        setting = None
        if extra_place_settings:
            setting = extra_place_settings.get((key, name)) or extra_place_settings.get(name)
        if setting is None:
            setting = PLACE_SETTINGS.get((key,name))
        if not goods and not setting:
            continue
        if not (name.startswith('S') and int(name[1:])%4==2 or
                name.startswith('A') and int(name[1:])%4 in (1,2)):
            raise ValueError(f'{key}: not a work surface')
        support = items[-1]['id']
        if setting:
            if goods:
                raise ValueError(f'{key}: duplicate stock on {name}')
            for stock,dx,dy,turn in setting:
                good = variant(stock)
                a,b,_ = catalog[good]['spanCm']
                c,s = abs(cos(radians(turn))),abs(sin(radians(turn)))
                # Keep the entire rotated base inside the bevel after rounding.
                if 2*abs(dx)+a*c+b*s>w-8 or 2*abs(dy)+a*s+b*c>d-8:
                    raise ValueError(f'{key}: {stock} overhangs {name}')
                add(good,x+dx,-y+dy,h,support,turn)
            continue
        extras = [variant(s) for s in goods.split(',')]
        spans = [catalog[g]['spanCm'] for g in extras]
        used = sum(s[0] for s in spans)+5*(len(spans)-1)
        if used>w-4 or max(s[1] for s in spans)>d-4:
            raise ValueError(f'{key}: support overflow {token}')
        cursor = x-used//2
        for j,(good,(a,b,_)) in enumerate(zip(extras,spans,strict=True)):
            add(good,cursor+a//2,-y+(-1)**j*min(10,(d-b-4)//2),h,support)
            cursor += a+5
    if key == 'STL_D4_032' or (key == 'STL_D5_008' and not is_hook_override):
        # The outer parcel used to straddle a retaining edge (57 cm up
        # on Lantern Street, 40 cm down at the hillside pitch). Turn it
        # back alongside the first tray, within the original reservation.
        _,tray,parcel = items
        if parcel['variant']!='SM_Trade_Goods_08':
            raise ValueError(f'{key}: expected the short parcel')
        parcel['offsetCm'][:2] = [tray['offsetCm'][0],-91]
    if key=='STL_D2_053':
        # A return under a lower cloth roof opens out to the quay. Leave
        # the gap between the back of the cart and the booth for loading.
        cart,booth = items
        width,depth = 254,608
        cart['offsetCm'][:2] = [127,86-depth]
        booth['offsetCm'][:2] = [106,-110]
        booth['yawDeg'] = 104
    if key=='STL_D2_017_Stock':
        # Set the scooped tea chest behind the open account and balance.
        # Stand to the right of the chest to reach both without leaning
        # across the pan. The whole L fits between the two trestle feet.
        width,depth = 204,168
        chest,balance = items
        chest['offsetCm'][:2] = [60,-40]
        balance['offsetCm'][:2] = [131,-125]
    for (pitch,rack),(z,goods) in BAZAAR_SHELVES.items():
        if key!=pitch:
            continue
        parent, = (r for r in items if r['variant']==variant(rack))
        x,y,_ = parent['offsetCm']
        for stock,dx,dy,turn in goods:
            add(variant(stock),x+dx,y+dy,z,parent['id'],turn)
    for item in items:
        item['offsetCm'][0] -= width//2
    return task,items,(width,depth)


def box(center, w, d, yaw):
    a = radians(yaw)
    return (*center[:2], w/2,d/2,cos(a),sin(a))


def overlaps(a,b):
    # Separating axes in each oriented rectangle's frame.
    x,y,w,d,c,s = a
    u,v,h,k,r,t = b
    dx,dy = x-u,y-v
    p,q = abs(c*r+s*t),abs(s*r-c*t)
    return (abs(dx*c+dy*s)<w+h*p+k*q and abs(dy*c-dx*s)<d+h*q+k*p
            and abs(dx*r+dy*t)<h+w*p+d*q and abs(dy*r-dx*t)<k+w*q+d*p)


class Reservations:
    """Spatial hash. Aisles may overlap each other, never solids."""
    def __init__(self):
        self.cells = defaultdict(list)

    def tiles(self, rect):
        x,y,w,d,c,s = rect
        a,b = abs(c)*w+abs(s)*d,abs(s)*w+abs(c)*d
        for i in range(floor((x-a)/600),floor((x+a)/600)+1):
            for j in range(floor((y-b)/600),floor((y+b)/600)+1):
                yield i,j

    def add(self, rect, aisle=False):
        for tile in self.tiles(rect):
            self.cells[tile].append((rect,aisle))

    def blocked(self, rect, aisle=False):
        return any(not (aisle and walk) and overlaps(rect,other)
                   for tile in self.tiles(rect) for other,walk in self.cells.get(tile,()))


def reservations(layout,catalog):
    space = Reservations()
    shade_offsets = {key:dx for key,dx,_,_ in BAZAAR_SHADES if dx}
    for lot in layout['Lots']:
        x,y = lot['footprintCm'][0]
        center,yaw = lot['centerCm'],lot['yawDeg']
        space.add(box(center,40-2*x,40-2*y,yaw))
        front = sj.transform_cm((0,y-120,0),center,yaw)
        space.add(box(front,280,250,yaw))
    for door in layout['Doors']:
        space.add(box(door['locationCm'],300,340,door['yawDeg']))
    for link in layout['Links']:
        if link['kind'] not in STREETS | {'bridge','landing','stair','canal'}:
            continue
        for a,b in zip(link['pointsCm'],link['pointsCm'][1:]):
            dx,dy = b[0]-a[0],b[1]-a[1]
            mid = ((a[0]+b[0])/2,(a[1]+b[1])/2)
            space.add(box(mid,hypot(dx,dy)+10,link['widthCm'],degrees(atan2(dy,dx))),
                      link['kind'] in STREETS)
    for r in layout['Connectives']:
        w,d,_ = catalog[r['design']]['spanCm']
        if r['id']=='CONN_D1_001':
            # Keep the full issued forecourt for the off-centre gate.
            # The seaward bell and cart turn need the setback at stall 022.
            w,d = 250,1100
        if r['design']=='SM_Conn_OverheadSpan_13':
            # Keep both market approaches clear of the actual stone shoes.
            for x,y in sj.SHADE_POSTS:
                foot = sj.transform_cm((x,y,0),r['centerCm'],r['yawDeg'])
                space.add(box(foot,32,32,r['yawDeg']))
            # Preserve the existing eave approach reservations under the rails.
            d = 2 * catalog[r['design']]['sockets']['Right'][1]
        if r['subfamily']=='OverheadSpan':
            # The tie beams are overhead, not opaque barricades across an
            # otherwise clear curb. Reserve both actual 29 x 27 cm post feet.
            for side in (-1,1):
                foot = sj.transform_cm((0,side*(d/2-14),0),r['centerCm'],r['yawDeg'])
                space.add(box(foot,48,46,r['yawDeg']))
                # Keep the seed foot and protect the fitted one when the
                # assembly chooses a mast for the crossing lanterns.
                if r['id'] in shade_offsets:
                    seat = sj.transform_cm((shade_offsets[r['id']],0,0),foot,r['yawDeg'])
                    space.add(box(seat,48,46,r['yawDeg']))
        else:
            space.add(box(r['centerCm'],w,d,r['yawDeg']))
    gate = next(r for r in layout['Connectives'] if r['id']=='CONN_D6_006')
    landing = sj.transform_cm((538,0,0),gate['centerCm'],gate['yawDeg'])
    space.add(box(landing,780,312,gate['yawDeg']),aisle=True)
    space.add(box(sj.CANAL_BED_CM,320,320,0))
    for u,v in sj.MOON_BEDS.values():
        space.add(box((100*u+150,100*v+350),420,820,0))
    return space


def pitches(seed,link,hub,size,hook_pitch=None):
    """Walk the serving spline on both curbs. Also try rows inside plazas
    (the hub polygon need not be centered on its feeder spline)."""
    if hook_pitch is not None:
        x, y, yaw = hook_pitch
        return [(0, x, y, yaw)]
    if seed['id'] in BAZAAR_PITCHES:
        _,x,y,yaw = BAZAAR_PITCHES[seed['id']][0]
        return [(0,x,y,yaw)]
    # Face the high end of the covered produce stand towards the canal.
    # Keep the eastern pitch and its basket where the two used to meet.
    # Both must still pass the same solid, lane and grade checks in fit().
    if seed['id']=='STL_D2_036':
        return [(0,-632,8081,161)]
    x,y,_ = seed['centerCm']
    if seed['id']=='SCN_D4_12':
        # Retain the delivery on the tea-parlour side of Lantern Street.
        # Rank the legal curb pitches from its existing unloading point.
        x,y = 8165,-899
    path = [pt[:2] for pt in link['pointsCm']]
    _,station,tx,ty = geo.project_to_polyline(x,y,path)
    length = geo.polyline_length(path)
    depth = size[1]
    # First choice is the authored inward-facing row, not the tangent of
    # its feeder (perpendicular to the 4B market and many shrine stalls).
    options = []
    if seed['id']=='STL_D2_052':
        options.append((-1000,4240,8260,175))
    if hub:
        for advance in (0, 14, -14, 32, -32):
            for setback in (0, 24, 52, 88, 125):
                u,v,_ = sj.transform_cm((advance,setback,0),seed['centerCm'],seed['yawDeg'])
                options.append((hypot(advance,setback)-180,round(u),round(v),seed['yawDeg']))
        a,b,_ = hub['centerCm']
        w,d = hub['halfCm']
        # Parallel display rows share a continuous aisle, never the stalls.
        yaw = round(degrees(atan2(ty,tx)))
        for i in range(-w+80,w,60):
            for j in range(-d+80,d,60):
                u,v = a+i,b+j
                angle = yaw if j*tx-i*ty>=0 else yaw+180
                for turn,cost in ((0,0),(180,180),(90,320),(-90,320)):
                    options.append((hypot(x-u,y-v)+cost,u,v,angle+turn))
    spacing = 65 if hub else 35
    for i in range(ceil(length/spacing)+1):
        t = min(length,i*spacing)
        a,b,tx,ty = geo.sample_polyline_at(path,t)
        k = round(degrees(atan2(ty,tx)))
        for side in (-1,1):
            for gap in (12,45,85,130,180,240,320,420,540):
                offset = side*(link['widthCm']/2+depth/2+gap)
                u,v = round(a-ty*offset),round(b+tx*offset)
                penalty = gap+(650 if hub else 0)
                options.append((hypot(x-u,y-v)+penalty,u,v,k if side==1 else k+180))
    return sorted(options)


def grade(heights,x,y):
    return float(heights[504+round(y/100),504+round(x/100)])


def slab_top(heights,hub,x,y):
    """Sample the centre of the actual dressed slab, as in world_infra.plaza."""
    if hub:
        a,b,_ = hub['centerCm']
        w,d = hub['halfCm']
        if abs(x-a)<w and abs(y-b)<d:
            sx,sy = 2*w/ceil(w/190),2*d/ceil(d/190)
            if hub['id']=='HUB_D2_01':
                # world_infra.bazaar_landing replaces the last two columns
                # and returns around the lantern. No level pitch on a stair.
                if (x>=-3120 and b-4*sy<=y<b or x>=-3196 and -620<=y<-60 or
                        x>=-3300 and -60<=y<340):
                    return None
            u = a-w+sx*(floor((x-a+w)/sx)+.5)
            v = b-d+sy*(floor((y-b+d)/sy)+.5)
            z = grade(heights,u,v)
            if z>20:
                return z+4.5
    return None


def apron_height(heights,hub,x,y):
    top = slab_top(heights,hub,x,y)
    return round(grade(heights,x,y) if top is None else top)


def fit(seed,link,hub,size,space,heights,paving=None,hook_pitch=None):
    width,depth = size
    lane = seed.get('walkLaneClearCm',200)
    for _,x,y,yaw in pitches(seed,link,hub,size,hook_pitch=hook_pitch):
        center = [x,y,0]
        solid = box(center,width,depth,yaw)
        if space.blocked(solid):
            continue
        aisle = sj.transform_cm((0,-(depth+lane)/2,0),center,yaw)
        walk = box(aisle,width,lane,yaw)
        if space.blocked(walk,aisle=True):
            continue
        levels = [grade(heights,*sj.transform_cm((u,v,0),center,yaw)[:2])
                  for u in (-width/2,0,width/2) for v in (-depth/2-lane,-depth/2,0,depth/2)]
        if min(levels)<45 or max(levels)-min(levels)>42:
            continue
        if paving:
            # Require a single paving height under the level work area.
            # Stall 25's shafts can overhang a step. Only its wheels and
            # parking legs bear weight (rounded out from the S25 mesh).
            us,vs = (-width/2,0,width/2),(-depth/2,0,depth/2)
            if seed['id']=='STL_D4_025':
                us,vs = (-12,0,61),(-80,0,49)
            tops = {slab_top(heights,paving,*sj.transform_cm((u,v,0),center,yaw)[:2])
                    for u in us for v in vs}
            if None in tops or len(tops)!=1:
                continue
            center[2], = tops
        else:
            center[2] = apron_height(heights,hub,x,y)
        if seed['id']=='STL_D2_053':
            # Reserve the quay approach beyond the side of the apron as
            # well as the customer lane in front of the steaming cart.
            side = sj.transform_cm((width/2+lane/2,depth/2-75,0),center,yaw)
            outer = box(side,lane,268,yaw)
            if space.blocked(outer,aisle=True):
                continue
            space.add(outer,aisle=True)
        space.add(solid)
        space.add(walk,aisle=True)
        anchor = sj.transform_cm((0,depth/2,0),center,yaw)
        return [round(anchor[0]),round(anchor[1]),anchor[2]],yaw%360,lane
    raise ValueError(f"{seed['id']}: no clear pitch along {link['id']} for {size}")


# Finished work surfaces measured across each pitch, in world cm. The
# street builder cuts these beds to the same reserved apron and heading.
# Keep stacks, canopy footprints and cooking sources on the same datum.
# Longitudinal centre, bank, covered gallery, and grade on either side of
# the procession. Coordinates relative to the processional arch, in cm.
# Both beds need the boarded deck and 61 cm benches of MarketArcade_07.
# MarketArcade_06 now carries the open shop crossing on Ridge Lane.
SHRINE_GALLERIES = (
    ('West',-538,-1,'07',12),
    ('East',-611,1,'07',17),
)

WORK_BEDS = {
    'SCN_D1_02': (203,'boards'), 'SCN_D1_23': (203,'boards'),
    'SCN_D2_04': (278,'boards'), 'SCN_D2_25': (356,'stone'), 'SCN_D2_26': (366,'stone'),
    'SCN_D2_32': (427,'boards'),
    'STL_D3_001': (498,'stone'), 'STL_D3_005': (497,'stone'),
    'SCN_D4_13': (729,'boards'), 'STL_D4_002': (698,'stone'),
    'SCN_D5_03': (1312,'boards'), 'SCN_D5_07': (1646,'stone'),
    'SCN_D5_08': (1674,'stone'), 'SCN_D5_15': (1680,'stone'),
    'STL_D6_002': (2415,'stone'), 'STL_D6_004': (2410,'stone'),
}


def pitch_levels(key,items,datum,bearing_overrides=None,overridden_ids=None):
    roots = [obj['id'] for obj in items if obj['supportId']=='Ground']
    override = (bearing_overrides or {}).get(key)
    allow_fallback = bool(overridden_ids and key in overridden_ids)
    heights = street.levels(key,len(roots),datum,override=override,allow_wave2_fallback=allow_fallback)
    return dict(zip(roots,heights,strict=True))


def resolve(seed,context,space):
    if len(context) == 5:
        catalog,lots,links,districts,heights = context
        connectives = {}
        hook_specs = {'stalls': {}, 'scenes': {}, 'ground_bearings': {}}
    else:
        catalog,lots,links,connectives,districts,heights,hook_specs = context
    key = seed['id']
    district = districts[key]
    link = links[seed['linkId']]
    if districts[link['id']]!=district or link['kind'] not in STREETS:
        raise ValueError(f'{key}: invalid serving street')
    bearing_overrides = dict(hook_specs.get('ground_bearings') or {})
    overridden_ids = (
        set(hook_specs.get('stalls') or {})
        | set(hook_specs.get('scenes') or {})
        | {f'{k}_Stock' for k in (hook_specs.get('stalls') or {})}
        | {f'{k}_Stock' for k in (hook_specs.get('scenes') or {})}
    )
    if 'hubId' in seed:
        hub = links[seed['hubId']]
        if hub['kind']!='hub' or districts[hub['id']]!=district:
            raise ValueError(f'{key}: invalid hub')
        hook = (hook_specs.get('stalls') or {}).get(key)
        hook_recipe, hook_pitch, hook_settings, _, hook_bearing = _unpack_hook_spec(hook)
        recipe = hook_recipe if hook_recipe is not None else stall_task(seed,district)
        adjacent_use = None
    else:
        hub = None
        supplier_id = seed['lotId']
        lot = lots.get(supplier_id)
        if lot is not None:
            if lot['streetLinkId']!=link['id']:
                raise ValueError(f'{key}: detached supplier')
            adjacent_use = lot['use']
        else:
            conn = connectives.get(supplier_id)
            if conn is None or conn['linkId']!=link['id'] or district not in (1, 2, 3, 4, 5, 6):
                raise ValueError(f'{key}: detached supplier')
            adjacent_use = conn['subfamily']
        hook = (hook_specs.get('scenes') or {}).get(key)
        hook_recipe, hook_pitch, hook_settings, _, hook_bearing = _unpack_hook_spec(hook)
        recipe = hook_recipe if hook_recipe is not None else WORK[district-1][int(key[-2:])-1]
    if hook_bearing is not None:
        bearing_overrides[key] = hook_bearing
    task,items,size = compose(key,recipe,catalog,extra_place_settings=hook_settings,is_hook_override=(hook_recipe is not None))
    # Keep the supplier and street approach while seating the tables and
    # linen racks on the same raised paving as the dining stalls.
    dining = key in LANTERN_STALLS or key in ('SCN_D4_12','SCN_D4_14','SCN_D4_15')
    paving = links['HUB_D4_01'] if dining else None
    if key in BAZAAR_PITCHES:
        paving = hub
    anchor,yaw,lane = fit(seed,link,hub,size,space,heights,paving,hook_pitch=hook_pitch)
    # Preserve the issued rounding at the guild cart. The west centimetre
    # of the 220 cm aisle otherwise enters the plinth reservation.
    if key=='STL_D3_024' and anchor[:2]==[9826,-20272]:
        anchor[0] += 1
    if key in WORK_BEDS:
        anchor[2] = WORK_BEDS[key][0]
    # The primary carries the viewpoint, canopy and steam source. The
    # packed trays can stand one tread up or down from that work surface.
    bearings = pitch_levels(key,items,anchor[2],bearing_overrides=bearing_overrides,overridden_ids=overridden_ids)
    anchor[2] = bearings[items[0]['id']]
    for item in items:
        if item['supportId']!='Ground':
            bearings[item['id']] = bearings[item['supportId']]
    width,depth = size
    def point(offset):
        return list(map(round,sj.transform_cm(offset,anchor,yaw)))
    eye = point((0,-depth-lane//2,170))
    target = point((0,-depth//2,85))
    if isinstance(hook, dict) and 'visitor_cm' in hook:
        # A lower landing can face away from its supplier's raised street.
        # Projecting onto the street here would put the visitor in its wall.
        x, y, z = hook['visitor_cm']
        approach = [x, y, z]
        eye = [x, y, z+170]
        target = list(hook.get('focus_cm', target))
    else:
        path = [p[:2] for p in link['pointsCm']]
        _,station,_,_ = geo.project_to_polyline(*eye[:2],path)
        a,b,_,_ = geo.sample_polyline_at(path,station)
        approach = [round(a),round(b),round(grade(heights,a,b))]
    out = dict(seed,task=task,district=district,items=items,workAnchorCm=anchor,
               workYawDeg=yaw,apronCm=list(size),bracketCm=0,walkLaneClearCm=lane,
               approachCm=approach,viewCm=eye,targetCm=target)
    if hub:
        if items[0]['variant']!=seed['design']:
            raise ValueError(f'{key}: changed stall design')
        x,y,z = items[0]['offsetCm']
        w,d,h = catalog[seed['design']]['spanCm']
        if key in ('STL_D2_049','STL_D2_053'):
            # Aim at the cart within the paired stands.
            out['targetCm'] = point((x,y,85))
        if seed['steamSource']:
            # Hooded cart: bowl over axle; compensate for the projecting shafts.
            out['steamSourceCm'] = point((x-.10*w,y-.22*d,104))
        if h>200:
            corners = [point((x+i*w/2,y+j*d/2,0)) for i in (-1,1) for j in (-1,1)]
            xs,ys,_ = zip(*corners)
            out['resolvedCanopyBoxCm'] = [min(xs),min(ys),anchor[2]+h-60,max(xs),max(ys),anchor[2]+h]
    else:
        out['adjacentUse'] = adjacent_use
    tops = {}
    for item in items:
        # Convert the bearing to the seed frame before adding the height
        # of a tray or counter. Round-tripping the combined height through
        # world Z can separate an item from its support by one ULP.
        x,y,z = item['offsetCm']
        foot = sj.transform_cm((x,y,bearings[item['id']]-anchor[2]),anchor,yaw)
        local = sj.local_cm(foot,seed['centerCm'],seed['yawDeg'])
        height = local[2]+z
        if item['supportId']!='Ground':
            top = tops[item['supportId']]
            if abs(height-top)>=1e-9:
                raise ValueError(item['id']+' off support')
            height = top
        tops[item['id']] = height+catalog[item['variant']]['spanCm'][2]
        item['offsetCm'] = [round(local[0]),round(local[1]),height]
        item['yawDeg'] = (yaw+item['yawDeg']-seed['yawDeg']+180)%360-180
    return out


def validate(rows,catalog,bearing_overrides=None,overridden_ids=None,*,fixed_trades=()):
    """Check publication coordinates and the exact coverage of the supplied catalog.

    A local pitch sample contains only its own stock. At city publication the
    full catalog also includes the explicitly mounted wharf and shop pieces.
    """
    occupied = Reservations()
    used = set()
    for row in rows:
        key = row['id']
        width,depth = row['apronCm']
        lane = row['walkLaneClearCm']
        origin,yaw = row['workAnchorCm'],row['workYawDeg']
        if lane<200:
            raise ValueError(f'{key}: lane too narrow')
        # One cm each side lies within the 5 cm packing margin. Aisle
        # dimensions are not reduced. Recheck after world-space quantization.
        center = sj.transform_cm((0,-depth/2,0),origin,yaw)
        solid = box(center,width-2,depth-2,yaw)
        walk = box(sj.transform_cm((0,-depth-lane/2,0),origin,yaw),width,lane,yaw)
        if occupied.blocked(solid) or occupied.blocked(walk,aisle=True):
            raise ValueError(f'{key}: overlapping pitch or blocked aisle')
        occupied.add(solid)
        occupied.add(walk,aisle=True)
        # Every ground item must land at its own surveyed level. Verify
        # the primary separately, then follow the actual support graph.
        bearings = pitch_levels(key,row['items'],origin[2],bearing_overrides=bearing_overrides,overridden_ids=overridden_ids)
        if bearings[row['items'][0]['id']]!=origin[2]:
            raise ValueError(f'{key}: displaced work anchor')
        levels = {}
        local = []
        for item in row['items']:
            w,d,h = catalog[item['variant']]['spanCm']
            x,y,z = item['offsetCm']
            if item['supportId']=='Ground':
                expected_z = bearings[item['id']]-row['centerCm'][2]
            else:
                expected_z = levels.get(item['supportId'])
            if item['id'] in levels or expected_z!=z:
                raise ValueError(f"{item['id']}: detached or repeated item")
            rect = box((x,y),w,d,item['yawDeg'])
            if any(lo<z+h and z<hi and overlaps(rect,other) for lo,hi,other in local):
                raise ValueError(f"{item['id']}: occupied work surface")
            levels[item['id']] = z+h
            local.append((z,z+h,rect))
            used.add(item['variant'])
    # Plan.buildings and the orchard site hook also place trade models,
    # on surveyed sill returns and stone beds outside the stall pitches.
    from regions.shuangjin.d5.orchard_sites import STOCK
    from regions.shuangjin.d6.crest import WORK_BAYS
    used.update(f'SM_Trade_{group}_{row[1]:02}' for group, stock in STOCK for row in stock)
    used.update(f'SM_Trade_CrestWork_{i:02}' for bay in WORK_BAYS.values() for _, i, _, _ in bay)
    # Suspension signs are mounted on the architecture by the import plan.
    # Fixed-site work is validated against its own placement IDs there.
    expected = {k for k in catalog if k.startswith('SM_Trade_') and catalog[k]['pivot']=='BottomCenter'}
    missing = expected - used
    reserved = set(fixed_trades)
    if missing != reserved:
        raise ValueError(f'Freestanding trade coverage mismatch: {sorted(missing ^ reserved)}')


def back_stock(rows,links,space,catalog,heights,hook_specs=None,bearing_overrides=None,overridden_ids=None):
    """Extend existing pitches into free shop-side space, never the public lane.

    Fit actual counter, seat and stock envelopes to the resolved backing strip.
    Work at the individual slab datum: using a single cart Z for a whole row
    left baskets floating at the boundary between two courses.
    """
    hook_stalls = (hook_specs or {}).get('stalls') or {}
    hook_scenes = (hook_specs or {}).get('scenes') or {}
    for row in rows:
        key = row['id']
        yaw = row['workYawDeg']
        width,depth = row['apronCm']
        dining = DINING_RETURNS.get(key)
        bazaar = BAZAAR_PITCHES.get(key)
        if key=='STL_D4_016':
            # Leave the back of the packing counter open to its attendant.
            continue
        side = 0
        _, _, hook_settings, hook_stock, _ = _unpack_hook_spec(hook_stalls.get(key) or hook_scenes.get(key))
        if bazaar:
            stock,x,y,yaw = bazaar[1]
            hub = links[row['hubId']]
        elif dining:
            stock,side,gap = dining
            hub = links['HUB_D4_01']
        elif hook_stock is not None:
            stock = hook_stock
            hub = links[row['hubId']] if 'hubId' in row else None
        elif 'hubId' in row:
            number = int(key[-3:])
            district = row['district']
            hub = links[row['hubId']]
            if key in CUSTOMS_STOCK:
                stock = CUSTOMS_STOCK[key]
            else:
                settings = {1:('F3','N1','F1'), 2:('G31','G37','G41'), 3:('F2','A2:O3,O4'),
                            4:('A2:C2,M3,C4','A1'), 5:('P1','D1'), 6:('A2:O3,G4','R1')}
                options = settings[district]
                stock = options[number%len(options)]
                if district==2 and number%3==0:
                    stock = 'A2:G31,G37'
                if district==6:
                    stock = options[(number//2)%len(options)]
        else:
            continue
        _,items,(w,d) = compose(key+'_Stock','BackStock '+stock,catalog,extra_place_settings=hook_settings)
        if bazaar:
            positions = [(x,y,0)]
        else:
            if dining:
                offsets = [(side*((width+w)/2+gap),-depth/2)] if side else [(width/4,d/2+gap)]
            else:
                offsets = [(0,d/2+5),(-width/3,d/2+5),(width/3,d/2+5),
                           ((w+width)/2+5,-depth/2),(-(w+width)/2-5,-depth/2)]
            positions = [sj.transform_cm((u,v,0),row['workAnchorCm'],yaw) for u,v in offsets]
        for x,y,_ in positions:
            x,y = round(x),round(y)
            envelope = box((x,y),w+3,d+3,yaw)
            if space.blocked(envelope):
                continue
            points = [sj.transform_cm((i*w/2,j*d/2,0),(x,y,0),yaw) for i in (-1,1) for j in (-1,1)]
            levels = [apron_height(heights,hub,a,b) for a,b,_ in points]
            z = apron_height(heights,hub,x,y)
            if z<45 or max(abs(h-z) for h in levels)>3:
                continue
            if dining or bazaar:
                z = slab_top(heights,hub,x,y)
                if z is None or any(slab_top(heights,hub,a,b)!=z for a,b,_ in points):
                    continue
                if bazaar or side:
                    lane = row['walkLaneClearCm']
                    front = sj.transform_cm((0,-(d+lane)/2-(2 if bazaar else 0),0),(x,y,z),yaw)
                    walk = box(front,w,lane,yaw)
                    if space.blocked(walk,aisle=True):
                        continue
                    space.add(walk,aisle=True)
            space.add(envelope)
            # The western votive stand behind this counter lands on a
            # sloped tile edge. Its separate foot block is cut in work_bed.
            if key=='STL_D6_002':
                z = 2426
            elif key=='STL_D4_002':
                z = row['workAnchorCm'][2]
            stock_key = key+'_Stock'
            z, = street.levels(
                stock_key, 1, z,
                override=(bearing_overrides or {}).get(stock_key),
                allow_wave2_fallback=bool(overridden_ids and stock_key in overridden_ids),
            )
            origin = sj.transform_cm((0,d/2,0),(x,y,z),yaw)
            for item in items:
                item['layer'] = 'Functional' if item['layer']=='Primary' else item['layer']
                item['locationCm'] = sj.transform_cm(item.pop('offsetCm'),origin,yaw)
                if bazaar:
                    item['yawDeg'] = (item['yawDeg']+yaw-row['workYawDeg']+180)%360-180
            row['backStock'] = items
            break
        else:
            if bazaar:
                raise ValueError(f'{key}: display lacks level paving or a clear approach')
            if dining:
                raise ValueError(f'{key}: dining return lacks level paving or a clear approach')


def extract_hook_bearing_overrides(hook_specs):
    """Collect explicit ground_bearings and per-spec bearing overrides plus overridden IDs."""
    bearing_overrides = dict(hook_specs.get('ground_bearings') or {})
    for group_name in ('stalls', 'scenes'):
        for item_id, spec in (hook_specs.get(group_name) or {}).items():
            _, _, _, _, item_bearing = _unpack_hook_spec(spec)
            if item_bearing is not None:
                bearing_overrides[item_id] = item_bearing
    overridden_ids = (
        set(hook_specs.get('stalls') or {})
        | set(hook_specs.get('scenes') or {})
        | {f'{k}_Stock' for k in (hook_specs.get('stalls') or {})}
        | {f'{k}_Stock' for k in (hook_specs.get('scenes') or {})}
    )
    return bearing_overrides, overridden_ids


def check_pitch_coverage(stalls, scenes):
    """Preserve the v0.2.14 district census and verify the exact infill independently."""
    infill_stalls = {f'STL_D3_{i:03}' for i in range(27,33)}
    infill_scenes = {f'SCN_D3_{i:02}' for i in range(29,37)}
    for rows,previous,extra,current in (
            (stalls,(46,112,26,52,28,20),infill_stalls,(46,112,32,52,28,20)),
            (scenes,(36,63,28,41,50,24),infill_scenes,(36,63,36,41,50,24))):
        ids = {r['id'] for r in rows}
        if len(ids)!=len(rows) or not extra<=ids:
            raise ValueError('duplicate pitch or missing infill')
        original = Counter(r['district'] for r in rows if r['id'] not in extra)
        counts = Counter(r['district'] for r in rows)
        if (len(rows)!=sum(current) or tuple(original[i] for i in range(1,7))!=previous
                or tuple(counts[i] for i in range(1,7))!=current):
            raise ValueError('district coverage mismatch')
    if (len({s['hubId'] for s in stalls})!=16
            or len({s['task'] for s in scenes if s['id'] not in infill_scenes})!=242
            or len({s['task'] for s in scenes})!=250):
        raise ValueError('hub or scene coverage mismatch')


def plans(layout,heights,*,catalog=None):
    """Fit, validate and seat the same records for standalone and city publication."""
    import regions.shuangjin as sj_hooks
    if catalog is None:
        catalog = sj.load_catalog()
    lots,links,connectives = ({r['id']:r for r in layout[k]} for k in ('Lots','Links','Connectives'))
    hook_specs = sj_hooks.collect_stall_and_scene_specs(layout, heights)
    bearing_overrides, overridden_ids = extract_hook_bearing_overrides(hook_specs)
    context = catalog,lots,links,connectives,layout['DistrictById'],heights,hook_specs
    space = reservations(layout,catalog)
    # The assembly also checks these extra feet against all published
    # pitches. Reserve them here before choosing any work area.
    half = catalog['SM_Conn_OverheadSpan_02']['spanCm'][1]/2-14
    for key,_,x,_ in BAZAAR_SHADES:
        part = next(r for r in layout['Connectives'] if r['id']==key)
        v = part['centerCm'][1]
        for y in (v-half,v+half):
            space.add(box((x,y),48,46,0))
    stalls = []
    for seed in layout['Stalls']:
        stall = resolve(seed,context,space)
        # The second row belongs to the cart. Reserve it before fitting
        # the next pitch so the eastern crossing keeps its existing aisle.
        if stall['id'] in BAZAAR_PITCHES:
            back_stock([stall],links,space,catalog,heights,hook_specs,bearing_overrides,overridden_ids)
        stalls.append(stall)
    scenes = [resolve(s,context,space) for s in layout['Scenes']]
    check_pitch_coverage(stalls,scenes)
    validate(stalls+scenes,catalog,bearing_overrides=bearing_overrides,overridden_ids=overridden_ids,
             fixed_trades=sj.SITE_TRADES.values())
    back_stock([r for r in stalls if r['id'] not in BAZAAR_PITCHES]+scenes,links,space,catalog,heights,hook_specs,bearing_overrides,overridden_ids)
    # A backing strip can disappear if a neighbouring pitch moves. Reject
    # any orphaned survey, including ones seated directly on the flags,
    # while allowing non-protected relocated stalls across D1-D6 to omit backStock.
    selected = set(street.DIRECT) | set(street.COURSES)
    found = {r['id'] for r in scenes+stalls}
    for row in scenes+stalls:
        key = row['id']+'_Stock'
        if key in selected and row.get('backStock'):
            found.add(key)
            bearings = pitch_levels(key,row['backStock'],None,bearing_overrides=bearing_overrides,overridden_ids=overridden_ids)
            for item in row['backStock']:
                if item['id'] in bearings and item['locationCm'][2]!=bearings[item['id']]:
                    raise ValueError(f'{key}: detached stock')
    unresolved = {
        k for k in (selected - found)
        if not (k.startswith('STL_D') and k.endswith('_Stock') and k not in street.PROTECTED_ALL)
    }
    if unresolved or street.DIRECT.keys() & street.COURSES.keys():
        raise ValueError('Unresolved or duplicate pitch survey')
    for row in scenes+stalls:
        street.seat_pitch(row,catalog)
    return scenes+stalls


def terrain():
    import numpy as np
    path = sj.ROOT/'Staging/Terrain/T_Shuangjin_H16.png'
    if 'bpy' in sys.modules:
        import bpy
        image = bpy.data.images.load(str(path))
        image.colorspace_settings.name = 'Non-Color'
        pixels = np.empty(1009*1009*4, dtype=np.float32)
        image.pixels.foreach_get(pixels)
        raw = np.rint(pixels.reshape(1009,1009,4)[::-1,:,0]*65535)
    else:
        from PIL import Image
        with Image.open(path) as image:
            raw = np.asarray(image,dtype=np.float32)
    return (raw-32768)*(100/128)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    argv = sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
    parser.parse_args([a for a in argv if a not in ('-NoProfile','-NonInteractive')])
    recipes = plans(sj.load_layout(),terrain())
    for name in ('Scenes','Stalls'):
        rows = sorted((r for r in recipes if ('hubId' in r)==(name=='Stalls')),key=lambda r:r['id'])
        path = OUTPUT/(name+'.json')
        pages = sj.write_table(path,rows)
        if sj.read_table(path)!=rows:
            raise ValueError(f'{name} readback mismatch')
        print(f'SJ022: {len(rows)} {name}, {sum(len(r["items"]) for r in rows)} items, {pages} pages')
    print(f"16 hubs; {sum('steamSourceCm' in r for r in recipes)} steam sites; "
          f"minimum clear lane {min(r['walkLaneClearCm'] for r in recipes)} cm")


if __name__=='__main__':
    main()
