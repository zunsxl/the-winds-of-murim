"""v0.2.1 Packaged Playtest Evidence Subsystem (recorder, comparator, validators)."""

from .comparator import (
    EXPECTED_COMPARATOR_CLIP_KEYS,
    HOME_VALLEY_V016_COMMIT,
    build_legacy_v016_script,
    validate_comparator_bundle,
    verify_comparator_checkout,
)
from .recorder import (
    EvidenceBlockedError,
    encode_png_sequence_to_ffv1_mkv,
    resolve_ffmpeg_bin,
    validate_frame_index_sequence,
    verify_video_integrity,
)
from .validators import (
    DEFAULT_MOTION_SPEED_TARGETS_CM_S,
    PT15_REQUIRED_WINDOWS,
    PT15_TIER_LIMITS,
    audit_camera_frame_pixels,
    join_dual_tier_evidence,
    run_framing_audit,
    validate_contrast_and_glare,
    validate_coverage_ledger,
    validate_pt15_tier_report,
    validate_record_metadata,
    validate_subtle_source_motion,
    validate_wall_light_leak,
    validate_water_motion_clip,
)

__all__ = [
    "DEFAULT_MOTION_SPEED_TARGETS_CM_S",
    "EXPECTED_COMPARATOR_CLIP_KEYS",
    "EvidenceBlockedError",
    "HOME_VALLEY_V016_COMMIT",
    "PT15_REQUIRED_WINDOWS",
    "PT15_TIER_LIMITS",
    "audit_camera_frame_pixels",
    "build_legacy_v016_script",
    "encode_png_sequence_to_ffv1_mkv",
    "join_dual_tier_evidence",
    "resolve_ffmpeg_bin",
    "run_framing_audit",
    "validate_comparator_bundle",
    "validate_contrast_and_glare",
    "validate_coverage_ledger",
    "validate_frame_index_sequence",
    "validate_pt15_tier_report",
    "validate_record_metadata",
    "validate_subtle_source_motion",
    "validate_wall_light_leak",
    "validate_water_motion_clip",
    "verify_comparator_checkout",
    "verify_video_integrity",
]
