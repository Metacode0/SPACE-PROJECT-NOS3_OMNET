# 위성산업 OT/ICS 네트워크 디지털 트윈 · OMNeT++ × NASA NOS3

위성 제작·시험(AIT)과 지상국 운용을 하는 기업망을 OMNeT++ 6 / INET 4.5 위에 재현한 네트워크 디지털 트윈이다.
**실제 Docker 컨테이너 24개**가 시뮬레이션 망(라우터, 방화벽 7대, RSTP 링, S밴드 우주 링크)을 지나 서로 통신한다.
지상국 COSMOS가 보낸 명령은 이 망과 우주 링크를 지나 **NASA NOS3의 비행 소프트웨어(cFS)** 에 닿고, 텔레메트리가 같은 길로 돌아온다.
모든 패킷은 Qtenv와 웹 콘솔에서 계층별로 본다.

![Qtenv에서 본 OT/ICS 구조 55노드. 노드 위 글자는 실시간 허용·차단 수, 지상국 안테나 지향각, 위성 앙각](docs/images/qtenv_live_ot.png)

<sub>Qtenv 실시간 화면(55노드, 위성 패스 중). 녹색 점은 실제 Docker 컨테이너, 보라 화살표는 OT·우주 트래픽, 방화벽 위 글자는 허용·차단 수, 지상국 글자는 안테나 지향각과 위성 앙각이다.</sub>

## 한눈에 보기

| | |
| --- | --- |
| ![웹 콘솔 NOS3 탭](docs/images/console_nos3.png) | ![흐름 판정](docs/images/console_flows.png) |
| **NOS3.** 명령이 위성까지, 텔레메트리가 COSMOS까지 오는 길을 관측점마다 센다. 왼쪽 레일 굵기가 지난 비율이다. 이 패스에서 지상국은 TM 프레임의 98%를 받았지만 COSMOS까지는 18%만 갔다 | **흐름.** 정책 흐름 39개를 콘솔에서 판정한다(39/39). 위에 시뮬레이션 시계와 위성 패스 띠가 있다 |
| ![NOS3 텔레메트리 패킷 상세](docs/images/console_packet_nos3.png) | ![SQL 질의 해석](docs/images/console_packet_sql.png) |
| **패킷 상세.** TM 전송 프레임, SDLS 보안 머리, cFS 텔레메트리 필드(42가 계산한 GPS 위치·속도)까지 푼다 | **업무 DB.** 개발 서버 → 개발 DB의 실제 SQL이 시뮬레이션 망을 지나는 모습 |
| ![컨테이너 셸과 빠른 명령](docs/images/console_shell.png) | ![컨테이너별 트래픽](docs/images/console_node_traffic.png) |
| **셸.** 컨테이너 안의 실제 셸. 빠른 명령(정책 흐름, 장비 명령)을 누르면 셸에 들어간다 | **컨테이너.** 상태와 보낸·받은 수, 종류별 트래픽, 주고받은 상대, 관련 정책 흐름 |
| ![NOS3 42 지도](docs/images/nos3_42_map.png) | ![COSMOS 명령·텔레메트리 서버](docs/images/nos3_cosmos.png) |
| **NOS3 42.** 시뮬레이션과 같은 궤도를 도는 위성과 고흥 지상국(Goheung GS) | **COSMOS.** RADIO 인터페이스(우주 링크)로 받은 바이트 |

![웹 콘솔 전체 보기: 토폴로지, 위성 패스 띠, 패킷](docs/images/console_full.png)

## 무엇을 재현하나

- **단일 원천(SoT)에서 생성.** 장비·링크·주소·구역·흐름은 [`sot/ot_target/`](sot/ot_target/)의 YAML 하나에서 온다. 생성기가 NED, 주소 구성, 방화벽 규칙, TAP 접속 스크립트, 구조도를 만들고 검사기가 구조 불변식(G1–G12)을 확인한다.
- **실제 컨테이너 ↔ 시뮬레이션 망.** 업무 서버·DB, OT·우주 장비 모의기, NOS3 경계 노드가 veth–TAP으로 INET에 붙는다. 정책 흐름 39개(허용 27, 차단 12)를 실제 요청으로 판정한다.
- **OT/ICS 구조.** Purdue 수준(L0–L4)과 IEC 62443 구역·관로, DMZ, 상태 기반 방화벽 7대(ACL·연결 추적·IP 조각 추적·차단 로그), L1 RSTP 링 2개.
- **우주 구간.** 550 km 태양동기궤도 위성, 지상국 조향 안테나, 지구 가림, 열잡음, S밴드 링크. 위성이 지평선 위에 있을 때만 링크가 열린다.
- **NASA NOS3 연계.** COSMOS → CryptoLib(SDLS) → S밴드 → radio-sim → cFS로 명령이 가고 텔레메트리가 돌아온다. 42(궤도 동역학)의 시각·궤도를 시뮬레이션 궤도에 맞춘다(시각 차 0.1 s 안쪽, 위치 차 약 1 km). NOS3 시각 구동기는 밀림 없는 사본을 써서 시간이 지나도 차이가 벌어지지 않는다.
- **웹 통제 콘솔.** 시뮬레이션 시계(실행 중·멈춤·시간 한도), 패킷 계층별 해석(HTTP, PostgreSQL, CCSDS, Modbus, ACU, NOS3 프레임), 방화벽 차단 이벤트, 흐름 판정(실패 이유 포함), 컨테이너 셸과 빠른 명령, Wireshark 실시간 스트림, 위성 패스 띠, NOS3 연계 구간 집계.

## 구성

```mermaid
flowchart LR
  subgraph SOT["단일 원천 sot/ot_target"]
    TOPO["topology.yaml<br>장비·링크"]
    IPAM["ipam.yaml<br>주소"]
    POL["policy.yaml<br>관로·규칙·흐름"]
  end
  GEN["생성기 tools/gen<br>NED · 주소 구성 · 방화벽 규칙<br>net-up/down"]
  subgraph SIM["INET 시뮬레이션 · Qtenv 실시간"]
    NET["라우터 · 방화벽 7대 · RSTP 링"]
    RF["지상국 안테나·RF ⇄ S밴드 ⇄ 위성 RF"]
  end
  subgraph DOCKER["실제 Docker 컨테이너 24개"]
    BIZ["업무 서버·DB 12"]
    OT["OT·우주 장비 9"]
    EDGE["NOS3 경계 3<br>COSMOS · CryptoLib · radio-sim"]
  end
  subgraph NOS3["NOS3 위성 안 18개"]
    FSW["cFS 비행 SW"]
    S42["42 궤도·자세"]
    SIMS["장비 모의기 14"]
  end
  CON["웹 콘솔 console/<br>패킷 · 흐름 · 셸 · NOS3"]
  SOT --> GEN --> SIM
  DOCKER <-->|"veth ⇄ TAP"| SIM
  EDGE <-->|"NOS3 내부망"| NOS3
  SIM -->|"pcap · 차단 로그"| CON
  CON -->|"docker exec · nos3.sh"| DOCKER
```

## 망 구조

![OT/ICS 목표 구조](docs/diagrams/ot_target.png)

세 사이트와 우주 구간이 사업자 WAN으로 이어진다. 바닥판 색은 Purdue 수준이다.

| 사이트 | 구역(수준) | 실제 컨테이너 |
| --- | --- | --- |
| 대전 · 개발기관 | 기업 업무(L4) | 업무 요청 단말, 개발 업무 서버, 개발 파일 저장소, 개발 DB |
| 경남 · 제조·시험(AIT) | DMZ(L3.5), 운영관리(L3), 감시·제어(L2), 기본 제어(L1) | 시험 DMZ 중계, 시험 업무 서버·파일 저장소·DB, 위성 시험 관제(CCS), 시설 SCADA, 위성 시험장비 EGSE, 열진공 챔버 PLC |
| 전남 · 운용기관(지상국) | DMZ(L3.5), 운영관리(L3), 감시·제어(L2), 기본 제어(L1) | 릴리스 DMZ 중계, 운용 업무 서버·파일 저장소·DB, 임무관제(MCS), 비행역학(FDS), COSMOS, 지상국 전단처리기(FEP), 안테나 제어기(ACU), CryptoLib |
| 우주 | 위성(L0) | 위성 본체(OBC), NOS3 위성 무선(radio-sim) |

컨테이너 이름과 주소는 [실험 안내서](docs/EXPERIMENTS.md#컨테이너와-주소)에 있다.

## 데이터 흐름

### 업무·OT·우주 장비

```mermaid
flowchart LR
  subgraph DJ["대전 L4"]
    DAPI["개발 업무 서버<br>dev-api"] -->|"F0c SQL 5432"| DDB[("개발 DB")]
    DAPI -->|"F0b HTTP 443"| DOBJ["개발 파일 저장소"]
  end
  subgraph GN["경남 AIT"]
    CCS["위성 시험 관제 CCS"] -->|"O2 CCSDS TC/TM 5001"| EGSE["위성 시험장비 EGSE"]
    SCADA["시설 SCADA"] -->|"O3 Modbus/TCP 502"| PLC["열진공 챔버 PLC"]
  end
  subgraph JN["전남 지상국"]
    MCS["임무관제 MCS"] -->|"O5 CCSDS 5100"| FEP["지상국 전단처리기 FEP"]
    FDS["비행역학 FDS"] -->|"O6 지향 명령 5200"| ACU["안테나 제어기 ACU"]
  end
  FEP -->|"S1 UDP 8010 · 위성이 보일 때"| SAT["위성 본체 OBC"]
  SAT -->|"S2 UDP 8011 TM·비컨"| FEP
  DAPI -->|"F1 HTTP 443 · WAN"| TGW["경남 시험 DMZ 중계"]
```

허용 흐름 외에는 모두 막힌다. 예를 들어 경남 시험 업무 서버가 대전 개발 DB에 직접 붙으면 경남 DMZ 방화벽이 버리고 차단 로그를 남긴다([실험 2](docs/EXPERIMENTS.md#실험-2-다른-사이트-db에-직접-붙기-차단)).

### NOS3 명령·텔레메트리

```mermaid
sequenceDiagram
  autonumber
  participant G as COSMOS<br>(jn-gsw)
  participant F as 전남 제어망<br>방화벽
  participant C as CryptoLib<br>(jn-crypto)
  participant R as 지상국 안테나·RF
  participant S as 위성 RF
  participant N as radio-sim<br>(jn-nos3)
  participant W as cFS<br>(NOS3 위성 안)
  G->>F: C1 cFS 명령 우주 패킷 UDP 6010
  F->>C: 규칙 jn-gsw → jn-crypto:6010
  C->>R: S3 TC 전송 프레임 + SDLS 머리 UDP 8010
  R-->>S: S밴드(위성이 지평선 위일 때만)
  S->>N: TC 프레임
  N->>W: 명령(NOS Engine)
  W->>N: 텔레메트리
  N->>S: S4 TM 전송 프레임 UDP 8011(1790 B, IP 조각 2개)
  S-->>R: S밴드
  R->>C: TM 프레임
  C->>F: C2 텔레메트리 우주 패킷 UDP 6011
  F->>G: 규칙 jn-crypto → jn-gsw:6011
```

관측점은 전남 제어망 방화벽(C1·C2), 지상국 안테나·RF(S3 송신·S4 수신), 위성 통신 탑재체(S3 수신·S4 송신)의 pcap이다.
웹 콘솔 NOS3 연계 탭이 이 여섯 지점을 세어 손실 위치를 보인다. NOS3 42의 궤도와 시각은 Qtenv에서 ▶▶를 누를 때 시뮬레이션 궤도에 다시 맞춰진다.

## 필요한 것

- Linux 또는 WSL2(사용자 네임스페이스·TAP·tc), Docker, sudo(망 접속 스크립트만)
- [OMNeT++ 6.0.3](https://omnetpp.org/)(기본 위치 `~/omnetpp-6.0.3`)
- INET 4.5.4 에뮬레이션 빌드(기본 위치 `~/inet-4.5.4-emu`): INET 4.5.4 소스(`~/inet-4.5.4`)에서 [`pilot_a/scripts/build-inet-emu.sh`](pilot_a/scripts/build-inet-emu.sh)로 만든다. [INET 패치](tools/inet-patches/README.md)가 자동으로 적용된다
- Python 3.10 이상: `pip install -r requirements.txt`
- 선택: [NASA NOS3](https://github.com/nasa/nos3) v1.07(기본 위치 `~/nos3`, 빌드까지). 없으면 NOS3 연계만 빠진다

설치 위치는 환경 변수 `LIVE_OMNET_ROOT`, `LIVE_INET_EMU`, `NOS3_DIR`로 바꾼다.

## 빠르게 시작

저장소 루트에서 실행한다.

```bash
source ~/omnetpp-6.0.3/setenv -q && source ~/inet-4.5.4-emu/setenv -q
make -C model/src MODE=release            # 프로젝트 모델(libdtwin.so), 처음 한 번
./live_ot/scripts/run.sh gen              # SoT → 시뮬레이션 입력·접속 스크립트
./live_ot/scripts/run.sh up               # 컨테이너 24개, NOS3 위성 안, 궤도 따라가기(약 1분)
sudo ./live_ot/simulations/generated/net-up.sh    # TAP·veth 접속
./live_ot/scripts/run.sh sim Qtenv        # Qtenv가 뜨면 ▶▶(Fast)
```

다른 터미널에서 웹 콘솔을 띄우고, 출력된 `http://localhost:8080/?token=…`을 브라우저에서 연다.

```bash
./console/run.sh
```

▶▶ 뒤 약 90초부터 10분 동안 위성이 지상국 위로 지나간다(콘솔 위쪽 패스 띠). 그사이 흐름 39개를 판정한다.

```bash
./live_ot/scripts/run.sh flows once
```

끝낼 때는 Qtenv를 닫고 다음을 실행한다.

```bash
sudo ./live_ot/simulations/generated/net-down.sh && ./live_ot/scripts/run.sh down
```

## 실험해 보기

[**실험 안내서**](docs/EXPERIMENTS.md)에 컨테이너 안에서 직접 해 보는 실험과 확인 위치를 정리했다. 모든 명령은 실제 실행에서 확인했다.

| 실험 | 해 보는 것 | 확인 위치 |
| --- | --- | --- |
| [1. 업무 DB 쓰고 읽기](docs/EXPERIMENTS.md#실험-1-업무-db-쓰고-읽기) | 개발 서버에서 개발 DB에 테이블을 만들고 넣고 읽는다 | 콘솔 패킷 탭의 SQL 해석 |
| [2. 다른 사이트 DB 차단](docs/EXPERIMENTS.md#실험-2-다른-사이트-db에-직접-붙기-차단) | 경남 서버가 대전 DB에 직접 붙는다 | 빨간 차단 행, 방화벽 차단 로그 |
| [3. 파일 저장소·DMZ 경유](docs/EXPERIMENTS.md#실험-3-파일-저장소와-dmz-경유-요청) | HTTP 요청이 WAN·DMZ를 지난다 | 패킷 경로, 흐름 ID |
| [4. 챔버 PLC 읽기(Modbus)](docs/EXPERIMENTS.md#실험-4-열진공-챔버-plc-읽기-modbustcp) | SCADA가 PLC 레지스터를 읽는다 | Modbus 해석(압력·온도) |
| [5. 위성 시험 명령(CCSDS)](docs/EXPERIMENTS.md#실험-5-위성-시험-명령-ccsds-tctm) | CCS → EGSE, MCS → FEP 명령 | CCSDS TC·TM 해석 |
| [6. 안테나 지향 오차](docs/EXPERIMENTS.md#실험-6-안테나-지향-오차-주입) | FDS에 지향 오차를 넣어 링크를 잃는다 | Qtenv 지상국 글자, LOS 응답 |
| [7. 우주 링크](docs/EXPERIMENTS.md#실험-7-우주-링크-패스-안과-밖) | 패스 안·밖에서 위성에 TC를 보낸다 | 위성 응답, 패스 띠 |
| [8. NOS3 명령 보내기](docs/EXPERIMENTS.md#실험-8-nos3-명령-보내기-인가된-경로) | COSMOS로 cFS에 명령을 보낸다 | NOS3 탭의 위성 도달 |
| [9. NOS3 명령 주입](docs/EXPERIMENTS.md#실험-9-다른-컨테이너에서-nos3-명령-주입-차단) | 다른 컨테이너에서 같은 명령 바이트를 보낸다 | 방화벽 차단 로그 |
| [10. NOS3 텔레메트리](docs/EXPERIMENTS.md#실험-10-nos3-텔레메트리-따라가기) | 패스 중 텔레메트리를 켜고 손실 구간을 본다 | NOS3 탭 레일, COSMOS |
| [11. Wireshark](docs/EXPERIMENTS.md#실험-11-wireshark로-실시간-보기) | 관측점 pcap을 실시간으로 받는다 | Wireshark |
| [12. 노드 더하기](docs/EXPERIMENTS.md#실험-12-내-컨테이너-노드-더하기) | SoT에 컨테이너를 더한다 | Qtenv, 콘솔 |

## 폴더

| 폴더 | 내용 |
| --- | --- |
| [`live_ot/`](live_ot/README.md) | **주 실행.** OT 구조 55노드, 실제 컨테이너 24개, 우주 구간, NOS3 연계 |
| [`console/`](console/README.md) | 웹 통제 콘솔(aiohttp + 순수 JS): 패킷 해석, 흐름, 셸, Wireshark, 패스 띠, NOS3 연계 |
| [`model/`](model/) | 프로젝트 OMNeT++ 모델(`libdtwin.so`): 방화벽, 실시간 스케줄러, 궤도·안테나·지구 가림·열잡음·우주 링크 MAC |
| [`sot/`](sot/) | 단일 원천: `ot_target`(OT 목표 구조), `current_02`, `pilot_a`, 스키마와 OT 규칙 |
| [`tools/`](tools/) | 검사기, 생성기, 패킷 콘솔(CLI), Qtenv 설정, 우주·NOS3 맞춤, INET 패치 |
| [`tests/`](tests/) | 전체 시험(pytest) |
| [`docs/`](docs/) | 실험 안내서, 설계·검토·조사 문서, 구조도, 화면 |
| [`pilot_a/`](pilot_a/README.md) · [`live_02/`](live_02/README.md) · [`phase1_spaceeco/`](phase1_spaceeco/README.md) | 이전 단계: 첫 실제 컨테이너 파일럿, 02 구조 실행(흐름 14/14), 합성 UDP 초안 |

## 시험

```bash
python3 -m pytest -q tests
```

구조 검사기, 생성기, 패킷 해석기(NOS3 프레임 포함), 방화벽, RSTP 링, 실시간 스케줄러, 우주 링크, Qtenv 차단 표시 필터, NOS3 시각·궤도 맞춤, 웹 콘솔 서버를 시험한다. OMNeT++·INET 빌드나 42 소스가 없으면 해당 시험은 건너뛴다.

## 문서

| 문서 | 내용 |
| --- | --- |
| [실험 안내서](docs/EXPERIMENTS.md) | 컨테이너 안에서 해 보는 실험 12가지, DB 사용법, NOS3 조작 |
| [OT/ICS 구조](docs/design/03_ot_ics_structure.md) | Purdue 수준·IEC 62443 구역·관로, DMZ 종단, 우주 구간, 검사 결과 |
| [Docker·네트워크·업무 통합 설계](docs/design/02_docker_network_workflow_design.md) | 실제 Docker·DB·네트워크, 흐름, Qtenv 인터페이스, 검수 기준 |
| [참조 설계](docs/design/01_reference_architecture.md) | 타당성, NDT 아키텍처 대응, 구성요소, 개발환경 |
| [설계 검토](docs/design/reviews/) | 네트워크·데이터 흐름·Qtenv 품질 검토 |
| [조사](docs/research/) | OMNeT++/INET 툴체인, NDT 표준·문헌, 위성 지상국·AIT의 OT 근거 |
| [구조도](docs/diagrams/README.md) | SoT에서 생성한 draw.io 구조도와 PNG |

## 라이선스 주의

OMNeT++는 Academic Public License다. 정부 재원 과제는 상업적 사용으로 분류되므로 [참조 설계](docs/design/01_reference_architecture.md) §5.0을 먼저 본다.
INET은 LGPL, NASA NOS3는 NASA Open Source Agreement다. `console/static/vendor/`의 xterm.js는 MIT 라이선스다(LICENSE-xterm).
