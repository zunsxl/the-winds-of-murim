"""Optional loads on the delivered Shuangjin R2 meshes. One permanent choice per look.

resident_wardrobe.tile evaluates this on Tile vertices. All three corners of a
triangle must agree at every LOD. VertexInterpolator then passes that constant
to the opacity mask (1 - Removed) in both the camera and shadow passes.
The stock actor and unsupported models always keep the delivered equipment.
In particular, leave 06 loaded. Its LOD1 creel lining has only two faces.
"""

DESCRIPTIONS = {
    2: "Pilot without the belt fid and its strap. Keep the shoulder coil.",
    3: "Shipwright without the belt bundle of pegs and drift. Keep the adze and tool roll.",
    4: "Runner without the sheathed knife and its hangers. Keep the dispatch.",
    5: "Tea factor without the hanging tin and cord net. Keep the caddy and lid in hand.",
    7: "Dyer without the two stirring paddles and their lashing. Keep the yoke and skeins.",
    9: "Inspector without the document case and shoulder strap. Keep the belt and scales.",
    10: "Scribe without the rolled manifest at the left hip. Keep the brush, seal and tally.",
    12: "Broker without the account book and tally at the right hip. Keep the abacus.",
    13: "Tea host returning with an empty tray. Keep the lacquer tray and brass rim.",
    14: "Lantern maker without the tool pouch and its contents. Keep the cross-belt, lantern and brush.",
    17: "Grower with a cleared hamper. Keep the fruit in hand and the load ropes.",
    18: "Weaver without the hanging mending kit. Keep the shuttle and thread in hand.",
    19: "Mender without the belt roll and its tools. Keep the jar and drill.",
    21: "Florist with an empty basket. Keep the peony in hand.",
    22: "Attendant without the incense case, sticks and tethered cap. Keep the bell and cord.",
}
MODELS = tuple(DESCRIPTIONS)


def code() -> str:
    """Scalar vertex mask for the city Tile custom node. Rest is in bind cm, +X left, +Y forward."""
    return """
    if (Carry != 1 || Model == 0 || Slot == 0) return 0;
    float x = Rest.x, y = Rest.y, z = Rest.z;
    bool leather = Slot == 7, timber = Slot == 10, bronze = Slot == 12;
    bool cloth = Slot == 1 || Slot == 2;
    float2 chart = Detail - Main;

    // Two paddles behind the bar, including the madder bands. Only the centre lash goes.
    if (Model == 7) return (timber && y < -14.8) ||
        (Slot == 8 && x > -3 && x < 7 && y < -10 && z > 117 && z < 128);
    // The case is sewn as Garments. Its leather charts sit between the office belt
    // and belt tongue offsets (-.6 and 5.305). The two bronze clasps are central.
    if (Model == 9) return (leather && chart.x > .5 && chart.x < 4) || (bronze && x > 10);
    // In bind the entire tea service rides the extended right hand. The tray and
    // its rim are Lacquer and Bronze. The nearest sleeve ends before x = -60.
    if (Model == 13) return x < -65 && (cloth || timber || Slot == 13);
    // Fruit, calyces, leaves and cut spurs. The highest timber rim is at 110.05.
    if (Model == 17) return y < -5 && z > 98 && (leather || (timber && z > 111));

    // Equipment retained the old material widths in surface.py (OLD_METRES).
    // After undoing the UE V flip, those UVs scale from the origin. Garments
    // instead have per-piece offsets. Check both components, even at a seam.
    float2 uv = Main - float2(0, 1), detailUV = Detail - float2(0, 1);
    bool hideChart = all(abs(detailUV - 1.11 * uv) < .02);
    if (Model == 21) return x > 9 && z > 100 &&
        (leather || (Slot == 2 && z > 112.3 && hideChart)); // petals, clear of the linen liner and lip ties

    if (Model == 5) {
        // The net in cast/05/costume.py includes four ribs, ties, hanger, knot
        // and ends. Reject jacket stitches and sash tassels in the same space.
        bool net = Slot == 8 && ((chart.x > .7 && chart.x < 2.6) || abs(chart.x - 3.664) < .1 || chart.y < -5.6);
        return abs(x) < 10 && y > 14 && (Slot == 1 || leather || Slot == 9 || bronze || net);
    }
    bool ramieChart = all(abs(detailUV - 1.70 * uv) < .02);
    if (Model == 4) return x > 5 && x < 26 && z > 78 && z < 116 &&
        (leather || bronze || ((Slot == 2 || Slot == 4 || Slot == 8) && ramieChart));

    // A complete belt assembly, including its own tongue, ring, studs and ties.
    // Stay on the named side, well inside the outstretched arms in bind.
    bool leftLoad = Model == 2 || Model == 10 || Model == 22;
    bool rightLoad = Model == 3 || Model == 12 || Model == 14 || Model == 18 || Model == 19;
    float sideX = leftLoad ? x : -x;
    if (!(leftLoad || rightLoad) || sideX <= 2 || sideX >= 30 || y <= 4 || z <= 70 || z >= 124) return 0;
    // 02, 18 and 22 also have a separate sewn leather loop over the sash.
    // The metal chart excludes 03's apron rivets and 14's cross-belt ring.
    return (cloth && ramieChart) || (leather && (hideChart || Model == 2 || Model == 18 || Model == 22)) ||
        (bronze && all(abs(detailUV - 1.44 * uv) < .02)) || timber || Slot == 11 || Slot == 9 ||
        (Slot == 4 && all(abs(detailUV - 1.52 * uv) < .02));
    """
