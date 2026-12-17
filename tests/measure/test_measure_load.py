import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import measure_load

REPOSITORY = Path(__file__).parents[2]


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


class ReferencedFiles(unittest.TestCase):
    def test_skill_md_references_are_resolved_to_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write(root / "skills/kiro-a/SKILL.md", "- Read `rules/a.md` from this skill's directory\n- Read `{{TEMPLATES}}/specs/t.md` for structure\n- Read `rules/missing.md`\n")
            write(root / "skills/kiro-a/rules/a.md", "x" * 40)
            write(root / "templates/specs/t.md", "y" * 8)
            files = measure_load.referenced_files(root, "kiro-a")
            self.assertEqual({p.name for p in files}, {"SKILL.md", "a.md", "t.md"})

    def test_total_bytes_and_token_estimate(self):
        with tempfile.TemporaryDirectory() as tmp:
            first = Path(tmp) / "one.md"
            second = Path(tmp) / "two.md"
            write(first, "a" * 400)
            write(second, "b" * 200)
            self.assertEqual(measure_load.total_bytes([first, second]), 600)
            self.assertEqual(measure_load.estimate_tokens(600), 150)


class TierZero(unittest.TestCase):
    def test_skill_descriptions_are_counted_per_skill(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write(root / "skills/kiro-a/SKILL.md", "---\nname: kiro-a\ndescription: one line\n---\nbody\n")
            write(root / "skills/kiro-b/SKILL.md", "---\nname: kiro-b\ndescription: two\n---\nbody\n")
            self.assertEqual(measure_load.skill_description_bytes(root), len("description: one line") + len("description: two"))


class RealRepository(unittest.TestCase):
    def test_every_phase_loads_existing_files_and_variants_are_smaller(self):
        report = measure_load.build_report(REPOSITORY)
        self.assertIn("kiro-spec-design", report["phases"])
        full = report["phases"]["kiro-spec-design"]["bytes"]
        light = report["phases"]["kiro-spec-design/light"]["bytes"]
        self.assertLess(light, full)
        for name, row in report["phases"].items():
            self.assertGreater(row["bytes"], 0, name)

    def test_variant_exclusions_name_real_files(self):
        for skill, variants in measure_load.VARIANT_EXCLUSIONS.items():
            referenced = {p.name for p in measure_load.referenced_files(REPOSITORY, skill)}
            for variant, names in variants.items():
                for name in names:
                    self.assertIn(name, referenced, f"{skill}/{variant} excludes unknown {name}")


if __name__ == "__main__":
    unittest.main()
