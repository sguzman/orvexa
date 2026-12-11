#!/usr/bin/env bash
# Disposable graphical QA. No user profile or external provider.
set -euo pipefail
app=$(realpath "$1")
out=$(realpath -m "$2")
mkdir -p "$out"
tmp=$(mktemp -d)
pid=
cleanup() {
  if [[ -n "$pid" ]]; then kill "$pid" 2>/dev/null || true; wait "$pid" 2>/dev/null || true; fi
  rm -rf "$tmp"
}
trap cleanup EXIT
export XDG_CONFIG_HOME="$tmp/config" XDG_DATA_HOME="$tmp/data" XDG_CACHE_HOME="$tmp/cache" XDG_STATE_HOME="$tmp/state"
mkdir -p "$XDG_CONFIG_HOME" "$XDG_DATA_HOME" "$XDG_CACHE_HOME" "$XDG_STATE_HOME"
export GDK_BACKEND=x11
for mode in normal narrow; do
  args=()
  [[ "$mode" != narrow ]] || args+=(--narrow)
  "$app" "${args[@]}" >"$tmp/app.log" 2>&1 &
  pid=$!
  window=
  for attempt in $(seq 1 100); do
    window=$(xdotool search --onlyvisible --name '^Orvexa$' 2>/dev/null | head -n1 || true)
    [[ -z "$window" ]] || break
    kill -0 "$pid" || { cat "$tmp/app.log"; exit 1; }
    sleep 0.1
  done
  [[ -n "$window" ]] || { cat "$tmp/app.log"; exit 1; }
  sleep 0.4
  import -window "$window" "$out/$mode.png"
  read -r width height colors < <(identify -format '%w %h %k\n' "$out/$mode.png")
  [[ "$height" -ge 600 && "$colors" -gt 20 ]]
  if [[ "$mode" == normal ]]; then [[ "$width" -ge 1150 ]]; else [[ "$width" -ge 850 && "$width" -le 1000 ]]; fi
  printf '%s: %sx%s, %s colors\n' "$mode" "$width" "$height" "$colors"
  kill "$pid"
  wait "$pid" || true
  pid=
done
