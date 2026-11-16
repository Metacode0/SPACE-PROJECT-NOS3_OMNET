# 웹 통제 콘솔

실제 Docker 컨테이너가 INET 시뮬레이션 망을 지나는 모습을 브라우저 한 화면에서 보고 조작한다. 기본은 [live_ot](../live_ot/README.md)(OT 구조, 55노드)다. `--live`로 다른 실행 폴더를 고른다.

```bash
cd Digital_tiwn_by_omnet   # 저장소 루트
./console/run.sh
```

```bash
./console/run.sh --live live_02
```

실행 폴더의 `console.yaml`이 원본(`sot`), 제목, 관측점 pcap(`pcaps`), 방화벽 차단 로그(`drops`)를 정한다.

네트워크 화면은 Qtenv 창에서 보고, 브라우저는 오른쪽 패널(패킷·흐름·셸·Wireshark)로 쓴다. 브라우저 토폴로지는 [토폴로지] 버튼으로 켠다.

실행하면 `웹 콘솔(live_ot, sot/ot_target): http://localhost:8080/?token=…`이 출력된다. 이 주소를 Windows 브라우저에서 연다.

## 화면

| 영역 | 내용 |
| --- | --- |
| 머리 | 시뮬레이션 시계: 상태(실행 중, 멈춤, 끝남, 꺼짐), 시뮬레이션 시각과 시간 한도(`omnetpp.ini`의 `sim-time-limit`)까지의 진행, 할 일. 프로세스가 살아 있어도 10초 넘게 새 패킷이 없으면 "멈춤", 한도에 닿으면 "끝남"이다. 그 아래 컨테이너 수, INET 연결(tc) 수, 패킷 수, 방화벽 차단 수, 연속 트래픽 성공·실패 |
| 우주 구간 | 지상국에서 본 위성 앙각 띠. 지금 패스(또는 다음 패스)를 크게 그리고 AOS·LOS 시각, 최고 앙각, 지금 위치(점)를 보인다. 왼쪽은 패스 중이면 LOS까지, 아니면 다음 패스까지 남은 시간이다. 오른쪽은 NOS3 시각 차, 42 궤도가 지금 epoch에 맞는지, `nos3.sh follow`가 도는지다. 궤도 식은 컨테이너 FDS와 같은 `live_ot/services/ot_sim.py`를 쓴다. 시나리오(`runtime/scenario.json`)가 있는 실행 폴더에서만 보인다 |
| 토폴로지 | [토폴로지] 버튼으로 펼친다. 원본(SoT)과 같은 배치다. 패킷이 지날 때 경로 링크가 프로토콜 색으로 강조되고 점이 이동한다. 노드를 누르면 주소, MAC, TAP, 흐름, [셸 열기], [이 노드 패킷만]이 보인다 |
| 패킷 | 관측점·노드·검색어로 거르고, 종류 토글(HTTP, PostgreSQL, OT 장비, NOS3, 방화벽 차단, TCP 제어, 기타 UDP·IP, ICMP, ARP)로 켜고 끈다. 토글의 숫자는 브라우저가 기억하는 패킷 수다. 행은 두 줄(출발 → 도착과 흐름 ID, 내용)이다. 일시정지하면 그사이 들어온 수가 버튼에 보인다. 행을 누르면 계층별 해석과 16진수: Ethernet, ARP, IPv4(둘째 IP 조각 포함), ICMP, TCP, UDP, HTTP, PostgreSQL, **CCSDS**(OT 장비), **Modbus/TCP**(레지스터를 압력·온도로), **ACU 명령**, **NOS3 연계**(cFS 명령·텔레메트리, TC·TM 전송 프레임, SDLS 보안 머리, COSMOS 정의로 푼 필드). 방화벽 차단은 빨간 행이다 |
| 흐름 | 정책 흐름 39개의 판정. 위에 통과·실패·건너뜀·판정 전 수, 분류 토글(업무, OT 장비, 우주 링크, NOS3, 차단)과 분류별 실패 수. 실패·건너뜀 행 아래에 이유(명령 출력)가 보인다. 우주 링크 흐름은 위성이 안 보이면 건너뛰고, NOS3 흐름은 탐침을 보낼 수 없어 최근 120초 안에 관측점에서 보였는지로 판정한다. [실패만 다시 판정], 연속 트래픽 간격. 시뮬레이션이 멈추거나 끝나면 경고 줄이 나온다 |
| 컨테이너 | 실제 컨테이너 표: 구역, 주소, 상태(실행 중, INET 연결 없음, 멈춤), 콘솔이 본 보낸·받은 패킷 수, [트래픽]·[셸]·[패킷]. [트래픽]은 종류별 보낸·받은 수와 바이트, 주고받은 상대(모델 밖 주소 포함), 그 컨테이너가 낀 정책 흐름과 판정을 연다 |
| NOS3 | `console.yaml`에 `nos3:`가 있는 실행 폴더(live_ot)에서만 보인다. **명령이 위성까지 가는 길**과 **텔레메트리가 COSMOS까지 오는 길**을 관측점마다 센다. 왼쪽 레일 굵기가 첫 구간 대비 지난 비율이다. 구간마다 수, 최근 10초 속도, 앞 구간 대비 비율, 마지막으로 본 때. 보낸 명령(위성 도달 여부), COSMOS가 받은 텔레메트리(패킷별 수·순서 끊김), 패스 중 잃은 TM 프레임 수. 버튼: NOOP 명령 보내기, 텔레메트리 켜기, COSMOS 수신 집계 보기, 시각·위치 차 재기(`nos3.sh`의 정해진 명령만 부른다) |
| 셸 | 컨테이너 안의 실제 셸(xterm.js). 노드마다 탭으로 연다. 위의 빠른 명령(그 컨테이너가 시작하는 정책 흐름, 장비 손 명령)을 누르면 셸에 명령 글자가 들어가고, 실행은 Enter로 한다 |
| Wireshark | 관측점 표: 지금 크기, pcap [받기], 실시간 스트림 PowerShell [명령 복사]. 모든 관측점 합침 받기 |
| 실행 | 시뮬레이션 상태와 할 일, Qtenv로 시작·화면 없이 시작(Cmdenv)·정지, 관측점 pcap 크기, 방화벽별 차단 수 |
| 단축키 | `1`–`7` 탭, `/` 패킷 검색, 스페이스 패킷 일시정지, `Esc` 트래픽 상세 닫기(입력 칸·셸 안에서는 쓰지 않는다) |

![우주 구간 앙각 띠: 패스 중](../docs/diagrams/console_pass_strip.png)

## Wireshark와 함께 쓰기

- **내려받기**: [Wireshark] 탭에서 pcap을 받아 연다.
  - 형식은 pcap(LINKTYPE_ETHERNET)이다.
  - 관측점은 `console.yaml`의 pcap이다. live_ot는 WAN core 2대, 방화벽 5대(대전 경계, 경남·전남 DMZ, 경남·전남 제어망), 우주 구간 2곳(지상국 안테나·RF와 위성 통신 탑재체의 유선 쪽)이다. 위성 쪽 pcap에는 무선 구간을 통과한 상향 TC만, 지상국 쪽에는 통과한 하향 TM만 찍힌다.
  - OT 포트: 502는 Wireshark가 Modbus/TCP로 바로 해석한다. CCSDS(5001·5100)와 ACU(5200)는 TCP 데이터로 보인다. CCSDS 데이터 필드는 JSON 문자열이라 바이트 창에서 읽힌다. 헤더까지 풀어 보려면 웹 콘솔 패킷 상세를 쓴다.
- **실시간**: Windows에 Wireshark를 설치한 뒤 PowerShell에서 탭에 나온 명령을 실행한다. 형식은 `curl.exe -sN "http://localhost:8080/pcap/wan/live?token=…" | & "C:\Program Files\Wireshark\Wireshark.exe" -k -i -`이다.
- **443 해석**: 이 실험의 443은 TLS 없는 임시 HTTP다. 분석 → Decode As…에서 TCP 443을 HTTP로 바꾸거나, [decode_as_entries](static/wireshark/decode_as_entries)를 설정 프로필 폴더에 넣는다.
- **FCS**: INET pcap에는 FCS 4바이트가 붙어 있다. 필요하면 Ethernet 설정에서 "Assume packets have FCS"를 켠다.

## 보안

이 콘솔은 컨테이너 셸을 연다. 그래서 다음 세 가지로 접근을 막는다.

- `127.0.0.1`에만 연다.
- 실행할 때마다 새 토큰을 만든다. 토큰이 없으면 401로 거절한다. 토큰은 주소(`?token=`), 쿠키, `X-DT-Token` 머리글 중 하나로 받는다. 첫 화면 응답이 토큰을 httponly 쿠키에 남긴다.
- 웹소켓은 Origin이 `http://localhost:<포트>`나 `http://127.0.0.1:<포트>`일 때만 받는다. 다른 사이트에서 오는 연결은 403으로 거절한다. 브라우저에 열린 다른 웹페이지가 localhost로 셸을 여는 것을 막기 위해서다.

## 구성

| 파일 | 역할 |
| --- | --- |
| `run.sh` | 저장소 루트에서 `server.py`를 실행한다. 인자는 그대로 넘긴다 |
| `server.py` | aiohttp 서버 |
| `space.py` | 우주 구간 상태(`/api/space`): 앙각 표본, 패스(AOS·LOS 이분법 0.5 s), NOS3 동기 상태 |
| `nos3_link.py` | NOS3 연계 해석과 집계: 우주 패킷, TC·TM 전송 프레임(동기 표지·SDLS 머리·빈 패킷), COSMOS 정의(`$NOS3_DIR/gsw/cosmos`의 `cmd_tlm/*.txt`)에서 읽는 패킷 이름·필드, 구간별 수·비율·명령 도달·텔레메트리 끊김(`/api/nos3`) |
| `dissect.py` | 계층별 해석기. 외부 라이브러리를 쓰지 않는다. CLI 패킷 콘솔(`tools/pcap/packet_console.py`)도 OT 해석에 이 코드를 쓴다 |
| `static/` | 화면(index.html, app.js, app.css) |
| `static/vendor/` | xterm.js 5.5.0, addon-fit 0.10.0. npm에서 받아 고정했고 sha256은 [VERSIONS.md](static/vendor/VERSIONS.md)에 있다. 브라우저가 CDN에 접속하지 않는다 |

## 확인한 것 (2026-11-10)

live_ot(리허설 결과로 확인):

- **모델:** 48노드·31흐름, 노드 이름은 SoT 한국어 이름, 구역 이름은 Qtenv 판 이름과 같다.
- **패킷:** CCSDS·Modbus·ACU 해석. 예: `레지스터 응답 · 챔버 압력 8.36e+02 mbar, 챔버 온도 25.9 °C`, `TC HK_REQ (APID 0x081, seq 160)`.
- **차단:** 차단 로그 70건(대전 경계 28, 경남 DMZ 21, 경남 제어 14, 전남 DMZ 7)이 흐름 ID(N1 등)와 함께 빨간 행으로 보였다.
- **화면:** 헤드리스 Chromium에서 패킷·흐름·노드 탭을 렌더링했고 JS 오류는 0개였다.

live_02:

- **흐름:** 콘솔 API로 시뮬레이션을 시작하고 흐름 14/14가 통과했다. 연속 트래픽 121건이 모두 성공했다.
- **패킷 스트림:** 실제 SQL이 해석된다. 예: `dev-api → dev-db [F0c] SQL select 'flow-F0c'`
- **셸:** 웹소켓 셸에서 INET을 거친 요청 응답을 확인했다.
- **보안:** 토큰 없는 요청은 401, 다른 Origin은 403으로 거절됐다.
- **화면:** 헤드리스 Chromium에서 렌더링했고 JS 오류는 0개였다.

시험: `python3 -m pytest -q tests/pcap` (우주 구간: `tests/pcap/test_console_space.py`)
