# 更新日志 / Changelog

## v0.5.0 — 2026-12-28（macOS 适配）

- **macOS 适配**（Windows 行为不变）：
  - 数据目录：macOS 用 `~/Library/Application Support/AnnaSeed`（Windows 仍为 `%LOCALAPPDATA%\AnnaSeed`，Linux 用 `$XDG_DATA_HOME` / `~/.local/share`）
  - 开机自启：macOS 写/删 `~/Library/LaunchAgents/com.annaseed.launcher.plist`（LaunchAgent，`RunAtLoad`，下次登录生效）；Windows 仍写 `HKCU\...\Run`
  - 单实例：macOS 用数据目录下 `annaseed.lock` + `flock`（进程退出/崩溃时内核自动释放）；Windows 仍用命名 Mutex
  - 托盘：macOS 上 pystray 必须在主线程 `run()`，`main()` 把 tick 循环放后台线程、主线程跑菜单栏托盘（`run_tray_main`）；菜单栏图标、无 Dock 图标
  - 文件夹选择框：macOS 改用 `osascript` 原生 `choose folder`（Tk 在 macOS 上只能主线程建窗，请求线程里会崩）
  - 系统语言检测：macOS 读 `defaults read -g AppleLocale / AppleLanguages`（Finder / launchd 启动的进程没有 `LANG`）
  - `--data-dir` 帮助文案改为按平台显示（`{path}` 占位符）
  - PBH 兼容层 `app/buildInfo` 的 `platform` 字段按平台返回 `macOS` / `Windows` / `Linux`
- 打包：新增 `build_mac.sh`（PyInstaller → `dist/AnnaSeed.app` + `AnnaSeed-macOS-<arch>.zip`，ad-hoc 签名 + 去隔离属性）、`AnnaSeed.spec` 改为跨平台（macOS 生成 `BUNDLE`、`LSUIElement`、`CFBundleShortVersionString` 读 `app.py` 的 `VERSION`，按平台选 `pystray._darwin/_win32/_xorg`）、`.github/workflows/build-macos.yml` 云端 macOS 打包；`requirements.txt` 增加 `pyobjc-framework-Cocoa`（仅 darwin）；`build.ps1` 改走 spec（命令行打包会重写 spec）
- 测试：新增 `tests/test_platform.py`（数据目录、LaunchAgent plist、文件锁、osascript 转义、macOS 语言检测，全部离线）；修复 `AppLanguageTests` 在英文系统（如 macOS runner）上因初始语言就是 `en` 导致 `lang_changed` 断言失败（setUp 里用 `ANNASEED_LANG=zh` 固定初始语言）
- Release 附件：`AnnaSeed.exe`（Windows x64，由跨平台 spec 构建）+ `AnnaSeed-macOS-arm64.zip`（Apple Silicon，由 `build-macos` 工作流在 `macos-latest` 上构建：依赖安装 / 42 项测试 / 打包 / ad-hoc 签名全过；**未在真机运行验证**）
- 文档：三份 README 增加 macOS 章节 / 卸载 / FAQ；已知限制注明「macOS 已通过 CI 构建，但尚未在真机运行验证」

## Unreleased (docs)

- 新增 [`AGENTS.md`](AGENTS.md)：给 AI 编程 Agent 的工作指南（架构地图、i18n/数据/API 不变量、已知坑、HTTP API 速查、发版流程）
- 新增 [`docs/agent-prompt.md`](docs/agent-prompt.md)：给 AI Agent 的「一键落地」Prompt（用户版 简体中文 / English / Русский + 开发者构建版 + 维护者发版版），在同意须知、选种确认、防火墙/路由器改动处设置人工确认闸门
- 三份 README 增加「给 AI Agent 的一键落地 Prompt」入口
- GitHub Pages 主页（`docs/index.html`）新增三语「给 AI Agent 的一键落地 Prompt」区块：可一键复制的迷你 Prompt + 用户版/开发者版/发版版/AGENTS.md 卡片
- 新增社区教程 [`docs/tutorials/annaseed-guide-echo.pdf`](docs/tutorials/annaseed-guide-echo.pdf)（作者 Echo，5 页中文图文使用教程）+ [`docs/tutorials/README.md`](docs/tutorials/README.md)（收录说明、署名、SHA-256、投稿方式）；主页新增三语「社区教程」区块，三份 README 增加入口
- README 徽章改为仓库自托管 SVG（`docs/badges/*.svg`，由 `tools/make_badges.py` 生成）：shields.io 的动态 GitHub 徽章（release/downloads/stars）在部分网络下会超时加载失败，只显示破图 + 替代文字；自托管后不再依赖第三方服务

## v0.4.0 — 2026-12-26

**国际化 / Internationalization / Локализация**

- **完整英文 / 俄文本地化**：网页控制台、CLI（`--help` 与错误提示）、运行日志、托盘菜单、PBH 兼容层日志、错误与原因文案、数据源警告全部支持 简体中文 / English / Русский
- **语言设置 `lang`**（`auto` / `zh` / `en` / `ru`，默认 `auto`）：启动时依次读取 `ANNASEED_LANG` / `LC_ALL` / `LC_MESSAGES` / `LANG` → Windows 界面语言 → `locale`；中文→`zh`、俄语→`ru`、其它→`en`
- 控制台右上角新增语言选择框，保存后自动按新语言重载页面；`ANNASEED_LANG` 可对 CLI 与程序强制指定语言
- 数据层本地化：`DataStore` 保留机器可读的 `warning_key` / `warning_args` 并按当前语言渲染；数据来源、策略/范围/危险等级名称、任务状态均随语言切换
- GitHub Pages 主页改为三语版（中文 / English / Русский，带语言切换与自动检测）；README 新增 [README.en.md](README.en.md) 与 [README.ru.md](README.ru.md)
- 新增 `tests/test_i18n.py`：消息表完整性与占位符一致性校验、en/ru 表无 CJK 残留、数据视图本地化、应用语言切换、zh/en/ru 服务端渲染页面检查
- `server_version` 改为上报应用版本；User-Agent 更新为 `AnnaSeed/0.4`
- 中文界面与原有设置完全兼容（无 `lang` 字段的旧 `settings.json` 按 `auto` 处理）

## v0.3.1 — 2026-12-26

- 数据源优先加入中文镜像站 `saveanna.org/data/swarm_triage.json`（完整 ATor JSON 直连地址）。
- 在线镜像总数从 10 个增至 11 个；不可达时仍自动回退到其余镜像和内置离线基线。
- 已实测该端点返回 25,386 行完整 JSON，字段与 ATor 一致，可通过 AnnaSeed 数据加载与选种流程。
- `saveanna.org` 为第三方中文镜像站，非 ATor 官方站点；AnnaSeed 仅校验 JSON 结构和行数，不提供密码学验真。
- exe 体积 37.3 MB（含完整离线基线）。

## v0.3.0 — 2026-12-26

- **PeerBanHelper（PBH）兼容**：内置 qBittorrent WebUI API v2 服务，支持登录鉴权、任务与 Peer 同步、封禁 IP、tracker 增删、限速和监听端口设置
- **首次启动离线也能用**：exe 内置完整 ATor 基线（25,520 行）；空缓存或 GitHub / jsDelivr 被墙时仍可生成推荐
- **多镜像并发刷新**：10 个在线源竞争，首个有效结果即用；全部失败时保留缓存或内置基线并显示「离线可用」
- 公网 IP 检测增加多个备用服务；端口探测超时明确提示外部服务不可达不影响下载/做种
- 修复刷新失败时 API 返回失败、新用户被致命错误挡住的问题
- 新增断网基线回退与 PBH API 自动化测试

## v0.2.0 — 2026-12-26

- **系统托盘 + 单实例互斥**：关闭浏览器后驻留托盘；重复双击 exe 直接打开已运行实例的控制台
- **一键端口可达性自检**：公网 IP（ipify → icanhazip → ifconfig.me）+ check-host.net 外部 TCP 探测；显示 UPnP/NAT-PMP 状态、监听状态、入站连接数（累计 + 最近 10 分钟）
- **救治统计**：每个任务记录加入时做种者数；数据刷新后对比 `live_seeders` / `danger` → 「脱离危险档」/「已救活」（sticky，不因回落撤销；加入时即 healthy 的不计）
- 新增截图与 GitHub Pages 主页（`docs/`）、`LICENSE`（MIT）
- exe 体积 34.3 MB（含 libtorrent + pystray + Pillow）

## v0.1.0 — 2026-12-26

- 首个版本：拉取 ATor `swarm_triage.json` → 5 种选种方案（mixed-rescue / danger-first / anna-formula / smallest-first / biggest-impact）× 2 种范围（critical / need）→ 预算内推荐 → 用户确认 → libtorrent 内嵌引擎下载并长期做种（不设 ratio 上限）
- 断点恢复（resume 每 60 秒 + 退出保存）、上传/下载限速、并发下载数、元数据超时、开机自启、纯本地
