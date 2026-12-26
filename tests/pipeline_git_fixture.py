"""Class-scoped Git setup for the release pipeline integration tests."""

import os
import shutil
import subprocess
import unittest
from pathlib import Path


def use_native_git_on_windows(case: type[unittest.TestCase]) -> None:
    """Avoid a second process per Git call when PATH points at Git for Windows' launcher."""
    if os.name != "nt" or "GIT_EXEC_PATH" in os.environ:
        return
    launcher = shutil.which("git.exe")
    if not launcher or not Path(launcher).is_absolute() or Path(launcher).parent.name.lower() != "cmd":
        return

    # Ask this installation which runtime it uses (e.g. mingw64 or ucrt64).
    # Leave custom layouts alone and keep the launcher available for other tools.
    try:
        exec_path = Path(subprocess.check_output([launcher, "--exec-path"], text=True, timeout=30).strip())
    except (OSError, subprocess.SubprocessError, UnicodeDecodeError):
        return
    prefix = exec_path.parent.parent
    native_bin = prefix / "bin"
    if (
        prefix.parent != Path(launcher).parent.parent
        or exec_path != prefix / "libexec" / "git-core"
        or not (native_bin / "git.exe").is_file()
    ):
        return
    old_path = os.environ["PATH"]
    case.addClassCleanup(os.environ.__setitem__, "PATH", old_path)
    os.environ["PATH"] = str(native_bin) + os.pathsep + old_path
