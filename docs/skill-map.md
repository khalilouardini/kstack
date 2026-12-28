# KStack visual guide

KStack has two independent dimensions:

1. **Workflow phase** — when a skill is useful: decide, build, review, land, or
   operate.
2. **Capability tier** — what the skill needs: local files, a scope contract,
   GitHub, or Linear.

The [`/stack` router](../router/stack/SKILL.md) matches a request to one skill.
It names the route and stops; the selected skill does the work.

> Mermaid diagrams below render directly on GitHub. For filtering by trigger
> phrase or dependency, open the [interactive skill map](skill-map.html) in a
> browser after cloning the repository.

## How the router works

```mermaid
flowchart TD
    request[Request] --> project{A project routing rule matches?}
    project -- Yes --> local[Use the project skill]
    project -- No --> stack{A KStack trigger matches?}
    stack -- Yes --> route[Name one KStack skill]
    stack -- No --> direct[Answer directly]
    route --> invoke[Invoke the selected skill]

    classDef decision fill:#f6e6cf,stroke:#b8690c,color:#16292b
    classDef outcome fill:#ddeeec,stroke:#1d6a63,color:#16292b
    class project,stack decision
    class local,route,invoke,direct outcome
```

Project skills take precedence because they know the consuming repository's
domain. This is kstack's routing policy: explicitly select the project contract
when names collide. Codex can display both versions in its skill selector.

## The workflow map

```mermaid
flowchart LR
    request([Request]) --> router["/stack"]
    router --> decide
    router --> build
    router --> review
    router --> land
    router --> operate

    subgraph decide["1 · Decide — before code exists"]
      direction TB
      spec["/spec"]
      next["/next"]
      triage["/triage"]
      intake["/linear-feature-intake"]
      creator["/linear-roadmap-create"]
      roles["product-manager · tech-lead<br/>designer · qa"]
    end

    subgraph build["2 · Build — while changing code"]
      direction TB
      dispatch["/dispatch-implementation"]
      dispatch -->|Authorized 2–3 ticket batch| orchestrate["/orchestrate"]
      overnight["/overnight"]
      investigate["/investigate"]
      testAudit["/unit-test-audit"]
      controls["/careful · /freeze · /unfreeze"]
      explain["/explain-diff-html"]
      summarize["/summarize-change"]
    end

    subgraph review["3 · Review — once a PR exists"]
      direction TB
      preview["/show-me"]
      produce["/review-claude-pr"]
      respond["/review-comments"]
      loop["/pr-loop"]
    end

    subgraph land["4 · Land — publish the change"]
      direction TB
      landSkill["/land"]
      human["Standalone merge decision"]
      landSkill --> human
    end

    subgraph operate["5 · Operate — after delivery"]
      direction TB
      updateStack["/update-stack"]
      health["/health"]
      retro["/delivery-retro"]
      weekly["/weekly-report"]
      titles["/session-titles"]
      labels["/pr-label-sweep"]
      steward["/linear-steward"]
      audit["/linear-release-audit"]
    end

    classDef route fill:#f6e6cf,stroke:#b8690c,color:#16292b
    classDef phase fill:#ddeeec,stroke:#1d6a63,color:#16292b
    classDef stopStyle fill:#f6dee5,stroke:#a04360,color:#16292b
    class router route
    class spec,next,triage,intake,creator,roles,dispatch,orchestrate,overnight,investigate,testAudit,controls,explain,summarize,preview,produce,respond,loop,landSkill,updateStack,health,retro,titles,labels,steward,audit,weekly phase
    class human stopStyle
```

For two or three `/next` tickets, the Claude Desktop parent can run
[`/orchestrate`](../tools/linear/orchestrate/SKILL.md) through verified merges
in triage order. This requires explicit authorization for that batch.
Selection and dispatch alone grant no merge authority.

## The capability tiers

A skill lives in the least capable tier that can still deliver its core value.
The tiers are not quality levels; they describe dependencies.

```mermaid
flowchart TB
    fresh["Fresh repository"] --> core["Core<br/>git + local filesystem"]
    config[".agents/stack.yml"] --> gates["gates.lint + gates.test"]
    config --> scope["scope_doc"]
    config --> identities["GitHub identities + issue_prefix"]
    config --> workspace["workspace_contract"]

    core --> coreSkills["router · investigate · unit-test-audit<br/>careful · freeze · unfreeze<br/>explain-diff-html · summarize-change · update-stack"]
    config -->|gates.lint| experiment["overnight"]
    gates --> gatedCore["land · health"]
    scope --> roleSkills["spec · triage<br/>four role contracts"]
    identities --> githubSkills["review skills · delivery-retro<br/>session-titles · pr-label-sweep"]
    workspace --> linearSkills["next · dispatch-implementation · orchestrate<br/>feature-intake · linear-roadmap-create<br/>steward · release-audit · weekly-report"]

    classDef source fill:#f6e6cf,stroke:#b8690c,color:#16292b
    classDef coreStyle fill:#ddeeec,stroke:#1d6a63,color:#16292b
    classDef rolesStyle fill:#ece0f4,stroke:#7a4b9c,color:#16292b
    classDef githubStyle fill:#dceaf5,stroke:#1f5f92,color:#16292b
    classDef linearStyle fill:#f6dee5,stroke:#a04360,color:#16292b
    class fresh,config source
    class core,gates,coreSkills,gatedCore,experiment coreStyle
    class scope,roleSkills rolesStyle
    class identities,githubSkills githubStyle
    class workspace,linearSkills linearStyle
```

| Tier | Core dependency | Skills |
|---|---|---|
| Router | Local files | [`/stack`](../router/stack/SKILL.md) |
| Core | Git + local filesystem | [`/overnight`](../core/overnight/SKILL.md), [`/investigate`](../core/investigate/SKILL.md), [`/unit-test-audit`](../core/unit-test-audit/SKILL.md), [`/careful`](../core/careful/SKILL.md), [`/freeze`](../core/freeze/SKILL.md), [`/unfreeze`](../core/unfreeze/SKILL.md), [`/explain-diff-html`](../core/explain-diff-html/SKILL.md), [`/summarize-change`](../core/summarize-change/SKILL.md), [`/land`](../core/land/SKILL.md), [`/health`](../core/health/SKILL.md), [`/update-stack`](../core/update-stack/SKILL.md) |
| Roles | `scope_doc` | [`/spec`](../roles/spec/SKILL.md), [`/triage`](../roles/triage/SKILL.md), [`product-manager`](../roles/product-manager.md), [`tech-lead`](../roles/tech-lead.md), [`designer`](../roles/designer.md), [`qa`](../roles/qa.md) |
| GitHub | `gh`, a local preview environment and a browser | [`/show-me`](../tools/github/show-me/SKILL.md) |
| GitHub | `gh`; review identities and CI policy where required | [`/review-claude-pr`](../tools/github/review-claude-pr/SKILL.md), [`/review-comments`](../tools/github/review-comments/SKILL.md), [`/pr-loop`](../tools/github/pr-loop/SKILL.md), [`/triage-watch`](../tools/github/triage-watch/SKILL.md), [`/delivery-retro`](../tools/github/delivery-retro/SKILL.md), [`/session-titles`](../tools/github/session-titles/SKILL.md), [`/pr-label-sweep`](../tools/github/pr-label-sweep/SKILL.md) |
| Linear | Tracker rules and scope | [`/next`](../tools/linear/next/SKILL.md), [`/dispatch-implementation`](../tools/linear/dispatch-implementation/SKILL.md), [`/orchestrate`](../tools/linear/orchestrate/SKILL.md), [`/linear-feature-intake`](../tools/linear/linear-feature-intake/SKILL.md), [`/linear-roadmap-create`](../tools/linear/linear-roadmap-create/SKILL.md), [`/linear-steward`](../tools/linear/linear-steward/SKILL.md), [`/linear-release-audit`](../tools/linear/linear-release-audit/SKILL.md) |
| Linear | Linear project, GitHub repository and Notion weekly plan | [`/weekly-report`](../tools/linear/weekly-report/SKILL.md) |

These tiers locate skills; they do not list every prerequisite. The
[onboarding table](../project-template/ONBOARDING.md#which-keys-unlock-which-skills)
maps configuration to capabilities. Required gates refuse when absent;
the loop announces its model and round limit. Read-only
triage retains UNKNOWN assessments for missing interpretation inputs.

## The decision cluster

```mermaid
flowchart TD
    question{What are you deciding?}
    question -->|A new idea| spec["/spec"]
    question -->|One narrow question| one{Which question?}
    question -->|What to start next| next["/next"]
    question -->|What to do with open work| triage["/triage"]
    question -->|Record an existing verdict| intake["/linear-feature-intake"]
    question -->|Create a whole roadmap in Linear| creator["/linear-roadmap-create"]

    one -->|Is it in scope?| pm[product-manager]
    one -->|What exists and how long?| tl[tech-lead]
    one -->|What renders it?| design[designer]
    one -->|What proves it works?| qa[qa]

    spec --> gate["product-manager runs first and alone"]
    gate --> verdict{Active-milestone IN?}
    verdict -- No --> rejected["Stop after one role"]
    verdict -- Yes --> fanout["tech-lead + designer, then qa"]

    classDef decision fill:#f6e6cf,stroke:#b8690c,color:#16292b
    classDef action fill:#ece0f4,stroke:#7a4b9c,color:#16292b
    classDef stopStyle fill:#f6dee5,stroke:#a04360,color:#16292b
    class question,one,verdict decision
    class spec,next,triage,intake,creator,pm,tl,design,qa,gate,fanout action
    class rejected stopStyle
```

For a whole new tracker roadmap, use
`/linear-roadmap-create <brief|spec|plan> [--team <team>] [--dry-run]`.
It creates or reuses projects, milestones, tickets, dependencies and a project
roadmap document. Every ticket, including documentation, decisions and release
gates, needs a reproducible eval contract with meaningful pass criteria and
retained evidence. Frontend tickets require a localhost demo and/or screenshots
for the reviewer, planned during roadmap creation and preserved through
implementation, PR handoff and completion checks under the
[shared frontend evidence contract](frontend-review-evidence.md).
The bundled checker rejects missing frontend review contracts and incomplete eval
fields; semantic
quality and scope authority remain explicit reviews. The creator reconciles
necessary MVP scope and ADR changes, checks duplicates and verifies saved records.
`--dry-run` prepares the complete proposal without Linear writes. Creating the
roadmap grants no implementation or release authorization.

`/next` and `/triage` are complements: `/next` looks forward at what to start;
`/triage` looks backward at work already left open.

The single-role path answers one question. Establish the scope verdict before
asking `tech-lead` to estimate; `product-manager` can answer the scope question
alone. A new idea requiring the full pipeline starts with `/spec`.

`/next` recommends one issue by default, or a bounded independent batch with
`--parallel` and repeated `--project` filters. `/triage` defaults to PRs and
supports a project union intersected with labels; it includes intent,
current-head CI/review evidence, unresolved threads, and merge lanes.
Both preserve scope boundaries and create no execution permission.

Selection checks the scope document, native Linear blockers and overlapping
files. Triage reports default to `${KSTACK_STATE:-$HOME/.kstack}/projects/<project>/triage/`.
Set `triage_output_dir` to change the destination.

## The review cluster

```mermaid
flowchart LR
    feedback{What stage is the PR in?}
    feedback -->|Preview the frontend| preview["/show-me<br/>open the changed screen locally"]
    preview --> human
    feedback -->|Needs a review| reviewer["/review-claude-pr<br/>find and publish defects"]
    feedback -->|Has unanswered feedback| responder["/review-comments<br/>fix and reply"]
    feedback -->|Drive both halves unattended| loop["/pr-loop"]
    loop --> reviewer
    loop --> responder
    reviewer --> human["Human review decision"]
    responder --> human

    classDef decision fill:#f6e6cf,stroke:#b8690c,color:#16292b
    classDef github fill:#dceaf5,stroke:#1f5f92,color:#16292b
    classDef humanStyle fill:#f6dee5,stroke:#a04360,color:#16292b
    class feedback decision
    class preview,reviewer,responder,loop github
    class human humanStyle
```

The implementation session keeps fixes; the opposite engine reviews under a
separate verified account. `/pr-loop` resolves the route from authorship
evidence and checks for repeat findings. Defaults are two rounds per
invocation (`--max-rounds N`) and three reviewed heads per PR (`review_loop`).
From Round 2 standalone P2/P3-only reports stop for arbitration.
The default is Claude implementation and Codex review. The reverse route uses Claude to review Codex changes.

In an authorized batch, the parent arbitrates outstanding P2/P3 findings
immediately after round two. It records valid non-blocking P2s as Linear
follow-ups. Any findings at the journal cap require a human decision,
including P0/P1.

`CLEAN` requires applicable frontend demo/screenshot evidence and configured CI
checks at the reviewed head as well as the
review result. `ci.checks: none` is an explicit, reported exception for a
repository without CI. A later push invalidates the earlier head's evidence.
The optional `/pr-loop --merge` path requires human authorization and its merge
gates; `/land` always stops at the PR.

## Briefings and recurring work

Use `/summarize-change` for an intent paragraph followed by a few main-change
and eval bullets. PR metadata, revisions, and detailed check evidence belong
in a final appendix. `--tight` shortens the same structure; the default adds
context with the same evidence standard. `/explain-diff-html` creates a durable
teaching page. `/delivery-retro` compares periods of work.

Session-title and PR-label sweeps default to dry-run. Use `--apply` to
write the proposed changes.

`/linear-release-audit` is read-only by default. Its explicit `--apply` mode
can correct tracker statuses and publish a status update after its safeguards.

## The constraints that shape KStack

- `/land` stops at the pull request; the parent handles authorized batch merges.
- The scope gate defaults to **OUT** when there is no cited evidence.
- A merged pull request is not evidence that a release gate passed.
- Commits, changed lines, and pull-request counts are never outcome scores.
- Acceptance criteria must name a runnable check or be explicitly classified
  as human judgment.
- Enforcement is labeled honestly as hook-enforced, tool-list-enforced, or
  prompt-level.

For exact routing phrases and tie-break rules, read the canonical
[`/stack` contract](../router/stack/SKILL.md).

Read [host support](../hosts/HOSTS.md) before interpreting enforcement labels:
the investigation rule is prompt-level; optional freeze hooks are separate.
Kstack's Codex pointers do not register its guards, even though current Codex
supports separately configured hooks. Antigravity guards are prompt-level
unless active in `hooks.json` (global `--with-hooks` or workspace). Execution
failures on those hooks fail open.
