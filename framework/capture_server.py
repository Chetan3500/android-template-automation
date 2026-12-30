import argparse
import base64
import io
import json
import logging
import sys
import time
import webbrowser
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

import cv2
import numpy as np
from PIL import Image, ImageDraw

from framework.executor import (
    PROJECT_ROOT,
    connect_device,
    load_settings,
    match_template_on_image,
    resolve_template_path,
)
from framework.logger import setup_logger

STATE = {
    "device": None,
    "settings": None,
    "logger": None,
    "latest_image": None,
    "latest_timestamp": None,
}


def get_templates_list(settings: dict) -> list:
    paths = [
        PROJECT_ROOT / settings["paths"]["templates"],
        PROJECT_ROOT / settings["paths"]["application_templates"],
    ]
    names = set()
    for p in paths:
        if p.exists():
            for f in p.glob("*.png"):
                names.add(f.name)
    return sorted(names)


def capture_current_screenshot() -> Image.Image:
    d = STATE["device"]
    img = d.screenshot()
    STATE["latest_image"] = img
    STATE["latest_timestamp"] = datetime.now().isoformat(timespec="seconds")
    return img


def image_to_base64_data_url(img: Image.Image) -> str:
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    b64 = base64.b64encode(buf.getvalue()).decode("ascii")
    return f"data:image/png;base64,{b64}"


def save_template(name: str, x: int, y: int, w: int, h: int, settings: dict, logger) -> dict:
    if not name:
        return {"ok": False, "error": "Template name is required"}
    if not name.lower().endswith(".png"):
        name = name + ".png"
    safe_name = Path(name).name
    img = STATE["latest_image"]
    if img is None:
        img = capture_current_screenshot()

    width, height = img.size
    if x < 0 or y < 0 or w <= 0 or h <= 0 or x + w > width or y + h > height:
        return {"ok": False, "error": f"Invalid crop rectangle ({x},{y},{w},{h}) for image {width}x{height}"}

    cropped = img.crop((x, y, x + w, y + h))
    app_dir = PROJECT_ROOT / settings["paths"]["application_templates"]
    base_dir = PROJECT_ROOT / settings["paths"]["templates"]
    app_dir.mkdir(parents=True, exist_ok=True)
    base_dir.mkdir(parents=True, exist_ok=True)

    app_path = app_dir / safe_name
    base_path = base_dir / safe_name
    cropped.save(app_path)
    cropped.save(base_path)

    msg = f"Template saved: {app_path} and {base_path} size={w}x{h}"
    logger.info(msg)
    return {"ok": True, "message": msg, "paths": [str(app_path), str(base_path)], "name": safe_name}


HTML_PAGE = r'''<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>English Template Capture Tool</title>
<style>
  body { background: #14171f; color: #e6e6e6; font-family: system-ui, sans-serif; margin: 0; padding: 20px; }
  h1 { color: #35d07f; font-size: 22px; margin: 0 0 12px 0; }
  .toolbar { display: flex; flex-wrap: wrap; gap: 10px; align-items: center; margin-bottom: 12px; }
  button { background: #263043; color: #fff; border: 1px solid #3d4a63; padding: 8px 14px; border-radius: 6px; cursor: pointer; font-weight: 600; }
  button:hover { background: #33415a; }
  button.primary { background: #2f9e66; border-color: #2f9e66; }
  button.danger { background: #b83b3b; border-color: #b83b3b; }
  input, select { background: #1d2330; color: #fff; border: 1px solid #3d4a63; padding: 7px 9px; border-radius: 5px; }
  #status { margin: 8px 0; color: #9fb3c8; min-height: 20px; }
  #canvasWrap { position: relative; display: inline-block; border: 1px solid #3d4a63; background: #000; }
  #screenCanvas { display: block; max-width: 900px; cursor: crosshair; }
  .panel { margin-top: 14px; padding: 12px; border: 1px solid #2e384a; border-radius: 8px; background: #181d28; display: flex; flex-wrap: wrap; gap: 10px; align-items: center; }
  .muted { color: #9fb3c8; font-size: 13px; }
</style>
</head>
<body>
<h1>English Template Capture Tool</h1>
<div class="toolbar">
  <button class="primary" onclick="refreshScreenshot()">Refresh Screenshot</button>
  <button class="primary" onclick="saveTemplate()">Save Template</button>
  <button class="danger" onclick="clearSelection()">Clear Selection</button>
  <input id="templateName" placeholder="Template name (e.g. search_field)" value="search_field">
  <label class="muted"><input type="checkbox" id="autoName"> Automatic naming</label>
</div>
<div id="status">Ready. Click Refresh Screenshot to load device screen.</div>
<div id="canvasWrap">
  <canvas id="screenCanvas" width="540" height="1170"></canvas>
</div>
<div class="panel">
  <select id="templateSelect"></select>
  <button onclick="refreshTemplates()">Refresh List</button>
  <label class="muted">Threshold: <input id="threshold" type="number" step="0.05" min="0.1" max="1.0" value="0.8" style="width:80px;"></label>
  <button onclick="testMatch()">Test Match</button>
  <button onclick="clickMatched()">Click Matched</button>
</div>
<div id="resultLog" class="panel muted">No match tested yet.</div>

<script>
let naturalWidth = 0;
let naturalHeight = 0;
let selection = null;
let dragging = false;
let startPt = {x: 0, y: 0};
let currentMatch = null;

const canvas = document.getElementById('screenCanvas');
const ctx = canvas.getContext('2d');
const statusEl = document.getElementById('status');
const resultLog = document.getElementById('resultLog');

function setStatus(msg) { statusEl.textContent = msg; }

function draw() {
  ctx.clearRect(0, 0, canvas.width, canvas.height);
  if (window._screenImage) {
    ctx.drawImage(window._screenImage, 0, 0, canvas.width, canvas.height);
  }
  if (selection) {
    ctx.strokeStyle = '#35d07f';
    ctx.lineWidth = 2;
    ctx.setLineDash([8, 6]);
    ctx.strokeRect(selection.x, selection.y, selection.w, selection.h);
    ctx.setLineDash([]);
  }
  if (currentMatch && currentMatch.found) {
    ctx.strokeStyle = '#ff9f43';
    ctx.lineWidth = 3;
    ctx.strokeRect(currentMatch.box.x, currentMatch.box.y, currentMatch.box.w, currentMatch.box.h);
  }
}

function getCanvasPos(evt) {
  const rect = canvas.getBoundingClientRect();
  const scaleX = canvas.width / rect.width;
  const scaleY = canvas.height / rect.height;
  return {
    x: Math.round((evt.clientX - rect.left) * scaleX),
    y: Math.round((evt.clientY - rect.top) * scaleY)
  };
}

canvas.addEventListener('mousedown', function(e) {
  dragging = true;
  startPt = getCanvasPos(e);
  selection = {x: startPt.x, y: startPt.y, w: 0, h: 0};
  draw();
});

canvas.addEventListener('mousemove', function(e) {
  if (!dragging) return;
  const p = getCanvasPos(e);
  selection = {
    x: Math.min(startPt.x, p.x),
    y: Math.min(startPt.y, p.y),
    w: Math.abs(p.x - startPt.x),
    h: Math.abs(p.y - startPt.y)
  };
  draw();
});

canvas.addEventListener('mouseup', function() {
  dragging = false;
  if (selection && naturalWidth > 0) {
    const sx = naturalWidth / canvas.width;
    const sy = naturalHeight / canvas.height;
    setStatus(`Selected device pixels: x=${Math.round(selection.x*sx)}, y=${Math.round(selection.y*sy)}, w=${Math.round(selection.w*sx)}, h=${Math.round(selection.h*sy)}`);
  }
});

async function refreshScreenshot() {
  setStatus('Taking screenshot...');
  try {
    const resp = await fetch('/api/refresh_screenshot', { method: 'POST', headers: {'Content-Type': 'application/json'}, body: '{}' });
    const data = await resp.json();
    if (!data.ok) {
      setStatus('Screenshot failed: ' + data.error);
      return;
    }
    naturalWidth = data.width;
    naturalHeight = data.height;
    const img = new Image();
    img.onload = function() {
      window._screenImage = img;
      canvas.width = img.width;
      canvas.height = img.height;
      draw();
      let msg = `Screenshot loaded ${data.width}x${data.height}, mean_brightness=${data.mean_brightness.toFixed(2)}`;
      if (data.warning) msg += ' | WARNING: ' + data.warning;
      setStatus(msg);
    };
    img.src = data.image_base64;
  } catch (err) {
    setStatus('Screenshot request error: ' + err);
  }
}

function clearSelection() {
  selection = null;
  draw();
  setStatus('Selection cleared.');
}

async function saveTemplate() {
  if (!selection || selection.w <= 2 || selection.h <= 2) {
    setStatus('Select an area on the screenshot first.');
    return;
  }
  let name = document.getElementById('templateName').value.trim();
  if (document.getElementById('autoName').checked || !name) {
    const ts = new Date().toISOString().replace(/[-:TZ.]/g, '').slice(0, 14);
    name = 'template_' + ts;
    document.getElementById('templateName').value = name;
  }
  const sx = naturalWidth / canvas.width;
  const sy = naturalHeight / canvas.height;
  const payload = {
    name: name,
    x: Math.round(selection.x * sx),
    y: Math.round(selection.y * sy),
    width: Math.max(1, Math.round(selection.w * sx)),
    height: Math.max(1, Math.round(selection.h * sy))
  };
  setStatus('Saving template...');
  try {
    const resp = await fetch('/api/save_template', { method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(payload) });
    const data = await resp.json();
    if (data.ok) {
      setStatus(data.message);
      refreshTemplates();
    } else {
      setStatus('Save failed: ' + data.error);
    }
  } catch (err) {
    setStatus('Save request error: ' + err);
  }
}

async function refreshTemplates() {
  try {
    const resp = await fetch('/api/templates');
    const data = await resp.json();
    const sel = document.getElementById('templateSelect');
    sel.innerHTML = '';
    for (const name of data.templates) {
      const opt = document.createElement('option');
      opt.value = name;
      opt.textContent = name;
      sel.appendChild(opt);
    }
    if (data.templates.length === 0) {
      const opt = document.createElement('option');
      opt.value = '';
      opt.textContent = '-- no templates yet --';
      sel.appendChild(opt);
    }
  } catch (err) {
    setStatus('Template list error: ' + err);
  }
}

async function testMatch() {
  const name = document.getElementById('templateSelect').value;
  const threshold = parseFloat(document.getElementById('threshold').value);
  if (!name) { setStatus('No template selected.'); return; }
  setStatus('Testing match against live screen...');
  try {
    const resp = await fetch('/api/test_match', { method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({template: name, threshold: threshold}) });
    const data = await resp.json();
    if (!data.ok) {
      resultLog.textContent = 'Match error: ' + data.error;
      return;
    }
    if (data.found) {
      const sx = canvas.width / naturalWidth;
      const sy = canvas.height / naturalHeight;
      currentMatch = {
        found: true,
        box: {x: data.x * sx, y: data.y * sy, w: data.width * sx, h: data.height * sy}
      };
      resultLog.textContent = `Match FOUND: template=${name}, confidence=${data.confidence.toFixed(4)}, center=(${data.center_x},${data.center_y})`;
      draw();
      setStatus('Match found.');
    } else {
      currentMatch = null;
      resultLog.textContent = `Match NOT FOUND: template=${name}, confidence=${data.confidence.toFixed(4)}, reason=${data.error}`;
      draw();
      setStatus('Match not found.');
    }
  } catch (err) {
    resultLog.textContent = 'Test match request error: ' + err;
  }
}

async function clickMatched() {
  const name = document.getElementById('templateSelect').value;
  const threshold = parseFloat(document.getElementById('threshold').value);
  if (!name) { setStatus('No template selected.'); return; }
  setStatus('Clicking matched template...');
  try {
    const resp = await fetch('/api/click', { method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({template: name, threshold: threshold}) });
    const data = await resp.json();
    if (data.ok && data.clicked) {
      resultLog.textContent = `Clicked template=${name} at (${data.x},${data.y}) confidence=${data.confidence.toFixed(4)}`;
      setStatus('Click sent.');
    } else {
      resultLog.textContent = `Click failed: ${data.error || 'unknown reason'}`;
    }
  } catch (err) {
    resultLog.textContent = 'Click request error: ' + err;
  }
}

refreshTemplates();
refreshScreenshot();
</script>
</body>
</html>
'''


class CaptureHandler(BaseHTTPRequestHandler):
    server_version = "EnglishCaptureServer/1.0"

    def log_message(self, format, *args):
        logger = STATE["logger"]
        if logger:
            logger.info("HTTP %s - %s", self.address_string(), format % args)

    def _send_json(self, payload: dict, status: int = 200):
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _send_html(self, html: str, status: int = 200):
        body = html.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _read_json_body(self) -> dict:
        length = int(self.headers.get("Content-Length", "0") or 0)
        if length <= 0:
            return {}
        raw = self.rfile.read(length)
        return json.loads(raw.decode("utf-8"))

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path
        logger = STATE["logger"]

        if path == "/" or path == "/index.html":
            self._send_html(HTML_PAGE)
            return

        if path == "/health":
            self._send_json({"ok": True, "time": datetime.now().isoformat()})
            return

        if path in ("/api/screenshot", "/api/refresh_screenshot"):
            self._handle_refresh_screenshot(raw_mode=(path == "/api/screenshot"))
            return

        if path == "/api/templates":
            self._send_json({"ok": True, "templates": get_templates_list(STATE["settings"])})
            return

        logger.warning("HTTP GET 404: %s", path)
        self._send_json({"ok": False, "error": f"Not found: {path}"}, status=404)

    def do_POST(self):
        parsed = urlparse(self.path)
        path = parsed.path
        logger = STATE["logger"]

        if path in ("/api/refresh_screenshot", "/api/screenshot"):
            self._handle_refresh_screenshot(raw_mode=False)
            return

        if path == "/api/save_template":
            try:
                payload = self._read_json_body()
                res = save_template(
                    name=payload.get("name", ""),
                    x=int(payload.get("x", 0)),
                    y=int(payload.get("y", 0)),
                    w=int(payload.get("width", 0)),
                    h=int(payload.get("height", 0)),
                    settings=STATE["settings"],
                    logger=logger,
                )
                self._send_json(res)
            except Exception as exc:
                logger.error("save_template error: %s", exc)
                self._send_json({"ok": False, "error": str(exc)}, status=500)
            return

        if path == "/api/test_match":
            try:
                payload = self._read_json_body()
                template_name = payload.get("template")
                threshold = float(payload.get("threshold", STATE["settings"]["matching"]["threshold"]))
                tpl_path = resolve_template_path(template_name, STATE["settings"])
                screen = capture_current_screenshot()
                match = match_template_on_image(screen, tpl_path, threshold)
                if match.get("found"):
                    self._send_json({
                        "ok": True,
                        "found": True,
                        "confidence": match["confidence"],
                        "x": match["x"],
                        "y": match["y"],
                        "width": match["width"],
                        "height": match["height"],
                        "center_x": match["center_x"],
                        "center_y": match["center_y"],
                        "error": None,
                    })
                else:
                    self._send_json({
                        "ok": True,
                        "found": False,
                        "confidence": match.get("confidence", 0.0),
                        "error": match.get("error", "No match"),
                    })
            except Exception as exc:
                logger.error("test_match error: %s", exc)
                self._send_json({"ok": False, "error": str(exc)}, status=500)
            return

        if path == "/api/click":
            try:
                payload = self._read_json_body()
                template_name = payload.get("template")
                threshold = float(payload.get("threshold", STATE["settings"]["matching"]["threshold"]))
                tpl_path = resolve_template_path(template_name, STATE["settings"])
                screen = capture_current_screenshot()
                match = match_template_on_image(screen, tpl_path, threshold)
                if not match.get("found"):
                    self._send_json({"ok": False, "clicked": False, "error": match.get("error", "Template not found")})
                    return
                STATE["device"].click(match["center_x"], match["center_y"])
                logger.info("Clicked template %s at (%s,%s)", template_name, match["center_x"], match["center_y"])
                self._send_json({
                    "ok": True,
                    "clicked": True,
                    "confidence": match["confidence"],
                    "x": match["center_x"],
                    "y": match["center_y"],
                })
            except Exception as exc:
                logger.error("click error: %s", exc)
                self._send_json({"ok": False, "clicked": False, "error": str(exc)}, status=500)
            return

        logger.warning("HTTP POST 404: %s", path)
        self._send_json({"ok": False, "error": f"Not found: {path}"}, status=404)

    def _handle_refresh_screenshot(self, raw_mode: bool):
        logger = STATE["logger"]
        try:
            img = capture_current_screenshot()
            width, height = img.size
            gray = img.convert("L")
            arr = np.array(gray)
            mean_brightness = float(arr.mean())

            warning = None
            if mean_brightness < 5.0:
                warning = "Screenshot is nearly black. Wake and unlock device or check FLAG_SECURE."

            if raw_mode:
                buf = io.BytesIO()
                img.save(buf, format="PNG")
                body = buf.getvalue()
                self.send_response(200)
                self.send_header("Content-Type", "image/png")
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(body)
                return

            self._send_json({
                "ok": True,
                "image_base64": image_to_base64_data_url(img),
                "width": width,
                "height": height,
                "mean_brightness": mean_brightness,
                "warning": warning,
                "timestamp": STATE["latest_timestamp"],
            })
            logger.info("Screenshot served: %sx%s mean_brightness=%.2f warning=%s", width, height, mean_brightness, warning)
        except Exception as exc:
            logger.error("Screenshot capture failed: %s", exc)
            if raw_mode:
                self._send_json({"ok": False, "error": str(exc)}, status=500)
            else:
                self._send_json({"ok": False, "error": str(exc)}, status=500)


def main() -> int:
    parser = argparse.ArgumentParser(description="English web template capture tool for Android automation")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=18989)
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()

    logger = setup_logger("capture_server", f"capture_server_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log")
    settings = load_settings()
    logger.info("Starting English Template Capture Server")
    device = connect_device(settings, logger)

    STATE["device"] = device
    STATE["settings"] = settings
    STATE["logger"] = logger

    try:
        capture_current_screenshot()
        logger.info("Initial screenshot captured successfully")
    except Exception as exc:
        logger.error("Initial screenshot failed: %s", exc)

    server = ThreadingHTTPServer((args.host, args.port), CaptureHandler)
    url = f"http://{args.host}:{args.port}"
    logger.info("Server listening at %s", url)
    logger.info("Instructions:")
    logger.info("  1. Keep the Android device screen ON and UNLOCKED")
    logger.info("  2. Click 'Refresh Screenshot' to load the live screen")
    logger.info("  3. Drag to select a UI region")
    logger.info("  4. Enter template name (e.g. search_field) and click 'Save Template'")
    logger.info("  5. Use 'Test Match' and 'Click Matched' to verify the template")
    logger.info("Press Ctrl+C to stop the server")

    if not args.no_browser:
        try:
            webbrowser.open(url)
        except Exception as exc:
            logger.warning("Could not open browser automatically: %s. Open manually: %s", exc, url)

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        logger.info("Shutting down capture server")
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
