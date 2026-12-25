"""D1 cord stations and surveyed tie-offs in centimetres.

Keys on a lane are (segment, span). Each station gives the stock length,
lateral shift along the cord and advance along the road. Leave the bend
over the slip open to the hoists. The other streets retain all their spans.
"""

from math import dist


YARD_STRINGS = {
    'LNK_D1_KeelLane': {(0,0):(520,0,145), (1,0):(520,0,-595)},
    # Clear the five shafts by 083, 120, 129, 131 and 132. Keep the
    # lower return on Loft Cross attached to the shipwright's beam.
    'LNK_D1_LoftCross': {(0,0):(520,0,-75), (1,0):(640,0,325)},
    'LNK_D1_CenterMarketLane': {(1,1):(640,110,0), (2,0):(640,0,90)},
    'LNK_D1_InlandMarketLane': {(1,1):(640,-28,172), (2,1):(640,0,0)},
    'LNK_D1_BlackMarketEastLane': {(1,0):(640,0,-105), (2,0):(640,65,80)},
    'LNK_D1_NorthShipyardCross': {(2,0):(760,0,-125)},
    # Hang spans over the shop doors, at the quay heads and across the
    # central market. Leave the bridge mouth and the slip clear of cords.
    'LNK_D1_ShipwrightLane': {(1,0):(640,0,0), (2,0):(520,-56,-75),
                             (3,0):(640,0,0), (4,0):(520,18,-150)},
    'LNK_D1_RibWalk': {(0,0):(520,0,0), (1,0):(640,92,0),
                       (3,0):(760,15,0), (5,0):(520,0,-175)},
    'LNK_D1_FerryRow': {(0,0):(640,0,0), (1,0):(760,0,-420),
                        (2,0):(640,0,0), (3,0):(520,0,0)},
    'LNK_D1_ChandlerCross': {(0,0):(760,0,0), (2,0):(640,0,-482), (3,0):(640,-83,0)},
    'LNK_D1_TallyLane': {(0,0):(520,62,0), (3,0):(520,-24,90)},
}


def lamp_arm(sector, foot, head):
    """A timber spar on a low eave, bound at the socket and at the wall."""
    reach = dist(foot,head)
    radius = 4.5 if reach<180 else 6
    axis = [(u-v)/reach for u,v in zip(head,foot)]

    def along(d):
        return tuple(a+d*b for a,b in zip(foot,axis))

    yield sector,'Timber',foot,along(reach+5),radius
    for a,b in ((6,12),(reach-12,reach-9),(reach-5,reach+1)):
        yield sector,'Band',along(a),along(b),radius+1.2


# The long stays go above the slates to a ridge end or the cap of a
# ventilator. The longest is 5.40 m, across the yard in front of 116.
WHARF_RIDGE_STAYS = {
    'LNK_D1_BlackMarketEastLane_Arc_1_0_Left': ('BLD_D1_132', (13.8, -16.1, 577.8)),
    'LNK_D1_BlackMarketEastLane_Arc_2_0_Left': ('BLD_D1_065', (110.5, -12.6, 604.7)),
    'LNK_D1_CenterMarketLane_Arc_1_0_Left': ('BLD_D1_126', (-285.7, -16.2, 577.8)),
    'LNK_D1_CenterMarketLane_Arc_1_1_Left': ('BLD_D1_006', (-286.2, -16.1, 577.8)),
    'LNK_D1_CenterMarketLane_Arc_1_1_Right': ('BLD_D1_070', (-261.99, -5, 563)),
    'LNK_D1_CenterMarketLane_Arc_2_0_Left': ('BLD_D1_129', (-109.3, -12.7, 604.6)),
    'LNK_D1_CentralFreightAlley_Arc_0_0_Left': ('BLD_D1_122', (-112.1, -17.4, 604.1)),
    'LNK_D1_ChandlerCross_Arc_2_0_Left': ('BLD_D1_117', (286.1, -16.1, 578.4)),
    'LNK_D1_FerryRow_Arc_0_0_Left': ('BLD_D1_113', (305.8, -16.4, 577.5)),
    'LNK_D1_FerryRow_Arc_2_0_Left': ('BLD_D1_115', (-288.2, -16.1, 578.2)),
    'LNK_D1_FerryRow_Arc_3_0_Left': ('BLD_D1_116', (111.9, -17.1, 604.3)),
    'LNK_D1_InlandMarketLane_Arc_1_0_Right': ('BLD_D1_017', (279.9, -16.3, 578.9)),
    'LNK_D1_InlandMarketLane_Arc_2_0_Left': ('BLD_D1_109', (120.7, -30.2, 599.4)),
    'LNK_D1_NorthShipyardCross_Arc_1_0_Right': ('BLD_D1_079', (288.3, -16.2, 577.6)),
    'LNK_D1_NorthShipyardCross_Arc_2_0_Left': ('BLD_D1_075', (113.8, -20.1, 603.3)),
    'LNK_D1_RibWalk_Arc_0_0_Left': ('BLD_D1_093', (-299.2, -16.2, 581.8)),
    'LNK_D1_RibWalk_Arc_3_0_Left': ('BLD_D1_101', (-286.9, -16.0, 578.1)),
    'LNK_D1_RibWalk_Arc_3_0_Right': ('BLD_D1_100', (307.5, -16.5, 573.0)),
    'LNK_D1_ShipwrightLane_Arc_1_0_Left': ('BLD_D1_081', (287.4, -16.0, 578.3)),
    'LNK_D1_ShipwrightLane_Arc_2_0_Left': ('BLD_D1_082', (-129.5, -18.7, 599.7)),
    'LNK_D1_ShipwrightLane_Arc_2_0_Right': ('BLD_D1_083', (-109.7, -12.6, 604.7)),
    'LNK_D1_ShipwrightLane_Arc_4_0_Right': ('BLD_D1_092', (-302.3, -16.3, 578.6)),
    'LNK_D1_ShipyardCrossAlley_Arc_1_0_Right': ('BLD_D1_093', (286.4, -16.1, 577.9)),
    'LNK_D1_TallyLane_Arc_3_0_Left': ('BLD_D1_120', (-109.8, -12.6, 604.6)),
    'LNK_D1_WharfQuayCenter_Arc_3_0_Left': ('BLD_D1_131', (118.8, -5.8, 622.4)),
    'LNK_D1_WharfQuaySouth_Arc_0_0_Right': ('BLD_D1_040', (121.9, -23.9, 601.9)),
}


# Outer face of a timber. Where the beam is below the lantern head a
# lashed timber arm takes the load. Higher beams take a tension line.
WHARF_CLEATS = {
    **WHARF_RIDGE_STAYS,
    'LNK_D1_BlackMarketEastLane_Arc_2_0_Right': ('BLD_D1_136', (458.7, -342.0, 379.3)),
    'LNK_D1_CenterMarketLane_Arc_0_0_Left': ('BLD_D1_002', (-108.8, -426.6, 521.0)),
    'LNK_D1_CenterMarketLane_Arc_0_0_Right': ('BLD_D1_003', (-276.5, -395, 336)),
    'LNK_D1_CentralFreightAlley_Arc_1_0_Left': ('BLD_D1_123', (-12.2, -404.2, 358.4)),
    'LNK_D1_ChandlerCross_Arc_2_0_Right': ('BLD_D1_119', (-458.3, -335.7, 359.2)),
    'LNK_D1_ChandlerCross_Arc_3_0_Right': ('BLD_D1_003', (-270.9, 183.4, 503.2)),
    'LNK_D1_FerryRow_Arc_1_0_Left': ('BLD_D1_114', (458.8, -309.9, 382.6)),
    'LNK_D1_InlandMarketLane_Arc_0_0_Left': ('BLD_D1_009', (-436.1, -438.4, 520.6)),
    'LNK_D1_InlandMarketLane_Arc_0_1_Right': ('BLD_D1_012', (276.1, -421.2, 453.8)),
    'LNK_D1_InlandMarketLane_Arc_0_2_Left': ('BLD_D1_015', (-110.3, -241.2, 519.7)),
    'LNK_D1_InlandMarketLane_Arc_1_1_Left': ('BLD_D1_098', (40.4, -387.2, 412.3)),
    'LNK_D1_InlandMarketLane_Arc_2_1_Left': ('BLD_D1_110', (-406.6, -427.9, 366.2)),
    'LNK_D1_InlandMarketLane_Arc_2_1_Right': ('BLD_D1_022', (-457.7, -341.7, 350.2)),
    'LNK_D1_KeelLane_Arc_0_0_Right': ('BLD_D1_066', (297, -310, 342)),
    'LNK_D1_LoftCross_Arc_0_0_Left': ('BLD_D1_131', (30.2, -330.8, 373.2)),
    'LNK_D1_LoftCross_Arc_1_0_Left': ('BLD_D1_068', (-270, -509, 499)),
    'LNK_D1_LoftCross_Arc_1_0_Right': ('BLD_D1_069', (-331.9, -339.3, 435.7)),
    'LNK_D1_NorthCanalPromenade_Arc_0_0_Right': ('BLD_D1_024', (-128.1, -336.3, 508.3)),
    'LNK_D1_NorthShipyardCross_Arc_0_0_Left': ('BLD_D1_071', (-15.7, -423.5, 358.0)),
    'LNK_D1_NorthShipyardCross_Arc_0_0_Right': ('BLD_D1_077', (277.3, -401.4, 359.4)),
    'LNK_D1_NorthShipyardCross_Arc_1_0_Left': ('BLD_D1_055', (-297.8, -311.0, 503.6)),
    'LNK_D1_NorthShipyardCross_Arc_2_0_Right': ('BLD_D1_080', (-369.5, -328.4, 365.4)),
    'LNK_D1_RibWalk_Arc_1_0_Left': ('BLD_D1_094', (-363.0, -397.7, 412.7)),
    'LNK_D1_RibWalk_Arc_5_0_Left': ('BLD_D1_115', (309.8, -115.4, 387.0)),
    'LNK_D1_ShipwrightLane_Arc_1_0_Right': ('BLD_D1_057', (-287.8, -405.1, 353.9)),
    'LNK_D1_ShipwrightLane_Arc_3_0_Right': ('BLD_D1_058', (444.3, -397.8, 393.6)),
    'LNK_D1_ShipwrightLane_Arc_4_0_Left': ('BLD_D1_085', (-304.8, -427.9, 398.4)),
    'LNK_D1_ShipyardCrossAlley_Arc_0_0_Left': ('BLD_D1_088', (278.3, -423.6, 355.9)),
    'LNK_D1_TallyLane_Arc_3_0_Right': ('BLD_D1_121', (392.3, -388.6, 412.3)),
    'LNK_D1_WharfQuayCenter_Arc_0_0_Right': ('BLD_D1_027', (365.2, -349.8, 386.3)),
    'LNK_D1_WharfQuayCenter_Arc_1_0_Left': ('BLD_D1_029', (-259.5, -327.2, 585.6)),
    'LNK_D1_WharfQuayCenter_Arc_3_0_Right': ('BLD_D1_130', (273.7, -409.5, 684.3)),
    'LNK_D1_WharfQuayNorth_Arc_0_0_Right': ('BLD_D1_036', (-101.7, -429.3, 549.0)),
    'LNK_D1_WharfQuaySouth_Arc_0_0_Left': ('BLD_D1_041', (116.2, -422.2, 535.4)),
    'LNK_D1_WharfQuaySouth_Arc_0_1_Left': ('BLD_D1_044', (-110.3, -419.5, 584.9)),
    'LNK_D1_WharfQuaySouth_Arc_1_0_Left': ('BLD_D1_046', (-295.7, -314.1, 580.2)),
    'LNK_D1_WharfQuaySouth_Arc_2_0_Right': ('BLD_D1_050', (-278.1, -392.6, 591.1)),
    'LNK_D1_WharfQuaySouth_Arc_2_1_Left': ('BLD_D1_051', (115.4, -316.1, 535.2)),
    'LNK_D1_WharfQuaySouth_Arc_3_0_Right': ('BLD_D1_052', (-127.0, -390.3, 594.9)),
    'LNK_D1_WharfQuaySouth_Arc_3_1_Left': ('BLD_D1_053', (329.6, -324.9, 546.9)),
}
