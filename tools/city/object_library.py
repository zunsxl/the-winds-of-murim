"""Named index of every placeable Shuangjin object, so a spec can commission real assets by ID.

python -B tools/city/object_library.py --write    regenerate docs/references/shuangjin-object-library.json
python -B tools/city/object_library.py --find tea  search by word
"""

import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools/city"), str(ROOT / "tools/dcc")]
import shuangjin_common as sj

LIBRARY = ROOT / "docs/references/shuangjin-object-library.json"

# Names follow the shape and series each builder actually models. Index = series.
FURNITURE = (
    ("two-drawer walnut table", "firebox table with clay hearth", "pair of small tea tables", "one-drawer writing desk",
     "panelled shop table", "workbench with stock shelf", "four-drawer bench", "pierced-apron altar table"),
    ("cushioned square stool", "framed stool", "turned drum stool", "cushioned scholar stool", "slatted stool",
     "tall drum stool", "banded stool", "ceremonial drum stool"),
    ("bedded daybed", "long lidded chest", "two-rail couch", "three-rail couch", "two-part chest", "three-part chest",
     "four-part chest", "shrine couch"),
    ("drawer cabinet", "crockery and flask cabinet", "bowl and caddy cabinet", "folded-goods cabinet",
     "tea-cargo cabinet", "cloth-bolt cabinet", "scroll-rack cabinet", "offering-ware cabinet"),
    ("one-drawer console", "two-drawer console", "three-drawer console", "four-drawer console",
     "closed serving counter", "two-drawer stock console", "three-drawer stock console", "four-drawer stock console"),
    ("folding panorama screen", "open lattice partition", "tall folding screen", "plain folding screen",
     "close lattice partition", "rack of wrapped staves", "dense lattice partition", "low-rail folding screen"),
)
DECOR = {
    1: "lantern box", 7: "tiered bamboo steamer", 13: "iron tea kettle on stove", 17: "tea tray with three cups",
    22: "rack of six scrolls", 23: "iron pan, jar and ladle", 28: "brass balance scale", 29: "abacus",
    31: "small banded barrel", 37: "stoppered sack jar", 43: "bronze offering censer", 45: "candle stand",
    46: "row of name tablets",
}
DECOR_FORMS = ("corded lidded jar", "open basket of supplies", "pot with coiled cord", "small hanging-tool rack",
               "tray of cups and jar", "banded lidded box")
TRADE = {
    "Stall": ("canopied steamer cart", "flat market counter", "tiered produce stall", "covered goods booth"),
    "Goods": ("small parcel tray", "large parcel tray", "tall storage jar", "tray of rolls", "sample tray",
              "stacked rolls"),
    "Freight": ("slatted crate", "bound crate", "lidded barrel", "loaded parcel sled"),
    "Fishing": ("net-mending frame", "cane fish trap", "bundled oars", "rope spool on stand"),
    "Amenity": ("long bench", "drawer serving table", "bound notice pillar", "carved stone basin"),
    "Domestic": ("wash tub with folded cloth", "folding and sewing bench", "drying frame with cloth",
                 "tub of upright canes"),
    "Garden": ("potted shrub", "planter box shrub", "tall potted tree", "wide planter hedge"),
    "Ritual": ("spirit-tablet pillar", "offering table", "tall incense burner", "large standing censer"),
}
SIGN_WORDS = {
    0: ("tea", "wine", "rice", "cloth", "medicine", "incense"),
    1: ("inn", "cloth dealer", "boat dealer", "south-north goods", "tea dealer", "wine dealer", "rice dealer",
        "medicine dealer", "incense dealer"),
    2: ("boat", "travel", "south", "north", "tea", "wine"),
    3: ("mountain", "water", "spring", "good fortune", "medicine", "rice"),
    4: ("cloth", "incense", "tea", "wine", "rice", "medicine"),
}
SIGN_FORMS = ("hanging cloth banner", "wide board", "tall cloth banner", "square board", "long fascia board")
LIGHT = {"StreetLantern": "hanging lantern", "InteriorLamp": "standing lamp", "HearthEmbers": "ember hearth",
         "SignalBeacon": "signal brazier", "LanternGarland": "lantern garland"}
TRACE = {
    "Ceramic": ("tea bowl", "deep bowl", "serving dish", "handled jug", "bud bottle", "spoon and rest",
                "covered dish", "incense cup"),
    "Document": ("bound register", "rolled scroll", "open ledger page", "labelled booklet"),
    "Textile": ("folded garment", "folded blanket", "laid cloth length", "folded cloth stack"),
    "Personal": ("small tie case", "comb or tool roll", "thread spool", "thread dish"),
    "Meal": ("leaf dish of grain", "bamboo plate of food", "grain scoop", "open food parcel"),
    "Medicine": ("dropper vial", "medicine crock", "rack of packets", "stoppered vial"),
    "Wear": ("foot-wear mark", "scattered chips", "drag scratches", "damp joint stain"),
}
MOUNT = {"Suspension": "hang", "ContactPlane": "mark"}


COMMISSIONS = {
    "SM_Int_Furniture_49": ("low camphor drawer chest", "floor"),
    "SM_Int_Furniture_50": ("two-door folio cabinet", "floor"),
    "SM_Int_Furniture_51": ("two-compartment grain coffer", "floor"),
    "SM_Int_Registry_01": ("notary's locking deed counter", "floor"),
    "SM_Int_Registry_02": ("seal tray with paste dish and stamped deed", "top"),
    "SM_Int_Registry_03": ("courier dispatch press with route slips", "floor"),
    "SM_Int_Registry_04": ("broker's sample counter", "floor"),
    "SM_Int_Registry_05": ("piece goods frame with swatches and parcels", "floor"),
    "SM_Int_Registry_06": ("docket return with sorting trays", "floor"),
    "SM_Int_Registry_07": ("hanging brush stand and inkstone", "top"),
    "SM_Int_Registry_08": ("suspended river steelyard with sample load", "floor"),
    "SM_Int_Registry_09": ("shallow two-door dispatch case", "floor"),
    "SM_Int_Registry_10": ("two-tray manifest counter with river tracery", "floor"),
    "SM_Int_Registry_11": ("inked woodblock, rubbing pad and half-lifted manifest", "top"),
    "SM_Int_Registry_12": ("drying frame for fresh shipping receipts", "floor"),
    "SM_Int_Registry_13": ("loading rack of locked and tagged tea chests", "floor"),
    "SM_Int_Registry_14": ("open shipping chest of tea cakes and straw", "floor"),
    "SM_Int_Registry_15": ("equal-arm balance with a tea sample and graduated weights", "top"),
    "SM_Int_Registry_16": ("brass-shod weighing counter with weights drawer", "floor"),
    "SM_Int_Registry_17": ("split tea cakes, scoop and tasting tray", "top"),
    "SM_Int_Registry_18": ("tally cabinet with matched slips and archive rolls", "floor"),
    "SM_Int_Registry_19": ("courier carrying pole and two document panniers", "floor"),
    "SM_Int_Registry_20": ("guild council table with pierced stretchers", "floor"),
    "SM_Int_Registry_21": ("unrolled harbor chart and cargo markers", "top"),
    "SM_Int_Registry_22": ("canopied daybed with a folded coverlet", "floor"),
    "SM_Int_Registry_23": ("sliding document tray with stepped sill bearings", "top"),
    "SM_Int_Registry_24": ("freight counter with a brass river apron and receipt trays", "floor"),
    "SM_Int_Registry_25": ("tariff counter with a coin grille and two weight drawers", "floor"),
    "SM_Int_Registry_26": ("bookmatched tea counter with woven sample baskets", "floor"),
    "SM_Int_Registry_27": ("cloth broker’s counter with swatches on two rails", "floor"),
    "SM_Int_Registry_28": ("express window with tied mail and a scalloped valance", "floor"),
    "SM_Int_Registry_29": ("pass office counter with six stamp drawers", "floor"),
    "SM_Int_Registry_30": ("freight archive with ribbon files and paired chests", "floor"),
    "SM_Int_Registry_31": ("tariff sample cabinet with paired tea caddies and scales", "floor"),
    "SM_Int_Registry_32": ("charter shelf with a fan of bamboo tally slips", "floor"),
    "SM_Int_Registry_33": ("rack of hanging cloth lengths and bolt ends", "floor"),
    "SM_Int_Registry_34": ("express sorting wall with addressed bundles and route tabs", "floor"),
    "SM_Int_Registry_35": ("pass cabinet with a bank of seal boxes and rolled permits", "floor"),
    "SM_Int_Decor_49": ("unfinished basket", "top"),
    "SM_Int_Decor_50": ("spice measures", "top"),
    "SM_Int_Decor_51": ("open tea case", "top"),
    "SM_Int_Decor_52": ("weaving tools and spare splints", "top"),
    "SM_Int_Decor_53": ("handled market basket", "top"),
    "SM_Int_Decor_54": ("merchant's balance", "top"),
    "SM_Int_Decor_55": ("stapled bowl and repair tools", "top"),
    "SM_Int_Decor_56": ("pinned bolt and shears", "top"),
    "SM_Int_Decor_57": ("splicing fid and coil", "top"),
    "SM_Int_Decor_58": ("adze and scarf joint", "top"),
    "SM_Int_Decor_59": ("palm and patch kit", "top"),
    "SM_Int_Decor_60": ("floats and shuttles", "top"),
    "SM_Int_Decor_61": ("rigging blocks on a bight", "top"),
    "SM_Int_Decor_62": ("open personal sewing chest", "top"),
    "SM_Int_Furniture_52": ("split-cane sales counter", "floor"),
    "SM_Int_Furniture_53": ("tea parcel return", "floor"),
    "SM_Int_Furniture_54": ("hoop and sieve rack", "floor"),
    "SM_Int_Furniture_55": ("split-cane bench", "floor"),
    "SM_Int_Furniture_56": ("reed cradle", "floor"),
    "SM_Int_Furniture_57": ("open millet bins", "floor"),
    "SM_Int_Furniture_58": ("potter's display rack", "floor"),
    "SM_Int_Furniture_59": ("foot-treadle loom", "floor"),
    "SM_Int_Furniture_60": ("rope jack", "floor"),
    "SM_Int_Furniture_61": ("carved rib and spar bench", "floor"),
    "SM_Int_Furniture_62": ("sailcloth roller rack", "floor"),
    "SM_Int_Furniture_63": ("net frame", "floor"),
    "SM_Int_Furniture_64": ("divided chandler's counter", "floor"),
    "SM_Int_Furniture_65": ("sailmaker's box bed", "floor"),
    "SM_Trade_Domestic_29": ("soaking vat with bent splints", "floor"),
    "SM_Trade_NetLoft_01": ("wide net with corks and lead line", "floor"),
    "SM_Trade_NetLoft_02": ("short indigo net on trestles", "floor"),
    "SM_Trade_NetLoft_03": ("harbour tender under repair", "floor"),
    "SM_Trade_NetLoft_04": ("knotting bench with netting needles", "floor"),
    "SM_Trade_NetLoft_05": ("six-spoke winding jack", "floor"),
    "SM_Trade_NetLoft_06": ("creels with a half-woven lip", "floor"),
    "SM_Trade_QuayShop_01": ("indigo shade with five lappets", "hang"),
    "SM_Trade_QuayShop_02": ("waxed shade with an indigo hem", "hang"),
    "SM_Trade_QuayShop_03": ("seven-panel white scalloped awning", "hang"),
    "SM_Trade_QuayShop_04": ("low split shop shade", "hang"),
    "SM_Trade_QuayShop_05": ("double-sided sailing junk relief", "hang"),
    "SM_Trade_QuayShop_06": ("carved carp in a hanging roundel", "hang"),
    "SM_Trade_QuayShop_07": ("rope coil and knot trade sign", "hang"),
    "SM_Trade_QuayShop_08": ("hanging abacus with brass counters", "hang"),
    "SM_Trade_QuayShop_09": ("hemp sample rail with three hanks", "hang"),
    "SM_Trade_QuayShop_10": ("wet cast net and mending tools", "hang"),
    "SM_Trade_QuayShop_11": ("curing rail with six scored fish", "hang"),
    "SM_Trade_QuayShop_12": ("dyed canvas samples and sewing silk", "hang"),
    "SM_Trade_QuayShop_13": ("tally sticks and a half-written receipt", "hang"),
    "SM_Trade_QuayShop_14": ("scale junk and spokeshave", "hang"),
    "SM_Trade_QuayShop_15": ("graded teas with scoop and tasting cups", "hang"),
    "SM_Trade_QuayShop_16": ("unsealed cargo inspection case", "hang"),
    "SM_Trade_QuayShop_17": ("five threaded netting shuttles and mesh gauge", "hang"),
    "SM_Trade_QuayShop_18": ("braided prow knot with twin pendants", "hang"),
    "SM_Trade_QuayShop_19": ("six tied cakes of pressed tea", "hang"),
    "SM_Trade_QuayShop_20": ("caulking irons, mallet and try square", "hang"),
    "SM_Trade_Quayside_01": ("treadwheel crane and slung cargo", "floor"),
    "SM_Trade_Quayside_02": ("sailcloth shade over wrapped consignments", "floor"),
    "SM_Trade_Quayside_03": ("cloth carrier with six bolts", "floor"),
    "SM_Trade_Quayside_04": ("partly unloaded bale stack", "floor"),
    "SM_Trade_Quayside_05": ("steelyard with sample and nested weights", "floor"),
    "SM_Trade_Quayside_06": ("four staved oil casks on skids", "floor"),
    "SM_Trade_Quayside_07": ("capstan with flaked hauling line", "floor"),
    "SM_Trade_Quayside_08": ("mast sections on three saddles", "floor"),
    "SM_Trade_Quayside_09": ("swing hoist with a reefed sail", "floor"),
    "SM_Trade_Quayside_10": ("tarred bollard and coiled towline", "floor"),
    "SM_Trade_Quayside_11": ("shroud rack with floats", "floor"),
    "SM_Trade_Quayside_12": ("rigger's bench and loose deadeyes", "floor"),
    "SM_Trade_WharfGarden_01": ("ferryman's octagonal tree seat", "floor"),
    "SM_Trade_WharfGarden_02": ("stone tree well with tied cane rail", "floor"),
    "SM_Trade_WharfGarden_03": ("courtyard water crock and bamboo dipper", "floor"),
    "SM_Trade_WharfGarden_04": ("timber bamboo bed with bound cuttings", "floor"),
    "SM_Trade_WharfGarden_05": ("crossed cane garden screen", "floor"),
    "SM_Trade_WharfGarden_06": ("bean trellis with rain lilies", "floor"),
    "SM_Trade_WharfGarden_07": ("potter's flower display on reused crates", "floor"),
    "SM_Trade_Shipyard_01": ("merchant junk on the stocks", "floor"),
    "SM_Trade_Shipyard_02": ("shear legs and slung cap rail", "floor"),
    "SM_Trade_Shipyard_03": ("caulker's stage with pitch pail", "floor"),
    "SM_Trade_Shipyard_04": ("sailmaker's shaded cutting bench", "floor"),
    "SM_Trade_Shipyard_05": ("shipwright's plane and frame saw", "floor"),
    "SM_Trade_Shipyard_06": ("seasoning strakes and spare rounds", "floor"),
    "SM_Trade_Shipyard_07": ("riggers' float line and leaded net", "floor"),
    "SM_Trade_Shipyard_08": ("fluked anchor on a cradle", "floor"),
    "SM_Trade_Freight_41": ("spanning derrick and wet sling", "floor"),
    "SM_Trade_Freight_42": ("chocked handcart", "floor"),
    "SM_Trade_Freight_43": ("slatted tea case", "floor"),
    "SM_Trade_Freight_44": ("sampan under repair", "floor"),
    "SM_Trade_Freight_45": ("sail on a drying frame", "floor"),
    "SM_Trade_Sign_43": ("lettered shop shade with woven roundel", "hang"),
    "SM_Trade_Sign_44": ("grain pendant and sheaf", "hang"),
    "SM_Trade_Sign_45": ("porcelain roundel", "hang"),
    "SM_Trade_Sign_46": ("dyer's cloth samples", "hang"),
    "SM_Trade_Sign_47": ("loop and splice", "hang"),
    "SM_Trade_Sign_48": ("rib and caulking flag", "hang"),
    "SM_Trade_Sign_49": ("sailmaker's panel", "hang"),
    "SM_Trade_Sign_50": ("net with floats", "hang"),
    "SM_Trade_Sign_51": ("chandler's valance", "hang"),
    "SM_Trade_Sign_52": ("indigo boat banner for a manifest clerk", "hang"),
    "SM_Trade_Sign_53": ("brass-bound sign for bonded tea", "hang"),
    "SM_Trade_Sign_54": ("indigo shipping guild plaque", "hang"),
    "SM_Trade_Sign_55": ("cloth banner for southbound dispatches", "hang"),
    "SM_Trade_Sign_56": ("gilded blessing in an open fretwork frame", "hang"),
    "SM_Trade_Sign_57": ("festival blessing on a scalloped red and indigo hanging", "hang"),
    "SM_Trade_Sign_58": ("spring calligraphy flanked by a pair of brushes", "hang"),
    "SM_Trade_Sign_59": ("north press medallion with a pierced lantern frame", "hang"),
    "SM_Trade_Sign_60": ("fragrant rice streamer for the pastry kitchen", "hang"),
    "SM_Trade_Sign_61": ("tea leaf fan with gilded bamboo ribs", "hang"),
    "SM_Trade_Sign_62": ("mountain and water painting scroll with a weighted hem", "hang"),
    "SM_Int_Atelier_01": ("openwork lamp counter with bamboo drawers", "floor"),
    "SM_Int_Atelier_02": ("eight-sided festival lantern with a lotus foot", "top"),
    "SM_Int_Atelier_03": ("round bamboo lamp frame on the splitting jig", "top"),
    "SM_Int_Atelier_04": ("lantern rack under a carved cloud rail", "floor"),
    "SM_Int_Atelier_05": ("low frame maker's bench with a rush seat", "floor"),
    "SM_Int_Atelier_06": ("household table with a recessed red apron", "floor"),
    "SM_Int_Atelier_07": ("evening rice tray and two settings", "top"),
    "SM_Int_Atelier_08": ("calligrapher's counter with paper drawers", "floor"),
    "SM_Int_Atelier_09": ("brush and fresh ink beside an open album", "top"),
    "SM_Int_Atelier_10": ("suspended brushes and ink stick stand", "top"),
    "SM_Int_Atelier_11": ("display screen with narrow bamboo scrolls", "floor"),
    "SM_Int_Atelier_12": ("pigment drawers and cubbies for seals", "floor"),
    "SM_Int_Atelier_13": ("lattice daybed with a rolled summer cover", "floor"),
    "SM_Int_Atelier_14": ("brass mirror on an open comb box", "top"),
    "SM_Int_Atelier_15": ("double rail with drying sheets of handmade paper", "floor"),
    "SM_Int_Atelier_16": ("timber screw press with layered paper felts", "floor"),
    "SM_Int_Atelier_17": ("pulp vat with a lifted screen and deckle", "floor"),
    "SM_Int_Atelier_18": ("corded paper stacks and bone folder", "top"),
    "SM_Int_Atelier_19": ("blossom rice cakes on a woven cooling tray", "top"),
    "SM_Int_Atelier_20": ("stacked bamboo steamers under an offset lid", "top"),
    "SM_Int_Atelier_21": ("carved pastry mould, rolling pin and dough board", "top"),
    "SM_Int_Atelier_22": ("rice bins with fitted lids, measure and scoop", "floor"),
    "SM_Int_Atelier_23": ("tea counter with two levels of caddies", "floor"),
    "SM_Int_Atelier_24": ("celadon tea set and loop-handled kettle", "top"),
    "SM_Int_Atelier_25": ("curved-back tea chair with a woven seat", "floor"),
    "SM_Int_Atelier_26": ("tea shelf with a scalloped valance and lidded jars", "floor"),
    "SM_Int_Atelier_27": ("standing river painting in a lacquered frame", "floor"),
    "SM_Int_Atelier_28": ("painter's long table with a split stretcher", "floor"),
    "SM_Int_Atelier_29": ("painted scrolls rolled into clay jars", "floor"),
    "SM_Int_Atelier_30": ("shell palette with pestle and mineral colours", "top"),
    "SM_Int_Atelier_31": ("narrow painter's berth with under-bed linen drawers", "floor"),
    "SM_Int_Atelier_32": ("hawthorn and golden fruit skewers in a fan stand", "top"),
    "SM_Int_Atelier_33": ("stepped tray of peach and persimmon sweets", "top"),
    "SM_Int_Atelier_34": ("sugar cupboard with cones, packets and compotes", "floor"),
    "SM_Int_Atelier_35": ("sugar slab with cut strips and a copper pan", "top"),
    "SM_Int_Atelier_36": ("divided gift case with an open silk lid", "top"),
    "SM_Int_Atelier_37": ("pastry counter with covered baskets and a scalloped rail", "floor"),
    "SM_Int_Atelier_38": ("red carp lantern on a low bamboo arch", "top"),
    "SM_Int_Atelier_39": ("two suspended carp lanterns over folded paper", "floor"),
    "SM_Int_Atelier_40": ("tied splints and unfinished lantern hoops on a peg board", "top"),
    "SM_Int_Atelier_41": ("double lotus lantern on a fluted pedestal", "top"),
    "SM_Int_Atelier_42": ("indigo display frame with paired palace lamps", "floor"),
    "SM_Int_Atelier_43": ("noodle drying frame with two rows of strands", "floor"),
    "SM_Int_Atelier_44": ("celadon noodle bowl, pickles and chopsticks", "top"),
    "SM_Int_Atelier_45": ("noodle cutting board, rolling pin and portion coils", "top"),
    "SM_Trace_Wear_33": ("notary's indigo runner with a stamped border", "floor"),
    "SM_Trace_Wear_34": ("bound sage cloth for sample inspection", "floor"),
    "SM_Trace_Wear_35": ("jointed reed mat for the receiving desk", "floor"),
    "SM_Trace_Wear_36": ("twill runner at the printing bench", "floor"),
    "SM_Trace_Wear_37": ("indigo scale runner with opposed measuring bars", "floor"),
    "SM_Trace_Wear_38": ("red guild hall carpet with a pierced border", "floor"),
    "SM_Trace_Wear_39": ("blue lamp-shop mat with a lotus-roundel border", "floor"),
    "SM_Trace_Wear_40": ("reed runner with an ink-brush binding", "floor"),
    "SM_Trace_Wear_41": ("drying mat in the north paper room", "floor"),
    "SM_Trace_Wear_42": ("gold bakery mat with flower knots", "floor"),
    "SM_Trace_Wear_43": ("celadon tea-house runner with a cup motif", "floor"),
    "SM_Trace_Wear_44": ("indigo fern mat for the painter", "floor"),
    "SM_Trace_Wear_45": ("river bends woven into a freight-office runner", "floor"),
    "SM_Trace_Wear_46": ("chain of square-holed coins at the appraisal desk", "floor"),
    "SM_Trace_Wear_47": ("paired tea leaves on the broker’s indigo strip", "floor"),
    "SM_Trace_Wear_48": ("striped pattern book in the cloth house", "floor"),
    "SM_Trace_Wear_49": ("winged dispatch mark on a short blue runner", "floor"),
    "SM_Trace_Wear_50": ("cinnabar seal and paired key borders at the permit desk", "floor"),
    "SM_Int_CrestCraft_01": ("votive paper counter with fitted drawers", "floor"),
    "SM_Int_CrestCraft_02": ("relief block and paper flower tools", "top"),
    "SM_Int_CrestCraft_03": ("pilgrim tea shelf with kettle", "floor"),
    "SM_Int_CrestCraft_04": ("traveller's bench", "floor"),
    "SM_Int_CrestCraft_05": ("timber scripture press", "floor"),
    "SM_Int_CrestCraft_06": ("scripture case with bound folios", "floor"),
    "SM_Int_CrestCraft_07": ("hanging balance for incense powder", "floor"),
    "SM_Int_CrestCraft_08": ("case of incense sticks and lidded jars", "floor"),
    "SM_Int_CrestCraft_09": ("incense packing bench", "floor"),
    "SM_Int_CrestCraft_10": ("mortar and incense mixing set", "top"),
    "SM_Int_CrestCraft_11": ("incense drying frame", "floor"),
    "SM_Int_CrestCraft_12": ("votive paper and flower case", "floor"),
    "SM_Int_CrestCraft_13": ("pilgrim pack and sun hat on a rack", "floor"),
    "SM_Int_Weaving_01": ("timber loom with a partly woven length", "floor"),
    "SM_Int_Weaving_02": ("spinning wheel", "floor"),
    "SM_Int_Weaving_03": ("thread spools", "top"),
    "SM_Int_Weaving_04": ("yarn swift", "top"),
    "SM_Int_Weaving_05": ("dyed hanks on a rail", "floor"),
    "SM_Int_Weaving_06": ("basket of skeins", "floor"),
    "SM_Int_SilkShop_01": ("cloth measuring counter", "floor"),
    "SM_Int_SilkShop_02": ("folded lengths of silk", "top"),
    "SM_Int_SilkShop_03": ("shears and measuring tools", "top"),
    "SM_Int_SilkShop_04": ("silk display rack", "floor"),
    "SM_Int_SilkShop_05": ("cloth sample stand", "floor"),
    "SM_Int_SilkShop_06": ("plum embroidery hoop", "top"),
    "SM_Int_SilkShop_07": ("coffer of packed silks", "floor"),
    "SM_Trade_CrestSign_01": ("fortune medallion", "hang"),
    "SM_Trade_CrestSign_02": ("tea medallion", "hang"),
    "SM_Trade_CrestSign_03": ("incense medallion", "hang"),
    "SM_Trade_CrestWork_01": ("stand of votive offerings", "floor"),
    "SM_Trade_CrestWork_02": ("roadside tea bench", "floor"),
    "SM_Trade_CrestWork_03": ("rack of woven sandals", "floor"),
    "SM_Trade_CrestWork_04": ("weighted tray of aromatic shavings", "floor"),
    "SM_Trade_CrestWork_05": ("split billets for incense making", "floor"),
    "SM_Trade_CrestWork_06": ("paper frames outside the votive shop", "floor"),
    "SM_Trade_CrestWork_07": ("tea vessel wash tubs", "floor"),
    "SM_Trade_Harvest_01": ("tripod picking ladder", "floor"),
    "SM_Trade_Harvest_02": ("bound panniers", "floor"),
    "SM_Trade_Harvest_03": ("trays of sliced fruit", "floor"),
    "SM_Trade_Harvest_04": ("orchard sorting bench", "floor"),
    "SM_Trade_Harvest_05": ("fruit drying rack", "floor"),
    "SM_Trade_Harvest_06": ("stack of covered sieves", "floor"),
    "SM_Trade_Orchard_01": ("heads of leafy greens", "floor"),
    "SM_Trade_Orchard_02": ("chrysanthemum border", "floor"),
    "SM_Trade_Orchard_03": ("trained gourd vines", "floor"),
    "SM_Trade_Orchard_04": ("onions and herbs", "floor"),
    "SM_Trade_Orchard_05": ("glazed orchard water jars", "floor"),
    "SM_Trade_Persimmon_01": ("forked persimmon tree", "floor"),
    "SM_Trade_Persimmon_02": ("long-branched persimmon tree", "floor"),
    "SM_Trade_Persimmon_03": ("ridge persimmon tree", "floor"),
    "SM_Trade_Persimmon_04": ("courtyard persimmon tree", "floor"),
    "SM_Trade_SilkBanner_01": ("woven shuttle banner", "hang"),
    "SM_Trade_SilkBanner_02": ("plum knot banner", "hang"),
}


def name_of(stem, category):
    if stem in COMMISSIONS:
        return COMMISSIONS[stem][0]
    number = int(stem[-2:]) - 1
    if category == "Furniture":
        series, form = divmod(number, 6)
        return FURNITURE[form][series]
    if category == "Decor":
        return DECOR.get(number + 1) or DECOR_FORMS[number % 6]
    if category == "Goods" and number >= 48:
        return "rack of drying " + ("chillies", "flower buds", "rice ears")[number % 3]
    if category == "Freight":
        series, form = divmod(number, 4)
        if form == 0 and series < 4:
            return "open tea chest" if not series else "open chest of parcels"
        if form == 1 and series >= 4:
            return "banded strongbox"
        if form == 2 and series >= 4:
            return "woven shipping hamper"
        if form == 3 and series >= 7:
            return "loaded handcart"
    if category == "Ritual" and number in (0, 4):
        return ("wish-paper stand", "wish-tablet stand")[number // 4]
    if category == "Fishing" and number % 4 == 2 and number < 12:
        return "bundled oars"
    if category == "Sign":
        series, form = divmod(number, 5)
        words = SIGN_WORDS[form]
        return f"{SIGN_FORMS[form]} reading '{words[series % len(words)]}'"
    if category in TRADE:
        return TRADE[category][number % len(TRADE[category])]
    if category in TRACE:
        return TRACE[category][number % len(TRACE[category])]
    return LIGHT[category]


def build(root=ROOT):
    rows = {}
    for stem, row in sj.load_catalog(root).items():
        if not row.get("counted"):
            continue
        prefix = stem.split("_")[1]
        mount = MOUNT.get(row.get("pivot")) or ("top" if prefix == "Trace" or row["category"] in ("Decor", "Goods")
                                                else "floor")
        if stem in COMMISSIONS:
            mount = COMMISSIONS[stem][1]
        rows[stem] = dict(name=name_of(stem, row["category"]), group=row["category"], sizeCm=row["spanCm"], mount=mount)
    return rows


def load(root=ROOT):
    path = Path(root) / LIBRARY.relative_to(ROOT)
    if not path.is_file():
        return build(root)
    rows = json.loads(path.read_text(encoding="utf-8"))["objects"]
    # Retain the survey's names, including local annotations. New commissions
    # are discoverable in the working catalog before a new survey is issued.
    missing = COMMISSIONS.keys() - rows.keys()
    if missing and (Path(root) / "Staging/City/Catalog.json").is_file():
        current = build(root)
        rows.update({stem: current[stem] for stem in missing if stem in current})
    return rows


def main():
    cli = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    cli.add_argument("--write", action="store_true")
    cli.add_argument("--find", default="")
    args = cli.parse_args()
    rows = build()
    if args.write:
        lines = ",\n".join(f"    {json.dumps(k)}: {json.dumps(v, ensure_ascii=False)}" for k, v in sorted(rows.items()))
        LIBRARY.write_text('{\n  "note": "Generated by tools/city/object_library.py --write",\n  "objects": {\n'
                           + lines + "\n  }\n}\n", encoding="utf-8")
        print(f"{len(rows)} objects -> {LIBRARY.relative_to(ROOT)}")
    for stem, row in sorted(rows.items()):
        if args.find and args.find.lower() in (row["name"] + row["group"]).lower():
            print(f"{stem:28} {row['name']:44} {row['sizeCm']} {row['mount']}")


if __name__ == "__main__":
    main()
