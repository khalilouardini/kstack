# Parent journal

Use a private per-dispatch directory under
`${KSTACK_STATE:-$HOME/.kstack}/orchestrate/`. Keep its absolute path in the
parent and child handoffs. Store evidence there, without tokens. Use one
`batch.json` per dispatch. Run `python3 <skill-dir>/bin/batch <batch.json>`
to recover the current actions. Append one event by adding a JSON file argument
or `-` for stdin. Writes lock and atomically replace the journal. A nonzero
exit leaves the last accepted state in place. Re-read before any retry.

The parent supplies verified facts. Match `selected` to the launch set of
implementation issue IDs, including children with no PR yet. Keep PLAN_ONLY
results separately. Persist the original launch receipt, model, effort, context,
workspace, graph flags, pins and project/team verification alongside it.

```json
{"event":"start","parent":"session-A","repo":"owner/repo","selected":["APP-1","APP-2"],"tracks":[{"issue":"APP-1","child":"session-B","project":"project-id"},{"issue":"APP-2","child":"session-C","project":"project-id"}]}
```

Every subsequent event includes `event`, `issue` and `child`. Attach the
following fields in order. Evidence fields are nonempty links or paths to the
actual decision, run or receipt. Read the underlying evidence before acting.

| Event | Additional fields | When |
|---|---|---|
| `fix` | `after` (source issue), `project`, `evidence` | Register a new dependent repair and its own verified planning child before releasing the source. |
| `plan` | `digest`, `evidence` | SHA-256 of exact plan, base SHA, acceptance and evidence pins in a saved file, plus approval record. A repair waits for its source merge before build approval. |
| `bind` | `pr` (integer), `branch`, `head` | Bind verified issue PR and each new reconciled head. Preserve the same PR and branch. |
| `review` | `pr`, `head`, `review` | Embed the intact verified `run-review` JSON. A reused review does not increment counts. |
| `arbitrate` | `pr`, `head`, `review_id`, `evidence` | Document an early P2 disagreement or reworded repeat for immediate inspection. P0/P1 cannot enter this path. |
| `release` | `pr`, `head`, `review_id`, `base`, `evidence`, `dispositions` | Authorize final CI after arbitration and triage. In finding order give one object per finding with `result` (disproved, backlog or dependent_fix), `evidence` and, for dependent_fix, the new `issue`. No findings uses an empty list. |
| `repair` | `pr`, `head`, `review_id`, `evidence` | Revoke a release before reholding for a repair or rebase. Requires a new head. |
| `green` | `pr`, `head`, `review_id`, `base`, `evidence` | Save both released-run and ordinary gate results, or explicit verified no-CI evidence. |
| `merged` | `pr`, `head`, `review_id`, `base`, `merge`, `evidence` | Save the verified merge commit and default-branch reachability. |

Replaying an identical plan digest keeps the existing progress. On changed
plan evidence append the refreshed approval, bind again and revalidate the
review. Reusing the same verified review leaves the round count unchanged.
A pending repair always requires a different head. Archive the previous CI
evidence and finish the repair before a new release.

Use full lowercase Git SHAs, integer PR and review IDs. Keep dated decisions,
commands in flight, outstanding work and hold-state paths beside the journal.
An action is a proposed next step, never authority by itself. Reconcile live
facts on every resume. Never edit history to turn a blocked track green.
