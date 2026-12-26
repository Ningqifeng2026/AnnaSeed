# AnnaSeed · 半自动做种壳（v0.2.0）

仓库：<https://github.com/Ningqifeng2026/AnnaSeed> ｜ 下载：<https://github.com/Ningqifeng2026/AnnaSeed/releases> ｜ 许可证：[MIT](LICENSE)

给 Anna's Archive 做种项目做的一个 **纯本地、单 exe、半自动** 的小工具：

> 拉取 ATor 的 `swarm_triage` 数据 → 按你选的方案/预算生成推荐 → **你勾选确认** → 内置 BT 引擎（libtorrent）下载 → 完成后长期做种。

不打包 qBittorrent，也不依赖它：BT 内核直接内嵌 `libtorrent`（BSD-3），exe 约 36 MB（含托盘依赖 pystray + Pillow）。

## v0.2.0 新增（本次）

1. **系统托盘 + 单实例互斥锁**
   - 托盘图标（左键 = 打开控制台；右键 = 打开控制台 / 退出 AnnaSeed）；`pystray` 不可用时自动跳过、不影响运行。
   - 同一个数据目录只允许一个实例：重复双击 exe 会打印“已经在运行”并自动打开已在跑的那个控制台页面（互斥锁 = Windows 命名 Mutex，键 = 数据目录哈希；正在跑的实例把地址写在 `<data-dir>\runtime.json`）。
2. **一键测试端口可达性**（网络状态卡片右上角按钮）
   - 公网 IP：`api.ipify.org` → `ipv4.icanhazip.com` → `ifconfig.me/ip` 依次兜底
   - 外部探测：check-host.net 的公开 `check-tcp` 接口，从 4 个外部节点 TCP 连 `<公网IP>:<BT监听端口>` → 显示 可达/不可达 + 每个节点结果 + 排查步骤
   - 附带：UPnP/NAT-PMP 映射结果（`portmap_alert` / `portmap_error_alert`）、监听状态、入站连接数（累计 + 最近 10 分钟）
   - **注意**：只测 TCP（UDP 用同一端口、需同样映射）；依赖 check-host.net 可达。
3. **救治记录（本机统计，无上报）**
   - 每个任务记录“加入时做种者数 `seeders_at_add`”；每次数据刷新后对比 `live_seeders` / `danger`
   - 规则：`danger` 原本是 critical / endangered 且 `live_seeders` 比加入时多，且等级变好 → **脱离危险档**；等级到 `healthy`（>5 做种者）→ **已救活（恢复健康）**
   - 页面出现「4 · 救治记录」卡片 + 汇总计数（脱离危险档 N / 已救活 M）；做种者数回落**不会**撤销已得标记
   - 数据每 2 小时更新一次，所以记录要等下一次刷新才出现（可手动点「刷新数据」）

---

## 快速开始

1. 到 [Releases](https://github.com/Ningqifeng2026/AnnaSeed/releases) 下载 `AnnaSeed.exe` 直接运行（或在源码目录 `pip install -r requirements.txt` 后 `python app.py`）。
2. 浏览器会自动打开本地控制台（只监听 `127.0.0.1`，随机端口）。
3. 首次运行先读「开始之前，请先看这 4 件事」，点同意。
4. 在 **1 · 设置** 里选好：保存位置、空间预算、选种方案、选种范围、上传/下载限速、并发下载数、监听端口 → 保存设置。
5. 在 **2 · 选种** 点「生成推荐列表」→ 看列表（默认全选）→ 可取消勾选 → 点「开始做种选中项」。
6. 在 **3 · 我的任务** 里看状态：排队中 / 获取元数据 / 下载中 / 做种中 / 已放弃。

关闭方式：点右上角「退出程序」或系统托盘图标右键「退出 AnnaSeed」（都会先保存断点再停引擎）。直接关掉黑色控制台窗口也能退出，但最多会丢掉最近 60 秒的断点（下次启动会重新校验已下载的部分）。

浏览器关掉后程序仍在托盘里跑（正常现象）；再次双击 exe 不会开第二个实例，而是直接打开已经在跑的那个控制台（Windows 命名互斥锁 + `runtime.json`）。

### 命令行参数

```
AnnaSeed.exe [--no-browser] [--autostart] [--port 8765] [--data-dir D:\AnnaSeed] [--version]
```

- `--autostart`：开机自启模式（不自动打开浏览器；可在页面上勾选「开机自启」，写入 `HKCU\...\Run`）
- `--port`：指定控制台端口（默认 0 = 随机）
- `--data-dir`：数据目录（默认 `%LOCALAPPDATA%\AnnaSeed`）

---

## 它到底做了什么

```
swarm_triage.json (ATor data 分支，每 2 小时更新)
        │  DataStore：缓存到 cache/swarm_triage.json，先试 raw.githubusercontent.com，再试 jsDelivr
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

- 来源：`https://raw.githubusercontent.com/Project-ELYX/ATor/data/swarm_triage.json`（备用 `cdn.jsdelivr.net/gh/Project-ELYX/ATor@data/...`）。
- 数据超过 2 小时（或本地没有）会自动后台刷新；页面右上角可手动「刷新数据」。
- 数据加载后立即精简字段，只保留界面与选种需要的 15 个字段。
- 网络完全不通时：把 `swarm_triage.json` 手工放到 `<data-dir>\cache\swarm_triage.json` 即可离线使用。

### 状态文件的落点（`%LOCALAPPDATA%\AnnaSeed\`）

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
python -m PyInstaller --noconfirm --clean --onefile --console --name AnnaSeed app.py
# 或 .\build.ps1
```

打包注意：
- `libtorrent` 是单文件 `.pyd`，PyInstaller 默认能带上；若改版本后启动报 `ModuleNotFoundError: libtorrent`，加 `--collect-all libtorrent`。
- `tkinter` 用于“浏览…”文件夹对话框（PyInstaller 会自动带 tcl/tk）。

### 目录结构

```
annaseed/
├─ app.py          主程序：设置/状态、调度、tick 循环、开机自启、单实例、救治统计、CLI
├─ engine.py       libtorrent 封装：加种/状态/resume/限速/入站计数/UPnP 状态
├─ selector.py     swarm_triage 读取与缓存 + 5 种选种方案
├─ netcheck.py     端口可达性自检（公网 IP + check-host.net 外部 TCP 探测）
├─ tray.py         系统托盘（pystray + Pillow）
├─ webui.py        本地 HTTP 服务 + 单页界面（HTML/CSS/JS 内嵌）
├─ tests/
│   ├─ fixtures/swarm_triage.sample.json  离线测试夹具（真实 swarm_triage 的 1/8 确定性抽样，3194 行）
│   ├─ test_selector.py   读夹具验证 5 方案（离线，任意目录可跑）
│   ├─ test_api.py        对运行中的控制台走一遍 同意→设置→推荐→开始→移除
│   ├─ test_restart.py    断点恢复测试
│   ├─ test_rescue.py     救治统计逻辑（伪造做种者变化，不联网）
│   └─ test_port_open.py  端口可达性正例验证（本机开临时监听再外部探测）
├─ .gitignore
├─ build.ps1
├─ requirements.txt
└─ README.md
```

> `dist/`、`build/`、`cache/` 已在 `.gitignore` 里；exe 只通过 Releases 分发。

### 运行测试

```powershell
python tests/test_selector.py                        # 离线
python tests/test_rescue.py                          # 离线
python tests/test_api.py http://127.0.0.1:8765         # 先启动控制台（端口按实际）
python tests/test_restart.py http://127.0.0.1:8765 phase1   # 再 phase2
```

### 已验证（2026-12-26，Windows / Python 3.12 / libtorrent 2.1.3）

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

**未验证 / 已知限制**

- 「生成推荐」用的是真实数据，但 UI 只在本地接口层验证过，没有在真实浏览器里点一遍（未做 E2E 浏览器测试）。
- **端口自检的“可达”正向结果没在真实环境观测到**：本机在 NAT 后，`test_port_open.py` 开临时监听后外部节点也连不进（超时）。代码路径（0/4 不可达）已实测；check-host 返回可达时的展示逻辑仅做代码走查。
- 入站连接计数依赖 `incoming_connection_alert`；同样还没在“公网可达”的环境下确认计数会涨。
- 单实例互斥锁只在 Windows 生效（非 Windows 环境直接跳过）；托盘在无桌面会话（服务）环境下不会显示图标。
- 浏览器关闭后 exe 仍在跑（正常现象，用托盘图标或右上角「退出程序」退出）。
- 并发下载数 = 2 时，个别只剩 1–2 个做种者的种子可能卡在 99.x%（源本身就没上线），这时它不会超时（元数据已拿到），需要你自己决定是否移除。
- 「救治记录」依赖 ATor 数据每 2 小时刷新一次；数据里的 `live_seeders` 统计口径是抓取时点的 tracker/DHT 观测，可能与我们本机实际看到的略有出入。
- 端口自检依赖第三方服务 check-host.net，它不可达时测试会返回错误（不影响做种本身）。
- 未做代码签名：Windows SmartScreen 可能提示“未知发布者”。

---

## 安全与法律提醒（请务必读）

- **做种 = 上传 / 传播**。Anna's Archive 的种子大多为受版权保护的书刊；在中国内地可能涉及《著作权法》信息网络传播权乃至《刑法》第 217 条，境外可能收到 ISP 警告函或面临诉讼。本工具不内置种子、不托管内容，是否参与及后果由使用者自行判断、自行承担。
- 纯本地：无任何统计上报；只访问 ATor 的数据地址与你 BT 网络里的 peer/tracker。
- 控制台只绑 `127.0.0.1`，没有鉴权（同机其它进程可访问它的 API）；不在多用户机器上使用。
- 没有代码签名（见上）。
- 数据版权归 Project-ELYX/ATor 的数据来源方；本工具没有复用其前端代码（ATor 仓库当前无 LICENSE 文件），仅读取它公开发布的 `swarm_triage.json`。
- 本仓库以 **MIT License** 开源，见 [LICENSE](LICENSE)；再分发或修改时请保留版权与许可声明。
