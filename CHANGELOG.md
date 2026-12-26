# 更新日志 / Changelog

## v0.2.0 — 2026-12-26

- **系统托盘 + 单实例互斥**：关闭浏览器后驻留托盘；重复双击 exe 直接打开已运行实例的控制台
- **一键端口可达性自检**：公网 IP（ipify → icanhazip → ifconfig.me）+ check-host.net 外部 TCP 探测；显示 UPnP/NAT-PMP 状态、监听状态、入站连接数（累计 + 最近 10 分钟）
- **救治统计**：每个任务记录加入时做种者数；数据刷新后对比 `live_seeders` / `danger` → 「脱离危险档」/「已救活」（sticky，不因回落撤销；加入时即 healthy 的不计）
- 新增截图与 GitHub Pages 主页（`docs/`）、`LICENSE`（MIT）
- exe 体积 34.3 MB（含 libtorrent + pystray + Pillow）

## v0.1.0 — 2026-12-26

- 首个版本：拉取 ATor `swarm_triage.json` → 5 种选种方案（mixed-rescue / danger-first / anna-formula / smallest-first / biggest-impact）× 2 种范围（critical / need）→ 预算内推荐 → 用户确认 → libtorrent 内嵌引擎下载并长期做种（不设 ratio 上限）
- 断点恢复（resume 每 60 秒 + 退出保存）、上传/下载限速、并发下载数、元数据超时、开机自启、纯本地
