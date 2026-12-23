"""Verify the v0.2.18 proposal against a prepared Shuangjin survey source tree."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys

HERE = Path(__file__).resolve().parent
VERSION = "v0.2.18"
REPO = HERE.parents[3]
SPEC = REPO / "docs" / "specs" / VERSION


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def require(condition, message):
    if not condition:
        raise ValueError(message)


def check_links():
    for base in (HERE.parent, SPEC):
        for page in base.rglob("*"):
            if page.suffix not in (".md", ".html"):
                continue
            text = page.read_text(encoding="utf-8")
            links = re.findall(r'\]\(([^)]+)\)' if page.suffix == ".md" else r'(?:src|href)="([^"]+)"', text)
            for link in links:
                part = link.split("#")[0]
                if part and not part.startswith(("https:", "http:")) and "'" not in part:
                    require((page.parent / part).is_file(), f"{page.name} missing {part}")
            if page.suffix == ".html":
                require(not re.search(r'<(?:script|link|img)\b[^>]*(?:src|href)="https?://|\bfetch\s*\(', text), page)
                for script in re.findall(r"<script>(.*?)</script>", text, re.S):
                    subprocess.run(["node", "--check"], input=script.encode(), check=True)


def check_census(source, manifest):
    """Check the released page data directly, including records outside the six designs."""
    expected = {"Lots": 459, "Spaces": 869, "Stalls": 298, "Scenes": 260,
                "Connectives": 139, "Berths": 84}
    tables = {}
    for kind, count in expected.items():
        pages = (source / "Content/Data").glob(f"SJ_{kind}_D*.json")
        items = [r for page in pages for r in read(page)["rows"]]
        tables[kind] = {r["id"]: r for r in items}
        require(len(items) == len(tables[kind]) == count, f"{kind} census or duplicate ID")
    lots = tables["Lots"]
    buildings = {k for k, row in lots.items() if row["kind"] != "OpenAir"}
    rooms = {k for k, row in tables["Spaces"].items() if row["buildingId"] != "LM_HarborShrine"}
    retail = 0
    for district in manifest["districts"]:
        plan, design = (read(SPEC / district[k]) for k in ("plan", "design"))
        routes = plan["routes"]
        for key in plan["original"]:
            buildings.remove(key)
            require(routes[lots[key]["streetLinkId"]] in plan["zones"], key)
        for key in design["rooms"] | design["upperRooms"]:
            rooms.remove(key)
            lot = tables["Spaces"][key]["buildingId"]
            require(lot in plan["original"], key)
            if key in design["rooms"] and lots[lot]["kind"] == "Modular":
                retail += design["rooms"][key]["profile"] == "retail"
        for category in ("Stalls", "Scenes"):
            for key, row in tables[category].items():
                if key.startswith(("STL_" + plan["area"] + "_", "SCN_" + plan["area"] + "_")):
                    require(key in design["places"] or row["linkId"] in routes, key)
    require(not buildings and not rooms and retail == 105, "Unassigned buildings, rooms or retail drift")
    product = (SPEC.parent / f"{VERSION}.md").read_text(encoding="utf-8")
    tech = (SPEC / manifest["technicalSpec"]).read_text(encoding="utf-8")
    for page in (product, tech):
        require(set(re.findall(r"(\d+) berths", page)) == {str(expected["Berths"])}, "Berth count in spec")
    print("Census PASS", expected, "modular retail", retail)


def check_schedule(manifest):
    """Require one DAG, all earlier wave barriers and one craft owner per zone."""
    spec = (SPEC / manifest["technicalSpec"]).read_text(encoding="utf-8")
    require(manifest["baseline"] in spec, "Survey and implementation pins differ")
    table = spec.split("## Implementation Tickets", 1)[1].split("### Execution Plan", 1)[0]
    rows = {}
    for line in table.splitlines():
        if not line.startswith("| ARCH-"):
            continue
        key, title, owner, scope, deps, _, _ = (cell.strip() for cell in line.strip("|").split("|"))
        require(key not in rows and owner in ("Implementer", "Technical Artist"), key)
        rows[key] = (title, scope, set() if deps == "None" else set(deps.split(", ")))
    waves = manifest["waves"]
    require(list(waves) == ["foundation", "architecture", "craft", "microdetail",
                            "weathering", "integration", "acceptance"], "Wave order")
    assigned = [key for group in waves.values() for key in group]
    require(len(assigned) == len(set(assigned)) and set(assigned) == set(rows), "Ticket coverage")
    earlier, ancestors = set(), {}
    for name, group in waves.items():
        require(group, name)
        for key in group:
            deps = rows[key][2]
            require(deps <= ancestors.keys(), f"Missing or circular dependency at {key}")
            ancestors[key] = deps.union(*(ancestors[d] for d in deps))
            require(earlier <= ancestors[key], f"Missing wave dependency at {key}")
        earlier.update(group)
    craft = set()
    for district in manifest["districts"]:
        area = district["area"]
        mapping = district["craftTickets"]
        require(mapping.keys() == district["zoneOwners"].keys(), area)
        for zone, key in mapping.items():
            title, scope, _ = rows[key]
            require(key not in craft and title == f"Craft {area} {zone}", key)
            require(district["zoneOwners"][zone] in scope, f"{key} zone owner")
            craft.add(key)
    require(craft == set(waves["craft"]), "Zone coverage")
    print("Schedule PASS", len(rows), "tickets,", len(waves), "waves,", len(craft), "craft owners")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=REPO, help="Prepared tree with current layout and object library")
    source = parser.parse_args().source.resolve()
    city = source / "tools" / "city"
    sys.path.insert(0, str(city))
    from build_proposal_viewer import verify_viewer

    manifest = read(SPEC / f"{VERSION}-city.json")
    districts = manifest["districts"]
    require([d["area"] for d in districts] == [f"D{i}" for i in range(1, 7)], "District order or membership")
    require(manifest["relationships"] == read(source / "docs/references/shuangjin-city-life.json")["relationships"], "Relationship drift")
    require(manifest["walks"].keys() == manifest["relationships"].keys(), "Missing paired walk")
    check_schedule(manifest)
    check_census(source, manifest)
    check_links()
    subprocess.run([sys.executable, "-B", "quality-gates/run_gates.py", "product-spec", "art-inventory",
                    "--spec", str(SPEC.parent / f"{VERSION}.md")], cwd=REPO, check=True)
    objects = read(source / "docs/references/shuangjin-object-library.json")["objects"]
    for stem, definition in read(HERE / "fittings.json")["objects"].items():
        require(objects.get(stem) == definition, f"Refresh the source survey catalog for {stem}")
    designs = {}
    lots, routes, rooms = set(), set(), set()
    total = zones = 0
    for row in districts:
        area = row["area"]
        plan_path = SPEC / row["plan"]
        plan = read(plan_path)
        design = read(SPEC / row["design"])
        designs[area] = design
        require(plan["area"] == design["area"] == area and plan["design"] == row["design"], area)
        require(plan["scopeMode"] == "district" and plan["tickets"] == manifest["waves"], area)
        require(plan["exceptionDispositions"] == row["dispositions"], f"{area} issue drift")
        require(row["zoneOwners"] == {k: z["owner"] for k, z in plan["zones"].items()}, f"{area} owners")
        require((SPEC / row["dossier"]).is_file(), row["dossier"])
        zones += len(plan["zones"])
        for seen, entries in [(lots, plan["original"]), (routes, plan["routes"]),
                              (rooms, design["rooms"]), (rooms, design["upperRooms"])]:
            require(seen.isdisjoint(entries), f"{area} duplicate assignments")
            seen.update(entries)
        viewer = (SPEC / row["viewer"]).resolve().parent
        result = verify_viewer(viewer)
        require(result["pass"] and result["jsSyntax"] == "PASS" and not result["cdnDeps"], result)
        views = design["previews"]["views"]
        require(len(views) == row["previewCount"], area)
        gallery = (viewer / "after.html").read_text(encoding="utf-8")
        for key, view in views.items():
            picture = (SPEC / view["image"]).resolve()
            require(picture == viewer / "images/after" / f"{key}.jpg" and json.dumps(key) in gallery, key)
            require(hashlib.sha256(picture.read_bytes()).hexdigest() == view["sha256"], picture)
        total += len(views)
        print(area, "VIEWER_VERIFY=PASS", result["mediaVerified"], "map images,", len(views), "previews", flush=True)
        for stage in ("plan", "technical"):
            subprocess.run([sys.executable, "-B", str(city / "district_review.py"), stage,
                            "--plan", str(plan_path), "--evidence",
                            f"Saved/Previews/develop-shuangjin-{area.lower()}/district"],
                           cwd=source, check=True)
    for key, walk in manifest["walks"].items():
        require([s["area"] for s in walk["stops"]] == manifest["relationships"][key][:2], key)
        for stop in walk["stops"]:
            design = designs[stop["area"]]
            activity = design["activities"][stop["zone"]]
            require(all(stop[k] == activity[k] for k in ("route", "workAt")), key)
            require(stop["camera"] in design["previews"]["views"], key)
    models = manifest["newObjects"]
    require(len(manifest["walks"]) == 8, "Expected eight paired walks")
    expected = {a: {} for a in designs}
    for stem, model in models.items():
        if model.get("category") in ("street", "wall"):
            for fmt in ("glb", "jpg"):
                file = HERE / "studies" / (stem + "." + fmt)
                require(hashlib.sha256(file.read_bytes()).hexdigest() == model["checksums"][fmt], file)
            area = model["area"]
            expected[area][stem] = model["definition"]
            design = designs[area]
            group = design["places"] if model["category"] == "street" else design["rooms"] | design["upperRooms"]
            used = sorted(k for k, v in group.items() if any(t["object"] == stem for t in v.get("items", [])))
            require(used and used == model["placements"], stem)
            continue
        route = manifest["walks"][model["relationship"]]
        require(route["model"] == stem, stem)
        require([s["area"] for s in model["placements"]] == [s["area"] for s in route["stops"]], stem)
        for fmt in ("glb", "jpg"):
            file = HERE / "studies" / (stem + "." + fmt)
            require(hashlib.sha256(file.read_bytes()).hexdigest() == model["checksums"][fmt], file)
        for spot in model["placements"]:
            area = spot["area"]
            design = designs[area]
            expected[area][stem] = model["definition"]
            items = design["rooms"][spot["room"]]["items"]
            matches = [it for it in items if it["object"] == stem]
            require(len(matches) == 1 and matches[0]["mount"] == "on:" + spot["support"]
                    and matches[0]["at"] == spot["offset"], stem)
            require(spot["camera"] in design["previews"]["views"], spot["room"])
    for area, design in designs.items():
        require(design["newObjects"] == expected[area], area + " model definition drift")
    counts = len(lots), len(routes), len(rooms), zones, total
    require(counts[:4] == (454, 80, 864, 19), counts)
    require(total == sum(row["previewCount"] for row in districts), counts)
    inventory = manifest["additions"]
    require(len(models) == inventory["models"], "Model inventory")
    require(sum(len(d.get("planting", {})) for d in designs.values()) == inventory["planting"], "Planting count")
    require(sum(len(d["life"]) for d in designs.values()) == inventory["effects"], "Effect count")
    for category in ("street", "wall"):
        require(sum(len(m["placements"]) for m in models.values() if m.get("category") == category)
                == inventory[category], category)
    print("Shuangjin review inventory PASS", counts, "with eight paired walks and additions", inventory, "")


if __name__ == "__main__":
    main()
