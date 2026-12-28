"""Fast, zero-LFS, zero-external-dependency coverage suite for tools/city ReportLab PDF scripts."""

from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import os
import re
import runpy
import struct
import sys
import tempfile
import types
import unittest
import zlib
from pathlib import Path
from typing import Any
from unittest.mock import patch

from PIL import Image

_CITY_DIR = Path(__file__).resolve().parent
_MM = 72.0 / 25.4
_A3 = (297.0 * _MM, 420.0 * _MM)
_A4 = (210.0 * _MM, 297.0 * _MM)
_HEX_RE = re.compile(r"^(?:#|0x)?([0-9a-fA-F]{6}|[0-9a-fA-F]{8})$")
_TARGET_MODS = (
    "print_yunchuan_micro_life",
    "print_yunchuan_south",
    "print_yunchuan_studies",
    "yunchuan_book",
)


class _FakeHexColor:
    """Minimal ReportLab HexColor substitute with strict hex validation."""

    def __init__(self, value: str) -> None:
        if not isinstance(value, str):
            raise ValueError(f"Expected hex color string, got {type(value).__name__}")
        match = _HEX_RE.fullmatch(value.strip())
        if not match:
            raise ValueError(f"Invalid hex color: {value!r}")
        raw = match.group(1).lower()
        self.hex = "#" + raw
        self.red = int(raw[0:2], 16) / 255.0
        self.green = int(raw[2:4], 16) / 255.0
        self.blue = int(raw[4:6], 16) / 255.0
        self.alpha = int(raw[6:8], 16) / 255.0 if len(raw) == 8 else 1.0

    def hexval(self) -> str:
        return "0x" + self.hex[1:]

    def __eq__(self, other: object) -> bool:
        return isinstance(other, _FakeHexColor) and self.hex == other.hex

    def __repr__(self) -> str:
        return f"HexColor({self.hex!r})"


class _FakeTTFont:
    """Minimal TTFont descriptor recording font name and path without disk font reads."""

    def __init__(self, name: str, filename: str) -> None:
        self.fontName = name
        self.filename = str(filename)


class _FakeImageReader:
    """ImageReader reading PNG IHDR directly (O(1)) or delegating streams to Pillow."""

    def __init__(self, source: Any) -> None:
        self.source = source
        self._size = self._probe_size(source)

    @staticmethod
    def _probe_size(source: Any) -> tuple[int, int]:
        if isinstance(source, (str, Path)):
            path = Path(source)
            with path.open("rb") as handle:
                head = handle.read(24)
            if len(head) == 24 and head[:8] == b"\x89PNG\r\n\x1a\n" and head[12:16] == b"IHDR":
                width, height = struct.unpack(">II", head[16:24])
                return int(width), int(height)
            with Image.open(path) as img:
                return img.size
        pos = source.tell() if hasattr(source, "tell") else None
        with Image.open(source) as img:
            size = img.size
        if pos is not None and hasattr(source, "seek"):
            source.seek(pos)
        return size

    def getSize(self) -> tuple[int, int]:
        return self._size


class _FakePath:
    """Recording ReportLab PDFPathObject substitute."""

    def __init__(self) -> None:
        self.ops: list[tuple[Any, ...]] = []

    def moveTo(self, x: float, y: float) -> None:
        self.ops.append(("moveTo", float(x), float(y)))

    def lineTo(self, x: float, y: float) -> None:
        self.ops.append(("lineTo", float(x), float(y)))

    def rect(self, x: float, y: float, width: float, height: float) -> None:
        self.ops.append(("rect", float(x), float(y), float(width), float(height)))

    def circle(self, x: float, y: float, radius: float) -> None:
        self.ops.append(("circle", float(x), float(y), float(radius)))

    def close(self) -> None:
        self.ops.append(("close",))


class _FakeCanvas:
    """Recording ReportLab Canvas capturing drawing calls, pages, links, and sentinel PDF."""

    def __init__(
        self,
        filename: str,
        pagesize: tuple[float, float] = _A4,
        pageCompression: int = 0,
        invariant: bool = False,
        **kwargs: Any,
    ) -> None:
        self.filename = str(filename)
        self.pagesize = (float(pagesize[0]), float(pagesize[1]))
        self.page_compression = pageCompression
        self.invariant = invariant
        self.extra_kwargs = kwargs
        self.meta: dict[str, str] = {}
        self.outline_shown = False
        self.outline: list[dict[str, Any]] = []
        self.pages: list[dict[str, Any]] = []
        self.saved = False
        self._page_num = 1
        self._state_stack: list[dict[str, Any]] = []
        self._state: dict[str, Any] = {
            "fill": None,
            "stroke": None,
            "font": ("Helvetica", 12.0),
            "line_width": 1.0,
            "line_cap": 0,
            "line_join": 0,
            "dash": (),
        }
        self._current = self._new_page()

    def _new_page(self) -> dict[str, Any]:
        return {
            "number": self._page_num,
            "size": self.pagesize,
            "bookmarks": [],
            "strings": [],
            "images": [],
            "rects": [],
            "round_rects": [],
            "lines": [],
            "circles": [],
            "paths": [],
            "clips": [],
            "links": [],
        }

    def setAuthor(self, author: str) -> None:
        self.meta["author"] = author

    def setCreator(self, creator: str) -> None:
        self.meta["creator"] = creator

    def setTitle(self, title: str) -> None:
        self.meta["title"] = title

    def setSubject(self, subject: str) -> None:
        self.meta["subject"] = subject

    def showOutline(self) -> None:
        self.outline_shown = True

    def setPageSize(self, size: tuple[float, float]) -> None:
        self.pagesize = (float(size[0]), float(size[1]))
        self._current["size"] = self.pagesize

    def getPageNumber(self) -> int:
        return self._page_num

    def bookmarkPage(self, key: str) -> None:
        self._current["bookmarks"].append(key)

    def addOutlineEntry(self, title: str, key: str, level: int = 0, closed: Any = None) -> None:
        self.outline.append({"title": title, "key": key, "level": level, "closed": closed})

    def setFillColor(self, color: Any) -> None:
        self._state["fill"] = color

    def setStrokeColor(self, color: Any) -> None:
        self._state["stroke"] = color

    def setLineWidth(self, width: float) -> None:
        self._state["line_width"] = float(width)

    def setLineCap(self, mode: int) -> None:
        self._state["line_cap"] = mode

    def setLineJoin(self, mode: int) -> None:
        self._state["line_join"] = mode

    def setDash(self, array: Any = (), phase: float = 0) -> None:
        self._state["dash"] = (array, phase)

    def setFont(self, psfontname: str, size: float) -> None:
        self._state["font"] = (psfontname, float(size))

    def _record_text(self, method: str, x: float, y: float, text: str) -> None:
        font, size = self._state["font"]
        self._current["strings"].append(
            {
                "method": method,
                "x": float(x),
                "y": float(y),
                "text": str(text),
                "font": font,
                "size": size,
                "fill": self._state["fill"],
            }
        )

    def drawString(self, x: float, y: float, text: str) -> None:
        self._record_text("drawString", x, y, text)

    def drawRightString(self, x: float, y: float, text: str) -> None:
        self._record_text("drawRightString", x, y, text)

    def drawCentredString(self, x: float, y: float, text: str) -> None:
        self._record_text("drawCentredString", x, y, text)

    def rect(self, x: float, y: float, width: float, height: float, stroke: int = 1, fill: int = 0) -> None:
        self._current["rects"].append((float(x), float(y), float(width), float(height), stroke, fill))

    def roundRect(
        self,
        x: float,
        y: float,
        width: float,
        height: float,
        radius: float,
        stroke: int = 1,
        fill: int = 0,
    ) -> None:
        self._current["round_rects"].append(
            (float(x), float(y), float(width), float(height), float(radius), stroke, fill)
        )

    def line(self, x1: float, y1: float, x2: float, y2: float) -> None:
        self._current["lines"].append((float(x1), float(y1), float(x2), float(y2)))

    def circle(self, x_cen: float, y_cen: float, r: float, stroke: int = 1, fill: int = 0) -> None:
        self._current["circles"].append((float(x_cen), float(y_cen), float(r), stroke, fill))

    def beginPath(self) -> _FakePath:
        return _FakePath()

    def clipPath(self, path: _FakePath, stroke: int = 1, fill: int = 0) -> None:
        self._current["clips"].append((list(path.ops), stroke, fill))

    def drawPath(self, path: _FakePath, stroke: int = 1, fill: int = 0) -> None:
        self._current["paths"].append((list(path.ops), stroke, fill))

    def saveState(self) -> None:
        self._state_stack.append(dict(self._state))

    def restoreState(self) -> None:
        if self._state_stack:
            self._state = self._state_stack.pop()

    def drawImage(
        self,
        image: Any,
        x: float,
        y: float,
        width: float | None = None,
        height: float | None = None,
        preserveAspectRatio: bool = False,
        anchor: str = "c",
        **kwargs: Any,
    ) -> tuple[int, int]:
        size = image.getSize() if hasattr(image, "getSize") else _FakeImageReader(image).getSize()
        self._current["images"].append(
            {
                "x": float(x),
                "y": float(y),
                "width": width,
                "height": height,
                "size": size,
                "preserve_aspect": preserveAspectRatio,
                "anchor": anchor,
                "extra": kwargs,
            }
        )
        return size

    def linkAbsolute(
        self,
        contents: str,
        destinationname: str,
        Rect: tuple[float, float, float, float] | None = None,
        thickness: float = 0,
        **kwargs: Any,
    ) -> None:
        self._current["links"].append(
            {
                "contents": contents,
                "dest": destinationname,
                "rect": Rect,
                "thickness": thickness,
                "extra": kwargs,
            }
        )

    def showPage(self) -> None:
        self.pages.append(self._current)
        self._page_num += 1
        self._current = self._new_page()

    def save(self) -> None:
        self.saved = True
        title = self.meta.get("title", "")
        payload = (
            f"%PDF-1.4\n% FakeReportLab pages={len(self.pages)} title={title}\n"
            f"1 0 obj << /Type /Catalog /Pages {len(self.pages)} >> endobj\n%%EOF\n"
        ).encode("utf-8")
        Path(self.filename).write_bytes(payload)

    def all_bookmarks(self) -> set[str]:
        return {bm for page in self.pages for bm in page["bookmarks"]}

    def all_links(self) -> list[dict[str, Any]]:
        return [link for page in self.pages for link in page["links"]]

    def all_texts(self) -> list[str]:
        return [entry["text"] for page in self.pages for entry in page["strings"]]


class _FakeReportLabEnv:
    """Install and cleanly tear down a recording fake `reportlab` tree in `sys.modules`."""

    def __init__(self) -> None:
        self.width_scale = 1.0
        self.registered_fonts: dict[str, str] = {}
        self.canvases: list[_FakeCanvas] = []
        self.rl_config: types.ModuleType | None = None
        self._saved_modules: dict[str, Any] = {}
        self._saved_env: dict[str, str | None] = {}

    def string_width(self, text: str, font_name: str, font_size: float) -> float:
        weight = 1.04 if font_name in ("Bold", "Title", "Display", "DisplayIt") else 0.95
        units = 0.0
        for ch in str(text):
            if ch in " .,:;!'|ilIjtfr()[]·":
                units += 0.27
            elif ch in "MWmw":
                units += 0.74
            elif ch.isupper() or ch.isdigit():
                units += 0.56
            else:
                units += 0.46
        return units * float(font_size) * weight * self.width_scale

    def simple_split(self, text: str, font_name: str, font_size: float, max_width: float) -> list[str]:
        out: list[str] = []
        for para in str(text).split("\n"):
            words = para.split()
            if not words:
                out.append("")
                continue
            current = words[0]
            for word in words[1:]:
                candidate = f"{current} {word}"
                if self.string_width(candidate, font_name, font_size) <= max_width:
                    current = candidate
                else:
                    out.append(current)
                    current = word
            out.append(current)
        return out

    def _build_modules(self) -> dict[str, types.ModuleType]:
        env = self
        rl = types.ModuleType("reportlab")
        rl_config = types.ModuleType("reportlab.rl_config")
        rl_config.useA85 = 1
        self.rl_config = rl_config
        rl.rl_config = rl_config

        lib = types.ModuleType("reportlab.lib")
        colors = types.ModuleType("reportlab.lib.colors")
        colors.HexColor = _FakeHexColor

        units = types.ModuleType("reportlab.lib.units")
        units.mm = _MM
        units.cm = _MM * 10.0
        units.inch = 72.0

        pagesizes = types.ModuleType("reportlab.lib.pagesizes")
        pagesizes.A3 = _A3
        pagesizes.A4 = _A4
        pagesizes.landscape = lambda size: (max(size), min(size))
        pagesizes.portrait = lambda size: (min(size), max(size))

        utils = types.ModuleType("reportlab.lib.utils")
        utils.ImageReader = _FakeImageReader
        utils.simpleSplit = self.simple_split

        pdfbase = types.ModuleType("reportlab.pdfbase")
        pdfmetrics = types.ModuleType("reportlab.pdfbase.pdfmetrics")

        def _register_font(font: _FakeTTFont) -> None:
            env.registered_fonts[font.fontName] = font.filename

        pdfmetrics.registerFont = _register_font
        pdfmetrics.getRegisteredFontNames = lambda: list(env.registered_fonts)
        pdfmetrics.stringWidth = self.string_width

        ttfonts = types.ModuleType("reportlab.pdfbase.ttfonts")
        ttfonts.TTFont = _FakeTTFont

        pdfgen = types.ModuleType("reportlab.pdfgen")
        canvas_mod = types.ModuleType("reportlab.pdfgen.canvas")

        class _TrackedCanvas(_FakeCanvas):
            def __init__(self, *args: Any, **kwargs: Any) -> None:
                super().__init__(*args, **kwargs)
                env.canvases.append(self)

        canvas_mod.Canvas = _TrackedCanvas
        pdfgen.canvas = canvas_mod
        lib.colors = colors
        lib.units = units
        lib.pagesizes = pagesizes
        lib.utils = utils
        pdfbase.pdfmetrics = pdfmetrics
        pdfbase.ttfonts = ttfonts
        rl.lib = lib
        rl.pdfbase = pdfbase
        rl.pdfgen = pdfgen

        return {
            "reportlab": rl,
            "reportlab.rl_config": rl_config,
            "reportlab.lib": lib,
            "reportlab.lib.colors": colors,
            "reportlab.lib.units": units,
            "reportlab.lib.pagesizes": pagesizes,
            "reportlab.lib.utils": utils,
            "reportlab.pdfbase": pdfbase,
            "reportlab.pdfbase.pdfmetrics": pdfmetrics,
            "reportlab.pdfbase.ttfonts": ttfonts,
            "reportlab.pdfgen": pdfgen,
            "reportlab.pdfgen.canvas": canvas_mod,
        }

    def install(self) -> _FakeReportLabEnv:
        mods = self._build_modules()
        keys = set(mods) | set(_TARGET_MODS) | {k for k in sys.modules if k.startswith("reportlab")}
        self._saved_modules = {k: sys.modules.get(k) for k in keys}
        for key in ("SOURCE_DATE_EPOCH", "WINDIR"):
            self._saved_env[key] = os.environ.get(key)
        for key in list(sys.modules):
            if key.startswith("reportlab") or key in _TARGET_MODS:
                sys.modules.pop(key, None)
        sys.modules.update(mods)
        return self

    def restore(self) -> None:
        for key in list(sys.modules):
            if key.startswith("reportlab") or key in _TARGET_MODS:
                sys.modules.pop(key, None)
        for key, mod in self._saved_modules.items():
            if mod is not None:
                sys.modules[key] = mod
        for key, val in self._saved_env.items():
            if val is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = val

    def __enter__(self) -> _FakeReportLabEnv:
        return self.install()

    def __exit__(self, *_exc: object) -> None:
        self.restore()

    def load_module(self, name: str) -> types.ModuleType:
        path = _CITY_DIR / f"{name}.py"
        spec = importlib.util.spec_from_file_location(name, path)
        if spec is None or spec.loader is None:
            raise RuntimeError(f"Could not load module spec for {path}")
        module = importlib.util.module_from_spec(spec)
        sys.modules[name] = module
        spec.loader.exec_module(module)
        return module


def _write_png_hdr(path: Path, width: int, height: int) -> Path:
    """Write a minimal valid PNG header with exact width/height for O(1) ImageReader probes."""
    path.parent.mkdir(parents=True, exist_ok=True)
    ihdr_data = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    crc = zlib.crc32(b"IHDR" + ihdr_data) & 0xFFFFFFFF
    ihdr = struct.pack(">I", len(ihdr_data)) + b"IHDR" + ihdr_data + struct.pack(">I", crc)
    iend = struct.pack(">I", 0) + b"IEND" + struct.pack(">I", zlib.crc32(b"IEND") & 0xFFFFFFFF)
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + ihdr + iend)
    return path


def _write_real_png(path: Path, width: int, height: int, color: tuple[int, int, int] = (72, 108, 96)) -> Path:
    """Write a tiny valid RGB PNG readable by Pillow for JPEG re-encoding tests."""
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (width, height), color).save(path, format="PNG")
    return path


@contextlib.contextmanager
def _redirect_script_root(script_name: str, tmp_root: Path):
    """Redirect Path(__file__).resolve() for one script so __main__ writes only inside tmp_root."""
    real_resolved = Path.resolve(_CITY_DIR / script_name)
    fake_script = tmp_root / "tools" / "city" / script_name
    orig_resolve = Path.resolve

    def _patched_resolve(self: Path, strict: bool = False) -> Path:
        resolved = orig_resolve(self, strict=strict)
        if resolved == real_resolved:
            return fake_script
        return resolved

    with patch.object(Path, "resolve", _patched_resolve):
        yield


def _assert_all_strings_in_bounds(tc: unittest.TestCase, canvas_obj: _FakeCanvas) -> None:
    for page in canvas_obj.pages:
        pw, ph = page["size"]
        for entry in page["strings"]:
            tc.assertGreaterEqual(entry["x"], -0.2, msg=f"x underflow on p.{page['number']}: {entry}")
            tc.assertLessEqual(entry["x"], pw + 0.2, msg=f"x overflow on p.{page['number']}: {entry}")
            tc.assertGreaterEqual(entry["y"], 0.0, msg=f"y underflow on p.{page['number']}: {entry}")
            tc.assertLessEqual(entry["y"], ph + 0.2, msg=f"y overflow on p.{page['number']}: {entry}")


def _assert_valid_sentinel_pdf(tc: unittest.TestCase, pdf_path: Path, expected_pages: int) -> None:
    tc.assertTrue(pdf_path.is_file(), msg=f"Expected PDF output at {pdf_path}")
    raw = pdf_path.read_bytes()
    tc.assertTrue(raw.startswith(b"%PDF-1.4\n"))
    tc.assertTrue(raw.endswith(b"%%EOF\n"))
    tc.assertIn(f"pages={expected_pages}".encode("utf-8"), raw)


# ---------------------------------------------------------------------------
# Synthetic Fixtures
# ---------------------------------------------------------------------------


def _make_micro_life_fixture(tmp_root: Path) -> dict[str, Any]:
    atlas = tmp_root / "docs" / "atlas"
    _write_real_png(atlas / "cities" / "shuangjin" / "images" / "shuangjin-arrival.png", 48, 32)
    _write_real_png(atlas / "area-studies" / "plates" / "gr.png", 48, 72)
    _write_real_png(atlas / "area-studies" / "plates" / "lw.png", 48, 72)

    def _make_stops(code: str, d_count: int, h_count: int) -> list[dict[str, str]]:
        out = []
        for prefix, count in (("D", d_count), ("H", h_count)):
            for i in range(1, count + 1):
                out.append(
                    {
                        "ref": f"{code}.{prefix}{i}",
                        "title": f"{code} {prefix}{i} Gate",
                        "work": "Porters lash dry reeds into carts.",
                        "fauna": "Wagtails hop along wet stone steps.",
                        "trace": "Chalk marks tally sacks beside posts.",
                        "motion": "Oars creak under timber planks.",
                        "change": "Fresh lanterns replace spent stubs.",
                    }
                )
        return out

    def _place(code: str, name: str, kind: str, choice: str, d_n: int, h_n: int) -> dict[str, Any]:
        return {
            "id": code,
            "name": name,
            "kind": kind,
            "region": "Eastern Delta",
            "direction": f"Mist\u2014ink {code}",
            "choice": choice,
            "signature": "Morning mist lifts from tiled eaves along the canal.",
            "rhythm": {
                "dawn": "Boatmen pole skiffs beneath low arches.",
                "day": "Weighing beams click along the wharf.",
                "dusk": "Oil lamps open over damp paving.",
                "night": "Watchmen tap bamboo along side alleys.",
                "weather": "Rain darkens slate roofs and gutters.",
                "season": "Autumn reeds stack high near the ferry.",
            },
            "exchange": "Salt carts clear the quay before noon.",
            "habitat": "Egrets patrol shallow reed shallows.",
            "rest": "Tea benches cool inside shaded arches.",
            "test": "Spot two working trades from the bridge.",
            "stops": _make_stops(code, d_n, h_n),
        }

    return {
        "destinations": [
            _place("SJ", "Shuangjin", "Port", "A", 6, 7),
            _place("GR", "Goldrice", "Port", "B", 3, 3),
            _place("LW", "Lantern Ward", "Town", "C", 3, 3),
        ],
        "segments": [
            {
                "id": "R1",
                "title": "Canal Ferry",
                "a": "SJ.D1",
                "b": "LW.D1",
                "travel": "boat",
                "metres": 420,
                "width": 12,
                "out": "Push off from the stone slip.",
                "middle": "Pass tethered barges mid-channel.",
                "back": "Catch the ebb tide toward quay.",
                "fauna": "Terns wheel above the ferry wake.",
                "trace": "Tar stains rim the mooring rings.",
                "motion": "Ropes slap cedar hulls in chop.",
                "change": "Tide markers shift two rungs.",
            },
            {
                "id": "R2",
                "title": "East Dike",
                "a": "SJ.D1",
                "b": "GR.H1",
                "travel": "road",
                "metres": 980,
                "width": 4,
                "out": "Climb stone steps onto the embankment.",
                "middle": "Follow willow shade beside sluices.",
                "back": "Return past drying grain mats.",
                "fauna": "Frogs call from irrigation ditches.",
                "trace": "Wheel ruts press into packed clay.",
                "motion": "Wind rustles stacked reed screens.",
                "change": "Sluice boards rise after rainfall.",
            },
            {
                "id": "R3",
                "title": "Reed Causeway",
                "a": "GR.D1",
                "b": "LW.H1",
                "travel": "foot",
                "metres": 610,
                "width": 3,
                "out": "Step over flagstone culverts.",
                "middle": "Cross timber footbridge at dusk.",
                "back": "Follow lantern posts back uphill.",
                "fauna": "Carp stir beneath sunken pilings.",
                "trace": "Sandals grind limestone curbs.",
                "motion": "Bells chime on ferry lanterns.",
                "change": "Moss dries along sunlit coping.",
            },
        ],
    }


def _make_south_fixture(tmp_root: Path) -> Path:
    south = tmp_root / "docs" / "atlas" / "south"
    (south / "realms").mkdir(parents=True, exist_ok=True)
    _write_png_hdr(tmp_root / "docs" / "references" / "Yunchuan-Map.png", 2592, 2592)
    _write_png_hdr(south / "vermillion-deep.png", 1536, 1024)
    _write_png_hdr(south / "sea-realms.png", 1254, 1254)
    _write_png_hdr(south / "mingdu-city.png", 1200, 800)

    stop_specs = [
        ("gate", "Gate", [760, 120]),
        ("fans", "Sea Fans", [360, 320]),
        ("vents", "Hot Vents", [1180, 310]),
        ("bones", "Whale Ribs", [410, 620]),
        ("reef", "Hang Reef", [770, 520]),
        ("drift", "Lantern Drift", [1130, 650]),
        ("mingdu", "Mingdu", [765, 890]),
    ]
    stops = [
        {
            "id": sid,
            "name": name,
            "pin": pin,
            "check": "Watch pale silt drift down the trench wall.",
            "role": "Deep anchor ledge",
            "scene": "Blue light thins above carved stone piers.",
            "detail": "Mineral veins gleam along cold ridges.",
            "trace": "Anchor chains notch coral ribs.",
            "motion": "Slow currents bend kelp ribbons.",
            "change": "Amber glow deepens below the rim.",
        }
        for sid, name, pin in stop_specs
    ]
    routes = [
        {
            "name": "West Rib Run",
            "mode": "current",
            "from": "gate",
            "to": "bones",
            "via": [[520, 260], [390, 460]],
            "out": "Follow mineral veins down the west fang.",
            "back": "Rise beside chalk ledges toward light.",
        },
        {
            "name": "Reef Crossing",
            "mode": "swim",
            "from": "bones",
            "to": "reef",
            "via": [[590, 570]],
            "out": "Cut beneath arches of hanging coral.",
            "back": "Track silver silt back to the ribs.",
        },
        {
            "name": "East Lantern Drop",
            "mode": "glide",
            "from": "vents",
            "to": "drift",
            "via": [[1160, 480]],
            "out": "Ride warm plumes past smoking chimneys.",
            "back": "Loop outside the thermal column.",
        },
        {
            "name": "Hollow Approach",
            "mode": "descent",
            "from": "drift",
            "to": "mingdu",
            "via": [[950, 780]],
            "out": "Descend toward the amber ring of Mingdu.",
            "back": "Ascend along the outer shell terraces.",
        },
    ]
    region = {
        "name": "The Vermillion Deep",
        "summary": "Follow the mineral vein from the sounding gate down to Mingdu.",
        "law": "Thin amber light rings every deep aperture.",
        "stops": stops,
        "routes": routes,
    }
    (south / "region.json").write_text(json.dumps(region), encoding="utf-8")

    realm_rows = [
        ("r_gate", "gate", "Gate Court", "Sounding"),
        ("r_fans", "fans", "Fan Court", "Coral"),
        ("r_vents", "vents", "Vent Court", "Cinder"),
        ("r_bones", "bones", "Bone Court", "Choir"),
        ("r_drift", "drift", "Drift Court", "Lantern"),
    ]
    civilization = {
        "form": "Non-humanoid deep dwellers move through open arches.",
        "status": "Exploratory study only; species remain undecided.",
        "realms": [
            {"id": rid, "anchor": anchor, "realm": realm, "capital": cap}
            for rid, anchor, realm, cap in realm_rows
        ],
    }
    (south / "civilization.json").write_text(json.dumps(civilization), encoding="utf-8")
    for rid, _anchor, realm, cap in realm_rows:
        study = {
            "realm": realm,
            "identity": "Layered stone terraces cling to volcanic ledges.",
            "tension": "Balance open blue water against dense civic silhouettes.",
            "sites": [
                {"name": cap},
                {"name": f"{cap} Step"},
                {"name": f"{cap} Well"},
                {"name": f"{cap} Arch"},
            ],
        }
        (south / "realms" / f"{rid}.json").write_text(json.dumps(study), encoding="utf-8")
    return south


def _make_studies_payload(tmp_root: Path, *, plate_size: tuple[int, int] = (64, 100)) -> dict[str, Any]:
    plates_dir = tmp_root / "docs" / "atlas" / "area-studies" / "plates"
    for code in ("gr", "lw", "dy"):
        _write_real_png(plates_dir / f"{code}.png", plate_size[0], plate_size[1])

    def _opts(prefix: str) -> list[dict[str, Any]]:
        return [
            {
                "site": "D1",
                "title": f"{prefix} Mist\u2014Dawn",
                "colors": "183633 225e54 943d25 faf7ed",
                "art": "Cool morning fog drapes slate roofs over dark canal water.",
                "trade": "Keep silhouette steps legible at six metres.",
            },
            {
                "site": "D2",
                "title": f"{prefix} Amber Noon",
                "colors": "2a423e 52645a c78c48 f2eddd",
                "art": "High sun dries limestone stairs and warms timber lintels.",
                "trade": "Avoid washing out shaded eaves beneath overhangs.",
            },
            {
                "site": "H1",
                "title": f"{prefix} Rain Dusk",
                "colors": "14292b 375955 a4472c e6dcc8",
                "art": "Wet cobbles mirror oil lanterns under low cloud.",
                "trade": "Preserve clear foreground separation on muddy lanes.",
            },
        ]

    def _place_entry(region: str) -> dict[str, Any]:
        return {
            "region": region,
            "sites": {
                "D1": [0, 0, 0, "Canal Quay"],
                "D2": [10, 5, 1, "Market Steps"],
                "H1": [40, 20, 3, "North Ridge"],
            },
        }

    return {
        "legend": {
            "SJ": ["Shuangjin", "Port"],
            "GR": ["Goldrice", "Town"],
            "LW": ["Lantern Ward", "Town"],
            "DY": ["Danyang", "Capital"],
        },
        "places": {
            "SJ": _place_entry("Delta"),
            "GR": _place_entry("Delta"),
            "LW": _place_entry("Coast"),
            "DY": _place_entry("Inland"),
        },
        "themes": {
            "GR": {
                "pick": "A",
                "keep": "Dry granary stone meets reed-lined river channels.",
                "why": "Soft morning haze supports long river readability.",
                "opts": _opts("GR"),
            },
            "LW": {
                "pick": "B",
                "keep": "Timber stages overhang tidal pilings facing the port.",
                "why": "Midday contrast frames the open bay clearly.",
                "opts": _opts("LW"),
            },
            "DY": {
                "pick": "C",
                "keep": "Stepped granite courts descend toward the river gate.",
                "why": "Rain sheen elevates solemn civic stonework.",
                "opts": _opts("DY"),
            },
        },
    }


def _make_book_fixture(tmp_root: Path) -> Path:
    work = tmp_root / "Saved" / "AtlasPrint"
    work.mkdir(parents=True, exist_ok=True)
    _write_real_png(tmp_root / "docs" / "references" / "Yunchuan-Map.png", 32, 32)
    _write_real_png(work / "routes.png", 64, 56)
    _write_real_png(work / "LW-front.png", 80, 40)
    _write_real_png(work / "DY-front.png", 80, 40)
    for key in ("SJ", "GR", "LW", "DY", "TP", "RP"):
        _write_real_png(work / f"{key}.png", 48, 36)

    def _sites(d_count: int, h_count: int, dense: bool = False) -> dict[str, list[Any]]:
        out: dict[str, list[Any]] = {}
        desc = "Short wharf work." if dense else "Timber quay with stepped landings and stacked tea crates."
        for i in range(1, d_count + 1):
            out[f"D{i}"] = [10.0 * i, 5.25 * i, 1.5 if i % 2 else -0.5, f"Inner {i}", desc]
        for i in range(1, h_count + 1):
            out[f"H{i}"] = [30.0 * i, 12.0 * i, 0.0 if i == 1 else 2.0 * i, f"Outer {i}", desc]
        return out

    def _profile() -> list[dict[str, Any]]:
        return [
            {"key": "D1", "name": "Start", "distance": 0.0, "z": 0.0},
            {"key": "D2", "name": "Close", "distance": 8.0, "z": 1.2},
            {"key": "", "name": "Mid", "distance": 110.0, "z": 4.5},
            {"key": "H1", "name": "NearEnd", "distance": 192.0, "z": 3.0},
            {"key": "H2", "name": "End", "distance": 200.0, "z": 2.5},
        ]

    def _place_block(
        room_name: str,
        d_count: int,
        h_count: int,
        *,
        dense: bool = False,
        long_job: bool = False,
        long_test: bool = False,
    ) -> dict[str, Any]:
        job_body = (
            "Porters unload wet salt sacks beside the tax shed while couriers check reed tallies "
            "and ferrymen clear moored skiffs along the stone quay before the afternoon tide turns "
            "and barges crowd the narrow channel entrance beneath the timber footbridge and arches "
            "where watchmen inspect cargo manifests."
            if long_job
            else "Inspect stacked crates near the north quay before noon."
        )
        test_what = (
            "Verify clear sightlines across the stepped quay, open archways, timber eaves, lantern posts, "
            "moored barges, water steps, and distant ridge markers from both eye heights without clipping."
            if long_test
            else "Verify unobstructed approach and clean rooftop silhouette."
        )
        return {
            "region": "Eastern Delta",
            "title": f"{room_name} Study",
            "lead": "Measured streets link the waterfront slips to the inner market square.",
            "datum": "canal mean tide",
            "bounds": [0, 0, 200, 150],
            "sites": _sites(d_count, h_count, dense=dense),
            "room": [
                room_name,
                "Open bays let carriers pass freely through the ground floor.",
                [
                    ["Tea counter", 1.0, 1.0, 3.0, 1.2],
                    ["Ledger table", 6.0, 2.0, 2.5, 1.5],
                ],
            ],
            "traverse": "Follow paved steps from the lower slip to the upper courtyard.",
            "section": "Stone plinths lift timber posts above seasonal floodwater.",
            "life": "Porters weigh dry leaves before afternoon barges depart.",
            "job": ["Salt Tally", job_body],
            "tests": [
                ["D1", "D2", "Dawn mist", test_what],
                ["D2", "H1", "Clear noon", "Confirm open street width and clean doorway entry."],
            ],
        }

    def _plan_block(room_name: str, door_side: str, doors: list[list[Any]]) -> dict[str, Any]:
        return {
            "lots": [
                {"name": room_name, "w": 12.0, "d": 8.0, "side": door_side},
                {"name": "Storehouse", "w": 8.0, "d": 6.0, "side": "S"},
            ],
            "profile": _profile(),
            "room": {"passage": 2.2, "doors": doors},
        }

    catalog = {
        "legend": {
            "SJ": ["Shuangjin", "Port", [400, 500], [320, 420, 160, 140]],
            "GR": ["Goldrice", "Town", [900, 620], [820, 540, 150, 130]],
            "LW": ["Lantern Ward", "Port", [520, 900], [440, 820, 150, 130]],
            "DY": ["Danyang", "Capital", [1450, 740], [1380, 660, 160, 140]],
            "TP": ["Thread Pass", "Pass", [1700, 980], [1620, 900, 150, 130]],
            "RP": ["Rime Peak", "Peak", [1950, 420], [1870, 340, 150, 130]],
        },
        "modes": {"road": "Road", "foot": "Footpath", "boat": "Boat", "flight": "Flight"},
        "routes": [
            ["SJ", "LW", "boat"],
            ["SJ", "GR", "road"],
            ["GR", "DY", "foot"],
            ["TP", "RP", "flight"],
        ],
        "places": {
            "SJ": _place_block("Tea Wharf Hall", 9, 6, dense=True),
            "GR": _place_block("Granary Shed", 3, 3, long_job=True, long_test=True),
            "LW": _place_block("Shadow Theatre", 3, 3),
            "DY": _place_block("Hall of Common Hearing", 4, 2),
            "TP": _place_block("Flask Waystation", 2, 2),
            "RP": _place_block("Ice Step Shrine", 2, 2),
        },
        "plans": {
            "SJ": _plan_block("Tea Wharf Hall", "N", [["N", 6.0, 2.4], ["S", 6.0, 2.0]]),
            "GR": _plan_block("Granary Shed", "E", [["E", 4.0, 2.0], ["W", 4.0, 1.8]]),
            "LW": _plan_block("Shadow Theatre", "S", [["S", 6.0, 2.4]]),
            "DY": _plan_block("Hall of Common Hearing", "W", [["W", 4.0, 2.2]]),
            "TP": _plan_block("Flask Waystation", "N", [["N", 6.0, 2.0]]),
            "RP": _plan_block("Ice Step Shrine", "E", [["E", 4.0, 2.0]]),
        },
        "exits": {
            "SJ": [
                {
                    "from": "D1",
                    "to": "LW",
                    "arrival": "East Slip",
                    "title": "Ferry Crossing",
                    "mode": "boat",
                    "length": 420,
                    "width": 12,
                    "out": "Board the passenger skiff at the stone stairs.",
                }
            ],
            "GR": [
                {
                    "from": "D1",
                    "to": "SJ",
                    "arrival": "East Gate",
                    "title": "Dike Road",
                    "mode": "road",
                    "length": 980,
                    "width": 4.5,
                    "out": "Follow the packed clay levee west toward the port.",
                },
                {
                    "from": "H1",
                    "to": "DY",
                    "arrival": "Tax Barns",
                    "title": "Dry Road",
                    "mode": "foot",
                    "length": 1450,
                    "width": 3.5,
                    "out": "Climb stone flags between terrace walls.",
                },
            ],
            "LW": [
                {
                    "from": "D1",
                    "to": "SJ",
                    "arrival": "South Quay",
                    "title": "Ferry Crossing",
                    "mode": "boat",
                    "length": 420,
                    "width": 12,
                    "out": "Cross open bay water with the morning tide.",
                }
            ],
            "DY": [
                {
                    "from": "D1",
                    "to": "GR",
                    "arrival": "North Mill",
                    "title": "Dry Road",
                    "mode": "road",
                    "length": 1450,
                    "width": 3.5,
                    "out": "Descend past outer granaries toward the floodplain.",
                }
            ],
            "TP": [
                {
                    "from": "D1",
                    "to": "RP",
                    "arrival": "West Ice Steps",
                    "title": "Peak Trail",
                    "mode": "foot",
                    "length": 680,
                    "width": 2.5,
                    "out": "Ascend granite switchbacks above the cloud shelf.",
                }
            ],
            "RP": [
                {
                    "from": "D1",
                    "to": "TP",
                    "arrival": "Flask Gate",
                    "title": "Peak Trail",
                    "mode": "flight",
                    "length": 480,
                    "width": 8.0,
                    "out": "Cross high air currents toward the lower ridge.",
                }
            ],
        },
    }
    (work / "catalog.json").write_text(json.dumps(catalog), encoding="utf-8")
    return work


# ---------------------------------------------------------------------------
# Test Suites
# ---------------------------------------------------------------------------


class FakeReportLabHarnessTests(unittest.TestCase):
    """Verify the fake reportlab harness records calls cleanly and restores sys.modules."""

    def test_sys_modules_restore_and_canvas_recording(self) -> None:
        had_reportlab = "reportlab" in sys.modules
        with tempfile.TemporaryDirectory() as tmp:
            out_pdf = Path(tmp) / "probe.pdf"
            with _FakeReportLabEnv() as env:
                from reportlab.lib.colors import HexColor
                from reportlab.pdfgen.canvas import Canvas

                self.assertEqual(HexColor("#183633"), HexColor("0x183633"))
                with self.assertRaises(ValueError):
                    HexColor("not-a-color")
                with self.assertRaises(ValueError):
                    HexColor(123)  # type: ignore[arg-type]

                cvs = Canvas(str(out_pdf), pagesize=(400, 300))
                cvs.setTitle("Probe")
                cvs.setFont("Bold", 12)
                cvs.drawString(10, 20, "left")
                cvs.drawRightString(390, 20, "right")
                cvs.drawCentredString(200, 150, "center")
                cvs.showPage()
                cvs.save()

                self.assertEqual(len(env.canvases), 1)
                methods = [s["method"] for s in cvs.pages[0]["strings"]]
                self.assertEqual(methods, ["drawString", "drawRightString", "drawCentredString"])
                _assert_valid_sentinel_pdf(self, out_pdf, expected_pages=1)

        self.assertEqual("reportlab" in sys.modules, had_reportlab)


class MicroLifePdfTests(unittest.TestCase):
    """Behavioral and coverage tests for tools/city/print_yunchuan_micro_life.py."""

    def setUp(self) -> None:
        self.env = _FakeReportLabEnv().install()
        self.addCleanup(self.env.restore)
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.tmp_root = Path(self.tmp.name)

    def test_clean_and_fonts_registration(self) -> None:
        mod = self.env.load_module("print_yunchuan_micro_life")
        self.assertEqual(mod.clean("A\u2011B\u2013C\u2014D\u2015E"), "A-B-C-D-E")
        self.assertEqual(mod.clean(42), "42")

        fake_win = self.tmp_root / "FakeWin"
        with patch.dict(os.environ, {"WINDIR": str(fake_win)}):
            mod.fonts()
        self.assertEqual(set(self.env.registered_fonts), {"Text", "Bold", "Title"})
        self.assertTrue(self.env.registered_fonts["Title"].endswith("georgia.ttf"))
        self.assertIn(str(fake_win), self.env.registered_fonts["Text"])

    def test_pagination_links_images_and_bounds(self) -> None:
        mod = self.env.load_module("print_yunchuan_micro_life")
        data = _make_micro_life_fixture(self.tmp_root)
        target = self.tmp_root / "output" / "pdf" / "Yunchuan-Micro-Life.pdf"
        mod.ROOT = self.tmp_root
        mod.ATLAS = self.tmp_root / "docs" / "atlas"
        mod.TARGET = target

        guide = mod.Guide(data)
        # 1 contents + 3 overviews + 7 local (SJ: 1+2, GR: 1+1, LW: 1+1) + 1 routes + 2 crossings = 14
        self.assertEqual(len(guide.pages), 14)
        self.assertEqual(guide.page["places"], 1)
        self.assertEqual(guide.page["SJ.H1"], 4)
        self.assertEqual(guide.page["SJ.H5"], 5)
        self.assertEqual(guide.page["R1"], guide.page["R2"])
        self.assertEqual(guide.page["R3"], 14)

        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            guide.write()

        self.assertIn("Wrote 14 pages", buf.getvalue())
        self.assertEqual(self.env.rl_config.useA85, 0)  # type: ignore[union-attr]
        cvs = self.env.canvases[-1]
        self.assertEqual(cvs.meta["title"], "Yunchuan | Micro-life")
        self.assertTrue(cvs.outline_shown)
        self.assertEqual(len(cvs.pages), 14)
        _assert_valid_sentinel_pdf(self, target, expected_pages=14)
        _assert_all_strings_in_bounds(self, cvs)

        # Verify every internal link points to an existing bookmark
        bookmarks = cvs.all_bookmarks()
        links = cvs.all_links()
        self.assertGreater(len(links), 40)
        for link in links:
            self.assertIn(link["dest"], bookmarks)

        # Verify all 3 overview sheets drew clipped images (SJ full + GR/LW 3-row plates)
        drawn_images = [img for page in cvs.pages for img in page["images"]]
        self.assertEqual(len(drawn_images), 3)
        self.assertEqual(drawn_images[0]["size"], (48, 32))
        self.assertEqual(drawn_images[1]["size"], (48, 72))
        clip_counts = [len(page["clips"]) for page in cvs.pages if page["images"]]
        self.assertEqual(clip_counts, [1, 1, 1])

        # Verify dash normalization happened on destination direction heading
        all_texts = cvs.all_texts()
        self.assertIn("Mist-ink SJ", all_texts)
        self.assertIn("Surroundings   1 / 2", all_texts)
        self.assertIn("Surroundings   2 / 2", all_texts)

    def test_text_shrink_orphan_reflow_and_overflow_errors(self) -> None:
        mod = self.env.load_module("print_yunchuan_micro_life")
        data = _make_micro_life_fixture(self.tmp_root)
        guide = mod.Guide(data)
        guide.pdf = self.env._build_modules()["reportlab.pdfgen.canvas"].Canvas(
            str(self.tmp_root / "scratch.pdf"), pagesize=(mod.W, mod.H)
        )

        # Width shrink keeps font >= 9.5
        guide.text(mod.L, 100, "Moderately long heading text", size=14, face="Bold", width=160)
        recorded = guide.pdf._current["strings"][-1]
        self.assertLess(recorded["size"], 14.0)
        self.assertGreaterEqual(recorded["size"], 9.5)

        # All four out-of-bounds guards raise ValueError
        with self.assertRaisesRegex(ValueError, "Out of bounds"):
            guide.text(mod.L, 100, "W" * 40, size=12, width=40)
        with self.assertRaisesRegex(ValueError, "Out of bounds"):
            guide.text(mod.L - 5, 100, "Left", size=12)
        with self.assertRaisesRegex(ValueError, "Out of bounds"):
            guide.text(mod.R - 5, 100, "Overflows right edge", size=12)
        with self.assertRaisesRegex(ValueError, "Out of bounds"):
            guide.text(mod.L, mod.H - 5, "Too low", size=12)

        # Orphan single-word tail reflow pulls one word down onto the final line
        guide.pdf._current["strings"].clear()
        guide.paragraph(
            mod.L,
            150,
            180,
            60,
            "Stone lantern steps lead down along the quiet canal quay",
            size=14,
        )
        drawn_lines = [s["text"] for s in guide.pdf._current["strings"]]
        self.assertGreaterEqual(len(drawn_lines), 2)
        self.assertGreaterEqual(len(drawn_lines[-1].split()), 2)

        # Paragraph shrinking and hard overflow failure
        with self.assertRaisesRegex(ValueError, "Too much copy"):
            guide.paragraph(mod.L, 150, 120, 20, " ".join(["overflow"] * 25), size=14)

    def test_main_entrypoint_with_mocked_node(self) -> None:
        data = _make_micro_life_fixture(self.tmp_root)
        raw = json.dumps(data).encode("utf-8")
        buf = io.StringIO()
        with (
            _redirect_script_root("print_yunchuan_micro_life.py", self.tmp_root),
            patch("subprocess.check_output", return_value=raw) as mock_node,
            contextlib.redirect_stdout(buf),
        ):
            runpy.run_path(str(_CITY_DIR / "print_yunchuan_micro_life.py"), run_name="__main__")

        mock_node.assert_called_once()
        self.assertIn("micro_life.cjs", mock_node.call_args.args[0][1])
        target = self.tmp_root / "output" / "pdf" / "Yunchuan-Micro-Life.pdf"
        _assert_valid_sentinel_pdf(self, target, expected_pages=14)
        self.assertIn("Yunchuan-Micro-Life.pdf", buf.getvalue())


class SouthPdfTests(unittest.TestCase):
    """Behavioral and coverage tests for tools/city/print_yunchuan_south.py."""

    def setUp(self) -> None:
        self.env = _FakeReportLabEnv().install()
        self.addCleanup(self.env.restore)
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.tmp_root = Path(self.tmp.name)

    def test_full_seven_sheet_main_run(self) -> None:
        _make_south_fixture(self.tmp_root)
        buf = io.StringIO()
        with (
            _redirect_script_root("print_yunchuan_south.py", self.tmp_root),
            contextlib.redirect_stdout(buf),
        ):
            runpy.run_path(str(_CITY_DIR / "print_yunchuan_south.py"), run_name="__main__")

        target = self.tmp_root / "output" / "pdf" / "Yunchuan-The-Vermillion-Deep.pdf"
        _assert_valid_sentinel_pdf(self, target, expected_pages=7)
        self.assertIn("Yunchuan-The-Vermillion-Deep.pdf", buf.getvalue())

        cvs = self.env.canvases[-1]
        self.assertEqual(cvs.meta["title"], "Yunchuan and The Vermillion Deep")
        self.assertEqual([e["title"] for e in cvs.outline], [
            "World scroll", "Inner journey", "Mingdu", "Field notes", "Routes", "Five realms", "Realm map"
        ])
        self.assertAlmostEqual(cvs.pages[0]["size"][1], 885.0 * _MM, places=2)
        self.assertEqual(cvs.all_bookmarks(), {"1", "2", "3", "4", "5", "6", "7"})
        for link in cvs.all_links():
            self.assertIn(link["dest"], cvs.all_bookmarks())
        _assert_all_strings_in_bounds(self, cvs)

        # Page 1 draws world + realms; page 2 draws south + route paths; page 3 draws mingdu; page 6 draws 5 clipped details
        self.assertEqual(len(cvs.pages[0]["images"]), 2)
        self.assertEqual(len(cvs.pages[1]["images"]), 1)
        self.assertEqual(len(cvs.pages[1]["paths"]), 8)  # 4 routes * 2 stroke passes
        self.assertEqual(len(cvs.pages[2]["images"]), 1)
        self.assertEqual(len(cvs.pages[5]["clips"]), 5)
        self.assertEqual(len(cvs.pages[6]["images"]), 1)

    def test_init_validation_errors(self) -> None:
        south = _make_south_fixture(self.tmp_root)
        mod = self.env.load_module("print_yunchuan_south")
        mod.ROOT = self.tmp_root
        mod.SOUTH = south
        mod.TARGET = self.tmp_root / "output" / "pdf" / "south.pdf"

        # 1. Wrong stop order
        region_path = south / "region.json"
        orig_region = json.loads(region_path.read_text(encoding="utf-8"))
        bad_region = dict(orig_region, stops=list(reversed(orig_region["stops"])))
        region_path.write_text(json.dumps(bad_region), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "southern chart key"):
            mod.Supplement()
        region_path.write_text(json.dumps(orig_region), encoding="utf-8")

        # 2. Bad realm site study (wrong capital / site count / realm mismatch)
        realm_path = south / "realms" / "r_gate.json"
        orig_realm = json.loads(realm_path.read_text(encoding="utf-8"))
        realm_path.write_text(json.dumps({**orig_realm, "sites": [{"name": "Sounding"}]}), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "proposed sites"):
            mod.Supplement()
        realm_path.write_text(json.dumps(orig_realm), encoding="utf-8")

        # 3. Wrong anchor set
        civ_path = south / "civilization.json"
        orig_civ = json.loads(civ_path.read_text(encoding="utf-8"))
        bad_civ = dict(orig_civ, realms=orig_civ["realms"][:-1])
        civ_path.write_text(json.dumps(bad_civ), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "five geographical anchors"):
            mod.Supplement()
        civ_path.write_text(json.dumps(orig_civ), encoding="utf-8")

        # 4. Wrong image proportions
        _write_png_hdr(south / "vermillion-deep.png", 800, 600)
        with self.assertRaisesRegex(ValueError, "Verify pin coordinates"):
            mod.Supplement()

    def test_layout_guards_orphan_reflow_and_callout_escape(self) -> None:
        south = _make_south_fixture(self.tmp_root)
        mod = self.env.load_module("print_yunchuan_south")
        mod.ROOT = self.tmp_root
        mod.SOUTH = south
        mod.TARGET = self.tmp_root / "output" / "pdf" / "south.pdf"

        book = mod.Supplement()
        book.sheet(2)

        # Direct realm_label contract assertions for all 3 anchor categories
        self.assertEqual(book.realm_label("gate")[3], 6)
        self.assertEqual(book.realm_label("mingdu"), ("Mingdu", "CITY STUDY", "The Hollow Sun", 3))
        self.assertEqual(book.realm_label("reef")[1], "MIDWATER LEDGE")
        self.assertEqual(book.realm_label("reef")[3], 4)

        # Out-of-bounds text checks
        with self.assertRaisesRegex(ValueError, "Outside sheet"):
            book.text(-5, 50, "Left", 12)
        with self.assertRaisesRegex(ValueError, "Outside sheet"):
            book.text(mod.W - 5, 50, "Overflows right", 12)
        with self.assertRaisesRegex(ValueError, "Outside sheet"):
            book.text(50, book.h + 10, "Below bottom", 12)

        # Orphan single-word reflow in para()
        book.c._current["strings"].clear()
        book.para(50, 120, 170, 70, "Amber water drifts slowly past the deep carved pearl", pt=14)
        para_lines = [s["text"] for s in book.c._current["strings"]]
        self.assertGreaterEqual(len(para_lines), 2)
        self.assertGreaterEqual(len(para_lines[-1].split()), 2)

        # Overflow error in para()
        with self.assertRaisesRegex(ValueError, "Copy too long"):
            book.para(50, 120, 90, 18, " ".join(["abyss"] * 20), pt=15)

        # Callout escaping painting bounds
        book.proposals["fans"]["realm"] = "Extremely Long Unbounded Realm Banner Title Exceeding Pin Margin"
        with self.assertRaisesRegex(ValueError, "Callout escapes painting"):
            book.captions(23, 100, mod.W - 46)


class StudiesPdfTests(unittest.TestCase):
    """Behavioral and coverage tests for tools/city/print_yunchuan_studies.py."""

    def setUp(self) -> None:
        self.env = _FakeReportLabEnv().install()
        self.addCleanup(self.env.restore)
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.tmp_root = Path(self.tmp.name)

    def test_data_validation_and_error_paths(self) -> None:
        payload = _make_studies_payload(self.tmp_root)
        mod = self.env.load_module("print_yunchuan_studies")
        mod.ATLAS = self.tmp_root / "docs" / "atlas"
        mod.PLATES = mod.ATLAS / "area-studies" / "plates"

        # Happy path: skips SJ, keeps order, populates station name from places
        with patch("subprocess.check_output", return_value=json.dumps(payload).encode("utf-8")):
            studies = mod.data()
        self.assertEqual(list(studies), ["GR", "LW", "DY"])
        self.assertEqual(studies["GR"]["opts"][0]["station"], "Canal Quay")
        self.assertEqual(studies["DY"]["region"], "Inland")

        # Missing theme key
        bad_themes = {**payload, "themes": {k: v for k, v in payload["themes"].items() if k != "DY"}}
        with (
            patch("subprocess.check_output", return_value=json.dumps(bad_themes).encode("utf-8")),
            self.assertRaisesRegex(ValueError, "except Shuangjin"),
        ):
            mod.data()

        # Bad pick letter
        bad_pick = json.loads(json.dumps(payload))
        bad_pick["themes"]["GR"]["pick"] = "Z"
        with (
            patch("subprocess.check_output", return_value=json.dumps(bad_pick).encode("utf-8")),
            self.assertRaisesRegex(ValueError, "three studies"),
        ):
            mod.data()

        # Bad swatch hex format
        bad_swatch = json.loads(json.dumps(payload))
        bad_swatch["themes"]["LW"]["opts"][0]["colors"] = "#183633 225e54 943d25 faf7ed"
        with (
            patch("subprocess.check_output", return_value=json.dumps(bad_swatch).encode("utf-8")),
            self.assertRaisesRegex(ValueError, "Invalid swatches"),
        ):
            mod.data()

        # Missing plate PNG
        (mod.PLATES / "dy.png").unlink()
        with (
            patch("subprocess.check_output", return_value=json.dumps(payload).encode("utf-8")),
            self.assertRaises(FileNotFoundError),
        ):
            mod.data()

    def test_full_book_and_main_entrypoint(self) -> None:
        payload = _make_studies_payload(self.tmp_root)
        raw = json.dumps(payload).encode("utf-8")
        buf = io.StringIO()
        with (
            _redirect_script_root("print_yunchuan_studies.py", self.tmp_root),
            patch("subprocess.check_output", return_value=raw),
            contextlib.redirect_stdout(buf),
        ):
            runpy.run_path(str(_CITY_DIR / "print_yunchuan_studies.py"), run_name="__main__")

        target = self.tmp_root / "output" / "pdf" / "Yunchuan-Visual-Studies.pdf"
        _assert_valid_sentinel_pdf(self, target, expected_pages=4)
        self.assertIn("Wrote 4 pages", buf.getvalue())

        cvs = self.env.canvases[-1]
        self.assertEqual(cvs.meta["title"], "Yunchuan | Visual studies")
        self.assertEqual(cvs.all_bookmarks(), {"index", "GR", "LW", "DY"})
        for link in cvs.all_links():
            self.assertIn(link["dest"], cvs.all_bookmarks())
        _assert_all_strings_in_bounds(self, cvs)

        # Navigation link presence: first page (GR) has CONTENTS+NEXT; middle (LW) has all 3; last (DY) has CONTENTS+PREVIOUS
        self.assertEqual({l["dest"] for l in cvs.pages[1]["links"]}, {"index", "LW"})
        self.assertEqual({l["dest"] for l in cvs.pages[2]["links"]}, {"index", "GR", "DY"})
        self.assertEqual({l["dest"] for l in cvs.pages[3]["links"]}, {"index", "LW"})
        self.assertEqual(sum(len(p["images"]) for p in cvs.pages), 3)
        self.assertIn("GR Mist-Dawn", cvs.all_texts())

    def test_layout_errors_orphan_reflow_and_bad_aspect_ratio(self) -> None:
        payload = _make_studies_payload(self.tmp_root, plate_size=(100, 100))
        mod = self.env.load_module("print_yunchuan_studies")
        mod.ATLAS = self.tmp_root / "docs" / "atlas"
        mod.PLATES = mod.ATLAS / "area-studies" / "plates"
        with patch("subprocess.check_output", return_value=json.dumps(payload).encode("utf-8")):
            studies = mod.data()

        book = mod.Book(self.tmp_root / "studies.pdf", studies)
        # Valid shrink via limit
        book.text(mod.LEFT, 100, "Moderately long visual title", size=14, limit=140)
        self.assertLess(book.pdf._current["strings"][-1]["size"], 14.0)

        # Too narrow -> shrunk size < 9 raises ValueError
        with self.assertRaisesRegex(ValueError, "Text too wide"):
            book.text(mod.LEFT, 100, "W" * 40, size=12, limit=30)
        # Overflows right edge of sheet
        with self.assertRaisesRegex(ValueError, "Text too wide"):
            book.text(mod.WIDTH - 5, 100, "Overflows sheet", size=12)

        # Orphan tail reflow (<3 words on last line pulls one word down from line -2)
        book.pdf._current["strings"].clear()
        orphan_text = "Cool morning fog drapes slate roofs over dark canal quay"
        first_line_w = self.env.string_width("Cool morning fog drapes slate roofs over dark", "Text", 14) + 2.0
        book.paragraph(mod.LEFT, 120, orphan_text, first_line_w, 14, 240)
        lines = [s["text"] for s in book.pdf._current["strings"]]
        self.assertEqual(len(lines), 2)
        self.assertEqual(lines[-1], "dark canal quay")

        # Paragraph overflow
        with self.assertRaisesRegex(ValueError, "Paragraph too long"):
            book.paragraph(mod.LEFT, 120, " ".join(["study"] * 30), 100, 14, 140)

        # Bad plate aspect ratio (1.0 outside 0.58..0.72)
        with self.assertRaisesRegex(ValueError, "three stacked wide views"):
            book.page("GR", studies["GR"])


class YunchuanBookTests(unittest.TestCase):
    """Behavioral and coverage tests for tools/city/yunchuan_book.py."""

    def setUp(self) -> None:
        self.env = _FakeReportLabEnv().install()
        self.addCleanup(self.env.restore)
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.tmp_root = Path(self.tmp.name)

    def test_helpers_formatting_wrapping_and_offsheet(self) -> None:
        _make_book_fixture(self.tmp_root)
        with contextlib.chdir(self.tmp_root):
            mod = self.env.load_module("yunchuan_book")
            self.assertEqual(mod.fmt(10.0), "10")
            self.assertEqual(mod.fmt(2.50), "2.5")
            self.assertEqual(mod.fmt(1.25), "1.25")
            self.assertEqual(mod.ht(3.5), "+3.5")
            self.assertEqual(mod.ht(0.0), "0")
            self.assertEqual(mod.ht(-1.25), "-1.25")
            self.assertEqual(mod.label("A\u2013B\u2014C\u2212D\u2011E"), "A-B-C-D-E")

            # Short-tail reflow (len(last) < 8 and len(prev.split()) > 2)
            wrapped = mod.lines("One two three four five six ab", 130, "Body", 12)
            self.assertGreaterEqual(len(wrapped), 2)
            self.assertTrue(wrapped[-1].endswith("ab"))
            self.assertGreaterEqual(len(wrapped[-1].split()), 2)

            # Width shrink, anchor alignments, coordinate transforms, badge, fitSize, and offsheet guards
            self.assertAlmostEqual(mod.w, 420.0 * _MM, places=4)
            self.assertAlmostEqual(mod.h, 297.0 * _MM, places=4)
            self.assertAlmostEqual(mod.width, mod.w - 84.0, places=4)

            mod.box(10.0, 20.0, 30.0, 40.0, mod.teal)
            self.assertEqual(mod.c._current["rects"][-1], (10.0, mod.h - 60.0, 30.0, 40.0, 0, 1))
            mod.ln(10.0, 20.0, 50.0, 80.0, mod.red, 1.5)
            self.assertEqual(mod.c._current["lines"][-1], (10.0, mod.h - 20.0, 50.0, mod.h - 80.0))
            mod.dot(25.0, 35.0, 4.5, mod.jade)
            self.assertEqual(mod.c._current["circles"][-1], (25.0, mod.h - 35.0, 4.5, 0, 1))
            mod.goto("dest1", 10.0, 20.0, 30.0, 40.0)
            self.assertEqual(mod.c._current["links"][-1]["rect"], (10.0, mod.h - 60.0, 40.0, mod.h - 20.0))

            # badge: H-prefix draws teal 20x20 box; D-prefix draws red 10.5 radius circle
            rects_n, circs_n = len(mod.c._current["rects"]), len(mod.c._current["circles"])
            mod.badge("H2", 100.0, 200.0)
            self.assertEqual(len(mod.c._current["rects"]), rects_n + 1)
            self.assertEqual(mod.c._current["rects"][-1], (90.0, mod.h - 210.0, 20.0, 20.0, 0, 1))
            mod.badge("D3", 150.0, 200.0)
            self.assertEqual(len(mod.c._current["circles"]), circs_n + 1)
            self.assertEqual(mod.c._current["circles"][-1], (150.0, mod.h - 200.0, 10.5, 0, 1))

            # Anchors l/r/c and limit scaling exact coordinates
            raw_w = self.env.string_width("A long label that shrinks neatly", "Body", 14.0)
            drawn_len = mod.t(42.0, 100.0, "A long label that shrinks neatly", size=14.0, limit=120.0)
            self.assertAlmostEqual(drawn_len, 120.0, places=4)
            last_s = mod.c._current["strings"][-1]
            self.assertAlmostEqual(last_s["size"], 120.0 * 14.0 / raw_w, places=5)
            self.assertAlmostEqual(last_s["y"], mod.h - 100.0, places=5)
            rlen = mod.t(300.0, 120.0, "Right", size=12.0, anchor="r")
            self.assertAlmostEqual(mod.c._current["strings"][-1]["x"], 300.0 - rlen, places=5)
            clen = mod.t(300.0, 120.0, "Mid", size=12.0, anchor="c")
            self.assertAlmostEqual(mod.c._current["strings"][-1]["x"], 300.0 - clen / 2.0, places=5)

            # para(draw=False) measures without drawing; fitSize steps by 0.25 and clamps at low
            str_before = len(mod.c._current["strings"])
            end_y = mod.para(42.0, 200.0, "Two short words", 200.0, sz=10.0, draw=False)
            self.assertEqual(len(mod.c._current["strings"]), str_before)
            self.assertAlmostEqual(end_y, 200.0 + 14.2, places=5)
            self.assertEqual(mod.fitSize(lambda sz: 700.0 + 10.0 * sz, 12.0, 9.0), 9.0)
            self.assertEqual(mod.fitSize(lambda sz: 760.0 + 2.0 * sz, 12.0, 8.0), 8.5)

            # Offsheet boundary: y == h - 12 is OK; x < 0, x + len > w, and y > h - 12 record issues
            self.assertEqual(mod.issues, [])
            mod.t(42.0, mod.h - 12.0, "Boundary ok", size=12.0)
            self.assertEqual(mod.issues, [])
            mod.t(-10.0, 100.0, "Off left", size=12.0)
            mod.t(mod.w - 5.0, 100.0, "Off right edge", size=12.0)
            mod.t(42.0, mod.h - 2.0, "Off bottom", size=12.0)
            self.assertEqual(len(mod.issues), 3)
            self.assertEqual([item[0] for item in mod.issues], ["offsheet", "offsheet", "offsheet"])

            # Tall portrait plan aspect ratio branch (a = 611 * ratio < 736, centered horizontally)
            mod.plates["SJ"]["bounds"] = [0, 0, 100, 200]
            mod.planPage("SJ")
            img_tall = mod.c.pages[-1]["images"][-1]
            self.assertAlmostEqual(img_tall["width"], 611.0 * 0.5, places=4)
            self.assertAlmostEqual(img_tall["height"], 611.0, places=4)
            self.assertAlmostEqual(img_tall["x"], 42.0 + (736.0 - 305.5) / 2.0, places=4)

    def test_full_atlas_main_run_and_assertions(self) -> None:
        _make_book_fixture(self.tmp_root)
        buf = io.StringIO()
        with contextlib.chdir(self.tmp_root), contextlib.redirect_stdout(buf):
            runpy.run_path(str(_CITY_DIR / "yunchuan_book.py"), run_name="__main__")

        target = self.tmp_root / "output" / "pdf" / "Yunchuan-Field-Atlas.pdf"
        # 1 cover + 1 toc + 6*3 destination sheets + 1 routes + 2 elevations = 23
        _assert_valid_sentinel_pdf(self, target, expected_pages=23)
        self.assertIn("Saved", buf.getvalue())

        cvs = self.env.canvases[-1]
        self.assertEqual(cvs.meta["title"], "Yunchuan | Field atlas")
        self.assertEqual(len(cvs.pages), 23)
        _assert_all_strings_in_bounds(self, cvs)

        expected_bookmarks = {
            "cover", "index", "routes", "LW-front", "DY-front",
            "SJ", "SJb", "SJc", "GR", "GRb", "GRc", "LW", "LWb", "LWc",
            "DY", "DYb", "DYc", "TP", "TPb", "TPc", "RP", "RPb", "RPc",
        }
        self.assertEqual(cvs.all_bookmarks(), expected_bookmarks)
        for link in cvs.all_links():
            self.assertIn(link["dest"], expected_bookmarks)

        texts = cvs.all_texts()
        self.assertIn("GR-01", texts)
        self.assertIn("GR-A2", texts)
        self.assertIn("ELEVATION", texts)
        self.assertTrue(any("1 route beyond the plan" in item for item in texts))
        self.assertTrue(any("2 routes beyond the plan" in item for item in texts))
        self.assertEqual(sum(len(p["images"]) for p in cvs.pages), 10)  # cover + 6 plans + routes + 2 elevations

        # Exact layout, coordinate, scale-transform, chapter/district text, and navigation assertions
        pw, ph = 420.0 * _MM, 297.0 * _MM
        # Page 1 (Cover): square map at (0, 0, ph, ph), exact h/2592 hotspot transform for SJ, stats text
        p_cov = cvs.pages[0]
        self.assertAlmostEqual(p_cov["images"][0]["width"], ph, places=4)
        self.assertAlmostEqual(p_cov["images"][0]["height"], ph, places=4)
        sj_cov_link = next(lk for lk in p_cov["links"] if lk["dest"] == "SJ")
        scale_cov = ph / 2592.0
        self.assertAlmostEqual(sj_cov_link["rect"][0], 320.0 * scale_cov, places=3)
        self.assertAlmostEqual(sj_cov_link["rect"][2], 480.0 * scale_cov, places=3)
        self.assertAlmostEqual(sj_cov_link["rect"][1], ph - 560.0 * scale_cov, places=3)
        self.assertAlmostEqual(sj_cov_link["rect"][3], ph - 420.0 * scale_cov, places=3)
        cov_texts = {s["text"] for s in p_cov["strings"]}
        self.assertTrue({"Field atlas", "A design study of Yunchuan", "21", "229", "38"}.issubset(cov_texts))

        # Page 2 (TOC): exact MAP page numbers (03, 06, 09, 12, 15, 18), 28.1 pt row pitch, index-only footer
        p_toc = cvs.pages[1]
        toc_by_text = {s["text"]: s for s in p_toc["strings"]}
        self.assertIn("THE RIVER THAT CLIMBS", toc_by_text)
        self.assertIn("02    /    68", toc_by_text)
        self.assertAlmostEqual(toc_by_text["SJ"]["y"] - toc_by_text["GR"]["y"], 28.1, places=4)
        for key, expected_pg in (("SJ", "03"), ("GR", "06"), ("LW", "09"), ("DY", "12"), ("TP", "15"), ("RP", "18")):
            self.assertIn(expected_pg, toc_by_text, f"Missing TOC page {expected_pg} for {key}")

        # Page 3 (SJ planPage): 200x150 ratio=4/3 -> width=736, height=552, scale bar=25 m (92 pt), formatted coords
        p_sj_plan = cvs.pages[2]
        img_sj = p_sj_plan["images"][0]
        self.assertAlmostEqual(img_sj["width"], 736.0, places=4)
        self.assertAlmostEqual(img_sj["height"], 552.0, places=4)
        self.assertAlmostEqual(img_sj["x"], 42.0, places=4)
        self.assertAlmostEqual(img_sj["y"], ph - (120.0 + (611.0 - 552.0) / 2.0) - 552.0, places=4)
        sj_plan_texts = {s["text"] for s in p_sj_plan["strings"]}
        self.assertTrue({"03    /    68", "25 m", "Inner 1", "5.25", "+1.5", "-0.5", "0"}.issubset(sj_plan_texts))
        self.assertNotIn("ELEVATION", sj_plan_texts)

        # Page 4 (SJ areaPage, 9D+6H rebalanced 8/7) vs Page 7 (GR areaPage, 3D+3H split 3/3)
        p_sj_area = cvs.pages[3]
        sj_col0_badges = [s["text"] for s in p_sj_area["strings"] if s["text"].startswith(("D", "H")) and abs(s["x"] - 53.0) < 15.0 and s["size"] == 9.0]
        sj_col1_badges = [s["text"] for s in p_sj_area["strings"] if s["text"].startswith(("D", "H")) and abs(s["x"] - 420.0) < 15.0 and s["size"] == 9.0]
        self.assertEqual(len(sj_col0_badges), 8)
        self.assertEqual(len(sj_col1_badges), 7)
        self.assertTrue(any("Ferry Crossing" in s["text"] and "420 m" in s["text"] for s in p_sj_area["strings"]))

        # Page 5 (SJ fieldPage, N entry) vs Page 8 (GR fieldPage, E entry): profile skip & roomDiagram orientation
        p_sj_field = cvs.pages[4]
        sj_field_texts = {s["text"] for s in p_sj_field["strings"]}
        self.assertIn("D1  0 m", sj_field_texts)
        self.assertIn("Mid  +4.5 m", sj_field_texts)
        self.assertIn("H2  +2.5 m", sj_field_texts)
        self.assertNotIn("D2  +1.2 m", sj_field_texts)  # crowded station skipped
        self.assertIn("12 × 8 m   ·   N entry   ·   2.2 m clear strip", sj_field_texts)
        self.assertIn("SJ-A1", sj_field_texts)
        p_gr_field = cvs.pages[7]
        self.assertIn("12 × 8 m   ·   E entry   ·   2.2 m clear strip", {s["text"] for s in p_gr_field["strings"]})
        # Check passage rect orientation: N entry (SJ) is taller than wide; E entry (GR) is wider than tall
        col_w = (pw - 114.0) / 2.0
        f_room = min((col_w * 0.57 - 35.0) / 12.0, (175.0 - 56.0) / 8.0)
        self.assertTrue(any(abs(r[2] - f_room * 2.2) < 0.2 and abs(r[3] - (f_room * 8.0 - 2.0)) < 0.2 for r in p_sj_field["rects"]))
        self.assertTrue(any(abs(r[2] - (f_room * 12.0 - 2.0)) < 0.2 and abs(r[3] - f_room * 2.2) < 0.2 for r in p_gr_field["rects"]))

        # Page 21 (routesPage, p.66): map rect, mode counts, and pin transform
        p_routes = cvs.pages[20]
        img_rt = p_routes["images"][0]
        rt_h = 729.0 * 797.0 / 896.0
        self.assertAlmostEqual(img_rt["width"], 729.0, places=4)
        self.assertAlmostEqual(img_rt["height"], rt_h, places=4)
        rt_texts = {s["text"] for s in p_routes["strings"]}
        self.assertTrue({"66    /    68", "1 roads", "1 footpaths", "1 water routes", "1 high-realm crossing"}.issubset(rt_texts))
        sj_pin_links = [lk for lk in p_routes["links"] if lk["dest"] == "SJ" and abs((lk["rect"][2] - lk["rect"][0]) - 16.0) < 0.1]
        self.assertEqual(len(sj_pin_links), 1)
        self.assertAlmostEqual(sj_pin_links[0]["rect"][0], 42.0 + (400.0 - 48.0) * 729.0 / 2496.0 - 8.0, places=3)

        # Pages 22-23 (elevationPage LW p.67 & DY p.68): distinct headings, 0.5 image aspect ratio, 3 note columns
        p_lw, p_dy = cvs.pages[21], cvs.pages[22]
        self.assertAlmostEqual(p_lw["images"][0]["height"], (pw - 84.0) * 0.5, places=4)
        self.assertTrue({"A stage facing the tide", "67    /    68", "Backstage", "Across the water"}.issubset({s["text"] for s in p_lw["strings"]}))
        self.assertTrue({"A hearing in the capital", "68    /    68", "Inside the hall", "Across the capital"}.issubset({s["text"] for s in p_dy["strings"]}))
        self.assertTrue(any(lk["dest"] == "LW" for lk in p_lw["links"]))
        self.assertTrue(any(lk["dest"] == "DY" for lk in p_dy["links"]))

    def test_overflow_issue_detectors_and_main_raises(self) -> None:
        work = _make_book_fixture(self.tmp_root)
        catalog_path = work / "catalog.json"
        catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
        # Inflate SJ plan sites, area descriptions, walk copy, and departures to trigger every overflow check
        sj_sites = {
            f"D{i}": [float(i), float(i), 1.0, f"Site {i}", " ".join(["crowded"] * 45)]
            for i in range(1, 21)
        }
        sj_sites["H1"] = [25.0, 25.0, 2.0, "Outer", " ".join(["crowded"] * 45)]
        catalog["places"]["SJ"]["sites"] = sj_sites
        catalog["places"]["SJ"]["traverse"] = " ".join(["steep"] * 90)
        catalog["places"]["SJ"]["section"] = " ".join(["timber"] * 90)
        catalog["exits"]["SJ"] = [
            {
                "from": f"D{i}",
                "to": "LW",
                "arrival": "East Slip",
                "title": f"Route {i}",
                "mode": "boat",
                "length": 400 + i,
                "width": 10,
                "out": " ".join(["crossing"] * 22),
            }
            for i in range(1, 10)
        ]
        catalog_path.write_text(json.dumps(catalog), encoding="utf-8")

        # Inflate text width so static copy in toc(), routesPage(), and elevationPage() also overflows
        self.env.width_scale = 2.6
        with contextlib.chdir(self.tmp_root):
            with self.assertRaises(ValueError) as ctx:
                runpy.run_path(str(_CITY_DIR / "yunchuan_book.py"), run_name="__main__")

        issue_list = ctx.exception.args[0]
        issue_tags = {item[0] if len(item) == 2 else item[1] for item in issue_list}
        self.assertTrue({"toc", "plan key", "area", "out", "walk", "journeys", "elevation notes"}.issubset(issue_tags))


if __name__ == "__main__":
    unittest.main()
