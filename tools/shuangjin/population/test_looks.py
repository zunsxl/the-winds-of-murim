"""Fixed outfits and the failures that would break identity or flatten the cast.

  python -B -m unittest tools.shuangjin.population.test_looks
"""
import io
import json
import math
import unittest
from collections import Counter
from unittest.mock import patch

from tools.shuangjin.population import check, looks

PEOPLE = check.load()[0]


class Outfits(unittest.TestCase):
    def test_lamp_comparison_includes_painted_originals_and_every_cut(self):
        rows = looks.build()
        pairs = list(looks.night_pairs(rows))
        counts = Counter(r["model"] for r in rows)
        self.assertEqual(len(pairs), sum(math.comb(n, 2) for n in counts.values()))
        self.assertEqual({m for m, a, *_ in pairs if a == m}, set(range(1, 25)))
        self.assertEqual({b for m, a, b, *_ in pairs if a == m}, set(range(25, 311)))
        self.assertEqual(len({(a, b) for _, a, b, *_ in pairs}), len(pairs))

    def test_bright_trim_cannot_rescue_matching_panels_on_a_rare_cut(self):
        row = looks.build()[44]
        self.assertEqual(row["model"], 2)
        other = dict(row, id=231, trim="ad9e8b")
        with self.assertRaisesRegex(ValueError, "45 and 231 .*lantern"):
            looks.check_night_panels([dict(row, trim="20273c"), other])

    def test_night_review_keeps_both_votes_ahead_of_the_lamp_ranking(self):
        rows = looks.build()[::-1]
        sixth = looks.disputed_pairs(looks.RECHECKS, rows)
        self.assertEqual(len(sixth), 21)
        required = looks.required_pairs(rows)
        seventh = looks.disputed_pairs(looks.REVIEWS / "seventh/pairs.tsv", rows)
        self.assertEqual(len(seventh), 43)
        self.assertEqual(len(sixth | seventh), 64)
        eighth = looks.disputed_pairs(looks.REVIEWS / "eighth/pairs.tsv", rows)
        self.assertEqual(len(eighth), 37)
        self.assertEqual(len(sixth | seventh | eighth), 101)
        self.assertTrue(sixth | seventh | eighth <= required)
        self.assertTrue({(4, 34, 259), (10, 79, 199), (11, 11, 161), (16, 123, 299)} <= eighth)
        self.assertTrue({(2, 2, 231), (24, 213, 219), (8, 99, 211), (9, 48, 100), (13, 29, 95)} <= required)
        report = list(looks.night_review(rows))
        self.assertEqual(len(report), 1985)
        n = len(required)
        self.assertEqual({p[:3] for p in report[:n] if p[-1]}, required)
        self.assertFalse(any(p[-1] for p in report[n:]))
        self.assertCountEqual([p[:-1] for p in report], looks.night_pairs(rows))
        self.assertGreater(max(math.hypot(*p[3:5]) for p in report[:n]), math.hypot(*report[n][3:5]))

    def test_lamp_main_and_combined_floors_apply_independently(self):
        for main, layer in ((4.99, 36), (6, 10)):
            with self.subTest(main=main), patch.object(looks, "night_pairs", return_value=[(9, 9, 129, main, layer)]):
                with self.assertRaisesRegex(ValueError, "9 and 129 .*lantern"):
                    looks.check_night_panels([])

    def test_previously_disputed_pairs_keep_a_larger_margin_in_both_fields(self):
        rows = looks.build()
        repeats = looks.disputed_pairs(looks.RECHECKS, rows)
        # Sixth watchmen differed on the layer, runners on the main alone.
        for a, b, main, layer, other, lining in (
                (213, 219, "8e6851", "182a22", "786e48", "59282a"),
                (33, 34, "794847", "9a7f68", "4b334a", "9a7f68")):
            pair = [dict(rows[a - 1], main=main, layer=layer), dict(rows[b - 1], main=other, layer=lining)]
            looks.check_night_panels(pair)
            with self.subTest(first=a), self.assertRaisesRegex(ValueError, f"{a} and {b} .*lantern"):
                looks.check_night_panels(pair, repeats)

    def test_page_rebuilds_byte_for_byte(self):
        data = looks.PAGE.read_bytes()
        self.assertLessEqual(len(data), 64 * 1024)
        self.assertEqual(data, looks.encode(looks.build()))
        page = json.loads(data.decode("utf-8"))
        self.assertEqual(set(page), {"schemaVersion", "rows"})
        self.assertEqual(page["schemaVersion"], 1)
        rows = page["rows"]
        self.assertEqual([r["id"] for r in rows], list(range(1, 311)))
        main, combined = looks.validate(rows, list(reversed(PEOPLE)))
        self.assertGreaterEqual(main, 12)
        self.assertGreaterEqual(combined, 22)

    def test_approved_cast_and_assigned_models(self):
        rows = looks.build()
        for i in range(1, 25):
            self.assertEqual(rows[i - 1], dict(id=i, model=i, main="000000", layer="000000", trim="000000",
                                               hair=0, weather=0, wear=0, carry=0, height=100))
        for person in PEOPLE:
            self.assertEqual(rows[person["id"] - 1]["model"], person["model"])
        counts = Counter(r["model"] for r in rows)
        self.assertEqual({m for m, n in counts.items() if n == 4}, {2, 22, 24})
        self.assertEqual(Counter(counts.values()), {4: 3, 14: 17, 15: 4})
        self.assertFalse(any(r["model"] in (2, 22, 24) for r in rows[250:]))

    def test_variants_differ_in_cloth_alone(self):
        variants = looks.build()[24:]
        self.assertEqual(len({(r["model"], r["main"]) for r in variants}), 286)
        self.assertEqual(len({(r["main"], r["layer"]) for r in variants}), 286)
        for key in ("hair", "weather", "wear", "height"):
            lo, hi = looks.RANGES[key]
            self.assertEqual({r[key] for r in variants}, set(range(lo, hi + 1)))
        self.assertEqual({r["id"] for r in variants if r["carry"]}, looks.WITHOUT_LOAD)
        self.assertTrue(looks.OPTIONAL_LOAD_MODELS)
        self.assertEqual({r["model"] for r in variants if r["carry"]}, looks.OPTIONAL_LOAD_MODELS)
        self.assertEqual({r["model"] for r in variants if not r["carry"]}, set(range(1, 25)))

    def test_coverage_counts_both_populations_by_cut(self):
        lines = list(looks.coverage(looks.build()))
        for kind, models in check.KINDS.items():
            line, = [line.split() for line in lines if line.startswith(kind)]
            self.assertEqual(int(line[1]), sum(p["kind"] == kind for p in PEOPLE))
            self.assertEqual(int(line[4]), sum(r["model"] in models for r in looks.build()[250:]))


class Broken(unittest.TestCase):
    def setUp(self):
        self.rows = looks.build()

    def reject(self, pattern, who, **fields):
        rows = self.rows.copy()
        rows[who - 1] = dict(rows[who - 1], **fields)
        with self.assertRaisesRegex(ValueError, pattern):
            looks.validate(rows, PEOPLE)

    def test_missing_duplicate_or_misordered_id(self):
        with self.assertRaisesRegex(ValueError, "310"):
            looks.validate(self.rows[:-1], PEOPLE)
        self.reject("wrong id", 310, id=309)
        self.rows[30], self.rows[31] = self.rows[31], self.rows[30]
        with self.assertRaisesRegex(ValueError, "wrong id"):
            looks.validate(self.rows, PEOPLE)

    def test_extra_or_missing_field(self):
        self.reject("unexpected fields", 25, note="extra")
        del self.rows[24]["trim"]
        self.reject("missing", 25)

    def test_no_coercion_or_bad_ranges(self):
        for key, (low, high) in {**looks.RANGES, "model": (1, 24)}.items():
            for bad in (False, float(low), str(low), None, low - 1, high + 1):
                with self.subTest(field=key, bad=bad):
                    self.reject(key, 25, **{key: bad})
        self.reject("integer", 1, id=True)
        self.reject("integer", 1, weather=False)

    def test_invalid_dyes(self):
        for field in ("main", "layer", "trim"):
            for bad in ("#aabbcc", "ABCDEF", "abcdg0", "abc", "1234567", "123456\n", 123456, None):
                with self.subTest(field=field, bad=bad):
                    self.reject("six lowercase", 25, **{field: bad})

    def test_original_sentinels(self):
        for key, bad in dict(model=2, main="000001", layer="010000", trim="ffffff", hair=1, weather=-1,
                             wear=1, carry=1, height=101).items():
            with self.subTest(field=key):
                self.reject("original appearance", 1, **{key: bad})

    def test_resident_source_and_visitor_distribution(self):
        with self.assertRaisesRegex(ValueError, "every resident"):
            looks.validate(self.rows, PEOPLE[:-1] + PEOPLE[:1])
        self.reject("resident's model", 25, model=12)  # Another shopkeeper still changes the person.
        self.reject("rare model", 251, model=22)
        self.reject("14 or 15", 253, model=1)

    def test_load_requires_a_proven_model(self):
        with patch.object(looks, "OPTIONAL_LOAD_MODELS", frozenset()):
            self.reject("remove a load", 25, carry=1)
        with patch.object(looks, "WITHOUT_LOAD", frozenset({1})):
            with self.assertRaisesRegex(ValueError, "only a variant"):
                looks.build()

    def test_main_dye_alone_must_differ_even_with_another_layer(self):
        first = self.rows[24]["main"]
        for dye in (first, f"{int(first, 16) + 1:06x}"):
            self.reject("25 and 80 .*too close", 80, main=dye, hair=3, height=97)

    def test_similar_fields_need_distinct_layers(self):
        one, two = self.rows[24], self.rows[61]
        gap = math.dist(looks.lab(one["main"]), looks.lab(two["main"]))
        self.assertTrue(12 <= gap < 22)
        self.reject("25 and 62 .*too close", 62, layer=one["layer"])

    def test_long_coats_cannot_rely_on_hidden_lining_at_night(self):
        # Rejected in the street. Petrol and pine are far enough apart in
        # daylight and their layers differ, but their borders also match.
        self.reject("49 and 156 .*lantern", 156, main="1c4234", layer="5d756e", trim="59282a")
        self.reject("46 and 56 .*lantern", 46, main="1c4234", layer="8e6851", trim="92856c")
        self.reject("31 and 278 .*lantern", 278, main="1c4234", layer="645330", trim="59282a")

    def test_a_markedly_different_border_can_separate_two_long_coats(self):
        # The inspector's lichen and rain-blue coats have opposite borders.
        first = dict(main="5d756e", trim="323b4e")
        self.assertTrue(looks.contrasts_at_night(first, dict(main="53748b", trim="ad9e8b")))
        self.assertFalse(looks.contrasts_at_night(first, dict(main="53748b", trim="323b4e")))

    def test_work_aprons_and_long_tunics_need_lantern_contrast(self):
        # Keep both sides of the rejected comparisons fixed when outfits move.
        for model, left, right in (
            (3, ("505a34", "5d756e", "a38480"), ("617559", "182a22", "947751")),
            (7, ("235f63", "20273c", "25282d"), ("104148", "8f634b", "36385b")),
            (8, ("83687b", "605743", "36385b"), ("776e69", "182a22", "173d5e")),
            (15, ("6f4b68", "25282d", "733b36"), ("794847", "20273c", "a38480")),
            (20, ("794847", "104148", "595050"), ("6a4a31", "a38480", "5d756e")),
        ):
            with self.subTest(model=model):
                rows = self.rows[:check.FIRST]
                for main, layer, trim in (left, right):
                    rows.append(dict(id=len(rows) + 1, model=model, main=main, layer=layer, trim=trim))
                with self.assertRaisesRegex(ValueError, "25 and 26 .*lantern"):
                    looks.check_colours(rows)

    def test_other_coats_rejected_in_the_city(self):
        for main, trim, other, edge in (("926367", "ad9e8b", "83687b", "9a9991"),   # rose and mauve
                                        ("45564b", "733b36", "3a3d22", "59282a"),   # smoke and olive
                                        ("595050", "59282a", "595368", "733b36")):  # ash and dusk
            with self.subTest(main=main, other=other):
                self.assertFalse(looks.contrasts_at_night(dict(main=main, trim=trim), dict(main=other, trim=edge)))

    def test_compare_to_real_originals_instead_of_black(self):
        self.reject("original main dye", 45, main="373e43")  # The pilot's smock.
        self.reject("2 and 231 .*too close", 231, main="235f63", layer="92856c")

    def test_palette_and_layer_limits(self):
        for dye in ("000000", "ffffff"):
            self.reject("midtone", 25, main=dye)
        self.reject("muted", 25, main="f04030")
        self.reject("muted", 25, trim="10aa99")
        self.reject("layer or trim", 25, layer=self.rows[24]["main"])
        self.reject("layer or trim", 25, trim=self.rows[24]["layer"])

    def test_no_shared_main_and_layer_even_across_cuts(self):
        one = self.rows[24]
        self.reject("reuse the same main and layer", 26, main=one["main"], layer=one["layer"], trim=one["trim"])

    def test_oversize_page(self):
        with self.assertRaisesRegex(ValueError, "64 KiB"):
            looks.encode(self.rows * 2)

    def test_check_rejects_drift_and_never_writes(self):
        self.rows[-1]["height"] = 101  # Still in range, but no longer the authored look.
        with patch.object(looks, "PAGE") as page, patch("sys.argv", ["looks", "--check"]):
            page.open.return_value = io.BytesIO(looks.encode(self.rows))
            with self.assertRaisesRegex(SystemExit, "stale"):
                looks.main()
            page.write_bytes.assert_not_called()


if __name__ == "__main__":
    unittest.main()
