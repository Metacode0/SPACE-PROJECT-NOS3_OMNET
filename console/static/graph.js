// 네트워크 그래프: 방화벽 깊이로 배치한 구역·노드·링크, 확대·이동, 패킷 움직임, 상태·경로 표시.
// 배치(layout)는 DOM 없이 좌표만 만들고, createGraph가 그것을 그린다
import { el, svg, REDUCED_MOTION } from "./dom.js";

// 치수(px, 확대 1배 기준)
const D = {
  hostMin: 92, hostMax: 196, nodeH: 28, rowGap: 6, indent: 16,   // 단말 카드 폭(이름 길이에 맞춘다), 스위치 아래로 들여 거는 폭
  colGap: 18, zonePad: 12, zoneTop: 18, zoneGap: 18,
  gutter: 50,                                     // 행 사이 틈(방화벽 자리)
  sitePad: 12, siteGap: 26, siteTab: 20, bandGap: 30,
  arc: 16, corner: 6,
};
const MAX_COMETS = 40;      // 한꺼번에 움직이는 점 수
const FLASH_MS = 1400;      // 패킷이 지난 링크를 물들이는 시간
const COMET_SPEED = 0.85;   // px/ms
const LOAD_DECAY = 0.6;     // 1초마다 링크 부하에 곱한다
const ZOOM_MIN = 0.25, ZOOM_MAX = 2.5;

const isInfra = (n) => n.role === "switch" || n.role === "router";
const isGate = (n) => n.role === "firewall" || !n.zone;   // 구역에 속하지 않고 구역 사이에 서는 장비

// 한글은 전각, 나머지는 반각으로 어림한 글자 폭
function textWidth(text, size = 12) {
  let w = 0;
  for (const ch of text) w += ch.charCodeAt(0) > 0x2e80 ? size : size * 0.58;
  return w;
}

// 구역 메타. 예전 서버는 zone_info가 없어 구역 이름("경남 · L3.5 DMZ")에서 읽는다
function zoneMeta(model, id) {
  const info = model.zone_info && model.zone_info[id];
  const name = (model.zones && model.zones[id]) || id;
  if (info) return { ...info, name };
  const m = /^(.+?) · L([\d.]+)/.exec(name);
  return m ? { site: m[1], site_name: m[1], level: +m[2], name } : { site: null, site_name: null, level: 9, name };
}

// 사이트 이름을 뺀 짧은 이름: 칸 제목에 이미 사이트가 있다
function shortLabel(label, siteName) {
  if (!siteName) return label;
  for (const lead of [`${siteName} · `, `${siteName} `]) {
    if (label.startsWith(lead) && label.length > lead.length) return label.slice(lead.length);
  }
  return label;
}

// ---------------------------------------------------------------- 배치
// 돌려주는 것: { size: [W, H], nodes: Map(id → 자리), zones: [], sites: [], links: [{id, a, b, d, start}] }
export function layout(model) {
  const N = new Map(model.nodes.map((n) => [n.id, { n, id: n.id, nbr: [] }]));
  for (const l of model.links) {
    if (!N.has(l.a) || !N.has(l.b)) continue;
    N.get(l.a).nbr.push(l.b);
    N.get(l.b).nbr.push(l.a);
  }
  const zmeta = new Map();
  const metaOf = (zid) => {
    if (!zmeta.has(zid)) zmeta.set(zid, zoneMeta(model, zid));
    return zmeta.get(zid);
  };

  // 깊이 = 뿌리(WAN)에서 지나온 방화벽 수
  let roots = [...N.values()].filter((r) => r.n.zone && metaOf(r.n.zone).site === null);
  if (!roots.length) roots = [...N.values()].filter((r) => r.n.role === "router");
  if (!roots.length) roots = [...N.values()].slice(0, 1);
  for (const r of N.values()) r.depth = Infinity;
  roots.forEach((r) => (r.depth = 0));
  for (let changed = true; changed;) {
    changed = false;
    for (const r of N.values()) {
      for (const id of r.nbr) {
        const v = N.get(id);
        const d = r.depth + (v.n.role === "firewall" ? 1 : 0);
        if (d < v.depth) {
          v.depth = d;
          changed = true;
        }
      }
    }
  }
  for (const r of N.values()) if (!Number.isFinite(r.depth)) r.depth = 1;   // 이어지지 않은 노드

  // 구역과 사이트 묶기
  const zones = new Map();
  for (const r of N.values()) {
    if (isGate(r.n)) continue;
    if (!zones.has(r.n.zone)) zones.set(r.n.zone, { id: r.n.zone, meta: metaOf(r.n.zone), members: [] });
    zones.get(r.n.zone).members.push(r);
  }
  const sites = new Map();
  const rootZones = [];
  for (const z of zones.values()) {
    if (z.meta.site === null) {
      rootZones.push(z);
      continue;
    }
    z.depth = Math.max(1, Math.min(...z.members.map((r) => r.depth)));
    if (!sites.has(z.meta.site)) sites.set(z.meta.site, { id: z.meta.site, name: z.meta.site_name || z.meta.site, zones: [], gates: [] });
    sites.get(z.meta.site).zones.push(z);
  }
  for (const r of N.values()) {
    if (!isGate(r.n)) continue;
    const tally = {};
    for (const id of r.nbr) {
      const zid = N.get(id).n.zone;
      const s = zid ? metaOf(zid).site : null;
      if (s !== null && s !== undefined) tally[s] = (tally[s] || 0) + 1;
    }
    const site = Object.keys(tally).sort((a, b) => tally[b] - tally[a])[0];
    if (site !== undefined && sites.has(site)) {
      r.depth = Math.max(1, r.depth);
      sites.get(site).gates.push(r);
    } else if (rootZones.length) {
      rootZones[0].members.push(r);   // 사이트에 닿지 않는 장비는 WAN 상자에 둔다
    }
  }
  for (const s of sites.values()) s.maxDepth = Math.max(...s.zones.map((z) => z.depth), ...s.gates.map((g) => g.depth));

  const nodeW = (r, siteName) => {
    r.label = shortLabel(r.n.label || r.id, siteName);
    if (r.n.role === "switch") return D.nodeH;
    if (isInfra(r.n) || isGate(r.n)) return Math.round(textWidth(r.label) + 40);
    return Math.max(D.hostMin, Math.min(D.hostMax, Math.round(textWidth(r.label) + 34)));
  };

  // 구역 안: 스위치마다 한 열, 단말은 그 아래로 건다. 좌표는 구역 왼쪽 위 기준
  function layoutZone(z, siteName) {
    const infra = z.members.filter((r) => isInfra(r.n) || isGate(r.n));
    const cols = infra.map((r) => ({ head: r, hosts: [] }));
    const loose = [];
    for (const r of z.members.filter((m) => !infra.includes(m))) {
      const col = cols.find((c) => r.nbr.includes(c.head.id));
      (col ? col.hosts : loose).push(r);
    }
    if (loose.length) cols.push({ head: null, hosts: loose });
    let x = D.zonePad, tall = 0;
    for (const c of cols) {
      const headW = c.head ? nodeW(c.head, siteName) : 0;
      const hostW = Math.max(0, ...c.hosts.map((r) => nodeW(r, siteName)));   // 한 열의 단말은 폭을 맞춘다
      const colW = c.hosts.length ? Math.max(headW, (c.head ? D.indent : 0) + hostW) : headW;
      let y = D.zoneTop;
      if (c.head) {
        Object.assign(c.head, { x: x + headW / 2, y: y + D.nodeH / 2, w: headW, h: D.nodeH, colX: x,
          hostDir: c.hosts.length ? 1 : 0, gapX: x + colW + D.colGap / 2, zone: z });
        y += D.nodeH + D.rowGap;
      }
      for (const r of c.hosts) {
        Object.assign(r, { x: x + (c.head ? D.indent : 0) + hostW / 2, y: y + D.nodeH / 2, w: hostW, h: D.nodeH,
          parent: c.head ? c.head.id : null, colX: x, hostDir: 0, zone: z });
        y += D.nodeH + D.rowGap;
      }
      tall = Math.max(tall, y - D.rowGap - D.zoneTop);
      x += colW + D.colGap;
    }
    z.w = x - D.colGap + D.zonePad;
    z.h = D.zoneTop + tall + D.zonePad;
    z.label = shortLabel(z.meta.name, siteName);
  }
  for (const s of sites.values()) s.zones.forEach((z) => layoutZone(z, s.name));
  rootZones.forEach((z) => layoutZone(z, null));

  // 깊은 사이트는 아래 줄에 나란히, 얕은 사이트(방화벽 하나뿐)는 위 띠에 WAN과 함께 둔다
  const all = [...sites.values()];
  const deep = all.filter((s) => s.maxDepth > 1);
  const main = deep.length ? deep : all;
  const band = deep.length ? all.filter((s) => s.maxDepth <= 1) : [];
  const rowH = (list, d) => Math.max(0, ...list.flatMap((s) => s.zones.filter((z) => z.depth === d).map((z) => z.h)));

  // 사이트 상자 안 자리(상자 왼쪽 위 기준). 방화벽은 그 깊이의 행 위 틈에 놓는다
  function layoutSite(s, group) {
    const rows = [];
    for (let d = 1; d <= s.maxDepth; d++) {
      const zs = s.zones.filter((z) => z.depth === d).sort((a, b) => b.meta.level - a.meta.level);
      rows.push({ d, zs, w: zs.reduce((a, z) => a + z.w, 0) + D.zoneGap * Math.max(0, zs.length - 1) });
    }
    s.gates.forEach((g) => (g.w = nodeW(g, s.name)));
    const inner = Math.max(...rows.map((r) => r.w), ...s.gates.map((g) => g.w), 120);
    s.w = inner + 2 * D.sitePad;
    let y = 0;
    for (const row of rows) {
      const gateY = y + D.gutter / 2;
      y += D.gutter;
      let x = D.sitePad + (inner - row.w) / 2;
      for (const z of row.zs) {
        Object.assign(z, { x, y });
        x += z.w + D.zoneGap;
      }
      const gates = s.gates.filter((g) => g.depth === row.d);
      for (const g of gates) {
        const kids = row.zs.filter((z) => z.members.some((m) => g.nbr.includes(m.id)));
        const cx = kids.length ? kids.reduce((a, z) => a + z.x + z.w / 2, 0) / kids.length : s.w / 2;
        Object.assign(g, { x: cx, y: gateY, h: D.nodeH, hostDir: 0 });
      }
      gates.sort((a, b) => a.x - b.x);
      for (let i = 1; i < gates.length; i++) {   // 같은 틈의 방화벽이 겹치지 않게 민다
        const min = gates[i - 1].x + (gates[i - 1].w + gates[i].w) / 2 + 12;
        if (gates[i].x < min) gates[i].x = min;
      }
      y += rowH(group, row.d);
    }
    s.h = y + D.sitePad;
  }

  // 구역 안 좌표를 사이트 좌표로 옮긴다. flip이면 위아래를 뒤집어 방화벽이 아래로 온다
  function settle(s, ox, oy, flip) {
    Object.assign(s, { x: ox, y: oy, flip });
    const fy = (y, h = 0) => (flip ? s.h - y - h : y);
    for (const z of s.zones) {
      for (const r of z.members) {
        const edge = r.hostDir ? z.y + (flip ? 0 : z.h) : 0;
        r.x += z.x + ox;
        r.y = fy(r.y + z.y) + oy;
        r.colX += z.x + ox;
        if (r.gapX !== undefined) r.gapX += z.x + ox;
        if (r.hostDir) {
          r.hostDir = flip ? -1 : 1;
          r.edgeY = (flip ? s.h - (z.y + z.h) : edge) + oy;
        }
      }
      z.y = fy(z.y, z.h) + oy;
      z.x += ox;
    }
    for (const g of s.gates) {
      g.x += ox;
      g.y = fy(g.y) + oy;
    }
  }

  main.forEach((s) => layoutSite(s, main));
  band.forEach((s) => layoutSite(s, [s]));
  const mainW = main.reduce((a, s) => a + s.w, 0) + D.siteGap * Math.max(0, main.length - 1);

  // 위 띠: 얕은 사이트(뒤집어서)와 WAN
  let bx = 0, bandH = 0, gateLine = null;
  for (const s of band) {
    settle(s, bx, D.siteTab, true);
    if (gateLine === null && s.gates.length) gateLine = s.gates[0].y;
    bx += s.w + 2 * D.siteGap;
    bandH = Math.max(bandH, s.y + s.h);
  }
  const rootW = rootZones.reduce((a, z) => a + z.w, 0) + D.zoneGap * Math.max(0, rootZones.length - 1);
  let rx = Math.max(bx, (mainW - rootW) / 2);
  for (const z of rootZones) {
    const zy = gateLine === null ? 0 : gateLine - D.zoneTop - D.nodeH / 2;   // WAN 장비와 띠 사이트의 방화벽을 한 줄에
    for (const r of z.members) {
      r.x += rx;
      r.y += zy;
      r.colX += rx;
      if (r.gapX !== undefined) r.gapX += rx;
      if (r.hostDir) r.edgeY = zy + z.h;
    }
    Object.assign(z, { x: rx, y: zy });
    rx += z.w + D.zoneGap;
    bandH = Math.max(bandH, zy + z.h);
  }
  const bandW = rootZones.length ? rx - D.zoneGap : Math.max(0, bx - 2 * D.siteGap);

  // 아래 줄
  let mx = Math.max(0, (bandW - mainW) / 2);
  const mainY = bandH + (bandH ? D.bandGap : 0) + D.siteTab;
  for (const s of main) {
    settle(s, mx, mainY, false);
    mx += s.w + D.siteGap;
  }
  const W = Math.max(mainW + Math.max(0, (bandW - mainW) / 2), bandW);
  const H = Math.max(bandH, ...main.map((s) => s.y + s.h));

  const placed = new Map([...N.values()].filter((r) => r.x !== undefined).map((r) => [r.id, r]));
  const out = {
    size: [Math.ceil(W), Math.ceil(H)],
    nodes: placed,
    zones: [...zones.values()].filter((z) => z.x !== undefined),
    sites: all.map((s) => ({ id: s.id, x: s.x, y: s.y, w: s.w, h: s.h,
      title: ((model.sites || []).find((t) => t.text.startsWith(s.name)) || { text: s.name }).text })),
    links: [],
  };
  const seen = {};
  for (const l of model.links) {
    const a = placed.get(l.a), b = placed.get(l.b);
    if (!a || !b) continue;
    const key = [l.a, l.b].sort().join("|");
    seen[key] = (seen[key] || 0) + 1;
    out.links.push({ ...l, ...route(a, b, seen[key] - 1, placed) });
  }
  return out;
}

// 링크 곡선. { d: 경로, start: 경로가 시작하는 노드 ID }
function route(a, b, dup, placed) {
  const r = D.corner;
  // 1) 스위치와 그 아래 단말: 스위치에서 내려와 단말 왼쪽으로 꺾는다
  const [head, leaf] = a.parent === b.id ? [b, a] : b.parent === a.id ? [a, b] : [null, null];
  if (head) {
    const dir = Math.sign(leaf.y - head.y) || 1;
    const tx = head.colX + 7;
    return { start: head.id, d: `M${tx},${head.y + dir * head.h / 2} L${tx},${leaf.y - dir * r} Q${tx},${leaf.y} ${tx + r},${leaf.y} L${leaf.x - leaf.w / 2},${leaf.y}` };
  }
  // 2) 같은 줄: 사이에 다른 노드가 없으면 곧게, 있으면 단말 반대쪽으로 넘어간다
  if (Math.abs(a.y - b.y) < 8) {
    const [p, q] = a.x <= b.x ? [a, b] : [b, a];
    const blocked = [...placed.values()].some((o) => o !== p && o !== q && Math.abs(o.y - p.y) < o.h && o.x > p.x && o.x < q.x);
    if (!blocked) {
      const x1 = p.x + p.w / 2, x2 = q.x - q.w / 2, bow = dup * 9;
      return { start: p.id, d: bow ? `M${x1},${p.y} Q${(x1 + x2) / 2},${p.y + bow * 2} ${x2},${q.y}` : `M${x1},${p.y} L${x2},${q.y}` };
    }
    const up = -(p.hostDir || q.hostDir || 1);
    const y0 = p.y + up * p.h / 2, yc = y0 + up * D.arc * 1.35;
    return { start: p.id, d: `M${p.x},${y0} C${p.x},${yc} ${q.x},${yc} ${q.x},${q.y + up * q.h / 2}` };
  }
  // 3) 위아래: 위 노드 아래에서 아래 노드 위로. 제 단말이 길을 막으면 열 옆 틈으로 돌아 나간다
  const [u, v] = a.y < b.y ? [a, b] : [b, a];
  let d, y1 = u.y + u.h / 2, x1 = u.x, y2 = v.y - v.h / 2, x2 = v.x, tail = "";
  if (u.hostDir === 1) {
    d = `M${u.x + u.w / 2},${u.y} L${u.gapX - r},${u.y} Q${u.gapX},${u.y} ${u.gapX},${u.y + r} L${u.gapX},${u.edgeY}`;
    [x1, y1] = [u.gapX, u.edgeY];
  } else {
    d = `M${x1},${y1}`;
  }
  if (v.hostDir === -1) {
    tail = ` L${v.gapX},${v.y - r} Q${v.gapX},${v.y} ${v.gapX - r},${v.y} L${v.x + v.w / 2},${v.y}`;
    [x2, y2] = [v.gapX, v.edgeY];
  }
  const my = (y1 + y2) / 2;
  return { start: u.id, d: `${d} C${x1},${my} ${x2},${my} ${x2},${y2}${tail}` };
}

// ---------------------------------------------------------------- 그리기
const GLYPH = {
  switch: "M3 6h9M9.5 3.5 12 6 9.5 8.5M13 10H4M6.5 7.5 4 10l2.5 2.5",
  router: "M8 2.5a5.5 5.5 0 1 0 0 11a5.5 5.5 0 1 0 0-11M8 5v6M5 8h6",
  firewall: "M2.5 3.5h11v9h-11zM2.5 6.5h11M2.5 9.5h11M6 3.5v3M10 3.5v3M8 6.5v3M6 9.5v3M10 9.5v3",
};

function glyph(kind) {
  const s = svg("svg", { viewBox: "0 0 16 16", class: "g-glyph", "aria-hidden": "true" });
  s.append(svg("path", { d: GLYPH[kind], fill: "none", stroke: "currentColor", "stroke-width": 1.4, "stroke-linecap": "round", "stroke-linejoin": "round" }));
  return s;
}

const kindOf = (n) => (n.role === "firewall" ? "firewall" : n.role === "switch" ? "switch" : n.role === "router" ? "router" : "host");
const easeInOut = (k) => (k < 0.5 ? 2 * k * k : 1 - ((-2 * k + 2) ** 2) / 2);

export function createGraph(host, model, opts = {}) {
  const L = layout(model);
  const [W, H] = L.size;
  const zoneName = (id) => (model.zones && model.zones[id]) || id || "";
  const colorOf = opts.colorOf || (() => "#8a99ab");

  const world = el("div", { class: "g-world", style: `width:${W}px;height:${H}px` });
  const edges = svg("svg", { class: "g-edges", width: W, height: H, viewBox: `0 0 ${W} ${H}` });
  const gLinks = svg("g"), gComets = svg("g");
  edges.append(gLinks, gComets);
  const tip = el("div", { class: "g-tip hidden", role: "tooltip" });
  const tools = el("div", { class: "g-tools" },
    el("button", { title: "전체가 보이게 맞춘다(빈 곳 두 번 누르기)", onclick: () => fit(true) }, "맞춤"),
    el("button", { title: "확대", "aria-label": "확대", onclick: () => zoomBy(1.25) }, "+"),
    el("button", { title: "축소", "aria-label": "축소", onclick: () => zoomBy(0.8) }, "−"));

  for (const s of L.sites) {
    world.append(el("div", { class: "g-site", style: `left:${s.x}px;top:${s.y}px;width:${s.w}px;height:${s.h}px` },
      el("span", { class: "g-site-name" }, s.title)));
  }
  for (const z of L.zones) {
    world.append(el("div", { class: `g-zone${z.meta.site === null ? " root" : ""}`,
      title: opts.zoneTitle ? opts.zoneTitle(z.id) : zoneName(z.id),
      style: `left:${z.x}px;top:${z.y}px;width:${z.w}px;height:${z.h}px;--i:${z.depth || 0}` },
    el("span", { class: "g-zone-name" }, z.label)));
  }
  world.append(edges);

  const LINK = new Map();   // 링크 ID → { el, a, b, start, len, load, timer }
  for (const l of L.links) {
    const radio = /space|radio|rf/i.test(l.channel || "");
    const p = svg("path", { d: l.d, class: `g-link${radio ? " radio" : ""}`, "data-id": l.id });
    const t = svg("title");
    const len = l.length_m >= 1000 ? `${l.length_m / 1000} km` : `${l.length_m} m`;
    t.textContent = `${l.id} · ${L.nodes.get(l.a).n.label} — ${L.nodes.get(l.b).n.label} · ${l.channel} · ${len}`;
    p.append(t);
    gLinks.append(p);
    LINK.set(l.id, { el: p, a: l.a, b: l.b, start: l.start, load: 0, width: 0, cnt: 0, pps: 0, tag: null, title: t, base: t.textContent });
  }

  const NODE = new Map();   // 노드 ID → { el, badge, r(자리) }
  for (const r of L.nodes.values()) {
    const kind = kindOf(r.n);
    const badge = el("b", { class: "g-badge hidden" });
    const cls = `g-node ${kind}${r.n.realization === "docker" ? " docker" : ""}`;
    const b = el("button", { class: cls, "data-id": r.id, "aria-label": r.n.label || r.id,
      style: `left:${r.x - r.w / 2}px;top:${r.y - r.h / 2}px;width:${r.w}px;height:${r.h}px;--i:${r.depth}` });
    if (kind === "host") b.append(el("i", { class: "g-dot" }), el("span", { class: "g-label" }, r.label));
    else if (kind === "switch") b.append(glyph("switch"));
    else b.append(glyph(kind), el("span", { class: "g-label" }, r.label));
    b.append(badge);
    b.addEventListener("pointerenter", () => hover(r.id));
    b.addEventListener("pointerleave", () => hover(null));
    b.addEventListener("focus", () => hover(r.id));
    b.addEventListener("blur", () => hover(null));
    world.append(b);
    NODE.set(r.id, { el: b, badge, r, state: "" });
  }
  host.classList.add("graph");
  host.replaceChildren(world, tools, tip);

  // ------------------------------------------------------------ 확대·이동
  const view = { k: 1, x: 0, y: 0, auto: true };
  const apply = () => (world.style.transform = `translate(${view.x}px,${view.y}px) scale(${view.k})`);

  function fit(smooth) {
    const vw = host.clientWidth, vh = host.clientHeight;
    if (!vw || !vh) return;   // 접혀 있으면 펼칠 때 다시 맞춘다
    const k = Math.min((vw - 24) / W, (vh - 24) / H, 1.3);
    Object.assign(view, { k, x: (vw - W * k) / 2, y: (vh - H * k) / 2, auto: true });
    world.classList.toggle("smooth", !!smooth && !REDUCED_MOTION);
    apply();
  }

  function zoomAt(px, py, factor) {
    const k = Math.max(ZOOM_MIN, Math.min(ZOOM_MAX, view.k * factor));
    view.x = px - ((px - view.x) * k) / view.k;
    view.y = py - ((py - view.y) * k) / view.k;
    view.k = k;
    view.auto = false;
    apply();
  }

  function zoomBy(factor) {
    world.classList.toggle("smooth", !REDUCED_MOTION);
    zoomAt(host.clientWidth / 2, host.clientHeight / 2, factor);
  }

  host.addEventListener("wheel", (e) => {
    e.preventDefault();
    const box = host.getBoundingClientRect();
    world.classList.remove("smooth");
    zoomAt(e.clientX - box.left, e.clientY - box.top, Math.exp(-e.deltaY * 0.0015));
  }, { passive: false });

  let drag = null;
  host.addEventListener("pointerdown", (e) => {
    if (e.button !== 0 || e.target.closest(".g-tools")) return;
    drag = { x: e.clientX, y: e.clientY, vx: view.x, vy: view.y, moved: false, node: e.target.closest(".g-node") };
  });
  window.addEventListener("pointermove", (e) => {
    if (!drag) return;
    const dx = e.clientX - drag.x, dy = e.clientY - drag.y;
    if (!drag.moved && Math.hypot(dx, dy) < 4) return;
    if (!drag.moved) {
      drag.moved = true;
      host.classList.add("dragging");
      world.classList.remove("smooth");
      hover(null);
    }
    Object.assign(view, { x: drag.vx + dx, y: drag.vy + dy, auto: false });
    apply();
  });
  window.addEventListener("pointerup", () => {
    if (!drag) return;
    const { moved, node } = drag;
    drag = null;
    host.classList.remove("dragging");
    if (moved) return;
    if (node) pick(node.dataset.id);   // 끌지 않고 뗐으면 누른 것이다
    else pick(null);
  });
  host.addEventListener("dblclick", (e) => {
    if (!e.target.closest(".g-node, .g-tools")) fit(true);
  });
  host.addEventListener("keydown", (e) => {
    const node = e.target.closest && e.target.closest(".g-node");
    if (node && (e.key === "Enter" || e.key === " ")) {
      e.preventDefault();
      e.stopPropagation();
      pick(node.dataset.id);
    }
  });
  new ResizeObserver(() => {
    if (view.auto) fit(false);
  }).observe(host);

  // ------------------------------------------------------------ 올려 보기·고르기
  let selected = null;

  function hover(id) {
    if (drag && drag.moved) return;
    world.classList.toggle("focus", !!id);
    for (const [nid, nd] of NODE) nd.el.classList.toggle("hl", !!id && (nid === id || nd.r.nbr.includes(id)));
    for (const lk of LINK.values()) lk.el.classList.toggle("hl", !!id && (lk.a === id || lk.b === id));
    if (!id) {
      tip.classList.add("hidden");
      return;
    }
    const nd = NODE.get(id), n = nd.r.n;
    const where = n.realization === "docker" ? "실제 컨테이너" : "INET 시뮬레이션";
    const plain = opts.describe ? opts.describe(id) : null;   // 쉬운 풀이(explain.yaml): 무엇·하는 일
    tip.replaceChildren(
      el("b", {}, n.label || id),
      ...(plain && plain.what !== n.label ? [el("em", { class: "g-tip-what" }, plain.what)] : []),
      ...(plain ? [el("span", { class: "g-tip-does" }, plain.does)] : []),
      el("span", { class: "mono" }, [id, n.ip].filter(Boolean).join("  ")),
      el("span", {}, [zoneName(n.zone), where, nd.state].filter(Boolean).join(", ")));
    tip.classList.remove("hidden");
    const box = host.getBoundingClientRect(), nb = nd.el.getBoundingClientRect();
    const left = Math.max(6, Math.min(box.width - tip.offsetWidth - 6, nb.left - box.left + nb.width / 2 - tip.offsetWidth / 2));
    const below = nb.bottom - box.top + 8;
    const top = below + tip.offsetHeight > box.height ? nb.top - box.top - tip.offsetHeight - 8 : below;
    tip.style.left = `${left}px`;
    tip.style.top = `${Math.max(6, top)}px`;
  }

  function select(id) {
    selected = id && NODE.has(id) ? id : null;
    for (const [nid, nd] of NODE) nd.el.classList.toggle("sel", nid === selected);
  }

  function pick(id) {
    select(id);
    if (opts.onSelect) opts.onSelect(selected);
  }

  // ------------------------------------------------------------ 경로 표시(흐름·패킷 행)
  function pathBetween(src, dst) {   // 너비 우선 최단 경로. 서버(networkx)와 같은 뜻이다
    if (!NODE.has(src) || !NODE.has(dst)) return null;
    const prev = new Map([[src, null]]);
    const queue = [src];
    while (queue.length) {
      const cur = queue.shift();
      if (cur === dst) break;
      for (const [lid, lk] of LINK) {
        const next = lk.a === cur ? lk.b : lk.b === cur ? lk.a : null;
        if (next && !prev.has(next)) {
          prev.set(next, { node: cur, link: lid });
          queue.push(next);
        }
      }
    }
    if (!prev.has(dst)) return null;
    const links = [], nodes = [dst];
    for (let p = prev.get(dst); p; p = prev.get(p.node)) {
      links.push(p.link);
      nodes.push(p.node);
    }
    return { links, nodes };
  }

  function clearPath() {
    world.classList.remove("pathing");
    world.removeAttribute("data-tone");
    world.querySelectorAll(".on-path, .end").forEach((e) => e.classList.remove("on-path", "end"));
  }

  function showPath(src, dst, tone = "idle", linkIds = null) {
    clearPath();
    const p = pathBetween(src, dst);
    const links = linkIds && linkIds.length ? linkIds : p && p.links;
    if (!links) return;
    world.classList.add("pathing");
    world.dataset.tone = tone;
    const on = new Set([src, dst]);
    for (const id of links) {
      const lk = LINK.get(id);
      if (!lk) continue;
      lk.el.classList.add("on-path");
      on.add(lk.a).add(lk.b);
    }
    for (const id of on) if (NODE.has(id)) NODE.get(id).el.classList.add("on-path");
    for (const id of [src, dst]) if (NODE.has(id)) NODE.get(id).el.classList.add("end");
  }

  // ------------------------------------------------------------ 패킷 움직임
  const comets = [];
  let ticking = false;

  function restart(node, cls) {   // 같은 애니메이션을 처음부터 다시
    node.classList.remove(cls);
    void node.offsetWidth;
    node.classList.add(cls);
  }

  function packet(pkt) {
    if (pkt.proto === "drop") {
      const fw = NODE.get((pkt.sites || [])[0]);
      if (fw && !REDUCED_MOTION && host.clientWidth) restart(fw.el, "hit");
      return;
    }
    if (!pkt.path || !pkt.path.length) return;
    const color = colorOf(pkt.proto, pkt);
    const segs = [];
    let cur = pkt.src, whole = NODE.has(cur);
    for (const id of pkt.path) {
      const lk = LINK.get(id);
      if (!lk) {
        whole = false;
        continue;
      }
      lk.load += 1;
      lk.cnt += 1;
      lk.el.style.setProperty("--c", color);
      lk.el.classList.add("hot");
      clearTimeout(lk.timer);
      lk.timer = setTimeout(() => lk.el.classList.remove("hot"), FLASH_MS);
      if (whole && (lk.a === cur || lk.b === cur)) {
        segs.push({ lk, back: lk.start !== cur });
        cur = lk.a === cur ? lk.b : lk.a;
      } else {
        whole = false;
      }
    }
    if (!whole || REDUCED_MOTION || !host.clientWidth || comets.length >= MAX_COMETS) return;
    let total = 0;
    for (const s of segs) {
      if (s.lk.len === undefined) s.lk.len = s.lk.el.getTotalLength();
      total += s.lk.len;
    }
    const dot = svg("g", { class: "g-comet" });
    dot.append(svg("circle", { r: 9, fill: color, opacity: 0.22 }), svg("circle", { r: 4, fill: color }), svg("circle", { r: 1.6, fill: "#fff", opacity: 0.9 }));
    gComets.append(dot);
    comets.push({ dot, segs, total, t0: performance.now(), dur: Math.max(260, Math.min(1500, total / COMET_SPEED)), dst: cur });
    if (!ticking) {
      ticking = true;
      requestAnimationFrame(tick);
    }
  }

  function tick(now) {
    for (let i = comets.length - 1; i >= 0; i--) {
      const c = comets[i];
      const k = Math.max(0, Math.min(1, (now - c.t0) / c.dur));
      let at = easeInOut(k) * c.total;
      let seg = c.segs[c.segs.length - 1];
      for (const s of c.segs) {
        if (at <= s.lk.len) {
          seg = s;
          break;
        }
        at -= s.lk.len;
      }
      const pt = seg.lk.el.getPointAtLength(seg.back ? seg.lk.len - Math.min(at, seg.lk.len) : Math.min(at, seg.lk.len));
      c.dot.setAttribute("transform", `translate(${pt.x.toFixed(1)},${pt.y.toFixed(1)})`);
      if (k >= 1) {
        c.dot.remove();
        comets.splice(i, 1);
        const nd = NODE.get(c.dst);
        if (nd && !nd.el.classList.contains("ping")) {
          nd.el.classList.add("ping");
          setTimeout(() => nd.el.classList.remove("ping"), 520);
        }
      }
    }
    if (comets.length) requestAnimationFrame(tick);
    else ticking = false;
  }

  // 링크 초당 패킷: 1초마다 센 수를 링크 가운데 꼬리표로. 바쁜 링크 RATE_TAGS개만 보인다(관제 화면처럼)
  const RATE_TAGS = 14;
  function rateTag(lk) {
    if (!lk.tag) {
      const mid = lk.el.getPointAtLength(lk.el.getTotalLength() / 2);
      lk.tag = el("span", { class: "g-rate hidden", style: `left:${mid.x}px;top:${mid.y}px` });
      world.append(lk.tag);
    }
    return lk.tag;
  }
  setInterval(() => {
    const busy = [];
    for (const lk of LINK.values()) {
      lk.pps = lk.cnt;
      lk.cnt = 0;
      if (lk.pps) busy.push(lk);
      else if (lk.tag && !lk.tag.classList.contains("hidden")) lk.tag.classList.add("hidden");
      lk.title.textContent = lk.pps ? `${lk.base} · 지금 ${lk.pps}개/s` : lk.base;
    }
    busy.sort((a, b) => b.pps - a.pps);
    busy.forEach((lk, i) => {
      if (!host.clientWidth) return;
      const tag = rateTag(lk);
      tag.classList.toggle("hidden", i >= RATE_TAGS);
      tag.textContent = `${lk.pps >= 1000 ? `${(lk.pps / 1000).toFixed(1)}k` : lk.pps}/s`;
      tag.style.setProperty("--c", getComputedStyle(lk.el).getPropertyValue("--c") || "");
    });
  }, 1000);

  // 최근 트래픽이 많은 링크일수록 굵다
  setInterval(() => {
    for (const lk of LINK.values()) {
      if (!lk.load && !lk.width) continue;
      lk.load = lk.load < 0.05 ? 0 : lk.load * LOAD_DECAY;
      const width = Math.round(Math.min(2.5, Math.log2(1 + lk.load) * 0.5) * 4) / 4;
      if (width !== lk.width) {
        lk.width = width;
        lk.el.style.setProperty("--load", width);
      }
    }
  }, 1000);

  // ------------------------------------------------------------ 상태
  function setStatus(s) {
    const drops = s.drops || {};
    for (const [id, nd] of NODE) {
      if (id in (s.containers || {})) {
        const up = s.containers[id].startsWith("Up"), wired = s.wired && s.wired[id];
        nd.state = !up ? "컨테이너 꺼짐" : wired ? "실행 중" : "INET 연결 없음";
        nd.el.classList.toggle("ok", up && !!wired);
        nd.el.classList.toggle("warn", up && !wired);
        nd.el.classList.toggle("bad", !up);
      }
      const n = drops[id] || 0;
      if (nd.r.n.role === "firewall" || n) {
        nd.badge.classList.toggle("hidden", !n);
        nd.badge.textContent = n > 999 ? "999+" : String(n);
        nd.badge.title = `이번 실행에서 차단 ${n}건`;
        if (n) nd.state = `차단 ${n}건`;
      }
    }
  }

  // 우주 링크: 위성이 지평선 위에 있을 때만 닿는다. 링크 가운데에 지금 상태를 적는다
  const radios = [...LINK.values()].filter((lk) => lk.el.classList.contains("radio"));
  const radioTags = radios.map((lk) => {
    const mid = lk.el.getPointAtLength(lk.el.getTotalLength() / 2);
    const tag = el("span", { class: "g-linktag", style: `left:${mid.x}px;top:${mid.y}px` });
    world.append(tag);
    return tag;
  });

  function setRadio(live, text) {
    for (const lk of radios) lk.el.classList.toggle("live", live);
    for (const tag of radioTags) {
      tag.classList.toggle("live", live);
      if (tag.textContent !== text) tag.textContent = text;
    }
  }

  function setFailed(ids) {
    for (const [id, nd] of NODE) nd.el.classList.toggle("flow-fail", ids.has(id));
  }

  fit(false);
  if (!REDUCED_MOTION) {
    world.classList.add("intro");
    setTimeout(() => world.classList.remove("intro"), 1400);
  }
  return { packet, setStatus, setFailed, setRadio, showPath, clearPath, select, fit: () => fit(true), has: (id) => NODE.has(id) };
}
