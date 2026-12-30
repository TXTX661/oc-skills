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


MINI = {"tdd", "diagnosing-bugs"}
CLI = MINI | {"codebase-design", "code-review"}
APP = CLI | {"prototype", "frontend-design", "ui-ux-pro-max"}
WEB = APP | {"web-design-guidelines"}
WEB_LARGE = WEB | {"research", "domain-modeling", "pr"}
PRESET_SETS = {
    "mini": MINI,
    "cli": CLI,
    "app": APP,
    "web": WEB,
    "web-large": WEB_LARGE,
}


class PresetTests(unittest.TestCase):
    def setUp(self):
        tmp = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.root = tmp / "test project"
        self.root.mkdir()
        self.enterContext(patch.multiple(oc, CONFIG=tmp / "config", CURRENT=tmp / "current"))
        self.real_load_custom = oc.load_custom
        self.enterContext(patch.object(oc, "load_custom"))
        self.auto = WEB_LARGE | {"grilling", "wizard", "writing-for-agents"}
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
        for name, size in (("mini", 2), ("cli", 4), ("app", 7), ("web", 8), ("web-large", 11)):
            self.assertIn(f"{name} ({size})", listing)
        for args in [("preset",), ("preset", "bad"), ("preset", "core"), ("preset", "dev"),
                     ("preset", "web", "mini"), ("presets", "web")]:
            with self.assertRaises(ValueError):
                self.cli(*args)
        self.assertFalse((self.root / oc.LOCAL).exists())

    def test_presets_and_setup_skill_stay_in_sync(self):
        self.assertEqual({name: set(skills) for name, (_, skills) in oc.PRESETS.items()},
                         PRESET_SETS)
        text = (oc.REPO / "presets" / oc.SETUP / "SKILL.md").read_text(encoding="utf-8")
        self.assertTrue(text.startswith("---\n"))
        self.assertIn("disable-model-invocation: true", text)
        for name in oc.PRESETS:
            self.assertIn(f"`{name}`", text)
        for _, skills in oc.PRESETS.values():
            self.assertNotIn(oc.INTERVIEW, skills)
        self.assertNotIn(oc.SETUP, oc.CATALOG)
        self.assertNotIn(oc.SETUP, oc.GROUPS["all"])
        self.assertIn(oc.SETUP, oc.setup_command())
        self.assertIn("$ARGUMENTS", oc.setup_command())

    def test_custom_skill_cannot_take_setup_name(self):
        repo = Path(self.enterContext(tempfile.TemporaryDirectory()))
        skill = repo / "skills" / oc.SETUP / "SKILL.md"
        skill.parent.mkdir(parents=True)
        skill.write_text("own", encoding="utf-8")
        with patch.object(oc, "REPO", repo), self.assertRaises(ValueError):
            self.real_load_custom()

    def test_switch_and_customize(self):
        self.cli("enable", "design")
        for name, expected in (("web", WEB), ("mini", MINI), ("cli", CLI),
                               ("app", APP), ("web-large", WEB_LARGE), ("cli", CLI)):
            self.cli("preset", name)
            self.assertEqual(oc.active(self.root), expected)
            self.assertIn("Локальный пресет: " + name, self.cli("status"))
            self.assertIn("Подключено: 0.", self.cli("preset", name))
        self.assertIn("свой набор", self.cli("enable", "frontend-design"))
        self.assertIn("Локальный пресет: cli", self.cli("disable", "frontend-design"))
        self.cli("disable", "all")
        self.assertFalse((self.root / oc.LOCAL).exists())

    def test_legacy_interview_import_and_missing_helper(self):
        profile = self.root / "legacy.json"
        profile.write_text(json.dumps({"skills": ["grill-with-docs"]}), encoding="utf-8")
        (oc.CONFIG / "skills" / "domain-modeling").unlink()
        with self.assertRaisesRegex(ValueError, "domain-modeling"):
            self.cli("import", str(profile))
        self.assertEqual(oc.active(self.root), set())
        oc.register(oc.CONFIG / "skills" / "domain-modeling", oc.CURRENT / "manual" / "domain-modeling")
        self.cli("import", str(profile))
        self.assertEqual(oc.active(self.root), {"grill-with-docs"})
        local = self.root / oc.LOCAL / "grill-with-docs" / "SKILL.md"
        self.assertNotIn("disable-model-invocation: true", local.read_text(encoding="utf-8"))
        manual = oc.CONFIG / "skills" / "grill-with-docs" / "SKILL.md"
        self.assertEqual(manual.read_text(encoding="utf-8"), "disable-model-invocation: true")
        self.cli("preset", "cli")
        self.assertEqual(oc.active(self.root), CLI)

    def test_inheritance(self):
        child = self.root / "child"
        child.mkdir()
        self.cli("preset", "web")
        self.cli("preset", "mini", root=child)
        self.assertEqual(oc.active(child), MINI)
        self.assertIn("Из родительских папок:", self.cli("status", root=child))
        self.cli("disable", "all", root=child)
        self.assertEqual(oc.inherited(child), WEB)

    def test_additive_profile_round_trip(self):
        file = self.root / "profile.json"
        self.cli("preset", "cli")
        self.cli("export", str(file))
        self.assertEqual(json.loads(file.read_text())["skills"], sorted(CLI))
        self.cli("disable", "all")
        self.cli("enable", "prototype")
        self.cli("import", str(file))
        self.assertEqual(oc.active(self.root), CLI | {"prototype"})
        file.write_text('{"skills":["frontend-design","implement"]}', encoding="utf-8")
        with self.assertRaises(ValueError):
            self.cli("import", str(file))
        self.assertEqual(oc.active(self.root), CLI | {"prototype"})

    def test_conflict_keeps_previous_selection_and_user_file(self):
        self.cli("enable", "ui-ux-pro-max")
        own = self.root / oc.LOCAL.parent / "tdd.md"
        own.write_text("own skill", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "tdd"):
            self.cli("preset", "cli")
        self.assertEqual(own.read_text(encoding="utf-8"), "own skill")
        self.assertEqual(oc.active(self.root), {"ui-ux-pro-max"})

    def test_missing_dependency_or_unavailable_skill(self):
        self.cli("preset", "mini")
        self.auto.remove("prototype")
        with self.assertRaisesRegex(ValueError, "prototype"):
            self.cli("preset", "web")
        self.auto.add("prototype")
        (oc.original("ui-ux-pro-max") / "SKILL.md").unlink()
        with self.assertRaisesRegex(ValueError, "ui-ux-pro-max"):
            self.cli("preset", "app")
        self.assertEqual(oc.active(self.root), MINI)

    def test_rollback_on_link_error(self):
        self.cli("enable", "design")
        for operation, name in (("register", "tdd"), ("unregister", "web-design-guidelines")):
            real = getattr(oc, operation)

            def fail(path, *args):
                if path.name == name:
                    raise OSError("link failure")
                return real(path, *args)

            with patch.object(oc, operation, fail), self.assertRaisesRegex(OSError, "link failure"):
                self.cli("preset", "mini")
            self.assertEqual(oc.active(self.root), set(oc.DESIGN))


if __name__ == "__main__":
    unittest.main()
