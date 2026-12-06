/* Search-tree view: one node per expansion, laid out left to right by depth. */
const Tree = (() => {
  let cv, ctx, wrap, W = 0, H = 0, DPR = 1;
  let data = null;   // {nodes:[{id,state,parent,depth,y,x,isCur,onPath}], title}
  const api = {};

  function init(canvas) {
    cv = canvas; ctx = cv.getContext("2d"); wrap = cv.parentElement;
    new ResizeObserver(resize).observe(wrap); resize();
  }
  function resize() {
    const r = wrap.getBoundingClientRect(); DPR = Math.min(window.devicePixelRatio || 1, 2);
    W = Math.max(100, r.width); H = Math.max(80, r.height);
    cv.width = W * DPR; cv.height = H * DPR; cv.style.width = W + "px"; cv.style.height = H + "px"; draw();
  }

  /* events: events[0..idx]. Builds the tree of expansions of the current search (IDS: current iteration). */
  function build(events, idx, pathSet) {
    const nodes = []; const byState = new Map(); const kids = new Map();
    let cur = null;
    for (let i = 0; i <= idx; i++) {
      const e = events[i];
      if (e.kind === "iteration_start") { nodes.length = 0; byState.clear(); kids.clear(); cur = null; continue; }
      if (e.kind !== "expand" && e.kind !== "goal") continue;
      const key = e.state[0] + "|" + e.state[1];
      if (byState.has(key) && e.kind === "goal") { cur = byState.get(key); continue; }
      const pKey = e.parent ? e.parent[0] + "|" + e.parent[1] : null;
      const parent = pKey && byState.has(pKey) ? byState.get(pKey) : null;
      const n = { id: nodes.length, key, state: e.state, parent, depth: parent ? parent.depth + 1 : 0, kids: [], goal: e.kind === "goal", i };
      if (parent) parent.kids.push(n);
      nodes.push(n); byState.set(key, n); cur = n;
    }
    // tidy layout: leaves get consecutive rows, parents sit at the mean of their children
    let row = 0;
    const roots = nodes.filter((n) => !n.parent);
    const place = (n) => { if (!n.kids.length) { n.row = row++; } else { n.kids.forEach(place); n.row = (n.kids[0].row + n.kids[n.kids.length - 1].row) / 2; } };
    roots.forEach(place);
    data = { nodes, rows: Math.max(1, row), maxDepth: nodes.reduce((m, n) => Math.max(m, n.depth), 0), cur, pathSet };
    draw();
  }

  function draw() {
    ctx.setTransform(DPR, 0, 0, DPR, 0, 0);
    ctx.fillStyle = PAL.bg2; ctx.fillRect(0, 0, W, H);
    if (!data || !data.nodes.length) {
      ctx.fillStyle = PAL.faint; ctx.font = "12px Bahnschrift, Segoe UI, system-ui, sans-serif"; ctx.textAlign = "center";
      ctx.fillText("The search tree grows here, one node per expansion.", W / 2, H / 2); return;
    }
    const padL = 34, padR = 22, padT = 20, padB = 16;
    const gx = data.maxDepth ? Math.min(54, (W - padL - padR) / data.maxDepth) : 40;
    const gy = Math.min(22, (H - padT - padB) / Math.max(1, data.rows - 1 || 1));
    const X = (n) => padL + n.depth * gx, Y = (n) => (data.rows === 1 ? H / 2 : padT + n.row * ((H - padT - padB) / Math.max(1, data.rows - 1)));
    const dy = (H - padT - padB) / Math.max(1, data.rows - 1);
    const rad = Math.max(2.6, Math.min(6, dy * 0.38, gx * 0.3));
    // depth ruler
    ctx.strokeStyle = "rgba(130,150,175,0.10)"; ctx.fillStyle = PAL.faint; ctx.font = "9px Cascadia Mono, Consolas, monospace"; ctx.textAlign = "center"; ctx.lineWidth = 1;
    for (let d = 0; d <= data.maxDepth; d++) {
      const x = padL + d * gx; ctx.beginPath(); ctx.moveTo(x, padT - 8); ctx.lineTo(x, H - padB + 6); ctx.stroke();
      if (data.maxDepth < 30 || d % 2 === 0) ctx.fillText(d, x, 9);
    }
    for (const n of data.nodes) {
      if (!n.parent) continue;
      const x0 = X(n.parent), y0 = Y(n.parent), x1 = X(n), y1 = Y(n);
      const hot = data.pathSet && data.pathSet.has(n.key) && data.pathSet.has(n.parent.key);
      ctx.strokeStyle = hot ? PAL.mint : rgba(PAL.steel, 0.6); ctx.lineWidth = hot ? 2.2 : 1.2;
      ctx.beginPath(); ctx.moveTo(x0, y0); ctx.bezierCurveTo(x0 + gx * 0.5, y0, x1 - gx * 0.5, y1, x1, y1); ctx.stroke();
    }
    const label = data.nodes.length <= 34;
    for (const n of data.nodes) {
      const x = X(n), y = Y(n), carrying = n.state[1] === 1;
      const isCur = data.cur === n, onPath = data.pathSet && data.pathSet.has(n.key);
      ctx.beginPath(); ctx.arc(x, y, rad, 0, 7);
      ctx.fillStyle = n.goal ? PAL.red : isCur ? PAL.white : onPath ? PAL.mint : carrying ? "#27340f" : "#1b222b"; ctx.fill();
      ctx.strokeStyle = n.goal ? PAL.red : isCur ? PAL.white : onPath ? PAL.mint : carrying ? PAL.lime : PAL.steel; ctx.lineWidth = isCur ? 2 : 1.3; ctx.stroke();
      if ((label || isCur || onPath || n.goal) && rad > 3.2) { ctx.fillStyle = isCur ? PAL.white : PAL.dim; ctx.font = "9px Cascadia Mono, Consolas, monospace"; ctx.textAlign = "left"; ctx.fillText(n.state[0], x + rad + 3, y + 3); }
    }
  }
  Object.assign(api, { init, build, draw, resize });
  return api;
})();
