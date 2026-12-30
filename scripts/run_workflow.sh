#!/usr/bin/env bash
set -euo pipefail

if [ $# -lt 1 ]; then
  echo "Usage: $0 <workflow.json> [--continue] [--record] [--initenv]"
  exit 1
fi

PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$PROJECT_DIR"
mkdir -p results/logs

if [ ! -d ".venv" ]; then
  echo "ERROR: .venv not found. Run scripts/setup.sh first."
  exit 1
fi

source .venv/bin/activate
echo "=== Running workflow through English framework runner ==="
echo "Workflow: $1"
python -m framework.runner "$@"
