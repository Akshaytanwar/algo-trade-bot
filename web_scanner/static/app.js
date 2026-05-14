/* ── State ─────────────────────────────────────────────────────────────── */
let allCoins      = [];
let avoidList     = [];
let shortCoins    = [];
let activeFilter  = "all";
let sortKey       = "confidence";
let nextScanEpoch = 0;
let lastScanTime  = null;    // HH:MM:SS string — detects when new scan lands
let prevPrices    = {};      // "BTCUSDT" -> last price (for flash)
let priceOk       = false;
let priceChart    = null;
let volChart      = null;
let modalCoin     = null;

/* ── Boot ──────────────────────────────────────────────────────────────── */
document.addEventListener("DOMContentLoaded", () => {
  loadData();          // initial data fetch
  startPriceTicker();  // 1-second price updates
  startStatusPoller(); // 3-second scan-state watcher (auto-loads new results)
  startCountdown();    // countdown timer
});

/* ═══════════════════════════════════════════════════════════════════════
   1.  FULL DATA LOAD  — called on boot and whenever new scan detected
   ═══════════════════════════════════════════════════════════════════════ */
async function loadData() {
  try {
    const res  = await fetch("/api/data");
    const data = await res.json();
    applyData(data);
  } catch (e) {
    console.error("loadData:", e);
  }
}

function applyData(data) {
  if (!data || data.status === "scanning") return;

  allCoins   = data.coins       || [];
  avoidList  = data.avoid_list  || [];
  shortCoins = data.short_coins || [];

  setText("total-scanned",  data.total_scanned  ?? "—");
  setText("signals-found",  data.signals_found  ?? "—");
  setText("strong-signals", data.strong_signals ?? "—");
  setText("avoid-count",    data.avoid_list ? data.avoid_list.length : "—");

  if (data.next_scan_epoch) nextScanEpoch = data.next_scan_epoch;
  if (data.scan_time)       setText("last-scan", data.scan_time);

  // Record so status poller can detect the NEXT new scan
  lastScanTime = data.scan_time || null;

  // Seed prevPrices so first tick never flashes everything
  for (const c of allCoins) prevPrices[c.symbol + c.market] = c.price;

  renderTable();
  renderAvoid();
  renderShorts();
}

/* ═══════════════════════════════════════════════════════════════════════
   2.  STATUS POLLER  — every 3 s, shows scan state, auto-loads new data
   ═══════════════════════════════════════════════════════════════════════ */
function startStatusPoller() {
  setInterval(pollStatus, 3000);
}

async function pollStatus() {
  // Don't poll while a manual force-refresh is in progress
  if (document.getElementById("refresh-btn").disabled) return;

  try {
    const res = await fetch("/api/status");
    const s   = await res.json();

    updateScanStateUI(s);

    // New scan just completed → pull fresh data immediately
    if (s.status === "ok" && s.last_scan && s.last_scan !== lastScanTime) {
      lastScanTime = s.last_scan;
      await loadData();
    }
  } catch (_) {}
}

function updateScanStateUI(s) {
  const dot   = document.getElementById("scan-state-dot");
  const label = document.getElementById("scan-state-label");
  if (!dot || !label) return;

  if (s.status === "scanning") {
    const p = s.progress || {};
    dot.className   = "scan-state-dot scanning";
    if (p.total > 0) {
      const pct = Math.round(p.current / p.total * 100);
      label.textContent = `Scanning ${p.current}/${p.total} (${pct}%)`;
    } else {
      label.textContent = "Scanning…";
    }
    // Update the overlay detail too (if it's open from a forceRefresh)
    if (p.total > 0) {
      const pct = Math.round(p.current / p.total * 100);
      setWidth("progress-bar", pct);
      setText("scan-progress-detail",
        p.coin ? `Analysing ${p.coin} (${p.current}/${p.total})` : "Processing…");
    }
  } else if (s.status === "error") {
    dot.className   = "scan-state-dot error";
    label.textContent = "Scan error";
  } else {
    dot.className   = "scan-state-dot ok";
    label.textContent = `Updated ${s.last_scan || "—"}`;
  }
}

/* ═══════════════════════════════════════════════════════════════════════
   3.  LIVE PRICE TICKER  — every 1 s, updates price + 24h% in table
   ═══════════════════════════════════════════════════════════════════════ */
function startPriceTicker() {
  setInterval(fetchPrices, 1000);
}

async function fetchPrices() {
  try {
    const res  = await fetch("/api/prices");
    const data = await res.json();
    if (!priceOk) { priceOk = true; setPriceStatus(true); }
    applyPrices(data.prices || {});
  } catch (_) {
    if (priceOk) { priceOk = false; setPriceStatus(false); }
  }
}

function setPriceStatus(ok) {
  const dot = document.getElementById("price-dot");
  const lbl = document.getElementById("price-status");
  if (!dot || !lbl) return;
  dot.style.color = ok ? "var(--green)" : "var(--red)";
  lbl.textContent = ok ? "LIVE" : "—";
  lbl.style.color = ok ? "var(--green)" : "var(--red)";
}

function applyPrices(prices) {
  for (const [key, { p, c }] of Object.entries(prices)) {

    // ── Table row ─────────────────────────────────────────────────────
    const row = document.querySelector(`tr[data-key="${key}"]`);
    if (row) {
      const market    = row.dataset.market;
      const priceCell = row.querySelector(".price-cell");
      const chgCell   = row.querySelector(".chg-cell");

      if (priceCell) {
        const prev = prevPrices[key];
        if (prev !== undefined && p !== prev) {
          const cls = p > prev ? "flash-green" : "flash-red";
          priceCell.classList.remove("flash-green", "flash-red");
          void priceCell.offsetWidth;
          priceCell.classList.add(cls);
        }
        priceCell.textContent = formatPrice(p, market);
      }

      if (chgCell) {
        const sign      = c >= 0 ? "+" : "";
        chgCell.textContent = `${sign}${c.toFixed(2)}%`;
        chgCell.className   = `chg-cell ${c >= 0 ? "chg-up" : "chg-down"}`;
      }
    }

    // ── Open modal ────────────────────────────────────────────────────
    if (modalCoin && modalCoin.key === key) {
      const mp = document.getElementById("m-price");
      if (mp) {
        const prev = prevPrices[key];
        if (prev !== undefined && p !== prev) {
          const cls = p > prev ? "flash-green" : "flash-red";
          mp.classList.remove("flash-green", "flash-red");
          void mp.offsetWidth;
          mp.classList.add(cls);
        }
        mp.textContent = formatPrice(p, modalCoin.market);
      }
      const mc = document.getElementById("m-chg");
      if (mc) {
        const sign = c >= 0 ? "+" : "";
        mc.innerHTML = `<span style="color:${c>=0?"var(--green)":"var(--red)"}">` +
                       `${sign}${c.toFixed(2)}%</span>`;
      }
    }

    prevPrices[key] = p;
  }
}

/* ═══════════════════════════════════════════════════════════════════════
   4.  MANUAL FORCE-REFRESH  — Refresh Now button
   ═══════════════════════════════════════════════════════════════════════ */
async function forceRefresh() {
  const btn     = document.getElementById("refresh-btn");
  const overlay = document.getElementById("scan-overlay");

  btn.disabled = true;
  btn.classList.add("spinning");
  overlay.classList.remove("hidden");
  setText("scan-progress-detail", "Connecting to CoinDCX API…");
  setWidth("progress-bar", 0);

  try {
    const res  = await fetch("/api/force_scan");
    const data = await res.json();
    applyData(data);
  } catch (e) {
    console.error("forceRefresh:", e);
  } finally {
    overlay.classList.add("hidden");
    btn.disabled = false;
    btn.classList.remove("spinning");
  }
}

/* ═══════════════════════════════════════════════════════════════════════
   5.  COUNTDOWN TIMER  — ticks every second off nextScanEpoch
   ═══════════════════════════════════════════════════════════════════════ */
function startCountdown() {
  setInterval(() => {
    if (!nextScanEpoch) { setText("countdown", "—"); return; }
    const diff = Math.max(0, nextScanEpoch - Date.now());
    const m = Math.floor(diff / 60000);
    const s = Math.floor((diff % 60000) / 1000);
    setText("countdown", `${m}:${s.toString().padStart(2, "0")}`);
  }, 1000);
}

/* ═══════════════════════════════════════════════════════════════════════
   6.  TABLE RENDERING
   ═══════════════════════════════════════════════════════════════════════ */
function renderTable() {
  let coins = allCoins.filter(c => {
    if (activeFilter === "all")        return true;
    if (activeFilter === "USDT")       return c.market === "USDT";
    if (activeFilter === "INR")        return c.market === "INR";
    if (activeFilter === "STRONG BUY") return c.signal === "STRONG BUY";
    if (activeFilter === "BUY")        return c.signal === "BUY" || c.signal === "STRONG BUY";
    if (activeFilter === "WATCH")      return c.signal === "WATCH";
    if (activeFilter === "SHORT")      return c.signal === "SHORT";
    return true;
  });

  coins = [...coins].sort((a, b) => {
    if (sortKey === "confidence") return (b.confidence ?? 0) - (a.confidence ?? 0);
    if (sortKey === "change_24h") return Math.abs(b.change_24h ?? 0) - Math.abs(a.change_24h ?? 0);
    if (sortKey === "volume_24h") return (b.volume_24h ?? 0) - (a.volume_24h ?? 0);
    if (sortKey === "score")      return (b.score ?? 0) - (a.score ?? 0);
    return 0;
  });

  const tbody = document.getElementById("signals-body");
  if (coins.length === 0) {
    tbody.innerHTML = `<tr><td colspan="8" class="empty-row">No signals match the current filter.</td></tr>`;
    return;
  }
  tbody.innerHTML = coins.map((c, i) => rowHtml(c, i + 1)).join("");
}

function rowHtml(c, rank) {
  const key       = c.symbol + c.market;
  const chgClass  = c.change_24h >= 0 ? "chg-up" : "chg-down";
  const chgSign   = c.change_24h >= 0 ? "+" : "";
  const sigClass  = "sig-" + (c.signal || "WATCH").replace(/ /g, "-");
  const confColor = confFill(c.confidence);
  const tfCls     = c.tf_agreement >= 67 ? "high" : c.tf_agreement >= 34 ? "medium" : "low";
  const star      = c.priority ? `<span class="priority-star">⭐</span>` : "";
  const actCls    = actionNowClass(c.action_now || "—");

  return `
  <tr data-key="${key}" data-market="${c.market}" onclick="showDetail('${c.symbol}','${c.market}')">
    <td>${rank}</td>
    <td>
      <div class="coin-cell">
        <div class="coin-icon">${(c.symbol||"?").slice(0,3)}</div>
        <div>
          <div class="coin-name">${star}${c.symbol}</div>
          <div class="coin-market">${c.market}</div>
        </div>
      </div>
    </td>
    <td class="price-cell">${formatPrice(c.price, c.market)}</td>
    <td class="chg-cell ${chgClass}">${chgSign}${(c.change_24h??0).toFixed(2)}%</td>
    <td><span class="signal-badge ${sigClass}">${c.signal}</span></td>
    <td>
      <div class="conf-wrap">
        <div class="conf-bar-bg">
          <div class="conf-bar-fill" style="width:${c.confidence}%;background:${confColor}"></div>
        </div>
        <span class="conf-val" style="color:${confColor}">${c.confidence}%</span>
      </div>
    </td>
    <td><span class="tf-badge ${tfCls}">${c.tf_agreement??0}%</span></td>
    <td><span class="action-now ${actCls}">${c.action_now || "—"}</span></td>
  </tr>`;
}

function actionNowClass(act) {
  if (act === "BUY NOW")   return "act-buy-now";
  if (act === "SHORT NOW") return "act-short-now";
  if (act === "SELL NOW")  return "act-sell-now";
  if (act === "HOLD")      return "act-hold";
  if (act === "WAIT")      return "act-wait";
  return "act-avoid";
}

/* ═══════════════════════════════════════════════════════════════════════
   7.  AVOID SECTION
   ═══════════════════════════════════════════════════════════════════════ */
function renderAvoid() {
  const sec  = document.getElementById("avoid-section");
  const body = document.getElementById("avoid-body");
  setText("avoid-count", avoidList.length);
  if (avoidList.length === 0) { sec.style.display = "none"; return; }
  sec.style.display = "block";
  body.innerHTML = avoidList.map(a => `
    <div class="avoid-chip">
      <span class="avoid-sym">${a.symbol}</span>
      <span class="avoid-why">${a.reason}</span>
    </div>`).join("");
}

function toggleAvoid() {
  const body = document.getElementById("avoid-body");
  const chev = document.getElementById("avoid-chevron");
  const hidden = body.classList.toggle("hidden");
  chev.textContent = hidden ? "▼" : "▲";
}

/* ═══════════════════════════════════════════════════════════════════════
   7b. SHORT SECTION
   ═══════════════════════════════════════════════════════════════════════ */
function renderShorts() {
  const sec  = document.getElementById("short-section");
  const body = document.getElementById("short-body");
  const cnt  = document.getElementById("short-count");
  if (!sec || !body) return;
  if (cnt) cnt.textContent = shortCoins.length;
  if (shortCoins.length === 0) { sec.style.display = "none"; return; }
  sec.style.display = "block";
  body.innerHTML = shortCoins.map(c => `
    <div class="short-chip" onclick="showDetail('${c.symbol}','${c.market}')">
      <div class="short-chip-left">
        <span class="short-sym">${c.symbol}/${c.market}</span>
        <span class="short-chg">${(c.change_24h??0).toFixed(2)}%</span>
      </div>
      <div class="short-chip-right">
        <span class="action-now act-short-now">SHORT NOW</span>
        <span class="short-conf">${c.confidence}% conf</span>
      </div>
    </div>`).join("");
}

function toggleShorts() {
  const body = document.getElementById("short-body");
  const chev = document.getElementById("short-chevron");
  const hidden = body.classList.toggle("hidden");
  chev.textContent = hidden ? "▼" : "▲";
}

/* ═══════════════════════════════════════════════════════════════════════
   8.  FILTER + SORT
   ═══════════════════════════════════════════════════════════════════════ */
function setFilter(btn, f) {
  activeFilter = f;
  document.querySelectorAll(".pill").forEach(p => p.classList.remove("active"));
  btn.classList.add("active");
  renderTable();
}

function setSort(val) {
  sortKey = val;
  renderTable();
}

/* ═══════════════════════════════════════════════════════════════════════
   9.  DETAIL MODAL
   ═══════════════════════════════════════════════════════════════════════ */
function showDetail(symbol, market) {
  const coin = allCoins.find(c => c.symbol === symbol && c.market === market);
  if (!coin) return;

  modalCoin = { key: symbol + market, symbol, market };

  const sigClass = "sig-" + (coin.signal || "WATCH").replace(/ /g, "-");
  const cur      = coin.market === "USDT" ? "$" : "₹";

  setText("m-coin", `${coin.symbol}/${coin.market}`);
  setHtmlCls("m-signal-badge", coin.signal, `signal-badge ${sigClass}`);
  setText("m-conf", `Confidence: ${coin.confidence}%`);

  setText("m-price", formatPrice(coin.price, coin.market));
  setText("m-entry", `${cur}${fmtN(coin.entry_low)} – ${cur}${fmtN(coin.entry_high)}`);
  setText("m-sl",    `${cur}${fmtN(coin.stop_loss)}`);
  setText("m-tp1",   `${cur}${fmtN(coin.tp1)}`);
  setText("m-tp2",   `${cur}${fmtN(coin.tp2)}`);
  setText("m-tp3",   `${cur}${fmtN(coin.tp3)}`);
  setText("m-rr",    `1 : ${coin.risk_reward ?? "—"}`);

  const rsiC = coin.rsi >= 70 ? "var(--red)" : coin.rsi <= 35 ? "var(--green)" : "var(--text)";
  setHTML("m-rsi",   `<span style="color:${rsiC}">${fmtN(coin.rsi, 1)}</span>`);
  const macdC = coin.macd_signal === "bullish" ? "var(--green)" : "var(--red)";
  setHTML("m-macd",  `<span style="color:${macdC}">${coin.macd_signal}</span>`);
  const e20c = coin.above_ema20 ? "var(--green)" : "var(--red)";
  const e50c = coin.above_ema50 ? "var(--green)" : "var(--red)";
  setHTML("m-ema20", `<span style="color:${e20c}">${coin.above_ema20 ? "Above ✓" : "Below ✗"}</span>`);
  setHTML("m-ema50", `<span style="color:${e50c}">${coin.above_ema50 ? "Above ✓" : "Below ✗"}</span>`);
  setText("m-vol",   fmtVol(coin.volume_24h, coin.market));
  const chgC = coin.change_24h >= 0 ? "var(--green)" : "var(--red)";
  setHTML("m-chg",   `<span style="color:${chgC}">${coin.change_24h >= 0 ? "+" : ""}${(coin.change_24h??0).toFixed(2)}%</span>`);
  setText("m-score", `${coin.score ?? 0} / 100`);

  const inv = coin.investment ?? 100;
  setText("m-invest-title", `For ${cur}${inv} investment`);
  setText("m-qty",  `${(coin.quantity ?? 0).toFixed(4)} ${coin.symbol}`);
  setHTML("m-loss", `<span class="red">-${cur}${Math.abs(coin.max_loss ?? 0).toFixed(2)}</span>`);
  setHTML("m-p1",   `<span class="green">+${cur}${(coin.profit_tp1 ?? 0).toFixed(2)}</span>`);
  setHTML("m-p2",   `<span class="green">+${cur}${(coin.profit_tp2 ?? 0).toFixed(2)}</span>`);
  setHTML("m-p3",   `<span class="gold">+${cur}${(coin.profit_tp3 ?? 0).toFixed(2)}</span>`);

  setTfSig("m-5m",  coin.tf_5m);
  setTfSig("m-15m", coin.tf_15m);
  setTfSig("m-1h",  coin.tf_1h);
  setText("m-tf-agree", `${coin.tf_agreement ?? 0}% bullish`);

  if (coin.chart) buildCharts(coin);

  renderWhySection(coin);
  renderWhatSection(coin);

  document.getElementById("modal-backdrop").classList.remove("hidden");
  document.getElementById("detail-modal").classList.remove("hidden");
  document.body.style.overflow = "hidden";
}

function closeModal() {
  document.getElementById("modal-backdrop").classList.add("hidden");
  document.getElementById("detail-modal").classList.add("hidden");
  document.body.style.overflow = "";
  modalCoin = null;
  destroyCharts();
}

document.addEventListener("keydown", e => { if (e.key === "Escape") closeModal(); });

/* ═══════════════════════════════════════════════════════════════════════
   9b. WHY THIS SIGNAL + WHAT TO DO
   ═══════════════════════════════════════════════════════════════════════ */
function renderWhySection(coin) {
  const sec = document.getElementById("why-section");
  const lst = document.getElementById("why-list");
  if (!sec || !lst) return;
  const why = coin.why_signals;
  if (!why || why.length === 0) { sec.style.display = "none"; return; }
  sec.style.display = "block";
  lst.innerHTML = why.map(w => {
    const icon = w.ok === true ? "✓" : w.ok === false ? "✗" : "~";
    const cls  = w.ok === true ? "why-ok" : w.ok === false ? "why-bad" : "why-neutral";
    return `<div class="why-item ${cls}"><span class="why-icon">${icon}</span><span>${w.text}</span></div>`;
  }).join("");
}

function renderWhatSection(coin) {
  const sec = document.getElementById("what-section");
  const ctn = document.getElementById("what-content");
  if (!sec || !ctn) return;
  const plan = coin.trade_plan;
  if (!plan) { sec.style.display = "none"; return; }
  sec.style.display = "block";
  const cur    = coin.market === "USDT" ? "$" : "₹";
  const dir    = plan.is_short ? "SHORT" : "LONG";
  const dirCls = plan.is_short ? "red" : "green";
  const slDir  = plan.is_short ? "above entry" : "below entry";
  let html = `
    <div class="what-grid">
      <div class="what-item"><span class="what-label">Direction</span>
        <span class="what-val ${dirCls}">${dir}</span></div>
      <div class="what-item"><span class="what-label">Entry Zone</span>
        <span class="what-val">${cur}${fmtN(plan.entry_low)} – ${cur}${fmtN(plan.entry_high)}</span></div>
      <div class="what-item"><span class="what-label">Stop Loss (${slDir})</span>
        <span class="what-val red">${cur}${fmtN(plan.sl)}</span></div>
      <div class="what-item"><span class="what-label">TP1 🎯</span>
        <span class="what-val green">${cur}${fmtN(plan.tp1)}</span></div>
      <div class="what-item"><span class="what-label">TP2 🎯🎯</span>
        <span class="what-val green">${cur}${fmtN(plan.tp2)}</span></div>
      <div class="what-item"><span class="what-label">TP3 🎯🎯🎯</span>
        <span class="what-val gold">${cur}${fmtN(plan.tp3)}</span></div>
    </div>`;
  if (plan.warning) {
    html += `<div class="what-warning">${plan.warning}</div>`;
  }
  ctn.innerHTML = html;
}

/* ═══════════════════════════════════════════════════════════════════════
   10. CHART.JS
   ═══════════════════════════════════════════════════════════════════════ */
function buildCharts(coin) {
  destroyCharts();
  const cd = coin.chart;
  if (!cd || !cd.timestamps) return;

  const labels    = cd.timestamps.map(ts => {
    const d = new Date(ts);
    return d.getHours().toString().padStart(2,"0") + ":" + d.getMinutes().toString().padStart(2,"0");
  });
  const closeData = cd.closes  || [];
  const volData   = cd.volumes || [];

  const datasets = [{
    label: "Price", data: closeData,
    borderColor: "#58a6ff", backgroundColor: "rgba(88,166,255,.08)",
    borderWidth: 1.5, pointRadius: 0, tension: 0.3, fill: true,
  }];
  if (cd.ema9)  datasets.push(lineDS("EMA9",  cd.ema9,  "#ffd700"));
  if (cd.ema20) datasets.push(lineDS("EMA20", cd.ema20, "#00ff88"));
  if (cd.ema50) datasets.push(lineDS("EMA50", cd.ema50, "#ff4444"));

  const annots = {};
  if (coin.stop_loss) annots.sl  = hLine(coin.stop_loss, "#ff4444", "SL");
  if (coin.tp1)       annots.tp1 = hLine(coin.tp1, "#00cc6a", "TP1");
  if (coin.tp2)       annots.tp2 = hLine(coin.tp2, "#00ff88", "TP2");
  if (coin.tp3)       annots.tp3 = hLine(coin.tp3, "#ffd700", "TP3");

  priceChart = new Chart(
    document.getElementById("price-chart").getContext("2d"),
    { type: "line", data: { labels, datasets }, options: chartOpts(true, annots) }
  );
  volChart = new Chart(
    document.getElementById("vol-chart").getContext("2d"),
    {
      type: "bar",
      data: {
        labels,
        datasets: [{
          label: "Volume", data: volData, borderWidth: 0,
          backgroundColor: volData.map((v, i) =>
            (closeData[i]??0) >= (closeData[i-1]??0)
              ? "rgba(0,255,136,.4)" : "rgba(255,68,68,.4)"),
        }],
      },
      options: chartOpts(false, {}),
    }
  );
}

function lineDS(label, data, color) {
  return { label, data, borderColor: color, backgroundColor: "transparent",
           borderWidth: 1, borderDash: [4,3], pointRadius: 0, tension: 0.3 };
}

function hLine(val, color, lbl) {
  return {
    type: "line", yMin: val, yMax: val,
    borderColor: color, borderWidth: 1, borderDash: [6,4],
    label: { content: lbl, display: true, position: "end",
             color, font: { size: 10 }, backgroundColor: "transparent" },
  };
}

function chartOpts(showLegend, annotations) {
  return {
    responsive: true, maintainAspectRatio: false, animation: false,
    plugins: {
      legend: { display: showLegend,
        labels: { color: "#8b949e", boxWidth: 12, font: { size: 11 } } },
      tooltip: { mode: "index", intersect: false,
        backgroundColor: "#1c2128", titleColor: "#e6edf3",
        bodyColor: "#8b949e", borderColor: "#30363d", borderWidth: 1 },
      annotation: { annotations },
    },
    scales: {
      x: { ticks: { color:"#8b949e", maxRotation:0, maxTicksLimit:8, font:{size:10} },
           grid: { color:"rgba(48,54,61,.5)" } },
      y: { position:"right",
           ticks: { color:"#8b949e", font:{size:10} },
           grid: { color:"rgba(48,54,61,.5)" } },
    },
    interaction: { mode:"index", intersect:false },
  };
}

function destroyCharts() {
  if (priceChart) { priceChart.destroy(); priceChart = null; }
  if (volChart)   { volChart.destroy();   volChart   = null; }
}

/* ═══════════════════════════════════════════════════════════════════════
   11. DOM HELPERS
   ═══════════════════════════════════════════════════════════════════════ */
function setText(id, val) {
  const el = document.getElementById(id);
  if (el) el.textContent = val;
}

function setHTML(id, html) {
  const el = document.getElementById(id);
  if (el) el.innerHTML = html;
}

function setHtmlCls(id, text, cls) {
  const el = document.getElementById(id);
  if (!el) return;
  el.textContent = text;
  el.className   = cls;
}

function setWidth(id, pct) {
  const el = document.getElementById(id);
  if (el) el.style.width = `${pct}%`;
}

function setTfSig(id, val) {
  const el = document.getElementById(id);
  if (!el) return;
  el.textContent = val || "neutral";
  el.className   = "tf-sig " + (val || "neutral").toLowerCase();
}

function confFill(conf) {
  if (conf >= 70) return "var(--green)";
  if (conf >= 50) return "var(--gold)";
  return "var(--red)";
}

/* ═══════════════════════════════════════════════════════════════════════
   12. FORMATTERS
   ═══════════════════════════════════════════════════════════════════════ */
function formatPrice(price, market) {
  if (price == null) return "—";
  const cur = market === "USDT" ? "$" : "₹";
  if (price >= 10000) return cur + price.toLocaleString("en-US", { maximumFractionDigits: 0 });
  if (price >= 100)   return cur + price.toFixed(2);
  if (price >= 1)     return cur + price.toFixed(4);
  if (price >= 0.001) return cur + price.toFixed(6);
  return cur + price.toExponential(3);
}

function fmtN(n, dec) {
  if (n == null || isNaN(n)) return "—";
  if (dec != null) return Number(n).toFixed(dec);
  if (n >= 10000) return Number(n).toLocaleString("en-US", { maximumFractionDigits: 0 });
  if (n >= 100)   return Number(n).toFixed(2);
  if (n >= 1)     return Number(n).toFixed(4);
  if (n >= 0.001) return Number(n).toFixed(6);
  return Number(n).toExponential(3);
}

function fmtVol(vol, market) {
  const cur = market === "USDT" ? "$" : "₹";
  if (!vol) return "—";
  if (vol >= 1e9) return cur + (vol/1e9).toFixed(2) + "B";
  if (vol >= 1e6) return cur + (vol/1e6).toFixed(2) + "M";
  if (vol >= 1e3) return cur + (vol/1e3).toFixed(1) + "K";
  return cur + vol.toFixed(0);
}
