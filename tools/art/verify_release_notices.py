#!/usr/bin/env python3
"""
Release third-party font & library attribution gate (T-TOOL-06 / C-P0-3).

Verifies packaged Win64 Shipping release ZIP archives contain non-empty UTF-8
attribution notices for FreeType and both bundled SIL Open Font License 1.1
typefaces (Source Sans 3 © 2023 Adobe, Kaisei Tokumin Medium).

Usage:
  .venv/bin/python tools/art/verify_release_notices.py --zip TheWindsOfMurim-v0.1.6-win64.zip
  .venv/bin/python -m unittest tools/art/verify_release_notices.py -v
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from pathlib import Path
import sys
import tempfile
import unittest
import zipfile

OFL_1_1_REQUIRED_MARKERS: tuple[str, ...] = (
    "SIL OPEN FONT LICENSE Version 1.1 - 26 February 2007",
    "PREAMBLE",
    "PERMISSION & CONDITIONS",
    "Neither the Font Software nor any of its individual components",
    "TERMINATION",
    "THE FONT SOFTWARE IS PROVIDED \"AS IS\"",
)


@dataclass(frozen=True)
class NoticeValidationResult:
    passed: bool
    errors: tuple[str, ...]
    root_prefix: str = ""


def _find_entry_prefix(names: list[str]) -> str | None:
    normalized = {n.replace("\\", "/").lstrip("/") for n in names if not n.endswith("/")}
    if "NOTICES.txt" in normalized:
        return ""
    candidates: list[str] = []
    for entry in sorted(normalized):
        if entry.endswith("/NOTICES.txt"):
            prefix = entry[: -len("NOTICES.txt")]
            if prefix.count("/") == 1:
                candidates.append(prefix)
    if len(candidates) == 1:
        return candidates[0]
    return None


def _decode_utf8_entry(zf: zipfile.ZipFile, entry_name: str, errors: list[str]) -> str:
    try:
        raw = zf.read(entry_name)
    except KeyError:
        errors.append(f"Missing required archive entry: {entry_name}")
        return ""
    if not raw.strip():
        errors.append(f"Archive entry is empty: {entry_name}")
        return ""
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        errors.append(f"Archive entry is not valid UTF-8 ({entry_name}): {exc}")
        return ""


def _check_ofl_markers(text: str, entry_name: str, errors: list[str]) -> None:
    for marker in OFL_1_1_REQUIRED_MARKERS:
        if marker not in text:
            errors.append(f"{entry_name}: missing SIL OFL 1.1 clause '{marker}'")


def verify_release_notices_zip(zip_path: Path) -> NoticeValidationResult:
    """Validate central-directory presence and exact contents of release notices in a ZIP archive."""
    if not zip_path.is_file():
        return NoticeValidationResult(False, (f"Release ZIP not found: {zip_path}",))

    errors: list[str] = []
    try:
        with zipfile.ZipFile(zip_path, "r") as zf:
            names = zf.namelist()
            prefix = _find_entry_prefix(names)
            if prefix is None:
                return NoticeValidationResult(
                    False,
                    ("Missing NOTICES.txt at archive root or unique top-level package folder.",),
                )

            entry_map = {n.replace("\\", "/").lstrip("/"): n for n in names}
            req_notices = f"{prefix}NOTICES.txt"
            req_body = f"{prefix}ThirdPartyNotices/MurimBody-OFL-1.1.txt"
            req_display = f"{prefix}ThirdPartyNotices/MurimDisplay-OFL-1.1.txt"

            notices_text = ""
            if req_notices in entry_map:
                notices_text = _decode_utf8_entry(zf, entry_map[req_notices], errors)
            else:
                errors.append(f"Missing required entry: {req_notices}")

            body_text = ""
            if req_body in entry_map:
                body_text = _decode_utf8_entry(zf, entry_map[req_body], errors)
            else:
                errors.append(f"Missing required entry: {req_body}")

            display_text = ""
            if req_display in entry_map:
                display_text = _decode_utf8_entry(zf, entry_map[req_display], errors)
            else:
                errors.append(f"Missing required entry: {req_display}")

            if notices_text:
                _check_ofl_markers(notices_text, req_notices, errors)
                for required in ("FreeType", "Source Sans 3", "2023 Adobe", "Kaisei Tokumin"):
                    if required not in notices_text:
                        errors.append(f"{req_notices}: missing required notice token '{required}'")

            if body_text:
                _check_ofl_markers(body_text, req_body, errors)
                for required in ("Source Sans 3", "2023 Adobe"):
                    if required not in body_text:
                        errors.append(f"{req_body}: missing required copyright/font token '{required}'")

            if display_text:
                _check_ofl_markers(display_text, req_display, errors)
                for required in ("Kaisei Tokumin", "2020 The Kaisei Project Authors"):
                    if required not in display_text:
                        errors.append(f"{req_display}: missing required copyright/font token '{required}'")

            return NoticeValidationResult(len(errors) == 0, tuple(errors), prefix)
    except zipfile.BadZipFile as exc:
        return NoticeValidationResult(False, (f"Corrupt or unreadable ZIP archive {zip_path}: {exc}",))


def _build_canonical_ofl_text(header: str) -> str:
    return (
        f"{header}\n\n"
        "This Font Software is licensed under the SIL Open Font License, Version 1.1.\n\n"
        "-----------------------------------------------------------\n"
        "SIL OPEN FONT LICENSE Version 1.1 - 26 February 2007\n"
        "-----------------------------------------------------------\n\n"
        "PREAMBLE\n"
        "PERMISSION & CONDITIONS\n"
        "1) Neither the Font Software nor any of its individual components,\n"
        "TERMINATION\n"
        "DISCLAIMER\n"
        "THE FONT SOFTWARE IS PROVIDED \"AS IS\", WITHOUT WARRANTY OF ANY KIND.\n"
    )


class VerifyReleaseNoticesTests(unittest.TestCase):
    """T-TOOL-06 unit tests on synthetic compliant and non-compliant release ZIP archives."""

    @staticmethod
    def _write_test_zip(zip_path: Path, entries: dict[str, bytes | str]) -> None:
        with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            for name, payload in entries.items():
                data = payload.encode("utf-8") if isinstance(payload, str) else payload
                zf.writestr(name, data)

    @staticmethod
    def _valid_entries(prefix: str = "") -> dict[str, bytes | str]:
        body_ofl = _build_canonical_ofl_text(
            "Source Sans 3\nCopyright (c) 2023 Adobe (http://www.adobe.com/), with Reserved Font Name 'Source'."
        )
        display_ofl = _build_canonical_ofl_text(
            "Kaisei Tokumin Medium\nCopyright 2020 The Kaisei Project Authors (https://github.com/Font-Kai/Kaisei)"
        )
        notices = (
            "The Winds of Murim - Third-Party Software & Font Notices\n\n"
            "FreeType (FreeType Project License)\n\n"
            f"{body_ofl}\n{display_ofl}\n"
        )
        return {
            f"{prefix}NOTICES.txt": notices,
            f"{prefix}ThirdPartyNotices/MurimBody-OFL-1.1.txt": body_ofl,
            f"{prefix}ThirdPartyNotices/MurimDisplay-OFL-1.1.txt": display_ofl,
            f"{prefix}TheWindsOfMurim.exe": b"MZ",
        }

    def test_valid_release_zip_root_and_top_folder_pass(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            for prefix in ("", "TheWindsOfMurim-v0.1.6-win64/"):
                zpath = Path(td) / f"good_{len(prefix)}.zip"
                self._write_test_zip(zpath, self._valid_entries(prefix))
                res = verify_release_notices_zip(zpath)
                self.assertTrue(res.passed, msg=f"Unexpected errors for '{prefix}': {res.errors}")

    def test_missing_notices_or_font_ofl_files_fail(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            for omit_key in (
                "NOTICES.txt",
                "ThirdPartyNotices/MurimBody-OFL-1.1.txt",
                "ThirdPartyNotices/MurimDisplay-OFL-1.1.txt",
            ):
                entries = self._valid_entries()
                del entries[omit_key]
                zpath = Path(td) / "missing.zip"
                self._write_test_zip(zpath, entries)
                res = verify_release_notices_zip(zpath)
                self.assertFalse(res.passed, msg=f"Expected failure when omitting {omit_key}")

    def test_stale_adobe_copyright_missing_freetype_or_truncated_ofl_fails(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            bad_adobe = self._valid_entries()
            bad_adobe["ThirdPartyNotices/MurimBody-OFL-1.1.txt"] = bad_adobe[
                "ThirdPartyNotices/MurimBody-OFL-1.1.txt"
            ].replace("2023 Adobe", "2019 Google")  # type: ignore[union-attr]
            z1 = Path(td) / "bad_adobe.zip"
            self._write_test_zip(z1, bad_adobe)
            self.assertFalse(verify_release_notices_zip(z1).passed)

            no_ft = self._valid_entries()
            no_ft["NOTICES.txt"] = no_ft["NOTICES.txt"].replace("FreeType", "RemovedLib")  # type: ignore[union-attr]
            z2 = Path(td) / "no_freetype.zip"
            self._write_test_zip(z2, no_ft)
            self.assertFalse(verify_release_notices_zip(z2).passed)

            trunc_ofl = self._valid_entries()
            trunc_ofl["ThirdPartyNotices/MurimDisplay-OFL-1.1.txt"] = "Kaisei Tokumin 2020 The Kaisei Project Authors"
            z3 = Path(td) / "trunc_ofl.zip"
            self._write_test_zip(z3, trunc_ofl)
            self.assertFalse(verify_release_notices_zip(z3).passed)

            bad_utf8 = self._valid_entries()
            bad_utf8["NOTICES.txt"] = b"\xff\xfe\x00\x80"
            z4 = Path(td) / "bad_utf8.zip"
            self._write_test_zip(z4, bad_utf8)
            self.assertFalse(verify_release_notices_zip(z4).passed)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Verify Win64 Shipping ZIP release attribution notices (T-TOOL-06).")
    parser.add_argument("--zip", type=Path, required=True, help="Path to packaged release ZIP archive")
    args = parser.parse_args(argv)
    result = verify_release_notices_zip(args.zip)
    if result.passed:
        print(f"T-TOOL-06 PASS: verified release notices in {args.zip.name}")
        return 0
    for err in result.errors:
        print(f"T-TOOL-06 FAIL: {err}", file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
