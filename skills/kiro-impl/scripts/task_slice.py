"""Print only what one task needs from a spec: Definition, its requirement rows, boundary and component sections."""
import argparse
import sys
from pathlib import Path

import spec_text

TEMPLATE_CANDIDATES = (Path(".kiro/settings/templates"), Path(__file__).parents[3] / "templates")


def find_templates(explicit: Path | None) -> Path:
    for candidate in ([explicit] if explicit else []) + list(TEMPLATE_CANDIDATES):
        if (candidate / "labels.md").is_file():
            return candidate
    sys.exit("templates directory with labels.md not found; pass --templates")


def build_slice(spec_dir: Path, task_id: str, templates: Path) -> str:
    tasks_text = (spec_dir / "tasks.md").read_text(encoding="utf-8")
    task = spec_text.find_task(tasks_text, task_id)
    if task is None:
        sys.exit(f"task {task_id} not found in {spec_dir / 'tasks.md'}")
    language = spec_text.spec_language(spec_dir)
    requirements_text = (spec_dir / "requirements.md").read_text(encoding="utf-8")
    design_text = (spec_dir / "design.md").read_text(encoding="utf-8")
    definition_label = spec_text.label(templates, "definition", language)
    boundary_label = spec_text.label(templates, "boundary_commitments", language)
    requirements_label = spec_text.label(templates, "requirements", language)
    english = "en"
    requirements_labels = tuple(dict.fromkeys((requirements_label, spec_text.label(templates, "requirements", english))))
    header = [f"# Task {task['id']} {task['title']}"]
    for name, value in (("DoneWhen", task["done_when"]), ("Difficulty", task["difficulty"]), ("Boundary", ", ".join(task["boundary"])), ("Depends", ", ".join(task["depends"]))):
        if value:
            header.append(f"- {name}: {value}")
    components = spec_text.component_sections(design_text, task["requirements"], task["boundary"], requirements_labels)
    definition = spec_text.section_body(requirements_text, definition_label, spec_text.label(templates, "definition", english))
    boundary_commitments = spec_text.section_body(design_text, boundary_label, spec_text.label(templates, "boundary_commitments", english))
    rows = spec_text.requirement_rows(requirements_text, task["requirements"])
    if task["requirements"] and not rows:
        rows = ["(no requirement row matched this task's requirement IDs; pass the requirement text by hand)"]
    parts = [
        "\n".join(header),
        f"## {definition_label}\n{definition}",
        f"## {requirements_label}\n" + "\n".join(rows),
        f"## {boundary_label}\n{boundary_commitments}",
        "## Components\n" + ("\n\n".join(components) if components else "(no design component names this task's requirement IDs or boundary; pass the design sections by hand)"),
    ]
    return "\n\n".join(parts) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("spec_dir", type=Path)
    parser.add_argument("task_id")
    parser.add_argument("--templates", type=Path, default=None)
    arguments = parser.parse_args()
    sys.stdout.write(build_slice(arguments.spec_dir, arguments.task_id, find_templates(arguments.templates)))


if __name__ == "__main__":
    main()
