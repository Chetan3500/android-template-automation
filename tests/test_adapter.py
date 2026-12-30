"""Unit tests for framework/library_adapter.py using a fake device.

These do not require a physical Android device.
"""

from pathlib import Path

from PIL import Image

from framework import library_adapter as adapter

PROJECT_ROOT = Path(__file__).resolve().parent.parent
TMP_TEMPLATE = PROJECT_ROOT / "results" / "logs" / "_adapter_test_template.png"


def _make_template():
    TMP_TEMPLATE.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (40, 30), color=(255, 0, 0)).save(TMP_TEMPLATE)
    return TMP_TEMPLATE


class FakeDevice:
    def __init__(self):
        self.clicks = []
        self.swipes = []
    def click(self, x, y):
        self.clicks.append((x, y))
    def swipe(self, *a, **kw):
        self.swipes.append((a, kw))


def test_find_template_returns_not_found_for_missing_file():
    d = FakeDevice()
    res = adapter.find_template(d, Path("/nonexistent/x.png"), threshold=0.8, timeout=0.1)
    assert res["found"] is False
    assert "not found" in res["error"].lower()


def test_click_template_missing_file():
    d = FakeDevice()
    res = adapter.click_template(d, Path("/nonexistent/x.png"))
    assert res["found"] is False
    assert res["clicked"] is False


def test_click_coord_falls_back_to_device():
    d = FakeDevice()
    adapter.click_coord(d, 100, 200)
    assert (100, 200) in d.clicks


def test_template_size_cache_stable():
    tpl = _make_template()
    size1 = adapter._template_size(tpl)
    size2 = adapter._template_size(tpl)
    assert size1 == size2 == (40, 30)


def teardown_module(module):
    if TMP_TEMPLATE.exists():
        TMP_TEMPLATE.unlink()
