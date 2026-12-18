import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).parents[2] / "skills" / "kiro-impl" / "scripts"
TEMPLATES = Path(__file__).parents[2] / "templates"
sys.path.insert(0, str(SCRIPTS))
import spec_text

REQUIREMENTS = """# Requirements - demo

## Definition
A tool that counts words for writers.

## Scope
- **In scope**: counting

## Requirements

### 1. Counting
- 1.1: [text given] the word count is shown
- 1.2: [empty text] zero is shown

### 2. Export
- 2.1: [export chosen] a file is written
- 2.2: [disk full] an error is shown
"""

DESIGN = """# Design - demo

## Definition
A tool that counts words for writers.

## Boundary Commitments

### This spec owns
- **Counting**: word counts

## Architecture

### Key Decisions
- **D1 split by whitespace**: simple - reason: fast.
- **D2 write via temp file**: safe - reason: atomic.

## Components and Interfaces

### core - Counter
- Intent: count words
- Requirements: 1.1~1.2
```go
func Count(text string) int
```

### io - Exporter
- Intent: write files
- Requirements: 2.1, 2.2
"""

TASKS = """# Tasks - demo

## Definition
A tool that counts words for writers.

- [ ] 1. Counting
- [ ] 1.1 Implement Counter
  - _DoneWhen: Count returns the word count_
  - _Requirements: 1.1~1.2_
  - _Difficulty: low_
  - _Boundary: Counter_
- [ ] 2. Export
- [ ] 2.1 (P) Implement Exporter
  - _DoneWhen: a file is written_
  - _Requirements: 2.1, 2.2_
  - _Difficulty: mid_
  - _Depends: 1.1_
"""


def write_spec(root: Path, language: str = "en") -> Path:
    spec = root / "demo"
    spec.mkdir()
    (spec / "spec.json").write_text(json.dumps({"language": language}), encoding="utf-8")
    (spec / "requirements.md").write_text(REQUIREMENTS, encoding="utf-8")
    (spec / "design.md").write_text(DESIGN, encoding="utf-8")
    (spec / "tasks.md").write_text(TASKS, encoding="utf-8")
    return spec


class RequirementIds(unittest.TestCase):
    def test_ranges_and_lists_expand(self):
        self.assertEqual(spec_text.expand_ids("1.1~1.3, 2.1"), ["1.1", "1.2", "1.3", "2.1"])

    def test_range_across_majors_is_kept_as_endpoints(self):
        self.assertEqual(spec_text.expand_ids("1.2~2.1"), ["1.2", "2.1"])


class TaskParsing(unittest.TestCase):
    def test_fields_of_a_task(self):
        task = spec_text.find_task(TASKS, "2.1")
        self.assertEqual(task["requirements"], ["2.1", "2.2"])
        self.assertEqual(task["difficulty"], "mid")
        self.assertEqual(task["depends"], ["1.1"])
        self.assertIn("Implement Exporter", task["title"])

    def test_unknown_task_is_none(self):
        self.assertIsNone(spec_text.find_task(TASKS, "9.9"))


class SliceOutput(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.spec = write_spec(Path(self.directory.name))

    def run_slice(self, task):
        return subprocess.run(
            [sys.executable, str(SCRIPTS / "task_slice.py"), str(self.spec), task, "--templates", str(TEMPLATES)],
            capture_output=True, text=True,
        )

    def test_slice_keeps_only_the_task_rows_and_components(self):
        result = self.run_slice("1.1")
        self.assertEqual(result.returncode, 0, result.stderr)
        output = result.stdout
        self.assertIn("A tool that counts words for writers.", output)
        self.assertIn("1.1: [text given]", output)
        self.assertIn("1.2: [empty text]", output)
        self.assertIn("### core - Counter", output)
        self.assertIn("This spec owns", output)
        self.assertNotIn("2.1: [export chosen]", output)
        self.assertNotIn("### io - Exporter", output)
        self.assertNotIn("D2 write via temp file", output)

    def test_slice_is_smaller_than_the_sources(self):
        output = self.run_slice("1.1").stdout
        sources = REQUIREMENTS + DESIGN
        self.assertLess(len(output), len(sources))

    def test_unknown_task_fails_with_message(self):
        result = self.run_slice("9.9")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("9.9", result.stderr)

    def test_korean_headings_are_found_through_labels(self):
        with tempfile.TemporaryDirectory() as directory:
            spec = write_spec(Path(directory), "ko")
            ko_requirements = REQUIREMENTS.replace("## Definition", "## 정의").replace("## Requirements", "## 요구사항")
            ko_design = DESIGN.replace("## Definition", "## 정의").replace("## Boundary Commitments", "## 경계 확정")
            (spec / "requirements.md").write_text(ko_requirements, encoding="utf-8")
            (spec / "design.md").write_text(ko_design, encoding="utf-8")
            result = subprocess.run(
                [sys.executable, str(SCRIPTS / "task_slice.py"), str(spec), "2.1", "--templates", str(TEMPLATES)],
                capture_output=True, text=True,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("2.1: [export chosen]", result.stdout)
            self.assertIn("This spec owns", result.stdout)


class MixedLanguageHeadings(unittest.TestCase):
    def test_english_design_headings_in_a_korean_spec(self):
        with tempfile.TemporaryDirectory() as directory:
            spec = write_spec(Path(directory), "ko")
            (spec / "requirements.md").write_text(REQUIREMENTS.replace("## Definition", "## 정의"), encoding="utf-8")
            result = subprocess.run(
                [sys.executable, str(SCRIPTS / "task_slice.py"), str(spec), "1.1", "--templates", str(TEMPLATES)],
                capture_output=True, text=True,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("This spec owns", result.stdout)

    def test_task_without_component_match_says_so(self):
        with tempfile.TemporaryDirectory() as directory:
            spec = write_spec(Path(directory))
            (spec / "design.md").write_text(DESIGN.replace("Requirements: 2.1, 2.2", "Scope: none"), encoding="utf-8")
            result = subprocess.run(
                [sys.executable, str(SCRIPTS / "task_slice.py"), str(spec), "2.1", "--templates", str(TEMPLATES)],
                capture_output=True, text=True,
            )
            self.assertIn("pass the design sections by hand", result.stdout)


class EmptyRows(unittest.TestCase):
    def test_slice_says_so_when_no_requirement_row_matches(self):
        with tempfile.TemporaryDirectory() as directory:
            spec = write_spec(Path(directory))
            tasks = (spec / "tasks.md").read_text(encoding="utf-8")
            (spec / "tasks.md").write_text(re.sub(r"_Requirements: [^_\n]*_", "_Requirements: 7.7_", tasks), encoding="utf-8")
            result = subprocess.run([sys.executable, str(SCRIPTS / "task_slice.py"), str(spec), "1.1", "--templates", str(TEMPLATES)], capture_output=True, text=True)
            self.assertIn("no requirement row matched", result.stdout)


class RequirementFormats(unittest.TestCase):
    def test_kiro_numbered_list_under_requirement_heading(self):
        text = "### Requirement 2\n1. WHEN a THEN b\n2. WHEN c THEN d\n"
        self.assertEqual(spec_text.requirement_rows(text, ["2.2"]), ["### Requirement 2", "2. WHEN c THEN d"])

    def test_acceptance_criteria_title_variants_and_deeper_headings(self):
        for title in ("#### Acceptance criteria", "#### Acceptance Criteria:", "#### Acceptance Criteria (EARS)", "#### 수용 기준"):
            with self.subTest(title):
                text = f"### Requirement 1\n#### Notes\nx\n{title}\n1. WHEN a THEN b\n##### Happy path\n2. WHEN c THEN d\n"
                self.assertEqual([row for row in spec_text.requirement_rows(text, ["1.1", "1.2"]) if row[0].isdigit()], ["1. WHEN a THEN b", "2. WHEN c THEN d"])

    def test_korean_kiro_titles_bold_titles_and_fence_markers(self):
        cases = [
            "### Requirement 1\n#### 수용기준\n1. WHEN a THEN b\n",
            "### 요구사항 1: 로그인\n#### 수용 기준\n1. WHEN a THEN b\n",
            "### Requirement 1\n#### **Acceptance Criteria**\n1. WHEN a THEN b\n",
            "### Requirement 1\n#### Acceptance Criteria\n```\n~~~\n```\n1. WHEN a THEN b\n",
            "### Requirement 1\n#### Acceptance Criteria\n##### Happy path\n1. WHEN a THEN b\n",
        ]
        for text in cases:
            with self.subTest(text):
                self.assertIn("1. WHEN a THEN b", spec_text.requirement_rows(text, ["1.1"]))

    def test_superseded_acceptance_criteria_heading_travels_with_its_rows(self):
        text = "### 요구사항 6: 시각\n#### 수용기준 (3판, 4판 개정으로 대체됨)\n1. 옛 문장\n"
        self.assertEqual(spec_text.requirement_rows(text, ["6.1"]), ["### 요구사항 6: 시각", "#### 수용기준 (3판, 4판 개정으로 대체됨)", "1. 옛 문장"])

    def test_noted_acceptance_heading_and_the_plain_one_after_it_both_travel(self):
        text = "### 요구사항 7: B\n#### 수용기준 (3판, 대체됨)\n1. old7\n#### 수용기준\n1. cur7\n"
        self.assertEqual(spec_text.requirement_rows(text, ["7.1"]), ["### 요구사항 7: B", "#### 수용기준 (3판, 대체됨)", "1. old7", "#### 수용기준", "1. cur7"])

    def test_note_is_repeated_for_the_next_requirement_and_does_not_leak_to_plain_lists(self):
        text = ("### 요구사항 6\n#### 수용기준 (대체됨)\n1. old6\n### 요구사항 7\n#### 수용기준 (대체됨)\n1. old7\n"
                "### 요구사항 8: C\n1. cur8\n")
        rows = spec_text.requirement_rows(text, ["6.1", "7.1", "8.1"])
        self.assertEqual(rows.count("#### 수용기준 (대체됨)"), 2)
        self.assertEqual(rows[-2:], ["### 요구사항 8: C", "1. cur8"])

    def test_heading_with_a_longer_word_is_not_acceptance_criteria(self):
        text = "### Requirement 1\n#### Acceptance Criteriaxyz\n1. WHEN a THEN b\n#### 수용기준표\n2. WHEN c THEN d\n"
        self.assertEqual(spec_text.requirement_rows(text, ["1.1", "1.2"]), [])

    def test_tilde_fence_and_indented_sub_list_are_not_rows(self):
        text = "### Requirement 1\n#### Acceptance Criteria\n~~~\n1. code\n~~~\n2. WHEN a THEN b\n   1. sub item\n"
        self.assertIn("2. WHEN a THEN b", spec_text.requirement_rows(text, ["1.2"]))
        self.assertNotIn("1. code", spec_text.requirement_rows(text, ["1.1"]))
        self.assertNotIn("   1. sub item", spec_text.requirement_rows(text, ["1.1"]))

    def test_other_deeper_headings_and_hashtags_reset_or_keep_correctly(self):
        notes = "### Requirement 1\n#### Notes\n2. not a criterion\n"
        self.assertEqual(spec_text.requirement_rows(notes, ["1.2"]), [])
        hashtag = "### Requirement 1\n#hashtag\n1. WHEN a THEN b\n"
        self.assertEqual(spec_text.requirement_rows(hashtag, ["1.1"]), ["### Requirement 1", "1. WHEN a THEN b"])

    def test_table_rule_sentence_does_not_cross_a_deeper_heading(self):
        text = "### 1. X\nrule A\n#### Sub\n| ID | When |\n|---|---|\n| 1.1 | a |\n"
        rows = spec_text.requirement_rows(text, ["1.1"])
        self.assertNotIn("rule A", rows)

    def test_kiro_acceptance_criteria_subheading_keeps_the_requirement_number(self):
        text = "### Requirement 1: Login\n**Objective:** x\n#### Acceptance Criteria\n1. WHEN a THEN b\n"
        self.assertEqual(spec_text.requirement_rows(text, ["1.1"]), ["### Requirement 1: Login", "1. WHEN a THEN b"])

    def test_numbered_list_outside_a_kiro_requirement_is_not_a_row(self):
        text = "### 2. Export\n- 2.1: [a] b\n\nOrder of checks:\n1. size\n"
        self.assertEqual(spec_text.requirement_rows(text, ["2.1"]), ["### 2. Export", "- 2.1: [a] b"])

    def test_numbered_list_after_a_kiro_requirement_section_is_not_a_row(self):
        text = "### Requirement 2\n1. WHEN a THEN b\n\n## Non-functional\n1. fast\n2. safe\n"
        self.assertEqual(spec_text.requirement_rows(text, ["2.1", "2.2"]), ["### Requirement 2", "1. WHEN a THEN b"])

    def test_headings_inside_a_code_fence_are_ignored(self):
        text = "### 1. A\n- 1.1: x\n```\n### 9. fake\n- 9.1: y\n```\n"
        self.assertEqual(spec_text.requirement_rows(text, ["9.1"]), [])

    def test_decision_table_row_brings_its_header_and_rule_sentence(self):
        text = "### 3. Rules\nfirst match wins\n| ID | When | Then |\n|---|---|---|\n| 3.1 | a | b |\n| 3.2 | c | d |\n"
        rows = spec_text.requirement_rows(text, ["3.2"])
        self.assertEqual(rows, ["### 3. Rules", "first match wins", "| ID | When | Then |", "|---|---|---|", "| 3.2 | c | d |"])

    def test_checkbox_marks_done_and_in_progress_parse_as_tasks(self):
        for mark in ("x", "X", "-", " "):
            self.assertEqual(spec_text.find_task(f"- [{mark}] 1.1 title\n", "1.1")["title"], "title")

    def test_boundary_name_matches_whole_words_only(self):
        design = "## Components\n\n### Game\n- Intent: a\n\n### GameState\n- Intent: b\n"
        chosen = spec_text.component_sections(design, [], ["Game"], ("Requirements",))
        self.assertEqual(len(chosen), 1)

    def test_english_requirements_line_matches_in_a_korean_spec(self):
        design = "## Components\n\n### X\n- Requirements: 1.1\n"
        self.assertEqual(len(spec_text.component_sections(design, ["1.1"], [], ("요구사항", "Requirements"))), 1)


if __name__ == "__main__":
    unittest.main()
