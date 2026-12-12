# bpmn-diagram-rules

> Drawing rules for BPMN and DMN diagrams of a biz-process.md; read only when diagrams are requested. biz-process.md stays the SSoT and a diagram is a derived view: it adds no node, rule or wording of its own.

## 1. Three diagram levels
Each diagram spans two drill-down levels; a level keeps its meaning from `{{SKILLS}}/kiro-steering/rules/standards-glossary.md`, the table only places it in the drawing.

| Diagram | Pool | Lane | Task |
|---|---|---|---|
| Process | a side of the boundary between external systems and our internal system, decided by the system a node is performed in, not by the performer's organization: one pool for the external systems, one for ours. A person of an external organization who works in our system's screens is a lane in our pool. Pools are named for the systems, never for an organization | a pool's top lanes are the perspectives the biz-process subjects name (an organization, the end user, or our system), one lane each; the actors inside a perspective (a role or a system) are its child lanes. A perspective with a single actor is a single lane. A pool holding one perspective has no perspective lane | L2 Activity as a call activity; where parts of one Activity fall to different actors, those L3 or L4 nodes as call activities instead |
| Activity | the L2 Activity | an L3 FunctionGroup/UI (a screen group); lane documentation lists its screen ids from the screen design documents (`kiro-spec-design` `rules/design-principles.md`) | L4 Step; a Step with a Step diagram is a call activity |
| Step | the L4 Step | an L5 DetailStep | the work of the DetailStep as user and service tasks; an L6 judgment rule as a business rule task decided in DMN (section 4); other L6 rules in documentation or annotations |

- Process diagram: each L1 Process is a group around its activities. An Activity left out of a Process diagram is named in an annotation with the reason; the detailed view leaves out only Activities outside the feature scope.
- Layout: flows run left to right in biz-process order, each message flow runs vertically between ends on one x, and receiving events follow the order of their callers; aim for no crossing lines.
- Legend: on a Process diagram canvas the annotations carry only left-out Activities and pending decisions; drawing conventions and symbol keys live in a legend file `diagrams/legend.md`.
- Activity and Step diagrams: the pool is the drilled-down process, not a system side. The other side the flow exchanges messages with is a collapsed pool named as the Process diagram names that pool or lane.
- Diagram files live in `{{SPECS}}/<feature>/diagrams/`. When diagrams are requested, the `.bpmn` and `.dmn` sources are required deliverables; a PNG or SVG is a rendering kept under the same file name stem, never alone.

## 1a. Process overview view
- A Process diagram of more than about 30 flow nodes gets an overview view beside it for business readers: a separate file `<name>-overview`, while the detailed view stays the record and is not changed by it.
- The overview keeps the pools and perspective lanes and folds child lanes into their perspective lane. It shows the main path of each L1 Process as call activities; secondary Activities and send tasks stay in the detailed view and one annotation lists them with the reason.
- It adds no node: each name and `calledElement` it shows is the one the detailed view has, unnamed gateways and one start event that merges several message start events of the detailed view (named for what they share) excepted. The boundary exchange and notification rules of section 3 are met by the detailed view; the overview may leave out message flows and send tasks.
- Cap: 35 flow nodes, checked by `bpmn_check.mjs --max-flow-nodes 35` on the overview file alone. A flow that would run back across the diagram stays in the detailed view.

## 2. Names
- Every name is a noun phrase taken from the biz-process node it shows: pool, lane, task, event, gateway, decision.
- Gateway: the question it decides, phrased as "<thing> or not"; outgoing flows carry the answers.
- Event: the state reached (approval completed), not an action; a start event names the state that starts the work.
- Task: the activity. Rule ids, review status and pending notes go to documentation or an annotation, never into a name.
- Names and annotations inside `.bpmn` and `.dmn` files are exempt from Human-Typeable (`AGENTS.md`); the same text copied into a `.md` file is not. What lint checks is in `{{SKILLS}}/kiro-steering/rules/doc-lint.md`.

## 3. Structure
- Every process has a start event and one end event per end state.
- Levels connect by call activity (`calledElement` = the called process id); a called process starts with a none start event. A gateway right after a call activity branches with the names of the called process's end events.
- Message flows run only between pools, that is across the system boundary, each named and bound to a message definition (`messageRef`). Inside one pool, also between lanes, use a sequence flow or a conditional start event whose condition text cites its `BR-` ids.
- Every exchange across the boundary that the biz-process names, an API call, a mail or a redirect, is a message flow; the receiving side is a task or event in the lane of the system that handles it. A notification inside one pool is a send task in the sending lane; where a mail to an outside mailbox leaves the system is written in the send task documentation.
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
  - `python3 {{SKILLS}}/kiro-steering/scripts/doc_lint.py` - diagram rows of `{{SKILLS}}/kiro-steering/rules/doc-lint.md`
  - `node {{SKILLS}}/kiro-biz-process/scripts/bpmn-check/bpmn_check.mjs --render --strict <files or directories>` - parse, bpmnlint recommended, and bpmn.io viewer import; `npm ci` once in that directory; Node 20.12 or newer, and for `--render` Node 22.12 or newer with Chrome or Chromium (`CHROME_PATH`)
- Then an independent review in a fresh context against BPMN 2.0.2, DMN 1.3 and these rules (an overview: its names and `calledElement` values are in the detailed view, and lines cross as little as possible), findings graded must, should, note. A finding that contradicts a user rule goes to the user as a decision, not into the diagram.
- A diagram change that needs a node or rule biz-process.md lacks is made in biz-process.md first, under its approval rule (`rules/biz-process-rules.md` section 6).
