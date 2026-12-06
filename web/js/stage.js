/* Vessel schematic renderer: hull, compartments, hatches, search overlay, drone, effects. */
const Stage = (() => {
  let cv, ctx, tip, wrap;
  let W = 0, H = 0, DPR = 1, scale = 1, ox = 0, oy = 0;
  let sc = null, sealed = new Set(), view = null;
  let damageMode = false, hover = null, hoverHatch = null;
  let stars = [];
  let replay = null, ignite = 0;
  const layers = { overlay: true, labels: true };
  const NODE_W = 96, NODE_H = 36;
  const api = { layers, onHover: () => {}, onHatchClick: () => {}, onReplay: () => {}, onReplayDone: () => {} };

  const hk = (a, b) => (a < b ? a + "|" + b : b + "|" + a);
  const px = (n) => n / scale;                      // a length measured in screen pixels
  const P = (id) => sc.byId[id];

  function init(canvas, tooltip) {
    cv = canvas; ctx = cv.getContext("2d"); tip = tooltip; wrap = cv.parentElement;
    let seed = 7;
    const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
    for (let i = 0; i < 170; i++) stars.push({ x: rnd(), y: rnd(), z: 0.2 + rnd() * 0.8, tw: rnd() * 6.28 });
    new ResizeObserver(resize).observe(wrap);
    cv.addEventListener("mousemove", onMove);
    cv.addEventListener("mouseleave", () => { hover = null; hoverHatch = null; api.onHover(null); });
    cv.addEventListener("click", onClick);
    resize();
    requestAnimationFrame(frame);
  }

  function resize() {
    const r = wrap.getBoundingClientRect();
    DPR = Math.min(window.devicePixelRatio || 1, 2);
    W = Math.max(200, r.width); H = Math.max(160, r.height);
    cv.width = Math.round(W * DPR); cv.height = Math.round(H * DPR);
    cv.style.width = W + "px"; cv.style.height = H + "px";
    fit();
  }
  function fit() {
    const [vw, vh] = sc ? sc.view : [1000, 520];
    const pad = 26;
    scale = Math.min((W - pad * 2) / vw, (H - pad * 2) / vh);
    ox = (W - vw * scale) / 2; oy = (H - vh * scale) / 2;
  }

  function setScenario(s, sealedSet) {
    sc = s; sc.byId = {}; s.compartments.forEach((c) => (sc.byId[c.id] = c));
    sealed = sealedSet; fit(); replay = null; ignite = 0;
  }
  function setSealed(set) { sealed = set; }
  function setView(v) { view = v; }
  function setDamageMode(on) { damageMode = on; cv.style.cursor = on ? "crosshair" : "default"; }

  /* ---------- hit testing ---------- */
  const toWorld = (mx, my) => [(mx - ox) / scale, (my - oy) / scale];
  function nodeAt(wx, wy) {
    if (!sc) return null;
    for (const c of sc.compartments)
      if (Math.abs(wx - c.x) <= NODE_W / 2 + 2 && Math.abs(wy - c.y) <= NODE_H / 2 + 2) return c.id;
    return null;
  }
  function hatchAt(wx, wy) {
    if (!sc) return null;
    let best = null, bd = px(14);
    for (const [a, b] of sc.hatches) {
      const A = P(a), B = P(b), mx = (A.x + B.x) / 2, my = (A.y + B.y) / 2;
      const d = Math.hypot(wx - mx, wy - my);
      if (d < bd) { bd = d; best = [a, b]; }
    }
    return best;
  }
  function onMove(e) {
    const r = cv.getBoundingClientRect();
    const [wx, wy] = toWorld(e.clientX - r.left, e.clientY - r.top);
    hover = damageMode ? null : nodeAt(wx, wy);
    hoverHatch = damageMode ? hatchAt(wx, wy) : null;
    if (damageMode) cv.style.cursor = hoverHatch ? "pointer" : "crosshair";
    else cv.style.cursor = hover ? "help" : "default";
    api.onHover(hover, e.clientX - r.left, e.clientY - r.top);
  }
  function onClick(e) {
    if (!damageMode) return;
    const r = cv.getBoundingClientRect();
    const [wx, wy] = toWorld(e.clientX - r.left, e.clientY - r.top);
    const h = hatchAt(wx, wy);
    if (h) api.onHatchClick(h[0], h[1]);
  }

  /* ---------- replay ---------- */
  function startReplay(pathNodes, coreNode) {
    if (!pathNodes || pathNodes.length < 2) return;
    ignite = 0;
    replay = { path: pathNodes, core: coreNode, t0: performance.now(), seg: 650, done: false, lastMove: -1 };
  }
  function stopReplay() { replay = null; ignite = 0; }
  function replayPose(now) {
    const r = replay, n = r.path.length - 1;
    const t = Math.max(0, Math.min((now - r.t0) / r.seg, n));
    const i = Math.min(Math.floor(t), n - 1), f = t - i;
    const e = f < 0.5 ? 2 * f * f : 1 - Math.pow(-2 * f + 2, 2) / 2;
    const A = P(r.path[i]), B = P(r.path[i + 1]);
    const carrying = r.path.slice(0, Math.round(t) + 1).includes(r.core) && (t >= r.path.indexOf(r.core) - 0.0001);
    return { x: A.x + (B.x - A.x) * e, y: A.y + (B.y - A.y) * e, ang: Math.atan2(B.y - A.y, B.x - A.x),
             t, move: Math.min(Math.round(t), n), carrying, finished: t >= n };
  }

  /* ---------- drawing helpers ---------- */
  function smooth(points) {
    ctx.moveTo(points[0][0], points[0][1]);
    for (let i = 0; i < points.length - 1; i++) {
      const p0 = points[i - 1] || points[i], p1 = points[i], p2 = points[i + 1], p3 = points[i + 2] || p2;
      ctx.bezierCurveTo(p1[0] + (p2[0] - p0[0]) / 6, p1[1] + (p2[1] - p0[1]) / 6,
                        p2[0] - (p3[0] - p1[0]) / 6, p2[1] - (p3[1] - p1[1]) / 6, p2[0], p2[1]);
    }
  }
  function rrect(x, y, w, h, r) {
    ctx.beginPath(); ctx.moveTo(x + r, y);
    ctx.arcTo(x + w, y, x + w, y + h, r); ctx.arcTo(x + w, y + h, x, y + h, r);
    ctx.arcTo(x, y + h, x, y, r); ctx.arcTo(x, y, x + w, y, r); ctx.closePath();
  }
  function text(str, x, y, size, color, opts = {}) {
    ctx.font = `${opts.weight || 500} ${px(size)}px ${opts.mono ? "Cascadia Mono, Consolas, ui-monospace, monospace" : "Bahnschrift, Segoe UI Variable, Segoe UI, system-ui, sans-serif"}`;
    ctx.textAlign = opts.align || "center"; ctx.textBaseline = opts.base || "middle";
    if (opts.halo) { ctx.lineWidth = px(3.5); ctx.strokeStyle = PAL.bg; ctx.lineJoin = "round"; ctx.strokeText(str, x, y); }
    ctx.fillStyle = color; ctx.fillText(str, x, y);
  }

  /* ---------- background & hull ---------- */
  function drawBackground(t) {
    ctx.fillStyle = PAL.bg; ctx.fillRect(0, 0, W, H);
    const g = ctx.createRadialGradient(W * 0.5, H * 0.45, 20, W * 0.5, H * 0.5, Math.max(W, H) * 0.75);
    g.addColorStop(0, "#10151b"); g.addColorStop(1, "#06080a");
    ctx.fillStyle = g; ctx.fillRect(0, 0, W, H);
    for (const s of stars) {
      const x = ((s.x * W - t * 3 * s.z) % W + W) % W, y = s.y * H;
      const a = 0.25 + 0.5 * s.z * (0.6 + 0.4 * Math.sin(t * 0.8 + s.tw));
      ctx.fillStyle = `rgba(200,215,235,${a})`;
      ctx.fillRect(x, y, s.z > 0.8 ? 1.6 : 1, s.z > 0.8 ? 1.6 : 1);
    }
    // faint survey grid
    ctx.strokeStyle = "rgba(120,140,165,0.05)"; ctx.lineWidth = 1; ctx.beginPath();
    for (let x = ox % 40; x < W; x += 40) { ctx.moveTo(x, 0); ctx.lineTo(x, H); }
    for (let y = oy % 40; y < H; y += 40) { ctx.moveTo(0, y); ctx.lineTo(W, y); }
    ctx.stroke();
  }

  const FRIGATE = [[18, 0], [34, 55], [70, 120], [130, 165], [210, 196], [330, 208], [700, 214], [820, 208], [878, 188], [905, 160]];
  function frigatePath(s) {
    const top = FRIGATE.map(([x, h]) => [x, 262 - h * s]), bot = FRIGATE.map(([x, h]) => [x, 262 + h * s]).reverse();
    ctx.beginPath(); smooth(top); ctx.lineTo(bot[0][0], bot[0][1]); smooth(bot); ctx.closePath();
  }
  function drawFrigate(t) {
    // radiators and mast
    ctx.strokeStyle = rgba(PAL.steel, 0.35); ctx.lineWidth = px(1);
    for (const y of [30, 494]) { ctx.strokeRect(250, y - 7, 400, 14); for (let x = 270; x < 650; x += 40) { ctx.beginPath(); ctx.moveTo(x, y - 7); ctx.lineTo(x, y + 7); ctx.stroke(); } }
    ctx.beginPath(); ctx.moveTo(450, 37); ctx.lineTo(450, 64); ctx.moveTo(450, 487); ctx.lineTo(450, 460); ctx.stroke();
    // hull body
    const g = ctx.createLinearGradient(0, 48, 0, 476); g.addColorStop(0, "#151b22"); g.addColorStop(0.5, "#0e1217"); g.addColorStop(1, "#151b22");
    frigatePath(1); ctx.fillStyle = g; ctx.fill();
    ctx.save(); frigatePath(1); ctx.clip();
    ctx.strokeStyle = "rgba(130,150,175,0.07)"; ctx.lineWidth = px(1); ctx.beginPath();
    for (let x = 40; x < 900; x += 44) { ctx.moveTo(x, 40); ctx.lineTo(x, 490); }
    ctx.stroke();
    ctx.strokeStyle = "rgba(130,150,175,0.14)"; ctx.setLineDash([px(8), px(6)]); ctx.beginPath();
    for (const d of [-150, -75, 0, 75, 150]) { ctx.moveTo(10, 262 + d); ctx.lineTo(910, 262 + d); }
    ctx.stroke(); ctx.setLineDash([]); ctx.restore();
    frigatePath(1); ctx.strokeStyle = "#46515f"; ctx.lineWidth = px(2); ctx.stroke();
    frigatePath(0.935); ctx.strokeStyle = "rgba(120,140,165,0.25)"; ctx.lineWidth = px(1); ctx.setLineDash([px(3), px(4)]); ctx.stroke(); ctx.setLineDash([]);
    // engine section
    const eg = ctx.createLinearGradient(880, 0, 990, 0); eg.addColorStop(0, "#1a1f26"); eg.addColorStop(1, "#0d1115");
    ctx.fillStyle = eg; rrect(878, 168, 100, 188, 10); ctx.fill();
    ctx.strokeStyle = "#46515f"; ctx.lineWidth = px(2); ctx.stroke();
    const glow = ignite ? 0.55 + 0.45 * Math.sin(t * 22) * 0.5 + 0.2 : 0.05;
    for (const cy of [212, 262, 312]) {
      ctx.beginPath(); ctx.moveTo(978, cy - 14); ctx.lineTo(998, cy - 24); ctx.lineTo(998, cy + 24); ctx.lineTo(978, cy + 14); ctx.closePath();
      ctx.fillStyle = "#12171d"; ctx.fill(); ctx.strokeStyle = "#46515f"; ctx.lineWidth = px(1.4); ctx.stroke();
      if (ignite) {
        const gr = ctx.createLinearGradient(998, 0, 1000 + 70, 0);
        gr.addColorStop(0, `rgba(255,200,120,${glow})`); gr.addColorStop(1, "rgba(255,77,61,0)");
        ctx.fillStyle = gr; ctx.beginPath(); ctx.moveTo(998, cy - 20); ctx.lineTo(1000 + 70 + Math.sin(t * 30 + cy) * 8, cy); ctx.lineTo(998, cy + 20); ctx.closePath(); ctx.fill();
      } else { ctx.fillStyle = `rgba(255,77,61,${glow})`; ctx.fillRect(990, cy - 20, 8, 40); }
    }
    text("ISV KESTREL · STARBOARD ELEVATION", 24, 506, 9.5, PAL.faint, { align: "left", mono: true });
    text("DRAWING LS-" + (sc.key || "x").toUpperCase().slice(0, 8), 976, 506, 9.5, PAL.faint, { align: "right", mono: true });
  }
  function drawRing(t) {
    const cx = 470, cy = 262;
    // solar wings
    ctx.strokeStyle = rgba(PAL.steel, 0.3); ctx.lineWidth = px(1);
    for (const [a, flip] of [[-0.62, 1], [0.62, -1], [Math.PI - 0.62, -1], [Math.PI + 0.62, 1]]) {
      const x = cx + 330 * Math.cos(a), y = cy + 240 * Math.sin(a);
      ctx.save(); ctx.translate(x, y); ctx.rotate(a + Math.PI / 2);
      ctx.strokeRect(-9, -26, 18, 52); for (let k = -20; k <= 20; k += 10) { ctx.beginPath(); ctx.moveTo(-9, k); ctx.lineTo(9, k); ctx.stroke(); }
      ctx.restore();
    }
    const band = (grow) => { ctx.beginPath(); ctx.ellipse(cx, cy, 311 + grow, 226 + grow, 0, 0, 7); ctx.ellipse(cx, cy, 259 - grow, 174 - grow, 0, 0, 7); };
    band(0); ctx.fillStyle = "#10151b"; ctx.fill("evenodd");
    ctx.save(); band(0); ctx.clip("evenodd");
    ctx.strokeStyle = "rgba(130,150,175,0.08)"; ctx.lineWidth = px(1); ctx.beginPath();
    for (let a = 0; a < 6.283; a += 6.283 / 64) { ctx.moveTo(cx + 255 * Math.cos(a), cy + 170 * Math.sin(a)); ctx.lineTo(cx + 315 * Math.cos(a), cy + 230 * Math.sin(a)); }
    ctx.stroke(); ctx.restore();
    ctx.strokeStyle = "#46515f"; ctx.lineWidth = px(2);
    ctx.beginPath(); ctx.ellipse(cx, cy, 311, 226, 0, 0, 7); ctx.stroke();
    ctx.beginPath(); ctx.ellipse(cx, cy, 259, 174, 0, 0, 7); ctx.stroke();
    ctx.strokeStyle = "rgba(120,140,165,0.25)"; ctx.lineWidth = px(1); ctx.setLineDash([px(3), px(4)]);
    ctx.beginPath(); ctx.ellipse(cx, cy, 285, 200, 0, 0, 7); ctx.stroke(); ctx.setLineDash([]);
    ctx.fillStyle = "#12171d"; ctx.beginPath(); ctx.ellipse(cx, cy, 52, 40, 0, 0, 7); ctx.fill();
    ctx.strokeStyle = "#46515f"; ctx.lineWidth = px(1.6); ctx.stroke();
    // propulsion pod
    ctx.fillStyle = "#12171d"; rrect(850, 150, 128, 222, 14); ctx.fill(); ctx.strokeStyle = "#46515f"; ctx.lineWidth = px(2); ctx.stroke();
    const glow = ignite ? 0.6 + 0.3 * Math.sin(t * 22) : 0.05;
    for (const cy2 of [215, 300]) {
      ctx.beginPath(); ctx.moveTo(978, cy2 - 14); ctx.lineTo(998, cy2 - 24); ctx.lineTo(998, cy2 + 24); ctx.lineTo(978, cy2 + 14); ctx.closePath();
      ctx.fillStyle = "#12171d"; ctx.fill(); ctx.strokeStyle = "#46515f"; ctx.lineWidth = px(1.4); ctx.stroke();
      if (ignite) { const gr = ctx.createLinearGradient(998, 0, 1068, 0); gr.addColorStop(0, `rgba(255,200,120,${glow})`); gr.addColorStop(1, "rgba(255,77,61,0)");
        ctx.fillStyle = gr; ctx.beginPath(); ctx.moveTo(998, cy2 - 20); ctx.lineTo(1068 + Math.sin(t * 30 + cy2) * 8, cy2); ctx.lineTo(998, cy2 + 20); ctx.closePath(); ctx.fill(); }
      else { ctx.fillStyle = `rgba(255,77,61,${glow})`; ctx.fillRect(990, cy2 - 20, 8, 40); }
    }
    text("MERIDIAN STATION · RING PLAN", 24, 506, 9.5, PAL.faint, { align: "left", mono: true });
    text("DRAWING LS-RING", 976, 506, 9.5, PAL.faint, { align: "right", mono: true });
  }

  /* ---------- hatches ---------- */
  function drawHatches(t) {
    const treeE = view ? view.treeEdges : new Set(), frontE = view ? view.frontierEdges : new Set();
    const pathE = view ? view.pathEdges : new Set();
    for (const [a, b] of sc.hatches) {
      const A = P(a), B = P(b), isSealed = sealed.has(hk(a, b));
      ctx.lineCap = "round";
      ctx.beginPath(); ctx.moveTo(A.x, A.y); ctx.lineTo(B.x, B.y);
      ctx.strokeStyle = isSealed ? "#4d2420" : "#2e3641"; ctx.lineWidth = px(9); ctx.stroke();
      ctx.strokeStyle = "#090c0f"; ctx.lineWidth = px(5.5); ctx.stroke();
      if (isSealed) {
        ctx.strokeStyle = rgba(PAL.red, 0.8); ctx.lineWidth = px(1.8); ctx.setLineDash([px(5), px(6)]); ctx.stroke(); ctx.setLineDash([]);
      }
    }
    if (api.layers.overlay) {
      const seg = (a, b, style, w, dash, speed) => {
        const A = P(a), B = P(b);
        ctx.beginPath(); ctx.moveTo(A.x, A.y); ctx.lineTo(B.x, B.y);
        ctx.strokeStyle = style; ctx.lineWidth = px(w);
        if (dash) { ctx.setLineDash([px(dash), px(dash)]); ctx.lineDashOffset = -t * px(speed); } else ctx.setLineDash([]);
        ctx.stroke(); ctx.setLineDash([]);
      };
      for (const e of treeE) { const [a, b] = e.split(">"); seg(a, b, rgba(PAL.steel, 0.55), 3.2); }
      for (const e of frontE) { const [a, b] = e.split(">"); seg(a, b, rgba(PAL.amber, 0.9), 2.6, 5, 26); }
      for (const e of pathE) { const [a, b] = e.split(">"); ctx.shadowColor = PAL.mint; ctx.shadowBlur = 12; seg(a, b, PAL.mint, 3.6); ctx.shadowBlur = 0; }
      if (view && view.path && view.path.length > 1) {                    // particles flowing along the route
        const n = view.path.length - 1;
        for (let k = 0; k < 3 * n; k++) {
          const u = ((t * 0.55 + k / 3) % n + n) % n, i = Math.floor(u), f = u - i;
          const A = P(view.path[i]), B = P(view.path[i + 1]);
          ctx.fillStyle = "#eafff8"; ctx.beginPath(); ctx.arc(A.x + (B.x - A.x) * f, A.y + (B.y - A.y) * f, px(2.1), 0, 7); ctx.fill();
        }
      }
    }
    // hatch doors at mid-points
    for (const [a, b] of sc.hatches) {
      const A = P(a), B = P(b), mx = (A.x + B.x) / 2, my = (A.y + B.y) / 2, isSealed = sealed.has(hk(a, b));
      const hot = hoverHatch && hoverHatch[0] === a && hoverHatch[1] === b;
      if (isSealed) {
        const r = px(damageMode ? 8.5 : 7);
        ctx.fillStyle = "#1a0b0a"; ctx.strokeStyle = PAL.red; ctx.lineWidth = px(1.6);
        ctx.beginPath(); ctx.arc(mx, my, r, 0, 7); ctx.fill(); ctx.stroke();
        ctx.beginPath(); const d = r * 0.45; ctx.moveTo(mx - d, my - d); ctx.lineTo(mx + d, my + d); ctx.moveTo(mx + d, my - d); ctx.lineTo(mx - d, my + d); ctx.stroke();
        if (hot) { ctx.strokeStyle = PAL.white; ctx.beginPath(); ctx.arc(mx, my, r + px(4), 0, 7); ctx.stroke(); }
      } else {
        ctx.fillStyle = "#4b5766"; ctx.beginPath(); ctx.arc(mx, my, px(damageMode ? 5.5 : 3), 0, 7); ctx.fill();
        if (damageMode) {
          ctx.strokeStyle = rgba(PAL.amber, hot ? 1 : 0.45 + 0.25 * Math.sin(t * 3)); ctx.lineWidth = px(1.3);
          ctx.beginPath(); ctx.arc(mx, my, px(damageMode ? 9 : 6), 0, 7); ctx.stroke();
        }
      }
    }
  }

  /* ---------- compartment icons ---------- */
  function icon(kind, x, y, color) {
    ctx.save(); ctx.translate(x, y); ctx.strokeStyle = color; ctx.fillStyle = color; ctx.lineWidth = px(1.5); ctx.lineJoin = "round"; ctx.lineCap = "round";
    const s = px(1); ctx.scale(s, s);
    ctx.lineWidth = 1.5;
    ctx.beginPath();
    switch (kind) {
      case "vault": { for (let i = 0; i < 6; i++) { const a = Math.PI / 3 * i + Math.PI / 6; ctx.lineTo(9 * Math.cos(a), 9 * Math.sin(a)); } ctx.closePath(); ctx.stroke(); ctx.beginPath(); ctx.arc(0, 0, 3, 0, 7); ctx.fill(); break; }
      case "engine": { ctx.moveTo(-8, -5); ctx.lineTo(0, -5); ctx.lineTo(8, -9); ctx.lineTo(8, 9); ctx.lineTo(0, 5); ctx.lineTo(-8, 5); ctx.closePath(); ctx.stroke(); break; }
      case "bridge": { ctx.moveTo(-9, 5); ctx.lineTo(-6, -6); ctx.lineTo(6, -6); ctx.lineTo(9, 5); ctx.closePath(); ctx.stroke(); ctx.moveTo(-3, -6); ctx.lineTo(-3, 5); ctx.moveTo(3, -6); ctx.lineTo(3, 5); ctx.stroke(); break; }
      case "hub": { ctx.arc(0, 0, 4, 0, 7); ctx.moveTo(0, -4); ctx.lineTo(0, -9); ctx.moveTo(0, 4); ctx.lineTo(0, 9); ctx.moveTo(-4, 0); ctx.lineTo(-9, 0); ctx.moveTo(4, 0); ctx.lineTo(9, 0); ctx.stroke(); break; }
      case "airlock": { ctx.arc(0, 0, 8, 0, 7); ctx.stroke(); ctx.beginPath(); ctx.arc(0, 0, 3.5, 0.6, 5.7); ctx.stroke(); break; }
      case "lab": { ctx.moveTo(-3, -9); ctx.lineTo(-3, -2); ctx.lineTo(-8, 8); ctx.lineTo(8, 8); ctx.lineTo(3, -2); ctx.lineTo(3, -9); ctx.stroke(); break; }
      case "cargo": { ctx.rect(-8, -7, 16, 14); ctx.moveTo(-8, -1); ctx.lineTo(8, -1); ctx.moveTo(0, -7); ctx.lineTo(0, -1); ctx.stroke(); break; }
      case "dock": { ctx.moveTo(-8, -2); ctx.lineTo(-8, 8); ctx.lineTo(8, 8); ctx.lineTo(8, -2); ctx.stroke(); ctx.beginPath(); ctx.moveTo(0, -9); ctx.lineTo(0, 3); ctx.moveTo(-4, -1); ctx.lineTo(0, 3); ctx.lineTo(4, -1); ctx.stroke(); break; }
      default: { ctx.rect(-8, -7, 16, 14); ctx.moveTo(-8, -2); ctx.lineTo(8, -2); ctx.stroke(); ctx.beginPath(); ctx.arc(-4, 3, 1.2, 0, 7); ctx.arc(0, 3, 1.2, 0, 7); ctx.arc(4, 3, 1.2, 0, 7); ctx.fill(); }
    }
    ctx.restore();
  }

  /* ---------- compartments ---------- */
  function drawNodes(t) {
    const v = view;
    for (const c of sc.compartments) {
      const x = c.x - NODE_W / 2, y = c.y - NODE_H / 2;
      const k0 = c.id + "|0", k1 = c.id + "|1";
      const ex0 = v && v.explored.has(k0), ex1 = v && v.explored.has(k1);
      const fr0 = v && v.frontier.has(k0), fr1 = v && v.frontier.has(k1);
      const isCur = v && v.current && v.current[0] === c.id;
      const onPath = v && v.pathNodes.has(c.id);
      const isHover = hover === c.id;
      const role = c.id === sc.start ? "start" : c.id === sc.core ? "core" : c.id === sc.engine ? "engine" : "";

      let stroke = "#3b4551", fill = "#12161c", glow = null, lw = 1.4;
      if (ex0 || ex1) { stroke = rgba(PAL.steel, 0.95); fill = "#19212b"; }
      if (fr0 || fr1) { stroke = PAL.amber; fill = "#241c10"; glow = rgba(PAL.amber, 0.35 + 0.25 * Math.sin(t * 4)); lw = 1.8; }
      if (onPath) { stroke = PAL.mint; fill = "#0f2420"; glow = rgba(PAL.mint, 0.5); lw = 2; }
      if (isCur) { stroke = PAL.white; fill = "#2a323d"; glow = "rgba(255,255,255,0.55)"; lw = 2.2; }
      if (role === "engine" && !(ex0 || ex1 || fr0 || fr1 || isCur || onPath)) stroke = rgba(PAL.red, 0.8);
      if (role === "core" && !(ex0 || ex1 || fr0 || fr1 || isCur || onPath)) stroke = rgba(PAL.lime, 0.8);
      if (isHover) { stroke = PAL.white; }

      if (glow) { ctx.shadowColor = glow; ctx.shadowBlur = 16; }
      rrect(x, y, NODE_W, NODE_H, 6); ctx.fillStyle = fill; ctx.fill();
      ctx.shadowBlur = 0;
      rrect(x, y, NODE_W, NODE_H, 6); ctx.strokeStyle = stroke; ctx.lineWidth = px(lw); ctx.stroke();

      // role colour bar on the left edge
      if (role) {
        const col = role === "engine" ? PAL.red : role === "core" ? PAL.lime : PAL.white;
        ctx.fillStyle = col; rrect(x, y + 5, px(3), NODE_H - 10, 1.5); ctx.fill();
      }
      icon(c.kind, c.x - NODE_W / 2 + 21, c.y, role === "core" ? PAL.lime : role === "engine" ? PAL.red : PAL.dim);
      text(c.id, c.x - NODE_W / 2 + 37, c.y - 0.5, 11.5, PAL.text, { weight: 700, mono: true, align: "left" });
      // state pips: top = visited empty-handed (F), bottom = carrying the core (T)
      const pip = (cy, ex, fr, cur) => {
        ctx.beginPath(); ctx.arc(c.x + NODE_W / 2 - 10, cy, px(3.2), 0, 7);
        if (cur) { ctx.fillStyle = PAL.white; ctx.fill(); }
        else if (fr) { ctx.fillStyle = PAL.amber; ctx.fill(); }
        else if (ex) { ctx.fillStyle = PAL.steel; ctx.fill(); }
        else { ctx.strokeStyle = "#3b4551"; ctx.lineWidth = px(1); ctx.stroke(); }
      };
      pip(c.y - 7, ex0, fr0, isCur && v.current[1] === 0);
      pip(c.y + 7, ex1, fr1, isCur && v.current[1] === 1);

      if (api.layers.labels) text(c.name, c.x, c.y + NODE_H / 2 + px(11) , 10, isHover || isCur ? PAL.text : PAL.dim, { halo: true });

      // badges
      if (api.layers.overlay && v) {
        const info = v.order.get(c.id);
        if (info !== undefined) {
          const bx = c.x - NODE_W / 2 + 2, by = c.y - NODE_H / 2 - px(8);
          text("#" + info, bx, by, 9.5, PAL.steel, { align: "left", mono: true, halo: true });
        }
        const fv = v.frontierF.get(c.id);
        if (fv !== undefined) text(fv, c.x + NODE_W / 2 - 2, c.y - NODE_H / 2 - px(8), 10, PAL.amber, { align: "right", mono: true, halo: true, weight: 700 });
      }
    }
    // role captions (drawn after so they sit on top)
    for (const c of sc.compartments) {
      const tag = c.id === sc.start ? ["START", PAL.white] : c.id === sc.core ? ["CORE", PAL.lime] : c.id === sc.engine ? ["ENGINE", PAL.red] : null;
      if (tag) text(tag[0], c.x + NODE_W / 2 - 2, c.y - NODE_H / 2 - px(8) + (view && view.frontierF.get(c.id) !== undefined ? -px(11) : 0), 9, tag[1], { align: "right", mono: true, halo: true, weight: 700 });
    }
  }

  /* ---------- core item, scan ring, drone ---------- */
  function hexPath(x, y, r) { ctx.beginPath(); for (let i = 0; i < 6; i++) { const a = Math.PI / 3 * i; ctx.lineTo(x + r * Math.cos(a), y + r * Math.sin(a)); } ctx.closePath(); }
  function drawCoreItem(t, carriedPose) {
    if (carriedPose) return;
    const c = P(sc.core); if (replay && replay.pickedUp) return;
    const x = c.x, y = c.y - NODE_H / 2 - px(22), r = px(8) + Math.sin(t * 3) * px(0.8);
    ctx.shadowColor = PAL.lime; ctx.shadowBlur = 18; hexPath(x, y, r); ctx.fillStyle = rgba(PAL.lime, 0.9); ctx.fill(); ctx.shadowBlur = 0;
    hexPath(x, y, r * 0.5); ctx.fillStyle = "#0b1304"; ctx.fill();
  }
  function drawScan(t) {
    if (!view || !view.current || replay) return;
    const c = P(view.current[0]);
    for (let k = 0; k < 2; k++) {
      const u = ((t * 0.9 + k * 0.5) % 1), r = px(26) + u * px(46);
      ctx.strokeStyle = `rgba(255,255,255,${0.5 * (1 - u)})`; ctx.lineWidth = px(1.4);
      ctx.beginPath(); ctx.arc(c.x, c.y, r, 0, 7); ctx.stroke();
    }
    ctx.strokeStyle = "rgba(255,255,255,0.7)"; ctx.lineWidth = px(1);
    const L = px(7), hw = NODE_W / 2 + px(8), hh = NODE_H / 2 + px(8);
    for (const [sx, sy] of [[-1, -1], [1, -1], [1, 1], [-1, 1]]) {
      ctx.beginPath(); ctx.moveTo(c.x + sx * hw, c.y + sy * (hh - L)); ctx.lineTo(c.x + sx * hw, c.y + sy * hh); ctx.lineTo(c.x + sx * (hw - L), c.y + sy * hh); ctx.stroke();
    }
  }
  function drawDrone(x, y, ang, t, carrying) {
    ctx.save(); ctx.translate(x, y);
    ctx.shadowColor = "rgba(255,255,255,0.5)"; ctx.shadowBlur = 14;
    ctx.rotate(ang);
    const r = px(5.2);
    ctx.strokeStyle = PAL.white; ctx.lineWidth = px(1.5);
    for (const [dx, dy] of [[-1, -1], [1, -1], [1, 1], [-1, 1]]) {
      ctx.beginPath(); ctx.moveTo(0, 0); ctx.lineTo(dx * r * 1.7, dy * r * 1.7); ctx.stroke();
      ctx.save(); ctx.translate(dx * r * 1.7, dy * r * 1.7); ctx.rotate(t * 30 * (dx * dy));
      ctx.beginPath(); ctx.moveTo(-r * 0.9, 0); ctx.lineTo(r * 0.9, 0); ctx.stroke(); ctx.restore();
    }
    ctx.shadowBlur = 0;
    ctx.fillStyle = "#e9eef5"; ctx.beginPath(); ctx.arc(0, 0, r, 0, 7); ctx.fill();
    ctx.fillStyle = "#0b0e12"; ctx.beginPath(); ctx.arc(r * 0.35, 0, r * 0.38, 0, 7); ctx.fill();
    ctx.restore();
    if (carrying) { ctx.shadowColor = PAL.lime; ctx.shadowBlur = 12; hexPath(x, y + px(11), px(4.5)); ctx.fillStyle = PAL.lime; ctx.fill(); ctx.shadowBlur = 0; }
  }
  const trail = [];
  function drawDroneLayer(t, now) {
    let pose;
    if (replay) {
      pose = replayPose(now);
      if (pose.carrying) replay.pickedUp = true;
      trail.push([pose.x, pose.y]); if (trail.length > 36) trail.shift();
      ctx.lineCap = "round";
      for (let i = 1; i < trail.length; i++) { ctx.strokeStyle = rgba(PAL.mint, i / trail.length * 0.6); ctx.lineWidth = px(3 * i / trail.length + 0.5); ctx.beginPath(); ctx.moveTo(...trail[i - 1]); ctx.lineTo(...trail[i]); ctx.stroke(); }
      if (pose.move !== replay.lastMove) { replay.lastMove = pose.move; api.onReplay(pose.move, replay.path.length - 1); }
      if (pose.finished && !replay.done) { replay.done = true; ignite = now; api.onReplayDone(); }
      if (replay.done) pose.carrying = false;
      drawDrone(pose.x, pose.y, 0, t, pose.carrying);
    } else {
      trail.length = 0;
      const s = P(sc.start); const bob = Math.sin(t * 2.4) * px(1.5);
      drawDrone(s.x, s.y - NODE_H / 2 - px(15) + bob, 0, t, false);
    }
  }

  /* ---------- overlays ---------- */
  function drawHud() {
    if (!view) return;
    ctx.save(); ctx.setTransform(DPR, 0, 0, DPR, 0, 0);
    ctx.restore();
  }

  function frame(now) {
    requestAnimationFrame(frame);
    if (!sc) return;
    const t = now / 1000;
    ctx.setTransform(DPR, 0, 0, DPR, 0, 0);
    drawBackground(t);
    ctx.save(); ctx.translate(ox, oy); ctx.scale(scale, scale);
    if (sc.hull === "ring") drawRing(t); else drawFrigate(t);
    drawHatches(t);
    drawNodes(t);
    drawCoreItem(t, replay && replay.pickedUp && !replay.done);
    drawScan(t);
    drawDroneLayer(t, now);
    ctx.restore();
  }

  Object.assign(api, { init, setScenario, setSealed, setView, setDamageMode, startReplay, stopReplay, resize,
                       isReplaying: () => !!replay && !replay.done, get igniting() { return !!ignite; } });
  return api;
})();
