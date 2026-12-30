#!/usr/bin/env bash
set -euo pipefail

PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$PROJECT_DIR"
mkdir -p results/logs
LOG_FILE="results/logs/setup_$(date +%Y%m%d_%H%M%S).log"
exec > >(tee -a "$LOG_FILE") 2>&1

echo "=== mg-autotest Project Setup ==="
echo "Project directory: $PROJECT_DIR"
echo "Log file: $LOG_FILE"

if ! command -v uv >/dev/null 2>&1; then
  echo "ERROR: uv is not installed or not on PATH."
  exit 1
fi
if ! command -v adb >/dev/null 2>&1; then
  echo "ERROR: adb is not installed or not on PATH."
  exit 1
fi

if [ ! -d ".venv" ]; then
  echo "[1/4] Creating virtual environment with uv (Python 3.9)..."
  uv venv --python 3.9
else
  echo "[1/4] Virtual environment already exists."
fi

source .venv/bin/activate

echo "[2/4] Installing project (dependencies + entry points)..."
uv pip install -e ".[dev]"

echo "[3/4] Verifying entry points and imports..."
for cmd in mg-en-runner mg-en-capture mg-en-device mg-en-shot mg-en-check; do
  if command -v "$cmd" >/dev/null 2>&1; then
    echo "  OK:  $cmd -> $(command -v "$cmd")"
  else
    echo "  WARN: $cmd not found. Retry with: uv pip install -e ."
  fi
done

python -c "import mg_autotest, uiautomator2, cv2, numpy, PIL; print('Python imports OK')"

echo "[4/4] uiautomator2 init on connected device..."
python -m uiautomator2 init || echo "WARN: uiautomator2 init returned non-zero (check USB debugging and device authorization)."

echo
echo "Setup complete."
echo "Activate with: source .venv/bin/activate"
echo "Log saved to:  $LOG_FILE"
