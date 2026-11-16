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
| 위쪽 상태 칩 | 시뮬레이션(Cmdenv/Qtenv/정지), 컨테이너 수, INET 연결(tc) 수, 패킷 수, 방화벽 차단 수, 연속 트래픽 성공·실패 |
| 우주 구간 | 지상국에서 본 위성 앙각 띠. 지금 패스(또는 다음 패스)를 크게 그리고 AOS·LOS 시각, 최고 앙각, 지금 위치(점)를 보인다. 왼쪽은 패스 중이면 LOS까지, 아니면 다음 패스까지 남은 시간이다. 오른쪽은 NOS3 시각 차, 42 궤도가 지금 epoch에 맞는지, `nos3.sh follow`가 도는지다. 궤도 식은 컨테이너 FDS와 같은 `live_ot/services/ot_sim.py`를 쓴다. 시나리오(`runtime/scenario.json`)가 있는 실행 폴더에서만 보인다 |
| 토폴로지 | 원본(SoT)과 같은 배치다. 패킷이 지날 때 경로 링크가 색으로 강조되고 점이 이동한다. 파랑은 HTTP 443, 초록은 PostgreSQL 5432, 보라는 OT·우주(CCSDS·Modbus·ACU), 회색은 그 밖이다. 노드를 누르면 주소, MAC, TAP, 흐름, [셸 열기], [이 노드 패킷만]이 보인다 |
| 노드 | 실제 컨테이너 목록(한국어 이름, 구역 예: `경남 · L1 기본 제어`, 주소, 상태). 노드마다 [트래픽]·셸·패킷 버튼. [트래픽]은 콘솔이 관측점 pcap에서 본 그 컨테이너의 패킷을 센다: 종류(프로토콜)별 보낸·받은 수와 바이트, 주고받은 상대(모델 밖 주소도 보인다), 그 노드가 낀 정책 흐름과 판정 |
| 패킷 | 관측점·노드·종류·내용으로 거른다. 행을 누르면 계층별 상세와 16진수가 보인다. 해석: Ethernet, ARP, IPv4, ICMP, TCP, HTTP, PostgreSQL, **CCSDS 우주 패킷**(TC/TM, APID, 순서번호, 데이터. 우주 링크 UDP 8010·8011의 비컨·TM 포함), **Modbus/TCP**(레지스터를 압력·온도로 풀어 보임), **ACU 명령**. **NOS3 연계**(cFS 명령·텔레메트리 우주 패킷, CCSDS TC·TM 전송 프레임, SDLS 보안 머리. 패킷 이름과 필드는 NOS3 COSMOS 정의에서 읽어 GPS 위치·카운터 같은 값까지 풀어 보임), 둘째 IP 조각. 방화벽 차단은 빨간 행으로 섞여 나온다(방화벽, 들어온·나갈 구역, 사유) |
| NOS3 연계 | `console.yaml`에 `nos3:`가 있는 실행 폴더(live_ot)에서만 보인다. **명령이 위성까지 가는 길**(COSMOS → CryptoLib → 지상국 안테나 → 위성)과 **텔레메트리가 COSMOS까지 오는 길**(위성 → 지상국 → CryptoLib → COSMOS)을 관측점마다 센다. 왼쪽 레일 굵기가 첫 구간 대비 지난 비율이라 어디서 잃는지 굵기로 보인다. 구간마다 수, 최근 10초 속도, 앞 구간 대비 비율, 마지막으로 본 때. 아래에 보낸 명령(이름·인자, 위성 도달 여부), COSMOS가 받은 텔레메트리(패킷별 수·순서 끊김), 패스 중 우주 링크에서 잃은 TM 프레임 수. 버튼: NOOP 명령 보내기, 텔레메트리 켜기, COSMOS 수신 집계 보기, 시각·위치 차 재기(`nos3.sh`의 정해진 명령만 부른다) |
| 업무 흐름 | 원본 정책의 흐름을 하나씩 또는 전체 실행한다. 허용 흐름은 성공해야, 차단 흐름은 막혀야 통과다. 연속 트래픽은 허용 흐름을 차례로 보내고, 한 바퀴마다 차단 흐름 하나를 따로 보낸다 |
| 셸 | 컨테이너 안의 실제 셸(xterm.js)이다. 노드마다 탭으로 연다. 이 셸의 트래픽도 INET 망을 지난다 |
| Wireshark | 실행별 pcap 내려받기(관측점별, 전체 합침), 실시간 스트림 명령, 443→HTTP Decode-As 설정 |
| 상태 | 컨테이너별 상태·연결·주소, pcap 크기, 방화벽별 차단 수. 시뮬레이션 시작(Cmdenv/Qtenv)과 정지 |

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
