"""Print the micro-life field guide with Node, Pillow, ReportLab, Georgia and Segoe UI."""

import json
import os
import re
import subprocess
from io import BytesIO
from pathlib import Path

from PIL import Image
from reportlab import rl_config
from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A3, landscape
from reportlab.lib.utils import ImageReader, simpleSplit
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas

ROOT = Path(__file__).resolve().parents[2]
ATLAS = ROOT / "docs/atlas"
TARGET = ROOT / "output/pdf/Yunchuan-Micro-Life.pdf"
W, H = landscape(A3)
L, R = 42, W - 42
SPAN = R - L
PAPER, INK, GREEN, MUTED, RED, RULE = (
    "#faf7ed", "#183633", "#225e54", "#52645a", "#943d25", "#c7c3ae"
)
STOPS = [("work", "People"), ("fauna", "Wildlife"), ("trace", "What remains"),
         ("motion", "Motion and sound"), ("change", "What changes")]
JOURNEY = [("out", "Outward"), ("middle", "In between"), ("back", "Return")] + STOPS[1:]
TIMES = ["dawn", "day", "dusk", "night", "weather", "season"]


def fonts():
    folder = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
    for name, file in [("Text", "segoeui"), ("Bold", "segoeuib"), ("Title", "georgia")]:
        pdfmetrics.registerFont(TTFont(name, str(folder / (file + ".ttf"))))


def clean(value):
    return re.sub(r"[\u2011-\u2015]", "-", str(value))


class Guide:
    """Prepaginate the atlas in canonical order so physical page numbers match PDF links."""

    def __init__(self, data):
        self.places = {d["id"]: d for d in data["destinations"]}
        self.segments = data["segments"]
        self.stops = {}
        self.links = {}
        self.pages = []
        self.page = {}

        def add(key, title, draw, *args, level=0):
            self.pages.append((key, title, draw, args, level))
            self.page[key] = len(self.pages)

        add("places", "Destinations", self.contents)
        for place in self.places.values():
            code, name = place["id"], place["name"]
            add(code, name, self.overview, place)
            for prefix, group in [("D", "Centre"), ("H", "Surroundings")]:
                stops = [s for s in place["stops"] if s["ref"].startswith(code + "." + prefix)]
                # Keep six together. Balance longer runs across sheets to avoid an orphan stop.
                count = (len(stops) + 5) // 6
                start = 0
                for i in range(count):
                    end = ((i + 1) * len(stops) + count - 1) // count
                    batch = stops[start:end]
                    start = end
                    section = group + (f"   {i+1} / {count}" if count > 1 else "")
                    key = batch[0]["ref"]
                    add(key, section, self.local, place, section, batch, level=1)
                    for stop in batch:
                        self.stops[stop["ref"]] = (name, stop["title"])
                        self.page[stop["ref"]] = self.page[key]
                        self.links[stop["ref"]] = []
        add("routes", "Routes", self.routes)
        for i in range(0, len(self.segments), 2):
            pair = self.segments[i:i + 2]
            add(pair[0]["id"], "  /  ".join(r["title"] for r in pair), self.crossings, pair, i, level=1)
            for road in pair:
                self.page[road["id"]] = len(self.pages)
                for end in (road["a"], road["b"]):
                    self.links[end].append(road)

    def rect(self, x, y, w, h, colour):
        self.pdf.setFillColor(HexColor(colour))
        self.pdf.rect(x, H - y - h, w, h, fill=1, stroke=0)

    def text(self, x, y, words, size=11, face="Bold", colour=INK, width=None, right=False):
        words = clean(words)
        length = pdfmetrics.stringWidth(words, face, size)
        if width and length > width:
            size *= width / length
            length = width
        if right:
            x -= length
        if size < 9.5 or x < L - 0.1 or x + length > R + 0.1 or y > H - 14:
            raise ValueError(f"Out of bounds on page {self.pdf.getPageNumber()}: {words}")
        self.pdf.setFillColor(HexColor(colour))
        self.pdf.setFont(face, size)
        self.pdf.drawString(x, H - y, words)

    def paragraph(self, x, y, width, height, value, size=14, face="Text", colour=INK):
        words = clean(value)
        while size >= 11.5:
            leading = size * 1.31
            lines = simpleSplit(words, face, size, width)
            if leading * len(lines) <= height:
                if len(lines) > 1 and len(lines[-1].split()) == 1:
                    first, sep, last = lines[-2].rpartition(" ")
                    tail = last + " " + lines[-1]
                    if sep and pdfmetrics.stringWidth(tail, face, size) <= width:
                        lines[-2:] = first, tail
                for i, line in enumerate(lines):
                    self.text(x, y + size + i * leading, line, size, face, colour, width)
                return
            size -= 0.25
        raise ValueError(f"Too much copy on page {self.pdf.getPageNumber()}: {words}")

    def link(self, key, x, y, width, height):
        target = self.pages[self.page[key] - 1][0]
        self.pdf.linkAbsolute("", target, (x, H-y-height, x+width, H-y), thickness=0)

    def nav(self, key, label, x, y, width):
        self.text(x, y, label, 11, "Bold", GREEN, width)
        self.link(key, x, y - 16, width, 23)

    def mast(self, label):
        self.rect(L, 28, 12, 12, RED)
        self.text(L+23, 39, "Y U N C H U A N      /      " + label.upper(), 11)

    def footer(self, number):
        self.rect(L, H-45, SPAN, 0.8, MUTED)
        self.nav("places", "DESTINATIONS", L, H-20, 105)
        self.nav("routes", "ROUTES", L+130, H-20, 70)
        self.text(W/2-118, H-20, "THE WINDS OF MURIM      /      MICRO-LIFE", 10.5, "Bold", MUTED)
        if number > 1:
            self.nav(self.pages[number-2][0], "PREVIOUS", R-245, H-20, 75)
        if number < len(self.pages):
            self.nav(self.pages[number][0], "NEXT", R-149, H-20, 53)
        self.text(R, H-20, f"{number:02d}    /    {len(self.pages):02d}", right=True)

    def contents(self):
        self.mast("The Winds of Murim")
        self.text(L, 102, "Micro-life", 52, "Title")
        self.text(494, 39, f"{len(self.places)} DESTINATIONS     /     {len(self.stops)} STOPS     /     "
                  f"{len(self.segments)} CONNECTING ROUTES", 11, "Bold", RED)
        self.paragraph(494, 52, R-494, 67,
                       "Open a place or a page number. Look for a job in progress, a creature at home, "
                       "a mark left behind and a source of motion. On the return, check what has changed.", 16)
        self.rect(L, 123, SPAN, 1, GREEN)
        for x, label in [(L, "PAGE"), (100, "ID"), (151, "DESTINATION"), (427, "REGION"),
                         (640, "VISUAL DIRECTION"), (928, "CENTRE"), (1022, "SURROUNDINGS")]:
            self.text(x, 146, label, 10.5, "Bold", MUTED)
        step = 586 / len(self.places)
        last = None
        for i, (code, place) in enumerate(self.places.items()):
            top = 157 + i * step
            self.rect(L, top, SPAN, 0.55, GREEN if place["kind"] != last else RULE)
            last = place["kind"]
            self.text(L, top+19, f"{self.page[code]:02d}", 12, "Bold", RED)
            self.text(100, top+19, code, 11, "Bold", MUTED)
            self.text(151, top+19, place["name"], 16, "Title", INK, 265)
            self.text(427, top+19, place["region"], 13, "Text", MUTED, 195)
            self.text(640, top+19, place["direction"], 14, "Text", INK, 275)
            self.link(code, L, top, 873, step)
            for prefix, x in (("D", 928), ("H", 1022)):
                key = f"{code}.{prefix}1"
                self.text(x, top+19, f"p. {self.page[key]:02d}", 12, "Bold", GREEN)
                self.link(key, x-8, top, 80, step)
        self.rect(L, 745, SPAN, 0.8, GREEN)
        self.nav("routes", f"ROUTE INDEX     /     p. {self.page['routes']:02d}", L, 772, 155)
        self.text(235, 772, "Design studies for the environment teams. Take positions, heights and clearances from the field atlas.",
                  13, "Text", MUTED)

    def picture(self, place, x, y, w, h):
        code, choice = place["id"], place["choice"]
        if code == "SJ":
            asset = ATLAS / "cities/shuangjin/images/shuangjin-arrival.png"
            row, total = 0, 1
        else:
            asset = ATLAS / f"area-studies/plates/{code.lower()}.png"
            row, total = "ABC".index(choice), 3
        # Keep the plate at full resolution. Clip to the selected frame in PDF coordinates.
        stream = BytesIO()
        with Image.open(asset) as source:
            iw, ih = source.size
            source.convert("RGB").save(stream, "JPEG", quality=93, subsampling=0, optimize=True)
        stream.seek(0)
        scale = max(w / iw, h * total / ih)
        self.pdf.saveState()
        clip = self.pdf.beginPath()
        clip.rect(x, H-y-h, w, h)
        self.pdf.clipPath(clip, stroke=0)
        top = y + h/2 - (row + 0.5) * ih * scale / total
        self.pdf.drawImage(ImageReader(stream), x+(w-iw*scale)/2, H-top-ih*scale, iw*scale, ih*scale)
        self.pdf.restoreState()

    def overview(self, d):
        code = d["id"]
        self.mast(f"{code}      /      {d['kind']}      /      {d['region']}")
        for prefix, name, x, width in (("D", "CENTRE", 830, 120), ("H", "SURROUNDINGS", 975, 158)):
            key = f"{code}.{prefix}1"
            self.nav(key, f"{name}    /    p. {self.page[key]:02d}", x, 39, width)
        self.text(L, 88, d["name"], 38, "Title", INK, 525)
        self.text(601, 86, "VISUAL DIRECTION", 10.5, "Bold", MUTED)
        self.text(734, 88, d["direction"], 23, "Title", GREEN, R-734)
        self.picture(d, L, 109, 525, 251)
        self.text(L, 379, "AI-GENERATED CONCEPT STUDY", 10, "Bold", MUTED)
        self.paragraph(L, 393, 525, 86, d["signature"], 18, "Title")
        for i, key in enumerate(TIMES):
            top = 109 + 62 * i
            self.rect(601, top, R-601, 0.7, GREEN if i in (0, 4) else RULE)
            self.text(601, top+21, key.upper(), 11, "Bold", RED)
            self.paragraph(692, top+6, R-692, 51, d["rhythm"][key], 14.5)
        self.rect(L, 491, SPAN, 1, GREEN)
        for i, (key, title) in enumerate([("exchange", "Work and obligation"), ("habitat", "Animal life"),
                                           ("rest", "Room for quiet"), ("test", "Recognition check")]):
            width = (SPAN + 24) / 4
            x = L + i * width
            self.text(x, 522, title, 19, "Title", RED if key == "test" else INK)
            self.paragraph(x, 533, width-24, 134, d[key], 14)
        self.rect(L, 680, SPAN, 0.8, GREEN)
        self.text(L, 700, "CONNECTING ROUTES", 11, "Bold", MUTED)
        journeys = [(s["ref"], r) for s in d["stops"] for r in self.links[s["ref"]]]
        for i, (ref, r) in enumerate(journeys):
            other = r["b"] if ref == r["a"] else r["a"]
            x, y = L + i % 3 * 375, 727 + i // 3 * 37
            self.text(x, y, f"{ref}   /   {r['title']}", 13.5, "Bold", GREEN, 300)
            self.text(x+349, y, f"p. {self.page[r['id']]:02d}", 11, "Bold", RED, right=True)
            self.text(x, y+15, self.stops[other][0] + "   ·   " + self.stops[other][1], 12, "Text", MUTED, 346)
            self.link(r["id"], x, y-16, 350, 34)

    def local(self, d, section, stops):
        self.mast(f"{d['id']}      /      {d['region']}")
        self.nav(d["id"], f"DAILY RHYTHM     /     p. {self.page[d['id']]:02d}", R-151, 39, 151)
        self.text(L, 86, d["name"], 35, "Title", INK, 613)
        self.text(R, 84, section, 26, "Title", GREEN, right=True)
        self.rect(L, 108, SPAN, 1, GREEN)
        self.text(L, 131, "STOP", 11, "Bold", RED)
        start, gap = 203, 19
        stride = (R - start + gap) / 5
        for i, (_, label) in enumerate(STOPS):
            self.text(start + i*stride, 131, label.upper(), 11, "Bold", MUTED)
        height = 643 / len(stops)
        for n, stop in enumerate(stops):
            top = 142 + n * height
            ref = stop["ref"]
            self.rect(L, top, SPAN, 0.6, RULE)
            self.text(L, top+24, ref, 12, "Bold", RED)
            self.paragraph(L, top+32, 145, 47, stop["title"], 17.5, "Title")
            for j, route in enumerate(self.links[ref]):
                key = route["id"]
                self.nav(key, f"{route['title']}   /   {self.page[key]:02d}", L, top+93+23*j, 149)
            for i, (field, _) in enumerate(STOPS):
                self.paragraph(start+i*stride, top+11, stride-gap, height-22, stop[field],
                               13 if len(stops) == 6 else 14)

    def routes(self):
        self.mast("Routes")
        self.text(L, 95, "Between places", 43, "Title")
        self.paragraph(529, 30, R-529, 76,
                       "Follow each route out and back. Open either endpoint on its route sheet to find "
                       "the corresponding local stop. Both teams share the intervening stretch.", 16)
        half = (len(self.segments)+1)//2
        stride = (SPAN+42)/2
        for col in (0, 1):
            x = L+col*stride
            self.rect(x, 119, stride-42, 1, GREEN)
            for dx, label in [(0, "PAGE"), (54, "ROUTE"), (244, "FROM"), (389, "TO")]:
                self.text(x+dx, 142, label, 11, "Bold", MUTED)
        step = 625 / half
        for i, r in enumerate(self.segments):
            x = L + i//half*stride
            top = 154 + i%half*step
            key = r["id"]
            self.rect(x, top, stride-42, 0.55, RULE)
            self.text(x, top+21, f"{self.page[key]:02d}", 12, "Bold", RED)
            self.text(x+54, top+21, r["title"], 15, "Title", GREEN, 180)
            for dx, field in ((244, "a"), (389, "b")):
                self.text(x+dx, top+21, self.stops[r[field]][0], 13, "Text", INK, 140)
            self.link(key, x, top, stride-42, step)

    def crossings(self, pair, offset):
        self.mast("Between places")
        self.nav("routes", f"ROUTE INDEX     /     p. {self.page['routes']:02d}", R-149, 39, 149)
        self.rect(W/2, 62, 0.65, 710, RULE)
        for col, r in enumerate(pair):
            x = L + col*(SPAN+50)/2
            width = (SPAN-50)/2
            self.text(x, 80, f"{offset+col+1:02d}     /     {r['travel'].upper()}", 12, "Bold", RED)
            self.text(x+width, 80, f"{r['metres']:,} m   /   {r['width']} m clear", 12, "Bold", MUTED, right=True)
            self.text(x, 123, r["title"], 32, "Title", INK, width)
            for j, end in enumerate((r["a"], r["b"])):
                y = 162+31*j
                self.text(x, y, end, 12, "Bold", RED)
                self.text(x+63, y, "   ·   ".join(self.stops[end]), 15, "Bold", GREEN, width-123)
                self.text(x+width, y, f"p. {self.page[end]:02d}", 12, "Bold", GREEN, right=True)
                self.link(end, x, y-19, width, 28)
            for j, (key, label) in enumerate(JOURNEY):
                top = 213 + 81*j
                self.rect(x, top, width, 0.7, GREEN if j in (0, 3) else RULE)
                self.text(x, top+25, label.upper(), 11, "Bold", RED if j < 3 else MUTED, 122)
                self.paragraph(x+130, top+9, width-130, 65, r[key], 14.5)

    def write(self):
        os.environ.setdefault("SOURCE_DATE_EPOCH", "1798218000")
        rl_config.useA85 = 0
        TARGET.parent.mkdir(exist_ok=True, parents=True)
        self.pdf = Canvas(str(TARGET), pagesize=(W, H), pageCompression=1, invariant=True)
        self.pdf.setAuthor("The Winds of Murim")
        self.pdf.setCreator("The Winds of Murim")
        self.pdf.setTitle("Yunchuan | Micro-life")
        self.pdf.setSubject("Work, animal life, traces and movement across Yunchuan")
        self.pdf.showOutline()
        for number, (key, title, draw, args, level) in enumerate(self.pages, 1):
            self.pdf.bookmarkPage(key)
            self.pdf.addOutlineEntry(title, key, level=level, closed=not level)
            self.rect(0, 0, W, H, PAPER)
            draw(*args)
            self.footer(number)
            self.pdf.showPage()
        self.pdf.save()
        print(f"Wrote {len(self.pages)} pages to {TARGET.relative_to(ROOT)}")


if __name__ == "__main__":
    records = subprocess.check_output(["node", str(Path(__file__).with_name("micro_life.cjs"))])
    fonts()
    Guide(json.loads(records)).write()
