#!/usr/bin/env bash
set -euo pipefail

PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$PROJECT_DIR"
mkdir -p results/logs
LOG_FILE="results/logs/check_environment_$(date +%Y%m%d_%H%M%S).log"
exec > >(tee -a "$LOG_FILE") 2>&1

echo "=== Environment Check ==="
echo "Log file: $LOG_FILE"
echo -n "Python: "; python3 --version 2>&1 || echo "NOT FOUND"
echo -n "uv:     "; uv --version 2>&1 || echo "NOT FOUND"
echo -n "adb:    "; adb --version 2>&1 | head -n 1 || echo "NOT FOUND"

if [ -d ".venv" ]; then
  echo -n "venv Python: "; .venv/bin/python --version 2>&1 || echo "NOT FOUND"
  echo "=== Native mg-autotest CLI tools in venv ==="
  for cmd in mg-autotest mg-capture-template mg-workflow-builder mg-workflow-runner; do
    if [ -x ".venv/bin/$cmd" ]; then
      echo "  OK: $cmd"
    else
      echo "  MISSING: $cmd"
    fi
  done
else
  echo "venv: NOT CREATED (run scripts/setup.sh)"
fi

echo "=== Framework files ==="
for f in framework/logger.py framework/executor.py framework/runner.py framework/capture_server.py; do
  if [ -f "$f" ]; then
    echo "  OK: $f"
  else
    echo "  MISSING: $f"
  fi
done
