# Local inputs for Triage Watch

## Linear connector snapshot

Use this path when the background process cannot call Linear. Read the
consuming repository's workspace contract and verify the team, canonical
project IDs and exact issue/PR relationships using the
[triage project procedure](../../../../roles/triage/references/project-filter.md).
At minimum fetch the requested projects and verify visible PR mappings.
Unknown mappings remain visible in All open PRs. Record a snapshot even when
some mappings are unknown and disclose the gap in the dashboard.

Write a JSON object with:

- `repo` as canonical GitHub `owner/repo`, `teamKey` as the team key and `team`
  as its UUID.
- `source` as `Linear connector snapshot` and `observedAt` as Unix seconds.
- `projects` as records with `id` (canonical UUID), `name`, and optional
  `identifier` (human-readable ID) and `slugId`.
- `issues` as an object keyed by identifier. Each issue has `identifier`,
  `url`, `team: {"id": "team-uuid"}`, and either `project: {"id":
  "project-uuid", "name": "Project name"}` or `project: null`.
- `attachments` as an object keyed by canonical GitHub PR URL. Values are
  arrays of the same issue records, verified by the exact GitHub URL in
  Linear. An empty array requires a complete negative lookup.
- Optional `blockers` keyed by issue identifier with arrays of active
  blocking issues carrying `identifier` and `url`.

A written snapshot is only as current as its timestamp. Pass its path as
`--linear-snapshot` or write it atomically at the default path,
`${KSTACK_STATE:-$HOME/.kstack}/triage-watch/<owner>/<repo>/linear.json`
using lowercase owner/repo. The server rereads it on each poll. Keep these
repo-specific files out of the checkout and omit credentials and issue bodies.

## Scope assessment from triage

The live plan recalculates explicit prerequisites and file intersections
for the selected Linear projects and GitHub labels. Independent work stays
parallel, known prerequisites stay visible outside a filter, and unassessed
overlaps name the specific PRs to compare. Complete patches with separate
hunks on a common merge base add a textual hint. A hunk comparison cannot
establish behavioral independence.
Scope and semantic judgments come from the consuming repo's scope contract
and the existing [triage skill](../../../../roles/triage/SKILL.md).
Use `/triage … --watch-assessment <path>` to export the observations while
performing the normal triage. The default file discovered by Triage Watch is
`${KSTACK_STATE:-$HOME/.kstack}/triage-watch/<owner>/<repo>/assessment.json`;
an explicit `--assessment` can select another file. Start the dashboard while
the assessment is being prepared. It picks up the completed file on a poll.

Export the following JSON structure. Use the GitHub scope **blob** SHA at the
assessed default-branch revision, the canonical GitHub repository, and full
head and base SHAs from each scored PR's stable snapshot.

```json
{
  "repo": "owner/repo",
  "scopeOid": "<scope blob SHA>",
  "prs": {
    "42": {
      "head": "<full PR head SHA>",
      "base": "<full PR base SHA>",
      "verdict": "MERGE",
      "scope": "Active milestone / item name",
      "scopeUrl": "https://github.com/owner/repo/blob/revision/docs/scope.md#L42",
      "rationale": "Implements the active milestone's approved export.",
      "summary": "Exports the approved report fields as CSV.",
      "hold": "Obtain the owner's sign-off on exported fields",
      "after": [39],
      "reviewedWith": [43],
      "orderReason": "Land the shared export schema before the report uses it."
    }
  }
}
```

`verdict` is one of `MERGE`, `REBASE+MERGE`, `PARK`, or `CLOSE`. Copy the
overview's one-sentence `summary` when available. A row can supply just its
head, base and summary while its scope assessment is pending. The watch
uses a short PR-description excerpt when no current summary is available. Use the
optional `hold` only for semantic or human decisions the dashboard cannot
observe clearing. Leave transient CI, review, and explicit PR dependencies
to live evidence. Optional `next` can describe a fix for a `REBASE+MERGE`
judgment. List PR numbers in `after` for recommended sequencing supported
by shared-file diff evidence. Use `reviewedWith` when the shared hunks were
inspected and the pair can land independently. `orderReason` explains the
shared-code evidence. Either order field can be recorded with just the
head and base of the participant PRs while scope assessment is pending.
The viewer applies these relations within the active selection and only
while both PR revisions and the scope blob match. Write
to a temporary sibling and replace the old snapshot atomically.
