#!/bin/bash
# A wrapper script to sync the repo and execute post-sync hooks non-interactively.

# Get the script directory
SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"

echo "==> Running: repo sync --no-verify $@"
repo sync --no-verify "$@"
SYNC_RES=$?

if [ $SYNC_RES -eq 0 ]; then
  echo "==> Executing post-sync hooks..."
  python3 "$SCRIPT_DIR/build_overrides/hooks/post-sync"
  exit $?
else
  echo "Error: repo sync failed with exit code $SYNC_RES" >&2
  exit $SYNC_RES
fi
