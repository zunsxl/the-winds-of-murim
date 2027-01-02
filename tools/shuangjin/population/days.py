"""Proves the seven parts of every resident's day and the places where they spend it. Offline, called by check.py.

  python -B -m tools.shuangjin.population.days --near 26    what lies near resident 26, and in which parts they can go there

A part of a day is a list of entries: the habit first, then what the person does instead on some days.
  Bed, Home, Work    their own bed, household and post
  @57                the home of resident 57
  any other          a row of Haunts.json
Whoever is at home, or visits somebody, is measured at the bed. That errs on the long side, as walk.py does.
"""
from __future__ import annotations

import argparse
import math
import re
from collections import Counter, defaultdict
from functools import lru_cache
from typing import NamedTuple

from tools.shuangjin.population import walk

SECONDS = {"dawn": 180, "morning": 360, "midday": 180, "afternoon": 450, "dusk": 180, "evening": 360, "night": 450}
PARTS = tuple(SECONDS)
PACE, SLACK = 1.4, 60         # m/s, and the seconds lost if somebody leaves late and then early
NEAR, SHARE = 100., .9        # m on foot, and how many of the habitual walks are that short
COPIES = 20.                  # m between two people with one model, as at work
OPTIONS, CHANGES = 4, 4       # entries in one part at most, and parts with an alternative at least
OWN = ("Bed", "Home", "Work")
# What each shift fixes. True: no alternatives. Bed appears only where it stands here.
FRAME = {
    "Day": {"dawn": ("Home", False), "morning": ("Work", False), "afternoon": ("Work", False), "night": ("Bed", True)},
    "Late": {"dawn": ("Bed", True), "morning": ("Home", False), "afternoon": ("Work", False), "dusk": ("Work", False),
             "evening": ("Work", False), "night": ("Bed", True)},
    "Night": {"morning": ("Bed", True), "midday": ("Bed", True), "afternoon": ("Home", False), "night": ("Work", True)},
}
# Parts at work, and how many of them may have an alternative. The post stays the place to find somebody.
STEADY = {"Day": (("morning", "afternoon"), 1), "Late": (("afternoon", "dusk", "evening"), 2), "Night": ((), 0)}
INDOORS = {"id": str, "name": str, "district": str, "lot": str, "open": list, "does": str}
OUTDOORS = {**INDOORS, "atCm": list}
SELLER = re.compile(r"\b(buy|barter|bargain|haggle|order|hire|pay)s?\b", re.I)  # outdoors this needs somebody at their post
SPOT, DOES = re.compile(r"D[1-6]-\w{1,61}"), re.compile(r"[A-Z][^.\n]{8,118}[^.\s]")


class Stop(NamedTuple):
    entry: str
    place: str        # the place id the game uses
    house: str        # the lot, or the spot outdoors
    node: walk.Node

    @property
    def away(self):
        """On a haunt or a visit?"""
        return self.entry not in OWN

    @property
    def private(self):
        return self.entry in ("Bed", "Home") or self.entry.startswith("@")


def close(a, b):
    """Would two people be together, or in each other's sight? Nobody looks into two homes at once."""
    return a.house == b.house or not (a.private or b.private) and math.dist(a.node.at, b.node.at) < COPIES


def limit(part, away=False):
    """Metres that somebody can walk into this part. An evening out ends no further from bed than a midday would."""
    return (SECONDS["midday" if away and part == "night" else part] - SLACK) * PACE


def after(part):
    return PARTS[(PARTS.index(part) + 1) % len(PARTS)]


@lru_cache(None)
def _metres(a, b):
    return walk.city().metres(a, b)


def metres(one, two):
    """On foot between two stops, the same both ways. Posts are never the start, which keeps the searches few."""
    a, b = sorted((one, two), key=lambda s: (s.entry == "Work", s.node))
    return 0. if a.node == b.node else _metres(a.node, b.node)


def place_fault(haunt, places):
    """What is wrong with one row of Haunts.json by itself, or nothing."""
    kinds = {k: type(v) for k, v in haunt.items()}
    if kinds not in (INDOORS, OUTDOORS) or bool(haunt["lot"]) == ("atCm" in haunt):
        return "is neither a room with its lot nor a spot outdoors with atCm"
    if not haunt["open"] or haunt["open"] != [p for p in PARTS if p in haunt["open"]]:
        return f"open is not a list of parts in the order {', '.join(PARTS)}"
    if not haunt["name"].strip() or not DOES.fullmatch(haunt["does"]):
        return "has no name, or does is not one short phrase without a full stop"
    if not haunt["id"].startswith(haunt["district"] + "-") or not SPOT.fullmatch(haunt["id"]):
        return f"has an id that does not lie in {haunt['district']}, or is over 64 characters long"
    if haunt["lot"]:
        house = walk.rooms().get(haunt["lot"], {"rooms": []})
        return "" if haunt["id"] in [r["id"] for r in house["rooms"]] else f"is no room of {haunt['lot']}"
    if haunt["id"] in walk.rooms() or places.get(haunt["id"], haunt).get("atCm") != haunt["atCm"]:
        return "has the id of a building, or of a workplace that stands elsewhere"
    try:
        walk.spot("", tuple(haunt["atCm"]))
    except (TypeError, ValueError) as wrong:
        return str(wrong)
    return ""


def haunted(haunts, places):
    """Every haunt is listed once and is a room or a spot outdoors that can be reached."""
    out = [] if haunts else ["Haunts.json is missing or empty"]
    out += [f"haunt {k} is listed {n} times" for k, n in Counter(h.get("id") for h in haunts).items() if n > 1]
    out += [f"haunt {h.get('id')}: {text}" for h in haunts if (text := place_fault(h, places))]
    spots = Counter(tuple(h["atCm"]) for h in haunts if not place_fault(h, places) and "atCm" in h)
    return out + [f"{n} haunts stand at {list(at)}" for at, n in spots.items() if n > 1]


def readable(day):
    """All seven parts in their order, each with one to four entries."""
    return isinstance(day, dict) and tuple(day) == PARTS and all(
        isinstance(v, list) and 1 <= len(v) <= OPTIONS and all(isinstance(e, str) for e in v) for v in day.values())


def shape(rows):
    none = [r["id"] for r in rows if "day" not in r]
    out = [f"{len(none)} residents have no day: {', '.join(map(str, sorted(none)))}"] if none else []
    return out + [f"resident {r['id']}: the day is not the parts {', '.join(PARTS)}, each with 1 to {OPTIONS} entries"
                  for r in rows if "day" in r and not readable(r["day"])]


def stop(row, entry, people, places, haunts):
    """Where an entry leads, or None."""
    host = row if entry in OWN else people.get(int(entry[1:])) if re.fullmatch(r"@[1-9]\d{0,3}", entry) else None
    if entry == "Work":
        place = places[row["workplace"]]
        return Stop(entry, row["room"] or row["workplace"], row["workplace"], walk.spot(row["room"], tuple(place.get("atCm", ()))))
    if host:
        return Stop(entry, host["bed"] if entry == "Bed" else host["household"], host["household"], walk.city().node_bed(host["bed"]))
    if entry in haunts:
        lot = haunts[entry]["lot"]
        return Stop(entry, entry, lot or entry, walk.spot(entry if lot else "", tuple(haunts[entry].get("atCm", ()))))
    return None


def plan(row, people, places, haunts):
    """part -> the stops somebody can make in it. Entries that lead nowhere are left out."""
    return {part: [s for e in entries if (s := stop(row, e, people, places, haunts))] for part, entries in row["day"].items()}


def entries(row, stops, people, listed):
    """Rules for the lists of one person: real places, no place twice, the frame of the shift, enough alternatives."""
    out, day = [], row["day"]
    for part, options in day.items():
        own = [f"{part} {e}: there is no such place" for e in options
               if e not in [s.entry for s in stops[part]] and e not in listed]
        twice = [k for k, n in Counter(s.place for s in stops[part]).items() if n > 1]
        own += [f"{part}: {k} is there twice" for k in twice]
        first, only = FRAME[row["shift"]].get(part, (options[0], False))
        if options[0] != first:
            own.append(f"{part} {options[0]}: on the {row['shift']} shift it starts with {first}")
        if only and len(options) > 1:
            own.append(f"{part} {', '.join(options[1:])}: on the {row['shift']} shift it is only {first}")
        if "Bed" in options and not (only and first == "Bed"):
            own.append(f"{part} Bed: nobody on the {row['shift']} shift sleeps then")
        for s in stops[part]:
            if s.entry.startswith("@"):
                own += visit(row, part, people[int(s.entry[1:])])
        out += [f"resident {row['id']}: {text}" for text in own]
    if (n := sum(len(v) > 1 for v in day.values())) < CHANGES:
        out.append(f"resident {row['id']}: {n} parts have an alternative, at least {CHANGES} need one")
    shift, most = STEADY[row["shift"]]
    if sum(len(day[p]) > 1 for p in shift) > most:
        out.append(f"resident {row['id']}: of {', '.join(shift)} at most {most} may have an alternative")
    if row["shift"] == "Day" and "Home" not in (day["dusk"][0], day["evening"][0]):
        out.append(f"resident {row['id']}: is usually out at dusk and in the evening, one of the two starts with Home")
    return out


def visit(row, part, host):
    """Only friends visit, and only somebody who is sure to be at home."""
    if {"to": host["id"], "type": "Friend"} not in row["ties"]:
        return [f"{part} @{host['id']}: is no friend"]
    if readable(host.get("day")) and host["day"][part] != ["Home"]:
        return [f"{part} @{host['id']}: may be out, their {part} is {', '.join(host['day'][part])}"]
    return []


def hours(rows, haunts):
    """Haunts are used, only while they are open, and a room at somebody's work, or a place to buy outdoors, is open only while
    someone is sure to be there."""
    out, used, staff = [], set(), defaultdict(list)
    for row in rows:
        staff[row["workplace"]].append(row.get("day"))
    for row in filter(lambda r: readable(r.get("day")), rows):
        for part, options in row["day"].items():
            used |= set(options)
            out += [f"resident {row['id']}: {part} {e}: is open only at {', '.join(haunts[e]['open'])}"
                    for e in options if e in haunts and part not in haunts[e]["open"]]
    for name, haunt in haunts.items():
        post = haunt["lot"] or name
        crew = staff.get(post, [])
        needs = crew if haunt["lot"] else SELLER.search(haunt["does"])
        if needs and all(map(readable, crew)):  # a missing day has its own line and could be the one that opens the door
            out += [f"haunt {name}: nobody who works in {post} is sure to be there at {part}" for part in haunt["open"]
                    if not any(day[part] == ["Work"] for day in crew)]
        if name not in used:
            out.append(f"haunt {name}: nobody goes there")
    return out


def ways(row, stops):
    """Every walk somebody can make from one part into the next: (from part, stop, to part, stop, metres)."""
    return [(part, a, after(part), b, metres(a, b)) for part in PARTS for a in stops[part] for b in stops[after(part)]]


def habitual(rows, plans):
    """(resident, metres) for every walk from habit to habit, those without a step included."""
    return [(row["id"], far) for row in rows if row["id"] in plans for part, a, then, b, far in ways(row, plans[row["id"]])
            if a.entry == row["day"][part][0] and b.entry == row["day"][then][0]]


def walks(rows, plans):
    """Everybody gets to the next stop in time, and nine in ten of the habitual walks are short."""
    out = [f"resident {row['id']}: {part} {a.entry} to {then} {b.entry} is {far:.0f} m, the limit is {limit(then, a.away):.0f} m"
           for row in rows if row["id"] in plans for part, a, then, b, far in ways(row, plans[row["id"]]) if far > limit(then, a.away)]
    usual = habitual(rows, plans)
    long = Counter(who for who, far in usual if far > NEAR)
    if (close := len(usual) - sum(long.values())) < SHARE * len(usual):
        out.append(f"only {close} of {len(usual)} habitual walks are at most {NEAR:.0f} m. Most of the long ones: "
                   + ", ".join(f"resident {who} ({n})" for who, n in long.most_common(12)))
    return out


def copies(rows, plans):
    """Two people with one model stay COPIES apart all day. On haunts and visits also while one leaves and the other arrives:
    only at work may a copy follow the other, as when one constable relieves the next."""
    out, by = [], defaultdict(list)
    for row in rows:
        if row["id"] in plans:
            by[row["model"]].append(row["id"])
    for model, same in sorted(by.items()):
        for i, one in enumerate(same):
            for two in same[i + 1:]:
                out += [f"residents {one} and {two} share model {model} and can meet: "
                        f"{part} {a.entry} and {then} {b.entry}, {math.dist(a.node.at, b.node.at):.0f} m apart"
                        for part in PARTS for then in PARTS if part == then or part == after(then) or then == after(part)
                        for a in plans[one][part] for b in plans[two][then]
                        if (part == then or {a.entry, b.entry} != {"Work"}) and close(a, b)]
    return out


def ready(rows, places, haunts):
    """(id -> plan of everybody with a readable day, id -> haunt that is sound)"""
    good = {h["id"]: h for h in haunts if not place_fault(h, places)}
    people = {r["id"]: r for r in rows}
    return {r["id"]: plan(r, people, places, good) for r in rows if readable(r.get("day"))}, good


def faults(rows, places, haunts):
    """Every broken rule in plain words. `places` is id -> workplace. Whoever has no readable day is left out of the rest."""
    plans, good = ready(rows, places, haunts)
    people, listed = {r["id"]: r for r in rows}, {h.get("id") for h in haunts}
    out = haunted(haunts, places) + shape(rows)
    for row in rows:
        if row["id"] in plans:
            out += entries(row, plans[row["id"]], people, listed)
    return out + hours(rows, good) + walks(rows, plans) + copies(rows, plans)


def reach(row, there, stops):
    """part -> can this person spend it `there`, coming from and going on to every stop they may make? None where the shift
    leaves no choice."""
    out = {}
    for i, part in enumerate(PARTS):
        fixed = FRAME[row["shift"]].get(part, ("", False))[1]
        out[part] = None if fixed else all(metres(s, there) <= limit(part) for s in stops[PARTS[i - 1]]) and \
            all(metres(there, s) <= limit(after(part), there.away) for s in stops[after(part)])
    return out


def near(row, people, places, haunts):
    """What lies near one resident, as lines of text. Where no day is written yet, only what the shift fixes counts."""
    day = row.get("day")
    known = readable(day)
    day = day if known else {p: [FRAME[row["shift"]][p][0]] if p in FRAME[row["shift"]] else [] for p in PARTS}
    stops = plan({**row, "day": day}, people, places, haunts)
    home, post = (stop(row, e, people, places, haunts) for e in ("Home", "Work"))
    far = lambda there: (metres(home, there), metres(post, there))
    out = [f"{row['id']} {row['name']}, {row['post']}, {row['shift']} shift, model {row['model']}",
           f"home {row['household']}, post {post.place}, {metres(home, post):.0f} m apart"]
    for tie in row["ties"]:
        host = people[tie["to"]]
        sure = [p for p in PARTS if readable(host.get("day")) and host["day"][p] == ["Home"]]
        out.append("{} @{} {}, {}: {:.0f} m from home, {:.0f} m from the post, sure to be at home: {}".format(
            tie["type"], host["id"], host["name"], host["household"], *far(stop(row, f"@{host['id']}", people, places, haunts)),
            ", ".join(sure) or "never"))
    out += ["ok: every walk there and on is short enough. far: one is too long. (): the haunt is shut then.",
            ".: the shift leaves no choice",
            "Measured from the stops " + ("in the day as written" if known else "the shift fixes, there is no day yet"),
            "home  post  " + "".join(f"{p:11}" for p in PARTS) + "haunt"]
    for name in sorted(haunts, key=lambda k: min(far(stop(row, k, people, places, haunts)))):
        there = stop(row, name, people, places, haunts)
        cells = ["." if fits is None else ("{}" if p in haunts[name]["open"] else "({})").format("ok" if fits else "far")
                 for p, fits in reach(row, there, stops).items()]
        out.append("{:4.0f}  {:4.0f}  ".format(*far(there)) + "".join(f"{c:11}" for c in cells) + f"{name}  {haunts[name]['name']}")
    return out


def main():
    from tools.shuangjin.population import check  # it calls this module
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--near", type=int, required=True, metavar="ID")
    who = parser.parse_args().near
    rows, places, _, haunts = check.load()
    people, places = {r["id"]: r for r in rows}, {p["id"]: p for p in places}
    if who not in people:
        parser.error(f"there is no resident {who}")
    print("\n".join(near(people[who], people, places, {h["id"]: h for h in haunts if not place_fault(h, places)})))


if __name__ == "__main__":
    main()
