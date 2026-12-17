"""Measure what each methodology phase loads, to compare before and after a change."""
import argparse
import json
import re
from pathlib import Path

BYTES_PER_TOKEN = 4

VARIANT_EXCLUSIONS = {
    "kiro-spec-design": {
        "light": ["design-discovery-full.md", "design-synthesis.md", "design-bugfix.md", "review-edition.md", "research.md"],
        "full": ["design-discovery-light.md", "design-bugfix.md", "review-edition.md"],
        "bugfix": ["design-discovery-light.md", "design-discovery-full.md", "design-synthesis.md", "review-edition.md"],
    },
}

REFERENCE_PATTERN = re.compile(r"`((?:\{\{TEMPLATES\}\}/|rules/|templates/)[^`\s]+\.(?:md|json))`")


def referenced_files(root: Path, skill: str) -> list[Path]:
    skill_dir = root / "skills" / skill
    skill_md = skill_dir / "SKILL.md"
    found = [skill_md]
    for reference in REFERENCE_PATTERN.findall(skill_md.read_text(encoding="utf-8")):
        if reference.startswith("{{TEMPLATES}}/"):
            candidate = root / "templates" / reference.removeprefix("{{TEMPLATES}}/")
        else:
            candidate = skill_dir / reference
        if candidate.is_file() and candidate not in found:
            found.append(candidate)
    return found


def total_bytes(files: list[Path]) -> int:
    return sum(path.stat().st_size for path in files)


def estimate_tokens(byte_count: int) -> int:
    return byte_count // BYTES_PER_TOKEN


def skill_description_bytes(root: Path) -> int:
    total = 0
    for skill_md in sorted((root / "skills").glob("*/SKILL.md")):
        for line in skill_md.read_text(encoding="utf-8").splitlines():
            if line.startswith("description:"):
                total += len(line.encode("utf-8"))
                break
    return total


def build_report(root: Path) -> dict:
    phases = {}
    for skill_md in sorted((root / "skills").glob("kiro-*/SKILL.md")):
        skill = skill_md.parent.name
        files = referenced_files(root, skill)
        phases[skill] = {"files": len(files), "bytes": total_bytes(files)}
        for variant, excluded in VARIANT_EXCLUSIONS.get(skill, {}).items():
            kept = [path for path in files if path.name not in excluded]
            phases[f"{skill}/{variant}"] = {"files": len(kept), "bytes": total_bytes(kept)}
    body = root / "AGENTS.md"
    principles = root / "PRINCIPLES.md"
    return {
        "tier0_descriptions_bytes": skill_description_bytes(root),
        "tier0_body_bytes": total_bytes([body, principles]),
        "phases": phases,
    }


def render_table(report: dict) -> str:
    lines = [
        f"descriptions {report['tier0_descriptions_bytes']} B (~{estimate_tokens(report['tier0_descriptions_bytes'])} tokens)",
        f"AGENTS.md + PRINCIPLES.md {report['tier0_body_bytes']} B (~{estimate_tokens(report['tier0_body_bytes'])} tokens)",
        "",
        "| phase | files | bytes | tokens |",
        "|---|---|---|---|",
    ]
    for name, row in report["phases"].items():
        lines.append(f"| {name} | {row['files']} | {row['bytes']} | {estimate_tokens(row['bytes'])} |")
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).parents[2])
    parser.add_argument("--json", action="store_true")
    arguments = parser.parse_args()
    report = build_report(arguments.root)
    print(json.dumps(report, indent=2) if arguments.json else render_table(report))


if __name__ == "__main__":
    main()
