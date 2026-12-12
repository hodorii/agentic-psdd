# Design Review

> Core question: is the design safe to hand to implementation? GO/NO-GO.

## Review Philosophy
- Quality assurance, not perfection. Critical issues <=3. Interactive. Balanced strengths and weaknesses. Clear GO/NO-GO.

## Scope & Non-Goals
- Scope: design document quality -> GO/NO-GO.
- Non-Goals: implementation-level design, technology research, final technology choice (left to design iterations).

## Core Review Criteria
1. **Fit with existing architecture**: boundaries, layers, dependency direction, coupling, module organization
2. **Consistency and standards**: naming, error handling, logging, configuration, data modeling
3. **Extensibility and maintainability**: separation of concerns, SRP, testability, appropriate complexity
4. **Types and interfaces**: type definitions, no `any`, API boundaries, input validation
5. **Biz-process consistency** (when biz-process.md exists): the section below

## Biz-Process Consistency
Check the screen design documents (`kiro-spec-design` `rules/design-principles.md`) and the BPMN or DMN diagrams against biz-process.md in both directions:
- Every L3 id a screen cites and every L4 id a screen row cites exists in biz-process.md, and the row's L4 lies under one of the screen's L3 ids.
- Every L3 and L4 has a screen or is listed with its reason, and a listed node indeed has no screen.
- Every `BR-` id a screen note or a diagram cites exists, and every rule a screen enforces is cited in its notes.
- Each DMN output text equals the outcome wording of its `BR-` rule and the reason text the screen shows; each decision input has one screen field.
- Every end state and decision outcome of a Step diagram has the screen behavior that shows it, the empty and nothing-passed cases included.
- Every value a screen requires is a business rule condition, and every rule condition has its input on a screen.
- Every diagram the design or screens cite has its `.bpmn` or `.dmn` source under the feature's `diagrams/`; an image alone is NO-GO.
- Every human task in an external organization's lane has its screen or a listed reason; every notification a screen sends is a message flow when it crosses the system boundary, and a send task with a sequence flow when it stays inside one pool.
- The fix goes to the side that is wrong: the screen, or biz-process.md and its diagrams under the `kiro-biz-process` approval rule (`rules/biz-process-rules.md` section 6).

## Review Process
1. **Analyze**: check the criteria, focus on critical issues
2. **Critical Issues (<=3)**: each with Issue, Impact, Recommendation, Traceability (requirement ID), Evidence (design section)
3. **Strengths**: 1-2
4. **Decide**: GO (no critical mismatch, requirements met, clear implementation path) or NO-GO (fundamental conflict, critical gap, excessive complexity)

## Output Format
```
### Design Review Summary - 2-3 sentences (quality, readiness)
### Critical Issues (<=3) - Issue/Impact/Recommendation/Traceability/Evidence
### Design Strengths - 1-2
### Final Assessment - GO/NO-GO + rationale (1-2 sentences) + next step
```

## Length
- Summary 2-3 sentences. Each issue 5-7 lines. Total ~400 words.

## Checklist
- Critical issues <=3, each with Impact and Recommendation
- Traceability: requirement ID per issue (L3, L4 or `BR-` id for a biz-process consistency issue)
- Evidence: design document location per issue
- Decision: GO/NO-GO with rationale and next step
