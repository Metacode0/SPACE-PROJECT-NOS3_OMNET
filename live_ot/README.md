# OT 구조 실트래픽 실행 (55노드, 실제 컨테이너 24개, 방화벽 7대 + 우주 구간 + NOS3)

[03 설계](../docs/design/03_ot_ics_structure.md)의 OT/ICS 목표 구조를 원본 [sot/ot_target](../sot/ot_target/)에서 생성했다. 업무 흐름(F), OT 흐름(O), 차단 흐름(N)을 실제 컨테이너 트래픽으로 보낸다.

컨테이너 안에서 직접 해 보는 실험(DB, 방화벽 차단, Modbus·CCSDS, 안테나 지향 오차, 우주 링크, NOS3 명령·주입·텔레메트리)은 [실험 안내서](../docs/EXPERIMENTS.md)에 있다.

| 구분 | 내용 |
| --- | --- |
| 망 | WAN core 2대(이중 접속) · 사이트 경계 방화벽 3대 · IDMZ 방화벽 2대 · 제어 방화벽 2대 · L1 RSTP 링 2개(스위치 3대씩) |
| 업무 컨테이너 12개 | PostgreSQL 장부, 역할별 시험·인수 서비스 및 객체 저장소. 기관 간 증거 전달은 443/mTLS, 기존 HTTP 경로 확인도 지원한다. [근거 매핑과 실행법](assurance/README.md) |
| 우주·OT 장비 컨테이너 9개(장비 8 + 위성 본체 1) | `python:3.11-slim`(digest 고정) + [services/ot_sim.py](services/ot_sim.py) |
| NOS3 경계 컨테이너 3개 | COSMOS 지상 SW `jn-gsw`, CryptoLib `jn-crypto`, NOS3 radio 모의기 `jn-nos3`. NOS3 "위성 안"(cFS·42·NOS Engine·시각 구동기와 장비 모의기 14개, 컨테이너 18개)은 NOS3 내부망에 따로 뜬다([아래](#nos3-연계-cosmos--cryptolib--s밴드--radio-sim--cfs-2026-11-11-2단계)) |
| 방화벽 | [DtFirewall](../model/src/DtFirewallAcl.cc): INET Router + `INetfilter` ACL + 연결 추적. 규칙은 `policy.yaml`의 관로에서 생성한다. 차단은 `results/<실행>/<방화벽>-drops.csv`에 남는다 |

### 우주 구간: 지상국 ↔ S밴드 RF ↔ 위성 (2026-11-10 추가, NOS3 연계 1단계)

```
관제(MCS, L2) ─TCP 5100─ 지상국 전단처리기(FEP, L1) ─UDP 8010/8011─ 지상국 안테나·RF(INET)
                                                                      ≈ S밴드 무선 ≈
                       위성 본체(OBC, 실제 컨테이너) ─ 탑재 버스 ─ 위성 통신 탑재체(INET, 궤도 이동)
비행역학(FDS) ─TCP 5200─ 안테나 제어기(ACU) ─UDP 5201─ 지상국 안테나 방향(INET)
```

| 요소 | 구현 | 값(가정) |
| --- | --- | --- |
| 궤도 | `DtOrbitMobility`(원궤도, 구형 지구, 섭동 없음). 같은 식을 FDS·위성 본체(`ot_sim.py`)가 쓴다 | 고도 550 km, 경사각 97.6°, 지상국 전남 고흥(34.43°N, 127.53°E) |
| 패스 | 시작 90 s에 고도 5°로 뜨고(방위 159°), 370 s 최고 64°(605 km), 670 s 진다 | `space.yaml`의 `pass_offset_s`로 시작 시점을 옮긴다 |
| 지구 가림 | `DtEarthObstacleLoss`: 지상국에서 본 위성 앙각이 차폐각보다 낮으면 신호 0 | 차폐각 5°(지형·건물 가정) |
| 지상국 안테나 | INET `ParabolicAntenna` + `DtAntennaMount`(방향 = ACU 명령) | 29 dBi, 반전력 빔폭 6.4°(지름 1.5 m급) |
| 무선 | INET `ApskScalarRadio`, 주파수 분할 | 상향 TC 2.05 GHz 1 Mbps 10 W, 하향 TM 2.25 GHz 4 Mbps 10 W(위성 무지향) |
| 잡음 | `DtThermalNoise`: −174 dBm/Hz + 10·log10(수신 대역폭) + 잡음지수 2 dB | 상향(1 MHz) −112 dBm, 하향(4 MHz) −106 dBm |
| 링크 예산 | 자유공간 손실(지평선 근처 2,270 km에서 166 dB) | 지평선 근처 하향 SNR 약 8.6 dB(낮은 고도에서는 큰 프레임이 가끔 비트 오류로 빠진다), 상향 약 15 dB. 지향 오차 6.4°면 −12 dB |
| MAC | INET `AckingMac`(확인 응답 없음) + `DtSpaceLinkMac`: 연달아 보내는 프레임 사이 10 µs 간격 | 프레임 최대 전송 시간 100 ms(INET 기본 10 ms면 1,500 B 프레임에서 멈춘다) |
| 위성 본체 | `ot_sim.py sat`: TC(UDP 8010) → TM, 1초마다 비컨 → FEP:8011 | CCSDS 우주 패킷(1차 헤더 + JSON) |
| FEP | 관제 TC를 우주 링크로 중계. 비컨으로 AOS/LOS 판정. 위성 TM이 안 오면 `{"link": "LOS"}` | 비컨 3초 없으면 LOS |
| ACU·FDS | FDS가 궤도에서 지향각을 계산해 1초마다 ACU에 보내고, ACU가 INET 안테나를 돌린다. 지평선 아래면 다음 AOS 방향에 대기 | FDS 셸에서 `python3 /sim/ot_sim.py bias 15`로 지향 오차 주입 |

INET 시뮬레이션 시각과 컨테이너 시계를 맞추려고, 궤도 시각은 `벽시계 − epoch`로 계산한다(`useWallClock`). 궤도 시계는 **실행을 시작할 때(Qtenv ▶▶) 돌기 시작한다.** 그 순간 INET이 epoch를 정해 `runtime/scenario.json`(컨테이너에서는 `/run/dtwin/scenario.json`)에 고쳐 쓰고, FDS·FEP·위성 본체가 같은 시계로 다시 계산한다(`DtOrbitMobility`의 `runStartTime`·`scenarioFile`). Qtenv를 띄워 두고 언제 ▶▶를 눌러도 약 90초 뒤 위성이 뜬다. 실행 중에 잠깐 멈췄다 다시 돌려도 위성 위치와 FDS 예측은 어긋나지 않는다(둘 다 벽시계 기준).

> 2026-11-11: 처음에는 epoch를 Qtenv를 띄울 때 정했다. 밤에 띄우고 아침에 ▶▶를 눌렀더니 패스가 이미 지나 있었고 다음 패스는 74분 뒤였다. 그래서 시계가 실행 시작에 맞춰 돌게 바꿨다([tests/space](../tests/space/test_space_link.py) `test_wall_clock_starts_when_run_starts`).

한계: INET은 RF를 신호 세기·SNIR → 패킷 오류 수준으로 모델링한다. CCSDS 물리 계층(변조·채널 부호·랜덤화), 도플러, 대기·강우 감쇠, 편파는 없다. 도플러로 신호가 시간축에서 줄어드는 효과도 없어서, 다가오는 위성과 주고받는 연속 프레임이 수신기에서 수십 ns 겹친다. `DtSpaceLinkMac`의 프레임 간격이 이를 막는다(아래 2단계에서 찾은 것). 실제 우주 링크는 전송 프레임을 RF에 바로 싣지만 여기서는 UDP에 싣는다(NOS3 CryptoLib↔radio-sim과 같은 방식).

### NOS3 연계: COSMOS ↔ CryptoLib ↔ S밴드 ↔ radio-sim ↔ cFS (2026-11-11, 2단계)

NASA [NOS3](https://github.com/nasa/nos3)(기본 `~/nos3`, 다른 곳이면 `NOS3_DIR`. 원본은 고치지 않는다)의 지상 SW와 비행 SW를 이 망에 넣었다.

| 구성 | 버전 |
| --- | --- |
| NOS3 | v1.07.04(태그 `v1_07_04`, 커밋 4428de56) |
| 42(NOS3에 포함) | 커밋 4ab8422(2025-07-08) |
| cFS | cFE v7.0.0-rc4+dev370(Draco), OSAL v6.0.0-rc4, PSP v1.6.0-rc4 |
| 지상 SW | COSMOS 4.5.0(`ballaerospace/cosmos:4.5.0`) |
| NOS3 이미지 | `ivvitc/nos3-64:20251107` |

COSMOS 명령은 방화벽·S밴드 무선을 지나 위성 비행 SW(cFS)에 닿고, cFS 텔레메트리는 같은 길로 COSMOS에 돌아온다.

```
NOS3 지상 SW(COSMOS, jn-gsw, L2) ─UDP 6010/6011─ 전남 제어망 방화벽 ─ CCSDS 프레임·보안(CryptoLib, jn-crypto, L1)
   ─UDP 8010/8011─ 지상국 안테나·RF(INET) ≈ S밴드 ≈ 위성 통신 탑재체(INET) ─ 탑재 버스
   ─ NOS3 위성 무선(radio-sim, jn-nos3) ─NOS3 내부망─ 비행 SW cFS ─ 42 궤도·자세, NOS Engine, 장비 모의기 14개
```

| 요소 | 구현 |
| --- | --- |
| `jn-gsw` | COSMOS 4.5 CmdTlmServer(`ballaerospace/cosmos:4.5.0`). `--network none` → INET만. 화면은 WSLg 창 |
| `jn-crypto` | CryptoLib standalone. TC: COSMOS 6010 → TC 전송 프레임(SCID 3) + SDLS → 위성 8010. TM: 위성 8011 → COSMOS 6011 |
| `jn-nos3` | generic radio 모의기. NOS3 내부망(`nos3-sc01`)에 있고 INET에 한 다리 더 걸친다(`attach: extra`: Docker 기본 경로는 그대로, INET 경로만 추가) |
| NOS3 "위성 안" | `run.sh up`이 `nos3/nos3.sh onboard-up`으로 띄운다: cFS(`core-cpu1`), 42, NOS Engine, 시각 구동기, 장비 모의기(자세·GPS·전력·반작용 휠 등). 시각과 42 궤도는 우주 구간과 맞춘다(아래 3단계) |
| 흐름 | C1 COSMOS → CryptoLib 6010, C2 CryptoLib → COSMOS 6011, S3 CryptoLib → radio-sim 8010, S4 radio-sim → CryptoLib 8011. 차단 N12 COSMOS → radio-sim 직접 |

- **UDP로 다시 빌드했다**([nos3/build_udp.sh](nos3/build_udp.sh)). NOS3 원본은 CryptoLib↔radio-sim을 TCP로 빌드한다. 그런데 위성 링크는 패스 동안만 열려서, 시작할 때 접속하지 못한 CryptoLib이 끝나 버렸다. 같은 컴파일 옵션에서 TCP 플래그만 0으로 바꾼 사본을 `runtime/nos3/`에 만든다. 사본이 없으면 `run.sh up`이 처음 한 번 알아서 만든다.
- 그 밖의 손질(모두 `nos3.sh` 안): radio-sim 설정 사본(수신 0.0.0.0), CryptoLib은 표준 입력을 열어 둔다(`-dit`. 닫히면 CPU 97%·로그 2.6 GB로 폭주했다), COSMOS에 `--init`과 출력 폴더 따로 연결. radio 모의기 컨테이너(`jn-nos3`)는 잠만 자고(`--init sleep infinity`), 모의기는 `docker exec`로 띄운다. 그래서 NOS3를 다시 띄워도 INET 접속(`lab0`)이 남고 net-up을 다시 할 필요가 없다.
- NOS3 기본은 cFS 무선 텔레메트리가 꺼져 있다. `nos3.sh enable-radio-tm`이 켠다. `nos3.sh follow`(아래)가 패스가 시작되면 알아서 켜고, 흐름 판정도 처음에 한 번 부른다.
- 하향 텔레메트리는 고정 길이 CCSDS 전송 프레임(약 1,800 B, 동기 표지 포함)이 초당 약 100개 이어지는 흐름이고, 그중 87%가 빈 프레임(idle)이다. 그래서 하향 링크를 4 Mbps로 잡았다(1 Mbps였을 때는 큐가 넘쳐 ARP까지 버려졌다).

**2단계에서 찾은 것**
- *도플러 겹침*: 텔레메트리 데이터그램(약 1,790 B)은 유선 MTU 1,500에서 두 조각(1,500 B + 338 B)으로 나뉘어 큐에서 바로 이어 나간다. INET에는 도플러 시간 압축이 없어서 위성이 다가오는 동안 뒤 조각이 앞 조각 끝보다 약 70 ns 먼저 도착한다. 수신기는 앞 조각을 비트 오류로 버리고 뒤 조각은 받지 못했다(시험망: 다가올 때 0/31, 멀어질 때 정상). `DtSpaceLinkMac`이 연속 프레임 사이에 10 µs를 둔다(4 Mbps에서 40비트).
- *방화벽과 IP 조각*: 둘째 조각부터는 UDP 헤더가 없는데 방화벽이 포트를 읽으려 했다(시험망에서는 멈춤, 실제 바이트에서는 엉뚱한 포트로 차단). 이제 첫 조각으로 판정하고 같은 데이터그램(출발·도착·프로토콜·식별 번호)의 나머지 조각은 그 판정을 따른다. 첫 조각을 허용한 기록이 없는 조각은 기록 없이 버리고 `orphanFragmentsDropped`로만 센다.
- *Qtenv가 실시간을 놓침*: 위성이 뜬 직후 텔레메트리가 몰리자 Qtenv가 초당 3천 이벤트로 떨어졌다(화면 없이 돌리면 초당 1만으로 실시간). gdb로 스택을 떠 보니 72%가 캔버스 그리기였다. 차단 표시기가 큐 넘침까지 버려진 패킷마다 그림을 그려 수천 개로 불어났고, 그리기 → 뒤처짐 → 프레임 몰림 → 더 버림의 고리가 생겼다. 이제 방화벽 정책 차단만 그린다. 같은 4,000개 몰림에서 이전에는 멈췄고(벽시계 8초에 시뮬레이션 0.13초), 지금은 실시간을 유지한다.
- *흐름 판정의 시각*: pcap 시각은 시뮬레이션 시각인데 NOS3 흐름 판정이 벽시계와 비교해 늘 0개로 셌다. 이제 판정 직전 pcap 크기를 적어 두고 그 뒤에 붙은 기록만 센다.

한계: COSMOS의 DEBUG, 42 진실값, 명령 버스 다리처럼 별도 네트워크 주소를 쓰는 인터페이스는 이 망 밖의 주소를 찾느라 DNS 질의를 보내고 방화벽에서 막힌다. **CFDP는 예외다.** 사용자용 `CFDP_INT`는 COSMOS 내부 엔진 인터페이스이고, 실제 `PDU_TX/PDU_RX`는 `RADIO`(UDP 6010/6011)에 결합되어 CryptoLib·OMNeT 경로를 사용한다. 실제 앱 전송·reload·rollback 절차는 [ADCS CFDP 업데이트](scenarios/star_tracker/version_ops/ADCS_CFDP_UPDATE.ko.md)에 있다. 허용된 UDP에 딸린 ICMP 오류(조각 재조립 시간 초과 등)는 `연결 상태 없음`으로 막힌다(netfilter의 RELATED 처리 없음).

### NOS3 42 궤도·시각을 우주 구간에 맞춤 (2026-11-11, 3단계)

NOS3의 42(궤도·자세 동역학)가 INET 위성(`DtOrbitMobility`)·비행역학(FDS)과 같은 궤도를 같은 시각에 난다. 그래서 cFS가 우주 링크로 내려 보내는 GPS 위치가 INET에서 신호가 오가는 위성 위치와 같다.

| 맞춘 것 | 방법([tools/space/nos3_sync.py](../tools/space/nos3_sync.py)) |
| --- | --- |
| 시각 | NOS3 시각 = 시작 시각 + 틱 × 0.01 s. 틱은 시각 구동기가 첫 틱을 보낸 때부터 센다. 시각 구동기 컨테이너를 미리 띄워 두고 그 안에서 정한 UTC 순간까지 잔 뒤 실행해, 첫 틱이 시작 시각에 오게 한다. 실행 → 첫 틱 지연(약 0.38 s)은 GPS 모의기 기록으로 재서 다음 번에 보정한다(`runtime/nos3/time.json`) |
| 궤도 | 우리 궤도(지구 고정 좌표로 정의)를 42 시작 시각의 관성 위치·속도(J2000)로 바꿔 42 궤도 파일에 RV로 넣는다. 지구 고정 ↔ 관성 회전은 42 자신의 코드(GMST + 세차·장동, [tools/space/cwn42.c](../tools/space/cwn42.c))로 계산한다. 세차·장동을 빼면 수십 km 어긋난다. 42는 섭동 없는 2체 운동이라 그 뒤로도 같이 간다 |
| ▶▶마다 | `nos3.sh follow`(`run.sh up`이 띄운다)가 `runtime/scenario.json`의 epoch가 바뀌면(Qtenv ▶▶) NOS3 위성 안을 통째로 다시 띄운다(약 45 s, 위성은 ▶▶ 약 85 s 뒤에 뜬다). 패스가 시작되면 무선 텔레메트리를 켠다. 기록: `logs/nos3-follow.log` |

확인(2026-11-11): NOS3 시각 − 벽시계 +0.014 s. NOS3 시각 기준 42 ↔ 우리 궤도 위치 차는 지름 방향 1 m, 궤도면 수직 1 m다. COSMOS가 우주 링크로 받은 GPS 위치(21.454°N, 133.347°E)와 같은 시각 INET 위성 위치(21.447°N, 133.353°E)의 차는 1.06 km였다(COSMOS 값이 1 km 단위). 이때 지상국에서 본 위성은 방위 157°, 앙각 11.7°, 거리 1,706 km였다. GPS 시각에서 COSMOS 수신까지 0.5 s 걸렸다.

**3단계에서 찾은 것**
- *42가 시작 단계에서 멈춰 있었다(GPS 0의 원인)*: 42는 IPC 소켓 17개를 순서대로 하나씩 받아들인다. 장비 모의기는 접속을 5번(5 s 간격) 해 보고 포기한다. 42를 장비 모의기보다 늦게 다시 띄운 뒤로 42가 첫 소켓에서 13시간 동안 기다렸다(CPU 0초). 이제 42가 첫 소켓을 연 뒤 장비 모의기를 띄우고, 재시도를 180번(1 s 간격)으로 늘린 설정 사본을 쓴다.
- *일부만 다시 띄우면 시각이 멈춘다*: 42와 장비 모의기만 다시 띄웠더니 NOS Engine 시각 구동기가 틱을 멈췄다(사라진 시각 수신자를 기다림). NOS3 순서(`scripts/ci_launch.sh`)처럼 위성 안 전체를 다시 띄운다.
- *42가 자기 송신 메시지를 다시 읽어 궤도를 되돌렸다*: 반작용 휠 모의기의 명령(`SC[0].Whl[i].Tcmd`)에는 끝 표시 `[ENDMSG]`가 없다. 42 `ReadFromSocket`은 받은 바이트 뒤의 버퍼(비우지 않은 스택 배열)까지 읽는다. 거기에는 42가 한 걸음 전에 보낸 EPS 메시지(`SC[0].qn`·`PosR`·`Orb[0].PosN`)가 남아 있어서, 42가 상태를 갱신하며 기준 궤도를 한 걸음 전 위치로 다시 계산했다. cFS가 휠 명령을 보내기 시작하는 약 20 s부터 5분에 7 km(이심률 0.0015)까지 어긋났다. 휠 명령이 없는 단독 실행 42는 정상이었다. NOS3 원본은 고치지 않고 42 IPC 설정 사본에서 피했다: EPS 소켓을 추진기 뒤로 옮겨 마지막 송신을 별 추적기로 하고, 전체 상태를 보내는 진실값 소켓과 분석 파일 쓰기는 껐다. 그 뒤로 궤도 반지름이 6,928.137 km 그대로다.
- *시각 구동기만 먼저 띄우면 틱이 늦게 시작한다*: 시각 수신자(cFS 등)가 붙기 전에는 틱을 세지 않았다(1 s 늦음). 그래서 수신자를 먼저 띄우고 구동기는 정한 순간에 실행한다.

NOS3 원본 시각 구동기는 10 ms가 지나면 틱을 보내고 기준 시각을 '지금'으로 다시 잡아, 틱마다 넘긴 몇 µs가 쌓여 벽시계보다 느려진다(2026-11-16: 36분에 0.78 s, 42 위치 차 6 km). 그래서 기준 시각을 '예정 시각 + 간격'으로 잡은 사본(`nos3/build_udp.sh`가 빌드, `runtime/nos3/lib/libnos_time_driver.so`)을 쓴다. 고친 뒤 10분 동안 시각 차가 +0.097 s에서 변하지 않았다. 남은 0.1 s는 시작할 때 맞춘 차이이고 ▶▶마다 다시 맞춘다.

한계: NOS3를 다시 띄우면 cFS도 다시 켜진다(텔레메트리 출력 등 cFS 상태가 처음으로 돌아간다). 42 진실값 소켓을 껐으므로 COSMOS에 진실값(SIM_42_TRUTH)은 오지 않는다(이 구성에서는 원래 운용 링크로 보내지 않았다).

### 우주·OT 장비 (모의기)

장비는 실제 프로토콜 바이트를 주고받는다. 값은 모의값이다(위성 버스 전압, 궤도, 챔버 압력 등).

| 장비 | 구역 | 역할 | 프로토콜·포트 |
| --- | --- | --- | --- |
| 위성 시험 관제(CCS) `gn-ccs` | 경남 L2 | EGSE에 TC를 보내고 TM을 받는다. 시험 업무 서버에 결과를 올린다(O1) | CCSDS 우주 패킷 → 5001 |
| 시설 SCADA `gn-scada` | 경남 L2 | 챔버 PLC 레지스터를 읽는다 | Modbus/TCP 기능 3 → 502 |
| 위성 시험장비 EGSE `gn-egse` | 경남 L1 | TC에 TM(버스 전압·배터리·온도·모드)으로 답한다 | CCSDS 5001 |
| 열진공 챔버 PLC `gn-tvac-plc` | 경남 L1 | 압력(로그 눈금)·온도·펌프 단계 레지스터 | Modbus 502 |
| 위성 임무관제(MCS) `jn-mcs` | 전남 L2 | FEP에 TC, 운용 업무 서버에 보고(O4). 위성이 안 보이면 "위성 링크 없음(LOS)" | CCSDS → 5100 |
| 비행역학(FDS) `jn-fds` | 전남 L2 | 안테나 지향 명령 | ACU 줄 명령 → 5200 |
| 지상국 전단처리기(FEP) `jn-fep` | 전남 L1 | 관제 TC를 우주 링크로 위성에 중계하고 위성 TM을 돌려준다. 비컨으로 AOS/LOS | CCSDS 5100 · UDP 8010/8011 |
| 안테나 제어기(ACU) `jn-acu` | 전남 L1 | `POINT az el` → INET 지상국 안테나를 돌리고 `ACU TRACK … err=<위성 방향 오차>` | 5200 · UDP 5201 |
| 위성 본체(OBC) `jn-sat` | 전남 L0 | TC에 TM으로 답하고 1초마다 비컨(위성 직하점 위도·경도) | UDP 8010 |

CCSDS 형식은 1차 헤더 6바이트(버전·형식·APID·순서번호·길이) + JSON 데이터 필드다. 실제 위성 지상 시스템의 2차 헤더·PUS 서비스는 넣지 않았다.

## 결과 (2026-11-10 ~ 11)

| 실행 | 결과 |
| --- | --- |
| sudo 없는 리허설(`scripts/rehearse-userns.sh`) | **31/31 통과, 차단 흐름 10개 모두 방화벽 차단 로그로 확인**(`results/20261110-181004-Run-rehearsal`, 표시 이름 반영 뒤 재확인 `results/20261110-182437-Run-rehearsal`) |
| 실제 컨테이너 | **31/31 통과, 차단 흐름 10개 모두 방화벽 차단 로그로 확인**(`results/20261110-183200-Run`, Qtenv Fast). DB 흐름은 실제 `psql`, OT 흐름은 실제 CCSDS·Modbus·ACU 바이트. 차단 기록: 대전 경계 24, 경남 DMZ 18, 경남 제어 13, 전남 DMZ 6. 화면: `qtenv-fast.png` |
| 실제 컨테이너 + DtRealTimeScheduler | **31/31 통과, 차단 10/10 방화벽 로그 확인**(`results/20261110-191451-Run`, Qtenv Fast). 차단 기록 수가 위와 같다 |
| 우주 구간 추가 후 리허설 | **34/34 통과, 차단 11/11 방화벽 로그 확인**. S1(FEP→위성 TC)·S2(위성→FEP)가 S밴드 무선을 지났고, FEP가 AOS 뒤 10초에 비컨 10개를 받았다. 관제 O5 응답에 실제 위성 직하점이 실린다 |
| 실제 컨테이너 + 우주 구간 | **34/34 통과, 차단 11/11 방화벽 로그 확인**(`results/20261110-204803-Run`, Qtenv Fast). FEP가 위성 고도 약 8°에서 AOS, 지향 오차 0.00–0.01°, 10초에 비컨 10개. 화면: `qtenv-space.png` |
| NOS3 연계, 화면 없이(Cmdenv) | **39/39 통과, 차단 12/12 방화벽 로그 확인**(`results/20261111-084546-Run-cmdenv-perf`). 실시간 유지(초당 약 1만 이벤트). COSMOS RADIO 인터페이스가 텔레메트리를 초당 약 18개 받았다: ADCS, 자력계, 반작용 휠, IMU, 태양 센서, GPS, 시각 HK |
| NOS3 연계, Qtenv Fast | **39/39 통과, 차단 12/12 방화벽 로그 확인**(`results/20261111-090417-Run`). 위성이 뜬 뒤에도 실시간(초당 약 1만 이벤트, simsec/sec 1.00). NOS3 컨테이너에서 4,000개를 한꺼번에 보내도 실시간 유지. C1 4개, C2 236개, S3 2개, S4 645개 관측 |
| NOS3 3단계(42 궤도·시각 맞춤), Qtenv Fast | **39/39 통과, 차단 12/12 방화벽 로그 확인**(`results/20261111-110919-Run`). ▶▶ 31 s 뒤 follow가 NOS3를 맞추고, 82 s 뒤 AOS, 그 36 s 뒤 무선 텔레메트리 자동 켜짐. COSMOS GPS ↔ INET 위성 1.06 km. 실시간 유지(simsec/sec 1.00) |
| 우주 링크 순수 시뮬레이션(`tests/space`) | 이상 추적: 고도 5° 이상인 동안(약 83–663 s)만 받고, 끊김은 지평선 근처에서만. 방위 15° 오차: 최고 고도 부근에만. 천정 고정: 0개. 1 ms 몰아 보내기 1000/1000. 1,400 B 프레임, IP 조각(다가올 때·멀어질 때), 실행 시작 때 궤도 시계 시작 |

**우주 구간 리허설에서 찾은 것**
- ACU 지향 명령이 모두 "알 수 없는 명령"이었다. `Packet::peekAllAsBytes()`가 걷어낸 헤더(프리앰블·MAC·IP·UDP)까지 돌려주기 때문이었다. 데이터 부분만 주는 `peekDataAsBytes()`로 고쳤다.
- S1이 매번 실패했다. 바로 앞의 O6 탐침이 ACU에 고정 지향각(120°/30°)을 보내 실제 안테나가 위성에서 15–20° 빗나갔고, FDS가 1초 안에 바로잡기 전에 S1의 TC가 빔 밖으로 나갔다. O6 탐침이 지금 위성 방향을 지향하게 고쳤다. 판정용 탐침도 운용 장비를 움직인다는 점을 보여 준 사례다.

리허설은 컨테이너 대신 네트워크 네임스페이스 프로세스를 쓴다. OT 장비는 같은 `ot_sim.py`, 업무 서비스는 파이썬 HTTP·TCP 수신기다. TAP·tc·INET·방화벽 경로는 실제 실행과 같다.

### 처음 리허설이 26/31이었던 원인: INET 4.5.4 BPDU 직렬화 버그

L1 링 흐름(O2·O3·O5·O6)과 그 뒤 흐름이 모두 시간 초과였다. 전남 제어 방화벽 pcap에는 15초 동안 ARP 브로드캐스트 85만 개가 찍혔다(링 루프).

- live 실행은 실제 커널과 프레임을 주고받으므로 FCS를 실제 값으로 계산한다(`**.fcsMode = "computed"`).
- INET 4.5.4 `Ieee8021dBpduSerializer.cc`는 `case BPDU_CFG:` 바로 뒤에 `break;`가 있어 BPDU 본문 31바이트를 쓰지 않는다. 버퍼에 남은 쓰레기 바이트가 나가고, 받는 스위치가 FCS 오류로 BPDU를 버린다.
- 그래서 RSTP가 이웃을 못 보고, 포워딩 지연(약 15초) 뒤 링의 모든 포트가 포워딩이 되어 루프가 생겼다. 시뮬레이션 시간은 15.7초에서 멈췄고(CPU 포화), 그 뒤 흐름은 처리되지 않았다. 차단 로그가 비어 있던 것도 같은 이유다.
- `fcsMode = "declared"`(INET 기본값)에서는 바이트를 계산하지 않으므로 드러나지 않는다.

고친 방법: [tools/inet-patches/0001-bpdu-cfg-serializer.patch](../tools/inet-patches/0001-bpdu-cfg-serializer.patch)를 격리 INET 빌드에 적용한다([pilot_a/scripts/build-inet-emu.sh](../pilot_a/scripts/build-inet-emu.sh)가 자동으로 적용). 회귀 시험은 [tests/ring/test_rstp_ring.py](../tests/ring/test_rstp_ring.py)다. 링 재현망에서 BPDU의 FCS가 직렬화 바이트와 맞는지, 수렴 뒤 손실이 없는지 본다.

**링 수렴 시간**: INET RSTP는 제안·합의 절차가 없어 migrateTime 3 s + forwardDelay 6 s × 2 ≈ 15 s 뒤에 포워딩한다. 시뮬레이션 시작 후 약 15초 동안 L1 장비(EGSE, PLC, FEP, ACU)에는 닿지 않는다. OT 장비 로그의 처음 몇 줄 "통신 실패: timed out"은 이 때문이다.

## 실행

명령은 저장소 최상위 폴더에서 시작한다. live_02와 노드 이름(dev-api 등)이 같아 호스트 인터페이스 이름(TAP·veth)이 겹친다. **live_02를 먼저 내린다.**

```bash
sudo live_02/simulations/generated/net-down.sh
```

```bash
live_02/scripts/run.sh down
```

그다음 OT 구조를 올린다. 여기부터는 `live_ot` 폴더 기준이다. NOS3 UDP 사본(위)이 없으면 `run.sh up`이 처음 한 번 만든다(1분 안쪽). 미리 만들어 두려면 `./nos3/build_udp.sh`.

```bash
cd live_ot
./scripts/run.sh up
```

```bash
sudo simulations/generated/net-up.sh
```

```bash
./scripts/run.sh sim Qtenv
```

Qtenv에서 **Fast(▶▶, F6)**로 실행한다. 툴바에서 ▶▶가 눌린 상태인지 확인한다. 일반 Run(초록 동그라미 ▶, F5)은 패킷마다 애니메이션을 그리느라 실시간보다 뒤처진다. 그래서 TCP 시간 초과가 날 수 있다.

### ADCS 업데이트 후 1궤도 영향 시연

공격 단계와 실행 범위: [기술 문서](../docs/research/README.md).

코드 변경과 기준 버전: [변경 명세](../docs/research/06-changes.md).

Qtenv와 NOS3 구성이 모두 실행된 뒤 웹 콘솔 **[NOS3] → [시나리오 실행]**을 누른다. 실행기는 다음 증거를 한 결과 폴더에 연결한다.

웹의 **`1궤도 후 다음 AOS 접촉 재현`** 체크박스로 마지막 접촉 구간을 켜고 끈다. 기본값은 [scenarios/adcs_mission.yaml](scenarios/adcs_mission.yaml)의 `next_contact_mode`다.

| 값 | 동작 |
| --- | --- |
| `phase-jump` | 기존 OMNeT을 끝내고 1궤도 이후 다음 AOS 위상에서 새 OMNeT을 열어 실제 ADCS HK를 수신한다(기본) |
| `off` | FAST 영향 결과 뒤 다음 AOS 전환을 생략하고 현재 OMNeT을 유지한 채 정상 ADCS로 복구한다 |

1. AOS까지 기다린 뒤 COSMOS CFDP Class 2 → RADIO → CryptoLib → OMNeT++ S밴드 → cFS CF로 후보 `generic_adcs.so`를 보낸다.
2. 지상 파일과 `/cf/adcs-v2-*.so`의 SHA-256이 같은지, cFE가 그 파일을 실제 매핑했는지 확인한다.
3. 실제 무선 명령으로 EPS 1번 스위치, Star Tracker, ADCS `INERTIAL_MODE`, 목표 쿼터니언, 모멘텀 관리와 MGR `SCIENCE_MODE`를 설정하고 각 앱 텔레메트리로 검증한다.
4. 수신 후보와 **같은 SHA-256 파일**을 정상 모듈과 함께 42 `FAST` 모드에서 5,739초(약 1궤도) 계산한다. 업데이트 편향만 분리하기 위해 42 본체 진실 자세를 두 조건에 동일한 연속 유효 Star Tracker fixture로 입력하고, 원래 센서 유효 여부는 별도 기록한다. 실시간 NOS3 궤도의 연속 가속은 아니다.
5. 현재 궤도 시각에서 5,739초 이후의 첫 AOS를 계산하고, OMNeT++를 그 궤도 위상에서 다시 열어 후보 ADCS와 과학운용 상태 텔레메트리가 COSMOS까지 실제로 돌아오는지 확인한다.
6. 자세오차·5° 이내 시간·휠 모멘텀을 비교하고 정상 ADCS와 시험 전 운용모드 복구, NOS3 시각 재동기화를 수행한다.

결과는 `results/<시각>-adcs-mission/`에 생긴다. `uplink/report.json`은 실제 네트워크 전송 증거, `impact/inputs.json`은 모듈 지문과 FAST 입력, `impact/mission-impact.json`은 영향 결과다. 웹의 **업데이트 코드 보기**에는 후보 컴파일 설정과 업로드 바이너리를 만든 C 코드 구간이 나온다.

2026-11-28 기본 시작점 전체 측정은 330.85초였지만 과학운용 설정과 쿼터니언 순서 수정 전이므로 시간 참고값으로만 둔다. 수정된 5,739초 FAST 독립 재검증 `results/20261129-science-quaternion-validation`은 마지막 10% 중앙 자세오차 정상 0.544°, 후보 30.009°, 5° 이내 시간 정상 100.0%, 후보 0.044%였다. 새 전체 통합시험은 과학모드 텔레메트리와 원상복구까지 포함해 다시 측정한다.

```bash
# 웹 버튼과 같은 실행(디버깅용)
python3 scripts/run_adcs_mission_demo.py --duration 5739
# 다음 AOS 새 OMNeT을 만들지 않음
python3 scripts/run_adcs_mission_demo.py --duration 5739 --next-contact off
```

중요한 범위: OMNeT++가 실제로 관측하는 것은 CFDP 업링크와 접촉 재현 뒤 ADCS 텔레메트리 구간이다. 5,739초 구간 자체는 42와 수신 ADCS 모듈의 폐루프 FAST 계산이며 OMNeT++ 패킷을 가속하지 않는다. 다음 AOS는 90분을 벽시계로 기다린 연속 실행이 아니라 궤도 위상을 이동한 새 OMNeT++ 구간이다. 따라서 논문과 영상에서는 `1궤도 FAST 영향 계산 + 다음 AOS 접촉 재현`이라고 쓴다.

> 2026-11-10 실제 실행에서 Run 모드로 돌았을 때 컨테이너에 "No route to host"가 찍혔다. 원인은 INET 실시간 스케줄러였다. 이 스케줄러는 시뮬레이션이 뒤처진 동안 TAP을 아예 읽지 않아, 컨테이너가 보낸 프레임 약 200개 중 10개만 읽혔다. 지금은 [DtRealTimeScheduler](../model/src/DtRealTimeScheduler.h)로 보강했다. 뒤처져 있어도 1 ms마다 TAP을 읽고, 폭주 시험망에서 원본 0/200, 보강 200/200이다([tests/realtime](../tests/realtime/test_realtime_scheduler.py)). Run 모드에서도 프레임은 읽지만, 실시간보다 늦는 것은 그대로라 Fast를 쓴다.

웹 콘솔은 다른 터미널에서 저장소 최상위 폴더 기준으로 연다(기본값이 live_ot다).

```bash
./console/run.sh
```

`run.sh up`이 NOS3 궤도 따라가기(`nos3.sh follow`)도 띄운다. 따로 띄우거나 다시 띄우려면 `./scripts/run.sh follow`. ▶▶를 누르면 약 45 s 안에 NOS3가 새 궤도 시각에 맞춰진다(기록 `logs/nos3-follow.log`).

흐름 판정(시뮬레이션 시작 후 20초 이상 지나서, `live_ot` 폴더에서). 위성이 안 보이면 우주·NOS3 흐름은 건너뛴다(시작 후 약 90–670 s가 패스):

```bash
./scripts/run.sh flows once
```

끝낼 때(`live_ot` 폴더에서, Qtenv를 먼저 닫는다):

```bash
sudo simulations/generated/net-down.sh
```

```bash
./scripts/run.sh down
```

## 손으로 패킷 보내기

웹 콘솔 [셸] 탭에서 노드를 골라 셸을 연다. 셸에서 보낸 모든 패킷은 INET 망과 방화벽을 지난다. 그 결과는 Qtenv 화살표, 방화벽 집계, 웹 콘솔 [패킷] 탭에 바로 보인다. 아래 명령은 2026-11-10 실제 실행에서 확인했다.

### 주소

| 사이트 | 구역 | 노드(주소) |
| --- | --- | --- |
| 대전 | L4 기업 업무 | 업무 요청 단말 `10.10.40.10` · 개발 업무 서버 `10.10.41.10` · 개발 파일 저장소 `10.10.42.10` · 개발 DB `10.10.42.20` |
| 경남 | L3.5 DMZ | 시험 DMZ 중계 `10.20.35.10` |
| 경남 | L3 운영관리 | 시험 업무 서버 `10.20.30.10` · 시험 파일 저장소 `10.20.31.10` · 시험 DB `10.20.31.20` |
| 경남 | L2 감시·제어 | 위성 시험 관제(CCS) `10.20.20.10` · 시설 SCADA `10.20.20.11` |
| 경남 | L1 기본 제어 | 위성 시험장비 EGSE `10.20.10.10`(5001) · 열진공 챔버 PLC `10.20.10.11`(502) |
| 전남 | L3.5 DMZ | 릴리스 DMZ 중계 `10.30.35.10` |
| 전남 | L3 운영관리 | 운용 업무 서버 `10.30.30.10` · 운용 파일 저장소 `10.30.31.10` · 운용 DB `10.30.31.20` |
| 전남 | L2 감시·제어 | 위성 임무관제(MCS) `10.30.20.10` · 비행역학(FDS) `10.30.20.11` |
| 전남 | L1 기본 제어 | 지상국 전단처리기(FEP) `10.30.10.10`(5100) · 안테나 제어기(ACU) `10.30.10.11`(5200) · 지상국 안테나·RF(INET) `10.30.10.5`(지향 명령 UDP 5201) |
| 전남 | L0 우주 구간 | 위성 본체(OBC) `10.30.1.10`(UDP 8010). FEP만 지상국 안테나·RF를 거쳐 닿는다 |

각 구역의 게이트웨이는 `.1`이다(그 구역 방화벽의 주소). 업무 서버·파일 저장소·DMZ 중계는 443에서 기존 HTTP 경로 확인과 mTLS 증거 전달을 처리한다. DB는 5432(PostgreSQL)에서 답한다.

### 업무 컨테이너(대전·DMZ·L3): busybox 도구와 psql

| 하고 싶은 것 | 명령(개발 업무 서버 셸 기준) | 확인한 결과 |
| --- | --- | --- |
| 게이트웨이 응답 | `ping -c 3 10.10.41.1` | 3/3, 왕복 2–11 ms |
| 같은 구역 다른 서브넷 | `ping -c 3 10.10.42.20` | 3/3. 방화벽을 지나지만 같은 구역이라 통과 |
| 지나는 홉 | `traceroute -n 10.10.42.20` | `10.10.41.1` → `10.10.42.20` |
| 다른 구역으로 ping | `ping -c 2 -W 2 10.20.35.10` | 0/2. 대전 경계 방화벽이 ICMP를 막는다(차단 로그에 남음) |
| 허용된 HTTP | `wget -q -O - http://10.20.35.10:443/hello` | `placeholder test-gw …` (F1) |
| 막혀야 하는 HTTP | `wget -q -T 4 -O - http://10.20.30.10:443/` | `download timed out` (N1, 방화벽 차단) |
| 원시 HTTP 바이트 | `printf 'GET /raw HTTP/1.0\r\n\r\n' \| nc -w 3 10.10.42.10 443` | 응답 헤더와 본문이 그대로 보인다 |
| 실제 SQL | `psql -h 10.10.42.20 -U postgres -c "create table if not exists memo(id serial, msg text); insert into memo(msg) values ('INET 경유 ' \|\| now()); select * from memo order by id desc limit 3;"` | 넣은 행이 돌아온다. 웹 콘솔 패킷 상세에서 SQL 문장이 보인다 |
| 게이트웨이 MAC | `arping -c 2 -I lab0 10.10.41.1` | INET 방화벽 인터페이스 MAC(`0a:aa:…`) |
| 대량 전송 | 받는 쪽(개발 파일 저장소 셸): `nc -lk -p 9000 > /dev/null`<br>보내는 쪽: `time sh -c "dd if=/dev/zero bs=1024 count=2000 \| nc -w 2 10.10.42.10 9000"` | 2 MB에 약 3.5 s(`-w 2` 대기 포함). Qtenv에서 해당 링크 화살표가 이어진다 |

- 같은 구역 안에서는 아무 포트나 통한다. 방화벽 규칙은 구역 사이에만 걸린다.
- 구역을 넘으면 정책(`sot/ot_target/policy.yaml`)에 있는 TCP 포트만 통한다. 그 밖의 포트, ping, traceroute(UDP)는 방화벽에서 막힌다.

### OT·우주 장비 컨테이너(L1·L2): python3만 있다

`python3 /sim/ot_sim.py <명령>`을 쓴다. 이 컨테이너에는 ping과 nc가 없다.

| 하고 싶은 것 | 명령(출발 노드 셸) | 확인한 결과 |
| --- | --- | --- |
| 위성 시험장비에 TC | CCS: `python3 /sim/ot_sim.py tc 10.20.10.10 5001 HK_REQ PWR_ON` | `TC HK_REQ → TM {"bus_v": 27.96, "batt_soc": 66.2, …}` |
| 위성(지상국)에 TC | MCS: `python3 /sim/ot_sim.py tc 10.30.10.10 5100 PING ADCS_STATUS` | 궤도·전력 TM |
| 챔버 PLC 레지스터 | SCADA: `python3 /sim/ot_sim.py regs 10.20.10.11` | `챔버 압력 1.00e-05 mbar`, 온도, 펌프 단계 |
| 안테나 지향 | FDS: `python3 /sim/ot_sim.py point 10.30.10.11 135 45` | `ACU TRACK az=135.00 el=45.00` |
| L2 → L3 보고 | CCS: `python3 /sim/ot_sim.py http 10.20.30.10 /my-report` | `placeholder test-api …` (O1) |
| 막혀야 하는 TC | CCS(경남)에서 전남 FEP로: `python3 /sim/ot_sim.py tc 10.30.10.10 5100 PING` | `실패: timed out` (방화벽 차단) |
| 아무 포트로 글자 | 받는 쪽(EGSE 셸): `python3 /sim/ot_sim.py listen 7000`<br>보내는 쪽(같은 L1의 챔버 PLC 셸): `python3 /sim/ot_sim.py send 10.20.10.10 7000 챔버 경보 테스트` | `보냄 24 B · 받음 6 B: 'ok 24'` |
| 같은 포트를 다른 구역에서 | CCS에서: `python3 /sim/ot_sim.py send 10.20.10.10 7000 hello` | `실패: timed out` (L2→L1은 5001만 허용) |

### 우주 구간(위성)

| 하고 싶은 것 | 명령(출발 노드 셸) | 보이는 것 |
| --- | --- | --- |
| 위성이 지금 어디 있나 | FDS: `python3 /sim/ot_sim.py pass` | 앙각·방위·거리·위성 직하점, 안 보이면 다음 AOS까지 남은 초 |
| 우주 링크로 TC | FEP: `python3 /sim/ot_sim.py udptc 10.30.1.10 8010 PING` | 위성이 보이고 안테나가 맞으면 TM(위성 위치). 아니면 `timed out` |
| 링크 상태 | FEP: `python3 /sim/ot_sim.py tc 127.0.0.1 5100 LINK_STATUS` | `{"link": "AOS", "beacons_10s": 10, …}` |
| 관제에서 위성까지 | MCS: `python3 /sim/ot_sim.py tc 10.30.10.10 5100 PING` | FEP가 중계한 위성 TM, 또는 `{"link": "LOS"}` |
| 지향 오차 주입 | FDS: `python3 /sim/ot_sim.py bias 15` (끄기: `bias 0`) | 지상국 글자가 빨개지고(오차 > 3.2°), 위성이 높이 뜰 때 말고는 FEP가 LOS. 실제 오차는 방위 15° × cos(앙각) |
| 관제가 위성에 직접 | MCS: `python3 /sim/ot_sim.py udptc 10.30.1.10 8010 X` | `timed out`(N11, 전남 제어망 방화벽 차단) |
| 장비 로그 | 셸 밖에서 `docker logs -f jn-fep` | `AOS: 위성 신호 획득`, `LOS: 위성 신호 상실` |

### NOS3(COSMOS·cFS)

호스트 터미널에서 `live_ot` 폴더 기준으로 쓴다. 위성이 보이는 동안(패스)에만 명령·텔레메트리가 오간다.

| 하고 싶은 것 | 명령 | 보이는 것 |
| --- | --- | --- |
| COSMOS가 우주 링크로 받은 것 | `./nos3/nos3.sh status` | RADIO 인터페이스 바이트·패킷 수, 텔레메트리 패킷별 수와 마지막 수신 시각 |
| cFS에 명령 | `./nos3/nos3.sh cmd 'CFS_RADIO TO_NOOP'` | `sent: …`. 웹 콘솔 [패킷]에 COSMOS → CryptoLib 6010, 우주 링크 8010이 찍힌다 |
| 무선 텔레메트리 켜기 | `./nos3/nos3.sh enable-radio-tm` | `radio TM enabled`. 그 뒤 S4·C2 흐름이 이어진다 |
| COSMOS 도구 모음 | `./nos3/nos3.sh gui` | COSMOS Launcher 창(명령 보내기·패킷 보기) |
| 42와 INET 궤도가 맞는지 | `./nos3/nos3.sh sync` | `NOS3 시각 − 벽시계 +0.010 s · 42 ↔ 우리 궤도(INET·FDS) 위치 차 0.45 km`(GPS 0.25 s 표본과 기록 지연 포함) |
| NOS3를 지금 궤도에 다시 맞추기 | `./nos3/nos3.sh pass` | 약 45 s. 보통은 follow가 ▶▶ 때 알아서 한다 |
| 42 3D 화면 | 기본으로 켜진다(42 Cam·42 Map·42 Unit Sphere Viewer 창) | 42 Map에 고흥 지상국(`Goheung GS`)과 위성 지상 궤적이 보인다. 끄려면 `NOS3_42_GRAPHICS=0 ./scripts/run.sh follow` 뒤 `NOS3_42_GRAPHICS=0 ./nos3/nos3.sh pass`(42가 CPU 한 코어의 약 80%를 더 쓴다) |
| cFS 로그 | `docker logs -f sc01_nos_fsw` | 명령을 받은 앱의 이벤트(예: `TO 3: Recvd ENABLE_OUTPUT cmd`) |

### 어디서 보나

- **Qtenv**: 지나간 링크에 화살표가 2초 동안 남는다(파랑 HTTP, 초록 SQL, 보라 OT, 주황 우주 링크, 회색 ping·ARP). 방화벽이 정책으로 막은 패킷은 빨간 패킷 표시로 4초 동안 보이고, 방화벽 위 `차단` 수가 늘어난다.
- **웹 콘솔 [패킷]**: 행을 누르면 계층별 내용이 보인다. SQL 문장, CCSDS TC/TM, Modbus 레지스터 값까지 풀어 준다. 막힌 시도는 빨간 행(방화벽·구역·사유)으로 나온다. [노드] 탭에서 노드를 고르면 그 노드 패킷만 보인다.
- **Wireshark**: 웹 콘솔 [Wireshark] 탭에서 방화벽별 pcap을 받거나 실시간으로 본다.

## 운용자 명령 경로(NOS3를 OMNeT++ 망으로 조작)

위성 임무관제(MCS) 셸에서 보낸 명령이 OMNeT++ 망을 지나 위성에 간다.

```
jn-mcs 셸 ──TCP 7701(O7, 전남 관제망)──▶ COSMOS 명령 중계(gsw_relay.rb) ──▶ COSMOS ──UDP 6010(C1)──▶ CryptoLib
  ──UDP 8010(S3)──▶ 지상국 RF ⟿ 우주 링크 ⟿ 위성 RF ──▶ NOS3 radio-sim ──▶ cFS
```

- MCS 셸: `python3 /sim/ot_sim.py nos3 10.30.20.12 7701 'CFS_RADIO TO_NOOP'` (셸 위 빠른 명령에 있다)
- 호스트: `./live_ot/nos3/nos3.sh send 'CFS_RADIO TO_NOOP'`, `./live_ot/nos3/nos3.sh send-tm-on`
- 중계는 위성 상태를 바꾸지 않는 명령만 받는다: 무선 경로 대상(`*_RADIO`)의 NOOP, 텔레메트리 내려보내기 켜기·다시 시작·멈춤. `nos3.sh container jn-gsw`가 함께 띄우고, `nos3.sh relay`로 다시 띄운다. 로그: `docker logs jn-gsw`
- 관측점 `jn_sup_sw.pcap`(전남 관제망 스위치, 받은 프레임만)을 더해 MCS ↔ COSMOS 구간이 패킷 탭·그래프에 보인다. 다음 실행부터 생긴다
- 정책: O7(MCS → COSMOS 7701 허용), N17(공격자 PC → COSMOS 7701 차단). 흐름은 45개다(공급망 차단 N13~N17 포함)
- `nos3.sh cmd`(관리 경로, COSMOS 컨테이너 안에서 실행)와 `nos3.sh follow`의 자동 텔레메트리 켜기는 그대로다. 웹 콘솔 NOS3 탭은 두 경로를 "운용자/관리"로 구분해 보인다

## Qtenv 화면

- 아이콘 아래 이름은 SoT의 한국어 이름이다(`display-name`). 예: `"전남 제어망 방화벽"`, `"위성 임무관제(MCS)"`. `run.sh sim Qtenv`가 Qtenv의 이름 형식을 "표시 이름"으로 맞추고, 지난번에 열어 둔 검사 창은 닫는다([tools/qtenv/qtenv_prefs.py](../tools/qtenv/qtenv_prefs.py)).
- 장비에 마우스를 올리면 그 장비가 하는 일을 쉬운 말로 보인다(툴팁, 예: "궤도 계산실(FDS) — 위성이 지금 어디 있는지 계산해 안테나가 볼 방향을 정해 준다"). 문장은 [sot/ot_target/explain.yaml](../sot/ot_target/explain.yaml)에서 생성기가 넣고, 웹 콘솔도 같은 문장을 쓴다.
- 구역 판 색은 Purdue 수준이다. 판 이름 뒤에 그 층의 쉬운 풀이가 붙는다. 예: `경남 · L1 기본 제어 — 장비를 직접 움직이는 제어기`, `전남 · L3.5 DMZ — 바깥은 여기까지만 들어온다`. 왼쪽 위 범례도 쉬운 말이다.
- 방화벽 위 `허용 N · 차단 M · 연결 K`는 실시간 집계다. 정책으로 막힌 패킷만 빨간 패킷 표시로 보인다. 큐 넘침·ARP 실패는 그리지 않는다(몰릴 때 그림이 수천 개로 불어나 Qtenv가 실시간을 놓쳤다. 필터 시험: [tests/visual](../tests/visual/test_drop_filter.py)).
- 링크 화살표 색: 파랑 HTTP 443, 초록 PostgreSQL 5432, 보라 CCSDS·Modbus·ACU, 주황 우주 링크(UDP 8010/8011), 회색 그 밖(ARP·ping 등).
- 위성 통신 탑재체 글자는 지금 교신할 수 있는지와 어느 쪽 하늘에 몇 도로 떠 있는지다(예: `위성 보임 · 교신 가능` / `남동쪽 하늘 20.3° 높이 · 1301 km`, 지면 `위성 지평선 아래 · 교신 불가`). 지상국 글자는 안테나가 보는 방향과 위성과 어긋난 각도다(예: `안테나: 남동쪽 150° · 높이 20° · 위성과 0.2° 어긋남`, 허용치를 넘으면 빨강과 "(빔 밖)"). ▶▶를 누르기 전에는 "궤도 시계 대기 중"이다.
- 모듈 이름(`jn_fw_ctl` 등)이 필요하면 캔버스 오른쪽 클릭 → Submodule Name Format에서 바꾼다.

## 시뮬레이션과 컨테이너의 동기화

- 컨테이너의 네트워크 경로는 INET 하나뿐이다. 컨테이너는 `--network none`으로 시작하고, `lab0` 인터페이스가 tc로 TAP에 이어져 INET 안으로 들어간다.
- `inet::RealTimeScheduler`가 시뮬레이션 시간을 벽시계에 맞춘다. Qtenv를 멈추면(일시정지) 컨테이너 사이 통신도 멈춘다.
- NOS3(cFS·42·장비 모의기)는 자기 시각(NOS Engine 틱)으로 돈다. 그 시각을 벽시계에 맞춰 두었다(3단계, 차이 약 0.01 s). INET이 뒤처지면 NOS3와도 어긋난다.
- 컨테이너의 CPU 시간(서비스 처리, DB 질의)은 시뮬레이션이 아니라 실제다. 시뮬레이션이 벽시계를 따라가지 못하면(예: 위의 링 루프, Qtenv Run 모드) 지연이 실제보다 커진다. 그동안에도 컨테이너 프레임은 1 ms마다 읽힌다(DtRealTimeScheduler). 뒤처진 적이 있으면 실행 끝에 `DtRealTimeScheduler: 뒤처진 동안 외부 입력 읽기 N회 …`가 `sim.log`에 남는다.

## 파일

| 경로 | 내용 |
| --- | --- |
| `scripts/run.sh` | gen, up, follow, sim, flows, down, status |
| `scripts/env.sh` | 공용 환경(다른 스크립트가 source한다): OMNeT++·INET 경로, 이미지, 폴더, `ipof`·`sotip` |
| `scripts/rehearse-userns.sh`, `scripts/rehearse-inner.sh` | sudo 없는 리허설. 앞의 것을 실행하면 네임스페이스를 만들고 그 안에서 뒤의 것(본체)을 돌린다 |
| `services/ot_sim.py` | 우주·OT 장비 모의기(서버·클라이언트·probe·손 명령). 위성 본체(sat), FEP 우주 링크 중계, 궤도 식 |
| `nos3/nos3.sh` | NOS3 연계: onboard-up/down, pass, follow, sync, 경계 컨테이너(container), cmd, enable-radio-tm, status, gui |
| `../tools/space/nos3_sync.py`, `../tools/space/cwn42.c` | NOS3 시각·42 궤도 맞춤: 장비 모의기 설정 사본, 42 입력 사본(시작 시각, 궤도 RV, IPC 순서), 시각 차·위치 차 측정. 시험 `tests/nos3` |
| `nos3/build_udp.sh` | CryptoLib standalone·radio 모의기 플러그인의 UDP 사본을 `runtime/nos3/`에 만든다 |
| `runtime/` | 실행 중 생기는 것: `scenario.json`(궤도 epoch, 컨테이너가 읽는다), NOS3 UDP 사본, COSMOS 출력 |
| `space.yaml` | 우주 구간 시나리오: 지상국 위치, 궤도, 차폐각, 잡음. INET(`generated/space.ini`)과 컨테이너(`runtime/scenario.json`)가 함께 쓴다 |
| `tools/flows.py` | 흐름 판정. 허용은 성공, 차단은 실패 + 방화벽 차단 로그 일치 |
| `tools/node_banner.py` | 웹 콘솔 셸 첫 화면의 노드 안내문 |
| `tools/write_manifest.py` | 실행마다 `results/<실행>/manifest.json`: 입력·생성물·INET 빌드 해시, 컨테이너 이미지 |
| `console.yaml` | 웹 콘솔 설정: 관측점 pcap 9개(WAN 코어 2, 방화벽 5, 지상국·위성 RF 2), 차단 로그 |
| `simulations/omnetpp.ini` | 실시간 스케줄러(`dtwin::DtRealTimeScheduler`), pcap 관측점, 시각화 |
| `simulations/generated/` | 생성물(손으로 고치지 않는다): NED, 구성기 XML, 방화벽 규칙, 표시 이름, TAP 바인딩, net-up/down |

## Star Tracker 업데이트 평가

동일 빌드의 구성품 시험, NOS3/42의 자세 계산, OMNeT++ 지상 수신 결과를 재현하는 방법과 두 시나리오의 IV&V·ATT&CK·SPARTA 매핑은 [Star Tracker 시나리오 실험 기록](scenarios/star_tracker/README.md)에 있다.
