"""Workflow step executor.

Image matching, clicking, waiting and watchers are delegated to
framework.library_adapter, which in turn calls mg_autotest.core.*.
Custom code handles: step dispatch, extended step types not in the native
schema (launch_app, home, wait_image, wait_image_gone, click_if_exists,
click_coord), and the English reporting/evidence path.
"""

import json
import subprocess
import time
import traceback
from datetime import datetime
from pathlib import Path

import uiautomator2 as u2

from framework import library_adapter as adapter


PROJECT_ROOT = Path(__file__).resolve().parent.parent


def load_settings() -> dict:
    with (PROJECT_ROOT / "config" / "settings.json").open("r", encoding="utf-8") as f:
        return json.load(f)


def resolve_path(rel_path: str) -> Path:
    p = Path(rel_path)
    return p if p.is_absolute() else PROJECT_ROOT / p


def connect_device(settings: dict, logger) -> u2.Device:
    method = settings["device"].get("connect_method", "usb")
    serial = settings["device"].get("serial")
    logger.info("Connecting to Android device using method=%s serial=%s", method, serial)
    if method == "wifi":
        address = settings["device"].get("address")
        if not address:
            raise RuntimeError("WiFi selected but device.address not configured")
        d = u2.connect(address)
    else:
        d = u2.connect_usb(serial) if serial else u2.connect_usb()

    info = d.info or {}
    width, height = d.window_size()
    reported_serial = getattr(d, "serial", None) or info.get("serial")
    logger.info(
        "Device connected: serial=%s productName=%s sdk=%s window=%sx%s",
        reported_serial, info.get("productName"), info.get("sdkInt"), width, height,
    )
    return d


def resolve_template_path(template_name: str, settings: dict) -> Path:
    candidates = [
        resolve_path(Path(settings["paths"]["application_templates"]) / template_name),
        resolve_path(Path(settings["paths"]["templates"]) / template_name),
        resolve_path(template_name),
    ]
    for c in candidates:
        if c.exists():
            return c
    return candidates[0]


def save_failure_screenshot(device, screenshot_dir: Path, step_type: str, logger) -> str:
    try:
        screenshot_dir.mkdir(parents=True, exist_ok=True)
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        out = screenshot_dir / f"fail_{ts}_{step_type}.png"
        device.screenshot().save(out)
        logger.error("Failure screenshot saved: %s", out)
        return str(out)
    except Exception as exc:
        logger.error("Could not save failure screenshot: %s", exc)
        return ""


def execute_step(device, step: dict, settings: dict, logger, screenshot_dir: Path, recording_dir: Path) -> dict:
    step_type = str(step.get("type", "")).strip().lower()
    if not step_type:
        return {"type": "", "status": "FAILED", "message": "Step has no type", "evidence": ""}
    if step.get("enabled", True) is False:
        logger.info("Step skipped (enabled=false): type=%s", step_type)
        return {"type": step_type, "status": "SKIPPED", "message": "Step disabled", "evidence": ""}

    desc = step.get("desc", "")
    logger.info("Executing step: type=%s desc=%s", step_type, desc)

    try:
        if step_type == "wait":
            seconds = float(step.get("seconds", 1))
            logger.info("Waiting %.2f seconds", seconds)
            time.sleep(seconds)
            return {"type": step_type, "status": "PASSED", "message": f"Waited {seconds}s", "evidence": ""}

        if step_type == "back":
            device.press("back")
            return {"type": step_type, "status": "PASSED", "message": "Pressed back", "evidence": ""}

        if step_type == "home":
            device.press("home")
            return {"type": step_type, "status": "PASSED", "message": "Pressed home", "evidence": ""}

        if step_type == "launch_app":
            package = step.get("package") or settings["demo_app"]["package"]
            stop_first = bool(step.get("stop_first", True))
            logger.info("Launching package=%s stop_first=%s", package, stop_first)
            device.app_start(package, stop=stop_first)
            time.sleep(float(step.get("wait_seconds", 2)))
            cur = device.app_current()
            msg = f"Launched {package}; current package={cur.get('package')} activity={cur.get('activity')}"
            logger.info(msg)
            return {"type": step_type, "status": "PASSED", "message": msg, "evidence": ""}

        if step_type == "click":
            template = step.get("template")
            if not template:
                raise ValueError("click step requires 'template'")
            threshold = float(step.get("threshold", settings["matching"]["threshold"]))
            timeout = float(step.get("timeout", settings["matching"]["timeout"]))
            offset_x = int(step.get("offsetX", 0))
            offset_y = int(step.get("offsetY", 0))
            tpl_path = resolve_template_path(template, settings)
            res = adapter.click_template(device, tpl_path, threshold, timeout, offset_x, offset_y)
            if not res["clicked"]:
                raise RuntimeError(res.get("error") or f"Template click failed: {template}")
            msg = f"Clicked template {template} via library (threshold={threshold})"
            logger.info(msg)
            return {"type": step_type, "status": "PASSED", "message": msg, "evidence": str(tpl_path)}

        if step_type == "long_click":
            template = step.get("template")
            if not template:
                raise ValueError("long_click step requires 'template'")
            threshold = float(step.get("threshold", settings["matching"]["threshold"]))
            timeout = float(step.get("timeout", settings["matching"]["timeout"]))
            offset_x = int(step.get("offsetX", 0))
            offset_y = int(step.get("offsetY", 0))
            duration = float(step.get("duration", 1.0))
            tpl_path = resolve_template_path(template, settings)
            match = adapter.find_template(device, tpl_path, threshold, timeout)
            if not match["found"]:
                raise RuntimeError(match.get("error") or f"Template not found: {template}")
            tx = match["center_x"] + offset_x
            ty = match["center_y"] + offset_y
            device.long_click(tx, ty, duration=duration)
            msg = f"Long-clicked template {template} at ({tx},{ty}) duration={duration}s"
            logger.info(msg)
            return {"type": step_type, "status": "PASSED", "message": msg, "evidence": str(tpl_path)}

        if step_type == "text":
            text_value = str(step.get("text", ""))
            template = step.get("template")
            if template:
                threshold = float(step.get("threshold", settings["matching"]["threshold"]))
                timeout = float(step.get("timeout", settings["matching"]["timeout"]))
                tpl_path = resolve_template_path(template, settings)
                res = adapter.click_template(device, tpl_path, threshold, timeout, 0, 0)
                if not res["clicked"]:
                    raise RuntimeError(res.get("error") or f"Template not found before text entry: {template}")
                time.sleep(0.5)
            device.send_keys(text_value)
            msg = f"Entered text: {text_value}"
            logger.info(msg)
            return {"type": step_type, "status": "PASSED", "message": msg, "evidence": ""}

        if step_type == "swipe":
            sx, sy, ex, ey = int(step["sx"]), int(step["sy"]), int(step["ex"]), int(step["ey"])
            duration = float(step.get("duration", 0.3))
            device.swipe(sx, sy, ex, ey, duration=duration)
            msg = f"Swiped ({sx},{sy}) -> ({ex},{ey}) duration={duration}s"
            logger.info(msg)
            return {"type": step_type, "status": "PASSED", "message": msg, "evidence": ""}

        if step_type == "wait_image":
            template = step.get("template")
            if not template:
                raise ValueError("wait_image step requires 'template'")
            threshold = float(step.get("threshold", settings["matching"]["threshold"]))
            timeout = float(step.get("timeout", settings["matching"]["timeout"]))
            tpl_path = resolve_template_path(template, settings)
            ok = adapter.wait_template_appear(device, tpl_path, threshold, timeout)
            if not ok:
                raise RuntimeError(f"Image did not appear within {timeout}s: {template}")
            msg = f"Image appeared: {template} (threshold={threshold})"
            logger.info(msg)
            return {"type": step_type, "status": "PASSED", "message": msg, "evidence": str(tpl_path)}

        if step_type == "wait_image_gone":
            template = step.get("template")
            if not template:
                raise ValueError("wait_image_gone step requires 'template'")
            threshold = float(step.get("threshold", settings["matching"]["threshold"]))
            timeout = float(step.get("timeout", settings["matching"]["timeout"]))
            tpl_path = resolve_template_path(template, settings)
            ok = adapter.wait_template_gone(device, tpl_path, threshold, timeout)
            if not ok:
                raise RuntimeError(f"Image did not disappear within {timeout}s: {template}")
            msg = f"Image disappeared: {template} (threshold={threshold})"
            logger.info(msg)
            return {"type": step_type, "status": "PASSED", "message": msg, "evidence": str(tpl_path)}

        if step_type == "click_if_exists":
            template = step.get("template")
            if not template:
                raise ValueError("click_if_exists step requires 'template'")
            threshold = float(step.get("threshold", settings["matching"]["threshold"]))
            timeout = float(step.get("timeout", 3.0))
            tpl_path = resolve_template_path(template, settings)
            clicked = adapter.click_if_present(device, tpl_path, threshold, timeout)
            msg = f"click_if_exists {template}: clicked={clicked}"
            logger.info(msg)
            return {"type": step_type, "status": "PASSED", "message": msg, "evidence": str(tpl_path)}

        if step_type == "click_coord":
            x, y = int(step["x"]), int(step["y"])
            adapter.click_coord(device, x, y)
            msg = f"Clicked coordinate ({x},{y})"
            logger.info(msg)
            return {"type": step_type, "status": "PASSED", "message": msg, "evidence": ""}

        if step_type == "screenshot":
            screenshot_dir.mkdir(parents=True, exist_ok=True)
            filename = step.get("filename") or f"screenshot_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png"
            out = screenshot_dir / filename
            device.screenshot().save(out)
            msg = f"Screenshot saved: {out}"
            logger.info(msg)
            return {"type": step_type, "status": "PASSED", "message": msg, "evidence": str(out)}

        if step_type == "screenrecord":
            recording_dir.mkdir(parents=True, exist_ok=True)
            filename = step.get("filename") or f"recording_{datetime.now().strftime('%Y%m%d_%H%M%S')}.mp4"
            seconds = int(step.get("seconds", 5))
            remote_path = f"/sdcard/{filename}"
            local_path = recording_dir / filename
            serial = device.serial
            logger.info("Starting screen recording via adb for %s seconds", seconds)
            proc = subprocess.run(
                ["adb", "-s", serial, "shell", "screenrecord", "--time-limit", str(seconds), remote_path],
                capture_output=True, text=True,
            )
            if proc.returncode != 0:
                raise RuntimeError(f"adb screenrecord failed: {proc.stderr.strip() or proc.stdout.strip()}")
            pull = subprocess.run(["adb", "-s", serial, "pull", remote_path, str(local_path)], capture_output=True, text=True)
            if pull.returncode != 0:
                raise RuntimeError(f"adb pull failed: {pull.stderr.strip() or pull.stdout.strip()}")
            msg = f"Recording saved: {local_path}"
            logger.info(msg)
            return {"type": step_type, "status": "PASSED", "message": msg, "evidence": str(local_path)}

        raise ValueError(f"Unsupported step type: {step_type}")

    except Exception as exc:
        err = f"Step type={step_type} failed: {exc}"
        logger.error(err)
        logger.debug("Traceback:\n%s", traceback.format_exc())
        evidence = save_failure_screenshot(device, screenshot_dir, step_type, logger)
        return {"type": step_type, "status": "FAILED", "message": err, "evidence": evidence}
