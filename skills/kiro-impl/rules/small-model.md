# Small-model implementers

Read when a task is `_Difficulty: low` or the implementer's effective context is 64K tokens or less. A small model fails first on setup and context, not on the method.

## Preflight, once per implementer model
- Effective context = the serving side's per-slot context (llama.cpp `/props` `n_ctx` divided by parallel slots, Ollama `num_ctx`), not the client's displayed limit.
- Client `limit.context` <= 80% of the effective context; `limit.output` <= 1/8 of it. The values live in the harness settings (SSoT); this rule only states the bound. A mismatch is fixed in the settings before the task starts.
- The first-step input of the harness (system prompt, tool definitions, skill list) counts against the budget. Measure it once with `scripts/session_signals.py` on a trivial session; the brief fits in what is left.

## Brief budget
- Brief <= 25% of the effective context; one fresh session per task.
- Build it with `scripts/task_slice.py` as `SKILL.md` states. A `low` task goes to a small model only with such a brief; when the script cannot build it, pick the sections by hand and keep the budget.

## Escalation signals
Collect after each implementer run: `scripts/session_signals.py <session-id> [--max-seconds N]` (opencode session database, read only). Exit code 10 means escalate; exit code 2 means the signals could not be read (not a clean result).
- Context-exceeded provider errors >= 1, tool errors >= 2 (user refusals and context errors not counted), `length` finishes >= 2, or elapsed time over the limit the orchestrator set.
- Retry loops are not recorded as such; the repeated context-exceeded errors they produce are. Prevent the first one with the preflight.
- A server that drops the oldest input without an error (Ollama) never raises the context-exceeded signal. Pass `--context <effective context>` to `session_signals.py`: a step whose input reaches 95% of it is a `context_window_full` signal.
- Escalation: reassign one grade up, or dispatch the debugger. At `high` there is no grade above: dispatch the debugger, then report to the user.
- Exit code 2 means no signals could be read (database missing or unreadable, no steps for the session id); it is not a clean result.
- Record the signal values and the reason per task in STATUS.

## Grades
- Match implementers to `_Difficulty:` as `SKILL.md` states.
- A script does lint, tree view, label rendering and load measurement; no model is needed.
- The reviewer gate runs at least at the implementer's grade, independent when the host can dispatch it (`SKILL.md` Reviewer gate mode); a small model reviewing its own grade is not evidence.
