# Design Authoring Rules

## Principles
- **Boundary first**: state what this spec owns / does not own / may depend on before any component. An ambiguous responsibility seam means the design is not ready.
- **Dependency direction**: declare the layer order once (e.g., `types -> config -> repo -> service -> ui`); imports go leftward only. Implementation and review treat violations as errors.
- **What, not how**: interfaces, contracts, state transitions, failure modes - not algorithms.
- **No speculative abstraction**: nothing that exists only for hypothetical future scope.
- **Self-contained**: design.md restates every decision it depends on; research.md is background only.

## Section Rules (order = `{{TEMPLATES}}/specs/design.md`)
- **Boundary Commitments**: This Spec Owns / Not Owned (each names its owner) / Allowed Dependencies (external libs + version, internal direction) / Revalidation Triggers - all four non-empty.
- **Architecture**: Boundary Map (Mermaid) when 3+ components interact. Technology Stack only for layers this feature touches (tool + version + role). Key Decisions as `- **D<n> [decision]**: content - reason` one-liners (id shape and numbering: `rules/review-edition.md` Decision ids); alternatives in research.md.
- **Decision citation**: cite `(D<n>)` at the end of each System Flows step, component block, Error Handling entry and File Structure Plan line that realizes the decision, and of each line of the spec's data documents that does; every `D<n>` is cited at least once. Cite only as a trailing `(D<n>)`: a line never opens with a decision id except in Key Decisions, where a line-opening id is a definition. In a diagram block where a trailing citation would break the syntax (a Mermaid ERD attribute or relation label), put `(D<n>)` at the end of the quoted label instead. BR sentences and screen cards carry none, so human-read sentences stay clean. When a decision is rewritten, re-check the citations of its lines, new lines included.
- **System Flows**: Mermaid sequence/state for non-obvious flows only; omit the section otherwise. Tag decisions with requirement IDs.
- **Requirements Traceability** (optional table): requirement ID -> realizing component, flow, or decision, for specs where one requirement spans several components; otherwise each component's Requirements line is the mapping.
- **Components and Interfaces**: one block per component - Intent, Requirements (IDs), business rules it enforces (`BR-` ids when biz-process.md exists), public signatures in the implementation language including error types. Dependencies table (Inbound/Outbound/External, P0/P1/P2) only for external integrations or cross-boundary contracts. Presentational/UI components: summary bullets only.
- **Data Models**: domain types, persistence, invariants; if the interface blocks already cover it, say so.
- **Error Handling / Testing Strategy**: feature-specific decisions only, tagged with requirement IDs; level mapping and Depth from `rules/verification-mapping.md`; baseline practices live in steering.
- **File Structure Plan**: every component has a file path and a deliverable type (`code | document | data | config | analysis`, read by `kiro-impl`); paths must not imply ownership beyond This Spec Owns.

## Screen Design Documents
- Screen design documents are the spec's screen files outside design.md, in the place and format the project steering sets; there each screen has a screen id and each screen row a row id. design.md has no screen section.
- A screen cites the L3 ids it serves, a screen row the L4 id it shows, the screen notes the `BR-` ids it enforces - ids only, nothing copied from biz-process.md. An L3 or L4 without a screen is listed in those documents with its reason.

## Mermaid
- Plain Mermaid, no styling. Node IDs alphanumeric/underscore; labels without `()[]"/`. Subgraphs sparingly.

## Deduplication
- Text next to a diagram carries only decisions/trade-offs not visible in the diagram.
- A requirement<->component mapping stated in the component block is not repeated elsewhere.
