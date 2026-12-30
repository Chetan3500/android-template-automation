import time
from datetime import datetime
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def test_back_navigation(device):
    print("\n[TEST] test_back_navigation: pressing back twice")
    device.press("back")
    time.sleep(0.5)
    device.press("back")
    time.sleep(0.5)
    img = device.screenshot()
    assert img is not None, "Device did not produce a screenshot after back navigation"
    out = PROJECT_ROOT / "results" / "screenshots" / "pytest_after_back.png"
    out.parent.mkdir(parents=True, exist_ok=True)
    img.save(out)
    print(f"[INFO] Back navigation successful; screenshot saved: {out}")


def test_swipe(device):
    print("\n[TEST] test_swipe: performing vertical swipe")
    width, height = device.window_size()
    device.swipe(width // 2, int(height * 0.8), width // 2, int(height * 0.3), duration=0.3)
    time.sleep(0.5)
    img = device.screenshot()
    assert img is not None, "Device did not produce a screenshot after swipe"
    out = PROJECT_ROOT / "results" / "screenshots" / "pytest_after_swipe.png"
    out.parent.mkdir(parents=True, exist_ok=True)
    img.save(out)
    print(f"[INFO] Swipe successful; screenshot saved: {out}")
