"""Offline CLI tests using a temporary installation and real project links."""

from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

import oc_skills as oc


CORE = {"tdd", "diagnosing-bugs"}
DEV = CORE | {"grill-with-docs", "codebase-design", "code-review"}
WEB = DEV | {"prototype", "frontend-design", "web-design-guidelines"}


class PresetTests(unittest.TestCase):
    def setUp(self):
        tmp = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.root = tmp / "test project"
        self.root.mkdir()
        self.enterContext(patch.multiple(oc, CONFIG=tmp / "config", CURRENT=tmp / "current"))
        self.enterContext(patch.object(oc, "load_custom"))
        self.auto = (WEB - {"grill-with-docs"}) | {"grilling", "domain-modeling", "ui-ux-pro-max"}
        self.enterContext(patch.object(oc, "installed", return_value={
            "skills": list(oc.CATALOG), "auto": self.auto,
        }))
        for name in self.auto:
            path = oc.original(name)
            path.mkdir(parents=True)
            (path / "SKILL.md").write_text(name, encoding="utf-8")
        (oc.CONFIG / "skills").mkdir(parents=True)
        for name in ("grilling", "domain-modeling", "grill-with-docs"):
            path = oc.CURRENT / "manual" / name
            path.mkdir(parents=True)
            (path / "SKILL.md").write_text("disable-model-invocation: true", encoding="utf-8")
            oc.register(oc.CONFIG / "skills" / name, path)

    def cli(self, *args, root=None):
        argv = ["oc-skills", "--project", str(root or self.root), *args]
        with patch.object(sys, "argv", argv), redirect_stdout(StringIO()) as output:
            oc.main()
        return output.getvalue()

    def test_listing_and_invalid_arguments(self):
        with patch.object(oc, "installed", return_value={}):
            listing = self.cli("presets")
        for name, size in (("core", 2), ("dev", 5), ("web", 8)):
            self.assertIn(f"{name} ({size})", listing)
        for args in [("preset",), ("preset", "bad"), ("preset", "dev", "web"), ("presets", "dev")]:
            with self.assertRaises(ValueError):
                self.cli(*args)
        self.assertFalse((self.root / oc.LOCAL).exists())

    def test_switch_and_customize(self):
        self.cli("enable", "design")
        for name, expected in (("web", WEB), ("core", CORE), ("dev", DEV)):
            self.cli("preset", name)
            self.assertEqual(oc.active(self.root), expected)
            self.assertIn("Локальный пресет: " + name, self.cli("status"))
            self.assertIn("Подключено: 0.", self.cli("preset", name))
        self.assertIn("свой набор", self.cli("enable", "frontend-design"))
        self.assertIn("Локальный пресет: dev", self.cli("disable", "frontend-design"))
        self.cli("disable", "all")
        self.assertFalse((self.root / oc.LOCAL).exists())

    def test_interview_is_project_only(self):
        self.cli("enable", "matt")
        self.assertNotIn("grill-with-docs", oc.active(self.root))
        self.cli("preset", "dev")
        local = self.root / oc.LOCAL / "grill-with-docs" / "SKILL.md"
        text = local.read_text(encoding="utf-8")
        self.assertNotIn("disable-model-invocation: true", text)
        for helper in ("grilling", "domain-modeling"):
            self.assertIn(helper, text)
        self.cli("disable", "grill-with-docs")
        self.assertFalse(local.exists())
        manual = oc.CONFIG / "skills" / "grill-with-docs" / "SKILL.md"
        self.assertEqual(manual.read_text(encoding="utf-8"), "disable-model-invocation: true")

    def test_inheritance(self):
        child = self.root / "child"
        child.mkdir()
        self.cli("preset", "web")
        self.cli("preset", "core", root=child)
        self.assertEqual(oc.active(child), CORE)
        self.assertIn("Из родительских папок:", self.cli("status", root=child))
        self.cli("disable", "all", root=child)
        self.assertEqual(oc.inherited(child), WEB)

    def test_additive_profile_round_trip(self):
        file = self.root / "profile.json"
        self.cli("preset", "dev")
        self.cli("export", str(file))
        self.assertEqual(json.loads(file.read_text())["skills"], sorted(DEV))
        self.cli("disable", "all")
        self.cli("enable", "prototype")
        self.cli("import", str(file))
        self.assertEqual(oc.active(self.root), DEV | {"prototype"})
        file.write_text('{"skills":["frontend-design","implement"]}', encoding="utf-8")
        with self.assertRaises(ValueError):
            self.cli("import", str(file))
        self.assertEqual(oc.active(self.root), DEV | {"prototype"})

    def test_conflict_keeps_previous_selection_and_user_file(self):
        self.cli("enable", "ui-ux-pro-max")
        own = self.root / oc.LOCAL.parent / "tdd.md"
        own.write_text("own skill", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "tdd"):
            self.cli("preset", "dev")
        self.assertEqual(own.read_text(encoding="utf-8"), "own skill")
        self.assertEqual(oc.active(self.root), {"ui-ux-pro-max"})

    def test_missing_dependency_or_unavailable_skill(self):
        self.cli("preset", "core")
        self.auto.remove("prototype")
        with self.assertRaisesRegex(ValueError, "prototype"):
            self.cli("preset", "web")
        (oc.CURRENT / "manual/domain-modeling/SKILL.md").unlink()
        with self.assertRaisesRegex(ValueError, "domain-modeling"):
            self.cli("preset", "dev")
        self.assertEqual(oc.active(self.root), CORE)

    def test_rollback_on_link_error(self):
        self.cli("enable", "design")
        for operation, name in (("register", "tdd"), ("unregister", "web-design-guidelines")):
            real = getattr(oc, operation)

            def fail(path, *args):
                if path.name == name:
                    raise OSError("link failure")
                return real(path, *args)

            with patch.object(oc, operation, fail), self.assertRaisesRegex(OSError, "link failure"):
                self.cli("preset", "core")
            self.assertEqual(oc.active(self.root), set(oc.DESIGN))


if __name__ == "__main__":
    unittest.main()
