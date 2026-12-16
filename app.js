// app.js: reads predictions.json and draws the page

let data;                                          // everything from predictions.json
const state = { opponent: null, home: 0, player: null };
const $ = (id) => document.getElementById(id);     // shortcut: $("name") = the element with id="name"
const pct = (p) => Math.round(p * 100);            // 0.347 -> 35

// ---------- 1. Start: load the file, fill the dropdown and the model table ----------
async function init() {
  data = await (await fetch("predictions.json")).json();

  state.opponent = data.next.opponent;             // start on the real next match
  state.home = data.next.home;

  $("opponent").innerHTML = data.opponents
    .map((o) => `<option value="${o.id}">${o.name} (concedes ${o.conceded.toFixed(1)}/game)</option>`)
    .join("");
  $("opponent").value = state.opponent;
  $("through").textContent = "Data through " + data.data_through;

  // When the user changes something, redraw
  $("opponent").onchange = (e) => { state.opponent = e.target.value; render(); };
  document.querySelectorAll("#venue button").forEach((b) => {
    b.onclick = () => { state.home = Number(b.dataset.home); render(); };
  });

  showModel();
  render();
}

// ---------- 2. Ranked list for the chosen opponent + home/away ----------
function render() {
  document.querySelectorAll("#venue button").forEach((b) =>
    b.classList.toggle("on", Number(b.dataset.home) === state.home));

  const rows = data.predictions[`${state.opponent}|${state.home}`];

  $("players").innerHTML = rows.map((r) => {
    const info = data.players.find((p) => p.id === r.player_id);
    const flag = info.games < 10 ? ' <span class="flag">small sample</span>' : "";
    return `
      <li data-id="${r.player_id}">
        <div class="row"><span>${info.name}${flag}</span><span>${pct(r.prob)}%</span></div>
        <div class="bar"><div style="width:${pct(r.prob)}%"></div></div>
      </li>`;
  }).join("");

  document.querySelectorAll("#players li").forEach((li) => {
    li.onclick = () => showPlayer(li.dataset.id);
  });

  // keep the same player if he's still listed, else show the top one
  const ids = rows.map((r) => r.player_id);
  showPlayer(ids.includes(state.player) ? state.player : ids[0]);
}

// ---------- 3. One player's details ----------
function showPlayer(id) {
  state.player = id;
  document.querySelectorAll("#players li").forEach((li) =>
    li.classList.toggle("active", li.dataset.id === id));

  const r = data.predictions[`${state.opponent}|${state.home}`].find((x) => x.player_id === id);
  const info = data.players.find((p) => p.id === id);
  const opp = data.opponents.find((o) => o.id === state.opponent);

  $("name").textContent = info.name;
  $("match").textContent = `${state.home ? "vs" : "at"} ${opp.name} · LaLiga`;
  $("prob").textContent = pct(r.prob);
  $("meter").style.width = pct(r.prob) + "%";
  $("odds").textContent = `Fair odds ${r.fair_odds.toFixed(2)} · model: ${data.model.winner}`;

  // Why: green bars go right (up), red bars go left (down)
  const biggest = Math.max(...r.factors.map((f) => Math.abs(f.push)), 0.01);
  $("factors").innerHTML = r.factors.map((f) => {
    const w = (Math.abs(f.push) / biggest) * 50;
    const pos = f.push >= 0 ? `left:50%;width:${w}%` : `left:${50 - w}%;width:${w}%`;
    return `
      <div class="factor">${f.label} <span class="muted">· ${f.value}</span>
        <div class="track"><div class="push ${f.push >= 0 ? "up" : "down"}" style="${pos}"></div></div>
      </div>`;
  }).join("");

  $("source").textContent = r.source === "AI" ? "AI explanation" : "Explanation";
  $("explain").textContent = r.explanation;

  $("recent").innerHTML = info.recent.map((g) => `
    <tr><td>${g.date}</td><td>${g.match}</td><td>${g.comp}</td>
        <td>${g.minutes}${g.started ? "" : " (sub)"}</td>
        <td class="${g.sot >= 2 ? "hit" : ""}">${g.sot}</td></tr>`).join("");
}

// ---------- 4. Model comparison table ----------
function showModel() {
  $("scores").innerHTML = Object.entries(data.model.scores)
    .sort((a, b) => b[1].auc - a[1].auc)
    .map(([name, s]) => `
      <tr class="${name === data.model.winner ? "win" : ""}">
        <td>${name}${name === data.model.winner ? " ✓" : ""}</td>
        <td>${s.auc.toFixed(3)}</td><td>${s.log_loss.toFixed(4)}</td>
      </tr>`).join("");
}

init();