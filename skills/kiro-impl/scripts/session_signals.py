"""Read an opencode session's escalation signals from the session database (read only).

opencode 2.x stores sessions in session_message and session_part; older versions use message and part.
"""
import argparse
import json
import os
import sqlite3
import sys
from pathlib import Path

DEFAULT_DATABASE = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share") / "opencode" / "opencode.db"
TOOL_ERROR_LIMIT = 2
LENGTH_FINISH_LIMIT = 2
CONTEXT_EXCEEDED_LIMIT = 1
CONTEXT_FULL_RATIO = 0.95
ESCALATION_EXIT_CODE = 10
UNREADABLE_EXIT_CODE = 2
USER_REFUSAL_MARKERS = ("PermissionDenied", "rejected the", "Aborted", "aborted")
CONTEXT_EXCEEDED_MARKERS = ("Context size has been exceeded", "context length", "maximum context")


def read_rows(connection: sqlite3.Connection, session_id: str) -> tuple[list, list]:
    tables = {name for (name,) in connection.execute("select name from sqlite_master where type = 'table'")}
    if "session_message" in tables:
        messages = connection.execute(
            "select time_created, data from session_message where session_id = ? and type = 'assistant' order by seq", (session_id,)
        ).fetchall()
        if messages:
            parts = connection.execute("select data from session_part where session_id = ?", (session_id,)).fetchall()
            return messages, parts + tool_entries(messages)
    if "message" not in tables:
        return [], []
    messages = connection.execute(
        "select time_created, data from message where session_id = ? order by time_created", (session_id,)
    ).fetchall()
    messages = [(created, data) for created, data in messages if as_record(data).get("role") == "assistant"]
    parts = connection.execute("select data from part where session_id = ?", (session_id,)).fetchall()
    return messages, parts


def tool_entries(messages: list) -> list:
    """opencode 2.3 keeps tool calls inside the assistant message content instead of session_part."""
    entries = []
    for _, data in messages:
        entries += [(json.dumps(item),) for item in as_record(data).get("content") or [] if isinstance(item, dict) and item.get("type") == "tool"]
    return entries


def collect(database: Path, session_id: str) -> dict:
    connection = sqlite3.connect(f"file:{database}?mode=ro", uri=True)
    try:
        rows, parts = read_rows(connection, session_id)
    finally:
        connection.close()
    assistant = [(created, as_record(data)) for created, data in rows]
    return {
        "session": session_id,
        "steps": len(assistant),
        "tool_errors": sum(1 for (data,) in parts if is_model_tool_error(as_record(data))),
        "length_finishes": sum(1 for _, message in assistant if message.get("finish") == "length"),
        "context_exceeded": sum(1 for _, message in assistant if mentions_context_exceeded(message.get("error"))),
        "first_step_input_tokens": first_step_input(assistant, parts),
        "max_step_input_tokens": max_step_input(assistant, parts),
        "elapsed_seconds": elapsed_seconds(assistant),
    }


def elapsed_seconds(assistant: list) -> int:
    if not assistant:
        return 0
    started = assistant[0][0]
    last = assistant[-1]
    finished = (last[1].get("time") or {}).get("completed") or last[0]
    if isinstance(finished, bool) or not isinstance(finished, int):
        raise ValueError(f"time.completed is not an integer: {finished!r}")
    return max(finished - started, 0) // 1000


def reject_constant(name: str):
    raise ValueError(f"non-finite number {name} in session row")


def as_record(data: str) -> dict:
    record = json.loads(data, parse_constant=reject_constant)
    if not isinstance(record, dict):
        raise ValueError(f"session row is not a JSON object: {data[:40]}")
    return record


def mentions_context_exceeded(error) -> bool:
    return error is not None and any(marker in json.dumps(error) for marker in CONTEXT_EXCEEDED_MARKERS)


def input_tokens(tokens) -> int:
    if not isinstance(tokens, dict):
        return 0
    cache = tokens.get("cache")
    cache_read = cache.get("read") if isinstance(cache, dict) else 0
    return sum(value for value in (tokens.get("input"), cache_read) if isinstance(value, int))


def first_step_input(assistant: list, parts: list) -> int:
    for _, message in assistant:
        if input_tokens(message.get("tokens")):
            return input_tokens(message["tokens"])
    for (data,) in parts:
        part = as_record(data)
        if part.get("type") == "step-finish" and input_tokens(part.get("tokens")):
            return input_tokens(part["tokens"])
    return 0


def max_step_input(assistant: list, parts: list) -> int:
    counts = [input_tokens(message.get("tokens")) for _, message in assistant]
    for (data,) in parts:
        part = as_record(data)
        if part.get("type") == "step-finish":
            counts.append(input_tokens(part.get("tokens")))
    return max(counts, default=0)


def is_model_tool_error(part: dict) -> bool:
    if part.get("type") != "tool":
        return False
    state = part.get("state") or {}
    if state.get("status") != "error":
        return False
    text = json.dumps(state.get("error", ""))
    return not any(marker in text for marker in USER_REFUSAL_MARKERS) and not any(marker in text for marker in CONTEXT_EXCEEDED_MARKERS)


def escalation_reasons(signals: dict, max_seconds: int | None, context: int | None = None) -> list[str]:
    reasons = []
    if signals["tool_errors"] >= TOOL_ERROR_LIMIT:
        reasons.append("tool_errors")
    if signals["length_finishes"] >= LENGTH_FINISH_LIMIT:
        reasons.append("length_finish")
    if signals.get("context_exceeded", 0) >= CONTEXT_EXCEEDED_LIMIT:
        reasons.append("context_exceeded")
    if context is not None and signals.get("max_step_input_tokens", 0) >= CONTEXT_FULL_RATIO * context:
        reasons.append("context_window_full")
    if max_seconds is not None and signals["elapsed_seconds"] > max_seconds:
        reasons.append("elapsed")
    return reasons


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("session_id")
    parser.add_argument("--db", type=Path, default=DEFAULT_DATABASE)
    parser.add_argument("--max-seconds", type=int, default=None)
    parser.add_argument("--context", type=int, default=None, help="effective context of the model server")
    arguments = parser.parse_args()
    if not arguments.db.is_file():
        print(f"session database not found: {arguments.db}", file=sys.stderr)
        sys.exit(UNREADABLE_EXIT_CODE)
    try:
        signals = collect(arguments.db, arguments.session_id)
    except (sqlite3.Error, ValueError, TypeError, AttributeError, RecursionError) as error:
        print(f"session database unreadable ({type(error).__name__}): {error}", file=sys.stderr)
        sys.exit(UNREADABLE_EXIT_CODE)
    if signals["steps"] == 0:
        print(f"no assistant steps for session {arguments.session_id}; the id or the database is wrong", file=sys.stderr)
        sys.exit(UNREADABLE_EXIT_CODE)
    signals["escalate"] = escalation_reasons(signals, arguments.max_seconds, arguments.context)
    print(json.dumps(signals, indent=2))
    sys.exit(ESCALATION_EXIT_CODE if signals["escalate"] else 0)


if __name__ == "__main__":
    main()
