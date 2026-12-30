#!/usr/bin/env bash
set -euo pipefail

PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$PROJECT_DIR"

echo "=== Custom Command Check ==="
echo "Project: $PROJECT_DIR"
echo

MISSING=0

if [ ! -d ".venv" ]; then
  echo "FAIL: .venv missing. Run scripts/setup.sh first."
  exit 1
fi
echo "OK: .venv exists"

source .venv/bin/activate

echo
echo "--- Custom CLI commands (entry points) ---"
CUSTOM_CMDS=(mg-en-runner mg-en-capture mg-en-device mg-en-shot mg-en-check)
for cmd in "${CUSTOM_CMDS[@]}"; do
  if command -v "$cmd" >/dev/null 2>&1; then
    echo "  OK:  $cmd -> $(command -v "$cmd")"
  else
    echo "  MISSING: $cmd"
    echo "           Reinstall with: source .venv/bin/activate && uv pip install -e ."
    MISSING=$((MISSING + 1))
  fi
done

echo
echo "--- Native mg-autotest CLIs (optional) ---"
NATIVE_CMDS=(mg-autotest mg-capture-template mg-workflow-builder mg-workflow-runner)
for cmd in "${NATIVE_CMDS[@]}"; do
  if command -v "$cmd" >/dev/null 2>&1; then
    echo "  OK:  $cmd -> $(command -v "$cmd")"
  else
    echo "  WARN: $cmd not found (optional)"
  fi
done

echo
echo "--- Shell scripts in scripts/ ---"
SCRIPTS=(
  setup.sh
  check_environment.sh
  check_device.sh
  check_custom_commands.sh
  capture_screenshot.sh
  start_template_capture.sh
  run_workflow.sh
  run_all_tests.sh
)
for s in "${SCRIPTS[@]}"; do
  if [ -f "scripts/$s" ]; then
    if [ -x "scripts/$s" ]; then
      echo "  OK:       scripts/$s"
    else
      echo "  NOT EXEC: scripts/$s (run: chmod +x scripts/$s)"
      MISSING=$((MISSING + 1))
    fi
  else
    echo "  MISSING:  scripts/$s"
    MISSING=$((MISSING + 1))
  fi
done

echo
echo "--- Framework modules ---"
MODULES=(
  framework/__init__.py
  framework/logger.py
  framework/executor.py
  framework/runner.py
  framework/cli.py
  framework/capture_server.py
)
for m in "${MODULES[@]}"; do
  if [ -f "$m" ]; then
    echo "  OK:       $m"
  else
    echo "  MISSING:  $m"
    MISSING=$((MISSING + 1))
  fi
done

echo
echo "--- Required imports ---"
if ! python - <<'PY'
import sys
checks = ["mg_autotest", "uiautomator2", "cv2", "numpy", "PIL"]
failed = []
for name in checks:
    try:
        __import__(name)
    except Exception as exc:
        failed.append((name, str(exc)))
if failed:
    for name, err in failed:
        print(f"  FAIL: import {name}: {err}")
    sys.exit(1)
print(f"  OK:   all imports succeed ({', '.join(checks)})")
PY
then
  MISSING=$((MISSING + 1))
fi

echo
if [ "$MISSING" -gt 0 ]; then
  echo "=== Result: $MISSING item(s) missing or broken ==="
  exit 1
fi
echo "=== Result: ALL CUSTOM COMMANDS AND SCRIPTS PRESENT ==="
