#!/usr/bin/env python3
"""Generate or edit images via Google AI Studio (Nano Banana) with fallback signaling.

Attempts image generation using a Google AI Studio API key first. When no key is
configured, quota/credits are exhausted, a recent quota cooldown is active, or
the API endpoint is unreachable (e.g., inside a network-restricted sandbox),
exits with code 42 (FALLBACK_TO_ANTIGRAVITY) so the Designer agent can
immediately fall back to Antigravity's built-in `generate_image` tool.

Zero third-party dependencies (Python 3.10+ standard library only).
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import mimetypes
import os
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

API_URL = "https://generativelanguage.googleapis.com/v1beta/interactions"
API_REVISION = "2026-05-20"
DEFAULT_MODEL = "gemini-nano-banana-3"
FALLBACK_EXIT_CODE = 42
DEFAULT_MANIFEST_REL = Path("ArtSource/NanoBanana_Manifest.json")
MAX_MANIFEST_BYTES = 65536
_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
DEFAULT_COOLDOWN_SECONDS = 900
DEFAULT_TIMEOUT_SECONDS = 180
MAX_REFERENCE_IMAGES = 14

KEY_ENV_VARS = ("GOOGLE_AI_STUDIO_API_KEY", "GEMINI_API_KEY")
PLACEHOLDER_PREFIXES = ("your_", "replace_", "example", "changeme", "<")

QUOTA_OR_BILLING_KEYWORDS = (
    "resource_exhausted",
    "quota",
    "rate limit",
    "rate_limit",
    "credit",
    "credits",
    "billing",
    "payment",
    "exceeded",
    "limit",
    "budget",
    "exhausted",
    "insufficient",
    "free tier",
    "api_key_invalid",
    "api key not valid",
    "api key expired",
)


def _cooldown_file() -> Path:
    xdg_cache = os.environ.get("XDG_CACHE_HOME", "").strip()
    cache_root = Path(xdg_cache) if xdg_cache else (Path.home() / ".cache")
    return cache_root / "antigravity" / "nano_banana_cooldown.json"


def _user_secret_file() -> Path:
    xdg_config = os.environ.get("XDG_CONFIG_HOME", "").strip()
    config_root = Path(xdg_config) if xdg_config else (Path.home() / ".config")
    return config_root / "antigravity" / "aistudio.env"


def _is_usable_key(value: str) -> bool:
    cleaned = value.strip()
    if not cleaned:
        return False
    lowered = cleaned.lower()
    return not any(lowered.startswith(prefix) for prefix in PLACEHOLDER_PREFIXES)


def _parse_env_file(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return values

    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[len("export ") :].strip()
        if "=" not in line:
            continue
        key, raw_val = line.split("=", 1)
        key = key.strip()
        val = raw_val.strip()
        if len(val) >= 2 and val[0] == val[-1] and val[0] in ("'", '"'):
            val = val[1:-1]
        values[key] = val
    return values


def _candidate_env_files() -> list[Path]:
    candidates: list[Path] = [_user_secret_file()]
    cwd = Path.cwd().resolve()
    for parent in (cwd, *cwd.parents):
        env_local = parent / ".env.local"
        if env_local not in candidates:
            candidates.append(env_local)
        if (parent / ".git").exists():
            break
    script_repo_env = Path(__file__).resolve().parents[2] / ".env.local"
    if script_repo_env not in candidates:
        candidates.append(script_repo_env)
    return candidates


def _resolve_api_key() -> tuple[str | None, str | None]:
    for env_name in KEY_ENV_VARS:
        val = os.environ.get(env_name, "").strip()
        if _is_usable_key(val):
            return val, f"env:{env_name}"

    for env_file in _candidate_env_files():
        if not env_file.is_file():
            continue
        parsed = _parse_env_file(env_file)
        for env_name in KEY_ENV_VARS:
            val = parsed.get(env_name, "").strip()
            if _is_usable_key(val):
                return val, f"file:{env_file.name}:{env_name}"

    return None, None


def _read_cooldown() -> dict[str, Any] | None:
    path = _cooldown_file()
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    until = float(data.get("until", 0))
    now = time.time()
    if until <= now:
        try:
            path.unlink(missing_ok=True)
        except OSError:
            pass
        return None
    data["remaining_seconds"] = int(until - now)
    return data


def _write_cooldown(seconds: int, reason: str) -> None:
    if seconds <= 0:
        return
    path = _cooldown_file()
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "until": time.time() + seconds,
            "reason": reason,
            "recorded_at": int(time.time()),
        }
        path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    except OSError:
        pass


def _clear_cooldown() -> None:
    try:
        _cooldown_file().unlink(missing_ok=True)
    except OSError:
        pass


def _infer_mime_type(path: Path, explicit: str | None = None) -> str:
    if explicit:
        return explicit
    suffix = path.suffix.lower()
    mapping = {
        ".png": "image/png",
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".webp": "image/webp",
    }
    if suffix in mapping:
        return mapping[suffix]
    guessed, _ = mimetypes.guess_type(str(path))
    if guessed and guessed.startswith("image/"):
        return guessed
    return "image/png"


def _encode_reference_image(path: Path) -> dict[str, str]:
    if not path.is_file():
        raise FileNotFoundError(f"Reference image not found: {path}")
    raw = path.read_bytes()
    if not raw:
        raise ValueError(f"Reference image is empty: {path}")
    return {
        "type": "image",
        "mime_type": _infer_mime_type(path),
        "data": base64.b64encode(raw).decode("ascii"),
    }


def _extract_image_bytes(response_data: dict[str, Any]) -> tuple[bytes | None, str | None, str | None]:
    """Return (image_bytes, mime_type, model_text) from an Interactions API JSON response."""
    found_b64: str | None = None
    found_mime: str | None = None
    text_parts: list[str] = []

    steps = response_data.get("steps")
    if isinstance(steps, list):
        for step in steps:
            if not isinstance(step, dict):
                continue
            if step.get("type") not in (None, "model_output"):
                continue
            content = step.get("content")
            if not isinstance(content, list):
                continue
            for item in content:
                if not isinstance(item, dict):
                    continue
                item_type = item.get("type")
                if item_type == "image" and isinstance(item.get("data"), str):
                    found_b64 = item["data"]
                    found_mime = item.get("mime_type") or item.get("mimeType")
                elif item_type == "text" and isinstance(item.get("text"), str):
                    text_parts.append(item["text"])

    if not found_b64:
        output_image = response_data.get("output_image")
        if isinstance(output_image, dict) and isinstance(output_image.get("data"), str):
            found_b64 = output_image["data"]
            found_mime = output_image.get("mime_type") or output_image.get("mimeType")

    if not found_b64:
        outputs = response_data.get("outputs")
        if isinstance(outputs, list):
            for item in outputs:
                if isinstance(item, dict) and item.get("type") == "image" and isinstance(item.get("data"), str):
                    found_b64 = item["data"]
                    found_mime = item.get("mime_type") or item.get("mimeType")

    if not found_b64:
        candidates = response_data.get("candidates")
        if isinstance(candidates, list):
            for cand in candidates:
                parts = ((cand or {}).get("content") or {}).get("parts") or []
                for part in parts:
                    inline = (part or {}).get("inlineData") or (part or {}).get("inline_data")
                    if isinstance(inline, dict) and isinstance(inline.get("data"), str):
                        found_b64 = inline["data"]
                        found_mime = inline.get("mimeType") or inline.get("mime_type")

    text_summary = "\n".join(t.strip() for t in text_parts if t.strip()) or None
    if not found_b64:
        return None, None, text_summary

    return base64.b64decode(found_b64), found_mime, text_summary


def _classify_http_error(status_code: int, body: str) -> tuple[bool, bool, str]:
    """Return (should_fallback, should_cooldown, concise_reason)."""
    message = body.strip()
    api_status = ""
    try:
        parsed = json.loads(body)
        err = parsed.get("error") if isinstance(parsed, dict) else None
        if isinstance(err, dict):
            api_status = str(err.get("status") or "")
            message = str(err.get("message") or message)
    except json.JSONDecodeError:
        pass

    combined = f"{api_status} {message}".lower()
    concise = f"HTTP {status_code}"
    if api_status:
        concise += f" {api_status}"
    if message:
        concise += f": {message[:240]}"

    if status_code in (402, 429):
        return True, True, concise
    if status_code in (401, 403):
        if any(k in combined for k in QUOTA_OR_BILLING_KEYWORDS) or status_code == 401:
            return True, True, concise
        return True, False, concise
    if status_code == 400 and any(k in combined for k in QUOTA_OR_BILLING_KEYWORDS):
        return True, True, concise
    if status_code in (500, 502, 503, 504):
        return True, False, concise
    return False, False, concise


def _emit(payload: dict[str, Any], stream: Any = sys.stdout) -> None:
    print(json.dumps(payload, indent=2), file=stream)


def _fallback(reason: str, cooldown_applied: bool = False) -> int:
    _emit(
        {
            "status": "fallback_to_antigravity",
            "action": "Use Antigravity built-in generate_image tool instead.",
            "reason": reason,
            "cooldown_applied": cooldown_applied,
        },
        stream=sys.stderr,
    )
    return FALLBACK_EXIT_CODE


def _parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Generate/edit images via Google AI Studio Nano Banana API with Antigravity fallback signaling."
    )
    parser.add_argument("-p", "--prompt", help="Text prompt describing the image to generate or edit.")
    parser.add_argument("--prompt-file", help="Path to a UTF-8 file containing the prompt.")
    parser.add_argument("-o", "--output", help="Destination file path for the generated image (e.g. out.png).")
    parser.add_argument(
        "-m",
        "--model",
        default=os.environ.get("NANO_BANANA_MODEL", DEFAULT_MODEL),
        help=f"Nano Banana model ID (default: {DEFAULT_MODEL} or $NANO_BANANA_MODEL).",
    )
    parser.add_argument(
        "-i",
        "--ref",
        action="append",
        default=[],
        help="Reference/input image path (repeatable, up to 14 images).",
    )
    parser.add_argument("--aspect-ratio", help="Aspect ratio (e.g., 1:1, 16:9, 9:16, 4:3, 3:2, 21:9).")
    parser.add_argument("--image-size", help="Resolution tier (e.g., 1K, 2K, 4K, 8K).")
    parser.add_argument(
        "--transparent",
        action="store_true",
        help="Request native transparent RGBA PNG background (Nano Banana 3).",
    )
    parser.add_argument("--mime-type", help="Explicit output MIME type (e.g., image/png, image/jpeg).")
    parser.add_argument(
        "--timeout",
        type=int,
        default=DEFAULT_TIMEOUT_SECONDS,
        help=f"HTTP timeout in seconds (default: {DEFAULT_TIMEOUT_SECONDS}).",
    )
    parser.add_argument(
        "--cooldown-seconds",
        type=int,
        default=DEFAULT_COOLDOWN_SECONDS,
        help=f"Cooldown duration after quota/credit exhaustion (default: {DEFAULT_COOLDOWN_SECONDS}; 0 disables).",
    )
    parser.add_argument(
        "--ignore-cooldown",
        action="store_true",
        help="Try Google AI Studio even if a recent quota cooldown marker is active.",
    )
    parser.add_argument(
        "--reset-cooldown",
        action="store_true",
        help="Clear any active quota cooldown marker and exit.",
    )
    parser.add_argument(
        "--status",
        action="store_true",
        help="Report API key detection (without revealing the key) and cooldown status, then exit.",
    )
    parser.add_argument(
        "--manifest",
        type=Path,
        default=DEFAULT_MANIFEST_REL,
        help="Path to ArtSource/NanoBanana_Manifest.json for SHA-256 pinning and verification.",
    )
    parser.add_argument(
        "--verify-manifest",
        action="store_true",
        help="Verify SHA-256 hashes of all accepted outputs recorded in NanoBanana_Manifest.json and exit.",
    )
    parser.add_argument(
        "--force-regenerate",
        action="store_true",
        help="Bypass pinned manifest reuse and call the remote generator even when output SHA-256 matches.",
    )
    return parser.parse_args(argv)


_LFS_POINTER_RE = re.compile(
    r"^version https://git-lfs\.github\.com/spec/v1\r?\n"
    r"oid sha256:([0-9a-f]{64})\r?\n"
    r"size (\d+)\r?\n?$"
)


def compute_sha256(path: Path) -> str:
    """Compute lowercase hexadecimal SHA-256 digest for a file."""
    hasher = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            hasher.update(chunk)
    return hasher.hexdigest()


def _effective_asset_sha256(path: Path) -> str:
    """Return the asset SHA-256, extracting `oid sha256:` when the file is an unhydrated Git LFS v1 pointer."""
    try:
        size = path.stat().st_size
    except OSError:
        return compute_sha256(path)
    if 0 < size <= 512:
        raw = path.read_bytes()
        if raw.startswith(b"version https://git-lfs.github.com/spec/v1"):
            match = _LFS_POINTER_RE.match(raw.decode("utf-8", errors="replace"))
            if match:
                return match.group(1).lower()
    return compute_sha256(path)


def _is_safe_repo_relpath(rel_str: str) -> bool:
    norm = rel_str.replace("\\", "/").strip()
    if not norm or norm.startswith("/") or ":" in norm or ".." in norm.split("/"):
        return False
    return True


def _load_manifest_entries(manifest_path: Path) -> tuple[list[dict[str, str]], list[str]]:
    if not manifest_path.is_file():
        return [], [f"Manifest file not found: {manifest_path}"]
    raw_bytes = manifest_path.read_bytes()
    if len(raw_bytes) > MAX_MANIFEST_BYTES:
        return [], [f"Manifest exceeds {MAX_MANIFEST_BYTES} bytes limit: {manifest_path}"]
    try:
        doc = json.loads(raw_bytes.decode("utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        return [], [f"Invalid manifest JSON ({manifest_path}): {exc}"]

    if not isinstance(doc, dict) or not isinstance(doc.get("schemaVersion"), int) or isinstance(doc.get("schemaVersion"), bool):
        return [], [f"Manifest requires integer schemaVersion: {manifest_path}"]
    if doc["schemaVersion"] != 1:
        return [], [f"Unsupported manifest schemaVersion {doc['schemaVersion']} (expected 1)"]

    entries: list[dict[str, str]] = []
    raw_list = None
    for key in ("outputs", "entries", "assets"):
        if key in doc:
            raw_list = doc.get(key)
            break
    if isinstance(raw_list, list):
        for idx, item in enumerate(raw_list):
            if not isinstance(item, dict):
                return [], [f"Manifest entry #{idx} must be an object"]
            rel = str(item.get("path") or item.get("output") or item.get("file") or "").strip()
            sha = str(item.get("sha256") or "").strip().lower()
            entries.append({"path": rel, "sha256": sha})
    elif isinstance(raw_list, dict):
        for rel_key, val in raw_list.items():
            sha = str(val.get("sha256") if isinstance(val, dict) else val).strip().lower()
            entries.append({"path": str(rel_key).strip(), "sha256": sha})
    else:
        return [], [f"Manifest missing outputs/entries/assets collection: {manifest_path}"]

    return entries, []


def verify_nano_banana_manifest(
    manifest_path: Path,
    repo_root: Path | None = None,
    filter_output: Path | None = None,
) -> tuple[bool, list[str]]:
    """Verify recorded SHA-256 digests in NanoBanana_Manifest.json against files on disk."""
    root = (repo_root or Path.cwd()).resolve()
    entries, load_errors = _load_manifest_entries(manifest_path)
    if load_errors:
        return False, load_errors

    filter_resolved = filter_output.resolve() if filter_output is not None else None
    errors: list[str] = []
    checked = 0
    for entry in entries:
        rel_str = entry["path"]
        expected_sha = entry["sha256"]
        if not _is_safe_repo_relpath(rel_str):
            errors.append(f"Unsafe manifest path rejected: {rel_str!r}")
            continue
        if not _SHA256_RE.match(expected_sha):
            errors.append(f"Invalid SHA-256 digest for {rel_str}: {expected_sha!r}")
            continue
        candidate = (root / rel_str).resolve()
        try:
            candidate.relative_to(root)
        except ValueError:
            errors.append(f"Manifest entry escapes repository root: {rel_str!r}")
            continue
        if filter_resolved is not None and candidate != filter_resolved:
            continue
        checked += 1
        if not candidate.is_file():
            errors.append(f"Missing manifest asset file: {rel_str}")
            continue
        actual_sha = _effective_asset_sha256(candidate)
        if actual_sha != expected_sha:
            errors.append(f"SHA-256 mismatch for {rel_str}: expected {expected_sha}, got {actual_sha}")

    if filter_resolved is not None and checked == 0:
        errors.append(f"Output path not pinned in manifest: {filter_output}")
    return len(errors) == 0, errors


def _lookup_pinned_output(manifest_path: Path, output_path: Path) -> str | None:
    if not manifest_path.is_file():
        return None
    entries, errs = _load_manifest_entries(manifest_path)
    if errs:
        return None
    root = Path.cwd().resolve()
    target = output_path.resolve()
    for entry in entries:
        rel_str = entry["path"]
        sha = entry["sha256"]
        if _is_safe_repo_relpath(rel_str) and _SHA256_RE.match(sha):
            if (root / rel_str).resolve() == target:
                return sha
    return None


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv if argv is not None else sys.argv[1:])

    if args.verify_manifest:
        ok, errs = verify_nano_banana_manifest(
            args.manifest,
            repo_root=Path.cwd(),
            filter_output=Path(args.output) if args.output else None,
        )
        if ok:
            _emit({"status": "ok", "manifest": str(args.manifest), "verified": True})
            return 0
        _emit({"status": "error", "manifest": str(args.manifest), "errors": errs}, stream=sys.stderr)
        return 1

    if args.reset_cooldown:
        _clear_cooldown()
        _emit({"status": "ok", "cooldown_cleared": True})
        return 0

    if args.output and not args.force_regenerate:
        output_candidate = Path(args.output)
        pinned_sha = _lookup_pinned_output(args.manifest, output_candidate)
        if pinned_sha and output_candidate.is_file():
            actual_sha = compute_sha256(output_candidate)
            if actual_sha == pinned_sha:
                _emit(
                    {
                        "status": "ok",
                        "provider": "manifest-pinned",
                        "output": str(output_candidate),
                        "sha256": actual_sha,
                    }
                )
                return 0
            _emit(
                {
                    "status": "error",
                    "reason": (
                        f"Existing output {output_candidate} SHA-256 ({actual_sha}) does not match "
                        f"pinned manifest SHA-256 ({pinned_sha}); pass --force-regenerate to overwrite."
                    ),
                },
                stream=sys.stderr,
            )
            return 1

    api_key, key_source = _resolve_api_key()
    cooldown = _read_cooldown()

    if args.status:
        _emit(
            {
                "status": "ok",
                "api_key_configured": api_key is not None,
                "api_key_source": key_source,
                "default_model": args.model,
                "cooldown_active": cooldown is not None,
                "cooldown_remaining_seconds": cooldown["remaining_seconds"] if cooldown else 0,
                "cooldown_reason": cooldown.get("reason") if cooldown else None,
            }
        )
        return 0

    prompt = args.prompt
    if args.prompt_file:
        try:
            prompt = Path(args.prompt_file).read_text(encoding="utf-8").strip()
        except OSError as exc:
            _emit({"status": "error", "reason": f"Failed to read prompt file: {exc}"}, stream=sys.stderr)
            return 1

    if not prompt or not prompt.strip():
        _emit({"status": "error", "reason": "Missing required --prompt or --prompt-file."}, stream=sys.stderr)
        return 1
    if not args.output:
        _emit({"status": "error", "reason": "Missing required --output path."}, stream=sys.stderr)
        return 1
    if len(args.ref) > MAX_REFERENCE_IMAGES:
        _emit(
            {"status": "error", "reason": f"At most {MAX_REFERENCE_IMAGES} reference images are supported."},
            stream=sys.stderr,
        )
        return 1

    if not api_key:
        return _fallback(
            "No Google AI Studio API key found (checked GOOGLE_AI_STUDIO_API_KEY, GEMINI_API_KEY, "
            "~/.config/antigravity/aistudio.env, and .env.local)."
        )

    if cooldown and not args.ignore_cooldown:
        return _fallback(
            f"Google AI Studio quota cooldown active ({cooldown['remaining_seconds']}s remaining; "
            f"last error: {cooldown.get('reason', 'unknown')}). Pass --ignore-cooldown to retry now."
        )

    output_path = Path(args.output)
    input_blocks: list[dict[str, str]] = [{"type": "text", "text": prompt.strip()}]
    for ref_path_str in args.ref:
        try:
            input_blocks.append(_encode_reference_image(Path(ref_path_str)))
        except (OSError, ValueError) as exc:
            _emit({"status": "error", "reason": str(exc)}, stream=sys.stderr)
            return 1

    response_format: dict[str, Any] = {
        "type": "image",
        "mime_type": "image/png" if args.transparent else _infer_mime_type(output_path, args.mime_type),
    }
    if args.aspect_ratio:
        response_format["aspect_ratio"] = args.aspect_ratio
    if args.image_size:
        response_format["image_size"] = args.image_size
    if args.transparent:
        response_format["background"] = "transparent"

    payload: dict[str, Any] = {
        "model": args.model,
        "input": input_blocks,
        "response_format": response_format,
    }

    req = urllib.request.Request(
        API_URL,
        data=json.dumps(payload).encode("utf-8"),
        method="POST",
        headers={
            "x-goog-api-key": api_key,
            "Content-Type": "application/json",
            "Api-Revision": API_REVISION,
        },
    )

    try:
        with urllib.request.urlopen(req, timeout=args.timeout) as resp:
            raw_body = resp.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as exc:
        err_body = ""
        try:
            err_body = exc.read().decode("utf-8", errors="replace")
        except OSError:
            pass
        should_fallback, should_cooldown, reason = _classify_http_error(exc.code, err_body)
        if should_fallback:
            if should_cooldown:
                _write_cooldown(args.cooldown_seconds, reason)
            return _fallback(reason, cooldown_applied=should_cooldown and args.cooldown_seconds > 0)
        _emit({"status": "error", "reason": reason}, stream=sys.stderr)
        return 1
    except urllib.error.URLError as exc:
        return _fallback(f"Google AI Studio endpoint unreachable: {exc.reason}")
    except TimeoutError:
        return _fallback(f"Google AI Studio request timed out after {args.timeout}s")

    try:
        response_json = json.loads(raw_body)
    except json.JSONDecodeError as exc:
        _emit({"status": "error", "reason": f"Invalid JSON response from Gemini API: {exc}"}, stream=sys.stderr)
        return 1

    image_bytes, mime_type, text_summary = _extract_image_bytes(response_json)
    if not image_bytes:
        reason = "Gemini API returned no image payload."
        if text_summary:
            reason += f" Model message: {text_summary[:240]}"
        _emit({"status": "error", "reason": reason}, stream=sys.stderr)
        return 1

    try:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_bytes(image_bytes)
    except OSError as exc:
        _emit({"status": "error", "reason": f"Failed to write output image: {exc}"}, stream=sys.stderr)
        return 1

    # Clear any stale cooldown on success.
    _clear_cooldown()

    result: dict[str, Any] = {
        "status": "ok",
        "provider": "google-ai-studio",
        "key_source": key_source,
        "model": args.model,
        "output": str(output_path),
        "mime_type": mime_type or response_format["mime_type"],
        "bytes": len(image_bytes),
    }
    if text_summary:
        result["model_note"] = text_summary[:240]
    _emit(result)
    return 0


if __name__ == "__main__":
    sys.exit(main())
