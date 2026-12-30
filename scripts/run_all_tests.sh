#!/usr/bin/env bash
set -euo pipefail

PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$PROJECT_DIR"
mkdir -p results/logs
LOG_FILE="results/logs/pytest_run_$(date +%Y%m%d_%H%M%S).log"
exec > >(tee -a "$LOG_FILE") 2>&1

echo "=== Running Pytest Suite ==="
echo "Log file: $LOG_FILE"

if [ ! -d ".venv" ]; then
  echo "ERROR: .venv not found. Run scripts/setup.sh first."
  exit 1
fi

source .venv/bin/activate
pytest tests/ -v
