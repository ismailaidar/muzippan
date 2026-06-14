#!/bin/bash
# Launch the Discord music bot with a consistent setup.
#
# This machine has Intel Homebrew (/usr/local) on Apple Silicon, so the native
# libraries (libopus, PyNaCl) are x86_64. We force the whole process to x86_64
# via Rosetta so every native dependency matches and voice playback works.
set -e

cd "$(dirname "$0")"

# Load DISCORD_TOKEN (and any other vars) from .env if present.
if [ -f .env ]; then
  set -a
  . ./.env
  set +a
fi

if [ -z "$DISCORD_TOKEN" ]; then
  echo "DISCORD_TOKEN is not set. Add it to .env or export it before running." >&2
  exit 1
fi

# Run under x86_64 so it matches the x86_64 libopus/PyNaCl in this venv.
exec arch -x86_64 .venv/bin/python bot.py
