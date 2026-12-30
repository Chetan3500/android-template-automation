# Troubleshooting

## Device not detected

```bash
adb devices -l
```

- `unauthorized` → unlock the phone, tap **Allow** on the USB debugging dialog.
- `offline` → `adb kill-server && adb start-server && adb devices`
- Empty list → use a data-capable USB cable, plug directly into laptop (not a hub).

On Linux Mint, confirm your user is in `plugdev` and udev rules exist for the vendor if
`lsusb` shows the device but `adb` does not. Do not run `adb` with `sudo`.

## Blank or black screenshot

- Screen is off or locked → unlock and keep awake.
- App uses `FLAG_SECURE` → screenshot APIs return black. Use a non-protected screen.
- Verify with:
  ```bash
  mg-en-shot
  ```
  The log prints `mean_brightness`. Below 5.0 = black screenshot.

## Template match fails (low confidence)

Common cause: the template was captured on a different screen state than the one
being matched. **Do not lower the threshold** to force a pass — re-capture on the
correct screen:

```bash
mg-en-capture
```

Then use `Test Match` with threshold 0.8 before saving. Or run:

```bash
mg-en-runner workflows/debug_template.json
```

and compare `results/screenshots/debug_before_match.png` against your template.

## `mg-en-runner` says "0 steps"

```bash
python3 -c "import json; d=json.load(open('workflows/basic_navigation.json')); print(type(d.get('steps')), len(d.get('steps',[])))"
```

Must print `<class 'list'> N` with `N > 0`. If the file is valid but runner says 0,
report with the log file: `results/logs/workflow_runner_*.log`.

## Custom commands missing after clone

```bash
source .venv/bin/activate
uv pip install -e .
```

This reinstalls entry points from `pyproject.toml`. Verify:

```bash
which mg-en-runner mg-en-capture mg-en-device mg-en-shot mg-en-check
```

## Native `mg-capture-template` returns 404

Observed defect. Use `mg-en-capture` instead.

## Native `mg-autotest` config hardcodes a device serial

`mg_autotest/config.py` sets `DEVICE_SERIAL`. This project bypasses it by
connecting via `uiautomator2` directly in `framework/executor.py`.

## Logs

All logs live in `results/logs/`. When reporting issues, include:

- `results/logs/latest_pytest_report.md`
- `results/logs/latest_workflow_report.md`
- newest `results/logs/*.log`
