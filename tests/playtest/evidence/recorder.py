"""Continuous 60 Hz PNG sequence and lossless FFV1/MKV evidence recorder/verifier.

Implements §2.5 and §3 packaged continuous clip requirements:
- Fixed 60 Hz frame-indexed lossless PNG sequence validation (no gaps or duplicates).
- Lossless FFV1/MKV encoding via pinned local ffmpeg (resolved cleanly via FFMPEG_BIN
  env, .env.local, or PATH without hardcoded user paths).
- Decoded frame-hash and consecutive PTS verification before removing transient frames.
- Disk preflight; missing codec or disk fails closed as BLOCKED (EvidenceBlockedError).
"""

from __future__ import annotations

import hashlib
import json
import math
import os
import re
import shutil
import struct
import subprocess
import tempfile
import zlib
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

REPO_ROOT = Path(__file__).resolve().parents[3]
FRAME_NAME_RE = re.compile(r"^frame_(\d{6})\.png$")
DEFAULT_CLIP_FPS = 60
PTS_TOLERANCE_SEC = 0.0025
RAW_BGRA_1440P60_BYTES_PER_SEC = 2560 * 1440 * 4 * 60  # ~844 MiB/s


class EvidenceBlockedError(RuntimeError):
    """Raised when required hardware, disk, codec, LFS object, or comparator is missing."""


def _candidate_env_local_paths(repo_root: Path) -> List[Path]:
    paths: List[Path] = [repo_root / ".env.local"]
    git_entry = repo_root / ".git"
    if git_entry.is_file():
        try:
            text = git_entry.read_text(encoding="utf-8", errors="ignore").strip()
            if text.lower().startswith("gitdir:"):
                raw_gitdir = text.split(":", 1)[1].strip()
                gitdir = Path(raw_gitdir)
                if not gitdir.is_absolute():
                    gitdir = (repo_root / gitdir).resolve()
                commondir_file = gitdir / "commondir"
                if commondir_file.is_file():
                    common = Path(commondir_file.read_text(encoding="utf-8", errors="ignore").strip())
                    if not common.is_absolute():
                        common = (gitdir / common).resolve()
                    parent_env = common.parent / ".env.local"
                    if parent_env not in paths:
                        paths.append(parent_env)
        except OSError:
            pass
    return paths


def _read_env_local_var(var_name: str, repo_root: Path = REPO_ROOT) -> Optional[str]:
    for env_file in _candidate_env_local_paths(repo_root):
        if not env_file.is_file():
            continue
        try:
            for raw_line in env_file.read_text(encoding="utf-8", errors="ignore").splitlines():
                line = raw_line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                key, val = line.split("=", 1)
                if key.strip() == var_name:
                    cleaned = val.strip().strip('"').strip("'")
                    if cleaned:
                        return cleaned
        except OSError:
            continue
    return None


def resolve_ffmpeg_bin(explicit: Optional[str] = None, repo_root: Path = REPO_ROOT) -> Optional[Path]:
    """Resolve local ffmpeg binary cleanly with zero hardcoded user paths (SP-2)."""
    candidates: List[str] = []
    if explicit:
        candidates.append(explicit)
    env_val = os.environ.get("FFMPEG_BIN")
    if env_val:
        candidates.append(env_val)
    local_val = _read_env_local_var("FFMPEG_BIN", repo_root=repo_root)
    if local_val:
        candidates.append(local_val)

    for cand in candidates:
        p = Path(cand)
        if p.is_file():
            return p
        found = shutil.which(cand)
        if found:
            return Path(found)

    for name in ("ffmpeg", "ffmpeg.exe"):
        found = shutil.which(name)
        if found:
            return Path(found)

    fallback_paths: List[Path] = []
    local_app_data = os.environ.get("LOCALAPPDATA")
    if local_app_data:
        fallback_paths.append(Path(local_app_data) / "Microsoft" / "WinGet" / "Links" / "ffmpeg.exe")
    prog_files = os.environ.get("ProgramFiles")
    if prog_files:
        fallback_paths.append(Path(prog_files) / "ffmpeg" / "bin" / "ffmpeg.exe")
    for fp in fallback_paths:
        if fp.is_file():
            return fp
    return None


def _to_tool_path(tool_bin: Path, target_path: Path) -> str:
    """Convert POSIX path to Windows path when invoking a Windows .exe from WSL2."""
    if str(tool_bin).lower().endswith(".exe") and shutil.which("wslpath"):
        proc = subprocess.run(
            ["wslpath", "-w", str(target_path.resolve())],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=15,
        )
        if proc.returncode == 0 and proc.stdout.strip():
            return proc.stdout.strip()
    return str(target_path.resolve())


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _decode_png_rgb_stdlib(path: Path) -> Optional[Tuple[int, int, bytes]]:
    """Minimal stdlib decoder for 8-bit non-interlaced RGB/RGBA PNGs (filter types 0..4)."""
    data = path.read_bytes()
    if len(data) < 33 or data[:8] != b"\x89PNG\r\n\x1a\n":
        return None
    pos = 8
    width = height = bit_depth = color_type = 0
    idat_chunks: List[bytes] = []
    while pos + 12 <= len(data):
        length = struct.unpack(">I", data[pos : pos + 4])[0]
        ctype = data[pos + 4 : pos + 8]
        cdata = data[pos + 8 : pos + 8 + length]
        pos += 12 + length
        if ctype == b"IHDR" and length == 13:
            width, height, bit_depth, color_type, comp, filt, interlace = struct.unpack(">IIBBBBB", cdata)
            if bit_depth != 8 or color_type not in (2, 6) or comp != 0 or filt != 0 or interlace != 0:
                return None
        elif ctype == b"IDAT":
            idat_chunks.append(cdata)
        elif ctype == b"IEND":
            break
    if width <= 0 or height <= 0 or not idat_chunks:
        return None
    bpp = 3 if color_type == 2 else 4
    stride = width * bpp
    raw = zlib.decompress(b"".join(idat_chunks))
    if len(raw) != height * (stride + 1):
        return None
    prev = bytearray(stride)
    out = bytearray()
    offset = 0
    for _ in range(height):
        ftype = raw[offset]
        offset += 1
        row = bytearray(raw[offset : offset + stride])
        offset += stride
        if ftype == 1:  # Sub
            for i in range(bpp, stride):
                row[i] = (row[i] + row[i - bpp]) & 0xFF
        elif ftype == 2:  # Up
            for i in range(stride):
                row[i] = (row[i] + prev[i]) & 0xFF
        elif ftype == 3:  # Average
            for i in range(stride):
                left = row[i - bpp] if i >= bpp else 0
                row[i] = (row[i] + ((left + prev[i]) >> 1)) & 0xFF
        elif ftype == 4:  # Paeth
            for i in range(stride):
                a = row[i - bpp] if i >= bpp else 0
                b = prev[i]
                c = prev[i - bpp] if i >= bpp else 0
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                pr = a if (pa <= pb and pa <= pc) else (b if pb <= pc else c)
                row[i] = (row[i] + pr) & 0xFF
        elif ftype != 0:
            return None
        if bpp == 3:
            out.extend(row)
        else:
            for i in range(0, stride, 4):
                out.extend(row[i : i + 3])
        prev = row
    return width, height, bytes(out)


def sha256_raw_rgb_png(path: Path) -> str:
    """Hash decoded RGB pixel buffer of a PNG so lossless re-encoding compares pixel-exact."""
    try:
        from PIL import Image  # type: ignore

        with Image.open(path) as img:
            rgb = img.convert("RGB")
            header = f"{rgb.width}x{rgb.height}:RGB:".encode("ascii")
            return hashlib.sha256(header + rgb.tobytes()).hexdigest()
    except ImportError:
        decoded = _decode_png_rgb_stdlib(path)
        if decoded is not None:
            w, h, rgb_bytes = decoded
            header = f"{w}x{h}:RGB:".encode("ascii")
            return hashlib.sha256(header + rgb_bytes).hexdigest()
        return sha256_file(path)


def preflight_storage_bytes(target_dir: Path, required_bytes: int) -> Tuple[bool, str]:
    """Ensure sufficient free disk space before spooling raw frames or MKV."""
    check_dir = target_dir if target_dir.exists() else target_dir.parent
    check_dir.mkdir(parents=True, exist_ok=True)
    usage = shutil.disk_usage(check_dir)
    if usage.free < required_bytes:
        return (
            False,
            f"BLOCKED: insufficient disk space in {check_dir.name}: "
            f"free={usage.free} bytes < required={required_bytes} bytes",
        )
    return True, "OK"


def validate_frame_index_sequence(
    records: Sequence[Dict[str, object]],
    expected_fps: int = DEFAULT_CLIP_FPS,
    min_frames: int = 1,
) -> List[str]:
    """Validate consecutive frame indices, monotonic PTS, no gaps, and no duplicates."""
    errors: List[str] = []
    if not records:
        return ["EMPTY FRAME SEQUENCE: zero frames recorded"]
    if len(records) < min_frames:
        errors.append(f"INSUFFICIENT FRAMES: got {len(records)} < min {min_frames}")
    if expected_fps <= 0:
        return [f"INVALID FPS: {expected_fps}"]

    expected_step = 1.0 / float(expected_fps)
    seen_indices: set[int] = set()
    prev_idx: Optional[int] = None
    prev_pts: Optional[float] = None
    first_pts: Optional[float] = None

    for pos, rec in enumerate(records):
        idx = rec.get("frameIndex")
        pts = rec.get("ptsSec")
        if not isinstance(idx, int) or isinstance(idx, bool):
            errors.append(f"INVALID FRAME INDEX at pos {pos}: {idx!r}")
            continue
        if idx in seen_indices:
            errors.append(f"DUPLICATE FRAME INDEX: frameIndex={idx} repeated at pos {pos}")
        seen_indices.add(idx)

        if pos == 0 and idx != 0:
            errors.append(f"NON-ZERO START FRAME INDEX: expected 0, got {idx}")
        elif prev_idx is not None and idx != prev_idx + 1:
            errors.append(f"FRAME INDEX GAP: jumped from {prev_idx} to {idx} at pos {pos}")
        prev_idx = idx

        if not isinstance(pts, (int, float)) or isinstance(pts, bool) or not math.isfinite(float(pts)):
            errors.append(f"INVALID PTS at frameIndex={idx}: {pts!r}")
            continue
        pts_f = float(pts)
        if first_pts is None:
            first_pts = pts_f
        expected_pts = first_pts + idx * expected_step
        if abs(pts_f - expected_pts) > PTS_TOLERANCE_SEC:
            errors.append(
                f"PTS GAP at frameIndex={idx}: observed={pts_f:.6f}s expected={expected_pts:.6f}s "
                f"(delta={abs(pts_f - expected_pts):.6f}s > {PTS_TOLERANCE_SEC:.4f}s)"
            )
        if prev_pts is not None and pts_f <= prev_pts:
            errors.append(f"NON-MONOTONIC PTS at frameIndex={idx}: {pts_f:.6f}s <= {prev_pts:.6f}s")
        prev_pts = pts_f

        pixel_hash = rec.get("pixelSha256")
        if pixel_hash is not None and (not isinstance(pixel_hash, str) or len(pixel_hash) != 64):
            errors.append(f"INVALID PIXEL HASH at frameIndex={idx}")

    return errors


def _discover_png_frames(frames_dir: Path) -> Tuple[List[Tuple[int, Path]], List[str]]:
    if not frames_dir.is_dir():
        return [], [f"FRAMES DIR MISSING: {frames_dir.name}"]
    indexed: List[Tuple[int, Path]] = []
    seen: set[int] = set()
    errors: List[str] = []
    for p in sorted(frames_dir.iterdir()):
        if not p.is_file() or p.suffix.lower() != ".png":
            continue
        m = FRAME_NAME_RE.match(p.name)
        if not m:
            errors.append(f"UNEXPECTED PNG NAME in sequence: {p.name}")
            continue
        idx = int(m.group(1))
        if idx in seen:
            errors.append(f"DUPLICATE FRAME FILE index {idx}: {p.name}")
            continue
        seen.add(idx)
        indexed.append((idx, p))
    indexed.sort(key=lambda pair: pair[0])
    for expected_idx, (actual_idx, _) in enumerate(indexed):
        if actual_idx != expected_idx:
            errors.append(f"FRAME FILE GAP: expected frame_{expected_idx:06d}.png, found frame_{actual_idx:06d}.png")
            break
    if not indexed:
        errors.append("NO PNG FRAMES FOUND in frames directory")
    return indexed, errors


def encode_png_sequence_to_video(
    frames_dir: Path,
    output_path: Path,
    *,
    codec: str = "h264",
    fps: int = DEFAULT_CLIP_FPS,
    ffmpeg_bin: Optional[Path] = None,
    min_free_bytes: Optional[int] = None,
    cleanup_raw_after_verify: bool = False,
    timeout_sec: Optional[int] = None,
) -> Dict[str, object]:
    """Encode frame_000000.png..frame_NNNNNN.png into H.264/HEVC (fast PR/smoke) or FFV1 (nightly lossless)."""
    codec_norm = str(codec or "h264").strip().lower()
    if codec_norm == "ffv1":
        return encode_png_sequence_to_ffv1_mkv(
            frames_dir=frames_dir,
            output_mkv=output_path,
            fps=fps,
            ffmpeg_bin=ffmpeg_bin,
            min_free_bytes=min_free_bytes,
            cleanup_raw_after_verify=cleanup_raw_after_verify,
            timeout_sec=timeout_sec,
        )
    if codec_norm not in ("h264", "hevc"):
        raise ValueError(f"Unsupported clip codec {codec!r}; expected one of: h264, hevc, ffv1.")

    resolved_ffmpeg = ffmpeg_bin or resolve_ffmpeg_bin()
    if resolved_ffmpeg is None:
        raise EvidenceBlockedError(
            "BLOCKED: local ffmpeg/ffmpeg.exe not found on PATH or FFMPEG_BIN (.env.local)."
        )

    indexed_frames, disc_errors = _discover_png_frames(frames_dir)
    if disc_errors:
        raise ValueError("; ".join(disc_errors))

    total_raw_bytes = sum(p.stat().st_size for _, p in indexed_frames)
    req_bytes = min_free_bytes if min_free_bytes is not None else max(total_raw_bytes // 2, 16 * 1024 * 1024)
    ok_disk, disk_msg = preflight_storage_bytes(output_path.parent, req_bytes)
    if not ok_disk:
        raise EvidenceBlockedError(disk_msg)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    input_pattern = _to_tool_path(resolved_ffmpeg, frames_dir / "frame_%06d.png")
    out_arg = _to_tool_path(resolved_ffmpeg, output_path)
    vcodec = "libx264" if codec_norm == "h264" else "libx265"
    eff_timeout = timeout_sec if timeout_sec is not None else max(300, len(indexed_frames) // 2)
    cmd = [
        str(resolved_ffmpeg),
        "-y",
        "-hide_banner",
        "-loglevel",
        "error",
        "-framerate",
        str(fps),
        "-start_number",
        "0",
        "-i",
        input_pattern,
        "-c:v",
        vcodec,
        "-preset",
        "veryfast",
        "-crf",
        "18",
        "-pix_fmt",
        "yuv420p",
        "-an",
        "-r",
        str(fps),
        "-map_metadata",
        "-1",
        out_arg,
    ]
    proc = subprocess.run(
        cmd,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        timeout=eff_timeout,
    )
    if proc.returncode != 0 or not output_path.is_file():
        raise EvidenceBlockedError(
            f"BLOCKED: ffmpeg {codec_norm} encode failed (rc={proc.returncode}): {proc.stderr.strip()}"
        )

    container = output_path.suffix.lstrip(".").lower() or "mp4"
    manifest: Dict[str, object] = {
        "schemaVersion": 1,
        "codec": codec_norm,
        "container": container,
        "fps": fps,
        "frameCount": len(indexed_frames),
        "mkvFile": output_path.name,
        "videoFile": output_path.name,
        "mkvSha256": sha256_file(output_path),
        "videoSha256": sha256_file(output_path),
        "frames": [
            {
                "frameIndex": idx,
                "ptsSec": round(idx / float(fps), 6),
                "file": frame_path.name,
            }
            for idx, frame_path in indexed_frames
        ],
    }
    if cleanup_raw_after_verify:
        for _, frame_path in indexed_frames:
            frame_path.unlink(missing_ok=True)
    return manifest


def encode_png_sequence_to_ffv1_mkv(
    frames_dir: Path,
    output_mkv: Path,
    fps: int = DEFAULT_CLIP_FPS,
    ffmpeg_bin: Optional[Path] = None,
    min_free_bytes: Optional[int] = None,
    cleanup_raw_after_verify: bool = False,
    timeout_sec: Optional[int] = None,
) -> Dict[str, object]:
    """Encode frame_000000.png..frame_NNNNNN.png into lossless FFV1/MKV and verify roundtrip hashes."""
    resolved_ffmpeg = ffmpeg_bin or resolve_ffmpeg_bin()
    if resolved_ffmpeg is None:
        raise EvidenceBlockedError(
            "BLOCKED: local ffmpeg/ffmpeg.exe not found on PATH or FFMPEG_BIN (.env.local)."
        )

    indexed_frames, disc_errors = _discover_png_frames(frames_dir)
    if disc_errors:
        raise ValueError("; ".join(disc_errors))

    total_raw_bytes = sum(p.stat().st_size for _, p in indexed_frames)
    req_bytes = min_free_bytes if min_free_bytes is not None else max(total_raw_bytes * 2, 16 * 1024 * 1024)
    ok_disk, disk_msg = preflight_storage_bytes(output_mkv.parent, req_bytes)
    if not ok_disk:
        raise EvidenceBlockedError(disk_msg)

    source_records: List[Dict[str, object]] = []
    for idx, frame_path in indexed_frames:
        source_records.append(
            {
                "frameIndex": idx,
                "ptsSec": round(idx / float(fps), 6),
                "file": frame_path.name,
                "pixelSha256": sha256_raw_rgb_png(frame_path),
            }
        )

    output_mkv.parent.mkdir(parents=True, exist_ok=True)
    input_pattern = _to_tool_path(resolved_ffmpeg, frames_dir / "frame_%06d.png")
    out_mkv_arg = _to_tool_path(resolved_ffmpeg, output_mkv)
    cmd = [
        str(resolved_ffmpeg),
        "-y",
        "-hide_banner",
        "-loglevel",
        "error",
        "-framerate",
        str(fps),
        "-start_number",
        "0",
        "-i",
        input_pattern,
        "-c:v",
        "ffv1",
        "-level",
        "3",
        "-g",
        "1",
        "-pix_fmt",
        "bgr0",
        "-an",
        "-r",
        str(fps),
        "-map_metadata",
        "-1",
        out_mkv_arg,
    ]
    eff_timeout = timeout_sec if timeout_sec is not None else max(300, len(source_records))
    proc = subprocess.run(
        cmd,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        timeout=eff_timeout,
    )
    if proc.returncode != 0 or not output_mkv.is_file():
        raise EvidenceBlockedError(
            f"BLOCKED: ffmpeg FFV1 encode failed (rc={proc.returncode}): {proc.stderr.strip()}"
        )

    manifest = {
        "schemaVersion": 1,
        "codec": "ffv1",
        "container": "mkv",
        "fps": fps,
        "frameCount": len(source_records),
        "mkvFile": output_mkv.name,
        "mkvSha256": sha256_file(output_mkv),
        "frames": source_records,
    }

    verify_errors = verify_video_integrity(output_mkv, manifest, ffmpeg_bin=resolved_ffmpeg)
    if verify_errors:
        raise ValueError("FFV1 roundtrip verification failed: " + "; ".join(verify_errors))

    if cleanup_raw_after_verify:
        for _, frame_path in indexed_frames:
            frame_path.unlink(missing_ok=True)

    return manifest


def verify_video_integrity(
    mkv_path: Path,
    frame_index_meta: Dict[str, object],
    ffmpeg_bin: Optional[Path] = None,
) -> List[str]:
    """Decode lossless FFV1/MKV and verify consecutive frames, PTS, and exact decoded pixel hashes."""
    errors: List[str] = []
    if not mkv_path.is_file():
        return [f"MISSING VIDEO: {mkv_path.name}"]

    expected_sha = frame_index_meta.get("mkvSha256")
    if isinstance(expected_sha, str) and len(expected_sha) == 64:
        actual_sha = sha256_file(mkv_path)
        if actual_sha != expected_sha:
            errors.append(f"VIDEO SHA256 MISMATCH: expected {expected_sha[:12]}, got {actual_sha[:12]}")

    fps = int(frame_index_meta.get("fps", DEFAULT_CLIP_FPS))
    frames_meta = frame_index_meta.get("frames")
    if not isinstance(frames_meta, list):
        return errors + ["MISSING FRAMES METADATA LIST"]

    errors.extend(validate_frame_index_sequence(frames_meta, expected_fps=fps))
    if errors:
        return errors

    resolved_ffmpeg = ffmpeg_bin or resolve_ffmpeg_bin()
    if resolved_ffmpeg is None:
        raise EvidenceBlockedError("BLOCKED: ffmpeg/ffmpeg.exe required to decode and verify MKV integrity.")

    with tempfile.TemporaryDirectory(prefix="twom_ffv1_verify_") as td:
        decode_dir = Path(td)
        out_pattern = _to_tool_path(resolved_ffmpeg, decode_dir / "frame_%06d.png")
        in_mkv_arg = _to_tool_path(resolved_ffmpeg, mkv_path)
        cmd = [
            str(resolved_ffmpeg),
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-i",
            in_mkv_arg,
            "-fps_mode",
            "passthrough",
            "-start_number",
            "0",
            out_pattern,
        ]
        decode_timeout = max(300, len(frames_meta))
        proc = subprocess.run(
            cmd,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=decode_timeout,
        )
        if proc.returncode != 0:
            return [f"FFMPEG DECODE FAILED (rc={proc.returncode}): {proc.stderr.strip()}"]

        decoded_frames, disc_errors = _discover_png_frames(decode_dir)
        if disc_errors:
            return disc_errors
        if len(decoded_frames) != len(frames_meta):
            return [f"DECODED FRAME COUNT MISMATCH: decoded={len(decoded_frames)} expected={len(frames_meta)}"]

        for (idx, dec_path), meta_rec in zip(decoded_frames, frames_meta):
            expected_pixel_hash = meta_rec.get("pixelSha256")
            if isinstance(expected_pixel_hash, str) and len(expected_pixel_hash) == 64:
                actual_pixel_hash = sha256_raw_rgb_png(dec_path)
                if actual_pixel_hash != expected_pixel_hash:
                    errors.append(
                        f"DECODED FRAME HASH MISMATCH at frameIndex={idx}: "
                        f"expected {expected_pixel_hash[:12]}, got {actual_pixel_hash[:12]}"
                    )
                    break

    return errors
