"use strict";
const $ = (s) => document.querySelector(s);
let state = { view: "board", game: "", system: "", games: [],
              adminToken: sessionStorage.getItem("scoreboard-admin-token") || "" };

const GLYPHS = {
  star: "★", heart: "♥", spade: "♠", club: "♣", diamond: "♦", bolt: "⚡",
  sun: "☀", moon: "☾", knight: "♞", crown: "♛", circle: "●", triangle: "▲",
};

function el(tag, cls, text) {
  const n = document.createElement(tag);
  if (cls) n.className = cls;
  if (text !== undefined) n.textContent = text; // textContent only: untrusted cabinet data
  return n;
}
function fmtScore(n) { return Number(n).toLocaleString("en-US"); }
function deleteCell(row) {
  const td = el("td");
  if (!state.adminToken) return td;
  const b = el("button", "del", "Delete");
  b.onclick = async () => {
    if (!confirm("Delete this score?")) return;
    const r = await fetch("/api/scores/" + encodeURIComponent(row.id), {
      method: "DELETE", headers: { "X-API-Token": state.adminToken } });
    if (r.ok) render();
    else alert("Delete failed (" + r.status + ") - check the admin token.");
  };
  td.appendChild(b);
  return td;
}
function playerLabel(row) {
  const glyph = GLYPHS[row.character] || row.character || "";
  const name = row.initials || (row.character ? row.character.toUpperCase() : "???");
  return { glyph, name };
}
async function getJSON(path) {
  const r = await fetch(path);
  if (!r.ok) throw new Error(path + " -> " + r.status);
  return r.json();
}
function table(headers, rows) {
  const t = el("table");
  const head = el("tr");
  headers.forEach(([label, cls]) => head.appendChild(el("th", cls, label)));
  t.appendChild(head);
  rows.forEach((cells) => {
    const tr = el("tr");
    cells.forEach((c) => tr.appendChild(c));
    t.appendChild(tr);
  });
  return t;
}

async function loadGames() {
  state.games = await getJSON("/api/games");
  const wrap = $("#games");
  wrap.textContent = "";
  const all = el("button", "chip" + (!state.game ? " active" : ""));
  all.appendChild(document.createTextNode("All games "));
  const small = el("small", "", `(${state.games.length})`); all.appendChild(small);
  all.onclick = () => { state.game = ""; state.system = ""; render(); };
  wrap.appendChild(all);
  state.games.forEach((g) => {
    const b = el("button", "chip" + (state.game === g.game && state.system === g.system ? " active" : ""));
    b.appendChild(document.createTextNode(g.game + " "));
    b.appendChild(el("small", "", `· ${g.plays} plays` + (g.score_order === "asc" ? " · low wins ↓" : "")));
    b.onclick = () => { state.game = g.game; state.system = g.system; render(); };
    wrap.appendChild(b);
  });
}

async function renderBoard() {
  const q = $("#search").value.trim().toLowerCase();
  let path = "/api/leaderboard?limit=100";
  if (state.game) path += "&game=" + encodeURIComponent(state.game);
  if (state.system) path += "&system=" + encodeURIComponent(state.system);
  let rows = await getJSON(path);
  if (q) rows = rows.filter((r) =>
    (r.initials || "").toLowerCase().includes(q) ||
    (r.game || "").toLowerCase().includes(q) ||
    (r.character || "").toLowerCase().includes(q));
  const main = $("#results"); main.textContent = "";
  if (!rows.length) { main.appendChild(el("div", "empty", "No scores yet — be the first on the cabinet!")); return; }
  const trs = rows.slice(0, 50).map((r, i) => {
    const p = playerLabel(r);
    const who = el("td", "player");
    if (p.glyph) who.appendChild(el("span", "glyph", p.glyph));
    who.appendChild(document.createTextNode(p.name));
    const date = (r.played_at || "").slice(0, 10);
    const cells = [
      el("td", "rank", "#" + (i + 1)),
      who,
      el("td", "", r.game + (r.system ? "  (" + r.system + ")" : "")),
      el("td", "score", fmtScore(r.score)),
      el("td", "hide-sm", date),
    ];
    if (state.adminToken) cells.push(deleteCell(r));
    return cells;
  });
  const headers = [["#", "rank"], ["Player", ""], ["Game", ""],
                   ["Score" + (rows[0].score_order === "asc" ? " (low wins)" : ""), "score"],
                   ["Date", "hide-sm"]];
  if (state.adminToken) headers.push(["Admin", ""]);
  main.appendChild(table(headers, trs));
}

async function renderRecent() {
  const rows = await getJSON("/api/recent?limit=50");
  const main = $("#results"); main.textContent = "";
  if (!rows.length) { main.appendChild(el("div", "empty", "No scores yet.")); return; }
  const trs = rows.map((r) => {
    const p = playerLabel(r);
    const who = el("td", "player");
    if (p.glyph) who.appendChild(el("span", "glyph", p.glyph));
    who.appendChild(document.createTextNode(p.name));
    const cells = [who, el("td", "", r.game), el("td", "score", fmtScore(r.score)),
            el("td", "hide-sm", (r.played_at || "").slice(0, 16).replace("T", " "))];
    if (state.adminToken) cells.push(deleteCell(r));
    return cells;
  });
  const headers = [["Player", ""], ["Game", ""], ["Score", "score"], ["When", "hide-sm"]];
  if (state.adminToken) headers.push(["Admin", ""]);
  main.appendChild(table(headers, trs));
}

async function renderPlayers() {
  const q = $("#search").value.trim();
  const rows = await getJSON("/api/players?limit=100" + (q ? "&q=" + encodeURIComponent(q) : ""));
  const main = $("#results"); main.textContent = "";
  if (!rows.length) { main.appendChild(el("div", "empty", "No players yet.")); return; }
  const trs = rows.map((r) => {
    const who = el("td", "player");
    const glyph = GLYPHS[r.character] || r.character || "";
    if (glyph) who.appendChild(el("span", "glyph", glyph));
    who.appendChild(document.createTextNode(r.initials || r.character.toUpperCase() || "???"));
    return [who, el("td", "", String(r.plays)), el("td", "", String(r.games)),
            el("td", "score", fmtScore(r.best_score))];
  });
  main.appendChild(table([["Player", ""], ["Plays", ""], ["Games", ""], ["Best score", "score"]], trs));
}

async function render() {
  document.querySelectorAll("nav button").forEach((b) =>
    b.classList.toggle("active", b.dataset.view === state.view));
  $("#games").style.display = state.view === "board" ? "" : "none";
  $("#search").style.display = state.view === "recent" ? "none" : "";
  try {
    if (state.view === "board") { await loadGames(); await renderBoard(); }
    else if (state.view === "recent") await renderRecent();
    else await renderPlayers();
  } catch (e) {
    $("#results").textContent = "";
    $("#results").appendChild(el("div", "empty", "Could not load scores (" + e.message + "). Is the server running?"));
  }
}

document.querySelectorAll("nav button").forEach((b) =>
  b.onclick = () => { state.view = b.dataset.view; render(); });
let debounce;
$("#search").addEventListener("input", () => { clearTimeout(debounce); debounce = setTimeout(render, 250); });

const adminInput = $("#admin-token");
adminInput.value = state.adminToken;
adminInput.addEventListener("change", () => {
  state.adminToken = adminInput.value.trim();
  if (state.adminToken) sessionStorage.setItem("scoreboard-admin-token", state.adminToken);
  else sessionStorage.removeItem("scoreboard-admin-token");
  render();
});

// Live updates: server pushes an event whenever a score lands or is deleted.
try {
  const live = new EventSource("/api/events");
  let liveTimer;
  live.onmessage = () => { clearTimeout(liveTimer); liveTimer = setTimeout(render, 300); };
} catch (e) { /* very old browser: the 30s poll below still covers us */ }

(async () => {
  try {
    const h = await getJSON("/api/health");
    $("#status").textContent =
      `${h.scores} scores · ${h.players ?? "?"} players · ${h.games ?? "?"} games`;
  } catch { $("#status").textContent = "server offline"; }
  render();
  setInterval(render, 30000); // fallback poll if the live stream drops
})();
