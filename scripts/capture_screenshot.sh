#!/usr/bin/env bash
set -euo pipefail

PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$PROJECT_DIR"
mkdir -p results/screenshots results/logs
LOG_FILE="results/logs/capture_screenshot_$(date +%Y%m%d_%H%M%S).log"
exec > >(tee -a "$LOG_FILE") 2>&1

TS="$(date +%Y%m%d_%H%M%S)"
OUT_FILE="results/screenshots/screenshot_${TS}.png"

echo "=== Capture Screenshot ==="
echo "Log file: $LOG_FILE"
echo "Output file: $OUT_FILE"

if [ -d ".venv" ]; then
  .venv/bin/python - <<PY
import uiautomator2 as u2
from PIL import ImageStat
d = u2.connect_usb()
img = d.screenshot()
img.save("$OUT_FILE")
stat = ImageStat.Stat(img.convert("L"))
print(f"Screenshot saved: $OUT_FILE size={img.size} mean_brightness={stat.mean[0]:.2f}")
if stat.mean[0] < 5.0:
    print("WARNING: Screenshot appears black. Wake and unlock the device or check FLAG_SECURE.")
PY
else
  adb exec-out screencap -p > "$OUT_FILE"
  echo "Screenshot saved via adb: $OUT_FILE"
fi
