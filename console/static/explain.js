// 쉬운 설명(sot/ot_target/explain.yaml → /api/model의 explain). Qtenv 툴팁과 같은 원천을 읽는다
import { el } from "./dom.js";

let EX = { levels: {}, roles: {}, systems: {}, glossary: [], nos3_steps: {}, nos3_commands: {}, nos3_apps: {}, db_values: {},
  views: {}, principles: {}, stages: [], flows: {}, db_links: [], workflow_steps: {},
  sparta: { tactics: {}, techniques: {}, flows: {}, attacks: [] } };

export function setExplain(e) {
  EX = { ...EX, ...(e || {}) };
}

// 노드 풀이: 노드별이 있으면 그것, 없으면 역할별 기본
export function systemOf(node) {
  if (!node) return null;
  return EX.systems[node.id] || EX.roles[node.role] || null;
}

// Purdue 수준 풀이. level은 숫자(3.5 등)
export function levelOf(level) {
  if (level === undefined || level === null) return null;
  return EX.levels[String(Number(level))] || null;
}

export function stepOf(flow, site) {
  return EX.nos3_steps[`${flow}@${site}`] || null;
}

// NOS3 명령 쉬운 이름: "TO TO_ENABLE_OUTPUT" → "텔레메트리 내려보내기 켜기". 가장 긴 끝부분이 맞는 것을 쓴다
export function commandPlain(name) {
  const tail = String(name || "").split(" ").pop();
  let best = "";
  for (const key of Object.keys(EX.nos3_commands)) {
    if ((tail === key || tail.endsWith(`_${key}`)) && key.length > best.length) best = key;
  }
  return best ? EX.nos3_commands[best] : null;
}

// NOS3 텔레메트리 → {name, group, kind}. 패킷 이름("CFS CFE_ES_HKPACKET")의 앞부분으로 장치를 찾는다
export function telemetryPlain(name) {
  const [target = "", packet = ""] = String(name || "").split(" ");
  const keys = Object.keys(EX.nos3_apps).sort((a, b) => b.length - a.length);
  const key = keys.find((k) => packet.startsWith(k)) || keys.find((k) => target === k || target.startsWith(k));
  const app = key ? EX.nos3_apps[key] : null;
  const kind = /DATA/.test(packet) ? "측정값" : /HK/.test(packet) ? "상태 요약" : "";
  return app ? { name: app.name, group: app.group, kind } : null;
}

// DB 값 쉬운 말: "STAGED" → "운용 대기". 모르는 값은 그대로
export function dbValue(v) {
  return typeof v === "string" && EX.db_values[v] ? EX.db_values[v] : null;
}

export function glossary() {
  return EX.glossary || [];
}

// 용어에 점선 밑줄과 풀이 말풍선. 용어집에 없으면 글자만
export function term(word, label = word) {
  const g = (EX.glossary || []).find((x) => String(x.term) === word || String(x.term).split(" / ").includes(word));
  return g ? el("abbr", { class: "term", title: g.plain, tabindex: "0" }, label) : document.createTextNode(label);
}

// "이 시스템은" 카드: 무엇 · 하는 일 · 정상일 때 · 이상하면
export function systemCard(node, zoneLevel) {
  const s = systemOf(node);
  if (!s) return null;
  const lv = levelOf(zoneLevel);
  const row = (k, v, cls) => el("div", { class: `sys-row ${cls}` }, el("dt", {}, k), el("dd", {}, v));
  return el("section", { class: "sys-card" },
    el("div", { class: "sys-what" }, s.what),
    el("dl", {},
      row("하는 일", s.does, "does"),
      row("정상일 때", s.normal, "normal"),
      row("이상하면", s.watch, "watch"),
      ...(lv ? [row("놓인 곳", `${lv.name} — ${lv.about}`, "where")] : [])));
}

// 용어집 서랍
export function glossaryList(filter = "") {
  const q = filter.trim();
  const items = glossary().filter((g) => !q || String(g.term).includes(q) || String(g.plain).includes(q));
  if (!items.length) return [el("p", { class: "muted" }, "찾는 용어가 없다.")];
  return items.map((g) => el("div", { class: "gl-item" }, el("dt", {}, g.term), el("dd", {}, g.plain)));
}

// 시점 배지: 이 값을 현실에서 누가 알 수 있나(ground 지상국 · sim 시뮬레이터만 · sat 위성 보고)
export function viewBadge(key) {
  const v = EX.views[key];
  if (!v) return document.createTextNode("");
  return el("span", { class: `view-badge v-${key}`, title: v.plain }, v.name);
}

// 정책 흐름의 공급망 근거: {stage, why, p(차단 원칙 번호)}
export function flowWhy(id) {
  return EX.flows[id] || null;
}

export function principle(p) {
  return EX.principles[String(p)] || null;
}

export function stages() {
  return EX.stages || [];
}

// 업무 단계 이름 → 그 단계가 쓰는 정책 흐름 ID들
export function stepFlows(step) {
  return EX.workflow_steps[step] || [];
}

export function dbLinks() {
  return EX.db_links || [];
}

// SPARTA(우주 공격 전술·기법 목록) 대응. 기법 번호 → {id, en, ko, tactic}
export function spartaTech(id) {
  const sp = EX.sparta || {};
  const t = (sp.techniques || {})[id];
  if (!t) return null;
  return { id, en: t.en, ko: t.ko, tactic: (sp.tactics || {})[id.split("-")[0]] || "" };
}

// 차단 흐름이 막는 SPARTA 기법들
export function spartaOfFlow(flowId) {
  return (((EX.sparta || {}).flows || {})[flowId] || []).map(spartaTech).filter(Boolean);
}

export function spartaAttacks() {
  return (EX.sparta || {}).attacks || [];
}

export function spartaAttacker() {
  return (EX.sparta || {}).attacker || null;
}

export function spartaSource() {
  return (EX.sparta || {}).source || "SPARTA";
}

// 기법 꼬리표: 전술 · 번호. 누르면 SPARTA 기법 쪽을 새 탭으로 연다
export function spartaChip(id, withName = false) {
  const t = spartaTech(id);
  if (!t) return document.createTextNode("");
  const url = String((EX.sparta || {}).url || "").replace("{id}", id);
  return el("a", { class: "sparta-chip", href: url, target: "_blank", rel: "noopener noreferrer",
    title: `SPARTA ${id} · ${t.tactic}\n${t.en}\n${t.ko}` },
  el("span", { class: "sp-tac" }, t.tactic), el("b", {}, id), withName ? el("span", { class: "sp-name" }, t.ko) : "");
}
