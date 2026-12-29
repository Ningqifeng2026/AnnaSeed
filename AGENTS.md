# AGENTS.md — AnnaSeed 的 AI Agent 工作指南

本文件写给在本仓库工作的 AI 编程 Agent（Claude Code / Codex / Cursor / Aion CLI 等）。
人类用户请看 [README.md](README.md)；想让 Agent 帮你"一键落地"请看 [docs/agent-prompt.md](docs/agent-prompt.md)。

## 项目是什么

**AnnaSeed**：Anna's Archive 做种（seeding）项目的**半自动做种壳**——读 ATor 公开的 `swarm_triage.json`，
按预算挑出 1–5 个做种者的濒危种子，**用户确认**后用内嵌 libtorrent 下载并长期做种。
单文件 exe（Windows x64）/ `.app`（macOS），本地网页控制台，MIT 许可。当前版本 **v0.5.0**（见 `app.py` 的 `VERSION`）。

原则：**机器推荐、人确认、引擎执行**。不做通用 BT 客户端。

## 常用命令

```powershell
# 依赖（Windows x64 + Python 3.12 x64）
pip install -r requirements.txt          # libtorrent 2.1.3 等
pip install pyinstaller                  # 仅打包需要

# 运行
python app.py                            # 默认打开浏览器
python app.py --no-browser --port 0 --data-dir D:\AnnaSeed
python app.py --help                     # 跟随 ANNASEED_LANG / 系统语言

# 测试（全部离线，不依赖外网；改代码后必须跑）
python -m unittest discover -s tests -v  # 42 项：test_offline / test_qbapi / test_i18n / test_platform（Windows 上 2 项 flock 跳过）
python tests/test_selector.py            # 5 策略夹具测试
python tests/test_rescue.py              # 救援统计
# 需要运行中的控制台（可选）：
python tests/test_api.py http://127.0.0.1:8765
python tests/test_restart.py http://127.0.0.1:8765 phase1   # 再 phase2

# 打包（产物 dist\AnnaSeed.exe，约 35.6 MB）
python -m PyInstaller --noconfirm --clean --onefile --console --name AnnaSeed `
  --hidden-import libtorrent --hidden-import pystray._win32 --add-data "data;data" app.py

# macOS 打包（只能在 macOS 上执行；PyInstaller 不能交叉编译）→ dist/AnnaSeed.app + zip
bash build_mac.sh        # 或云端：GitHub Actions 的 build-macos 工作流
```

> 不要依赖 `build.ps1` 做自动化：它在 `$ErrorActionPreference='Stop'` 下会被 PyInstaller 的 stderr 输出中断，直接跑上面的命令。

## 架构地图

| 文件 | 职责 | 改它时要小心 |
|---|---|---|
| `app.py` | 设置/状态、tick 调度、单实例锁（Win Mutex / macOS `flock`）、开机自启（Win Run 键 / macOS LaunchAgent）、救援统计、HTTP API、CLI `main()` | `DEFAULTS` 是设置的唯一来源；`_sanitize_settings` 做范围校验；`VERSION` 发版才改；平台分支用 `IS_WINDOWS` / `IS_MAC` |
| `engine.py` | libtorrent 会话封装：add/remove/poll、resume 回调、限额、入站计数、UPnP 状态 | `active_seeds/active_limit` 必须保持大值（默认 5 会卡做种）；`user_agent` 当前 `AnnaSeed/0.4` |
| `selector.py` | 11 镜像并发拉取 + 缓存 + 内置 gz 基线；裁剪 15 字段；5 策略贪心选种 | `data/swarm_triage.baseline.json.gz` 不要手改/提交新版本（除非明确要更新基线）；排序键去掉随机抖动 |
| `netcheck.py` | 端口自检：公网 IP 多服务回退 + check-host.net 外部 TCP 探测 | 失败要提示"第三方探测不可达"，不要静默 |
| `qbapi.py` | qBittorrent WebUI API v2 兼容服务（给 PeerBanHelper 连），默认 `127.0.0.1:18080`，对外报 `v4.6.7` | 默认只绑回环；`pbh_lan=true` 才接受远程 |
| `webui.py` | `ThreadingHTTPServer` + 内嵌单页 UI；`render_html(lang)` 替换 `{{ui.*}}` 并注入 `const I18N` | 改前端字符串必须走 `T(key, vars)` 或 `{{ui.*}}`，不要写死中文/英文 |
| `i18n.py` | zh/en/ru 消息表（247 键）、`t()`、`detect_system_lang()`、`resolve_lang()`、`data_view()`、`validate()` | 见下方 i18n 不变量 |
| `tray.py` | 系统托盘（pystray + Pillow）：Win/Linux `start_tray()`（`run_detached`），macOS `run_tray_main()`（主线程 `run()`） | 无桌面会话自动跳过；macOS 不要在后台线程调 `run_detached`（会抛 NotImplementedError） |
| `tests/` | 全部离线测试；`fixtures/swarm_triage.sample.json` 是真实数据 1/8 抽样 | 不要引入网络依赖 |
| `docs/index.html` | GitHub Pages 三语主页（`.lang-block[data-lang]`、语言切换按钮） | 版本号、镜像数量、功能描述要和 README 同步 |

## 不变量（必须保持）

### i18n
- `MESSAGES = {"zh": {...}, "en": {...}, "ru": {...}}` 三个表的**键集合完全一致**，且每个键的 `{占位符}` 集合一致 → `python -c "import i18n; print(i18n.validate())"` 必须输出 `[]`。
- 新增文案：三张表都要加；Python 里用 `self.tr("key", **kw)` / `i18n.t(lang, "key", **kw)`；JS 里用 `T("key", {...})`；静态 HTML 用 `{{ui.key}}`。
- 占位符**不能叫 `pass`**（Python 关键字，`str.format` 会失败）；PBH 口令占位符统一用 `{pwd}`。
- en/ru 表里不允许出现 CJK 字符（`test_i18n.py` 会查）；中文是兜底语言。
- `DataStore` 内部的中文 meta 常量（`"内置基线"` / `"本地缓存"` / `"在线刷新"`）不要改成翻译后的字符串；本地化由 `i18n.data_view(lang, meta)` 负责；告警存 `warning_key` + `warning_args`。
- 策略/范围/危险等级的名称从 `strategy_labels(lang)` / `scope_labels(lang)` / `danger_labels(lang)` 取；旧的 `STRATEGIES` / `SCOPES` / `DANGER_ZH` 只是 zh 兼容别名。

### 其他
- **同意（consent）必须由人给出**：`/api/start` 在 `settings.consent != true` 时返回错误是设计行为。任何 Agent 脚本不得替用户设置 `consent=true`。
- **选种清单必须由人确认**：`recommend_payload()` 只返回推荐；`start_btihs()` 只接受显式传入的 btih 列表。
- 死种（`danger == dead`）永不入选。
- 控制台只绑 `127.0.0.1`；PBH 端口默认只绑回环。
- 状态写盘要原子（临时文件 + `os.replace`）；`resume/` 落盘在退出和每 60 秒。
- `dist/`、`build/`、`cache/`、`.venv/` 不入库（`.gitignore` 已含）。
- 离线可用是硬需求：空缓存 + 断网时，推荐必须能从 `data/swarm_triage.baseline.json.gz` 生成（`test_offline.py` 守护）。

## 已知坑

1. **argparse 帮助里的 `%`**：`--data-dir` 帮助文本含平台路径（默认 `{path}` 占位符，由 `default_data_dir()` 填入），必须 `.replace("%", "%%")`，否则 `--help` 抛 `ValueError: unsupported format character`。
2. **打包 exe 的管道输出**：frozen exe 不认 `PYTHONIOENCODING`；`main()` 开头对非 tty 的 stdout/stderr `reconfigure(encoding="utf-8")`，否则俄文/中文在管道里乱码。
3. **PyInstaller onefile 的进程树**：父进程被杀后子进程仍持有 stdout 管道，`subprocess` 用 `PIPE` 时 `.read()` 会挂死 → 冒烟脚本把输出重定向到文件，并用 `taskkill /F /T /PID`。
4. **GitHub token（Windows）**：Credential Manager 里的 blob 是 **UTF-16LE**，要 `blob.decode("utf-16-le").strip("\x00 \r\n\t")`；按 UTF-8 解会 400。
5. **PowerShell 调 GitHub API**：避免用 PowerShell 的 `Invoke-RestMethod` 发中文/俄文 JSON（GBK 乱码），用 Python `urllib` + UTF-8 编码。
6. **`build.ps1`** 见上文。
7. **单实例**：Windows 用命名 Mutex `Local\AnnaSeed-<md5(data_dir)[:12]>`，macOS/Linux 用 `<data_dir>/annaseed.lock` + `flock`；二次启动读 `runtime.json` 打开已有控制台。测试时用不同的 `--data-dir`。
8. **端口 18080** 被占用时 PBH 兼容服务会启动失败，`/api/state` 的 `pbh` 字段有状态。

## HTTP API 速查（本地控制台）

- `GET /` → 按 `app.lang` 服务端渲染的单页 HTML
- `GET /api/state` → `version, lang, lang_setting, settings, autostart, strategies, scopes, danger_zh, data{source,count,scrape_time,fetched_at,warning,stale,ok,stats}, refreshing, summary{...}, torrents[], healed[], net{listen_port,incoming,incoming_10m,external_ip,portmap,listen_ok,...}, pbh, logs[]`
- `POST /api/settings` 任意 `DEFAULTS` 子集 → `{ok, lang_changed?, note?, autostart?}`（保存后 `lang` 变化会返回 `lang_changed: true`）
- `POST /api/recommend` → `{ok, items[{btih,name,size,danger,seeders,leechers,anna,trend,group,source}], count, used_gb, budget_gb, strategy, scope}`
- `POST /api/start` `{btihs:[...]}` → 需 `consent=true`；成功 `{ok:true, added, skipped, add_gb}`，失败 `{ok:false, error}`
- `POST /api/remove` `{btih, delete_data?:false}` → `{ok}` ｜ `POST /api/retry` `{btih}` ｜ `POST /api/refresh` → `{ok, started}` ｜ `POST /api/port_test` → `{ok, port, ip, private_ip, reachable, checked, nodes[], link, error, portmap, incoming, incoming_10m}` ｜ `POST /api/pickdir` ｜ `POST /api/openfolder` ｜ `POST /api/quit`
- `/api/v2/*` → 转发给 `qbapi.py`（qBittorrent WebUI API v2：`app/version|buildInfo|webapiVersion|preferences|setPreferences`、`auth/login`、`sync/maindata|torrentPeers`、`torrents/info|properties|trackers|addTrackers|removeTrackers`、`transfer/info|banPeers`）

设置键（`DEFAULTS`）：`consent, lang, save_path, budget_gb, strategy, scope, upload_limit_kb, download_limit_kb, max_downloads, listen_port, metadata_timeout_min, skip_metadata, max_items, pbh_enabled, pbh_port, pbh_lan, pbh_user, pbh_pass`。

## 发版流程

1. 改 `app.py` 的 `VERSION`（和 `engine.py` 的 `user_agent`）、`CHANGELOG.md`、三份 README、`docs/index.html` 的版本号；运行 `python tools/make_badges.py` 更新 `docs/badges/*.svg`（release/downloads/stars 从 GitHub API 读取；断网用 `--offline`；`.github/workflows/badges.yml` 每天自动刷新，数值变了才提交）。
2. `python -m unittest discover -s tests -v` 全过。
3. 打包（命令见上），记录 `dist\AnnaSeed.exe` 大小与 SHA-256。
4. exe 冒烟（离线，`ANNASEED_LANG=en/ru/zh`）：`--version`、`--help`、启动、页面、`/api/state`、切语言、未同意报错、PBH 接口、`/api/quit` 清理 `runtime.json`。
5. 提交并推送 `main`；用 GitHub API 建 Release（三语说明 + 资产 `AnnaSeed.exe` + SHA-256）；macOS 资产：推 tag 会触发 `build-macos` 工作流（或 `workflow_dispatch`），成功后在 Actions 的 Artifacts 下载 `AnnaSeed-macOS-arm64.zip` 再上传到 Release；确认 Pages 生效；更新仓库 About。
6. 发版说明里保留"已验证 / 未验证"清单，不夸大。

## 给 Agent 的通用行为准则

- 不编造命令输出或测试结果；每一步以实际输出为准，失败就贴关键错误。
- 不替用户做法律/风险相关的同意；不替用户确认做种清单；不删除用户文件。
- 不尝试绕过网络限制/代理封锁；数据拉不到就走离线基线并说明。
- 改动前先读相关文件；小步修改、跑测试；不要顺手重构无关代码。
