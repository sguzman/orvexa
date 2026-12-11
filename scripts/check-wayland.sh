#!/usr/bin/env bash
set -euo pipefail
app=$(realpath "$1")
runtime=$(mktemp -d)
chmod 700 "$runtime"
export XDG_RUNTIME_DIR="$runtime" WAYLAND_DISPLAY=orvexa-test GDK_BACKEND=wayland
export XDG_CONFIG_HOME="$runtime/config" XDG_DATA_HOME="$runtime/data" XDG_CACHE_HOME="$runtime/cache" XDG_STATE_HOME="$runtime/state"
mkdir -p "$XDG_CONFIG_HOME" "$XDG_DATA_HOME" "$XDG_CACHE_HOME" "$XDG_STATE_HOME"
unset DISPLAY
weston --backend=headless-backend.so --socket="$WAYLAND_DISPLAY" --idle-time=0 --width=1280 --height=800 --log="$runtime/weston.log" &
pid=$!
cleanup() {
  kill "$pid" 2>/dev/null || true
  wait "$pid" 2>/dev/null || true
  cat "$runtime/weston.log" || true
  rm -rf "$runtime"
}
trap cleanup EXIT
for attempt in $(seq 1 100); do
  [[ ! -S "$runtime/$WAYLAND_DISPLAY" ]] || break
  kill -0 "$pid"
  sleep 0.1
done
test -S "$runtime/$WAYLAND_DISPLAY"
timeout 30s "$app" --smoke
