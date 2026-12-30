"""Optional recovery workflow orchestration (disabled by default)."""
import json
from pathlib import Path
from framework import library_adapter as adapter

def should_recover(step, step_result, settings):
    r = settings.get("recovery", {})
    if not r.get("enabled", False):
        return False
    wf = r.get("workflow")
    if not wf:
        return False
    p = Path(wf)
    if not p.is_absolute():
        p = Path(__file__).resolve().parent.parent / p
    return p.exists()

def run_recovery(device, settings, logger, execute_step_func, screenshot_dir, recording_dir):
    r = settings.get("recovery", {})
    wf = Path(r["workflow"])
    if not wf.is_absolute():
        wf = Path(__file__).resolve().parent.parent / wf
    try:
        raw = json.loads(wf.read_text(encoding="utf-8"))
    except Exception as exc:
        logger.error("Recovery workflow parse failed: %s", exc)
        return False
    steps = raw.get("steps") if isinstance(raw, dict) else raw
    if not isinstance(steps, list) or not steps:
        logger.warning("Recovery workflow has no steps")
        return False
    logger.info("Running recovery workflow: %s (%d steps)", wf.name, len(steps))
    for i, step in enumerate(steps, 1):
        logger.info("Recovery step %d/%d", i, len(steps))
        res = execute_step_func(device, step, settings, logger, screenshot_dir, recording_dir)
        if res["status"] == "FAILED":
            logger.error("Recovery step failed: %s", res["message"])
            return False
    expect = r.get("expect_image")
    if expect:
        tpl = Path(expect)
        if not tpl.is_absolute():
            tpl = Path(__file__).resolve().parent.parent / "templates" / "application" / expect
        match = adapter.find_template(device, tpl, threshold=0.8, timeout=10.0)
        if not match["found"]:
            logger.error("Recovery verification failed: %s not found", expect)
            return False
        logger.info("Recovery verification passed: %s found", expect)
    logger.info("Recovery workflow complete")
    return True
