from __future__ import annotations

import json
import sys

from tests.python.support import ATLAS_ROOT, RepoTestCase, atlas, git, process


class GitEdgeTests(RepoTestCase):
    def test_deleted_renamed_and_space_paths_reach_session_artifact(self) -> None:
        for name in ("delete_me.py", "rename_me.py"):
            (self.repo / name).write_text("print('synthetic')\n", encoding="utf-8")
        self.assertEqual(git(["add", "delete_me.py", "rename_me.py"], cwd=self.repo).returncode, 0)
        self.assertEqual(git(["commit", "-q", "-m", "edge baseline"], cwd=self.repo).returncode, 0)
        self.init_atlas()

        (self.repo / "delete_me.py").unlink()
        self.assertEqual(
            git(["mv", "rename_me.py", "renamed path with spaces.py"], cwd=self.repo).returncode,
            0,
        )
        result = atlas(["evidence", "--task", "Git edges"], cwd=self.repo)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        record = json.loads(next((self.repo / ".atlas/sessions").glob("*.json")).read_text(encoding="utf-8"))
        statuses = {item["path"]: item["status"] for item in record["changedFiles"]}
        self.assertEqual(statuses["delete_me.py"], "deleted")
        self.assertEqual(statuses["renamed path with spaces.py"], "renamed")

    def test_guard_detects_stale_evidence_after_diff_changes(self) -> None:
        self.add_source_commit()
        self.init_atlas()
        (self.repo / "app.py").write_text("print('first change')\n", encoding="utf-8")
        self.assertEqual(atlas(["evidence"], cwd=self.repo).returncode, 0)
        guard = ATLAS_ROOT / "layers/base/.atlas/scripts/guard_precommand.py"
        fresh = process(
            [
                sys.executable,
                str(guard),
                "--command",
                "git push origin main",
                "--allow-gated",
                "--require-evidence",
                "--root",
                str(self.repo),
            ],
            cwd=self.repo,
        )
        self.assertEqual(fresh.returncode, 0, fresh.stdout + fresh.stderr)
        (self.repo / "app.py").write_text("print('second change')\n", encoding="utf-8")
        stale = process(
            [
                sys.executable,
                str(guard),
                "--command",
                "git push origin main",
                "--allow-gated",
                "--require-evidence",
                "--root",
                str(self.repo),
            ],
            cwd=self.repo,
        )
        self.assertEqual(stale.returncode, 2)
        self.assertIn("stale", stale.stderr.lower())
