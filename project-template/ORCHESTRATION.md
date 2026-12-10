# Project orchestration

Status: fill in project-specific records before dispatch. This file belongs at
the consuming repository root; link it from the Linear project overview.
The reusable lifecycle lives in kstack's root `ORCHESTRATION.md`; read that file
through the physical installed stack root. Keep the project's dependencies and
human checkpoints here rather than duplicating the lifecycle procedure.

Use live Linear dependencies for routine execution. Adopt this typed roadmap
when an explicit approval, evidence or release condition needs stage-specific
tracking. Live blocker diagrams can be generated with `/issue-graph linear`.

## Source revision and roadmap index

- Central Linear contract and reviewed source PR: fill in.
- Machine index: `orchestration/index.json`, adapted from `project-template/orchestration-index.json`.
- Exactly one active manifest: the index's `manifest` path; schema version 1.
- Observation time and unresolved conflicts: fill in from live reads.

Resolve the installed roadmap directory physically (Claude symlink via `pwd -P`,
or Codex pointer's canonical path), then obtain `<stack-root>` using
`git -C <physical-skill-directory> rev-parse --show-toplevel`. Run:

```text
python3 <stack-root>/tools/linear/linear-roadmap/bin/graph-record validate-index <absolute-consuming-root>/orchestration/index.json
python3 <stack-root>/tools/linear/linear-roadmap/bin/graph-record render-index <absolute-consuming-root>/orchestration/index.json
```

Set the index's source_revision to the explicitly adopted reviewed stack HEAD.
It records adoption provenance; preserve it across stack upgrades. The commands
check supported schemas and clean source and emit the exact manifest SHA256.
An installed HEAD mismatch alone needs no repin. `/linear-roadmap` updates the one
manifest with all projects/subunits; `unit_of` groups do not create sessions. An
approved spec needs persisted executable tickets before mapping. Prompt-only
input can produce DRAFT. Refuse writes if consuming root equals stack root.
This example has no tracker IDs or execution permission.

Refresh locally with `/linear-roadmap <project>`; add `--publish` when ready to
open or update its graph PR. Local graph/Markdown changes do not grant execution
admission. An existing wave keeps its selected mapped tickets and approved plans.
Fresh unrelated ticket, graph or main changes do not invalidate those plans;
changed relevant prerequisites/conditions stop only affected tracks for reapproval.

For a complete new tracker roadmap, use
`/linear-roadmap-create <brief|spec|plan> [--team <team>] [--dry-run]`.
Every ticket needs a reproducible eval contract, including scope/ADR decisions
and release gates. The creator aligns necessary documentation changes with
recorded authority, checks duplicates, verifies writes and keeps a resumable
ledger. Its project document is separate from the maintainer-published shared
lifecycle. Creation grants no execution permission; dry runs make no Linear writes.

For frontend work, follow the shared lifecycle's **Frontend review evidence**
section. Map the ticket's review eval ID, localhost/screenshots mode(s), protocol,
visible pass criteria and artifact destination into the unit's existing JSON
`acceptance` text, its `source` citation and the Conditions table below. Retain
those details in every implementation kickoff. Actual artifacts are produced
from the implemented revision before review/completion, not before work starts.

## Project graph

Replace these labels and conditions with actual issue IDs and gate evidence.
Arrows name their condition; an unlabeled arrow must not be interpreted as
execution permission. Add human nodes at the actual project transitions.

```mermaid
flowchart LR
  subgraph project_example["Example proposed project"]
    node_scope{"HUMAN: Scope decision"}
    subgraph group_feature["Feature units"]
      node_contract["Frozen contract"]
      node_api["API unit"]
      node_ui["UI unit"]
    end
    node_eval["Acceptance evidence"]
    node_merge{"HUMAN: Review and merge decision"}
    node_release["Release verification"]
    node_contract_review{"HUMAN: Contract review and merge decision"}
    node_release_review{"HUMAN: Deployment and release decision"}
  end
  node_scope -.->|"human_decision: approve to plan"| node_contract
  node_contract -->|"start_after: merge to build"| node_api
  node_contract -->|"start_after: merge to build"| node_ui
  node_api -.->|"merge_after: merge to merge"| node_ui
  node_eval -.->|"evidence_required: pass to approve"| node_merge
  node_merge -.->|"human_decision: approve to merge"| node_ui
  node_ui -.->|"release_after: merge to release"| node_release
  node_api -.->|"verify_after: build to pass"| node_eval
  node_ui -.->|"verify_after: build to pass"| node_eval
  node_ui -.->|"review_after: build to approve"| node_merge
  node_merge -.->|"human_decision: approve to merge"| node_api
  node_contract -.->|"review_after: build to approve"| node_contract_review
  node_contract_review -.->|"human_decision: approve to merge"| node_contract
  node_ui -.->|"review_after: merge to approve"| node_release_review
  node_release_review -.->|"human_decision: approve to release"| node_release
```

## Scope and execution boundary

- Linear project URL and stable ID:
- Consuming repository and fetched default branch:
- Scope authority and explicit exception, if any:
- Human owner and authorized notification channel:
- Root graph revision and source observations:
- Execution/rehearsal boundary and explicit policy values:

## Conditions

| Node / unit | Start conditions | Merge / release conditions | Evidence / verifier | Human checkpoint | Source |
| -- | -- | -- | -- | -- | -- |
| Contract | Authorized scope | Accepted shared contract | Default-branch SHA | Contract decision + merge | Scope record |
| API unit | Contract merged | Tests, current-head independent review | Gate output + review SHA | If graph requires + merge | Issue body |
| UI unit | Contract merged; planned review eval/protocol | API merged, tests, localhost demo and/or screenshots, current-head independent review | Eval ID + modes + steps/visible rubric + artifact destination; implemented-revision artifacts + reviewer | If graph requires + merge | Issue body / Evals |
| Release | Required units integrated | Acceptance artefacts at deployed SHA | Artefact + production verification | Deploy + release sign-off | Project acceptance |

## Human decisions

Before a controller exists, record verifier, observation UTC time, result and
evidence per condition in the Conditions table; add columns as needed. Index human
decisions below and read their original scope decision-log/Linear comment sources.

| Node/event | Outcome | Authorized actor | Recorded UTC | Manifest sha256 / scope boundary | Original record | Verifier / observed UTC |
| -- | -- | -- | -- | -- | -- | -- |
| TODO: human node/approve | TODO: explicit APPROVE/REJECT | TODO: human actor | TODO: time | TODO: exact digest and criteria | TODO: URL or file:line | TODO: verified observation |

## Human handoff and runtime references

Session ID/handle, worktree, plan revision, actual model/effort, PR/head SHA,
validation/review verdicts and summary text will live in the future controller
ledger; verified manual decisions remain readable sources. The graph may display links to them. Missing observations remain UNKNOWN;
this template has no completed or approved nodes by default.

Record disagreements between project and issue conditions here before declaring
an affected unit ready. Reuse existing sessions; never change issue status merely
to get around a dispatcher refusal. Root graph edits change the visible plan,
not execution permissions or acceptance evidence.
