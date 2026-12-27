"""Conservative comparison of complete PR patches at a common merge base."""

import re
from itertools import combinations

HUNK = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@(?: .*)?$")


def old_ranges(file):
    """Return old-side hunk intervals, or None when the patch cannot be compared."""
    patch = file.get("patch")
    if file.get("status") != "modified" or not patch:
        return None
    ranges = []
    added = removed = old_left = new_left = 0
    for line in patch.splitlines():
        if match := HUNK.fullmatch(line):
            if old_left or new_left:
                return None
            start = int(match[1])
            old_left, new_left = int(match[2] or 1), int(match[4] or 1)
            # Zero-width insertions can collide at the same old-file boundary.
            ranges.append((start, start + max(old_left - 1, 0)))
        elif line.startswith("\\ No newline"):
            continue
        elif ranges and line.startswith((" ", "+", "-")):
            old_left -= line[0] != "+"
            new_left -= line[0] != "-"
            added += line[0] == "+"
            removed += line[0] == "-"
            if old_left < 0 or new_left < 0:
                return None
        else:
            return None
    if old_left or new_left or added != file.get("additions") or removed != file.get("deletions"):
        return None
    return ranges or None


def separate_hunks(left, right, paths):
    if not left or not right or left["base"] != right["base"]:
        return False
    for path in paths:
        a = left["ranges"].get(path)
        b = right["ranges"].get(path)
        if not a or not b or any(x[0] <= y[1] and y[0] <= x[1] for x in a for y in b):
            return False
    return True


def shared_paths(rows):
    by_path = {}
    pairs = {}
    for number, row in rows.items():
        for path in row["files"] or ():
            by_path.setdefault(path, []).append(number)
    for path, numbers in by_path.items():
        for left, right in combinations(sorted(numbers), 2):
            pairs.setdefault((left, right), set()).add(path)
    return pairs
