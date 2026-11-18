# 웹 콘솔 관제·평가 화면 개편 구현 계획

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [x]`) syntax for tracking.

**Goal:** 웹 콘솔에서 겹치는 요소를 덜어내고, 네트워크 그래프·상태 요약·모션을 고쳐 관제(지금 망이 어떤가)와 평가(정책 흐름이 기대대로인가)를 한 화면에서 읽게 한다.

**Architecture:** 서버 API는 그대로 두고(구역 메타 한 항목만 추가) 프런트엔드만 고친다. `app.js` 한 덩어리를 ES 모듈 셋(`dom.js` 도우미, `graph.js` 네트워크 그래프, `app.js` 나머지 화면)으로 나눈다. 그래프는 Qtenv 좌표를 버리고 방화벽 깊이로 직접 배치한다.

**Tech Stack:** 바닐라 JS(ES 모듈), SVG + HTML, CSS. 외부 라이브러리 추가 없음(오프라인 WSL → Windows 브라우저). 서버는 aiohttp, 시험은 pytest + 헤드리스 Chromium(Playwright).

**Spec:** 별도 문서 없음. 사용자 요청(2026-11-17): "불필요한 것이 너무 많다, 관제·평가하기 편하게, 그래프(LangGraph풍)와 모션, JS를 더 잘". 사용자가 고친 방향: 보라 톤이 아니다(첨부 화면은 예시일 뿐), 기존 화면이 바탕이다, 네트워크 부분을 중심으로. 아래 "설계 결정"은 질문 없이 진행하라는 답에 따라 내가 정한 것이다.

## Global Constraints

- 화면 글자는 모두 한국어, 노드는 SoT `label`로 부른다. ID는 툴팁·셸에만 남긴다.
- 기존 색 토큰(`--paper`, `--orbit` 등)과 밝은 바탕을 유지한다. 새 색은 토큰으로만 더한다.
- 외부 CDN·새 의존성 금지. `console/static/vendor/`는 건드리지 않는다.
- 좁은 창(Qtenv 옆 패널)에서도 지금처럼 쓸 수 있어야 한다. 그래프는 넓은 창(1200px 이상)에서만 기본으로 켠다.
- `prefers-reduced-motion`이면 움직임 없이 색만 바꾼다.
- 서버 API 응답의 기존 항목은 바꾸지 않는다(실행 중인 예전 서버에서도 화면이 떠야 한다).
- 커밋은 사용자가 요청할 때만 한다.

## 설계 결정

**덜어내는 것**
- [실행] 탭: 시작·정지 버튼은 머리의 시뮬레이션 상태 옆으로, pcap 크기는 [캡처] 탭(옛 Wireshark)으로, 방화벽별 차단 수는 그래프 방화벽 배지와 [흐름] 탭 한 줄로 옮긴다. 탭 7 → 6.
- 그래프 위에 뜨던 노드 카드: [노드] 탭 상세와 내용이 겹친다. 누르면 [노드] 탭 상세 하나로 열고, 주소·MAC·TAP·흐름 실행 버튼을 거기에 합친다. 그래프에는 가벼운 툴팁만 둔다.
- 머리 세 줄(동작/시계/점 목록) → 두 줄. 상태 점 다섯 개는 유지하되 "흐름 판정 막대"를 더한다.
- Wireshark 안내 세 줄은 접어 둔다.

**네트워크 그래프(가장 힘을 주는 곳)**
- 배치: 위에 WAN, 아래로 사이트 세 칸. 사이트 안은 "WAN에서 방화벽을 몇 개 지났는가"가 행이다(1 기업망, 2 DMZ·운영, 3 감시·제어, 4 우주 구간). 방화벽은 행 사이 틈에 놓여 세 사이트의 경계선이 가로로 맞는다.
- 구역은 점선 둥근 상자(이름은 테두리에 걸친다), 스위치는 아이콘, 단말은 둥근 카드(상태 점 + 이름), 스위치 아래 단말은 트리처럼 세로로 건다.
- 링크는 곡선. 최근 트래픽이 많을수록 굵다. 패킷이 지나면 프로토콜 색으로 물들고 점이 곡선을 따라 간다. 우주 링크는 점선.
- 상태: 컨테이너 꺼짐(빨강)·INET 연결 없음(주황), 방화벽 차단 수 배지, 실패한 흐름이 걸린 노드 표시.
- 조작: 휠 확대, 끌어 이동, 맞춤 버튼. 노드에 올리면 이웃만 남기고 흐려진다. 누르면 [노드] 탭 상세.
- 평가 연동: [흐름] 표의 행에 올리면 그 흐름의 경로가 판정 색으로 그래프에 그려진다. 패킷 행도 같다.

**평가**
- 머리의 판정 막대(통과/실패/건너뜀/판정 전 비율, "31/39")는 어느 탭에서나 보이고, 누르면 [흐름] 탭으로 간다.
- [흐름] 요약 숫자를 누르면 그 판정만 거른다(실패만 보기).

**모션(사용자 요청이라 기본보다 넉넉히, 그래도 뜻이 있는 것만)**
- 패킷 점과 링크 물들임, 도착 노드의 고리, 차단 때 방화벽의 붉은 고리.
- 판정이 바뀐 칸의 짧은 강조, 판정 막대 폭 전환, 숫자 변화.
- 처음 한 번 그래프가 구역 → 링크 순으로 나타난다. 탭 전환은 짧은 페이드.

## Review Focus

1. 예전 서버(재시작 전)에는 `zone_info`가 없다 → 구역 이름("경남 · L3.5 DMZ")에서 사이트·수준을 읽어 같은 그림이 나와야 한다.
2. 패킷의 `path`가 비었거나 모르는 링크 ID다 → 오류 없이 점만 생략한다.
3. 초당 수백 패킷(NOS3 텔레메트리) → 점은 40개로 묶이고 화면이 멈추지 않는다.
4. 좁은 창(500px)과 그래프 꺼짐 → 그래프 코드가 크기 0에서 NaN을 만들지 않는다.
5. 서버가 죽었다 → 머리에 "콘솔 서버에 닿지 않는다"가 보이고 그래프는 마지막 상태로 남는다.

각 항목은 Task 5의 브라우저 점검 스크립트에서 확인한다.

---

### Task 1: 서버가 구역 메타를 준다

**Files:** Modify `console/server.py` (`Model.as_json`), Test `tests/pcap/test_console_server.py`

**Interfaces — Produces:** `/api/model`의 `zone_info: {구역ID: {site: str|null, site_name: str|null, level: float, transit: bool}}`

- [x] 시험 `test_model_json_has_zone_info`: `server.Model(REPO/"sot/ot_target", REPO/"live_ot").as_json()["zone_info"]`에서 `gn-dmz == {"site": "gn", "site_name": "경남", "level": 3.5, "transit": False}`, `wan`의 `site is None`.
- [x] 실패 확인 → `as_json`에 항목 추가 → `pytest tests/pcap/test_console_server.py -q` 통과.

### Task 2: 모듈 분리와 그래프 모듈

**Files:** Create `console/static/dom.js`, `console/static/graph.js`; Modify `console/static/app.js`, `index.html`

**Interfaces — Produces**
- `dom.js`: `$`, `el`, `svg`, `svgText`, `api`, `withToken`, `wsUrl`, `TOKEN`, `fmtCount`, `fmtBytes`, `pad2`, `loadPref`, `savePref`, `REDUCED_MOTION`, `tween(node, value)`.
- `graph.js`: `createGraph(host: HTMLElement, model, {onSelect(id|null), colorOf(proto)})` →
  `{ packet(pkt), setStatus(status), setFailed(Set<nodeId>), showPath(src, dst, tone: "ok"|"bad"|"idle"), clearPath(), select(id|null), fit(), resize() }`
- 배치 함수 `layout(model)`은 DOM 없이 좌표만 만든다(순수 함수).

- [x] `dom.js`로 도우미를 옮기고 `app.js`를 `<script type="module">`로 바꾼다. 동작이 같은지 브라우저에서 본다.
- [x] `graph.js`: 방화벽 깊이 계산(WAN 노드에서 BFS, 방화벽을 지날 때 +1) → 행·열 배치 → 구역·노드·링크 그리기.
- [x] 확대·이동·맞춤, 올리면 이웃 강조, 툴팁, 선택.
- [x] `packet()`(물들임·점·도착 고리·차단 고리), 링크 굵기 감쇠, `setStatus`, `setFailed`, `showPath`.
- [x] `app.js`의 옛 토폴로지 코드(`drawIcon`~`animate`, `showNode`)를 지우고 그래프에 잇는다.

### Task 3: 화면 정리

**Files:** Modify `index.html`, `app.js`, `app.css`

- [x] 머리 두 줄, 시뮬레이션 시작·정지 버튼 이동, 판정 막대, 패킷 속도 스파크라인.
- [x] [실행] 탭 삭제, [Wireshark] → [캡처], [컨테이너] → [노드]. 단축키 `1`–`6`, `g` 그래프 켜고 끄기.
- [x] 노드 상세에 주소·MAC·게이트웨이·TAP·기능과 흐름 [판정] 버튼을 합친다. 그래프에서 누르면 열린다.
- [x] [흐름]: 요약 숫자로 판정 거르기, 방화벽별 차단 줄, 행에 올리면 경로 강조.

### Task 4: 모션과 CSS

**Files:** Modify `app.css`, `app.js`, `graph.js`

- [x] 그래프 첫 등장, 판정 변화 강조, 숫자 전환, 탭 페이드, 새 패킷 행. 모두 `prefers-reduced-motion`에서 꺼진다.

### Task 5: 점검과 문서

**Files:** Modify `console/README.md`, `docs/images/console_full.png`(다시 찍는다)

- [x] `pytest tests/pcap -q` 통과.
- [x] 헤드리스 Chromium으로 8091 시험 서버를 열어: JS 오류 0, 넓은 창·좁은 창 화면, 탭 여섯 개, 노드 누르기, 흐름 행 올리기, Review Focus 다섯 항목.
- [x] `console/README.md`의 화면 표와 단축키를 새 구성으로 고친다.

## 실행 기록(2026-11-17)

- 새 패킷 행의 등장 모션은 넣지 않았다. 초당 수백 행에서는 정보가 아니라 소음이다.
- `docs/images/console_full.png`는 다시 찍지 않았다. 점검할 때 시뮬레이션이 멈춰 있어(패스 없음) 대표 화면으로 맞지 않는다.
- 점검: `pytest tests/pcap` 40개 통과. 헤드리스 Chromium(1600×900, 520×900)에서 JS 오류 0, 탭 여섯 개, 노드 누르기, 흐름 행 경로, 확대·맞춤, 그래프 켜고 끄기, `zone_info` 없는 모델과 같은 배치, 모르는 링크·빈 경로 패킷, 초당 400개 2초(60fps), live_02 망.

## 2차 개편(2026-11-17, 사용자 피드백 뒤)

사용자: "디자인이 기존이랑 똑같다, 상단이 우주와 관련성이 떨어진다, 전문가급으로, 관련 디자인을 찾아보라."

조사한 것과 가져온 것:
- Astro UXDS(우주 운용 소프트웨어 디자인 시스템): 짙은 남색 바탕, 여섯 단계 상태 색(정상 #56f000, 대기 #2dccff, 주의 #fce83a, 경고 #ffb302, 위험 #ff3838, 꺼짐), 항상 어두운 전역 상태 줄과 교신(AOS·LOS) 시계. 색 값은 공개된 `@astrouxds/astro-web-components` 스타일시트에서 확인했다.
- OT 보안 콘솔(Tenable OT 네트워크 지도, Dragos): Purdue 수준으로 묶은 자산 지도, 자산을 고르면 통신 상대가 보인다.
- NOC 지도(NetQ, Site24x7, MikroWizard): 벽 화면은 어두운 테마, 장비 상태 고리, 링크 트래픽 표시, 지도 위의 경보.
- 임무 관제(Open MCT, Alén MCS): 패스 타임라인을 다른 패널과 한 화면에 둔다.

바꾼 것: 어두운 테마를 기본으로(밝은 테마는 토큰만 바꿔 남김), 머리를 임무 상태 줄로(시뮬레이션 시계, 위성 교신 시계), 상태 요약 줄(고리·등불·판정 막대·NOS3 동기), 우주 구간 띠를 그래프 아래로 옮기고 그래프의 무선 링크가 패스 상태를 따르게 함, 프로토콜 색을 상태 색과 분리, Pretendard 글꼴 번들.

## 네트워크 점검 명령 복사(2026-11-17, 사용자 요청)

사용자: "외부 노드 명령어 네트워크 ttl 등 명령어 좀더 복붙 가능하게", 이어서 "atk-it 에서 가능한 명령어만".

- `console/netcmds.py`: 노드 셸의 망 점검 명령을 만든다. 컨테이너에 실제로 있는 도구(PROBE로 물어본다)만 쓴다 — busybox 노드는 ip/ping/traceroute/arping/nc, python3만 있는 OT 장비는 /proc 파일과 소켓 TTL 한 줄. 명령에 실제 주소를 넣어 붙여 넣으면 바로 돈다. 정책 흐름으로 이어진 상대(허용 하나·차단 하나)를 고르고, 없으면 서버가 같은 구역·다른 사이트의 실제 노드를 보기로 채운다(sample_peers).
- 명령 종류: 주소·경로·이웃(ip addr/route/neigh, 또는 /proc/net/arp), 처음 TTL(/proc/sys/net/ipv4/ip_default_ttl), 게이트웨이 왕복(ping, arping), 홉 추적(traceroute, ping -t로 TTL 1·3 올리기), 포트 열림(nc, 또는 python 소켓 TTL).
- 프런트: 빠른 명령과 노드 상세에 종류별로 묶어 [복사] 버튼·명령 글자·설명을 보인다(dom.js copyButton). 겹치던 ping·traceroute는 node_banner.py business_pairs에서 뺐다.
- 점검: atk-it(대전 L4, 정책 흐름 없음) → 같은 망 10.10.40.10과 막혀야 하는 10.20.35.10로 ping/TTL/traceroute/nc가 실제 주소로 나오고 복사 버튼이 클립보드에 넣는 것을 헤드리스로 확인. 시험 46개 통과.
