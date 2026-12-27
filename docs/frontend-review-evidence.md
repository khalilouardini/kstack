# Frontend review evidence

For every ticket that changes UI, including mixed frontend/backend work, show
the reviewer a localhost demo, screenshots, or both. A parent ticket that only
groups work can link to each child's evidence.

- **Plan the check.** In the ticket's Evals section, record the frontend
  classification, eval ID, chosen modes (`localhost`, `screenshots`, or both),
  setup and navigation steps, representative states and viewports, visible
  pass criteria, evidence destination and responsible roles. For a full
  roadmap, include the check in the coverage matrix and use the creator's
  [eval contract](../tools/linear/linear-roadmap-create/references/evals.md#frontend-review-evidence).
  Carry these details into dispatch and implementation plans.
- **Show the result.** Before review, link the demo instructions and observations
  or screenshots from the ticket, PR and change briefing. Identify the revision,
  environment, route, test data, viewport, timestamp, result and reviewer.
  Include reproducible startup and navigation instructions for localhost.
  Use a demo for interactions that still images cannot verify. Refresh affected
  evidence after fixes or rebases, including on resumed work.
- **Verify before closing.** Compare the evidence against the acceptance criteria
  and changed UI at the reviewed revision. Missing, inaccessible or stale
  evidence prevents reporting the frontend outcome complete or the review
  loop `CLEAN`. Tests, CI and a merge cannot establish that visual result.
  If host restrictions prevent a browser check, submit the code review with
  that limitation and leave visual verification open.

This handoff and verification are **prompt-level**. The creator's checker
validates the classification, modes and linked eval structurally.
