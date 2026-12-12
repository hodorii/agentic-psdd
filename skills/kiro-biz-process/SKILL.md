---
name: kiro-biz-process
description: Lean contract for kiro-biz-process: user-perspective L1~L6 process unfold anchored to value-chain Units.
---

# kiro-biz-process

Inputs
- requirements.md (approved)
- {{STEERING}}/value-chain.md (SSoT, read-only)
- spec.json

Outputs
- Core Indicators: BIZ_PROCESS_MD, VALUE_CHAIN_LINKS
- On request, diagram sources `.bpmn` and `.dmn` in `{{SPECS}}/{feature}/diagrams/`

Boundaries
- User viewpoint only; no verification criteria (V-model right arm lives elsewhere).
- Never edit value-chain.md or steering.

Rules
- Read rows of `{{SKILLS}}/kiro-steering/rules/standards-glossary.md` for level meanings and the process vs work item test
- Read `rules/biz-process-rules.md` from this skill's directory for viewpoint, BPMN, value-chain linkage, drill-down levels, approval gates, and value chain status handling
- Read `{{TEMPLATES}}/specs/biz-process.md` for document structure
- BPMN or DMN diagrams only on request: read `rules/bpmn-diagram-rules.md` from this skill's directory and run its checks before review
- Stop if requirements.md is unapproved, or value-chain.md is missing (point to `$kiro-steering`, which drafts it) or `status: draft` (present the draft for owner approval; never approve it); a file without `status` counts as approved
- Each matched Unit -> one L1 Process with `valueChainRef`; no match -> mark `({{label.value_chain_mapping_needed}})` and continue after user ack
- Write each L1 draft to `{{SPECS}}/{feature}/biz-process.md` before asking for review, then gate that L1 with the user by pointing at its section id (`-y`: single gate after full drill-down); on rejection edit that L1 in the file and report the change
- spec.json (`phase`, `approvals.bizProcess`, `updated_at`) is the only record of approval: `generated: true, approved: false` at the first write; `approved: true` after the last L1 is accepted
- Next: `$kiro-spec-design {feature}`
