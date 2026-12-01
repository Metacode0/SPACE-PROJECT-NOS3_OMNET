# 실험 안내서

실행 중인 live_ot(컨테이너 24개 + Qtenv)에서 직접 해 보는 실험이다. 명령은 저장소 루트에서 실행하고, 결과는 세 곳에서 확인한다.

ADCS 후보 파일의 실제 CFDP 업링크, 1궤도 FAST 영향 계산과 다음 AOS 접촉 재현은 [ADCS 업데이트와 1궤도 영향 시나리오 사용설명서](ADCS_MISSION_DEMO_GUIDE.ko.md)를 따른다.

공격 단계, 사용 도구, 실제 셸 명령, 삽입 코드, 결과와 보안 평가는 [NOS3·OMNeT++ 비행 소프트웨어 업데이트 공격 CTF Write-up](ADCS_TM_DELAY_CTF_WRITEUP.ko.md)에 정리했다. 선배 브랜치와 병합할 때는 [ADCS 업데이트·텔레메트리 과부하 병합 가이드](ADCS_TM_DELAY_MERGE_GUIDE.ko.md)를 따른다.

- **웹 콘솔**(`./console/run.sh`가 출력한 주소): 패킷 탭(계층별 해석), NOS3 연계 탭, 노드 탭의 [트래픽], 상태 탭
- **Qtenv**: 링크 위 화살표, 방화벽 위 허용·차단 수, 지상국 안테나 지향각·위성 앙각
- **방화벽 차단 로그**: `live_ot/results/<실행>/*-drops.csv`(가장 최근 실행은 `live_ot/results/LATEST`)

준비는 [README의 빠르게 시작](../README.md#빠르게-시작)을 따른다. 실험 결과 예시는 2026-11-16 실행에서 그대로 옮겼다.

## 컨테이너와 주소

| 컨테이너 | 주소 | 구역 | 역할 |
| --- | --- | --- | --- |
| `workload-driver` | 10.10.40.10 | 대전 L4 | 업무 요청 단말 |
| `dev-api` | 10.10.41.10 | 대전 L4 | 개발 업무 서버 |
| `dev-objects` | 10.10.42.10 | 대전 L4 | 개발 파일 저장소(HTTP 443) |
| `dev-db` | 10.10.42.20 | 대전 L4 | 개발 DB(PostgreSQL 5432) |
| `test-gw` | 10.20.35.10 | 경남 L3.5 DMZ | 시험 DMZ 중계 |
| `test-api` | 10.20.30.10 | 경남 L3 | 시험 업무 서버 |
| `test-objects` | 10.20.31.10 | 경남 L3 | 시험 파일 저장소 |
| `test-db` | 10.20.31.20 | 경남 L3 | 시험 DB |
| `gn-ccs` | 10.20.20.10 | 경남 L2 | 위성 시험 관제(CCS) |
| `gn-scada` | 10.20.20.11 | 경남 L2 | 시설 SCADA |
| `gn-egse` | 10.20.10.10 | 경남 L1 | 위성 시험장비 EGSE(CCSDS 5001) |
| `gn-tvac-plc` | 10.20.10.11 | 경남 L1 | 열진공 챔버 PLC(Modbus 502) |
| `rel-gw` | 10.30.35.10 | 전남 L3.5 DMZ | 릴리스 DMZ 중계 |
| `ops-api` | 10.30.30.10 | 전남 L3 | 운용 업무 서버 |
| `ops-objects` | 10.30.31.10 | 전남 L3 | 운용 파일 저장소 |
| `ops-db` | 10.30.31.20 | 전남 L3 | 운용 DB |
| `jn-mcs` | 10.30.20.10 | 전남 L2 | 임무관제(MCS) |
| `jn-fds` | 10.30.20.11 | 전남 L2 | 비행역학(FDS) |
| `jn-gsw` | 10.30.20.12 | 전남 L2 | NOS3 지상 SW(COSMOS) |
| `jn-fep` | 10.30.10.10 | 전남 L1 | 지상국 전단처리기(FEP, CCSDS 5100) |
| `jn-acu` | 10.30.10.11 | 전남 L1 | 안테나 제어기(ACU 5200) |
| `jn-crypto` | 10.30.10.12 | 전남 L1 | CCSDS 프레임·보안(CryptoLib) |
| `jn-sat` | 10.30.1.10 | 우주 L0 | 위성 본체(OBC, UDP 8010) |
| `jn-nos3` | 10.30.1.11 | 우주 L0 | NOS3 위성 무선(radio-sim) |

컨테이너 셸은 웹 콘솔 셸 탭에서 열거나 `docker exec -it <컨테이너> sh`로 연다. 셸에서 보내는 트래픽도 모두 시뮬레이션 망을 지난다.
OT·우주 장비 컨테이너에는 손으로 쓰는 명령이 있다: `python3 /sim/ot_sim.py`(인자 없이 실행하면 사용법).

## DB 사용법

세 사이트에 PostgreSQL 16이 하나씩 있다. 사용자는 `postgres`, 비밀번호는 없다(실험용 trust 인증). 정책이 허용한 연결은 같은 사이트의 업무 서버 → DB뿐이다.

| DB | 주소 | 허용 연결(정책 흐름) |
| --- | --- | --- |
| `dev-db` | 10.10.42.20 | `dev-api` → `dev-db` (F0c) |
| `test-db` | 10.20.31.20 | `test-api` → `test-db` (F3b) |
| `ops-db` | 10.30.31.20 | `ops-api` → `ops-db` (F6e) |

```bash
docker exec -it dev-api psql -h 10.10.42.20 -U postgres          # 시뮬레이션 망을 지나는 연결
```

```bash
docker exec -it dev-db psql -U postgres                           # DB 컨테이너 안에서 바로(망을 지나지 않는다)
```

## 실험 1. 업무 DB 쓰고 읽기

개발 업무 서버에서 개발 DB에 테이블을 만들고, 넣고, 읽는다(흐름 F0c).

```bash
docker exec dev-api psql -h 10.10.42.20 -U postgres \
  -c "create table if not exists satellite_tests(id serial primary key, item text, result text, at timestamptz default now());" \
  -c "insert into satellite_tests(item, result) values ('열진공 시험 1차', '통과') returning id, item, result;" \
  -c "select item, result from satellite_tests order by id desc limit 3;"
```

- **확인:** 콘솔 패킷 탭 검색창에 `satellite_tests`를 넣는다. 행을 누르면 PostgreSQL 계층에 실제 SQL이 보인다(화면: [console_packet_sql.png](images/console_packet_sql.png)).
- **같은 방식:** `test-api` → `test-db`(10.20.31.20), `ops-api` → `ops-db`(10.30.31.20).

## 실험 2. 다른 사이트 DB에 직접 붙기(차단)

경남 시험 업무 서버가 대전 개발 DB에 직접 붙는다. 정책에 없는 연결이라 경남 DMZ 방화벽이 버린다.

```bash
docker exec test-api sh -c 'PGCONNECT_TIMEOUT=5 psql -h 10.10.42.20 -U postgres -c "select 1"'
```

```bash
grep -h '10.20.30.10,10.10.42.20' "$(cat live_ot/results/LATEST)"/*-drops.csv | tail -2
```

결과 예시:

```
psql: error: connection to server at "10.10.42.20", port 5432 failed: timeout expired
6518.88873192,gn_fw_idmz,gn-ops,gn-ent,10.20.30.10,10.10.42.20,6,48056,5432,허용 규칙 없음
```

- **확인:** 콘솔 패킷 탭에 빨간 차단 행(방화벽, 들어온·나갈 구역, 사유)이 섞여 나온다. Qtenv에서 경남 DMZ 방화벽 위 차단 수가 는다.
- **더 해 보기:** 정책의 차단 흐름 N1–N12(`sot/ot_target/policy.yaml`)를 하나씩 보내 본다. 콘솔 업무 흐름 탭에서 흐름별로 실행할 수도 있다.

## 실험 3. 파일 저장소와 DMZ 경유 요청

```bash
docker exec dev-api wget -qO- -T 6 http://10.10.42.10:443/hello       # 같은 사이트 파일 저장소(F0b)
```

```bash
docker exec dev-api wget -qO- -T 6 http://10.20.35.10:443/report      # 대전 → WAN → 경남 DMZ 중계(F1)
```

- 443은 TLS 없는 임시 HTTP라 응답(`placeholder dev-objects …`)과 요청 줄이 패킷 상세에 그대로 보인다.
- **확인:** 콘솔 토폴로지(전체 보기)에서 경로 링크가 파랗게 강조된다. 패킷 행의 흐름 칸에 `F0b`, `F1`이 붙는다.

## 실험 4. 열진공 챔버 PLC 읽기(Modbus/TCP)

```bash
docker exec gn-scada python3 /sim/ot_sim.py regs 10.20.10.11
```

결과 예시(레지스터를 압력·온도로 풀어 보인다):

```
[2] 슈라우드 온도     686 → -31.4 °C
[3] 진공 펌프         2 → 고진공
```

- **확인:** 콘솔 패킷 탭의 Modbus 해석(`레지스터 응답 · 챔버 압력 …`).
- **차단 확인:** 경남 L3(`test-api`)에서 PLC로 붙으면 차단된다(흐름 N7): `docker exec test-api nc -w 5 10.20.10.11 502 </dev/null`.

## 실험 5. 위성 시험 명령(CCSDS TC/TM)

```bash
docker exec gn-ccs python3 /sim/ot_sim.py tc 10.20.10.10 5001 HK_REQ      # 위성 시험 관제 → EGSE(O2)
```

```bash
docker exec jn-mcs python3 /sim/ot_sim.py tc 10.30.10.10 5100 HK_REQ      # 임무관제 → FEP → 위성(O5)
```

결과 예시:

```
TC HK_REQ → TM {"bus_v": 28.29, "batt_soc": 85.4, "obc_temp_c": 24.5, "mode": "TEST", "ack": "HK_REQ", "tc_seq": 0}
TC HK_REQ → TM {"link": "LOS", "ack": "HK_REQ", "tc_seq": 0}
```

- FEP는 받은 TC를 우주 링크(UDP 8010)로 위성에 중계한다. 위성이 지평선 아래면 `{"link": "LOS"}`를 돌려준다. 패스 중에는 위성 TM(위치·전력)이 온다.
- **확인:** 콘솔 패킷 상세의 CCSDS 계층(APID, 순서 번호, 데이터).

## 실험 6. 안테나 지향 오차 주입

비행역학(FDS)은 1초마다 위성 방향을 계산해 안테나 제어기(ACU)에 보낸다. 지향 방위에 오차를 넣으면 안테나가 빗나가 패스 중에도 링크를 잃는다.

```bash
docker exec jn-fds python3 /sim/ot_sim.py bias 20     # 방위 오차 20°
```

```bash
docker exec jn-fds python3 /sim/ot_sim.py bias 0      # 원래대로("FDS 지향 오차 끔")
```

- **확인(패스 중):** Qtenv 지상국 글자의 지향 오차가 커지고, 실험 5의 FEP 명령이 `LOS`를 돌려준다. 콘솔 NOS3 탭에서 지상국이 받은 TM 프레임이 멈춘다.
- **직접 지향:** `docker exec jn-fds python3 /sim/ot_sim.py point 10.30.10.11 180 30` → `ACU TRACK az=180.00 el=30.00 err=…`. FDS가 1초 뒤 다시 덮어쓴다.

## 실험 7. 우주 링크(패스 안과 밖)

```bash
docker exec jn-fep python3 /sim/ot_sim.py pass                      # 지금 위성 앙각·방위·거리
```

```bash
docker exec jn-fep python3 /sim/ot_sim.py udptc 10.30.1.10 8010 PING   # FEP → 위성 UDP TC
```

- **패스 밖:** `실패: timed out`(지구 가림으로 신호가 닿지 않는다).
- **패스 중:** 위성 TM 응답이 온다. 콘솔 위쪽 띠가 다음 패스까지 남은 시간과 최고 앙각을 보인다.
- 패스는 Qtenv ▶▶ 뒤 약 90초에 시작해 10분쯤 이어진다. 시나리오는 `live_ot/space.yaml`(궤도, 지상국 위치, 차폐각)에서 바꾼다.

## 실험 8. NOS3 명령 보내기(인가된 경로)

COSMOS에서 cFS로 명령을 보낸다. 명령은 COSMOS → 방화벽 → CryptoLib → 지상국 안테나 → S밴드 → radio-sim → cFS로 간다.

- **웹 콘솔:** NOS3 연계 탭의 [NOOP 명령 보내기]
- **명령줄:**

```bash
./live_ot/nos3/nos3.sh cmd 'CFS_RADIO TO_NOOP'
```

- **COSMOS 화면:** `./live_ot/nos3/nos3.sh gui`로 COSMOS Launcher를 열고, Command Sender에서 `CFS_RADIO`의 명령을 고른다.

확인은 NOS3 연계 탭의 "명령이 위성까지 가는 길"과 "보낸 명령" 표에서 한다. 2026-11-16 실행에서 위성이 지평선 아래일 때 보낸 결과다.

| 구간 | 수 |
| --- | --- |
| COSMOS → CryptoLib 명령 | 5 |
| 지상국 안테나로 보낸 TC 프레임 | 5 |
| 위성이 받은 TC 프레임 | 4(마지막 NOOP은 링크에서 사라져 "아직") |

패스 중에 보내면 위성 칸이 늘고 "도달"이 된다. 패킷 상세에는 TC 전송 프레임(우주선 ID, 가상 채널, 프레임 순서), SDLS 보안 머리(SPI, IV), cFS 명령(이름, 기능 코드, 인자)이 보인다.

## 실험 9. 다른 컨테이너에서 NOS3 명령 주입(차단)

같은 cFS 명령 바이트(TO_NOOP, 8 B)를 COSMOS가 아닌 임무관제(`jn-mcs`)에서 CryptoLib로 보낸다. 방화벽 규칙은 `jn-gsw` → `jn-crypto:6010`만 열려 있다.

```bash
docker exec jn-mcs python3 -c "
import socket
s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
s.sendto(bytes.fromhex('1880c00000010000'), ('10.30.10.12', 6010))
print('보냄: TO_NOOP 8 B → 10.30.10.12:6010')"
```

```bash
grep -h '10.30.20.10,10.30.10.12' "$(cat live_ot/results/LATEST)"/*-drops.csv | tail -1
```

결과 예시:

```
6547.875934463,jn_fw_ctl,jn-sup,jn-ctl,10.30.20.10,10.30.10.12,17,42194,6010,허용 규칙 없음
```

- 명령은 전남 제어망 방화벽에서 버려져 CryptoLib에 닿지 않는다. NOS3 탭의 명령 수도 늘지 않는다.
- **바이트 뜻:** `1880`(MID 0x1880, TO 앱 명령) `c000`(순서 플래그, 순서 0) `0001`(데이터 길이 − 1) `00`(기능 코드 0 = NOOP) `00`(체크섬).
- **더 해 보기:** 다른 구역(예: 경남 `gn-ccs`)에서 보내 본다. 방화벽 여러 대를 지나며 첫 방화벽에서 막힌다.

## 실험 10. NOS3 텔레메트리 따라가기

cFS의 무선 텔레메트리 출력은 켤 때마다 꺼진 채로 시작한다. `run.sh up`이 띄운 궤도 따라가기(`nos3.sh follow`)가 패스 중 앙각이 8°(차폐각 + 3°)를 넘으면 자동으로 켠다. 손으로 켜려면 다음 중 하나를 쓴다.

- **웹 콘솔:** NOS3 연계 탭의 [텔레메트리 켜기]
- **명령줄:**

```bash
./live_ot/nos3/nos3.sh enable-radio-tm
```

```bash
./live_ot/nos3/nos3.sh status       # COSMOS가 우주 링크로 받은 텔레메트리: 패킷별 수·마지막 수신 시각
```

```bash
./live_ot/nos3/nos3.sh sync         # NOS3(42)와 시뮬레이션 궤도의 시각 차·위치 차
```

**NOS3 연계 탭의 "텔레메트리가 COSMOS까지 오는 길"** 은 위성이 보낸 TM 프레임, 지상국이 받은 프레임, COSMOS에 도착한 텔레메트리를 센다. 2026-11-16 실행의 예다.

| 구간 | 수 | 앞 구간 대비 |
| --- | --- | --- |
| 위성이 보낸 TM 프레임 | 535,291 | |
| 지상국이 받은 TM 프레임 | 14,716 | 2.7%(위성은 패스 밖에서도 보낸다) |
| CryptoLib → COSMOS 텔레메트리 | 2,535 | 17% |

- 지상국에 닿은 프레임 가운데 약 1.5%는 둘째 IP 조각을 우주 링크에서 잃었다. 나머지 차이는 CryptoLib에서 생긴다.
- 고도가 낮은 패스일수록 비트 오류로 잃는 프레임(마스터 채널 수 건너뜀)이 많다.
- **패킷 상세:** TM 프레임 안의 cFS 텔레메트리 필드까지 푼다. 예를 들어 `NOVATEL_OEM615_DATA_TLM`에는 42가 계산한 GPS 위치(ECEF·위경도·고도)가 들어 있다(화면: [console_packet_nos3.png](images/console_packet_nos3.png)).
- **NOS3 창:** 42 3D 창(Cam·Map, 화면: [nos3_42_cam.png](images/nos3_42_cam.png), [nos3_42_map.png](images/nos3_42_map.png))과 COSMOS가 WSLg 화면에 뜬다. 42 지도에서 위성이 고흥 지상국(Goheung GS) 위를 지나는 때가 Qtenv 패스와 같다.

## 실험 11. Wireshark로 실시간 보기

콘솔 Wireshark 탭에 관측점별 PowerShell 명령이 있다. 그 명령을 복사해 Windows에서 실행하면 지금부터 들어오는 프레임이 Wireshark에 쌓인다. 실행이 끝난 pcap은 같은 탭에서 내려받는다. 예:

```
curl.exe -sN "http://localhost:8080/pcap/jn_ctl/live?token=…" | & "C:\Program Files\Wireshark\Wireshark.exe" -k -i -
```

- 502는 Modbus/TCP로 바로 해석된다.
- 443은 분석 → Decode As…에서 HTTP로 바꾼다(`console/static/wireshark/decode_as_entries`).
- NOS3 UDP 6010/6011/8010/8011은 Wireshark에서 데이터로만 보인다. 계층 해석은 웹 콘솔 패킷 상세를 쓴다.

## 실험 12. 내 컨테이너 노드 더하기

망은 모두 `sot/ot_target/`에서 생성된다. 컨테이너 노드를 더하는 순서다.

1. `topology.yaml`의 `nodes`에 노드를 더한다(`realization: docker`, 구역 `zone`, 역할 `role: host`). `links`에 붙을 스위치와의 링크를 더한다.
2. `ipam.yaml`에 그 노드의 인터페이스 주소와 게이트웨이를 더한다.
3. 다른 구역과 통신하려면 `policy.yaml`의 관로에 규칙을, `flows`에 판정할 흐름을 더한다(기본은 전부 차단).
4. 검사와 생성: `python3 tools/check/check_topology.py sot/ot_target --check-host`, `./live_ot/scripts/run.sh gen`
5. Qtenv를 닫고 망을 다시 접속한다: `sudo …/net-down.sh` → `./live_ot/scripts/run.sh down` → `up` → `sudo …/net-up.sh` → `sim Qtenv`

`run.sh up`은 역할을 정하지 않은 새 컨테이너를 443 자리표시 HTTP 서버로 띄운다. 다른 이미지를 쓰려면 `live_ot/scripts/run.sh`의 `up` 부분에 그 노드를 더한다.
검사기가 구역 규칙(OT 규칙 `sot/rules/ot.yaml`) 위반을 알려 준다.
