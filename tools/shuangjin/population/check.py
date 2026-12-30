"""Proves the 250 residents of Shuangjin and their days against the NPC baseline and the furnished city. Offline.

  python -B -m tools.shuangjin.population.check            every rule, then where the beds are
  python -B -m tools.shuangjin.population.check --beds     write Beds.json again from the furnished rooms

Content/Data/Population is written by hand and by this check alone. The exit code is 1 if any record breaks a rule.
A walk is measured from the bed to the spot of work, through doors and over stairs (walk.py). The days are in days.py.
"""
from __future__ import annotations

import argparse
import json
import math
import re
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path

from tools.shuangjin.common import frame
from tools.shuangjin.population import days, walk

DATA = frame.ROOT / "Content/Data/Population"
CAST = frame.ROOT / "Content/Data/Residents.json"
DISTRICTS = ("D1", "D2", "D3", "D4", "D5", "D6")
RESIDENTS, VISITORS, FIRST = 250, 60, 24
NEAR, SHARE = 100., .9        # m on foot, and how many live that close
COPIES = 20.                  # m between two spots of work that share a model on one shift, days.py looks at each part
STAND = 15.                   # m between a first resident's workplace and the place where they stand today
MAX_BYTES = 64 * 1024
# The kinds and their models from "How people treat the hero". Kind and costume always agree.
KINDS = {"Labourer": (1, 2, 3, 6, 7, 19, 20), "Shopkeeper": (5, 8, 12, 13, 14, 21), "Official": (9, 10, 11),
         "Fighter": (15, 16), "Householder": (17, 18), "ShrineWatch": (22, 23, 24), "Den": (4,)}
STRIKING, FEW, MANY = (2, 22, 24), 4, 14
LODGINGS = ("Guesthouse", "Courier hostel", "Courier lodging", "Pilgrim lodge", "Grand Teahouse")
SHIFTS = ("Day", "Late", "Night")  # Late runs from the afternoon to midnight and meets Day
DEN = "D1-01"  # it works after midnight, as do the inns and these posts of models 11, 23 and 24
AWAKE = {11: "constable", 23: ("beacon keeper", "signal keeper"), 24: "watchman"}
USES = ("Resident", "Visitor", "Spare")
TIES = {"Friend": "Friend", "Quarrel": "Quarrel", "Owes": "Owed", "Owed": "Owes"}  # what the other one has to say
FIELDS = {"id": int, "name": str, "household": str, "bed": str, "workplace": str, "room": str, "post": str, "shift": str,
          "kind": str, "model": int, "frail": bool, "habit": str, "ties": list}  # and day, which days.py proves
PLACE = ({"id", "name", "district", "lot"}, {"id", "name", "district", "lot", "atCm"})
SLOW = re.compile(r"\bstick\b|\bbent back\b|\bslow steps?\b")  # how frailty shows
NAME, HABIT = re.compile(r"[A-Z][a-z]+ [A-Z][a-z]+"), re.compile(r"[A-Z][^.\n]{20,118}[^.\s]")


def load(folder=DATA):
    """(residents, workplaces, beds, haunts) as rows."""
    def rows(name):
        return json.loads((Path(folder) / name).read_text(encoding="utf-8"))["rows"]
    return [r for d in DISTRICTS for r in rows(f"Residents_{d}.json")], rows("Workplaces.json"), rows("Beds.json"), \
        rows("Haunts.json") if (Path(folder) / "Haunts.json").exists() else []


def together(one, two):
    """Do two shifts share hours?"""
    return (one == "Night") == (two == "Night")


@lru_cache(None)
def uses():
    return {lot["id"]: lot["use"] for lot in frame.load_city()["lots"]}


def post_of(row, places):
    return walk.spot(row["room"], tuple(places[row["workplace"]].get("atCm", ())))


def sound(tie):
    """Is this one resident's number and one known kind of tie, and nothing else?"""
    return isinstance(tie, dict) and {k: type(v) for k, v in tie.items()} == {"to": int, "type": str} and tie["type"] in TIES


def shape(rows):
    """Fields and values that need no other record."""
    out = []
    for row in rows:
        who = f"resident {row.get('id')}"
        if {k: type(v) for k, v in row.items() if k != "day"} != FIELDS:
            out.append(f"{who}: fields or types differ from {', '.join(FIELDS)}")
            continue
        out += [f"{who}: {text}" for wrong, text in (
            (not NAME.fullmatch(row["name"]), f"name {row['name']!r} is not a surname and a given name"),
            (not HABIT.fullmatch(row["habit"]), "the habit is not one short phrase without a full stop"),
            (not row["post"].strip(), "has no post"),
            (row["frail"] != bool(SLOW.search(row["habit"])), "frail people, and only they, have a stick, a bent back or a slow step"),
            (not all(map(sound, row["ties"])), "a tie is no Friend, Quarrel, Owes or Owed to a resident's number"),
            (row["shift"] not in SHIFTS, f"unknown shift {row['shift']}"),
            (row["model"] not in KINDS.get(row["kind"], ()), f"model {row['model']} is no {row['kind']}"),
            (row["id"] <= FIRST and row["model"] != row["id"], "the first 24 keep their own model"),
        ) if wrong]
    return out


def count(rows):
    """The whole list: how many, who is there twice, how often each model serves."""
    out = [] if sorted(r["id"] for r in rows) == list(range(1, RESIDENTS + 1)) else [f"the ids are not 1 to {RESIDENTS}"]
    for key in ("name", "habit", "bed"):
        out += [f"{key} {v!r} is used {n} times" for v, n in Counter(r[key].lower() for r in rows).items() if n > 1]
    models = Counter(r["model"] for r in rows)
    out += [f"model {m} serves {models[m]} people" for m in range(1, 25)
            if (models[m] != FEW if m in STRIKING else not 1 <= models[m] <= MANY)]
    return out


def homes(rows, beds):
    """A real bed for everyone, in the house of their household, and none that is kept for a visitor."""
    known, out = {b["id"]: b for b in beds}, []
    for row in rows:
        bed = known.get(row["bed"])
        if bed is None:
            out.append(f"resident {row['id']}: there is no bed {row['bed']}")
        elif bed["lot"] != row["household"]:
            out.append(f"resident {row['id']}: the bed stands in {bed['lot']} and the household is {row['household']}")
        elif bed["use"] != "Resident":
            out.append(f"resident {row['id']}: bed {row['bed']} is marked {bed['use']}")
    taken = {r["bed"] for r in rows}
    return out + [f"bed {b['id']} is marked Resident and nobody sleeps there" for b in beds
                  if b["use"] == "Resident" and b["id"] not in taken]


def lodging(beds):
    """The bed list is the furnished city, and 60 visitors have a bed under a roof that takes guests."""
    real = {k: (b["lot"], b["room"], b["type"], b["atCm"]) for k, b in walk.beds().items()}
    out = [] if {b["id"]: (b["lot"], b["room"], b["type"], b["atCm"]) for b in beds} == real and len(beds) == len(real) \
        else ["Beds.json is not the furnished city, run --beds"]
    out += [f"bed {b['id']} is marked {b['use']}" for b in beds if b["use"] not in USES]
    guests = [b for b in beds if b["use"] == "Visitor"]
    if len(guests) != VISITORS:
        out.append(f"{len(guests)} beds are kept for {VISITORS} visitors")
    return out + [f"bed {b['id']} for a visitor is no lodging" for b in guests if uses().get(b["lot"]) not in LODGINGS]


def awake(row, lot):
    """May this person work at night? "Their day" names the few who do."""
    return row["post"].endswith(AWAKE.get(row["model"], "\n")) or lot == DEN or uses().get(lot) in LODGINGS


def sites(rows, places):
    """Every workplace is listed once, is a building or a reachable spot outdoors, and has somebody who works there."""
    out, staffed = [f"workplace {k} is listed {n} times" for k, n in Counter(p.get("id") for p in places).items() if n > 1], \
        {r["workplace"] for r in rows}
    for place in places:
        if set(place) not in PLACE or bool(place["lot"]) == ("atCm" in place) or place["district"] not in DISTRICTS \
                or not place["id"].startswith(place["district"] + "-") \
                or place["lot"] not in ("", place["id"]) or place["lot"] and place["lot"] not in uses():
            out.append(f"workplace {place.get('id')} is neither a building nor a spot outdoors in its own district")
        elif place["id"] not in staffed:
            out.append(f"nobody works at {place['id']}")
        elif "atCm" in place:
            try:
                walk.spot("", tuple(place["atCm"]))
            except (TypeError, ValueError) as wrong:
                out.append(f"workplace {place['id']}: {wrong}")
    return out


def work(rows, places):
    """Everybody works at a listed place, in a room that belongs to it, and nearly all of them by day."""
    out, where = sites(rows, places), {p.get("id"): p for p in places}
    if out:
        return out
    for row in rows:
        place = where.get(row["workplace"])
        if place is None:
            out.append(f"resident {row['id']}: there is no workplace {row['workplace']}")
        elif row["room"] not in ([r["id"] for r in walk.rooms()[place["lot"]]["rooms"]] if place["lot"] else [""]):
            out.append(f"resident {row['id']}: room {row['room']!r} does not belong to {place['id']}")
        elif row["shift"] == "Night" and not awake(row, place["lot"]):
            out.append(f"resident {row['id']}: a {row['post']} sleeps at night")
    return out


def ties(rows):
    """One to three each, known to both sides, beyond the household and the workplace, never between copies."""
    people, out = {r["id"]: r for r in rows}, []
    for row in rows:
        to = [t["to"] for t in row["ties"]]
        if not 1 <= len(to) <= 3 or len(set(to)) != len(to):
            out.append(f"resident {row['id']}: {len(to)} ties")
        for tie in row["ties"]:
            other = people.get(tie["to"])
            if other is None or {"to": row["id"], "type": TIES[tie["type"]]} not in other["ties"]:
                out.append(f"resident {row['id']}: the tie to {tie['to']} is not returned")
            elif any(other[k] == row[k] for k in ("household", "workplace", "model")):
                out.append(f"resident {row['id']}: {tie['to']} shares the household, the workplace or the model")
    return out


def copies(rows, places):
    """No household and no shift with one model twice, and copies at work keep their distance."""
    out, by = [], defaultdict(list)
    for row in rows:
        by[row["model"]].append(row)
    for model, same in sorted(by.items()):
        for i, one in enumerate(same):
            for two in same[i + 1:]:
                pair = f"residents {one['id']} and {two['id']} share model {model}"
                if one["household"] == two["household"]:
                    out.append(f"{pair} and a household")
                if not together(one["shift"], two["shift"]):
                    continue
                if one["workplace"] == two["workplace"]:
                    out.append(f"{pair} and a work shift")
                elif (gap := math.dist(post_of(one, places).at, post_of(two, places).at)) < COPIES:
                    out.append(f"{pair} and work {gap:.0f} m apart")
    return out


def walks(rows, places):
    """id -> metres on foot from bed to work."""
    return {r["id"]: walk.city().metres(walk.city().node_bed(r["bed"]), post_of(r, places)) for r in rows}


def near(rows, places):
    """Nine in ten live close to their work, and everyone can reach home, work and friends."""
    far, out = walks(rows, places), []
    out += [f"resident {k}: no way to work" for k, m in far.items() if not math.isfinite(m)]
    close = sum(m <= NEAR for m in far.values())
    if close < SHARE * len(rows):
        out.append(f"only {close} of {len(rows)} live within {NEAR:.0f} m of their work")
    people = {r["id"]: walk.city().node_bed(r["bed"]) for r in rows}
    return out + [f"resident {r['id']}: no way to {t['to']}" for r in rows for t in r["ties"] if t["to"] > r["id"]
                  and not math.isfinite(walk.city().metres(people[r["id"]], people.get(t["to"], people[r["id"]])))]


def first(rows, places):
    """The 24 who already stand in the city work where they stand."""
    people, out = {r["id"]: r for r in rows}, []
    for actor in json.loads(CAST.read_text(encoding="utf-8"))["residents"]:
        x, y, z = actor["feetCm"]
        gap = math.dist(frame.plan(x, y, z), post_of(people[actor["id"]], places).at)
        if gap > STAND:
            out.append(f"resident {actor['id']}: works {gap:.0f} m from where {actor['key']} stands")
    return out


def faults(rows, places, beds, haunts):
    """Every broken rule in plain words. Distances wait until every record points at something real."""
    out = shape(rows)
    if out:
        return out
    out, where = count(rows) + homes(rows, beds) + work(rows, places), {p["id"]: p for p in places}
    soft = lodging(beds) + ties(rows)
    return out + soft if out else soft + copies(rows, where) + near(rows, where) + first(rows, where) \
        + days.faults(rows, where, haunts)


def pages(folder=DATA):
    """Every file stays inside the bounds of game data and holds its own district."""
    out = []
    for path in sorted(Path(folder).glob("*.json")):
        page = json.loads(path.read_text(encoding="utf-8"))
        if path.stat().st_size > MAX_BYTES or page.get("schemaVersion") != 1:
            out.append(f"{path.name} is over {MAX_BYTES} bytes or has no schemaVersion 1")
        if path.stem.startswith("Residents_"):
            out += [f"{path.name}: resident {r['id']} lives elsewhere" for r in page["rows"] if r["household"][:2] != path.stem[-2:]]
    return out


def supply(rows, places, beds):
    """Per district: people who work there, private beds, beds in lodgings, and who sleeps in them."""
    out = []
    for d in DISTRICTS:
        here = [b for b in beds if b["id"].startswith(d)]
        guest = [b for b in here if uses()[b["lot"]] in LODGINGS]
        out.append({"district": d, "work": sum(places[r["workplace"]]["district"] == d for r in rows),
                    "live": sum(r["bed"].startswith(d) for r in rows), "private": len(here) - len(guest), "lodging": len(guest),
                    "visitors": sum(b["use"] == "Visitor" for b in here), "spare": sum(b["use"] == "Spare" for b in here)})
    return out


def write(path, rows):
    """One record a line, so that a change reads as one line."""
    text = ",\n".join(json.dumps(r, ensure_ascii=False) for r in rows)
    Path(path).write_text(f'{{"schemaVersion": 1, "rows": [\n{text}\n]}}\n', encoding="utf-8", newline="\n")


def refresh():
    """Beds.json from the furnished rooms. A bed keeps the use it had."""
    rows, _, old, _ = load()
    use = {b["id"]: b["use"] for b in old if b["use"] == "Visitor"} | {r["bed"]: "Resident" for r in rows}
    write(DATA / "Beds.json", [{"id": k, "lot": b["lot"], "room": b["room"], "type": b["type"], "atCm": b["atCm"],
                                "use": use.get(k, "Spare")} for k, b in sorted(walk.beds().items())])


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--beds", action="store_true")
    if parser.parse_args().beds:
        refresh()
    rows, places, beds, haunts = load()
    wrong = pages() + faults(rows, places, beds, haunts)
    print("\n".join(wrong) or f"{len(rows)} residents keep every rule")
    if wrong:
        return 1
    where = {p["id"]: p for p in places}
    far = sorted(walks(rows, where).values())
    print(f"{sum(m <= NEAR for m in far)} live within {NEAR:.0f} m of work on foot, half within {far[len(far) // 2]:.0f} m, "
          f"the furthest {far[-1]:.0f} m. {sum(r['frail'] for r in rows)} are frail")
    usual = days.habitual(rows, days.ready(rows, where, haunts)[0])
    print(f"{len(haunts)} haunts. {sum(m <= NEAR for _, m in usual)} of {len(usual)} habitual walks are at most {NEAR:.0f} m")
    print("      work  live  private  lodging  visitors  spare")
    for q in supply(rows, where, beds):
        print("{district}  {work:6d}{live:6d}{private:9d}{lodging:9d}{visitors:10d}{spare:7d}".format(**q))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
