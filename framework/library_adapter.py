"""Adapter delegating to mg_autotest.core.* APIs."""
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

def _discover_watchers():
    import importlib, pkgutil, mg_autotest
    out, seen = [], set()
    for mi in pkgutil.walk_packages(mg_autotest.__path__, mg_autotest.__name__ + "."):
        low = mi.name.lower()
        if "watch" not in low and "popup" not in low:
            continue
        try:
            mod = importlib.import_module(mi.name)
        except Exception:
            continue
        for n in dir(mod):
            nl = n.lower()
            if ("watch" in nl or "popup" in nl) and callable(getattr(mod, n)):
                obj = getattr(mod, n)
                if id(obj) not in seen:
                    seen.add(id(obj))
                    out.append(obj)
    return out

_WATCHER_FUNCS = _discover_watchers()
_TPL_CACHE = {}

def _template_size(p):
    try:
        st = p.stat()
        sig = (str(p), st.st_mtime, st.st_size)
    except OSError:
        return (0, 0)
    if sig in _TPL_CACHE:
        return _TPL_CACHE[sig]
    try:
        with Image.open(p) as im:
            sz = im.size
        _TPL_CACHE[sig] = sz
        return sz
    except Exception:
        return (0, 0)

def _not_found(msg):
    return {"found": False, "confidence": 0.0, "center_x": 0, "center_y": 0,
            "x": 0, "y": 0, "width": 0, "height": 0, "error": msg}

def find_template(device, template_path, threshold=0.8, timeout=10.0):
    if not _LIB_OK:
        return _not_found(f"mg_autotest unavailable: {_LIB_ERR}")
    p = Path(template_path)
    if not p.exists():
        return _not_found(f"Template not found: {p}")
    try:
        res = _lib_find_image(device, str(p), threshold=threshold, timeout=timeout)
    except TypeError:
        res = _lib_find_image(device, str(p), threshold, timeout)
    if res is None:
        return _not_found(f"Not matched within timeout (threshold={threshold})")
    cx, cy, conf = res
    w, h = _template_size(p)
    return {"found": True, "confidence": float(conf), "center_x": int(cx), "center_y": int(cy),
            "x": int(cx - w//2), "y": int(cy - h//2), "width": int(w), "height": int(h), "error": None}

def click_template(device, template_path, threshold=0.8, timeout=10.0, offset_x=0, offset_y=0):
    if not _LIB_OK:
        return {"found": False, "clicked": False, "error": f"mg_autotest unavailable: {_LIB_ERR}"}
    p = Path(template_path)
    if not p.exists():
        return {"found": False, "clicked": False, "error": f"Template not found: {p}"}
    try:
        ok = _lib_find_and_click(device, str(p), threshold=threshold, timeout=timeout,
                                 offset_x=offset_x, offset_y=offset_y)
    except TypeError:
        ok = _lib_find_and_click(device, str(p), threshold, timeout, offset_x, offset_y)
    ok = bool(ok)
    return {"found": ok, "clicked": ok,
            "error": None if ok else f"Not matched (threshold={threshold})"}

def wait_template_appear(device, template_path, threshold=0.8, timeout=10.0):
    if not _LIB_OK: return False
    p = Path(template_path)
    if not p.exists(): return False
    try: return bool(_lib_wait_for_image(device, str(p), threshold=threshold, timeout=timeout))
    except TypeError: return bool(_lib_wait_for_image(device, str(p), threshold, timeout))

def wait_template_gone(device, template_path, threshold=0.8, timeout=10.0):
    if not _LIB_OK: return False
    p = Path(template_path)
    if not p.exists(): return False
    try: return bool(_lib_wait_for_image_gone(device, str(p), threshold=threshold, timeout=timeout))
    except TypeError: return bool(_lib_wait_for_image_gone(device, str(p), threshold, timeout))

def click_if_present(device, template_path, threshold=0.8, timeout=3.0):
    if not _LIB_OK: return False
    p = Path(template_path)
    if not p.exists(): return False
    try: return bool(_lib_click_if_exists(device, str(p), threshold=threshold, timeout=timeout))
    except TypeError: return bool(_lib_click_if_exists(device, str(p), threshold, timeout))

def click_coord(device, x, y):
    # Direct device.click avoids mg-autotest helper's Chinese INFO log.
    device.click(int(x), int(y))
    return True

def setup_watchers(device, dismiss_texts=None):
    """Register popup watchers with mg_autotest.core.watchers.setup_watchers.

    Signature: setup_watchers(d, custom_rules: Optional[Dict[str, List[str]]] = None)
    custom_rules maps rule name -> list of texts to match.
    """
    try:
        from mg_autotest.core.watchers import setup_watchers as _sw
    except ImportError:
        _sw = None

    if _sw is not None:
        if dismiss_texts:
            try:
                _sw(device, custom_rules={"custom_dismiss": list(dismiss_texts)})
                return True
            except Exception:
                pass
        try:
            _sw(device)
            return True
        except Exception:
            pass

    # Fallback: try any dynamically discovered watcher callable
    for fn in _WATCHER_FUNCS:
        try:
            fn(device)
            return True
        except TypeError:
            continue
        except Exception:
            continue
    return False
