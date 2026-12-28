"""Fixtures for the nightly pipeline tests: real git, real gates and council files, a stand-in GitHub and a stand-in game."""

from __future__ import annotations

import datetime as dt
import json
import shutil
import sys
from pathlib import Path
from typing import Any
from unittest import mock

SCRIPTS_DIR = Path(__file__).resolve().parent
RELEASE_SCRIPTS = SCRIPTS_DIR.parents[1] / "release-pipeline" / "scripts"
for entry in (SCRIPTS_DIR, RELEASE_SCRIPTS):
    if str(entry) not in sys.path:
        sys.path.insert(0, str(entry))

import flow_fixture as fixture
import release_pipeline_flow as flow
import release_pipeline_state as state_mod
import verification_pipeline as night
from flow_fixture import TUPLE_ASSERT, git, write

REPO_ROOT = SCRIPTS_DIR.parents[3]
SEATS = ("codex", "antigravity", "claude")
FIXED_CODE = "def check(value: int) -> int:\n    if value < 0:\n        raise ValueError('negative')\n    return value\n"
GAME_FINDING = flow.make_finding(
    "Live Playtest", "ART-1", "HIGH", "Content/Data/Lamps.json", "The lamps at the south landing are black.", "Restore their colour.",
)


class NightGitHub(fixture.FakeGitHub):
    """Adds what the nightly pipeline asks of GitHub: labels, drafts, new and closed pull requests."""

    def __init__(self, origin: Path) -> None:
        super().__init__(origin)
        self.labels: list[str] = []

    def __call__(self, *args: str) -> str:
        if args[:2] == ("label", "create"):
            self.labels.append(args[2])
            return ""
        if args[0] != "pr" or args[1] in ("list", "view"):
            return super().__call__(*args)
        options = {args[i]: args[i + 1] for i in range(2, len(args) - 1) if args[i].startswith("--")}
        if args[1] == "create":
            number = 100 + len(self.prs)
            self.open_pr(number, options["--head"], isDraft="--draft" in args, title=options["--title"], baseRefName=options["--base"],
                         labels=[options["--label"]], body=Path(options["--body-file"]).read_text(encoding="utf-8"))
            return f"https://github.com/zunsxl/the-winds-of-murim/pull/{number}\n"
        pr = self.prs[int(args[2])]
        if args[1] == "ready":
            pr["isDraft"] = "--undo" in args
        elif args[1] == "edit":
            pr["body"] = Path(options["--body-file"]).read_text(encoding="utf-8")
        elif args[1] == "close":
            pr["state"] = "CLOSED"
        else:
            raise AssertionError(f"Unexpected gh call: {args}")
        return ""


class NightCase(fixture.FlowCase):
    @classmethod
    def setUpClass(cls) -> None:
        super().setUpClass()
        roles = ".agents/skills/verification-pipeline/roles"
        shutil.copytree(REPO_ROOT / roles, cls.trusted / roles)

    def setUp(self) -> None:
        super().setUp()
        config = json.loads(self.config_path.read_text(encoding="utf-8"))
        config["verificationPipeline"]["dispatch"]["stateFile"] = str(self.root / "night.json")
        config["verificationPipeline"].setdefault("cache", {})["gateCacheDir"] = str(self.root / "gate-cache")
        self.config_path.write_text(json.dumps(config), encoding="utf-8")
        self.github = NightGitHub(self.origin)
        self.games: list[dict[str, Any]] = []
        self.played: list[tuple[str, bool]] = []
        self.played_scopes: list[dict[str, Any] | None] = []
        for target, name, value in ((flow, "gh", self.github), (night, "start_stage", self.run_stage), (night.playtest, "play", self.play)):
            patcher = mock.patch.object(target, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        self.backdate_main()

    # Helpers -----------------------------------------------------------------

    def backdate_main(self) -> None:
        """The template's first commit is seconds old. Put it before the window."""
        git(self.work, "checkout", "-q", "main")
        old = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=3)).isoformat()
        with mock.patch.dict("os.environ", {"GIT_COMMITTER_DATE": old, "GIT_AUTHOR_DATE": old}):
            git(self.work, "commit", "-q", "--amend", "--no-edit")
        git(self.work, "push", "-q", "-f", "origin", "main")

    def move_main_elsewhere(self, files: dict[str, str | bytes]) -> None:
        """Main moves from another checkout, so the nightly worktree and its open edits stay as they are."""
        other = self.root / "other"
        git(self.root, "clone", "-q", "-c", "core.autocrlf=false", str(self.origin), str(other))
        for key, value in (("user.name", "Other"), ("user.email", "o@example.com")):
            git(other, "config", key, value)
        for rel, content in files.items():
            write(other, rel, content)
        git(other, "commit", "-qam", "main moved")
        git(other, "push", "-q", "origin", "HEAD:main")

    def play(
        self, _cfg: Any, _repo: Path, sha: str, run_dir: Path, label: str, _changed: list[str],
        *, quick: bool, scope: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        self.played.append((label, quick))
        self.played_scopes.append(scope)
        result = {"status": "played", "reason": "", "findings": [], "captures": [{"file": "a.png"}], "sheets": [], "logs": [], "sha": sha}
        result |= self.games.pop(0) if self.games else {}
        flow.write_json(run_dir / f"playtest-{label}.json", result)
        return result

    def run_stage(self, _pipe: Any, run: dict[str, Any], name: str) -> None:
        """Run a background stage here and now."""
        run_dir = Path(run["runDir"])
        night.result_file(run_dir, name).unlink(missing_ok=True)
        flow.write_json(run_dir / f"{name}.started.json", {"at": state_mod.iso_after(state_mod.utc_now())})
        night.save_run(run)
        self.night("stage", "--run-dir", str(run_dir), "--stage", name)

    def night(self, *args: str, code: int = 0) -> Any:
        with mock.patch.object(flow, "main", night.main):
            return self.run_flow(*args, code=code)

    def begin(self, *extra: str) -> dict[str, Any]:
        """Start a run and stand in its worktree, as T3 would."""
        action = self.night("start", "--repo", str(self.work), *extra)
        self.assertEqual(action["action"], "launch", action)
        launch = action["launch"]["workspaceStrategy"]
        git(self.work, "checkout", "-q", "-B", launch["branch"], launch["baseRef"])
        self.night("attach", "--token", action["token"], "--thread-id", "thread-1")
        self.run_dir = self.root / "night-runs" / action["runId"]
        self.started = self.command("prepare", "--repo", str(self.work))
        return action

    def command(self, name: str, *args: str, code: int = 0) -> Any:
        if name == "collect" and not (self.run_dir / "votes.started.json").exists():
            self.command("ballot")
        return self.night(name, "--run-dir", str(self.run_dir), *args, code=code)

    def submit(self, stage: str, data: dict[str, Any], seat: str = "") -> None:
        file = self.root / f"{stage}-{seat}.json"
        file.write_text(json.dumps(data), encoding="utf-8")
        self.command("submit", "--stage", stage, "--seat", seat, "--file", str(file))

    def review(self, found_by: dict[str, list[dict[str, Any]]] | None = None, seats: tuple[str, ...] = SEATS) -> None:
        head = state_mod.load_json(self.run_dir / "context.json")["headSha"]
        for seat in seats:
            self.submit("council", {"headSha": head, "coverage": "Read every changed file of the range.", "findings": (found_by or {}).get(seat, [])}, seat)

    def audit(self, findings: list[dict[str, Any]] | None = None) -> None:
        """What the art auditor's accepted report leaves behind. Its checks have tests of their own."""
        flow.write_json(self.run_dir / "art-audit.json", {"findings": findings or []})

    def quiet_audit(self) -> None:
        self.review()
        self.audit()

    def verified(self, *args: str) -> dict[str, Any]:
        """Run verify until its second check is over."""
        result = self.command("verify", *args)
        return self.command("verify") if result["status"] == "checking" else result

    def state(self) -> dict[str, Any]:
        return json.loads((self.root / "night.json").read_text(encoding="utf-8"))

    def merge_pr(self, ready: dict[str, Any]) -> None:
        self.assertEqual(self.github.head(self.github.prs[ready["pr"]]), ready["expectedHeadSha"])
        self.assertFalse(self.github.prs[ready["pr"]]["isDraft"])
        self.github.merge(ready["pr"])
