"""Template-based search and text-entry test.

Uses framework.library_adapter (which delegates to mg_autotest.core.image_matcher).
Skipped automatically if search_field.png has not been captured yet.
"""

import time
from pathlib import Path

import pytest

from framework import library_adapter as adapter
from framework.executor import load_settings, resolve_template_path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SCREENSHOT_DIR = PROJECT_ROOT / "results" / "screenshots"
SETTINGS = load_settings()
TEMPLATE_PATH = resolve_template_path("search_field.png", SETTINGS)


def _save_evidence(device, name: str) -> Path:
    SCREENSHOT_DIR.mkdir(parents=True, exist_ok=True)
    out = SCREENSHOT_DIR / name
    device.screenshot().save(out)
    print(f"[EVIDENCE] Screenshot saved: {out}")
    return out


@pytest.mark.skipif(
    not TEMPLATE_PATH.exists(),
    reason="search_field.png template not captured yet; use mg-en-capture",
)
def test_click_template_and_type(device, settings):
    print(f"\n[TEST] test_click_template_and_type: template={TEMPLATE_PATH}")

    package = settings["demo_app"]["package"]
    if package:
        print(f"[PRECONDITION] Launching {package}")
        device.app_start(package, stop=True)
        time.sleep(2)

    threshold = float(settings["matching"]["threshold"])
    match = adapter.find_template(device, TEMPLATE_PATH, threshold=threshold, timeout=10.0)

    if not match["found"]:
        evidence = _save_evidence(device, "fail_test_search_current_screen.png")
        pytest.fail(
            f"Template search_field.png not found: {match.get('error')}. "
            f"Evidence: {evidence}"
        )

    print(
        f"[MATCH] search_field.png found at "
        f"({match['center_x']},{match['center_y']}) "
        f"confidence={match['confidence']:.4f}"
    )
    device.click(match["center_x"], match["center_y"])
    time.sleep(0.5)
    device.send_keys("mg-autotest pytest")
    time.sleep(1)

    evidence = _save_evidence(device, "pytest_after_text_entry.png")
    print(f"[INFO] Text entered; evidence: {evidence}")
    assert evidence.exists()
