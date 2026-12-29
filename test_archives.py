"""Exercise Windows skill downloads without a network connection."""

from io import BytesIO
from pathlib import Path
import stat
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile, ZipInfo

from oc_skills import fetch_archive


class ArchiveTests(unittest.TestCase):
    commit = "a" * 40

    def fetch(self, ref, file="skills/tdd/SKILL.md", *, symlink=False):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())) / "source"
        stream = BytesIO()
        with ZipFile(stream, "w") as archive:
            archive.comment = self.commit.encode()
            base = f"example-{ref}/"
            entry = ZipInfo(base + file)
            if symlink:
                entry.external_attr = stat.S_IFLNK << 16
            archive.writestr(entry, "test")
            archive.writestr(base + "LICENSE", "license")
            archive.writestr(base + "unrelated.txt", "ignored")
        stream.seek(0)
        with patch("urllib.request.urlopen", return_value=stream):
            return fetch_archive("owner/example", ref, self.root)

    def test_pinned_and_head(self):
        for ref in (self.commit, "HEAD"):
            self.assertEqual(self.fetch(ref), self.commit)
            self.assertEqual((self.root / "skills/tdd/SKILL.md").read_text(), "test")
            self.assertTrue((self.root / "LICENSE").is_file())
            self.assertFalse((self.root / "unrelated.txt").exists())

    def test_wrong_commit(self):
        with self.assertRaises(ValueError):
            self.fetch("b" * 40)

    def test_unsafe_paths_and_links(self):
        for name in ("skills/../../escape", "skills/..\\escape", "skills/a:b"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                self.fetch(self.commit, name)
        with self.assertRaises(ValueError):
            self.fetch(self.commit, symlink=True)
