#!/usr/bin/env bash
set -e
DIR="$(cd "$(dirname "$0")" && pwd)"

PY=""
for candidate in \
  "/Library/Frameworks/Python.framework/Versions/Current/bin/python3" \
  "/opt/homebrew/bin/python3" \
  "/usr/local/bin/python3"; do
  if [ -x "$candidate" ]; then
    PY="$candidate"
    break
  fi
done

if [ -z "$PY" ] && command -v python3 >/dev/null 2>&1; then
  FOUND="$(command -v python3)"
  if [ "$FOUND" != "/usr/bin/python3" ] || xcode-select -p >/dev/null 2>&1; then
    PY="$FOUND"
  fi
fi

if [ -z "$PY" ]; then
  osascript -e 'display dialog "Python 3 is required to run RuneLite Account Manager.\n\nInstall Python 3 from python.org (or run xcode-select --install in Terminal) and try again." buttons {"OK"} default button "OK" with title "RuneLite Account Manager" with icon stop' >/dev/null 2>&1 || true
  exit 1
fi

exec "$PY" "$DIR/runelite_account_manager.py" "$@"
