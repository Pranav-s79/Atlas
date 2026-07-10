from __future__ import annotations

import json
import shutil

from tests.python.support import GENERATED, RepoTestCase, atlas


class SessionReaderTests(RepoTestCase):
    def test_empty_and_one_session(self) -> None:
        empty = atlas(["sessions", "list", "--json"], cwd=self.repo)
        self.assertEqual(empty.returncode, 0)
        self.assertEqual(json.loads(empty.stdout), {"sessions": [], "warnings": []})

        name = "2026-01-01T00-00-02Z.json"
        self.copy_sessions([name])
        listed = json.loads(atlas(["sessions", "list", "--json"], cwd=self.repo).stdout)
        self.assertEqual(len(listed["sessions"]), 1)
        self.assertEqual(listed["sessions"][0]["verificationStatus"], "verified")

    def test_list_orders_newest_and_reports_malformed_and_future_schema(self) -> None:
        self.copy_sessions(
            [
                "2026-01-01T00-00-02Z.json",
                "2026-01-01T00-00-03Z.json",
                "2026-01-01T00-00-11Z.json",
                "malformed_session.json",
            ]
        )
        result = atlas(["sessions", "list", "--json", "--limit", "2"], cwd=self.repo)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        payload = json.loads(result.stdout)
        self.assertEqual(
            [item["sessionId"] for item in payload["sessions"]],
            ["2026-01-01T00-00-03Z", "2026-01-01T00-00-02Z"],
        )
        self.assertEqual(len(payload["warnings"]), 2)
        self.assertIn("unsupported schemaVersion", json.dumps(payload["warnings"]))

        text = atlas(["sessions", "list"], cwd=self.repo)
        self.assertIn("WARNING", text.stderr)
        self.assertIn("SESSION ID", text.stdout)

    def test_show_factual_json_stable_and_invalid_paths(self) -> None:
        name = "2026-01-01T00-00-04Z.json"
        self.copy_sessions([name, "malformed_session.json"])
        session_id = name.removesuffix(".json")
        first = atlas(["sessions", "show", session_id, "--json"], cwd=self.repo)
        second = atlas(["sessions", "show", session_id, "--json"], cwd=self.repo)
        self.assertEqual(first.returncode, 0)
        self.assertEqual(first.stdout, second.stdout)
        payload = json.loads(first.stdout)
        self.assertEqual(payload["task"]["title"], "Mixed risk")
        self.assertEqual(len(payload["changedFiles"]), 3)

        text = atlas(["sessions", "show", session_id], cwd=self.repo)
        self.assertIn("risk=high", text.stdout)
        self.assertIn("Tests required: pytest -q", text.stdout)
        self.assertEqual(
            atlas(["sessions", "show", "does-not-exist"], cwd=self.repo).returncode,
            2,
        )
        malformed = atlas(["sessions", "show", "malformed_session"], cwd=self.repo)
        self.assertEqual(malformed.returncode, 2)
        self.assertIn("invalid record", malformed.stderr)

    def test_timeline_filters_agents_status_and_risk(self) -> None:
        names = [
            "2026-01-01T00-00-02Z.json",
            "2026-01-01T00-00-03Z.json",
            "2026-01-01T00-00-04Z.json",
            "2026-01-01T00-00-05Z.json",
        ]
        self.copy_sessions(names)
        by_agent = json.loads(
            atlas(
                ["sessions", "timeline", "--agent", "Codex", "--json"],
                cwd=self.repo,
            ).stdout
        )
        self.assertTrue(by_agent["timeline"])
        self.assertTrue(all(item["agent"] == "Codex" for item in by_agent["timeline"]))
        by_status = json.loads(
            atlas(
                ["sessions", "timeline", "--status", "not_verified", "--json"],
                cwd=self.repo,
            ).stdout
        )
        self.assertEqual(len(by_status["timeline"]), 1)
        by_risk = json.loads(
            atlas(["sessions", "timeline", "--risk", "high", "--json"], cwd=self.repo).stdout
        )
        self.assertEqual(len(by_risk["timeline"]), 2)
        timestamps = [item["timestamp"] for item in by_risk["timeline"]]
        self.assertEqual(timestamps, sorted(timestamps))

    def test_path_normalization_collision_and_output_bounds(self) -> None:
        self.copy_sessions(
            [
                "2026-01-01T00-00-08Z.json",
                "2026-01-01T00-00-09Z.json",
                "2026-01-01T00-00-24Z.json",
                "2026-01-01T00-00-24Z-2.json",
            ]
        )
        collision = json.loads(
            atlas(["sessions", "list", "--json", "--limit", "2"], cwd=self.repo).stdout
        )
        self.assertEqual(
            [item["sessionId"] for item in collision["sessions"]],
            ["2026-01-01T00-00-24Z-2", "2026-01-01T00-00-24Z"],
        )
        windows = json.loads(
            atlas(["sessions", "show", "2026-01-01T00-00-09Z", "--json"], cwd=self.repo).stdout
        )
        self.assertEqual(windows["changedFiles"][0]["path"], "src/windows/path.py")
        spaces = json.loads(
            atlas(["sessions", "show", "2026-01-01T00-00-08Z", "--json"], cwd=self.repo).stdout
        )
        self.assertIn("path with spaces", spaces["changedFiles"][0]["path"])

        destination = self.repo / ".atlas/sessions"
        for source in (GENERATED / "sessions").glob("2026-02-*.json"):
            shutil.copy2(source, destination / source.name)
        bounded = json.loads(atlas(["sessions", "list", "--json"], cwd=self.repo).stdout)
        self.assertEqual(len(bounded["sessions"]), 20)
        maximum = json.loads(
            atlas(["sessions", "list", "--json", "--limit", "100"], cwd=self.repo).stdout
        )
        self.assertEqual(len(maximum["sessions"]), 100)
        self.assertEqual(
            atlas(["sessions", "list", "--limit", "101"], cwd=self.repo).returncode,
            2,
        )

    def test_missing_required_fields_are_reported(self) -> None:
        directory = self.repo / ".atlas/sessions"
        directory.mkdir(parents=True)
        invalid = {
            "synthetic": True,
            "fixtureId": "missing-fields",
            "generatorVersion": "test",
            "deterministicSeed": 1,
            "scenario": "missing_fields",
            "expectedFindings": ["reported"],
            "schemaVersion": "0.1",
            "sessionId": "missing-fields",
            "timestamp": "2026-01-01T00:00:00Z",
            "repoRoot": "/synthetic/repo",
        }
        (directory / "missing-fields.json").write_text(
            json.dumps(invalid), encoding="utf-8"
        )
        payload = json.loads(atlas(["sessions", "list", "--json"], cwd=self.repo).stdout)
        self.assertEqual(payload["sessions"], [])
        self.assertIn("git must be an object", payload["warnings"][0]["error"])
