#!/usr/bin/env bash
# Tests stow_files/bin/tmux-workspaces against an isolated tmux server.
# Never touches a real tmux server: TMUX_TMPDIR points at a temp directory.
set -euo pipefail

ROOT=$(cd "$(dirname "$0")/.." && pwd)
BIN="$ROOT/stow_files/bin/tmux-workspaces"
TMP=$(mktemp -d)
export TMUX_TMPDIR="$TMP/tmux"
export TMUX_WORKSPACES_STATE="$TMP/state"
export STUB_LOG="$TMP/agent-calls.log"
unset TMUX
mkdir -p "$TMUX_TMPDIR" "$TMUX_WORKSPACES_STATE/agents"

cleanup() { tmux -f /dev/null kill-server 2>/dev/null || true; rm -rf "$TMP"; }
trap cleanup EXIT

fail=0
t() { # desc expected actual
  if [[ $2 == "$3" ]]; then
    printf 'ok   %s\n' "$1"
  else
    printf 'FAIL %s\n  expected: %q\n  actual:   %q\n' "$1" "$2" "$3"
    fail=$((fail + 1))
  fi
}

# Stub agents: `claude --resume <id>` and `pi --session <id>` log their argv.
STUBS="$TMP/bin"
mkdir -p "$STUBS"
for agent in claude pi; do
  # shellcheck disable=SC2016 # the stub expands $STUB_LOG at run time
  printf '#!/usr/bin/env bash\nprintf "%%s %%s\\n" "${0##*/}" "$*" >> "$STUB_LOG"\n' >"$STUBS/$agent"
  chmod +x "$STUBS/$agent"
done
export PATH="$STUBS:$PATH"
# The pane shell rebuilds PATH, so point the resume table at the stubs directly.
export TMUX_WORKSPACES_RESUME_CLAUDE="$STUBS/claude --resume"
export TMUX_WORKSPACES_RESUME_PI="$STUBS/pi --session"

mkdir -p "$TMP/p1" "$TMP/p2" "$TMP/p3"
q() { tmux -f /dev/null "$@"; }

# ── build a workspace ───────────────────────────────────────────────────────
q new-session -d -s alpha -x 250 -y 80 -c "$TMP/p1"
q split-window -t alpha:0 -c "$TMP/p2"
q new-window -t alpha:1 -n "logs" -c "$TMP/p3"
q rename-window -t alpha:0 "work"
q select-window -t alpha:1
q select-pane -t alpha:0.1

# Run the real hook inside the pane, the way an agent SessionStart hook does.
hook_in_pane() { # pane sid
  printf '{"session_id":"%s"}' "$2" >"$TMP/hook.json"
  q send-keys -t "$1" "\"$BIN\" hook claude < \"$TMP/hook.json\"" Enter
  sleep 1
}
hook_in_pane alpha:0.1 SID-1
PANE=$(q display -p -t alpha:0.1 '#{pane_id}')
REC="$TMUX_WORKSPACES_STATE/agents/${PANE//%/%25}"

"$BIN" save
FILE="$TMUX_WORKSPACES_STATE/workspaces/alpha"
t "save writes the session file" yes "$([[ -f $FILE ]] && echo yes || echo no)"
t "header carries the session id" "# $(q display -p -t alpha:0 '#{session_id}')" "$(head -1 "$FILE" | cut -d' ' -f1-2)"
t "one row per pane" 3 "$(tail -n +2 "$FILE" | wc -l | tr -d ' ')"
t "agent and session id recorded" "claude SID-1" \
  "$(tail -n +2 "$FILE" | awk -F'\t' '$9 != "-" {print $9, $10}')"

# ── stale records are dropped ───────────────────────────────────────────────
printf 'claude\tSID-OLD\t999999\t123\tpts/999\n' >"$REC"
"$BIN" save
t "dead pid is not saved" "" "$(tail -n +2 "$FILE" | awk -F'\t' '$9 != "-" {print $9; exit}')"
# restore the good record for the resume test
hook_in_pane alpha:0.1 SID-1
"$BIN" save

LAYOUT0=$(awk -F'\t' -v w=0 '$1==w {print $5; exit}' "$FILE")
LAYOUT1=$(awk -F'\t' -v w=1 '$1==w {print $5; exit}' "$FILE")
t "two saved windows" "0 1" "$(tail -n +2 "$FILE" | awk -F'\t' '!s[$1]++ {printf "%s ", $1}' | sed 's/ $//')"

# ── stop everything, restore ────────────────────────────────────────────────
q kill-server
t "session gone after kill-server" "" "$(q list-sessions 2>/dev/null || true)"
t "workspace still listed" "alpha" "$("$BIN" list)"

"$BIN" restore alpha
t "session restored" "1" "$(q list-sessions -F '#{session_name}' | wc -l | tr -d ' ')"
t "windows restored" "2" "$(q list-windows -t alpha -F '#{window_index}' | wc -l | tr -d ' ')"
t "panes restored" "3" "$(q list-panes -s -t alpha -F '#{pane_id}' | wc -l | tr -d ' ')"
t "window names restored" "logs work" "$(q list-windows -t alpha -F '#{window_name}' | sort | tr '\n' ' ' | sed 's/ $//')"
t "layout of window 0 restored" "$LAYOUT0" "$(q display -p -t alpha:0 '#{window_layout}')"
t "layout of window 1 restored" "$LAYOUT1" "$(q display -p -t alpha:1 '#{window_layout}')"
t "cwds of window 0 restored, in order" "$TMP/p1 $TMP/p2" \
  "$(q list-panes -t alpha:0 -F '#{pane_current_path}' | tr '\n' ' ' | sed 's/ $//')"
t "cwd of window 1 restored" "$TMP/p3" \
  "$(q list-panes -t alpha:1 -F '#{pane_current_path}' | tr '\n' ' ' | sed 's/ $//')"
t "active window restored" "1" "$(q display -p -t alpha '#{window_index}')"
sleep 1.5
t "agent resumed with its session id" "claude --resume SID-1" "$(cat "$STUB_LOG" 2>/dev/null || echo none)"

"$BIN" restore alpha
t "restore is idempotent" "1" "$(q list-sessions -F '#{session_name}' | wc -l | tr -d ' ')"

# ── rename drops the old file ───────────────────────────────────────────────
q rename-session -t alpha beta
"$BIN" save
t "renamed session saved under new name" "beta" "$("$BIN" list)"
t "old file removed on rename" "no" "$([[ -f $TMUX_WORKSPACES_STATE/workspaces/alpha ]] && echo yes || echo no)"

q new-session -d -s gamma -x 250 -y 80 -c "$TMP/p1"
sleep 0.5
"$BIN" save
t "list prints one saved name per line" $'beta\ngamma' "$("$BIN" list)"
t "saved workspace is not running" "1" "$(q list-sessions -F '#{session_name}' | grep -c gamma || true)"
q kill-session -t =gamma

# ── delete is the only way out ──────────────────────────────────────────────
"$BIN" delete beta
"$BIN" delete gamma
t "delete removes the running session" "" "$(q has-session -t =beta 2>/dev/null || true)"
t "delete archives the file" "2" "$(find "$TMUX_WORKSPACES_STATE/deleted" -type f | wc -l | tr -d ' ')"
t "delete empties the saved list" "" "$("$BIN" list)"
q kill-server 2>/dev/null || true
"$BIN" restore
t "deleted workspace stays gone" "" "$(q list-sessions 2>/dev/null || true)"

# ── sessionizer directory completion ───────────────────────────────────────
SZ="$ROOT/stow_files/bin/tmux-sessionizer"
C="$TMP/c"
mkdir -p "$C/alpha" "$C/Alpine" "$C/beta" "$C/.hid"
touch "$C/afile"
comp() { "$SZ" --complete "$1" | sort | tr '\n' ' ' | sed 's/ $//'; }
t "dir lists itself first, then subdirs" "$C/" "$("$SZ" --complete "$C/" | head -1)"
t "dir lists visible subdirs only" "$C/ $C/Alpine/ $C/alpha/ $C/beta/" "$(LC_ALL=C comp "$C/")"
t "prefix filters, case ignored" "$C/Alpine/ $C/alpha/" "$(LC_ALL=C comp "$C/al")"
t "dot prefix lists hidden dirs" "$C/.hid/" "$(comp "$C/.")"
t "no match prints nothing" "" "$(comp "$C/zz")"
t "tilde kept in rows" "~/c/beta/" "$(HOME=$TMP comp "~/c/b")"

# ── agent state ────────────────────────────────────────────────────────────
# `sleep` panes stand in for agents: a pane at a shell prompt has no agent.
q new-session -d -s s-none -x 120 -y 30 "sleep 300"
q new-session -d -s s-idle -x 120 -y 30 "sleep 300"
q new-session -d -s s-work -x 120 -y 30 "sleep 300"
q new-session -d -s s-mixed -x 120 -y 30 "sleep 300"
q new-window -d -t s-mixed: "sleep 300"
q new-session -d -s s-shell -x 120 -y 30
sleep 0.5
pane_of() { q list-panes -t "$1" -F '#{pane_id}' | head -1; }
state() { TMUX_PANE=$1 "$BIN" state "$2"; }
opt() { q display -p -t "$1" '#{@agent_state}'; }

P=$(pane_of s-idle:0)
state "$P" working
t "state sets the pane option" working "$(opt "$P")"
state "$P" idle
t "state replaces the pane option" idle "$(opt "$P")"
state "$P" clear
t "clear unsets the pane option" "" "$(opt "$P")"
t "unknown state fails" fail "$(state "$P" bogus 2>/dev/null && echo ok || echo fail)"
t "no TMUX_PANE is a no-op" ok "$(TMUX_PANE='' "$BIN" state working && echo ok || echo fail)"

state "$(pane_of s-idle:0)" idle
state "$(pane_of s-work:0)" working
state "$(pane_of s-mixed:0)" idle
state "$(pane_of s-mixed:1)" blocked
state "$(pane_of s-shell:0)" blocked

RAW=$("$SZ" --list | sed $'s/\033\\[[0-9;]*m//g')
LIST=$(printf '%s\n' "$RAW" | cut -f2)
# Display row without padding; window rows drop the (auto-renamed) window name.
row() { printf '%s\n' "$LIST" | grep -m1 -E "$1" | sed -e 's/^ *//' -e 's/ *$//'; }
win_row() { row "$1" | sed 's/ [^ ]*$//'; }
t "sessions sort blocked, working, idle, then the rest" "s-mixed s-work s-idle" \
  "$(printf '%s\n' "$RAW" | cut -f1 | sed -n 's/^session://p' | head -3 | tr '\n' ' ' | sed 's/ $//')"
t "session shows its most urgent pane" "● blocked s-mixed" "$(row ' s-mixed$')"
t "window shows its own state" "○ idle      s-mixed:0" "$(win_row 's-mixed:0 ')"
t "blocked window shows blocked" "● blocked   s-mixed:1" "$(win_row 's-mixed:1 ')"
t "shell pane ignores a stale state" "s-shell" "$(row ' s-shell$')"
t "session without agent has no label" "s-none" "$(row ' s-none$')"
q kill-server

printf '\n'
if ((fail)); then
  printf '%d check(s) failed\n' "$fail"
  exit 1
fi
printf 'all checks passed\n'
