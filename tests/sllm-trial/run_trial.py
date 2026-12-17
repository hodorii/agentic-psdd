"""Run the same low tasks through a small model under two brief styles and tabulate the signals.

Condition current: the whole spec directory is in the working directory, the model reads it.
Condition slice:   no spec directory, the brief carries task_slice.py output.
"""
import argparse
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).parent
REPOSITORY = HERE.parents[1]
SCRIPTS = REPOSITORY / "skills" / "kiro-impl" / "scripts"
sys.path.insert(0, str(SCRIPTS))
import session_signals
import spec_text

FIXTURE = HERE / "fixture"
TRUNCATION_RATIO = 0.95
ID_OFFSET = 9000
PADDING_FILES = ("requirements.md", "design.md", "tasks.md")
IMPLEMENTER_PROMPT = REPOSITORY / "skills" / "kiro-impl" / "templates" / "implementer-prompt.md"
RUN_TIMEOUT_SECONDS = 900
TEST_TIMEOUT_SECONDS = 60
BASE_URL_VARIABLE = "SLLM_TRIAL_BASE_URL"
SOURCE_LINE = re.compile(r"in (textkit/\w+\.py)")


def task_module(task: dict) -> str:
    return SOURCE_LINE.search(task["title"]).group(1)


def build_prompt(task: dict, condition: str, slice_text: str) -> str:
    module = task_module(task)
    test_module = "tests.test_" + Path(module).stem
    assignment = [
        "## Assignment",
        f"Task {task['id']}: {task['title']}",
        "Deliverable type: code (non-behavioral)",
        f"Boundary: edit only {module}; do not touch tests",
        f"Validation command: python3 -m unittest {test_module}",
    ]
    if condition == "current":
        assignment += ["Spec files: spec/requirements.md, spec/design.md, spec/tasks.md (read the sections this task needs)"]
    else:
        assignment += ["Task context follows.", "", slice_text]
    return IMPLEMENTER_PROMPT.read_text(encoding="utf-8") + "\n\n---\n" + "\n".join(assignment) + "\n"


def offset_requirement_ids(name: str, text: str) -> str:
    """Move the padding's requirement IDs out of the fixture's range so no brief picks up its rows or components."""
    def shift(match: re.Match) -> str:
        first = f"{int(match.group(1)) + ID_OFFSET}.{match.group(2)}"
        return first if match.group(3) is None else f"{first}~{int(match.group(3)) + ID_OFFSET}.{match.group(4)}"

    text = spec_text.ID_TOKEN.sub(shift, text)
    if name == "requirements.md":
        text = re.sub(r"(?m)^(#{1,6}\s+(?:Requirement|요구사항)?\s*)(\d+)\b", lambda m: f"{m.group(1)}{int(m.group(2)) + ID_OFFSET}", text)
    return text


def padded_spec(root: Path, padding: Path | None) -> Path:
    """Fixture spec with a real spec's text appended after it, so the spec is as large as a real one."""
    spec = root / "spec"
    shutil.copytree(FIXTURE / "spec", spec)
    if padding is not None:
        for name in PADDING_FILES:
            extra = (padding / name).read_text(encoding="utf-8")
            extra = offset_requirement_ids(name, extra)
            with open(spec / name, "a", encoding="utf-8") as handle:
                handle.write("\n\n## Appendix (other feature, not part of the assignment)\n\n" + extra)
    return spec


def prepare_workdir(root: Path, condition: str, spec: Path) -> Path:
    work = root / "work"
    shutil.copytree(FIXTURE / "project", work)
    if condition == "current":
        shutil.copytree(spec, work / "spec")
    return work


def slice_for(spec: Path, task_id: str) -> str:
    result = subprocess.run(
        [sys.executable, str(SCRIPTS / "task_slice.py"), str(spec), task_id, "--templates", str(REPOSITORY / "templates")],
        capture_output=True, text=True, check=True,
    )
    return result.stdout


def passes(work: Path, module: str) -> bool:
    test_module = "tests.test_" + Path(module).stem
    try:
        return subprocess.run([sys.executable, "-m", "unittest", test_module], cwd=work, capture_output=True, timeout=TEST_TIMEOUT_SECONDS).returncode == 0
    except subprocess.TimeoutExpired:
        return False


def changed_outside_boundary(work: Path, module: str) -> list[str]:
    changed = []
    for path in sorted(work.rglob("*")):
        relative = path.relative_to(work).as_posix()
        if not path.is_file() or relative == module or "__pycache__" in relative or relative.startswith(("spec/", ".git/")):
            continue
        original = FIXTURE / "project" / relative
        if not original.exists() or original.read_bytes() != path.read_bytes():
            changed.append(relative)
    for original in sorted((FIXTURE / "project").rglob("*.py")):
        relative = original.relative_to(FIXTURE / "project").as_posix()
        if relative != module and not (work / relative).exists():
            changed.append(f"{relative} (deleted)")
    return changed


def run_opencode(command: list[str], work: Path, environment: dict) -> tuple[bool, str, int]:
    """Run in its own process group so a timeout also stops the private server opencode starts."""
    process = subprocess.Popen(command, cwd=work, env=environment, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, start_new_session=True)
    try:
        output, _ = process.communicate(timeout=RUN_TIMEOUT_SECONDS)
        return False, output, process.returncode
    except subprocess.TimeoutExpired:
        os.killpg(process.pid, signal.SIGKILL)
        output, _ = process.communicate()
        return True, output or "", -1


def run_one(opencode: str, model: str, task: dict, condition: str, repeat: int, output: Path, padding: Path | None, context: int) -> dict:
    root = Path(tempfile.mkdtemp(prefix="sllm-trial-", dir=output))
    spec = padded_spec(root, padding)
    work = prepare_workdir(root, condition, spec)
    config_home = root / "config"
    (config_home / "opencode").mkdir(parents=True)
    shutil.copy(HERE / "opencode-trial.json", config_home / "opencode" / "opencode.json")
    data_home = root / "data"
    slice_text = slice_for(spec, task["id"]) if condition == "slice" else ""
    prompt = build_prompt(task, condition, slice_text)
    subprocess.run(["git", "init", "-q"], cwd=work, check=True)
    environment = {**os.environ, "XDG_CONFIG_HOME": str(config_home), "XDG_DATA_HOME": str(data_home), "OPENCODE_DISABLE_CLAUDE_CODE": "1"}
    started = time.time()
    timed_out, final_text, return_code = run_opencode([opencode, "run", "--standalone", "-m", model, prompt], work, environment)
    module = task_module(task)
    row = {
        "task": task["id"], "condition": condition, "repeat": repeat, "model": model,
        "seconds": round(time.time() - started), "return_code": return_code, "timed_out": timed_out,
        "tests_pass": passes(work, module), "outside_boundary": changed_outside_boundary(work, module),
        "has_status_report": "STATUS:" in final_text, "prompt_bytes": len(prompt.encode("utf-8")),
    }
    row.update(signals_of(data_home))
    row["truncation_suspect"] = is_truncation_suspect(row.get("signals"), context)
    return row


def is_truncation_suspect(signals: dict | None, context: int) -> bool:
    """A server that silently drops the oldest input reports prompt tokens pinned at its window."""
    return bool(signals) and signals["max_step_input_tokens"] >= TRUNCATION_RATIO * context


def signals_of(data_home: Path) -> dict:
    database = data_home / "opencode" / "opencode.db"
    if not database.is_file():
        return {"signals": None}
    import sqlite3
    connection = sqlite3.connect(f"file:{database}?mode=ro", uri=True)
    table = "session_v2" if connection.execute("select 1 from sqlite_master where name = 'session_v2'").fetchone() else "session"
    try:
        sessions = [identifier for (identifier,) in connection.execute(f"select id from {table} order by time_created")]
    finally:
        connection.close()
    if not sessions:
        return {"signals": None}
    signals = session_signals.collect(database, sessions[0])
    return {"signals": {key: signals[key] for key in ("steps", "tool_errors", "length_finishes", "context_exceeded", "first_step_input_tokens", "max_step_input_tokens", "elapsed_seconds")}}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", required=True)
    parser.add_argument("--tasks", default="1.1,2.1,3.1")
    parser.add_argument("--conditions", default="current,slice")
    parser.add_argument("--repeats", type=int, default=2)
    parser.add_argument("--opencode", default="opencode")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--padding-spec", type=Path, help="real spec directory appended to the fixture spec")
    parser.add_argument("--context", type=int, required=True, help="the serving window of the model, for the truncation check")
    arguments = parser.parse_args()
    if not os.environ.get(BASE_URL_VARIABLE):
        sys.exit(f"set {BASE_URL_VARIABLE} to the OpenAI-compatible base URL of the model server")
    arguments.output.mkdir(parents=True, exist_ok=True)
    tasks_text = (FIXTURE / "spec" / "tasks.md").read_text(encoding="utf-8")
    results = []
    selected = {task_id: spec_text.find_task(tasks_text, task_id) for task_id in arguments.tasks.split(",")}
    missing = [task_id for task_id, task in selected.items() if task is None]
    if missing:
        sys.exit(f"tasks not found in the fixture spec: {', '.join(missing)}")
    for repeat in range(1, arguments.repeats + 1):
        for task_id, task in selected.items():
            for condition in arguments.conditions.split(","):
                row = run_one(arguments.opencode, arguments.model, task, condition, repeat, arguments.output, arguments.padding_spec, arguments.context)
                results.append(row)
                (arguments.output / "results.json").write_text(json.dumps(results, indent=1), encoding="utf-8")
                print(json.dumps(row), flush=True)


if __name__ == "__main__":
    main()
