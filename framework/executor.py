import json
import subprocess
import time
import traceback
from datetime import datetime
from pathlib import Path

import cv2
import numpy as np
import uiautomator2 as u2
from PIL import Image


PROJECT_ROOT = Path(__file__).resolve().parent.parent


def load_settings() -> dict:
    settings_path = PROJECT_ROOT / "config" / "settings.json"
    with settings_path.open("r", encoding="utf-8") as f:
        return json.load(f)


def resolve_path(rel_path: str) -> Path:
    p = Path(rel_path)
    if p.is_absolute():
        return p
    return PROJECT_ROOT / p


def connect_device(settings: dict, logger) -> u2.Device:
    method = settings["device"].get("connect_method", "usb")
    serial = settings["device"].get("serial")

    logger.info("Connecting to Android device using method=%s serial=%s", method, serial)
    if method == "wifi":
        address = settings["device"].get("address")
        if not address:
            raise RuntimeError("WiFi connection selected but device.address is not configured in settings.json")
        d = u2.connect(address)
    else:
        if serial:
            d = u2.connect_usb(serial)
        else:
            d = u2.connect_usb()

    info = d.info or {}
    width, height = d.window_size()
    serial_reported = getattr(d, "serial", None) or info.get("serial")
    logger.info(
        "Device connected: serial=%s productName=%s sdk=%s window=%sx%s",
        serial_reported,
        info.get("productName"),
        info.get("sdkInt"),
        width,
        height,
    )
    return d


def pil_to_bgr(pil_img: Image.Image) -> np.ndarray:
    rgb = np.array(pil_img.convert("RGB"))
    return cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)


def resolve_template_path(template_name: str, settings: dict) -> Path:
    candidates = [
        resolve_path(Path(settings["paths"]["application_templates"]) / template_name),
        resolve_path(Path(settings["paths"]["templates"]) / template_name),
        resolve_path(template_name),
    ]
    for candidate in candidates:
        if candidate.exists():
            return candidate
    return candidates[0]


def match_template_on_image(screen_pil: Image.Image, template_path: Path, threshold: float) -> dict:
    if not template_path.exists():
        return {
            "found": False,
            "confidence": 0.0,
            "error": f"Template not found: {template_path}",
        }

    screen_bgr = pil_to_bgr(screen_pil)
    template_bgr = cv2.imread(str(template_path), cv2.IMREAD_COLOR)
    if template_bgr is None:
        return {
            "found": False,
            "confidence": 0.0,
            "error": f"Failed to read template image: {template_path}",
        }

    th, tw = template_bgr.shape[:2]
    sh, sw = screen_bgr.shape[:2]
    if th > sh or tw > sw:
        return {
            "found": False,
            "confidence": 0.0,
            "error": f"Template ({tw}x{th}) is larger than screenshot ({sw}x{sh})",
        }

    result = cv2.matchTemplate(screen_bgr, template_bgr, cv2.TM_CCOEFF_NORMED)
    _, max_val, _, max_loc = cv2.minMaxLoc(result)
    confidence = float(max_val)

    if confidence >= threshold:
        x, y = max_loc
        return {
            "found": True,
            "confidence": confidence,
            "x": int(x),
            "y": int(y),
            "width": int(tw),
            "height": int(th),
            "center_x": int(x + tw // 2),
            "center_y": int(y + th // 2),
            "error": None,
        }

    return {
        "found": False,
        "confidence": confidence,
        "error": f"Template match confidence {confidence:.4f} is below threshold {threshold}",
    }


def wait_for_template(device, template_path: Path, threshold: float, timeout: float, retry_interval: float, logger) -> dict:
    deadline = time.time() + timeout
    last_result = {"found": False, "confidence": 0.0, "error": "No screenshot captured yet"}

    while time.time() < deadline:
        screen = device.screenshot()
        last_result = match_template_on_image(screen, template_path, threshold)
        if last_result.get("found"):
            logger.info(
                "Template matched: %s confidence=%.4f center=(%s,%s)",
                template_path.name,
                last_result["confidence"],
                last_result["center_x"],
                last_result["center_y"],
            )
            return last_result
        logger.debug(
            "Template not matched yet: %s confidence=%.4f reason=%s",
            template_path.name,
            last_result.get("confidence", 0.0),
            last_result.get("error"),
        )
        time.sleep(retry_interval)

    return last_result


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
        logger.info("Step skipped because enabled=false: type=%s desc=%s", step_type, step.get("desc", ""))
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

        if step_type in ("click", "long_click"):
            template_name = step.get("template")
            if not template_name:
                raise ValueError(f"Step type '{step_type}' requires a 'template' field")
            threshold = float(step.get("threshold", settings["matching"]["threshold"]))
            timeout = float(step.get("timeout", settings["matching"]["timeout"]))
            retry_interval = float(settings["matching"].get("retry_interval", 0.5))
            template_path = resolve_template_path(template_name, settings)

            match = wait_for_template(device, template_path, threshold, timeout, retry_interval, logger)
            if not match.get("found"):
                raise RuntimeError(match.get("error") or f"Template not found: {template_name}")

            offset_x = int(step.get("offsetX", 0))
            offset_y = int(step.get("offsetY", 0))
            target_x = match["center_x"] + offset_x
            target_y = match["center_y"] + offset_y

            if step_type == "click":
                device.click(target_x, target_y)
                msg = f"Clicked template {template_name} at ({target_x},{target_y}) confidence={match['confidence']:.4f}"
            else:
                duration = float(step.get("duration", 1.0))
                device.long_click(target_x, target_y, duration=duration)
                msg = f"Long-clicked template {template_name} at ({target_x},{target_y}) confidence={match['confidence']:.4f}"

            logger.info(msg)
            return {"type": step_type, "status": "PASSED", "message": msg, "evidence": str(template_path)}

        if step_type == "text":
            text_value = str(step.get("text", ""))
            template_name = step.get("template")
            if template_name:
                threshold = float(step.get("threshold", settings["matching"]["threshold"]))
                timeout = float(step.get("timeout", settings["matching"]["timeout"]))
                template_path = resolve_template_path(template_name, settings)
                match = wait_for_template(device, template_path, threshold, timeout, 0.5, logger)
                if not match.get("found"):
                    raise RuntimeError(match.get("error") or f"Template not found before text entry: {template_name}")
                device.click(match["center_x"], match["center_y"])
                time.sleep(0.5)

            device.send_keys(text_value)
            msg = f"Entered text: {text_value}"
            logger.info(msg)
            return {"type": step_type, "status": "PASSED", "message": msg, "evidence": ""}

        if step_type == "swipe":
            sx = int(step["sx"])
            sy = int(step["sy"])
            ex = int(step["ex"])
            ey = int(step["ey"])
            duration = float(step.get("duration", 0.3))
            device.swipe(sx, sy, ex, ey, duration=duration)
            msg = f"Swiped ({sx},{sy}) -> ({ex},{ey}) duration={duration}s"
            logger.info(msg)
            return {"type": step_type, "status": "PASSED", "message": msg, "evidence": ""}

        if step_type == "launch_app":
            package = step.get("package") or settings["demo_app"]["package"]
            stop_first = bool(step.get("stop_first", True))
            logger.info("Launching application package=%s stop_first=%s", package, stop_first)
            device.app_start(package, stop=stop_first)
            time.sleep(float(step.get("wait_seconds", 2)))
            current = device.app_current()
            msg = f"Launched {package}; current package={current.get('package')} activity={current.get('activity')}"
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
            logger.info("Starting screen recording via adb for %s seconds on serial=%s", seconds, serial)
            cmd = ["adb", "-s", serial, "shell", "screenrecord", "--time-limit", str(seconds), remote_path]
            proc = subprocess.run(cmd, capture_output=True, text=True)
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
