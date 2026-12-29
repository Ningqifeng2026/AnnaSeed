# AnnaSeed · Anna's Archive 半自动做种壳（BT 保种 / 磁力下载做种）

[![Release](docs/badges/release.svg)](https://github.com/Ningqifeng2026/AnnaSeed/releases)
[![Downloads](docs/badges/downloads.svg)](https://github.com/Ningqifeng2026/AnnaSeed/releases)
[![License](docs/badges/license.svg)](LICENSE)
[![Platform](docs/badges/platform.svg)](https://github.com/Ningqifeng2026/AnnaSeed/releases)
[![Stars](docs/badges/stars.svg)](https://github.com/Ningqifeng2026/AnnaSeed/stargazers)
[![Python](docs/badges/python.svg)](https://www.python.org/)
[![libtorrent](docs/badges/libtorrent.svg)](https://www.libtorrent.org/)

[项目主页](https://ningqifeng2026.github.io/AnnaSeed/) ｜ [下载 Releases](https://github.com/Ningqifeng2026/AnnaSeed/releases) ｜ **简体中文** ｜ [English](README.en.md) ｜ [Русский](README.ru.md) ｜ 许可证 [MIT](LICENSE)

给 Anna's Archive 做种项目做的一个 **纯本地、单 exe、半自动** 的小工具：

> 拉取 ATor 的 `swarm_triage` 数据 → 按你选的方案/预算生成推荐 → **你勾选确认** → 内置 BT 引擎（libtorrent）下载 → 完成后长期做种。

不打包 qBittorrent，也不依赖它：BT 内核直接内嵌 `libtorrent`（BSD-3），exe 约 37 MB（含托盘依赖 pystray + Pillow + 完整离线基线）。

![AnnaSeed 控制台：设置 → 选种 → 开始做种](docs/screenshot-main.png)

> 更多截图见 `docs/`： [`screenshot-tasks.png`](docs/screenshot-tasks.png)（任务面板）、[`screenshot-net.png`](docs/screenshot-net.png)（网络状态）、[`screenshot-consent.png`](docs/screenshot-consent.png)（首次知情同意）。

## 界面语言 / Language

界面、CLI 帮助、日志、报错、数据源提示和文档都支持 **简体中文 / English / Русский**。

- **自动检测（默认）**：`lang` 设置默认 `auto`。启动时依次读取 `ANNASEED_LANG` / `LC_ALL` / `LC_MESSAGES` / `LANG`、Windows 界面语言（`GetUserDefaultUILanguage`）、macOS 系统偏好（`AppleLocale` / `AppleLanguages`）、Python `locale`；中文→`zh`，俄语→`ru`，其它→`en`。
- **界面内切换**：控制台右上角的语言选择框（`auto` / `zh` / `en` / `ru`），保存后页面自动以新语言重载，写入 `settings.json` 的 `"lang"`。
- **不改设置强制指定语言**：设置环境变量 `ANNASEED_LANG=en`（或 `ru` / `zh`），同时影响 `--help` 和 CLI 提示。
- 数据来源（内置基线 / 本地缓存 / 在线刷新）、警告、策略/范围/危险等级名称和任务状态都由服务端按当前语言渲染，切换语言不会重新下载数据。
- 中文是默认与兜底语言；缺失翻译时回退中文，再回退英文。

## 快速开始

1. 到 [Releases](https://github.com/Ningqifeng2026/AnnaSeed/releases) 下载 `AnnaSeed.exe` 直接运行（或在源码目录 `pip install -r requirements.txt` 后 `python app.py`）。
2. 浏览器会自动打开本地控制台（只监听 `127.0.0.1`，随机端口）。
3. 首次运行先读「开始之前，请先看这 4 件事」，点同意。
4. 在 **1 · 设置** 里选好：保存位置、空间预算、选种方案、选种范围、上传/下载限速、并发下载数、监听端口 → 保存设置。
5. 在 **2 · 选种** 点「生成推荐列表」→ 看列表（默认全选）→ 可取消勾选 → 点「开始做种选中项」。
6. 在 **3 · 我的任务** 里看状态：排队中 / 获取元数据 / 下载中 / 做种中 / 已放弃。

关闭方式：点右上角「退出程序」或系统托盘图标右键「退出 AnnaSeed」（都会先保存断点再停引擎）。直接关掉黑色控制台窗口也能退出，但最多会丢掉最近 60 秒的断点（下次启动会重新校验已下载的部分）。

浏览器关掉后程序仍在托盘里跑（正常现象）；再次双击 exe 不会开第二个实例，而是直接打开已经在跑的那个控制台（Windows 命名互斥锁 / macOS 文件锁 `flock` + `runtime.json`）。

### 命令行参数

```
AnnaSeed.exe [--no-browser] [--autostart] [--port 8765] [--data-dir D:\AnnaSeed] [--version]
```

- `--autostart`：开机自启模式（不自动打开浏览器；可在页面上勾选「开机自启」，Windows 写入 `HKCU\...\Run`，macOS 写入 `~/Library/LaunchAgents/com.annaseed.launcher.plist`，下次登录生效）
- `--port`：指定控制台端口（默认 0 = 随机）
- `--data-dir`：数据目录（默认 `%LOCALAPPDATA%\AnnaSeed`；macOS 为 `~/Library/Application Support/AnnaSeed`）
- `--version`：打印版本号
- 帮助文本与 CLI 提示会跟随系统语言（或 `ANNASEED_LANG`）显示中文 / English / Русский

### 给 AI Agent 的一键落地 Prompt

不想自己点？把 [`docs/agent-prompt.md`](docs/agent-prompt.md) 里的 Prompt 整段复制给能执行命令的 AI Agent（Aion CLI / Claude Code / Codex / Cursor 等），它会完成下载、SHA-256 校验、启动、配置、端口体检，并在**使用须知同意、选种确认、改防火墙/路由器**处停下等你确认（中 / English / Русский 三版 Prompt 都在里面）。

仓库根目录的 [`AGENTS.md`](AGENTS.md) 是给编程 Agent 的工作指南：架构地图、i18n/数据/API 不变量、已知坑、发版流程。

### 社区教程

- 📄 **[AnnaSeed.exe 使用教程（作者：Echo）](docs/tutorials/annaseed-guide-echo.pdf)** — 5 页中文图文 PDF：免装 qBittorrent / PBH、下载地址、管理员运行、首次须知、保存位置与预算等设置、生成推荐、开始做种、任务状态与退出。[浏览器打开](https://ningqifeng2026.github.io/AnnaSeed/tutorials/annaseed-guide-echo.pdf) ｜ [GitHub 查看](https://github.com/Ningqifeng2026/AnnaSeed/blob/main/docs/tutorials/annaseed-guide-echo.pdf)
- 收录说明与投稿方式见 [`docs/tutorials/README.md`](docs/tutorials/README.md)（版权归原作者；想修改或下架请开 issue）。

---

## v0.5.0

- **macOS 适配**（Windows 行为不变）：数据目录 `~/Library/Application Support/AnnaSeed`；开机自启写 `~/Library/LaunchAgents/com.annaseed.launcher.plist`；单实例用 `annaseed.lock` + `flock`；托盘在主线程跑（菜单栏图标，无 Dock 图标）；文件夹选择框走 `osascript` 原生对话框；系统语言读 `AppleLocale` / `AppleLanguages`。
- 新增 `build_mac.sh`（PyInstaller → `dist/AnnaSeed.app` + zip）与 `.github/workflows/build-macos.yml` 云端打包；`AnnaSeed.spec` 改为跨平台（macOS 生成 `BUNDLE`）；`requirements.txt` 增加 `pyobjc-framework-Cocoa`（仅 darwin）；`build.ps1` 改走 spec。
- 新增 `tests/test_platform.py`（17 项，离线）：数据目录、LaunchAgent plist、flock、osascript 转义、macOS 语言检测、CLI 帮助渲染。
- `--data-dir` 帮助按平台显示；`app/buildInfo` 的 `platform` 字段按平台返回；User-Agent `AnnaSeed/0.5`。
- 说明：Release v0.5.0 附 `AnnaSeed-macOS-arm64.zip`（GitHub Actions 在 `macos-latest` / arm64 / Python 3.12 上构建：依赖安装、42 项测试、打包、ad-hoc 签名全过）；`.app` 已通过 CI 打包与测试，但**尚未在真机运行验证**，详见「已知限制」。

## v0.4.0

- **完整英文 / 俄文本地化**：网页控制台、CLI（`--help`、错误）、日志、托盘菜单、PBH 兼容日志、错误/原因文案、数据源警告。
- 新增 `lang` 设置（`auto` / `zh` / `en` / `ru`）与系统语言自动检测；控制台右上角语言选择框；`ANNASEED_LANG` 环境变量覆盖。
- 数据层本地化：`DataStore` 保留机器可读的 `warning_key` / `warning_args`，按当前语言实时渲染；数据来源、策略/范围/危险等级名称与任务状态均本地化。
- GitHub Pages 主页改为三语版（`docs/index.html`，带语言切换按钮）。
- 新增 `tests/test_i18n.py`：消息表完整性/占位符一致性校验、en/ru 表无 CJK 残留、数据视图本地化、应用语言切换、zh/en/ru 服务端渲染 HTML 检查。
- `server_version` 改为上报应用版本号；User-Agent `AnnaSeed/0.4`。

## English

**AnnaSeed** — a local, single-exe, semi-automatic **seeding shell** for the **Anna's Archive** preservation effort, driven by [Project-ELYX/ATor](https://github.com/Project-ELYX/ATor)'s `swarm_triage.json`.

It recommends **endangered torrents (1–5 seeders)**, lets you confirm, downloads with an embedded **libtorrent** engine and **seeds indefinitely** (no ratio cap). Dead torrents (0 seeders) are never offered.

- 5 selection strategies: `mixed-rescue` / `danger-first` / `anna-formula` / `smallest-first` / `biggest-impact`
- Your choice of disk budget, save path, upload/download limits, max concurrent downloads, listen port
- System tray, single-instance mutex, one-click port reachability self-test, per-task rescue statistics
- Bundled ATor baseline + 11 mirrors, including the Chinese saveanna.org endpoint: a fresh installation remains usable when public hosts are blocked
- Optional qBittorrent WebUI API v2 for PeerBanHelper: ban peers, sync torrents, add/remove trackers, set limits
- UI, CLI, logs and errors in **简体中文 / English / Русский** (auto-detected, switchable in the header or via `ANNASEED_LANG`)
- Pure local: no telemetry, console binds `127.0.0.1` only · Windows x64 · macOS (源码运行 / `build_mac.sh` 打包) · Python 3.12 + libtorrent 2.1.3 · MIT

**Download**: [Releases](https://github.com/Ningqifeng2026/AnnaSeed/releases) → `AnnaSeed.exe` → run → accept the consent notice → *生成推荐列表* → *开始做种选中项*.

> Seeding means uploading. Anna's Archive torrents are mostly copyrighted works; use this tool only where you understand and accept the legal risk. See [安全与法律提醒](#安全与法律提醒请务必读).

Full documentation: [README.en.md](README.en.md) (English) · [README.ru.md](README.ru.md) (Русский)

## v0.3.1

- 数据源优先加入中文镜像站 [`saveanna.org/data/swarm_triage.json`](https://saveanna.org/data/swarm_triage.json)，提供完整 ATor JSON 直连地址；不可达时仍自动回退到其余 10 个镜像和内置基线。
- `saveanna.org` 是第三方中文镜像站，不是 ATor 官方站点；AnnaSeed 会校验 JSON 结构和行数，但不提供密码学验真。
- 当前在线镜像总数 11 个。

## v0.3.0 新增

1. **首次启动离线也能用**
   - exe 内置完整 ATor 基线数据；没有缓存或 GitHub / jsDelivr 被墙时，仍可生成推荐。
   - 在线刷新同时尝试 10 个数据镜像；失败时保留缓存或内置基线，并明确显示「离线可用」和数据时间。
2. **PeerBanHelper（PBH）兼容**
   - 提供 qBittorrent WebUI API v2 兼容接口（默认 `127.0.0.1:18080`），可被 PBH 的「qBittorrent」适配器连接。
   - 支持任务同步、Peer 列表、封禁 IP、tracker 增删、全局限速和监听端口设置。
   - 默认仅本机访问；只有需要局域网连接 PBH 时才勾选「允许局域网访问」，并立即修改默认账号密码。
3. **网络诊断更准确**
   - 公网 IP 增加多个备用服务；外部端口测试失败会明确提示「第三方探测服务不可达」，不再让人误以为下载/做种已损坏。

## v0.2.0 新增

1. **系统托盘 + 单实例互斥锁**
   - 托盘图标（左键 = 打开控制台；右键 = 打开控制台 / 退出 AnnaSeed）；`pystray` 不可用时自动跳过、不影响运行。
   - 同一个数据目录只允许一个实例：重复双击 exe 会打印“已经在运行”并自动打开已在跑的那个控制台页面（Windows 命名 Mutex / macOS `flock` 文件锁，键 = 数据目录哈希；正在跑的实例把地址写在 `<data-dir>\runtime.json`）。
2. **一键测试端口可达性**（网络状态卡片右上角按钮）
   - 公网 IP：`api.ipify.org` → `ipv4.icanhazip.com` → `ifconfig.me/ip` → `api.ip.sb/ip` → `ipinfo.io/ip` → `myip.ipip.net` → `ip.3322.net` 依次兜底
   - 外部探测：check-host.net 的公开 `check-tcp` 接口，从 4 个外部节点 TCP 连 `<公网IP>:<BT监听端口>` → 显示 可达/不可达 + 每个节点结果 + 排查步骤
   - 附带：UPnP/NAT-PMP 映射结果（`portmap_alert` / `portmap_error_alert`）、监听状态、入站连接数（累计 + 最近 10 分钟）
   - **注意**：只测 TCP（UDP 用同一端口、需同样映射）；依赖 check-host.net 可达。
3. **救治记录（本机统计，无上报）**
   - 每个任务记录“加入时做种者数 `seeders_at_add`”；每次数据刷新后对比 `live_seeders` / `danger`
   - 规则：`danger` 原本是 critical / endangered 且 `live_seeders` 比加入时多，且等级变好 → **脱离危险档**；等级到 `healthy`（>5 做种者）→ **已救活（恢复健康）**
   - 页面出现「4 · 救治记录」卡片 + 汇总计数（脱离危险档 N / 已救活 M）；做种者数回落**不会**撤销已得标记
   - 数据每 2 小时更新一次，所以记录要等下一次刷新才出现（可手动点「刷新数据」）

---

## 它到底做了什么

```
swarm_triage.json (ATor data 分支，每 2 小时更新)
        │  DataStore：多镜像并发刷新 + 本地缓存 + exe 内置离线基线
        ▼
selector.py：过滤（跳过死种 / 过期 / 元数据种子 / 已在任务里的）→ 5 种方案排序 → 在预算内挑满
        ▼
webui.py：本地页面（127.0.0.1）——设置 / 推荐列表（用户勾选）/ 任务面板 / 网络状态 / 日志
        ▼
app.py：调度器（并发下载数、元数据超时、重试）、状态落盘 state.json、resume 落盘 resume/<btih>.bin
        ▼
engine.py：libtorrent session（DHT / LSD / UPnP / NAT-PMP / 上传下载限速 / 做种不设 ratio 上限）
```

### 选种（`selector.py`，移植自 ATor `seed-picker.js`）

- **永远不选死种**（`danger == dead`）：0 个做种者没有可用数据源，加磁力也下不动。死种只能靠网盘离线或原持有者上线救。
- 范围：`只选濒危（1–2 个做种者）`（默认）或 `濒危 + 勉强（1–5 个）`。
- 方案（都按“能把预算用满”贪心填充）：

| key | 名称 | 含义 |
|---|---|---|
| `mixed-rescue` | 混合推荐 | 濒危 / 勉强 各来一点，池内按“做种者少、下载者多、趋势好”排序 |
| `danger-first` | 最危险优先 | 先按危险等级，再按 swarm 排序键 |
| `anna-formula` | 按 Anna 评分 | 按数据里的 `anna_score`（越低越优先） |
| `smallest-first` | 小的优先 | 同预算装下最多种子（省空间，推荐人手不足时用） |
| `biggest-impact` | 大的优先 | 最危险里挑体积最大的 |

排序键：`live_seeders + 0.3 * live_leechers + trend 加成`（与 ATor 一致；去掉了原版的随机抖动，结果可复现）。

### 磁盘与预算

- 预算 = 所有「排队中 + 活跃」任务的 `data_size_gb` 之和；生成推荐时用「剩余 = 预算 - 已分配」。
- 保存位置每个任务记录在 `state.json` 里（中途换保存位置只影响新任务）。
- 想同时腾出多个任务的磁盘：在任务列表逐个「移除」（页面上有「移除时同时删除已下载的文件」开关）。

### 做种与连通性

- 做种**不设 ratio / 时间上限**，下载完成后一直在。
- 引擎把 `active_seeds` 等队列上限放开到 100 万（libtorrent 默认 `active_seeds=5`，会把做种限制在 5 个任务）。
- 网络状态卡片会显示：BT 监听端口、外网 IP、**入站连接计数**。长期没有入站连接 → 多半是双重 NAT / 防火墙，需要在路由器把该 TCP/UDP 端口映射到本机。
- 默认上传限速 1024 KB/s、下载不限、并发下载 2 个；等元数据超过 20 分钟没进展就放弃该种子（可稍后点「重试」）。

### 数据

- 来源：ATor 的 `data` 分支 `swarm_triage.json`；优先尝试中文镜像站 `saveanna.org`，同时尝试 raw.githubusercontent.com、多个 jsDelivr 节点和 GitHub 镜像，任一有效响应即可使用。
- `saveanna.org` 直接托管完整 ATor JSON，实测字段兼容、约 25,386–25,520 行；它是第三方中文镜像站，不是 ATor 官方站点，且未提供数据签名或许可证。AnnaSeed 只校验 JSON 结构和行数，无法做密码学验真。该站使用 Cloudflare 分发，不同网络速度差异较大，失败会自动回退。
- exe 内置完整离线基线（25,520 行）；首次启动无缓存或所有在线源都失败时，直接使用基线生成推荐。
- 数据超过 2 小时（或本地没有）会自动后台刷新；页面右上角可手动「刷新数据」。离线时显示「离线可用」及基线时间，不会把缓存/基线当成致命错误。
- 数据加载后立即精简字段，只保留界面与选种需要的 15 个字段。
- 如手动更新数据，把 `swarm_triage.json` 放到 `<data-dir>\cache\swarm_triage.json` 即可。

### PeerBanHelper（PBH）连接

AnnaSeed 没有直接调用 qBittorrent，但内置了 **qBittorrent WebUI API v2 兼容服务**，因此 PBH 的「qBittorrent」适配器可以连接它。

1. 打开 AnnaSeed 页面的「网络状态」卡片，确认 PBH 兼容服务已启动。
2. PBH 中选择「qBittorrent」下载器，地址填 `http://127.0.0.1:18080`（以页面显示为准）。
3. 默认用户名/密码都是 `annaseed`；若 PBH 运行在另一台机器，请在 AnnaSeed 中勾选「允许局域网访问」，改为强密码，并把地址中的 `127.0.0.1` 换成 AnnaSeed 机器的局域网 IP。
4. 保存后测试连接；PBH 会同步任务并可通过 WebUI API 执行封禁。

> 安全提醒：默认仅监听回环地址。开启局域网访问前务必修改默认密码，并确保防火墙只允许可信设备访问兼容端口。

### 状态文件的落点（Windows `%LOCALAPPDATA%\AnnaSeed\`；macOS `~/Library/Application Support/AnnaSeed/`）

| 文件 | 内容 |
|---|---|
| `settings.json` | 设置（含“已同意”标记） |
| `state.json` | 任务列表（btih / 名称 / 大小 / 等级 / 磁力 / 保存位置 / phase / 原因） |
| `resume\<btih>.bin` | libtorrent 断点（启动/重启时用它续上，不必重新校验；每 60 秒 + 退出时刷新） |
| `cache\swarm_triage.json` | 种子清单缓存 |
| `runtime.json` | 运行中实例的控制台地址（单实例时第二个 exe 用它打开已有页面；正常退出会删掉） |

---

## 从源码运行 / 打包

```powershell
# 环境：Windows 64 位 + Python 3.12（x64）
pip install libtorrent              # 2.1.3，PyPI 有 cp312 win_amd64 wheel（BSD-3）
python app.py                      # 直接跑
python app.py --no-browser --port 8765 --data-dir D:\AnnaSeed

# 打 exe（产物：dist\AnnaSeed.exe，约 34 MB —— 含 libtorrent + pystray + Pillow）
pip install pyinstaller
python -m PyInstaller --noconfirm --clean --onefile --console --name AnnaSeed --hidden-import libtorrent --hidden-import pystray._win32 --add-data "data;data" app.py
# 或 .\build.ps1
```

打包注意：
- `libtorrent` 是单文件 `.pyd`，PyInstaller 默认能带上；若改版本后启动报 `ModuleNotFoundError: libtorrent`，加 `--collect-all libtorrent`。
- `tkinter` 用于“浏览…”文件夹对话框（PyInstaller 会自动带 tcl/tk）。

### macOS

```bash
# 环境：macOS 12+ + Python 3.12（python.org 安装包或 Homebrew）+ Xcode Command Line Tools
pip install -r requirements.txt      # macOS 会自动装 pyobjc-framework-Cocoa（pystray 的菜单栏后端依赖）
python3 app.py                       # 直接跑：菜单栏出现托盘图标，浏览器打开控制台

# 打 .app（必须在 Mac 上执行；PyInstaller 不支持交叉编译）
bash build_mac.sh                    # 产物：dist/AnnaSeed.app + dist/AnnaSeed-macOS-<arch>.zip
```

macOS 适配要点：
- 数据目录 `~/Library/Application Support/AnnaSeed/`；开机自启写 `~/Library/LaunchAgents/com.annaseed.launcher.plist`（下次登录生效）。
- 单实例用数据目录下的 `annaseed.lock` + `flock`（进程退出/崩溃时内核自动释放）。
- 托盘：pystray 的 macOS 后端要求 `icon.run()` 在主线程，因此 tick 循环放后台线程；菜单栏图标即托盘，无 Dock 图标（`LSUIElement`）。
- 文件夹选择框走 `osascript` 的原生 `choose folder`（Tk 在 macOS 上必须在主线程创建窗口，请求线程里调会崩）。
- 未签名 / 未公证：首次打开请右键 `AnnaSeed.app` → 打开，或 `xattr -cr /Applications/AnnaSeed.app`；若提示「已损坏」，`xattr -dr com.apple.quarantine AnnaSeed.app`。
- Intel（x86_64）与 Apple Silicon（arm64）要各打各的，产物不通用。
- 也可用 GitHub Actions 的 `build-macos` 工作流在云端 macOS 上打包（Actions → build-macos → Run workflow，产物在 Artifacts 里；Release v0.5.0 的 `AnnaSeed-macOS-arm64.zip` 即由该工作流产出）。

### 目录结构

```
annaseed/
├─ app.py          主程序：设置/状态、调度、tick 循环、开机自启、单实例、救治统计、CLI
├─ engine.py       libtorrent 封装：加种/状态/resume/限速/入站计数/UPnP 状态
├─ selector.py     swarm_triage 多镜像读取、缓存、内置基线 + 5 种选种方案
├─ netcheck.py     端口可达性自检（公网 IP + check-host.net 外部 TCP 探测）
├─ qbapi.py         PeerBanHelper 用 qBittorrent WebUI API v2 兼容服务
├─ tray.py         系统托盘（pystray + Pillow）
├─ webui.py        本地 HTTP 服务 + 单页界面（HTML/CSS/JS 内嵌，按语言服务端渲染）
├─ i18n.py         zh/en/ru 消息表、系统语言检测、数据视图本地化、消息表校验
├─ data/swarm_triage.baseline.json.gz  exe 内置的完整离线数据基线
├─ tests/
│   ├─ fixtures/swarm_triage.sample.json  离线测试夹具（真实 swarm_triage 的 1/8 确定性抽样，3194 行）
│   ├─ test_selector.py   读夹具验证 5 方案（离线，任意目录可跑）
│   ├─ test_offline.py    断网 + 空缓存时验证内置基线和推荐（离线）
│   ├─ test_qbapi.py      PBH/qBittorrent API 登录、同步、封禁、设置（离线）
│   ├─ test_i18n.py       消息表、数据视图本地化、语言切换、渲染后的页面（离线）
│   ├─ test_api.py        对运行中的控制台走一遍 同意→设置→推荐→开始→移除
│   ├─ test_restart.py    断点恢复测试
│   ├─ test_rescue.py     救治统计逻辑（伪造做种者变化，不联网）
│   ├─ test_platform.py   macOS / Windows / Linux 适配（数据目录、自启 plist、文件锁、osascript，离线）
│   └─ test_port_open.py  端口可达性正例验证（本机开临时监听再外部探测）
├─ docs/           界面截图 + GitHub Pages 主页（index.html，三语）+ 社交预览图 + tutorials/ 社区教程 + badges/ 自托管徽章
├─ tools/make_badges.py  生成 docs/badges/*.svg（release/downloads/stars 从 GitHub API 读取，发版时运行；`.github/workflows/badges.yml` 每天自动刷新）
├─ .github/workflows/build-macos.yml  macOS 云端打包（手动触发或推 v* 标签）
├─ .gitignore
├─ LICENSE         MIT
├─ CHANGELOG.md
├─ build.ps1       Windows 打包脚本
├─ build_mac.sh    macOS 打包脚本（产出 AnnaSeed.app）
├─ requirements.txt
├─ README.md / README.en.md / README.ru.md
```

> `dist/`、`build/`、`cache/` 已在 `.gitignore` 里；exe 只通过 Releases 分发。

### 运行测试

```powershell
python tests/test_selector.py                        # 离线
python tests/test_rescue.py                          # 离线
python -m unittest tests.test_offline tests.test_qbapi tests.test_i18n -v  # 离线基线 + PBH API + i18n
python -m unittest discover -s tests -v               # 全部自动化测试
python tests/test_api.py http://127.0.0.1:8765         # 先启动控制台（端口按实际）
python tests/test_restart.py http://127.0.0.1:8765 phase1   # 再 phase2
```

### 已验证（2026-12-28，Windows / Python 3.12 / libtorrent 2.1.3）

- `test_selector.py`：5 方案 × 2 范围全部通过；`exclude` 生效。
- `test_api.py`（dev + exe）：未同意时拒绝开始；设置/推荐/开始/移除/退出全链路通过；真实磁力 3 秒出元数据，下载到 66%。
- `test_restart.py`：退出 → 重启 → 从 `resume` 续上，进度不丢。
- JS 语法检查（node --check）通过；页面元素 id 与 JS 引用一致。
- v0.2 exe 实测：
  - 托盘：启动日志出现「系统托盘：图标已显示」；
  - 单实例：同数据目录启动第二个 exe → 立即退出并打印「AnnaSeed 已经在运行」「控制台地址：http://127.0.0.1:8771/」；
  - 退出：`/api/quit` → 托盘停止 + 引擎保存断点 + `runtime.json` 被清理；
  - `POST /api/port_test`：4.5 秒返回 `{ok:true, ip, port, reachable:0, checked:4, nodes:[…], portmap:"ok"}`（本机在 NAT 后，结果 0/4 符合预期）；
  - `test_rescue.py`：没变化不计入 → 2→3 记「脱离危险档」→ 3→6 记「已救活」→ 回落不撤销 → 本来健康的种子不参与，全部通过。
  - `test_offline.py`：空缓存 + 强制全部网络失败时，DataStore 与应用启动均加载 25,520 行内置基线，推荐正常，刷新失败保留「离线可用」状态。
  - `test_qbapi.py`：PBH 所需的 qBittorrent API 身份、登录/Cookie、任务/Peer 同步、封禁、偏好设置与 tracker 操作均通过。
  - 打包后的 v0.3.0 exe：使用无效代理模拟完全断网，验证内置基线加载、推荐生成、PBH 服务启动，以及 version / buildInfo / login / torrents 接口。
- v0.4.0（v0.4.0 exe，37,366,147 字节，SHA-256 `5a284f10a01ca46901264b58ab1426306456d3d48fd65d62edde7d6532c9eca2`）：
  - `tests/test_i18n.py` 通过（247 个键 × 3 种语言，占位符一致，en/ru 表无中文，zh/en/ru 页面渲染，语言切换）；
  - exe `--help` 在 `ANNASEED_LANG=en/ru/zh` 下输出对应语言（管道重定向时统一 UTF-8，俄文/中文不乱码）；`--version` 输出 `0.4.0`；
  - exe 冒烟测试 24 项全过：`ANNASEED_LANG=en` 启动 → 页面标题/`<html lang>`/I18N 注入均为英文且正文无中文；`/api/state` 返回 `lang=en`、英文策略/范围/数据来源；切换 `lang=ru` 返回 `lang_changed=true` 且页面变为俄文；未同意时 `/api/start` 返回俄文报错；PBH 兼容接口 version/login/torrents 正常；切回 `zh` 页面恢复中文；`/api/quit` 正常退出并清理 `runtime.json`。
- v0.5.0（`dist\AnnaSeed.exe`，37,389,141 字节，SHA-256 `633a5b9bb580e3e7b4facd6155a303daf64ec3318494fe8ad6dd019b9b0850ef`，由跨平台 `AnnaSeed.spec` 构建）：
  - `python -m unittest discover -s tests` 42 项通过（Windows 上 2 项 flock 测试按预期跳过）；
  - `tests/test_platform.py` 17 项：macOS 数据目录 / LaunchAgent plist 生成与写删 / `autostart_argv` / `flock` 文件锁 / `osascript` 引号转义与取消 / `AppleLocale`、`AppleLanguages` 语言检测 / `--data-dir` 帮助三语渲染；
  - exe `--version` 输出 `0.5.0`；冒烟测试：`/api/state` 返回 `version=0.5.0`、`lang=zh`，`/api/v2/app/buildInfo` 的 `platform=Windows`；
  - **未在 macOS 真机 / `.app` 上验证**（见下）。

**未验证 / 已知限制**

- PBH 兼容层已按 qBittorrent WebUI API v2 契约做接口与打包 exe 冒烟测试，但尚未在真实 PBH 图形界面里完成端到端连接测试。
- **端口自检的“可达”正向结果没在真实环境观测到**：本机在 NAT 后，`test_port_open.py` 开临时监听后外部节点也连不进（超时）。代码路径（0/4 不可达）已实测；check-host 返回可达时的展示逻辑仅做代码走查。
- 入站连接计数依赖 `incoming_connection_alert`；同样还没在“公网可达”的环境下确认计数会涨。
- 单实例锁：Windows 用命名互斥锁、macOS 用 `flock` 文件锁；Linux 未专门验证。托盘在无桌面会话（服务）环境下不会显示图标。
- **macOS 已通过 CI 构建，但尚未在真机运行验证**：`build-macos` 工作流在 GitHub 的 macOS runner（`macos-latest` = Apple Silicon / arm64，Python 3.12）上跑通了「安装依赖（`libtorrent`、`pyobjc-framework-Cocoa` 均有 arm64 wheel）→ 42 项测试 → `build_mac.sh` → 产出 `AnnaSeed.app`（`LSUIElement=true`、`CFBundleShortVersionString=0.5.0`、ad-hoc 签名）」。但菜单栏图标、LaunchAgent 自启、`osascript` 文件夹选择框、Gatekeeper 首次打开都**没有在真机上点过**；首次在 Mac 上运行请留意这几处。Intel（x86_64）包未提供，需在 Intel Mac 上 `bash build_mac.sh` 自行构建。
- 浏览器关闭后 exe 仍在跑（正常现象，用托盘图标或右上角「退出程序」退出）。
- 并发下载数 = 2 时，个别只剩 1–2 个做种者的种子可能卡在 99.x%（源本身就没上线），这时它不会超时（元数据已拿到），需要你自己决定是否移除。
- 「救治记录」依赖 ATor 数据每 2 小时刷新一次；数据里的 `live_seeders` 统计口径是抓取时点的 tracker/DHT 观测，可能与我们本机实际看到的略有出入。
- 端口自检依赖第三方服务 check-host.net，它不可达时测试会返回错误（不影响做种本身）。
- 未做代码签名：Windows SmartScreen 可能提示“未知发布者”。

---

## 常见问题（FAQ）

**AnnaSeed 是什么？和 qBittorrent 有什么区别？**
AnnaSeed 是专门给 Anna's Archive 做种项目（ATor）做的“推荐 → 确认 → 下载 → 长期做种”专用外壳：它会按 ATor 的 `swarm_triage` 数据挑出只剩 1–5 个做种者的濒危种子并按空间预算排好，你只需勾选确认。qBittorrent 是通用下载器，需要自己找种子、自己判断哪个该保；AnnaSeed 不需要另装 qBittorrent（libtorrent 内核已内嵌）。

**什么是做种（seeding）/ 保种？**
下载完成后继续把文件分块上传给其他下载者。只下载不做种，资源就还是只有 1–2 个源；持续做种才能让濒危资源恢复健康（≥6 个做种者算健康）。

**为什么推荐列表里没有“死种”？**
死种（0 个做种者）没有可用数据源，加磁力也下不动，只能等原持有者重新上线或网盘离线；因此工具永远排除死种，只推 1–5 个做种者的可救资源。

**做种要做多久？有没有比率上限？**
没有 ratio / 时间上限，下载完就一直做种；关掉浏览器后程序驻留系统托盘继续跑，退出时会保存断点（resume），下次启动自动续上。

**端口测试显示不可达 / 一直 0 个入站连接怎么办？**
多半是双重 NAT 或防火墙：在路由器把 BT 监听端口（默认 6881，TCP+UDP）映射到本机，或确认 UPnP/NAT-PMP 已开启；页面「网络状态」卡片会显示 UPnP 状态和入站计数。

**支持 macOS 吗？**
代码已适配 macOS：数据目录在 `~/Library/Application Support/AnnaSeed/`，开机自启写 `~/Library/LaunchAgents/com.annaseed.launcher.plist`，托盘跑在菜单栏（主线程），文件夹选择框走 `osascript` 原生对话框，单实例用 `flock`。Release v0.5.0 附 `AnnaSeed-macOS-arm64.zip`（Apple Silicon；由 GitHub Actions 在 macOS runner 上构建，未签名 —— 首次打开右键 → 打开，或 `xattr -cr AnnaSeed.app`）；Intel Mac 请在 Mac 上 `bash build_mac.sh` 自行打包，或 `pip install -r requirements.txt && python3 app.py` 直接跑。`.app` 已通过 CI 打包与测试，但尚未在真机运行验证，详见「已知限制」。

**网络完全不通 / GitHub 和 jsDelivr 都被墙，还能用吗？**
可以。v0.3.0 起 exe 内置完整 ATor 基线，首次启动即使空缓存也能生成推荐；联网后再自动刷新。若想完全手动更新，也可以把 `swarm_triage.json` 放到数据目录的 `cache/` 子目录再启动。

**它在联网时都访问哪些地址？**
只访问 ATor 数据镜像（raw.githubusercontent.com、jsDelivr 及其镜像）、你 BT 网络里的 tracker/peer，以及端口自检用到的公网 IP 服务和 check-host.net。PBH 兼容端口只监听本机（开启局域网模式除外）。没有任何统计上报。

**怎么彻底卸载？**
删除 exe 和 `%LOCALAPPDATA%\AnnaSeed`（数据、断点、缓存都在这里），如勾选过开机自启再去「任务管理器 → 启动」或注册表 `HKCU\...\Run` 删掉 `AnnaSeed` 项。
macOS：删除 `AnnaSeed.app` 和 `~/Library/Application Support/AnnaSeed`；如勾选过开机自启，删除 `~/Library/LaunchAgents/com.annaseed.launcher.plist`。

**怎么切换界面语言？**
控制台右上角的语言选择框（auto / 中文 / English / Русский）。`auto` 跟随系统语言（中文→zh，俄语→ru，其它→en）。想对 CLI 和程序强制指定语言，设置环境变量 `ANNASEED_LANG=en`（或 `ru`、`zh`）。

**和 Anna's Archive 官方 / ATor 是什么关系？**
非官方、第三方社区工具，只读取 ATor 公开发布的 `swarm_triage.json` 数据；不内置任何种子，不托管任何内容。

---

## 安全与法律提醒（请务必读）

- **做种 = 上传 / 传播**。Anna's Archive 的种子大多为受版权保护的书刊；在中国内地可能涉及《著作权法》信息网络传播权乃至《刑法》第 217 条，境外可能收到 ISP 警告函或面临诉讼。本工具不内置种子、不托管内容，是否参与及后果由使用者自行判断、自行承担。
- 纯本地：无任何统计上报；只访问 ATor 的数据地址与你 BT 网络里的 peer/tracker。
- 控制台只绑 `127.0.0.1`，没有鉴权（同机其它进程可访问它的 API）；不在多用户机器上使用。PBH 兼容服务默认也只绑回环地址；开启局域网模式后使用独立账号密码。
- 没有代码签名（见上）。
- 数据版权归 Project-ELYX/ATor 的数据来源方；本工具没有复用其前端代码（ATor 仓库当前无 LICENSE 文件），仅读取它公开发布的 `swarm_triage.json`。
- 本仓库以 **MIT License** 开源，见 [LICENSE](LICENSE)；再分发或修改时请保留版权与许可声明。
