"""Print the selected abyssal design study. Requires ReportLab, Pillow, Georgia and Segoe UI."""

import json
import os
from pathlib import Path

from reportlab import rl_config
from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A3, landscape
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader, simpleSplit
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas

ROOT = Path(__file__).resolve().parents[2]
SOUTH = ROOT / "docs/atlas/south"
TARGET = ROOT / "output/pdf/Yunchuan-The-Vermillion-Deep.pdf"
TITLE = "Yunchuan and The Vermillion Deep"
DIRECTION = "SELECTED DIRECTION      /      A · The Hollow Sun"
CREDIT = "THE WINDS OF MURIM   /   STUDY OF AN UNBUILT REGION   /   AI-GENERATED ART"
W, H = landscape(A3)
INK, PAPER, MOSS, RED, GOLD = map(HexColor, (
    "#122f2e", "#faf7ed", "#42625b", "#943d25", "#e3bb78"
))
SHEETS = ["World scroll", "Inner journey", "Mingdu", "Daily life", "Routes", "Five realms", "Realm map"]
# Circular details on the field sheet. Painting, centre and diameter in source pixels.
DETAILS = {
    "gate": ("journey", 774, 140, 266), "fans": ("city", 260, 678, 416),
    "vents": ("city", 758, 736, 351), "bones": ("journey", 133, 423, 138),
    "drift": ("city", 1363, 676, 287),
}
# Realm map coordinates. The final pair locates the caption on the scroll.
REALM_PINS = {
    "gate": (625, 164, 383, 52), "fans": (250, 380, 111, 301),
    "vents": (1076, 263, 1057, 69), "reef": (615, 520, 613, 363),
    "bones": (295, 718, 179, 874), "drift": (997, 720, 1011, 931),
    "mingdu": (617, 1050, 825, 1192),
}


class Supplement:
    """Coordinates are points from the upper left, except for native painting pins."""

    def __init__(self):
        self.data = json.loads((SOUTH / "region.json").read_text(encoding="utf-8"))
        self.society = json.loads((SOUTH / "civilization.json").read_text(encoding="utf-8"))
        self.stops = self.data["stops"]
        if [s["id"] for s in self.stops] != ["gate", "fans", "vents", "bones", "reef", "drift", "mingdu"]:
            raise ValueError("Check the order of the southern chart key")
        self.people = {p["home"]: p for p in self.society["peoples"]}
        if (self.society["places"].keys() != {s["id"] for s in self.stops}
                or self.people.keys() != DETAILS.keys()):
            raise ValueError("Check the districts and peoples of the five realms")
        self.world = ImageReader(str(ROOT / "docs/references/Yunchuan-Map.png"))
        self.south = ImageReader(str(SOUTH / "vermillion-deep.png"))
        self.realms = ImageReader(str(SOUTH / "sea-realms.png"))
        self.mingdu_art = ImageReader(str(SOUTH / "mingdu-city.png"))
        if (self.south.getSize() != (1536, 1024) or self.world.getSize() != (2592, 2592)
                or self.realms.getSize() != (1254, 1254)):
            raise ValueError("Verify pin coordinates and scroll proportions against the paintings")
        for name, file in (("Title", "georgia"), ("Text", "segoeui"), ("Bold", "segoeuib")):
            path = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts" / f"{file}.ttf"
            pdfmetrics.registerFont(TTFont(name, str(path)))
        os.environ.setdefault("SOURCE_DATE_EPOCH", "1798218000")
        rl_config.useA85 = 0
        TARGET.parent.mkdir(parents=True, exist_ok=True)
        self.c = Canvas(str(TARGET), pagesize=(W, H), invariant=True, pageCompression=1)
        self.c.setTitle(TITLE)
        self.c.setSubject("The Hollow Sun, selected design direction for the unbuilt Vermillion Deep")
        self.c.setAuthor("The Winds of Murim")
        self.c.setCreator("The Winds of Murim")
        self.c.showOutline()

    def sheet(self, number, height=H):
        self.h = height
        self.c.setPageSize((W, height))
        self.c.bookmarkPage(str(number))
        self.c.addOutlineEntry(SHEETS[number-1], str(number))
        self.c.setFillColor(INK if number == 1 else PAPER)
        self.c.rect(0, 0, W, height, fill=1, stroke=0)
        if number > 1:
            self.text(36, 33, TITLE.upper() + "      /      " + DIRECTION, 11, RED)
            self.line(36, H-40, W-36, H-40, MOSS)
            x = 36
            for i, name in enumerate(SHEETS, 1):
                label = f"0{i}  {name.upper()}"
                width = pdfmetrics.stringWidth(label, "Bold", 11)
                self.text(x, H-18, label, 11, RED if i == number else MOSS)
                self.link(i, x, H-34, width+5, 24)
                x += width+15
            self.text(W-36, H-18, CREDIT, 10.5, MOSS, align="end")

    def text(self, x, y, s, pt, color=INK, font="Bold", align="start"):
        length = pdfmetrics.stringWidth(s, font, pt)
        x -= {"start": 0, "mid": length/2, "end": length}[align]
        if x < 0 or x+length > W or y > self.h:
            raise ValueError(f"Outside sheet {self.c.getPageNumber()}: {s}")
        self.c.setFillColor(color)
        self.c.setFont(font, pt)
        self.c.drawString(x, self.h-y, s)

    def para(self, x, y, w, h, s, pt=15):
        while pt >= 11:
            lines = simpleSplit(s, "Text", pt, w)
            if len(lines)*pt*1.28 <= h:
                if len(lines) > 1 and len(lines[-1].split()) == 1:
                    first, sep, last = lines[-2].rpartition(" ")
                    tail = last + " " + lines[-1]
                    if sep and pdfmetrics.stringWidth(tail, "Text", pt) <= w:
                        lines[-2:] = first, tail
                for i, line in enumerate(lines):
                    self.text(x, y+pt*(1+i*1.28), line, pt, INK, "Text")
                return
            pt -= 0.25
        raise ValueError(f"Copy too long: {s}")

    def link(self, number, x, y, w, h):
        self.c.linkAbsolute("", str(number), (x, self.h-y-h, x+w, self.h-y), thickness=0)

    def line(self, x, y, u, v, color, width=0.7):
        self.c.setLineWidth(width)
        self.c.setStrokeColor(color)
        self.c.line(x, self.h-y, u, self.h-v)

    def art(self, img, x, y, w):
        iw, ih = img.getSize()
        h = w*ih/iw
        self.c.drawImage(img, x, self.h-y-h, w, h)

    def leader(self, x, y, u, v):
        self.line(x, y, u, v, PAPER, 3.6)
        self.line(x, y, u, v, INK, 1.55)
        self.c.setFillColor(RED)
        self.c.setStrokeColor(PAPER)
        self.c.setLineWidth(2)
        self.c.circle(x, self.h-y, 5, fill=1)

    def realm_label(self, home):
        if home in self.people:
            p = self.people[home]
            return p["realm"], "CAPITAL    /    " + p["capital"], p["name"], 6
        stop = next(s for s in self.stops if s["id"] == home)
        district = self.society["places"][home]["district"]
        if home == "mingdu":
            return stop["name"], "NEUTRAL CITY", district, 3
        return stop["name"], "SHARED TRADE", district, 4

    def captions(self, x, y, width):
        iw, ih = self.realms.getSize()
        scale = width/iw
        for home, (px, py, u, v) in REALM_PINS.items():
            neutral = home == "mingdu"
            title, detail, _, page = self.realm_label(home)
            a, b = x+px*scale, y+py*scale
            cx, cy = x+u*scale, y+v*scale
            w = max(pdfmetrics.stringWidth(title, "Title", 18),
                    pdfmetrics.stringWidth(detail, "Bold", 11.5)) + 28
            left = cx-w/2
            if left < x or left+w > x+width or cy-25 < y or cy+25 > y+ih*scale:
                raise ValueError(f"Callout escapes painting: {title}")
            self.leader(a, b, cx, cy)
            self.c.setFillColor(RED if neutral else INK)
            self.c.setStrokeColor(GOLD)
            self.c.setLineWidth(1.1)
            self.c.roundRect(left, self.h-cy-25, w, 50, 3, fill=1)
            self.text(cx, cy-2, title, 18, PAPER, "Title", "mid")
            self.text(cx, cy+15, detail, 11.5, PAPER if neutral else GOLD, align="mid")
            self.link(page, left, cy-25, w, 50)

    def scroll(self):
        x, y = 23, W+90
        width = W-2*x
        self.sheet(1, 885*mm)
        self.art(self.world, 0, 0, W)
        self.line(19, W, W-19, W, GOLD)
        self.text(23, W+24, DIRECTION, 11, GOLD)
        self.text(22, W+62, self.data["name"], 35, PAPER, "Title")
        self.text(470, W+24, "AT THE SURFACE", 11, GOLD)
        self.text(470, W+54, "Sail south from Lantern Ward", 20, PAPER, "Title")
        self.text(845, W+24, "BELOW THE LAST DAYLIGHT", 11, GOLD)
        self.text(845, W+54, "Five realms of sea demons", 20, PAPER, "Title")
        self.line(810, W+15, 810, W+63, GOLD, 1.1)
        for dx in [-5, 5]:
            self.line(810+dx, W+53, 810, W+63, GOLD, 1.25)
        self.link(7, 20, W+3, W-40, 72)
        self.c.setStrokeColor(GOLD)
        self.c.setLineWidth(1)
        self.c.rect(x-4, self.h-y-width-4, width+8, width+8)
        self.art(self.realms, x, y, width)
        self.captions(x, y, width)
        self.text(23, self.h-47, "TWO WORLDS     /     ILLUSTRATIVE MAPS     /     NO FIXED SCALE", 11.5, GOLD)
        self.text(23, self.h-24, CREDIT, 10.5, PAPER)
        for n, left in [(2, 525), (3, 720), (6, 850), (7, 1020)]:
            label = f"0{n}    {SHEETS[n-1]}"
            self.text(left, self.h-34, label, 17, PAPER, "Title")
            self.link(n, left, self.h-57, pdfmetrics.stringWidth(label, "Title", 17), 34)
        self.c.showPage()

    def chart(self):
        self.sheet(2)
        self.text(35, 80, "The inner journey", 38, INK, "Title")
        self.text(W-36, 33, "DEPTH INCREASES DOWNWARDS     /     NO FIXED SCALE     /     ROUTE NOTES ON SHEET 05",
                  11, MOSS, align="end")
        self.link(5, W-184, 16, 148, 24)
        self.para(477, 41, W-513, 53, self.data["summary"], 14.5)
        self.art(self.south, 36, 101, 834)
        # Use the reader's own illustrative paths. Keep the scroll free of route overlays.
        pins = {s["id"]: s["pin"] for s in self.stops}
        self.c.saveState()
        self.c.setLineCap(1)
        self.c.setLineJoin(1)
        for route in self.data["routes"]:
            points = [pins[route["from"]], *route["via"], pins[route["to"]]]
            path = self.c.beginPath()
            for i, (px, py) in enumerate(points):
                draw = path.lineTo if i else path.moveTo
                draw(36+834*px/1536, H-101-834*py/1536)
            self.c.setDash(0.15, 6.3)
            for color, width in [(INK, 4.2), (PAPER, 2.3)]:
                self.c.setStrokeColor(color)
                self.c.setLineWidth(width)
                self.c.drawPath(path)
        self.c.restoreState()
        for n, stop in enumerate(self.stops, 1):
            px, py = stop["pin"]
            x, y = 36+834*px/1536, 101+834*py/1536
            self.c.setFillColor(RED)
            self.c.setStrokeColor(PAPER)
            self.c.setLineWidth(1.6)
            self.c.circle(x, self.h-y, 11, fill=1)
            self.text(x, y+4.4, str(n), 12.5, PAPER, align="mid")
            top = 101+(n-1)*80
            self.line(896, top, W-36, top, MOSS)
            self.text(896, top+24, f"{n:02d}", 12, RED)
            self.text(925, top+24, stop["name"], 19, INK, "Title")
            self.para(896, top+28, W-932, 47, stop["check"], 13)
            self.link(3 if n == 7 else 4, 896, top, W-932, 78)
        self.line(36, 680, W-36, 680, MOSS)
        for i, (heading, body) in enumerate([
            ("The last human boat", "From Storm lip (H5), look for the white cloth. Board at Southern ways (D6). "
             "Sail due south from Lantern Ward for several nights. The ship stays at the surface."),
            ("Below the keel", "Only cultivators who can breathe water and endure the pressure can descend. "
             "Follow the giant fork-tailed demon ray into darkness. Keep the taller basalt fang on your left."),
            ("The way back", "Turn at the Gate of Soundings. Look for the pale stripe on the taller fang, now on your right. "
             "Follow the rising bubbles until you see a ring of blue between the fangs."),
        ]):
            x = 36+382*i
            self.text(x, 710, heading, 19, RED, "Title")
            self.para(x, 718, 353, 77, body, 14.5)
        self.c.showPage()

    def mingdu(self):
        self.sheet(3)
        mingdu = self.stops[-1]
        meeting = self.society["places"]["mingdu"]
        self.text(35, 80, mingdu["name"], 39, INK, "Title")
        self.text(W-36, 33, "THE FIVE REALMS     /     SHEET 06", 11, MOSS, align="end")
        self.link(6, W-247, 16, 211, 24)
        self.text(W-36, 77, "Neutral city of the five realms", 25, RED, "Title", "end")
        iw, ih = self.mingdu_art.getSize()
        width = min(888, 500*iw/ih)
        self.art(self.mingdu_art, 36, 99+(500-width*ih/iw)/2, width)
        right = width+62
        views = [
            (meeting["district"], meeting["scene"]),
            ("At the near rim", "A many-finned eel dragon takes one end of a string of nacre rings. "
             "A cuttlefish holds the other end in the curl of an arm."),
            ("Across the gap", "Two lantern medusae draw a line of amber beads between them. "
             "Above the tiers, a family of rays slips through the blue water."),
        ]
        for i, (heading, body) in enumerate(views):
            y = 99+168*i
            self.line(right, y, W-36, y, MOSS)
            self.text(right, y+29, heading, 19, INK, "Title")
            self.para(right, y+40, W-36-right, 118, body)
        self.line(36, 627, W-36, 627, MOSS)
        self.text(36, 665, "A heartbeat ahead", 22, RED, "Title")
        self.para(36, 681, 533, 105, self.data["law"] + " Watch the pale rim beneath the cuttlefish. "
                  "In shadow the last arm has already uncurled. The rings still hang between "
                  "the two traders.", 16)
        self.text(611, 665, "Where the realms meet", 22, RED, "Title")
        self.para(611, 681, W-647, 105,
                  "Each realm has its own capital. In the neutral waters of Mingdu the five delegations "
                  "settle questions of passage under the Accord of the Five Tides. Above the meeting "
                  "rings, the Hollow Sun opens its vast living shell around a black pearl.", 16)
        self.c.showPage()

    def daily(self):
        self.sheet(4)
        self.text(35, 80, "Daily life in the Deep", 36, INK, "Title")
        self.text(W-36, 77, "Seven stops on the inner journey", 16, MOSS, "Text", "end")
        columns = [
            (36, "name", "PLACE AND DISTRICT"), (183, "civic", "PUBLIC LIFE"),
            (365, "scene", "ABYSSAL DEMONS"), (555, "animal", "OTHER LIFE"),
            (699, "trace", "WHAT REMAINS"), (856, "motion", "MOTION AND SOUND"),
            (1013, "change", "WHAT CHANGES"),
        ]
        self.line(36, 98, W-36, 98, MOSS)
        for x, _, label in columns:
            self.text(x, 119, label, 11, RED)
        for n, stop in enumerate(self.stops):
            top = 131 + n*94
            self.line(36, top, W-36, top, MOSS, 0.45)
            self.text(36, top+18, f"{n+1:02d}", 11, RED)
            self.text(57, top+18, stop["role"], 10.5, MOSS)
            self.text(36, top+40, stop["name"], 15.5, INK, "Title")
            district = self.society["places"][stop["id"]]
            self.para(36, top+46, 135, 38, district["district"], 12.5)
            self.link(2, 36, top, 142, 92)
            for i, (x, field, _) in enumerate(columns[1:], 1):
                right = columns[i+1][0]-12 if i < len(columns)-1 else W-36
                body = district["scene"] if field == "civic" else stop[field]
                self.para(x, top+7, right-x, 80, body, 12)
        self.c.showPage()

    def routes(self):
        self.sheet(5)
        self.text(35, 80, "Currents to Mingdu", 36, INK, "Title")
        self.para(559, 28, W-595, 64,
                  "Descend to Mingdu through the whale’s ribs in the west or among the drifting bells "
                  "in the east. To cross between the two currents, swim beneath the Hanging Reef.", 15.5)
        self.line(36, 102, W-36, 102, MOSS)
        for x, label in [(36, "ROUTE"), (245, "FROM  /  TO"), (456, "OUTWARD"), (820, "RETURN")]:
            self.text(x, 124, label, 11, RED)
        key = {s["id"]: (n, s["name"]) for n, s in enumerate(self.stops, 1)}
        for i, r in enumerate(self.data["routes"]):
            top = 135 + i*82
            self.line(36, top, W-36, top, MOSS, 0.45)
            self.text(36, top+29, r["name"], 18, INK, "Title")
            self.text(36, top+52, r["mode"].upper(), 11, MOSS)
            for j, end in enumerate(("from", "to")):
                num, name = key[r[end]]
                y = top+26+24*j
                self.text(245, y, f"{num:02d}", 11, RED)
                self.text(271, y, name, 13.5, MOSS, "Bold")
                self.link(3 if num == 7 else 2, 245, y-16, 185, 22)
            self.para(456, top+9, 338, 66, r["out"], 14.5)
            self.para(820, top+9, W-856, 66, r["back"], 14.5)
        self.c.showPage()

    def detail(self, home, x, y, radius=35):
        """Mask the original plate in PDF coordinates, keeping the source pixels intact."""
        source, px, py, diameter = DETAILS[home]
        plate = {"journey": self.south, "city": self.mingdu_art}[source]
        scale = radius*2/diameter
        self.c.saveState()
        circle = self.c.beginPath()
        circle.circle(x, H-y, radius)
        self.c.clipPath(circle, stroke=0)
        self.art(plate, x-px*scale, y-py*scale, plate.getSize()[0]*scale)
        self.c.restoreState()
        self.c.setStrokeColor(GOLD)
        self.c.setLineWidth(1.1)
        self.c.circle(x, H-y, radius, stroke=1, fill=0)

    def peoples(self):
        self.sheet(6)
        self.text(35, 80, "Five sovereign realms", 36, INK, "Title")
        self.text(W-36, 33, "REALM MAP     /     SHEET 07", 11, MOSS, align="end")
        self.link(7, W-190, 16, 154, 24)
        self.para(569, 42, W-605, 48,
                  "Each realm has a capital of its own. The numbers mark where travellers "
                  "meet its people on the inner journey to neutral Mingdu.", 15)
        self.line(36, 101, W-36, 101, MOSS)
        for x, title in [(36, "REALM AND CAPITAL"), (365, "PEOPLE AND HABITAT"),
                         (604, "WORK AND GOVERNMENT"), (897, "HOW THEY SPEAK")]:
            self.text(x, 124, title, 11, RED)
        homes = {s["id"]: f"{i:02d}    {s['name']}" for i, s in enumerate(self.stops, 1)}
        for i, (home, p) in enumerate(self.people.items()):
            top = 136+i*88
            self.line(36, top, W-36, top, MOSS, 0.5)
            self.detail(home, 73, top+44)
            self.text(126, top+34, p["realm"], 19, INK, "Title")
            self.text(126, top+59, "Capital     " + p["capital"], 14, MOSS, "Text")
            self.text(365, top+34, p["name"], 18, INK, "Title")
            self.text(365, top+59, homes[home], 13, MOSS)
            self.link(7, 36, top, 311, 88)
            self.link(4, 365, top, 225, 88)
            self.para(604, top+11, 270, 68, p["work"], 14.5)
            self.para(897, top+11, W-933, 68, p["voice"], 14.5)
        self.line(36, 576, W-36, 576, MOSS)
        for i, (field, name) in enumerate([("law", "The shared rule"), ("dispute", "The dispute"),
                                            ("verdict", "The verdict")]):
            x = 36+i*382
            self.text(x, 623, name, 23, RED, "Title")
            self.para(x, 637, 353, 147, self.society[field], 16)
        self.c.showPage()

    def realm_map(self):
        self.sheet(7)
        self.text(35, 80, self.data["name"], 37, INK, "Title")
        self.text(W-36, 33, "SOVEREIGN REALMS     /     SHEET 06", 11, MOSS, align="end")
        self.link(6, W-258, 16, 222, 24)
        self.para(551, 41, W-587, 49,
                  "The five realms share the neutral waters of Mingdu. For the inner journey "
                  "from the Gate of Soundings to the Hollow Sun, turn to sheet 02.", 15)
        self.link(2, 551, 41, W-587, 49)
        width, y = 690, 100
        x = (W-width)/2
        self.art(self.realms, x, y, width)
        scale = width/self.realms.getSize()[0]
        for home, row in [("gate", 157), ("fans", 303), ("bones", 497), ("mingdu", 713),
                          ("vents", 237), ("reef", 387), ("drift", 544)]:
            left = home in ("gate", "fans", "bones", "mingdu")
            edge = 224 if left else W-224
            tx = 36 if left else W-214
            px, py = REALM_PINS[home][:2]
            title, detail, subject, page = self.realm_label(home)
            self.leader(x+px*scale, y+py*scale, edge, row)
            self.text(tx, row-21, detail, 11, RED)
            self.text(tx, row+6, title, 16.5, INK, "Title")
            self.text(tx, row+30, subject, 13.5, MOSS, "Text")
            self.link(page, tx, row-38, 184, 78)
        self.c.showPage()


if __name__ == "__main__":
    book = Supplement()
    book.scroll()
    book.chart()
    book.mingdu()
    book.daily()
    book.routes()
    book.peoples()
    book.realm_map()
    book.c.save()
    print(f"Wrote {TARGET.relative_to(ROOT)}")
