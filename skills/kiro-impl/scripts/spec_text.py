"""Read the parts of a spec directory that task briefs are built from."""
import json
import re
from pathlib import Path

ID_TOKEN = re.compile(r"(\d+)\.(\d+)(?:~(\d+)\.(\d+))?")
TASK_LINE = re.compile(r"^- \[[ xX-]\]\*? ?(\d+(?:\.\d+)*)\.? (.*)$")
HEADING_LINE = re.compile(r"^#{1,6}\s")
ACCEPTANCE_HEADING = re.compile(r"^#{4}\s+\**\s*(?:Acceptance Criteria|수용\s*기준|인수\s*기준)\b", re.IGNORECASE)
TABLE_DATA_ROW = re.compile(r"^\|\s*\d+\.\d+\s*\|")
KIRO_REQUIREMENT_HEADING = re.compile(r"###\s+(?:Requirement|요구사항)\s*(\d+)\b")
FENCE = "```"
FENCE_MARKERS = (FENCE, "~~~")


def next_fence(open_marker: str, line: str) -> str:
    """The fence marker still open after this line: a fence closes only with the marker that opened it."""
    marker = next((candidate for candidate in FENCE_MARKERS if line.startswith(candidate)), "")
    if not marker:
        return open_marker
    if not open_marker:
        return marker
    return "" if marker == open_marker else open_marker


def expand_ids(text: str) -> list[str]:
    ids = []
    for major, minor, end_major, end_minor in ID_TOKEN.findall(text):
        if end_major == "":
            ids.append(f"{major}.{minor}")
        elif end_major == major:
            ids.extend(f"{major}.{number}" for number in range(int(minor), int(end_minor) + 1))
        else:
            ids.extend([f"{major}.{minor}", f"{end_major}.{end_minor}"])
    return ids


def spec_language(spec_dir: Path) -> str:
    return json.loads((spec_dir / "spec.json").read_text(encoding="utf-8")).get("language", "en")


def label(templates: Path, key: str, language: str) -> str:
    rows = (templates / "labels.md").read_text(encoding="utf-8").splitlines()
    header = [cell.strip() for cell in rows[2].strip("|").split("|")]
    column = header.index(language) if language in header else header.index("en")
    for row in rows:
        if row.startswith(f"| {key} |"):
            return [cell.strip() for cell in row.strip("|").split("|")][column]
    raise KeyError(f"label {key} not found")


def split_sections(text: str, prefix: str) -> list[tuple[str, list[str]]]:
    sections: list[tuple[str, list[str]]] = []
    open_marker = ""
    for line in text.splitlines():
        was_open = bool(open_marker)
        open_marker = next_fence(open_marker, line)
        in_fence = was_open or bool(open_marker)
        if not in_fence and line.startswith(prefix) and not line.startswith(prefix + "#"):
            sections.append((line, []))
        elif sections:
            sections[-1][1].append(line)
    return sections


def section_body(text: str, *heading_texts: str) -> str:
    for heading_text in heading_texts:
        for heading, body in split_sections(text, "## "):
            if heading[3:].strip() == heading_text:
                return "\n".join(body).strip()
    return ""


def find_task(tasks_text: str, task_id: str) -> dict | None:
    lines = tasks_text.splitlines()
    for index, line in enumerate(lines):
        match = TASK_LINE.match(line)
        if not match or match.group(1) != task_id:
            continue
        detail = []
        for following in lines[index + 1:]:
            if following.startswith("- ["):
                break
            detail.append(following)
        return parse_task(task_id, match.group(2), detail)
    return None


def parse_task(task_id: str, title: str, detail: list[str]) -> dict:
    def field(name: str) -> str:
        for line in detail:
            match = re.match(rf"\s*- _{name}:\s*(.*?)_?\s*$", line)
            if match:
                return match.group(1)
        return ""

    return {
        "id": task_id,
        "title": title,
        "done_when": field("DoneWhen"),
        "requirements": expand_ids(field("Requirements")),
        "difficulty": field("Difficulty"),
        "boundary": [name.strip() for name in field("Boundary").split(",") if name.strip()],
        "depends": expand_ids(field("Depends")),
    }


def has_note(acceptance_heading: str) -> bool:
    found = ACCEPTANCE_HEADING.match(acceptance_heading)
    return bool(found and acceptance_heading[found.end():].strip(" *:"))


def requirement_rows(requirements_text: str, ids: list[str]) -> list[str]:
    """Rows for the wanted IDs. Handles `- N.M:` lines, `| N.M |` table rows (with the table header and the rule sentence above it) and Kiro's `### Requirement N` + numbered list.
    A heading of level 1-3 resets the requirement number; a level-4 heading keeps it only for `#### Acceptance Criteria` (or its Korean titles); level 5 and deeper are ignored.
    A row under an Acceptance Criteria heading that carries a note (for example "superseded by revision 4") comes with that heading, and the plain heading that follows a noted one is output too, so a reader can tell current rows from retired ones."""
    wanted = set(ids)
    rows: list[str] = []
    heading = ""
    requirement_number = kiro_number = current_ac = emitted_heading = emitted_ac = ""
    prose = ""
    table_header: list[str] = []
    open_marker = ""
    for line in requirements_text.splitlines():
        was_open = bool(open_marker)
        open_marker = next_fence(open_marker, line)
        if was_open or open_marker:
            continue
        level = len(line) - len(line.lstrip("#"))
        if HEADING_LINE.match(line):
            if level > 4:
                continue
            prose, table_header = "", []
            if level == 4:
                found = ACCEPTANCE_HEADING.match(line)
                requirement_number = kiro_number if found else ""
                current_ac = line if found else ""
                continue
            requirement_number = kiro_number = current_ac = ""
            if line.startswith("### "):
                heading = line
                found = KIRO_REQUIREMENT_HEADING.match(line)
                requirement_number = kiro_number = found.group(1) if found else ""
            continue
        if line.startswith("|"):
            if not TABLE_DATA_ROW.match(line):
                table_header = (table_header + [line])[-2:]
        elif line.strip():
            prose, table_header = line, []
        match = re.match(r"^\s*(?:- |\| ?)(\d+\.\d+)\s*[:|]", line)
        row_id = match.group(1) if match else ""
        if not row_id and requirement_number:
            numbered = re.match(r"^(\d+)\.\s", line)
            row_id = f"{requirement_number}.{numbered.group(1)}" if numbered else ""
        if row_id in wanted:
            if heading and heading != emitted_heading:
                rows.append(heading)
                emitted_heading, emitted_ac = heading, ""
            if current_ac and current_ac != emitted_ac and (has_note(current_ac) or has_note(emitted_ac)):
                rows.append(current_ac)
                emitted_ac = current_ac
            if line.startswith("|") and table_header:
                for extra in [prose, *table_header]:
                    if extra and extra not in rows:
                        rows.append(extra)
            rows.append(line)
    return rows


def component_sections(design_text: str, ids: list[str], boundary: list[str], requirements_labels: tuple[str, ...]) -> list[str]:
    wanted = set(ids)
    chosen = []
    for _, body in split_sections(design_text, "## "):
        for heading, lines in split_sections("\n".join(body), "### "):
            names_boundary = any(re.search(rf"(?<![A-Za-z0-9_]){re.escape(name)}(?![A-Za-z0-9_])", heading) for name in boundary)
            references = any(
                wanted.intersection(expand_ids(line))
                for line in lines
                if line.startswith("- ") and any(f"{label}:" in line for label in requirements_labels)
            )
            if names_boundary or references:
                chosen.append("\n".join([heading, *lines]).rstrip())
    return chosen
