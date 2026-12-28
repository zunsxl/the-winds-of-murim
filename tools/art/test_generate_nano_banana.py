#!/usr/bin/env python3
"""Offline unit tests for tools/art/generate_nano_banana.py.

Never makes live network calls: all HTTP interactions mock urllib.request.urlopen,
and all filesystem/config/cache paths stay inside TemporaryDirectory().
"""

from __future__ import annotations

import base64
import hashlib
import io
import json
import os
import sys
import tempfile
import time
import unittest
import urllib.error
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

_ART_DIR = str(Path(__file__).resolve().parent)
if _ART_DIR not in sys.path:
    sys.path.insert(0, _ART_DIR)

import generate_nano_banana as nb  # noqa: E402

_DUMMY_KEY = "dummy-nb-key"
_TINY_PNG_BYTES = b"\x89PNG\r\n\x1a\n" + b"\x00" * 16
_TINY_PNG_B64 = base64.b64encode(_TINY_PNG_BYTES).decode("ascii")


class _FakeHttpResponse:
    def __init__(self, body: bytes) -> None:
        self._body = body

    def read(self) -> bytes:
        return self._body

    def __enter__(self) -> _FakeHttpResponse:
        return self

    def __exit__(self, *args: object) -> bool:
        return False


def _clean_env(root: Path, extra: dict[str, str] | None = None) -> dict[str, str]:
    env = {
        k: v
        for k, v in os.environ.items()
        if k not in ("GOOGLE_AI_STUDIO_API_KEY", "GEMINI_API_KEY", "NANO_BANANA_MODEL")
    }
    env["XDG_CACHE_HOME"] = str(root / "cache")
    env["XDG_CONFIG_HOME"] = str(root / "config")
    if extra:
        env.update(extra)
    return env


def _run_main(argv: list[str]) -> tuple[int, str, str]:
    out = io.StringIO()
    err = io.StringIO()
    orig_defaults = nb._emit.__defaults__
    nb._emit.__defaults__ = (out,)
    try:
        with redirect_stdout(out), redirect_stderr(err):
            rc = nb.main(argv)
    finally:
        nb._emit.__defaults__ = orig_defaults
    return rc, out.getvalue(), err.getvalue()


class TestKeyAndCooldownHelpers(unittest.TestCase):
    """Cover env parsing, key resolution, candidate files, and cooldown persistence."""

    def test_secret_and_cooldown_paths_with_and_without_xdg(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            with mock.patch.dict(os.environ, _clean_env(root), clear=True):
                self.assertEqual(nb._cooldown_file(), root / "cache" / "antigravity" / "nano_banana_cooldown.json")
                self.assertEqual(nb._user_secret_file(), root / "config" / "antigravity" / "aistudio.env")

            bare = {k: v for k, v in os.environ.items() if k not in ("XDG_CACHE_HOME", "XDG_CONFIG_HOME")}
            with mock.patch.dict(os.environ, bare, clear=True):
                self.assertEqual(nb._cooldown_file(), Path.home() / ".cache" / "antigravity" / "nano_banana_cooldown.json")
                self.assertEqual(nb._user_secret_file(), Path.home() / ".config" / "antigravity" / "aistudio.env")

    def test_is_usable_key_and_parse_env_file(self) -> None:
        self.assertFalse(nb._is_usable_key(""))
        self.assertFalse(nb._is_usable_key("   "))
        for bad in ("your_key", "REPLACE_ME", "example-1", "changeme", "<key>"):
            self.assertFalse(nb._is_usable_key(bad))
        self.assertTrue(nb._is_usable_key(_DUMMY_KEY))

        with tempfile.TemporaryDirectory() as td:
            missing = Path(td) / "missing.env"
            self.assertEqual(nb._parse_env_file(missing), {})

            env_file = Path(td) / "sample.env"
            env_file.write_text(
                "# comment\n"
                "\n"
                "MALFORMED_LINE\n"
                f"export GOOGLE_AI_STUDIO_API_KEY='{_DUMMY_KEY}'\n"
                'GEMINI_API_KEY="dummy-second"\n'
                "PLAIN=rawval\n",
                encoding="utf-8",
            )
            parsed = nb._parse_env_file(env_file)
            self.assertEqual(parsed["GOOGLE_AI_STUDIO_API_KEY"], _DUMMY_KEY)
            self.assertEqual(parsed["GEMINI_API_KEY"], "dummy-second")
            self.assertEqual(parsed["PLAIN"], "rawval")

    def test_candidate_env_files_and_resolve_api_key(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / ".git").mkdir()
            sub = root / "sub"
            sub.mkdir()
            with (
                mock.patch.dict(os.environ, _clean_env(root), clear=True),
                mock.patch.object(Path, "cwd", return_value=sub),
            ):
                cands = nb._candidate_env_files()
                self.assertIn(sub / ".env.local", cands)
                self.assertIn(root / ".env.local", cands)

            # Env var resolution (second env var when first is placeholder)
            env_vars = _clean_env(root, {"GOOGLE_AI_STUDIO_API_KEY": "your_placeholder", "GEMINI_API_KEY": _DUMMY_KEY})
            with mock.patch.dict(os.environ, env_vars, clear=True):
                key, src = nb._resolve_api_key()
            self.assertEqual((key, src), (_DUMMY_KEY, "env:GEMINI_API_KEY"))

            # File resolution
            secret_file = root / "config" / "antigravity" / "aistudio.env"
            secret_file.parent.mkdir(parents=True)
            secret_file.write_text(f"GOOGLE_AI_STUDIO_API_KEY={_DUMMY_KEY}\n", encoding="utf-8")
            with (
                mock.patch.dict(os.environ, _clean_env(root), clear=True),
                mock.patch.object(nb, "_candidate_env_files", return_value=[root / "missing.env", secret_file]),
            ):
                key_f, src_f = nb._resolve_api_key()
            self.assertEqual((key_f, src_f), (_DUMMY_KEY, "file:aistudio.env:GOOGLE_AI_STUDIO_API_KEY"))

            # No key found
            with (
                mock.patch.dict(os.environ, _clean_env(root), clear=True),
                mock.patch.object(nb, "_candidate_env_files", return_value=[root / "missing.env"]),
            ):
                self.assertEqual(nb._resolve_api_key(), (None, None))

    def test_cooldown_read_write_expiry_and_oserror_tolerance(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            with mock.patch.dict(os.environ, _clean_env(root), clear=True):
                self.assertIsNone(nb._read_cooldown())

                # Zero or negative seconds does not write
                nb._write_cooldown(0, "ignored")
                self.assertIsNone(nb._read_cooldown())

                # Active cooldown
                nb._write_cooldown(120, "quota hit")
                cd = nb._read_cooldown()
                self.assertIsNotNone(cd)
                assert cd is not None
                self.assertGreater(cd["remaining_seconds"], 0)
                self.assertEqual(cd["reason"], "quota hit")

                # Clear cooldown
                nb._clear_cooldown()
                self.assertIsNone(nb._read_cooldown())

                # Invalid JSON returns None
                cd_path = nb._cooldown_file()
                cd_path.parent.mkdir(parents=True, exist_ok=True)
                cd_path.write_text("{bad-json", encoding="utf-8")
                self.assertIsNone(nb._read_cooldown())

                # Expired cooldown gets unlinked (and tolerates unlink OSError)
                cd_path.write_text(json.dumps({"until": time.time() - 10, "reason": "old"}), encoding="utf-8")
                with mock.patch.object(Path, "unlink", side_effect=OSError("locked")):
                    self.assertIsNone(nb._read_cooldown())
                self.assertIsNone(nb._read_cooldown())
                self.assertFalse(cd_path.exists())

                # Write / clear OSError tolerance
                with mock.patch.object(Path, "mkdir", side_effect=OSError("ro")):
                    nb._write_cooldown(60, "test")
                with mock.patch.object(Path, "unlink", side_effect=OSError("ro")):
                    nb._clear_cooldown()


class TestMediaAndResponseParsing(unittest.TestCase):
    """Cover MIME detection, reference encoding, response payload extraction, and HTTP error classification."""

    def test_infer_mime_type_and_encode_reference(self) -> None:
        self.assertEqual(nb._infer_mime_type(Path("x.bin"), "image/custom"), "image/custom")
        self.assertEqual(nb._infer_mime_type(Path("a.png")), "image/png")
        self.assertEqual(nb._infer_mime_type(Path("a.JPG")), "image/jpeg")
        self.assertEqual(nb._infer_mime_type(Path("a.webp")), "image/webp")
        self.assertEqual(nb._infer_mime_type(Path("a.gif")), "image/gif")
        self.assertEqual(nb._infer_mime_type(Path("a.unknownext999")), "image/png")

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            with self.assertRaises(FileNotFoundError):
                nb._encode_reference_image(root / "missing.png")
            empty = root / "empty.png"
            empty.write_bytes(b"")
            with self.assertRaises(ValueError):
                nb._encode_reference_image(empty)
            valid = root / "ref.jpg"
            valid.write_bytes(b"\xff\xd8\xff\xd9")
            block = nb._encode_reference_image(valid)
            self.assertEqual(block["type"], "image")
            self.assertEqual(block["mime_type"], "image/jpeg")
            self.assertEqual(base64.b64decode(block["data"]), b"\xff\xd8\xff\xd9")

    def test_extract_image_bytes_all_response_schemas(self) -> None:
        # 1. Interactions `steps` with ignored items and text note
        steps_resp = {
            "steps": [
                "not-a-dict",
                {"type": "thought", "content": [{"type": "text", "text": "skip"}]},
                {"type": "model_output", "content": "not-a-list"},
                {
                    "type": "model_output",
                    "content": [
                        "not-a-dict",
                        {"type": "text", "text": "  rendered ok  "},
                        {"type": "image", "mimeType": "image/webp", "data": _TINY_PNG_B64},
                    ],
                },
            ]
        }
        img, mime, note = nb._extract_image_bytes(steps_resp)
        self.assertEqual((img, mime, note), (_TINY_PNG_BYTES, "image/webp", "rendered ok"))

        # 2. `output_image`
        img2, mime2, note2 = nb._extract_image_bytes(
            {"output_image": {"mime_type": "image/png", "data": _TINY_PNG_B64}}
        )
        self.assertEqual((img2, mime2, note2), (_TINY_PNG_BYTES, "image/png", None))

        # 3. `outputs`
        img3, mime3, _ = nb._extract_image_bytes(
            {"outputs": [{"type": "image", "mime_type": "image/jpeg", "data": _TINY_PNG_B64}]}
        )
        self.assertEqual((img3, mime3), (_TINY_PNG_BYTES, "image/jpeg"))

        # 4. `candidates` (Gemini inlineData)
        img4, mime4, _ = nb._extract_image_bytes(
            {"candidates": [{"content": {"parts": [{"inlineData": {"mimeType": "image/png", "data": _TINY_PNG_B64}}]}}]}
        )
        self.assertEqual((img4, mime4), (_TINY_PNG_BYTES, "image/png"))

        # 5. Missing image with text summary
        img5, mime5, note5 = nb._extract_image_bytes(
            {"steps": [{"type": "model_output", "content": [{"type": "text", "text": "safety blocked"}]}]}
        )
        self.assertEqual((img5, mime5, note5), (None, None, "safety blocked"))

    def test_classify_http_error_matrix(self) -> None:
        body_quota = json.dumps({"error": {"status": "RESOURCE_EXHAUSTED", "message": "Quota exceeded"}})
        self.assertEqual(nb._classify_http_error(429, body_quota)[:2], (True, True))
        self.assertEqual(nb._classify_http_error(402, "payment required")[:2], (True, True))
        self.assertEqual(nb._classify_http_error(401, "unauthorized")[:2], (True, True))
        self.assertEqual(nb._classify_http_error(403, body_quota)[:2], (True, True))
        self.assertEqual(nb._classify_http_error(403, "forbidden model")[:2], (True, False))
        self.assertEqual(nb._classify_http_error(400, "free tier exhausted")[:2], (True, True))
        self.assertEqual(nb._classify_http_error(400, "bad prompt syntax")[:2], (False, False))
        self.assertEqual(nb._classify_http_error(503, "service unavailable")[:2], (True, False))
        self.assertEqual(nb._classify_http_error(404, "not found")[:2], (False, False))


class TestManifestVerification(unittest.TestCase):
    """Cover SHA-256, Git LFS pointer extraction, manifest loading, and verification edge cases."""

    def test_effective_sha256_and_safe_relpath(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            real_file = root / "asset.png"
            real_file.write_bytes(_TINY_PNG_BYTES)
            expected = hashlib.sha256(_TINY_PNG_BYTES).hexdigest()
            self.assertEqual(nb._effective_asset_sha256(real_file), expected)

            # Valid LFS v1 pointer
            oid = "b" * 64
            lfs = root / "ptr.png"
            lfs.write_text(f"version https://git-lfs.github.com/spec/v1\noid sha256:{oid}\nsize 1234\n", encoding="utf-8")
            self.assertEqual(nb._effective_asset_sha256(lfs), oid)

            # Malformed LFS header falls back to raw file digest
            bad_lfs = root / "bad_ptr.png"
            bad_lfs.write_text("version https://git-lfs.github.com/spec/v1\nbroken\n", encoding="utf-8")
            self.assertEqual(nb._effective_asset_sha256(bad_lfs), nb.compute_sha256(bad_lfs))

            # stat() OSError fallback
            with (
                mock.patch.object(Path, "stat", side_effect=OSError("no stat")),
                mock.patch.object(nb, "compute_sha256", return_value="c" * 64),
            ):
                self.assertEqual(nb._effective_asset_sha256(real_file), "c" * 64)

        self.assertTrue(nb._is_safe_repo_relpath("ArtSource/a.png"))
        for bad in ("", "/abs/a.png", "C:/a.png", "../escape.png", "a/../b.png"):
            self.assertFalse(nb._is_safe_repo_relpath(bad))

    def test_load_manifest_entries_formats_and_errors(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            sha = "a" * 64

            # Missing
            _, errs = nb._load_manifest_entries(root / "none.json")
            self.assertIn("not found", errs[0])

            # Oversized
            big = root / "big.json"
            big.write_bytes(b" " * (nb.MAX_MANIFEST_BYTES + 1))
            _, errs = nb._load_manifest_entries(big)
            self.assertIn("exceeds", errs[0])

            # Invalid JSON
            bad_json = root / "bad.json"
            bad_json.write_text("{", encoding="utf-8")
            _, errs = nb._load_manifest_entries(bad_json)
            self.assertIn("Invalid manifest JSON", errs[0])

            # Invalid schemaVersion (bool & wrong int)
            for doc, msg in (
                ({"schemaVersion": True, "outputs": []}, "integer schemaVersion"),
                ({"schemaVersion": 2, "outputs": []}, "Unsupported manifest schemaVersion"),
                ({"schemaVersion": 1, "outputs": ["not-obj"]}, "must be an object"),
                ({"schemaVersion": 1}, "missing outputs/entries/assets"),
            ):
                mf = root / "mf.json"
                mf.write_text(json.dumps(doc), encoding="utf-8")
                _, errs = nb._load_manifest_entries(mf)
                self.assertTrue(any(msg in e for e in errs), f"Expected {msg} in {errs}")

            # List schema (`entries`) & Dict schema (`assets`)
            mf_list = root / "list.json"
            mf_list.write_text(json.dumps({"schemaVersion": 1, "entries": [{"file": "a.png", "sha256": sha}]}), encoding="utf-8")
            entries, errs = nb._load_manifest_entries(mf_list)
            self.assertEqual(errs, [])
            self.assertEqual(entries, [{"path": "a.png", "sha256": sha}])

            mf_dict = root / "dict.json"
            mf_dict.write_text(
                json.dumps({"schemaVersion": 1, "assets": {"a.png": sha, "b.png": {"sha256": sha}}}),
                encoding="utf-8",
            )
            entries_d, errs_d = nb._load_manifest_entries(mf_dict)
            self.assertEqual(errs_d, [])
            self.assertEqual(len(entries_d), 2)

    def test_verify_manifest_and_lookup_pinned(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            asset = root / "a.png"
            asset.write_bytes(_TINY_PNG_BYTES)
            sha = nb.compute_sha256(asset)
            other = root / "other.png"
            other.write_bytes(b"different")

            # Valid + filtered match + filtered miss
            mf = root / "manifest.json"
            mf.write_text(
                json.dumps({"schemaVersion": 1, "outputs": [{"path": "a.png", "sha256": sha}]}),
                encoding="utf-8",
            )
            self.assertEqual(nb.verify_nano_banana_manifest(mf, repo_root=root), (True, []))
            self.assertEqual(nb.verify_nano_banana_manifest(mf, repo_root=root, filter_output=asset), (True, []))
            ok_miss, errs_miss = nb.verify_nano_banana_manifest(mf, repo_root=root, filter_output=other)
            self.assertFalse(ok_miss)
            self.assertIn("not pinned", errs_miss[0])

            # Reject unsafe path, bad sha, missing file, mismatch
            mf_err = root / "err.json"
            mf_err.write_text(
                json.dumps(
                    {
                        "schemaVersion": 1,
                        "outputs": [
                            {"path": "../escape.png", "sha256": sha},
                            {"path": "a.png", "sha256": "not-a-sha"},
                            {"path": "missing.png", "sha256": sha},
                            {"path": "other.png", "sha256": sha},
                        ],
                    }
                ),
                encoding="utf-8",
            )
            ok_e, errs_e = nb.verify_nano_banana_manifest(mf_err, repo_root=root)
            self.assertFalse(ok_e)
            self.assertEqual(len(errs_e), 4)

            # Escape check when resolved path leaves repo root
            mf_esc = root / "esc.json"
            mf_esc.write_text(json.dumps({"schemaVersion": 1, "outputs": [{"path": "link.png", "sha256": sha}]}), encoding="utf-8")
            outside = Path(td).parent / "outside_target.png"
            orig_resolve = Path.resolve

            def _fake_resolve(self_path: Path, strict: bool = False) -> Path:
                if self_path.name == "link.png":
                    return outside
                return orig_resolve(self_path, strict=strict)

            with mock.patch.object(Path, "resolve", _fake_resolve):
                ok_esc, errs_esc = nb.verify_nano_banana_manifest(mf_esc, repo_root=root)
            self.assertFalse(ok_esc)
            self.assertIn("escapes repository root", errs_esc[0])

            # _lookup_pinned_output: missing manifest, corrupt manifest, hit, miss
            with mock.patch.object(Path, "cwd", return_value=root):
                self.assertIsNone(nb._lookup_pinned_output(root / "no.json", asset))
                bad_mf = root / "bad.json"
                bad_mf.write_text("{", encoding="utf-8")
                self.assertIsNone(nb._lookup_pinned_output(bad_mf, asset))
                self.assertEqual(nb._lookup_pinned_output(mf, asset), sha)
                self.assertIsNone(nb._lookup_pinned_output(mf, other))


class TestMainCliFlows(unittest.TestCase):
    """Cover every CLI flag, validation error, fallback exit code 42, and mocked HTTP flow."""

    def test_verify_manifest_reset_cooldown_and_status(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            asset = root / "out.png"
            asset.write_bytes(_TINY_PNG_BYTES)
            sha = nb.compute_sha256(asset)
            mf = root / "manifest.json"
            mf.write_text(json.dumps({"schemaVersion": 1, "outputs": [{"path": "out.png", "sha256": sha}]}), encoding="utf-8")

            with (
                mock.patch.dict(os.environ, _clean_env(root), clear=True),
                mock.patch.object(Path, "cwd", return_value=root),
                mock.patch.object(nb, "_candidate_env_files", return_value=[]),
            ):
                rc, out, _ = _run_main(["--verify-manifest", "--manifest", str(mf), "--output", str(asset)])
                self.assertEqual(rc, 0)
                self.assertTrue(json.loads(out)["verified"])

                rc_fail, _, err_fail = _run_main(["--verify-manifest", "--manifest", str(root / "missing.json")])
                self.assertEqual(rc_fail, 1)
                self.assertIn("errors", json.loads(err_fail))

                nb._write_cooldown(90, "rate limit")
                rc_st, out_st, _ = _run_main(["--status"])
                self.assertEqual(rc_st, 0)
                st_data = json.loads(out_st)
                self.assertFalse(st_data["api_key_configured"])
                self.assertTrue(st_data["cooldown_active"])

                rc_rst, out_rst, _ = _run_main(["--reset-cooldown"])
                self.assertEqual(rc_rst, 0)
                self.assertTrue(json.loads(out_rst)["cooldown_cleared"])

    def test_manifest_pinned_reuse_and_mismatch(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            asset = root / "pinned.png"
            asset.write_bytes(_TINY_PNG_BYTES)
            sha = nb.compute_sha256(asset)
            mf = root / "manifest.json"
            mf.write_text(json.dumps({"schemaVersion": 1, "outputs": [{"path": "pinned.png", "sha256": sha}]}), encoding="utf-8")

            with (
                mock.patch.dict(os.environ, _clean_env(root), clear=True),
                mock.patch.object(Path, "cwd", return_value=root),
            ):
                rc, out, _ = _run_main(["--manifest", str(mf), "-o", str(asset), "-p", "ignored"])
                self.assertEqual(rc, 0)
                self.assertEqual(json.loads(out)["provider"], "manifest-pinned")

                asset.write_bytes(b"tampered")
                rc_m, _, err_m = _run_main(["--manifest", str(mf), "-o", str(asset), "-p", "ignored"])
                self.assertEqual(rc_m, 1)
                self.assertIn("force-regenerate", err_m)

    def test_validation_errors_and_fallback_without_network(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            out_path = root / "gen.png"
            env = _clean_env(root)
            with (
                mock.patch.dict(os.environ, env, clear=True),
                mock.patch.object(nb, "_candidate_env_files", return_value=[]),
            ):
                # Prompt file unreadable
                rc, _, err = _run_main(["--prompt-file", str(root / "no_prompt.txt"), "-o", str(out_path)])
                self.assertEqual(rc, 1)
                self.assertIn("Failed to read prompt file", err)

                # Missing prompt
                rc, _, err = _run_main(["-o", str(out_path)])
                self.assertEqual(rc, 1)
                self.assertIn("Missing required --prompt", err)

                # Missing output
                rc, _, err = _run_main(["-p", "mountain ink painting"])
                self.assertEqual(rc, 1)
                self.assertIn("Missing required --output", err)

                # Too many reference images
                too_many = ["-p", "test", "-o", str(out_path)]
                for i in range(nb.MAX_REFERENCE_IMAGES + 1):
                    too_many.extend(["-i", f"ref_{i}.png"])
                rc, _, err = _run_main(too_many)
                self.assertEqual(rc, 1)
                self.assertIn("At most", err)

                # Missing API key -> fallback exit code 42
                pfile = root / "prompt.txt"
                pfile.write_text("ink cliff at dawn\n", encoding="utf-8")
                rc, _, err = _run_main(["--prompt-file", str(pfile), "-o", str(out_path)])
                self.assertEqual(rc, nb.FALLBACK_EXIT_CODE)
                self.assertEqual(json.loads(err)["status"], "fallback_to_antigravity")

            # Active cooldown -> fallback exit code 42
            with mock.patch.dict(os.environ, _clean_env(root, {"GEMINI_API_KEY": _DUMMY_KEY}), clear=True):
                nb._write_cooldown(300, "quota exhausted")
                rc, _, err = _run_main(["-p", "mist", "-o", str(out_path)])
                self.assertEqual(rc, nb.FALLBACK_EXIT_CODE)
                self.assertIn("cooldown active", err)

                # Missing reference image with --ignore-cooldown -> exit 1
                rc_ref, _, err_ref = _run_main(
                    ["-p", "mist", "-o", str(out_path), "--ignore-cooldown", "-i", str(root / "missing.png")]
                )
                self.assertEqual(rc_ref, 1)
                self.assertIn("Reference image not found", err_ref)

    def test_http_success_and_error_paths(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            out_path = root / "sub" / "result.png"
            ref_img = root / "ref.png"
            ref_img.write_bytes(_TINY_PNG_BYTES)
            env = _clean_env(root, {"GOOGLE_AI_STUDIO_API_KEY": _DUMMY_KEY})

            with mock.patch.dict(os.environ, env, clear=True):
                # 1. Full success with ref image, aspect-ratio, image-size, transparent, and model note
                captured_req: dict[str, object] = {}

                def _ok_urlopen(req: object, timeout: int = 0) -> _FakeHttpResponse:
                    captured_req["body"] = json.loads(req.data.decode("utf-8"))  # type: ignore[attr-defined]
                    captured_req["timeout"] = timeout
                    payload = {
                        "steps": [
                            {
                                "type": "model_output",
                                "content": [
                                    {"type": "text", "text": "painted cleanly"},
                                    {"type": "image", "mime_type": "image/png", "data": _TINY_PNG_B64},
                                ],
                            }
                        ]
                    }
                    return _FakeHttpResponse(json.dumps(payload).encode("utf-8"))

                with mock.patch.object(nb.urllib.request, "urlopen", side_effect=_ok_urlopen):
                    rc, out, _ = _run_main(
                        [
                            "-p",
                            "bamboo scroll",
                            "-o",
                            str(out_path),
                            "-i",
                            str(ref_img),
                            "--aspect-ratio",
                            "16:9",
                            "--image-size",
                            "2K",
                            "--transparent",
                            "--timeout",
                            "45",
                        ]
                    )
                self.assertEqual(rc, 0)
                self.assertEqual(out_path.read_bytes(), _TINY_PNG_BYTES)
                res_json = json.loads(out)
                self.assertEqual(res_json["provider"], "google-ai-studio")
                self.assertEqual(res_json["model_note"], "painted cleanly")
                req_fmt = captured_req["body"]["response_format"]  # type: ignore[index]
                self.assertEqual(req_fmt["aspect_ratio"], "16:9")
                self.assertEqual(req_fmt["image_size"], "2K")
                self.assertEqual(req_fmt["background"], "transparent")

                # 2. HTTP 429 -> cooldown written + exit 42
                err_429 = urllib.error.HTTPError(
                    nb.API_URL, 429, "Too Many Requests", {}, io.BytesIO(b'{"error":{"status":"RESOURCE_EXHAUSTED","message":"limit"}}')
                )
                with mock.patch.object(nb.urllib.request, "urlopen", side_effect=err_429):
                    rc429, _, e429 = _run_main(["-p", "test", "-o", str(out_path)])
                self.assertEqual(rc429, nb.FALLBACK_EXIT_CODE)
                self.assertTrue(json.loads(e429)["cooldown_applied"])
                nb._clear_cooldown()

                # 3. HTTP 400 non-quota with broken err.read() -> exit 1
                err_400 = urllib.error.HTTPError(nb.API_URL, 400, "Bad Request", {}, None)
                with (
                    mock.patch.object(err_400, "read", side_effect=OSError("closed")),
                    mock.patch.object(nb.urllib.request, "urlopen", side_effect=err_400),
                ):
                    rc400, _, _ = _run_main(["-p", "test", "-o", str(out_path)])
                self.assertEqual(rc400, 1)

                # 4. URLError and TimeoutError -> exit 42
                with mock.patch.object(nb.urllib.request, "urlopen", side_effect=urllib.error.URLError("offline")):
                    rc_url, _, _ = _run_main(["-p", "test", "-o", str(out_path)])
                self.assertEqual(rc_url, nb.FALLBACK_EXIT_CODE)

                with mock.patch.object(nb.urllib.request, "urlopen", side_effect=TimeoutError("slow")):
                    rc_to, _, _ = _run_main(["-p", "test", "-o", str(out_path)])
                self.assertEqual(rc_to, nb.FALLBACK_EXIT_CODE)

                # 5. Invalid JSON response -> exit 1
                with mock.patch.object(nb.urllib.request, "urlopen", return_value=_FakeHttpResponse(b"not-json")):
                    rc_j, _, e_j = _run_main(["-p", "test", "-o", str(out_path)])
                self.assertEqual(rc_j, 1)
                self.assertIn("Invalid JSON response", e_j)

                # 6. No image payload with model message -> exit 1
                no_img = json.dumps(
                    {"steps": [{"type": "model_output", "content": [{"type": "text", "text": "refused"}]}]}
                ).encode("utf-8")
                with mock.patch.object(nb.urllib.request, "urlopen", return_value=_FakeHttpResponse(no_img)):
                    rc_ni, _, e_ni = _run_main(["-p", "test", "-o", str(out_path)])
                self.assertEqual(rc_ni, 1)
                self.assertIn("Model message: refused", e_ni)

                # 7. Output write OSError -> exit 1
                ok_body = json.dumps({"output_image": {"mime_type": "image/png", "data": _TINY_PNG_B64}}).encode("utf-8")
                with (
                    mock.patch.object(nb.urllib.request, "urlopen", return_value=_FakeHttpResponse(ok_body)),
                    mock.patch.object(Path, "write_bytes", side_effect=OSError("disk full")),
                ):
                    rc_wr, _, e_wr = _run_main(["-p", "test", "-o", str(out_path)])
                self.assertEqual(rc_wr, 1)
                self.assertIn("Failed to write output image", e_wr)


if __name__ == "__main__":
    unittest.main()
