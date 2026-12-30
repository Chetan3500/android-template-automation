"""Adapter layer delegating to mg_autotest.core.* APIs.

All custom code in this project that needs image matching, clicking, waiting,
or watchers calls through this module. That keeps a single source of truth
and lets us swap implementations later without touching executor/runner.
"""

from pathlib import Path

from PIL import Image

try:
    from mg_autotest.core.image_matcher import (
        find_image as _lib_find_image,
        find_and_click as _lib_find_and_click,
        wait_for_image as _lib_wait_for_image,
        wait_for_image_gone as _lib_wait_for_image_gone,
        click_if_exists as _lib_click_if_exists,
    )
    _LIB_OK = True
    _LIB_ERR = None
except ImportError as exc:
    _LIB_OK = False
    _LIB_ERR = str(exc)

try:
    from mg_autotest.core.helpers import click_coordinate as _lib_click_coordinate
except ImportError:
    _lib_click_coordinate = None

try:
    from mg_autotest.core.watchers import setup_watchers as _lib_setup_watchers
except ImportError:
    _lib_setup_watchers = None


_TEMPLATE_SIZE_CACHE = {}


def _template_size(template_path: Path):
    key = str(template_path)
    try:
        st = template_path.stat()
        sig = (key, st.st_mtime, st.st_size)
    except OSError:
        return (0, 0)
    if sig in _TEMPLATE_SIZE_CACHE:
        return _TEMPLATE_SIZE_CACHE[sig]
    try:
        with Image.open(template_path) as img:
            size = img.size
        _TEMPLATE_SIZE_CACHE[sig] = size
        return size
    except Exception:
        return (0, 0)


def _not_found(msg: str):
    return {
        "found": False,
        "confidence": 0.0,
        "center_x": 0,
        "center_y": 0,
        "x": 0,
        "y": 0,
        "width": 0,
        "height": 0,
        "error": msg,
    }


def find_template(device, template_path, threshold=0.8, timeout=10.0):
    """Find a template on screen. Returns dict with found/confidence/center."""
    if not _LIB_OK:
        return _not_found(f"mg_autotest not available: {_LIB_ERR}")
    template_path = Path(template_path)
    if not template_path.exists():
        return _not_found(f"Template file not found: {template_path}")

    try:
        result = _lib_find_image(device, str(template_path), threshold=threshold, timeout=timeout)
    except TypeError:
        result = _lib_find_image(device, str(template_path), threshold, timeout)

    if result is None:
        return _not_found(f"Template not matched within timeout (threshold={threshold}, timeout={timeout})")

    cx, cy, confidence = result
    w, h = _template_size(template_path)
    return {
        "found": True,
        "confidence": float(confidence),
        "center_x": int(cx),
        "center_y": int(cy),
        "x": int(cx - w // 2),
        "y": int(cy - h // 2),
        "width": int(w),
        "height": int(h),
        "error": None,
    }


def click_template(device, template_path, threshold=0.8, timeout=10.0, offset_x=0, offset_y=0):
    """Find and click a template. Returns dict."""
    if not _LIB_OK:
        return {"found": False, "clicked": False, "error": f"mg_autotest not available: {_LIB_ERR}"}
    template_path = Path(template_path)
    if not template_path.exists():
        return {"found": False, "clicked": False, "error": f"Template not found: {template_path}"}
    try:
        ok = _lib_find_and_click(
            device, str(template_path),
            threshold=threshold, timeout=timeout,
            offset_x=offset_x, offset_y=offset_y,
        )
    except TypeError:
        ok = _lib_find_and_click(device, str(template_path), threshold, timeout, offset_x, offset_y)
    ok = bool(ok)
    return {
        "found": ok,
        "clicked": ok,
        "error": None if ok else f"Template not matched within timeout (threshold={threshold})",
    }


def wait_template_appear(device, template_path, threshold=0.8, timeout=10.0):
    if not _LIB_OK:
        return False
    template_path = Path(template_path)
    if not template_path.exists():
        return False
    try:
        return bool(_lib_wait_for_image(device, str(template_path), threshold=threshold, timeout=timeout))
    except TypeError:
        return bool(_lib_wait_for_image(device, str(template_path), threshold, timeout))


def wait_template_gone(device, template_path, threshold=0.8, timeout=10.0):
    if not _LIB_OK:
        return False
    template_path = Path(template_path)
    if not template_path.exists():
        return False
    try:
        return bool(_lib_wait_for_image_gone(device, str(template_path), threshold=threshold, timeout=timeout))
    except TypeError:
        return bool(_lib_wait_for_image_gone(device, str(template_path), threshold, timeout))


def click_if_present(device, template_path, threshold=0.8, timeout=3.0):
    if not _LIB_OK:
        return False
    template_path = Path(template_path)
    if not template_path.exists():
        return False
    try:
        return bool(_lib_click_if_exists(device, str(template_path), threshold=threshold, timeout=timeout))
    except TypeError:
        return bool(_lib_click_if_exists(device, str(template_path), threshold, timeout))


def click_coord(device, x, y):
    if _lib_click_coordinate is not None:
        try:
            return _lib_click_coordinate(device, int(x), int(y))
        except TypeError:
            return _lib_click_coordinate(device, int(x), int(y))
    device.click(int(x), int(y))
    return True


def setup_watchers(device, dismiss_texts=None):
    """Register popup watchers. Returns True if registered."""
    if _lib_setup_watchers is None:
        return False
    attempts = []
    if dismiss_texts:
        attempts.append(lambda: _lib_setup_watchers(device, custom_texts=dismiss_texts))
        attempts.append(lambda: _lib_setup_watchers(device, dismiss_texts))
    attempts.append(lambda: _lib_setup_watchers(device))
    for fn in attempts:
        try:
            fn()
            return True
        except TypeError:
            continue
        except Exception:
            return False
    return False
