"""BPMN and DMN diagrams kept as derived views of biz-process.md; see kiro-biz-process rules/bpmn-diagram-rules.md."""
from __future__ import annotations

import re
from glob import escape as glob_escape
import xml.etree.ElementTree as ElementTree
from pathlib import Path

from lint_business_rules import BR_DEFINITION_PATTERN, BR_TOKEN_PATTERN, SENTENCE_ENDING_PATTERN
from lint_findings import ERROR, WARNING, Finding, markdown_files_under, read_lines, relative_path
from lint_tree_view import HEADING_ID_PATTERN

DIAGRAM_SUFFIXES = (".bpmn", ".dmn")
IMAGE_SUFFIXES = (".png", ".svg")
DIAGRAM_FOLDER = "diagrams"
# Every dotted segment is taken, so an unknown child (BP-x.A1.X9) is not read as its known parent.
PROCESS_TOKEN_PATTERN = re.compile(r"BP-[A-Za-z0-9-]+(?:\.[A-Za-z0-9]+)*")
NAMED_ELEMENTS = {
    "participant", "lane", "subProcess", "callActivity", "task", "userTask", "serviceTask", "sendTask", "receiveTask",
    "manualTask", "businessRuleTask", "scriptTask", "startEvent", "endEvent", "intermediateCatchEvent",
    "intermediateThrowEvent", "boundaryEvent", "exclusiveGateway", "inclusiveGateway", "parallelGateway",
    "eventBasedGateway", "complexGateway", "decision",
}
UNCONDITIONAL_ENTRIES = {"", "-"}


def defined_ids(specs: Path) -> set[str]:
    ids = set()
    for biz_process in markdown_files_under(specs, "biz-process.md"):
        for line in read_lines(biz_process):
            match = HEADING_ID_PATTERN.match(line) or BR_DEFINITION_PATTERN.match(line)
            if match:
                ids.add(match[1])
    return ids


def diagram_files(specs: Path) -> list[Path]:
    return sorted(path for path in specs.rglob("*") if path.suffix in DIAGRAM_SUFFIXES and path.is_file()) if specs.is_dir() else []


def local_name(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def line_of(lines: list[str], element_id: str | None) -> int:
    needle = f'id="{element_id}"'
    return next((number for number, line in enumerate(lines, start=1) if element_id and needle in line), 1)


def check_references(shown_path: str, lines: list[str], ids: set[str]) -> list[Finding]:
    findings = []
    for number, line in enumerate(lines, start=1):
        for token in PROCESS_TOKEN_PATTERN.findall(line) + BR_TOKEN_PATTERN.findall(line):
            if token not in ids:
                findings.append(Finding(shown_path, number, ERROR, "diagram-ref", f"{token} is not an L1~L4 id or BR- rule of any biz-process.md"))
    return findings


def check_names(shown_path: str, lines: list[str], root_element: ElementTree.Element) -> list[Finding]:
    findings = []
    for element in root_element.iter():
        name = (element.get("name") or "").strip()
        if local_name(element.tag) in NAMED_ELEMENTS and SENTENCE_ENDING_PATTERN.search(name):
            findings.append(Finding(shown_path, line_of(lines, element.get("id")), WARNING, "diagram-name-noun", f"name '{name}' ends like a sentence; use a noun phrase"))
    return findings


def entry_text(entry: ElementTree.Element) -> str:
    text = next((child.text or "" for child in entry if local_name(child.tag) == "text"), "")
    return text.strip()


def check_decision_tables(shown_path: str, lines: list[str], root_element: ElementTree.Element) -> list[Finding]:
    findings = []
    for table in (element for element in root_element.iter() if local_name(element.tag) == "decisionTable"):
        if (table.get("hitPolicy") or "").upper() == "FIRST":
            findings.append(Finding(shown_path, line_of(lines, table.get("id")), WARNING, "dmn-hit-first", "hit policy FIRST depends on rule order and hides overlaps; collect unmet reasons instead"))
        for rule in (child for child in table if local_name(child.tag) == "rule"):
            entries = [entry_text(child) for child in rule if local_name(child.tag) == "inputEntry"]
            if all(entry in UNCONDITIONAL_ENTRIES for entry in entries):
                findings.append(Finding(shown_path, line_of(lines, rule.get("id")), WARNING, "dmn-unconditional-rule", f"rule {rule.get('id')} matches any input, also empty values (fail-open); state its conditions"))
    return findings


def check_diagram(path: Path, root: Path, ids: set[str]) -> list[Finding]:
    shown_path = relative_path(path, root)
    try:
        text = path.read_text(encoding="utf-8")
        root_element = ElementTree.fromstring(text)
    except (UnicodeDecodeError, ElementTree.ParseError) as error:
        return [Finding(shown_path, 1, ERROR, "diagram-xml", f"not readable as UTF-8 XML: {error}")]
    lines = text.splitlines()
    return check_references(shown_path, lines, ids) + check_names(shown_path, lines, root_element) + check_decision_tables(shown_path, lines, root_element)


def image_files(specs: Path) -> list[Path]:
    if not specs.is_dir():
        return []
    return sorted(path for path in specs.rglob("*") if path.suffix.lower() in IMAGE_SUFFIXES and path.parent.name == DIAGRAM_FOLDER and path.is_file())


def has_source(image: Path) -> bool:
    sources = {path.name.lower() for suffix in DIAGRAM_SUFFIXES for path in image.parent.glob(f"{glob_escape(image.stem)}.*") if path.suffix.lower() == suffix}
    return bool(sources)


def check_image_sources(root: Path, specs: Path) -> list[Finding]:
    return [
        Finding(relative_path(image, root), 1, ERROR, "diagram-source-missing", f"no {image.stem}.bpmn or {image.stem}.dmn beside it; add the source")
        for image in image_files(specs)
        if not has_source(image)
    ]


def check_diagrams(root: Path, specs: Path) -> list[Finding]:
    ids = defined_ids(specs)
    return [finding for path in diagram_files(specs) for finding in check_diagram(path, root, ids)] + check_image_sources(root, specs)
