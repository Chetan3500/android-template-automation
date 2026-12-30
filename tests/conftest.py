import json
from datetime import datetime
from pathlib import Path

import pytest
import uiautomator2 as u2

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SETTINGS_PATH = PROJECT_ROOT / "config" / "settings.json"
REPORT_ROWS = []
SESSION_START = None


def load_settings() -> dict:
    with SETTINGS_PATH.open("r", encoding="utf-8") as f:
        return json.load(f)


@pytest.fixture(scope="session")
def settings() -> dict:
    return load_settings()


@pytest.fixture(scope="session")
def device(settings: dict):
    method = settings["device"].get("connect_method", "usb")
    serial = settings["device"].get("serial")
    try:
        if method == "wifi":
            address = settings["device"].get("address")
            if not address:
                pytest.skip("WiFi address is not configured in settings.json")
            d = u2.connect(address)
        else:
            d = u2.connect_usb(serial) if serial else u2.connect_usb()
        info = d.info or {}
        serial = getattr(d, "serial", None) or info.get("serial")
        print(f"\n[INFO] Connected device: serial={serial} product={info.get('productName')} sdk={info.get('sdkInt')} window={d.window_size()}")
        yield d
    except Exception as exc:
        pytest.skip(f"Android device not available: {exc}")


def pytest_sessionstart(session):
    global SESSION_START
    SESSION_START = datetime.now()
    print(f"\n[INFO] Pytest session started at {SESSION_START.isoformat(timespec='seconds')}")


@pytest.hookimpl(hookwrapper=True, tryfirst=True)
def pytest_runtest_makereport(item, call):
    outcome = yield
    rep = outcome.get_result()
    if rep.when == "call" or (rep.when == "setup" and rep.skipped):
        status = "PASSED" if rep.passed else ("SKIPPED" if rep.skipped else "FAILED")
        failure_reason = ""
        if rep.failed:
            failure_reason = str(rep.longrepr)
        REPORT_ROWS.append({
            "test": item.name,
            "nodeid": item.nodeid,
            "start": datetime.now().isoformat(timespec="seconds"),
            "end": datetime.now().isoformat(timespec="seconds"),
            "status": status,
            "failure_reason": failure_reason,
            "evidence": "",
        })
        print(f"[REPORT] {item.name} -> {status}")


def pytest_sessionfinish(session, exitstatus):
    end = datetime.now()
    log_dir = PROJECT_ROOT / "results" / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    md_path = log_dir / f"pytest_report_{ts}.md"
    latest_path = log_dir / "latest_pytest_report.md"

    lines = [
        "# Pytest Execution Report",
        "",
        f"- Start time: {SESSION_START.isoformat(timespec='seconds') if SESSION_START else 'unknown'}",
        f"- End time: {end.isoformat(timespec='seconds')}",
        f"- Exit status code: {exitstatus}",
        f"- Tests recorded: {len(REPORT_ROWS)}",
        "",
        "## Test Results",
        "",
    ]
    for row in REPORT_ROWS:
        lines.append(f"### {row['test']}")
        lines.append(f"- Status: {row['status']}")
        lines.append(f"- Node ID: {row['nodeid']}")
        lines.append(f"- Failure reason: {row['failure_reason'] or 'None'}")
        lines.append(f"- Evidence: {row['evidence'] or 'None'}")
        lines.append("")

    md_text = "\n".join(lines) + "\n"
    md_path.write_text(md_text, encoding="utf-8")
    latest_path.write_text(md_text, encoding="utf-8")
    print(f"\n[INFO] Pytest report written: {md_path}")
