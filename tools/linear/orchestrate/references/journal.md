# Parent journal

Use a private per-dispatch directory under
`${KSTACK_STATE:-$HOME/.kstack}/orchestrate/`. Keep its absolute path in the
parent and child handoffs. Store evidence there, without tokens. Use one
`batch.json` per dispatch. Run `python3 <skill-dir>/bin/batch <batch.json>`
to recover the current actions. Append one event by adding a JSON file argument
or `-` for stdin. Writes lock and atomically replace the journal. A nonzero
exit leaves the last accepted state in place. Re-read before any retry.

The parent supplies verified facts. Match `selected` to the explicitly
authorized 2–3 implementation issue IDs, including children with no PR yet.
Keep planning work and follow-ups outside the roster. Save authorization,
launch receipts, model, effort, context, workspace and verified team/project
alongside the journal.

```json
{"event":"start","parent":"session-A","repo":"owner/repo","max_rounds":3,"selected":["APP-1","APP-2"],"tracks":[{"issue":"APP-1","child":"session-B","project":"project-id"},{"issue":"APP-2","child":"session-C","project":"project-id"}]}
```

Optional `max_rounds` is an integer ≥ 1, default 3, copied to each track.
The journal counts distinct reviewed heads across resumes, including a
paired review as one head. With any findings at or beyond the cap, even
P0/P1, it returns `ESCALATE_HUMAN`. Send the
[10-line Escalation Card](review.md#escalation-card) and hold the track.

Every subsequent event includes `event`, `issue` and `child`. Attach the
following fields in order. Evidence fields are nonempty links or paths to the
actual decision, run or receipt. Read the underlying evidence before acting.

| Event | Additional fields | When |
|---|---|---|
| `plan` | `digest`, `evidence` | SHA-256 of a saved file with exact plan, base SHA, acceptance and prerequisites, plus approval record. |
| `bind` | `pr` (integer), `branch`, `head` | Bind verified issue PR and each new reconciled head. Preserve the same PR and branch. |
| `review` | `pr`, `head`, `review` | Embed the intact verified `run-review` JSON. Below the cap, P2/P3-only reviews go to `ARBITRATE` from Round 2. |
| `arbitrate` | `pr`, `head`, `review_id`, `evidence` | Document an early P2 disagreement or reworded repeat for immediate inspection. P0/P1 cannot enter this path. |
| `escalate` | `pr`, `head`, `review_id`, `evidence` | From `FIX_AND_REREVIEW` below the cap, cite the impact check for a contested P1 with no P0. Enter `ESCALATE_HUMAN` without spending a round. |
| `human_override` | `pr`, `head`, `review_id`, `decision`, `evidence` | Only from `ARBITRATE` or `ESCALATE_HUMAN`. Link the dated human instruction for `fix`, `arbitrate` or `park`. |
| `release` | `pr`, `head`, `review_id`, `base`, `evidence`, `dispositions` | Authorize final CI after arbitration and triage. In finding order give one object per finding with `result` (`disproved`, `backlog` or P3-only `noted`) and `evidence` (verified Linear issue link for backlog). No findings uses an empty list. |
| `repair` | `pr`, `head`, `review_id`, `evidence` | Revoke a release before reholding for a repair or rebase. Requires a new head. |
| `green` | `pr`, `head`, `review_id`, `base`, `evidence` | Save both released-run and ordinary gate results, or explicit verified no-CI evidence. |
| `merged` | `pr`, `head`, `review_id`, `base`, `merge`, `evidence` | Save the verified merge commit and default-branch reachability. |

The helper rejects a new head or changed plan in either hold. Only `fix`
returns the track to `FIX_AND_REREVIEW`, increments its own `max_rounds` by
one and permits one new head. Any findings on that head re-escalate, even
after early arbitration. `arbitrate` sets `ARBITRATE` and still requires a
disposition for every finding before release, including any contested P1.
`park` sets terminal `PARKED`. A parked track keeps the batch incomplete.

**Prompt-level** — the parent verifies dates, authorship and dispositions.
The helper checks nonempty evidence and local transitions only. Children
may never auto-fix, push fixes without the parent's `FIX`, or revoke a
release. Only the parent records `repair` and issues `FIX` after release.

Replaying an identical plan digest keeps the existing progress. On changed
plan evidence append the refreshed approval, bind again and revalidate the
review. Reusing the same verified review leaves the round count unchanged.
A pending repair always requires a different head. Archive the previous CI
evidence and finish the repair before a new release.

Use full lowercase Git SHAs, integer PR and review IDs. Keep dated decisions,
commands in flight, outstanding work and hold-state paths beside the journal.
An action is a proposed next step, never authority by itself. Reconcile live
facts on every resume. Never edit history to turn a blocked track green.
Older journals that bound another head from a hold without human approval
will fail replay. Preserve the journal and reconcile with the human.
