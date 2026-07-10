from __future__ import annotations

import json
import tempfile
from pathlib import Path

from tests.python.support import ATLAS_ROOT, RepoTestCase, atlas


class CommandTests(RepoTestCase):
    def test_help_version_list_and_argument_failures(self) -> None:
        help_result = atlas(["--help"], cwd=self.repo)
        self.assertEqual(help_result.returncode, 0)
        for command in (
            "init",
            "verify",
            "list",
            "audit",
            "doctor",
            "context",
            "evidence",
            "handoff",
            "update",
            "task",
            "sessions",
        ):
            self.assertIn(command, help_result.stdout)
        version = atlas(["--version"], cwd=self.repo)
        self.assertEqual(version.returncode, 0)
        self.assertIn("1.0.0-rc.2", version.stdout)
        listing = atlas(["list"], cwd=self.repo)
        self.assertEqual(listing.returncode, 0)
        self.assertIn("base (1.0.0-rc.2)", listing.stdout)
        self.assertNotEqual(atlas(["list", "unexpected"], cwd=self.repo).returncode, 0)
        self.assertNotEqual(atlas(["unknown"], cwd=self.repo).returncode, 0)

    def test_init_repeated_install_and_existing_user_file_backup(self) -> None:
        user_content = "user-owned instructions\n"
        (self.repo / "CLAUDE.md").write_text(user_content, encoding="utf-8")
        self.init_atlas()
        lock = json.loads((self.repo / ".atlas/manifest.lock.json").read_text(encoding="utf-8"))
        self.assertEqual(lock["layers"][0]["version"], "1.0.0-rc.2")
        backup = self.repo / lock["backupDir"] / "CLAUDE.md"
        self.assertEqual(backup.read_text(encoding="utf-8"), user_content)

        second = atlas(["init"], cwd=self.repo)
        self.assertEqual(second.returncode, 0, second.stdout + second.stderr)
        self.assertIn("backup + overwrite", second.stdout)

    def test_init_rejects_non_git_but_install_compatibility_accepts_directory(self) -> None:
        with tempfile.TemporaryDirectory(prefix="atlas non git ") as temporary:
            directory = Path(temporary)
            rejected = atlas(["init", str(directory)], cwd=directory)
            self.assertEqual(rejected.returncode, 2)
            self.assertIn("not inside a Git repository", rejected.stderr)
            installed = atlas(["install", "--target", str(directory)], cwd=directory)
            self.assertEqual(installed.returncode, 0, installed.stdout + installed.stderr)
            self.assertTrue((directory / ".atlas/manifest.lock.json").is_file())
            rejected_recipe = atlas(
                ["install", "--recipe", "future", "--target", str(directory)],
                cwd=directory,
            )
            self.assertEqual(rejected_recipe.returncode, 2)

    def test_verify_audit_doctor_happy_and_failure_paths(self) -> None:
        self.init_atlas()
        verified = atlas(["verify"], cwd=self.repo)
        self.assertEqual(verified.returncode, 0, verified.stdout + verified.stderr)
        self.assertIn("ALL CHECKS PASSED", verified.stdout)
        audited = atlas(["audit"], cwd=self.repo)
        self.assertEqual(audited.returncode, 0)
        self.assertIn("all core expected files present", audited.stdout)
        doctor = atlas(["doctor"], cwd=self.repo)
        self.assertEqual(doctor.returncode, 0, doctor.stdout + doctor.stderr)
        self.assertIn("ATLAS DOCTOR", doctor.stdout)

        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            self.assertEqual(atlas(["verify", str(directory)], cwd=directory).returncode, 2)
            self.assertEqual(atlas(["audit", str(directory)], cwd=directory).returncode, 2)
            self.assertNotEqual(atlas(["doctor", str(directory)], cwd=directory).returncode, 0)

    def test_context_evidence_and_handoff_artifacts_and_failures(self) -> None:
        self.add_source_commit()
        self.init_atlas()
        (self.repo / "app.py").write_text("print('changed')\n", encoding="utf-8")
        (self.repo / ".env").write_text("SYNTHETIC_SECRET_DO_NOT_LEAK\n", encoding="utf-8")
        context = atlas(["context", "--task", "Path with spaces"], cwd=self.repo)
        self.assertEqual(context.returncode, 0, context.stdout + context.stderr)
        dossier = self.repo / ".atlas/context/atlas-context.md"
        self.assertIn("Path with spaces", dossier.read_text(encoding="utf-8"))
        self.assertNotIn("SYNTHETIC_SECRET_DO_NOT_LEAK", dossier.read_text(encoding="utf-8"))

        evidence = atlas(
            ["evidence", "--task", "native", "--agent", "Codex"],
            cwd=self.repo,
            input_text="collected 1 item\n\ntests/test_app.py::test_app PASSED\n\n= 1 passed in 0.01s =\n",
        )
        self.assertEqual(evidence.returncode, 0, evidence.stdout + evidence.stderr)
        report = (self.repo / ".atlas/evidence/evidence-latest.md").read_text(encoding="utf-8")
        self.assertIn("atlas-evidence-diff-sha256", report)
        self.assertIn("- status: verified", report)
        self.assertNotIn("SYNTHETIC_SECRET_DO_NOT_LEAK", report)
        self.assertEqual(len(list((self.repo / ".atlas/sessions").glob("*.json"))), 1)

        handoff = atlas(["handoff", "--note", "native result"], cwd=self.repo)
        self.assertEqual(handoff.returncode, 0, handoff.stdout + handoff.stderr)
        self.assertIn(
            "native result",
            (self.repo / ".atlas/handoff/latest.md").read_text(encoding="utf-8"),
        )

        missing = self.repo / "missing directory"
        self.assertEqual(atlas(["context", str(missing)], cwd=self.repo).returncode, 2)
        self.assertEqual(atlas(["evidence", str(missing)], cwd=self.repo).returncode, 2)
        self.assertEqual(atlas(["handoff", str(missing)], cwd=self.repo).returncode, 2)

    def test_update_is_read_only_and_detects_drift(self) -> None:
        self.init_atlas()
        clean = atlas(["update"], cwd=self.repo)
        self.assertEqual(clean.returncode, 0, clean.stdout + clean.stderr)
        (self.repo / "AGENTS.md").write_text("local edit\n", encoding="utf-8")
        before = (self.repo / "AGENTS.md").read_bytes()
        drift = atlas(["update"], cwd=self.repo)
        self.assertEqual(drift.returncode, 1)
        self.assertIn("AGENTS.md", drift.stdout)
        self.assertEqual((self.repo / "AGENTS.md").read_bytes(), before)
        with tempfile.TemporaryDirectory() as temporary:
            self.assertEqual(
                atlas(["update", temporary], cwd=ATLAS_ROOT).returncode,
                2,
            )

    def test_compatibility_start_check_done_surface(self) -> None:
        self.init_atlas()
        self.assertEqual(atlas(["start"], cwd=self.repo).returncode, 2)
        started = atlas(["start", "Compatibility task"], cwd=self.repo)
        self.assertEqual(started.returncode, 0, started.stdout + started.stderr)
        checked = atlas(["check", "--cmd", "git --version"], cwd=self.repo)
        self.assertEqual(checked.returncode, 0, checked.stdout + checked.stderr)
        self.assertTrue((self.repo / ".atlas/evidence/evidence-latest.md").is_file())
        done = atlas(["done", "Compatibility handoff"], cwd=self.repo)
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        self.assertTrue((self.repo / ".atlas/handoff/latest.md").is_file())
        with tempfile.TemporaryDirectory(prefix="atlas legacy non git ") as temporary:
            self.assertEqual(
                atlas(["--repo", temporary, "done"], cwd=self.repo).returncode,
                2,
            )
