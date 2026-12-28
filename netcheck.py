"""netcheck.py — 端口可达性自检。

思路：本机无法自己测“别人能不能连到我”，所以：
  1) 取公网 IP（ipify → icanhazip → ifconfig.me）
  2) 用 check-host.net 的公开 check-tcp 接口，从若干外部节点 TCP 连接 <公网IP>:<监听端口>
  3) 给出“可达 / 不可达”的结论（只测 TCP；UDP 需同样的端口映射）

提示文本支持多语言：函数接受 lang 参数（zh / en / ru），默认 zh。
"""
from __future__ import annotations

import json
import re
import time
import urllib.request

import i18n

_UA = {"User-Agent": "Mozilla/5.0 (AnnaSeed port-check)", "Accept": "application/json"}
_IP_RE = re.compile(r"^[0-9a-fA-F:.]+$")


def get_public_ip(timeout=6):
    # 多源，含国内可访问的 ipip / ip.sb / 3322；返回文本里可能带“当前 IP：”等标签。
    for url in ("https://api.ipify.org", "https://ipv4.icanhazip.com", "https://ifconfig.me/ip",
                "https://api.ip.sb/ip", "https://ipinfo.io/ip", "https://myip.ipip.net",
                "https://ip.3322.net"):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "AnnaSeed/0.5"})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                text = r.read().decode("utf-8", "replace")
            m = re.search(r"(?<![\d.])((?:\d{1,3}\.){3}\d{1,3})(?![\d.])", text)
            if m:
                return m.group(1)
            ip = text.strip()
            if ip and len(ip) <= 60 and _IP_RE.match(ip):
                return ip
        except Exception:  # noqa: BLE001
            continue
    return ""


def _is_private(ip):
    return (ip.startswith("10.") or ip.startswith("127.") or ip.startswith("192.168.")
            or ip.startswith("169.254.") or ip.startswith("100.")) or (
        ip.startswith("172.") and 16 <= int((ip.split(".") + ["0"])[1] or 0) <= 31)


def check_tcp(host, port, max_nodes=4, total_wait=18.0, timeout=15, lang="zh"):
    """用 check-host.net 从多个外部节点尝试 TCP 连接。返回 dict。"""
    url = "https://check-host.net/check-tcp?host=%s:%d&max_nodes=%d" % (host, int(port), int(max_nodes))
    req = urllib.request.Request(url, headers=_UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        created = json.loads(r.read().decode("utf-8"))
    rid = created.get("request_id")
    if not rid:
        raise RuntimeError(i18n.t(lang, "net.err.no_request_id"))
    node_names = list((created.get("nodes") or {}).keys())
    link = created.get("permanent_link") or ""

    result, deadline = {}, time.time() + total_wait
    while time.time() < deadline:
        time.sleep(2.0)
        req2 = urllib.request.Request("https://check-host.net/check-result/%s" % rid, headers=_UA)
        try:
            with urllib.request.urlopen(req2, timeout=timeout) as r2:
                result = json.loads(r2.read().decode("utf-8")) or {}
        except Exception:  # noqa: BLE001
            continue
        if node_names and all(result.get(n) is not None for n in node_names):
            break

    nodes = []
    for name in node_names:
        v = result.get(name)
        if v is None:
            nodes.append({"node": name, "ok": False, "time": None,
                          "err": i18n.t(lang, "net.node.timeout")})
            continue
        item = v[0] if isinstance(v, list) and v else {}
        if isinstance(item, dict) and item.get("time") is not None and not item.get("error"):
            nodes.append({"node": name, "ok": True, "time": round(float(item["time"]), 3), "err": ""})
        else:
            err = ""
            if isinstance(item, dict):
                err = str(item.get("error") or "")
            nodes.append({"node": name, "ok": False, "time": None,
                          "err": err or i18n.t(lang, "net.node.refused")})
    return {"nodes": nodes, "link": link}


def port_test(port, external_ip="", lang="zh"):
    """完整检测：公网 IP → check-host TCP 探测 → 结论。"""
    port = int(port)
    res = {"ok": False, "port": port, "ip": external_ip or "", "reachable": 0, "checked": 0,
           "nodes": [], "link": "", "error": "", "private_ip": False}
    ip = external_ip or get_public_ip()
    if not ip:
        res["error"] = i18n.t(lang, "net.err.no_public_ip")
        return res
    res["ip"] = ip
    res["private_ip"] = _is_private(ip)
    try:
        out = check_tcp(ip, port, max_nodes=4, lang=lang)
    except Exception as e:  # noqa: BLE001
        res["error"] = i18n.t(lang, "net.err.probe_unreachable", err=e)
        return res
    nodes = out["nodes"]
    res["nodes"] = nodes
    res["link"] = out["link"]
    res["checked"] = len(nodes)
    res["reachable"] = sum(1 for n in nodes if n["ok"])
    res["ok"] = True
    return res
