---
name: weekly-report
version: 0.3.1
description: Summarize weekly delivery with a GitHub and Linear activity chart, optional --user filtering, Linear project and eval gate progress, and a comparison with weekly goals from Notion. Use when asked for a "weekly delivery report", "Friday progress update", or "how did we do against this week's goals?" (kstack)
---

# Weekly delivery report

## When to invoke

Use `/weekly-report` for a short account of this week's work and how it compared
with the plan. Accept a Linear project, GitHub repository, Notion routine link,
or reporting window in plain language. The report uses read-only access to
GitHub, Linear, and Notion and defaults to chat.

`/weekly-report [project] [--user <login|name|email|me>]`

## Set the scope and baseline

- With `--user`, resolve one person to a GitHub login and a Linear user ID.
  Use the supplied identity, verified profile details or a Linear identity the
  user provides. Show the matched identities in the report. If a match is
  ambiguous or unavailable, report the verified side and name the missing
  identity. Personal contribution includes authored GitHub commits and PRs,
  Linear issues created by the person, and closed Linear issues assigned to the
  person. Use assignment at completion when available and label any use of
  current assignee. Use the same filter for contribution totals, chart and
  delivery highlights. Label project progress, eval gates and shared goals
  as project-wide. With no `--user` flag, label contribution totals team-wide.
- Use the requested scope first. Otherwise, check the consuming repo's
  `.agents/stack.yml` for its project and issue prefix, resolve its GitHub remote,
  and verify the corresponding Linear project. Confirm repository ownership
  from project links or other explicit evidence before treating all repo work
  as project work. When several projects match, report what can be verified and
  identify the unresolved scope.
- Use the user's reporting timezone or the local timezone. Default to Monday at
  00:00 through the time of the run, capped at Saturday at 00:00 for the
  selected week. Use the same start-inclusive, end-exclusive window across
  sources and show the dates, timezone and cutoff. A Friday afternoon run is a
  snapshot as of that time.
- Open the supplied or project-linked **Weekly prioritization routine** Notion
  page. Otherwise, search Notion by title and verify the project and workspace
  before using a result. Read the routine and follow its links to the dated plan,
  goals or planning notes for the selected week. Preserve original commitments
  and flag any documented additions, scope changes or deferrals. If only a
  standing routine is available, compare observable adherence to its criteria
  and mark weekly goal attainment as unavailable.

## Gather evidence and calculate

- **GitHub.** Prefer the connected tools and use authenticated `gh` when needed
  for complete results. For the default branch, count unique commit SHAs in its
  history by committer timestamp and count unique PRs targeting it by creation
  and merge timestamps. Use the same explicitly requested alternate branches
  for both when applicable. Query PRs opened during the window across all
  states and PRs merged during it regardless of when they opened. For commits,
  use the branch-scoped [GitHub commits endpoint](https://docs.github.com/en/rest/commits/commits#list-commits)
  via `gh api --method GET --paginate` if needed. Filter exact timestamps after
  fetching candidates. With `--user`, filter by the GitHub author account and
  count merged PRs by their merge timestamp, regardless of who merged them.
  On a shared repo, attribute PRs and commits by verified Linear issue links
  or keys, including from the associated PR for a commit.
  Label counts as attributed and disclose unmapped work. Deduplicate across
  pages and branches. Mark truncated results as partial, including the scope
  covered. Link the counted repo or branch and the scoped PR results.
- **Linear activity.** Count unique issues created and unique issues that
  entered a completed status in the window. Page both queries. Follow dated
  completion events or use `completedAt` when history is unavailable, and label
  that basis. Count a reopened issue once at its last verified completion in
  the window. Attribute
  each issue to its project at the event when known, or label current project
  attribution. Include new and closed counts alongside each project and show
  a separate total for the full contribution scope. Name any scope differences
  between that total and the displayed project rows.
- **Linear project progress.** Show start → cutoff and the difference in
  percentage points, calculated from unrounded values. Prefer dated snapshots
  with the same metric and scope policy, or reconstruct dates from project
  membership and status history, including moves, cancellations and reopens.
  Use `completed issues ÷ all non-canceled project issues × 100` for issue
  completion and show the counts. If only the current issue inventory is
  available, a dated creation/completion reconstruction is a **current-inventory
  estimate**. Apply the same cohort policy at both endpoints, exclude issues
  created after each endpoint, and disclose that transfers, removals and
  historical status changes may be missing. Label the actual date of a live
  snapshot shown outside the window. Use **Unavailable** for missing
  timestamps, incomplete coverage or an empty denominator that prevents a
  usable comparison. Keep native percentages and issue-count estimates distinct.
- **Product impact.** Select up to three meaningful features or bug fixes.
  Cite the PR, Linear issue, release or acceptance record. State who benefits
  and how, using the stated impact. Label expected benefits as expected, reserve
  measured claims for observed results, and flag impact that the sources leave
  unspecified. Use the strongest verified delivery state, such as merged,
  released or validated. Mention material unplanned work and any documented
  effect on planned delivery.
- **Goals.** Match each material weekly goal to its acceptance evidence and
  report it as **Met**, **Partial**, **Open**, **Missed**, **Deferred**, or
  **Unverified**. Use **Missed** for an unmet goal with a passed deadline and
  evidence of the shortfall. For partial, open or missed goals, give the
  outstanding work and any documented cause or blocker. Include a revised date
  if recorded. Use **Unverified** when the evidence cannot establish status at
  the cutoff. A merge substantiates a merge goal. A release or outcome goal
  requires its own evidence.

## Quantify eval and gate advancement

- **Find the gates and results.** Use the project's release criteria and Linear
  eval and gate tickets, including open gates from prior weeks. Read their
  descriptions, comments, linked run artifacts, child issues and blocking
  relations. Confirm which gates are required at the cutoff. Count reruns and
  child fixes as work on the gate they belong to. Count a gate as passed when
  dated execution evidence meets its documented acceptance criteria and any
  required signoff is recorded.
- **Show what advanced this week.** Report verified passed / required gates
  with a percentage when the inventory is complete. Show newly passed or
  reopened gates when dated evidence supports those events. For the most
  material evals, give the latest observed score with run date and sample
  size when known, and the target. For a result in the reporting window,
  show the change from the last comparable result before the window, or
  from the first comparable run within the window with dates. Compare
  like-for-like suites, cohorts and scoring rules. If the baseline is
  missing or incompatible, give the current result and the reason a delta
  is unavailable. Use dated runs, cases covered or checks verified to
  quantify partial progress. Identify missing runs, results or signoff.
- **Explain what is slowing the gate.** For a material open gate, show how
  long it has been open using Linear dates and count distinct linked fixes
  filed or resolved during the week. Use state history where the cutoff or
  reopens matter. Name the failure pattern and the next required proof, such
  as a rerun or held-out test. Cite explicit blockers or run findings when
  available. When an older gate stays open and new related bug tickets keep
  arriving, flag that the eval may be surfacing unresolved failures. Label
  that as an inference unless the ticket or run confirms the connection.
  Use issue links, parentage or documented references to verify relevance.

## Present the report

Aim for one screen, about 250 words. Use the project name and dated window as the
title. Lead with the main outcome and biggest shortfall.

1. **Scorecard** — Link commits and PRs opened and merged, and show Linear issues
   created and closed. Use one compact project row with weekly new and closed
   issue counts next to project-wide start → cutoff progress and the change in
   percentage points. Include goals met out of planned when there is a verified
   baseline, with the number unverified if any. Counts describe activity.
2. **Activity chart** — Use one inline figure with paired vertical bars for each
   local day. Plot authored PRs merged in blue (`#2456a6`) on the left and Linear
   issues closed in teal (`#08796e`) on the right, on one shared count axis
   starting at zero. In team-wide mode use all in-scope PRs. Keep the background
   white with light horizontal gridlines, exact counts above each bar, local day
   and date labels, and a legend below the plot. Put the project, contributor or
   team, date range and cutoff above the plot. Retain zero days and show gaps for
   missing data. Use a compact text chart when inline graphics are unavailable.
3. **Evals and gates** — One line for the verified gate pass count and up to two
   rows for the most material evals. Include this section when eval or gate
   work is in scope. Show the observed result, target, weekly advancement and
   roadblock with links. Keep percentages for observed results and verified
   gate passes visibly labeled.
4. **Delivered** — Up to three bullets with product impact and evidence links.
5. **Against the plan** — A compact goal/status/evidence table with text-labeled
   status markers. Put the biggest misses or carryovers first. Link the Notion
   routine and dated plan.

Keep reporting from sources you can verify. In one brief coverage note, name any
missing baseline, inaccessible source, or unresolved scope and identify the
exact link or project needed to fill the gap. A verified zero is a value.
