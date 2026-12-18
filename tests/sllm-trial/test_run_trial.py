import os
import shutil
import json
import subprocess
import stat
import sys
import tempfile
import unittest
import unittest.mock
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import run_trial
import spec_text

FAKE_OPENCODE = """#!/bin/sh
cat > textkit/slug.py <<'PY'
import re
def slugify(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
PY
echo "## Status Report"
echo "- STATUS: READY_FOR_REVIEW"
"""


class Truncation(unittest.TestCase):
    def test_input_pinned_at_the_window_is_suspect(self):
        self.assertTrue(run_trial.is_truncation_suspect({"max_step_input_tokens": 64000}, 65536))
        self.assertFalse(run_trial.is_truncation_suspect({"max_step_input_tokens": 30000}, 65536))
        self.assertFalse(run_trial.is_truncation_suspect(None, 65536))


class BoundaryAndTimeout(unittest.TestCase):
    def test_deleted_and_extra_files_count_as_outside_boundary(self):
        with tempfile.TemporaryDirectory() as directory:
            work = Path(directory) / "work"
            shutil.copytree(run_trial.FIXTURE / "project", work)
            (work / "textkit" / "rle.py").unlink()
            (work / "notes.txt").write_text("x", encoding="utf-8")
            changed = run_trial.changed_outside_boundary(work, "textkit/slug.py")
            self.assertIn("textkit/rle.py (deleted)", changed)
            self.assertIn("notes.txt", changed)

    def test_timeout_kills_the_process_group(self):
        original = run_trial.RUN_TIMEOUT_SECONDS
        run_trial.RUN_TIMEOUT_SECONDS = 1
        try:
            with tempfile.TemporaryDirectory() as directory:
                timed_out, _, code = run_trial.run_opencode(["sh", "-c", "sleep 30 & wait"], Path(directory), dict(os.environ))
        finally:
            run_trial.RUN_TIMEOUT_SECONDS = original
        self.assertTrue(timed_out)
        self.assertEqual(code, -1)


class OffsetTokens(unittest.TestCase):
    def test_offset_uses_the_parsers_id_tokens(self):
        for text in ("- Requirements: R.1.1", "- Requirements: 9.9 (host 10.0.1.1)", "1.2.3.4", "- Requirements: 1.1~1.3"):
            shifted = run_trial.offset_requirement_ids("design.md", text)
            self.assertEqual([i for i in spec_text.expand_ids(shifted) if int(i.split(".")[0]) < run_trial.ID_OFFSET], [], shifted)


class UnknownTask(unittest.TestCase):
    def test_unknown_task_id_stops_before_any_run(self):
        with tempfile.TemporaryDirectory() as output:
            result = subprocess.run(
                [sys.executable, str(Path(run_trial.__file__)), "--model", "x/y", "--tasks", "1.1,9.9", "--context", "65536", "--output", output, "--opencode", "/nonexistent/opencode"],
                capture_output=True, text=True, env={**os.environ, run_trial.BASE_URL_VARIABLE: "http://localhost:1/v1"},
            )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("9.9", result.stderr)
        self.assertEqual(result.stdout, "")


class Padding(unittest.TestCase):
    def test_kiro_format_indented_and_other_label_padding_stays_out_of_the_slice(self):
        with tempfile.TemporaryDirectory() as directory:
            padding = Path(directory) / "pad"
            padding.mkdir()
            (padding / "requirements.md").write_text("### Requirement 1: Pad\n#### Acceptance Criteria\n1. WHEN PADKIRO THEN x\n\n### 요구사항 1: 패드\n#### 수용기준\n1. PADKOREAN\n\n### 2. Other\n  - 2.1: PADINDENT\n", encoding="utf-8")
            (padding / "design.md").write_text("## Components\n\n### PadA\n- _Requirements: 1.1_\n\n### PadB\n- **Requirements:** 1.1\n", encoding="utf-8")
            (padding / "tasks.md").write_text("- [ ] 1.1 other task\n", encoding="utf-8")
            spec = run_trial.padded_spec(Path(directory), padding)
            text = run_trial.slice_for(spec, "1.1")
            for marker in ("PADKIRO", "PADKOREAN", "PADINDENT", "PadA", "PadB"):
                self.assertNotIn(marker, text)

    def test_padded_spec_keeps_task_slices_unchanged(self):
        with tempfile.TemporaryDirectory() as directory:
            padding = Path(directory) / "pad"
            padding.mkdir()
            (padding / "requirements.md").write_text("### 1. Other\n- 1.1: other requirement\n", encoding="utf-8")
            (padding / "design.md").write_text("## Other\n", encoding="utf-8")
            (padding / "tasks.md").write_text("- [ ] 1.1 other task\n", encoding="utf-8")
            spec = run_trial.padded_spec(Path(directory), padding)
            self.assertEqual(run_trial.slice_for(spec, "1.1"), run_trial.slice_for(run_trial.FIXTURE / "spec", "1.1"))

    def test_table_rows_and_design_references_of_the_padding_stay_out_of_the_slice(self):
        with tempfile.TemporaryDirectory() as directory:
            padding = Path(directory) / "pad"
            padding.mkdir()
            (padding / "requirements.md").write_text("### 1. Other\n| ID | When |\n|---|---|\n| 1.1 | PADDING-TABLE-ROW |\n", encoding="utf-8")
            (padding / "design.md").write_text("## Components\n\n### PadComp\n- Requirements: 1.1\n", encoding="utf-8")
            (padding / "tasks.md").write_text("- [ ] 1.1 other task\n", encoding="utf-8")
            spec = run_trial.padded_spec(Path(directory), padding)
            text = run_trial.slice_for(spec, "1.1")
            self.assertNotIn("PADDING-TABLE-ROW", text)
            self.assertNotIn("PadComp", text)


class Trial(unittest.TestCase):
    def setUp(self):
        patcher = unittest.mock.patch.dict(os.environ, {run_trial.BASE_URL_VARIABLE: "http://localhost:1/v1"})
        patcher.start()
        self.addCleanup(patcher.stop)
        self.tasks = (run_trial.FIXTURE / "spec" / "tasks.md").read_text(encoding="utf-8")
        self.task = spec_text.find_task(self.tasks, "1.1")

    def test_prompts_differ_only_in_task_context(self):
        current = run_trial.build_prompt(self.task, "current", "")
        sliced = run_trial.build_prompt(self.task, "slice", run_trial.slice_for(run_trial.FIXTURE / "spec", "1.1"))
        self.assertIn("spec/requirements.md", current)
        self.assertNotIn("spec/requirements.md", sliced)
        self.assertIn("1.1: [text with letters]", sliced)
        self.assertIn("## Execution Protocol", sliced)

    def test_one_run_with_a_fake_model_is_judged_by_tests_and_boundary(self):
        with tempfile.TemporaryDirectory() as directory:
            fake = Path(directory) / "opencode"
            fake.write_text(FAKE_OPENCODE, encoding="utf-8")
            fake.chmod(fake.stat().st_mode | stat.S_IEXEC)
            row = run_trial.run_one(str(fake), "x/y", self.task, "slice", 1, Path(directory), None, 65536)
            self.assertTrue(row["tests_pass"])
            self.assertEqual(row["outside_boundary"], [])
            self.assertTrue(row["has_status_report"])
            self.assertIsNone(row["signals"])

    def test_untouched_workdir_fails_the_module_tests(self):
        with tempfile.TemporaryDirectory() as directory:
            fake = Path(directory) / "opencode"
            fake.write_text("#!/bin/sh\necho nothing\n", encoding="utf-8")
            fake.chmod(fake.stat().st_mode | stat.S_IEXEC)
            row = run_trial.run_one(str(fake), "x/y", self.task, "current", 1, Path(directory), None, 65536)
            self.assertFalse(row["tests_pass"])


if __name__ == "__main__":
    unittest.main()
