# Doc Lint

Deterministic check of `{{STEERING}}` and `{{SPECS}}`; no agent judgment. Needs `python3` 3.9 or newer (standard library only).

## Run
- `python3 {{SKILLS}}/kiro-steering/scripts/doc_lint.py [project-root] [--also PATH]... [--strict] [--asof YYYY-MM-DD] [--max-age-days N]`
- Output `path:line: error|warning [rule] message`, then `N errors, M warnings`. Exit 0 clean (or warnings only), 1 errors (or warnings with `--strict`), 2 no `.kiro` directory.
- `--asof` is the reference date for staleness (default today); `--max-age-days` the age limit (default 180).
- `{{REFERENCE}}/biz-process-tree` is checked for human-typeable too; its tree symbols pass only inside ```` ```output ```` fences.
- `--also` adds files or directories to the human-typeable check (e.g. the project `AGENTS.md`).
- Human-Typeable exceptions: a code fence opened with ```` ```quote ```` (verbatim external syntax) or ```` ```output ```` (captured tool output) is skipped; any other fence is checked. A single line carries `lint-ignore: human-typeable`.

## Rules
| rule | level | meaning |
|---|---|---|
| human-typeable | error | `.md` or `.json` has a character that is not visible ASCII or a letter (symbols, emoji, circled numbers, middle dot, arrows, curly quotes, non-breaking space) |
| tree-root, tree-level, id-format, id-unique | error | value-chain tree shape: one Value root, 2-space levels, id `<parent id>-<segment>`, ids and aliases unique |
| required-tag, mega-kind, biz-process-ref-format | error | tags per level (Value: evidence; Mega: kind, pcf, evidence; Main: pcf, evidence; Unit: role, kpi, pcf, evidence, bizProcessRef); `kind` primary or support |
| kpi-number | error | `kpi:` holds `none` or KPI ids; no percent target in a node |
| requirement-not-in-design | error | a requirement ID `N.M` in requirements.md (criterion line or decision table row) appears nowhere in design.md of the same spec; ranges `2.1~2.5` count |
| value-chain-prose | warning | value-chain.md holds lines other than the tree, headings and comments |
| kpi-undefined, value-chain-ref, biz-process-ref, br-ref, br-prefix, bp-unique, br-unique | error | a reference with no definition: KPI id absent from the product.md KPI table; `valueChainRef` not a Unit id or alias; `bizProcessRef` or `_BizProcess:` BP id without an L1 Process heading; `BR-` id undefined or without its `BP-<x>`; duplicate definitions |
| tree-id-missing, tree-id-extra, tree-detail-step-missing, tree-detail-step-extra, tree-source-missing | error | `{{REFERENCE}}/biz-process-tree/<feature>.md` and `{{SPECS}}/<feature>/biz-process.md` disagree: an L1~L4 id or `BR-` id on one side only; an L5 DetailStep name (detail node or id-less decision node in the view) with a different count; or no biz-process.md for the view |
| edition-source-missing, edition-source-unnumbered, edition-decision-extra, edition-omission-undeclared, edition-omission-invalid | error | a file in a spec directory declares itself an edition of another file (`<!-- derived-from: design.md; omitted: ... -->`, see `kiro-spec-design/rules/review-edition.md`) and: the named file is missing or is the edition itself; the original has no decision id (one finding, per-id checks wait for numbering); the edition has a decision id `D<n>` the original lacks; an original id is neither in the edition nor in `omitted`; an `omitted` entry is not an id of the original, or its id still appears in the edition. A spec with no declaration gets no output |
| stale-file, stale-node | warning | steering front matter `updated_at` or a value-chain node tag `asof` is older than `--max-age-days` before `--asof` |
| date-format | error | `updated_at` or `asof` is not `YYYY-MM-DD` (`updated_at` may continue with a time, e.g. `2026-10-01T09:00`); a `<...>` placeholder `updated_at` is skipped |
| kpi-unused, bp-unused, br-unused, back-link | warning | a definition nothing uses; a Unit naming a BP that no spec points back to |
| node-name-noun | warning | a biz-process L1~L5 node name ending in `다` (reads as a sentence; names are noun phrases) |
| diagram-ref, diagram-xml | error | a `.bpmn` or `.dmn` file under `{{SPECS}}` cites a BP id or `BR-` id that no biz-process.md defines (L1~L4 heading id or rule); or it is not readable as UTF-8 XML |
| diagram-source-missing | error | a `.png` or `.svg` directly in a `diagrams` folder under `{{SPECS}}` has no `.bpmn` or `.dmn` of the same file name stem beside it (an image named differently from its source is reported; rename it) |
| diagram-name-noun, dmn-hit-first, dmn-unconditional-rule | warning | in such a file: an element name ending in `다` (as node-name-noun); a decision table with hit policy FIRST; a decision table rule with no input condition, which also matches empty input (fail-open) |

- Not detected: BPMN and DMN standard conformance (parse, bpmnlint, viewer import); that is `kiro-biz-process` `scripts/bpmn-check`. `.bpmn` and `.dmn` files are outside the human-typeable check, and of the diagram naming rules only a name ending in `다` is checked; the rest stay review items of `kiro-biz-process` `rules/bpmn-diagram-rules.md`.
- Not detected: a value or wording in an edition that differs from the original; user viewpoint violations in a view (status codes, API names, system as subject) and wording drift inside a node; both stay text rules of `kiro-biz-process-tree`.

## When to run
- `kiro-steering` Bootstrap after drafting value-chain.md, and Sync before reporting: fix errors in files the skill may edit, list the rest as proposals.
- `kiro-verify-completion` before DONE_EVIDENCE: errors block, warnings go into the report.
- Optional automation, project-owned: a pre-commit hook or CI step running the command with `--strict`, restricted to the same paths.
