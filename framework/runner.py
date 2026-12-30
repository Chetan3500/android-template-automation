import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

from framework import library_adapter as adapter
from framework.executor import (
    PROJECT_ROOT,
    connect_device,
    execute_step,
    load_settings,
)
from framework.logger import setup_logger
from framework.recovery import should_recover, run_recovery


def list_workflows(workflows_dir: Path, logger) -> int:
    files = sorted(workflows_dir.glob("*.json"))
    logger.info("Available workflows in %s: %d", workflows_dir, len(files))
    for f in files:
        logger.info("  - %s", f.name)
    return 0


def write_report(report: dict, logger) -> Path:
    log_dir = PROJECT_ROOT / "results" / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    json_path = log_dir / f"workflow_report_{report['workflow_name']}_{ts}.json"
    md_path = log_dir / f"workflow_report_{report['workflow_name']}_{ts}.md"
    latest_path = log_dir / "latest_workflow_report.md"

    json_path.write_text(json.dumps(report, indent=2), encoding="utf-8")

    lines = [
        "# Workflow Execution Report",
        "",
        f"- Workflow: {report['workflow_name']}",
        f"- Start time: {report['start_time']}",
        f"- End time: {report['end_time']}",
        f"- Duration: {report['duration_seconds']:.2f}s",
        f"- Status: {report['status']}",
        f"- Steps total: {report['steps_total']}",
        f"- Steps passed: {report['steps_passed']}",
        f"- Steps failed: {report['steps_failed']}",
        "",
        "## Step Results",
        "",
    ]
    for idx, step_res in enumerate(report["step_results"], start=1):
        lines.append(
            f"{idx}. [{step_res['status']}] type={step_res['type']} | {step_res['message']} | evidence={step_res['evidence']}"
        )
    md_text = "\n".join(lines) + "\n"
    md_path.write_text(md_text, encoding="utf-8")
    latest_path.write_text(md_text, encoding="utf-8")
    logger.info("Workflow report written: %s", md_path)
    return md_path


def run_workflow(workflow_path: Path, settings: dict, logger, continue_on_failure: bool, record: bool, initenv: bool, no_watchers: bool = False) -> int:
    if not workflow_path.exists():
        logger.error("Workflow file not found: %s", workflow_path)
        return 1

    try:
        raw = json.loads(workflow_path.read_text(encoding="utf-8"))
    except Exception as exc:
        logger.error("Failed to parse workflow JSON %s: %s", workflow_path, exc)
        return 1

    if isinstance(raw, list):
        steps = raw
        workflow_name = workflow_path.stem
    elif isinstance(raw, dict):
        steps = raw.get("steps")
        workflow_name = raw.get("name") or workflow_path.stem
    else:
        logger.error("Unsupported workflow top-level JSON type: %s", type(raw).__name__)
        return 1

    if not isinstance(steps, list):
        logger.error("Workflow JSON must contain a 'steps' array. Found: %s", type(steps).__name__)
        return 1

    logger.info("Loaded workflow '%s' with %d steps", workflow_name, len(steps))
    if not steps:
        logger.warning("Workflow has 0 steps; nothing to execute.")

    device = connect_device(settings, logger)

    if not no_watchers:
        dismiss = settings.get("popups", {}).get("dismiss_texts") or []
        try:
            ok = adapter.setup_watchers(device, dismiss)
            if ok:
                logger.info("Popup watchers registered (%d dismiss texts)", len(dismiss))
            else:
                logger.warning("Popup watchers not registered (library API unavailable)")
        except Exception as exc:
            logger.warning("Popup watcher setup failed: %s", exc)

    if initenv:
        logger.info("Initializing uiautomator2 environment on device...")
        device.set_input_ime(True) if hasattr(device, "set_input_ime") else logger.info("IME toggle not required")

    if record:
        logger.info("Recording flag requested. Ensure a 'screenrecord' step exists or call record manually.")

    screenshot_dir = PROJECT_ROOT / settings["paths"]["screenshots"]
    recording_dir = PROJECT_ROOT / settings["paths"]["recordings"]
    screenshot_dir.mkdir(parents=True, exist_ok=True)
    recording_dir.mkdir(parents=True, exist_ok=True)

    start = datetime.now()
    step_results = []
    failed = 0

    for idx, step in enumerate(steps, start=1):
        logger.info("--- Step %d/%d ---", idx, len(steps))
        res = execute_step(device, step, settings, logger, screenshot_dir, recording_dir)

        if res["status"] == "FAILED" and should_recover(step, res, settings):
            logger.info("Attempting recovery workflow after failed step type=%s", step.get("type"))
            recovered = run_recovery(device, settings, logger, execute_step, screenshot_dir, recording_dir)
            if recovered:
                logger.info("Recovery verified; retrying failed step once")
                res = execute_step(device, step, settings, logger, screenshot_dir, recording_dir)
                if res["status"] == "PASSED":
                    res["message"] += " (after recovery)"
            else:
                logger.warning("Recovery did not verify expected state")

        step_results.append(res)
        if res["status"] == "FAILED":
            failed += 1
            if not continue_on_failure:
                logger.error("Stopping workflow because continue_on_failure=False")
                break

    end = datetime.now()
    duration = (end - start).total_seconds()
    passed = sum(1 for r in step_results if r["status"] == "PASSED")
    skipped = sum(1 for r in step_results if r["status"] == "SKIPPED")
    overall = "PASSED" if failed == 0 else "FAILED"

    report = {
        "workflow_name": workflow_name,
        "workflow_file": str(workflow_path),
        "start_time": start.isoformat(timespec="seconds"),
        "end_time": end.isoformat(timespec="seconds"),
        "duration_seconds": duration,
        "status": overall,
        "steps_total": len(steps),
        "steps_passed": passed,
        "steps_skipped": skipped,
        "steps_failed": failed,
        "step_results": step_results,
    }
    write_report(report, logger)
    logger.info("Workflow finished with status=%s passed=%d failed=%d skipped=%d duration=%.2fs", overall, passed, failed, skipped, duration)
    return 0 if failed == 0 else 1


def main() -> int:
    parser = argparse.ArgumentParser(description="English workflow runner compatible with mg-autotest JSON step schema")
    parser.add_argument("workflow", nargs="?", help="Path to workflow JSON file")
    parser.add_argument("--list", action="store_true", help="List available workflows")
    parser.add_argument("--continue", dest="continue_on_failure", action="store_true", help="Continue after a failed step")
    parser.add_argument("--record", action="store_true", help="Indicate recording requested")
    parser.add_argument("--initenv", action="store_true", help="Initialize device environment")
    parser.add_argument("--no-watchers", action="store_true", help="Disable popup watchers")
    args = parser.parse_args()

    logger = setup_logger("workflow_runner", f"workflow_runner_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log")
    settings = load_settings()
    workflows_dir = PROJECT_ROOT / settings["paths"]["workflows"]

    if args.list:
        return list_workflows(workflows_dir, logger)

    if not args.workflow:
        parser.error("Provide a workflow path or use --list")

    workflow_path = Path(args.workflow)
    if not workflow_path.is_absolute():
        workflow_path = PROJECT_ROOT / workflow_path

    return run_workflow(
        workflow_path=workflow_path,
        settings=settings,
        logger=logger,
        continue_on_failure=args.continue_on_failure,
        record=args.record,
        initenv=args.initenv,
        no_watchers=args.no_watchers,
    )


if __name__ == "__main__":
    sys.exit(main())
