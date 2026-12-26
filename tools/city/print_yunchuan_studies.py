"""Build the A3 visual selection book. Requires Node, Pillow, ReportLab, Georgia and Segoe UI."""

from io import BytesIO
import json
import os
import re
import subprocess
from pathlib import Path

from PIL import Image
from reportlab import rl_config
from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A3, landscape
from reportlab.lib.utils import ImageReader, simpleSplit
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

ROOT = Path(__file__).resolve().parents[2]
ATLAS = ROOT / "docs/atlas"
PLATES = ATLAS / "area-studies/plates"
OUTPUT = ROOT / "output/pdf/Yunchuan-Visual-Studies.pdf"
WIDTH, HEIGHT = landscape(A3)
LEFT, RIGHT = 38, WIDTH - 38
PAPER, INK, GREEN, MUTED, RED, RULE = "#faf7ed", "#183633", "#225e54", "#52645a", "#943d25", "#c7c3ae"
LETTERS = "ABC"

# Read the browser's records in order. No server or saved browser export is needed.
READ_DATA = r"""
const fs = require("node:fs"), vm = require("node:vm");
const read = file => fs.readFileSync(file, "utf8");
const ctx = vm.createContext({});
for (const [, file] of read("index.html").matchAll(/<script src="([^"]+)"/g)) {
    if (!["atlas.js", "draw.js"].includes(file)) vm.runInContext(read(file), ctx, {filename:file});
}
vm.runInContext(read("area-studies/themes.js"), ctx);
process.stdout.write(vm.runInContext("JSON.stringify({legend, places, themes})", ctx));
"""


def data():
    records = json.loads(subprocess.check_output(["node", "-e", READ_DATA], cwd=ATLAS))
    legend, places, themes = (records[key] for key in ("legend", "places", "themes"))
    # Shuangjin retains the existing city art direction and has no ballot.
    if legend.keys() - {"SJ"} != themes.keys() or legend.keys() != places.keys():
        raise ValueError("Expected a study for every atlas destination except Shuangjin")
    ordered = {}
    for key, (name, kind, *_) in legend.items():
        if key == "SJ":
            continue
        group, place = themes[key], places[key]
        if group["pick"] not in tuple(LETTERS) or len(group["opts"]) != 3:
            raise ValueError(f"{key} needs three studies and an A, B or C recommendation")
        image = PLATES / f"{key.lower()}.png"
        if not image.is_file():
            raise FileNotFoundError(image)
        for option in group["opts"]:
            if not re.fullmatch(r"(?:[0-9a-fA-F]{6} ){3}[0-9a-fA-F]{6}", option["colors"]):
                raise ValueError(f"Invalid swatches for {key}")
            option["station"] = place["sites"][option["site"]][3]
        ordered[key] = dict(group, name=name, kind=kind, region=place["region"], image=image)
    return ordered


def fonts():
    folder = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
    for label, stem in (("Text", "segoeui"), ("Bold", "segoeuib"), ("Title", "georgia")):
        pdfmetrics.registerFont(TTFont(label, str(folder / f"{stem}.ttf")))


class Book:
    """All positions in points, measured from the top left of a landscape sheet."""

    def __init__(self, target, studies):
        self.studies = studies
        self.keys = list(studies)
        self.pdf = canvas.Canvas(str(target), pagesize=(WIDTH, HEIGHT), pageCompression=1, invariant=True)
        self.pdf.setAuthor("The Winds of Murim")
        self.pdf.setCreator("The Winds of Murim")
        self.pdf.setTitle("Yunchuan | Visual studies")
        self.pdf.setSubject("Environment concepts and art direction for Yunchuan")
        self.pdf.showOutline()

    def rect(self, x, top, width, height, color):
        self.pdf.setFillColor(HexColor(color))
        self.pdf.rect(x, HEIGHT - top - height, width, height, fill=1, stroke=0)

    def text(self, x, y, words, size=11, font="Bold", color=INK, limit=None, right=False):
        words = re.sub(r"[\u2011-\u2015]", "-", words)
        length = pdfmetrics.stringWidth(words, font, size)
        if limit and length > limit:
            size *= limit / length
            length = limit
        if size < 9 or x + (0 if right else length) > WIDTH:
            raise ValueError(f"Text too wide on page {self.pdf.getPageNumber()}: {words}")
        self.pdf.setFont(font, size)
        self.pdf.setFillColor(HexColor(color))
        self.pdf.drawString(x - length if right else x, HEIGHT - y, words)

    def paragraph(self, x, y, words, width, size, bottom, color=INK):
        # Fit only within the assigned frame. Overflow must never invade the next option.
        while size >= 11.5:
            lines = simpleSplit(words, "Text", size, width)
            leading = size * 1.34
            if y + size + leading * (len(lines) - 1) <= bottom:
                # Avoid one-word tails, especially at the foot of a triptych panel.
                if len(lines) > 1 and len(lines[-1].split()) < 3:
                    first, sep, last = lines[-2].rpartition(" ")
                    tail = last + " " + lines[-1]
                    if sep and pdfmetrics.stringWidth(tail, "Text", size) <= width:
                        lines[-2:] = first, tail
                for index, line in enumerate(lines):
                    self.text(x, y + size + index * leading, line, size, "Text", color, width)
                return
            size -= 0.25
        raise ValueError(f"Paragraph too long on page {self.pdf.getPageNumber()}: {words}")

    def link(self, key, x, y, width, height):
        self.pdf.linkAbsolute("", key, (x, HEIGHT - y - height, x + width, HEIGHT - y), thickness=0)

    def start(self, key, title):
        self.pdf.bookmarkPage(key)
        self.pdf.addOutlineEntry(title, key)
        self.rect(0, 0, WIDTH, HEIGHT, PAPER)
        self.rect(LEFT, HEIGHT - 44, RIGHT - LEFT, 0.8, MUTED)
        self.text(
            RIGHT,
            HEIGHT - 19,
            f"{self.pdf.getPageNumber():02d}    /    {len(self.keys) + 1:02d}",
            right=True,
        )
        credit = "THE WINDS OF MURIM      /      AI-GENERATED CONCEPT ART      /      DESIGN REVIEW"
        self.text(
            (WIDTH - pdfmetrics.stringWidth(credit, "Bold", 10)) / 2, HEIGHT - 19, credit, 10, "Bold", MUTED
        )
        if key != "index":
            i = self.keys.index(key)
            links = [
                ("index", "CONTENTS"),
                (self.keys[i - 1] if i else None, "PREVIOUS"),
                (self.keys[i + 1] if i + 1 < len(self.keys) else None, "NEXT"),
            ]
            for column, (dest, label) in enumerate(links):
                if dest:
                    x = LEFT + column * 96
                    self.text(x, HEIGHT - 19, label, 10.5, "Bold", GREEN)
                    self.link(dest, x - 4, HEIGHT - 37, 78, 31)

    def index(self):
        self.start("index", "Contents")
        self.rect(LEFT, 29, 13, 13, RED)
        self.text(LEFT + 23, 40, "Y U N C H U A N     /     THE WINDS OF MURIM", 11)
        self.text(LEFT, 101, "Visual studies", 49, "Title")
        self.text(508, 39, f"{len(self.keys)} DESTINATIONS     /     {len(self.keys)*3} DIRECTIONS", 11, "Bold", RED)
        self.paragraph(
            508,
            52,
            "Select a destination to compare three views. The square marks a suggested direction. "
            "Use the pictures for light, composition and materials. Use the field atlas for dimensions.",
            RIGHT - 508,
            16,
            119,
        )
        xcols = (310, 594, 878)
        self.rect(LEFT, 133, RIGHT - LEFT, 0.9, GREEN)
        self.text(LEFT, 157, "PAGE", 10, "Bold", MUTED)
        self.text(92, 157, "DESTINATION", 10, "Bold", MUTED)
        for x, head in zip(
            xcols, ["A    /    UPPER VIEW", "B    /    MIDDLE VIEW", "C    /    LOWER VIEW"]
        ):
            self.text(x, 157, head, 10, "Bold", MUTED)
        row = (HEIGHT - 229) / len(self.keys)
        last = None
        for number, (key, group) in enumerate(self.studies.items(), 2):
            top = 169 + (number - 2) * row
            new_kind = group["kind"] != last
            self.rect(LEFT, top, RIGHT - LEFT, 0.75 if new_kind else 0.4, MUTED if new_kind else RULE)
            last = group["kind"]
            self.text(LEFT, top + 19.5, f"{number:02d}", 12, "Bold", GREEN)
            self.text(92, top + 20, group["name"], 15.5, "Title", INK, 207)
            for x, letter, option in zip(xcols, LETTERS, group["opts"]):
                pick = letter == group["pick"]
                if pick:
                    self.rect(x, top + 11, 8, 8, RED)
                self.text(
                    x + 16,
                    top + 19.5,
                    option["title"],
                    13.3,
                    "Bold" if pick else "Text",
                    RED if pick else INK,
                    255,
                )
            self.link(key, LEFT, top, RIGHT - LEFT, row)
        self.pdf.showPage()

    def page(self, key, group):
        self.start(key, group["name"])
        self.rect(LEFT, 26, 13, 13, RED)
        self.text(
            LEFT + 23,
            37,
            f"Y U N C H U A N      /      {key}      /      {group['kind'].upper()}      /      "
            + group["region"].upper(),
            10.5,
            limit=420,
        )
        self.text(LEFT, 90, group["name"], 40, "Title", limit=440)
        x = 513
        self.text(x, 37, "SHARED IDENTITY", 10.5, "Bold", GREEN)
        self.paragraph(x, 46, group["keep"], 293, 13.5, 111)
        self.rect(827, 29, 8, 8, RED)
        self.text(842, 37, "SUGGESTED DIRECTION     /     " + group["pick"], 10.5, "Bold", RED)
        self.paragraph(827, 46, group["why"], RIGHT - 827, 13.5, 111)

        top = 127
        height = HEIGHT - top - 60
        # Embed at full pixel dimensions, using the field atlas print compression.
        stream = BytesIO()
        with Image.open(group["image"]) as source:
            source.convert("RGB").save(stream, format="JPEG", quality=94, subsampling=0, optimize=True)
        stream.seek(0)
        image = ImageReader(stream)
        iw, ih = image.getSize()
        ratio = iw / ih
        if not 0.58 < ratio < 0.72:
            raise ValueError(f"{group['image']} should contain three stacked wide views")
        self.pdf.drawImage(image, LEFT, 60, x - LEFT - 26, height, preserveAspectRatio=True, anchor="w")
        for i, (letter, option) in enumerate(zip(LETTERS, group["opts"])):
            self.caption(x, top + i * height / 3, height / 3, letter, option, letter == group["pick"])
        self.pdf.showPage()

    def caption(self, x, y, height, letter, option, pick):
        color = RED if pick else GREEN
        self.rect(x, y, RIGHT - x, 0.8, RED if pick else RULE)
        self.rect(x, y + 17, 26, 26, color)
        self.text(x + 7, y + 36, letter, 16, "Bold", PAPER)
        self.text(
            x + 38, y + 35, f"{option['site']}    /    {option['station'].upper()}", 11, "Bold", color, 304
        )
        for index, shade in enumerate(option["colors"].split()):
            start = RIGHT - 256 + index * 66
            self.rect(start, y + 17, 58, 16, "#" + shade)
            self.text(start + 6, y + 48, "#" + shade.upper(), 10, "Text", MUTED)
        self.text(x, y + 82, option["title"], 28, "Title", INK, RIGHT - x)
        self.paragraph(x, y + 96, option["art"], RIGHT - x, 16, y + 159)
        self.text(x, y + 181, "CHECK", 10.5, "Bold", color)
        self.paragraph(x + 66, y + 167, option["trade"], RIGHT - x - 66, 14, y + height - 13, MUTED)

    def write(self):
        self.index()
        for key, group in self.studies.items():
            self.page(key, group)
        self.pdf.save()


if __name__ == "__main__":
    studies = data()
    fonts()
    os.environ.setdefault("SOURCE_DATE_EPOCH", "1798218000")
    rl_config.useA85 = 0
    OUTPUT.parent.mkdir(exist_ok=True, parents=True)
    Book(OUTPUT, studies).write()
    print(f"Wrote {len(studies) + 1} pages to {OUTPUT.relative_to(ROOT)}")
