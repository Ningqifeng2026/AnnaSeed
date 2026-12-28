"""i18n.py — AnnaSeed 多语言支持（简体中文 / English / Русский）。

设计：
  * 简体中文（zh）是源语言，en / ru 为翻译；三种语言共用同一套 key。
  * 消息用 {name} 占位符，Python 侧用 str.format(**kw)，页面 JS 侧用同名占位符替换。
  * 设置项 lang 取值 auto / zh / en / ru；auto 时按系统界面语言判断，
    非中文、非俄语系统一律回退到英文（en），中文系统保持 zh。
  * 环境变量 ANNASEED_LANG 可强制指定语言（优先级高于 auto）。
"""
from __future__ import annotations

import os
import re
import sys

LANGS = ("zh", "en", "ru")
DEFAULT_LANG = "zh"
FALLBACK_LANG = "en"
LANG_LABELS = {"zh": "简体中文", "en": "English", "ru": "Русский"}

_PLACEHOLDER_RE = re.compile(r"\{([a-zA-Z_][a-zA-Z0-9_]*)\}")

# ---------------------------------------------------------------------------
# 语言解析
# ---------------------------------------------------------------------------
def normalize_lang(value):
    """把各种写法归一成 auto / zh / en / ru；无法识别返回 None。"""
    v = str(value or "").strip().lower().replace("_", "-")
    if not v:
        return None
    if v in ("auto", "system", "default"):
        return "auto"
    if v in ("zh", "zh-cn", "zh-hans", "zh-hans-cn", "cn", "chinese", "zh-sg"):
        return "zh"
    if v in ("en", "en-us", "en-gb", "en-au", "english"):
        return "en"
    if v in ("ru", "ru-ru", "ru-by", "ru-kz", "russian"):
        return "ru"
    if v.startswith("zh-"):
        return "zh"
    if v.startswith("en-"):
        return "en"
    if v.startswith("ru-"):
        return "ru"
    return None


def _lang_from_tag(tag):
    tag = str(tag or "").strip().lower().replace("_", "-")
    if not tag:
        return None
    if tag.startswith("zh"):
        return "zh"
    if tag.startswith("ru"):
        return "ru"
    if tag.startswith("en"):
        return "en"
    return None


def _mac_locale_tags():
    """读 macOS 系统偏好里的语言设置（Finder / launchd 启动的进程没有 LANG 环境变量）。"""
    import subprocess
    tags = []
    for key in ("AppleLocale", "AppleLanguages"):
        try:
            r = subprocess.run(["defaults", "read", "-g", key], capture_output=True, text=True, timeout=2)
        except Exception:  # noqa: BLE001
            continue
        out = (r.stdout or "").strip()
        if not out:
            continue
        if key == "AppleLocale":
            tags.append(out)
        else:
            # 输出形如：\n(\n    "zh-Hans-CN",\n    "en-US"\n)\n
            for line in out.splitlines():
                tag = line.strip().strip('",() ')
                if tag:
                    tags.append(tag)
    return tags


def _detect_mac_lang():
    try:
        for tag in _mac_locale_tags():
            v = _lang_from_tag(tag)
            if v:
                return v
    except Exception:  # noqa: BLE001
        pass
    return None


def detect_system_lang():
    """按环境变量 / Windows 界面语言 / macOS 系统偏好 / locale 顺序判断系统语言。

    中文系统 -> zh；俄语系统 -> ru；其他（含英文）-> en。
    """
    for env in ("ANNASEED_LANG", "LC_ALL", "LC_MESSAGES", "LANG"):
        v = normalize_lang(os.environ.get(env, ""))
        if v in LANGS:
            return v
    if os.name == "nt":
        try:
            import ctypes
            langid = int(ctypes.windll.kernel32.GetUserDefaultUILanguage())
            primary = langid & 0x3FF
            if primary == 0x04:      # LANG_CHINESE
                return "zh"
            if primary == 0x19:      # LANG_RUSSIAN
                return "ru"
            return "en"
        except Exception:  # noqa: BLE001
            pass
    if sys.platform == "darwin":
        v = _detect_mac_lang()
        if v:
            return v
    try:
        import locale
        v = _lang_from_tag(locale.getlocale()[0] or "")
        if v:
            return v
    except Exception:  # noqa: BLE001
        pass
    return FALLBACK_LANG


def resolve_lang(setting):
    """设置值（auto / zh / en / ru）→ 实际使用的语言代码。"""
    v = normalize_lang(setting)
    if v in LANGS:
        return v
    return detect_system_lang()


# ---------------------------------------------------------------------------
# 查表
# ---------------------------------------------------------------------------
def t(lang, key, **kw):
    """取翻译文本并填充 {name} 占位符；缺失时回退到 zh → en → key 本身。"""
    table = MESSAGES.get(lang) or MESSAGES[DEFAULT_LANG]
    s = table.get(key)
    if s is None:
        s = MESSAGES[DEFAULT_LANG].get(key)
    if s is None:
        s = MESSAGES[FALLBACK_LANG].get(key, key)
    if kw:
        try:
            s = s.format(**kw)
        except (KeyError, IndexError, ValueError):
            pass
    return s


def app_tr(app, key, **kw):
    """给没有 self.tr 的调用方（测试替身 / 独立模块）用的安全入口。"""
    fn = getattr(app, "tr", None)
    if callable(fn):
        try:
            return fn(key, **kw)
        except Exception:  # noqa: BLE001
            pass
    return t("zh", key, **kw)


def state_label(state, lang):
    """libtorrent 状态名 → 本地化显示文本（未知状态原样返回）。"""
    key = "state." + str(state or "")
    table = MESSAGES.get(lang) or MESSAGES[DEFAULT_LANG]
    if key in table:
        return table[key]
    return str(state or "")


def ui_messages(lang):
    """页面静态文本（ui.*）。"""
    table = MESSAGES.get(lang) or MESSAGES[DEFAULT_LANG]
    return {k: v for k, v in table.items() if k.startswith("ui.")}


def js_messages(lang):
    """页面动态文本（js.*），注入为 window.I18N。"""
    table = MESSAGES.get(lang) or MESSAGES[DEFAULT_LANG]
    return {k: v for k, v in table.items() if k.startswith("js.")}


_SOURCE_KEYS = {
    "内置基线": "data.source.baseline",
    "本地缓存": "data.source.cache",
    "在线刷新": "data.source.online",
    "现有数据": "data.source.existing",
    "": "data.source.existing",
}


def source_label(lang, value):
    """数据来源（内部用中文常量）→ 当前语言显示文本。"""
    key = _SOURCE_KEYS.get(str(value or ""))
    return t(lang, key) if key else str(value or "")


def data_view(lang, meta):
    """把 DataStore.meta 转成当前语言的展示视图（不改动内部 meta）。"""
    out = dict(meta or {})
    out["source"] = source_label(lang, out.get("source", ""))
    out["fetched_at"] = source_label(lang, out.get("fetched_at", ""))
    key = out.get("warning_key")
    if key:
        args = dict(out.get("warning_args") or {})
        if "source" in args:
            args["source"] = source_label(lang, args.get("source", ""))
        out["warning"] = t(lang, key, **args)
    return out


# ---------------------------------------------------------------------------
# 校验（测试用）
# ---------------------------------------------------------------------------
def validate():
    """检查三种语言的 key 集合与占位符是否一致，返回问题列表。"""
    problems = []
    base = set(MESSAGES[DEFAULT_LANG])
    for lang in LANGS:
        table = MESSAGES.get(lang)
        if not isinstance(table, dict) or not table:
            problems.append("%s: missing table" % lang)
            continue
        missing = sorted(base - set(table))
        extra = sorted(set(table) - base)
        if missing:
            problems.append("%s: missing keys: %s" % (lang, ", ".join(missing)))
        if extra:
            problems.append("%s: extra keys: %s" % (lang, ", ".join(extra)))
        for key, value in table.items():
            if not isinstance(value, str) or not value.strip():
                problems.append("%s: empty value for %s" % (lang, key))
                continue
            ref = MESSAGES[DEFAULT_LANG].get(key, "")
            a = sorted(set(_PLACEHOLDER_RE.findall(ref)))
            b = sorted(set(_PLACEHOLDER_RE.findall(value)))
            if a != b:
                problems.append("%s: placeholder mismatch for %s (%s != %s)" % (lang, key, a, b))
    return problems


def placeholders(text):
    return sorted(set(_PLACEHOLDER_RE.findall(text or "")))


# ---------------------------------------------------------------------------
# 翻译表
# ---------------------------------------------------------------------------
MESSAGES = {
    # ======================================================================= zh
    "zh": {
        # ---------------- 状态（libtorrent / 任务 phase）
        "state.queued_for_checking": "校验中",
        "state.checking_files": "校验中",
        "state.checking_resume_data": "校验中",
        "state.downloading_metadata": "获取元数据",
        "state.allocating": "分配空间",
        "state.downloading": "下载中",
        "state.finished": "下载中",
        "state.seeding": "做种中",
        "state.pending": "排队中",
        "state.failed": "已放弃",
        # ---------------- 选种方案 / 范围 / 危险等级
        "strategy.mixed-rescue": "混合推荐（濒危 / 勉强 各来一点）",
        "strategy.danger-first": "最危险优先（做种者最少的先来）",
        "strategy.anna-formula": "按 Anna 评分（分数越低越优先）",
        "strategy.smallest-first": "小的优先（同预算装下最多种）",
        "strategy.biggest-impact": "大的优先（最危险 + 体积最大）",
        "scope.critical": "只选濒危（1–2 个做种者）",
        "scope.need": "濒危 + 勉强（1–5 个做种者）",
        "danger.dead": "死种",
        "danger.critical": "濒危",
        "danger.endangered": "勉强",
        "danger.healthy": "健康",
        "danger.unknown": "未知",
        # ---------------- 数据来源与提示
        "data.source.baseline": "内置基线",
        "data.source.cache": "本地缓存",
        "data.source.online": "在线刷新",
        "data.source.existing": "现有数据",
        "data.warn.baseline": "当前使用内置基线数据（{n} 行）；联网恢复后会自动刷新。",
        "data.warn.refresh_failed": "在线刷新暂不可用，继续使用{source}（{n} 行）；不影响已有任务和选种。",
        "data.err.baseline_unavailable": "本地缓存与内置基线均不可用：{err}",
        "data.err.cache_unavailable": "本地缓存不可用：{err}",
        "data.err.all_sources_failed": "所有数据源均不可达：{errors}",
        "data.err.refresh_failed": "刷新失败：{err}",
        "data.err.bad_payload": "返回内容不是 swarm_triage 数据",
        # ---------------- 引擎（engine.py）
        "engine.resume_fallback": "resume 不可用，改用磁力：{err}",
        "engine.add_failed": "add_torrent 失败：{err}",
        "engine.remove_failed": "remove_torrent 失败：{err}",
        "engine.apply_failed": "apply_settings 失败：{err}",
        "engine.listen_failed": "监听失败：{err}",
        "engine.resume_write_failed": "写 resume 失败：{err}",
        "engine.add_tracker_failed": "add_tracker 失败：{err}",
        "engine.remove_tracker_failed": "remove_tracker 失败：{err}",
        "engine.ipban_bad": "IP 封禁格式不支持：{entry}（{err}）",
        "engine.ipfilter_failed": "set_ip_filter 失败：{err}",
        "engine.port_change_failed": "切换监听端口失败：{err}",
        # ---------------- 端口自检（netcheck.py）
        "net.err.no_public_ip": "获取公网 IP 失败（可能当前网络受限）",
        "net.err.probe_unreachable": "外部探测服务暂不可达（国内网络可能无法访问境外节点）：{err}。不影响下载/做种；请确认路由器已映射 BT 端口，或稍后网络通畅时重试。",
        "net.err.no_request_id": "check-host 没有返回 request_id",
        "net.node.timeout": "超时未返回",
        "net.node.refused": "连接被拒 / 超时",
        # ---------------- 托盘（tray.py）
        "tray.title": "AnnaSeed · 半自动做种壳",
        "tray.open": "打开控制台",
        "tray.quit": "退出 AnnaSeed",
        "tray.unavailable": "托盘不可用（未安装 pystray / Pillow）：{err}",
        "tray.visible": "系统托盘：图标已显示（左键打开控制台，右键菜单）",
        "tray.not_visible": "系统托盘：图标未显示（系统托盘可能已收起，可在右下角查看）",
        "tray.failed": "托盘启动失败：{err}",
        # ---------------- PBH 兼容接口（qbapi.py）
        "qbapi.logged_in": "PBH 兼容接口：{user} 已登录",
        "qbapi.login_failed": "PBH 兼容接口：{user} 登录失败（用户名或密码不对）",
        "qbapi.banned": "PBH 兼容接口：封禁 {n} 个 peer IP",
        # ---------------- 应用主逻辑（app.py）
        "app.log.started": "AnnaSeed {version} 已启动，数据目录：{dir}",
        "app.note.port_restart": "监听端口已保存，重启 AnnaSeed 后生效",
        "app.log.settings_saved": "设置已保存（预算 {budget} GB，方案 {strategy}，上传限速 {upload} KB/s）",
        "app.unlimited": "不限",
        "app.pbh.this_ip": "<此机 IP>",
        "app.log.pbh_listening": "PBH 兼容接口：已监听 {url}（在 PeerBanHelper 里添加 qBittorrent，账号 {user} / {pwd}）",
        "app.log.pbh_failed": "PBH 兼容接口启动失败：{error}",
        "app.log.pbh_applied": "PBH 兼容接口：已应用封禁表/全局限速/监听端口",
        "app.err.no_data": "还没有可用的 swarm_triage 数据，请点“刷新数据”或检查网络",
        "app.err.budget_used": "空间预算已用完（预算 {budget} GB，已分配 {used} GB）。可以在设置里调大预算，或先移除一些任务。",
        "app.err.consent": "请先阅读并同意页面顶部的使用须知",
        "app.err.no_selection": "没有选中任何种子",
        "app.err.none_new": "选中的种子都已在任务里或不存在",
        "app.err.over_budget": "超出空间预算：本次需要 {need} GB，当前剩余 {left} GB",
        "app.log.queued": "已加入队列：{n} 个种子，共 {gb} GB（跳过 {skipped} 个）",
        "app.err.no_task": "任务不存在",
        "app.err.no_save_path": "还没有设置保存位置",
        "app.err.retry_failed": "只有失败的任务可以重试",
        "app.log.resume_save_failed": "保存 resume 失败：{err}",
        "app.reason.add_failed": "加入引擎失败：{err}",
        "app.log.add_failed": "加种失败 {name}：{err}",
        "app.log.abandoned": "放弃 {name}：{reason}",
        "app.reason.engine_error": "引擎报错：{err}",
        "app.reason.meta_timeout": "获取元数据超时（超过 {min} 分钟无人可连，可稍后点“重试”）",
        "app.log.state_write_failed": "写 state 失败：{err}",
        "app.log.rescued_tier": "脱离原危险档：{name} —— 做种者 {before} → {after}（{from} → {to}）",
        "app.log.rescued_healthy": "已救活（恢复健康）：{name} —— 做种者 {before} → {after}",
        "app.log.port_ok": "端口测试：{ip}:{port} 外部可达 {reachable}/{checked}{extra}",
        "app.log.port_ok_extra": "（{err}）",
        "app.log.port_fail": "端口测试失败：{err}",
        "app.log.data_refreshed": "数据已刷新：抓取时间 {time}，共 {count} 个种子",
        "app.log.data_refresh_failed": "数据刷新失败：{err}",
        "app.log.quitting": "正在退出：保存断点并停止引擎 …",
        "app.log.wait_refresh": "等待后台数据刷新结束 …",
        "app.log.engine_exit_error": "引擎退出异常：{err}",
        "app.log.exited": "已退出",
        "app.log.console_url": "控制台地址：{url}",
        "app.log.tray_exception": "托盘启动异常：{err}",
        # ---------------- 命令行
        "cli.desc": "AnnaSeed — 安娜档案半自动做种壳",
        "cli.no_browser": "启动后不自动打开浏览器",
        "cli.autostart": "开机自启模式（不打开浏览器）",
        "cli.port": "控制台监听端口（默认随机）",
        "cli.data_dir": "数据目录（默认 {path}）",
        "cli.already_running": "AnnaSeed 已经在运行（同一数据目录）。",
        "cli.console_url": "控制台地址：{url}",
        "cli.no_runtime_url": "没找到运行中实例的地址，请在系统托盘图标上左键打开控制台。",
        # ---------------- 页面静态文本
        "ui.title": "AnnaSeed · 半自动做种壳",
        "ui.consent.title": "开始之前，请先看这 4 件事",
        "ui.consent.1": "<b>做种 = 上传。</b>本工具下载并长期做种的，是 Anna's Archive 档案中的种子，其中大部分是受版权保护的书刊。上传 / 传播可能违反著作权法（在中国内地可能涉及《著作权法》信息网络传播权乃至《刑法》第 217 条；境外可能收到 ISP 警告函或面临诉讼）。<b>是否参与、承担何种风险，由你自己判断并负责。</b>",
        "ui.consent.2": "<b>会占用你的硬盘、上行带宽和在线时间。</b>默认上传限速 1024 KB/s、空间预算 50 GB，都可以在设置里改；任务半自动：先“生成推荐”，你勾选确认后才开始。",
        "ui.consent.3": "<b>死种不会被选中。</b>没有做种者的种子没有可用的数据源，加磁力也下不动；本工具只选有 1 个以上做种者的种子（默认只选 1–2 个做种者的“濒危”种子）。",
        "ui.consent.4": "<b>纯本地，无上报。</b>不会上报你做种了什么；只在刷新时访问 ATor 的数据分支及其镜像获取种子清单，断网时用内置基线。",
        "ui.consent.foot": "本工具只提供选种 / 加种 / 做种的自动化，不内置任何种子或书目，不对内容合法性作任何担保。",
        "ui.consent.ok": "我已了解并同意，继续",
        "ui.brand.sub": "半自动做种壳 · 纯本地",
        "ui.lang.label": "语言",
        "ui.data.loading": "数据加载中…",
        "ui.btn.refresh_data": "刷新数据",
        "ui.chk.autostart": "开机自启",
        "ui.btn.quit": "退出程序",
        "ui.quit.title": "停止引擎并退出",
        "ui.h.setup": "1 · 设置",
        "ui.h.setup.sub": "预算自选 · 方案自选 · 速率自选 · 位置自选",
        "ui.lbl.path": "保存位置",
        "ui.btn.browse": "浏览…",
        "ui.btn.open": "打开",
        "ui.lbl.budget": "空间预算（GB）",
        "ui.lbl.strategy": "选种方案",
        "ui.lbl.scope": "选种范围",
        "ui.lbl.upload": "上传限速（KB/s，0 = 不限）",
        "ui.lbl.download": "下载限速（KB/s，0 = 不限）",
        "ui.lbl.maxdl": "并发下载数",
        "ui.lbl.timeout": "等元数据超时（分钟）",
        "ui.lbl.port": "BT 监听端口（重启生效）",
        "ui.chk.skipmeta": "跳过“元数据”种子（只下真正的书刊 / 文件）",
        "ui.pbh.title": "PeerBanHelper（PBH，反吸血）兼容",
        "ui.pbh.desc": "AnnaSeed 内嵌 libtorrent，PBH 连不上；开启后 AnnaSeed 会提供一个独立的 qBittorrent WebUI 兼容端口，PBH 里选「qBittorrent」即可。默认仅本机可访问。",
        "ui.chk.pbh_enabled": "启用 qBittorrent 兼容接口",
        "ui.lbl.pbh_port": "兼容端口（独立于 BT 监听端口）",
        "ui.lbl.pbh_user": "用户名",
        "ui.lbl.pbh_pass": "密码",
        "ui.chk.pbh_lan": "允许局域网访问（PBH 在 Docker 时勾选）",
        "ui.lbl.remaining": "剩余可分配空间：",
        "ui.btn.save": "保存设置",
        "ui.h.pick": "2 · 选种（半自动：先出推荐，你确认后才开始）",
        "ui.btn.recommend": "生成推荐列表",
        "ui.pick.empty": "点“生成推荐列表”——会按上面的方案把剩余预算用满，列出候选种子；你勾选后点“开始做种”。",
        "ui.th.name": "种子名称",
        "ui.th.size": "大小",
        "ui.th.grade": "等级",
        "ui.th.seeds": "做种/下载",
        "ui.th.anna": "安娜分",
        "ui.th.trend": "趋势",
        "ui.th.official": "官方",
        "ui.pick.sel": "已选 {n} 个，合计 {gb} GB",
        "ui.btn.pick_clear": "清空推荐",
        "ui.btn.start": "开始做种选中项",
        "ui.h.tasks": "3 · 我的任务",
        "ui.chk.deldata": "移除任务时同时删除已下载的文件",
        "ui.th.state": "状态",
        "ui.th.progress": "进度",
        "ui.th.uploaded": "上传",
        "ui.th.speed": "速度",
        "ui.th.peers": "节点",
        "ui.th.actions": "操作",
        "ui.task.empty": "还没有任务。",
        "ui.h.heal": "4 · 救治记录",
        "ui.heal.empty": "还没有救治记录：等下一次数据刷新（或点“刷新数据”），如果你的做种让某些种子的做种者数涨上去，这里会自动出现。",
        "ui.th.seeders": "做种者",
        "ui.th.result": "结果",
        "ui.h.net": "网络状态",
        "ui.btn.porttest": "一键测试端口可达性",
        "ui.h.logs": "运行日志",
        "ui.footer.1": "AnnaSeed v<span id=\"ver2\"></span> · 纯本地工具，无任何数据上报 · 种子清单来自 Project-ELYX/ATor 的 swarm_triage 数据。",
        "ui.footer.2": "本工具不内置种子、不托管内容；做种 = 上传，可能涉及版权法律风险，请自行判断并承担后果。想退出：在“我的任务”里移除任务，并关闭本程序。",
        "ui.dialog.pickdir": "选择保存位置",
        # ---------------- 页面动态文本（注入 JS）
        "js.lang.auto": "跟随系统",
        "js.data.pill_offline": "数据：{source} · {count} 个种子 · 离线可用",
        "js.data.pill_online": "数据：抓取 {time} · {count} 个种子",
        "js.data.pill_bad": "数据不可用，请点“刷新数据”",
        "js.data.source_cache": "缓存",
        "js.data.fetched_at": "本地获取于 {time}",
        "js.btn.refreshing": "刷新中…",
        "js.remaining": "{remaining}（已分配 {used} / 预算 {budget}）",
        "js.stat.seeding": "做种中",
        "js.stat.downloading": "下载中",
        "js.stat.pending": "排队",
        "js.stat.failed": "已放弃",
        "js.stat.uploaded": "累计上传",
        "js.stat.used": "占用 / {budget}",
        "js.stat.improved": "脱离危险档",
        "js.stat.rescued": "已救活（恢复健康）",
        "js.task.retry": "重试",
        "js.task.remove": "移除",
        "js.heal.sum": "脱离危险档 {improved} 个，其中恢复健康 {rescued} 个 · 合计 {gb}",
        "js.heal.recovered": "已恢复健康",
        "js.heal.left": "已脱离危险档",
        "js.net.incoming": "累计入站 {n} 个（最近 10 分钟 {n10} 个），最近一次在 {ago} 秒前",
        "js.net.no_incoming": "尚未收到入站连接（可能还没人连你，也可能是端口不可达）",
        "js.net.pm_ok": "UPnP/NAT-PMP 端口映射：成功",
        "js.net.pm_fail": "UPnP/NAT-PMP 端口映射：失败",
        "js.net.pm_none": "UPnP/NAT-PMP 端口映射：未收到结果（网关可能不支持）",
        "js.net.listen_failed": "（监听失败：{msg}）",
        "js.net.line1": "BT 监听端口 <b>{port}</b>{listen} · 外网 IP {ip} · {incoming}",
        "js.net.ip_unknown": "未知",
        "js.net.hint": "如果长期收不到入站连接，做种效率会很低：点右上角“一键测试端口可达性”。",
        "js.pbh.title": "PeerBanHelper（PBH）兼容",
        "js.pbh.state_running": "运行中",
        "js.pbh.state_stopped": "未运行{error}",
        "js.pbh.state_error": "：{error}",
        "js.pbh.line": "<hr><b>{title}</b>：{state} · <code>{addr}</code>",
        "js.pbh.add": "<br><span class=\"small\">在 PBH 里添加「qBittorrent」，地址填上面这串；账号 <b>{user}</b> / <b>{pwd}</b>。{lan_note}</span>",
        "js.pbh.lan_on": "当前已开放局域网，请在 Windows 防火墙放行该端口。",
        "js.pbh.lan_off": "当前只允许本机访问。",
        "js.pbh.disabled_line": "<hr><b>{title}</b>：<span class=\"muted\">未启用</span>",
        "js.pbh.this_ip": "<此机IP>",
        "js.pbh.hint": "PBH 连接地址：<code>{url}</code>（类型 qBittorrent，账号 <b>{user}</b> / <b>{pwd}</b>）",
        "js.pbh.error_only": "<span class=\"badred\">{error}</span>",
        "js.pick.summary": "剩余可分配 <b>{budget}</b> → 推荐 <b>{count}</b> 个种子，合计 <b>{used}</b>（{strategy} / {scope}）",
        "js.pick.none": "这个预算内没有可选的种子，试试调大预算或换方案",
        "js.pick.need_select": "请先勾选要做种的种子",
        "js.disconnected": "与后台连接断开",
        "js.save_failed": "保存失败",
        "js.settings_saved": "设置已保存",
        "js.autostart_failed": "设置开机自启失败",
        "js.refresh_started": "已开始刷新数据…",
        "js.pickdir_prompt": "请在弹出的窗口里选择文件夹…",
        "js.open_failed": "打开失败",
        "js.quit_confirm": "确定退出 AnnaSeed？做种会停止。",
        "js.quit_done": "AnnaSeed 已退出，可以关闭此页面。",
        "js.started": "已加入任务：{added} 个，共 {gb} GB{skipped}",
        "js.started_skipped": "（跳过 {n} 个）",
        "js.remove_confirm": "移除「{name}」？\n{detail}",
        "js.remove_del": "已下载的文件也会被删除。",
        "js.remove_keep": "已下载的文件会保留在磁盘上。",
        "js.porttest.running": "测试中…（最多约 25 秒）",
        "js.porttest.fail": "测试失败：{err}",
        "js.porttest.request_failed": "测试请求失败：{err}",
        "js.porttest.unknown_err": "未知错误",
        "js.porttest.ok": "✔ 外部节点 {reachable}/{checked} 能连到 {ip}:{port} —— 端口可达",
        "js.porttest.bad": "✘ 外部 {checked} 个节点都连不上 {ip}:{port} —— 端口不可达（做种效率会很差）",
        "js.porttest.node_ok": "通，{time} 秒",
        "js.porttest.node_bad": "不通（{err}）",
        "js.porttest.node_line": "<li>{node}：{result}</li>",
        "js.porttest.timeout": "超时",
        "js.porttest.advice": "怎么办：① 在路由器 / 光猫里把 <b>{port}</b> 的 TCP+UDP 端口映射（转发）到本机内网 IP；② Windows 防火墙放行 {port} 端口；③ 如果光猫是路由模式（双层 NAT），改桥接或在外层也做映射；④ 实在不行，做种效率会受限，但仍可参与。",
        "js.porttest.note": "只测了 TCP（UDP 用同一个端口，同样需要映射）。",
        "js.porttest.link": " 检测页面：{link}",
    },

    # ======================================================================= en
    "en": {
        "state.queued_for_checking": "Checking",
        "state.checking_files": "Checking",
        "state.checking_resume_data": "Checking",
        "state.downloading_metadata": "Fetching metadata",
        "state.allocating": "Allocating space",
        "state.downloading": "Downloading",
        "state.finished": "Downloading",
        "state.seeding": "Seeding",
        "state.pending": "Queued",
        "state.failed": "Abandoned",
        "strategy.mixed-rescue": "Mixed rescue (a bit of endangered and a bit of at-risk)",
        "strategy.danger-first": "Most endangered first (fewest seeders first)",
        "strategy.anna-formula": "By Anna score (lower score first)",
        "strategy.smallest-first": "Smallest first (fit the most torrents into the budget)",
        "strategy.biggest-impact": "Biggest impact (most endangered + largest)",
        "scope.critical": "Endangered only (1–2 seeders)",
        "scope.need": "Endangered + at-risk (1–5 seeders)",
        "danger.dead": "Dead",
        "danger.critical": "Endangered",
        "danger.endangered": "At risk",
        "danger.healthy": "Healthy",
        "danger.unknown": "Unknown",
        "data.source.baseline": "Bundled baseline",
        "data.source.cache": "Local cache",
        "data.source.online": "Online refresh",
        "data.source.existing": "existing data",
        "data.warn.baseline": "Using the bundled baseline data ({n} rows); it will refresh automatically once the network is back.",
        "data.warn.refresh_failed": "Online refresh is unavailable; continuing with {source} ({n} rows). Existing tasks and selection are unaffected.",
        "data.err.baseline_unavailable": "Neither the local cache nor the bundled baseline is usable: {err}",
        "data.err.cache_unavailable": "Local cache is unusable: {err}",
        "data.err.all_sources_failed": "All data sources are unreachable: {errors}",
        "data.err.refresh_failed": "Refresh failed: {err}",
        "data.err.bad_payload": "Response is not swarm_triage data",
        "engine.resume_fallback": "Resume data unusable, falling back to magnet: {err}",
        "engine.add_failed": "add_torrent failed: {err}",
        "engine.remove_failed": "remove_torrent failed: {err}",
        "engine.apply_failed": "apply_settings failed: {err}",
        "engine.listen_failed": "Listen failed: {err}",
        "engine.resume_write_failed": "Failed to write resume data: {err}",
        "engine.add_tracker_failed": "add_tracker failed: {err}",
        "engine.remove_tracker_failed": "remove_tracker failed: {err}",
        "engine.ipban_bad": "Unsupported IP ban entry: {entry} ({err})",
        "engine.ipfilter_failed": "set_ip_filter failed: {err}",
        "engine.port_change_failed": "Failed to change the listen port: {err}",
        "net.err.no_public_ip": "Failed to detect the public IP (the network may be restricted)",
        "net.err.probe_unreachable": "The external probing service is unreachable (foreign nodes may be blocked in your network): {err}. Downloads/seeding are unaffected; make sure the BT port is forwarded on your router, or retry later.",
        "net.err.no_request_id": "check-host did not return a request_id",
        "net.node.timeout": "Timed out with no response",
        "net.node.refused": "Connection refused / timed out",
        "tray.title": "AnnaSeed · Semi-automatic seeding shell",
        "tray.open": "Open console",
        "tray.quit": "Quit AnnaSeed",
        "tray.unavailable": "Tray unavailable (pystray / Pillow not installed): {err}",
        "tray.visible": "System tray: icon shown (left-click opens the console, right-click opens the menu)",
        "tray.not_visible": "System tray: icon not shown (the tray may be collapsed; check the notification area)",
        "tray.failed": "Failed to start the tray: {err}",
        "qbapi.logged_in": "PBH-compatible API: {user} logged in",
        "qbapi.login_failed": "PBH-compatible API: login failed for {user} (wrong username or password)",
        "qbapi.banned": "PBH-compatible API: banned {n} peer IP(s)",
        "app.log.started": "AnnaSeed {version} started, data directory: {dir}",
        "app.note.port_restart": "Listen port saved; restart AnnaSeed to apply",
        "app.log.settings_saved": "Settings saved (budget {budget} GB, strategy {strategy}, upload limit {upload} KB/s)",
        "app.unlimited": "unlimited",
        "app.pbh.this_ip": "<this PC's IP>",
        "app.log.pbh_listening": "PBH-compatible API listening on {url} (add qBittorrent in PeerBanHelper, user {user} / {pwd})",
        "app.log.pbh_failed": "Failed to start the PBH-compatible API: {error}",
        "app.log.pbh_applied": "PBH-compatible API: applied the ban list / global limits / listen port",
        "app.err.no_data": "No usable swarm_triage data yet — click “Refresh data” or check your network",
        "app.err.budget_used": "Space budget is used up (budget {budget} GB, allocated {used} GB). Raise the budget in settings or remove some tasks first.",
        "app.err.consent": "Please read and accept the notice at the top of the page first",
        "app.err.no_selection": "No torrents selected",
        "app.err.none_new": "All selected torrents are already in the task list or do not exist",
        "app.err.over_budget": "Over the space budget: this needs {need} GB, only {left} GB left",
        "app.log.queued": "Queued: {n} torrent(s), {gb} GB total ({skipped} skipped)",
        "app.err.no_task": "Task not found",
        "app.err.no_save_path": "No save location configured yet",
        "app.err.retry_failed": "Only failed tasks can be retried",
        "app.log.resume_save_failed": "Failed to save resume data: {err}",
        "app.reason.add_failed": "Failed to add to the engine: {err}",
        "app.log.add_failed": "Failed to add {name}: {err}",
        "app.log.abandoned": "Gave up on {name}: {reason}",
        "app.reason.engine_error": "Engine error: {err}",
        "app.reason.meta_timeout": "Metadata timed out (no peers reachable for over {min} min; you can click “Retry” later)",
        "app.log.state_write_failed": "Failed to write state: {err}",
        "app.log.rescued_tier": "Left the danger tier: {name} — seeders {before} → {after} ({from} → {to})",
        "app.log.rescued_healthy": "Rescued (healthy again): {name} — seeders {before} → {after}",
        "app.log.port_ok": "Port test: {ip}:{port} reachable from outside {reachable}/{checked}{extra}",
        "app.log.port_ok_extra": " ({err})",
        "app.log.port_fail": "Port test failed: {err}",
        "app.log.data_refreshed": "Data refreshed: scraped {time}, {count} torrents",
        "app.log.data_refresh_failed": "Data refresh failed: {err}",
        "app.log.quitting": "Quitting: saving resume data and stopping the engine…",
        "app.log.wait_refresh": "Waiting for the background data refresh to finish…",
        "app.log.engine_exit_error": "Engine shutdown error: {err}",
        "app.log.exited": "Exited",
        "app.log.console_url": "Console URL: {url}",
        "app.log.tray_exception": "Tray startup error: {err}",
        "cli.desc": "AnnaSeed — semi-automatic seeding shell for Anna's Archive",
        "cli.no_browser": "Do not open the browser on startup",
        "cli.autostart": "Auto-start mode (do not open the browser)",
        "cli.port": "Console listen port (random by default)",
        "cli.data_dir": "Data directory (default {path})",
        "cli.already_running": "AnnaSeed is already running (same data directory).",
        "cli.console_url": "Console URL: {url}",
        "cli.no_runtime_url": "Could not find the URL of the running instance; left-click the tray icon to open the console.",
        "ui.title": "AnnaSeed · Semi-automatic seeding shell",
        "ui.consent.title": "Before you start, read these 4 points",
        "ui.consent.1": "<b>Seeding = uploading.</b> What this tool downloads and keeps seeding are torrents from the Anna's Archive collection, most of which are copyrighted books and periodicals. Uploading / distributing may violate copyright law (in mainland China this may involve the right of information network dissemination under the Copyright Law or even Article 217 of the Criminal Law; elsewhere you may receive an ISP warning or face a lawsuit). <b>Whether to take part and what risks to accept is your own decision and responsibility.</b>",
        "ui.consent.2": "<b>It uses your disk, upload bandwidth and online time.</b> The defaults are an upload limit of 1024 KB/s and a 50 GB space budget — both can be changed in settings. Tasks are semi-automatic: first “Get recommendations”, then you tick and confirm before anything starts.",
        "ui.consent.3": "<b>Dead torrents are never selected.</b> Torrents with no seeders have no usable data source and will not download even from a magnet; this tool only selects torrents with 1 or more seeders (by default only “endangered” torrents with 1–2 seeders).",
        "ui.consent.4": "<b>Local only, no reporting.</b> It never reports what you seed; it only contacts the ATor data branch and its mirrors to fetch the torrent list when refreshing, and uses the bundled baseline when offline.",
        "ui.consent.foot": "This tool only automates picking / adding / seeding torrents; it bundles no torrents or book lists and makes no guarantee about the legality of any content.",
        "ui.consent.ok": "I understand and agree — continue",
        "ui.brand.sub": "Semi-automatic seeding shell · local only",
        "ui.lang.label": "Language",
        "ui.data.loading": "Loading data…",
        "ui.btn.refresh_data": "Refresh data",
        "ui.chk.autostart": "Start with Windows",
        "ui.btn.quit": "Quit",
        "ui.quit.title": "Stop the engine and quit",
        "ui.h.setup": "1 · Settings",
        "ui.h.setup.sub": "Your budget, strategy, speed limits and save location",
        "ui.lbl.path": "Save location",
        "ui.btn.browse": "Browse…",
        "ui.btn.open": "Open",
        "ui.lbl.budget": "Space budget (GB)",
        "ui.lbl.strategy": "Strategy",
        "ui.lbl.scope": "Scope",
        "ui.lbl.upload": "Upload limit (KB/s, 0 = unlimited)",
        "ui.lbl.download": "Download limit (KB/s, 0 = unlimited)",
        "ui.lbl.maxdl": "Concurrent downloads",
        "ui.lbl.timeout": "Metadata timeout (minutes)",
        "ui.lbl.port": "BT listen port (applies after restart)",
        "ui.chk.skipmeta": "Skip “metadata” torrents (only real books / files)",
        "ui.pbh.title": "PeerBanHelper (PBH) compatibility",
        "ui.pbh.desc": "AnnaSeed embeds libtorrent, so PBH cannot connect to it directly; when enabled, AnnaSeed exposes a separate qBittorrent WebUI-compatible port — just choose “qBittorrent” in PBH. Local access only by default.",
        "ui.chk.pbh_enabled": "Enable the qBittorrent-compatible API",
        "ui.lbl.pbh_port": "Compat port (separate from the BT listen port)",
        "ui.lbl.pbh_user": "Username",
        "ui.lbl.pbh_pass": "Password",
        "ui.chk.pbh_lan": "Allow LAN access (tick when PBH runs in Docker)",
        "ui.lbl.remaining": "Space left:",
        "ui.btn.save": "Save settings",
        "ui.h.pick": "2 · Pick (semi-automatic: get recommendations, then confirm)",
        "ui.btn.recommend": "Get recommendations",
        "ui.pick.empty": "Click “Get recommendations” — the remaining budget is filled using the strategy above and candidates are listed; tick the ones you want and click “Start seeding selected”.",
        "ui.th.name": "Torrent",
        "ui.th.size": "Size",
        "ui.th.grade": "Grade",
        "ui.th.seeds": "Seeds/leech",
        "ui.th.anna": "Anna score",
        "ui.th.trend": "Trend",
        "ui.th.official": "Official",
        "ui.pick.sel": "Selected {n}, {gb} GB total",
        "ui.btn.pick_clear": "Clear list",
        "ui.btn.start": "Start seeding selected",
        "ui.h.tasks": "3 · My tasks",
        "ui.chk.deldata": "Also delete downloaded files when removing a task",
        "ui.th.state": "State",
        "ui.th.progress": "Progress",
        "ui.th.uploaded": "Uploaded",
        "ui.th.speed": "Speed",
        "ui.th.peers": "Peers",
        "ui.th.actions": "Actions",
        "ui.task.empty": "No tasks yet.",
        "ui.h.heal": "4 · Rescue log",
        "ui.heal.empty": "No rescues yet: after the next data refresh (or click “Refresh data”), any torrent whose seeder count grew thanks to your seeding will show up here automatically.",
        "ui.th.seeders": "Seeders",
        "ui.th.result": "Result",
        "ui.h.net": "Network status",
        "ui.btn.porttest": "Test port reachability",
        "ui.h.logs": "Logs",
        "ui.footer.1": "AnnaSeed v<span id=\"ver2\"></span> · local-only tool, no telemetry · torrent list from Project-ELYX/ATor swarm_triage data.",
        "ui.footer.2": "This tool bundles no torrents and hosts no content; seeding = uploading and may involve copyright risks — decide for yourself and accept the consequences. To stop: remove your tasks under “My tasks” and quit the program.",
        "ui.dialog.pickdir": "Choose save location",
        "js.lang.auto": "System default",
        "js.data.pill_offline": "Data: {source} · {count} torrents · usable offline",
        "js.data.pill_online": "Data: scraped {time} · {count} torrents",
        "js.data.pill_bad": "Data unavailable — click “Refresh data”",
        "js.data.source_cache": "cache",
        "js.data.fetched_at": "fetched locally at {time}",
        "js.btn.refreshing": "Refreshing…",
        "js.remaining": "{remaining} (allocated {used} / budget {budget})",
        "js.stat.seeding": "Seeding",
        "js.stat.downloading": "Downloading",
        "js.stat.pending": "Queued",
        "js.stat.failed": "Abandoned",
        "js.stat.uploaded": "Total uploaded",
        "js.stat.used": "Used / {budget}",
        "js.stat.improved": "Left danger tier",
        "js.stat.rescued": "Rescued (healthy)",
        "js.task.retry": "Retry",
        "js.task.remove": "Remove",
        "js.heal.sum": "{improved} left the danger tier, {rescued} became healthy · total {gb}",
        "js.heal.recovered": "Healthy again",
        "js.heal.left": "Left danger tier",
        "js.net.incoming": "Inbound connections: {n} total ({n10} in the last 10 min), last one {ago}s ago",
        "js.net.no_incoming": "No inbound connections yet (nobody has connected, or the port is unreachable)",
        "js.net.pm_ok": "UPnP/NAT-PMP port mapping: success",
        "js.net.pm_fail": "UPnP/NAT-PMP port mapping: failed",
        "js.net.pm_none": "UPnP/NAT-PMP port mapping: no result (the gateway may not support it)",
        "js.net.listen_failed": "(listen failed: {msg})",
        "js.net.line1": "BT listen port <b>{port}</b>{listen} · public IP {ip} · {incoming}",
        "js.net.ip_unknown": "unknown",
        "js.net.hint": "If no inbound connections arrive for a long time, seeding will be inefficient: click “Test port reachability” above.",
        "js.pbh.title": "PeerBanHelper (PBH) compatibility",
        "js.pbh.state_running": "running",
        "js.pbh.state_stopped": "not running{error}",
        "js.pbh.state_error": ": {error}",
        "js.pbh.line": "<hr><b>{title}</b>: {state} · <code>{addr}</code>",
        "js.pbh.add": "<br><span class=\"small\">Add “qBittorrent” in PBH and use the address above; user <b>{user}</b> / <b>{pwd}</b>. {lan_note}</span>",
        "js.pbh.lan_on": "LAN access is enabled; allow this port in Windows Firewall.",
        "js.pbh.lan_off": "Local access only.",
        "js.pbh.disabled_line": "<hr><b>{title}</b>: <span class=\"muted\">disabled</span>",
        "js.pbh.this_ip": "<this PC IP>",
        "js.pbh.hint": "PBH connection URL: <code>{url}</code> (type qBittorrent, user <b>{user}</b> / <b>{pwd}</b>)",
        "js.pbh.error_only": "<span class=\"badred\">{error}</span>",
        "js.pick.summary": "Budget left <b>{budget}</b> → <b>{count}</b> torrents recommended, <b>{used}</b> total ({strategy} / {scope})",
        "js.pick.none": "No torrents fit this budget — try a larger budget or another strategy",
        "js.pick.need_select": "Select the torrents you want to seed first",
        "js.disconnected": "Disconnected from the backend",
        "js.save_failed": "Failed to save",
        "js.settings_saved": "Settings saved",
        "js.autostart_failed": "Failed to update auto-start",
        "js.refresh_started": "Refreshing data…",
        "js.pickdir_prompt": "Choose a folder in the dialog…",
        "js.open_failed": "Failed to open",
        "js.quit_confirm": "Quit AnnaSeed? Seeding will stop.",
        "js.quit_done": "AnnaSeed has exited; you can close this page.",
        "js.started": "Added {added} task(s), {gb} GB total{skipped}",
        "js.started_skipped": " ({n} skipped)",
        "js.remove_confirm": "Remove “{name}”?\n{detail}",
        "js.remove_del": "Downloaded files will also be deleted.",
        "js.remove_keep": "Downloaded files will be kept on disk.",
        "js.porttest.running": "Testing… (up to ~25 s)",
        "js.porttest.fail": "Test failed: {err}",
        "js.porttest.request_failed": "Test request failed: {err}",
        "js.porttest.unknown_err": "unknown error",
        "js.porttest.ok": "✔ {reachable}/{checked} external nodes can reach {ip}:{port} — port is reachable",
        "js.porttest.bad": "✘ None of the {checked} external nodes could reach {ip}:{port} — port unreachable (seeding will be poor)",
        "js.porttest.node_ok": "reachable, {time}s",
        "js.porttest.node_bad": "unreachable ({err})",
        "js.porttest.node_line": "<li>{node}: {result}</li>",
        "js.porttest.timeout": "timeout",
        "js.porttest.advice": "What to do: ① forward TCP+UDP port <b>{port}</b> to this PC's LAN IP on your router / ONT; ② allow port {port} in Windows Firewall; ③ if the ONT is in router mode (double NAT), switch it to bridge or add a mapping on the outer router too; ④ if nothing helps, seeding will be slower but still works.",
        "js.porttest.note": "Only TCP was tested (UDP uses the same port and needs forwarding too).",
        "js.porttest.link": " Check page: {link}",
    },

    # ======================================================================= ru
    "ru": {
        "state.queued_for_checking": "Проверка",
        "state.checking_files": "Проверка",
        "state.checking_resume_data": "Проверка",
        "state.downloading_metadata": "Получение метаданных",
        "state.allocating": "Распределение места",
        "state.downloading": "Загрузка",
        "state.finished": "Загрузка",
        "state.seeding": "Раздача",
        "state.pending": "В очереди",
        "state.failed": "Прервано",
        "strategy.mixed-rescue": "Смешанный отбор (немного исчезающих и немного под угрозой)",
        "strategy.danger-first": "Сначала самые исчезающие (меньше всего сидов)",
        "strategy.anna-formula": "По оценке Anna (чем ниже, тем приоритетнее)",
        "strategy.smallest-first": "Сначала маленькие (больше раздач в рамках бюджета)",
        "strategy.biggest-impact": "Самые весомые (максимально исчезающие + самые большие)",
        "scope.critical": "Только исчезающие (1–2 сида)",
        "scope.need": "Исчезающие + под угрозой (1–5 сидов)",
        "danger.dead": "Мёртвый",
        "danger.critical": "Исчезающий",
        "danger.endangered": "Под угрозой",
        "danger.healthy": "Здоровый",
        "danger.unknown": "Неизвестно",
        "data.source.baseline": "Встроенная база",
        "data.source.cache": "Локальный кэш",
        "data.source.online": "Обновлено из сети",
        "data.source.existing": "текущие данные",
        "data.warn.baseline": "Используются встроенные базовые данные ({n} строк); после восстановления сети обновление произойдёт автоматически.",
        "data.warn.refresh_failed": "Онлайн-обновление недоступно; используется {source} ({n} строк). Это не влияет на текущие задачи и подбор.",
        "data.err.baseline_unavailable": "Ни локальный кэш, ни встроенная база недоступны: {err}",
        "data.err.cache_unavailable": "Локальный кэш недоступен: {err}",
        "data.err.all_sources_failed": "Все источники данных недоступны: {errors}",
        "data.err.refresh_failed": "Ошибка обновления: {err}",
        "data.err.bad_payload": "Ответ не является данными swarm_triage",
        "engine.resume_fallback": "Данные resume непригодны, используется magnet-ссылка: {err}",
        "engine.add_failed": "Ошибка add_torrent: {err}",
        "engine.remove_failed": "Ошибка remove_torrent: {err}",
        "engine.apply_failed": "Ошибка apply_settings: {err}",
        "engine.listen_failed": "Ошибка прослушивания: {err}",
        "engine.resume_write_failed": "Не удалось записать resume-данные: {err}",
        "engine.add_tracker_failed": "Ошибка add_tracker: {err}",
        "engine.remove_tracker_failed": "Ошибка remove_tracker: {err}",
        "engine.ipban_bad": "Неподдерживаемый формат IP-бана: {entry} ({err})",
        "engine.ipfilter_failed": "Ошибка set_ip_filter: {err}",
        "engine.port_change_failed": "Не удалось сменить порт прослушивания: {err}",
        "net.err.no_public_ip": "Не удалось определить публичный IP (возможно, сеть ограничена)",
        "net.err.probe_unreachable": "Внешний сервис проверки недоступен (зарубежные узлы могут быть заблокированы): {err}. На загрузку и раздачу это не влияет; проверьте проброс BT-порта на роутере или повторите позже.",
        "net.err.no_request_id": "check-host не вернул request_id",
        "net.node.timeout": "Тайм-аут, нет ответа",
        "net.node.refused": "Соединение отклонено / тайм-аут",
        "tray.title": "AnnaSeed · Полуавтоматическая оболочка для раздачи",
        "tray.open": "Открыть консоль",
        "tray.quit": "Выйти из AnnaSeed",
        "tray.unavailable": "Трей недоступен (не установлены pystray / Pillow): {err}",
        "tray.visible": "Системный трей: значок отображается (левый клик — открыть консоль, правый — меню)",
        "tray.not_visible": "Системный трей: значок не отображается (трей может быть свёрнут; проверьте область уведомлений)",
        "tray.failed": "Не удалось запустить трей: {err}",
        "qbapi.logged_in": "API для PBH: {user} вошёл в систему",
        "qbapi.login_failed": "API для PBH: не удалось войти ({user}) — неверный логин или пароль",
        "qbapi.banned": "API для PBH: заблокировано IP-адресов пиров: {n}",
        "app.log.started": "AnnaSeed {version} запущен, каталог данных: {dir}",
        "app.note.port_restart": "Порт прослушивания сохранён; перезапустите AnnaSeed, чтобы применить",
        "app.log.settings_saved": "Настройки сохранены (бюджет {budget} ГБ, стратегия {strategy}, лимит отдачи {upload} КБ/с)",
        "app.unlimited": "без ограничений",
        "app.pbh.this_ip": "<IP этого ПК>",
        "app.log.pbh_listening": "API для PBH слушает {url} (добавьте qBittorrent в PeerBanHelper, логин {user} / {pwd})",
        "app.log.pbh_failed": "Не удалось запустить API для PBH: {error}",
        "app.log.pbh_applied": "API для PBH: применены список блокировок / общие лимиты / порт прослушивания",
        "app.err.no_data": "Данных swarm_triage пока нет — нажмите «Обновить данные» или проверьте сеть",
        "app.err.budget_used": "Бюджет места исчерпан (бюджет {budget} ГБ, выделено {used} ГБ). Увеличьте бюджет в настройках или сначала уберите часть задач.",
        "app.err.consent": "Сначала прочитайте и примите уведомление вверху страницы",
        "app.err.no_selection": "Ни одна раздача не выбрана",
        "app.err.none_new": "Все выбранные раздачи уже есть в списке задач или не существуют",
        "app.err.over_budget": "Превышен бюджет места: нужно {need} ГБ, свободно {left} ГБ",
        "app.log.queued": "В очередь добавлено: {n}, всего {gb} ГБ (пропущено: {skipped})",
        "app.err.no_task": "Задача не найдена",
        "app.err.no_save_path": "Папка сохранения ещё не указана",
        "app.err.retry_failed": "Повторить можно только неудачные задачи",
        "app.log.resume_save_failed": "Не удалось сохранить resume-данные: {err}",
        "app.reason.add_failed": "Не удалось добавить в движок: {err}",
        "app.log.add_failed": "Не удалось добавить {name}: {err}",
        "app.log.abandoned": "Отказ от {name}: {reason}",
        "app.reason.engine_error": "Ошибка движка: {err}",
        "app.reason.meta_timeout": "Тайм-аут метаданных (более {min} мин никто не подключался; позже можно нажать «Повторить»)",
        "app.log.state_write_failed": "Не удалось записать state: {err}",
        "app.log.rescued_tier": "Вышла из опасной категории: {name} — сиды {before} → {after} ({from} → {to})",
        "app.log.rescued_healthy": "Спасена (снова здорова): {name} — сиды {before} → {after}",
        "app.log.port_ok": "Проверка порта: {ip}:{port} доступен извне {reachable}/{checked}{extra}",
        "app.log.port_ok_extra": " ({err})",
        "app.log.port_fail": "Ошибка проверки порта: {err}",
        "app.log.data_refreshed": "Данные обновлены: срез {time}, всего раздач: {count}",
        "app.log.data_refresh_failed": "Ошибка обновления данных: {err}",
        "app.log.quitting": "Выход: сохраняем данные и останавливаем движок…",
        "app.log.wait_refresh": "Ожидание завершения фонового обновления данных…",
        "app.log.engine_exit_error": "Ошибка остановки движка: {err}",
        "app.log.exited": "Выход завершён",
        "app.log.console_url": "Адрес консоли: {url}",
        "app.log.tray_exception": "Ошибка запуска трея: {err}",
        "cli.desc": "AnnaSeed — полуавтоматическая оболочка для раздачи Anna's Archive",
        "cli.no_browser": "Не открывать браузер при запуске",
        "cli.autostart": "Режим автозапуска (не открывать браузер)",
        "cli.port": "Порт консоли (по умолчанию случайный)",
        "cli.data_dir": "Каталог данных (по умолчанию {path})",
        "cli.already_running": "AnnaSeed уже запущен (тот же каталог данных).",
        "cli.console_url": "Адрес консоли: {url}",
        "cli.no_runtime_url": "Не удалось найти адрес запущенного экземпляра; нажмите левой кнопкой на значок в трее, чтобы открыть консоль.",
        "ui.title": "AnnaSeed · Полуавтоматическая оболочка для раздачи",
        "ui.consent.title": "Перед началом прочитайте эти 4 пункта",
        "ui.consent.1": "<b>Раздача = отдача.</b> Инструмент скачивает и раздаёт торренты из архива Anna's Archive, большинство из которых — книги и периодика, защищённые авторским правом. Отдача / распространение может нарушать авторское право (в материковом Китае это может затрагивать право на доведение до всеобщего сведения по Закону об авторском праве и даже ст. 217 УК; за рубежом возможны предупреждения провайдера или иски). <b>Участвовать или нет и какие риски принимать — решаете и отвечаете вы сами.</b>",
        "ui.consent.2": "<b>Это занимает место на диске, исходящий канал и время в сети.</b> По умолчанию лимит отдачи 1024 КБ/с и бюджет 50 ГБ — всё это меняется в настройках. Задачи полуавтоматические: сначала «Получить рекомендации», затем вы отмечаете и подтверждаете.",
        "ui.consent.3": "<b>Мёртвые раздачи не выбираются.</b> У раздач без сидов нет доступного источника данных, их не скачать даже по magnet-ссылке; инструмент выбирает только раздачи с 1 и более сидом (по умолчанию — только «исчезающие» с 1–2 сидами).",
        "ui.consent.4": "<b>Только локально, без отчётности.</b> Инструмент не сообщает, что вы раздаёте; при обновлении он обращается только к ветке данных ATor и её зеркалам за списком раздач, а без сети использует встроенную базу.",
        "ui.consent.foot": "Инструмент лишь автоматизирует подбор / добавление / раздачу торрентов, не содержит торрентов или списков книг и не даёт никаких гарантий законности контента.",
        "ui.consent.ok": "Я ознакомился и согласен — продолжить",
        "ui.brand.sub": "Полуавтоматическая раздача · только локально",
        "ui.lang.label": "Язык",
        "ui.data.loading": "Загрузка данных…",
        "ui.btn.refresh_data": "Обновить данные",
        "ui.chk.autostart": "Автозапуск",
        "ui.btn.quit": "Выход",
        "ui.quit.title": "Остановить движок и выйти",
        "ui.h.setup": "1 · Настройки",
        "ui.h.setup.sub": "Свой бюджет, стратегия, лимиты и папка",
        "ui.lbl.path": "Папка сохранения",
        "ui.btn.browse": "Обзор…",
        "ui.btn.open": "Открыть",
        "ui.lbl.budget": "Бюджет места (ГБ)",
        "ui.lbl.strategy": "Стратегия подбора",
        "ui.lbl.scope": "Область подбора",
        "ui.lbl.upload": "Лимит отдачи (КБ/с, 0 = без ограничений)",
        "ui.lbl.download": "Лимит загрузки (КБ/с, 0 = без ограничений)",
        "ui.lbl.maxdl": "Одновременных загрузок",
        "ui.lbl.timeout": "Тайм-аут метаданных (мин)",
        "ui.lbl.port": "Порт BT (после перезапуска)",
        "ui.chk.skipmeta": "Пропускать «метаданные» (только настоящие книги / файлы)",
        "ui.pbh.title": "Совместимость с PeerBanHelper (PBH)",
        "ui.pbh.desc": "AnnaSeed использует встроенный libtorrent, поэтому PBH не может подключиться к нему напрямую; при включении AnnaSeed открывает отдельный порт, совместимый с qBittorrent WebUI — в PBH выберите «qBittorrent». По умолчанию доступ только с этого компьютера.",
        "ui.chk.pbh_enabled": "Включить API, совместимый с qBittorrent",
        "ui.lbl.pbh_port": "Порт API (отдельно от порта BT)",
        "ui.lbl.pbh_user": "Имя пользователя",
        "ui.lbl.pbh_pass": "Пароль",
        "ui.chk.pbh_lan": "Разрешить доступ из локальной сети (для PBH в Docker)",
        "ui.lbl.remaining": "Свободно места:",
        "ui.btn.save": "Сохранить настройки",
        "ui.h.pick": "2 · Подбор (полуавтоматически: рекомендации, затем подтверждение)",
        "ui.btn.recommend": "Получить рекомендации",
        "ui.pick.empty": "Нажмите «Получить рекомендации» — оставшийся бюджет будет заполнен по выбранной стратегии, а кандидаты появятся в списке; отметьте нужные и нажмите «Начать раздачу выбранных».",
        "ui.th.name": "Раздача",
        "ui.th.size": "Размер",
        "ui.th.grade": "Категория",
        "ui.th.seeds": "Сиды/лич.",
        "ui.th.anna": "Оценка Anna",
        "ui.th.trend": "Тренд",
        "ui.th.official": "Офиц.",
        "ui.pick.sel": "Выбрано: {n}, всего {gb} ГБ",
        "ui.btn.pick_clear": "Очистить список",
        "ui.btn.start": "Начать раздачу выбранных",
        "ui.h.tasks": "3 · Мои задачи",
        "ui.chk.deldata": "Удалять скачанные файлы при снятии задачи",
        "ui.th.state": "Состояние",
        "ui.th.progress": "Прогресс",
        "ui.th.uploaded": "Отдано",
        "ui.th.speed": "Скорость",
        "ui.th.peers": "Пиры",
        "ui.th.actions": "Действия",
        "ui.task.empty": "Задач пока нет.",
        "ui.h.heal": "4 · Журнал спасения",
        "ui.heal.empty": "Пока ничего не спасено: после следующего обновления данных (или нажмите «Обновить данные») здесь автоматически появятся раздачи, число сидов которых выросло благодаря вашей раздаче.",
        "ui.th.seeders": "Сиды",
        "ui.th.result": "Результат",
        "ui.h.net": "Состояние сети",
        "ui.btn.porttest": "Проверить доступность порта",
        "ui.h.logs": "Журнал",
        "ui.footer.1": "AnnaSeed v<span id=\"ver2\"></span> · локальный инструмент без телеметрии · список раздач из данных swarm_triage проекта Project-ELYX/ATor.",
        "ui.footer.2": "Инструмент не содержит раздач и не размещает контент; раздача = отдача и может нарушать авторские права — оценивайте риски сами и принимайте последствия. Чтобы остановиться: удалите задачи в «Моих задачах» и закройте программу.",
        "ui.dialog.pickdir": "Выберите папку сохранения",
        "js.lang.auto": "Как в системе",
        "js.data.pill_offline": "Данные: {source} · торрентов: {count} · доступно офлайн",
        "js.data.pill_online": "Данные: срез {time} · торрентов: {count}",
        "js.data.pill_bad": "Данные недоступны — нажмите «Обновить данные»",
        "js.data.source_cache": "кэш",
        "js.data.fetched_at": "получено локально: {time}",
        "js.btn.refreshing": "Обновление…",
        "js.remaining": "{remaining} (выделено {used} / бюджет {budget})",
        "js.stat.seeding": "Раздаётся",
        "js.stat.downloading": "Загружается",
        "js.stat.pending": "В очереди",
        "js.stat.failed": "Прервано",
        "js.stat.uploaded": "Всего отдано",
        "js.stat.used": "Занято / {budget}",
        "js.stat.improved": "Вышли из опасной категории",
        "js.stat.rescued": "Спасено (здоровы)",
        "js.task.retry": "Повторить",
        "js.task.remove": "Убрать",
        "js.heal.sum": "Вышли из опасной категории: {improved}, из них здоровы: {rescued} · всего {gb}",
        "js.heal.recovered": "Снова здоровый",
        "js.heal.left": "Вышел из опасной категории",
        "js.net.incoming": "Входящих соединений: {n} всего ({n10} за 10 мин), последнее — {ago} с назад",
        "js.net.no_incoming": "Входящих соединений пока нет (к вам ещё не подключались или порт недоступен)",
        "js.net.pm_ok": "Проброс порта UPnP/NAT-PMP: успешно",
        "js.net.pm_fail": "Проброс порта UPnP/NAT-PMP: не удалось",
        "js.net.pm_none": "Проброс порта UPnP/NAT-PMP: нет результата (шлюз может не поддерживать)",
        "js.net.listen_failed": " (ошибка прослушивания: {msg})",
        "js.net.line1": "Порт BT <b>{port}</b>{listen} · внешний IP {ip} · {incoming}",
        "js.net.ip_unknown": "неизвестен",
        "js.net.hint": "Если входящих соединений долго нет, раздача будет неэффективной: нажмите «Проверить доступность порта» выше.",
        "js.pbh.title": "Совместимость с PeerBanHelper (PBH)",
        "js.pbh.state_running": "работает",
        "js.pbh.state_stopped": "не запущен{error}",
        "js.pbh.state_error": ": {error}",
        "js.pbh.line": "<hr><b>{title}</b>: {state} · <code>{addr}</code>",
        "js.pbh.add": "<br><span class=\"small\">Добавьте «qBittorrent» в PBH и укажите адрес выше; логин <b>{user}</b> / <b>{pwd}</b>. {lan_note}</span>",
        "js.pbh.lan_on": "Доступ из локальной сети включён; разрешите этот порт в брандмауэре Windows.",
        "js.pbh.lan_off": "Доступ только с этого компьютера.",
        "js.pbh.disabled_line": "<hr><b>{title}</b>: <span class=\"muted\">отключено</span>",
        "js.pbh.this_ip": "<IP этого ПК>",
        "js.pbh.hint": "Адрес подключения PBH: <code>{url}</code> (тип qBittorrent, логин <b>{user}</b> / <b>{pwd}</b>)",
        "js.pbh.error_only": "<span class=\"badred\">{error}</span>",
        "js.pick.summary": "Остаток бюджета <b>{budget}</b> → рекомендовано раздач: <b>{count}</b>, всего <b>{used}</b> ({strategy} / {scope})",
        "js.pick.none": "В этот бюджет не попало ни одной раздачи — увеличьте бюджет или смените стратегию",
        "js.pick.need_select": "Сначала отметьте раздачи, которые хотите сидировать",
        "js.disconnected": "Связь с сервером потеряна",
        "js.save_failed": "Не удалось сохранить",
        "js.settings_saved": "Настройки сохранены",
        "js.autostart_failed": "Не удалось изменить автозапуск",
        "js.refresh_started": "Обновление данных…",
        "js.pickdir_prompt": "Выберите папку в открывшемся окне…",
        "js.open_failed": "Не удалось открыть",
        "js.quit_confirm": "Выйти из AnnaSeed? Раздача остановится.",
        "js.quit_done": "AnnaSeed завершил работу, страницу можно закрыть.",
        "js.started": "Добавлено задач: {added}, всего {gb} ГБ{skipped}",
        "js.started_skipped": " (пропущено: {n})",
        "js.remove_confirm": "Удалить «{name}»?\n{detail}",
        "js.remove_del": "Скачанные файлы также будут удалены.",
        "js.remove_keep": "Скачанные файлы останутся на диске.",
        "js.porttest.running": "Проверка… (до ~25 с)",
        "js.porttest.fail": "Ошибка проверки: {err}",
        "js.porttest.request_failed": "Не удалось выполнить проверку: {err}",
        "js.porttest.unknown_err": "неизвестная ошибка",
        "js.porttest.ok": "✔ Внешние узлы ({reachable}/{checked}) подключились к {ip}:{port} — порт доступен",
        "js.porttest.bad": "✘ Ни один из {checked} внешних узлов не подключился к {ip}:{port} — порт недоступен (раздача будет медленной)",
        "js.porttest.node_ok": "доступен, {time} с",
        "js.porttest.node_bad": "недоступен ({err})",
        "js.porttest.node_line": "<li>{node}: {result}</li>",
        "js.porttest.timeout": "тайм-аут",
        "js.porttest.advice": "Что делать: ① пробросьте TCP+UDP-порт <b>{port}</b> на локальный IP этого ПК в роутере / терминале; ② разрешите порт {port} в брандмауэре Windows; ③ если терминал работает в режиме роутера (двойной NAT), переключите его в мост или пробросьте порт и на внешнем роутере; ④ если ничего не помогло, раздача будет медленнее, но всё равно возможна.",
        "js.porttest.note": "Проверен только TCP (UDP использует тот же порт и тоже требует проброса).",
        "js.porttest.link": " Страница проверки: {link}",
    },
}
