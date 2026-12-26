#!/usr/bin/env bash
# hook-extract.sh — SHARED JSON helpers for kstack PreToolUse hooks.
# Sourced (never executed) by core/careful/bin/check-careful.sh and
# core/freeze/bin/check-freeze.sh via a physical path relative to each hook
# script.
#
# ONE copy on purpose. When careful and freeze each carried their own extractor,
# an escaped-quote truncation bug was fixed in one copy while the other silently
# kept the broken one. Any future parsing fix lands here and reaches both hooks
# by construction.

# Emit the host and value together. In particular, never guess the host by
# looking for a substring in a shell command or a file's replacement text.
_kstack_hook_parse() {
  if command -v python3 >/dev/null 2>&1; then
    python3 -c 'import json, sys
data = json.load(sys.stdin)
field, *aliases = sys.argv[1:]
if "toolCall" in data or data.get("hookEventName") == "PreToolUse":
    print("antigravity:", end="")
    args = data["toolCall"]["args"]
    value = next((args.get(key) for key in aliases if args.get(key)), "")
else:
    print("claude:", end="")
    value = data.get("tool_input", {}).get(field, "")
if not isinstance(value, str) or "\x00" in value:
    sys.exit(1)
sys.stdout.write(value)' "$@" 2>/dev/null
  elif command -v node >/dev/null 2>&1; then
    node -e '
const data = JSON.parse(require("fs").readFileSync(0, "utf8"));
const [field, ...aliases] = process.argv.slice(1);
let value;
if ("toolCall" in data || data.hookEventName === "PreToolUse") {
    process.stdout.write("antigravity:");
    const args = data.toolCall.args;
    value = aliases.map(key => args[key]).find(Boolean) || "";
} else {
    process.stdout.write("claude:");
    value = (data.tool_input || {})[field] ?? "";
}
if (typeof value !== "string" || value.includes("\x00")) throw Error();
process.stdout.write(value);' "$@" 2>/dev/null
  else
    return 1
  fi
}

# Call directly, outside a subshell. On success KSTACK_HOOK_VALUE holds the
# logical field. A registered Antigravity hook pins the output format even
# when empty/corrupt input or a missing parser makes auto-detection impossible.
kstack_hook_extract_field() {
  local payload="$1" parsed rc=0
  case "$2" in
    command) set -- command CommandLine ;;
    file_path) set -- file_path Path TargetFile AbsolutePath ;;
    *) return 1 ;;
  esac
  parsed=$(printf '%s' "$payload" | _kstack_hook_parse "$@") || rc=1
  case "$parsed" in
    antigravity:*) KSTACK_HOOK_FORMAT=antigravity ;;
    claude:*) [ "${KSTACK_HOOK_FORMAT:-}" != antigravity ] || return 1 ;;
    *) return 1 ;;
  esac
  KSTACK_HOOK_VALUE="${parsed#*:}"
  return "$rc"
}

# kstack_hook_json_string TEXT
#   Prints TEXT as a JSON string literal (surrounding quotes included),
#   encoding quotes, backslashes, control characters and newlines. Never build
#   hook JSON with printf/sed interpolation: a path containing a quote or a
#   newline produces malformed JSON, and Claude Code silently ignores the
#   whole decision — a deny that no-ops exactly when it matters.
kstack_hook_json_string() {
  _khjs_text="$1"
  if command -v python3 >/dev/null 2>&1; then
    printf '%s' "$_khjs_text" | python3 -c 'import sys,json; sys.stdout.write(json.dumps(sys.stdin.read()))' 2>/dev/null && return 0
  fi
  if command -v node >/dev/null 2>&1; then
    printf '%s' "$_khjs_text" | node -e 'let s="";process.stdin.on("data",d=>s+=d).on("end",()=>process.stdout.write(JSON.stringify(s)))' 2>/dev/null && return 0
  fi
  # Last-resort fallback (no parser on PATH): strip to a safe charset so the
  # envelope stays valid JSON even if the message loses characters.
  printf '"%s"' "$(printf '%s' "$_khjs_text" | tr -cd 'a-zA-Z0-9 ._/:@=+-' )"
}

# kstack_hook_decision DECISION REASON
# Antigravity expects strict protojson. Claude Code requires the nested
# permissionDecision. A message in the wrong envelope can silently fail open.
kstack_hook_decision() {
  local encoded
  encoded=$(kstack_hook_json_string "$2")
  if [ "${KSTACK_HOOK_FORMAT:-}" = antigravity ]; then
    printf '{"decision":"%s","reason":%s}\n' "$1" "$encoded"
  else
    printf '{"hookSpecificOutput":{"hookEventName":"PreToolUse","permissionDecision":"%s","permissionDecisionReason":%s}}\n' "$1" "$encoded"
  fi
}
