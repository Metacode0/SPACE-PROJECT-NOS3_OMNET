// 디지털 트윈 통제 콘솔 프런트엔드. 서버: console/server.py

import { $, el, svg, svgText, api, withToken, wsUrl, TOKEN, pad2, fmtCount, fmtBytes, loadPref, savePref, setText, copyButton } from "./dom.js";
import { createGraph } from "./graph.js";
import { setExplain, systemOf, levelOf, systemCard, glossaryList, viewBadge, flowWhy, principle, stages, stepOf,
  spartaOfFlow, spartaAttacks, spartaAttacker, spartaChip, spartaSource } from "./explain.js";
import { renderSat } from "./sat.js";
import { renderNos3Tab, rememberNos3 } from "./nos3tab.js";
import { loadData, openDb, setDataNodes, setDataCtx } from "./datatab.js";

// 링크를 물들이고 점을 움직일 때 쓰는 프로토콜 색. 값은 app.css의 --p-* 토큰이고, 테마가 바뀌면 다시 읽는다
const PROTO_TOKEN = { http: "http", pg: "pg", ccsds: "ot", modbus: "ot", acu: "ot", nos3: "nos3", drop: "drop" };
let protoColors = {};

function protoColor(proto) {
  const key = PROTO_TOKEN[proto] || "other";
  if (!protoColors[key]) protoColors[key] = getComputedStyle(document.documentElement).getPropertyValue(`--p-${key}`).trim() || "#8a99ab";
  return protoColors[key];
}

// F* policy flows are the development -> test -> development -> operations
// supply-chain scenario. Keep red exclusively for denied/dangerous traffic and
// render the normal business scenario in a distinct gold tone.
function packetColor(proto, packet) {
  if (packet && /^F\d/.test(String(packet.flow || ""))) {
    return getComputedStyle(document.documentElement).getPropertyValue("--scenario").trim() || "#ffd166";
  }
  return protoColor(proto);
}

function scenarioMeaning(packet) {
  const why = packet.flow && flowWhy(String(packet.flow).replace("↩", ""));
  if (!why || !/^F\d/.test(String(packet.flow))) return null;
  const stage = stages().find((s) => s.key === why.stage);
  return { stage: stage ? stage.name : "공급망 시나리오", why: why.why };
}

const PROTO_LABEL = {
  http: "HTTP", pg: "PostgreSQL", ccsds: "CCSDS", modbus: "Modbus", acu: "ACU", tcp: "TCP", icmp: "ICMP",
  arp: "ARP", drop: "차단", other: "IP", nos3: "NOS3", udp: "UDP",
};

const MAX_PACKETS = 4000;   // 브라우저가 기억하는 패킷 수
const PACKET_TRIM = 500;    // 넘치면 오래된 것부터 이만큼 버린다
const MAX_ROWS = 500;       // 패킷 표에 그리는 행 수

let MODEL = null;      // /api/model
const NODES = {};      // 노드 ID → 노드
let packets = [];
let paused = false;
let selectedPkt = null;
const flowResults = {};   // 흐름 ID → 마지막 판정
// 화면에는 SoT의 한국어 이름(label)을 쓰고, ID는 툴팁·셸 프롬프트에 남긴다
const L = (id) => (id && NODES[id] && NODES[id].label) || id || "?";
const ZONE = (z) => (MODEL && MODEL.zones && MODEL.zones[z]) || z || "";
const SITE = (k) => (MODEL.pcaps[k] || L(k));
const isEndHost = (n) => n.role === "host" || n.role === "server";

// ------------------------------------------------------------------ 사건(관제 알람 목록)
const EVENTS = [];
const EV_MAX = 60, EV_SHOW = 8;
let evTotal = 0;
const dropBurst = new Map();   // 방화벽 → {n, last, text, item}: 5초 안의 차단은 한 줄로 묶는다

function pushEvent(level, text, key) {
  const now = new Date();
  const item = { level, text, at: `${pad2(now.getHours())}:${pad2(now.getMinutes())}:${pad2(now.getSeconds())}`, key };
  EVENTS.unshift(item);
  if (EVENTS.length > EV_MAX) EVENTS.pop();
  evTotal++;
  renderEvents();
  return item;
}

function renderEvents() {
  $("#ev-count").textContent = fmtCount(evTotal);
  $("#ev-list").replaceChildren(...EVENTS.slice(0, EV_SHOW).map((e) => el("li", { class: `ev ${e.level}` },
    el("span", { class: "ev-at" }, e.at), el("span", { class: "ev-text" }, e.text))));
}

function noteDrop(p) {
  const fw = (p.sites || [])[0] || "?";
  const now = Date.now();
  const b = dropBurst.get(fw);
  const what = `${L(p.src)} → ${L(p.dst)}${p.flow ? ` (${p.flow.replace("↩", "")})` : ""}`;
  if (b && now - b.last < 5000) {
    b.n++;
    b.last = now;
    b.item.text = `${L(fw)} 차단 ${b.n}건 · 마지막 ${what}`;
    renderEvents();
    return;
  }
  dropBurst.set(fw, { n: 1, last: now, item: pushEvent("bad", `${L(fw)} 차단 · ${what}`) });
}

// ------------------------------------------------------------------ 네트워크 그래프
let GRAPH = null;   // graph.js가 그린 그래프(/api/model을 받은 뒤 만든다)

function openShellTab(node) {
  openShell(node);
  tab("shells");
}

function showNodePackets(node) {
  $("#f-node").value = node;
  renderPackets();
  tab("packets");
}

// ------------------------------------------------------------------ 패킷
// 종류 거르개: 프로토콜을 화면에서 고르는 묶음으로 바꾼다. 개수는 브라우저가 기억하는 패킷 안에서 센다
const KINDS = [
  ["http", "HTTP"], ["pg", "PostgreSQL"], ["ot", "OT 장비"], ["nos3", "NOS3"], ["drop", "방화벽 차단"],
  ["tcp", "TCP 제어"], ["ip", "기타 UDP·IP"], ["icmp", "ICMP"], ["arp", "ARP"],
];
const DEFAULT_KINDS = KINDS.map(([k]) => k).filter((k) => k !== "arp");
const kindOn = new Set(DEFAULT_KINDS);
let pausedNew = 0;   // 일시정지한 뒤 들어온 패킷 수

function filterKey(proto) {
  if (proto === "ccsds" || proto === "modbus" || proto === "acu") return "ot";
  if (proto === "udp" || proto === "other") return "ip";
  return proto;
}

function renderKinds() {
  const counts = {};
  for (const p of packets) counts[filterKey(p.proto)] = (counts[filterKey(p.proto)] || 0) + 1;
  $("#f-kinds").replaceChildren(...KINDS.map(([key, label]) => el("button", {
    class: `kind${kindOn.has(key) ? " on" : ""}`, "aria-pressed": String(kindOn.has(key)),
    onclick: () => {
      if (kindOn.has(key)) kindOn.delete(key);
      else kindOn.add(key);
      renderKinds();
      renderPackets();
    },
  }, label, el("span", { class: "n" }, fmtCount(counts[key] || 0)))));
  if (kindOn.size < DEFAULT_KINDS.length) {
    $("#f-kinds").append(el("button", { class: "kind reset", onclick: () => {
      DEFAULT_KINDS.forEach((k) => kindOn.add(k));
      renderKinds();
      renderPackets();
    } }, "기본으로"));
  }
}

// 차단된 패킷만 본다. text를 주면 그 방화벽 이름으로 더 거른다
function showDrops(text = "") {
  kindOn.clear();
  kindOn.add("drop");
  $("#f-site").value = "";
  $("#f-node").value = "";
  $("#f-text").value = text;
  renderKinds();
  renderPackets();
  tab("packets");
}

// 초마다 들어온 패킷 수(최근 60초). 머리의 작은 그래프로 망이 살아 있는지 본다
const RATE = new Array(60).fill(0);
let rateNow = 0;

function tickRate() {
  RATE.push(rateNow);
  RATE.shift();
  $("#rate").textContent = `${fmtCount(rateNow)}/s`;
  rateNow = 0;
  const max = Math.max(4, ...RATE);
  const pts = RATE.map((v, i) => `${i},${(22 - (19 * v) / max).toFixed(1)}`).join(" ");
  $("#spark").replaceChildren(svg("polygon", { class: "area", points: `0,24 ${pts} 59,24` }), svg("polyline", { points: pts }));
}

function matches(p) {
  const site = $("#f-site").value, node = $("#f-node").value, text = $("#f-text").value.trim().toLowerCase();
  if (!kindOn.has(filterKey(p.proto))) return false;
  if (site && !p.sites.includes(site)) return false;
  if (node && p.src !== node && p.dst !== node) return false;
  if (text && !`${p.flow || ""} ${p.info} ${p.src} ${p.dst} ${L(p.src)} ${L(p.dst)}`.toLowerCase().includes(text)) {
    return false;
  }
  return true;
}

// 두 줄 행: 위는 출발 → 도착과 흐름 ID, 아래는 내용. 좁은 패널에서도 내용이 잘리지 않는다
function packetRow(p) {
  const meaning = scenarioMeaning(p);
  const tr = el("tr", { "data-id": p.id, onclick: () => showPacket(p.id),
    class: p.proto === "drop" ? "drop" : meaning ? "scenario" : "",
    onmouseenter: () => GRAPH && GRAPH.showPath(p.src, p.dst, p.proto === "drop" ? "bad" : "idle", p.path),
    onmouseleave: () => GRAPH && GRAPH.clearPath() },
    el("td", { class: "t", title: `#${p.id}` }, p.t.toFixed(3)),
    el("td", { class: "main" },
      el("div", { class: "route", title: `${p.src || "?"} → ${p.dst || "?"}` },
        `${L(p.src)} → ${L(p.dst)}`, p.flow ? el("span", { class: "flowtag" }, p.flow) : ""),
      meaning ? el("div", { class: "scenario-meaning", title: meaning.why },
        el("span", {}, meaning.stage), meaning.why) : "",
      el("div", { class: "info", title: p.info }, p.info)),
    el("td", {}, el("span", { class: `badge ${p.proto}` }, PROTO_LABEL[p.proto] || p.proto)),
    el("td", { class: "site", title: p.sites.join(", ") }, p.sites.map(SITE).join(", ")));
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
  rateNow++;
  if (GRAPH) GRAPH.packet(p);
  if (p.proto === "drop") noteDrop(p);
  if (paused) {
    pausedNew++;
    $("#btn-pause").textContent = `다시 보기(새 ${fmtCount(pausedNew)})`;
    return;
  }
  if (!matches(p)) return;
  const body = $("#pkt-body");
  body.append(packetRow(p));
  while (body.children.length > MAX_ROWS) body.firstChild.remove();
  stickBottom();
}

function packetHeadline(p) {
  const facts = [["패킷", `#${p.id}`], ["시뮬레이션 시각", `${p.t.toFixed(6)} s`], ["출발 → 도착", `${L(p.src)} → ${L(p.dst)}`],
    ["관측점", p.sites.map(SITE).join(", ")]];
  if (p.len) facts.push(["길이", `${p.len} B`]);
  if (p.flow) facts.push(["정책 흐름", p.flow]);
  const techs = p.flow ? spartaOfFlow(p.flow) : [];
  if (techs.length) facts.push(["막는 공격 기법", el("span", { class: "sparta-tags" }, ...techs.map((t) => spartaChip(t.id, true)))]);
  else if (p.src && p.src === spartaAttacker()) facts.push(["공격자 패킷", "공격자 호스트가 보낸 패킷이다. 노드 상세에서 SPARTA 단계를 본다"]);
  return el("dl", { class: "pkt-facts" }, ...facts.flatMap(([k, v]) => [el("dt", {}, k), el("dd", {}, v)]));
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
  if (p) box.append(packetHeadline(p));
  for (const layer of d.layers) {
    const rows = layer.fields.map(([k, v]) => el("tr", {}, el("td", {}, k), el("td", {}, v)));
    box.append(el("details", { open: "" }, el("summary", {}, layer.name), el("table", {}, ...rows)));
  }
  box.append(el("pre", {}, d.hex.join("\n")));
}

// ------------------------------------------------------------------ 흐름
// 분류: NOS3·우주 링크는 정책의 scope로, 나머지는 흐름 ID 첫 글자로 나눈다(F 업무, O OT, N 막혀야 하는 흐름)
// 분류: 공급망 단계(explain.yaml stages·flows). 설명이 없는 흐름은 예전 방식(ID 첫 글자)으로 묶는다
const FLOW_STATES = [["PASS", "통과"], ["FAIL", "실패"], ["SKIP", "건너뜀"], ["none", "판정 전"]];
let flowCat = "";    // 비우면 전체
let flowOnly = "";   // 판정으로 거르기(FLOW_STATES의 키). 비우면 전체
const flowBusy = new Set();   // 판정을 기다리는 흐름
const shownVerdict = {};      // 흐름 ID → 마지막으로 그린 판정 글자(바뀐 칸을 잠깐 강조한다)

function flowCatOf(f) {
  const w = flowWhy(f.id);
  if (w) return w.stage;
  if (f.expect === "deny") return "block";
  return f.scope === "nos3" ? "nos3" : f.scope === "space-pass" ? "ground" : "dev";
}

const flowCats = () => stages().map((s) => [s.key, s.name]);

const flowStatus = (f) => (flowResults[f.id] || {}).status || "none";

// tone은 그래프에 경로를 그릴 때의 색이다
function flowVerdict(f, r) {
  if (!r) return { text: "판정 전", cls: "", tone: "idle" };
  if (r.status === "SKIP") return { text: "건너뜀", cls: "SKIP", tone: "idle" };
  const pass = r.status === "PASS";
  const text = f.expect === "deny" ? (pass ? "막힘" : "뚫림") : (pass ? "통과" : "실패");
  return { text, cls: pass ? "PASS" : "FAIL", tone: pass ? "ok" : "bad" };
}

function flowTally() {
  const tally = { PASS: 0, FAIL: 0, SKIP: 0, none: 0 };
  for (const f of MODEL.flows) tally[flowStatus(f)]++;
  return tally;
}

// 머리의 판정 막대와 그래프의 실패 표시. 어느 탭을 보고 있든 최신으로 둔다
function renderVerdict() {
  const t = flowTally(), total = MODEL.flows.length;
  const bars = $("#verdict").querySelectorAll(".verdict-bar i");
  [t.PASS, t.FAIL, t.SKIP].forEach((n, i) => (bars[i].style.width = `${(100 * n) / Math.max(1, total)}%`));
  let text = "판정 전", sub = `정책 흐름 ${total}개`;
  if (t.none < total) {
    text = `${t.PASS}/${total} 통과`;
    sub = [t.FAIL && `실패 ${t.FAIL}`, t.SKIP && `건너뜀 ${t.SKIP}`, t.none && `판정 전 ${t.none}`].filter(Boolean).join(", ") || "모두 기대대로";
  }
  setText($("#verdict-text"), text);
  $("#verdict-sub").textContent = sub;
  $("#verdict").classList.toggle("has-fail", !!t.FAIL);
  if (GRAPH) {
    const failed = MODEL.flows.filter((f) => flowStatus(f) === "FAIL");
    GRAPH.setFailed(new Set(failed.flatMap((f) => [f.src, f.dst])));
  }
}

function renderFlowSummary() {
  const tally = flowTally();
  $("#flow-summary").replaceChildren(...FLOW_STATES.map(([key, label]) => el("button", {
    class: `sum ${key}${flowOnly === key ? " on" : ""}`, "aria-pressed": String(flowOnly === key),
    title: flowOnly === key ? "전체 보기" : `${label}만 보기`,
    onclick: () => { flowOnly = flowOnly === key ? "" : key; renderFlows(); },
  }, el("b", {}, fmtCount(tally[key])), label)));
  $("#btn-rerun-failed").disabled = !tally.FAIL;
  const cats = [["", "전체"], ...flowCats()].map(([key, label]) => {
    const list = MODEL.flows.filter((f) => !key || flowCatOf(f) === key);
    const failed = list.filter((f) => flowStatus(f) === "FAIL").length;
    return el("button", { class: `kind${flowCat === key ? " on" : ""}`, "aria-pressed": String(flowCat === key),
      onclick: () => { flowCat = key; renderFlows(); } },
    label, el("span", { class: "n" }, String(list.length)), failed ? el("span", { class: "n fail" }, `실패 ${failed}`) : "");
  });
  $("#flow-cats").replaceChildren(...cats);
  if (!$("#principle-list").childElementCount) {
    $("#principle-list").replaceChildren(...["1", "2", "3", "4", "5"].map((k) => principle(k)).filter(Boolean)
      .map((pr, i) => el("li", {}, el("b", {}, pr.name), ` — ${pr.plain}`)));
  }
}

// 차단 흐름이 막는 SPARTA 기법 꼬리표(흐름 탭·패킷 상세가 같이 쓴다)
function spartaTags(flowId) {
  const techs = spartaOfFlow(flowId);
  return techs.length ? [el("span", { class: "sparta-tags", title: `막는 공격 기법 (${spartaSource()})` },
    el("span", { class: "sp-label" }, "SPARTA"), ...techs.map((t) => spartaChip(t.id)))] : [];
}

function renderFlows() {
  renderFlowSummary();
  const rows = [];
  const order = flowCats().map(([k]) => k);
  const list = MODEL.flows.filter((f) => (!flowCat || flowCatOf(f) === flowCat) && (!flowOnly || flowStatus(f) === flowOnly))
    .sort((a, b) => order.indexOf(flowCatOf(a)) - order.indexOf(flowCatOf(b)));
  let lastCat = null;
  for (const f of list) {
    const cat = flowCatOf(f);
    if (cat !== lastCat) {   // 단계 머리줄
      const name = (flowCats().find(([k]) => k === cat) || [cat, cat])[1];
      rows.push(el("tr", { class: "flow-stage" }, el("td", { colspan: 6 }, name)));
      lastCat = cat;
    }
    const why = flowWhy(f.id);
    const pr = why && why.p ? principle(why.p) : null;
    const r = flowResults[f.id];
    const v = flowVerdict(f, r);
    const where = f.cross_site ? "사이트 간" : "사이트 안";
    const busy = flowBusy.has(f.id);
    const changed = f.id in shownVerdict && shownVerdict[f.id] !== v.text;
    shownVerdict[f.id] = v.text;
    rows.push(el("tr", { class: "flow-row",
      onmouseenter: () => GRAPH && GRAPH.showPath(f.src, f.dst, v.tone),
      onmouseleave: () => GRAPH && GRAPH.clearPath() },
    el("td", { class: "flowtag" }, f.id),
    el("td", { title: `${f.src} → ${f.dst} (${where})` }, el("div", {}, `${L(f.src)} → ${L(f.dst)}`),
      why ? el("small", { class: "flow-why" },
        pr ? el("span", { class: "principle", title: pr.plain }, `원칙 ${why.p} · ${pr.name}`) : "", why.why,
        ...spartaTags(f.id)) : ""),
    el("td", { class: "mono" }, String(f.port)),
    el("td", {}, el("span", { class: `expect ${f.expect}` }, f.expect === "deny" ? "차단" : "허용")),
    el("td", {}, el("span", { class: `res ${v.cls}${changed ? " changed" : ""}` }, v.text),
      r && r.status !== "SKIP" ? el("span", { class: "res-time" }, `${r.at}, ${r.seconds} s`) : ""),
    el("td", {}, el("button", { onclick: () => runFlow(f.id), ...(busy ? { disabled: "" } : {}) }, busy ? "판정 중…" : "판정"))));
    if (r && r.status !== "PASS" && r.output) {
      rows.push(el("tr", { class: `flow-out ${r.status}` }, el("td", {}), el("td", { colspan: 5 }, r.output)));
    }
  }
  if (!list.length) {
    rows.push(el("tr", {}, el("td", { colspan: 6, class: "muted pad" }, "이 조건에 맞는 흐름이 없다. 위의 숫자를 다시 눌러 전체를 본다.")));
  }
  $("#flow-body").replaceChildren(...rows);
}

// 판정 결과가 바뀌었을 때 한 번에 다시 그린다
const failSeen = new Set();
function flowsChanged() {
  for (const f of MODEL.flows) {
    const r = flowResults[f.id];
    const key = r ? `${f.id}@${r.at}` : null;
    if (r && r.status === "FAIL" && !failSeen.has(key)) {
      failSeen.add(key);
      pushEvent("bad", `흐름 ${f.id} ${f.expect === "deny" ? "뚫림" : "실패"} · ${L(f.src)} → ${L(f.dst)} :${f.port}`);
    }
  }
  renderFlows();
  renderVerdict();
}

async function runFlow(id) {
  flowBusy.add(id);
  renderFlows();
  let result = null;
  try {
    result = await api(`/api/flow/${id}`, { method: "POST" });
    flowResults[id] = result;
  } finally {
    flowBusy.delete(id);
  }
  flowsChanged();
  refreshNodeDetail();
  return result;
}

async function runAllFlows() {
  const btn = $("#btn-all");
  btn.disabled = true;
  btn.textContent = "판정 중…";
  MODEL.flows.forEach((f) => flowBusy.add(f.id));
  tab("flows");
  try {
    const r = await api("/api/flows/all", { method: "POST" });
    r.results.forEach((x) => (flowResults[x.id] = x));
  } finally {
    flowBusy.clear();
    btn.disabled = false;
    btn.textContent = "흐름 전체 판정";
  }
  flowsChanged();
}

async function rerunFailed() {
  const btn = $("#btn-rerun-failed");
  const failed = MODEL.flows.filter((f) => flowStatus(f) === "FAIL").map((f) => f.id);
  btn.disabled = true;
  for (let i = 0; i < failed.length; i++) {
    btn.textContent = `다시 판정 중 ${i + 1}/${failed.length}`;
    await runFlow(failed[i]);
  }
  btn.textContent = "실패만 다시 판정";
  flowsChanged();
}

// 방화벽마다 이번 실행에서 막은 수. 누르면 그 방화벽이 막은 패킷을 본다
let dropsKey = "";

function renderDrops(s) {
  const drops = Object.entries(s.drops || {}).sort((a, b) => b[1] - a[1]);
  const key = JSON.stringify(drops);
  if (key === dropsKey) return;
  dropsKey = key;
  const box = $("#fw-drops");
  box.classList.toggle("hidden", !drops.length);
  box.replaceChildren(el("span", { class: "muted" }, "방화벽이 막은 수"), ...drops.map(([k, n]) => el("button", {
    class: "kind", title: "이 방화벽이 막은 패킷 보기", onclick: () => showDrops(L(k)),
  }, L(k), el("span", { class: "n fail" }, fmtCount(n)))));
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
    theme: { background: "#070c12", foreground: "#d4dde7", cursor: "#4da3ff" }, scrollback: 5000,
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

// 노드 명령(/api/node/…/commands): 그 컨테이너가 시작하는 정책 흐름, 장비 손 명령, 망 점검 명령.
// 컨테이너에 있는 도구만, 실제 주소로 온다. 복사해서 셸에 붙여 넣는다(<IP> 같은 자리는 사람이 고친다)
const quickCache = {};
const CMD_GROUPS = [["flow", "정책 흐름"], ["net", "네트워크 점검"], ["tool", "장비·직접 보내기"]];

async function loadCommands(node) {
  if (!(node in quickCache)) {
    try {
      quickCache[node] = (await api(`/api/node/${encodeURIComponent(node)}/commands`)).commands || [];
    } catch (e) {
      quickCache[node] = [];
    }
  }
  return quickCache[node];
}

// 명령 한 줄: [복사] · 명령 글자(누르면 셸이 있으면 넣는다) · 설명. onType을 주면 글자를 눌러 셸에 넣을 수 있다
function commandRow(c, onType) {
  const code = el("code", { class: "cmd-text", title: onType ? "눌러서 셸에 넣기" : c.cmd }, c.cmd);
  if (onType) {
    code.classList.add("typeable");
    code.onclick = () => onType(c.cmd);
  }
  return el("div", { class: `cmd-row ${c.kind}` }, copyButton(c.cmd), code, el("span", { class: "cmd-why" }, c.why));
}

// 명령을 종류별로 묶어 그린다
function commandGroups(cmds, onType) {
  const out = [];
  for (const [kind, label] of CMD_GROUPS) {
    const list = cmds.filter((c) => c.kind === kind);
    if (!list.length) continue;
    out.push(el("div", { class: "cmd-group" },
      el("div", { class: "cmd-group-head" }, label),
      ...list.map((c) => commandRow(c, onType))));
  }
  return out;
}

// 셸 위의 빠른 명령 줄
async function showQuickCommands(node) {
  const box = $("#quick-cmds");
  const cmds = await loadCommands(node);
  box.classList.toggle("hidden", !cmds.length);
  box.replaceChildren(...commandGroups(cmds, (cmd) => typeIntoShell(node, cmd)));
}

function typeIntoShell(node, cmd) {
  const sh = shells[node];
  if (!sh || sh.ws.readyState !== WebSocket.OPEN) return;
  sh.ws.send(JSON.stringify({ type: "input", data: cmd }));
  sh.term.focus();
}

function activateShell(node) {
  for (const [k, s] of Object.entries(shells)) {
    s.box.classList.toggle("active", k === node);
    s.btn.classList.toggle("active", k === node);
  }
  showQuickCommands(node);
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
  else $("#quick-cmds").classList.add("hidden");
}

// ------------------------------------------------------------------ 상태·Wireshark
function renderNodes(status) {
  const rows = [];
  for (const n of MODEL.nodes.filter((x) => x.realization === "docker")) {
    const st = status ? status.containers[n.id] || "없음" : "";
    const up = st.startsWith("Up");
    const wired = status ? status.wired[n.id] : false;
    const traffic = (status && status.traffic && status.traffic[n.id]) || [0, 0];
    let state = "확인 중";
    let cls = "";
    if (status) {
      state = up ? "실행 중" : st;
      cls = up ? "ok" : "bad";
      if (up && !wired) {
        state = "INET 연결 없음";
        cls = "warn";
      }
    }
    rows.push(el("tr", { class: NODE_DETAIL === n.id ? "sel" : "" },
      el("td", { title: n.id }, L(n.id)),
      el("td", {}, ZONE(n.zone)),
      el("td", { class: "mono" }, n.ip || ""),
      el("td", {}, el("span", { class: `state ${cls}`, title: st }, state)),
      el("td", { class: "num" }, fmtCount(traffic[0])),
      el("td", { class: "num" }, fmtCount(traffic[1])),
      el("td", { class: "btns" },
        el("button", { onclick: () => openNodeDetail(n.id) }, "트래픽"),
        el("button", { onclick: () => openShellTab(n.id) }, "셸"),
        el("button", { onclick: () => showNodePackets(n.id) }, "패킷"))));
  }
  $("#nodes-body").replaceChildren(...rows);
}

// ------------------------------------------------------------------ 노드 상세(컨테이너별 트래픽)
// 콘솔이 관측점 pcap에서 본 패킷을 노드별로 센 것(/api/node). 같은 패킷은 한 번만 센다
let NODE_DETAIL = null;   // 열려 있는 노드 ID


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
    const v = flowVerdict(f, f.result);
    return el("tr", { onmouseenter: () => GRAPH && GRAPH.showPath(f.src, f.dst, v.tone), onmouseleave: () => GRAPH && GRAPH.clearPath() },
      el("td", {}, el("span", { class: "flowtag" }, f.id)),
      el("td", {}, out ? `→ ${L(f.dst)}` : `← ${L(f.src)}`),
      el("td", { class: "mono" }, f.port),
      el("td", {}, el("span", { class: `expect ${f.expect}` }, f.expect === "allow" ? "허용" : "차단")),
      el("td", {}, el("span", { class: `res ${v.cls}` }, v.text)),
      el("td", { class: "btns" }, el("button", { onclick: () => runFlow(f.id) }, "판정")));
  });
  const facts = n ? [["주소", n.ip], ["MAC", n.mac], ["게이트웨이", n.gateway], ["TAP", n.tap]].filter(([, v]) => v) : [];
  const docker = n && n.realization === "docker";
  const span = d.first_t === null ? "아직 본 패킷이 없다" : `시뮬레이션 ${d.first_t.toFixed(0)}–${d.last_t.toFixed(0)} s에 본 것`;
  box.replaceChildren(
    el("header", {},
      el("div", {},
        el("h4", {}, L(d.node)),
        el("div", { class: "muted" }, el("span", { class: "mono" }, d.node),
          `, ${[n && ZONE(n.zone), docker ? "실제 컨테이너" : "INET 시뮬레이션"].filter(Boolean).join(", ")}`),
        ...(n && n.function ? [el("div", { class: "muted" }, n.function)] : [])),
      el("div", { class: "btns" },
        ...(docker ? [el("button", { onclick: () => openShellTab(d.node) }, "셸 열기")] : []),
        ...(n && isEndHost(n) ? [el("button", { onclick: () => showNodePackets(d.node) }, "이 노드 패킷")] : []),
        ...(d.node.endsWith("-db") && docker ? [el("button", { onclick: () => { openDb(d.node); tab("data"); } }, "장부 내용 보기")] : []),
        el("button", { onclick: closeNodeDetail, "aria-label": "노드 상세 닫기" }, "닫기"))),
    ...[systemCard(n, n && MODEL.zone_info && MODEL.zone_info[n.zone] ? MODEL.zone_info[n.zone].level : null)].filter(Boolean),
    ...attackSection(d.node),
    ...(facts.length ? [el("dl", { class: "node-facts" }, ...facts.flatMap(([k, v]) => [el("dt", {}, k), el("dd", {}, v)]))] : []),
    el("p", { class: "muted detail-span" }, span),
    protos.length
      ? el("table", { class: "status-table traffic" },
        el("thead", {}, el("tr", {}, el("th", {}, "종류"), el("th", {}, "보냄"), el("th", {}, "받음"))),
        el("tbody", {}, ...trafficRows))
      : el("p", { class: "muted" }, "관측점 pcap에 이 노드의 패킷이 아직 없다. 시뮬레이션을 시작하거나 흐름을 실행한다."),
    ...(peerRows.length ? [el("h5", {}, "주고받은 상대"), el("ul", { class: "peers" }, ...peerRows)] : []),
    ...(flowRows.length ? [el("h5", {}, "이 노드가 낀 정책 흐름"),
      el("table", { class: "status-table" }, el("tbody", {}, ...flowRows))] : []),
    ...nos3Section(d.node),
    ...(docker ? nodeCommandSection(d.node) : []));
}

// 노드 상세의 SPARTA 공격 단계: 공격자 호스트가 밟는 단계마다 기법, 노리는 곳, 막는 차단 흐름의 지금 판정, 셸 명령
function attackSection(node) {
  const steps = node === spartaAttacker() ? spartaAttacks() : [];
  if (!steps.length) return [];
  const cmds = quickCache[node] || [];
  const live = shells[node] && shells[node].ws.readyState === WebSocket.OPEN;
  const cmdFor = (s) => (s.flow
    ? cmds.find((c) => c.kind === "flow" && c.why.startsWith(`${s.flow} `))
    : cmds.find((c) => c.kind === "net" && /^traceroute/.test(c.cmd)) || cmds.find((c) => c.kind === "net" && /^ip route/.test(c.cmd)));
  const tally = { blocked: 0, open: 0, pending: 0 };
  const rows = steps.map((s, i) => {
    const f = s.flow ? MODEL.flows.find((x) => x.id === s.flow) : null;
    const r = f ? flowResults[f.id] : null;
    let state = "recon", text = "막는 곳 없음";
    if (f) {
      if (!r || r.status === "SKIP") { state = "pending"; text = "판정 전"; tally.pending++; }
      else if (r.status === "PASS") { state = "blocked"; text = "막힘"; tally.blocked++; }
      else { state = "open"; text = "뚫림"; tally.open++; }
    }
    const c = cmdFor(s);
    const target = f ? `${L(f.dst)} · ${f.proto.toUpperCase()} ${f.port}` : s.target;
    return el("li", { class: `atk-step ${state}`,
      onmouseenter: () => f && GRAPH && GRAPH.showPath(f.src, f.dst, state === "open" ? "bad" : state === "blocked" ? "ok" : "idle"),
      onmouseleave: () => GRAPH && GRAPH.clearPath() },
    el("span", { class: "atk-n" }, String(i + 1)),
    el("div", { class: "atk-body" },
      el("div", { class: "atk-head" }, spartaChip(s.technique), el("b", {}, s.title)),
      el("div", { class: "atk-meta" }, el("span", {}, `노리는 곳 ${target}`),
        f ? el("span", { class: "flowtag" }, f.id) : el("span", { class: "muted" }, s.how || "")),
      s.note ? el("small", { class: "muted" }, s.note) : "",
      c ? el("div", { class: "atk-cmd" }, copyButton(c.cmd),
        el("code", live ? { class: "cmd-text typeable", title: "눌러서 셸에 넣기", onclick: () => typeIntoShell(node, c.cmd) } : { class: "cmd-text" }, c.cmd)) : ""),
    el("div", { class: "atk-res" }, el("span", { class: `atk-state ${state}` }, text),
      f ? el("button", { class: "small", onclick: () => runFlow(f.id), ...(flowBusy.has(f.id) ? { disabled: "" } : {}) },
        flowBusy.has(f.id) ? "판정 중…" : "판정") : ""));
  });
  const gated = steps.filter((s) => s.flow).length;
  const sum = tally.open
    ? `${gated}단계 중 ${tally.open}단계가 뚫렸다`
    : tally.pending === gated ? `${gated}단계 모두 판정 전`
      : tally.pending ? `${gated}단계 중 ${tally.blocked}단계 막힘 · ${tally.pending}단계 판정 전` : `${gated}단계 모두 막힘`;
  const runAll = () => steps.filter((s) => s.flow).forEach((s) => runFlow(s.flow));
  return [el("section", { class: "atk-card" },
    el("header", {},
      el("div", {}, el("h5", {}, "공격 단계 (SPARTA)"),
        el("small", { class: "muted" }, `이 호스트가 밟는 단계와 그 단계를 막는 차단 흐름 · ${spartaSource()}`)),
      el("div", { class: "atk-sum" }, el("span", { class: `atk-state ${tally.open ? "open" : tally.pending ? "pending" : "blocked"}` }, sum),
        el("button", { class: "small", onclick: runAll }, "모두 판정"))),
    el("ol", { class: "atk-steps" }, ...rows))];
}

// 노드 상세의 NOS3 구간: 이 노드가 보내거나 받는 NOS3 연계 구간의 수치(NOS3 탭과 같은 값)
function nos3Section(node) {
  if (!NOS3) return [];
  const hops = [...NOS3.up.map((h) => [h, "상향"]), ...NOS3.down.map((h) => [h, "하향"])]
    .map(([h, dir]) => [h, dir, stepOf(h.flow, h.site)]).filter(([, , st]) => st && (st.from === node || st.to === node));
  if (!hops.length) return [];
  const pctOf = (r) => (r === null || r === undefined ? "–" : `${(100 * r).toFixed(r < 0.1 ? 1 : 0)}%`);
  return [el("h5", {}, "NOS3 연계에서 이 노드"),
    el("table", { class: "status-table" },
      el("thead", {}, el("tr", {}, el("th", {}, "구간"), el("th", {}, "관측점"), el("th", { class: "num" }, "누적"), el("th", { class: "num" }, "초당"), el("th", { class: "num" }, "앞 구간"))),
      el("tbody", {}, ...hops.map(([h, dir, st]) => el("tr", {},
        el("td", {}, el("b", { class: "mono" }, h.flow), ` ${dir} · ${st.title}`, el("small", { class: "muted", style: "display:block" }, st.spec || "")),
        el("td", {}, viewBadge(st.view), ` ${MODEL.pcaps[h.site] || h.site}`),
        el("td", { class: "num" }, fmtCount(h.count)),
        el("td", { class: "num" }, h.rate.toFixed(1)),
        el("td", { class: "num" }, pctOf(h.ratio)))))),
    el("div", { class: "btns", style: "margin-top:6px" }, el("button", { class: "small", onclick: () => tab("nos3") }, "NOS3 탭에서 사슬 전체 보기"))];
}

// 노드 상세의 명령 구역: 복사해서 셸에 붙여 넣을 수 있는 명령(흐름·네트워크·장비). 셸 없이도 살펴본다
function nodeCommandSection(node) {
  const cmds = quickCache[node];
  if (cmds === undefined) return [el("h5", {}, "셸에서 쓸 명령"), el("p", { class: "muted" }, "명령을 불러오는 중…")];
  if (!cmds.length) return [];
  const onType = shells[node] && shells[node].ws.readyState === WebSocket.OPEN ? (cmd) => typeIntoShell(node, cmd) : null;
  return [el("h5", {}, "셸에서 쓸 명령 (복사해서 붙여 넣기)"),
    el("div", { class: "cmd-box" }, ...commandGroups(cmds, onType))];
}

async function refreshNodeDetail() {
  if (!NODE_DETAIL) return;
  const d = await api(`/api/node/${encodeURIComponent(NODE_DETAIL)}`);
  if (d.node === NODE_DETAIL) renderNodeDetail(d);
}

function openNodeDetail(node) {
  NODE_DETAIL = node;
  if (GRAPH) GRAPH.select(node);
  $("#node-detail").classList.remove("hidden");
  tab("nodes");
  refreshNodeDetail();
  if (NODES[node] && NODES[node].realization === "docker") loadCommands(node).then(() => NODE_DETAIL === node && refreshNodeDetail());
}

function closeNodeDetail() {
  NODE_DETAIL = null;
  if (GRAPH) GRAPH.select(null);
  $("#node-detail").classList.add("hidden");
}

// 상태 요약 타일. cls: ok·warn·bad·off(색), ratio: 고리에 채울 비율(0..1, 고리가 있는 타일만)
function setKpi(sel, value, cls, ratio, label) {
  const box = $(sel);
  setText(box.querySelector(".kpi-val"), value);
  box.dataset.state = cls || "off";
  const ring = box.querySelector(".ring-fg");
  if (ring && ratio !== undefined) ring.style.strokeDasharray = `${Math.round(100 * Math.max(0, Math.min(1, ratio)))} 100`;
  if (label !== undefined) box.querySelector(".kpi-label").textContent = label;
}

// ------------------------------------------------------------------ 시뮬레이션 시계
// 프로세스가 살아 있는지만으로는 모른다: 시간 한도에 닿았거나(Qtenv 확인 창) ▶▶를 누르지 않았으면 망이 멈춰 있다
function fmtClock(sec) {
  const t = Math.max(0, Math.floor(sec));
  return `${Math.floor(t / 3600)}:${pad2(Math.floor((t % 3600) / 60))}:${pad2(t % 60)}`;
}

function simState(s) {
  const c = s.sim_clock || {};
  if (!s.sim) return { key: "off", cls: "bad", text: "시뮬레이션 꺼짐", hint: "옆의 버튼으로 시작한다" };
  if (c.limit && c.t >= c.limit - 0.5) {
    return { key: "ended", cls: "warn", text: "시뮬레이션 끝남",
      hint: `시간 한도 ${fmtClock(c.limit)}에 닿았다. Qtenv 확인 창을 닫고 다시 시작한다` };
  }
  if (typeof c.idle_s === "number" && c.idle_s > c.idle_limit_s) {
    return { key: "stalled", cls: "warn", text: "시뮬레이션 멈춤",
      hint: `${Math.round(c.idle_s)}초째 새 패킷이 없다. Qtenv에서 ▶▶(Fast)를 누른다` };
  }
  return { key: "running", cls: "ok", text: `시뮬레이션 실행 중(${s.sim})`, hint: "" };
}

let SIM_KEY = "running";   // 시뮬레이션 상태(running·stalled·ended·off). 우주 구간 띠가 안내 문장을 고른다
let simSeen = null;

function renderSimClock(s) {
  const st = simState(s);
  SIM_KEY = st.key;
  if (simSeen !== null && simSeen !== st.key) pushEvent(st.key === "running" ? "ok" : "warn", st.text);
  simSeen = st.key;
  const c = s.sim_clock || {};
  $("#simclock").className = `simclock ${st.cls}`;
  $("#sim-state").textContent = st.text;
  $("#sim-time").textContent = c.limit ? `${fmtClock(c.t)} / ${fmtClock(c.limit)}` : fmtClock(c.t || 0);
  $("#sim-bar").firstElementChild.style.width = c.limit ? `${Math.min(100, (100 * c.t) / c.limit)}%` : "0";
  $("#sim-bar").classList.toggle("hidden", !c.limit);
  $("#sim-hint").textContent = st.hint;
  $("#btn-sim-stop").hidden = !s.sim;
  $("#btn-qtenv").hidden = $("#btn-sim-start").hidden = !!s.sim;
  const warn = $("#flow-warn");
  warn.textContent = st.key === "running" ? "" : `${st.text}: 흐름이 망을 지나지 못해 실패로 나온다. ${st.hint}`;
  warn.classList.toggle("hidden", st.key === "running");
  return st;
}

function renderChips(s) {
  const total = Object.keys(s.containers).length;
  const up = Object.values(s.containers).filter((v) => v.startsWith("Up")).length;
  const wired = Object.values(s.wired).filter(Boolean).length;
  setKpi("#kpi-cont", `${up}/${total}`, up === total ? "ok" : up ? "warn" : "bad", total ? up / total : 0);
  setKpi("#kpi-wire", `${wired}/${total}`, wired === total ? "ok" : "bad", total ? wired / total : 0);
  $("#pkts-total").textContent = `패킷 ${fmtCount(s.packets)}`;
  $("#kpi-pkts").dataset.state = "ok";
  const drops = Object.values(s.drops || {}).reduce((a, b) => a + b, 0);
  setKpi("#kpi-drops", fmtCount(drops), drops ? "bad" : "off");
  const loop = s.loop;
  if (loop.running) setKpi("#kpi-loop", `성공 ${fmtCount(loop.ok)}`, loop.fail > loop.ok ? "warn" : "ok", undefined, `연속 트래픽, 실패 ${fmtCount(loop.fail)}`);
  else setKpi("#kpi-loop", "꺼짐", "off", undefined, "연속 트래픽");
}

const runText = (run) => run || "실행 없음";

let flowKey = "";   // 서버가 준 판정 결과가 바뀌었는지 본다

async function poll() {
  try {
    const s = await api("/api/status");
    renderChips(s);
    renderSimClock(s);
    $("#btn-loop").textContent = s.loop.running ? "연속 트래픽 정지" : "연속 트래픽 시작";
    $("#run").textContent = runText(s.run);
    renderNodes(s);
    refreshNodeDetail();
    renderDrops(s);
    updateWiresharkSizes(s.pcaps);
    renderKinds();
    if (GRAPH) GRAPH.setStatus(s);
    const key = JSON.stringify(s.flow_results);
    if (key !== flowKey) {
      flowKey = key;
      for (const id of Object.keys(flowResults)) delete flowResults[id];   // 실행이 바뀌면 서버가 집계를 비운다
      Object.assign(flowResults, s.flow_results);
      flowsChanged();
    }
  } catch (e) {
    $("#simclock").className = "simclock bad";
    $("#sim-state").textContent = "콘솔 서버에 닿지 않는다";
    $("#sim-hint").textContent = "console/run.sh가 돌고 있는지 본다";
  }
}

// 관측점마다 pcap 내려받기와 실시간 스트림 명령(PowerShell: curl.exe로 받은 pcap을 Wireshark 표준 입력으로)
function setupWireshark() {
  const wireshark = '& "C:\\Program Files\\Wireshark\\Wireshark.exe" -k -i -';
  const copyButton = (cmd) => {
    const btn = el("button", {}, "명령 복사");
    btn.onclick = async () => {
      await navigator.clipboard.writeText(cmd);
      btn.textContent = "복사함";
      setTimeout(() => (btn.textContent = "명령 복사"), 1500);
    };
    return btn;
  };
  const rows = Object.entries(MODEL.pcaps).map(([k, label]) => {
    const cmd = `curl.exe -sN "http://localhost:${location.port}/pcap/${k}/live?token=${TOKEN}" | ${wireshark}`;
    return el("tr", {},
      el("td", {}, label),
      el("td", { class: "num", id: `ws-size-${k}` }, "–"),
      el("td", {}, el("a", { href: withToken(`/pcap/${k}.pcap`), download: "" }, "받기")),
      el("td", {}, copyButton(cmd)));
  });
  rows.push(el("tr", {}, el("td", {}, "모든 관측점 합침"), el("td", {}),
    el("td", {}, el("a", { href: withToken("/pcap/all.pcap"), download: "" }, "받기")), el("td", {})));
  $("#ws-body").replaceChildren(...rows);
}

function updateWiresharkSizes(pcaps) {
  for (const [k, v] of Object.entries(pcaps)) {
    const cell = document.getElementById(`ws-size-${k}`);
    if (cell) cell.textContent = fmtBytes(v);
  }
}

function tab(name) {
  document.querySelectorAll(".tabs button").forEach((b) => b.classList.toggle("active", b.dataset.tab === name));
  document.querySelectorAll(".tab").forEach((t) => t.classList.toggle("active", t.id === `tab-${name}`));
  if (name === "flows") renderFlows();
  if (name === "nos3") pollNos3();
  if (name === "sat") drawSat();
  if (name === "data") loadData();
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
  $("#contact").classList.toggle("hidden", !SPACE);
  if (SPACE && !$("#pass-view").childElementCount) $("#pass-view").append(viewBadge("ground"));
  if (!$("#sat-status-view").childElementCount) $("#sat-status-view").append(viewBadge("sat"));
  $("#tab-btn-sat").classList.toggle("hidden", !SPACE);
  renderSpace();
}

function drawSat() {
  if (!$("#tab-sat").classList.contains("active")) return;
  const dt = SPACE ? (performance.now() - spaceAt) / 1000 : 0;
  renderSat({ now: $("#sat-now"), sky: $("#sat-sky"), map: $("#sat-map"), status: $("#sat-status") },
    SPACE, dt, clock, NOS3 && NOS3.status, dayClock);
}

function renderSpace() {
  drawSat();
  if (!SPACE) return;
  const dt = (performance.now() - spaceAt) / 1000;
  const cur = SPACE.passes.find((p) => p.aos <= dt && dt < p.los);
  const next = SPACE.passes.find((p) => p.aos > dt);
  const elNow = elevationAt(dt).toFixed(1);
  const far = !cur && !next ? SPACE.next_far : null;
  const below = Number(elNow) < 0 ? `지금 앙각 ${elNow}°(지평선 아래)` : `지금 앙각 ${elNow}°`;
  let state, label, big, geo, radio;
  if (cur) {
    state = `교신 중 · ${clock(cur.los).slice(0, 5)}에 짐`;
    label = "교신 중 · 지기까지";
    big = fmtDur(cur.los - dt);
    geo = [`앙각 ${elNow}°`, `방위 ${SPACE.direction || ""} ${SPACE.az.toFixed(0)}°`, `거리 ${fmtCount(SPACE.range_km)} km`];
    radio = `교신 중, 앙각 ${elNow}°`;
  } else if (next) {
    state = `다음 교신 ${clock(next.aos).slice(0, 5)} · ${fmtDur(next.aos - dt)} 뒤`;
    label = `다음 교신 ${clock(next.aos).slice(0, 5)}까지`;
    big = fmtDur(next.aos - dt);
    geo = [`최고 앙각 ${next.max_el}°`, `약 ${Math.round((next.los - next.aos) / 60)}분`, below];
    radio = "지평선 아래";
  } else if (far) {
    state = `다음 교신 ${dayClock(far.aos)} · ${fmtLong(far.aos - dt)} 뒤`;
    label = `다음 교신 ${dayClock(far.aos)}`;
    big = fmtLong(far.aos - dt);
    geo = [`최고 앙각 ${far.max_el}°`, `약 ${Math.round((far.los - far.aos) / 60)}분`, below];
    radio = "지평선 아래";
  } else {
    state = "36시간 안에 이 지상국 하늘을 지나지 않는다";
    label = "다음 교신";
    big = "36시간 밖";
    geo = [below];
    radio = "지평선 아래";
  }
  if (SIM_KEY !== "running") geo.push("시뮬레이션이 멈춰 있다: ▶▶로 다시 시작하면 궤도가 패스 약 90초 전으로 맞춰진다");
  const live = !!cur;
  if (passSeen !== null && passSeen !== live) {
    pushEvent(live ? "info" : "note", live ? `위성 교신 시작(AOS) · 최고 앙각 ${cur.max_el}° 예정` : "위성 교신 끝(LOS)");
  }
  passSeen = live;
  $("#pass").classList.toggle("live", !!cur);
  $("#contact").classList.toggle("live", !!cur);
  $("#contact-label").textContent = label;
  $("#contact-time").textContent = big;
  $("#pass-state").textContent = state;
  $("#pass-geo").replaceChildren(...geo.map((g) => el("span", {}, g)));
  $("#pass-geo").title = `${SPACE.site} · 차폐각 ${SPACE.mask}° · 고도 ${SPACE.orbit.altitude_km} km`;
  if (GRAPH) GRAPH.setRadio(!!cur, radio);
  drawTrack(dt);
  renderNos3(SPACE.nos3);
}

// 그릴 구간: 지금 패스나 다음 패스 하나를 크게(앞뒤 4분). 20분 안에 뜨면 다가오는 모습도 넣는다.
// 3시간 안에 패스가 없으면 전체 창(30분 전 ~ 3시간 뒤)을 그린다
let passSeen = null;

// 상대 초 → "11/19 02:14"(오늘이면 "02:14")
function dayClock(t) {
  const d = new Date(spaceWall + t * 1000), today = new Date();
  const hm = `${pad2(d.getHours())}:${pad2(d.getMinutes())}`;
  return d.toDateString() === today.toDateString() ? hm : `${d.getMonth() + 1}/${d.getDate()} ${hm}`;
}

function fmtLong(sec) {   // "8시간 42분", "42분"
  const m = Math.round(sec / 60), h = Math.floor(m / 60);
  return h ? `${h}시간 ${m % 60}분` : `${m}분`;
}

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
  if (!focus) {   // 전체 창: 벽시계 정시마다 눈금 글자(지금 글자와 겹치면 뺀다)
    const first = Math.ceil((spaceWall / 1000 + t0) / 3600) * 3600 - spaceWall / 1000;
    for (let t = first; t < t1; t += 3600) {
      if (nowIn && Math.abs(X(t) - xn) < TIME_CLEAR_PX) continue;
      labels.push(label(X(t), H - 2, clock(t).slice(0, 5), { "text-anchor": "middle" }));
    }
  }
  kids.push(...labels);
  if (nowIn) {
    kids.push(svg("line", { class: "now", x1: xn, x2: xn, y1: top - 8, y2: base }));
    kids.push(label(xn, H - 2, "지금", { "text-anchor": "middle" }));
    kids.push(svg("circle", { class: "sat", cx: xn, cy: Y(elevationAt(dt)), r: 4 }));
  }
  box.replaceChildren(...kids);
}

// NOS3 동기 타일: 시각 차가 값, 42 궤도와 따라가기가 그 아래 한 줄
function renderNos3(n) {
  $("#kpi-nos3").classList.toggle("hidden", !n);
  if (!n) return;
  const hasOffset = typeof n.offset === "number";
  const offsetOk = hasOffset && Math.abs(n.offset) < NOS3_OFFSET_OK_S;
  const orbit = n.synced_epoch ? "42 궤도 맞춤" : n.follow ? "42 궤도 다시 맞추는 중" : "42 궤도 어긋남";
  const ok = offsetOk && n.synced_epoch && n.follow;
  setKpi("#kpi-nos3", hasOffset ? `${n.offset >= 0 ? "+" : ""}${n.offset.toFixed(3)} s` : "–", ok ? "ok" : "warn", undefined,
    `NOS3 시각 차, ${orbit}, 따라가기 ${n.follow ? "켜짐" : "꺼짐"}`);
}

// 용어집: 화면에 나오는 말을 쉬운 말로(explain.yaml의 glossary)
function toggleGlossary(open) {
  const box = $("#glossary");
  const show = open === undefined ? box.classList.contains("hidden") : open;
  box.classList.toggle("hidden", !show);
  if (show) {
    $("#gl-list").replaceChildren(...glossaryList($("#gl-search").value));
    $("#gl-search").focus();
  }
}

// 밝은 화면·어두운 화면. 기본은 어두운 화면(관제실)이고 고른 것은 기억한다
function setTheme(theme, remember) {
  document.documentElement.dataset.theme = theme;
  $("#btn-theme").textContent = theme === "dark" ? "밝게" : "어둡게";
  protoColors = {};
  if (remember) savePref("dt_theme", theme);
}

// ------------------------------------------------------------------ 시작


// 넓은 창에서는 그래프를 함께 보고, 좁은 창(Qtenv 옆 패널)에서는 끈다. 고른 것은 기억한다. ?view=full·panel로도 정한다
function setGraph(on, remember) {
  document.body.classList.toggle("panel-mode", !on);
  $("#btn-topo").classList.toggle("on", on);
  $("#btn-topo").setAttribute("aria-pressed", String(on));
  if (remember) savePref("dt_graph", on ? "1" : "0");
}

const toggleGraph = () => setGraph(document.body.classList.contains("panel-mode"), true);

function setupGraphToggle() {
  const view = new URLSearchParams(location.search).get("view"), saved = loadPref("dt_graph");
  let on = saved === null ? window.innerWidth >= 1200 : saved === "1";
  if (view === "full") on = true;
  if (view === "panel") on = false;
  setGraph(on, false);
  $("#btn-topo").onclick = toggleGraph;
}

function fillSelects() {
  for (const [k, label] of Object.entries(MODEL.pcaps)) $("#f-site").append(el("option", { value: k }, label));
  for (const n of MODEL.nodes.filter(isEndHost)) {
    $("#f-node").append(el("option", { value: n.id }, L(n.id)));
    if (n.realization === "docker") $("#shell-node").append(el("option", { value: n.id }, `${L(n.id)} (${n.id})`));
  }
}

function togglePause() {
  paused = !paused;
  pausedNew = 0;
  $("#btn-pause").textContent = paused ? "다시 보기" : "일시정지";
  $("#btn-pause").classList.toggle("on", paused);
  if (!paused) renderPackets();
}

// 단축키: 1–6 탭, g 그래프, / 패킷 검색, 스페이스 일시정지, Esc 상세 닫기. 입력 칸·셸 안에서는 쓰지 않는다
const TAB_KEYS = ["packets", "flows", "nodes", "sat", "nos3", "data", "shells", "capture"];

function onShortcut(e) {
  const target = document.activeElement;
  const typing = target && (/^(INPUT|SELECT|TEXTAREA)$/.test(target.tagName) || target.closest(".xterm"));
  if (typing) {
    if (e.key === "Escape" && !target.closest(".xterm")) target.blur();
    return;
  }
  if (e.ctrlKey || e.metaKey || e.altKey) return;
  if (e.key === "/") {
    e.preventDefault();
    tab("packets");
    $("#f-text").focus();
  } else if (e.key === " " && $("#tab-packets").classList.contains("active") && !(target && target.closest("button"))) {
    e.preventDefault();
    togglePause();
  } else if (e.key === "Escape") {
    if (!$("#glossary").classList.contains("hidden")) toggleGlossary(false);
    else closeNodeDetail();
  } else if (e.key === "?") {
    e.preventDefault();   // 열리며 검색칸에 ? 글자가 들어가지 않게
    toggleGlossary();
  } else if (e.key === "g") {
    toggleGraph();
  } else if (/^[1-8]$/.test(e.key)) {
    const name = TAB_KEYS[+e.key - 1];
    if (!document.querySelector(`.tabs [data-tab="${name}"]`).classList.contains("hidden")) tab(name);
  }
}

async function startSim(ui) {
  const r = await api("/api/sim/start", { method: "POST", body: JSON.stringify({ ui }) });
  if (r.error) alert(r.error);
}

function bindControls() {
  ["#f-site", "#f-node", "#f-text"].forEach((s) => $(s).addEventListener("input", renderPackets));
  $("#btn-pause").onclick = togglePause;
  $("#btn-rerun-failed").onclick = rerunFailed;
  document.addEventListener("keydown", onShortcut);
  $("#btn-clear").onclick = () => {
    packets = [];
    renderPackets();
  };
  $("#btn-shell").onclick = () => openShell($("#shell-node").value);
  $("#btn-all").onclick = runAllFlows;
  $("#btn-loop").onclick = toggleLoop;
  $("#btn-help").onclick = () => toggleGlossary();
  $("#ev-toggle").onclick = () => {
    const open = $("#evlog").classList.toggle("closed");
    $("#ev-toggle").setAttribute("aria-expanded", String(!open));
  };
  $("#gl-close").onclick = () => toggleGlossary(false);
  $("#gl-search").addEventListener("input", () => $("#gl-list").replaceChildren(...glossaryList($("#gl-search").value)));
  $("#btn-theme").onclick = () => setTheme(document.documentElement.dataset.theme === "dark" ? "light" : "dark", true);
  $("#kpi-drops").onclick = () => showDrops();
  $("#verdict").onclick = () => tab("flows");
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
        flowBusy.delete(m.result.id);
        flowsChanged();
        break;
      case "run":
        $("#run").textContent = runText(m.run);
        break;
    }
  };
  ws.onclose = () => {
    $("#pkts-total").textContent = "패킷 스트림 끊김";
    $("#kpi-pkts").dataset.state = "bad";
  };
}

// ------------------------------------------------------------------ NOS3 연계
// 구간(console.yaml nos3:)마다 관측점에서 센 수. 왼쪽 레일 굵기 = 첫 구간 대비 지난 비율이라, 어디서 잃는지 굵기로 보인다
let NOS3 = null;
const NOS3_ACTION_LABEL = {
  noop: "연결 확인 명령 보내기",
  enable_tm: "텔레메트리 켜기",
  cosmos_status: "관제 프로그램 수신 집계 보기",
  sync: "시각·궤도 차 재기",
};
const NOS3_ACTION_HELP = {
  noop: "위성까지 명령이 가는지 본다. 위성은 아무 동작 없이 받았다는 것만 남긴다",
  enable_tm: "위성이 상태값을 내려보내게 한다. 위성이 하늘에 떠 있을 때(패스)만 지상에서 받는다",
  cosmos_status: "관제 프로그램(COSMOS)이 지금까지 받은 상태값을 종류별로 센다",
  sync: "NOS3 위성의 시계·궤도가 디지털 트윈과 맞는지 잰다",
};
function setupNos3Actions(actions) {
  const box = $("#nos3-actions");
  if (box.childElementCount) return;
  for (const action of actions) {
    box.append(el("button", { "data-action": action, title: NOS3_ACTION_HELP[action] || "", onclick: () => runNos3Action(action) },
      NOS3_ACTION_LABEL[action] || action));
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

// 새로 본 명령을 사건으로. 처음 받은 목록(지난 기록)은 알리지 않는다
const cmdSeen = new Map();   // "시각 이름" → 도달 여부
let cmdPrimed = false;
function noteCommands(cmds) {
  for (const c of cmds) {
    const k = `${c.t} ${c.name}`;
    const was = cmdSeen.get(k);
    if (cmdPrimed && was === undefined) {
      pushEvent("info", `${c.via === "operator" ? "운용자" : "관리"} 명령 ${c.name}${c.delivered ? ` · 위성 도달 ${fmtCount(c.latency_ms || 0)} ms` : ""}`);
    } else if (cmdPrimed && was === false && c.delivered) {
      pushEvent("ok", `명령 ${c.name} 위성 도달 · ${fmtCount(c.latency_ms || 0)} ms`);
    }
    cmdSeen.set(k, c.delivered);
  }
  cmdPrimed = true;
}

// NOS3 탭이 그래프·패킷 탭과 오가는 데 쓰는 것
const NOS3_CTX = {
  nodes: NODES,
  label: (id) => L(id),
  siteLabel: (site) => MODEL.pcaps[site] || site,
  packetsOf: (flow, site) => packets.filter((p) => (p.flow || "").replace("↩", "") === flow && p.sites.includes(site)),
  showPath: (a, b) => GRAPH && a && b && GRAPH.showPath(a, b, "idle"),
  clearPath: () => GRAPH && GRAPH.clearPath(),
  selectNode: (id) => GRAPH && GRAPH.select(id),
  openPacket: (id) => { tab("packets"); showPacket(id); },
  filterPackets: (flow, site) => {
    $("#f-site").value = site;
    $("#f-text").value = flow;
    tab("packets");
    renderPackets();
  },
  range: () => (SPACE ? { km: SPACE.range_km, visible: SPACE.visible } : null),
};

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
  noteCommands(NOS3.commands || []);
  drawSat();   // 위성 상태값이 바뀌었을 수 있다
  if (!$("#tab-nos3").classList.contains("active")) {   // 보이지 않으면 그리지 않고 속도 추이만 쌓는다
    rememberNos3(NOS3);
    return;
  }
  renderNos3Tab(NOS3, NOS3_CTX);
}

const MISSION_STAGE_LABEL = {
  PREFLIGHT: "사전 점검", WAIT_AOS: "AOS 대기", CFDP_UPLINK: "CFDP 업링크",
  VERIFY_LOAD: "적재·과학모드", FAST_ORBIT: "1궤도 FAST", CONTACT_REPLAY: "다음 AOS",
  IMPACT_READY: "영향 결과", ROLLBACK: "정상 복구",
};

function missionProof(title, ...lines) {
  return el("div", { class: "mission-proof" }, el("b", {}, title), ...lines.filter(Boolean));
}

let missionOptionsPrimed = false;
function renderMission(m) {
  const status = $("#mission-status");
  const state = (m.status || "IDLE").toLowerCase();
  status.className = `mission-status ${state}`;
  status.textContent = `${m.message || "실행 전"}${m.aos_wait_s > 0 && m.stage === "WAIT_AOS" ? ` · ${m.aos_wait_s}초` : ""}`;
  $("#btn-mission-start").disabled = !!m.running || !m.available;
  $("#btn-mission-start").textContent = m.running ? "실행 중…" : "시나리오 실행";
  $("#mission-next-contact").disabled = !!m.running;
  if (!missionOptionsPrimed) {
    $("#mission-next-contact").checked = m.default_next_contact_mode !== "off";
    $("#mission-next-contact").title = `기본 설정: ${m.config_file || "adcs_mission.yaml"}`;
    missionOptionsPrimed = true;
  }
  const stages = m.stages || {};
  $("#mission-stages").replaceChildren(...Object.entries(MISSION_STAGE_LABEL).map(([key, label]) =>
    el("li", { class: (stages[key] && stages[key].status) || "PENDING", title: (stages[key] && stages[key].message) || "" }, label)));
  const proofs = [];
  if (m.prepared_artifact && !m.artifact) proofs.push(missionProof("전송 대기 파일",
    el("code", { title: m.prepared_artifact.path }, `${m.prepared_artifact.name} · ${m.prepared_artifact.size} bytes`),
    el("code", { title: m.prepared_artifact.sha256 }, `SHA-256 ${m.prepared_artifact.sha256.slice(0, 16)}…`)));
  if (m.artifact) proofs.push(missionProof("실제 업링크 파일",
    el("code", { title: m.artifact.flight_path }, `${m.artifact.name} → ${m.artifact.flight_path}`),
    el("code", { title: m.artifact.ground_sha256 }, `SHA-256 ${m.artifact.ground_sha256.slice(0, 16)}… · ${m.artifact.hash_match ? "일치" : "불일치"}`),
    el("code", { title: m.artifact.source_file || "" }, "소스·빌드 설정 증거 저장됨"),
    m.artifact.source_excerpt ? el("details", { class: "mission-code" },
      el("summary", {}, "업데이트 코드 보기"),
      el("pre", {}, `${m.artifact.build_config}\n\n${m.artifact.source_excerpt}`)) : null));
  if (m.science && m.science.active) {
    const s = m.science.active;
    proofs.push(missionProof("실제 과학운용 전제조건",
      el("div", { class: "impact" }, `우주선 ${s.spacecraft_mode} · ADCS ${s.adcs_mode}`),
      el("code", {}, `EPS SW1 ${s.eps_switch_1} · Star Tracker ${s.star_tracker_enabled} · Momentum ${s.momentum_management}`),
      el("code", {}, "무선 명령 후 각 앱 텔레메트리로 검증")));
  }
  if (m.fast) proofs.push(missionProof("FAST 계산 범위",
    el("code", {}, `${m.fast.engine} · ${m.simulated_duration_s}s`),
    el("code", {}, "OMNeT 패킷 가속이 아닌 42 폐루프 계산")));
  if (m.contact_plan) proofs.push(missionProof("1궤도 이후 접촉 전환",
    el("code", {}, `${m.contact_plan.one_orbit_later_s.toFixed(0)}s 이후 → ${m.contact_plan.target_scenario_s.toFixed(0)}s AOS 구간`),
    el("code", {}, "90분 벽시계 대기 없이 궤도 위상을 다음 접촉으로 이동")));
  if (m.contact && m.contact.actual_telemetry) proofs.push(missionProof("다음 AOS 실제 교신",
    el("code", {}, `OMNeT ${m.contact.omnet_ui} · ADCS TM 수신 성공`),
    m.contact.science ? el("code", {}, `우주선 ${m.contact.science.spacecraft_mode} · ADCS ${m.contact.science.adcs_mode}`) : null,
    el("code", { title: m.contact.run_dir }, m.contact.run_dir),
    m.contact.adcs_sample.qbn_xyzw
      ? el("code", {}, `ST valid=${m.contact.adcs_sample.valid} · q=${m.contact.adcs_sample.qbn_xyzw.map((v) => Number(v).toFixed(4)).join(", ")}`)
      : el("code", {}, `ADCS HK count=${m.contact.adcs_health.received_count} · 요청형 자세표본은 미관측`)));
  if (m.impact) {
    const b = m.impact.baseline, c = m.impact.candidate;
    proofs.push(missionProof("정상 ↔ 후보 영향",
      el("div", { class: "impact" }, `마지막 10% 중앙오차 ${b.final_window_body_median_deg.toFixed(2)}° → ${c.final_window_body_median_deg.toFixed(2)}°`),
      el("code", {}, `5° 이내 ${b.pointing_within_5deg_percent.toFixed(1)}% → ${c.pointing_within_5deg_percent.toFixed(1)}%`)));
  }
  if (m.science_restored) proofs.push(missionProof("운용 상태 원상복구",
    el("code", {}, `우주선 ${m.science_restored.spacecraft_mode} · ADCS ${m.science_restored.adcs_mode}`),
    el("code", {}, `EPS SW1 ${m.science_restored.eps_switch_1} · Star Tracker ${m.science_restored.star_tracker_enabled}`)));
  if (m.result_dir) proofs.push(missionProof("증거 폴더", el("code", { title: m.result_dir }, m.result_dir)));
  $("#mission-evidence").replaceChildren(...proofs);
}

async function pollMission() {
  try { renderMission(await api("/api/mission")); } catch (_) { /* server restart */ }
}

async function startMission() {
  const button = $("#btn-mission-start");
  button.disabled = true;
  try {
    const nextContact = $("#mission-next-contact").checked ? "phase-jump" : "off";
    const r = await api("/api/mission/start", { method: "POST", body: JSON.stringify({ next_contact: nextContact }) });
    if (r.error) alert(r.error);
  } catch (e) { alert(`시나리오를 시작하지 못했다: ${e.message}`); }
  pollMission();
}

async function main() {
  if (!TOKEN) {
    document.body.innerHTML = "<p style='padding:20px'>주소에 토큰이 없다. 서버를 실행한 터미널에 출력된 주소로 연다.</p>";
    return;
  }
  setTheme(loadPref("dt_theme") === "light" ? "light" : "dark", false);
  MODEL = await api("/api/model");
  $("#title").textContent = MODEL.title || "디지털 트윈 통제 콘솔";
  MODEL.nodes.forEach((n) => (NODES[n.id] = n));
  setExplain(MODEL.explain);
  setDataNodes(NODES);
  setDataCtx({
    flowById: (id) => MODEL.flows.find((f) => f.id === id) || null,
    showPath: (a, b, tone = "idle") => GRAPH && GRAPH.showPath(a, b, tone),
    clearPath: () => GRAPH && GRAPH.clearPath(),
    runFlow,
    stopLoop: async () => { await api("/api/loop/stop", { method: "POST" }); },
  });
  try {
    GRAPH = createGraph($("#graph"), MODEL, {
      onSelect: (id) => (id ? openNodeDetail(id) : closeNodeDetail()),
      describe: (id) => systemOf(NODES[id]),
      zoneTitle: (zid) => {
        const info = MODEL.zone_info && MODEL.zone_info[zid];
        const lv = info && levelOf(info.level);
        return [MODEL.zones[zid] || zid, lv && `${lv.name}: ${lv.about}`].filter(Boolean).join("\n");
      },
      colorOf: packetColor,
    });
  } catch (e) {   // 그래프가 안 그려져도 나머지 콘솔은 쓴다
    console.error(e);
    $("#graph").replaceChildren(el("p", { class: "muted pad" }, `네트워크 그래프를 그리지 못했다: ${e.message}`));
  }
  fillSelects();
  $("#btn-all").title = `흐름 ${MODEL.flows.length}개를 한 번씩 보내고 판정`;
  setupWireshark();
  renderKinds();
  flowsChanged();

  document.querySelectorAll(".tabs button").forEach((b) => (b.onclick = () => tab(b.dataset.tab)));
  setupGraphToggle();
  renderNodes(null);
  bindControls();
  $("#btn-mission-start").onclick = startMission;
  connectPackets();
  poll();
  setInterval(poll, 3000);
  pollSpace();
  setInterval(pollSpace, 5000);
  await pollNos3();
  const requestedTab = new URLSearchParams(location.search).get("tab");
  if (requestedTab && TAB_KEYS.includes(requestedTab)) tab(requestedTab);
  setInterval(pollNos3, 3000);
  pollMission();
  setInterval(pollMission, 1000);
  setInterval(renderSpace, 1000);
  setInterval(tickRate, 1000);
  window.addEventListener("resize", renderSpace);
}
main();
