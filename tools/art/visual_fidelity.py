"""Measure display-referred images for the grounded lighting study. Never writes images."""
import argparse
import hashlib
import json
import math
import re
from itertools import combinations
from pathlib import Path

import numpy as np
from PIL import Image

BASE = Path(__file__).resolve().parents[2] / "docs/references/visual-fidelity"
CATALOGUE = BASE / "measurements.js"
SOURCES = [
    ("field", "Goldrice  /  Low sun", "field.webp"),
    ("street", "Shuangjin  /  Rain street", "street.webp"),
    ("dawn", "Wharf at dawn", "../../reviews/v0.2.15-shuangjin-hillside/playtests/PT-08-dawn.jpg"),
    ("dusk", "Lantern Street at dusk", "../../reviews/v0.2.15-shuangjin-hillside/playtests/PT-08-dusk-lantern-street.jpg"),
    ("canal", "Canal in rain", "../../reviews/v0.2.15-shuangjin-hillside/playtests/PT-09-rain.jpg"),
    ("shelter", "Under cover", "../../reviews/v0.2.15-shuangjin-hillside/playtests/PT-19-rain-threshold-dry.jpg"),
    ("mist", "Canal mist", "../../reviews/v0.2.15-shuangjin-hillside/playtests/PT-09-mist.jpg"),
    ("tea", "Grand Teahouse", "../../reviews/v0.2.15-shuangjin-hillside/playtests/PT-03-d4-teahouse.jpg"),
    ("cliff", "Headland in rain", "../../reviews/v0.2.15-shuangjin-hillside/playtests/PT-09-d6-seacliff-rain.jpg"),
    ("pavilion", "Pavilion in rain", "../../reviews/v0.2.15-shuangjin-hillside/playtests/PT-19-d2-pavilion-rain.jpg"),
]
DIGEST = {
    "field": "d0944ce3ae4a1728f10d3e0c12ebf7079671154d91a991333f83e1361f9daaca",
    "street": "7eaccbd598d74715569f482f1b2a5165670039d92043519c898d692552451952",
}
# Pin just the two analytical records for checkouts without private WebPs.
RECORD_DIGEST = {
    "field": "8f9450b4a9d071ba392c47e498beead6dad056a2d5ec6c92c4794507bd38f036",
    "street": "9de5abfae80ea48d7f3184a6d0a450e394bacb3bc65647cfb56ef01b6be4822c",
}
BOXES = {
    "field": {
        "figure": [297, 245, 353, 334],
        "near": [699, 434, 835, 511],
        "middle": [594, 300, 667, 329],
        "far": [467, 244, 504, 263],
        "sky": [467, 210, 504, 223],
        "path": [400, 359, 537, 408],
        "mark": [689, 208, 708, 240],
        "back": [717, 202, 735, 229],
    },
    "street": {
        "figure": [815, 656, 876, 808],
        "near": [2330, 390, 2494, 532],
        "middle": [1211, 655, 1368, 761],
        "far": [1005, 272, 1046, 338],
        "sky": [1093, 45, 1240, 156],
        "path": [1170, 850, 1643, 1022],
        "mark": [2201, 455, 2224, 478],
        "back": [2255, 459, 2278, 482],
    }
}


def measure(path, boxes):
    with Image.open(path) as src:
        opaque = src.mode == "RGB" and "transparency" not in src.info
        if src.mode == "RGBA":
            opaque = src.getextrema()[3] == (255, 255)
        if not opaque or getattr(src, "is_animated", False):
            raise ValueError("Use a single opaque RGB image, SDR sRGB")
        rgb = np.asarray(src, dtype=np.int32)[:, :, :3]
    h, w, _ = rgb.shape
    r, g, b = rgb.transpose(2, 0, 1)
    y = (2126*r + 7152*g + 722*b + 5000) // 10000
    stats = {"size": [w, h], "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
    stats["quantiles"] = np.percentile(y, [5, 50, 95, 99], method="nearest").tolist()
    stats["hist"] = np.bincount(y.ravel() // 8, minlength=32).tolist()
    stats["black"] = round(float((y <= 5).mean()) * 100, 4)
    stats["white"] = round(float((y >= 250).mean()) * 100, 4)
    stats["samples"] = {}
    for key, box in boxes.items():
        x, t, u, v = box
        if not all(type(i) is int for i in box) or not (0 <= x < u <= w and 0 <= t < v <= h):
            raise ValueError(f"Invalid {key} rectangle for {w} x {h}")
        patch = y[t:v, x:u]
        stats["samples"][key] = {
            "box": box,
            "rgb": np.percentile(rgb[t:v, x:u], 50, axis=(0, 1), method="nearest").tolist(),
            "y": np.percentile(patch, [10, 50, 90], method="nearest").tolist(),
        }
    return stats


def diagnostics(data):
    """Descriptive differences only. Even an arrangement of flat colors can match them."""
    samples = data["samples"]
    y = {k: v["y"][1] for k, v in samples.items()}
    return {
        "middle_minus_near": y["middle"] - y["near"],
        "ridge_minus_middle": y["far"] - y["middle"],
        "sky_minus_ridge": y["sky"] - y["far"],
        "ground_minus_figure": y["path"] - y["figure"],
        "ground_p90_p10": samples["path"]["y"][2] - samples["path"]["y"][0],
        "mark_minus_surround": y["mark"] - y["back"],
        "mark_rgb_minus_surround": [a - b for a, b in zip(samples["mark"]["rgb"], samples["back"]["rgb"])],
    }


def validate_boxes(mode, boxes):
    if not isinstance(boxes, dict) or set(boxes) != set(BOXES[mode]):
        raise ValueError(f"Expected {mode} boxes: {', '.join(BOXES[mode])}")
    for key, rect in boxes.items():
        if not isinstance(rect, list) or len(rect) != 4 or not all(type(n) is int for n in rect):
            raise ValueError(f"Invalid {key} coordinates")
        x, y, u, v = rect
        if not (0 <= x < u <= 2560 and 0 <= y < v <= 1440 and min(u - x, v - y) >= 8):
            raise ValueError(f"Invalid {key} bounds or smaller than 8 x 8 pixels")
    for a, b in combinations(boxes, 2):
        x, y, u, v = boxes[a]
        left, top, right, bottom = boxes[b]
        if x < right and u > left and y < bottom and v > top:
            raise ValueError(f"Overlapping samples: {a}, {b}")


def validate_record(record, digest):
    if record["sha256"] != digest or record["preset"] != "Epic":
        raise ValueError("Capture record must match this Epic PNG")
    if not re.fullmatch("[a-fA-F0-9]{40}", record["build"]):
        raise ValueError("Expected full build SHA")
    for key in ("mapRevision", "view"):
        if not isinstance(record[key], str) or not record[key].strip():
            raise ValueError(f"Missing {key}")
    camera = record["camera"]
    if not isinstance(camera, list) or len(camera) != 6:
        raise ValueError("Expected six camera coordinates")
    values = camera + [record[k] for k in ("fov", "ev100", "sunSimDeg", "sunRenderedDeg", "wetness", "puddle")]
    if not all(type(n) in (int, float) and math.isfinite(n) for n in values):
        raise ValueError("Capture settings must be finite numbers")
    if not 0 < record["fov"] < 180 or max(abs(record[k]) for k in ("sunSimDeg", "sunRenderedDeg")) > 90:
        raise ValueError("Invalid field of view or sun elevation")
    if not all(0 <= record[k] <= 1 for k in ("wetness", "puddle")):
        raise ValueError("Expected normalized surface values")


def reference_record(key):
    text = CATALOGUE.read_text(encoding="utf8")
    record = json.loads(text.removeprefix("const frames = ").strip().removesuffix(";"))[key]
    digest = hashlib.sha256(json.dumps(record, sort_keys=True).encode()).hexdigest()
    if digest != RECORD_DIGEST[key] or record["sha256"] != DIGEST[key]:
        raise ValueError(f"Unexpected {key} measurements")
    if {role: s["box"] for role, s in record["samples"].items()} != BOXES[key]:
        raise ValueError(f"Stale {key} sample positions")
    return record


def catalogue(require_originals=False):
    frames = {}
    for key, name, path in SOURCES:
        if key in DIGEST and not require_originals:
            record = reference_record(key)
            if not (BASE / path).is_file():
                frames[key] = record
                continue
        stats = measure(BASE / path, BOXES.get(key, {}))
        if key in DIGEST:
            if stats["sha256"] != DIGEST[key]:
                raise ValueError(f"{key} source differs from owner's file")
            stats["diagnostics"] = diagnostics(stats)
        frames[key] = {"name": name, "src": path, **stats}
    return "const frames = " + json.dumps(frames, indent=2) + ";\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--write", action="store_true", help="Regenerate the reference board data")
    group.add_argument("--check", action="store_true", help="Verify all sources and stats")
    group.add_argument("--evaluate", nargs=4, metavar=("MODE", "PNG", "BOXES", "RECORD"))
    args = parser.parse_args()
    if args.evaluate:
        mode, path, sidecar, record_path = args.evaluate
        if mode not in BOXES:
            parser.error("MODE must be field or street")
        doc = json.loads(Path(sidecar).read_text(encoding="utf-8-sig"))
        boxes = doc["boxes"]
        if doc["mode"] != mode:
            parser.error("Wrong reference for this sidecar")
        validate_boxes(mode, boxes)
        record = json.loads(Path(record_path).read_text(encoding="utf-8-sig"))
        with Image.open(path) as src:
            if src.format != "PNG" or src.size != (2560, 1440):
                parser.error("Use the original 2560 x 1440 Epic SDR PNG")
        data = measure(Path(path), boxes)
        if doc["sha256"] != data["sha256"]:
            parser.error("Sidecar is for a different capture")
        validate_record(record, data["sha256"])
        print(json.dumps({"mode": mode, "capture": record, "diagnostics": diagnostics(data),
                          "image": data}, indent=2, allow_nan=False))
        return 0
    content = catalogue(require_originals=args.write)
    if args.write:
        CATALOGUE.write_text(content, encoding="utf8", newline="\n")
    elif content != CATALOGUE.read_text(encoding="utf8"):
        parser.error("Stale measurements. Inspect the source change before --write.")
    originals = sum((BASE / path).is_file() for key, _, path in SOURCES if key in DIGEST)
    print(f"Checked {len(SOURCES) - len(DIGEST)} archived captures and two reference records. "
          f"Remeasured {originals} local reference images.")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, ValueError, KeyError, TypeError, OverflowError) as exc:
        raise SystemExit(f"Invalid evidence: {exc}") from exc
