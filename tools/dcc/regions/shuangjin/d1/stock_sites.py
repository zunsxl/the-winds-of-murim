"""Survey of the fitting yard just down-quay of freight pier two.

The shipwright measures from the keel. Along runs toward the ferry,
outboard toward the sea. Keep offsets in the keel frame until placement.
All dimensions in cm.
"""

DATUM = (-15687, -12645, 201.5)
PAD = (2090, 1210)


# Bottom centres in the common keel frame. The hoists are not concentric
# with the hull. Preserve the slight overhang of the wooden handspikes.
PIECES = (
    ("Hull", 27.113, 0),
    ("Hoists", 0, 5.920),
    ("TarStage", 0, 430),
    ("Sailmaker", -900, -397.967),
    ("Sawyer", 2, -401.964),
    ("Strakes", 911.25, 371.317),
    ("Net", 902.657, -376.5),
    ("Anchor", -922.391, 378.373),
)


def fit(plan):
    """Stand all eight models on the same timber course, quarter-turned."""
    x,y,z = DATUM
    place = plan.site_items(1, "Stocks", "Street_D1", "Street_D1_Connections")
    for number,(label,along,across) in enumerate(PIECES,1):
        place(label, f"Trade_Shipyard_{number:02}", (x-across,y+along,z), 90)
