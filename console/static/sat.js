// [위성] 탭: 위성이 지금 어디 있는지(하늘 지도·세계 지도·문장)와 위성이 보낸 상태값(전원·위치·자세…)을 쉬운 말로.
// 위치는 서버(/api/space)가 컨테이너 FDS·INET과 같은 궤도 식으로 계산한 값, 상태값은 NOS3 텔레메트리(/api/nos3의 status)다.
import { el, svg, svgText, fmtCount } from "./dom.js";
import { LAND } from "./world.js";
import { term, viewBadge } from "./explain.js";

const R = 1;                         // 하늘 지도 반지름(지평선)
const rOf = (elev) => (R * (90 - Math.max(0, Math.min(90, elev)))) / 90;
const skyXY = (az, elev) => {
  const r = rOf(elev), a = (az * Math.PI) / 180;
  return [r * Math.sin(a), -r * Math.cos(a)];
};
const COMPASS = ["북", "북동", "동", "남동", "남", "남서", "서", "북서"];
const dirWord = (az) => COMPASS[Math.floor((((az % 360) + 360) % 360 + 22.5) / 45) % 8];

// 표본 [t, a, b] 사이를 직선으로 이어 t의 값. 각도(방위·경도)는 360을 넘어가는 것을 고려한다
function sampleAt(list, t, wrap = [false, false]) {
  if (!list || !list.length) return null;
  if (t <= list[0][0]) return list[0].slice(1);
  for (let i = 1; i < list.length; i++) {
    if (list[i][0] >= t) {
      const p = list[i - 1], q = list[i], k = (t - p[0]) / (q[0] - p[0] || 1);
      return [1, 2].map((j, n) => {
        let d = q[j] - p[j];
        if (wrap[n] && Math.abs(d) > 180) d -= Math.sign(d) * 360;
        let v = p[j] + d * k;
        if (wrap[n]) v = ((v + 540) % 360) - 180;
        return v;
      });
    }
  }
  return list[list.length - 1].slice(1);
}

function fmtMin(sec) {
  const s = Math.max(0, Math.round(sec)), m = Math.floor(s / 60);
  return m ? `${m}분 ${s % 60}초` : `${s}초`;
}

// ---------------------------------------------------------------- 문장
function nowSentence(sp, dt, clock, dayClock) {
  // 하늘 경로 표본은 그 패스 앞뒤 구간만 있다. 그 밖이면(다음 패스가 몇 시간 뒤) 받은 순간의 방위·앙각을 쓴다
  const sky = sp.sky || [];
  const inSky = sky.length > 1 && dt >= sky[0][0] && dt <= sky[sky.length - 1][0];
  const azel = inSky ? sampleAt(sky, dt, [true, false]) : null;
  const az = azel ? ((azel[0] % 360) + 360) % 360 : sp.az;
  const elev = azel ? azel[1] : sp.el;
  const dir = dirWord(az), mask = sp.mask;
  const cur = (sp.passes || []).find((p) => p.aos <= dt && dt < p.los);
  const next = (sp.passes || []).find((p) => p.aos > dt) || sp.next_far || null;
  let lead, cls;
  if (cur && elev >= mask) {
    lead = [`위성은 지금 `, el("b", {}, `${dir}쪽 하늘 ${elev.toFixed(0)}° 높이`), `에 떠 있다. 지상국에서 보이므로 교신할 수 있다.`];
    cls = "live";
  } else if (elev >= 0) {
    lead = [`위성이 `, el("b", {}, `${dir}쪽 지평선 가까이(${elev.toFixed(1)}°)`), ` 있다. 차폐각 ${mask}°보다 낮아 교신하지 않는다.`];
    cls = "near";
  } else {
    lead = [`위성은 지금 `, el("b", {}, `${dir}쪽 지평선 아래(${Math.abs(elev).toFixed(0)}° 아래)`), `에 있어 지상국에서 보이지 않는다.`];
    cls = "below";
  }
  let follow;
  if (cur) {
    follow = `${fmtMin(cur.los - dt)} 뒤(${clock(cur.los)}) ${sp.sky_words ? `${sp.sky_words.set}쪽으로 ` : ""}진다. 이번 패스는 최고 ${cur.max_el}°까지 오른다.`;
  } else if (next) {
    const w = sp.sky_words;
    const wait = next.aos - dt > 3600 ? `${Math.floor((next.aos - dt) / 3600)}시간 ${Math.round(((next.aos - dt) % 3600) / 60)}분` : fmtMin(next.aos - dt);
    follow = `다음 교신: ${dayClock ? dayClock(next.aos) : clock(next.aos)} (${wait} 뒤)` +
      (w ? ` ${w.rise}쪽에서 떠서 ${w.peak}쪽 하늘 ${next.max_el}°까지 올랐다가 ${w.set}쪽으로 진다` : ` 최고 ${next.max_el}°`) +
      ` (약 ${Math.round((next.los - next.aos) / 60)}분).`;
  } else {
    follow = "36시간 안에는 이 지상국 하늘을 지나지 않는다.";
  }
  return { az, elev, cls, node: el("div", { class: `sat-now ${cls}` },
    el("div", { class: "sat-head" }, "지금 위치", viewBadge("ground")),
    el("p", { class: "sat-lead" }, ...lead), el("p", { class: "sat-follow" }, follow)) };
}

function facts(sp, pos) {
  const on = sp.orbit_numbers || {};
  const sub = pos ? `${pos[0] >= 0 ? "북위" : "남위"} ${Math.abs(pos[0]).toFixed(1)}°, ${pos[1] >= 0 ? "동경" : "서경"} ${Math.abs(pos[1]).toFixed(1)}°` : "–";
  const item = (k, v, t, view) => el("div", { class: "fact", title: t || "" }, el("dt", {}, k, " ", viewBadge(view)), el("dd", {}, v));
  return el("dl", { class: "sat-facts" },
    item("지상국까지 거리", `${fmtCount(sp.range_km)} km`, "지상국에서 위성까지 직선거리. 머리 위일 때 가장 가깝다", "ground"),
    item("고도", `${sp.orbit.altitude_km} km`, "땅에서 위성까지 높이(시나리오 궤도)", "sim"),
    item("속도", on.speed_kms ? `${on.speed_kms} km/s` : "–", "지구를 도는 빠르기(시나리오 궤도)", "sim"),
    item("지구 한 바퀴", on.period_min ? `${on.period_min}분` : "–", "궤도를 한 바퀴 도는 데 걸리는 시간", "sim"),
    item("위성 바로 아래", sub, "직하점: 위성 바로 아래 땅의 위치(시뮬레이터의 진짜 위치)", "sim"));
}

// ---------------------------------------------------------------- 하늘 지도(지상국에서 올려다본 하늘)
function skyPlot(sp, dt, now, clock) {
  const s = svg("svg", { viewBox: "-1.32 -1.32 2.64 2.64", class: "sky", role: "img", "aria-label": "지상국에서 올려다본 하늘" });
  s.append(svg("circle", { r: R, class: "sky-disc" }));
  for (const e of [30, 60]) s.append(svg("circle", { r: rOf(e), class: "sky-ring" }));
  s.append(svg("circle", { r: rOf(sp.mask), class: "sky-mask" }));
  for (const a of [0, 90, 180, 270]) {
    const [x, y] = skyXY(a, 0);
    s.append(svg("line", { x1: 0, y1: 0, x2: x, y2: y, class: "sky-spoke" }));
    const [lx, ly] = skyXY(a, -14);
    s.append(svgText({ x: lx * 1.08, y: ly * 1.08 + 0.05, class: "sky-dir", "text-anchor": "middle" }, ["북", "동", "남", "서"][a / 90]));
  }
  s.append(svgText({ x: 0.02, y: -rOf(30) - 0.03, class: "sky-lbl" }, "30°"),
    svgText({ x: 0.02, y: -rOf(60) - 0.03, class: "sky-lbl" }, "60°"),
    svgText({ x: 0, y: 0.05, class: "sky-lbl", "text-anchor": "middle" }, "머리 위"));

  const sky = (sp.sky || []).filter((p) => p[2] >= 0);
  if (sky.length > 1) {
    const pts = (list) => list.map(([, a, e]) => skyXY(a, e).map((v) => v.toFixed(3)).join(",")).join(" ");
    const past = sky.filter((p) => p[0] <= dt), future = sky.filter((p) => p[0] >= dt);
    if (past.length > 1) s.append(svg("polyline", { points: pts(past), class: "sky-path past" }));
    if (future.length > 1) s.append(svg("polyline", { points: pts(future), class: "sky-path" }));
    const p = sp.sky_pass;
    if (p) {   // 뜨는 곳·지는 곳(차폐각을 지나는 때)
      for (const [t, label] of [[p.aos, "뜸"], [p.los, "짐"]]) {
        const ae = sampleAt(sp.sky, t, [true, false]);
        if (!ae) continue;
        const [x, y] = skyXY(ae[0], Math.max(sp.mask, ae[1]));
        const side = x >= 0 ? 1 : -1;   // 점 옆(가로)에 둔다. 바깥쪽에는 방향 글자(북·동·남·서)가 있다
        s.append(svg("circle", { cx: x, cy: y, r: 0.035, class: "sky-edge" }),
          svgText({ x: x + side * 0.07, y: y + 0.03, class: "sky-time", "text-anchor": side > 0 ? "start" : "end" }, `${label} ${clock(t).slice(0, 5)}`));
      }
    }
  }
  if (now.elev >= 0) {
    const [x, y] = skyXY(now.az, now.elev);
    s.append(svg("circle", { cx: x, cy: y, r: 0.11, class: "sky-sat-halo" }), svg("circle", { cx: x, cy: y, r: 0.055, class: "sky-sat" }));
  } else {   // 지평선 아래: 가장자리에 방향만
    const [x, y] = skyXY(now.az, 0);
    s.append(svg("circle", { cx: x, cy: y, r: 0.05, class: "sky-sat below" }),
      svgText({ x: x * 0.82, y: y * 0.82 + 0.04, class: "sky-time", "text-anchor": "middle" }, "지평선 아래"));
  }
  return s;
}

// ---------------------------------------------------------------- 세계 지도(위성 궤적·지상국·교신 가능 범위)
const mx = (lon) => lon + 180, my = (lat) => 90 - lat;

function footprint(lat0, lon0, deg) {   // 지상국 중심, 지구 중심각 deg인 작은 원
  const p1 = (lat0 * Math.PI) / 180, l1 = (lon0 * Math.PI) / 180, d = (deg * Math.PI) / 180, out = [];
  for (let b = 0; b <= 360; b += 6) {
    const th = (b * Math.PI) / 180;
    const p2 = Math.asin(Math.sin(p1) * Math.cos(d) + Math.cos(p1) * Math.sin(d) * Math.cos(th));
    const l2 = l1 + Math.atan2(Math.sin(th) * Math.sin(d) * Math.cos(p1), Math.cos(d) - Math.sin(p1) * Math.sin(p2));
    out.push(`${mx((l2 * 180) / Math.PI).toFixed(2)},${my((p2 * 180) / Math.PI).toFixed(2)}`);
  }
  return out.join(" ");
}

function trackSegments(list) {   // 날짜 변경선(경도 ±180)을 넘는 곳에서 끊는다
  const segs = [];
  let cur = [];
  for (let i = 0; i < list.length; i++) {
    if (i && Math.abs(list[i][2] - list[i - 1][2]) > 180) {
      segs.push(cur);
      cur = [];
    }
    cur.push(list[i]);
  }
  if (cur.length) segs.push(cur);
  return segs.filter((g) => g.length > 1);
}

let ZOOM = false;   // false = 지구 전체, true = 지상국 주변(가로 100°)
const ZOOM_W = 100, ZOOM_H = 50;

function worldMap(sp, dt, gps) {
  const st0 = sp.station;
  let vb = "0 0 360 180", k = 1;
  if (ZOOM && st0) {
    const x0 = Math.max(0, Math.min(360 - ZOOM_W, mx(st0.lon) - ZOOM_W / 2));
    const y0 = Math.max(0, Math.min(180 - ZOOM_H, my(st0.lat) - ZOOM_H / 2));
    vb = `${x0} ${y0} ${ZOOM_W} ${ZOOM_H}`;
    k = ZOOM_W / 360;   // 표시·글자 크기를 화면에서 같게 유지
  }
  const s = svg("svg", { viewBox: vb, class: `world${ZOOM ? " zoomed" : ""}`, role: "img", "aria-label": "위성 궤적과 지상국" });
  s.append(svg("rect", { x: 0, y: 0, width: 360, height: 180, class: "w-sea" }), svg("path", { d: LAND, class: "w-land" }));
  for (let lon = -150; lon <= 150; lon += 30) s.append(svg("line", { x1: mx(lon), x2: mx(lon), y1: 0, y2: 180, class: "w-grid" }));
  for (let lat = -60; lat <= 60; lat += 30) s.append(svg("line", { x1: 0, x2: 360, y1: my(lat), y2: my(lat), class: `w-grid${lat ? "" : " eq"}` }));
  const st = sp.station;
  if (st && sp.footprint_deg) s.append(svg("polygon", { points: footprint(st.lat, st.lon, sp.footprint_deg), class: "w-foot" }));
  const ground = sp.ground || [];
  const pts = (g) => g.map(([, la, lo]) => `${mx(lo).toFixed(2)},${my(la).toFixed(2)}`).join(" ");
  for (const g of trackSegments(ground.filter((p) => p[0] <= dt))) s.append(svg("polyline", { points: pts(g), class: "w-track past" }));
  for (const g of trackSegments(ground.filter((p) => p[0] >= dt))) s.append(svg("polyline", { points: pts(g), class: "w-track" }));
  if (st) {
    const x = mx(st.lon), y = my(st.lat);
    const d = 2.6 * k;
    s.append(svg("path", { d: `M${x},${y - d}L${x + d},${y}L${x},${y + d}L${x - d},${y}Z`, class: "w-station" }),
      svgText({ x: x + 4 * k, y: y + 6 * k, class: "w-lbl", style: `font-size:${4.2 * k}px;stroke-width:${k}px` }, "고흥 지상국"));
  }
  if (gps) {   // NOS3 위성의 GPS가 알린 위치. 궤도 계산과 같은 궤적 위에 있으면 둘이 맞는 것이다
    const x = mx(gps.lon), y = my(gps.lat);
    s.append(svg("rect", { x: x - 1.8 * k, y: y - 1.8 * k, width: 3.6 * k, height: 3.6 * k, class: "w-gps" }));
  }
  const pos = sampleAt(ground, dt, [false, true]);
  if (pos) {
    const x = mx(pos[1]), y = my(pos[0]);
    s.append(svg("circle", { cx: x, cy: y, r: 5 * k, class: "w-sat-halo" }), svg("circle", { cx: x, cy: y, r: 2.4 * k, class: "w-sat" }),
      svgText({ x: x + 4 * k, y: y - 3 * k, class: "w-lbl sat", style: `font-size:${4.2 * k}px;stroke-width:${k}px` }, "위성"));
  }
  return { node: s, pos };
}

// ---------------------------------------------------------------- 위성 상태(텔레메트리)
function ageText(sec) {
  if (sec === null || sec === undefined) return "";
  if (sec < 2) return "방금";
  if (sec < 120) return `${Math.round(sec)}초 전`;
  if (sec < 7200) return `${Math.round(sec / 60)}분 전`;
  return `${(sec / 3600).toFixed(1)}시간 전`;
}

function statusCards(status) {
  if (!status || !status.received) {
    return [el("p", { class: "sat-empty" }, "아직 위성 상태값을 받은 적이 없다. 위성이 지상국 하늘을 지날 때(패스) ",
      el("b", {}, "NOS3 탭의 [텔레메트리 켜기]"), "를 누르면 들어온다.")];
  }
  return status.groups.map((g) => el("section", { class: "stat-card" },
    el("header", {}, el("h4", {}, g.title), el("span", { class: "muted" }, g.about)),
    g.readings.length
      ? el("dl", {}, ...g.readings.map((r) => el("div", { class: `stat-row ${r.state || ""}`, title: r.note || "" },
        el("dt", {}, r.label), el("dd", {}, r.value), el("small", {}, ageText(r.age)))))
      : el("p", { class: "muted" }, "이 묶음의 값은 아직 받지 못했다.")));
}

// ---------------------------------------------------------------- 그리기
export function renderSat(parts, sp, dt, clock, status, dayClock) {
  if (!sp) {
    parts.now.replaceChildren(el("p", { class: "muted" }, "이 실행 폴더에는 우주 구간(위성 시나리오)이 없다."));
    parts.sky.replaceChildren();
    parts.map.replaceChildren();
    parts.status.replaceChildren(...statusCards(status));
    return;
  }
  const now = nowSentence(sp, dt, clock, dayClock);
  const world = worldMap(sp, dt, status && status.gps);
  parts.now.replaceChildren(now.node, facts(sp, world.pos));
  parts.sky.replaceChildren(
    el("h3", {}, "지상국에서 올려다본 하늘 ", viewBadge("ground")),
    skyPlot(sp, dt, now, clock),
    el("p", { class: "sat-cap" }, "가운데가 머리 위, 바깥 원이 지평선이다. 점선 원(", term("차폐각", `차폐각 ${sp.mask}°`),
      ") 안으로 들어온 동안만 교신한다. 선은 이번(또는 다음) ", term("패스"), "의 길이다."));
  const zoomBtn = (on, label) => el("button", { class: `small${ZOOM === on ? " on" : ""}`, "aria-pressed": String(ZOOM === on),
    onclick: () => { ZOOM = on; renderSat(parts, sp, dt, clock, status, dayClock); } }, label);
  parts.map.replaceChildren(
    el("h3", { class: "map-head" }, el("span", {}, "지구 위 위치 ", viewBadge("sim"), " ", viewBadge("sat")),
      el("span", { class: "map-zoom" }, zoomBtn(false, "지구 전체"), zoomBtn(true, "지상국 주변"))),
    world.node,
    el("p", { class: "sat-cap" },
      el("i", { class: "key sat" }), "위성(궤도 계산) ",
      el("i", { class: "key track" }), "앞으로 갈 길(지난 길은 흐리게) ",
      el("i", { class: "key foot" }), term("교신 가능 범위"), " ",
      el("i", { class: "key gps" }), status && status.gps ? `NOS3 위성 GPS가 알린 위치(${ageText(status.gps.age)})` : "NOS3 GPS 위치(아직 없음)"));
  parts.status.replaceChildren(...statusCards(status));
}
