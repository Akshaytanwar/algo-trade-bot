/* ══════════════════════════════════════════════════════════════════════════
   CoinDCX AutoBot — Dashboard JavaScript
   ══════════════════════════════════════════════════════════════════════════ */

// ── State ─────────────────────────────────────────────────────────────────────
let allSignals    = [];
let allTrades     = [];
let signalFilter  = "all";
let tradeFilter   = "all";
let pnlChart      = null;
let nextScanEpoch = 0;
let botMode       = "ACTIVE";
let prevPrices    = {};
let dailyLossLimit = 1000;   // updated from /api/account

// ── Boot ──────────────────────────────────────────────────────────────────────
document.addEventListener("DOMContentLoaded", () => {
  fetchAccount();
  fetchPortfolio();
  fetchActivity();
  fetchSignals();
  fetchTrades();
  loadAnalytics("1d", null);

  setInterval(fetchPrices,      1000);
  setInterval(fetchPortfolio,   3000);
  setInterval(fetchActivity,    1500);
  setInterval(fetchSignals,    15000);
  setInterval(fetchTrades,     10000);
  setInterval(fetchAccount,   10000);
  setInterval(updateCountdown,  1000);
});

// ══════════════════════════════════════════════════════════════════════════════
// 1. PRICES  — every 1 s
// ══════════════════════════════════════════════════════════════════════════════
async function fetchPrices() {
  try {
    const r = await fetch("/api/prices");
    const prices = await r.json();
    updatePricesEverywhere(prices);
  } catch (_) {}
}

function updatePricesEverywhere(prices) {
  // Signal table
  document.querySelectorAll("tr[data-market]").forEach(row => {
    const mkt   = row.dataset.market;
    const price = prices[mkt];
    if (price == null) return;

    const prev  = prevPrices[mkt];
    const pCell = row.querySelector(".price-live");
    if (pCell) {
      if (prev !== undefined && price !== prev) {
        const cls = price > prev ? "flash-g" : "flash-r";
        pCell.classList.remove("flash-g", "flash-r");
        void pCell.offsetWidth;
        pCell.classList.add(cls);
      }
      pCell.textContent = "₹" + fmtP(price);
    }
    prevPrices[mkt] = price;
  });

  // Open trades table — update NOW column
  document.querySelectorAll("tr[data-open-market]").forEach(row => {
    const mkt   = row.dataset.openMarket;
    const entry = parseFloat(row.dataset.entry || 0);
    const qty   = parseFloat(row.dataset.qty   || 0);
    const price = prices[mkt];
    if (price == null || !entry) return;

    const prev = prevPrices["open_" + mkt];
    const nowCell = row.querySelector(".now-cell");
    const pnlCell = row.querySelector(".pnl-cell");

    if (nowCell) {
      if (prev !== undefined && price !== prev) {
        const cls = price > prev ? "flash-g" : "flash-r";
        nowCell.classList.remove("flash-g", "flash-r");
        void nowCell.offsetWidth;
        nowCell.classList.add(cls);
      }
      nowCell.textContent = "₹" + fmtP(price);
    }

    if (pnlCell && qty > 0) {
      const pnl    = (price - entry) * qty;
      const pnlPct = ((price - entry) / entry * 100).toFixed(2);
      pnlCell.textContent = `${pnl>=0?"+":""}₹${pnl.toFixed(0)} (${pnlPct}%)`;
      pnlCell.className = "pnl-cell " + (pnl >= 0 ? "pnl-pos" : "pnl-neg");
    }
    prevPrices["open_" + mkt] = price;
  });
}

// ══════════════════════════════════════════════════════════════════════════════
// 2. PORTFOLIO  — every 3 s
// ══════════════════════════════════════════════════════════════════════════════
async function fetchPortfolio() {
  try {
    const r = await fetch("/api/portfolio");
    const d = await r.json();

    // Header
    setText("h-capital", "₹" + d.capital.toLocaleString("en-IN"));
    const netEl = document.getElementById("h-today");
    netEl.textContent = (d.today_net >= 0 ? "+" : "") + "₹" + Math.abs(d.today_net).toFixed(0);
    netEl.className = d.today_net >= 0 ? "pnl-pos" : "pnl-neg";
    setText("h-open", `${d.open_count}/${d.open_count > 3 ? d.open_count : 3}`);
    setText("h-scan-info", `Scan #${d.scan_count || 0}`);

    // Stats
    const pnlEl = document.getElementById("m-pnl");
    pnlEl.textContent = (d.today_net >= 0 ? "+" : "") + "₹" + d.today_net.toFixed(0);
    pnlEl.className = "stat-val " + (d.today_net >= 0 ? "green" : "red");

    // Open trades counter
    setText("open-count-badge", d.open_count);

    // Bot status
    botMode = d.mode;
    const badge = document.getElementById("bot-status");
    if (badge) {
      badge.textContent = d.mode === "ACTIVE"  ? "🟢 ACTIVE" :
                          d.mode === "PAUSED"  ? "⏸ PAUSED" : "🔴 STOPPED";
      badge.className = "status-badge " + d.mode.toLowerCase();
    }
    setText("bs-mode", d.mode);
    const pauseBtn = document.getElementById("pause-btn");
    if (pauseBtn) {
      pauseBtn.textContent = d.mode === "ACTIVE" ? "⏸ Pause" : "▶ Resume";
      pauseBtn.className   = d.mode === "ACTIVE" ? "btn-yellow" : "btn-green";
    }

    // Paper trading badge
    const pb = document.getElementById("paper-badge");
    if (pb) pb.classList.toggle("hidden", !d.paper_trading);

    // Risk guard
    const lim = d.max_daily_loss || dailyLossLimit;
    if (d.max_daily_loss) dailyLossLimit = d.max_daily_loss;
    setText("bs-loss", `₹${d.today_loss.toFixed(0)} / ₹${lim.toFixed(0)}`);
    const pct = Math.min(d.today_loss / lim * 100, 100);
    const bar = document.getElementById("bs-loss-bar");
    if (bar) {
      bar.style.width = pct + "%";
      bar.className = "progress-bar-fill" +
        (pct > 80 ? " danger" : pct > 50 ? " warn" : "");
    }
    setText("bs-scans", d.scan_count || 0);

    if (d.next_scan_epoch) nextScanEpoch = d.next_scan_epoch;

    // Open trades tables
    renderOpenTrades(d.open_trades || []);

    // Alerts
    if (d.today_loss >= lim * 0.8 && d.today_loss < lim)
      showAlert(`⚠️ Daily loss ₹${d.today_loss.toFixed(0)} — nearing ₹${lim.toFixed(0)} limit!`, "yellow");
    if (d.mode === "PAUSED" && d.today_loss >= lim)
      showAlert(`⛔ Bot PAUSED — Daily loss limit ₹${lim.toFixed(0)} hit!`, "red");

  } catch (_) {}
}

// ══════════════════════════════════════════════════════════════════════════════
// 3. OPEN TRADES
// ══════════════════════════════════════════════════════════════════════════════
function renderOpenTrades(trades) {
  // ── Main table ─────────────────────────────────────────────────────────────
  const tbody = document.getElementById("open-tbody");
  if (!trades.length) {
    tbody.innerHTML = `<tr><td colspan="8" class="empty-td">No open trades</td></tr>`;
  } else {
    tbody.innerHTML = trades.map(t => {
      const pnl    = t.pnl_inr || 0;
      const pnlPct = t.entry > 0 ? ((t.current_price - t.entry) / t.entry * 100).toFixed(2) : 0;
      const slPct  = t.entry > 0 ? ((t.current_price - t.stop_loss) / t.stop_loss * 100) : 99;
      const nearSL = slPct < 1.5;
      const tp1cls = t.tp1_done ? "done" : !t.tp1_done ? "next" : "";
      const tp2cls = t.tp2_done ? "done" : t.tp1_done  ? "next" : "";
      const tp3cls = t.tp3_done ? "done" : t.tp2_done  ? "next" : "";

      return `<tr data-open-market="${t.market}" data-entry="${t.entry}" data-qty="${t.qty_remaining}" ${nearSL ? 'class="near-sl-row"' : ''}>
        <td><b>${t.symbol || t.market}</b> ${t.leverage > 1 ? `<span class="blue">${t.leverage}x</span>` : ""}</td>
        <td>₹${fmtP(t.entry)}</td>
        <td class="now-cell">₹${fmtP(t.current_price)}</td>
        <td class="pnl-cell ${pnl>=0?"pnl-pos":"pnl-neg"}">${pnl>=0?"+":""}₹${pnl.toFixed(0)} (${pnlPct}%)</td>
        <td class="red">₹${fmtP(t.stop_loss)}</td>
        <td class="green">₹${fmtP(t.tp1)}</td>
        <td><div class="tp-mini">
          <div class="tp-mini-dot ${tp1cls}"></div>
          <div class="tp-mini-dot ${tp2cls}"></div>
          <div class="tp-mini-dot ${tp3cls}"></div>
        </div></td>
        <td>${nearSL ? '<span class="red">⚠️ Near SL</span>' :
             pnl > 0 ? '<span class="pnl-pos">✅ Profit</span>' :
                       '<span class="blue">👁 Watch</span>'}</td>
      </tr>`;
    }).join("");
  }

  // ── Sidebar cards ──────────────────────────────────────────────────────────
  const sideEl = document.getElementById("open-trades-sidebar");
  if (!trades.length) {
    sideEl.innerHTML = `<div class="empty-msg">No open trades</div>`;
    return;
  }
  sideEl.innerHTML = trades.map(t => {
    const pnl    = t.pnl_inr || 0;
    const cardCls = pnl >= 0 ? "profit" : "loss";
    const slPct   = t.entry > 0 ? ((t.current_price - t.stop_loss) / t.stop_loss * 100) : 99;
    const nearSL  = slPct < 1.5;
    const tp1cls  = t.tp1_done ? "done" : "next";
    const tp2cls  = t.tp2_done ? "done" : t.tp1_done ? "next" : "";
    const tp3cls  = t.tp3_done ? "done" : "";

    return `<div class="trade-card ${cardCls} ${nearSL ? "near-sl" : ""}">
      <div class="tc-header">
        <span>${t.symbol || t.market}</span>
        <span class="${pnl>=0?"pnl-pos":"pnl-neg"}">${pnl>=0?"+":""}₹${pnl.toFixed(0)}</span>
      </div>
      <div class="tc-row"><span>Entry</span><span>₹${fmtP(t.entry)}</span></div>
      <div class="tc-row"><span>Now</span><span>₹${fmtP(t.current_price)}</span></div>
      <div class="tc-row"><span>SL</span><span class="red">₹${fmtP(t.stop_loss)}</span></div>
      <div class="tc-row"><span>Conf</span><span>${t.confidence || "—"}%</span></div>
      <div class="tp-progress">
        <div class="tp-dot ${tp1cls}" title="TP1"></div>
        <div class="tp-dot ${tp2cls}" title="TP2"></div>
        <div class="tp-dot ${tp3cls}" title="TP3"></div>
      </div>
      ${t.trail_active ? '<div style="color:var(--blue);font-size:10px;margin-top:4px">🔄 Trailing SL active</div>' : ""}
      ${nearSL ? '<div style="color:var(--red);font-size:10px;margin-top:3px;font-weight:700">⚠️ NEAR STOP LOSS</div>' : ""}
    </div>`;
  }).join("");
}

// ══════════════════════════════════════════════════════════════════════════════
// 4. ACTIVITY  — every 1.5 s
// ══════════════════════════════════════════════════════════════════════════════
async function fetchActivity() {
  try {
    const r = await fetch("/api/activity");
    const d = await r.json();
    renderActivity(d.logs || []);
  } catch (_) {}
}

function renderActivity(logs) {
  const feed = document.getElementById("activity-feed");
  if (!feed) return;
  const wasAtBottom = feed.scrollHeight - feed.scrollTop <= feed.clientHeight + 10;
  feed.innerHTML = logs.slice(-80).reverse().map(l => {
    const cls = `log-${l.color || "white"}`;
    return `<div class="log-entry">
      <span class="log-time">${l.time}</span>
      <span class="${cls}">${escHtml(l.message)}</span>
    </div>`;
  }).join("");
  if (wasAtBottom) feed.scrollTop = 0;
}

// ══════════════════════════════════════════════════════════════════════════════
// 5. SIGNALS  — every 15 s
// ══════════════════════════════════════════════════════════════════════════════
async function fetchSignals() {
  try {
    const r = await fetch("/api/signals");
    const d = await r.json();
    allSignals = d.signals || [];

    const buys   = allSignals.filter(s => ["STRONG BUY","BUY"].includes(s.signal_label)).length;
    const strong = allSignals.filter(s => s.signal_label === "STRONG BUY").length;
    setText("m-scanned",          allSignals.length);
    setText("m-signals",          buys);
    setText("m-strong",           strong);
    setText("signal-count-badge", allSignals.length);

    renderSignalTable();
    renderSidebarSignals();
  } catch (_) {}
}

function renderSignalTable() {
  const tbody = document.getElementById("signal-tbody");
  let filtered = allSignals;
  if (signalFilter === "strong") filtered = allSignals.filter(s => s.signal_label === "STRONG BUY");
  if (signalFilter === "buy")    filtered = allSignals.filter(s => ["STRONG BUY","BUY"].includes(s.signal_label));
  if (signalFilter === "watch")  filtered = allSignals.filter(s => s.signal_label === "WATCH");

  if (!filtered.length) {
    tbody.innerHTML = `<tr><td colspan="9" class="empty-td">No signals${signalFilter !== "all" ? " matching filter" : " found — waiting for scan"}</td></tr>`;
    return;
  }

  tbody.innerHTML = filtered.map((s, i) => {
    const label   = s.signal_label || "WATCH";
    const badgeCls = label === "STRONG BUY" ? "badge-strong-buy" :
                     label === "BUY"        ? "badge-buy"  :
                     label === "WATCH"      ? "badge-watch" : "badge-avoid";
    const action   = s.action || "WAIT";
    const actCls   = action === "BUY NOW" ? "action-buy-now" :
                     action === "HOLD"    ? "action-hold"    :
                     action === "WAIT"    ? "action-wait"    : "action-avoid";
    const chgCls   = s.change_24h >= 0 ? "pnl-pos" : "pnl-neg";
    const rsiCls   = s.rsi >= 70 ? "red" : s.rsi <= 35 ? "green" : "";
    const confPct  = s.confidence || 0;
    const confClr  = confPct >= 75 ? "var(--green)" : confPct >= 65 ? "var(--gold)" : "var(--red)";

    return `<tr data-market="${s.market}">
      <td class="dim">${i+1}</td>
      <td><b>${s.coin || s.symbol}</b><br><span class="dim" style="font-size:10px">${s.market}</span></td>
      <td class="price-live">₹${fmtP(s.price)}</td>
      <td class="${chgCls}">${s.change_24h >= 0 ? "+" : ""}${(s.change_24h||0).toFixed(2)}%</td>
      <td><span class="badge ${badgeCls}">${label}</span></td>
      <td>
        <div class="conf-wrap">
          <div class="conf-bar"><div class="conf-fill" style="width:${confPct}%;background:${confClr}"></div></div>
          <span class="conf-val" style="color:${confClr}">${confPct.toFixed(0)}%</span>
        </div>
      </td>
      <td>${tfBadge(s.tf_5m, s.tf_15m, s.tf_1h, s.tf_agreement)}</td>
      <td class="${rsiCls}">${(s.rsi||0).toFixed(0)}</td>
      <td class="${actCls}"><b>${action}</b></td>
    </tr>`;
  }).join("");
}

function tfBadge(tf5, tf15, tf1h, agree) {
  const dot = tf => tf === "bullish" ? `<span style="color:var(--green)">▲</span>` : `<span style="color:var(--red)">▼</span>`;
  return `${dot(tf5)}${dot(tf15)}${dot(tf1h)} <span class="dim">${agree||0}%</span>`;
}

function renderSidebarSignals() {
  const el = document.getElementById("sidebar-signals");
  if (!el) return;
  const top = allSignals.filter(s =>
    ["STRONG BUY","BUY","WATCH"].includes(s.signal_label)).slice(0, 20);
  if (!top.length) {
    el.innerHTML = `<div class="empty-msg">Run a scan to see signals</div>`;
    return;
  }
  el.innerHTML = top.map(s => {
    const label  = s.signal_label || "WATCH";
    const bc     = label === "STRONG BUY" ? "badge-strong-buy" :
                   label === "BUY"        ? "badge-buy" : "badge-watch";
    const chgCls = s.change_24h >= 0 ? "pnl-pos" : "pnl-neg";
    return `<div class="th-item ${label.includes("BUY") ? "win" : ""}">
      <span class="th-sym">${s.coin || s.symbol}</span>
      <span class="badge ${bc}" style="align-self:center">${label}</span>
      <span class="th-pnl ${chgCls}">${s.change_24h>=0?"+":""}${(s.change_24h||0).toFixed(1)}%</span>
    </div>`;
  }).join("");
}

// ══════════════════════════════════════════════════════════════════════════════
// 6. TRADE HISTORY  — every 10 s
// ══════════════════════════════════════════════════════════════════════════════
async function fetchTrades() {
  try {
    const r = await fetch("/api/trades");
    const d = await r.json();
    allTrades = d.trades || [];
    renderTradeHistory();
  } catch (_) {}
}

function renderTradeHistory() {
  const el = document.getElementById("trade-history-list");
  if (!el) return;
  let filtered = allTrades;
  if (tradeFilter === "wins")   filtered = allTrades.filter(t => t.pnl_inr > 0);
  if (tradeFilter === "losses") filtered = allTrades.filter(t => t.pnl_inr <= 0);

  if (!filtered.length) {
    el.innerHTML = `<div class="empty-msg">No closed trades</div>`;
    return;
  }
  el.innerHTML = filtered.slice(0, 50).map(t => {
    const win = t.pnl_inr > 0;
    return `<div class="th-item ${win ? "win" : "loss"}">
      <div>
        <div class="th-sym">${t.symbol}</div>
        <div class="th-meta">${t.time || ""} • ${t.duration || ""}</div>
        <div class="th-meta">${t.reason || ""}</div>
      </div>
      <div class="th-pnl ${win?"pnl-pos":"pnl-neg"}" style="text-align:right">
        ${t.pnl_inr>=0?"+":""}₹${(t.pnl_inr||0).toFixed(0)}<br>
        <span class="th-meta">${t.pnl_pct>=0?"+":""}${(t.pnl_pct||0).toFixed(1)}%</span>
      </div>
    </div>`;
  }).join("");
}

// ══════════════════════════════════════════════════════════════════════════════
// 7. ANALYTICS
// ══════════════════════════════════════════════════════════════════════════════
async function loadAnalytics(period, btn) {
  // Update active button
  if (btn) {
    document.querySelectorAll(".period-btn").forEach(b => b.classList.remove("active"));
    btn.classList.add("active");
  }

  try {
    const r = await fetch(`/api/analytics?period=${period}`);
    const d = await r.json();
    renderAnalytics(d);
  } catch (_) {}
}

function renderAnalytics(d) {
  const cards = [
    ["Net P&L",    fmt_inr(d.net_pnl),   d.net_pnl   >= 0 ? "pnl-pos" : "pnl-neg"],
    ["Win Rate",   `${d.win_rate || 0}%`, d.win_rate >= 50 ? "pnl-pos" : "pnl-neg"],
    ["Trades",     d.trades_taken,        ""],
    ["Return",     `${d.return_pct || 0}%`, d.return_pct >= 0 ? "pnl-pos" : "pnl-neg"],
    ["Avg Win",    fmt_inr(d.avg_win),    "pnl-pos"],
    ["Avg Loss",   fmt_inr(d.avg_loss),   "pnl-neg"],
  ];
  const el = document.getElementById("analytics-cards");
  if (el) {
    el.innerHTML = cards.map(([label, val, cls]) =>
      `<div class="an-card">
        <div class="an-label">${label}</div>
        <div class="an-val ${cls}">${val}</div>
      </div>`).join("");
  }

  // PnL chart
  if (d.daily_pnl && d.daily_pnl.length) {
    buildPnlChart(d.daily_pnl);
  }
}

function buildPnlChart(data) {
  const ctx = document.getElementById("pnl-chart");
  if (!ctx) return;
  if (pnlChart) { pnlChart.destroy(); pnlChart = null; }

  const labels = data.map(d => d.date.slice(5));
  const values = data.map(d => d.pnl);

  pnlChart = new Chart(ctx.getContext("2d"), {
    type: "bar",
    data: {
      labels,
      datasets: [{
        data: values,
        backgroundColor: values.map(v => v >= 0 ? "rgba(0,255,136,.4)" : "rgba(255,68,68,.4)"),
        borderWidth: 0,
      }],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      animation: false,
      plugins: { legend: { display: false } },
      scales: {
        x: { ticks: { color:"#8b949e", font:{size:9} }, grid:{color:"rgba(48,54,61,.4)"} },
        y: { ticks: { color:"#8b949e", font:{size:9} }, grid:{color:"rgba(48,54,61,.4)"} },
      },
    },
  });
}

// ══════════════════════════════════════════════════════════════════════════════
// 8. COUNTDOWN
// ══════════════════════════════════════════════════════════════════════════════
function updateCountdown() {
  if (!nextScanEpoch) { setText("bs-scan", "—"); return; }
  const diff = Math.max(0, nextScanEpoch - Date.now());
  const m = Math.floor(diff / 60000);
  const s = Math.floor((diff % 60000) / 1000);
  const txt = `${m}:${s.toString().padStart(2,"0")}`;
  setText("bs-scan", txt);
}

// ══════════════════════════════════════════════════════════════════════════════
// ACCOUNT  — every 10 s
// ══════════════════════════════════════════════════════════════════════════════
async function fetchAccount() {
  try {
    const r = await fetch("/api/account");
    const d = await r.json();
    renderAccount(d);
  } catch (_) {}
}

function renderAccount(d) {
  // Balance list
  const list = document.getElementById("balance-list");
  if (list) {
    const bals = d.balances || {};
    const priority = ["USDT", "INR", "USDC"];
    const keys = Object.keys(bals).sort((a, b) => {
      const ai = priority.indexOf(a); const bi = priority.indexOf(b);
      if (ai >= 0 && bi >= 0) return ai - bi;
      if (ai >= 0) return -1;
      if (bi >= 0) return 1;
      return a.localeCompare(b);
    });
    if (!keys.length) {
      list.innerHTML = `<div class="balance-loading">No balances found</div>`;
    } else {
      list.innerHTML = keys.map(cur => {
        const b   = bals[cur];
        const lk  = b.locked > 0
          ? `<span class="balance-locked"> +${b.locked.toFixed(4)} lk</span>` : "";
        return `<div class="balance-item">
          <span class="balance-currency">${cur}</span>
          <span><span class="balance-amount">${b.balance.toFixed(4)}</span>${lk}</span>
        </div>`;
      }).join("");
    }
  }

  // Paper badge
  const pb = document.getElementById("acc-paper-badge");
  if (pb) pb.classList.toggle("hidden", !d.paper_trading);

  // Risk info
  setText("acc-trade-size", `₹${(d.max_loss_per_trade || 0).toFixed(0)}`);
  setText("acc-daily-stop",  `₹${(d.max_daily_loss || 0).toFixed(0)}`);
  if (d.max_daily_loss) dailyLossLimit = d.max_daily_loss;

  // Settings tab: detected balance card
  const detBal = document.getElementById("det-balance");
  if (detBal && d.detected_balance > 0) {
    const sym = d.detected_currency === "INR" ? "₹" : "";
    detBal.textContent =
      `${sym}${d.detected_balance.toLocaleString("en-IN",{maximumFractionDigits:4})} ${d.detected_currency}`;
  }
  const detComp = document.getElementById("det-computed");
  if (detComp && d.max_loss_per_trade > 0) {
    detComp.textContent =
      `Loss/trade: ₹${d.max_loss_per_trade.toFixed(0)} | Daily stop: ₹${d.max_daily_loss.toFixed(0)}`;
  }

  // Sync settings dropdowns
  const riskSel = document.getElementById("s-risk-pct");
  if (riskSel && d.risk_per_trade_pct) riskSel.value = d.risk_per_trade_pct;
  const dailySel = document.getElementById("s-daily-pct");
  if (dailySel && d.daily_loss_pct) dailySel.value = d.daily_loss_pct;
}

// ══════════════════════════════════════════════════════════════════════════════
// 9. FILTERS
// ══════════════════════════════════════════════════════════════════════════════
function filterSignals(f, btn) {
  signalFilter = f;
  document.querySelectorAll(".filter-btn").forEach(b => {
    if (["all","strong","buy","watch"].includes(b.dataset.sf))
      b.classList.remove("active");
  });
  if (btn) btn.classList.add("active");
  renderSignalTable();
}

function filterTrades(f, btn) {
  tradeFilter = f;
  document.querySelectorAll(".micro-btn").forEach(b => b.classList.remove("active"));
  if (btn) btn.classList.add("active");
  renderTradeHistory();
}

// ══════════════════════════════════════════════════════════════════════════════
// 10. BOT CONTROLS
// ══════════════════════════════════════════════════════════════════════════════
async function pauseResume() {
  const endpoint = botMode === "ACTIVE" ? "/api/pause" : "/api/resume";
  try {
    await fetch(endpoint, { method: "POST" });
    showAlert(botMode === "ACTIVE" ? "⏸️ Bot paused" : "▶️ Bot resumed", "yellow");
  } catch (_) {}
}

async function emergencyStop() {
  if (!confirm("🛑 EMERGENCY STOP: Close all open positions NOW?")) return;
  try {
    await fetch("/api/emergency", { method: "POST" });
    showAlert("🛑 EMERGENCY STOP executed — all positions closed!", "red");
  } catch (_) {}
}

async function forceRefresh() {
  try {
    await fetch("/api/force_scan", { method: "POST" });
    showAlert("🔍 Manual scan triggered!", "blue");
    setTimeout(fetchSignals, 2000);
  } catch (_) {}
}

async function saveSettings() {
  const body = {
    risk_pct:   parseFloat(document.getElementById("s-risk-pct")?.value)  || 5,
    daily_pct:  parseFloat(document.getElementById("s-daily-pct")?.value) || 15,
    max_trades: parseInt(document.getElementById("s-max-trades").value)   || 3,
    min_conf:   parseInt(document.getElementById("s-conf").value)         || 72,
  };
  try {
    const r = await fetch("/api/settings", {
      method:  "POST",
      headers: { "Content-Type": "application/json" },
      body:    JSON.stringify(body),
    });
    const d = await r.json();
    const msg = document.getElementById("settings-msg");
    if (msg) {
      msg.textContent = "✅ Saved!";
      msg.className = "settings-msg pnl-pos";
      msg.classList.remove("hidden");
      setTimeout(() => msg.classList.add("hidden"), 2000);
    }
  } catch (_) {}
}

// ══════════════════════════════════════════════════════════════════════════════
// 11. UI HELPERS
// ══════════════════════════════════════════════════════════════════════════════
let _alertTimer = null;
function showAlert(msg, type) {
  const el = document.getElementById("alert-banner");
  if (!el) return;
  el.textContent = msg;
  el.className = `alert-banner alert-${type}`;
  if (_alertTimer) clearTimeout(_alertTimer);
  _alertTimer = setTimeout(() => { el.className = "alert-banner hidden"; }, 5000);
}

function showTab(id) {
  document.querySelectorAll(".tab-content").forEach(el => el.classList.remove("active"));
  document.querySelectorAll(".sidebar-tab").forEach(el => el.classList.remove("active"));
  const tab = document.getElementById(id);
  if (tab) tab.classList.add("active");
  document.querySelectorAll(`.sidebar-tab[data-tab="${id}"]`).forEach(el => el.classList.add("active"));
}

let sidebarCollapsed = false;
function toggleSidebar() {
  sidebarCollapsed = !sidebarCollapsed;
  const sb = document.getElementById("sidebar");
  if (sb) sb.classList.toggle("collapsed", sidebarCollapsed);
}

function setText(id, val) {
  const el = document.getElementById(id);
  if (el) el.textContent = val;
}

function escHtml(str) {
  return String(str)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;");
}

function fmtP(price) {
  if (price == null || isNaN(price)) return "—";
  if (price >= 10000) return price.toLocaleString("en-IN", {maximumFractionDigits:0});
  if (price >= 100)   return price.toFixed(2);
  if (price >= 1)     return price.toFixed(4);
  if (price >= 0.001) return price.toFixed(6);
  return price.toExponential(3);
}

function fmt_inr(n) {
  if (n == null) return "₹0";
  const sign = n < 0 ? "-" : (n > 0 ? "+" : "");
  return sign + "₹" + Math.abs(n).toFixed(0);
}
