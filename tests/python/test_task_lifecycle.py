from __future__ import annotations

import json

from tests.python.support import RepoTestCase, atlas, git

PYTEST_PASS = "collected 1 item\n\ntests/test_app.py::test_app PASSED\n\n= 1 passed in 0.01s =\n"


class TaskLifecycleTests(RepoTestCase):
    def _start_source_task(self) -> str:
        self.add_source_commit()
        self.init_atlas()
        head = git(["rev-parse", "HEAD"], cwd=self.repo).stdout.strip()
        started = atlas(
            ["task", "start", "Implement source change", "--agent", "Codex"],
            cwd=self.repo,
        )
        self.assertEqual(started.returncode, 0, started.stdout + started.stderr)
        return head

    def test_start_and_status_create_bounded_versioned_state(self) -> None:
        head = self._start_source_task()
        state = json.loads((self.repo / ".atlas/task/active.json").read_text(encoding="utf-8"))
        self.assertEqual(
            set(state),
            {
                "schemaVersion",
                "taskId",
                "taskTitle",
                "startedAt",
                "repoRoot",
                "branch",
                "startingCommit",
                "requestedAgent",
                "dossierPath",
                "status",
            },
        )
        self.assertEqual(state["schemaVersion"], "1")
        self.assertEqual(state["startingCommit"], head)
        self.assertTrue((self.repo / state["dossierPath"]).is_file())
        status = atlas(["task", "status", "--json"], cwd=self.repo)
        payload = json.loads(status.stdout)
        self.assertTrue(payload["active"])
        self.assertEqual(payload["nextAction"], "atlas task finish")
        duplicate = atlas(["task", "start", "Second task"], cwd=self.repo)
        self.assertEqual(duplicate.returncode, 1)

    def test_finish_passed_evidence_resume_and_no_git_mutation(self) -> None:
        head = self._start_source_task()
        (self.repo / "app.py").write_text("print('changed')\n", encoding="utf-8")
        results = self.repo / "test results.txt"
        results.write_text(PYTEST_PASS, encoding="utf-8")
        finished = atlas(
            [
                "task",
                "finish",
                "--test-results",
                str(results),
                "--note",
                "Implemented source change",
            ],
            cwd=self.repo,
        )
        self.assertEqual(finished.returncode, 0, finished.stdout + finished.stderr)
        self.assertIn("verification status: verified", finished.stdout)
        for artifact in (
            ".atlas/evidence/evidence-latest.md",
            ".atlas/handoff/latest.md",
        ):
            self.assertTrue((self.repo / artifact).is_file())
        records = list((self.repo / ".atlas/sessions").glob("*.json"))
        self.assertEqual(len(records), 1)
        record = json.loads(records[0].read_text(encoding="utf-8"))
        self.assertEqual(record["evidence"]["status"], "verified")
        self.assertEqual(
            json.loads((self.repo / ".atlas/task/active.json").read_text(encoding="utf-8"))["status"],
            "completed",
        )
        self.assertEqual(git(["rev-parse", "HEAD"], cwd=self.repo).stdout.strip(), head)

        resumed = atlas(["task", "resume"], cwd=self.repo)
        self.assertEqual(resumed.returncode, 0, resumed.stdout + resumed.stderr)
        self.assertIn("Continuation prompt", resumed.stdout)
        dossier = (self.repo / ".atlas/context/atlas-context.md").read_text(encoding="utf-8")
        self.assertIn("Latest handoff", dossier)

    def test_missing_required_test_is_never_reported_verified(self) -> None:
        self._start_source_task()
        (self.repo / "app.py").write_text("print('missing test')\n", encoding="utf-8")
        finished = atlas(["task", "finish", "--note", "No test output"], cwd=self.repo)
        self.assertEqual(finished.returncode, 0, finished.stdout + finished.stderr)
        self.assertNotIn("verification status: verified", finished.stdout)
        record_path = next((self.repo / ".atlas/sessions").glob("*.json"))
        record = json.loads(record_path.read_text(encoding="utf-8"))
        self.assertIn("pytest -q", record["tests"]["missing"])
        evidence = (self.repo / ".atlas/evidence/evidence-latest.md").read_text(encoding="utf-8")
        handoff = (self.repo / ".atlas/handoff/latest.md").read_text(encoding="utf-8")
        self.assertIn("pytest -q", evidence)
        self.assertIn("pytest -q", handoff)
        shown = atlas(["sessions", "show", record["sessionId"]], cwd=self.repo)
        self.assertIn("Missing tests: pytest -q", shown.stdout)

    def test_high_risk_propagates_without_commit_or_approval(self) -> None:
        self.init_atlas()
        head = git(["rev-parse", "HEAD"], cwd=self.repo).stdout.strip()
        self.assertEqual(
            atlas(["task", "start", "Edit CI", "--agent", "Claude Code"], cwd=self.repo).returncode,
            0,
        )
        workflow = self.repo / ".github/workflows/ci.yml"
        workflow.parent.mkdir(parents=True, exist_ok=True)
        workflow.write_text("name: synthetic\n", encoding="utf-8")
        finished = atlas(["task", "finish", "--note", "CI edit"], cwd=self.repo)
        self.assertEqual(finished.returncode, 0, finished.stdout + finished.stderr)
        record = json.loads(next((self.repo / ".atlas/sessions").glob("*.json")).read_text(encoding="utf-8"))
        workflow_record = next(
            item
            for item in record["changedFiles"]
            if item["path"] == ".github/workflows/ci.yml"
        )
        self.assertEqual(workflow_record["riskTier"], "high")
        self.assertEqual(git(["rev-parse", "HEAD"], cwd=self.repo).stdout.strip(), head)
        self.assertNotIn("approved", finished.stdout.lower())

    def test_lifecycle_failure_edges(self) -> None:
        self.assertEqual(atlas(["task", "start", "Uninstalled"], cwd=self.repo).returncode, 2)
        self.init_atlas()
        self.assertEqual(atlas(["task", "finish"], cwd=self.repo).returncode, 2)
        self.assertEqual(atlas(["task", "resume"], cwd=self.repo).returncode, 2)
        self.assertEqual(atlas(["task", "start", ""], cwd=self.repo).returncode, 2)
        self.assertEqual(
            atlas(["task", "start", "x" * 2_001], cwd=self.repo).returncode,
            2,
        )

    def test_checkpoint_preserves_active_state_and_never_verifies(self) -> None:
        self.add_source_commit()
        self.init_atlas()

        # Without an active task the checkpoint refuses.
        refused = atlas(
            ["task", "checkpoint", "--note", "resume at parser"], cwd=self.repo
        )
        self.assertEqual(refused.returncode, 2, refused.stdout + refused.stderr)
        self.assertIn("no active task", refused.stdout + refused.stderr)

        started = atlas(
            ["task", "start", "Stream the exporter", "--agent", "Codex"],
            cwd=self.repo,
        )
        self.assertEqual(started.returncode, 0, started.stdout + started.stderr)

        # Oversized note is bounded out.
        oversized = atlas(
            ["task", "checkpoint", "--note", "x" * 2_001], cwd=self.repo
        )
        self.assertEqual(oversized.returncode, 2, oversized.stdout + oversized.stderr)

        # Happy path: agent falls back to the active task's recorded agent.
        checkpoint = atlas(
            ["task", "checkpoint", "--note", "resume at src/export.py writer loop"],
            cwd=self.repo,
        )
        self.assertEqual(
            checkpoint.returncode, 0, checkpoint.stdout + checkpoint.stderr
        )
        self.assertIn("NOT verified", checkpoint.stdout)
        self.assertIn("Codex", checkpoint.stdout)

        # The handoff exists, the derived session is an explicit checkpoint
        # with missing evidence, and the task is STILL active.
        handoff = self.repo / ".atlas" / "handoff" / "latest.md"
        self.assertTrue(handoff.is_file())
        self.assertIn("checkpoint", handoff.read_text(encoding="utf-8").lower())
        sessions = sorted((self.repo / ".atlas" / "sessions").glob("*.json"))
        self.assertTrue(sessions)
        record = json.loads(sessions[-1].read_text(encoding="utf-8"))
        self.assertEqual(record.get("recordType"), "checkpoint")
        self.assertEqual(
            (record.get("evidence") or {}).get("status"), "missing_evidence"
        )
        state = json.loads(
            (self.repo / ".atlas" / "task" / "active.json").read_text(encoding="utf-8")
        )
        self.assertEqual(state["status"], "active")

        # Resume picks the checkpoint up.
        resumed = atlas(["task", "resume"], cwd=self.repo)
        self.assertEqual(resumed.returncode, 0, resumed.stdout + resumed.stderr)
        self.assertIn("Stream the exporter", resumed.stdout)

        # A task started without an agent cannot checkpoint agentlessly.
        finish = atlas(["task", "finish", "--agent", "Codex"], cwd=self.repo)
        self.assertEqual(finish.returncode, 0, finish.stdout + finish.stderr)
        restarted = atlas(["task", "start", "Follow-up task"], cwd=self.repo)
        self.assertEqual(restarted.returncode, 0, restarted.stdout + restarted.stderr)
        agentless = atlas(["task", "checkpoint", "--note", "pause"], cwd=self.repo)
        self.assertEqual(agentless.returncode, 2, agentless.stdout + agentless.stderr)
        self.assertIn("--agent", agentless.stdout + agentless.stderr)

    def test_finish_rejects_missing_and_unbounded_test_results(self) -> None:
        self._start_source_task()
        missing = atlas(
            ["task", "finish", "--test-results", str(self.repo / "missing.log")],
            cwd=self.repo,
        )
        self.assertEqual(missing.returncode, 2)
        oversized = self.repo / "oversized.log"
        oversized.write_text("x" * 1_048_577, encoding="utf-8")
        rejected = atlas(
            ["task", "finish", "--test-results", str(oversized)], cwd=self.repo
        )
        self.assertEqual(rejected.returncode, 2)
        self.assertIn("exceeds", rejected.stderr)
