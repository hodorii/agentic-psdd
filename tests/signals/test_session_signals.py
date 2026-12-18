import json
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).parents[2] / "skills" / "kiro-impl" / "scripts" / "session_signals.py"
sys.path.insert(0, str(SCRIPT.parent))
import session_signals


def make_database(path: Path) -> None:
    connection = sqlite3.connect(path)
    connection.executescript(
        "create table message (id text, session_id text, time_created integer, time_updated integer, data text);"
        "create table part (id text, message_id text, session_id text, time_created integer, time_updated integer, data text);"
    )

    def message(identifier, created, **data):
        connection.execute("insert into message values (?,?,?,?,?)", (identifier, "s1", created, created, json.dumps({"role": "assistant", **data})))

    def tool(identifier, status, error=""):
        state = {"status": status, "error": error} if error else {"status": status}
        connection.execute("insert into part values (?,?,?,?,?,?)", (identifier, "m1", "s1", 0, 0, json.dumps({"type": "tool", "tool": "edit", "state": state})))

    message("m1", 1000, tokens={"input": 9000, "output": 10, "cache": {"read": 500}}, finish="length")
    message("m2", 61000, tokens={"input": 12000, "output": 10, "cache": {"read": 0}}, finish="length")
    message("m3", 121000, tokens={"input": 15000, "output": 10, "cache": {"read": 0}}, finish="stop")
    tool("p1", "completed")
    tool("p2", "error", "invalid arguments: Missing key")
    tool("p3", "error", "oldString not found")
    tool("p4", "error", "PermissionDenied: user rejected")
    connection.commit()
    connection.close()


class CollectSignals(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.database = Path(self.directory.name) / "opencode.db"
        make_database(self.database)

    def test_counts_tool_errors_but_not_permission_refusals(self):
        signals = session_signals.collect(self.database, "s1")
        self.assertEqual(signals["tool_errors"], 2)

    def test_counts_length_finishes_first_input_and_elapsed(self):
        signals = session_signals.collect(self.database, "s1")
        self.assertEqual(signals["length_finishes"], 2)
        self.assertEqual(signals["first_step_input_tokens"], 9500)
        self.assertGreaterEqual(signals["max_step_input_tokens"], 9500)
        self.assertEqual(signals["elapsed_seconds"], 120)

    def test_unknown_session_reports_no_steps(self):
        signals = session_signals.collect(self.database, "missing")
        self.assertEqual(signals["steps"], 0)


def make_v2_database(path: Path) -> None:
    connection = sqlite3.connect(path)
    connection.executescript(
        "create table session_message (id text, session_id text, type text, seq integer, time_created integer, time_updated integer, data text);"
        "create table session_part (message_id text, session_id text, ordinal integer, type text, call_id text, time_created integer, time_updated integer, data text);"
    )
    exceeded = {"type": "provider.internal", "message": "Context size has been exceeded.", "status": 400}

    def message(seq, created, **data):
        connection.execute("insert into session_message values (?,?,?,?,?,?,?)", (f"m{seq}", "s1", "assistant", seq, created, created, json.dumps(data)))

    def tool(ordinal, status, error=None):
        state = {"status": status, **({"error": error} if error else {})}
        connection.execute("insert into session_part values ('m1','s1',?,'tool','c',0,0,?)", (ordinal, json.dumps({"type": "tool", "state": state})))

    message(1, 1000, tokens={"input": 6000, "cache": {"read": 0}}, finish="tool-calls")
    message(2, 31000, tokens={"input": 0}, finish="error", error=exceeded)
    message(3, 61000, tokens={"input": 0}, finish="error", error={"type": "aborted", "message": "Step interrupted"})
    tool(0, "error", {"type": "tool.execution", "message": "Could not find oldString in x"})
    tool(1, "error", {"type": "tool.execution", "message": "No changes to apply: oldString"})
    tool(2, "error", exceeded)
    tool(3, "error", {"type": "aborted", "message": "Tool execution interrupted"})
    connection.commit()
    connection.close()


class CollectSignalsVersion2(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.database = Path(self.directory.name) / "opencode.db"
        make_v2_database(self.database)

    def test_context_exceeded_is_counted_and_not_a_tool_error(self):
        signals = session_signals.collect(self.database, "s1")
        self.assertEqual(signals["context_exceeded"], 1)
        self.assertEqual(signals["tool_errors"], 2)

    def test_steps_first_input_and_elapsed(self):
        signals = session_signals.collect(self.database, "s1")
        self.assertEqual(signals["steps"], 3)
        self.assertEqual(signals["first_step_input_tokens"], 6000)
        self.assertEqual(signals["elapsed_seconds"], 60)

    def test_context_exceeded_alone_escalates(self):
        signals = {"tool_errors": 0, "length_finishes": 0, "context_exceeded": 1, "elapsed_seconds": 1, "steps": 3}
        self.assertEqual(session_signals.escalation_reasons(signals, max_seconds=None), ["context_exceeded"])


class CollectSignalsVersion23(unittest.TestCase):
    """opencode 2.3 keeps tool calls inside the assistant message content."""

    def test_tool_errors_in_message_content_are_counted(self):
        with tempfile.TemporaryDirectory() as directory:
            database = Path(directory) / "opencode.db"
            connection = sqlite3.connect(database)
            connection.executescript(
                "create table session_message (id text, session_id text, type text, seq integer, time_created integer, time_updated integer, data text);"
                "create table session_part (message_id text, session_id text, ordinal integer, type text, call_id text, time_created integer, time_updated integer, data text);"
            )
            content = [
                {"type": "tool", "state": {"status": "error", "error": "oldString not found"}},
                {"type": "tool", "state": {"status": "error", "error": "Missing key"}},
                {"type": "tool", "state": {"status": "completed"}},
            ]
            connection.execute("insert into session_message values ('m1','s1','assistant',1,1000,1000,?)", (json.dumps({"content": content, "time": {"created": 1000, "completed": 91000}}),))
            connection.commit()
            connection.close()
            signals = session_signals.collect(database, "s1")
            self.assertEqual(signals["tool_errors"], 2)
            self.assertEqual(signals["elapsed_seconds"], 90)


class MixedDatabase(unittest.TestCase):
    def test_session_only_in_legacy_tables_is_still_read(self):
        with tempfile.TemporaryDirectory() as directory:
            database = Path(directory) / "opencode.db"
            make_database(database)
            connection = sqlite3.connect(database)
            connection.executescript(
                "create table session_message (id text, session_id text, type text, seq integer, time_created integer, time_updated integer, data text);"
                "create table session_part (message_id text, session_id text, ordinal integer, type text, call_id text, time_created integer, time_updated integer, data text);"
            )
            connection.commit()
            connection.close()
            self.assertEqual(session_signals.collect(database, "s1")["steps"], 3)


class FirstStepFallback(unittest.TestCase):
    def test_step_finish_part_supplies_input_when_messages_carry_none(self):
        with tempfile.TemporaryDirectory() as directory:
            database = Path(directory) / "opencode.db"
            connection = sqlite3.connect(database)
            connection.executescript(
                "create table message (id text, session_id text, time_created integer, time_updated integer, data text);"
                "create table part (id text, message_id text, session_id text, time_created integer, time_updated integer, data text);"
            )
            connection.execute("insert into message values ('m1','s1',1,1,?)", (json.dumps({"role": "assistant", "tokens": {"input": 0, "cache": {"read": 0}}}),))
            connection.execute("insert into part values ('p1','m1','s1',1,1,?)", (json.dumps({"type": "step-finish", "tokens": {"input": 7000, "cache": {"read": 100}}}),))
            connection.commit()
            connection.close()
            self.assertEqual(session_signals.collect(database, "s1")["first_step_input_tokens"], 7100)


class EscalationReasons(unittest.TestCase):
    def test_each_signal_reaches_its_limit(self):
        signals = {"tool_errors": 2, "length_finishes": 2, "elapsed_seconds": 700, "steps": 3}
        reasons = session_signals.escalation_reasons(signals, max_seconds=600)
        self.assertEqual(sorted(reasons), ["elapsed", "length_finish", "tool_errors"])

    def test_below_limits_has_no_reason(self):
        signals = {"tool_errors": 1, "length_finishes": 1, "elapsed_seconds": 10, "steps": 3}
        self.assertEqual(session_signals.escalation_reasons(signals, max_seconds=600), [])

    def test_input_near_the_window_is_a_signal_only_when_the_context_is_given(self):
        signals = {"tool_errors": 0, "length_finishes": 0, "elapsed_seconds": 1, "max_step_input_tokens": 63000}
        self.assertEqual(session_signals.escalation_reasons(signals, None, context=65536), ["context_window_full"])
        self.assertEqual(session_signals.escalation_reasons(signals, None), [])

    def test_no_time_limit_when_not_given(self):
        signals = {"tool_errors": 0, "length_finishes": 0, "elapsed_seconds": 99999, "steps": 3}
        self.assertEqual(session_signals.escalation_reasons(signals, max_seconds=None), [])


class CommandLine(unittest.TestCase):
    def test_prints_json_and_exit_code_signals_escalation(self):
        with tempfile.TemporaryDirectory() as directory:
            database = Path(directory) / "opencode.db"
            make_database(database)
            result = subprocess.run([sys.executable, str(SCRIPT), "--db", str(database), "s1"], capture_output=True, text=True)
            self.assertEqual(result.returncode, 10, result.stderr)
            report = json.loads(result.stdout)
            self.assertEqual(sorted(report["escalate"]), ["length_finish", "tool_errors"])


    def test_unknown_session_exits_unreadable_not_clean(self):
        with tempfile.TemporaryDirectory() as directory:
            database = Path(directory) / "opencode.db"
            make_database(database)
            result = subprocess.run([sys.executable, str(SCRIPT), "--db", str(database), "nope"], capture_output=True, text=True)
            self.assertEqual(result.returncode, 2)
            self.assertIn("no assistant steps", result.stderr)

    def test_malformed_rows_exit_unreadable_in_every_table(self):
        legacy = ("create table message (id text, session_id text, time_created integer, time_updated integer, data text);"
                  "create table part (id text, message_id text, session_id text, time_created integer, time_updated integer, data text);")
        version2 = ("create table session_message (id text, session_id text, type text, seq integer, time_created integer, time_updated integer, data text);"
                    "create table session_part (message_id text, session_id text, ordinal integer, type text, call_id text, time_created integer, time_updated integer, data text);")
        assistant = json.dumps({"role": "assistant", "time": {"completed": 5}})
        cases = {
            "legacy message list": (legacy, "insert into message values ('m','s1',1,1,'[1]')"),
            "legacy message null data": (legacy, "insert into message values ('m','s1',1,1,NULL)"),
            "legacy message null time": (legacy, f"insert into message values ('m','s1',NULL,1,'{assistant}')"),
            "legacy part state string": (legacy, [f"insert into message values ('m','s1',1,1,'{assistant}')", "insert into part values ('p','m','s1',1,1,'{\"type\":\"tool\",\"state\":\"oops\"}')"]),
            "v2 message null data": (version2, "insert into session_message values ('m','s1','assistant',1,1,1,NULL)"),
            "v2 content not a list": (version2, "insert into session_message values ('m','s1','assistant',1,1,1,'{\"content\":5}')"),
            "v2 time not an object": (version2, "insert into session_message values ('m','s1','assistant',1,1,1,'{\"time\":5}')"),
            "v2 completed not a number": (version2, "insert into session_message values ('m','s1','assistant',1,1,1,'{\"time\":{\"completed\":\"x\"}}')"),
            "v2 tool state in content": (version2, "insert into session_message values ('m','s1','assistant',1,1,1,'{\"content\":[{\"type\":\"tool\",\"state\":\"x\"}]}')"),
        }
        for name, (schema, statements) in cases.items():
            with self.subTest(name), tempfile.TemporaryDirectory() as directory:
                database = Path(directory) / "opencode.db"
                connection = sqlite3.connect(database)
                connection.executescript(schema)
                for statement in ([statements] if isinstance(statements, str) else statements):
                    connection.execute(statement)
                connection.commit()
                connection.close()
                result = subprocess.run([sys.executable, str(SCRIPT), "--db", str(database), "s1"], capture_output=True, text=True)
                self.assertEqual(result.returncode, 2, result.stderr)
                self.assertNotIn("Traceback", result.stderr)

    def test_nan_and_deep_nesting_exit_unreadable(self):
        legacy = ("create table message (id text, session_id text, time_created integer, time_updated integer, data text);"
                  "create table part (id text, message_id text, session_id text, time_created integer, time_updated integer, data text);")
        cases = {
            "nan completed": json.dumps({"role": "assistant"})[:-1] + ', "time": {"completed": NaN}}',
            "huge float completed": json.dumps({"role": "assistant"})[:-1] + ', "time": {"completed": 1e400}}',
            "bool completed": json.dumps({"role": "assistant", "time": {"completed": True}}),
            "deep nesting": '{"role": "assistant", "error": ' + "[" * 200000 + "]" * 200000 + "}",
        }
        for name, data in cases.items():
            with self.subTest(name), tempfile.TemporaryDirectory() as directory:
                database = Path(directory) / "opencode.db"
                connection = sqlite3.connect(database)
                connection.executescript(legacy)
                connection.execute("insert into message values ('m','s1',1,1,?)", (data,))
                connection.commit()
                connection.close()
                result = subprocess.run([sys.executable, str(SCRIPT), "--db", str(database), "--max-seconds", "10", "s1"], capture_output=True, text=True)
                self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
                self.assertNotIn("Traceback", result.stderr)

    def test_non_integer_token_counts_count_as_zero(self):
        self.assertEqual(session_signals.input_tokens({"input": "x", "cache": {"read": 5}}), 5)

    def test_missing_database_exits_unreadable(self):
        result = subprocess.run([sys.executable, str(SCRIPT), "--db", "/nonexistent/opencode.db", "s1"], capture_output=True, text=True)
        self.assertEqual(result.returncode, 2)


if __name__ == "__main__":
    unittest.main()
