# BizProcess - sample

## L1 Process: Audit  (BP-audit; valueChainRef: VC-plant-support-service-audit)
### L2 Activity: Check{{MIDDLE_DOT}}list  (BP-audit.A1; 1.1)
#### L3 FunctionGroup/UI: 화면을 연다
###### L5 DetailStep: Count open items
        Logic (business rules):
          - BR-audit-001: IF open items exist {{ARROW}} escalate
          - BR-ghost-001: rule with no process

## L1 Process: Other  (BP-orphan; valueChainRef: VC-nowhere-at-all)

```text
unmarked fence {{ARROW}} is still checked
```
