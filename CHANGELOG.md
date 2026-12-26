# 更新日志 / Changelog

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
