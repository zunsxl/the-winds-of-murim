"""Shuangjin cast. Measurements in metres except for fractional landmark heights."""
from dataclasses import dataclass


DISTRICTS = (
    'Twin-Ford Wharves', 'Canal Market', 'Guild and Customs', 'Lantern Street',
    'Residential terraces', 'Harbor headland',
)


@dataclass(frozen=True)
class Resident:
    i: int
    key: str
    role: str
    height: float       # Standing asset including the headdress
    waist: float        # Centre of the sash as a fraction of full standing height
    shoulder: float     # Glenohumeral joint height in the same frame
    breadth: float      # Distance from centreline to shoulder joint as a fraction of height
    skirt: float = 0.   # Drop of fabric bridging thighs, measured up from ground
    version: int = 1

    @property
    def district(self):
        return 1 + (self.i - 1) // 4

    @property
    def stem(self):
        return f"SK_SJ_{self.i:02d}_{self.key}"

    @property
    def palette(self):
        sash = {13: '724332', 18: '764338', 19: '4A4641', 22: '953B2E'}.get(self.i, '674138')
        return {'sash': 'cloth:' + sash, 'trim': 'cloth:823E32', 'lining': 'hemp:CFC4AE'}


PEOPLE = (
    Resident(1, 'Porter', 'Freight porter', 1.79, .565, .791, .112, .404),
    Resident(2, 'Pilot', 'Lighter pilot', 1.705, .596, .78, .097, .438),
    Resident(3, 'Shipwright', 'Shipwright', 1.78, .58, .778, .112, .318),
    Resident(4, 'Runner', 'Den runner', 1.705, .619, .789, .093, .345),
    Resident(5, 'TeaFactor', 'Tea factor', 1.64, .635, .779, .096, .125),
    Resident(6, 'FishSeller', 'Fish seller', 1.79, .567, .779, .108, .329),
    Resident(7, 'Dyer', 'Skein dyer', 1.69, .615, .774, .091, .29),
    Resident(8, 'Cook', 'Dumpling cook', 1.714, .552, .775, .119, .26, version=2),
    Resident(9, 'Inspector', 'Scales inspector', 1.885, .584, .773, .099, .16),
    Resident(10, 'Scribe', 'Customs scribe', 1.68, .633, .775, .092, .14),
    Resident(11, 'Constable', 'Yamen constable', 1.915, .59, .777, .11, .363),
    Resident(12, 'Broker', 'Guild broker', 1.715, .634, .769, .097, .09),
    Resident(13, 'TeaHost', 'Teahouse host', 1.72, .646, .773, .089, .112),
    Resident(14, 'LanternMaker', 'Lantern maker', 1.73, .569, .782, .098, .339),
    Resident(15, 'Instructor', 'Martial instructor', 1.823, .621, .779, .097, .304),
    Resident(16, 'Escort', 'Caravan escort', 1.864, .598, .778, .104, .385),
    Resident(17, 'Orchard', 'Orchard grower', 1.625, .605, .775, .094, .34),
    Resident(18, 'Weaver', 'Loom keeper', 1.634, .598, .782, .092, .15),
    Resident(19, 'Mender', 'Pot mender', 1.705, .575, .78, .096, .328),
    Resident(20, 'WaterCarrier', 'Water carrier', 1.844, .56, .792, .11, .382),
    Resident(21, 'Florist', 'Offering florist', 1.689, .625, .776, .092, .15, version=2),
    Resident(22, 'Attendant', 'Shrine attendant', 1.83, .593, .76, .105, .12),
    Resident(23, 'SignalKeeper', 'Signal keeper', 1.777, .615, .785, .097, .338),
    Resident(24, 'Watchman', 'Headland watchman', 1.88, .573, .764, .111, .334),
)
