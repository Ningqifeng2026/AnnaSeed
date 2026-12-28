"""webui.py — 本地控制台（HTTP 服务 + 单页界面）。只监听 127.0.0.1。

界面支持简体中文 / English / Русский：静态文本用 {{ui.*}} 占位符在服务端渲染，
动态文本通过注入的 I18N 表在页面里用 T(key, vars) 取用。
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import i18n

UI_HTML = r"""<!doctype html>
<html lang="__HTML_LANG__">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{{ui.title}}</title>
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
.lang-sel{width:auto;padding:5px 8px;font-size:13px;color:var(--muted)}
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
    <h2>{{ui.consent.title}}</h2>
    <ol>
      <li>{{ui.consent.1}}</li>
      <li>{{ui.consent.2}}</li>
      <li>{{ui.consent.3}}</li>
      <li>{{ui.consent.4}}</li>
    </ol>
    <p class="muted small">{{ui.consent.foot}}</p>
    <div class="modal-actions"><button id="btn-consent" class="btn primary">{{ui.consent.ok}}</button></div>
  </div>
</div>

<header class="topbar">
  <div class="wrap topbar-in">
    <div class="brand">AnnaSeed <span class="ver" id="ver"></span><span class="sub">{{ui.brand.sub}}</span></div>
    <div class="top-right">
      <span id="data-pill" class="pill">{{ui.data.loading}}</span>
      <button id="btn-refresh-data" class="btn small">{{ui.btn.refresh_data}}</button>
      <label class="chk"><input type="checkbox" id="chk-autostart"> {{ui.chk.autostart}}</label>
      <select id="in-lang" class="lang-sel" title="{{ui.lang.label}}" aria-label="{{ui.lang.label}}">
        <option value="auto">{{js.lang.auto}}</option>
        <option value="zh">简体中文</option>
        <option value="en">English</option>
        <option value="ru">Русский</option>
      </select>
      <button id="btn-quit" class="btn small ghost" title="{{ui.quit.title}}">{{ui.btn.quit}}</button>
    </div>
  </div>
</header>

<main class="wrap">

  <section class="card" id="sec-setup">
    <div class="card-head"><h2>{{ui.h.setup}}</h2><span class="muted small">{{ui.h.setup.sub}}</span></div>
    <div class="grid">
      <div class="field span2">
        <label>{{ui.lbl.path}}</label>
        <div class="row">
          <input id="in-path" type="text" spellcheck="false">
          <button id="btn-pickdir" class="btn small">{{ui.btn.browse}}</button>
          <button id="btn-openfolder" class="btn small">{{ui.btn.open}}</button>
        </div>
      </div>
      <div class="field">
        <label>{{ui.lbl.budget}}</label>
        <input id="in-budget" type="number" min="1" step="1">
      </div>
      <div class="field">
        <label>{{ui.lbl.strategy}}</label>
        <select id="in-strategy"></select>
      </div>
      <div class="field">
        <label>{{ui.lbl.scope}}</label>
        <select id="in-scope"></select>
      </div>
      <div class="field">
        <label>{{ui.lbl.upload}}</label>
        <input id="in-upload" type="number" min="0" step="64">
      </div>
      <div class="field">
        <label>{{ui.lbl.download}}</label>
        <input id="in-download" type="number" min="0" step="64">
      </div>
      <div class="field">
        <label>{{ui.lbl.maxdl}}</label>
        <input id="in-maxdl" type="number" min="1" max="50" step="1">
      </div>
      <div class="field">
        <label>{{ui.lbl.timeout}}</label>
        <input id="in-timeout" type="number" min="1" max="1440" step="1">
      </div>
      <div class="field">
        <label>{{ui.lbl.port}}</label>
        <input id="in-port" type="number" min="1" max="65535" step="1">
      </div>
      <div class="field checkbox">
        <label><input type="checkbox" id="chk-skipmeta"> {{ui.chk.skipmeta}}</label>
      </div>
    </div>
    <div class="card" style="margin-top:12px">
      <b>{{ui.pbh.title}}</b>
      <div class="muted small" style="margin:4px 0 8px">{{ui.pbh.desc}}</div>
      <div class="grid">
        <div class="field checkbox">
          <label><input type="checkbox" id="chk-pbh-enabled"> {{ui.chk.pbh_enabled}}</label>
        </div>
        <div class="field">
          <label>{{ui.lbl.pbh_port}}</label>
          <input id="in-pbh-port" type="number" min="1" max="65535" step="1">
        </div>
        <div class="field">
          <label>{{ui.lbl.pbh_user}}</label>
          <input id="in-pbh-user" type="text" autocomplete="off">
        </div>
        <div class="field">
          <label>{{ui.lbl.pbh_pass}}</label>
          <input id="in-pbh-pass" type="password" autocomplete="new-password">
        </div>
        <div class="field checkbox">
          <label><input type="checkbox" id="chk-pbh-lan"> {{ui.chk.pbh_lan}}</label>
        </div>
      </div>
      <div id="pbh-hint" class="muted small" style="margin-top:8px"></div>
    </div>
    <div class="row between">
      <span class="muted">{{ui.lbl.remaining}}<b id="remaining">—</b></span>
      <button id="btn-save" class="btn primary">{{ui.btn.save}}</button>
    </div>
  </section>

  <section class="card" id="sec-pick">
    <div class="card-head">
      <h2>{{ui.h.pick}}</h2>
      <button id="btn-recommend" class="btn primary">{{ui.btn.recommend}}</button>
    </div>
    <div id="pick-empty" class="muted">{{ui.pick.empty}}</div>
    <div id="pick-box" hidden>
      <div id="pick-summary" class="notice"></div>
      <div class="table-wrap">
        <table>
          <thead><tr>
            <th style="width:28px"><input type="checkbox" id="chk-pick-all"></th>
            <th>{{ui.th.name}}</th><th style="width:78px">{{ui.th.size}}</th><th style="width:64px">{{ui.th.grade}}</th>
            <th style="width:86px">{{ui.th.seeds}}</th><th style="width:64px">{{ui.th.anna}}</th><th style="width:72px">{{ui.th.trend}}</th><th style="width:48px">{{ui.th.official}}</th>
          </tr></thead>
          <tbody id="pick-body"></tbody>
        </table>
      </div>
      <div class="row between" style="margin-top:10px">
        <span class="muted" id="pick-sel-text"></span>
        <div>
          <button id="btn-pick-clear" class="btn small">{{ui.btn.pick_clear}}</button>
          <button id="btn-start" class="btn primary">{{ui.btn.start}}</button>
        </div>
      </div>
    </div>
  </section>

  <section class="card" id="sec-tasks">
    <div class="card-head">
      <h2>{{ui.h.tasks}}</h2>
      <label class="chk"><input type="checkbox" id="chk-deldata"> {{ui.chk.deldata}}</label>
    </div>
    <div id="summary" class="stats"></div>
    <div class="table-wrap">
      <table>
        <thead><tr>
          <th>{{ui.th.name}}</th><th style="width:92px">{{ui.th.state}}</th><th style="width:78px">{{ui.th.size}}</th>
          <th style="width:150px">{{ui.th.progress}}</th><th style="width:88px">{{ui.th.uploaded}}</th><th style="width:96px">{{ui.th.speed}}</th>
          <th style="width:76px">{{ui.th.peers}}</th><th style="width:104px">{{ui.th.actions}}</th>
        </tr></thead>
        <tbody id="task-body"></tbody>
      </table>
    </div>
    <div id="task-empty" class="muted">{{ui.task.empty}}</div>
  </section>

  <section class="card" id="sec-heal">
    <div class="card-head"><h2>{{ui.h.heal}}</h2><span id="heal-sum" class="muted small"></span></div>
    <div id="heal-empty" class="muted">{{ui.heal.empty}}</div>
    <div id="heal-box" hidden>
      <div class="table-wrap" style="max-height:280px">
        <table>
          <thead><tr><th>{{ui.th.name}}</th><th style="width:78px">{{ui.th.size}}</th><th style="width:130px">{{ui.th.seeders}}</th><th style="width:190px">{{ui.th.result}}</th></tr></thead>
          <tbody id="heal-body"></tbody>
        </table>
      </div>
    </div>
  </section>

  <section class="card" id="sec-net">
    <div class="card-head">
      <h2>{{ui.h.net}}</h2>
      <button id="btn-porttest" class="btn small">{{ui.btn.porttest}}</button>
    </div>
    <div id="net" class="muted">…</div>
    <div id="porttest-result" class="notice" hidden style="margin-top:10px"></div>
  </section>

  <section class="card" id="sec-logs">
    <div class="card-head"><h2>{{ui.h.logs}}</h2></div>
    <pre id="logs"></pre>
  </section>
</main>

<footer class="wrap footer">
  <p>{{ui.footer.1}}</p>
  <p>{{ui.footer.2}}</p>
</footer>

<div id="toast" class="toast" hidden></div>

<script>
const I18N = __I18N_JSON__;
const LANG = "__LANG__";
const $ = id => document.getElementById(id);
let S = null, inputsFilled = false, selectsFilled = false, pick = null;
const pickSel = new Set();

function T(key, vars){
  let s = Object.prototype.hasOwnProperty.call(I18N, key) ? I18N[key] : key;
  if (vars) s = s.replace(/\{(\w+)\}/g, (m, k) => (vars[k] != null ? String(vars[k]) : m));
  return s;
}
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
  $('in-lang').value = S.lang_setting || 'auto';
}

function render(){
  const s = S.settings, sm = S.summary, d = S.data, n = S.net;
  $('ver').textContent = 'v' + S.version; $('ver2').textContent = S.version;

  const pill = $('data-pill');
  if (d.ok) {
    pill.textContent = d.stale
      ? T('js.data.pill_offline', {source: d.source || T('js.data.source_cache'), count: d.count})
      : T('js.data.pill_online', {time: d.scrape_time || '—', count: d.count});
  } else pill.textContent = T('js.data.pill_bad');
  pill.title = [d.warning || '', d.source, d.fetched_at ? T('js.data.fetched_at', {time: d.fetched_at}) : '', d.error || ''].filter(Boolean).join(' | ');
  pill.classList.toggle('warn', !!d.ok && !!d.stale);
  pill.classList.toggle('bad', !d.ok);
  $('btn-refresh-data').disabled = !!S.refreshing;
  $('btn-refresh-data').textContent = S.refreshing ? T('js.btn.refreshing') : T('ui.btn.refresh_data');
  $('chk-autostart').checked = !!S.autostart;

  fillSelects();
  if (!inputsFilled) { fillSettings(s); inputsFilled = true; }
  $('remaining').textContent = T('js.remaining', {remaining: fmtSize(sm.remaining_gb), used: fmtSize(sm.used_gb), budget: fmtSize(sm.budget_gb)});

  $('summary').innerHTML =
    '<div class="stat"><b>' + sm.seeding + '</b><span>' + esc(T('js.stat.seeding')) + '</span></div>' +
    '<div class="stat"><b>' + sm.downloading + '</b><span>' + esc(T('js.stat.downloading')) + '</span></div>' +
    '<div class="stat"><b>' + sm.pending + '</b><span>' + esc(T('js.stat.pending')) + '</span></div>' +
    '<div class="stat"><b>' + sm.failed + '</b><span>' + esc(T('js.stat.failed')) + '</span></div>' +
    '<div class="stat"><b>' + fmtBytes(sm.uploaded) + '</b><span>' + esc(T('js.stat.uploaded')) + '</span></div>' +
    '<div class="stat"><b>' + fmtSize(sm.used_gb) + '</b><span>' + esc(T('js.stat.used', {budget: fmtSize(sm.budget_gb)})) + '</span></div>' +
    '<div class="stat"><b>' + (sm.improved || 0) + '</b><span>' + esc(T('js.stat.improved')) + '</span></div>' +
    '<div class="stat"><b>' + (sm.rescued || 0) + '</b><span>' + esc(T('js.stat.rescued')) + '</span></div>';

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
      const btns = (t.phase === 'failed' ? '<button class="btn tiny" data-act="retry" data-btih="' + t.btih + '">' + esc(T('js.task.retry')) + '</button> ' : '') +
                   '<button class="btn tiny ghost" data-act="remove" data-btih="' + t.btih + '">' + esc(T('js.task.remove')) + '</button>';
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

  // rescue log
  const heals = S.healed || [];
  if (!heals.length) {
    $('heal-body').innerHTML = ''; $('heal-box').hidden = true; $('heal-empty').hidden = false; $('heal-sum').textContent = '';
  } else {
    $('heal-empty').hidden = true; $('heal-box').hidden = false;
    $('heal-sum').textContent = T('js.heal.sum', {improved: sm.improved || 0, rescued: sm.rescued || 0, gb: fmtSize(sm.rescued_gb || 0)});
    $('heal-body').innerHTML = heals.map(h => {
      const dz = S.danger_zh || {};
      const nowD = h.danger_now || h.danger;
      const badge = h.rescued ? '<span class="badge ok">' + esc(T('js.heal.recovered')) + '</span>' : '<span class="badge run">' + esc(T('js.heal.left')) + '</span>';
      return '<tr>' +
        '<td class="name" title="' + esc(h.name) + '">' + esc(h.name) + '</td>' +
        '<td>' + fmtSize(h.size) + '</td>' +
        '<td>' + (h.seeders_at_add == null ? '—' : h.seeders_at_add) + ' → ' + (h.seeders_now == null ? '?' : h.seeders_now) + '</td>' +
        '<td>' + badge + ' <span class="small muted">' + esc(dz[h.danger] || h.danger) + ' → ' + esc(dz[nowD] || nowD) + '</span></td>' +
      '</tr>';
    }).join('');
  }

  let inc;
  if (n.incoming) inc = T('js.net.incoming', {n: n.incoming, n10: n.incoming_10m || 0, ago: n.last_incoming_ago});
  else inc = T('js.net.no_incoming');
  let pm;
  if (n.portmap === 'ok') pm = '<span class="good">' + esc(T('js.net.pm_ok')) + '</span>' + (n.portmap_msg ? ' <span class="small muted">' + esc(n.portmap_msg) + '</span>' : '');
  else if (n.portmap === 'fail') pm = '<span class="badred">' + esc(T('js.net.pm_fail')) + '</span>' + (n.portmap_msg ? ' <span class="small muted">' + esc(n.portmap_msg) + '</span>' : '');
  else pm = esc(T('js.net.pm_none'));
  const listenTxt = n.listen_ok ? '' : ' <span class="badred">' + esc(T('js.net.listen_failed', {msg: n.listen_msg || ''})) + '</span>';
  $('net').innerHTML = T('js.net.line1', {port: n.listen_port, listen: listenTxt, ip: esc(n.external_ip || T('js.net.ip_unknown')), incoming: esc(inc)}) +
    '<br>' + pm +
    '<br><span class="small">' + esc(T('js.net.hint')) + '</span>';

  const pbh = S.pbh || {};
  if (pbh.enabled) {
    const state = pbh.running ? '<span class="good">' + esc(T('js.pbh.state_running')) + '</span>'
      : '<span class="badred">' + esc(T('js.pbh.state_stopped', {error: pbh.error ? T('js.pbh.state_error', {error: pbh.error}) : ''})) + '</span>';
    const addr = pbh.lan ? ('http://' + T('js.pbh.this_ip') + ':' + pbh.port) : ('http://127.0.0.1:' + pbh.port);
    const lanNote = pbh.lan ? T('js.pbh.lan_on') : T('js.pbh.lan_off');
    $('net').innerHTML += T('js.pbh.line', {title: esc(T('js.pbh.title')), state: state, addr: esc(addr)}) +
      T('js.pbh.add', {user: esc(pbh.user || ''), pwd: esc(s.pbh_pass || ''), lan_note: esc(lanNote)});
  } else {
    $('net').innerHTML += T('js.pbh.disabled_line', {title: esc(T('js.pbh.title'))});
  }
  $('pbh-hint').innerHTML = pbh.running
    ? T('js.pbh.hint', {url: esc(pbh.url), user: esc(pbh.user || ''), pwd: esc(s.pbh_pass || '')})
    : (pbh.error ? T('js.pbh.error_only', {error: esc(pbh.error)}) : '');

  $('logs').textContent = (S.logs || []).join('\n');
  $('consent-modal').hidden = !!s.consent;

  if (pick) renderPick();
}

function renderPick(){
  if (!pick || !pick.ok) return;
  $('pick-empty').hidden = true; $('pick-box').hidden = false;
  const sname = (S.strategies || {})[pick.strategy] || pick.strategy;
  const cname = (S.scopes || {})[pick.scope] || pick.scope;
  $('pick-summary').innerHTML = T('js.pick.summary', {budget: fmtSize(pick.budget_gb), count: pick.count, used: fmtSize(pick.used_gb), strategy: esc(sname), scope: esc(cname)});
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
  $('pick-sel-text').textContent = T('ui.pick.sel', {n: pickSel.size, gb: gb.toFixed(2)});
  $('chk-pick-all').checked = pickSel.size === pick.items.length && pick.items.length > 0;
}

async function refreshState(){
  try {
    const r = await fetch('/api/state');
    S = await r.json();
    render();
  } catch (e) {
    const p = $('data-pill');
    if (p) { p.textContent = T('js.disconnected'); p.classList.add('bad'); }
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
    pbh_lan: $('chk-pbh-lan').checked,
    lang: $('in-lang').value
  };
  const r = await post('/api/settings', body);
  if (!r.ok) { if (showToast) toast(r.error || T('js.save_failed'), false); return false; }
  if (r.note && showToast) toast(r.note, true);
  inputsFilled = false;
  await refreshState();
  return r;
}

$('btn-consent').addEventListener('click', async () => {
  const r = await post('/api/settings', {consent: true});
  if (!r.ok) { toast(T('js.save_failed'), false); return; }
  $('consent-modal').hidden = true; inputsFilled = false; refreshState();
});
$('btn-save').addEventListener('click', async () => {
  const before = S ? (S.lang_setting || 'auto') : 'auto';
  const r = await saveSettings(true);
  if (r) {
    toast(T('js.settings_saved'), true);
    const after = S ? (S.lang_setting || 'auto') : 'auto';
    if (r.lang_changed || before !== after) setTimeout(() => location.reload(), 450);
  }
});
$('chk-autostart').addEventListener('change', async e => {
  const r = await post('/api/settings', {autostart: e.target.checked});
  if (!r.ok) toast(T('js.autostart_failed'), false);
  refreshState();
});
$('btn-refresh-data').addEventListener('click', async () => {
  await post('/api/refresh');
  toast(T('js.refresh_started'), true);
  refreshState();
});
$('btn-pickdir').addEventListener('click', async () => {
  toast(T('js.pickdir_prompt'), true);
  const r = await post('/api/pickdir');
  if (r.path) $('in-path').value = r.path;
});
$('btn-openfolder').addEventListener('click', async () => {
  const r = await post('/api/openfolder');
  if (!r.ok) toast(r.error || T('js.open_failed'), false);
});
$('btn-quit').addEventListener('click', async () => {
  if (!confirm(T('js.quit_confirm'))) return;
  try { await post('/api/quit'); } catch (e) {}
  document.body.innerHTML = '<div style="padding:40px;font:16px sans-serif">' + esc(T('js.quit_done')) + '</div>';
});

$('btn-recommend').addEventListener('click', async () => {
  const ok = await saveSettings(false);
  if (!ok) return;
  const r = await post('/api/recommend');
  if (!r.ok) { toast(r.error, false); return; }
  pick = r; pickSel.clear(); r.items.forEach(i => pickSel.add(i.btih));
  renderPick();
  if (!r.count) toast(T('js.pick.none'), false);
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
  if (!btihs.length) { toast(T('js.pick.need_select'), false); return; }
  const r = await post('/api/start', {btihs});
  if (!r.ok) { toast(r.error, false); return; }
  toast(T('js.started', {added: r.added, gb: r.add_gb, skipped: r.skipped ? T('js.started_skipped', {n: r.skipped}) : ''}), true);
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
    const msg = T('js.remove_confirm', {name: name, detail: del ? T('js.remove_del') : T('js.remove_keep')});
    if (!confirm(msg)) return;
    const r = await post('/api/remove', {btih, delete_data: del});
    if (!r.ok) toast(r.error, false);
    refreshState();
  }
});

function renderPortTest(r){
  const box = $('porttest-result'); box.hidden = false;
  if (!r.ok) { box.innerHTML = '<span class="badred">' + esc(T('js.porttest.fail', {err: r.error || T('js.porttest.unknown_err')})) + '</span>'; return; }
  const head = r.reachable > 0
    ? '<span class="good">' + esc(T('js.porttest.ok', {reachable: r.reachable, checked: r.checked, ip: r.ip, port: r.port})) + '</span>'
    : '<span class="badred">' + esc(T('js.porttest.bad', {checked: r.checked, ip: r.ip, port: r.port})) + '</span>';
  const nodes = (r.nodes || []).map(n => T('js.porttest.node_line', {
    node: esc(n.node),
    result: n.ok ? esc(T('js.porttest.node_ok', {time: n.time})) : esc(T('js.porttest.node_bad', {err: n.err || T('js.porttest.timeout')}))
  })).join('');
  let extra = '';
  if (r.reachable === 0) {
    extra = '<div class="small" style="margin-top:6px">' + T('js.porttest.advice', {port: r.port}) + '</div>';
  }
  box.innerHTML = head +
    (nodes ? '<ul class="small" style="margin:6px 0 0;padding-left:20px">' + nodes + '</ul>' : '') + extra +
    '<div class="small muted" style="margin-top:6px">' + esc(T('js.porttest.note')) + (r.link ? esc(T('js.porttest.link', {link: r.link})) : '') + '</div>';
}
$('btn-porttest').addEventListener('click', async () => {
  const btn = $('btn-porttest'); btn.disabled = true;
  const old = btn.textContent; btn.textContent = T('js.porttest.running');
  try {
    const r = await post('/api/port_test');
    renderPortTest(r);
  } catch (e) {
    $('porttest-result').hidden = false;
    $('porttest-result').innerHTML = '<span class="badred">' + esc(T('js.porttest.request_failed', {err: e.message || e})) + '</span>';
  }
  btn.disabled = false; btn.textContent = old;
});

refreshState().then(() => setInterval(refreshState, 2000));
</script>
</body>
</html>
"""

_HTML_LANG = {"zh": "zh-CN", "en": "en", "ru": "ru"}
_PLACEHOLDER_RE = re.compile(r"\{\{([a-zA-Z0-9_.]+)\}\}")


def render_html(lang="zh"):
    """把模板里的 {{ui.*}} 占位符与 I18N / LANG 注入为指定语言的页面。"""
    lang = lang if lang in i18n.LANGS else "zh"
    table = i18n.MESSAGES[lang]
    html = _PLACEHOLDER_RE.sub(lambda m: table.get(m.group(1), i18n.t("zh", m.group(1))), UI_HTML)
    js = json.dumps(table, ensure_ascii=False).replace("</", "<\\/")
    html = html.replace("__HTML_LANG__", _HTML_LANG.get(lang, "zh-CN"))
    html = html.replace("__I18N_JSON__", js).replace("__LANG__", lang)
    return html


def _pick_directory_mac(initial="", lang="zh"):
    """macOS 原生「选取文件夹」对话框：走 osascript，不开 Tk。

    Tk 在 macOS 上必须在主线程创建窗口，而这里是在 HTTP 请求线程里调用的（会崩 / 卡死），
    所以改用 AppleScript 的 choose folder —— 对话框由 osascript 子进程弹出，任意线程可调。
    用户取消时 osascript 返回非 0，按「没选」处理。
    """
    title = i18n.t(lang, "ui.dialog.pickdir")

    def _q(s):
        return str(s).replace("\\", "\\\\").replace('"', '\\"')

    start = initial if initial and os.path.isdir(initial) else os.path.expanduser("~")
    script = ('POSIX path of (choose folder with prompt "%s" default location (POSIX file "%s"))'
              % (_q(title), _q(start)))
    try:
        r = subprocess.run(["osascript", "-e", script], capture_output=True, text=True, timeout=600)
    except Exception:  # noqa: BLE001
        return ""
    if r.returncode != 0:
        return ""
    p = (r.stdout or "").strip()
    if not p:
        return ""
    return os.path.normpath(p.rstrip("/") or "/")


def pick_directory(initial="", lang="zh"):
    """原生文件夹选择框（Windows / Linux 下在请求线程里临时建一个 Tk；macOS 用 osascript）。"""
    if sys.platform == "darwin":
        return _pick_directory_mac(initial, lang)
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
        p = filedialog.askdirectory(initialdir=start, title=i18n.t(lang, "ui.dialog.pickdir"))
        try:
            root.destroy()
        except Exception:  # noqa: BLE001
            pass
        return os.path.normpath(p) if p else ""
    except Exception:  # noqa: BLE001
        return ""


def open_folder(path, lang="zh"):
    try:
        if not path:
            return {"ok": False, "error": i18n.t(lang, "app.err.no_save_path")}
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
    server_version = "AnnaSeed"
    app = None

    def log_message(self, fmt, *args):  # 静音
        pass

    def version_string(self):
        ver = getattr(self.app, "version", "") if self.app is not None else ""
        return "AnnaSeed/%s" % (ver or "0.5")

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
            lang = getattr(self.app, "lang", "zh")
            self._send(200, render_html(lang), "text/html; charset=utf-8")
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
            lang = getattr(app, "lang", "zh")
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
                res = {"ok": True, "path": pick_directory(app.settings.get("save_path", ""), lang=lang)}
            elif path == "/api/openfolder":
                res = open_folder(app.settings.get("save_path", ""), lang=lang)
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
