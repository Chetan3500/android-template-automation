#!/usr/bin/env bash
set -euo pipefail

PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$PROJECT_DIR"
mkdir -p results/logs
LOG_FILE="results/logs/check_device_$(date +%Y%m%d_%H%M%S).log"
exec > >(tee -a "$LOG_FILE") 2>&1

echo "=== Android Device Check ==="
echo "Log file: $LOG_FILE"

if ! command -v adb >/dev/null 2>&1; then
  echo "ERROR: adb not found."
  exit 1
fi

adb start-server >/dev/null 2>&1 || true
echo "ADB devices:"
adb devices -l

DEVICES="$(adb devices | awk 'NR>1 && $2=="device" {print $1}')"
if [ -z "$DEVICES" ]; then
  echo "ERROR: No Android device detected in 'device' state."
  echo "Check USB cable, USB debugging, and authorization prompt on phone."
  exit 1
fi

for serial in $DEVICES; do
  echo "--- Device details: $serial ---"
  echo -n "  Model:   "; adb -s "$serial" shell getprop ro.product.model | tr -d '\r'
  echo -n "  Android: "; adb -s "$serial" shell getprop ro.build.version.release | tr -d '\r'
  echo -n "  SDK:     "; adb -s "$serial" shell getprop ro.build.version.sdk | tr -d '\r'
done

echo "=== uiautomator2 connectivity test ==="
if [ -d ".venv" ]; then
  .venv/bin/python - <<'PY'
import sys
try:
    import uiautomator2 as u2
    d = u2.connect_usb()
    info = d.info or {}
    width, height = d.window_size()
    serial = getattr(d, "serial", None) or info.get("serial") or "(not reported)"
    print("uiautomator2: CONNECTED")
    print("  serial:      ", serial)
    print("  productName: ", info.get("productName"))
    print("  sdkInt:      ", info.get("sdkInt"))
    print("  window_size: ", (width, height))
except Exception as exc:
    print("uiautomator2: FAILED -", exc, file=sys.stderr)
    sys.exit(1)
PY
else
  echo "venv not created; skipping uiautomator2 check."
fi
