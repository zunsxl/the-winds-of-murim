"""Prove coverage, native sampling and batch size before asking for either reading."""
from collections import defaultdict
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

    def test_new_neighbours_join_free_ends_without_splitting_earlier_pairs(self):
        old = [(1, 1, 2), (1, 2, 3)]
        new = [(1, 1, 3), (1, 2, 4), (1, 3, 5), (1, 4, 6)]
        rng = random.Random(1234)
        for _ in range(12):
            order = look_packets.reading_order(range(1, 8), old, rng, new)
            self.assertCountEqual(order, range(1, 8))
            for _, a, b in old + new[-2:]:
                self.assertEqual(abs(order.index(a) - order.index(b)), 1)
            self.assertEqual(order.index(4) // 2, order.index(6) // 2)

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
            for missing in (paths[0], frames[16]["low", "figure", "rainnoon"]):
                with patch.object(capture_looks, "verified", return_value=set(paths) - {missing}):
                    with self.assertRaisesRegex(ValueError, "missing or stale"):
                        look_packets.subjects(cast, rows)
        self.assertEqual(len(paths), 1680)
        used = []
        for model, heads, light, full in capture_looks.samples(rows):
            self.assertEqual({r["hair"] for r in heads}, {1, 2, 3})
            group = [r for r in rows if r["model"] == model]
            self.assertEqual(light["carry"], max(r["carry"] for r in group))
            self.assertEqual(full["carry"], 0)
            self.assertNotEqual(full, light)
            sheets = list(look_packets.layout(frames, [r["id"] for r in group], heads, light, full))
            self.assertLessEqual(len(sheets) + 4, 15)
            self.assertEqual(dict(sheets)["c"][1], [
                (frames[model]["epic", "figure", "rainnoon"], 560, 840),
                (frames[light["id"]]["epic", "figure", "rainnoon"], 560, 840),
                (frames[model]["low", "figure", "rainnoon"], 420, 684),
                (frames[light["id"]]["low", "figure", "rainnoon"], 420, 684)])
            if model in capture_looks.WEAR_RECHECKS:
                self.assertEqual(dict(sheets)["d"][-1], [
                    (frames[i]["epic", "shoulder", "noon"], 990, 976) for i in capture_looks.WEAR_RECHECKS[model]])
            for _, lines in sheets:
                self.assertLessEqual(sum(max(h for _, _, h in line) for line in lines), 2000)
                for line in lines:
                    self.assertLessEqual(sum(w for _, w, _ in line), 2000)
                    used.extend(p for p, _, _ in line)
        self.assertCountEqual(used, paths)
        self.assertEqual(len(set(used)), len(used))

    def test_sheet_c_keeps_both_rain_controls_in_the_key_and_native_image(self):
        rows, _ = capture_looks.catalogue()
        _, heads, light, full = next(g for g in capture_looks.samples(rows) if g[0] == 16)
        self.assertEqual(light["id"], 67)
        with TemporaryDirectory() as d, patch.object(capture, "OUT", Path(d) / "captures"):
            frames = {r["id"]: defaultdict(lambda: None) for r in rows}
            for i, (preset, who, view, when) in enumerate([
                    ("epic", 67, "portrait", "night"), ("epic", 67, "shoulder", "night"),
                    ("epic", 16, "figure", "rainnoon"), ("epic", 67, "figure", "rainnoon"),
                    ("low", 16, "figure", "rainnoon"), ("low", 67, "figure", "rainnoon")]):
                path = Path(d) / "looks" / preset / f"{who:03d}" / f"{view}__{when}.png"
                path.parent.mkdir(parents=True, exist_ok=True)
                size = (2560, 1440) if preset == "epic" else (1920, 1080)
                image = Image.new("RGB", size, (who, i, 20))
                image.putpixel((size[0] // 2, size[1] // 2), (230, i, 18))
                image.save(path, compress_level=1)
                look_packets.write(path.with_suffix(".json"), dict(sha256=capture.city_capture.digest(path),
                                                                    frameSeal=str(i)))
                frames[who][preset, view, when] = path
            sheet = dict(look_packets.layout(frames, [16, 67], heads, light, full))["c"]
            target = Path(d) / "c.png"
            panels = look_packets.join(sheet, target)["panels"][2:]
            self.assertEqual([p["frameSeal"] for p in panels], ["2", "3", "4", "5"])
            self.assertEqual([p["at"][:2] for p in panels], [[0, 1160], [560, 1160], [1120, 1238], [1540, 1238]])
            self.assertEqual([p["box"] for p in panels], [[1000, 300, 1560, 1140]] * 2 + [[750, 198, 1170, 882]] * 2)
            with Image.open(target) as page:
                self.assertEqual(page.size, (1980, 2000))
                for panel, (path, w, h) in zip(panels, sheet[1], strict=True):
                    self.assertEqual(panel["file"], path.relative_to(d).as_posix())
                    x, y = panel["at"][:2]
                    with Image.open(path) as source:
                        self.assertEqual(page.crop((x, y, x + w, y + h)).tobytes(),
                                         source.crop(panel["box"]).tobytes())

    def test_the_key_keeps_a_third_disputed_neighbour_without_repeating_a_look(self):
        rows, _ = capture_looks.catalogue()
        with TemporaryDirectory() as d, patch.object(look_packets, "CONTROLS", Path(d)), \
                patch.object(look_packets, "layout", return_value=[]):
            folder = Path(d) / "round"
            controls = {}
            for model in range(1, 25):
                file = Path(d) / f"{model:02d}.png"
                file.write_bytes(bytes([model]))
                controls[str(model)] = {"sha256": capture.city_capture.digest(file)}
            look_packets.packet(folder, {}, rows, {"sheets": controls})
            groups = json.loads((folder / "key.json").read_bytes())["models"]
        self.assertCountEqual([i for group in groups for i in group["ids"]], range(1, 311))
        comparisons = {(group["model"], a, b) for group in groups for a, b in group["comparisons"]}
        self.assertTrue({(9, 48, 100), (9, 71, 100), (9, 100, 167)} <= comparisons)
        self.assertEqual(comparisons, capture_looks.outfits.required_pairs(rows))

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
