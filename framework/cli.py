"""Python entry points for the custom mg-en-* CLI commands.

Each function shells out to the corresponding shell script in scripts/
so the tested behavior is unchanged.
"""

import subprocess
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def _run(script_name: str) -> int:
    script = PROJECT_ROOT / "scripts" / script_name
    if not script.exists():
        print(f"ERROR: Script not found: {script}", file=sys.stderr)
        return 1
    if not script.is_file():
        print(f"ERROR: Path is not a file: {script}", file=sys.stderr)
        return 1
    result = subprocess.run([str(script)], cwd=str(PROJECT_ROOT))
    return result.returncode


def check_device() -> int:
    """Run device connectivity check (ADB + uiautomator2)."""
    return _run("check_device.sh")


def capture_screenshot() -> int:
    """Capture a device screenshot into results/screenshots/."""
    return _run("capture_screenshot.sh")


def check_environment() -> int:
    """Run environment check plus custom-command verification."""
    rc1 = _run("check_environment.sh")
    rc2 = _run("check_custom_commands.sh")
    return 1 if (rc1 or rc2) else 0


if __name__ == "__main__":
    # Default: print usage
    print("Use one of the mg-en-* commands: mg-en-device, mg-en-shot, mg-en-check")
    sys.exit(1)
