// [데이터] 탭: 세 사이트의 업무 장부(DB)를 읽는다. 업무 한 건이 대전(개발) → 경남(시험) → 전남(운용)으로 넘어가며
// 남긴 기록을 이어 보고, DB마다 테이블·행을 한국어 설명(COMMENT)과 쉬운 값으로 보인다. 화면은 읽기만 한다
import { el, svg, api, fmtCount } from "./dom.js";
import { dbValue, systemOf, stepFlows, dbLinks } from "./explain.js";

const S = { dbs: null, trace: null, erd: null, node: null, table: null, rows: null, busy: false, msg: "", expand: new Set() };
const PLAY = { running: false, workflow: null, index: -1, results: [], status: "idle", message: "" };
let NODES = {};
let CTX = { flowById: () => null, showPath: () => {}, clearPath: () => {}, runFlow: async () => null, stopLoop: async () => {} };
const LANE_ORDER = ["test-db", "dev-db", "ops-db"];   // 개발 DB가 가운데: DB 사이 참조가 모두 이웃 칸끼리 이어진다

// ctx: {flowById(id) → {src, dst, port, expect}, showPath(src, dst), clearPath()}
export function setDataCtx(ctx) {
  CTX = { ...CTX, ...ctx };
}
const SITE_CLASS = { 대전: "dj", 경남: "gn", 전남: "jn" };

export function setDataNodes(nodes) {
  NODES = nodes;
}

// ---------------------------------------------------------------- 값 모양
const ISO = /^\d{4}-\d\d-\d\dT\d\d:\d\d/;
const HEX64 = /^[0-9a-f]{64}$/;

function fmtTime(iso) {
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  const p = (n) => String(n).padStart(2, "0");
  return `${d.getMonth() + 1}월 ${d.getDate()}일 ${p(d.getHours())}:${p(d.getMinutes())}`;
}

function cell(v) {
  if (v === null || v === undefined) return el("td", { class: "muted" }, "–");
  if (typeof v === "boolean") return el("td", {}, v ? "예" : "아니오");
  if (typeof v === "number") {
    const t = Math.abs(v) > 0 && Math.abs(v) < 0.001 ? v.toExponential(1) : fmtCount(v);
    return el("td", { class: "num" }, t);
  }
  const s = String(v);
  if (ISO.test(s)) return el("td", { class: "nowrap", title: s }, fmtTime(s));
  if (HEX64.test(s)) return el("td", { class: "mono digest", title: `지문 전체: ${s}` }, `${s.slice(0, 10)}…`);
  const plain = dbValue(s);
  if (plain) return el("td", {}, el("span", { class: `chip v-${s.toLowerCase()}`, title: s }, plain));
  return el("td", {}, s);
}

// ---------------------------------------------------------------- 업무 한 건 따라가기
function traceView() {
  const flows = (S.trace && S.trace.workflows) || [];
  if (!flows.length) {
    return el("p", { class: "muted" }, "아직 이어 볼 업무 기록이 없다. 아래 [예시 업무 데이터 넣기]로 업무 세 건을 넣어 본다.");
  }
  return el("div", { class: "wf-list" }, ...flows.map((w, i) => {
    const last = w.events[w.events.length - 1];
    const first = w.events[0];
    const playing = PLAY.workflow === w.workflow_id;
    return el("details", { class: `wf${playing ? " playing" : ""}`, ...((i === 0 || playing) ? { open: "" } : {}) },
      el("summary", {},
        el("b", { class: "mono" }, w.workflow_id),
        el("span", { class: "wf-what" }, first ? first.detail : ""),
        el("span", { class: "wf-path" }, ...w.sites.flatMap((s, k) => [k ? el("i", { class: "arrow" }, "→") : "", el("span", { class: `site ${SITE_CLASS[s] || ""}` }, s)])),
        el("span", { class: "wf-last" }, `마지막: ${last.step}`)),
      playbackPanel(w),
      el("ol", { class: "wf-steps" }, ...w.events.map((e, eventIndex) => {
        const flows = stepFlows(e.step).map((id) => [id, CTX.flowById(id)]).filter(([, f]) => f);
        const first = flows[0] && flows[0][1];
        const current = playing && PLAY.running && PLAY.index === eventIndex;
        const done = playing && PLAY.index > eventIndex;
        return el("li", { class: `site-${SITE_CLASS[e.site] || "x"}${current ? " current" : ""}${done ? " done" : ""}`,
          onmouseenter: () => first && CTX.showPath(first.src, first.dst), onmouseleave: () => CTX.clearPath() },
        el("span", { class: "wf-time" }, fmtTime(e.at)),
        el("span", { class: `site ${SITE_CLASS[e.site] || ""}` }, e.site),
        el("span", { class: "wf-step" }, e.step),
        el("span", { class: "wf-detail" }, e.detail || ""),
        el("span", { class: "wf-flows" }, ...flows.map(([id, f]) => el("button", {
          class: "flow-chip", title: `${f.src} → ${f.dst} :${f.port} — 그래프에 경로`,
          onmouseenter: () => CTX.showPath(f.src, f.dst), onclick: () => CTX.showPath(f.src, f.dst) }, id))));
      })));
  }));
}

function workflowOutcome(w) {
  const last = w.events[w.events.length - 1] || {};
  if (last.step === "반려") return { cls: "rejected", title: "반려 완료", text: "시험 불합격을 개발기관이 확인해 운용으로 보내지 않았다." };
  if (last.step === "운용 형상 등록") {
    const staged = /대기|STAGED/.test(last.detail || "");
    return { cls: staged ? "staged" : "complete", title: staged ? "운용 대기 완료" : "운용 인수 완료", text: last.detail || "운용기관이 형상을 등록했다." };
  }
  return { cls: "complete", title: `완료: ${last.step || "기록 끝"}`, text: last.detail || "" };
}

function playbackPanel(w) {
  const active = PLAY.workflow === w.workflow_id;
  const outcome = workflowOutcome(w);
  const failed = active && PLAY.results.filter((r) => r && r.status === "FAIL");
  const current = active && PLAY.running ? w.events[PLAY.index] : null;
  const final = active && !PLAY.running && PLAY.status !== "idle";
  return el("section", { class: `wf-play ${active ? PLAY.status : "idle"}` },
    el("div", { class: "wf-play-head" },
      el("button", { class: "primary small", onclick: () => playWorkflow(w), ...(PLAY.running ? { disabled: "" } : {}) },
        active && PLAY.running ? `재생 중 ${PLAY.index + 1}/${w.events.length}` : "시나리오 한 번 재생"),
      current ? el("b", {}, `현재: ${current.site} · ${current.step}`) :
        final ? el("b", { class: failed.length ? "bad-text" : outcome.cls }, failed.length ? `경로 실패 ${failed.length}건` : outcome.title) :
        el("span", { class: "muted" }, "연속 반복 없이 이 업무의 실제 정책 흐름을 순서대로 한 번 보낸다.")),
    active ? el("div", { class: "wf-progress" }, el("i", { style: `width:${100 * Math.min(w.events.length, Math.max(0, PLAY.index + (PLAY.running ? 0 : 1))) / Math.max(1, w.events.length)}%` })) : "",
    current ? el("p", {}, current.detail || "") : final ? el("p", {}, failed.length ? "허용되어야 할 경로가 실패했다. 흐름 탭에서 실패 원인을 확인한다." : outcome.text) : "",
    active && PLAY.results.length ? el("div", { class: "wf-play-results" }, ...PLAY.results.map((r) =>
      el("span", { class: r.status === "PASS" ? "ok" : r.status === "SKIP" ? "skip" : "fail" }, `${r.id} ${r.status === "PASS" ? "통과" : r.status === "SKIP" ? "건너뜀" : "실패"}`))) : "");
}

const wait = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

async function playWorkflow(w) {
  if (PLAY.running) return;
  PLAY.running = true;
  PLAY.workflow = w.workflow_id;
  PLAY.index = 0;
  PLAY.results = [];
  PLAY.status = "running";
  PLAY.message = "";
  await CTX.stopLoop();
  const sent = new Set();
  try {
    for (let i = 0; i < w.events.length; i++) {
      PLAY.index = i;
      render();
      const flows = stepFlows(w.events[i].step).filter((id) => !sent.has(id));
      for (const id of flows) {
        sent.add(id);
        const f = CTX.flowById(id);
        if (!f) continue;
        CTX.showPath(f.src, f.dst, "scenario");
        const result = await CTX.runFlow(id);
        PLAY.results.push({ id, ...(result || { status: "FAIL" }) });
        render();
        await wait(650);
      }
      await wait(450);
    }
    PLAY.status = PLAY.results.some((r) => r.status === "FAIL") ? "failed" : "complete";
  } catch (e) {
    PLAY.status = "failed";
    PLAY.message = String(e);
  } finally {
    PLAY.running = false;
    PLAY.index = w.events.length;
    CTX.clearPath();
    render();
  }
}

// ---------------------------------------------------------------- ERD(장부 구조와 사이트 사이 연결)
// 테이블은 상자, 같은 DB 안의 외래키는 실선, DB 사이 참조(번호·지문)는 점선이다. 점선에는 그 값을 실어 나르는 정책 흐름을 적는다.
// 상자에는 기본키·외래키·DB 사이 참조에 쓰는 열만 보이고, 누르면 모든 열을 편다
function erdView() {
  if (!S.erd) return el("p", { class: "muted" }, "장부 구조를 읽는 중…");
  const dbs = LANE_ORDER.map((n) => S.erd.dbs.find((d) => d.node === n)).filter(Boolean);
  if (!dbs.some((d) => d.tables.length)) return el("p", { class: "muted" }, "테이블이 없다. 아래 [예시 업무 데이터 넣기] 뒤에 다시 본다.");
  const linked = new Set();   // "db.table.column" 가운데 DB 사이 참조에 쓰이는 것
  for (const l of dbLinks()) { linked.add(l.from); linked.add(l.to); }
  const wrap = el("div", { class: "erd" });
  const lanes = dbs.map((d) => {
    const fkCols = new Set(d.fks.flatMap((f) => f.cols.map((c) => `${f.from}.${c}`)));
    const lane = el("div", { class: "erd-lane" }, el("div", { class: "erd-db" }, el("b", {}, d.label), el("small", { class: "muted mono" }, d.node)));
    for (const t of d.tables) {
      const all = S.expand.has(`${d.node}.${t.name}`);
      const cols = t.columns.filter((c) => all || c.pk || fkCols.has(`${t.name}.${c.name}`) || linked.has(`${d.node}.${t.name}.${c.name}`));
      const hidden = t.columns.length - cols.length;
      lane.append(el("button", { class: "erd-table", "data-key": `${d.node}.${t.name}`, title: t.comment || t.name,
        onclick: () => { const k = `${d.node}.${t.name}`; S.expand.has(k) ? S.expand.delete(k) : S.expand.add(k); render(); } },
        el("div", { class: "erd-tname" }, el("b", {}, t.name), el("small", {}, t.comment || "")),
        ...cols.map((c) => el("div", { class: "erd-col", "data-key": `${d.node}.${t.name}.${c.name}`, title: `${c.comment || ""} (${c.type})` },
          el("span", { class: "erd-tags" }, c.pk ? el("i", { class: "pk" }, "PK") : "", fkCols.has(`${t.name}.${c.name}`) ? el("i", { class: "fk" }, "FK") : "",
            linked.has(`${d.node}.${t.name}.${c.name}`) ? el("i", { class: "xr", title: "다른 사이트 DB가 이 값을 가리킨다" }, "XR") : ""),
          el("span", { class: "mono" }, c.name), el("small", { class: "muted" }, c.comment || ""))),
        hidden ? el("div", { class: "erd-more muted" }, `+${hidden}열(누르면 펼침)`) : ""));
    }
    return lane;
  });
  const edges = svg("svg", { class: "erd-edges", "aria-hidden": "true" });
  wrap.append(...lanes, edges);
  requestAnimationFrame(() => drawErdEdges(wrap, edges, dbs));
  const legend = el("ul", { class: "erd-legend" }, ...dbLinks().map((l) => {
    const f = CTX.flowById(l.flow);
    return el("li", { onmouseenter: () => f && CTX.showPath(f.src, f.dst), onmouseleave: () => CTX.clearPath() },
      el("b", { class: "flow-chip" }, l.flow), el("span", {}, l.what),
      el("small", { class: "mono muted" }, `${l.from.replace(/^(\w+)-db\./, "$1:")} → ${l.to.replace(/^(\w+)-db\./, "$1:")}`));
  }));
  return el("div", {}, wrap, legend, el("p", { class: "muted small" },
    "실선: 같은 DB 안의 외래키. 점선: 다른 사이트 DB를 번호·지문으로 가리키는 것(DB끼리는 직접 잇지 않는다). 점선의 흐름 번호에 마우스를 올리면 그 값을 실어 나르는 망 경로가 그래프에 그려진다."));
}

function drawErdEdges(wrap, edges, dbs) {
  const box = wrap.getBoundingClientRect();
  edges.setAttribute("width", box.width);
  edges.setAttribute("height", wrap.scrollHeight);
  const at = (key) => {
    const n = wrap.querySelector(`.erd-col[data-key="${CSS.escape(key)}"]`) || wrap.querySelector(`.erd-table[data-key="${CSS.escape(key.split(".").slice(0, 2).join("."))}"]`);
    if (!n) return null;
    const r = n.getBoundingClientRect();
    return { l: r.left - box.left, r: r.right - box.left, y: r.top - box.top + r.height / 2 };
  };
  const kids = [];
  dbs.forEach((d) => d.fks.forEach((f, i) => {   // 같은 DB: 상자 왼쪽 바깥으로 돌아 잇는다
    const a = at(`${d.node}.${f.from}.${f.cols[0]}`), b = at(`${d.node}.${f.to}.${f.ref[0]}`);
    if (!a || !b) return;
    const off = 8 + (i % 4) * 4;
    kids.push(svg("path", { class: "erd-fk", d: `M${a.l},${a.y} C${a.l - off * 2},${a.y} ${b.l - off * 2},${b.y} ${b.l},${b.y}` }));
  }));
  for (const l of dbLinks()) {   // DB 사이: 이웃 칸의 마주 보는 쪽끼리
    const a = at(l.from), b = at(l.to);
    if (!a || !b) continue;
    const [p, q] = a.l < b.l ? [a, b] : [b, a];
    const x1 = p.r, x2 = q.l, mx = (x1 + x2) / 2;
    const path = svg("path", { class: "erd-xr", d: `M${x1},${p.y} C${mx},${p.y} ${mx},${q.y} ${x2},${q.y}` });
    const f = CTX.flowById(l.flow);
    const tag = svg("g", { class: "erd-xr-tag", transform: `translate(${mx},${(p.y + q.y) / 2})` });
    const w = l.flow.length * 7 + 10;   // 선 위에는 흐름 번호만. 무엇을 잇는지는 아래 범례와 말풍선
    tag.append(svg("rect", { x: -w / 2, y: -8, width: w, height: 16, rx: 8 }));
    const t = svg("text", { "text-anchor": "middle", y: 4 });
    t.textContent = l.flow;
    const tip = svg("title");
    tip.textContent = `${l.what}: ${l.from} → ${l.to}`;
    tag.append(t, tip);
    if (f) {
      tag.addEventListener("mouseenter", () => CTX.showPath(f.src, f.dst));
      tag.addEventListener("mouseleave", () => CTX.clearPath());
    }
    kids.push(path, tag);
  }
  edges.replaceChildren(...kids);
}

// ---------------------------------------------------------------- DB 카드·테이블·행
function dbCards() {
  if (!S.dbs) return el("p", { class: "muted" }, "DB를 읽는 중…");
  return el("div", { class: "db-cards" }, ...S.dbs.map((d) => {
    const rows = d.tables.reduce((a, t) => a + (t.rows || 0), 0);
    const about = systemOf(NODES[d.node]);
    return el("button", { class: `db-card${S.node === d.node ? " on" : ""}${d.ok ? "" : " bad"}`, onclick: () => pickDb(d.node) },
      el("b", {}, d.label),
      el("span", { class: "muted" }, `${d.zone} · ${d.ip}`),
      el("span", { class: "db-about" }, about ? about.does.split(".")[0] : ""),
      d.ok ? el("span", { class: "db-count" }, `테이블 ${d.tables.length}개 · 기록 ${fmtCount(rows)}줄`)
        : el("span", { class: "db-err" }, `읽을 수 없음: ${d.error}`));
  }));
}

function tableList() {
  const d = S.dbs && S.dbs.find((x) => x.node === S.node);
  if (!d) return el("p", { class: "muted" }, "위에서 DB를 고르면 그 안의 테이블(표)이 나온다.");
  if (!d.tables.length) return el("p", { class: "muted" }, `${d.label}에는 아직 테이블이 없다.`);
  return el("ul", { class: "tbl-list" }, ...d.tables.map((t) => el("li", {},
    el("button", { class: S.table === t.name ? "on" : "", onclick: () => pickTable(t.name) },
      el("span", { class: "tbl-what" }, t.comment || t.name),
      el("small", { class: "mono muted" }, t.name),
      el("span", { class: "tbl-n" }, `${fmtCount(t.rows || 0)}줄`)))));
}

function rowsView() {
  if (!S.table) return "";
  if (!S.rows) return el("p", { class: "muted" }, "읽는 중…");
  if (S.rows.error) return el("p", { class: "db-err" }, S.rows.error);
  const cols = S.rows.columns || [];
  const t = (S.dbs.find((x) => x.node === S.node) || { tables: [] }).tables.find((x) => x.name === S.table) || {};
  return el("section", { class: "rows-view" },
    el("h4", {}, t.comment || S.table),
    el("p", { class: "muted small" }, `${S.table} · 전체 ${fmtCount(S.rows.total)}줄${S.rows.total > S.rows.rows.length ? `, 앞 ${S.rows.rows.length}줄` : ""}. 열 이름에 마우스를 올리면 원래 이름이 보인다.`),
    el("div", { class: "rows-scroll" },
      el("table", { class: "status-table rows" },
        el("thead", {}, el("tr", {}, ...cols.map((c) => el("th", { title: `${c.name} (${c.type})` }, c.comment || c.name)))),
        el("tbody", {}, ...S.rows.rows.map((r) => el("tr", {}, ...cols.map((c) => cell(r[c.name]))))))));
}

function seedBox() {
  const empty = S.dbs && S.dbs.every((d) => d.ok && !d.tables.length);
  return el("section", { class: `seed${empty ? " empty" : ""}` },
    el("div", {},
      el("b", {}, "예시 업무 데이터"),
      el("p", { class: "muted small" }, "대전 개발 → 경남 시험 → 전남 운용으로 이어지는 업무 세 건(비행 소프트웨어 1.3.2·1.4.0, 안테나 지향표 0.9.0)을 세 DB에 넣는다. ",
        "다시 눌러도 같은 결과다. 관리 경로로 넣으므로 시뮬레이션 망에 패킷이 생기지 않는다(망을 지나는 DB 쓰기는 실험 1).")),
    el("button", { class: empty ? "primary" : "", onclick: seed, ...(S.busy ? { disabled: "" } : {}) }, S.busy ? "넣는 중…" : "예시 업무 데이터 넣기"),
    S.msg ? el("p", { class: "small seed-msg" }, S.msg) : "");
}

function render() {
  const root = document.getElementById("data-body");
  if (!root) return;
  root.replaceChildren(
    el("p", { class: "tab-intro" }, "세 사이트의 업무 장부(DB)다. 소프트웨어 패키지 하나가 개발 → 시험 → 승인 → 운용 인수로 넘어가며 각 장부에 남긴 기록을 본다. 이 화면은 읽기만 한다."),
    el("h3", {}, "업무 한 건 따라가기"),
    traceView(),
    el("h3", {}, "장부 구조(ERD)와 사이트 사이 연결"),
    erdView(),
    el("h3", {}, "장부(DB)별 내용"),
    dbCards(),
    tableList(),
    rowsView(),
    seedBox());
}

// ---------------------------------------------------------------- 불러오기
export async function loadData() {
  try {
    const [dbs, trace, erd] = await Promise.all([api("/api/db"), api("/api/db/trace"), api("/api/db/erd")]);
    S.dbs = dbs.dbs || [];
    S.trace = trace;
    S.erd = erd;
    if (!S.node && S.dbs.length) S.node = S.dbs[0].node;
  } catch (e) {
    S.dbs = [];
    S.msg = "콘솔 서버에서 DB 목록을 받지 못했다.";
  }
  render();
}

async function pickDb(node) {
  S.node = node;
  S.table = null;
  S.rows = null;
  render();
}

async function pickTable(name) {
  S.table = name;
  S.rows = null;
  render();
  try {
    S.rows = await api(`/api/db/${encodeURIComponent(S.node)}/${encodeURIComponent(name)}`);
  } catch (e) {
    S.rows = { error: "읽지 못했다." };
  }
  render();
}

// 다른 탭(노드 상세)에서 바로 이 DB를 연다
export async function openDb(node) {
  S.node = node;
  S.table = null;
  S.rows = null;
  await loadData();
}

async function seed() {
  S.busy = true;
  S.msg = "";
  render();
  try {
    const r = await api("/api/db/seed", { method: "POST" });
    const bad = r.results.filter((x) => !x.ok);
    S.msg = bad.length ? `넣지 못한 DB: ${bad.map((x) => `${x.node}(${x.message})`).join(", ")}` : "세 DB에 넣었다. 위의 업무 한 건 따라가기와 표를 본다.";
  } catch (e) {
    S.msg = "콘솔 서버에 닿지 못했다.";
  }
  S.busy = false;
  await loadData();
}
