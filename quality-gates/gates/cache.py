"""Content-addressed deterministic result cache for quality gates.

Zero third-party dependencies. Cache keys incorporate the gate name, a SHA-256 fingerprint of
all gate implementation files, all gate CLI options, git base/head SHAs, decisions waiver file
hash, and exact SHA-256 content hashes of all target files in scope so dirty working-tree edits
deterministically bust stale entries.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import threading
import time
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

from .common import GateReport
from .scan_context import ScanContext

CACHE_SCHEMA_VERSION = 1
MAX_CACHE_ENTRIES = 500
CACHE_FILE_PREFIX = "twom-gate-"
CACHE_FILE_RE = re.compile(r"^twom-gate-[0-9a-f]{64}\.json$")

_CODE_HASH_LOCK = threading.Lock()
_CODE_HASH_CACHE: Dict[str, str] = {}


def _canonicalize(value: Any) -> Any:
    """Convert nested Python values into deterministic JSON-serializable primitives."""
    if value is None or isinstance(value, (bool, int, float, str)):
        return value
    if isinstance(value, Path):
        return value.as_posix()
    if isinstance(value, dict):
        return {str(k): _canonicalize(v) for k, v in sorted(value.items(), key=lambda kv: str(kv[0]))}
    if isinstance(value, (set, frozenset)):
        items = [_canonicalize(v) for v in value]
        return sorted(items, key=lambda x: json.dumps(x, sort_keys=True, ensure_ascii=True))
    if isinstance(value, (list, tuple)):
        return [_canonicalize(v) for v in value]
    return str(value)


def compute_gate_code_hash(gates_root: Optional[Path] = None) -> str:
    """Compute a deterministic SHA-256 over `quality-gates/gates/*.py` and `run_gates.py` once per process."""
    root = (gates_root or Path(__file__).resolve().parent.parent).resolve()
    root_key = os.path.normcase(str(root))
    with _CODE_HASH_LOCK:
        cached = _CODE_HASH_CACHE.get(root_key)
        if cached is not None:
            return cached

    hasher = hashlib.sha256()
    candidates: List[Path] = []
    gates_dir = root / "gates"
    if gates_dir.is_dir():
        candidates.extend(sorted(gates_dir.glob("*.py")))
    runner = root / "run_gates.py"
    if runner.is_file():
        candidates.append(runner)

    for fp in sorted(set(candidates), key=lambda p: p.relative_to(root).as_posix()):
        rel = fp.relative_to(root).as_posix()
        hasher.update(rel.encode("utf-8"))
        hasher.update(b"\x00")
        try:
            hasher.update(fp.read_bytes())
        except OSError:
            hasher.update(b"MISSING")
        hasher.update(b"\x00")

    digest = hasher.hexdigest()
    with _CODE_HASH_LOCK:
        _CODE_HASH_CACHE[root_key] = digest
    return digest


def _rel_posix(fp: Path, repo: Path) -> str:
    try:
        return fp.relative_to(repo).as_posix()
    except ValueError:
        return fp.as_posix()


def hash_target_files(
    files: Iterable[Path],
    repo: Path,
    ctx: Optional[ScanContext] = None,
) -> Dict[str, str]:
    """Compute sorted `{rel_posix: sha256}` content hashes for all target files."""
    repo_resolved = repo.resolve()
    unique: Dict[str, Path] = {}
    for fp in files:
        p = Path(fp)
        if not p.is_absolute():
            p = repo_resolved / p
        rel = _rel_posix(p, repo_resolved)
        unique[rel] = p

    hashes: Dict[str, str] = {}
    for rel in sorted(unique):
        p = unique[rel]
        if not p.is_file():
            hashes[rel] = "MISSING"
        elif ctx is not None:
            hashes[rel] = ctx.file_sha256(p)
        else:
            hashes[rel] = hashlib.sha256(p.read_bytes()).hexdigest()
    return hashes


def build_repo_state(
    repo: Path,
    target_files: Sequence[Path],
    base_sha: Optional[str] = None,
    head_sha: Optional[str] = None,
    decisions_path: Optional[Path] = None,
    extra_files: Optional[Sequence[Path]] = None,
    ctx: Optional[ScanContext] = None,
) -> Dict[str, Any]:
    """Build the deterministic `repo_state` dict included in every cache key."""
    decisions_hash = ""
    if decisions_path is not None and decisions_path.is_file():
        if ctx is not None:
            decisions_hash = ctx.file_sha256(decisions_path)
        else:
            decisions_hash = hashlib.sha256(decisions_path.read_bytes()).hexdigest()

    all_files: List[Path] = list(target_files)
    if extra_files:
        all_files.extend(extra_files)

    return {
        "base_sha": base_sha or "",
        "head_sha": head_sha or "",
        "decisions_hash": decisions_hash,
        "files": hash_target_files(all_files, repo=repo, ctx=ctx),
    }


def _atomic_write_json(target: Path, payload: Dict[str, Any]) -> None:
    """Write JSON atomically via a same-directory temp file with Windows-safe retry replace."""
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp_name = f".{target.name}.{os.getpid()}.{threading.get_ident()}.tmp"
    tmp_path = target.parent / tmp_name
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")
    try:
        with open(tmp_path, "wb") as fh:
            fh.write(encoded)
            fh.flush()
        delay = 0.01
        for attempt in range(6):
            try:
                os.replace(tmp_path, target)
                return
            except PermissionError:
                if attempt == 5:
                    raise
                time.sleep(delay)
                delay *= 2.0
    finally:
        if tmp_path.exists():
            try:
                tmp_path.unlink()
            except OSError:
                pass


class GateResultCache:
    """Content-addressed disk cache for deterministic PASS/FAIL `GateReport` results."""

    def __init__(
        self,
        cache_dir: Path,
        max_entries: int = MAX_CACHE_ENTRIES,
        gates_root: Optional[Path] = None,
    ) -> None:
        self.cache_dir: Path = Path(cache_dir)
        self.max_entries: int = max(1, int(max_entries))
        self.gates_root: Optional[Path] = gates_root
        self._lock = threading.RLock()

    @property
    def gate_code_hash(self) -> str:
        return compute_gate_code_hash(self.gates_root)

    def make_key(
        self,
        gate_name: str,
        options: Dict[str, Any],
        repo_state: Dict[str, Any],
    ) -> str:
        """Compute deterministic SHA-256 cache key for a gate invocation."""
        key_payload = {
            "schema_version": CACHE_SCHEMA_VERSION,
            "gate_name": str(gate_name),
            "gate_code_hash": self.gate_code_hash,
            "options": _canonicalize(options),
            "repo_state": _canonicalize(repo_state),
        }
        canonical = json.dumps(key_payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
        return hashlib.sha256(canonical.encode("utf-8")).hexdigest()

    def _entry_path(self, key: str) -> Path:
        filename = f"{CACHE_FILE_PREFIX}{key}.json"
        if not CACHE_FILE_RE.fullmatch(filename):
            raise ValueError(f"Invalid cache key: {key!r}")
        return self.cache_dir / filename

    def get(self, key: str) -> Optional[GateReport]:
        """Load a cached `GateReport` (marked `cache_hit=True`) or return `None` on miss/error."""
        try:
            path = self._entry_path(key)
        except ValueError:
            return None
        if not path.is_file():
            return None
        try:
            raw = path.read_bytes()
            envelope = json.loads(raw.decode("utf-8"))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError):
            return None

        if not isinstance(envelope, dict):
            return None
        if envelope.get("schema_version") != CACHE_SCHEMA_VERSION:
            return None
        if envelope.get("key") != key:
            return None
        report_data = envelope.get("report")
        if not isinstance(report_data, dict):
            return None

        try:
            report = GateReport.from_dict(report_data, cache_hit=True)
        except (KeyError, TypeError, ValueError):
            return None

        if report.decision == "BLOCKED":
            return None

        try:
            os.utime(path, None)
        except OSError:
            pass
        return report

    def put(self, key: str, report: GateReport) -> bool:
        """Persist a deterministic PASS/FAIL `GateReport` atomically and prune oldest entries."""
        if report.decision == "BLOCKED":
            return False

        report_dict = dict(report.to_dict())
        report_dict["_finding_prefix"] = report._finding_prefix
        report_dict["_finding_seq"] = report._finding_seq
        report_dict["cache_hit"] = False

        envelope = {
            "schema_version": CACHE_SCHEMA_VERSION,
            "key": key,
            "created_at": time.time(),
            "report": report_dict,
        }
        try:
            target = self._entry_path(key)
        except ValueError:
            return False
        with self._lock:
            try:
                _atomic_write_json(target, envelope)
            except OSError:
                return False
            self._prune_locked()
        return True

    def _prune_locked(self) -> None:
        if not self.cache_dir.is_dir():
            return
        entries: List[Tuple[float, str, Path]] = []
        try:
            with os.scandir(self.cache_dir) as it:
                for entry in it:
                    if not CACHE_FILE_RE.fullmatch(entry.name):
                        continue
                    try:
                        st = entry.stat()
                    except OSError:
                        continue
                    entries.append((st.st_mtime, entry.name, Path(entry.path)))
        except OSError:
            return

        excess = len(entries) - self.max_entries
        if excess <= 0:
            return
        entries.sort(key=lambda item: (item[0], item[1]))
        for _, _, old_path in entries[:excess]:
            if not CACHE_FILE_RE.fullmatch(old_path.name):
                continue
            try:
                old_path.unlink()
            except OSError:
                pass

    def _prune_if_needed(self) -> None:
        with self._lock:
            self._prune_locked()

    def clear(self) -> int:
        """Delete all namespaced cached JSON entries in `cache_dir`; returns count removed."""
        removed = 0
        with self._lock:
            if not self.cache_dir.is_dir():
                return 0
            try:
                with os.scandir(self.cache_dir) as it:
                    for entry in it:
                        if CACHE_FILE_RE.fullmatch(entry.name):
                            try:
                                os.unlink(entry.path)
                                removed += 1
                            except OSError:
                                pass
            except OSError:
                pass
        return removed
