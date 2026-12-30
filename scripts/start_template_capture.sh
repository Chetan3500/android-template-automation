#!/usr/bin/env bash
set -euo pipefail

PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$PROJECT_DIR"
mkdir -p results/logs

if [ ! -d ".venv" ]; then
  echo "ERROR: .venv not found. Run scripts/setup.sh first."
  exit 1
fi

source .venv/bin/activate

echo "=== Starting English Template Capture Server ==="
echo "URL: http://127.0.0.1:18989"
echo "Make sure the Android device screen is ON and UNLOCKED."
echo "Logs will be saved under results/logs/"

python -m framework.capture_server --host 127.0.0.1 --port 18989
