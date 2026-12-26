"""Python loads this at start-up when its folder is on PYTHONPATH. It lists every file the process opens.

The gates on GitHub use the list to fetch only the Git LFS files that a failing test suite needs.
"""

import os
import sys


def _record_opens(folder: str) -> None:
    log = os.open(os.path.join(folder, f"{os.getpid()}.txt"), os.O_WRONLY | os.O_CREAT | os.O_APPEND)
    seen: set[str] = set()

    def hook(event: str, args: tuple) -> None:
        if event == "open" and args and isinstance(args[0], str) and args[0] not in seen:
            seen.add(args[0])
            os.write(log, (os.path.abspath(args[0]) + "\n").encode("utf-8", "surrogateescape"))

    sys.addaudithook(hook)


if os.environ.get("MURIM_OPENED_FILES_DIR"):
    _record_opens(os.environ["MURIM_OPENED_FILES_DIR"])
