"""webui.py — 本地控制台（HTTP 服务 + 单页界面）。只监听 127.0.0.1。"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

UI_HTML = r"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>AnnaSeed · 半自动做种壳</title>
<style>
:root{--bg:#f3f4f6;--card:#fff;--ink:#111827;--muted:#6b7280;--line:#e5e7eb;--accent:#2563eb;--accent-d:#1d4ed8}
*{box-sizing:border-box}
[hidden]{display:none !important}
html,body{margin:0}
body{font:14px/1.55 -apple-system,"Segoe UI","Microsoft YaHei",system-ui,sans-serif;background:var(--bg);color:var(--ink)}
.wrap{max-width:1180px;margin:0 auto;padding:0 16px}
.topbar{position:sticky;top:0;z-index:20;background:#fff;border-bottom:1px solid var(--line)}
.topbar-in{display:flex;align-items:center;justify-content:space-between;gap:12px;padding:10px 16px;flex-wrap:wrap}
.brand{font-weight:700;font-size:18px;display:flex;align-items:baseline;gap:8px}
.brand .ver{font-weight:400;font-size:12px;color:var(--muted)}
.brand .sub{font-weight:400;font-size:12px;color:var(--muted)}
.top-right{display:flex;align-items:center;gap:8px;flex-wrap:wrap}
.pill{font-size:12px;color:var(--muted);background:#f3f4f6;border:1px solid var(--line);padding:3px 9px;border-radius:999px}
.pill.bad{color:#b91c1c;border-color:#fecaca;background:#fef2f2}
.pill.warn{color:#92400e;border-color:#fde68a;background:#fffbeb}
.card{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:18px 20px;margin:16px 0;box-shadow:0 1px 2px rgba(0,0,0,.03)}
.card-head{display:flex;align-items:center;justify-content:space-between;gap:12px;margin-bottom:12px;flex-wrap:wrap}
h2{font-size:16px;margin:0}
.muted{color:var(--muted)}
.small{font-size:12px}
.grid{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:12px 16px;margin-bottom:12px}
@media(max-width:900px){.grid{grid-template-columns:repeat(2,minmax(0,1fr))}}
@media(max-width:560px){.grid{grid-template-columns:1fr}}
.field{display:flex;flex-direction:column;gap:4px}
.field.span2{grid-column:span 2}
.field label{font-size:12px;color:var(--muted)}
.field.checkbox{justify-content:flex-end}
.field.checkbox label{font-size:13px;color:var(--ink);display:flex;gap:6px;align-items:center}
input[type=text],input[type=number],select{font:inherit;padding:7px 9px;border:1px solid var(--line);border-radius:8px;background:#fff;color:var(--ink);min-width:0;width:100%}
input[type=text]:focus,input[type=number]:focus,select:focus{outline:2px solid #bfdbfe;border-color:var(--accent)}
.row{display:flex;align-items:center;gap:8px}
.row.between{justify-content:space-between;flex-wrap:wrap}
.field .row input{flex:1}
.btn{font:inherit;padding:7px 14px;border:1px solid var(--line);border-radius:8px;background:#fff;color:var(--ink);cursor:pointer;white-space:nowrap}
.btn:hover{background:#f9fafb}
.btn.primary{background:var(--accent);border-color:var(--accent);color:#fff}
.btn.primary:hover{background:var(--accent-d)}
.btn.small{padding:5px 10px;font-size:13px}
.btn.tiny{padding:2px 8px;font-size:12px;border-radius:6px}
.btn.ghost{background:transparent;color:var(--muted)}
.btn:disabled{opacity:.5;cursor:default}
.chk{font-size:13px;display:flex;align-items:center;gap:5px;white-space:nowrap}
.notice{background:#eff6ff;border:1px solid #bfdbfe;border-radius:8px;padding:8px 12px;margin-bottom:10px}
.table-wrap{overflow:auto;max-height:520px;border:1px solid var(--line);border-radius:8px}
table{width:100%;border-collapse:collapse;font-size:13px}
th,td{padding:7px 9px;border-bottom:1px solid var(--line);text-align:left;vertical-align:top}
th{position:sticky;top:0;background:#f9fafb;font-weight:600;font-size:12px;color:var(--muted);z-index:1}
tr:last-child td{border-bottom:none}
td.name{max-width:420px;word-break:break-all}
td.name .reason{color:#b91c1c;font-size:12px;margin-top:2px}
.badge{display:inline-block;font-size:12px;padding:1px 7px;border-radius:999px;background:#f3f4f6;color:var(--muted);white-space:nowrap}
.badge.ok{background:#dcfce7;color:#166534}
.badge.run{background:#dbeafe;color:#1e40af}
.badge.mut{background:#f3f4f6;color:#4b5563}
.badge.bad{background:#fee2e2;color:#991b1b}
.badge.critical{background:#fee2e2;color:#991b1b}
.badge.endangered{background:#fef3c7;color:#92400e}
.badge.healthy{background:#dcfce7;color:#166534}
.badge.dead{background:#e5e7eb;color:#6b7280}
.bar{height:6px;background:#e5e7eb;border-radius:999px;overflow:hidden;margin-top:4px;min-width:70px}
.bar i{display:block;height:100%;background:var(--accent)}
.stats{display:flex;gap:22px;flex-wrap:wrap;margin-bottom:12px}
.stat{display:flex;flex-direction:column}
.stat b{font-size:20px}
.stat span{font-size:12px;color:var(--muted)}
pre#logs{background:#0f172a;color:#cbd5e1;border-radius:8px;padding:10px 12px;font:12px/1.5 Consolas,monospace;max-height:200px;overflow:auto;margin:0;white-space:pre-wrap;word-break:break-all}
.footer{color:var(--muted);font-size:12px;padding:8px 16px 30px;line-height:1.7}
.modal-backdrop{position:fixed;inset:0;background:rgba(15,23,42,.55);display:flex;align-items:center;justify-content:center;z-index:50;padding:16px}
.modal{background:#fff;border-radius:14px;padding:22px 24px;max-width:720px;width:100%;max-height:90vh;overflow:auto;box-shadow:0 20px 50px rgba(0,0,0,.25)}
.modal h2{margin:0 0 10px}
.modal ol{padding-left:20px;margin:0 0 10px}
.modal li{margin-bottom:8px}
.modal-actions{text-align:right;margin-top:14px}
.toast{position:fixed;left:50%;bottom:26px;transform:translateX(-50%);background:#111827;color:#fff;padding:9px 16px;border-radius:8px;font-size:13px;z-index:60;max-width:90vw}
.toast.err{background:#b91c1c}
.toast.ok{background:#166534}
.good{color:#166534;font-weight:600}
.badred{color:#b91c1c;font-weight:600}
</style>
</head>
<body>

<div id="consent-modal" class="modal-backdrop" hidden>
  <div class="modal">
    <h2>开始之前，请先看这 4 件事</h2>
    <ol>
      <li><b>做种 = 上传。</b>本工具下载并长期做种的，是 Anna's Archive 档案中的种子，其中大部分是受版权保护的书刊。上传 / 传播可能违反著作权法（在中国内地可能涉及《著作权法》信息网络传播权乃至《刑法》第 217 条；境外可能收到 ISP 警告函或面临诉讼）。<b>是否参与、承担何种风险，由你自己判断并负责。</b></li>
      <li><b>会占用你的硬盘、上行带宽和在线时间。</b>默认上传限速 1024 KB/s、空间预算 50 GB，都可以在设置里改；任务半自动：先“生成推荐”，你勾选确认后才开始。</li>
      <li><b>死种不会被选中。</b>没有做种者的种子没有可用的数据源，加磁力也下不动；本工具只选有 1 个以上做种者的种子（默认只选 1–2 个做种者的“濒危”种子）。</li>
      <li><b>纯本地，无上报。</b>不会上报你做种了什么；只在刷新时访问 ATor 的数据分支及其镜像获取种子清单，断网时用内置基线。</li>
    </ol>
    <p class="muted small">本工具只提供选种 / 加种 / 做种的自动化，不内置任何种子或书目，不对内容合法性作任何担保。</p>
    <div class="modal-actions"><button id="btn-consent" class="btn primary">我已了解并同意，继续</button></div>
  </div>
</div>

<header class="topbar">
  <div class="wrap topbar-in">
    <div class="brand">AnnaSeed <span class="ver" id="ver"></span><span class="sub">半自动做种壳 · 纯本地</span></div>
    <div class="top-right">
      <span id="data-pill" class="pill">数据加载中…</span>
      <button id="btn-refresh-data" class="btn small">刷新数据</button>
      <label class="chk"><input type="checkbox" id="chk-autostart"> 开机自启</label>
      <button id="btn-quit" class="btn small ghost" title="停止引擎并退出">退出程序</button>
    </div>
  </div>
</header>

<main class="wrap">

  <section class="card" id="sec-setup">
    <div class="card-head"><h2>1 · 设置</h2><span class="muted small">预算自选 · 方案自选 · 速率自选 · 位置自选</span></div>
    <div class="grid">
      <div class="field span2">
        <label>保存位置</label>
        <div class="row">
          <input id="in-path" type="text" spellcheck="false">
          <button id="btn-pickdir" class="btn small">浏览…</button>
          <button id="btn-openfolder" class="btn small">打开</button>
        </div>
      </div>
      <div class="field">
        <label>空间预算（GB）</label>
        <input id="in-budget" type="number" min="1" step="1">
      </div>
      <div class="field">
        <label>选种方案</label>
        <select id="in-strategy"></select>
      </div>
      <div class="field">
        <label>选种范围</label>
        <select id="in-scope"></select>
      </div>
      <div class="field">
        <label>上传限速（KB/s，0 = 不限）</label>
        <input id="in-upload" type="number" min="0" step="64">
      </div>
      <div class="field">
        <label>下载限速（KB/s，0 = 不限）</label>
        <input id="in-download" type="number" min="0" step="64">
      </div>
      <div class="field">
        <label>并发下载数</label>
        <input id="in-maxdl" type="number" min="1" max="50" step="1">
      </div>
      <div class="field">
        <label>等元数据超时（分钟）</label>
        <input id="in-timeout" type="number" min="1" max="1440" step="1">
      </div>
      <div class="field">
        <label>BT 监听端口（重启生效）</label>
        <input id="in-port" type="number" min="1" max="65535" step="1">
      </div>
      <div class="field checkbox">
        <label><input type="checkbox" id="chk-skipmeta"> 跳过“元数据”种子（只下真正的书刊 / 文件）</label>
      </div>
    </div>
    <div class="card" style="margin-top:12px">
      <b>PeerBanHelper（PBH，反吸血）兼容</b>
      <div class="muted small" style="margin:4px 0 8px">AnnaSeed 内嵌 libtorrent，PBH 连不上；开启后 AnnaSeed 会提供一个独立的 qBittorrent WebUI 兼容端口，PBH 里选「qBittorrent」即可。默认仅本机可访问。</div>
      <div class="grid">
        <div class="field checkbox">
          <label><input type="checkbox" id="chk-pbh-enabled"> 启用 qBittorrent 兼容接口</label>
        </div>
        <div class="field">
          <label>兼容端口（独立于 BT 监听端口）</label>
          <input id="in-pbh-port" type="number" min="1" max="65535" step="1">
        </div>
        <div class="field">
          <label>用户名</label>
          <input id="in-pbh-user" type="text" autocomplete="off">
        </div>
        <div class="field">
          <label>密码</label>
          <input id="in-pbh-pass" type="password" autocomplete="new-password">
        </div>
        <div class="field checkbox">
          <label><input type="checkbox" id="chk-pbh-lan"> 允许局域网访问（PBH 在 Docker 时勾选）</label>
        </div>
      </div>
      <div id="pbh-hint" class="muted small" style="margin-top:8px"></div>
    </div>
    <div class="row between">
      <span class="muted">剩余可分配空间：<b id="remaining">—</b></span>
      <button id="btn-save" class="btn primary">保存设置</button>
    </div>
  </section>

  <section class="card" id="sec-pick">
    <div class="card-head">
      <h2>2 · 选种（半自动：先出推荐，你确认后才开始）</h2>
      <button id="btn-recommend" class="btn primary">生成推荐列表</button>
    </div>
    <div id="pick-empty" class="muted">点“生成推荐列表”——会按上面的方案把剩余预算用满，列出候选种子；你勾选后点“开始做种”。</div>
    <div id="pick-box" hidden>
      <div id="pick-summary" class="notice"></div>
      <div class="table-wrap">
        <table>
          <thead><tr>
            <th style="width:28px"><input type="checkbox" id="chk-pick-all"></th>
            <th>种子名称</th><th style="width:78px">大小</th><th style="width:64px">等级</th>
            <th style="width:86px">做种/下载</th><th style="width:64px">安娜分</th><th style="width:72px">趋势</th><th style="width:48px">官方</th>
          </tr></thead>
          <tbody id="pick-body"></tbody>
        </table>
      </div>
      <div class="row between" style="margin-top:10px">
        <span class="muted">已选 <b id="pick-count">0</b> 个，合计 <b id="pick-sel-gb">0</b> GB</span>
        <div>
          <button id="btn-pick-clear" class="btn small">清空推荐</button>
          <button id="btn-start" class="btn primary">开始做种选中项</button>
        </div>
      </div>
    </div>
  </section>

  <section class="card" id="sec-tasks">
    <div class="card-head">
      <h2>3 · 我的任务</h2>
      <label class="chk"><input type="checkbox" id="chk-deldata"> 移除任务时同时删除已下载的文件</label>
    </div>
    <div id="summary" class="stats"></div>
    <div class="table-wrap">
      <table>
        <thead><tr>
          <th>种子名称</th><th style="width:92px">状态</th><th style="width:78px">大小</th>
          <th style="width:150px">进度</th><th style="width:88px">上传</th><th style="width:96px">速度</th>
          <th style="width:76px">节点</th><th style="width:104px">操作</th>
        </tr></thead>
        <tbody id="task-body"></tbody>
      </table>
    </div>
    <div id="task-empty" class="muted">还没有任务。</div>
  </section>

  <section class="card" id="sec-heal">
    <div class="card-head"><h2>4 · 救治记录</h2><span id="heal-sum" class="muted small"></span></div>
    <div id="heal-empty" class="muted">还没有救治记录：等下一次数据刷新（或点“刷新数据”），如果你的做种让某些种子的做种者数涨上去，这里会自动出现。</div>
    <div id="heal-box" hidden>
      <div class="table-wrap" style="max-height:280px">
        <table>
          <thead><tr><th>种子名称</th><th style="width:78px">大小</th><th style="width:130px">做种者</th><th style="width:190px">结果</th></tr></thead>
          <tbody id="heal-body"></tbody>
        </table>
      </div>
    </div>
  </section>

  <section class="card" id="sec-net">
    <div class="card-head">
      <h2>网络状态</h2>
      <button id="btn-porttest" class="btn small">一键测试端口可达性</button>
    </div>
    <div id="net" class="muted">…</div>
    <div id="porttest-result" class="notice" hidden style="margin-top:10px"></div>
  </section>

  <section class="card" id="sec-logs">
    <div class="card-head"><h2>运行日志</h2></div>
    <pre id="logs"></pre>
  </section>
</main>

<footer class="wrap footer">
  <p>AnnaSeed v<span id="ver2"></span> · 纯本地工具，无任何数据上报 · 种子清单来自 Project-ELYX/ATor 的 swarm_triage 数据。</p>
  <p>本工具不内置种子、不托管内容；做种 = 上传，可能涉及版权法律风险，请自行判断并承担后果。想退出：在“我的任务”里移除任务，并关闭本程序。</p>
</footer>

<div id="toast" class="toast" hidden></div>

<script>
const $ = id => document.getElementById(id);
let S = null, inputsFilled = false, selectsFilled = false, pick = null;
const pickSel = new Set();

function esc(s){ return String(s == null ? '' : s).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c])); }
function fmtSize(gb){
  if (gb == null) return '-';
  gb = Number(gb);
  if (gb >= 1000) return (gb/1000).toFixed(2) + ' TB';
  if (gb >= 1) return (gb >= 100 ? gb.toFixed(1) : gb.toFixed(2)) + ' GB';
  return Math.max(1, Math.round(gb * 1024)) + ' MB';
}
function fmtBytes(n){
  if (!n) return '0';
  const u = ['B','KB','MB','GB','TB']; let i = 0; n = Number(n);
  while (n >= 1024 && i < u.length - 1) { n /= 1024; i++; }
  return (i === 0 ? n : n.toFixed(1)) + ' ' + u[i];
}
function fmtRate(bps){
  if (!bps) return '0 KB/s';
  const kb = bps / 1024;
  return kb >= 1024 ? (kb / 1024).toFixed(2) + ' MB/s' : kb.toFixed(0) + ' KB/s';
}
async function post(path, body){
  const r = await fetch(path, {method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify(body || {})});
  return r.json();
}
let toastTimer = null;
function toast(msg, ok){
  const t = $('toast'); t.textContent = msg;
  t.className = 'toast ' + (ok === false ? 'err' : 'ok'); t.hidden = false;
  clearTimeout(toastTimer); toastTimer = setTimeout(() => { t.hidden = true; }, 4500);
}

function fillSelects(){
  if (selectsFilled) return;
  $('in-strategy').innerHTML = Object.entries(S.strategies).map(([k, v]) => '<option value="' + esc(k) + '">' + esc(v) + '</option>').join('');
  $('in-scope').innerHTML = Object.entries(S.scopes).map(([k, v]) => '<option value="' + esc(k) + '">' + esc(v) + '</option>').join('');
  selectsFilled = true;
}
function fillSettings(s){
  $('in-path').value = s.save_path || '';
  $('in-budget').value = s.budget_gb;
  $('in-strategy').value = s.strategy;
  $('in-scope').value = s.scope;
  $('in-upload').value = s.upload_limit_kb;
  $('in-download').value = s.download_limit_kb;
  $('in-maxdl').value = s.max_downloads;
  $('in-timeout').value = s.metadata_timeout_min;
  $('in-port').value = s.listen_port;
  $('chk-skipmeta').checked = !!s.skip_metadata;
  $('chk-pbh-enabled').checked = !!s.pbh_enabled;
  $('in-pbh-port').value = s.pbh_port;
  $('in-pbh-user').value = s.pbh_user || '';
  $('in-pbh-pass').value = s.pbh_pass || '';
  $('chk-pbh-lan').checked = !!s.pbh_lan;
}

function render(){
  const s = S.settings, sm = S.summary, d = S.data, n = S.net;
  $('ver').textContent = 'v' + S.version; $('ver2').textContent = S.version;

  const pill = $('data-pill');
  if (d.ok) {
    pill.textContent = d.stale
      ? '数据：' + (d.source || '缓存') + ' · ' + d.count + ' 个种子 · 离线可用'
      : '数据：抓取 ' + (d.scrape_time || '—') + ' · ' + d.count + ' 个种子';
  } else pill.textContent = '数据不可用，请点“刷新数据”';
  pill.title = [d.warning || '', d.source, d.fetched_at ? ('本地获取于 ' + d.fetched_at) : '', d.error || ''].filter(Boolean).join(' | ');
  pill.classList.toggle('warn', !!d.ok && !!d.stale);
  pill.classList.toggle('bad', !d.ok);
  $('btn-refresh-data').disabled = !!S.refreshing;
  $('btn-refresh-data').textContent = S.refreshing ? '刷新中…' : '刷新数据';
  $('chk-autostart').checked = !!S.autostart;

  fillSelects();
  if (!inputsFilled) { fillSettings(s); inputsFilled = true; }
  $('remaining').textContent = fmtSize(sm.remaining_gb) + '（已分配 ' + fmtSize(sm.used_gb) + ' / 预算 ' + fmtSize(sm.budget_gb) + '）';

  $('summary').innerHTML =
    '<div class="stat"><b>' + sm.seeding + '</b><span>做种中</span></div>' +
    '<div class="stat"><b>' + sm.downloading + '</b><span>下载中</span></div>' +
    '<div class="stat"><b>' + sm.pending + '</b><span>排队</span></div>' +
    '<div class="stat"><b>' + sm.failed + '</b><span>已放弃</span></div>' +
    '<div class="stat"><b>' + fmtBytes(sm.uploaded) + '</b><span>累计上传</span></div>' +
    '<div class="stat"><b>' + fmtSize(sm.used_gb) + '</b><span>占用 / ' + fmtSize(sm.budget_gb) + '</span></div>' +
    '<div class="stat"><b>' + (sm.improved || 0) + '</b><span>脱离危险档</span></div>' +
    '<div class="stat"><b>' + (sm.rescued || 0) + '</b><span>已救活（恢复健康）</span></div>';

  const tb = $('task-body');
  if (!S.torrents.length) { tb.innerHTML = ''; $('task-empty').hidden = false; }
  else {
    $('task-empty').hidden = true;
    tb.innerHTML = S.torrents.map(t => {
      const pct = Math.round((t.progress || 0) * 1000) / 10;
      const stCls = t.phase === 'failed' ? 'bad' : (t.state === 'seeding' ? 'ok' : (t.phase === 'pending' ? 'mut' : 'run'));
      let rate = '';
      if (t.upload_rate) rate += '↑' + fmtRate(t.upload_rate);
      if (t.download_rate) rate += (rate ? ' ' : '') + '↓' + fmtRate(t.download_rate);
      if (!rate) rate = '—';
      const reason = t.reason ? '<div class="reason">' + esc(t.reason) + '</div>' : '';
      const btns = (t.phase === 'failed' ? '<button class="btn tiny" data-act="retry" data-btih="' + t.btih + '">重试</button> ' : '') +
                   '<button class="btn tiny ghost" data-act="remove" data-btih="' + t.btih + '">移除</button>';
      return '<tr>' +
        '<td class="name" title="' + esc(t.name) + '">' + esc(t.name || t.btih) + reason + '</td>' +
        '<td><span class="badge ' + stCls + '">' + esc(t.state_zh || t.phase) + '</span></td>' +
        '<td>' + fmtSize(t.size) + '</td>' +
        '<td><div class="bar"><i style="width:' + Math.min(100, pct) + '%"></i></div><span class="small muted">' + pct + '%</span></td>' +
        '<td>' + fmtBytes(t.uploaded) + '</td>' +
        '<td class="small">' + rate + '</td>' +
        '<td class="small">' + t.peers + ' / ' + t.seeds + '</td>' +
        '<td>' + btns + '</td>' +
      '</tr>';
    }).join('');
  }

  // 救治记录
  const heals = S.healed || [];
  if (!heals.length) {
    $('heal-body').innerHTML = ''; $('heal-box').hidden = true; $('heal-empty').hidden = false; $('heal-sum').textContent = '';
  } else {
    $('heal-empty').hidden = true; $('heal-box').hidden = false;
    $('heal-sum').textContent = '脱离危险档 ' + (sm.improved || 0) + ' 个，其中恢复健康 ' + (sm.rescued || 0) + ' 个 · 合计 ' + fmtSize(sm.rescued_gb || 0);
    $('heal-body').innerHTML = heals.map(h => {
      const dz = S.danger_zh || {};
      const nowD = h.danger_now || h.danger;
      const badge = h.rescued ? '<span class="badge ok">已恢复健康</span>' : '<span class="badge run">已脱离危险档</span>';
      return '<tr>' +
        '<td class="name" title="' + esc(h.name) + '">' + esc(h.name) + '</td>' +
        '<td>' + fmtSize(h.size) + '</td>' +
        '<td>' + (h.seeders_at_add == null ? '—' : h.seeders_at_add) + ' → ' + (h.seeders_now == null ? '?' : h.seeders_now) + '</td>' +
        '<td>' + badge + ' <span class="small muted">' + esc(dz[h.danger] || h.danger) + ' → ' + esc(dz[nowD] || nowD) + '</span></td>' +
      '</tr>';
    }).join('');
  }

  let inc;
  if (n.incoming) inc = '累计入站 ' + n.incoming + ' 个（最近 10 分钟 ' + (n.incoming_10m || 0) + ' 个），最近一次在 ' + n.last_incoming_ago + ' 秒前';
  else inc = '尚未收到入站连接（可能还没人连你，也可能是端口不可达）';
  let pm;
  if (n.portmap === 'ok') pm = '<span class="good">UPnP/NAT-PMP 端口映射：成功</span>' + (n.portmap_msg ? ' <span class="small muted">' + esc(n.portmap_msg) + '</span>' : '');
  else if (n.portmap === 'fail') pm = '<span class="badred">UPnP/NAT-PMP 端口映射：失败</span>' + (n.portmap_msg ? ' <span class="small muted">' + esc(n.portmap_msg) + '</span>' : '');
  else pm = 'UPnP/NAT-PMP 端口映射：未收到结果（网关可能不支持）';
  const listenTxt = n.listen_ok ? '' : ' <span class="badred">（监听失败：' + esc(n.listen_msg || '') + '）</span>';
  $('net').innerHTML = 'BT 监听端口 <b>' + n.listen_port + '</b>' + listenTxt + ' · 外网 IP ' + esc(n.external_ip || '未知') + ' · ' + esc(inc) +
    '<br>' + pm +
    '<br><span class="small">如果长期收不到入站连接，做种效率会很低：点右上角“一键测试端口可达性”。</span>';

  const pbh = S.pbh || {};
  if (pbh.enabled) {
    const state = pbh.running ? '<span class="good">运行中</span>' : '<span class="badred">未运行' + (pbh.error ? '：' + esc(pbh.error) : '') + '</span>';
    const addr = pbh.lan ? 'http://<此机IP>:' + pbh.port : 'http://127.0.0.1:' + pbh.port;
    $('net').innerHTML += '<hr><b>PeerBanHelper（PBH）兼容</b>：' + state + ' · <code>' + esc(addr) + '</code>' +
      '<br><span class="small">在 PBH 里添加「qBittorrent」，地址填上面这串；账号 <b>' + esc(pbh.user || '') + '</b> / <b>' + esc(s.pbh_pass || '') + '</b>。' +
      (pbh.lan ? '当前已开放局域网，请在 Windows 防火墙放行该端口。' : '当前只允许本机访问。') + '</span>';
  } else {
    $('net').innerHTML += '<hr><b>PeerBanHelper（PBH）兼容</b>：<span class="muted">未启用</span>';
  }
  $('pbh-hint').innerHTML = pbh.running
    ? 'PBH 连接地址：<code>' + esc(pbh.url) + '</code>（类型 qBittorrent，账号 <b>' + esc(pbh.user || '') + '</b> / <b>' + esc(s.pbh_pass || '') + '</b>）'
    : (pbh.error ? '<span class="badred">' + esc(pbh.error) + '</span>' : '');

  $('logs').textContent = (S.logs || []).join('\n');
  $('consent-modal').hidden = !!s.consent;

  if (pick) renderPick();
}

function renderPick(){
  if (!pick || !pick.ok) return;
  $('pick-empty').hidden = true; $('pick-box').hidden = false;
  const sname = (S.strategies || {})[pick.strategy] || pick.strategy;
  const cname = (S.scopes || {})[pick.scope] || pick.scope;
  $('pick-summary').innerHTML = '剩余可分配 <b>' + fmtSize(pick.budget_gb) + '</b> → 推荐 <b>' + pick.count +
    '</b> 个种子，合计 <b>' + fmtSize(pick.used_gb) + '</b>（' + esc(sname) + ' / ' + esc(cname) + '）';
  $('pick-body').innerHTML = pick.items.map(it => {
    const on = pickSel.has(it.btih);
    const dz = (S.danger_zh || {})[it.danger] || it.danger;
    return '<tr>' +
      '<td><input type="checkbox" class="pick-chk" data-btih="' + it.btih + '"' + (on ? ' checked' : '') + '></td>' +
      '<td class="name" title="' + esc(it.name) + '">' + esc(it.name) + '</td>' +
      '<td>' + fmtSize(it.size) + '</td>' +
      '<td><span class="badge ' + esc(it.danger) + '">' + esc(dz) + '</span></td>' +
      '<td>' + it.seeders + ' / ' + it.leechers + '</td>' +
      '<td>' + (it.anna >= 0 ? it.anna.toFixed(2) : '—') + '</td>' +
      '<td class="small">' + esc(it.trend || '') + '</td>' +
      '<td>' + (it.aa ? '✔' : '') + '</td>' +
    '</tr>';
  }).join('');
  let gb = 0; pick.items.forEach(it => { if (pickSel.has(it.btih)) gb += it.size; });
  $('pick-count').textContent = pickSel.size;
  $('pick-sel-gb').textContent = gb.toFixed(2);
  $('chk-pick-all').checked = pickSel.size === pick.items.length && pick.items.length > 0;
}

async function refreshState(){
  try {
    const r = await fetch('/api/state');
    S = await r.json();
    render();
  } catch (e) {
    const p = $('data-pill');
    if (p) { p.textContent = '与后台连接断开'; p.classList.add('bad'); }
  }
}

async function saveSettings(showToast){
  const body = {
    save_path: $('in-path').value.trim(),
    budget_gb: parseFloat($('in-budget').value) || 0,
    strategy: $('in-strategy').value,
    scope: $('in-scope').value,
    upload_limit_kb: parseInt($('in-upload').value) || 0,
    download_limit_kb: parseInt($('in-download').value) || 0,
    max_downloads: parseInt($('in-maxdl').value) || 2,
    metadata_timeout_min: parseInt($('in-timeout').value) || 20,
    listen_port: parseInt($('in-port').value) || 6881,
    skip_metadata: $('chk-skipmeta').checked,
    pbh_enabled: $('chk-pbh-enabled').checked,
    pbh_port: parseInt($('in-pbh-port').value) || 18080,
    pbh_user: $('in-pbh-user').value.trim() || 'annaseed',
    pbh_pass: $('in-pbh-pass').value || 'annaseed',
    pbh_lan: $('chk-pbh-lan').checked
  };
  const r = await post('/api/settings', body);
  if (!r.ok) { if (showToast) toast(r.error || '保存失败', false); return false; }
  if (r.note && showToast) toast(r.note, true);
  inputsFilled = false;
  await refreshState();
  return true;
}

$('btn-consent').addEventListener('click', async () => {
  const r = await post('/api/settings', {consent: true});
  if (!r.ok) { toast('保存失败', false); return; }
  $('consent-modal').hidden = true; inputsFilled = false; refreshState();
});
$('btn-save').addEventListener('click', async () => {
  const ok = await saveSettings(true);
  if (ok) toast('设置已保存', true);
});
$('chk-autostart').addEventListener('change', async e => {
  const r = await post('/api/settings', {autostart: e.target.checked});
  if (!r.ok) toast('设置开机自启失败', false);
  refreshState();
});
$('btn-refresh-data').addEventListener('click', async () => {
  await post('/api/refresh');
  toast('已开始刷新数据…', true);
  refreshState();
});
$('btn-pickdir').addEventListener('click', async () => {
  toast('请在弹出的窗口里选择文件夹…', true);
  const r = await post('/api/pickdir');
  if (r.path) $('in-path').value = r.path;
});
$('btn-openfolder').addEventListener('click', async () => {
  const r = await post('/api/openfolder');
  if (!r.ok) toast(r.error || '打开失败', false);
});
$('btn-quit').addEventListener('click', async () => {
  if (!confirm('确定退出 AnnaSeed？做种会停止。')) return;
  try { await post('/api/quit'); } catch (e) {}
  document.body.innerHTML = '<div style="padding:40px;font:16px sans-serif">AnnaSeed 已退出，可以关闭此页面。</div>';
});

$('btn-recommend').addEventListener('click', async () => {
  const ok = await saveSettings(false);
  if (!ok) return;
  const r = await post('/api/recommend');
  if (!r.ok) { toast(r.error, false); return; }
  pick = r; pickSel.clear(); r.items.forEach(i => pickSel.add(i.btih));
  renderPick();
  if (!r.count) toast('这个预算内没有可选的种子，试试调大预算或换方案', false);
});
$('btn-pick-clear').addEventListener('click', () => {
  pick = null; pickSel.clear();
  $('pick-box').hidden = true; $('pick-empty').hidden = false;
});
$('chk-pick-all').addEventListener('change', e => {
  if (!pick) return;
  pickSel.clear();
  if (e.target.checked) pick.items.forEach(i => pickSel.add(i.btih));
  renderPick();
});
document.addEventListener('change', e => {
  if (e.target.classList && e.target.classList.contains('pick-chk')) {
    if (e.target.checked) pickSel.add(e.target.dataset.btih); else pickSel.delete(e.target.dataset.btih);
    renderPick();
  }
});
$('btn-start').addEventListener('click', async () => {
  if (!pick) return;
  const btihs = pick.items.filter(i => pickSel.has(i.btih)).map(i => i.btih);
  if (!btihs.length) { toast('请先勾选要做种的种子', false); return; }
  const r = await post('/api/start', {btihs});
  if (!r.ok) { toast(r.error, false); return; }
  toast('已加入任务：' + r.added + ' 个，共 ' + r.add_gb + ' GB' + (r.skipped ? '（跳过 ' + r.skipped + ' 个）' : ''), true);
  pick = null; pickSel.clear(); $('pick-box').hidden = true; $('pick-empty').hidden = false;
  refreshState();
});
$('task-body').addEventListener('click', async e => {
  const b = e.target.closest('button[data-act]'); if (!b) return;
  const btih = b.dataset.btih, act = b.dataset.act;
  if (act === 'retry') {
    const r = await post('/api/retry', {btih});
    if (!r.ok) toast(r.error, false);
    refreshState(); return;
  }
  if (act === 'remove') {
    const del = $('chk-deldata').checked;
    const t = (S.torrents || []).find(x => x.btih === btih);
    const name = (t && t.name) ? t.name.slice(0, 60) : btih;
    const msg = '移除「' + name + '」？\n' + (del ? '已下载的文件也会被删除。' : '已下载的文件会保留在磁盘上。');
    if (!confirm(msg)) return;
    const r = await post('/api/remove', {btih, delete_data: del});
    if (!r.ok) toast(r.error, false);
    refreshState();
  }
});

function renderPortTest(r){
  const box = $('porttest-result'); box.hidden = false;
  if (!r.ok) { box.innerHTML = '<span class="badred">测试失败：' + esc(r.error || '未知错误') + '</span>'; return; }
  const head = r.reachable > 0
    ? '<span class="good">✔ 外部节点 ' + r.reachable + '/' + r.checked + ' 能连到 ' + esc(r.ip) + ':' + r.port + ' —— 端口可达</span>'
    : '<span class="badred">✘ 外部 ' + r.checked + ' 个节点都连不上 ' + esc(r.ip) + ':' + r.port + ' —— 端口不可达（做种效率会很差）</span>';
  const nodes = (r.nodes || []).map(n => '<li>' + esc(n.node) + '：' + (n.ok ? ('通，' + n.time + ' 秒') : ('不通（' + esc(n.err || '超时') + '）')) + '</li>').join('');
  let extra = '';
  if (r.reachable === 0) {
    extra = '<div class="small" style="margin-top:6px">怎么办：① 在路由器 / 光猫里把 <b>' + r.port + '</b> 的 TCP+UDP 端口映射（转发）到本机内网 IP；② Windows 防火墙放行 ' + r.port + ' 端口；③ 如果光猫是路由模式（双层 NAT），改桥接或在外层也做映射；④ 实在不行，做种效率会受限，但仍可参与。</div>';
  }
  box.innerHTML = head +
    (nodes ? '<ul class="small" style="margin:6px 0 0;padding-left:20px">' + nodes + '</ul>' : '') + extra +
    '<div class="small muted" style="margin-top:6px">只测了 TCP（UDP 用同一个端口，同样需要映射）。' + (r.link ? ' 检测页面：' + esc(r.link) : '') + '</div>';
}
$('btn-porttest').addEventListener('click', async () => {
  const btn = $('btn-porttest'); btn.disabled = true;
  const old = btn.textContent; btn.textContent = '测试中…（最多约 25 秒）';
  try {
    const r = await post('/api/port_test');
    renderPortTest(r);
  } catch (e) {
    $('porttest-result').hidden = false;
    $('porttest-result').innerHTML = '<span class="badred">测试请求失败：' + esc(e.message || e) + '</span>';
  }
  btn.disabled = false; btn.textContent = old;
});

refreshState().then(() => setInterval(refreshState, 2000));
</script>
</body>
</html>
"""


def pick_directory(initial=""):
    """原生文件夹选择框（Windows 下在请求线程里临时建一个 Tk）。"""
    try:
        import tkinter as tk
        from tkinter import filedialog
        root = tk.Tk()
        root.withdraw()
        try:
            root.attributes("-topmost", True)
        except Exception:  # noqa: BLE001
            pass
        start = initial if initial and os.path.isdir(initial) else os.path.expanduser("~")
        p = filedialog.askdirectory(initialdir=start, title="选择保存位置")
        try:
            root.destroy()
        except Exception:  # noqa: BLE001
            pass
        return os.path.normpath(p) if p else ""
    except Exception:  # noqa: BLE001
        return ""


def open_folder(path):
    try:
        if not path:
            return {"ok": False, "error": "没有保存位置"}
        os.makedirs(path, exist_ok=True)
        if os.name == "nt":
            os.startfile(path)  # noqa: S606
        elif sys.platform == "darwin":
            subprocess.Popen(["open", path])
        else:
            subprocess.Popen(["xdg-open", path])
        return {"ok": True}
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "error": str(e)}


class Handler(BaseHTTPRequestHandler):
    server_version = "AnnaSeed/0.1"
    app = None

    def log_message(self, fmt, *args):  # 静音
        pass

    def _send(self, code, body, ctype="application/json; charset=utf-8"):
        if isinstance(body, str):
            body = body.encode("utf-8")
        try:
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)
        except Exception:  # noqa: BLE001
            pass

    def _delegate_qb(self, method):
        """把 /api/v2/* 委托给 qBittorrent 兼容层（PBH 一般用独立端口）。"""
        import qbapi
        qb = qbapi.QBHandler.__new__(qbapi.QBHandler)
        qb.request = self.request
        qb.client_address = self.client_address
        qb.server = self.server
        qb.command = self.command
        qb.path = self.path
        qb.headers = self.headers
        qb.wfile = self.wfile
        qb.rfile = self.rfile
        qb.close_connection = self.close_connection
        qb.requestline = self.requestline
        qb.request_version = self.request_version
        qb.server_version = "qBittorrent/4.6.7"
        qb.sys_version = ""
        if method == "GET":
            qb.do_GET()
        else:
            qb.do_POST()

    def _json(self, obj, code=200):
        self._send(code, json.dumps(obj, ensure_ascii=False))

    def _body(self):
        try:
            n = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            n = 0
        if n <= 0:
            return {}
        try:
            return json.loads(self.rfile.read(min(n, 4_000_000)).decode("utf-8"))
        except Exception:  # noqa: BLE001
            return {}

    def do_GET(self):  # noqa: N802
        path = self.path.split("?", 1)[0]
        if path in ("/", "/index.html"):
            self._send(200, UI_HTML, "text/html; charset=utf-8")
        elif path == "/api/state":
            self._json(self.app.snapshot())
        elif path == "/favicon.ico":
            self._send(204, b"")
        elif path.startswith("/api/v2/"):
            self._delegate_qb("GET")
        else:
            self._json({"ok": False, "error": "not found"}, 404)

    def do_POST(self):  # noqa: N802
        path = self.path.split("?", 1)[0]
        app = self.app
        if path.startswith("/api/v2/"):
            return self._delegate_qb("POST")
        try:
            body = self._body()
            if path == "/api/settings":
                res = app.update_settings(body)
            elif path == "/api/recommend":
                res = app.recommend_payload()
            elif path == "/api/start":
                res = app.start_btihs(body.get("btihs") or [])
            elif path == "/api/remove":
                res = app.remove_one(body.get("btih"), bool(body.get("delete_data")))
            elif path == "/api/retry":
                res = app.retry(body.get("btih"))
            elif path == "/api/refresh":
                res = {"ok": True, "started": app.start_refresh_bg()}
            elif path == "/api/port_test":
                res = app.port_test()
            elif path == "/api/pickdir":
                res = {"ok": True, "path": pick_directory(app.settings.get("save_path", ""))}
            elif path == "/api/openfolder":
                res = open_folder(app.settings.get("save_path", ""))
            elif path == "/api/quit":
                app.stop_event.set()
                res = {"ok": True}
            else:
                res = {"ok": False, "error": "not found"}
            self._json(res)
        except Exception as e:  # noqa: BLE001
            self._json({"ok": False, "error": str(e)}, 500)


def start_server(app, port=0):
    Handler.app = app
    srv = ThreadingHTTPServer(("127.0.0.1", int(port or 0)), Handler)
    srv.daemon_threads = True
    t = threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.3},
                         daemon=True, name="annaseed-http")
    t.start()
    return srv, srv.server_address[1]
