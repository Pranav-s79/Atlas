from __future__ import annotations

import json
import sys
import unittest

from tests.python.support import ATLAS_ROOT, GENERATED, process


class InstructionAndFixtureTests(unittest.TestCase):
    def test_generated_agent_instructions_require_lifecycle_and_safety(self) -> None:
        for relative in ("layers/base/AGENTS.md", "layers/base/CLAUDE.md"):
            text = (ATLAS_ROOT / relative).read_text(encoding="utf-8")
            self.assertIn("atlas task start", text)
            self.assertIn("atlas task finish", text)
            self.assertIn("atlas task resume", text)
            self.assertIn("Never claim verification when evidence is missing", text)
            self.assertIn("never commit, push, approve a gate", text)

    def test_fixture_regeneration_is_clean(self) -> None:
        result = process(
            [sys.executable, "tools/generate_synthetic_fixtures.py", "--check"],
            cwd=ATLAS_ROOT,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("synthetic fixtures are deterministic", result.stdout)

    def test_every_generated_json_is_explicitly_synthetic(self) -> None:
        for path in GENERATED.parent.rglob("*.json"):
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                text = path.read_text(encoding="utf-8")
                self.assertIn('"synthetic": true', text)
                self.assertIn('"fixtureId"', text)
                continue
            self.assertIs(data["synthetic"], True, path)
            for field in (
                "fixtureId",
                "generatorVersion",
                "deterministicSeed",
                "schemaVersion",
                "scenario",
                "expectedFindings",
            ):
                self.assertIn(field, data, path)

    def test_fixture_disclaimer_is_explicit(self) -> None:
        text = (GENERATED / "README.md").read_text(encoding="utf-8")
        self.assertIn("not real ATLAS usage", text)
        self.assertIn("does not satisfy real-world adoption", text)
