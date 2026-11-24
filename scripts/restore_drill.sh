#!/bin/sh
# Exercice de restauration (voir scripts/restore_drill.py). Code 77 : non testable avec ces outils clients.
set -eu
exec "${PYTHON:-python3}" "$(dirname "$0")/restore_drill.py" "$@"
