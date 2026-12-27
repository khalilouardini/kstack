---
name: show-me
version: 0.1.0
description: Preview a frontend GitHub PR at its exact head on localhost without an app sign-in. Summarize what changed and give a direct link with a short cue for what to look at. Use when asked to "show me PR #N", "preview this frontend PR", or "/show-me N". (kstack)
---

# show-me

## When to invoke

Run `/show-me N` from the app's GitHub repository. Accept a positive PR number,
with or without `#`. If the app repository or number is unclear, ask for it.

## Find the changed surface

Read the PR from the current GitHub repository. Access to a private PR uses
the host's existing GitHub access.

```bash
gh pr view N --json url,title,body,labels,headRefOid,baseRefOid,files
gh pr diff N
```

If the PR changes while collecting evidence, refresh the metadata and diff together.

Match the `frontend` label case-insensitively. Use it as a signal and confirm
the PR changes UI behavior, presentation, or frontend code used by a page.
The diff can establish that for an unlabeled PR. Stop before starting a server
if the PR has no frontend change.

Trace the changed code through its callers to the actual route. Use review
notes, browser tests, stories, and fixtures to find route parameters, flags,
data, and the shortest interaction that exposes the change. For shared components,
pick a representative page. For a refactor that preserves visible behavior,
say so and point out the behavior to check.

## Run the PR locally

1. Fetch `refs/pull/N/head` from the PR's base repository when the head object
   is absent locally. Use an isolated worktree pinned to `headRefOid`, or a
   scratch clone if the host cannot create a worktree at that commit. Confirm
   `git rev-parse HEAD` matches GitHub before launching. If the ref moved,
   refresh the PR metadata and diff together. Keep the user's checkout intact.
2. Read the repo's development docs and launch scripts at that revision. Use
   its documented no-sign-in preview first, including a scratch database or
   copied demo data if the launcher requires one. For example, if the repo
   documents `make preview DB=...`, use it with local fixture data suited to
   the route. Install dependencies from the checkout's lockfile when needed.
3. If the app has no turnkey preview, use a public local route, its existing
   fixture/mock mode, or a localhost fixture API for the changed screen's data
   and session endpoints. Keep fixture setup local to the preview and use the
   PR's actual UI. A runnable component story is a fallback when the page
   cannot run. Label fixture-backed and story previews in the handoff.
4. Start the preview in a process that survives the reply. Use free ports and
   loopback for every service. Keep app credentials, copied session cookies,
   production services, and real customer data out of the preview. Poll
   readiness and open the full localhost URL in a fresh browser context.
   Verify that the changed screen renders without sign-in and the cue is
   reproducible. A successful HTTP response alone can be an app shell or a
   redirect. Resolve startup and fixture problems from the local logs. Keep
   the verified process running for the user.

## Hand off the preview

Lead with a clickable localhost link to the verified route, including any
needed query or fragment. Add one sentence on the frontend change and a short
cue naming the control, section, or action to look for. If the preview could
not be verified, give the frontend summary and the specific blocker without
presenting an unverified link as ready.

The workflow is prompt-level. Preview readiness is established by opening the
route and checking the changed surface.
