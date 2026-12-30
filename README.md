# Android UI Automation Project

A Linux Mint Android UI automation project built on `uiautomator2` with delegation to
`mg-autotest` for image matching, waiting, clicking and popup watchers.

## Requirements

- Linux Mint (Debian/Ubuntu family)
- Python 3.9+
- `uv` — venv + dependency manager
- `adb` — Android Debug Bridge
- Physical Android device with USB debugging enabled and authorization accepted

Do not modify the system Python. The project uses `.venv/` created by `uv`.

## Installation

```bash
git clone https://github.com/Chetan3500/android-template-automation.git
cd android-template-automation
chmod +x scripts/*.sh
./scripts/setup.sh
```

`setup.sh` creates `.venv/`, installs dependencies, installs the `mg-en-*` entry points
from `pyproject.toml`, verifies imports, and runs `uiautomator2 init` on the device.

## Custom CLI commands

Available after `source .venv/bin/activate` (or via `.venv/bin/mg-en-*`):

| Command | Purpose |
|---|---|
| `mg-en-runner` | Execute a JSON workflow |
| `mg-en-capture` | Start the English template capture server on `127.0.0.1:18989` |
| `mg-en-device` | Device connectivity check (ADB + uiautomator2) |
| `mg-en-shot` | Capture a screenshot to `results/screenshots/` |
| `mg-en-check` | Full environment + custom-command check |

## Template capture

```bash
mg-en-capture
```

Open `http://127.0.0.1:18989` in Brave (or any browser):

1. Keep the Android screen **on and unlocked**.
2. Click **Refresh Screenshot**.
3. Drag to select a UI region.
4. Enter a name (e.g. `search_field`).
5. Click **Save Template** → saves to `templates/application/<name>.png`.
6. Use **Test Match** and **Click Matched** to verify.

Templates are saved only to `templates/application/`. There is no duplicate copy in
`templates/` — that was removed during integration.

Stop the server with `Ctrl+C`.

## Workflows

Workflows live in `workflows/*.json`. Each is a JSON object with a `steps` array.

### Supported step types

| Type | Required | Optional |
|---|---|---|
| `wait` | `seconds` | `desc` |
| `back` | — | `desc` |
| `home` | — | `desc` |
| `launch_app` | `package` | `stop_first`, `wait_seconds`, `desc` |
| `click` | `template` | `threshold`, `timeout`, `offsetX`, `offsetY`, `desc` |
| `long_click` | `template` | `threshold`, `timeout`, `offsetX`, `offsetY`, `duration`, `desc` |
| `text` | `text` | `template`, `threshold`, `timeout`, `desc` |
| `swipe` | `sx`, `sy`, `ex`, `ey` | `duration`, `desc` |
| `wait_image` | `template` | `threshold`, `timeout`, `desc` |
| `wait_image_gone` | `template` | `threshold`, `timeout`, `desc` |
| `click_if_exists` | `template` | `threshold`, `timeout`, `desc` |
| `click_coord` | `x`, `y` | `desc` |
| `screenshot` | — | `filename`, `desc` |
| `screenrecord` | — | `filename`, `seconds`, `desc` |

Every step also accepts `enabled` (default `true`) and `desc`.

### Running

```bash
mg-en-runner workflows/basic_navigation.json
mg-en-runner workflows/basic_navigation.json --continue
mg-en-runner workflows/basic_navigation.json --record
mg-en-runner workflows/basic_navigation.json --initenv
mg-en-runner workflows/basic_navigation.json --no-watchers
mg-en-runner --list
```

### Demo workflows

- `basic_navigation.json` — launch app + back + screenshot (no templates needed)
- `text_input.json` — click template + text entry + screenshot (needs `search_field.png`)
- `scrolling.json` — swipes + screenshot
- `launch_app.json`, `home_verify.json` — minimal single-action demos
- `wait_image_demo.json` — `wait_image` step
- `click_if_exists_demo.json` — `click_if_exists` step
- `coordinate_click_demo.json` — `click_coord` step
- `recovery_demo.json` — back/back/home sequence used as a recovery target

## Integration with `mg-autotest`

All core automation primitives are delegated through a single adapter module,
`framework/library_adapter.py`:

| Operation | Library API |
|---|---|
| Image match | `mg_autotest.core.image_matcher.find_image` |
| Click on template | `find_and_click` |
| Wait for image | `wait_for_image`, `wait_for_image_gone` |
| Click if exists | `click_if_exists` |
| Popup watchers | `mg_autotest.core.watchers.setup_watchers` |
| Click by coordinate | direct `device.click` (avoids the library helper's Chinese INFO log) |

Custom code retains:

- English template capture server
- English logging and Markdown/JSON reports
- Extended step types not in the native schema
- Recovery workflow orchestration (disabled by default)
- Custom MP4 recording via `adb screenrecord`
- Device auto-detection (library `config.py` hardcodes a device serial)

`mg-autotest`'s own logger is set to `WARNING` in `framework/logger.py`, so its Chinese
INFO messages do not appear in this project's logs.

## Popup watchers

Registered automatically at runner start via
`mg_autotest.core.watchers.setup_watchers(d, custom_rules={...})`. Dismiss texts come from
`config/settings.json`:

```json
"popups": {
  "dismiss_texts": ["Allow", "While using the app", "OK", "Got it", "Close", "Skip", "Accept", "Continue"]
}
```

Important behavior:

- Watchers match visible **text** via uiautomator2's XPath rules. They do not match icon-only buttons.
- Watchers fire around device operations (tap, swipe, query), not on a wall-clock timer.
  During a `wait` step no watcher runs.
- For icon-only popups, use a `click_if_exists` step with an image template.
- Disable with `mg-en-runner --no-watchers`.

## Recovery workflow (optional)

Enable in `config/settings.json`:

```json
"recovery": {
  "enabled": true,
  "workflow": "workflows/recovery_demo.json",
  "expect_image": "settings_home.png"
}
```

On step failure the runner:

1. Executes the configured recovery workflow.
2. Verifies `expect_image` (if set) with `find_image`.
3. Retries the failed step once.

Then continues or fails per `--continue`. **One recovery attempt per run — no loops.**

`framework/recovery.py` is loaded by `framework/runner.py` but does nothing unless
`recovery.enabled` is `true`.

## Tests

```bash
./scripts/run_all_tests.sh
```

- `tests/test_adapter.py` — unit tests for `framework/library_adapter.py` (no device needed)
- `tests/test_launch.py`, `test_navigation.py`, `test_scrolling.py`, `test_search.py` — device tests
- `test_search.py` skips if `search_field.png` has not been captured locally

Writes `results/logs/latest_pytest_report.md` and per-test evidence screenshots.

## Reports and logs

- `results/logs/latest_workflow_report.md` — most recent workflow report
- `results/logs/latest_pytest_report.md` — most recent pytest report
- `results/logs/*.log` — English logs
- `results/screenshots/` — screenshots from `screenshot` steps and failures
- `results/recordings/` — MP4 recordings from `screenrecord` steps

## Project layout

```
android-template-automation/
├── config/settings.json
├── framework/
│   ├── logger.py            # English logging; sets mg_autotest logger to WARNING
│   ├── library_adapter.py   # single delegation point to mg_autotest.core.*
│   ├── executor.py          # step dispatch
│   ├── runner.py            # JSON workflow runner; watcher + recovery integration
│   ├── recovery.py          # optional recovery workflow orchestration
│   ├── cli.py               # entry-point glue for mg-en-device / mg-en-shot / mg-en-check
│   └── capture_server.py    # English template capture web UI
├── templates/{common,application}/
├── workflows/
├── scripts/
├── tests/
├── results/{screenshots,recordings,logs}/
├── pyproject.toml
├── README.md
├── LICENSE
├── TROUBLESHOOTING.md
└── .gitignore
```

## Known limitations

- `mg-autotest` is Alpha. Native `mg-capture-template` was observed returning 404 on
  `/api/refresh_screenshot` in this environment; the English capture server is used instead.
- `mg-autotest`'s `config.py` hardcodes `DEVICE_SERIAL`. This project connects via
  `uiautomator2` directly.
- Native `mg-workflow-runner` was observed loading a valid JSON as "0 steps" in one run.
  The custom runner (`mg-en-runner`) is canonical for this project.
- Template matching is resolution- and theme-sensitive. Capture templates on the exact
  screen state the workflow reaches.
- Recording: `screenrecord` produces MP4 via ADB. Native `mg-autotest --record` produces
  GIF. Both exist; they are not interchangeable.
- Watchers do not fire during `wait` steps or for icon-only popups.

## License

MIT — see `LICENSE`.
