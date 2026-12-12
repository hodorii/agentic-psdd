# bpmn-diagram-rules

> Drawing rules for BPMN and DMN diagrams of a biz-process.md; read only when diagrams are requested. biz-process.md stays the SSoT and a diagram is a derived view: it adds no node, rule or wording of its own.

## 1. Three diagram levels
Each diagram spans two drill-down levels; a level keeps its meaning from `{{SKILLS}}/kiro-steering/rules/standards-glossary.md`, the table only places it in the drawing.

| Diagram | Pool | Lane | Task |
|---|---|---|---|
| Process | each participating organization: the external organizations and ours | a role of that organization, from the biz-process subjects | L2 Activity, as a call activity of its Activity diagram |
| Activity | the L2 Activity | an L3 FunctionGroup/UI (a screen group); lane documentation lists its screen ids | L4 Step; a Step with a Step diagram is a call activity |
| Step | the L4 Step | an L5 DetailStep | L6 Logic: a business rule task per judgment rule, decided in DMN |

- Process diagram: each L1 Process is a group around its Activities. An organization whose own actions biz-process.md does not describe is a collapsed pool. An Activity left out is named in an annotation with the reason.
- Activity and Step diagrams: an organization the flow exchanges messages with is a collapsed pool.

## 2. Names
- Every name is a noun phrase taken from the biz-process node it shows: pool, lane, task, event, gateway, decision.
- Gateway: the question it decides, phrased as "<thing> or not"; outgoing flows carry the answers.
- Event: the state reached (approval completed), not an action; a start event names the state that starts the work.
- Task: the activity. Rule ids, review status and pending notes go to documentation or an annotation, never into a name.
- Names and annotations are Human-Typeable (`AGENTS.md`).

## 3. Structure
- Every process has a start event and one end event per end state.
- Levels connect by call activity (`calledElement` = the called process id); a called process starts with a none start event. A gateway right after a call activity branches with the names of the called process's end events.
- Message flows run only between pools, each named and bound to a message definition (`messageRef`). Inside one organization use a sequence flow or a conditional start event whose condition text cites its `BR-` ids.
- State read by several roles (a consent, a usage count) is a data store with data associations, not a message.
- Repetition per item is a multi-instance sub-process with an end event per item result.
- Flows merge through a gateway.
- Task and event types use the standard markers (user, service, send, receive, manual, business rule; message, timer, error, conditional), taken from the biz-process subject, system response and external exchange.
- Each file has its own Definitions and Collaboration ids. Element documentation holds the biz-process id (L1~L4) and the `BR-` ids the element applies.

## 4. Decisions (DMN)
- Only judgment rules (several conditions give one result) become decisions. Statements of fact (what is recorded, who is notified, what is shown) stay annotations or tables.
- Fail-closed: no rule without conditions. Unmet reasons are collected (hit policy COLLECT) by conditions that also catch empty input, e.g. `not(true)` for a boolean; the pass decision is a literal expression true only when nothing was collected (`reasons = null or count(reasons) = 0`). Hit policy FIRST is not used.
- An output text is the exact wording screens and messages show.
- The decision names its business rule task (`usingTask`) and the task documentation names the decision id. Each rule's description holds its `BR-` id; a rule still awaiting a decision says so there.
- A DMN file carries DMNDI so its requirements diagram opens.

## 5. Checks and review
- Before review both run clean:
  - `python3 {{SKILLS}}/kiro-steering/scripts/doc_lint.py` - diagram rows of `{{SKILLS}}/kiro-steering/rules/doc-lint.md`, for diagrams under `{{SPECS}}` or `{{REFERENCE}}`
  - `node {{SKILLS}}/kiro-biz-process/scripts/bpmn-check/bpmn_check.mjs --render --strict <files or directories>` - parse, bpmnlint recommended, and bpmn.io viewer import; `npm install` once in that directory; `--render` needs Chrome or Chromium (`CHROME_PATH`)
- Then an independent review in a fresh context against BPMN 2.0.2, DMN 1.3 and these rules, findings graded must, should, note. A finding that contradicts a user rule goes to the user as a decision, not into the diagram.
- A diagram change that needs a node or rule biz-process.md lacks is made in biz-process.md first, under its approval rule (`rules/biz-process-rules.md` section 6).
