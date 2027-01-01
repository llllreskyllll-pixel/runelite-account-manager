#!/usr/bin/env bash
set -e
DIR="$(cd "$(dirname "$0")" && pwd)"

if ! command -v python3 >/dev/null 2>&1; then
  MSG="Python 3 is required to run RuneLite Account Manager. Install python3 via your distro package manager (e.g. sudo apt install python3 python3-tk)."
  if command -v zenity >/dev/null 2>&1; then
    zenity --error --title="RuneLite Account Manager" --text="$MSG"
  elif command -v kdialog >/dev/null 2>&1; then
    kdialog --error "$MSG" --title "RuneLite Account Manager"
  else
    echo "$MSG" >&2
  fi
  exit 1
fi

exec python3 "$DIR/runelite_account_manager.py" "$@"
