"""Pure-stdlib environment and WSL path helpers for Blender DCC launcher scripts."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path
from typing import Dict


def load_env_local(repo_root: Path) -> Dict[str, str]:
    """Load key=value overrides from .env.local in repo_root or sibling primary checkout."""
    env_map: Dict[str, str] = {}
    for candidate in (repo_root / ".env.local", repo_root.parent / "the-winds-of-murim" / ".env.local"):
        if candidate.is_file():
            for raw_line in candidate.read_text(encoding="utf-8", errors="replace").splitlines():
                line = raw_line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                env_map[k.strip()] = v.strip().strip('"').strip("'")
            break
    return env_map


def to_tool_path(p: Path, is_windows_exe: bool) -> str:
    """Resolve path for native POSIX or WSL2 -> Windows executable invocation."""
    if is_windows_exe and shutil.which("wslpath"):
        return subprocess.check_output(["wslpath", "-w", str(p.resolve())], text=True).strip()
    return str(p.resolve())
