# AnnaSeed · Semi-automatic seeding shell for Anna's Archive (BT preservation / magnet download & seed)

[![Release](docs/badges/release.svg)](https://github.com/Ningqifeng2026/AnnaSeed/releases)
[![Downloads](docs/badges/downloads.svg)](https://github.com/Ningqifeng2026/AnnaSeed/releases)
[![License](docs/badges/license.svg)](LICENSE)
[![Platform](docs/badges/platform.svg)](https://github.com/Ningqifeng2026/AnnaSeed/releases)
[![Stars](docs/badges/stars.svg)](https://github.com/Ningqifeng2026/AnnaSeed/stargazers)
[![Python](docs/badges/python.svg)](https://www.python.org/)
[![libtorrent](docs/badges/libtorrent.svg)](https://www.libtorrent.org/)

[Homepage](https://ningqifeng2026.github.io/AnnaSeed/) ｜ [Releases](https://github.com/Ningqifeng2026/AnnaSeed/releases) ｜ [简体中文](README.md) ｜ [Русский](README.ru.md) ｜ License [MIT](LICENSE)

A **purely local, single-exe, semi-automatic** little tool for the Anna's Archive seeding effort:

> Fetch ATor's `swarm_triage` data → build recommendations for your chosen strategy/budget → **you confirm the selection** → the embedded BT engine (libtorrent) downloads → seed long-term once complete.

No qBittorrent is bundled or required: the BT core is `libtorrent` (BSD-3) compiled in. The exe is about 37 MB (tray support pystray + Pillow + the full offline baseline included).

![AnnaSeed console: settings → selection → start seeding](docs/screenshot-main.png)

> More screenshots in `docs/`: [`screenshot-tasks.png`](docs/screenshot-tasks.png) (tasks), [`screenshot-net.png`](docs/screenshot-net.png) (network), [`screenshot-consent.png`](docs/screenshot-consent.png) (first-run consent).

## Language / localization

The app UI, CLI help, logs, error messages, data-source notices and the project docs are available in **简体中文 / English / Русский**.

- **Auto detection (default)**: the `lang` setting defaults to `auto`. On startup AnnaSeed reads `ANNASEED_LANG` / `LC_ALL` / `LC_MESSAGES` / `LANG`, then the Windows UI language (`GetUserDefaultUILanguage`), then macOS preferences (`AppleLocale` / `AppleLanguages`), then the Python `locale`. Chinese → `zh`, Russian → `ru`, anything else → `en`.
- **In-app switch**: the language selector in the console header (`auto` / `zh` / `en` / `ru`); saving reloads the page in the new language. Setting changes are stored in `settings.json` (`"lang"`).
- **Force a language without touching settings**: set `ANNASEED_LANG=en` (or `ru` / `zh`) — also affects `--help` output and CLI messages.
- Data-source labels (`Built-in baseline` / `Local cache` / `Online refresh`), warnings, strategy/scope/danger names and torrent states are all re-rendered server-side, so switching language does not re-download anything.
- Chinese remains the default fallback table; missing translations fall back to Chinese, then English.

## Quick start

1. Download `AnnaSeed.exe` from [Releases](https://github.com/Ningqifeng2026/AnnaSeed/releases) and run it (or `pip install -r requirements.txt` then `python app.py` from the source directory).
2. The local console opens in your browser (binds `127.0.0.1` only, random port).
3. On first run, read “4 things to know before you start” and accept the notice.
4. In **1 · Settings** choose: save path, disk budget, strategy, scope, upload/download limits, concurrent downloads, listen port → save.
5. In **2 · Selection** click “Generate recommendations” → review the list (all checked by default) → uncheck some → click “Start seeding selected”.
6. Watch **3 · My tasks**: queued / fetching metadata / downloading / seeding / abandoned.

To quit: “Quit” at the top right or tray icon → right click → “Quit AnnaSeed” (both save resume data before stopping the engine). Closing the black console window also exits, but may lose up to the last 60 seconds of resume data (rechecked on next start).

Closing the browser leaves the app running in the tray (expected). Launching the exe again does not open a second instance; it opens the console of the running one (Windows named mutex / macOS `flock` file lock + `runtime.json`).

### Command line

```
AnnaSeed.exe [--no-browser] [--autostart] [--port 8765] [--data-dir D:\AnnaSeed] [--version]
```

- `--autostart`: autostart mode (does not open the browser; the “Start at login” checkbox on the page writes to `HKCU\...\Run` on Windows, `~/Library/LaunchAgents/com.annaseed.launcher.plist` on macOS, effective at next login)
- `--port`: console port (default 0 = random)
- `--data-dir`: data directory (default `%LOCALAPPDATA%\AnnaSeed`; on macOS `~/Library/Application Support/AnnaSeed`)
- `--version`: print the version

### One-click landing prompt for AI agents

Don't want to click through it yourself? Copy a prompt from [`docs/agent-prompt.md`](docs/agent-prompt.md) into any command-capable AI agent (Aion CLI / Claude Code / Codex / Cursor). It downloads, verifies SHA-256, starts, configures and port-tests AnnaSeed, and **stops for your confirmation** at the consent notice, torrent selection, and firewall/router changes (prompts in 简体中文 / English / Русский).

[`AGENTS.md`](AGENTS.md) is the working guide for coding agents: architecture map, i18n/data/API invariants, known pitfalls, release flow.

### Community tutorials

- 📄 **[AnnaSeed.exe guide (by Echo)](docs/tutorials/annaseed-guide-echo.pdf)** — 5-page Chinese illustrated PDF: no qBittorrent / PBH needed, download links, run as administrator, first-run notice, save path / budget / strategy / scope / limits / concurrency / port, generate recommendations, start seeding, task states, how to quit. [Open in browser](https://ningqifeng2026.github.io/AnnaSeed/tutorials/annaseed-guide-echo.pdf) ｜ [View on GitHub](https://github.com/Ningqifeng2026/AnnaSeed/blob/main/docs/tutorials/annaseed-guide-echo.pdf)
- Collection notes and how to contribute: [`docs/tutorials/README.md`](docs/tutorials/README.md) (copyright belongs to the author; open an issue for edits or removal).

---

## v0.5.0

- **macOS support** (Windows behaviour unchanged): data dir `~/Library/Application Support/AnnaSeed`; autostart writes `~/Library/LaunchAgents/com.annaseed.launcher.plist`; single instance via `annaseed.lock` + `flock`; tray runs on the main thread (menu-bar icon, no Dock icon); folder picker uses the native `osascript` dialog; system language reads `AppleLocale` / `AppleLanguages`.
- New `build_mac.sh` (PyInstaller → `dist/AnnaSeed.app` + zip) and `.github/workflows/build-macos.yml` cloud build; `AnnaSeed.spec` is now cross-platform (macOS gets a `BUNDLE`); `requirements.txt` adds `pyobjc-framework-Cocoa` (darwin only); `build.ps1` builds from the spec.
- New `tests/test_platform.py` (17 offline tests): data dir, LaunchAgent plist, flock, osascript escaping, macOS language detection, CLI help rendering.
- `--data-dir` help is platform-aware; `app/buildInfo` returns the real `platform`; User-Agent `AnnaSeed/0.5`.
- Note: Release v0.5.0 ships `AnnaSeed-macOS-arm64.zip` (built by GitHub Actions on `macos-latest` / arm64 / Python 3.12: dependency install, 42 tests, packaging and ad-hoc signing all passed). The `.app` is built and tested in CI but **has not been run-verified on real hardware** — see “Known limitations”.

## v0.4.0

- Full **English and Russian localization**: web console, CLI (`--help`, errors), logs, tray menu, PBH compatibility logs, error/reason texts, data-source warnings.
- New `lang` setting (`auto` / `zh` / `en` / `ru`) with automatic system-language detection; language selector in the console header; `ANNASEED_LANG` environment override.
- Localized data layer: `DataStore` keeps machine-readable warning keys and renders them in the active language on demand; source labels, strategy/scope/danger names and torrent state names are localized.
- Trilingual GitHub Pages landing page (`docs/index.html`) with a language switcher.
- New `tests/test_i18n.py`: message-table parity/placeholder validation, no CJK left in en/ru tables, data-view localization, app language switching, and server-rendered HTML checks for zh/en/ru.
- `server_version` now reports the app version; User-Agent `AnnaSeed/0.4`.

## v0.3.1

- The data sources now try the Chinese mirror [`saveanna.org/data/swarm_triage.json`](https://saveanna.org/data/swarm_triage.json) first — a direct endpoint serving the full ATor JSON. On failure it still falls back to the other 10 mirrors and the built-in baseline.
- `saveanna.org` is a third-party Chinese mirror, not an official ATor site; AnnaSeed validates the JSON structure and row count but does not provide cryptographic verification.
- 11 online mirrors in total.

## v0.3.0

1. **Works offline on first launch**
   - The exe bundles the full ATor baseline data; recommendations can be generated with no cache and with GitHub / jsDelivr blocked.
   - Online refresh tries 10 data mirrors concurrently; on failure the cache or built-in baseline is kept and the UI clearly shows “offline available” plus the data timestamp.
2. **PeerBanHelper (PBH) compatibility**
   - Provides a qBittorrent WebUI API v2 compatible endpoint (default `127.0.0.1:18080`) that PBH's “qBittorrent” adapter can connect to.
   - Supports torrent sync, peer list, IP banning, tracker add/remove, global speed limits and listen port changes.
   - Loopback-only by default; tick “Allow LAN access” only if PBH runs on another machine, and change the default credentials immediately.
3. **More accurate network diagnostics**
   - Multiple fallback services for the public IP; a failed external port check now clearly says “third-party probe service unreachable” instead of making you think download/seeding is broken.

## v0.2.0

1. **System tray + single-instance mutex**
   - Tray icon (left click = open console; right click = open console / quit AnnaSeed); skipped automatically if `pystray` is unavailable.
   - Only one instance per data directory: launching the exe again prints “already running” and opens the console of the running instance (Windows named Mutex / macOS `flock` on `<data-dir>/annaseed.lock`; the running instance writes its URL to `<data-dir>/runtime.json`).
2. **One-click port reachability self-test** (button at the top-right of the network card)
   - Public IP: `api.ipify.org` → `ipv4.icanhazip.com` → `ifconfig.me/ip` → `api.ip.sb/ip` → `ipinfo.io/ip` → `myip.ipip.net` → `ip.3322.net`
   - External probe: check-host.net public `check-tcp` API, 4 external nodes TCP-connect to `<public IP>:<BT listen port>` → shows reachable/unreachable + per-node result + troubleshooting steps
   - Also: UPnP/NAT-PMP mapping result (`portmap_alert` / `portmap_error_alert`), listen state, inbound connection count (total + last 10 minutes)
   - **Note**: TCP only (UDP uses the same port and needs the same mapping); depends on check-host.net being reachable.
3. **Rescue log (local statistics, no reporting)**
   - Each task records `seeders_at_add`; after every data refresh `live_seeders` / `danger` are compared
   - Rules: `danger` was critical/endangered and `live_seeders` is higher than at add time with a better grade → **left the danger tier**; grade reaches `healthy` (>5 seeders) → **rescued (healthy)**
   - A “4 · Rescue log” card + summary counters (left danger tier N / rescued M); a drop in seeders does **not** revoke a badge
   - Data updates every 2 hours, so entries appear after the next refresh (or click “Refresh data”)

---

## What it actually does

```
swarm_triage.json (ATor data branch, updated every 2 hours)
        │  DataStore: concurrent multi-mirror refresh + local cache + exe-bundled offline baseline
        ▼
selector.py: filter (skip dead / expired / metadata torrents / already queued) → 5 strategies → fill within budget
        ▼
webui.py: local page (127.0.0.1) — settings / recommendations (user confirms) / tasks / network / log
        ▼
app.py: scheduler (concurrency, metadata timeout, retry), state.json, resume/<btih>.bin
        ▼
engine.py: libtorrent session (DHT / LSD / UPnP / NAT-PMP / rate limits / no seeding ratio cap)
```

### Selection (`selector.py`, ported from ATor `seed-picker.js`)

- **Dead torrents are never selected** (`danger == dead`): 0 seeders means no data source, so a magnet cannot download. Dead torrents can only be rescued by cloud-offline download or the original holder coming back online.
- Scope: `critical only (1–2 seeders)` (default) or `critical + barely (1–5)`.
- Strategies (all greedy-fill the budget):

| key | name | meaning |
|---|---|---|
| `mixed-rescue` | Mixed | a bit of critical / barely, sorted inside each pool by “few seeders, many leechers, good trend” |
| `danger-first` | Most endangered first | by danger tier, then by swarm sort key |
| `anna-formula` | Anna score | by `anna_score` from the data (lower is better) |
| `smallest-first` | Smallest first | fits the most torrents into the budget (best when hands are few) |
| `biggest-impact` | Biggest impact | the largest torrents among the most endangered |

Sort key: `live_seeders + 0.3 * live_leechers + trend bonus` (same as ATor; the original random jitter is removed so results are reproducible).

### Disk & budget

- Budget = sum of `data_size_gb` over all queued + active tasks; recommendations use “remaining = budget − allocated”.
- Save path is recorded per task in `state.json` (changing it mid-run only affects new tasks).
- To free space from several tasks, “Remove” them one by one (there is a “also delete downloaded files” toggle on the page).

### Seeding & connectivity

- Seeding has **no ratio / time limit**; it keeps going after download completes.
- The engine raises `active_seeds` and other queue limits to 1,000,000 (libtorrent's default `active_seeds=5` would cap seeding at 5 tasks).
- The network card shows: BT listen port, external IP, **inbound connection count**. No inbound connections for a long time → usually double NAT / firewall; map that TCP/UDP port to this machine on your router.
- Defaults: upload limit 1024 KB/s, no download limit, 2 concurrent downloads; a torrent is abandoned if metadata makes no progress for 20 minutes (you can “Retry” later).

### Data

- Source: ATor's `data` branch `swarm_triage.json`; the Chinese mirror `saveanna.org` is tried first, concurrently with raw.githubusercontent.com, several jsDelivr nodes and GitHub mirrors — the first valid response wins.
- `saveanna.org` serves the full ATor JSON directly; measured 25,386–25,520 rows with compatible fields. It is a third-party Chinese mirror, not an official ATor site, and provides no signature or license. AnnaSeed only checks JSON structure and row count; no cryptographic verification is possible. The site is behind Cloudflare, so speed varies by network; failures fall back automatically.
- The exe bundles the full offline baseline (25,520 rows); with no cache and all online sources failing, recommendations are generated from the baseline.
- Data older than 2 hours (or missing) triggers a background refresh; “Refresh data” at the top right does it manually. Offline shows “offline available” + baseline time and never treats cache/baseline as a fatal error.
- After loading, the data is trimmed to the 15 fields needed by the UI and selector.
- To update data manually, put `swarm_triage.json` into `<data-dir>\cache\swarm_triage.json`.

### PeerBanHelper (PBH) connection

AnnaSeed does not call qBittorrent, but ships a **qBittorrent WebUI API v2 compatible service**, so PBH's “qBittorrent” adapter can connect to it.

1. Open the “Network” card on the AnnaSeed page and confirm the PBH-compatible service is running.
2. In PBH choose the “qBittorrent” downloader and set the URL to `http://127.0.0.1:18080` (use whatever the page shows).
3. Default username/password are both `annaseed`; if PBH runs on another machine, tick “Allow LAN access” in AnnaSeed, change to a strong password, and replace `127.0.0.1` with the LAN IP of the AnnaSeed machine.
4. Save and test the connection; PBH syncs torrents and can ban through the WebUI API.

> Security note: loopback only by default. Before enabling LAN access, change the default password and make sure the firewall only allows trusted devices to reach the port.

### State files (`%LOCALAPPDATA%\AnnaSeed\`; on macOS `~/Library/Application Support/AnnaSeed/`)

| file | contents |
|---|---|
| `settings.json` | settings (including the consent flag and `lang`) |
| `state.json` | task list (btih / name / size / danger / magnet / save path / phase / reason) |
| `resume\<btih>.bin` | libtorrent resume data (used to resume on start/restart without rechecking; flushed every 60 s and on exit) |
| `cache\swarm_triage.json` | torrent list cache |
| `runtime.json` | console URL of the running instance (used by a second exe to open the existing page; removed on clean exit) |

---

## Run from source / build

```powershell
# Requirements: Windows 64-bit + Python 3.12 (x64)
pip install libtorrent              # 2.1.3, cp312 win_amd64 wheel on PyPI (BSD-3)
python app.py                      # run directly
python app.py --no-browser --port 8765 --data-dir D:\AnnaSeed

# Build the exe (output: dist\AnnaSeed.exe, ~37 MB — includes libtorrent + pystray + Pillow + offline baseline)
pip install pyinstaller
python -m PyInstaller --noconfirm --clean --onefile --console --name AnnaSeed --hidden-import libtorrent --hidden-import pystray._win32 --add-data "data;data" app.py
# or .\build.ps1
```

Build notes:
- `libtorrent` is a single `.pyd`, picked up by PyInstaller automatically; if a version change gives `ModuleNotFoundError: libtorrent`, add `--collect-all libtorrent`.
- `tkinter` is used for the “Browse…” folder dialog (PyInstaller bundles tcl/tk automatically).

### macOS

```bash
# Requirements: macOS 12+ with Python 3.12 (python.org installer or Homebrew) + Xcode Command Line Tools
pip install -r requirements.txt      # pulls pyobjc-framework-Cocoa automatically (pystray's menu-bar backend)
python3 app.py                       # run directly: a menu-bar tray icon appears and the browser opens the console

# Build the .app (must run on a Mac; PyInstaller cannot cross-compile)
bash build_mac.sh                    # outputs dist/AnnaSeed.app + dist/AnnaSeed-macOS-<arch>.zip
```

macOS notes:
- Data dir is `~/Library/Application Support/AnnaSeed/`; autostart writes `~/Library/LaunchAgents/com.annaseed.launcher.plist` (effective at next login).
- Single instance uses `annaseed.lock` in the data dir with `flock` (released by the kernel on exit/crash).
- Tray: pystray's macOS backend requires `icon.run()` on the main thread, so the tick loop runs in a background thread; the menu-bar icon is the tray and there is no Dock icon (`LSUIElement`).
- The folder picker uses `osascript`'s native `choose folder` (Tk must create windows on the main thread on macOS and would crash from the request thread).
- Unsigned / not notarized: first launch via right-click `AnnaSeed.app` → Open, or `xattr -cr /Applications/AnnaSeed.app`; if macOS says it is “damaged”, run `xattr -dr com.apple.quarantine AnnaSeed.app`.
- Intel (x86_64) and Apple Silicon (arm64) builds are separate; one build does not run on the other architecture.
- You can also build in the cloud with the `build-macos` GitHub Actions workflow (Actions → build-macos → Run workflow; the zip lands in Artifacts — the `AnnaSeed-macOS-arm64.zip` attached to Release v0.5.0 came from this workflow).

### Layout

```
annaseed/
├─ app.py           main program: settings/state, scheduler, tick loop, autostart, single instance, rescue stats, CLI
├─ engine.py        libtorrent wrapper: add/state/resume/limits/inbound counter/UPnP state
├─ selector.py      swarm_triage multi-mirror fetch, cache, built-in baseline + 5 selection strategies
├─ netcheck.py      port reachability self-test (public IP + check-host.net external TCP probe)
├─ qbapi.py         qBittorrent WebUI API v2 compatible service for PeerBanHelper
├─ tray.py          system tray (pystray + Pillow)
├─ webui.py         local HTTP server + single-page UI (HTML/CSS/JS embedded)
├─ i18n.py          zh/en/ru message tables, language detection, data-view localization, table validation
├─ data/swarm_triage.baseline.json.gz  full offline data baseline bundled in the exe
├─ tests/
│   ├─ fixtures/swarm_triage.sample.json  offline fixture (1/8 deterministic sample of real swarm_triage, 3194 rows)
│   ├─ test_selector.py   fixture-driven 5-strategy test (offline, any cwd)
│   ├─ test_offline.py    offline + empty cache: built-in baseline and recommendations (offline)
│   ├─ test_qbapi.py      PBH/qBittorrent API login, sync, ban, settings (offline)
│   ├─ test_i18n.py       message tables, data-view localization, language switching, rendered HTML (offline)
│   ├─ test_api.py        end-to-end against a running console: consent→settings→recommend→start→remove
│   ├─ test_restart.py    resume after restart
│   ├─ test_rescue.py     rescue statistics logic (fake seeder changes, no network)
│   ├─ test_platform.py   macOS / Windows / Linux adaptation (data dir, autostart plist, file lock, osascript; offline)
│   └─ test_port_open.py  positive port-reachability check (local listener + external probe)
├─ docs/            screenshots + GitHub Pages homepage (index.html, trilingual) + social preview + tutorials/ community guides + badges/ self-hosted badges
├─ tools/make_badges.py  generate docs/badges/*.svg (release/downloads/stars from the GitHub API; run at release time, also refreshed daily by `.github/workflows/badges.yml`)
├─ .github/workflows/build-macos.yml  cloud macOS build (manual or on v* tags)
├─ .gitignore
├─ LICENSE         MIT
├─ CHANGELOG.md
├─ build.ps1       Windows build script
├─ build_mac.sh    macOS build script (produces AnnaSeed.app)
├─ requirements.txt
├─ README.md / README.en.md / README.ru.md
```

> `dist/`, `build/` and `cache/` are in `.gitignore`; the exe is distributed only through Releases.

### Running tests

```powershell
python tests/test_selector.py                        # offline
python tests/test_rescue.py                          # offline
python -m unittest tests.test_offline tests.test_qbapi tests.test_i18n -v  # offline baseline + PBH API + i18n
python -m unittest discover -s tests -v               # all automated tests
python tests/test_api.py http://127.0.0.1:8765         # start the console first (use the actual port)
python tests/test_restart.py http://127.0.0.1:8765 phase1   # then phase2
```

### Verified (2026-12-28, Windows / Python 3.12 / libtorrent 2.1.3)

- `test_selector.py`: all 5 strategies × 2 scopes pass; `exclude` works.
- `test_api.py` (dev + exe): refuses to start without consent; settings/recommend/start/remove/quit end-to-end passes; a real magnet fetched metadata in 3 s and reached 66%.
- `test_restart.py`: exit → restart → resumes from `resume`, progress preserved.
- JS syntax check (`node --check`) passes; page element ids match JS references.
- v0.2 exe: tray log “tray icon shown”; second exe on the same data dir exits immediately printing “already running” + console URL; `/api/quit` stops tray, saves resume, removes `runtime.json`; `POST /api/port_test` returns in 4.5 s; `test_rescue.py` passes.
- `test_offline.py`: empty cache + all network forced to fail → 25,520-row baseline loaded, recommendations work, failed refresh keeps the offline-available state.
- `test_qbapi.py`: qBittorrent API identity, login/cookie, torrent/peer sync, ban, preferences and tracker operations all pass.
- v0.3.0 exe with an invalid proxy (fully offline): baseline loads, recommendations work, PBH service starts, version / buildInfo / login / torrents endpoints respond.
- v0.4.0 (v0.4.0 exe, 37,366,147 bytes, SHA-256 `5a284f10a01ca46901264b58ab1426306456d3d48fd65d62edde7d6532c9eca2`): `tests/test_i18n.py` passes (247 keys × 3 languages, placeholder parity, no CJK in en/ru, rendered zh/en/ru pages, language switching); exe `--help` verified in en/ru/zh (UTF-8 when piped, Cyrillic/Chinese intact); `--version` prints `0.4.0`; built-exe smoke test 24/24: `ANNASEED_LANG=en` start → English title/`<html lang>`/I18N with no CJK in the body; `/api/state` reports `lang=en` with English strategies/scopes/source; switching to `lang=ru` returns `lang_changed=true` and a Russian page; `/api/start` without consent returns a Russian error; PBH-compatible version/login/torrents endpoints work; switching back to `zh` restores Chinese; `/api/quit` exits cleanly and removes `runtime.json`.
- Note: argparse's own built-in labels (`usage:`, `options:`, `-h, --help`) come from Python's gettext and follow the OS locale, not `ANNASEED_LANG`; all AnnaSeed strings (description, every option help) are localized.
- v0.5.0 (`dist\AnnaSeed.exe`, 37,389,141 bytes, SHA-256 `633a5b9bb580e3e7b4facd6155a303daf64ec3318494fe8ad6dd019b9b0850ef`, built from the cross-platform `AnnaSeed.spec`): `python -m unittest discover -s tests` → 42 tests pass (2 flock tests skipped on Windows as expected); `tests/test_platform.py` 17 tests (macOS data dir, LaunchAgent plist payload/write/remove, `autostart_argv`, `flock` lock, `osascript` quoting/cancel, `AppleLocale`/`AppleLanguages` detection, trilingual `--data-dir` help); exe `--version` prints `0.5.0`; smoke test: `/api/state` returns `version=0.5.0`, `lang=zh`, `/api/v2/app/buildInfo` returns `platform=Windows`. **Not verified on a real Mac / `.app`** (see below).

**Not verified / known limitations**

- The PBH compatibility layer passed API and packaged-exe smoke tests against the qBittorrent WebUI API v2 contract, but has not been tested end-to-end inside the real PBH GUI.
- **The positive “reachable” port result was never observed in a real environment**: this machine is behind NAT, and `test_port_open.py` timed out from external nodes even with a local listener. The code path (0/4 unreachable) is tested; the reachable display logic was only code-reviewed.
- Inbound connection counting relies on `incoming_connection_alert` and has not been confirmed to increase in a publicly reachable environment.
- Single-instance lock: Windows named mutex, macOS `flock`; Linux is not specifically verified. The tray icon does not appear in non-desktop sessions (services).
- **macOS is built in CI but has not been run-verified on real hardware**: the `build-macos` workflow passed on GitHub's macOS runner (`macos-latest` = Apple Silicon / arm64, Python 3.12): install deps (`libtorrent` and `pyobjc-framework-Cocoa` both ship arm64 wheels) → 42 tests → `build_mac.sh` → `AnnaSeed.app` (`LSUIElement=true`, `CFBundleShortVersionString=0.5.0`, ad-hoc signed). However the menu-bar icon, LaunchAgent autostart, the `osascript` folder picker and the Gatekeeper first-launch flow have **never been clicked through on a real Mac**; watch those on first run. No Intel (x86_64) build is provided — build one on an Intel Mac with `bash build_mac.sh`.
- Closing the browser leaves the exe running (expected; quit via tray or the top-right button).
- With 2 concurrent downloads, a torrent with only 1–2 seeders may stall at 99.x% (the source is offline); it does not time out (metadata already obtained) — decide yourself whether to remove it.
- The rescue log depends on ATor data refreshing every 2 hours; `live_seeders` is a tracker/DHT observation at scrape time and may differ slightly from what this machine sees.
- The port self-test depends on the third-party check-host.net; when it is unreachable the test returns an error (seeding is unaffected).
- No code signing: Windows SmartScreen may warn “unknown publisher”; macOS Gatekeeper blocks an unsigned app on first launch (right-click → Open, or `xattr -cr AnnaSeed.app`).

---

## FAQ

**What is AnnaSeed? How is it different from qBittorrent?**
AnnaSeed is a dedicated “recommend → confirm → download → seed long-term” shell for the Anna's Archive seeding effort (ATor): it picks endangered torrents with 1–5 seeders from ATor's `swarm_triage` data and fills your disk budget, so you only tick and confirm. qBittorrent is a general downloader where you must find torrents and judge what to preserve yourself; AnnaSeed does not need qBittorrent installed (libtorrent is embedded).

**What is seeding?**
After a download completes, you keep uploading pieces to other downloaders. Downloading without seeding leaves the resource with only 1–2 sources; continuous seeding lets endangered torrents recover (≥6 seeders is healthy).

**Why are there no “dead” torrents in the list?**
Dead torrents (0 seeders) have no data source and cannot download; they can only come back if the original holder returns or via cloud-offline download. The tool therefore always excludes them and offers only 1–5-seeder torrents that can be rescued.

**How long should I seed? Is there a ratio cap?**
No ratio or time limit — it seeds after download completes. Closing the browser leaves the app in the tray; resume data is saved on exit and restored on next start.

**The port test says unreachable / I always have 0 inbound connections — what now?**
Usually double NAT or a firewall: map the BT listen port (default 6881, TCP+UDP) to this machine on your router, or make sure UPnP/NAT-PMP is enabled. The network card shows UPnP state and the inbound count.

**The network is fully blocked / GitHub and jsDelivr are blocked — does it still work?**
Yes. Since v0.3.0 the exe bundles the full ATor baseline, so recommendations work on first launch even with an empty cache; it refreshes automatically once online. For a fully manual update, put `swarm_triage.json` into the data dir's `cache/` subfolder and start.

**Which addresses does it contact?**
Only ATor data mirrors (raw.githubusercontent.com, jsDelivr and mirrors), trackers/peers in your BT network, and the public-IP services and check-host.net used by the port self-test. The PBH-compatible port binds loopback only (unless LAN mode is enabled). No telemetry whatsoever.

**Does it support macOS?**
Yes, the code is adapted: the data dir is `~/Library/Application Support/AnnaSeed/`, autostart writes `~/Library/LaunchAgents/com.annaseed.launcher.plist`, the tray lives in the menu bar (main thread), the folder picker uses the native `osascript` dialog, and single-instance uses `flock`. Release v0.5.0 ships `AnnaSeed-macOS-arm64.zip` (Apple Silicon; built by GitHub Actions on a macOS runner, unsigned — first open via right-click → Open, or `xattr -cr AnnaSeed.app`). Intel Macs: build it yourself with `bash build_mac.sh`, or run `pip install -r requirements.txt && python3 app.py` directly. The `.app` is built and tested in CI but not yet run-verified on real hardware; see “Not verified / known limitations”.

**How do I completely uninstall?**
Delete the exe and `%LOCALAPPDATA%\AnnaSeed` (data, resume, cache live there). If you enabled autostart, remove the `AnnaSeed` entry in Task Manager → Startup or `HKCU\...\Run`.
On macOS: delete `AnnaSeed.app` and `~/Library/Application Support/AnnaSeed`; if autostart was enabled, delete `~/Library/LaunchAgents/com.annaseed.launcher.plist`.

**How is this related to Anna's Archive official / ATor?**
Unofficial third-party community tool; it only reads ATor's publicly published `swarm_triage.json`. It bundles no torrents and hosts no content.

**How do I switch the UI language?**
The selector in the console header (auto / 中文 / English / Русский). `auto` follows your system language (Chinese → zh, Russian → ru, everything else → en). To force a language for CLI and app, set the environment variable `ANNASEED_LANG=en` (or `ru`, `zh`).

---

## Security & legal notice (please read)

- **Seeding = uploading / distributing.** Most Anna's Archive torrents are copyrighted works; depending on your jurisdiction this may infringe copyright or be a criminal offence, and you may receive ISP warnings or face lawsuits. This tool bundles no torrents and hosts no content; whether to participate and the consequences are entirely up to you.
- Purely local: no telemetry; only ATor data addresses and peers/trackers in your BT network are contacted.
- The console binds `127.0.0.1` only and has no authentication (other local processes can call its API); do not use it on a multi-user machine. The PBH-compatible service also binds loopback by default; LAN mode uses its own username/password.
- No code signing (see above).
- Data copyright belongs to the ATor data providers; this tool does not reuse ATor front-end code (the ATor repo currently has no LICENSE file) and only reads its publicly published `swarm_triage.json`.
- This repository is open source under the **MIT License**, see [LICENSE](LICENSE); keep the copyright and license notice when redistributing or modifying.
