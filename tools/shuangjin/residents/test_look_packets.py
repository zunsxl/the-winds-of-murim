"""Prove coverage, native sampling and batch size before asking for either reading."""
import json
import random
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from PIL import Image

from tools.shuangjin.residents import capture, capture_looks, look_packets


class LookPackets(unittest.TestCase):
    def test_blind_order_includes_each_neighbour_once_and_keeps_rechecks_adjacent(self):
        rows, _ = capture_looks.catalogue()
        source = capture_looks.outfits
        required = source.disputed_pairs(source.RECHECKS, rows)
        rng = random.Random(1234)
        for model in range(1, 25):
            ids = [r["id"] for r in rows if r["model"] == model]
            for _ in range(12):
                order = look_packets.reading_order(ids, required, rng)
                self.assertCountEqual(order, ids)
                for m, a, b in required:
                    if m == model:
                        self.assertEqual(abs(order.index(a) - order.index(b)), 1)
        for extra in ((1, 1, 3), (1, 2, 4)):
            with self.assertRaisesRegex(ValueError, "separate comparison"):
                look_packets.reading_order([1, 2, 3, 4], [(1, 1, 2), (1, 2, 3), extra], rng)

    def test_every_requested_frame_once_and_four_later_comparisons_fit(self):
        cast = capture.on_disk()
        rows, _ = capture_looks.catalogue()
        cameras = {r["id"]: {view: {"lens": spec[0]} for view, spec in capture.VIEWS.items()} for r in cast}
        with patch.object(capture, "cameras", return_value=cameras), \
                patch.object(capture_looks, "load_camera", return_value={"lens": "play"}):
            all_shots = capture_looks.shot_list(cast, rows, ("epic", "low"), ("noon", "night"), ("figure",))
            all_shots.extend(capture_looks.detail_shots(cast, rows))
            paths = [capture_looks.picture(s) for s in all_shots]
            with patch.object(capture_looks, "verified", return_value=set(paths)):
                frames = look_packets.subjects(cast, rows)
            with patch.object(capture_looks, "verified", return_value=set(paths[1:])):
                with self.assertRaisesRegex(ValueError, "missing or stale"):
                    look_packets.subjects(cast, rows)
        self.assertEqual(len(paths), 4 * 310 + 15 * 24 + 2 * len(capture_looks.outfits.OPTIONAL_LOAD_MODELS))
        used = []
        for model, heads, light, full in capture_looks.samples(rows):
            self.assertEqual({r["hair"] for r in heads}, {1, 2, 3})
            group = [r for r in rows if r["model"] == model]
            self.assertEqual(light["carry"], max(r["carry"] for r in group))
            self.assertEqual(full["carry"], 0)
            self.assertNotEqual(full, light)
            sheets = list(look_packets.layout(frames, [r["id"] for r in group], heads, light, full))
            self.assertLessEqual(len(sheets) + 4, 15)
            for _, lines in sheets:
                self.assertLessEqual(sum(max(h for _, _, h in line) for line in lines), 2000)
                for line in lines:
                    self.assertLessEqual(sum(w for _, w, _ in line), 2000)
                    used.extend(p for p, _, _ in line)
        self.assertCountEqual(used, paths)
        self.assertEqual(len(set(used)), len(used))

    def test_only_native_pixels_and_a_stale_source_stops_assembly(self):
        with TemporaryDirectory() as d, patch.object(capture, "OUT", Path(d) / "captures"):
            path = Path(d) / "raw.png"
            image = Image.new("RGB", (9, 9))
            image.putpixel((4, 4), (197, 49, 104))
            image.save(path)
            path.with_suffix(".json").write_text(json.dumps(dict(sha256=capture.city_capture.digest(path),
                                                                  frameSeal="frame")), encoding="utf8")
            target = path.with_name("sheet.png")
            rows = [[(path, 3, 3), (path, 5, 5)]]
            key = look_packets.join(rows, target)
            self.assertEqual(key["panels"][0]["box"], [3, 3, 6, 6])
            with Image.open(target) as crop:
                self.assertEqual(crop.size, (8, 5))
                self.assertEqual(crop.crop((0, 1, 3, 4)).tobytes(), image.crop((3, 3, 6, 6)).tobytes())
            path.write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "image changed"):
                look_packets.join(rows, target)
