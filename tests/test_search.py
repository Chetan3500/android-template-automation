import time
from pathlib import Path

import pytest

from framework.executor import (
    load_settings,
    match_template_on_image,
    resolve_template_path,
)

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SCREENSHOT_DIR = PROJECT_ROOT / "results" / "screenshots"
SETTINGS = load_settings()
TEMPLATE_PATH = resolve_template_path("search_field.png", SETTINGS)


def _save(device, name: str) -> Path:
    SCREENSHOT_DIR.mkdir(parents=True, exist_ok=True)
    out = SCREENSHOT_DIR / name
    device.screenshot().save(out)
    print(f"[EVIDENCE] Screenshot saved: {out}")
    return out


@pytest.mark.skipif(
    not TEMPLATE_PATH.exists(),
    reason="search_field.png template not captured yet; use ./scripts/start_template_capture.sh",
)
def test_click_template_and_type(device, settings):
    """Precondition: the app screen containing search_field.png must be visible.

    The test tries to navigate there itself if `settings.demo_app.package` is set.
    """
    print(f"\n[TEST] test_click_template_and_type: using template={TEMPLATE_PATH}")

    # Precondition: bring the demo app to the foreground.
    package = settings["demo_app"]["package"]
    if package:
        print(f"[PRECONDITION] Launching {package} so search field is on screen")
        device.app_start(package, stop=True)
        time.sleep(2)

    screen = device.screenshot()
    threshold = float(settings["matching"]["threshold"])
    match = match_template_on_image(screen, TEMPLATE_PATH, threshold)

    if not match.get("found"):
        evidence = _save(device, "fail_test_search_current_screen.png")
        print(
            f"[FAIL] Template not matched. confidence={match.get('confidence', 0):.4f} "
            f"threshold={threshold} error={match.get('error')}"
        )
        print(f"[FAIL] Evidence screenshot: {evidence}")
        pytest.fail(
            f"Template search_field.png not found on screen: {match.get('error')}. "
            f"See evidence: {evidence}"
        )

    print(
        f"[MATCH] search_field.png found at center=({match['center_x']},{match['center_y']}) "
        f"confidence={match['confidence']:.4f}"
    )
    device.click(match["center_x"], match["center_y"])
    time.sleep(0.5)
    device.send_keys("mg-autotest pytest")
    time.sleep(1)

    evidence = _save(device, "pytest_after_text_entry.png")
    print(f"[INFO] Text entered after template click; evidence: {evidence}")
    assert evidence.exists()
