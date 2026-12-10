const byId = (id) => document.getElementById(id);
const expanded = new Set();
const url = new URL(location.href);
let mode = url.searchParams.get("view") === "all" ? "all" : "plan";
const emptyFilters = () => ({ projects: [], labels: [], explicit: true });
const filterState = { plan: { ...emptyFilters(), explicit: false }, all: emptyFilters() };
if (url.searchParams.has("filters")) {
  filterState[mode] = {
    projects: url.searchParams.getAll("project"),
    labels: url.searchParams.getAll("label"),
    explicit: true,
  };
}
let lastData;
let requestNumber = 0;
let connectionError = false;
let refreshPending = false;
let requestedRefreshAt;
let renderedRows;

function element(tag, value = "", className = "") {
  const node = document.createElement(tag);
  node.textContent = value;
  node.className = className;
  return node;
}

function external(text, href, className = "") {
  const link = element(href ? "a" : "span", text, className);
  if (href && href.startsWith("https://")) {
    link.href = href;
    link.target = "_blank";
    link.rel = "noopener noreferrer";
  }
  return link;
}

function statusText(text, variant = "") {
  return element("span", text, `state ${variant}`);
}

function ciVariant(status) {
  if (status === "Passed") return "good";
  if (["Held", "Release unverified", "Checks skipped", "Skipped"].includes(status)) return "warn";
  if (status === "Failed" || status === "Cancelled") return "bad";
  return status === "Running" ? "work" : "";
}

function loopVariant(state) {
  if (state === "active") return "work";
  if (state === "clean") return "good";
  if (state === "blocked" || state === "exhausted") return "bad";
  return state === "interrupted" || state === "stale" ? "warn" : "";
}

function scopeLabel(row) {
  const projects = row.projects.map((project) => project.name).join(", ");
  if (row.membership === "suggested") return `${projects} (suggested)`;
  return projects || (row.membership === "unknown" ? "Project unknown" : "Unlinked");
}

function reviewLabel(row) {
  const { stage, round, maxRounds } = row.loop;
  return round === null ? stage : `${stage} · round ${round} of ${maxRounds}`;
}

function dependencyName(item) {
  return item.repo === lastData.repo.toLowerCase() ? `#${item.number}` : `${item.repo}#${item.number}`;
}

function appendList(container, title, items, fallback) {
  const block = element("div");
  block.append(element("h3", title));
  if (items.length) {
    const list = element("ul");
    for (const item of items) {
      const row = element("li");
      row.append(item);
      list.append(row);
    }
    block.append(list);
  } else {
    block.append(element("p", fallback));
  }
  container.append(block);
}

function findingCounts(counts) {
  if (!counts) return "Thread evidence incomplete";
  const parts = ["P0", "P1", "P2", "P3", "Unknown"].filter((level) => counts[level])
    .map((level) => `${counts[level]} ${level === "Unknown" ? "unclassified" : level}`);
  return parts.length ? `${parts.join(" · ")} open` : "No open review threads";
}

function findingList(findings) {
  if (!findings?.length) return null;
  const section = element("section", "", "findings");
  section.append(element("h3", `Unresolved review threads (${findings.length})`));
  const list = element("ul");
  for (const finding of findings) {
    const item = element("li");
    item.append(external(finding.title, finding.url));
    const facts = [finding.priority, finding.author, finding.outdated ? "Outdated" : null,
      finding.head?.slice(0, 9), finding.path && `${finding.path}${finding.line ? `:${finding.line}` : ""}`]
      .filter(Boolean);
    const meta = element("div", facts.join(" · "), "subtle");
    if (finding.reply) {
      const timestamp = new Date(finding.reply.at).toLocaleString(undefined, { dateStyle: "short", timeStyle: "short" });
      meta.append(" · ", external(`Last reply by ${finding.reply.author || "unknown"} · ${timestamp}`, finding.reply.url));
    }
    item.append(meta);
    list.append(item);
  }
  section.append(list);
  return section;
}

function populateDetails(cell, row) {
  if (cell.hasChildNodes()) return;
  const title = element("h3", row.title, "detail-title");
  const content = element("div", "", "detail");
  appendList(content, "Landing requirements", row.holds, "Current landing requirements are clear.");
  const review = [`Review loop: ${reviewLabel(row)}`, row.review.note, findingCounts(row.review.counts)];
  const latest = row.review.latest;
  if (latest) {
    const evidence = latest.current ? "Current-head submission" : "Latest submission on prior commit";
    review.push(external(evidence, latest.url));
  }
  appendList(content, "Review", review);
  appendList(content, `CI · ${row.ci}`, row.checks.map((check) =>
    external(`${check.name} · ${check.state}`, check.url)), "No check evidence on this commit.");
  appendList(content, "Project and GitHub labels", [scopeLabel(row), ...row.labels]);
  if (row.dependencies.length) appendList(content, "Prerequisites", row.dependencies.map((item) => {
    const description = `${item.state}${item.hidden ? ", outside view" : ""}`;
    return external(`${dependencyName(item)} (${description})`, item.url);
  }));
  if (row.orderReason) appendList(content, "Merge-order rationale", [row.orderReason]);
  if (row.overlaps.length) {
    const explanations = { ordered: "Sequenced", reviewed: "Reviewed together",
      separate: "Separate hunks on the same base", unresolved: "Compare changes" };
    appendList(content, "Shared files in this view", row.overlaps.map((item) =>
      `#${item.number} · ${explanations[item.relation]} · ${item.paths.join(", ")}`));
  }
  if (row.issues.length) appendList(content, "Linear issues", row.issues.map((issue) => external(issue.key, issue.url)));
  if (row.blockers.length) appendList(content, "Blocking Linear issues",
    row.blockers.map((issue) => external(issue.key, issue.url)));
  appendList(content, "Revisions", [`Head ${row.head}`, `Base ${row.baseBranch} at ${row.base}`]);
  cell.append(title, content);
  const findings = findingList(row.findings);
  if (findings) cell.append(findings);
}

function detailRow(row) {
  const tableRow = element("tr");
  tableRow.id = `detail-${row.number}`;
  tableRow.hidden = !expanded.has(row.number);
  const cell = element("td", "", "detail-cell");
  cell.colSpan = 9;
  if (!tableRow.hidden) populateDetails(cell, row);
  tableRow.append(cell);
  return tableRow;
}

function nextAction(row) {
  const action = element("div", row.state === "ready" ? "Decide whether to merge" : row.next, "next");
  if (row.loop.state === "active" && row.next === row.loop.stage) action.textContent = reviewLabel(row);
  const primary = row.dependencies.find((item) => row.next === `Wait for ${dependencyName(item)}${item.hidden ? " (outside view)" : ""}`);
  if (primary) {
    action.replaceChildren("Wait for ", external(dependencyName(primary), primary.url));
    if (primary.hidden) action.append(" (outside view)");
  } else {
    const blocker = row.blockers.find((item) => row.next === `Check blocking Linear issue ${item.key}`);
    if (blocker) action.replaceChildren("Check ", external(blocker.key, blocker.url));
  }
  return action;
}

function inRepo(number) {
  const repo = lastData.repo.toLowerCase();
  return { number, repo, url: `https://github.com/${repo}/pull/${number}` };
}

function orderLinks(cell, label, items) {
  if (!items.length) return;
  const line = element("div", label, "order-line");
  items.forEach((item, index) => {
    if (index) line.append(", ");
    const link = external(dependencyName(item), item.url);
    if (item.paths) link.title = item.paths.join(", ");
    line.append(link);
    if (item.hidden) line.append(" (outside view)");
  });
  cell.append(line);
}

function mergeOrder(row) {
  const cell = element("td", "", "merge-order");
  if (row.state === "parked") {
    cell.textContent = "—";
    return cell;
  }

  const waiting = row.dependencies.filter((item) => item.state === "open");
  const predecessors = [...waiting, ...row.after.filter((number) => !waiting.some((item) =>
    item.number === number && item.repo === lastData.repo.toLowerCase())).map(inRepo)];
  const uncertain = row.dependencies.filter((item) => !["open", "merged"].includes(item.state));
  const shared = row.overlaps.filter((item) => item.relation === "unresolved");
  const separate = row.overlaps.filter((item) => item.relation === "separate");

  if (row.dependencyCycle) cell.append(element("div", "Dependency cycle"));
  else if (row.lane && (row.lane > 1 || row.before.length)) cell.append(element("div", `Step ${row.lane}`));
  else if (row.orderKnown && !predecessors.length && !uncertain.length) {
    const anotherCandidate = lastData.rows.some((other) => other.number !== row.number && other.state !== "parked");
    cell.append(element("div", anotherCandidate ? "Parallel when clear" : "No prerequisite"));
  }

  orderLinks(cell, "After ", row.dependencyCycle ? [] : predecessors);
  orderLinks(cell, "Before ", row.dependencyCycle ? [] : row.before.map(inRepo));
  orderLinks(cell, "Verify ", uncertain);
  orderLinks(cell, "Check overlap with ", shared.map((item) => ({ ...inRepo(item.number), paths: item.paths })));
  orderLinks(cell, "Separate hunks from ", separate.map((item) => ({ ...inRepo(item.number), paths: item.paths })));
  if (!row.fileEvidence) cell.append(element("div", "Check changed files"));
  orderLinks(cell, "Files unverified for ", row.missingFiles.map(inRepo));
  if (row.orderConflict) cell.append(element("div", "Conflicting order advice"));
  return cell;
}

function reviewStageCell(row) {
  const cell = element("td");
  if (row.loop.state !== "unknown") {
    cell.append(statusText(reviewLabel(row), loopVariant(row.loop.state)));
  } else {
    cell.append(external(row.review.stage, row.review.latest?.url));
  }
  return cell;
}

function reviewCell(row) {
  const cell = element("td");
  const labels = {
    asap: ["ASAP", "warn"], verify: ["Verify ASAP", "warn"], followup: ["Yes · follow-up", "warn"], clear: ["No", "good"],
  };
  cell.append(statusText(...labels[row.review.status]));
  return cell;
}

function rationaleCell(row) {
  const cell = element("td");
  if (row.judgment) {
    const scope = element("div", "", "scope-citation");
    const verdict = row.judgment.verdict === "MERGE" && row.state === "held" ? "MERGE · held" : row.judgment.verdict;
    scope.append(element("strong", verdict), " · ",
      external(row.judgment.scope, row.judgment.scopeUrl));
    cell.append(scope, element("div", row.judgment.rationale));
  } else {
    cell.append(element("div", "Scope assessment needed", "subtle"));
  }
  const facts = element("div", "", "rationale-facts");
  facts.append(statusText(`CI ${row.ci.toLowerCase()}`, ciVariant(row.ci)));
  if (row.review.counts === null || Object.keys(row.review.counts).length) {
    facts.append(element("span", findingCounts(row.review.counts), "subtle"));
  }
  cell.append(facts);
  const blockers = row.findings?.filter((finding) => ["P0", "P1", "P2"].includes(finding.priority)) || [];
  const keyFinding = blockers.find((finding) => finding.head === row.head && !finding.outdated) || blockers[0];
  if (keyFinding) {
    const line = element("div", "", "key-finding");
    line.append(external(keyFinding.title, keyFinding.url));
    if (keyFinding.outdated) line.append(element("span", " (outdated)", "subtle"));
    cell.append(line);
  }
  return cell;
}

function mainRow(row, detail) {
  const tr = element("tr");
  const prCell = element("td", "", "pr-id");
  const pr = external(`#${row.number}`, row.url, "pr-number");
  pr.title = row.title;
  pr.setAttribute("aria-label", `PR #${row.number} ${row.title}`);
  prCell.append(pr);

  const disclosure = element("button", detail.hidden ? "Details" : "Hide details", "text-button");
  disclosure.type = "button";
  disclosure.dataset.pr = row.number;
  disclosure.setAttribute("aria-controls", detail.id);
  function reflectDisclosure() {
    disclosure.textContent = detail.hidden ? "Details" : "Hide details";
    disclosure.setAttribute("aria-expanded", String(!detail.hidden));
    disclosure.setAttribute("aria-label", `${disclosure.textContent} for PR ${row.number}`);
  }
  reflectDisclosure();
  disclosure.addEventListener("click", () => {
    detail.hidden = !detail.hidden;
    if (detail.hidden) expanded.delete(row.number);
    else {
      expanded.add(row.number);
      populateDetails(detail.firstElementChild, row);
    }
    reflectDisclosure();
  });
  const control = element("div");
  control.append(disclosure);
  prCell.append(control);

  const project = element("td", row.projectLabels.join(", ") || "—");
  const linear = scopeLabel(row);
  if (row.projects.length && !row.projectLabels.some((label) => label === linear)) {
    project.append(element("div", linear, "subtle"));
  }
  const decision = element("td", "", "decision");
  const variant = { Yes: "good", No: "warn" }[row.mergeNow];
  decision.append(statusText(row.mergeNow, variant));
  const summary = element("td", row.summary || "Unknown");
  const next = element("td");
  next.append(nextAction(row));
  tr.append(mergeOrder(row), prCell, project, decision, reviewStageCell(row), reviewCell(row),
    rationaleCell(row), summary, next);
  return tr;
}

function emptyTable(message) {
  const tr = element("tr");
  const cell = element("td", message, "empty");
  cell.colSpan = 9;
  tr.append(cell);
  byId("rows").replaceChildren(tr);
}

function updateOptions(id, choices, selected, change) {
  const menu = byId(id);
  const signature = JSON.stringify([choices, selected]);
  if (menu.dataset.signature === signature) return;
  const focused = document.activeElement?.dataset.option;
  menu.replaceChildren();
  menu.dataset.signature = signature;
  if (!choices.length) menu.append(element("div", "No options available.", "option-empty"));
  for (const [value, name] of choices) {
    const label = element("label", "", "option");
    const box = element("input");
    box.type = "checkbox";
    box.checked = selected.includes(value);
    box.dataset.option = value;
    box.addEventListener("change", () => change(value, box.checked));
    label.append(box, element("span", name));
    menu.append(label);
    if (focused === value) box.focus({ preventScroll: true });
  }
}

function setFilter(key, value, checked) {
  const filters = filterState[mode];
  const list = filters[key];
  filters[key] = checked ? [...new Set([...list, value])] : list.filter((item) => item !== value);
  filters.explicit = true;
  updateLocation();
  load();
}

function params() {
  const filters = filterState[mode];
  const values = new URLSearchParams();
  if (filters.explicit) values.set("filters", "1");
  for (const project of filters.projects) values.append("project", project);
  for (const label of filters.labels) values.append("label", label);
  return values;
}

function updateLocation() {
  const query = params();
  if (mode === "all") query.set("view", mode);
  history.replaceState(null, "", `/${query.size ? "?" + query : ""}`);
}

function render(data) {
  lastData = data;
  byId("repo").textContent = data.repo;
  const notice = byId("notice");
  const messages = [];
  if (data.error) messages.push(data.at ? `Showing last update. ${data.error}` : data.error);
  if (data.filterError) messages.push(data.filterError);
  notice.textContent = messages.join(" ");
  notice.hidden = !messages.length;
  if (data.loading || !data.at) {
    emptyTable(data.loading ? "Reading the repository…" : "Waiting for a successful refresh.");
    updateClock();
    return;
  }

  const filters = filterState[mode];
  if (!data.filterError) filters.projects = data.projectIds;
  filters.labels = data.selectedLabels;
  const selectedTitles = data.projects.filter((project) => filters.projects.includes(project.id)).map((project) => project.name);
  const selection = selectedTitles.length ? selectedTitles : data.requested;
  const selectedText = selection.length ? selection.join(", ") : "All projects";
  const labelText = filters.labels.length ? ` / ${filters.labels.join(", ")}` : "";
  const scope = byId("scope");
  if (scope.textContent !== selectedText + labelText) scope.textContent = selectedText + labelText;
  byId("project-label").textContent = `Projects${selection.length ? ` (${selection.length})` : ""}`;
  byId("label-label").textContent = `GitHub labels${filters.labels.length ? ` (${filters.labels.length})` : ""}`;
  byId("clear").hidden = !selection.length && !filters.labels.length;
  updateOptions("project-options", data.projects.map((project) => [project.id, project.name])
    .sort((a, b) => a[1].localeCompare(b[1], undefined, { numeric: true })), filters.projects,
  (value, checked) => setFilter("projects", value, checked));
  const labels = [...new Set([...data.availableLabels, ...filters.labels])].sort();
  updateOptions("label-options", labels.map((label) => [label, label]), filters.labels,
    (value, checked) => setFilter("labels", value, checked));

  const current = !data.error && Date.now() / 1000 - data.at <= data.githubInterval * 3;
  const rows = data.rows.map((row) => row.state === "ready" && !current
    ? { ...row, state: "held", mergeNow: "Unknown", next: "Refresh GitHub evidence" } : row);
  if (mode === "all") rows.sort((a, b) => b.number - a.number);
  const ready = rows.filter((row) => row.state === "ready").length;
  const openCount = rows.length === data.total ? `${data.total} open` : `${rows.length} of ${data.total} open`;
  byId("tally").textContent = data.filterError ? "" : mode === "all" ? openCount
    : !current ? "Last known" : ready ? `${ready} ready to merge` : "None ready to merge";
  const signature = JSON.stringify([mode, rows, data.filterError]);
  if (signature !== renderedRows) {
    renderedRows = signature;
    if (rows.length) {
      const focused = document.activeElement?.dataset.pr;
      const tableRows = document.createDocumentFragment();
      for (const row of rows) {
        const details = detailRow(row);
        tableRows.append(mainRow(row, details), details);
      }
      byId("rows").replaceChildren(tableRows);
      if (focused) byId("rows").querySelector(`button[data-pr="${focused}"]`)?.focus({ preventScroll: true });
    } else {
      emptyTable(data.filterError ? "Project selection is unavailable." : "No open pull requests match these filters.");
    }
  }
  const sources = [];
  if (rows.some((row) => row.before?.length)) sources.push("A merge step is conditional on the PR’s own holds clearing.");
  if (selection.length || filters.labels.length) sources.push("Shared-file comparisons cover the selected PRs.");
  byId("coverage").textContent = data.unverified
    ? `${data.unverified} PRs lack verified project membership` : "Project evidence";
  if (data.linear?.observedAt) {
    const date = new Date(data.linear.observedAt * 1000).toLocaleString(undefined, {
      dateStyle: "medium", timeStyle: "short",
    });
    sources.push(`${data.linear.source} as of ${date}.`);
  } else if (data.linearError && !data.filterError) {
    sources.push(data.linearError);
  }
  const footer = byId("footnote");
  footer.textContent = sources.join(" ");
  byId("evidence").hidden = !sources.length;
  updateClock();
}

function updateClock() {
  const status = byId("freshness");
  const overdue = lastData?.at && Date.now() / 1000 - lastData.at > lastData.githubInterval * 3;
  const stale = lastData?.error || connectionError || overdue;
  status.classList.toggle("stale", Boolean(stale));
  status.classList.toggle("live", Boolean(lastData?.at && !stale));
  let text = "Connecting";
  if (stale) text = "Refresh unavailable";
  else if (lastData?.at) {
    const seconds = Math.max(0, Math.round(Date.now() / 1000 - lastData.at));
    text = seconds < 10 ? "Updated just now" : seconds < 60 ? `Updated ${seconds}s ago` : `Updated ${Math.floor(seconds / 60)}m ago`;
  }
  if (status.textContent !== text) status.textContent = text;
}

async function load() {
  const id = ++requestNumber;
  try {
    const reply = await fetch(`/api/plan?${params()}`, { cache: "no-store" });
    if (!reply.ok) throw new Error("Status is unavailable");
    const data = await reply.json();
    if (id !== requestNumber) return;
    connectionError = false;
    render(data);
    if (refreshPending && (data.at !== requestedRefreshAt || data.error)) {
      refreshPending = false;
      byId("refresh").disabled = false;
    }
  } catch {
    if (id !== requestNumber) return;
    connectionError = true;
    renderedRows = undefined;
    if (refreshPending) {
      refreshPending = false;
      byId("refresh").disabled = false;
    }
    byId("notice").hidden = false;
    byId("notice").textContent = "The live server is unavailable.";
    if (lastData?.at) {
      byId("tally").textContent = `${lastData.rows.length} of ${lastData.total} open · last known`;
      document.querySelectorAll(".decision .good").forEach((badge) => {
        badge.classList.remove("good");
        badge.textContent = "Unknown";
        badge.closest("tr").querySelector(".next").textContent = "Refresh GitHub evidence";
      });
    }
    updateClock();
  }
}

function switchView(view) {
  mode = view;
  byId("plan").setAttribute("aria-pressed", String(mode === "plan"));
  byId("all").setAttribute("aria-pressed", String(mode === "all"));
  updateLocation();
  load();
}
byId("plan").addEventListener("click", () => switchView("plan"));
byId("all").addEventListener("click", () => switchView("all"));
byId("clear").addEventListener("click", () => {
  filterState[mode] = emptyFilters();
  updateLocation();
  load();
});
byId("refresh").addEventListener("click", async () => {
  const button = byId("refresh");
  button.disabled = true;
  requestedRefreshAt = lastData?.at;
  refreshPending = true;
  try {
    const response = await fetch("/api/refresh", { method: "POST" });
    if (!response.ok) throw new Error("Refresh failed");
    load();
  } catch {
    connectionError = true;
    refreshPending = false;
    button.disabled = false;
    updateClock();
  }
});
for (const picker of document.querySelectorAll(".filter")) {
  document.addEventListener("click", (event) => {
    if (!picker.contains(event.target)) picker.open = false;
  });
  picker.addEventListener("keydown", (event) => {
    if (event.key === "Escape") {
      picker.open = false;
      picker.querySelector("summary").focus();
    }
  });
}
byId("plan").setAttribute("aria-pressed", String(mode === "plan"));
byId("all").setAttribute("aria-pressed", String(mode === "all"));
load();
setInterval(() => { if (!document.hidden) load(); }, 5000);
setInterval(() => { if (!document.hidden) updateClock(); }, 5000);
document.addEventListener("visibilitychange", () => { if (!document.hidden) load(); });
