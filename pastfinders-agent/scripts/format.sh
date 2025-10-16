#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

if command -v black >/dev/null 2>&1; then
  black src
else
  echo "black not installed; skipping" >&2
fi

if command -v ruff >/dev/null 2>&1; then
  ruff format src
else
  echo "ruff not installed; skipping" >&2
fi
