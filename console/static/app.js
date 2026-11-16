"use strict";
// 디지털 트윈 통제 콘솔 프런트엔드. 서버: console/server.py

const TOKEN = new URLSearchParams(location.search).get("token") || "";
// 토폴로지에서 링크를 강조하고 점을 움직일 때 쓰는 프로토콜 색
const COLORS = {
  http: "#1f6feb", pg: "#1a7f37", ccsds: "#8250df", modbus: "#8250df", acu: "#8250df", tcp: "#57606a",
  icmp: "#6e7781", arp: "#8c959f", drop: "#cf222e", other: "#6e7781", nos3: "#1c4d8c",
};
const PROTO_LABEL = {
  http: "HTTP", pg: "PostgreSQL", ccsds: "CCSDS", modbus: "Modbus", acu: "ACU", tcp: "TCP", icmp: "ICMP",
  arp: "ARP", drop: "차단", other: "IP", nos3: "NOS3", udp: "UDP",
};
const OT_PROTOS = new Set(["ccsds", "modbus", "acu", "nos3"]);

const MAX_PACKETS = 4000;   // 브라우저가 기억하는 패킷 수
const PACKET_TRIM = 500;    // 넘치면 오래된 것부터 이만큼 버린다
const MAX_ROWS = 500;       // 패킷 표에 그리는 행 수
const FLASH_MS = 1400;      // 패킷이 지난 링크를 강조하는 시간
const MAX_COMETS = 40;      // 한꺼번에 움직이는 점 수
const HOP_MS = 180;         // 점이 링크 하나를 지나는 시간

const $ = (s) => document.querySelector(s);

function el(tag, attrs = {}, ...kids) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (k === "class") {
      e.className = v;
    } else if (k.startsWith("on")) {
      e[k] = v;   // onclick 같은 처리기는 속성이 아니라 속성값(함수)으로 단다
    } else {
      e.setAttribute(k, v);
    }
  }
  for (const k of kids) e.append(k);
  return e;
}

function svg(tag, attrs = {}) {
  const e = document.createElementNS("http://www.w3.org/2000/svg", tag);
  for (const [k, v] of Object.entries(attrs)) e.setAttribute(k, v);
  return e;
}

function svgText(attrs, text) {
  const t = svg("text", attrs);
  t.textContent = text;
  return t;
}

function api(path, opts = {}) {
  const headers = { "X-DT-Token": TOKEN, "Content-Type": "application/json", ...(opts.headers || {}) };
  return fetch(path, { ...opts, headers }).then((r) => r.json());
}

const withToken = (path) => `${path}?token=${encodeURIComponent(TOKEN)}`;
const wsUrl = (path) => `ws://${location.host}${withToken(path)}`;

let MODEL = null;      // /api/model
const NODES = {};      // 노드 ID → 노드
const LINKS = {};      // 링크 ID → 링크
const LINK_EL = {};    // 링크 ID → 토폴로지의 <line>
let packets = [];
let paused = false;
let selectedPkt = null;
const flowResults = {};   // 흐름 ID → 마지막 판정
// 화면에는 SoT의 한국어 이름(label)을 쓰고, ID는 툴팁·셸 프롬프트에 남긴다
const L = (id) => (id && NODES[id] && NODES[id].label) || id || "?";
const ZONE = (z) => (MODEL && MODEL.zones && MODEL.zones[z]) || z || "";
const SITE = (k) => (MODEL.pcaps[k] || L(k));
const isEndHost = (n) => n.role === "host" || n.role === "server";

// ------------------------------------------------------------------ 토폴로지
function drawIcon(g, n) {
  const id = n.id, role = n.role;
  if (role === "router") {
    g.append(
      svg("circle", { r: 16, class: "nbg" }),
      svg("circle", { r: 13, fill: "#1f6feb" }),
      svgText({ "text-anchor": "middle", y: 5, fill: "#fff", "font-size": 14, "font-weight": 700 }, "⇄"));
  } else if (role === "switch") {
    g.append(
      svg("rect", { x: -19, y: -11, width: 38, height: 22, rx: 5, class: "nbg" }),
      svg("rect", { x: -15, y: -7, width: 30, height: 14, rx: 3, fill: "#57606a" }));
    for (let i = -9; i <= 9; i += 6) g.append(svg("rect", { x: i - 1.5, y: -2, width: 3, height: 4, fill: "#d0d7de" }));
  } else if (role === "firewall") {
    g.append(
      svg("rect", { x: -16, y: -14, width: 32, height: 28, rx: 3, class: "nbg" }),
      svg("rect", { x: -12, y: -10, width: 24, height: 20, fill: "#e16f24" }));
  } else if (id.endsWith("-db")) {
    g.append(
      svg("rect", { x: -17, y: -19, width: 34, height: 38, rx: 8, class: "nbg" }),
      svg("rect", { x: -11, y: -10, width: 22, height: 20, fill: "#0969da" }),
      svg("ellipse", { cx: 0, cy: 10, rx: 11, ry: 4, fill: "#0969da" }),
      svg("ellipse", { cx: 0, cy: -10, rx: 11, ry: 4, fill: "#54aeff" }));
  } else if (id.endsWith("-objects")) {
    g.append(svg("rect", { x: -17, y: -17, width: 34, height: 34, rx: 7, class: "nbg" }));
    for (const y of [-8, 0, 8]) {
      g.append(svg("rect", { x: -11, y: y - 3, width: 22, height: 6, rx: 2, fill: "#6e7781" }));
    }
  } else if (n.realization === "docker" && role === "host") {
    g.append(
      svg("rect", { x: -18, y: -15, width: 36, height: 30, rx: 7, class: "nbg" }),
      svg("rect", { x: -11, y: -9, width: 22, height: 13, rx: 2, fill: "#424a53" }),
      svg("rect", { x: -14, y: 5, width: 28, height: 4, rx: 2, fill: "#8c959f" }));
  } else {
    g.append(
      svg("rect", { x: -15, y: -19, width: 30, height: 38, rx: 6, class: "nbg" }),
      svg("rect", { x: -9, y: -13, width: 18, height: 26, rx: 2, fill: "#424a53" }));
    for (const y of [-7, -1, 5]) g.append(svg("rect", { x: -6, y, width: 12, height: 2, fill: "#afb8c1" }));
  }
  if (n.realization === "docker") {
    g.append(svg("circle", { cx: 15, cy: -15, r: 5, fill: "#2da44e", stroke: "#fff", "stroke-width": 1.5 }));
  }
}

// 바닥판·노드·사이트 라벨을 모두 담는 최소 영역으로 맞춘다(캔버스 위쪽 제목 자리는 뺀다)
function topologyViewBox() {
  const xs = [], ys = [];
  MODEL.plates.forEach((p) => p.points.forEach(([x, y]) => { xs.push(x); ys.push(y); }));
  MODEL.nodes.forEach((n) => { xs.push(n.pos[0]); ys.push(n.pos[1] + 50); });   // 노드 아래 이름·IP 자리
  MODEL.sites.forEach((st) => { xs.push(st.at[0], st.at[0] + 220); ys.push(st.at[1] - 20); });
  const x0 = Math.min(...xs) - 30, y0 = Math.min(...ys) - 30, x1 = Math.max(...xs) + 60, y1 = Math.max(...ys) + 20;
  return `${x0} ${y0} ${x1 - x0} ${y1 - y0}`;
}

// WAN 링크: core가 낀 링크, 또는 edge가 끼지 않은 reg 링크
function isWanLink(l) {
  const ends = l.a + l.b;
  return /core/.test(ends) || (/reg/.test(ends) && !/edge/.test(ends));
}

const fmtLength = (m) => (m >= 1000 ? m / 1000 + " km" : m + " m");

function drawNode(n) {
  const g = svg("g", { class: "node", transform: `translate(${n.pos[0]},${n.pos[1]})`, "data-id": n.id });
  drawIcon(g, n);
  g.append(svgText({ y: 34, "text-anchor": "middle", class: "nlabel" }, n.label || n.id));
  if (n.ip && isEndHost(n)) {
    const cls = "nip" + (n.realization === "docker" ? " docker" : "");
    g.append(svgText({ y: 48, "text-anchor": "middle", class: cls }, n.ip));
  }
  g.onclick = () => showNode(n.id);
  return g;
}

function drawTopology() {
  const s = $("#topo");
  s.innerHTML = "";
  s.setAttribute("viewBox", topologyViewBox());
  const gPlates = svg("g"), gLinks = svg("g"), gNodes = svg("g");
  s.append(gPlates, gLinks, svg("g", { id: "comets" }), gNodes);
  for (const p of MODEL.plates) {
    const points = p.points.map((q) => q.join(",")).join(" ");
    gPlates.append(
      svg("polygon", { points, fill: p.fill, stroke: p.stroke, "fill-opacity": 0.7, class: "plate" }),
      svgText({ x: p.label_at[0] + 8, y: p.label_at[1] - 6, fill: p.stroke, class: "plate-label" }, p.label));
  }
  for (const st of MODEL.sites) gPlates.append(svgText({ x: st.at[0], y: st.at[1], class: "site-label" }, st.text));
  for (const l of MODEL.links) {
    const a = NODES[l.a].pos, b = NODES[l.b].pos;
    const line = svg("line", { x1: a[0], y1: a[1], x2: b[0], y2: b[1], class: "link" + (isWanLink(l) ? " wan" : "") });
    const title = svg("title");
    title.textContent = `${l.id} · ${l.a} — ${l.b} · ${l.channel} · ${fmtLength(l.length_m)}`;
    line.append(title);
    gLinks.append(line);
    LINK_EL[l.id] = line;
  }
  for (const n of MODEL.nodes) gNodes.append(drawNode(n));
}

// 링크 강조와 이동하는 점
const comets = [];
const REDUCED_MOTION = matchMedia("(prefers-reduced-motion: reduce)").matches;

// 출발 노드에서 경로 링크를 차례로 따라간 노드 좌표들. 따라갈 수 없으면 null
function pathPoints(pkt) {
  if (!NODES[pkt.src]) return null;
  const pts = [NODES[pkt.src].pos];
  let cur = pkt.src;
  for (const id of pkt.path) {
    const l = LINKS[id];
    if (!l) return null;
    cur = l.a === cur ? l.b : l.a;
    if (!NODES[cur] || !NODES[cur].pos) return null;
    pts.push(NODES[cur].pos);
  }
  if (pts.length < 2 || pts.some((q) => !q)) return null;
  return pts;
}

function flash(pkt) {
  if (!pkt.path || !pkt.path.length) return;
  const color = COLORS[pkt.proto] || COLORS.other;
  for (const id of pkt.path) {
    const line = LINK_EL[id];
    if (!line) continue;
    line.style.stroke = color;
    line.style.strokeWidth = 5;
    clearTimeout(line.flashTimer);
    line.flashTimer = setTimeout(() => {
      line.style.stroke = "";
      line.style.strokeWidth = "";
    }, FLASH_MS);
  }
  if (comets.length > MAX_COMETS || REDUCED_MOTION) return;   // 움직임 줄이기 설정이면 링크 색만 바꾼다
  const pts = pathPoints(pkt);
  if (!pts) return;
  const dot = svg("circle", { r: 5, fill: color, stroke: "#fff", "stroke-width": 1.5 });
  document.getElementById("comets").append(dot);
  comets.push({ dot, pts, t0: performance.now(), dur: HOP_MS * pkt.path.length });
}

function animate(now) {
  for (let i = comets.length - 1; i >= 0; i--) {
    const c = comets[i];
    const k = Math.max(0, Math.min(1, (now - c.t0) / c.dur));   // rAF 시각이 t0보다 조금 이를 수 있다
    const seg = k * (c.pts.length - 1);
    const j = Math.min(c.pts.length - 2, Math.floor(seg));
    const f = seg - j;
    const a = c.pts[j], b = c.pts[j + 1];
    c.dot.setAttribute("cx", a[0] + (b[0] - a[0]) * f);
    c.dot.setAttribute("cy", a[1] + (b[1] - a[1]) * f);
    if (k >= 1) {
      c.dot.remove();
      comets.splice(i, 1);
    }
  }
  requestAnimationFrame(animate);
}

function openShellTab(node) {
  openShell(node);
  tab("shells");
}

function showNodePackets(node) {
  $("#f-node").value = node;
  renderPackets();
  tab("packets");
}

function nodeFlowLine(f) {
  const deny = f.expect === "deny" ? " (차단 기대)" : "";
  return el("div", { class: "fl" },
    el("span", { class: "flowtag" }, f.id),
    ` → ${L(f.dst)}:${f.port}${deny} `,
    el("button", { onclick: () => runFlow(f.id) }, "실행"));
}

function showNode(id) {
  const n = NODES[id];
  document.querySelectorAll(".node").forEach((g) => g.classList.toggle("sel", g.dataset.id === id));
  const out = MODEL.flows.filter((f) => f.src === id), inc = MODEL.flows.filter((f) => f.dst === id);
  const where = n.realization === "docker" ? " · 실제 Docker 컨테이너" : " · INET 시뮬레이션";
  const kv = [["IP", n.ip], ["MAC", n.mac], ["게이트웨이", n.gateway], ["TAP", n.tap]];
  const card = $("#node-card");
  card.innerHTML = "";
  card.append(
    el("button", { class: "close", onclick: () => card.classList.add("hidden") }, "×"),
    el("h4", {}, L(id)),
    el("div", { class: "muted mono" }, id),
    el("div", { class: "muted" }, `${ZONE(n.zone)}${where}`),
    ...(n.function ? [el("div", { class: "muted" }, n.function)] : []),
    el("div", { class: "kv" }, ...kv.flatMap(([k, v]) => [el("span", {}, k), el("span", {}, v || "–")])),
  );
  if (out.length) card.append(el("div", { class: "muted" }, "시작하는 흐름"), ...out.map(nodeFlowLine));
  if (inc.length) {
    const sources = inc.map((f) => `${f.id}←${L(f.src)}`).join(", ");
    card.append(el("div", { class: "muted", style: "margin-top:6px" }, "들어오는 흐름: " + sources));
  }
  const btns = el("div", { class: "btns" });
  if (n.realization === "docker") {
    btns.append(el("button", { class: "primary", onclick: () => openShellTab(id) }, "셸 열기"));
  }
  btns.append(el("button", { onclick: () => showNodePackets(id) }, "이 노드 패킷만"));
  card.append(btns);
  card.classList.remove("hidden");
}

// ------------------------------------------------------------------ 패킷
// 종류 거르개의 값: OT·우주 프로토콜은 하나로 묶고, 그 밖의 IP는 "TCP 제어"와 함께 거른다
function filterKey(proto) {
  if (OT_PROTOS.has(proto)) return "ot";
  if (proto === "other") return "tcp";
  return proto;
}

function matches(p) {
  const site = $("#f-site").value, node = $("#f-node").value, text = $("#f-text").value.trim().toLowerCase();
  const protos = new Set([...document.querySelectorAll(".f-proto:checked")].map((c) => c.value));
  if (!protos.has(filterKey(p.proto))) return false;
  if (site && !p.sites.includes(site)) return false;
  if (node && p.src !== node && p.dst !== node) return false;
  if (text && !`${p.flow || ""} ${p.info} ${p.src} ${p.dst} ${L(p.src)} ${L(p.dst)}`.toLowerCase().includes(text)) {
    return false;
  }
  return true;
}

function packetRow(p) {
  const tr = el("tr", { "data-id": p.id, onclick: () => showPacket(p.id), class: p.proto === "drop" ? "drop" : "" },
    el("td", {}, String(p.id)),
    el("td", {}, p.t.toFixed(3)),
    el("td", { title: p.sites.join(", ") }, p.sites.map(SITE).join(", ")),
    el("td", { title: `${p.src || "?"} → ${p.dst || "?"}` }, `${L(p.src)} → ${L(p.dst)}`),
    el("td", {}, el("span", { class: `badge ${p.proto}` }, PROTO_LABEL[p.proto] || p.proto)),
    el("td", { class: "flowtag" }, p.flow || ""),
    el("td", { title: p.info }, p.info));
  if (p.id === selectedPkt) tr.classList.add("sel");
  return tr;
}

function renderPackets() {
  const body = $("#pkt-body");
  body.innerHTML = "";
  for (const p of packets.filter(matches).slice(-MAX_ROWS)) body.append(packetRow(p));
  stickBottom();
}

function stickBottom() {
  const wrap = $("#pkt-wrap");
  if (!paused) wrap.scrollTop = wrap.scrollHeight;
}

function addPacket(p) {
  packets.push(p);
  if (packets.length > MAX_PACKETS) packets.splice(0, PACKET_TRIM);
  flash(p);
  if (paused || !matches(p)) return;
  const body = $("#pkt-body");
  body.append(packetRow(p));
  while (body.children.length > MAX_ROWS) body.firstChild.remove();
  stickBottom();
}

function packetHeadline(p) {
  const parts = [`#${p.id}`, `시뮬레이션 시각 ${p.t.toFixed(6)} s`, `${L(p.src)} → ${L(p.dst)}`,
    `관측점 ${p.sites.map(SITE).join(", ")}`];
  if (p.len) parts.push(`${p.len} B`);
  if (p.flow) parts.push(`흐름 ${p.flow}`);
  return parts.join(" · ");
}

async function showPacket(id) {
  selectedPkt = id;
  document.querySelectorAll("#pkt-body tr").forEach((tr) => tr.classList.toggle("sel", +tr.dataset.id === id));
  const d = await api(`/api/packet/${id}`);
  const box = $("#pkt-detail");
  box.innerHTML = "";
  if (d.error) {
    box.append(el("div", { class: "muted" }, d.error));
    return;
  }
  const p = packets.find((x) => x.id === id);
  if (p) box.append(el("div", { class: "muted" }, packetHeadline(p)));
  for (const layer of d.layers) {
    const rows = layer.fields.map(([k, v]) => el("tr", {}, el("td", {}, k), el("td", {}, v)));
    box.append(el("details", { open: "" }, el("summary", {}, layer.name), el("table", {}, ...rows)));
  }
  box.append(el("pre", {}, d.hex.join("\n")));
}

// ------------------------------------------------------------------ 흐름
// 결과 칸: 차단 흐름은 막혔는지, 허용 흐름은 성공했는지를 보인다
function flowResultText(f, r) {
  if (!r) return "–";
  const pass = r.status === "PASS";
  if (f.expect === "deny") return pass ? `차단됨 ✓ ${r.at}` : `뚫림 ✗ ${r.at}`;
  return `${pass ? "성공 ✓" : "실패 ✗"} ${r.at}`;
}

function renderFlows() {
  const body = $("#flow-body");
  body.innerHTML = "";
  for (const f of MODEL.flows) {
    const r = flowResults[f.id];
    body.append(el("tr", { title: f.desc || "" },
      el("td", { class: "flowtag" }, f.id),
      el("td", { title: `${f.src} → ${f.dst}` }, `${L(f.src)} → ${L(f.dst)}`),
      el("td", { class: "mono" }, String(f.port)),
      el("td", {}, el("span", { class: `expect ${f.expect}` }, f.expect === "deny" ? "차단" : "허용")),
      el("td", {}, f.cross_site ? "사이트 간" : "사이트 안"),
      el("td", { class: `res ${r ? r.status : ""}`, title: r ? r.output : "" }, flowResultText(f, r)),
      el("td", { class: "mono" }, r ? `${r.seconds}s` : ""),
      el("td", {}, el("button", { onclick: () => runFlow(f.id) }, "실행"))));
  }
}

async function runFlow(id) {
  flowResults[id] = await api(`/api/flow/${id}`, { method: "POST" });
  renderFlows();
}

async function runAllFlows() {
  const btn = $("#btn-all");
  btn.disabled = true;
  btn.textContent = "판정 중…";
  const r = await api("/api/flows/all", { method: "POST" });
  r.results.forEach((x) => (flowResults[x.id] = x));
  btn.disabled = false;
  btn.textContent = `흐름 ${r.passed}/${r.total} 통과`;
  renderFlows();
  tab("flows");
}

async function toggleLoop() {
  const running = $("#btn-loop").textContent.includes("정지");
  const interval = +$("#loop-int").value || 1.5;
  await api(`/api/loop/${running ? "stop" : "start"}`, { method: "POST", body: JSON.stringify({ interval }) });
  poll();
}

// ------------------------------------------------------------------ 셸
const shells = {};   // 노드 ID → { term, ws, box, btn, fit }

function openShell(node) {
  if (shells[node]) {
    activateShell(node);
    return;
  }
  const area = $("#shell-area");
  if (area.querySelector(".pad")) area.innerHTML = "";   // 첫 셸을 열면 안내문을 지운다
  const box = el("div", { class: "term" });
  area.append(box);
  const term = new Terminal({
    fontFamily: "Cascadia Mono, D2Coding, Consolas, monospace", fontSize: 13, cursorBlink: true,
    theme: { background: "#0d1117", foreground: "#e6edf3" }, scrollback: 5000,
  });
  const fit = new FitAddon.FitAddon();
  term.loadAddon(fit);
  term.open(box);
  const ws = new WebSocket(wsUrl(`/ws/shell/${node}`));
  ws.binaryType = "arraybuffer";
  const send = (msg) => {
    if (ws.readyState === WebSocket.OPEN) ws.send(JSON.stringify(msg));
  };
  ws.onmessage = (e) => term.write(new Uint8Array(e.data));
  ws.onclose = () => term.write("\r\n\x1b[90m[셸 연결이 끊겼다]\x1b[0m\r\n");
  term.onData((d) => send({ type: "input", data: d }));
  const resize = () => {
    try {
      fit.fit();
    } catch (_) { /* 크기를 잴 수 없으면 그대로 둔다 */ }
    send({ type: "resize", cols: term.cols, rows: term.rows });
  };
  ws.onopen = resize;
  new ResizeObserver(resize).observe(box);
  const closeBtn = el("span", { class: "x", onclick: (e) => { e.stopPropagation(); closeShell(node); } }, "×");
  const btn = el("button", { onclick: () => activateShell(node), title: node }, L(node), closeBtn);
  $("#shell-tabs").append(btn);
  shells[node] = { term, ws, box, btn, fit };
  activateShell(node);
}

function activateShell(node) {
  for (const [k, s] of Object.entries(shells)) {
    s.box.classList.toggle("active", k === node);
    s.btn.classList.toggle("active", k === node);
  }
  // 터미널이 화면에 보이게 된 뒤에 크기를 맞춘다
  setTimeout(() => {
    try {
      shells[node].fit.fit();
      shells[node].term.focus();
    } catch (_) { /* 그사이 닫힌 셸이면 할 일이 없다 */ }
  }, 30);
}

function closeShell(node) {
  const s = shells[node];
  if (!s) return;
  s.ws.close();
  s.term.dispose();
  s.box.remove();
  s.btn.remove();
  delete shells[node];
  const rest = Object.keys(shells);
  if (rest.length) activateShell(rest[0]);
}

// ------------------------------------------------------------------ 상태·Wireshark
function renderNodes(status) {
  const body = $("#nodes-body");
  body.innerHTML = "";
  for (const n of MODEL.nodes.filter((x) => x.realization === "docker")) {
    const st = status ? status.containers[n.id] || "" : "";
    const wired = status ? status.wired[n.id] : false;
    body.append(el("tr", {},
      el("td", { title: n.id }, L(n.id)),
      el("td", {}, ZONE(n.zone)),
      el("td", { class: "mono" }, n.ip || ""),
      el("td", {}, `${st.split(" ")[0] || "–"}${wired ? " · INET 연결" : " · 연결 없음"}`),
      el("td", {},
        el("button", { onclick: () => openNodeDetail(n.id) }, "트래픽"),
        el("button", { onclick: () => openShellTab(n.id) }, "셸"),
        el("button", { onclick: () => showNodePackets(n.id) }, "패킷"))));
  }
}

// ------------------------------------------------------------------ 노드 상세(컨테이너별 트래픽)
// 콘솔이 관측점 pcap에서 본 패킷을 노드별로 센 것(/api/node). 같은 패킷은 한 번만 센다
let NODE_DETAIL = null;   // 열려 있는 노드 ID

function fmtBytes(b) {
  if (b >= 1048576) return `${(b / 1048576).toFixed(1)} MB`;
  if (b >= 1024) return `${(b / 1024).toFixed(1)} KB`;
  return `${b} B`;
}
const fmtCount = (n) => n.toLocaleString("ko-KR");

function trafficCell(c) {
  return c ? `${fmtCount(c[0])}개 (${fmtBytes(c[1])})` : "–";
}

function renderNodeDetail(d) {
  const n = NODES[d.node];
  const box = $("#node-detail");
  const protos = [...new Set([...Object.keys(d.sent), ...Object.keys(d.recv)])].sort();
  const trafficRows = protos.map((p) => el("tr", {},
    el("td", {}, el("span", { class: `badge ${p}` }, PROTO_LABEL[p] || p)),
    el("td", { class: "num" }, trafficCell(d.sent[p])),
    el("td", { class: "num" }, trafficCell(d.recv[p]))));
  const most = Math.max(1, ...d.peers.map((x) => x.sent + x.recv));
  const peerRows = d.peers.map((x) => el("li", {},
    el("span", { class: "peer-name", title: NODES[x.node] ? x.node : "모델 밖 주소" },
      L(x.node), NODES[x.node] ? "" : el("i", { class: "peer-outside" }, " (모델 밖)")),
    el("span", { class: "peer-bar" },
      el("i", { class: "sent", style: `width:${(100 * x.sent) / most}%` }),
      el("i", { class: "recv", style: `width:${(100 * x.recv) / most}%` })),
    el("span", { class: "num muted" }, `보냄 ${fmtCount(x.sent)} 받음 ${fmtCount(x.recv)}`)));
  const flowRows = d.flows.map((f) => {
    const out = f.src === d.node;
    const r = f.result;
    return el("tr", {},
      el("td", {}, el("span", { class: "flowtag" }, f.id)),
      el("td", {}, out ? `→ ${L(f.dst)}` : `← ${L(f.src)}`),
      el("td", { class: "mono" }, f.port),
      el("td", {}, el("span", { class: `expect ${f.expect}` }, f.expect === "allow" ? "허용" : "차단")),
      el("td", {}, r ? el("span", { class: `res ${r.status}` }, r.status) : el("span", { class: "muted" }, "판정 전")));
  });
  const span = d.first_t === null ? "아직 본 패킷이 없다" : `시뮬레이션 ${d.first_t.toFixed(0)}–${d.last_t.toFixed(0)} s에 본 것`;
  box.replaceChildren(
    el("header", {},
      el("div", {},
        el("h4", {}, L(d.node)),
        el("div", { class: "muted" }, `${n ? ZONE(n.zone) : ""}  `, el("span", { class: "mono" }, n && n.ip ? n.ip : ""))),
      el("div", { class: "btns" },
        el("button", { onclick: () => openShellTab(d.node) }, "셸 열기"),
        el("button", { onclick: () => showNodePackets(d.node) }, "이 노드 패킷"),
        el("button", { onclick: closeNodeDetail, "aria-label": "트래픽 상세 닫기" }, "닫기"))),
    el("p", { class: "muted detail-span" }, span),
    protos.length
      ? el("table", { class: "status-table traffic" },
        el("thead", {}, el("tr", {}, el("th", {}, "종류"), el("th", {}, "보냄"), el("th", {}, "받음"))),
        el("tbody", {}, ...trafficRows))
      : el("p", { class: "muted" }, "관측점 pcap에 이 노드의 패킷이 아직 없다. 시뮬레이션을 시작하거나 흐름을 실행한다."),
    ...(peerRows.length ? [el("h5", {}, "주고받은 상대"), el("ul", { class: "peers" }, ...peerRows)] : []),
    ...(flowRows.length ? [el("h5", {}, "이 노드가 낀 정책 흐름"),
      el("table", { class: "status-table" }, el("tbody", {}, ...flowRows))] : []));
}

async function refreshNodeDetail() {
  if (!NODE_DETAIL) return;
  const d = await api(`/api/node/${encodeURIComponent(NODE_DETAIL)}`);
  if (d.node === NODE_DETAIL) renderNodeDetail(d);
}

function openNodeDetail(node) {
  NODE_DETAIL = node;
  $("#node-detail").classList.remove("hidden");
  tab("nodes");
  refreshNodeDetail();
}

function closeNodeDetail() {
  NODE_DETAIL = null;
  $("#node-detail").classList.add("hidden");
}

function setChip(sel, text, cls) {
  const chip = $(sel);
  chip.textContent = text;
  chip.className = "chip " + (cls || "");
}

function renderChips(s) {
  const total = Object.keys(s.containers).length;
  const up = Object.values(s.containers).filter((v) => v.startsWith("Up")).length;
  const wired = Object.values(s.wired).filter(Boolean).length;
  setChip("#chip-sim", s.sim ? `시뮬레이션 ${s.sim}` : "시뮬레이션 정지", s.sim ? "ok" : "bad");
  setChip("#chip-cont", `컨테이너 ${up}/${total}`, up === total ? "ok" : "warn");
  setChip("#chip-wire", `INET 연결 ${wired}/${total}`, wired === total ? "ok" : "bad");
  setChip("#chip-pkts", `패킷 ${s.packets}`, "");
  const drops = Object.values(s.drops || {}).reduce((a, b) => a + b, 0);
  setChip("#chip-drops", `방화벽 차단 ${drops}`, drops ? "drop" : "");
  const loop = s.loop;
  setChip("#chip-loop", loop.running ? `연속 트래픽 ${loop.ok}✓ ${loop.fail}✗` : "연속 트래픽 꺼짐", loop.running ? "ok" : "");
}

function renderStatusTable(s) {
  const body = $("#status-body");
  body.innerHTML = "";
  for (const [n, st] of Object.entries(s.containers)) {
    body.append(el("tr", {},
      el("td", { title: n }, L(n)),
      el("td", {}, st),
      el("td", {}, s.wired[n] ? "✓ tc 연결" : "✗ 없음"),
      el("td", { class: "mono" }, NODES[n] ? NODES[n].ip : "")));
  }
}

const runText = (run) => (run ? `실행 ${run}` : "실행 없음");

function dropSummary(drops) {
  const entries = Object.entries(drops || {});
  if (!entries.length) return "차단 없음";
  return entries.map(([k, v]) => `${L(k)} ${v}건`).join(" · ");
}

async function poll() {
  try {
    const s = await api("/api/status");
    renderChips(s);
    $("#btn-loop").textContent = s.loop.running ? "연속 트래픽 정지" : "연속 트래픽 시작";
    $("#run").textContent = runText(s.run);
    Object.assign(flowResults, s.flow_results);
    renderStatusTable(s);
    renderNodes(s);
    refreshNodeDetail();
    const sizes = Object.entries(s.pcaps).map(([k, v]) => `${MODEL.pcaps[k]} ${(v / 1024).toFixed(1)} KB`);
    $("#pcap-sizes").textContent = sizes.join(" · ");
    $("#drop-sizes").textContent = dropSummary(s.drops);
  } catch (e) {
    setChip("#chip-sim", "서버 연결 끊김", "bad");
  }
}

function setupWireshark() {
  const dl = $("#dl-links");
  for (const [k, label] of Object.entries(MODEL.pcaps)) {
    dl.append(el("a", { href: withToken(`/pcap/${k}.pcap`), download: "" }, `${label}.pcap`));
  }
  dl.append(el("a", { href: withToken("/pcap/all.pcap"), download: "" }, "전체 합침.pcap"));
  // PowerShell 명령: curl.exe로 받은 실시간 pcap을 Wireshark 표준 입력으로 넘긴다
  const wireshark = '& "C:\\Program Files\\Wireshark\\Wireshark.exe" -k -i -';
  const box = $("#live-cmds");
  for (const [k, label] of Object.entries(MODEL.pcaps)) {
    const cmd = `curl.exe -sN "http://localhost:${location.port}/pcap/${k}/live?token=${TOKEN}" | ${wireshark}`;
    const copy = el("button", { onclick: () => navigator.clipboard.writeText(cmd) }, "복사");
    box.append(el("div", { class: "muted" }, label), el("div", { class: "cmd" }, el("code", {}, cmd), copy));
  }
}

function tab(name) {
  document.querySelectorAll(".tabs button").forEach((b) => b.classList.toggle("active", b.dataset.tab === name));
  document.querySelectorAll(".tab").forEach((t) => t.classList.toggle("active", t.id === `tab-${name}`));
  if (name === "flows") renderFlows();
  if (name === "nos3") pollNos3();
  if (name === "shells") {
    for (const [k, s] of Object.entries(shells)) {
      if (s.box.classList.contains("active")) activateShell(k);
    }
  }
}

// ------------------------------------------------------------------ 우주 구간(앙각 띠)
// 서버(/api/space)는 컨테이너 FDS와 같은 궤도 식으로 계산한 앙각 표본과 패스를 준다. 시각은 받은 순간 기준 상대 초다.
// 5초마다 받고, 그사이에는 받은 뒤 흐른 시간만큼 "지금" 선과 남은 시간을 옮긴다
let SPACE = null;    // 마지막으로 받은 /api/space(시나리오가 없으면 null)
let spaceAt = 0;     // 받은 순간의 performance.now()
let spaceWall = 0;   // 받은 순간의 벽시계(Date.now())

const PASS_MARGIN_S = 240;    // 패스 앞뒤로 더 그리는 시간(4분)
const APPROACH_S = 20 * 60;   // 이 안에 뜰 패스는 지금부터 그려 다가오는 모습을 보인다
const TRACK_H = 68;           // 띠 높이(app.css .pass-track과 같다)
const PEAK_CLEAR_PX = 24;     // 최고 앙각 글자가 "지금" 선과 이보다 가까우면 선 오른쪽에 둔다
const TIME_CLEAR_PX = 56;     // AOS·LOS 글자가 "지금" 글자와 이만큼 안이면 뺀다
const EDGE_PX = 50;           // 띠 끝에서 이보다 가까운 글자는 안쪽으로 붙인다
const NOS3_OFFSET_OK_S = 0.1; // NOS3 시각 차가 이보다 작으면 정상

const pad2 = (n) => String(n).padStart(2, "0");

function fmtDur(sec) {
  const s = Math.max(0, Math.round(sec)), h = Math.floor(s / 3600), m = Math.floor((s % 3600) / 60);
  return h ? `${h}:${pad2(m)}:${pad2(s % 60)}` : `${m}:${pad2(s % 60)}`;
}

function elevationAt(t) {   // 표본 사이는 직선으로 잇는다
  const tr = SPACE.track;
  for (let i = 1; i < tr.length; i++) {
    if (tr[i][0] >= t) {
      const [ta, ea] = tr[i - 1], [tb, eb] = tr[i];
      return ea + ((eb - ea) * (t - ta)) / (tb - ta);
    }
  }
  return tr[tr.length - 1][1];
}

async function pollSpace() {
  try {
    const s = await api("/api/space");
    SPACE = s.available ? s : null;
    spaceAt = performance.now();
    spaceWall = Date.now();
  } catch (e) {
    SPACE = null;
  }
  $("#pass").classList.toggle("hidden", !SPACE);
  renderSpace();
}

function renderSpace() {
  if (!SPACE) return;
  const dt = (performance.now() - spaceAt) / 1000;
  const cur = SPACE.passes.find((p) => p.aos <= dt && dt < p.los);
  const next = SPACE.passes.find((p) => p.aos > dt);
  const elNow = elevationAt(dt).toFixed(1);
  let state, big, geo;
  if (cur) {
    state = "패스 중, 지평선 아래로 지기까지";
    big = fmtDur(cur.los - dt);
    geo = [`앙각 ${elNow}°`, `방위 ${SPACE.az.toFixed(0)}°`, `거리 ${SPACE.range_km} km`];
  } else if (next) {
    state = "다음 패스까지";
    big = fmtDur(next.aos - dt);
    geo = [`최고 앙각 ${next.max_el}°`, `지금 ${elNow}°`];
  } else {
    // 실행 시작(Qtenv ▶▶) 때 INET이 epoch를 패스 직전(pass_offset_s)으로 다시 정한다
    state = "앞으로 3시간 안에 패스가 없다";
    big = "–";
    geo = [`지금 앙각 ${elNow}°`, "시뮬레이션을 시작하면 패스 직전부터 돈다"];
  }
  $("#pass").classList.toggle("live", !!cur);
  $("#pass-state").textContent = state;
  $("#pass-big").textContent = big;
  $("#pass-geo").replaceChildren(...geo.map((g) => el("span", {}, g)));
  $("#pass-geo").title = `${SPACE.site} · 차폐각 ${SPACE.mask}° · 고도 ${SPACE.orbit.altitude_km} km`;
  drawTrack(dt);
  renderNos3(SPACE.nos3);
}

// 그릴 구간: 지금 패스나 다음 패스 하나를 크게(앞뒤 4분). 20분 안에 뜨면 다가오는 모습도 넣는다.
// 3시간 안에 패스가 없으면 전체 창(30분 전 ~ 3시간 뒤)을 그린다
function trackWindow(dt) {
  const focus = SPACE.passes.find((p) => p.los > dt);
  if (!focus) return { t0: SPACE.window[0], t1: SPACE.window[1], focus: null };
  let t0 = Math.max(SPACE.window[0], focus.aos - PASS_MARGIN_S);
  const t1 = Math.min(SPACE.window[1], focus.los + PASS_MARGIN_S);
  if (dt < t0 && t0 - dt <= APPROACH_S) t0 = dt - 30;
  return { t0, t1, focus };
}

function clock(t) {   // 상대 초 → 이 브라우저의 벽시계 시각
  const d = new Date(spaceWall + t * 1000);
  return `${pad2(d.getHours())}:${pad2(d.getMinutes())}:${pad2(d.getSeconds())}`;
}

function drawTrack(dt) {
  const box = $("#pass-track");
  const W = Math.max(240, box.clientWidth), H = TRACK_H, top = 13, base = H - 15;   // base 아래는 시각 글자 자리
  const { t0, t1, focus } = trackWindow(dt);
  const X = (t) => ((t - t0) / (t1 - t0)) * W;
  const Y = (e) => base - (Math.max(0, e) / 90) * (base - top);
  const pts = (list) => list.map(([t, e]) => `${X(t).toFixed(1)},${Y(e).toFixed(1)}`).join(" ");
  const label = (x, y, text, attrs = {}) => svgText({ x, y, ...attrs }, text);
  const seen = SPACE.track.filter(([t]) => t >= t0 && t <= t1);
  const xn = X(dt), nowIn = dt >= t0 && dt <= t1;
  box.setAttribute("viewBox", `0 0 ${W} ${H}`);
  const kids = [svg("line", { class: "base", x1: 0, x2: W, y1: base, y2: base })];
  const labels = [];
  for (const p of SPACE.passes.filter((q) => q.los > t0 && q.aos < t1)) {   // 지평선(차폐각) 위 구간을 채운다
    const inside = seen.filter(([t]) => t > p.aos && t < p.los);
    const peak = inside.reduce((a, b) => (b[1] > a[1] ? b : a), [p.aos, SPACE.mask]);
    const outline = pts([[p.aos, SPACE.mask], ...inside, [p.los, SPACE.mask]]);
    kids.push(svg("polygon", { class: "fill", points: `${X(p.aos)},${base} ${outline} ${X(p.los)},${base}` }));
    const peakNearNow = nowIn && Math.abs(X(peak[0]) - xn) < PEAK_CLEAR_PX;   // "지금" 선과 겹치면 선 오른쪽에 둔다
    labels.push(label(peakNearNow ? xn + 6 : X(peak[0]), Y(peak[1]) - 4, `${p.max_el}°`,
      { class: "peak", "text-anchor": peakNearNow ? "start" : "middle" }));
    if (p === focus) {   // 뜨고 지는 벽시계 시각. "지금" 글자와 겹치면 뺀다
      const xAos = X(p.aos), xLos = X(p.los);
      if (!nowIn || Math.abs(xAos - xn) > TIME_CLEAR_PX) {
        labels.push(label(Math.max(0, xAos), H - 2, `AOS ${clock(p.aos)}`,
          { "text-anchor": xAos < EDGE_PX ? "start" : "middle" }));
      }
      if (!nowIn || Math.abs(xLos - xn) > TIME_CLEAR_PX) {
        labels.push(label(Math.min(W, xLos), H - 2, `LOS ${clock(p.los)}`,
          { "text-anchor": xLos > W - EDGE_PX ? "end" : "middle" }));
      }
    }
  }
  kids.push(svg("line", { class: "mask", x1: 0, x2: W, y1: Y(SPACE.mask), y2: Y(SPACE.mask) }));
  kids.push(svg("polyline", { class: "line", points: pts(seen) }));
  if (nowIn) {   // 지난 시간은 흐리게
    kids.push(svg("rect", { class: "past", x: 0, y: 0, width: Math.max(0, xn), height: base }));
  }
  if (!focus) {   // 전체 창: 한 시간마다 눈금 글자
    for (let h = 1; h * 3600 < t1; h++) labels.push(label(X(h * 3600), H - 2, `+${h}시간`, { "text-anchor": "middle" }));
    labels.push(label(2, H - 2, "30분 전"));
  }
  kids.push(...labels);
  if (nowIn) {
    kids.push(svg("line", { class: "now", x1: xn, x2: xn, y1: top - 8, y2: base }));
    kids.push(label(xn, H - 2, "지금", { "text-anchor": "middle" }));
    kids.push(svg("circle", { class: "sat", cx: xn, cy: Y(elevationAt(dt)), r: 4 }));
  }
  box.replaceChildren(...kids);
}

function renderNos3(n) {
  const dl = $("#pass-nos3");
  if (!n) {
    dl.replaceChildren();
    return;
  }
  const pair = (k, v, cls) => [el("dt", {}, k), el("dd", { class: cls }, v)];
  let orbit = "맞춤", orbitCls = "ok";
  if (!n.synced_epoch) {
    orbit = n.follow ? "다시 맞추는 중" : "어긋남";
    orbitCls = "warn";
  }
  const hasOffset = typeof n.offset === "number";
  let offset = "–";
  if (hasOffset) offset = `${n.offset >= 0 ? "+" : ""}${n.offset.toFixed(3)} s`;
  dl.replaceChildren(
    ...pair("NOS3 시각 차", offset, hasOffset && Math.abs(n.offset) < NOS3_OFFSET_OK_S ? "ok" : "warn"),
    ...pair("42 궤도", orbit, orbitCls),
    ...pair("따라가기", n.follow ? "켜짐" : "꺼짐", n.follow ? "ok" : "warn"));
  dl.title = "NOS3 시각 차: NOS3 시각 − 벽시계. 42 궤도: 지금 시나리오 epoch에 맞춰 42를 띄웠는지. 따라가기: nos3.sh follow";
}

// ------------------------------------------------------------------ 시작
// localStorage가 막혀 있으면(사생활 보호 모드 등) 기억하지 않고 넘어간다
function loadPref(key) {
  try {
    return localStorage.getItem(key);
  } catch (_) {
    return null;
  }
}

function savePref(key, value) {
  try {
    localStorage.setItem(key, value);
  } catch (_) { /* 기억하지 못해도 화면은 같다 */ }
}

// 기본은 패널 모드(Qtenv 옆). 토폴로지 버튼이나 ?view=full로 브라우저 토폴로지를 켠다
function setupTopoToggle() {
  const setTopo = (on) => {
    document.body.classList.toggle("panel-mode", !on);
    $("#btn-topo").classList.toggle("on", on);
    savePref("dt_topo", on ? "1" : "0");
  };
  setTopo(new URLSearchParams(location.search).get("view") === "full" || loadPref("dt_topo") === "1");
  $("#btn-topo").onclick = () => setTopo(document.body.classList.contains("panel-mode"));
}

function fillSelects() {
  for (const [k, label] of Object.entries(MODEL.pcaps)) $("#f-site").append(el("option", { value: k }, label));
  for (const n of MODEL.nodes.filter(isEndHost)) {
    $("#f-node").append(el("option", { value: n.id }, L(n.id)));
    if (n.realization === "docker") $("#shell-node").append(el("option", { value: n.id }, `${L(n.id)} (${n.id})`));
  }
}

async function startSim(ui) {
  const r = await api("/api/sim/start", { method: "POST", body: JSON.stringify({ ui }) });
  if (r.error) alert(r.error);
}

function bindControls() {
  ["#f-site", "#f-node", "#f-text"].forEach((s) => $(s).addEventListener("input", renderPackets));
  document.querySelectorAll(".f-proto").forEach((c) => c.addEventListener("change", renderPackets));
  $("#btn-pause").onclick = () => {
    paused = !paused;
    $("#btn-pause").textContent = paused ? "다시 보기" : "일시정지";
    if (!paused) renderPackets();
  };
  $("#btn-clear").onclick = () => {
    packets = [];
    renderPackets();
  };
  $("#btn-shell").onclick = () => openShell($("#shell-node").value);
  $("#btn-all").onclick = runAllFlows;
  $("#btn-loop").onclick = toggleLoop;
  $("#btn-sim-start").onclick = () => startSim("Cmdenv");
  $("#btn-qtenv").onclick = () => startSim("Qtenv");
  $("#btn-sim-stop").onclick = () => {
    if (confirm("시뮬레이션을 멈춘다. 컨테이너 사이 통신이 끊긴다.")) api("/api/sim/stop", { method: "POST" });
  };
}

function connectPackets() {
  const ws = new WebSocket(wsUrl("/ws/packets"));
  ws.onmessage = (e) => {
    const m = JSON.parse(e.data);
    switch (m.type) {
      case "hello":
        packets = m.backlog;
        renderPackets();
        break;
      case "pkt":
        addPacket(m.pkt);
        break;
      case "seen": {   // 이미 목록에 있는 패킷을 다른 관측점에서도 봤다
        const p = packets.find((x) => x.id === m.id);
        if (p && !p.sites.includes(m.site)) p.sites.push(m.site);
        break;
      }
      case "flow":
        flowResults[m.result.id] = m.result;
        if ($("#tab-flows").classList.contains("active")) renderFlows();
        break;
      case "run":
        $("#run").textContent = runText(m.run);
        break;
    }
  };
  ws.onclose = () => setChip("#chip-pkts", "패킷 스트림 끊김", "bad");
}

// ------------------------------------------------------------------ NOS3 연계
// 구간(console.yaml nos3:)마다 관측점에서 센 수. 왼쪽 레일 굵기 = 첫 구간 대비 지난 비율이라, 어디서 잃는지 굵기로 보인다
let NOS3 = null;
const NOS3_ACTION_LABEL = {
  noop: "NOOP 명령 보내기",
  enable_tm: "텔레메트리 켜기",
  cosmos_status: "COSMOS 수신 집계 보기",
  sync: "시각·위치 차 재기",
};
const RATIO_OK = 0.99;     // 앞 구간 대비 이 이상이면 잃지 않은 것으로 본다
const RATIO_WARN = 0.9;
const RAIL_MIN = 0.04;     // 조금이라도 지났으면 레일을 이만큼은 보인다

function fmtAge(sec) {
  if (sec === null || sec === undefined) return "아직 없음";
  if (sec < 2) return "방금";
  if (sec < 120) return `${Math.round(sec)}초 전`;
  if (sec < 7200) return `${Math.round(sec / 60)}분 전`;
  return `${(sec / 3600).toFixed(1)}시간 전`;
}

function ratioClass(r) {
  if (r === null) return "";
  if (r >= RATIO_OK) return "ok";
  if (r >= RATIO_WARN) return "warn";
  return "bad";
}

function renderTrace(list, hops) {
  const first = hops.length ? hops[0].count : 0;
  list.replaceChildren(...hops.map((h, i) => {
    const pass = first ? Math.max(h.count ? RAIL_MIN : 0, Math.min(1, h.count / first)) : 0;
    const meta = [el("span", {}, `${h.rate.toFixed(1)}/s`), el("span", {}, fmtAge(h.age))];
    if (i > 0 && h.ratio !== null) {
      meta.unshift(el("span", { class: `ratio ${ratioClass(h.ratio)}` }, `앞 구간의 ${(100 * h.ratio).toFixed(h.ratio < 0.1 ? 1 : 0)}%`));
    }
    return el("li", { class: `hop${h.count ? "" : " empty"}`, style: `--pass:${pass}` },
      el("span", { class: "rail", "aria-hidden": "true" }),
      el("div", { class: "hop-label" }, h.label,
        el("span", { class: "hop-where" }, `${h.flow} ${MODEL.pcaps[h.site] || h.site}`)),
      el("div", { class: "hop-count" }, fmtCount(h.count)),
      el("div", { class: "hop-meta" }, ...meta));
  }));
}

function traceNotes(n) {
  const notes = [];
  const [sent, received, delivered] = n.down;
  if (received && received.ratio !== null && received.ratio < 0.5) {
    notes.push("위성은 패스 밖에서도 텔레메트리 프레임을 보낸다. 지상국은 위성이 보일 때만 받으므로 이 구간 비율은 낮게 나온다.");
  }
  if (n.downlink.frame_gaps) {
    notes.push(`패스 중 우주 링크에서 잃은 TM 프레임 ${fmtCount(n.downlink.frame_gaps)}개(지상국이 받은 마스터 채널 프레임 수의 건너뜀).`);
  }
  if (delivered && delivered.ratio !== null && delivered.ratio < RATIO_WARN && received && received.count) {
    notes.push("지상국이 받은 프레임보다 COSMOS에 도착한 텔레메트리가 적다. 둘째 IP 조각을 우주 링크에서 잃었거나 CryptoLib에서 넘어가지 못한 것이다.");
  }
  const up = n.up[n.up.length - 1];
  const waiting = n.commands.filter((c) => !c.delivered).length;
  if (up && waiting) notes.push(`위성에 닿지 않은 명령 ${waiting}개: 위성이 지평선 아래였거나 상향 프레임이 링크에서 사라졌다.`);
  $("#trace-notes").replaceChildren(...notes.map((t) => el("li", {}, t)));
}

function renderNos3Sync(n) {
  // NOS3 시각 차·따라가기는 위 우주 구간 띠에 있다. 여기서는 패킷 이름을 어디서 읽는지만 보인다
  const names = n.dictionary.tlm
    ? `패킷 이름은 NOS3 COSMOS 정의에서 읽는다(텔레메트리 ${n.dictionary.tlm}종, 명령 ${n.dictionary.cmd}종).`
    : "NOS3 COSMOS 정의를 찾지 못해 MID만 보인다(NOS3_DIR).";
  $("#nos3-sync").replaceChildren(el("dd", { class: "muted" }, names));
}

function renderNos3Tables(n) {
  $("#nos3-cmds").replaceChildren(...(n.commands.length ? n.commands.map((c) => el("tr", {},
    el("td", { class: "num" }, c.t.toFixed(1)),
    el("td", { title: c.mid }, c.name),
    el("td", { class: "mono small" }, c.params || "–"),
    el("td", {}, c.delivered ? el("span", { class: "res PASS" }, "도달") : el("span", { class: "muted" }, "아직")))) :
    [el("tr", {}, el("td", { colspan: 4, class: "muted" }, "아직 본 명령이 없다. 위 버튼으로 NOOP 명령을 보내 본다."))]));
  $("#nos3-tlm").replaceChildren(...(n.telemetry.length ? n.telemetry.map((r) => el("tr", {},
    el("td", {}, r.name),
    el("td", { class: "mono" }, r.mid),
    el("td", { class: "num" }, fmtCount(r.count)),
    el("td", { class: `num ${r.gaps ? "gap" : ""}` }, r.gaps ? fmtCount(r.gaps) : "0"),
    el("td", { class: "muted" }, `seq ${r.last_seq}, ${fmtAge(r.age)}`))) :
    [el("tr", {}, el("td", { colspan: 5, class: "muted" }, "아직 받은 텔레메트리가 없다. 패스 중에 텔레메트리를 켠다."))]));
}

function setupNos3Actions(actions) {
  const box = $("#nos3-actions");
  if (box.childElementCount) return;
  for (const action of actions) {
    box.append(el("button", { "data-action": action, onclick: () => runNos3Action(action) }, NOS3_ACTION_LABEL[action] || action));
  }
}

async function runNos3Action(action) {
  const btn = document.querySelector(`#nos3-actions [data-action="${action}"]`);
  const label = NOS3_ACTION_LABEL[action] || action;
  btn.disabled = true;
  btn.textContent = "실행 중…";
  const out = $("#nos3-output");
  try {
    const r = await api("/api/nos3/action", { method: "POST", body: JSON.stringify({ action }) });
    const now = new Date();
    out.replaceChildren(
      el("div", { class: `nos3-output-head ${r.ok ? "ok" : "bad"}` },
        `${label}: ${r.ok ? "완료" : "실패"} (${pad2(now.getHours())}:${pad2(now.getMinutes())}:${pad2(now.getSeconds())})`),
      el("pre", {}, r.output || r.error || "(출력 없음)"));
  } catch (e) {
    out.replaceChildren(el("div", { class: "nos3-output-head bad" }, `${label}: 서버에 닿지 못했다`));
  }
  out.classList.remove("hidden");
  btn.disabled = false;
  btn.textContent = label;
  pollNos3();
}

async function pollNos3() {
  try {
    const n = await api("/api/nos3");
    NOS3 = n.available ? n : null;
  } catch (e) {
    return;
  }
  $("#tab-btn-nos3").classList.toggle("hidden", !NOS3);
  if (!NOS3) return;
  setupNos3Actions(NOS3.actions);
  if (!$("#tab-nos3").classList.contains("active")) return;   // 보이지 않으면 그리지 않는다
  renderNos3Sync(NOS3);
  renderTrace($("#trace-up"), NOS3.up);
  renderTrace($("#trace-down"), NOS3.down);
  traceNotes(NOS3);
  renderNos3Tables(NOS3);
}

async function main() {
  if (!TOKEN) {
    document.body.innerHTML = "<p style='padding:20px'>주소에 토큰이 없다. 서버를 실행한 터미널에 출력된 주소로 연다.</p>";
    return;
  }
  MODEL = await api("/api/model");
  $("#title").textContent = MODEL.title || "디지털 트윈 통제 콘솔";
  MODEL.nodes.forEach((n) => (NODES[n.id] = n));
  MODEL.links.forEach((l) => (LINKS[l.id] = l));
  drawTopology();
  requestAnimationFrame(animate);
  fillSelects();
  $("#flow-src").textContent = `원본 정책(${MODEL.sot}/policy.yaml)의 흐름. 실행하면 출발 컨테이너에서 실제 요청을 보낸다. 차단 흐름은 방화벽에서 막혀야 통과다.`;
  $("#btn-all").title = `흐름 ${MODEL.flows.length}개를 한 번씩 보내고 판정`;
  setupWireshark();
  renderFlows();

  document.querySelectorAll(".tabs button").forEach((b) => (b.onclick = () => tab(b.dataset.tab)));
  setupTopoToggle();
  renderNodes(null);
  bindControls();
  connectPackets();
  poll();
  setInterval(poll, 3000);
  pollSpace();
  setInterval(pollSpace, 5000);
  pollNos3();
  setInterval(pollNos3, 3000);
  setInterval(renderSpace, 1000);
  window.addEventListener("resize", renderSpace);
}
main();
