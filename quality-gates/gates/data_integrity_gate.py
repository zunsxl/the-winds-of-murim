#!/usr/bin/env python3
"""Deterministic Data & Asset Integrity Gate (DI-1, DI-3; DI-2 retired under DEC-171) for The Winds of Murim.

Validates repository data and art asset integrity without requiring ``--spec``:
  - DI-1 (HIGH): Content/Data/*.json validity, size/finiteness/schemaVersion, and
    Shuangjin Schema-3 manifest SHA-256, row counts, orphan page detection, unique
    entity IDs, door endpoint ownership, and street/air link referential integrity.
  - DI-3 (HIGH/MEDIUM): Diff/path-scoped source & staging art asset header sanity
    for PNG, binary FBX, and TTF/OTF files under ArtSource/ and Staging/.
"""

from __future__ import annotations

import argparse
import fnmatch
import hashlib
import json
import math
import os
import re
import struct
import sys
import zlib
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

if __package__ in (None, ""):  # Run as a script, so the folder above has to be on the path first.
    _QG_ROOT = Path(__file__).resolve().parents[1]
    if str(_QG_ROOT) not in sys.path:
        sys.path.insert(0, str(_QG_ROOT))

from gates.common import GateReport  # noqa: E402
from gates.scan_context import (  # noqa: E402
    ctx_changed_files as _ctx_changed_files,
    ctx_deleted_files as _git_deleted_files,
    ctx_is_git_repo as _ctx_is_git_repo,
    ctx_iter_repo_files as _ctx_iter_repo_files,
    ctx_load_waivers as _ctx_load_waivers,
    ctx_read_bytes as _ctx_read_bytes,
    ctx_rel_posix as _ctx_rel_posix,
    ctx_rev_parse as _ctx_rev_parse,
    run_standard_gate_cli,
)

MAX_DATA_JSON_BYTES = 65536
MAX_PNG_DIM = 8192

PNG_MAGIC = b"\x89PNG\r\n\x1a\n"
FBX_BINARY_MAGIC = b"Kaydara FBX Binary  \x00"
FONT_MAGICS = (b"\x00\x01\x00\x00", b"OTTO", b"true", b"ttcf")

WATERMARK_TEXT_RE = re.compile(
    r"(?:shutterstock|getty(?:\s*images)?|istockphoto|adobe\s+stock|alamy|depositphotos|dreamstime|watermark)",
    re.IGNORECASE,
)

DISTRICT_OWNER_RE = re.compile(r"^D[1-9]\d*$")
ART_EXTS = {".png", ".fbx", ".ttf", ".otf"}
LANDSCAPE_EXEMPT_DIMS = {505, 1009, 2017, 2521, 4033, 8129}


# ---------------------------------------------------------------------------
# Context-aware helpers
# ---------------------------------------------------------------------------

def _is_int(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _is_pow2(n: int) -> bool:
    return n > 0 and (n & (n - 1)) == 0


def _rel_posix(fp: Path, repo: Path, ctx: object = None) -> str:
    return _ctx_rel_posix(fp, repo, ctx)


# ---------------------------------------------------------------------------
# Strict finite JSON parser
# ---------------------------------------------------------------------------

def _reject_non_finite_constant(token: str) -> Any:
    raise ValueError(f"Non-finite JSON constant: {token}")


def _parse_finite_float(token: str) -> float:
    val = float(token)
    if not math.isfinite(val):
        raise ValueError(f"Non-finite number: {token}")
    return val


def _check_finite_tree(obj: object, prefix: str = "") -> Optional[str]:
    if isinstance(obj, float):
        if not math.isfinite(obj):
            return f"Non-finite number at `{prefix or '<root>'}`"
        return None
    if isinstance(obj, dict):
        for k, v in obj.items():
            err = _check_finite_tree(v, f"{prefix}.{k}" if prefix else str(k))
            if err:
                return err
    elif isinstance(obj, list):
        for idx, v in enumerate(obj):
            err = _check_finite_tree(v, f"{prefix}[{idx}]")
            if err:
                return err
    return None


def _parse_finite_json_bytes(raw: bytes) -> Tuple[Optional[Any], Optional[str]]:
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        return None, f"Invalid UTF-8 encoding: {exc}"
    try:
        data = json.loads(
            text,
            parse_constant=_reject_non_finite_constant,
            parse_float=_parse_finite_float,
        )
    except (json.JSONDecodeError, ValueError) as exc:
        return None, f"Invalid JSON: {exc}"
    return data, None


def _ctx_parsed_finite_json(fp: Path, raw: bytes, ctx: object) -> Tuple[Optional[Any], Optional[str]]:
    if ctx is not None:
        parser = getattr(ctx, "parsed_json", None)
        if callable(parser):
            obj, exc = parser(fp)
            if exc is None:
                return obj, None
            if isinstance(exc, UnicodeDecodeError):
                return None, f"Invalid UTF-8 encoding: {exc}"
            return None, f"Invalid JSON: {exc}"
    return _parse_finite_json_bytes(raw)


def _ctx_sha256(fp: Path, raw: bytes, ctx: object) -> str:
    if ctx is not None:
        fn = getattr(ctx, "file_sha256", None)
        if callable(fn):
            return fn(fp)
    return hashlib.sha256(raw).hexdigest()


# ---------------------------------------------------------------------------
# Scope resolution
# ---------------------------------------------------------------------------

def _is_data_json_rel(rel: str) -> bool:
    low = rel.replace("\\", "/").lower()
    return low.startswith("content/data/") and low.endswith(".json")


def _is_shuangjin_data_rel(rel: str) -> bool:
    low = rel.replace("\\", "/").lower()
    if not low.startswith("content/data/") or not low.endswith(".json"):
        return False
    name = low.rsplit("/", 1)[-1]
    return name.startswith("shuangjin") or name.startswith("sj_")


def _is_art_asset_rel(rel: str) -> bool:
    low = rel.replace("\\", "/").lower()
    if not (low.startswith("artsource/") or low.startswith("staging/")):
        return False
    return Path(low).suffix in ART_EXTS


def _resolve_scope(
    repo: Path,
    base: Optional[str],
    head: Optional[str],
    paths: Optional[Sequence[str]],
    report: GateReport,
    ctx: object,
) -> Tuple[List[Path], bool, List[Path], bool]:
    """Return (data_jsons, trigger_shuangjin, art_files, is_full_repo)."""
    if base or head:
        if not (base and head):
            report.add_blocked("Both --base and --head are required for git diff mode.")
            return [], False, [], False
        if not _ctx_is_git_repo(repo, ctx):
            report.add_blocked(f"Not a git repository: {repo}")
            return [], False, [], False
        if not _ctx_rev_parse(repo, base, ctx) or not _ctx_rev_parse(repo, head, ctx):
            report.add_blocked(f"Invalid git revision(s): base={base}, head={head}")
            return [], False, [], False
        changed = _ctx_changed_files(repo, base, head, ctx)
        if changed is None:
            report.add_blocked(f"Failed to compute git diff {base}...{head}")
            return [], False, [], False
        deleted = _git_deleted_files(repo, base, head, ctx)
        all_touched = [p.replace("\\", "/") for p in list(changed) + list(deleted)]

        data_jsons: List[Path] = []
        art_files: List[Path] = []
        for rel in sorted(set(p.replace("\\", "/") for p in changed)):
            fp = repo / rel
            if not fp.is_file():
                continue
            if _is_data_json_rel(rel):
                data_jsons.append(fp)
            elif _is_art_asset_rel(rel):
                art_files.append(fp)

        trigger_shuangjin = any(_is_shuangjin_data_rel(r) for r in all_touched)
        return data_jsons, trigger_shuangjin, art_files, False

    if paths:
        files = _ctx_iter_repo_files(repo, paths=paths, exts=None, ctx=ctx)
        data_jsons = []
        art_files = []
        for fp in files:
            rel = _rel_posix(fp, repo)
            if _is_data_json_rel(rel):
                data_jsons.append(fp)
            elif _is_art_asset_rel(rel):
                art_files.append(fp)
        trigger_shuangjin = any(_is_shuangjin_data_rel(_rel_posix(fp, repo)) for fp in data_jsons)
        return data_jsons, trigger_shuangjin, art_files, False

    # Full-repo mode (fast: skips bulk ArtSource/Staging scan)
    data_dir = repo / "Content" / "Data"
    data_jsons = sorted(data_dir.glob("*.json")) if data_dir.is_dir() else []
    trigger_shuangjin = (
        (data_dir / "ShuangjinBuildings.json").is_file()
        or (data_dir / "ShuangjinDoors.json").is_file()
        or any(p.name.startswith("SJ_") for p in data_jsons)
    )
    return data_jsons, trigger_shuangjin, [], True


# ---------------------------------------------------------------------------
# DI-1: Content/Data/*.json & Shuangjin Schema-3 Manifest + Referential Integrity
# ---------------------------------------------------------------------------

def _validate_single_data_json(
    fp: Path,
    repo: Path,
    report: GateReport,
    ctx: object,
) -> Tuple[Optional[Dict[str, Any]], Optional[bytes], int]:
    """Validate one Content/Data/*.json file for size, UTF-8, finiteness, and schemaVersion."""
    rel = _rel_posix(fp, repo, ctx)
    try:
        raw = _ctx_read_bytes(fp, ctx)
    except OSError as exc:
        report.add_finding("DI-1", "HIGH", rel, f"Cannot read JSON file: {exc}.", "Restore readable UTF-8 JSON file.")
        return None, None, 1

    if len(raw) > MAX_DATA_JSON_BYTES:
        report.add_finding(
            "DI-1",
            "HIGH",
            rel,
            f"Config JSON exceeds {MAX_DATA_JSON_BYTES} bytes ({len(raw)} bytes).",
            f"Split or trim `{rel}` to <= {MAX_DATA_JSON_BYTES} bytes.",
        )
        return None, raw, 1

    data, err = _ctx_parsed_finite_json(fp, raw, ctx)
    if err is not None:
        report.add_finding("DI-1", "HIGH", rel, f"Invalid JSON config: {err}.", "Fix malformed JSON syntax or non-finite numbers.")
        return None, raw, 1

    if not isinstance(data, dict) or not _is_int(data.get("schemaVersion")):
        report.add_finding(
            "DI-1",
            "HIGH",
            rel,
            "Config JSON must be an object with an integer `schemaVersion`.",
            "Add an integer `schemaVersion` field to the root JSON object.",
        )
        return None, raw, 1

    return data, raw, 0


def _part_problem(idx: int, desc: object) -> Optional[Tuple[str, str]]:
    """What is wrong with one `parts[]` entry of a root manifest, with the remedy."""
    if not isinstance(desc, dict):
        return f"`parts[{idx}]` is not an object.", "Fix malformed part descriptor in Shuangjin manifest."
    kind = desc.get("kind")
    if (
        not isinstance(kind, str)
        or not kind
        or not all(_is_int(desc.get(key)) for key in ("district", "page", "count"))
        or not isinstance(desc.get("sha256"), str)
    ):
        return (
            f"`parts[{idx}]` missing required fields (kind/district/page/count/sha256).",
            "Regenerate Shuangjin manifest part descriptors.",
        )
    if not re.fullmatch(r"[A-Za-z0-9_]+", kind):
        return (
            f"`parts[{idx}]` has invalid `kind` (`{kind}`); only alphanumeric and underscore characters are allowed.",
            "Use a safe alphanumeric `kind` identifier in Shuangjin manifest descriptors.",
        )
    return None


# Rows of one table, each with the page it came from.
_Rows = List[Tuple[str, Dict[str, Any]]]
_RowsById = Dict[str, Tuple[str, Dict[str, Any]]]


class _ShuangjinCheck:
    """One pass over the Shuangjin Schema-3 manifests: page hashes and counts, orphans, unique IDs, doors and links."""

    def __init__(
        self,
        repo: Path,
        report: GateReport,
        parsed_cache: Dict[Path, Tuple[Dict[str, Any], bytes]],
        ctx: object,
    ) -> None:
        self.repo = repo
        self.report = report
        self.parsed_cache = parsed_cache
        self.ctx = ctx
        self.data_dir = repo / "Content" / "Data"
        self.hits = 0
        self.pages_checked = 0
        self.indexed_files: Set[str] = set()
        self.tables: Dict[str, _Rows] = {}
        self.maps: Dict[str, _RowsById] = {}
        self.file_is_link: Dict[str, bool] = {}
        self.data_dir_resolved: Optional[Path] = None

    def fail(self, rel: str, message: str, remediation: str) -> None:
        self.hits += 1
        self.report.add_finding("DI-1", "HIGH", rel, message, remediation)

    def run(self) -> str:
        """Check everything and return the evidence line."""
        buildings, doors = self.load_root("ShuangjinBuildings.json"), self.load_root("ShuangjinDoors.json")
        if buildings is None or doors is None:
            return f"Shuangjin root manifest invalid/missing ({self.hits} issue(s))"
        self.check_revisions(buildings, doors)
        manifests = [
            (name, root, self.parts_of(name, root))
            for name, root in (("ShuangjinBuildings.json", buildings), ("ShuangjinDoors.json", doors))
        ]
        disk_pages = self.scan_data_dir()
        for name, root, parts in manifests:
            for idx, desc in enumerate(parts):
                self.check_part(name, root, idx, desc)
        self.check_orphans(disk_pages)
        for kind, rows in sorted(self.tables.items()):
            self.maps[kind] = self.index_rows(kind, rows)
        self.check_doors()
        self.check_lots()
        self.check_air_links()
        counts = {kind: len(self.maps.get(kind, {})) for kind in ("Lots", "Spaces", "Links")}
        return (
            f"Verified {self.pages_checked} Shuangjin page(s), {counts['Lots']} lots, {counts['Spaces']} spaces, "
            f"{len(self.tables.get('Doors', []))} doors, {counts['Links']} links; {self.hits} issue(s)"
        )

    # Manifests and pages -----------------------------------------------------

    def load(self, fp: Path) -> Optional[Tuple[Dict[str, Any], bytes]]:
        if fp in self.parsed_cache:
            return self.parsed_cache[fp]
        obj, raw, errs = _validate_single_data_json(fp, self.repo, self.report, self.ctx)
        self.hits += errs
        if obj is None or raw is None:
            return None
        self.parsed_cache[fp] = (obj, raw)
        return obj, raw

    def load_root(self, name: str) -> Optional[Dict[str, Any]]:
        fp = self.data_dir / name
        if not fp.is_file():
            self.fail(
                _rel_posix(fp, self.repo),
                f"Missing Shuangjin root manifest `{name}`.",
                "Regenerate Shuangjin Schema-3 data pages and root manifests together.",
            )
            return None
        loaded = self.load(fp)
        return loaded[0] if loaded else None

    def check_revisions(self, buildings: Dict[str, Any], doors: Dict[str, Any]) -> None:
        b_sv, d_sv = buildings.get("schemaVersion"), doors.get("schemaVersion")
        b_rev, d_rev = buildings.get("revision"), doors.get("revision")
        if not _is_int(b_rev) or not _is_int(d_rev):
            self.fail(
                "Content/Data/ShuangjinBuildings.json",
                "Shuangjin root manifests must define integer `revision`.",
                "Ensure both `ShuangjinBuildings.json` and `ShuangjinDoors.json` carry matching integer `revision`.",
            )
        elif b_sv != d_sv or b_rev != d_rev:
            self.fail(
                "Content/Data/ShuangjinDoors.json",
                f"Root manifest mismatch: ShuangjinBuildings (v{b_sv} rev {b_rev}) != ShuangjinDoors (v{d_sv} rev {d_rev}).",
                "Regenerate both manifests from the same build revision.",
            )

    def parts_of(self, name: str, root: Dict[str, Any]) -> List[Any]:
        parts = root.get("parts")
        if isinstance(parts, list):
            return parts
        self.fail(f"Content/Data/{name}", "`parts` must be a list.", f"Fix `parts` array in `{name}`.")
        return []

    def scan_data_dir(self) -> List[str]:
        """Names of the pages on disk. One scandir snapshot avoids 50+ redundant resolve()/is_file()/glob() syscalls."""
        pages: List[str] = []
        try:
            with os.scandir(str(self.data_dir)) as entries:
                for entry in entries:
                    try:
                        is_link = entry.is_symlink()
                        is_file = entry.is_file(follow_symlinks=is_link)
                    except OSError:
                        continue
                    if is_file:
                        self.file_is_link[entry.name] = is_link
                        if fnmatch.fnmatch(entry.name, "SJ_*.json"):
                            pages.append(entry.name)
        except OSError:
            pages = [p.name for p in self.data_dir.glob("SJ_*.json")]
        return sorted(pages)

    def locate(self, fname: str) -> Tuple[bool, bool]:
        """(is inside Content/Data, exists) for a page that a manifest names."""
        if self.file_is_link.get(fname) is False:
            return True, True
        fp = self.data_dir / fname
        if self.data_dir_resolved is None:
            self.data_dir_resolved = self.data_dir.resolve()
        try:
            resolved = fp.resolve()
            contained = resolved.is_relative_to(self.data_dir_resolved) and resolved != self.data_dir_resolved
        except (OSError, ValueError):
            contained = False
        return contained, fp.is_file()

    def check_part(self, manifest: str, root: Dict[str, Any], idx: int, desc: Any) -> None:
        """Check one manifest entry and collect the rows of its page."""
        manifest_rel = f"Content/Data/{manifest}"
        problem = _part_problem(idx, desc)
        if problem:
            self.fail(manifest_rel, *problem)
            return
        fname = f"SJ_{desc['kind']}_D{desc['district']}_{desc['page']:02d}.json"
        contained, exists = self.locate(fname)
        if not contained:
            self.fail(
                manifest_rel,
                f"`parts[{idx}]` resolves outside `Content/Data/` (`{fname}`).",
                "Ensure all Shuangjin manifest entries resolve strictly inside `Content/Data/`.",
            )
            return
        if fname in self.indexed_files:
            self.fail(
                manifest_rel,
                f"Duplicate manifest part entry for `{fname}`.",
                "Remove duplicate `parts[]` entry from Shuangjin manifest.",
            )
        self.indexed_files.add(fname)
        if not exists:
            self.fail(
                f"Content/Data/{fname}",
                f"Manifest `{manifest}` references missing page `{fname}`.",
                "Restore the missing page file or regenerate the Shuangjin manifests.",
            )
            return
        self.pages_checked += 1
        self.check_page(fname, root, desc)

    def check_page(self, fname: str, root: Dict[str, Any], desc: Dict[str, Any]) -> None:
        fp, rel = self.data_dir / fname, f"Content/Data/{fname}"
        loaded = self.load(fp)
        if loaded is None:
            return
        page, raw = loaded
        expected_sha, actual_sha = desc["sha256"], _ctx_sha256(fp, raw, self.ctx)
        if actual_sha != expected_sha:
            self.fail(
                rel,
                f"SHA-256 mismatch for `{fname}`: manifest={expected_sha[:12]}..., disk={actual_sha[:12]}....",
                "Regenerate Shuangjin root manifests after modifying any `SJ_*.json` page.",
            )
        root_sv, root_rev = root.get("schemaVersion"), root.get("revision")
        if page.get("schemaVersion") != root_sv or page.get("revision") != root_rev:
            self.fail(
                rel,
                f"Page metadata mismatch in `{fname}`: got schemaVersion={page.get('schemaVersion')}, "
                f"revision={page.get('revision')} (expected v{root_sv}, rev {root_rev}).",
                "Re-export Shuangjin pages and root manifests together so versions and revisions match.",
            )
        rows = page.get("rows")
        if not isinstance(rows, list):
            self.fail(rel, f"Page `{fname}` missing `rows` list.", "Ensure every Shuangjin page contains a `rows` array.")
            return
        if len(rows) != desc["count"]:
            self.fail(
                rel,
                f"Row count mismatch in `{fname}`: manifest count={desc['count']}, actual={len(rows)}.",
                "Update manifest `count` and `sha256` by re-exporting Shuangjin manifests.",
            )
        self.tables.setdefault(desc["kind"], []).extend((fname, row) for row in rows if isinstance(row, dict))

    def check_orphans(self, disk_pages: List[str]) -> None:
        for orphan in disk_pages:
            if orphan not in self.indexed_files:
                self.fail(
                    f"Content/Data/{orphan}",
                    f"Unindexed orphan Shuangjin page `{orphan}` is not listed in `ShuangjinBuildings.json` or `ShuangjinDoors.json`.",
                    "Remove stale orphan page or index it in the appropriate Shuangjin root manifest.",
                )

    # Entities and what they point to -----------------------------------------

    def index_rows(self, kind: str, rows: _Rows) -> _RowsById:
        """The rows of one kind by ID, which must be unique across all of its pages."""
        id_key = "doorId" if kind == "Doors" else "id"
        seen: _RowsById = {}
        for fname, row in rows:
            eid = row.get(id_key)
            if not isinstance(eid, str) or not eid:
                self.fail(
                    f"Content/Data/{fname}",
                    f"Row in `{kind}` missing non-empty string `{id_key}`.",
                    f"Populate unique `{id_key}` for every row in `{kind}`.",
                )
            elif eid in seen:
                self.fail(
                    f"Content/Data/{fname}",
                    f"Duplicate `{kind}` entity ID `{eid}` (first seen in `{seen[eid][0]}`).",
                    f"Assign unique `{id_key}` values across all `{kind}` pages.",
                )
            else:
                seen[eid] = (fname, row)
        return seen

    def space_owner(self, space: object) -> Tuple[bool, Any]:
        """(is a known space, the building that owns it)."""
        entry = self.maps.get("Spaces", {}).get(space) if isinstance(space, str) else None
        return entry is not None, entry[1].get("buildingId") if entry else None

    def check_doors(self) -> None:
        lots = self.maps.get("Lots", {})
        for fname, door in self.tables.get("Doors", []):
            rel = f"Content/Data/{fname}"
            door_id = door.get("doorId", "<unknown>")
            bid, frm, to = door.get("buildingId"), door.get("from"), door.get("to")
            if isinstance(frm, str) and isinstance(to, str) and frm == to:
                self.fail(
                    rel,
                    f"Self-linked door `{door_id}` has identical `from` and `to` endpoint (`{frm}`).",
                    "Connect interior doors between two distinct rooms of the owning building.",
                )
            if not isinstance(bid, str) or bid not in lots:
                self.fail(
                    rel,
                    f"Door `{door_id}` references unknown `buildingId` `{bid}` not present in `Lots`.",
                    "Ensure every door's `buildingId` matches a valid lot ID in `SJ_Lots_*`.",
                )
                continue
            if self.space_owner(to) != (True, bid):
                self.fail(
                    rel,
                    f"Door `{door_id}` target room `to={to}` is not a valid space owned by `{bid}`.",
                    "Point `to` to a space in `SJ_Spaces_*` whose `buildingId` matches the door's `buildingId`.",
                )
            is_public_from = isinstance(frm, str) and frm.startswith("PUB_")
            if not is_public_from and self.space_owner(frm) != (True, bid):
                self.fail(
                    rel,
                    f"Door `{door_id}` source `from={frm}` must be `PUB_*` or a valid space owned by `{bid}`.",
                    "Set `from` to a `PUB_*` exterior key or a room in `SJ_Spaces_*` owned by the same building.",
                )

    def check_lots(self) -> None:
        links = self.maps.get("Links", {})
        for fname, lot in self.tables.get("Lots", []):
            lot_id, slid = lot.get("id", "<unknown>"), lot.get("streetLinkId")
            named = isinstance(slid, str) and bool(slid)
            if named and slid in links:
                continue
            if lot.get("kind") == "Modular":
                self.fail(
                    f"Content/Data/{fname}",
                    f"Modular lot `{lot_id}` has missing or unknown `streetLinkId` `{slid}`.",
                    "Point every Modular lot's `streetLinkId` to an existing link ID in `SJ_Links_*`.",
                )
            elif named:
                self.fail(
                    f"Content/Data/{fname}",
                    f"Lot `{lot_id}` references unknown `streetLinkId` `{slid}`.",
                    "Update `streetLinkId` to an existing link ID in `SJ_Links_*` or leave empty for non-street lots.",
                )

    def check_air_links(self) -> None:
        for fname, link in self.tables.get("Links", []):
            if link.get("kind") == "air":
                self.check_air_link(f"Content/Data/{fname}", link)

    def check_air_link(self, rel: str, link: Dict[str, Any]) -> None:
        link_id, owner_id, frm = link.get("id", "<unknown>"), link.get("ownerId"), link.get("from")
        if isinstance(owner_id, str) and DISTRICT_OWNER_RE.match(owner_id):
            if not isinstance(frm, str) or not frm.startswith("AIR_"):
                self.fail(
                    rel,
                    f"District air link `{link_id}` (owner `{owner_id}`) has invalid `from={frm}` (expected `AIR_*`).",
                    "Set district overhead-to-home air links to originate from `AIR_D<n>_Overhead`.",
                )
            return
        if not isinstance(owner_id, str) or owner_id not in self.maps.get("Lots", {}):
            self.fail(
                rel,
                f"Air link `{link_id}` references unknown `ownerId` `{owner_id}`.",
                "Set `ownerId` to a valid building lot ID in `SJ_Lots_*` (or district `D1`..`D6` for home links).",
            )
            return
        known, actual_owner = self.space_owner(frm)
        if not known or actual_owner != owner_id:
            self.fail(
                rel,
                f"Air link `{link_id}` (owner `{owner_id}`) starts in `from={frm}` owned by `{actual_owner}` instead of `{owner_id}`.",
                "Ensure every building air return link originates in a space in `SJ_Spaces_*` owned by its `ownerId`.",
            )


# DI-2 (playtest routes & PT-*.json scripts) retired under DEC-171.


# ---------------------------------------------------------------------------
# DI-3: Diff/Path-Scoped Source & Staging Art Asset Header Sanity
# ---------------------------------------------------------------------------

def _is_pot_exempt_texture(rel: str, filename: str, width: int, height: int) -> bool:
    low_rel = rel.replace("\\", "/").lower()
    low_name = filename.lower()
    stem_low = Path(low_name).stem
    if (
        "/ui/" in low_rel
        or "/hud/" in low_rel
        or "/terrain/" in low_rel
        or "/sprites/" in low_rel
        or "/concepts_2d/" in low_rel
        or "/reference/" in low_rel
        or "/references/" in low_rel
    ):
        return True
    if low_name.startswith("t_ui_"):
        return True
    if "_h16" in stem_low or "_mask_" in low_name or "sprite" in low_name or "reference" in low_name:
        return True
    if width == height and width in LANDSCAPE_EXEMPT_DIMS:
        return True
    return False


LFS_POINTER_PREFIX = b"version https://git-lfs.github.com/spec/v1"


def _is_lfs_pointer(raw: bytes) -> bool:
    """Return True when file bytes on disk are an unhydrated Git LFS pointer."""
    if not raw or len(raw) > 1024 or not raw.startswith(LFS_POINTER_PREFIX):
        return False
    return b"oid sha256:" in raw and b"size " in raw


def _png_text(ctype: bytes, cdata: bytes) -> str:
    """The metadata text of a PNG chunk, or an empty string for a chunk that holds none."""
    if ctype in (b"tEXt", b"iTXt"):
        return cdata.decode("latin-1", errors="replace")
    nul = cdata.find(b"\x00") if ctype == b"zTXt" else -1
    if nul == -1 or nul + 2 > len(cdata):
        return ""
    try:
        return zlib.decompressobj().decompress(cdata[nul + 2 :], 1_048_576).decode("latin-1", errors="replace")
    except zlib.error:
        return ""


def _check_png_asset(fp: Path, rel: str, report: GateReport, ctx: object) -> Tuple[int, int, bool]:
    """Return (high_hits, medium_hits, is_lfs_pointer) for a PNG asset."""
    high_hits = 0
    med_hits = 0
    try:
        raw = _ctx_read_bytes(fp, ctx)
    except OSError as exc:
        report.add_finding("DI-3", "HIGH", rel, f"Cannot read PNG file: {exc}.", "Restore readable PNG asset.")
        return 1, 0, False

    if _is_lfs_pointer(raw):
        return 0, 0, True

    if len(raw) < 33 or raw[:8] != PNG_MAGIC:
        report.add_finding("DI-3", "HIGH", rel, "Invalid or corrupt PNG header (missing PNG signature).", "Re-export as a valid PNG image.")
        return 1, 0, False

    first_len, first_type = struct.unpack_from(">I4s", raw, 8)
    if first_type != b"IHDR" or first_len != 13 or 8 + 12 + first_len > len(raw):
        report.add_finding("DI-3", "HIGH", rel, "Invalid PNG: first chunk is not a valid 13-byte IHDR.", "Re-export as a valid PNG image.")
        return 1, 0, False

    width, height = struct.unpack_from(">II", raw, 16)
    if width <= 0 or height <= 0:
        high_hits += 1
        report.add_finding("DI-3", "HIGH", rel, f"Invalid PNG dimensions: {width}x{height}.", "Export PNG with positive width and height.")
    elif max(width, height) > MAX_PNG_DIM:
        high_hits += 1
        report.add_finding(
            "DI-3",
            "HIGH",
            rel,
            f"PNG dimensions {width}x{height} exceed maximum {MAX_PNG_DIM}px.",
            f"Resize `{fp.name}` to <= {MAX_PNG_DIM}px on its longest side.",
        )

    # Scan PNG chunks for structural integrity & watermark metadata
    pos = 8
    saw_iend = False
    while pos + 12 <= len(raw):
        length, ctype = struct.unpack_from(">I4s", raw, pos)
        data_start = pos + 8
        data_end = data_start + length
        next_pos = data_end + 4
        if next_pos > len(raw):
            high_hits += 1
            report.add_finding(
                "DI-3",
                "HIGH",
                rel,
                f"Truncated PNG chunk `{ctype.decode('latin-1', errors='replace')}` at byte {pos}.",
                "Re-export uncorrupted PNG file.",
            )
            break
        cdata = raw[data_start:data_end]
        m = WATERMARK_TEXT_RE.search(_png_text(ctype, cdata))
        if m:
            high_hits += 1
            report.add_finding(
                "DI-3",
                "HIGH",
                rel,
                f"Stock/watermark keyword `{m.group(0)}` found in PNG `{ctype.decode('ascii')}` metadata.",
                "Replace with clean licensed/authored asset and strip watermarked source files.",
            )
        pos = next_pos
        if ctype == b"IEND":
            saw_iend = True
            break

    if not saw_iend and high_hits == 0:
        high_hits += 1
        report.add_finding("DI-3", "HIGH", rel, "Truncated PNG missing `IEND` terminator chunk.", "Re-export complete PNG file.")

    # Power-of-two warning for T_* material textures (exempting UI, _H16, terrain/landscape masks, sprites, concepts)
    if high_hits == 0 and fp.name.startswith("T_") and not _is_pot_exempt_texture(rel, fp.name, width, height):
        if not (_is_pow2(width) and _is_pow2(height)):
            med_hits += 1
            report.add_finding(
                "DI-3",
                "MEDIUM",
                rel,
                f"Material texture `{fp.name}` has non-power-of-two dimensions ({width}x{height}); UE cannot generate mips/stream efficiently.",
                "Resize to power-of-two dimensions (e.g. 512/1024/2048) or move UI/reference textures under UI/ or Concepts_2D/.",
            )

    return high_hits, med_hits, False


def _check_fbx_asset(fp: Path, rel: str, report: GateReport, ctx: object) -> Tuple[int, bool]:
    try:
        raw = _ctx_read_bytes(fp, ctx)
    except OSError as exc:
        report.add_finding("DI-3", "HIGH", rel, f"Cannot read FBX file: {exc}.", "Restore readable binary FBX file.")
        return 1, False

    hits = 0
    low_rel = rel.replace("\\", "/").lower()
    if low_rel.startswith("staging/meshes/") and not fp.name.startswith(("SM_", "SK_")):
        hits += 1
        report.add_finding(
            "DI-3",
            "HIGH",
            rel,
            f"Staged mesh `{fp.name}` under `Staging/Meshes/` lacks standard UE prefix (`SM_` or `SK_`).",
            "Rename static meshes with `SM_` or skeletal meshes with `SK_`.",
        )

    if _is_lfs_pointer(raw):
        return hits, True

    if not raw:
        report.add_finding("DI-3", "HIGH", rel, "FBX file is empty (0 bytes).", "Re-export non-empty binary FBX.")
        return hits + 1, False

    if not raw.startswith(FBX_BINARY_MAGIC):
        hits += 1
        head_text = raw[:64].decode("ascii", errors="ignore").lstrip()
        if head_text.startswith("; FBX") or "FBXHeaderExtension" in head_text:
            report.add_finding(
                "DI-3",
                "HIGH",
                rel,
                "ASCII FBX file detected; project requires binary Kaydara FBX.",
                "Re-export the mesh as Binary FBX (Kaydara FBX Binary).",
            )
        else:
            report.add_finding(
                "DI-3",
                "HIGH",
                rel,
                "Invalid or corrupt FBX header (missing Kaydara FBX Binary magic).",
                "Re-export as a valid Binary FBX file.",
            )

    return hits, False


def _check_font_asset(fp: Path, rel: str, report: GateReport, ctx: object) -> Tuple[int, bool]:
    try:
        raw = _ctx_read_bytes(fp, ctx)
    except OSError as exc:
        report.add_finding("DI-3", "HIGH", rel, f"Cannot read font file: {exc}.", "Restore readable TTF/OTF font file.")
        return 1, False

    if _is_lfs_pointer(raw):
        return 0, True

    if len(raw) < 12 or raw[:4] not in FONT_MAGICS:
        report.add_finding(
            "DI-3",
            "HIGH",
            rel,
            "Invalid or corrupt TTF/OTF font header (expected OpenType/TrueType magic).",
            "Provide a valid TrueType (`\\x00\\x01\\x00\\x00`/`true`/`ttcf`) or OpenType (`OTTO`) font file.",
        )
        return 1, False
    return 0, False


# ---------------------------------------------------------------------------
# Gate Entry Point
# ---------------------------------------------------------------------------

def run_data_integrity_gate(
    repo: Path,
    base: Optional[str] = None,
    head: Optional[str] = None,
    paths: Optional[Sequence[str]] = None,
    decisions_path: Optional[Path] = None,
    ctx: object = None,
) -> GateReport:
    repo = Path(repo).resolve()
    target_desc = f"{base}...{head}" if base and head else (", ".join(paths) if paths else str(repo))
    report = GateReport(
        gate="Data Integrity",
        target=target_desc,
        _finding_prefix="DI",
    )

    waivers = _ctx_load_waivers(repo, decisions_path, ctx)

    data_jsons, trigger_shuangjin, art_files, is_full_repo = _resolve_scope(
        repo, base, head, paths, report, ctx
    )
    if report.blocked_reasons:
        report.add_check("DI-1", "Content/Data JSON & Shuangjin Schema-3 integrity", "BLOCKED", "; ".join(report.blocked_reasons))
        report.apply_waivers(waivers)
        return report

    # ------------------------------------------------------------------
    # DI-1: Content/Data/*.json & Shuangjin Schema-3 Manifest + Referential Integrity
    # ------------------------------------------------------------------
    if not data_jsons and not trigger_shuangjin:
        report.add_check(
            "DI-1",
            "Content/Data JSON & Shuangjin Schema-3 manifest/referential integrity",
            "SKIP",
            "No Content/Data/*.json files in scope",
        )
    else:
        di1_hits = 0
        parsed_cache: Dict[Path, Tuple[Dict[str, Any], bytes]] = {}
        for fp in data_jsons:
            obj, raw, errs = _validate_single_data_json(fp, repo, report, ctx)
            di1_hits += errs
            if obj is not None and raw is not None:
                parsed_cache[fp] = (obj, raw)

        sj_summary = ""
        if trigger_shuangjin:
            shuangjin = _ShuangjinCheck(repo, report, parsed_cache, ctx)
            sj_summary = shuangjin.run()
            di1_hits += shuangjin.hits

        ev = f"Validated {len(data_jsons)} Content/Data JSON file(s)"
        if sj_summary:
            ev += f"; {sj_summary}"
        report.add_check(
            "DI-1",
            "Content/Data JSON & Shuangjin Schema-3 manifest/referential integrity",
            "PASS" if di1_hits == 0 else "FAIL",
            ev,
        )

    # DI-2 (playtest routes & PT-*.json scripts) retired under DEC-171.

    # ------------------------------------------------------------------
    # DI-3: Diff/Path-Scoped Source & Staging Art Asset Header Sanity
    # ------------------------------------------------------------------
    if is_full_repo and not art_files:
        report.add_check(
            "DI-3",
            "Source & staging art asset header sanity (PNG, binary FBX, TTF/OTF)",
            "SKIP",
            "Full-repo mode skips bulk ArtSource/Staging scan (pass --base/--head or --paths to check art assets)",
        )
    elif not art_files:
        report.add_check(
            "DI-3",
            "Source & staging art asset header sanity (PNG, binary FBX, TTF/OTF)",
            "SKIP",
            "No PNG/FBX/TTF/OTF art assets in scope",
        )
    else:
        di3_high = 0
        di3_med = 0
        lfs_pointers = 0
        for fp in art_files:
            rel = _rel_posix(fp, repo)
            ext = fp.suffix.lower()
            if ext == ".png":
                h, m, is_ptr = _check_png_asset(fp, rel, report, ctx)
                di3_high += h
                di3_med += m
                lfs_pointers += int(is_ptr)
            elif ext == ".fbx":
                h, is_ptr = _check_fbx_asset(fp, rel, report, ctx)
                di3_high += h
                lfs_pointers += int(is_ptr)
            elif ext in (".ttf", ".otf"):
                h, is_ptr = _check_font_asset(fp, rel, report, ctx)
                di3_high += h
                lfs_pointers += int(is_ptr)

        if lfs_pointers:
            report.notes.append(
                f"DI-3 skipped binary header parsing for {lfs_pointers} unhydrated Git LFS pointer(s) (naming rules still enforced)."
            )
        ev = f"Checked {len(art_files)} art asset(s); blocking={di3_high}, warnings={di3_med}"
        if lfs_pointers:
            ev += f", lfs_pointers={lfs_pointers}"
        report.add_check(
            "DI-3",
            "Source & staging art asset header sanity (PNG, binary FBX, TTF/OTF)",
            "PASS" if di3_high == 0 else "FAIL",
            ev,
        )

    report.apply_waivers(waivers)
    return report


def main(argv: Optional[List[str]] = None) -> int:
    return run_standard_gate_cli(
        "Deterministic Data & Asset Integrity Gate (DI-1, DI-3)",
        run_data_integrity_gate,
        argv,
    )


if __name__ == "__main__":
    sys.exit(main())
