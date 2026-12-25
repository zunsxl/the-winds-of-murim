"""Stone courses and two grated eave drains on the net-drying square.

The paving indices follow the eight by eleven beds at HUB_D1_03. Keep
the same top, skirt and collision as the cut stone slab at each pitch.
"""

# World X along the two lower drip edges, cm.
DRAINS = (-13366, -12374)


def lay(m, corners, bottom, top, pave, stone, wood):
    """Carry the bond continuously through the cuts at 049 and 059."""
    x0,y0 = corners[0]
    x1,y1 = corners[2]

    def course(left, right, surface, z=top):
        xy = ((left,y0),(right,y0),(right,y1),(left,y1))
        # The work court is laid across the quay. The darker margins
        # run along it, each chart wrapping instead of starting afresh.
        chart = ([(x/421,y/421) for x,y in xy] if surface == pave
                 else [(y/493,-x/493) for x,y in xy])
        m.loft([[(x,y,h) for x,y in xy] for h in (bottom,z)],
               pave,top=surface,top_uv=chart)

    mid = (y1+y0)/2
    drain = next((x for x in DRAINS if x0<x-30 and x+30<x1 and -17855<mid<-16090),None)
    if drain is None:
        course(x0,x1,pave)
        return
    # The same UBX walk surface spans the narrow joints between grates.
    course(x0,drain-29,pave)
    course(drain-29,drain-16,stone)
    course(drain-16,drain+16,stone,top-7)
    course(drain+16,drain+29,stone)
    course(drain+29,x1,pave)
    count = round((y1-y0)/20)
    pitch = (y1-y0)/count
    for i in range(count):
        y = y0+pitch*(i+.5)
        m.box(wood if i%6 else stone,(drain,y,top-4),(32,pitch-2.8,8))
