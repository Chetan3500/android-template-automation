import time


def test_device_available(device):
    print("\n[TEST] test_device_available: verifying device connectivity and info")
    info = device.info
    assert info.get("productName"), "Device did not report productName"
    width, height = device.window_size()
    assert width > 0 and height > 0, "Invalid window size"
    print(f"[INFO] Device info: productName={info.get('productName')} android={info.get('version')} sdk={info.get('sdkInt')} window={width}x{height}")


def test_launch_demo_app(device, settings):
    package = settings["demo_app"]["package"]
    print(f"\n[TEST] test_launch_demo_app: launching package={package}")
    device.app_start(package, stop=True)
    time.sleep(2)
    current = device.app_current()
    print(f"[INFO] Current app after launch: package={current.get('package')} activity={current.get('activity')}")
    assert current.get("package") == package, f"Expected package {package}, got {current.get('package')}"


def test_home_screen(device):
    from pathlib import Path
    print("\n[TEST] test_home_screen: pressing home and capturing screenshot")
    device.press("home")
    time.sleep(1)
    img = device.screenshot()
    assert img is not None, "Screenshot failed"
    out = Path(__file__).resolve().parent.parent / "results" / "screenshots" / "pytest_home_screen.png"
    out.parent.mkdir(parents=True, exist_ok=True)
    img.save(out)
    print(f"[INFO] Home screen screenshot saved: {out} size={img.size}")
