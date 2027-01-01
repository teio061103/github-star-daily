"""把榜单数据渲染成单文件静态页 site/index.html。

页面为纯静态、零外部依赖（无 CDN、无外部字体），可直接双击打开，也可原样丢给
Cloudflare Pages / 任何静态托管。所有数据内联在 <script type="application/json"> 里。
"""
from __future__ import annotations

import json

_TEMPLATE = r"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="description" content="每天更新：GitHub 当日/本周最热门的开源仓库，按领域分类，附中文一句话简介。">
<title>__TITLE__</title>
<style>
  :root{
    --bg:#f5f6fa; --card:#ffffff; --ink:#0b1220; --ink2:#344054; --muted:#667085; --faint:#98a2b3;
    --line:#e6e8ef; --accent:#2563eb; --green:#0f9d6b; --green-bg:#e7f8f1;
    --sans:-apple-system,BlinkMacSystemFont,"Segoe UI","PingFang SC","Hiragino Sans GB","Microsoft YaHei",sans-serif;
    --mono:ui-monospace,SFMono-Regular,"SF Mono",Menlo,Consolas,"Liberation Mono",monospace;
  }
  *{box-sizing:border-box}
  html{-webkit-text-size-adjust:100%}
  body{margin:0;background:var(--bg);color:var(--ink);font-family:var(--sans);line-height:1.5;
       -webkit-font-smoothing:antialiased;overflow-x:hidden}
  a{color:inherit}
  .wrap{max-width:940px;margin:0 auto;padding:0 20px}

  /* ---------- Hero ---------- */
  .hero{position:relative;overflow:hidden;padding:52px 0 26px}
  .hero::before{content:"";position:absolute;inset:-40% 30% auto -20%;height:520px;
    background:radial-gradient(closest-side,rgba(37,99,235,.14),transparent 70%);pointer-events:none}
  .hero::after{content:"";position:absolute;right:-10%;top:-30%;width:420px;height:420px;
    background:radial-gradient(closest-side,rgba(109,94,252,.10),transparent 70%);pointer-events:none}
  .topline{position:relative;display:flex;justify-content:space-between;align-items:center;gap:6px 12px;flex-wrap:wrap;
    font-size:12px;font-weight:700;letter-spacing:.14em;text-transform:uppercase;color:#8a92a6}
  .brand{display:inline-flex;align-items:center;gap:8px}
  .brand i{width:8px;height:8px;border-radius:50%;background:var(--green);box-shadow:0 0 0 4px rgba(15,157,107,.14)}
  h1{position:relative;margin:20px 0 14px;font-size:clamp(28px,5vw,42px);line-height:1.15;
     letter-spacing:-.025em;font-weight:900}
  h1 .em{background:linear-gradient(90deg,#2563eb,#6d5efc);-webkit-background-clip:text;background-clip:text;color:transparent}
  .lede{position:relative;margin:0;max-width:620px;font-size:15.5px;line-height:1.75;color:#586074}
  .stats{position:relative;display:flex;flex-wrap:wrap;gap:10px;margin-top:24px}
  .stat{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:10px 16px;
        box-shadow:0 1px 2px rgba(16,24,40,.04)}
  .stat b{display:block;font-size:19px;font-weight:800;letter-spacing:-.01em;font-variant-numeric:tabular-nums}
  .stat span{font-size:12px;color:var(--muted)}

  /* ---------- Controls ---------- */
  .controls{display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:12px;margin:4px 0 14px}
  .tabs{display:inline-flex;background:#e9ebf2;border-radius:999px;padding:4px;gap:2px}
  .tabs button{border:0;background:transparent;border-radius:999px;padding:9px 18px;font:inherit;
    font-size:14px;font-weight:700;color:#586074;cursor:pointer;transition:.18s}
  .tabs button.on{background:var(--ink);color:#fff;box-shadow:0 2px 6px rgba(11,18,32,.22)}
  .hint{font-size:13px;color:var(--muted)}
  .edition{margin-left:auto;border:1px solid var(--line);background:#fff;border-radius:10px;
    padding:7px 10px;font:inherit;font-size:13px;color:var(--ink2)}
  .chips{display:flex;flex-wrap:wrap;gap:8px;margin-bottom:18px}
  .chip{display:inline-flex;align-items:center;gap:6px;border:1px solid var(--line);background:#fff;
    color:var(--ink2);border-radius:999px;padding:7px 13px;font:inherit;font-size:13px;font-weight:600;cursor:pointer;transition:.16s}
  .chip:hover{border-color:#cfd6e4}
  .chip.on{background:var(--ink);color:#fff;border-color:var(--ink)}
  .chip .n{font-weight:600;opacity:.55;font-variant-numeric:tabular-nums}
  .chip.on .n{opacity:.7}
  .chip .dot{width:7px;height:7px;border-radius:50%;background:var(--c,#98a2b3)}

  /* ---------- List ---------- */
  .list{display:flex;flex-direction:column;gap:12px;padding-bottom:26px}
  .card{position:relative;display:grid;grid-template-columns:58px 1fr auto;gap:6px 14px;align-items:start;
    background:var(--card);border:1px solid var(--line);border-radius:18px;padding:20px 20px 18px;
    transition:transform .18s ease,box-shadow .18s ease,border-color .18s ease}
  .card:hover{transform:translateY(-2px);border-color:#ccd4e3;box-shadow:0 14px 30px -16px rgba(16,24,40,.28)}
  .rank{font-size:26px;font-weight:900;line-height:1;padding-top:3px;letter-spacing:-.04em;
    color:#c8cdda;font-variant-numeric:tabular-nums}
  .card.top3 .rank{color:var(--ink)}
  .card.top3 .rank::after{content:"";display:block;width:16px;height:3px;border-radius:2px;margin-top:6px;
    background:linear-gradient(90deg,#2563eb,#6d5efc)}
  .body{min-width:0}
  .repo{display:flex;flex-wrap:wrap;align-items:center;gap:8px 10px}
  .repo a{font-family:var(--mono);font-size:16.5px;font-weight:700;letter-spacing:-.01em;
    color:var(--ink);text-decoration:none;word-break:break-word}
  .repo a .owner{color:#7b8499;font-weight:600}
  .repo a:hover{color:var(--accent)}
  .repo a:hover .owner{color:var(--accent)}
  .delta{margin-left:auto;display:inline-flex;align-items:baseline;gap:4px;white-space:nowrap;
    font-size:13.5px;font-weight:800;color:var(--green);background:var(--green-bg);
    border-radius:999px;padding:4px 11px;font-variant-numeric:tabular-nums}
  .delta em{font-style:normal;font-size:11px;font-weight:600;opacity:.75}
  .summary{margin:10px 0 13px;font-size:15px;line-height:1.78;color:var(--ink2)}
  .meta{display:flex;flex-wrap:wrap;align-items:center;gap:7px 10px;font-size:12.5px;color:var(--muted)}
  .pill{display:inline-flex;align-items:center;gap:6px;border-radius:999px;padding:4px 10px;
    background:#f3f4f9;font-weight:700;color:#37415a}
  .pill i{width:7px;height:7px;border-radius:50%;background:var(--c,#98a2b3);flex:none}
  .lang{display:inline-flex;align-items:center;gap:6px;font-weight:600;color:#475467}
  .lang i{width:8px;height:8px;border-radius:50%;flex:none}
  .stars{font-weight:700;color:#475467;font-variant-numeric:tabular-nums}
  .tag{color:#96a0b5}
  .go{align-self:center;display:grid;place-items:center;width:38px;height:38px;border-radius:12px;
    border:1px solid var(--line);color:#98a2b3;text-decoration:none;font-size:16px;line-height:1;
    transition:.18s;flex:none}
  .card:hover .go{background:var(--ink);border-color:var(--ink);color:#fff}
  .empty{padding:46px 20px;text-align:center;color:var(--faint);border:1px dashed #d5dae6;border-radius:18px;font-size:14px}

  /* ---------- Footer ---------- */
  .site-foot{margin-top:8px;padding:22px 0 64px;border-top:1px solid var(--line);color:var(--faint);font-size:12.5px;line-height:1.9}
  .site-foot b{color:#7b8499;font-weight:700}

  @media (max-width:640px){
    .hero{padding-top:36px}
    .topline{font-size:11px;letter-spacing:.06em}
    .card{grid-template-columns:44px 1fr;padding:16px 14px 14px;gap:4px 10px}
    .rank{font-size:20px;padding-top:2px}
    .go{display:none}
    .delta{font-size:12.5px;padding:3px 9px}
    .summary{font-size:14.5px}
    .repo a{font-size:15px}
  }
</style>
</head>
<body>

<header class="hero">
  <div class="wrap">
    <div class="topline">
      <span class="brand"><i></i>GITHUB HOT REPOS · DAILY</span>
      <span id="heroDate"></span>
    </div>
    <h1><span id="heroPrefix">今天</span> GitHub 上<br><span class="em">最火的</span> <span id="heroCount">24</span> 个仓库</h1>
    <p class="lede">每天抓取 GitHub Trending 日榜与周榜，去重后按领域归类：每个仓库配一句中文简介，讲清楚它是干什么的，点标题即可直达 GitHub 原仓库。</p>
    <div class="stats" id="heroStats"></div>
  </div>
</header>

<main class="wrap">
  <div class="controls">
    <div class="tabs" id="tabs" role="tablist" aria-label="榜单切换">
      <button type="button" data-board="daily" role="tab">今日热门</button>
      <button type="button" data-board="weekly" role="tab">本周热门</button>
    </div>
    <span class="hint" id="boardHint"></span>
    <select class="edition" id="editionSel" aria-label="选择日期" hidden></select>
  </div>
  <div class="chips" id="chips" role="group" aria-label="按领域筛选"></div>
  <section class="list" id="list"></section>
</main>

<footer class="wrap site-foot">
  <div><b>数据来源</b>　GitHub Trending 日榜 / 周榜（github.com/trending，含 19 个编程语言分区）。「今日」为 Rolling 24 小时的 star 增量，「本周」为近 7 天增量，均为 GitHub 官方展示值。</div>
  <div><b>关于简介</b>　中文简介由 AI 依据仓库描述与 README 提炼，不是 README 原文；元数据以抓取时刻为准，每日自动更新。</div>
  <div id="footMeta"></div>
</footer>

<script id="app-data" type="application/json">__DATA__</script>
<script>
(function () {
  var RAW = JSON.parse(document.getElementById('app-data').textContent);
  var domains = RAW.domains || [];
  var editions = RAW.editions || [];
  var DOMAIN = {};
  domains.forEach(function (d) { DOMAIN[d.id] = d; });

  var LANGC = {TypeScript:'#3178c6',JavaScript:'#e8d44d',Python:'#3572a5',Go:'#00add8',Rust:'#dea584','C++':'#f34b7d',
    Java:'#b07219','C#':'#178600',Shell:'#89e051',Dart:'#00b4ab',Swift:'#f05138',Kotlin:'#a97bff',HTML:'#e34c26',
    PHP:'#4f5d95',Ruby:'#701516',Zig:'#ec915c',Lua:'#2c2d72',Vue:'#41b883','Jupyter Notebook':'#da5b0b',C:'#555555'};

  var state = { edition: 0, board: 'daily', domain: 'all' };
  var $ = function (id) { return document.getElementById(id); };
  function fmt(n) { return (n == null ? 0 : n).toLocaleString('en-US'); }
  function esc(s) { return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) {
    return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]; }); }

  function readHash() {
    var h = decodeURIComponent(location.hash.replace(/^#\/?/, ''));
    if (!h) return;
    var parts = h.split('/');
    if (editions[state.edition] && editions[state.edition].boards[parts[0]]) state.board = parts[0];
    state.domain = parts[1] || 'all';
  }
  function writeHash() {
    var h = '#' + state.board + (state.domain === 'all' ? '' : '/' + state.domain);
    if (location.hash !== h) history.replaceState(null, '', h);
  }

  function board() { return editions[state.edition].boards[state.board]; }

  function renderHero() {
    var ed = editions[state.edition];
    var b = board();
    var items = b.items || [];
    var topItem = items[0] || {};
    var countDomains = {};
    items.forEach(function (it) { countDomains[it.domain || 'other'] = 1; });
    var nDomains = Object.keys(countDomains).length;
    $('heroDate').textContent = ed.date + ' · ' + (b.label || '');
    $('heroPrefix').textContent = state.board === 'daily' ? '今天' : '本周';
    $('heroCount').textContent = items.length;
    $('heroStats').innerHTML =
      '<div class="stat"><b>+' + fmt(topItem.stars_added) + '</b><span>' + esc((topItem.repo || '').split('/')[1] ? '涨星冠军 · ' + topItem.repo : '今日') + '</span></div>' +
      '<div class="stat"><b>' + items.length + '</b><span>' + esc(b.label || '') + '收录仓库</span></div>' +
      '<div class="stat"><b>' + nDomains + '</b><span>覆盖领域</span></div>' +
      '<div class="stat"><b>' + esc((ed.generated_at || '').slice(5, 16).replace('T', ' ')) + '</b><span>数据抓取时间（UTC+8）</span></div>';
  }

  function renderTabs() {
    Array.prototype.forEach.call($('tabs').children, function (btn) {
      btn.classList.toggle('on', btn.getAttribute('data-board') === state.board);
      btn.setAttribute('aria-selected', btn.getAttribute('data-board') === state.board);
    });
    var b = board();
    $('boardHint').textContent = b.subtitle || '';
  }

  function renderChips() {
    var items = board().items || [];
    var counts = {};
    items.forEach(function (it) { counts[it.domain] = (counts[it.domain] || 0) + 1; });
    var html = '<button type="button" class="chip' + (state.domain === 'all' ? ' on' : '') + '" data-d="all">全部<span class="n">' + items.length + '</span></button>';
    domains.forEach(function (d) {
      if (!counts[d.id]) return;
      html += '<button type="button" class="chip' + (state.domain === d.id ? ' on' : '') + '" data-d="' + d.id + '" style="--c:' + d.color + '">' +
        '<span class="dot"></span>' + esc(d.name) + '<span class="n">' + counts[d.id] + '</span></button>';
    });
    $('chips').innerHTML = html;
  }

  function renderList() {
    var b = board();
    var items = (b.items || []).filter(function (it) {
      return state.domain === 'all' || it.domain === state.domain;
    });
    if (!items.length) {
      $('list').innerHTML = '<div class="empty">这个领域今天没有上榜仓库，换个筛选看看。</div>';
      return;
    }
    var unit = state.board === 'daily' ? '今日' : '本周';
    var html = items.map(function (it, i) {
      var d = DOMAIN[it.domain] || {id:'other', name:'其他', color:'#98a2b3'};
      var owner = it.repo.split('/')[0], name = it.repo.split('/')[1] || '';
      var tags = (it.tags || []).slice(0, 3).map(function (t) { return '<span class="tag">#' + esc(t) + '</span>'; }).join('');
      var langColor = LANGC[it.lang] || '#98a2b3';
      var rank = String(i + 1).padStart(2, '0');
      return '<article class="card' + (i < 3 && state.domain === 'all' ? ' top3' : '') + '">' +
        '<div class="rank">' + rank + '</div>' +
        '<div class="body">' +
          '<div class="repo">' +
            '<a href="' + esc(it.url) + '" target="_blank" rel="noopener noreferrer"><span class="owner">' + esc(owner) + ' / </span>' + esc(name) + '</a>' +
            '<span class="delta">+' + fmt(it.stars_added) + '<em>' + unit + '</em></span>' +
          '</div>' +
          '<p class="summary">' + esc(it.summary || it.desc || '（暂无简介）') + '</p>' +
          '<div class="meta">' +
            '<span class="pill" style="--c:' + d.color + '"><i></i>' + esc(d.name) + '</span>' +
            (it.lang ? '<span class="lang"><i style="background:' + langColor + '"></i>' + esc(it.lang) + '</span>' : '') +
            '<span class="stars">★ ' + fmt(it.stars) + '</span>' +
            tags +
          '</div>' +
        '</div>' +
        '<a class="go" href="' + esc(it.url) + '" target="_blank" rel="noopener noreferrer" aria-label="在 GitHub 上查看" title="在 GitHub 上查看">↗</a>' +
      '</article>';
    }).join('');
    $('list').innerHTML = html;
  }

  function renderFoot() {
    var ed = editions[state.edition];
    $('footMeta').innerHTML = '<b>本期</b>　' + esc(ed.date) + '　·　生成于 ' + esc(ed.generated_at) +
      (editions.length > 1 ? '　·　共存档 ' + editions.length + ' 期' : '');
  }

  function renderEditionSel() {
    var sel = $('editionSel');
    if (editions.length <= 1) { sel.hidden = true; return; }
    sel.hidden = false;
    sel.innerHTML = editions.map(function (e, i) {
      return '<option value="' + i + '"' + (i === state.edition ? ' selected' : '') + '>' + esc(e.date) + '</option>';
    }).join('');
  }

  function renderAll() {
    if (!editions.length) return;
    renderEditionSel();
    renderTabs();
    renderChips();
    renderHero();
    renderList();
    renderFoot();
    writeHash();
  }

  $('tabs').addEventListener('click', function (e) {
    var btn = e.target.closest('button[data-board]');
    if (!btn) return;
    state.board = btn.getAttribute('data-board');
    state.domain = 'all';
    renderAll();
  });
  $('chips').addEventListener('click', function (e) {
    var chip = e.target.closest('.chip');
    if (!chip) return;
    state.domain = chip.getAttribute('data-d');
    renderAll();
  });
  $('editionSel').addEventListener('change', function (e) {
    state.edition = parseInt(e.target.value, 10) || 0;
    renderAll();
  });
  window.addEventListener('hashchange', function () { readHash(); renderAll(); });

  state.edition = 0;
  readHash();
  renderAll();
})();
</script>
</body>
</html>
"""


def render_site(editions: list[dict], domains: list[dict], title: str = "GitHub 每日热榜") -> str:
    payload = {"domains": domains, "editions": editions}
    data = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    return _TEMPLATE.replace("__TITLE__", title).replace("__DATA__", data)
