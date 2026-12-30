import time
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def test_scroll_and_capture(device):
    print("\n[TEST] test_scroll_and_capture: swipe down, wait, swipe up, capture")
    width, height = device.window_size()
    device.swipe(width // 2, int(height * 0.75), width // 2, int(height * 0.25), duration=0.3)
    time.sleep(0.8)
    device.swipe(width // 2, int(height * 0.25), width // 2, int(height * 0.75), duration=0.3)
    time.sleep(0.8)
    img = device.screenshot()
    assert img is not None, "Screenshot failed after scrolling"
    out = PROJECT_ROOT / "results" / "screenshots" / "pytest_scrolling_final.png"
    out.parent.mkdir(parents=True, exist_ok=True)
    img.save(out)
    print(f"[INFO] Scroll test complete; screenshot saved: {out}")
