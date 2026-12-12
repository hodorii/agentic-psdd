import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

REPOSITORY = Path(__file__).parents[2]
TOOL = Path("skills") / "kiro-biz-process" / "scripts" / "bpmn-check"


class CopyInstallKeepsNodeModulesOut(unittest.TestCase):
    def setUp(self):
        self.workdir = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.workdir)
        self.source = self.workdir / "methodology-source"
        shutil.copytree(REPOSITORY, self.source, ignore=shutil.ignore_patterns(".git", ".agents", "node_modules", "__pycache__"))
        (self.source / TOOL / "node_modules" / "source-only").mkdir(parents=True)
        (self.source / TOOL / "node_modules" / "source-only" / "index.js").write_text("source\n", encoding="utf-8")
        self.project = self.workdir / "project"
        self.project.mkdir()
        self.placed_tool = self.project / ".agents" / TOOL

    def install(self) -> None:
        result = subprocess.run(["sh", str(self.source / "install.sh"), "copy", str(self.project)], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_source_node_modules_is_not_copied(self):
        self.install()
        self.assertTrue((self.placed_tool / "bpmn_check.mjs").is_file())
        self.assertFalse((self.placed_tool / "node_modules").exists())

    def test_project_node_modules_survives_a_reinstall_and_stays_out_of_the_manifest(self):
        self.install()
        installed = self.placed_tool / "node_modules" / "bpmnlint" / "package.json"
        installed.parent.mkdir(parents=True)
        installed.write_text("{}\n", encoding="utf-8")
        (self.placed_tool / "stale.mjs").write_text("old\n", encoding="utf-8")
        self.install()
        self.install()
        self.assertTrue(installed.is_file())
        self.assertFalse((self.placed_tool / "stale.mjs").exists())
        manifest = (self.project / ".kiro" / "settings" / ".methodology-files-manifest").read_text(encoding="utf-8")
        self.assertNotIn("node_modules", manifest)


if __name__ == "__main__":
    unittest.main()
