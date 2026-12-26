"""Typeset the optional A3 field atlas from the browser's measured geometry.
Run via print_yunchuan_atlas.cjs to refresh every drawing first.
All layout helpers take points from the top left of the page.
"""

from pathlib import Path
import json
import os
from PIL import Image
from reportlab import rl_config
from reportlab.pdfgen import canvas
from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A3, landscape
from reportlab.pdfbase import pdfmetrics as metrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.utils import ImageReader
from io import BytesIO

rl_config.useA85 = 0
work = Path("Saved/AtlasPrint")
os.environ.setdefault("SOURCE_DATE_EPOCH", "1798218000")
source = Path("docs/references/Yunchuan-Map.png")
d = json.loads((work / "catalog.json").read_text(encoding="utf-8"))
plates, plans, legend, links = (d[key] for key in ("places", "plans", "legend", "exits"))
ids = list(legend)
MAP = {key: 3 + 3 * i for i, key in enumerate(ids)}
w, h = landscape(A3)
target = Path("output/pdf/Yunchuan-Field-Atlas.pdf")
target.parent.mkdir(parents=True, exist_ok=True)
c = canvas.Canvas(str(target), pagesize=(w, h), pageCompression=1, invariant=True)
c.setTitle("Yunchuan | Field atlas")
c.setCreator("The Winds of Murim")
c.setAuthor("The Winds of Murim")
c.setSubject("Proposed local plans, routes, work and camera studies for all 21 destinations")
c.showOutline()
for label, font in [
    ("Display", "georgia"),
    ("DisplayIt", "georgiai"),
    ("Body", "segoeui"),
    ("Bold", "segoeuib"),
]:
    metrics.registerFont(TTFont(label, str(Path("C:/Windows/Fonts") / (font + ".ttf"))))
ink = "#1c3936"
soft = "#4f6357"
teal = "#143e3d"
jade = "#236058"
red = "#993e26"
dark = "#112e30"
gold = "#e8c389"
ivory = "#faf7ed"
light = "#f2eddd"
pale = "#e1dbca"
line = "#c6c4ac"
width = w - 84
issues = []


def fmt(n):
    return f"{n:.2f}".rstrip("0").rstrip(".")


def ht(n):
    return ("+" if n > 0 else "") + fmt(n)


def label(txt):
    return txt.replace("–", "-").replace("—", "-").replace("−", "-").replace("‑", "-")


def box(x, y, a, b, color):
    c.setFillColor(HexColor(color))
    c.rect(x, h - y - b, a, b, fill=1, stroke=0)


def ln(x, y, a, b, color=line, t=0.6):
    c.setLineWidth(t)
    c.setStrokeColor(HexColor(color))
    c.line(x, h - y, a, h - b)


def dot(x, y, r, color):
    c.setFillColor(HexColor(color))
    c.circle(x, h - y, r, fill=1, stroke=0)


def t(x, y, s, size=12, font="Body", color=ink, anchor="l", limit=None):
    s = label(str(s))
    if limit and metrics.stringWidth(s, font, size) > limit:
        size = limit * size / metrics.stringWidth(s, font, size)
    length = metrics.stringWidth(s, font, size)
    if anchor == "r":
        x -= length
    if anchor == "c":
        x -= length / 2
    if x < 0 or x + length > w or y > h - 12:
        issues.append(("offsheet", c.getPageNumber(), s))
    c.setFont(font, size)
    c.setFillColor(HexColor(color))
    c.drawString(x, h - y, s)
    return length


def lines(s, measure, font, sz):
    result = []
    current = ""
    for word in label(s).split():
        test = (current + " " + word).strip()
        if current and metrics.stringWidth(test, font, sz) > measure:
            result.append(current)
            current = word
        else:
            current = test
    if current:
        result.append(current)
    if len(result) > 1 and len(result[-1]) < 8 and len(result[-2].split()) > 2:
        before, word = result[-2].rsplit(" ", 1)
        if metrics.stringWidth(word + " " + result[-1], font, sz) <= measure:
            result[-1] = word + " " + result[-1]
            result[-2] = before
    return result


def para(x, y, txt, measure, sz=12, dy=None, font="Body", color=ink, draw=True):
    for s in lines(txt, measure, font, sz):
        if draw:
            t(x, y + sz, s, sz, font, color)
        y += dy or 1.42 * sz
    return y


def goto(tag, x, y, a, b):
    c.linkAbsolute("", tag, (x, h - y - b, x + a, h - y), thickness=0)


def strip(name, title, page, top):
    box(0, 0, w, h, ivory)
    c.bookmarkPage(name)
    c.addOutlineEntry(
        title,
        name,
        level=0 if len(name) == 2 or name in ("index", "routes", "LW-front", "DY-front") else 1,
        closed=False,
    )
    box(42, 24, 13, 13, red)
    t(65, 35, "Y U N C H U A N     /     THE WINDS OF MURIM", 10, "Bold", ink)
    t(w - 42, 35, top.upper(), 10, "Bold", red, "r")
    ln(42, 49, w - 42, 49, soft, 0.8)
    ln(42, h - 49, w - 42, h - 49, soft, 0.8)
    if name in ("routes", "LW-front", "DY-front"):
        for ax, tag, txt in [
            (42, "index", "CONTENTS"),
            (132, "routes", "ROUTES"),
            (212, "LW-front", "THEATRE"),
            (298, "DY-front", "HEARING HALL"),
        ]:
            size = t(ax, h - 26, txt, 10, "Bold", red if name == tag else jade)
            goto(tag, ax - 4, h - 43, size + 8, 26)
    elif name != "index":
        t(42, h - 26, "CONTENTS", 10, "Bold", jade)
        goto("index", 38, h - 43, 70, 26)
        x = 128
        for a, b in [("", "PLAN"), ("b", "AREAS"), ("c", "WALK & ROOM")]:
            tx = t(x, h - 26, b, 10, "Bold", red if name == name[:2] + a else soft)
            goto(name[:2] + a, x - 4, h - 43, tx + 8, 26)
            x += tx + 24
        t(w - 200, h - 26, "ROUTE MAP", 10, "Bold", jade)
        goto("routes", w - 206, h - 43, 78, 26)
        if name[:2] in ("DY", "LW"):
            t(w - 307, h - 26, "ELEVATION", 10, "Bold", jade)
            goto(name[:2] + "-front", w - 312, h - 43, 75, 26)
    else:
        t(42, h - 26, "THE RIVER THAT CLIMBS", 10, "Bold", jade)
    t(w / 2, h - 26, "DESIGN STUDY     /     PROPOSED BLOCKOUT", 9.5, "Bold", soft, "c")
    t(w - 42, h - 26, f"{page:02d}    /    68", 11, "Bold", ink, "r")


def pic(f, x, y, a, b):
    im = Image.open(f).convert("RGB")
    stream = BytesIO()
    im.save(stream, format="JPEG", quality=93, subsampling=0, optimize=True)
    stream.seek(0)
    c.drawImage(ImageReader(stream), x, h - y - b, a, b)


def close():
    c.showPage()


def badge(key, x, y):
    if key[0] == "H":
        box(x - 10, y - 10, 20, 20, teal)
    else:
        dot(x, y, 10.5, red)
    t(x, y + 3.3, key, 9, "Bold", ivory, "c")


def cover():
    c.bookmarkPage("cover")
    c.addOutlineEntry("Yunchuan", "cover", 0)
    box(0, 0, w, h, dark)
    pic(source, 0, 0, h, h)
    for key, (_, _, _, bounds) in legend.items():
        goto(key, *(i * h / 2592 for i in bounds))
    x = h + 22
    right = w - x - 37
    t(x, 65, "THE  WINDS  OF  MURIM", 12, "Bold", gold)
    ln(x, 84, w - 37, 84, gold, 0.8)
    t(x, 170, "Field atlas", 51, "Display", ivory)
    t(x, 209, "A design study of Yunchuan", 17, "DisplayIt", gold)
    para(
        x,
        253,
        "A tea chest comes ashore under two bridges. Far upriver a petal climbs against falling water. Follow the people carrying goods, news and grievances between them.",
        right,
        15.5,
        23,
        "Body",
        ivory,
    )
    for i, (num, name) in enumerate(
        [("21", "destinations"), ("229", "local areas"), ("38", "two-way connections")]
    ):
        y = 450 + i * 68
        ln(x, y - 37, w - 37, y - 37, "#446662")
        t(x, y, num, 26, "Display", gold)
        t(x + 84, y - 3, name, 15, "Body", ivory)
    t(x, 665, "Open the contents", 19, "Display", ivory)
    ln(x, 675, x + 160, 675, gold, 0.8)
    goto("index", x, 637, 200, 50)
    para(x, 731, "Proposed geography and architecture", right, 11.5, 16, "Body", gold)
    t(x, 771, "Reference edition   /   25 December 2026", 11, "Body", ivory)
    close()


def toc():
    strip("index", "Contents", 2, "Field atlas    /    21 destinations")
    t(42, 102, "Follow the river", 38, "Display")
    t(
        42,
        132,
        "Select a destination. Every entry has a plan, an area register and a walk with a furnished room.",
        14,
        "Body",
        soft,
    )
    x = 42
    y = 167
    for j, (a, b) in enumerate([("PLACE", 42), ("TYPE", 268), ("FIELD STUDY", 365), ("PAGE", 724)]):
        t(b, y, a, 10, "Bold", red)
    for i, key in enumerate(ids):
        y = 193 + 28.1 * i
        name, kind = legend[key][:2]
        ln(x, y - 17, 755, y - 17, pale, 0.6)
        t(x, y, key, 10, "Bold", soft)
        t(x + 29, y, name, 13, "Display", ink, limit=192)
        t(268, y, kind, 11.8, "Body", soft)
        t(365, y, plates[key]["title"], 12.5, "Body", ink, limit=328)
        t(750, y, f"{MAP[key]:02d}", 12, "Bold", red, "r")
        goto(key, x, y - 17, 713, 26)
    box(788, 151, w - 830, 622, light)
    x = 811
    t(x, 190, "Reading the drawings", 24, "Display")
    y = 212
    parts = [
        (
            "Scale and orientation",
            "North is up. E and S run east and south in metres from each local origin. Heights are local walking surfaces. The continental painting gives relative positions. Its pins use a different scale.",
        ),
        (
            "Roads and water",
            "Round marks identify central areas. Squares lead into the surrounding country. A clear strip is a public way. The orange walk has a measured profile. Follow blue dashes by water and gold dashes by flight.",
        ),
        (
            "Between plans",
            "Each route gives its gap and clear width. The other end describes the reverse trip. Open water separates the eastern ports. Walk to Rime Peak before considering the high-realm passage.",
        ),
        (
            "What to prove",
            "Keep every standing building furnished and enterable. Test slopes, sightlines, collision and clearances in play. The atlas records design intent. It grants no production approval.",
        ),
    ]
    for name, txt in parts:
        t(x, y + 12, name, 13.5, "Bold", jade)
        y = para(x, y + 22, txt, 310, 12.5, 17.4) + 17
    if y > 655:
        issues.append(("toc", y))
    ln(x, 659, w - 65, 659)
    for j, (dest, caption) in enumerate(
        [
            ("routes", "The 38 routes"),
            ("LW-front", "Shadow theatre"),
            ("DY-front", "Hall of Common Hearing"),
        ]
    ):
        y = 689 + 30 * j
        t(x, y, caption, 13, "Bold", red)
        t(w - 65, y, str(66 + j), 13, "Bold", red, "r")
        goto(dest, x, y - 16, 308, 25)
    close()


def planPage(key):
    p = plates[key]
    q = plans[key]
    name, kind = legend[key][:2]
    strip(key, name, MAP[key], kind + "    /    " + p["region"])
    t(42, 100, name, 38, "Display", limit=650)
    t(w - 42, 97, "01     /     LOCAL PLAN", 11, "Bold", soft, "r")
    ratio = p["bounds"][2] / p["bounds"][3]
    a = min(736, 611 * ratio)
    b = a / ratio
    x = 42 + (736 - a) / 2
    y = 120 + (611 - b) / 2
    box(42, 120, 736, 611, light)
    pic(work / (key + ".png"), x, y, a, b)
    for l, m, n, o in [
        (x, y, x + a, y),
        (x, y, x, y + b),
        (x + a, y, x + a, y + b),
        (x, y + b, x + a, y + b),
    ]:
        ln(l, m, n, o, soft, 0.8)
    steps = [10, 20, 25, 50, 100, 150, 200]
    step = max(i for i in steps if i * a / p["bounds"][2] <= 105)
    mid = 42
    scale = step * a / p["bounds"][2]
    box(mid, 756, scale / 2, 4, ink)
    box(mid + scale / 2, 756, scale / 2, 4, "#cdc3a5")
    ln(mid, 756, mid + scale, 756, ink, 0.5)
    t(mid + scale + 8, 762, f"{step} m", 11, "Bold")
    for px, clr, text in (
        (220, "#a04a31", "Focal building"),
        (342, "#304e47", "Upper floors"),
        (451, "#727b68", "One floor"),
        (551, "#ffe290", "Entrance"),
    ):
        box(px, 752, 10, 10, clr)
        t(px + 17, 761, text, 11, "Body", ink)
    t(774, 762, "NORTH UP", 10.5, "Bold", soft, "r")
    x = 806
    measure = w - 42 - x
    t(x, 143, p["title"], 23, "Display", ink, limit=measure)
    y = para(x, 157, p["lead"], measure, 13, 18) + 17
    for i, clr in enumerate((red, teal)):
        subset = [(k, s) for k, s in p["sites"].items() if k[0] == "DH"[i]]
        t(x, y + 12, "INNER AREAS" if i == 0 else "SURROUNDINGS", 10.2, "Bold", clr)
        for px, l in [(x + 222, "E"), (x + 276, "S"), (x + 340, "LEVEL")]:
            t(px, y + 12, l, 9.6, "Bold", soft, "r")
        y += 22
        pitch = min(29, max(22, (682 - y - 25 * (1 - i)) / max(1, len(subset) if i else len(p["sites"]))))
        for k, s in subset:
            ln(x, y, x + measure, y, pale)
            t(x, y + pitch * 0.69, k, 10.6, "Bold", clr)
            t(x + 28, y + pitch * 0.69, s[3], 12, "Body", ink, limit=163)
            for px, text in [(x + 222, fmt(s[0])), (x + 276, fmt(s[1])), (x + 340, ht(s[2]))]:
                t(px, y + pitch * 0.69, text, 11.8, "Body", ink, "r")
            y += pitch
        y += 12
    if y > 709:
        issues.append((key, "plan key", y))
    t(x, 710, "Metres   /   datum at " + p["datum"], 11, "Body", soft, limit=measure)
    ln(x, 724, x + measure, 724)
    t(
        x,
        746,
        str(p["bounds"][2])
        + " × "
        + str(p["bounds"][3])
        + " m frame   ·   "
        + str(len(q["lots"]))
        + " footprints",
        13,
        "Bold",
        ink,
    )
    t(
        x,
        768,
        fmt(q["profile"][-1]["distance"])
        + " m walk   ·   "
        + str(len(links[key]))
        + (" route" if len(links[key]) == 1 else " routes")
        + " beyond the plan",
        12,
        "Body",
        soft,
    )
    goto(key + "b", x, 726, measure, 49)
    close()


def fitSize(test, high, low=10):
    size = high
    while size > low and test(size) > 777:
        size -= 0.25
    return size


def areaPage(key):
    p = plates[key]
    name = legend[key][0]
    strip(key + "b", "Areas and journeys", MAP[key] + 1, name + "   /   " + p["region"])
    t(42, 100, p["title"], 33, "Display")
    t(w - 42, 97, "02     /     AREAS & CONNECTIONS", 11, "Bold", soft, "r")
    # Keep the reading order of the map even when the number of areas differs between sides.
    inner = [(k, s) for k, s in p["sites"].items() if k.startswith("D")]
    outer = [(k, s) for k, s in p["sites"].items() if k.startswith("H")]
    part = [inner, outer]
    allsites = inner + outer
    if abs(len(inner) - len(outer)) > 1:
        cut = (len(allsites) + 1) // 2
        part = [allsites[:cut], allsites[cut:]]

    def notes(which, size, draw):
        dense = len(allsites) >= 15
        pitch = size * (1.28 if dense else 1.36)
        x = 42 + 367 * which
        y = 126
        panel = part[which]
        for k, s in panel:
            if draw:
                ln(x, y, x + 341, y)
                badge(k, x + 11, y + (13 if dense else 20))
                t(x + 31, y + (17 if dense else 25), s[3], 14 if dense else 15.5, "Display", ink, limit=304)
            y = para(x, y + (24 if dense else 33), s[4], 341, size, pitch, draw=draw) + (5 if dense else 12)
        return y - 11

    fs = fitSize(lambda size: max(notes(col, size, False) for col in [0, 1]), 13.5, 9.75)
    total = max(notes(col, fs, True) for col in [0, 1])
    if total > 784:
        issues.append((key, "area", total, fs))
    x = 789
    box(x, 123, w - x - 42, 653, light)
    x += 17
    tx = w - 60 - x
    t(x, 152, "Continue the journey", 20, "Display", ink)

    def departures(sz, draw):
        y = 171
        for route in sorted(links[key], key=lambda a: a["from"]):
            k = route["to"]
            dest = legend[k][0]
            targetS = route["from"] + "  /  " + dest + "   ·   " + route["arrival"]
            part = (
                route["title"]
                + "   ·   "
                + d["modes"][route["mode"]]
                + "   ·   "
                + fmt(route["length"])
                + " m   ·   "
                + fmt(route["width"])
                + " m clear"
            )
            if draw:
                ln(x, y, x + tx, y, line, 0.7)
                t(x, y + 17, targetS, sz + 1.1, "Bold", red, limit=tx - 52)
                t(x + tx, y + 17, "p. " + str(MAP[k]), sz, "Bold", red, "r")
                t(x, y + 34, part, sz - 1, "Bold", soft, limit=tx)
                goto(k, x, y, tx, 39)
            y = para(x, y + 39, route["out"], tx, sz, sz * 1.32, draw=draw) + 11
        return y

    fs = fitSize(lambda size: departures(size, False) + 17, 12.2, 9.5)
    by = departures(fs, True)
    if by > 766:
        issues.append((key, "out", by, fs))
    if by < 659:
        ln(x, 690, x + tx, 690)
        para(
            x,
            706,
            "Select a destination to open the next plan. Use the same route name there for the return. Distances cover the gap between drawings.",
            tx,
            11.4,
            15.7,
            "Body",
            soft,
        )
    close()


def profile(q, x, y, a, b):
    stations = q["profile"]
    mx = max(s["z"] for s in stations)
    mn = min(s["z"] for s in stations)
    box(x, y, a, b, light)
    px = x + 20
    y0 = y + b - 28
    c.setLineWidth(1)
    coords = []
    for s in stations:
        xx = px + (a - 40) * s["distance"] / stations[-1]["distance"]
        yy = y0 - 6 - (b - 65) * (s["z"] - mn) / max(mx - mn, 1)
        coords.append((xx, yy))
    linepath = c.beginPath()
    linepath.moveTo(px, h - y0)
    for xx, yy in coords:
        linepath.lineTo(xx, h - yy)
    linepath.lineTo(coords[-1][0], h - y0)
    linepath.close()
    c.setFillColor(HexColor("#b6c4a5"))
    c.drawPath(linepath, stroke=0, fill=1)
    ln(px, y0, x + a - 20, y0, soft, 0.65)
    for p1, p2 in zip(coords, coords[1:]):
        ln(*p1, *p2, red, 1.9)
    last = -800
    for i, (pt, s) in enumerate(zip(coords, stations)):
        xx, yy = pt
        dot(xx, yy, 3, red)
        if i not in [0, len(coords) - 1] and (xx - last < 83 or coords[-1][0] - xx < 82):
            continue
        last = xx
        tag = s["key"] or s["name"]
        al = "l" if i == 0 else "r" if i == len(coords) - 1 else "c"
        t(xx, yy - 10, (tag + "  " if tag else "") + ht(s["z"]) + " m", 10.5, "Bold", ink, al, 81)
        t(xx, y0 + 16, fmt(s["distance"]) + " m", 10, "Body", soft, al)


def roomDiagram(lot, fixtures, layout, x, y, a, b):
    length, depth, door = lot["w"], lot["d"], lot["side"]
    box(x, y, a, b, light)
    f = min((a * 0.57 - 35) / length, (b - 56) / depth)
    rw, rh = f * length, f * depth
    tx = x + 0.29 * a - 0.5 * rw
    ty = y + b / 2 - 0.5 * rh - 5
    box(tx - 1, ty - 1, rw + 2, rh + 2, ink)
    box(tx + 1, ty + 1, rw - 2, rh - 2, ivory)
    passage = layout["passage"]
    if door in "NS":
        box(tx + (rw - f * passage) / 2, ty + 1, f * passage, rh - 2, "#bfd1c3")
    else:
        box(tx + 1, ty + (rh - f * passage) / 2, rw - 2, f * passage, "#bfd1c3")
    for side, along, clear in layout["doors"]:
        begin = (along - clear / 2) * f
        if side in "NS":
            box(tx + begin, ty - 1 + (rh if side == "S" else 0), clear * f, 2, "#87ad9b")
        else:
            box(tx - 1 + (rw if side == "E" else 0), ty + begin, 2, clear * f, "#87ad9b")
    for i, (name, cx, cy, aa, bb) in enumerate(fixtures):
        box(tx + cx * f, ty + cy * f, aa * f, bb * f, "#b2845b")
        px = tx + (cx + aa / 2) * f
        py = ty + (cy + bb / 2) * f
        dot(px, py, 6.4, teal)
        t(px, py + 2.9, i + 1, 8.5, "Bold", ivory, "c")
    t(
        x + 0.29 * a,
        y + b - 11,
        fmt(length)
        + " × "
        + fmt(depth)
        + " m   ·   "
        + door
        + " entry   ·   "
        + fmt(passage)
        + " m clear strip",
        10.5,
        "Bold",
        soft,
        "c",
    )
    tx = x + a * 0.585
    ty = y + (b - 19 * len(fixtures)) / 2 + 13
    for i, (name, cx, cy, aa, bb) in enumerate(fixtures):
        t(tx, ty, i + 1, 10, "Bold", red)
        t(tx + 16, ty, name, 11.2, "Body", ink, limit=0.415 * a - 90)
        t(x + a - 12, ty, fmt(aa) + " × " + fmt(bb) + " m", 10.3, "Body", soft, "r")
        ty += 19


def fieldPage(key):
    p = plates[key]
    q = plans[key]
    name = legend[key][0]
    strip(key + "c", "Walk and room", MAP[key] + 2, name + "   /   " + p["region"])
    t(42, 100, "On foot in " + name, 33, "Display", limit=813)
    t(w - 42, 97, "03     /     WALK & ROOM", 11, "Bold", soft, "r")
    col = (w - 114) / 2
    x2 = 72 + col
    t(42, 136, fmt(q["profile"][-1]["distance"]) + " m along the walk", 19, "Display")
    t(x2, 136, p["room"][0], 19, "Display", limit=col)
    profile(q, 42, 149, col, 147)
    t(
        42,
        315,
        "Surface heights relative to " + p["datum"] + ". Vertical scale exaggerated.",
        10.8,
        "Body",
        soft,
        limit=col,
    )
    chosen = next(l for l in q["lots"] if l["name"] == p["room"][0])
    roomDiagram(chosen, p["room"][2], q["room"], x2, 149, col, 175)

    def copy(colnum, base, sz, draw):
        x = 42 if colnum == 0 else x2
        first = p["traverse"] if colnum == 0 else p["room"][1]
        head = "Section and construction" if colnum == 0 else "The working day"
        text = p["section"] if colnum == 0 else p["life"]
        y = para(x, base, first, col, sz, sz * 1.4, draw=draw) + 11
        if draw:
            t(x, y + 12, head, 12.7, "Bold", jade)
        y = para(x, y + 19, text, col, sz, sz * 1.39, draw=draw)
        return y

    fs = fitSize(lambda size: max(copy(i, 336, size, False) for i in (0, 1)) + 259, 12.6, 10.7)
    end = max(copy(i, 336, fs, True) for i in (0, 1))
    if end > 528:
        issues.append((key, "walk", end, fs))
    top = max(519, end + 9)
    box(42, top, width, 73, "#e7e9d7")
    t(57, top + 24, "POSSIBLE ENCOUNTER", 9.4, "Bold", jade)
    t(57, top + 49, p["job"][0], 16.5, "Display", ink, limit=245)
    fs = 12
    while len(lines(p["job"][1], width - 298, "Body", fs)) > 3:
        fs -= 0.2
    n = len(lines(p["job"][1], width - 298, "Body", fs))
    para(323, top + (73 - n * fs * 1.38) / 2 - 1, p["job"][1], width - 298, fs, fs * 1.38)
    sy = top + 100
    t(42, sy, "Views to test", 16.5, "Display")
    t(
        w - 42,
        sy,
        "Start at a 1.6 m eye height. Face the second station and repeat in reverse. Check 2 m and 6 m shoulder views.",
        10.8,
        "Body",
        soft,
        "r",
    )
    vy = sy + 12
    pitch = (784 - vy) / len(p["tests"])
    for n, (a, b, cond, what) in enumerate(p["tests"]):
        ln(42, vy, w - 42, vy, line)
        tag = "GR-01" if key == "GR" and n == 0 else f"{key}-A{n + 1}"
        t(42, vy + pitch / 2 + 4, tag, 11, "Bold", red)
        t(101, vy + pitch / 2 + 4, a + " to " + b, 11.2, "Bold", ink)
        t(182, vy + pitch / 2 + 4, cond, 11.3, "Body", soft, limit=182)
        fs = 11.25
        while len(lines(what, w - 424, "Body", fs)) * fs * 1.18 > pitch - 2:
            fs -= 0.2
        count = len(lines(what, w - 424, "Body", fs))
        para(381, vy + (pitch - count * fs * 1.18) / 2 - 0.8, what, w - 424, fs, fs * 1.18)
        vy += pitch
    close()


def routesPage():
    strip(
        "routes",
        "The 38 routes",
        66,
        "Regional journeys    /    20 continental destinations and one high realm",
    )
    t(42, 99, "Where the roads divide", 35, "Display")
    t(w - 42, 96, "04     /     CONTINENTAL ROUTES", 11, "Bold", soft, "r")
    a = 729
    b = a * 797 / 896
    pic(work / "routes.png", 42, 121, a, b)
    for key, (_, _, pin, (left, top, span, depth)) in legend.items():
        goto(
            key,
            42 + (left - 48) * a / 2496,
            121 + (top - 236) * b / 2220,
            span * a / 2496,
            depth * b / 2220,
        )
        goto(key, 42 + (pin[0] - 48) * a / 2496 - 8, 121 + (pin[1] - 236) * b / 2220 - 8, 16, 16)
    x = 795
    measure = w - x - 42
    t(x, 142, "Read the landscape", 22, "Display")
    para(
        x,
        157,
        "Select a place on the painting. In its area register, follow a numbered square to a matching approach on the next drawing.",
        measure,
        12.5,
        18,
    )
    for i, (mode, dash, col, txt) in enumerate(
        [
            ("road", [], "#9c3524", "roads"),
            ("foot", [3, 3], "#613f31", "footpaths"),
            ("boat", [6, 3], "#075456", "water routes"),
            ("flight", [1, 4], "#7a4c14", "high-realm crossing"),
        ]
    ):
        y = 234 + i * 24
        c.setDash(dash)
        ln(x, y, x + 43, y, col, 2.5)
        c.setDash()
        ct = sum(r[2] == mode for r in d["routes"])
        t(x + 58, y + 4, str(ct) + " " + txt, 12.5, "Bold", ink)
    entries = [
        (
            "SJ",
            "Two ways to the delta",
            "Cross from Shuangjin to Lantern Ward on the passenger boat. The all-land return goes by Bellwater, Goldrice and the stone bridge at Widow’s Span.",
        ),
        (
            "DY",
            "Grain into the capital",
            "Follow the dry road from Goldrice to Danyang’s eastern tax barns. Leave by the west gate for the remount road, or turn north toward the dam.",
        ),
        (
            "TP",
            "The way below the peaks",
            "At Thread Pass follow the flask carriers directly to Sunken Court. To arrive with the divers, descend to Mirror Pools and follow the disappearing brook.",
        ),
        (
            "RP",
            "The last climb",
            "Reach Rime Peak from Snowmelt Abbey and leave by the west ice steps. Only a high-realm cultivator can fly the last 480 m to the garden.",
        ),
    ]
    y = 335
    for tag, label_, description in entries:
        ln(x, y, x + measure, y)
        t(x, y + 23, label_, 16.5, "Display", red)
        goto(tag, x, y + 3, measure, 27)
        y = para(x, y + 33, description, measure, 12.15, 16.3) + 14
    if y > 757:
        issues.append(("journeys", y))
    para(
        x,
        738,
        "The lines show connections. Distances cover only the gaps between local plans. The painting has no fixed scale.",
        measure,
        10.8,
        14,
        "Body",
        soft,
    )
    close()


def elevationPage(key):
    lw = key == "LW"
    study = plates[key]
    title = study["room"][0]
    tag = key + "-front"
    strip(tag, title, 67 if lw else 68, legend[key][0] + "   /   Architecture")
    t(42, 99, "A stage facing the tide" if lw else "A hearing in the capital", 35, "Display")
    t(w - 42, 96, "05     /     MEASURED ELEVATION", 11, "Bold", soft, "r")
    img = work / (tag + ".png")
    with Image.open(img) as im:
        ratio = im.height / im.width
    pic(img, 42, 117, width, width * ratio)
    notes = (
        [
            (
                "Across the apron",
                "Leave 14 m between the theatre and the north edge of the audience. The landward path carries the returning players. The eastern aisle keeps a view of Shuangjin.",
            ),
            (
                "Backstage",
                "A 2 m strip crosses the 36 × 22 m floor. The paper screen rolls away for rain. Bring the longest rod through the west entrance with the shutter down and a pupil at the wardrobe.",
            ),
            (
                "Across the water",
                "Keep the middle 24 m of sky clear between the sail loft and hull shed. Sight through the opening twice, first at noon with the lamps out and again at dusk with the crew unloading.",
            ),
        ]
        if lw
        else [
            (
                "Across the apron",
                "Use the 19 m between the speaking court and the hall for two short stair runs, a rest and a side approach. Keep the formal route visible above the assembly.",
            ),
            (
                "Inside the hall",
                "Two parties share the 4 m entrance and separate at the screens. Clerks leave a 2 m strip between the benches. A record box reaches the east stair without crossing a witness.",
            ),
            (
                "Across the capital",
                "Turn from the speaking floor to the river light. During a hearing, let a courier pass south of the inner wall, through the lane behind the queue and out to the west gate.",
            ),
        ]
    )
    col = (width - 52) / 3
    for i, (cap, description) in enumerate(notes):
        x = 42 + i * (col + 26)
        ln(x, 634, x + col, 634)
        t(x, 664, cap, 18, "Display", jade)
        end = para(x, 674, description, col, 12.35, 16.8)
        if end > 779:
            issues.append((key, "elevation notes", end))
    goto(key, 42, 117, width, width * ratio)
    close()


if __name__ == "__main__":
    cover()
    toc()
    for key in ids:
        planPage(key)
        areaPage(key)
        fieldPage(key)
    routesPage()
    for key in ["LW", "DY"]:
        elevationPage(key)
    if issues:
        raise ValueError(issues)
    c.save()
    print("Saved", target, target.stat().st_size, "bytes.")
