"""Run the installer only against disposable checkouts and home directories."""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class InstallTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.home = self.base / "user"
        self.codex = self.base / "custom"
        self.script = self.base / "tools/install.py"
        self.script.parent.mkdir()
        shutil.copyfile(ROOT / "tools/install.py", self.script)
        self.src = self.base / "skills/course-review"
        shutil.copytree(ROOT / "skills/course-review", self.src,
                        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"), symlinks=True)

    def invoke(self, *args, default_home=False, fail=False):
        env = dict(os.environ, HOME=str(self.home), USERPROFILE=str(self.home))
        if default_home:
            env.pop("CODEX_HOME", None)
        else:
            env["CODEX_HOME"] = str(self.codex)
        run = subprocess.run(
            [sys.executable, "-B", "-X", "utf8", str(self.script), *args],
            env=env, cwd=self.base, capture_output=True, encoding="utf-8",
        )
        self.assertEqual(run.returncode, int(fail), run.stderr)
        return run.stderr if fail else run.stdout

    def test_dry_run_makes_no_directories(self):
        message = self.invoke("--dry-run", default_home=True)
        self.assertIn(str(self.home / ".codex/skills/course-review"), message)
        self.assertFalse(self.home.exists())

    def test_codex_home_and_allowlist(self):
        (self.src / "scripts/private.py").write_text("private")
        (self.src / ".env").write_text("private")
        (self.src / "__pycache__").mkdir()
        (self.src / "__pycache__/x.pyc").write_bytes(b"cache")
        self.invoke()
        target = self.codex / "skills/course-review"
        self.assertEqual(len([p for p in target.rglob("*") if p.is_file()]), 22)
        self.assertEqual((target / "SKILL.md").read_bytes(), (self.src / "SKILL.md").read_bytes())
        self.assertTrue((target / "scripts/build_review.py").is_file())
        for extra in ("scripts/private.py", ".env", "__pycache__"):
            self.assertFalse((target / extra).exists())

    def test_explicit_path_never_overwrites(self):
        parent = self.base / "test skills"
        args = ("--skills-dir", str(parent))
        self.invoke(*args)
        current = parent / "course-review/SKILL.md"
        current.write_bytes(b"local edits")
        self.assertIn("Already exists", self.invoke(*args, fail=True))
        self.assertEqual(current.read_bytes(), b"local edits")
        self.assertFalse(self.codex.exists())

    def test_missing_file_stops_before_copy(self):
        (self.src / "SKILL.md").unlink()
        self.invoke(fail=True)
        self.assertFalse(self.codex.exists())

    def test_linked_source_rejected(self):
        if os.name == "nt":
            # Junctions exercise the Windows reparse-point check without admin rights.
            (self.src / "agents/openai.yaml").unlink()
            (self.src / "agents").rmdir()
            subprocess.run(["cmd.exe", "/d", "/c", "mklink", "/J", "agents", "assets"],
                           cwd=self.src, capture_output=True, check=True)
        else:
            file = self.src / "SKILL.md"
            file.unlink()
            file.symlink_to(self.script)
        self.assertIn("linked source", self.invoke(fail=True))
        self.assertFalse(self.codex.exists())


if __name__ == "__main__":
    unittest.main()
