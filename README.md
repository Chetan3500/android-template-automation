# Android UI Automation Project

A Linux Mint Android UI automation project built on `uiautomator2` and the
`mg-autotest` JSON workflow schema.

## Requirements

- Linux Mint (Debian/Ubuntu family)
- Python 3.9+
- `uv` (venv + dependency manager)
- `adb` (Android Debug Bridge)
- Physical Android device with USB debugging enabled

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

Stop with `Ctrl+C`.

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
| `screenshot` | — | `filename`, `desc` |
| `screenrecord` | — | `filename`, `seconds`, `desc` |

### Running

```bash
mg-en-runner workflows/basic_navigation.json
mg-en-runner workflows/basic_navigation.json --continue
mg-en-runner workflows/basic_navigation.json --record
mg-en-runner workflows/basic_navigation.json --initenv
mg-en-runner --list
```

## Tests

```bash
./scripts/run_all_tests.sh
```

Writes `results/logs/latest_pytest_report.md` and per-test evidence screenshots.

## Reports and logs

- `results/logs/latest_workflow_report.md` — most recent workflow report
- `results/logs/latest_pytest_report.md` — most recent pytest report
- `results/logs/*.log` — English logs
- `results/screenshots/` — screenshots from `screenshot` steps and failures
- `results/recordings/` — MP4 recordings from `screenrecord` steps

## Project layout

```
mg-autotest-project/
├── config/settings.json
├── framework/
│   ├── logger.py
│   ├── executor.py
│   ├── runner.py
│   ├── cli.py
│   └── capture_server.py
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

- `mg-autotest` is Alpha. Native `mg-capture-template` was observed returning `404` on `/api/refresh_screenshot` in this environment; the English replacement is used instead.
- `mg-autotest`'s `config.py` hardcodes `DEVICE_SERIAL`. This project connects via `uiautomator2` directly.
- Template matching is resolution- and theme-sensitive. Capture templates on the exact screen state the workflow reaches.

## License

MIT — see `LICENSE`.
