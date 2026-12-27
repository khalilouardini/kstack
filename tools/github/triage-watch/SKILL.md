---
name: triage-watch
version: 0.1.0
description: Open a live local PR table and recommended landing plan with Linear project and GitHub label filters, review-loop stages and rounds, and deferred CI. Use when asked to watch triage, monitor PRs across projects, or run /triage-watch. (kstack)
---

# triage-watch

## When to invoke

Launch a read-only browser view for the consuming checkout. Projects are a
union, GitHub labels are an intersection. Comma-separated and repeated
`--project` flags can be combined. Resolve exact names and IDs first, then
allow a unique name prefix ending at a word boundary. Report the full canonical
name in the view.

```bash
/path/to/kstack/tools/github/triage-watch/bin/triage-watch \
  --repo /path/to/consuming-checkout --project "Release Alpha, Release Beta" --label release
```

Resolve the physical kstack root from this skill's location. Run its launcher
with the user's repository and actual filters. It needs `gh` authentication
and `uv`. Keep the server running and return its printed localhost URL. Use
`--no-open` to return the URL without opening a browser, or `--once` to inspect
the first snapshot. The table can switch between the merge plan and all open
PRs and change either filter without restarting.

If the process has `LINEAR_API_KEY`, it refreshes project data itself. Without
it, use the authorized Linear connector as described in
[Local inputs](references/local-inputs.md) and pass its output with
`--linear-snapshot`. GitHub status and review-loop progress remain live when
the project source is a dated connector snapshot. When no project is required,
GitHub can be watched without Linear access.

The plan recalculates for the current filters on every refresh. It keeps
out-of-view prerequisites, shows parallel candidates, and names PRs whose
shared changes need comparison. Separate hunks on a verified common base are
visible while their behavioral overlap is still subject to review.

When asked to find the order for an unresolved overlap, inspect just the named
PRs and shared hunks using the triage procedure. Publish any established
precedence or parallel assessment against both PR revisions in
[Local inputs](references/local-inputs.md). The server picks it up on its
next poll. Scope judgments and CI still gate merge eligibility independently.
