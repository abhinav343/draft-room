"use strict";

const $ = (id) => document.getElementById(id);
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const pct = (x) => `${Math.round(x * 100)}%`;
const ROLE_ORDER = ["top", "jungle", "mid", "bot", "support"];
let LOW_N = 5;
let TEAMS = [];
const state = { tab: "scout", actions: [] };

async function getJSON(url, options) {
  const r = await fetch(url, options);
  return r.json();
}

function since() { return $("since").value; }
function teamName(id) { return (TEAMS.find((t) => t.id === id) || {}).name || id; }
function lowClass(n) { return n < LOW_N ? ' class="low"' : ""; }

async function init() {
  const data = await getJSON(`/api/teams`);
  LOW_N = data.low_n;
  $("lown").textContent = LOW_N;
  TEAMS = data.teams;
  $("champ-list").innerHTML = data.champions.map((c) => `<option value="${esc(c)}">`).join("");
  const opts = (sel) => TEAMS.map((t) => `<option value="${esc(t.id)}"${t.id === sel ? " selected" : ""}>${esc(t.name)} · ${t.n} games since 2025${t.event ? " · " + esc(t.event.split(" - ")[0]) : ""}</option>`).join("");
  const c9 = (TEAMS.find((t) => /Cloud9/.test(t.name)) || TEAMS[0]).id;
  const sameLeague = TEAMS.filter((t) => t.id !== c9 && (t.event || "").startsWith("LCS"));
  const opp = (sameLeague[0] || TEAMS.find((t) => t.id !== c9)).id;
  $("us").innerHTML = opts(c9);
  $("them").innerHTML = opts(opp);
  for (const id of ["us", "them", "since"]) $(id).addEventListener("change", refresh);
  $("series").addEventListener("change", renderPlan);
  for (const id of ["us-side", "first-side", "locked"]) $(id).addEventListener("change", runDraft);
  document.querySelectorAll("nav button").forEach((b) => b.addEventListener("click", () => showTab(b.dataset.tab)));
  $("act").addEventListener("submit", (e) => { e.preventDefault(); lockIn($("champ").value.trim()); });
  $("undo").addEventListener("click", () => { state.actions.pop(); runDraft(); });
  $("reset").addEventListener("click", () => { state.actions = []; runDraft(); });
  const [hashTab, hashQuery] = location.hash.slice(1).split("?");
  const demo = new URLSearchParams(hashQuery || "").get("actions");
  if (demo) state.actions = demo.split(",").map((c) => c.trim()).filter(Boolean);
  const fromHash = hashTab;
  if (["scout", "plan", "draft"].includes(fromHash)) showTab(fromHash); else refresh();
}

function showTab(tab) {
  if (location.hash.slice(1).split("?")[0] !== tab) history.replaceState(null, "", "#" + tab);
  state.tab = tab;
  document.querySelectorAll("nav button").forEach((b) => b.setAttribute("aria-selected", String(b.dataset.tab === tab)));
  document.querySelectorAll(".tab").forEach((s) => { s.hidden = s.id !== tab; });
  refresh();
}

function refresh() {
  if (state.tab === "scout") renderScout();
  if (state.tab === "plan") renderPlan();
  if (state.tab === "draft") runDraft();
}

/* ---------- Scout ---------- */

function rateTable(rows, n, label, limit = 10) {
  if (!rows.length) return `<p class="note">No ${label.toLowerCase()} in these games.</p>`;
  const body = rows.slice(0, limit).map((r) => `
    <tr${lowClass(r.n)}><td>${esc(r.champ)}</td>
    <td class="num">${r.n} of ${n}</td>
    <td><span class="bar" style="width:${Math.round(r.rate * 90)}px"></span>${pct(r.rate)}</td></tr>`).join("");
  return `<table><thead><tr><th>Champion</th><th class="num">Games</th><th>Rate</th></tr></thead><tbody>${body}</tbody></table>`;
}

async function renderScout() {
  const id = $("them").value;
  const r = await getJSON(`/api/scout?team=${encodeURIComponent(id)}&since=${since()}`);
  const n = r.games.n;
  const rec = (x) => `${x.wins}–${x.n - x.wins}`;
  if (!n) { $("scout").innerHTML = `<p class="note">No games for ${esc(teamName(id))} in this period.</p>`; return; }
  const players = r.players.map((p) => {
    const total = p.pool.reduce((a, c) => a + c.n, 0);
    const rows = p.pool.slice(0, 8).map((c) => `<tr${lowClass(c.n)}><td>${esc(c.champ)}</td><td class="num">${c.n}</td><td class="num">${c.wins}–${c.n - c.wins}</td></tr>`).join("");
    return `<div class="card"><h3>${esc(p.name)}</h3><p class="sub">${esc(p.role)} · ${total} games in this period</p>
      <table><thead><tr><th>Champion</th><th class="num">Games</th><th class="num">W–L</th></tr></thead><tbody>${rows}</tbody></table></div>`;
  }).join("");
  const prio = r.priority_picks.slice(0, 10).map((p) => `<tr${lowClass(p.n)}><td>${esc(p.champ)}</td>
      <td class="num">${p.first_phase} of ${n}</td><td class="num">${p.n}</td><td class="num">${p.wins}–${p.n - p.wins}</td><td class="num">${p.mean_slot.toFixed(1)}</td></tr>`).join("");
  const fearless = r.fearless.map((f) => `<div class="card"><h3>Game ${f.game_no} of a series</h3><p class="sub">${f.n} games</p>
      ${rateTable(f.picks, f.n, "Picks", 6)}</div>`).join("");
  $("scout").innerHTML = `
    <div class="tiles">
      <div class="tile"><div class="k">Record</div><div class="v">${rec(r.games)}</div><div class="s">${n} games</div></div>
      <div class="tile"><div class="k">On blue side</div><div class="v">${rec(r.sides.blue)}</div><div class="s">${r.sides.blue.n} games</div></div>
      <div class="tile"><div class="k">On red side</div><div class="v">${rec(r.sides.red)}</div><div class="s">${r.sides.red.n} games</div></div>
      <div class="tile"><div class="k">Drafting first</div><div class="v">${rec(r.first_draft)}</div><div class="s">${r.first_draft.n} games</div></div>
      <div class="tile"><div class="k">Team strength</div><div class="v">${r.rating}</div><div class="s">Elo rating, 1500 = average start</div></div>
    </div>
    <h2>Their bans</h2>
    <div class="grid">
      <div class="card"><h3>Phase 1 bans</h3><p class="sub">first three bans, ${n} games</p>${rateTable(r.bans_phase1, n, "Bans")}</div>
      <div class="card"><h3>Phase 2 bans</h3><p class="sub">last two bans, ${n} games</p>${rateTable(r.bans_phase2, n, "Bans")}</div>
      <div class="card"><h3>Priority picks</h3><p class="sub">taken in the first three picks</p>
        <table><thead><tr><th>Champion</th><th class="num">Phase 1</th><th class="num">Picked</th><th class="num">W–L</th><th class="num">Avg slot</th></tr></thead><tbody>${prio}</tbody></table></div>
    </div>
    <h2>Player pools</h2><div class="grid">${players}</div>
    <h2>Game by game in Fearless series</h2><p class="note">What they pick in game 1, 2, 3 of a series, once earlier picks are locked out.</p>
    <div class="grid">${fearless}</div>`;
}

/* ---------- Fearless plan ---------- */

async function renderPlan() {
  const us = $("us").value, them = $("them").value, games = $("series").value;
  const r = await getJSON(`/api/plan?us=${encodeURIComponent(us)}&them=${encodeURIComponent(them)}&games=${games}&since=${since()}`);
  const cards = r.players.map((p) => {
    const rows = p.champs.map((c) => `<tr${lowClass(c.n)}><td>${esc(c.champ)}</td><td class="num">${c.n}</td><td class="num">${c.wins}–${c.n - c.wins}</td>
      <td class="num">${c.contest_n} of ${r.opponent_games}</td>
      <td><span class="chip ${c.advice === "spend early" ? "early" : "hold"}">${esc(c.advice)}</span></td></tr>`).join("");
    return `<div class="card"><h3>${esc(p.name)}</h3><p class="sub">${esc(p.role)} · ${p.comfort_depth} champions with 3+ games</p>
      ${p.warning ? `<p class="warning">${esc(p.warning)}</p>` : ""}
      <table><thead><tr><th>Champion</th><th class="num">Games</th><th class="num">W–L</th><th class="num">They pick/ban</th><th>When</th></tr></thead><tbody>${rows}</tbody></table></div>`;
  }).join("");
  $("plan-body").innerHTML = `<p class="note">${esc(r.us.name || teamName(us))} against ${esc(r.them.name || teamName(them))} (${r.opponent_games} opponent games). "They pick/ban" counts the opponent's games where they picked or banned that champion.</p>
    <div class="grid" style="margin-top:12px">${cards}</div>`;
}

/* ---------- Live draft ---------- */

function canonical(champ) {
  const match = [...$("champ-list").options].map((o) => o.value).find((c) => c.toLowerCase() === champ.toLowerCase());
  return match || champ;
}

function lockIn(champ) {
  if (!champ) return;
  state.actions.push(canonical(champ));
  $("champ").value = "";
  runDraft();
}

function sideColumn(side, r, usSide) {
  const who = side === usSide ? teamName($("us").value) : teamName($("them").value);
  const eff = Object.fromEntries((r.effects || []).map((e) => [e.champ, e]));
  const bans = [0, 1, 2, 3, 4].map((i) => {
    const c = r.bans[side][i];
    return `<div class="slot ${c ? "ban" : "empty"}">${c ? esc(c) : "ban " + (i + 1)}</div>`;
  }).join("");
  const picks = [0, 1, 2, 3, 4].map((i) => {
    const c = r.picks[side][i];
    if (!c) return `<div class="slot empty">pick ${i + 1}</div>`;
    const e = eff[c];
    const note = e && e.n ? `${e.effect >= 0 ? "+" : ""}${e.effect.toFixed(2)} log-odds · ${e.n} games` : "no games";
    return `<div class="slot">${esc(c)}<span class="eff" title="Shrunk champion effect and its sample size">${note}</span></div>`;
  }).join("");
  return `<div class="side ${side}"><h4>${side === "blue" ? "Blue" : "Red"} side · ${esc(who)}</h4>
    <div class="slot-label">Bans</div><div class="slots">${bans}</div>
    <div class="slot-label">Picks</div><div class="slots">${picks}</div></div>`;
}

function meter(r, usSide) {
  const w = r.win;
  const flip = usSide === "red";
  const p = flip ? 1 - w.p : w.p, base = flip ? 1 - w.base : w.base;
  const lo = flip ? 1 - w.hi : w.lo, hi = flip ? 1 - w.lo : w.hi;
  const x = (v) => 10 + v * 580;
  const delta = Math.round(p * 100) - Math.round(base * 100);  // match the rounded figures shown
  const color = usSide === "blue" ? "var(--blue)" : "var(--red)";
  return `<div class="meter"><h4>Our win chance</h4>
    <div class="big">${pct(p)}</div>
    <svg viewBox="0 0 600 64" role="img" aria-label="Win chance ${pct(p)}, range ${pct(lo)} to ${pct(hi)}, team strength alone ${pct(base)}">
      <rect x="10" y="22" width="580" height="12" rx="6" fill="#eef0f3"/>
      <rect x="${x(lo)}" y="22" width="${Math.max(2, x(hi) - x(lo))}" height="12" fill="${color}" opacity="0.25"/>
      <line x1="${x(0.5)}" x2="${x(0.5)}" y1="16" y2="40" stroke="#9aa1ab" stroke-width="1" stroke-dasharray="2 2"/>
      <line x1="${x(base)}" x2="${x(base)}" y1="14" y2="42" stroke="#5c6370" stroke-width="2"/>
      <circle cx="${x(p)}" cy="28" r="7" fill="${color}" stroke="#fff" stroke-width="2"/>
      <text x="10" y="58" font-size="11" fill="#5c6370">0%</text>
      <text x="${x(0.5)}" y="58" font-size="11" fill="#5c6370" text-anchor="middle">50%</text>
      <text x="590" y="58" font-size="11" fill="#5c6370" text-anchor="end">100%</text>
      <text x="${x(base)}" y="10" font-size="11" fill="#5c6370" text-anchor="middle">team strength ${pct(base)}</text>
    </svg>
    <p class="explain">Team strength alone gives ${pct(base)}. The picks so far move it ${delta >= 0 ? "+" : ""}${delta} points (likely range ${pct(lo)}–${pct(hi)}).
    On held-out games, picks add very little to team strength, so treat the draft part as a nudge, not a verdict.</p></div>`;
}

async function runDraft() {
  const usSide = $("us-side").value;
  const locked = $("locked").value.split(",").map((s) => canonical(s.trim())).filter(Boolean);
  const body = { us: $("us").value, them: $("them").value, us_side: usSide, first_side: $("first-side").value,
                 actions: state.actions, locked, since: since() || null };
  const r = await getJSON("/api/draft", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  if (r.error && r.error_at !== undefined) state.actions = state.actions.slice(0, r.error_at);
  $("error").textContent = r.error || "";
  if (!r.picks) return;
  $("sides").innerHTML = sideColumn("blue", r, usSide) + sideColumn("red", r, usSide);
  $("meter").innerHTML = meter(r, usSide);
  if (!r.next) {
    $("step").textContent = "Draft complete.";
    $("sug-title").textContent = "Suggestions";
    $("suggestions").innerHTML = "";
    return;
  }
  const whose = r.next.side === usSide ? "Our" : "Their";
  $("step").innerHTML = `Step ${r.next.n} of 20: <span class="side-${r.next.side}">${whose} ${esc(r.next.type)}</span> (${r.next.side} side)`;
  $("sug-title").textContent = r.for === "us" ? `Suggested ${r.next.type}s` : `They will probably ${r.next.type}`;
  $("suggestions").innerHTML = r.suggestions.map((s) => `<li><button type="button" data-champ="${esc(s.champ)}">
      <span class="champ">${esc(s.champ)}</span><span class="role">${esc(s.role || "")}</span>
      <span class="why">${esc(s.reason)}</span></button></li>`).join("") || `<li class="note">No data-backed suggestion for this step.</li>`;
  $("suggestions").querySelectorAll("button").forEach((b) => b.addEventListener("click", () => lockIn(b.dataset.champ)));
  $("champ").focus();
}

init();
