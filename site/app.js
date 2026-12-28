let preserveInitial=true;
let initialExplicit=false;
const DATA = "../derived/web";
const MAPS = "../assets/maps";
const TRANSFORMS = "../assets/map_transforms.json";

const state = { team: null, map: null, side: "defender", layer: "utility", ability: null, bucket: "all", rays: true };
let index = null;
let transforms = null;
const teamCache = {};
const images = {};

const $ = (id) => document.getElementById(id);

function uv(x, y, t) {
  return [y * t.xMultiplier + t.xScalarToAdd, x * t.yMultiplier + t.yScalarToAdd];
}
function sideWord(side) { return side === "attacker" ? "attack" : "defense"; }
function title(s) { return s ? s[0].toUpperCase() + s.slice(1) : s; }
function abilityLabel(s) { return s ? s.split("-").map(title).join(" ") : s; }

async function getTeam(id) {
  if (!teamCache[id]) {
    const r = await fetch(`${DATA}/teams/${id}.json`);
    teamCache[id] = await r.json();
  }
  return teamCache[id];
}

function loadImage(map) {
  if (images[map]) return images[map];
  const img = new Image();
  img.src = `${MAPS}/${map}.png`;
  images[map] = img;
  return img;
}

function fillSelect(sel, items, value) {
  sel.innerHTML = "";
  for (const it of items) {
    const o = document.createElement("option");
    o.value = it.value; o.textContent = it.label;
    sel.appendChild(o);
  }
  if (value && items.some((i) => i.value === value)) sel.value = value;
}

function group() {
  const t = teamCache[state.team];
  if (!t) return null;
  const m = t.maps[state.map];
  if (!m) return null;
  return m[state.side] || null;
}

function bucketLabel(b) {
  return ({ buy: "before barrier", "0-20": "0–20s", "20-40": "20–40s", "40-60": "40–60s", "60+": "60s+", "post-plant": "after plant" })[b] || b;
}

function renderBars(el, entries, total) {
  el.innerHTML = "";
  const max = Math.max(1, ...entries.map((e) => e[1]));
  for (const [name, n] of entries) {
    const row = document.createElement("div");
    row.className = "bar";
    const pct = total ? Math.round((100 * n) / total) : 0;
    row.innerHTML = `<span>${name}</span><div class="track"><div class="fill" style="width:${(100 * n) / max}%"></div></div><span>${n}${total ? " · " + pct + "%" : ""}</span>`;
    el.appendChild(row);
  }
}

function draw() {
  const canvas = $("mapCanvas");
  const ctx = canvas.getContext("2d");
  const W = canvas.width, H = canvas.height;
  ctx.fillStyle = "#090b0e";
  ctx.fillRect(0, 0, W, H);
  const img = loadImage(state.map);
  if (img.complete && img.naturalWidth) ctx.drawImage(img, 0, 0, W, H);
  else img.onload = () => draw();

  const g = group();
  const t = transforms[state.map];
  const team = teamCache[state.team];
  if (!g || !t) {
    $("headline").textContent = `${team ? team.name : "This team"} has no ${sideWord(state.side)} rounds on ${title(state.map)} in the dataset.`;
$("takeaways").innerHTML = ""; $("buckets").innerHTML = ""; $("players").innerHTML = ""; $("sample").textContent = "";
    $("legend").textContent = "";
    renderCoaching();
    return;
  }

  if (state.layer === "utility") {
    const ab = g.abilities[state.ability];
    const pts = ab ? ab.points.filter((p) => state.bucket === "all" || p[4] === state.bucket) : [];
    for (const p of pts) {
      const [u, v] = uv(p[0], p[1], t);
      const x = u * W, y = v * H;
      if (state.rays && p[2] != null && p[3] != null) {
        const [u2, v2] = uv(p[0] + p[2] * 900, p[1] + p[3] * 900, t);
        ctx.strokeStyle = "rgba(255, 210, 80, 0.55)";
        ctx.lineWidth = 1.5;
        ctx.beginPath(); ctx.moveTo(x, y); ctx.lineTo(u2 * W, v2 * H); ctx.stroke();
      }
      ctx.fillStyle = state.side === "attacker" ? "rgba(255,107,87,0.85)" : "rgba(78,161,255,0.85)";
      ctx.beginPath(); ctx.arc(x, y, 4, 0, Math.PI * 2); ctx.fill();
    }
    $("legend").textContent = `${pts.length} ${abilityLabel(state.ability) || ""} casts shown. Dots are caster positions; yellow ticks show aim direction.`;
  } else {
    const op = g.weapon_kills.operator;
    const lines = op ? op.lines.filter((l) => state.bucket === "all" || l[4] === state.bucket) : [];
    const colors = { "0-20": "#ff4655", "20-40": "#ff9f43", "40-60": "#f6e58d", "60+": "#7bed9f", "post-plant": "#70a1ff", buy: "#dfe4ea" };
    for (const l of lines) {
      const [u, v] = uv(l[0], l[1], t);
      const [u2, v2] = uv(l[2], l[3], t);
      ctx.strokeStyle = colors[l[4]] || "#fff";
      ctx.lineWidth = l[5] ? 3 : 1.6;
      ctx.beginPath(); ctx.moveTo(u * W, v * H); ctx.lineTo(u2 * W, v2 * H); ctx.stroke();
      ctx.fillStyle = ctx.strokeStyle;
      ctx.beginPath(); ctx.arc(u * W, v * H, 4, 0, Math.PI * 2); ctx.fill();
    }
    $("legend").textContent = `${lines.length} Operator kills shown. Lines run from the shooter to the player killed. Thicker lines are opening kills. Colour marks round time.`;
  }
  summarize(g, team);
  renderCoaching();
}

function summarize(g, team) {
  const rounds = g.rounds_observed;
  const side = sideWord(state.side);
  $("headline").textContent = `${team.name} on ${title(state.map)} ${side}`;
  const items = [];
  if (state.layer === "utility") {
    const ab = g.abilities[state.ability];
    if (ab) {
      const shown = ab.points.filter((p) => state.bucket === "all" || p[4] === state.bucket).length;
      items.push(`${ab.casts} ${abilityLabel(state.ability)} casts across ${rounds} ${side} rounds (${ab.per_round ?? "–"} per round).`);
      const topBucket = Object.entries(ab.buckets).sort((a, b) => b[1] - a[1])[0];
      if (topBucket) items.push(`Most often used ${bucketLabel(topBucket[0])}: ${topBucket[1]} of ${ab.casts} casts.`);
      const topPlayer = Object.entries(ab.players)[0];
      if (topPlayer) items.push(`${topPlayer[0]} accounts for ${topPlayer[1]} of those casts.`);
      if (state.bucket !== "all") items.push(`${shown} casts match the selected round time.`);
      renderBars($("buckets"), ["buy", "0-20", "20-40", "40-60", "60+", "post-plant"].map((b) => [bucketLabel(b), ab.buckets[b] || 0]), ab.casts);
      renderBars($("players"), Object.entries(ab.players).slice(0, 6), ab.casts);
    } else {
      items.push("No casts of this ability on this map and side.");
      $("buckets").innerHTML = ""; $("players").innerHTML = "";
    }
  } else {
    const op = g.weapon_kills.operator;
    const buys = g.operator_buys;
    items.push(`Operator bought in ${buys.rounds} of ${rounds} ${side} rounds (${buys.share_of_rounds == null ? "–" : Math.round(buys.share_of_rounds * 100) + "%"}).`);
    if (op) {
      items.push(`${op.kills} Operator kills, ${op.opening_kills} of them opening kills.`);
      const topBucket = Object.entries(op.buckets).sort((a, b) => b[1] - a[1])[0];
      if (topBucket) items.push(`Most Operator kills came ${bucketLabel(topBucket[0])}: ${topBucket[1]} of ${op.kills}.`);
      renderBars($("buckets"), ["buy", "0-20", "20-40", "40-60", "60+", "post-plant"].map((b) => [bucketLabel(b), op.buckets[b] || 0]), op.kills);
      renderBars($("players"), Object.entries(op.players).slice(0, 6), op.kills);
    } else {
      items.push("No Operator kills recorded for this map and side.");
      $("buckets").innerHTML = "";
      renderBars($("players"), Object.entries(buys.players).slice(0, 6), buys.rounds);
    }
  }
  $("takeaways").innerHTML = items.map((x) => `<li>${x}</li>`).join("");
  $("sample").textContent = `Sample: ${rounds} rounds on this map and side, from ${team.games} maps played by this team in the dataset. Small samples are noisy.`;
}

let teamRequest = 0;
async function onTeamChange() {
  const request = ++teamRequest;
  setCoachingLoading(true);
  try {
    const t = await getTeam(state.team);
    if (request !== teamRequest) return;
    const maps = Object.keys(t.maps).sort();
    if (!maps.includes(state.map)) {
      state.map = maps.slice().sort((x,y) => mapRounds(t,y)-mapRounds(t,x))[0];
    }
    fillSelect($("map"), maps.map((m) => ({ value: m, label: title(m) })), state.map);
    refreshAbilities();
    setCoachingLoading(false);
    syncMap=!(preserveInitial && initialExplicit);
    preserveInitial=false;
    draw();
  } catch (err) {
    if (request !== teamRequest) return;
    $("coachTitle").textContent = "Could not load this team. Choose another team or reload the page.";
    throw err;
  }
}
function mapRounds(t,m){return Object.values(t.maps[m] || {}).reduce((n,g)=>n+(g.rounds_observed||0),0);}
function refreshAbilities() {
  const t = teamCache[state.team];
  const m = t && t.maps[state.map];
  const g = m ? m[state.side] : null;
  const names = g ? Object.keys(g.abilities) : [];
  if (!names.includes(state.ability)) state.ability = names[0] || null;
  fillSelect($("ability"), names.map((n) => ({ value: n, label: abilityLabel(n) })), state.ability);
  $("abilityWrap").style.display = state.layer === "utility" ? "" : "none";
  $("raysWrap").style.display = state.layer === "utility" ? "" : "none";
}

async function init() {
  const [ix, tf] = await Promise.all([fetch(`${DATA}/index.json`).then((r) => r.json()), fetch(TRANSFORMS).then((r) => r.json())]);
  index = ix; transforms = tf;
  try {
    const cr = await fetch("../assets/map_callouts.json");
    if (cr.ok) mapCallouts = await cr.json();
  } catch (err) { console.warn("Map location names unavailable", err); }
  const q = new URLSearchParams(location.search);
  initialExplicit=q.has("layer") || q.has("ability");
  const c9 = index.teams.find((t) => t.name === (q.get("team") || "Cloud9"));
  state.team = (c9 || index.teams[0]).team_id;
  if (q.get("map")) state.map = q.get("map");
  if (q.get("side")) state.side = q.get("side");
  if (q.get("layer")) state.layer = q.get("layer");
  if (q.get("ability")) state.ability = q.get("ability");
  document.querySelectorAll("[data-side]").forEach((x) => x.classList.toggle("on", x.dataset.side === state.side));
  document.querySelectorAll("[data-layer]").forEach((x) => x.classList.toggle("on", x.dataset.layer === state.layer));
  fillSelect($("team"), index.teams.map((t) => ({ value: t.team_id, label: `${t.name} (${t.games} maps)` })), state.team);
  $("team").onchange = (e) => { state.team = e.target.value; setSelfMode(false); onTeamChange(); };
  initCoaching();
  $("map").onchange = (e) => { state.map = e.target.value; syncMap=true; refreshAbilities(); draw(); };
  $("ability").onchange = (e) => { state.ability = e.target.value; draw(); };
  $("bucket").onchange = (e) => { state.bucket = e.target.value; syncMap=true; draw(); };
  $("rays").onchange = (e) => { state.rays = e.target.checked; draw(); };
  document.querySelectorAll("[data-side]").forEach((b) => b.onclick = () => {
    state.side = b.dataset.side;
    document.querySelectorAll("[data-side]").forEach((x) => x.classList.toggle("on", x === b));
    refreshAbilities(); draw();
  });
  document.querySelectorAll("[data-layer]").forEach((b) => b.onclick = () => {
    state.layer = b.dataset.layer;
    document.querySelectorAll("[data-layer]").forEach((x) => x.classList.toggle("on", x === b));
    refreshAbilities(); draw();
  });
  if (!state.map) {
    const initial = await getTeam(state.team);
    state.map = Object.keys(initial.maps).sort((x,y) => mapRounds(initial,y)-mapRounds(initial,x))[0];
  }
  if (q.get("self") === "1" && ["Cloud9","Cloud9 GC"].includes((index.teams.find(t=>t.team_id===state.team)||{}).name)) setSelfMode(true);
  await onTeamChange();
}

init().catch((err) => { $("headline").textContent = "Could not load scouting data."; console.error(err); });
