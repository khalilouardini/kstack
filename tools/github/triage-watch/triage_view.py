"""Build the triage overview from revision-bound and live evidence."""

import re
from collections import Counter
from textwrap import shorten

from evidence import body_lines
from planning import safe_web_link

MILESTONE = re.compile(r"^MVP(?:[ -]+)\d+(?:\.\d+)*(?:$|[ -])", re.I)
SUMMARY_HEADING = re.compile(r"^#{1,6}\s+(?:summary|what(?: this (?:does|changes|records)| changes)?|overview)\s*$", re.I)
METADATA = re.compile(r"^(?:(?:part of|closes?|fixes|resolves|implements|depends[- ]on)\s+(?:[A-Z]+-\d+|#\d+|https?://)|(?:graph|linear|ticket|test plan|verification|checks)\s*:)", re.I)
PRIORITY = re.compile(r"^[\s>#*_`\[(\-]*(P[0-3])(?:\b|\])", re.I)


def project_labels(labels, config):
    rules = (config.get("pr_labels") or {}).get("rules") or []
    configured = {rule["label"] for rule in rules if rule.get("label") and rule.get("linear_project")}
    return [label for label in labels if MILESTONE.match(label) or label in configured]


def description_summary(body):
    """Use a short description excerpt when a triage-written summary is unavailable."""
    lines = list(body_lines(body))
    for index, line in enumerate(lines):
        if SUMMARY_HEADING.fullmatch(line.strip()):
            section = []
            for item in lines[index + 1:]:
                if item.lstrip().startswith("#"):
                    break
                section.append(item)
            summary = first_description(section)
            if summary:
                return summary
    return first_description(lines)


def first_description(lines):
    for line in lines:
        text = re.sub(r"\[([^]]+)\]\(https?://[^)]+\)", r"\1", line.strip())
        text = re.sub(r"https?://\S+", "", text).replace("**", "").replace("`", "").strip()
        if (len(text.split()) < 6 or text.startswith(("#", "|", "<", "- ["))
                or METADATA.match(text) or not re.search(r"[a-zA-Z]", text)):
            continue
        text = re.sub(r"^(?:[-*]|\d+\.)\s+", "", text)
        sentence = re.search(r"[.!?](?=\s+[A-Z\"“]|$)", text)
        excerpt = text[:sentence.end()] if sentence else text
        return shorten(excerpt, width=220, placeholder="…")
    return None


def first_node(connection):
    return next(iter((connection or {}).get("nodes") or ()), {}) or {}


def open_findings(threads):
    if threads is None:
        return None
    findings = []
    seen = set()
    for thread in threads:
        if thread["isResolved"] or thread["id"] in seen:
            continue
        seen.add(thread["id"])
        first = first_node(thread.get("first"))
        if (first.get("pullRequestReview") or {}).get("state") == "PENDING":
            continue
        last = first_node(thread.get("last"))
        title = next((line.strip() for line in (first.get("body") or "").splitlines() if line.strip()), "")
        priority = PRIORITY.match(title)
        url = safe_web_link(first.get("url"))
        reply = safe_web_link(last.get("url"))
        if (last.get("pullRequestReview") or {}).get("state") == "PENDING" or not last.get("publishedAt") or reply == url:
            reply = None
        findings.append(dict(
            title=shorten(title.strip("*# ").replace("**", ""), width=160, placeholder="…") or "Unresolved thread",
            priority=priority[1].upper() if priority else "Unknown",
            url=url, author=(first.get("author") or {}).get("login"), outdated=thread["isOutdated"],
            path=thread["path"], line=thread["line"], head=(first.get("commit") or {}).get("oid"),
            reply=dict(url=reply, author=(last.get("author") or {}).get("login"),
                       at=last["publishedAt"]) if reply else None,
        ))
    return sorted(findings, key=lambda row: (row["priority"], row["outdated"]))


def review_overview(pr, reviews, findings, loop, identities, can_review):
    counts = dict(Counter(row["priority"] for row in findings)) if findings is not None else None
    decision = pr.get("reviewDecision")
    head = pr["headRefOid"]
    opener = ((pr.get("author") or {}).get("login") or "").casefold()
    accounts = {str(identities.get(role, "")).casefold() for role in ("reviewer", "implementer")}
    submitted = [row for row in reviews or []
                 if row.get("submittedAt") and row["state"] in {"COMMENTED", "APPROVED", "CHANGES_REQUESTED"}
                 and ((row.get("author") or {}).get("login") or "").casefold() != opener]
    submitted.sort(key=lambda row: row["submittedAt"], reverse=True)
    by_head = [row for row in submitted if (row.get("commit") or {}).get("oid") == head]
    human_approval = False
    status, note = "verify", "Current-head review unverified"
    if reviews is not None and not by_head and loop["state"] != "clean":
        status, note = "asap", "No submitted review on this commit"
    elif decision in {"REVIEW_REQUIRED", "CHANGES_REQUESTED"}:
        status, note = "followup", ("Required approval outstanding" if decision == "REVIEW_REQUIRED"
                                    else "Changes requested")
    elif counts and any(counts.get(level) for level in ("P0", "P1", "P2")):
        status, note = "followup", "Blocking findings remain open"
    elif counts is not None and not counts.get("Unknown"):
        if decision == "APPROVED":
            latest_decisive = {}
            for row in submitted:
                author = row.get("author") or {}
                login = author.get("login")
                if login and author.get("__typename") == "User" and login.casefold() not in accounts:
                    if row["state"] in {"APPROVED", "CHANGES_REQUESTED"}:
                        latest_decisive.setdefault(login, row)
            human_approval = any(
                row["state"] == "APPROVED" and (row.get("commit") or {}).get("oid") == head and can_review(login)
                for login, row in latest_decisive.items()
            )
        if loop["state"] == "clean" or human_approval:
            status, note = "clear", ("Current-head human approval" if human_approval
                                     else "Review loop clean on this commit")
    latest = next(iter(by_head or submitted), None)
    stage = "Unknown"
    if human_approval:
        stage = "Human approved"
    elif by_head:
        stage = "Review submitted"
    elif latest:
        stage = "Awaiting re-review"
    elif reviews is not None:
        stage = "Not yet reviewed"
    if latest:
        latest = dict(url=safe_web_link(latest.get("url")), head=(latest.get("commit") or {}).get("oid"),
                      author=(latest.get("author") or {}).get("login"), current=bool(by_head),
                      at=latest["submittedAt"])
    return dict(status=status, stage=stage, note=note, counts=counts, latest=latest)
