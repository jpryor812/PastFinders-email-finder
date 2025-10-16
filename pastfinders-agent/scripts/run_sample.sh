#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

python -m src.main --bmf data/sample_bmf.csv --limit 10 --states "PA,NY,NJ" --max-sites 10
