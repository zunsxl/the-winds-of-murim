"""Collision channels got their names after some maps were saved. The old names on disk need a redirect. No Unreal."""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
CHANNEL = re.compile(r"^\+DefaultChannelResponses=\(Channel=ECC_(\w+),DefaultResponse=ECR_(\w+),.*Name=\"(\w+)\"\)", re.M)
REDIRECT = re.compile(r"^\+CollisionChannelRedirects=\(OldName=\"(\w+)\",NewName=\"(\w+)\"\)", re.M)
SAVED = re.compile(rb"\0((?:Game|Engine)TraceChannel\d+)(?=\0)")


class SavedChannels(unittest.TestCase):
    def test_a_saved_ignore_survives_the_naming_of_its_channel(self):
        """Without a redirect Unreal drops the entry and uses the default. For the ghost camera and door leaves that is
        Block, which made one solid of the PCG volumes around Home Valley, for the player as for the recorder."""
        config = (ROOT / "Config/DefaultEngine.ini").read_text(encoding="utf-8")
        named = {old: (name, default) for old, default, name in CHANNEL.findall(config)}
        self.assertEqual(named["GameTraceChannel3"], ("MurimGhostCamera", "Block"))
        redirects, found = dict(REDIRECT.findall(config)), {}
        files = [p for folder in ("__ExternalActors__/Maps", "Maps") for p in (ROOT / "Content" / folder).rglob("*")
                 if p.suffix in (".uasset", ".umap")]
        for path in files:
            data = path.read_bytes()
            self.assertFalse(data.startswith(b"version https://git-lfs"), f"{path.name}: run git lfs pull")
            for old in {name.decode() for name in SAVED.findall(data)}:
                found.setdefault(old, path.name)
        self.assertIn("GameTraceChannel3", found)  # else nothing is left to protect and this test can go
        for old in found.keys() & named.keys():
            name, default = named[old]
            if default != "Ignore":  # PCG volumes ignore every channel, so an Ignore default gives the same result
                self.assertEqual(redirects.get(old), name, f"{found[old]} was saved with {old}")


if __name__ == "__main__":
    unittest.main()
