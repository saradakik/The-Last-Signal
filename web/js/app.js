/* Mission console: talks to the Python server, plays search events back, drives all panels. */
(() => {
  const $ = (s) => document.querySelector(s);
  const hk = (a, b) => (a < b ? a + "|" + b : b + "|" + a);
  const SPEEDS = [[1500, "Very slow"], [900, "Slow"], [450, "Normal"], [150, "Fast"], [40, "Very fast"]];
  const ALGOS = {
    bfs:   { name: "BFS",  sub: "BREADTH-FIRST", ds: "FIFO QUEUE", front: "FIFO queue · next out is first",
             desc: "Expands the oldest waiting state first, so the search grows in layers of equal move count. The first time it reaches the goal, the route is shortest. It remembers every layer, so memory grows fast." },
    dfs:   { name: "DFS",  sub: "DEPTH-FIRST", ds: "LIFO STACK", front: "Stack · next out is on top",
             desc: "Follows one corridor as deep as it can before backing up, taking the first hatch clockwise from 12 o'clock. Very little memory, but the route it finds can be far longer than necessary." },
    ids:   { name: "IDS",  sub: "ITERATIVE DEEPENING", ds: "DEPTH LIMIT", front: "Recursion path · root to current",
             desc: "Runs depth-limited DFS with limits 0, 1, 2 … and starts fresh each time. Finds the shortest route like BFS with the memory of DFS, at the price of re-expanding shallow states." },
    astar: { name: "A*",   sub: "BEST-FIRST", ds: "PRIORITY QUEUE", front: "OPEN list · lowest f = g + h first",
             desc: "Expands the state with the smallest f = g + h, where g is the moves so far and h is an optimistic estimate of the moves left. With an admissible, consistent h the first goal it pops is optimal." },
  };

  const S = {
    scenarios: [], heuristics: [], sc: null, sealed: new Set(), damage: false,
    algo: "astar", heuristic: "blueprint", run: null, idx: -1, playing: false, timer: null, speed: 2,
    loading: null, view: null, replaying: false, replayMove: 0, lastRendered: -1, uiTick: 0,
  };

  /* ---------- server ---------- */
  async function post(path, body) {
    const r = await fetch(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
    const j = await r.json();
    if (!r.ok) throw new Error(j.error || r.statusText);
    return j;
  }
  const sealedPairs = () => [...S.sealed].map((k) => k.split("|"));
  const payload = () => ({ scenario: S.sc.key, sealed: sealedPairs(), algorithm: S.algo, heuristic: S.heuristic });

  /* ---------- scenario / damage ---------- */
  function routeExists() {
    const adj = {}; S.sc.compartments.forEach((c) => (adj[c.id] = []));
    S.sc.hatches.forEach(([a, b]) => { if (!S.sealed.has(hk(a, b))) { adj[a].push(b); adj[b].push(a); } });
    const reach = (s) => { const seen = new Set([s]), q = [s]; while (q.length) { const n = q.shift(); adj[n].forEach((m) => { if (!seen.has(m)) { seen.add(m); q.push(m); } }); } return seen; };
    return reach(S.sc.start).has(S.sc.core) && reach(S.sc.core).has(S.sc.engine);
  }
  function setScenario(key) {
    S.sc = S.scenarios.find((s) => s.key === key);
    S.sealed = new Set(S.sc.sealed.map(([a, b]) => hk(a, b)));
    Stage.setScenario(S.sc, S.sealed);
    $("#vesselName").textContent = S.sc.title;
    document.querySelectorAll("#scenarioSeg button").forEach((b) => b.classList.toggle("on", b.dataset.key === key));
    resetRun(); damageNotice();
  }
  function damageNotice() {
    if (!routeExists()) notice("No route exists with the current damage. The search will exhaust the state space and report NO SOLUTION.", "");
    else if (S.damage) notice("Damage control: click a hatch to seal or reopen it.", "info", 3500);
    else hideNotice();
  }
  let noticeTimer;
  function notice(msg, cls, ms) {
    const n = $("#notice"); n.textContent = msg; n.className = "notice " + (cls || ""); n.hidden = false;
    clearTimeout(noticeTimer); if (ms) noticeTimer = setTimeout(() => { if (S.damage || !routeExists()) damageNotice(); else hideNotice(); }, ms);
  }
  function hideNotice() { $("#notice").hidden = true; }

  /* ---------- run lifecycle ---------- */
  function resetRun() {
    clearTimeout(S.timer); S.playing = false; S.run = null; S.idx = -1; S.view = null; S.lastRendered = -1;
    Stage.stopReplay(); S.replaying = false; Stage.setView(null); Tree.build([], -1, new Set());
    $("#log").innerHTML = ""; render();
  }
  async function ensureRun() {
    if (S.run) return true;
    if (!S.loading) {
      const key = JSON.stringify(payload());
      S.loading = post("/api/run", payload()).then((r) => { if (JSON.stringify(payload()) === key && !S.run) { S.run = r; S.idx = -1; } return true; })
        .catch((e) => { notice("Server error: " + e.message, ""); return false; }).finally(() => { S.loading = null; });
    }
    await S.loading;
    return !!S.run;
  }
  const last = () => (S.run ? S.run.events.length - 1 : -1);
  const finished = () => !!S.run && S.idx >= 0 && (S.idx >= last() || ["goal", "fail"].includes(S.run.events[S.idx].kind));
  const solved = () => !!(S.run && S.run.result && S.run.result.status === "SOLVED");

  async function step(n = 1) {
    if (!(await ensureRun())) return;
    if (S.replaying) { Stage.stopReplay(); S.replaying = false; }
    seek(Math.max(0, Math.min(last(), S.idx + n)));
  }
  function seek(i) {
    const forward = i === S.idx + 1;
    S.idx = i; S.view = buildView(i);
    Stage.setView(S.view);
    const ev = S.run.events;
    Tree.build(ev, i, S.view.pathKeys);
    if (forward && S.lastRendered === i - 1) appendLog(ev[i]); else rebuildLog(i);
    S.lastRendered = i;
    render();
  }
  async function togglePlay() {
    if (S.playing) { S.playing = false; clearTimeout(S.timer); render(); return; }
    if (!(await ensureRun())) return;
    if (finished()) { seek(0); }
    S.playing = true; render(); tick();
  }
  function tick() {
    if (!S.playing) return;
    if (S.idx >= last() || finished()) { S.playing = false; render(); return; }
    seek(S.idx + 1);
    if (finished()) { S.playing = false; render(); return; }
    S.timer = setTimeout(tick, SPEEDS[S.speed][0]);
  }
  async function finish() {
    if (!(await ensureRun())) return;
    S.playing = false; clearTimeout(S.timer); Stage.stopReplay(); S.replaying = false;
    seek(last());
  }

  /* ---------- view model for a given event index ---------- */
  function buildView(i) {
    const ev = S.run.events, e = ev[i];
    const explored = new Map(), order = new Map(), treeEdges = new Set(), pusher = new Map();
    for (let k = 0; k <= i; k++) {
      const x = ev[k];
      if (x.kind === "iteration_start") { explored.clear(); order.clear(); treeEdges.clear(); pusher.clear(); continue; }
      if (x.kind !== "expand") continue;
      const key = x.state[0] + "|" + x.state[1];
      explored.set(key, x.expanded);
      if (!order.has(x.state[0])) order.set(x.state[0], x.expanded);
      if (x.parent && x.parent[0] !== x.state[0]) treeEdges.add(x.parent[0] + ">" + x.state[0]);
      for (const s of x.succ) if (["new", "updated", "pushed"].includes(s.verdict)) pusher.set(s.to + "|" + s.core, x.state[0]);
    }
    const frontier = new Set(e.frontier.map((s) => s[0] + "|" + s[1]));
    const frontierEdges = new Set();
    if (S.algo === "ids") {
      for (let k = 1; k < e.frontier.length; k++) frontierEdges.add(e.frontier[k - 1][0] + ">" + e.frontier[k][0]);
    } else {
      for (const key of frontier) { if (explored.has(key)) continue; const p = pusher.get(key); const n = key.split("|")[0]; if (p && p !== n) frontierEdges.add(p + ">" + n); }
    }
    const frontierF = new Map();
    if (e.open) for (const [n, c, g, h, f] of e.open) if (!frontierF.has(n) || f < frontierF.get(n)) frontierF.set(n, "f" + f);
    const current = e.state && e.kind !== "iteration_start" && e.kind !== "iteration_end" ? e.state : null;
    const v = { explored, order, treeEdges, frontier, frontierEdges, frontierF, current, path: null, pathNodes: new Set(), pathEdges: new Set(), pathKeys: new Set() };
    if ((e.kind === "goal" || (i >= last() && solved())) && S.run.result && S.run.result.path.length) {
      const p = S.run.result.path; v.path = p.map((s) => s[0]);
      p.forEach((s, k) => { v.pathNodes.add(s[0]); v.pathKeys.add(s[0] + "|" + s[1]); if (k) v.pathEdges.add(p[k - 1][0] + ">" + s[0]); });
    }
    return v;
  }

  /* ---------- log ---------- */
  const LOG_TAG = { init: "INIT", expand: "EXPAND", skip: "SKIP", goal: "GOAL", fail: "FAIL", iteration_start: "ITER ▶", iteration_end: "ITER ■" };
  function logRow(e) {
    const row = document.createElement("div");
    const st = e.state ? `${e.state[0]},${e.state[1] ? "T" : "F"}` : "";
    let msg = e.text;
    if (e.kind === "expand") {
      const meta = e.f !== undefined ? ` g=${e.g} h=${e.h} f=${e.f}` : ` depth ${e.depth}`;
      msg = `(${st})${meta} → ${e.text}`;
    } else if (e.kind === "goal") msg = `(${st}) ${e.text}. ${S.run.result ? "Route cost " + S.run.result.cost + "." : ""}`;
    else if (e.kind === "skip") msg = `(${st}) ${e.text}`;
    row.className = e.kind;
    row.innerHTML = `<span class="n">${String(e.i).padStart(3, "0")}</span><span class="t ${e.kind}">${LOG_TAG[e.kind] || e.kind}</span><span class="m"></span>`;
    row.querySelector(".m").textContent = msg;
    return row;
  }
  function appendLog(e) { const l = $("#log"); l.appendChild(logRow(e)); while (l.children.length > 400) l.firstChild.remove(); l.scrollTop = l.scrollHeight; }
  function rebuildLog(i) {
    const l = $("#log"); l.innerHTML = ""; const from = Math.max(0, i - 160);
    const frag = document.createDocumentFragment(); for (let k = from; k <= i; k++) frag.appendChild(logRow(S.run.events[k]));
    l.appendChild(frag); l.scrollTop = l.scrollHeight;
  }

  /* ---------- rendering of DOM panels ---------- */
  function status() {
    if (S.replaying) return ["RUNNING MISSION", "running"];
    if (S.idx < 0) return ["READY", ""];
    if (finished()) return solved() ? ["COMPLETED", "done"] : [S.run.result && S.run.result.status === "NO SOLUTION" ? "NO ROUTE" : "CUTOFF", "failed"];
    return S.playing ? ["RUNNING", "running"] : ["PAUSED", "paused"];
  }
  function render() {
    const [txt, cls] = status();
    const pill = $("#statusPill"); pill.textContent = txt; pill.className = "pill " + cls;
    const n = S.run ? S.run.events.length : 0;
    $("#eventCounter").textContent = S.run ? `${S.idx < 0 ? "—" : String(S.idx).padStart(3, "0")} / ${String(n - 1).padStart(3, "0")}` : "— / —";
    $("#btnPlay").textContent = S.playing ? "❚❚ Pause" : (finished() ? "↻ Replay search" : "▶ Play");
    $("#btnBack").disabled = !(S.run && S.idx > 0);
    $("#btnStep").disabled = !!(S.run && S.idx >= last());
    $("#btnFinish").disabled = !!(S.run && S.idx >= last());
    const sc = $("#scrub"); sc.disabled = !S.run; sc.max = Math.max(0, n - 1); sc.value = Math.max(0, S.idx);
    renderTiles(); renderFront(); renderPlan(); renderPhase(); renderSpark();
    $("#heurRow").hidden = S.algo !== "astar";
  }
  function tile(k, v, cls = "") { return `<div class="tile ${cls}"><div class="k">${k}</div><div class="v ${String(v).length > 7 ? "sm" : ""}">${v}</div></div>`; }
  function renderTiles() {
    const e = S.idx >= 0 ? S.run.events[S.idx] : null;
    const peak = S.idx >= 0 ? Math.max(...S.run.events.slice(0, S.idx + 1).map((x) => x.frontier.length)) : "—";
    const dash = "—";
    let html = tile("Expanded", e ? e.expanded : 0, "hi") + tile("Generated", e ? e.generated : 0) + tile("Repeated", e ? e.repeated : 0)
      + tile("Frontier", e ? e.frontier.length : 0) + tile("Peak frontier", peak) + tile("Depth", e && e.state ? e.depth : dash);
    if (S.algo === "astar") html += tile("g(n)", e && e.g !== undefined ? e.g : dash) + tile("h(n)", e && e.h !== undefined ? e.h : dash) + tile("f(n)", e && e.f !== undefined ? e.f : dash, "hi");
    if (S.algo === "ids") html += tile("Depth limit", e && e.iteration !== undefined ? e.iteration : dash, "hi") + tile("In iteration", e && e.iterExpanded !== undefined ? e.iterExpanded : dash) + tile("Outcome", e && e.outcome ? e.outcome.split(" ")[0] : dash);
    $("#tiles").innerHTML = html;
  }
  const chip = (s) => `<span class="c ${s[1] ? "t" : ""}">${s[1] ? "T" : "F"}</span>`;
  function renderFront() {
    const info = ALGOS[S.algo]; $("#frontTitle").textContent = info.name === "A*" ? "OPEN LIST" : info.name === "BFS" ? "FIFO QUEUE" : info.name === "DFS" ? "STACK" : "RECURSION PATH";
    $("#frontSub").textContent = S.idx >= 0 ? S.run.events[S.idx].frontier.length + " held" : "";
    const box = $("#front");
    if (S.idx < 0) { box.innerHTML = `<div class="empty">Nothing yet. Press Play or Step.</div>`; return; }
    const e = S.run.events[S.idx];
    let rows = "";
    if (S.algo === "astar") {
      const open = e.open || [];
      rows = open.slice(0, 60).map(([n, c, g, h, f], i) => `<div class="fi ${i === 0 ? "next" : ""}"><span class="ix">${i + 1}</span><span class="st"><b>${n}</b>${chip([n, c])}</span><span class="gh">g${g} h${h} <b>f${f}</b></span></div>`).join("");
      if (open.length > 60) rows += `<div class="empty">+ ${open.length - 60} more</div>`;
    } else {
      let list = e.frontier.slice();
      if (S.algo === "dfs") list.reverse();
      rows = list.slice(0, 60).map((s, i) => `<div class="fi ${i === (S.algo === "ids" ? list.length - 1 : 0) ? "next" : ""}"><span class="ix">${i + 1}</span><span class="st"><b>${s[0]}</b>${chip(s)}</span><span class="gh">${S.algo === "ids" ? "depth " + i : ""}</span></div>`).join("");
      if (list.length > 60) rows += `<div class="empty">+ ${list.length - 60} more</div>`;
    }
    box.innerHTML = `<div class="cap">${info.front}</div>` + (rows || `<div class="empty">Empty.</div>`);
  }
  function renderPlan() {
    const el = $("#plan"), r = S.run && S.run.result;
    if (!(S.idx >= 0 && finished() && r)) { el.innerHTML = `<p class="muted">The plan appears here when the search ends.</p>`; return; }
    if (r.status !== "SOLVED") {
      el.innerHTML = `<div class="bad"><b>${r.status}.</b> The state space was exhausted (${r.expanded} expansions) without reaching the engine control room carrying the core.</div>`; return;
    }
    const core = S.sc.core; let picked = false;
    const hops = r.path.map((s, i) => {
      let cls = s[1] ? "carry" : ""; if (s[0] === core && s[1] && !picked) { cls = "pick"; picked = true; }
      if (S.replaying && i === S.replayMove) cls += " cur";
      return `<span class="hop ${cls}">${s[0]}</span>`;
    }).join('<span class="sep">›</span>');
    const ok = r.verification.length === 0;
    el.innerHTML = `<div class="stats"><div>ROUTE COST<b>${r.cost}</b></div><div>HATCHES<b>${r.actions.length}</b></div><div>EXPANDED<b>${r.expanded}</b></div></div>
      <div class="route">${hops}</div>
      <div class="${ok ? "ok" : "bad"}">${ok ? "✓ Independently verified: legal hatches only, core kept, goal test passed, cost = moves." : "✗ Verification failed: " + r.verification.join("; ")}</div>
      <button class="btn" id="btnExec">${S.replaying ? "■ Stop mission" : "▶ Execute plan with the drone"}</button>`;
    $("#btnExec").onclick = execute;
  }
  function renderPhase() {
    const h = $("#phaseHud");
    if (S.idx < 0) { h.innerHTML = `<div class="phase"><div class="row"><span class="step on">PLANNING</span><span class="iter">${ALGOS[S.algo].name} · awaiting start</span></div></div>`; return; }
    const e = S.run.events[S.idx]; const carry = e.state && e.state[1] === 1;
    const done = finished() && solved();
    let extra = S.algo === "ids" && e.iteration !== undefined ? `depth limit ${e.iteration}` : S.algo === "astar" && e.f !== undefined ? `f = ${e.f}` : `step ${S.idx}`;
    h.innerHTML = `<div class="phase"><div class="row"><span class="step ${done || carry ? "done" : "on"}">1 · FETCH CORE</span><span class="step ${done ? "done" : carry ? "on carry" : ""}">2 · RESTART ENGINE</span></div><div class="row"><span class="iter">${ALGOS[S.algo].name} · ${extra}</span></div></div>`;
  }
  function renderSpark() {
    const c = $("#spark"), dpr = Math.min(devicePixelRatio || 1, 2), w = c.clientWidth, h = c.clientHeight;
    if (!w) return; c.width = w * dpr; c.height = h * dpr; const g = c.getContext("2d"); g.setTransform(dpr, 0, 0, dpr, 0, 0);
    g.clearRect(0, 0, w, h);
    if (!S.run) { $("#sparkNote").textContent = ""; return; }
    const ev = S.run.events, n = ev.length, vals = ev.map((e) => e.frontier.length), mx = Math.max(1, ...vals);
    const X = (i) => 8 + (w - 16) * (n > 1 ? i / (n - 1) : 0), Y = (v) => h - 8 - (h - 22) * (v / mx);
    g.beginPath(); g.moveTo(X(0), h - 8); vals.forEach((v, i) => g.lineTo(X(i), Y(v))); g.lineTo(X(n - 1), h - 8); g.closePath();
    g.fillStyle = "rgba(116,136,160,0.14)"; g.fill();
    g.beginPath(); vals.forEach((v, i) => (i ? g.lineTo(X(i), Y(v)) : g.moveTo(X(i), Y(v)))); g.strokeStyle = "rgba(116,136,160,0.6)"; g.lineWidth = 1.2; g.stroke();
    if (S.idx >= 0) {
      g.beginPath(); vals.slice(0, S.idx + 1).forEach((v, i) => (i ? g.lineTo(X(i), Y(v)) : g.moveTo(X(i), Y(v)))); g.strokeStyle = PAL.amber; g.lineWidth = 1.8; g.stroke();
      g.strokeStyle = "rgba(255,255,255,.35)"; g.lineWidth = 1; g.beginPath(); g.moveTo(X(S.idx), 4); g.lineTo(X(S.idx), h - 4); g.stroke();
      g.fillStyle = "#fff"; g.beginPath(); g.arc(X(S.idx), Y(vals[S.idx]), 3, 0, 7); g.fill();
    }
    $("#sparkNote").textContent = "max " + mx;
  }

  /* ---------- plan execution ---------- */
  function execute() {
    const r = S.run && S.run.result; if (!r || r.status !== "SOLVED") return;
    if (S.replaying) { Stage.stopReplay(); S.replaying = false; S.replayMove = 0; render(); return; }
    S.replaying = true; S.replayMove = 0;
    Stage.startReplay(r.path.map((s) => s[0]), S.sc.core);
    notice("Drone executing the plan…", "info", 2000); render();
  }
  Stage.onReplay = (m) => { S.replayMove = m; renderPlan(); const b = $("#btnExec"); if (b) b.onclick = execute; };
  Stage.onReplayDone = () => { S.replaying = false; notice("Core installed. Main engine restarted — mission complete.", "good", 6000); render(); };

  /* ---------- tooltip ---------- */
  Stage.onHover = (id, x, y) => {
    const tip = $("#tooltip");
    if (!id) { tip.hidden = true; return; }
    const c = S.sc.compartments.find((k) => k.id === id), v = S.view, e = S.idx >= 0 ? S.run.events[S.idx] : null;
    const desc = (core) => {
      const key = id + "|" + core; if (!v) return "—";
      if (v.current && v.current.join("|") === key) return "expanding now";
      if (v.frontier.has(key)) return "in frontier";
      if (v.explored.has(key)) return "expanded #" + v.explored.get(key);
      return "not reached";
    };
    const hops = (a, b) => { const d = bpDist(a, b); return d === null ? "—" : d; };
    let rows = `<tr><td>Hops to core (blueprint)</td><td>${hops(id, S.sc.core)}</td></tr><tr><td>Hops to engine (blueprint)</td><td>${hops(id, S.sc.engine)}</td></tr>
      <tr><td>Empty-handed (F)</td><td>${desc(0)}</td></tr><tr><td>Carrying core (T)</td><td>${desc(1)}</td></tr>`;
    if (e && e.open) { const o = e.open.filter((q) => q[0] === id); o.forEach((q) => (rows += `<tr><td>OPEN ${q[1] ? "T" : "F"}: g / h / f</td><td>${q[2]} / ${q[3]} / ${q[4]}</td></tr>`)); }
    const ports = S.sc.hatches.filter((p) => p.includes(id)).map((p) => { const o = p[0] === id ? p[1] : p[0]; return S.sealed.has(hk(id, o)) ? `<s style="color:var(--red)">${o}</s>` : o; }).join(" · ");
    tip.innerHTML = `<h4>${c.name}</h4><div class="id">${c.id} · ${c.kind}</div><table>${rows}</table><div style="margin-top:6px;font-size:11px;color:var(--faint)">Hatches: ${ports}</div>`;
    tip.hidden = false;
    const wrap = $("#stageWrap").getBoundingClientRect();
    tip.style.left = Math.min(x + 16, wrap.width - tip.offsetWidth - 8) + "px";
    tip.style.top = Math.min(y + 16, wrap.height - tip.offsetHeight - 8) + "px";
  };
  let bpCache = null, bpFor = null;
  function bpDist(a, b) {
    if (bpFor !== S.sc) {
      bpFor = S.sc; bpCache = {}; const adj = {}; S.sc.compartments.forEach((c) => (adj[c.id] = []));
      S.sc.hatches.forEach(([p, q]) => { adj[p].push(q); adj[q].push(p); });
      S.sc.compartments.forEach((c) => { const d = { [c.id]: 0 }, q = [c.id]; while (q.length) { const n = q.shift(); adj[n].forEach((m) => { if (!(m in d)) { d[m] = d[n] + 1; q.push(m); } }); } bpCache[c.id] = d; });
    }
    return bpCache[a][b] ?? null;
  }

  /* ---------- compare ---------- */
  async function openCompare() {
    $("#compare").hidden = false; $("#cmpBody").innerHTML = `<p class="muted">Running all four searches on ${S.sc.title}…</p>`;
    $("#cmpSub").textContent = `${S.sc.title} · ${S.sealed.size} sealed hatch(es) · A* heuristic: ${S.heuristics.find((h) => h.key === S.heuristic).label}`;
    let d; try { d = await post("/api/compare", payload()); } catch (e) { $("#cmpBody").innerHTML = `<p class="muted">Error: ${e.message}</p>`; return; }
    const rows = d.rows, solved = rows.filter((r) => r.status === "SOLVED"), best = solved.length ? Math.min(...solved.map((r) => r.cost)) : null;
    const max = (k) => Math.max(1, ...rows.map((r) => r[k] || 0));
    const mxE = max("expanded"), mxG = max("generated"), mxT = Math.max(0.001, ...rows.map((r) => r.elapsedMs)), mxC = Math.max(1, ...solved.map((r) => r.cost), 1);
    const metric = (label, val, mx, cls, disp) => `<div class="metric"><div class="ml"><span>${label}</span><b>${disp ?? val}</b></div><div class="bar ${cls}"><i style="width:${Math.max(2, 100 * val / mx)}%"></i></div></div>`;
    const cols = rows.map((r) => {
      const tag = r.status !== "SOLVED" ? `<span class="tag none">NO ROUTE</span>` : r.cost === best ? `<span class="tag opt">OPTIMAL</span>` : `<span class="tag sub">+${r.cost - best} OVER</span>`;
      return `<div class="cmp-col ${r.cost === best ? "best" : ""}" data-algo="${r.key}" title="Open this algorithm"><h4>${ALGOS[r.key].name}${tag}</h4>
        <div class="muted" style="font-size:11px;letter-spacing:.06em">${ALGOS[r.key].sub}</div>
        ${metric("Route cost", r.cost ?? 0, mxC, "cost", r.cost ?? "—")}${metric("Expanded", r.expanded, mxE, "exp")}${metric("Generated", r.generated, mxG, "")}${metric("Time (median)", r.elapsedMs, mxT, "", r.elapsedMs.toFixed(3) + " ms")}
        <div class="metric"><div class="ml"><span>Verification</span><b class="${r.verification.length ? "no" : "yes"}" style="font-size:12px">${r.status !== "SOLVED" ? "n/a" : r.verification.length ? "FAILED" : "PASSED"}</b></div></div></div>`;
    }).join("");
    const ss = d.stateSpace;
    const heur = d.heuristics.map((h) => `<div class="kv"><span>${h.label}</span><b class="${h.admissible && h.consistent ? "yes" : "no"}">${h.admissible ? "admissible" : "NOT admissible"} · ${h.consistent ? "consistent" : "NOT consistent"}</b></div>`).join("");
    $("#cmpBody").innerHTML = `<div class="cmp-grid">${cols}</div><div class="cmp-foot">
      <div class="box"><h5>State space</h5><div class="kv"><span>Compartments × core flag</span><b>${ss.compartments} × 2</b></div><div class="kv"><span>Reachable states</span><b>${ss.states}</b></div><div class="kv"><span>Legal transitions</span><b>${ss.edges}</b></div><div class="kv"><span>Hatches (sealed)</span><b>${ss.hatches} (${ss.sealed})</b></div><div class="kv"><span>Goal states reachable</span><b>${ss.goalStates}</b></div></div>
      <div class="box"><h5>Heuristic audit (all reachable states)</h5>${heur}</div></div>`;
    document.querySelectorAll(".cmp-col").forEach((c) => (c.onclick = () => { $("#compare").hidden = true; setAlgo(c.dataset.algo); }));
  }

  /* ---------- wiring ---------- */
  function setAlgo(k) { S.algo = k; document.querySelectorAll("#algoTabs button").forEach((b) => b.classList.toggle("on", b.dataset.k === k)); algoCard(); resetRun(); }
  function algoCard() { const a = ALGOS[S.algo]; $("#algoCard").innerHTML = `<div class="ds"><span>${a.ds}</span><em>${a.sub}</em></div><p>${a.desc}</p>`; }
  function setDamage(on) { S.damage = on; $("#btnDamage").classList.toggle("on", on); Stage.setDamageMode(on); damageNotice(); }
  Stage.onHatchClick = (a, b) => {
    const k = hk(a, b); S.sealed.has(k) ? S.sealed.delete(k) : S.sealed.add(k);
    Stage.setSealed(S.sealed); resetRun(); damageNotice();
  };

  function buildUI() {
    $("#scenarioSeg").innerHTML = S.scenarios.map((s) => `<button data-key="${s.key}">${s.title}</button>`).join("");
    $("#scenarioSeg").onclick = (e) => { const b = e.target.closest("button"); if (b) setScenario(b.dataset.key); };
    $("#algoTabs").innerHTML = Object.entries(ALGOS).map(([k, a], i) => `<button data-k="${k}"><kbd>${i + 1}</kbd><span class="nm">${a.name}</span><span class="sub">${k === "ids" ? "ITERATIVE" : a.sub.split("-")[0]}</span></button>`).join("");
    $("#algoTabs").onclick = (e) => { const b = e.target.closest("button"); if (b) setAlgo(b.dataset.k); };
    $("#heurSel").innerHTML = S.heuristics.map((h) => `<option value="${h.key}">${h.label}</option>`).join("");
    $("#heurSel").onchange = (e) => { S.heuristic = e.target.value; hnote(); resetRun(); };
    const hnote = () => ($("#heurNote").textContent = S.heuristics.find((h) => h.key === S.heuristic).description); hnote();
    $("#btnPlay").onclick = togglePlay; $("#btnStep").onclick = () => { S.playing = false; clearTimeout(S.timer); step(1); };
    $("#btnBack").onclick = () => { S.playing = false; clearTimeout(S.timer); step(-1); };
    $("#btnReset").onclick = resetRun; $("#btnFinish").onclick = finish;
    $("#scrub").oninput = (e) => { S.playing = false; clearTimeout(S.timer); if (S.run) seek(+e.target.value); };
    $("#speed").oninput = (e) => { S.speed = +e.target.value; speedLabel(); };
    const speedLabel = () => ($("#speedLabel").textContent = `${SPEEDS[S.speed][1]} · ${SPEEDS[S.speed][0]} ms`); speedLabel();
    $("#lyOverlay").onchange = (e) => (Stage.layers.overlay = e.target.checked);
    $("#lyLabels").onchange = (e) => (Stage.layers.labels = e.target.checked);
    $("#btnDamage").onclick = () => setDamage(!S.damage);
    $("#btnRestore").onclick = () => { S.sealed = new Set(S.sc.sealed.map(([a, b]) => hk(a, b))); Stage.setSealed(S.sealed); resetRun(); damageNotice(); };
    $("#btnCompare").onclick = openCompare; $("#cmpClose").onclick = () => ($("#compare").hidden = true);
    $("#compare").onclick = (e) => { if (e.target.id === "compare") $("#compare").hidden = true; };
    window.addEventListener("keydown", (e) => {
      if (e.target.tagName === "SELECT" || e.metaKey || e.ctrlKey) return;
      const k = e.key;
      if (k === " ") { e.preventDefault(); togglePlay(); }
      else if (k === "ArrowRight") { S.playing = false; clearTimeout(S.timer); step(1); }
      else if (k === "ArrowLeft") { S.playing = false; clearTimeout(S.timer); step(-1); }
      else if (k === "r" || k === "R") resetRun();
      else if (k === "c" || k === "C") openCompare();
      else if (k === "d" || k === "D") setDamage(!S.damage);
      else if (k === "e" || k === "E") execute();
      else if (k === "Escape") $("#compare").hidden = true;
      else if (["1", "2", "3", "4"].includes(k)) setAlgo(Object.keys(ALGOS)[+k - 1]);
    });
    window.addEventListener("resize", renderSpark);
  }

  async function boot() {
    Stage.init($("#ship"), $("#tooltip")); Tree.init($("#tree"));
    const meta = await (await fetch("/api/scenarios")).json();
    S.scenarios = meta.scenarios; S.heuristics = meta.heuristics;
    buildUI(); setAlgo("astar"); setScenario(S.scenarios[0].key);
    window.LS = S;   // handy for the browser console during the demo
  }
  boot().catch((e) => { document.body.insertAdjacentHTML("beforeend", `<pre style="color:#f66;padding:20px">Could not reach the Python server: ${e.message}</pre>`); });
})();
