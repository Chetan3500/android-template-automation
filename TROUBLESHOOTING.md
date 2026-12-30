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
- Verify with `mg-en-shot`; the log prints `mean_brightness`. Below 5.0 = black screenshot.

## Template match fails (low confidence)

Most common cause: the template was captured on a different screen state than the one being
matched. **Do not lower the threshold** to force a pass — re-capture on the correct screen:

```bash
mg-en-capture
```

Use **Test Match** with threshold 0.8 before saving. Or run:

```bash
mg-en-runner workflows/debug_template.json
```

and compare `results/screenshots/debug_before_match.png` against your template.

## `wait_image` times out even though the element is visible

Same root cause as low-confidence match: template was captured at the wrong screen state
or wrong resolution. Re-capture with `mg-en-capture` on the exact screen the workflow will
see. Confirm the template's mean brightness matches the live screen (`mg-en-shot` output).

## Watchers not registered

Log line: `Popup watchers not registered (library API unavailable)`.

Causes:

- `mg-autotest` not installed in the active venv → `uv pip install -e ".[dev]"`
- The library version does not expose `mg_autotest.core.watchers.setup_watchers`
  (older Alpha) → upgrade: `uv pip install -U mg-autotest`

To intentionally disable watchers: `mg-en-runner --no-watchers`.

Note: watchers match **visible text** via XPath rules. Icon-only popups will not be
dismissed — use a `click_if_exists` step with an image template.

## Watchers do not dismiss a popup during a `wait` step

Watchers fire around device operations (tap, swipe, query), not on a wall-clock timer.
If a popup appears during a `wait` step, it will not be dismissed until the next device
action. Workaround: replace `wait` with a `wait_image` on the expected next screen; the
library's wait loop performs device queries each iteration, so watchers fire.

## Recovery workflow does not trigger

Check `config/settings.json`:

```json
"recovery": {
  "enabled": true,
  "workflow": "workflows/recovery_demo.json",
  "expect_image": null
}
```

`enabled` must be `true` and the workflow path must exist. The runner will only attempt
recovery on step failures; successful runs do not invoke it. Recovery runs at most once
per workflow — if the retried step fails again, the workflow fails.

## Custom commands missing after clone

```bash
source .venv/bin/activate
uv pip install -e .
```

Reinstalls entry points from `pyproject.toml`. Verify:

```bash
which mg-en-runner mg-en-capture mg-en-device mg-en-shot mg-en-check
```

## `mg-en-capture` fails with `ImportError`

If you see an `ImportError` naming a function that no longer exists in
`framework/executor.py` (e.g. `match_template_on_image`), your local checkout is older than
the integration commit. Pull:

```bash
git pull --ff-only
```

## Native `mg-capture-template` returns 404

Observed defect. Use `mg-en-capture` instead.

## Native `mg-workflow-runner` reports "0 steps"

Observed in this environment on a valid JSON file. Use `mg-en-runner` as the canonical
runner — it supports the extended step types and gives English logs.

## Native `mg-autotest` config hardcodes a device serial

`mg_autotest/config.py` sets `DEVICE_SERIAL`. This project bypasses it by connecting via
`uiautomator2` directly in `framework/executor.py`.

## Logs

All logs live in `results/logs/`. When reporting issues, include:

- `results/logs/latest_pytest_report.md`
- `results/logs/latest_workflow_report.md`
- newest `results/logs/*.log`

`mg_autotest`'s own logger is set to `WARNING` in `framework/logger.py`, so its Chinese
INFO messages do not appear. If you need them for debugging, edit `framework/logger.py`
and change the `setLevel(logging.WARNING)` line to `DEBUG`.
