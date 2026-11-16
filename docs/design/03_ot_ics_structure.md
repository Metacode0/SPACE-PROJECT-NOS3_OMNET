# OT/ICS 구조 설계: 위성산업 트윈의 수준·구역·관로 (v0 제안)

- 작성일: 2026-11-10
- 상태: **제안**. 구조 검사기는 통과했지만, OMNeT++ 모델·Docker 배치·방화벽 모듈은 아직 구현하지 않았다.
- 원본(SoT): [sot/ot_target/](../../sot/ot_target/). 대조용 02 원본: [sot/current_02/](../../sot/current_02/). 규칙: [sot/rules/ot.yaml](../../sot/rules/ot.yaml)
- 검사기: [tools/check/check_topology.py](../../tools/check/check_topology.py). 시험: [tests/check/](../../tests/check/)
- 관련 문서: [01 참조 설계](01_reference_architecture.md) §3.2 불변식, [02 Docker·네트워크 통합 설계](02_docker_network_workflow_design.md), [조사 02](../research/02_concepts_standards_literature.md) §4.5, [조사 03](../research/03_ot_ics_satellite_industry.md)

## 0. 요약

대상 도메인으로 OT/ICS가 선택되었다. 이 문서는 별도 공장망을 새로 만들지 않는다. 02 설계의 세 사이트(대전 개발, 경남 제조·시험, 전남 운용)를 Purdue 수준과 IEC 62443-3-2 구역(zone)·관로(conduit)로 다시 나눈다. 경남의 조립·시험(AIT) 시설과 전남의 지상국은 물리 설비를 감시·제어하는 시스템이 있으므로 OT로 본다. 대전은 IT 업무망(L4)으로 둔다.

| 항목 | 02 설계(현행) | OT 목표 v0 |
| --- | --- | --- |
| 노드 / 링크 | 24 / 23 | 48 / 53 |
| 실제 Docker 단말 | 9 + driver | 11 + driver (DMZ 중계 `test-gw`, `rel-gw` 추가) + OT·우주 장비 8 |
| OT·우주 장비 | 0 | 8 (CCS, SCADA, EGSE, PLC, MCS, FDS, FEP, ACU). 처음엔 시뮬레이션 단말, 2026-11-10부터 실제 컨테이너 + 프로토콜 모의기(§7) |
| 방화벽(관로 장비) | 0 | 7 (사이트 경계 3, IDMZ 2, 제어 2) |
| 구역 / 관로 / 허용 규칙 | 구역 개념 없음 | 12 / 11 / 18 |
| 사이트 간 업무 흐름의 종점 | 상대 사이트의 L3 서비스 | 상대 사이트의 **L3.5 DMZ** |
| 이중화 | 없음(단일 WAN core) | WAN core 2대·사이트 이중 접속, L1 RSTP 링 |
| 구조 검사 | **G2·G8 실패**(02 스스로 밝힌 미충족과 같음) | 오류 0, 경고 0 |

이 구조는 02가 확장 과제로 미뤄 둔 "이중 회선, 동적 라우팅, VLAN·방화벽 정책 검증"을 구체화한 안이다. **적용 시점은 정해졌다(2026-11-10, 사용자 결정).** 02의 파일럿 A·B를 02 구조(current_02) 그대로 끝낸 뒤 이 구조로 옮긴다. 이행 조건과 순서는 §8.1에 있다.

## 1. 해석: 위성산업의 무엇이 OT인가

Purdue 수준의 정의는 ISA-95(IEC 62264)와 NIST SP 800-82r3를 따른다. **위성 지상국을 Purdue 수준이나 IEC 62443 구역에 대응시킨 공개 문헌은 찾지 못했다.** NIST IR 8401·8270, SP 800-82r3, CCSDS 35x 계열, ECSS-E-ST-70C·80C를 확인했다([조사 03 §1.5](../research/03_ot_ics_satellite_industry.md)). 그래서 아래 대응은 **이 프로젝트의 해석**이다. 각 기능을 수준 정의의 기능 설명(감시 제어, 기본 제어, 물리 공정)에 맞춰 놓았다.

다만 해석의 각 부분을 받치는 1차 근거는 있다.

- **AIT 시설을 보안 구역으로 다루는 근거**: ECSS-E-ST-80C(2024-07-01) §5.4.1 j는 보안 위험 평가 범위에 "Manufacturing, Assembly, Integration and Test facilities"와 지상국을 넣으라고 요구한다. §4.1.5는 영역 분리(Domain Separation)를 설계 원칙으로 둔다.
- **CCS(L2)와 EGSE/SCOE(L1)를 나누는 근거**: ESA SESP 2010 발표(Mazza)는 CCS/HLCS를 감독 계층으로 둔다. 그 계층이 끊겨도 SCOE가 시험 대상 위성을 안전하게 지킨다고 설명한다. 감독(L2)과 기본 제어(L1)를 나누는 Purdue 구분과 같은 구조다. "Central Checkout System"이라는 용어 자체는 확인한 ECSS 본문에 없었다.
- **EGSE 시험망이 따로 있는 근거**: ECSS-E-ST-70-32C Fig. 4-1은 EGSE가 "AIV Subnet"을 거쳐 위성에 닿는 구성을 보여 준다.
- **지상국 구성의 근거**: ECSS-E-ST-70C §4.3은 지상 세그먼트를 네 시스템으로 나눈다. 대응은 다음과 같다.
  - Mission operations system → jn-sup(MCS, FDS)과 jn-ops(형상관리)
  - Payload operations and data system → 이번 범위에서 제외
  - Ground station system → jn-ctl(FEP, ACU)
  - Ground communications system → wan
- **위성과 직접 통신하는 장비의 격리 근거**: NIST IR 8401은 이런 장비를 "securely isolated from external networks"로 요구한다(ID.AM-3/4, PR.AC-3). jn-ctl이 외부에서 어떤 경로로도 닿지 않아야 한다는 G11과 맞는다.

**사이트 역할도 가정이다.** 2022-12-21 우주산업 클러스터 지정의 공식 역할은 전남 발사체, 경남 위성(우주환경시험시설, 위성제조혁신센터), 대전 연구·인재개발이다. 경남=제조·시험은 공식 역할과 맞는다. 하지만 전남=운용(지상국)은 공식 역할(발사체)과 다르므로, 실험상의 가정으로 기록한다.

| 수준 | 의미 | 경남(제조·시험 AIT) | 전남(운용·지상국) | 대전(개발) |
| --- | --- | --- | --- | --- |
| 5 | 사이트 밖 WAN | 사업자 WAN(core 2대) | 〃 | 〃 |
| 4 | 기업 업무망 | 기업망 백본(이번 범위에서는 중계만) | 〃 | 개발 업무: driver, dev-api, dev-objects, dev-db |
| 3.5 | IDMZ | `test-gw`: 시험 요청 수신, 입력 중계, 결과 게시 | `rel-gw`: 릴리스 제안 수신, 패키지 중계, receipt 전달 | 없음 |
| 3 | 사이트 운영관리 | `test-api`(검증·worker), test-objects, test-db | `ops-api`(형상 등록), ops-objects, ops-db | 없음 |
| 2 | 감시·제어 | CCS(중앙 점검·시험 콘솔), 시설 SCADA HMI | MCS(임무 관제), FDS(비행역학) | 없음 |
| 1 | 기본 제어 | EGSE/SCOE 전단, 열진공 챔버 PLC | FEP/기저대역, ACU(안테나 제어) | 없음 |
| 0 | 물리 공정 | 위성 본체(시험 대상), 챔버 센서·구동기 | 안테나·RF 장비, 궤도상 위성 | 없음 |

- **L0는 그래프에 넣지 않는다.** 위성 본체와 EGSE 사이, 센서와 PLC 사이는 이더넷이 아닌 구간이 많다. INET 이더넷 모델로 그리면 실제보다 그럴듯하게 보일 뿐이다. 이 구간을 모델링하려면 별도 결정이 필요하다.
- **L3의 test-api, ops-api는 02의 업무 서비스를 그대로 옮겼다.** 시험 업무 원장(test-db)과 운용 형상 원장(ops-db)은 사이트 운영관리 기능이므로 L3에 둔다.
- **SL-T는 임시값이다.** 업무 구역은 2, L1·L2는 3으로 적었다. IEC 62443-3-2 절차에서 SL-T는 ZCR 5(상세 위험 평가)의 5.6에서 정한다. ZCR 1(SUC 식별)부터 ZCR 7(자산 소유자 승인)까지를 거치지 않은 값이므로, 위험 평가를 하면 바뀔 수 있다.
- **수준 값 3.5는 순서를 나타내는 표기다.** SP 800-82r3 본문은 "Level 3.5"라는 용어를 쓰지 않는다. 대신 Fig. 16(§5.2.3.1)에서 DMZ를 L4와 L3 사이의 별도 세그먼트로 그린다. 이 설계는 DMZ의 그 위치를 수준 순서에 넣으려고 3.5라는 값을 쓴다.

## 2. 구조

```mermaid
flowchart TB
  subgraph WAN["L5 WAN (transit)"]
    C1[wan-core1] === C2[wan-core2]
  end
  subgraph DJ["대전 · 개발"]
    DJFW{{dj-fw}}
    DJENT["L4 dj-ent<br/>driver · dev-api · dev-objects · dev-db"]
    DJFW --- DJENT
  end
  subgraph GN["경남 · 제조·시험(AIT)"]
    GNE{{gn-fw-edge}} --- GENT["L4 gn-ent (transit)"]
    GENT --- GNI{{gn-fw-idmz}}
    GNI --- GDMZ["L3.5 gn-dmz<br/>test-gw"]
    GNI --- GOPS["L3 gn-ops<br/>test-api · test-objects · test-db"]
    GOPS --- GNC{{gn-fw-ctl}}
    GNC --- GSUP["L2 gn-sup<br/>CCS · SCADA"]
    GNC --- GCTL["L1 gn-ctl (RSTP 링)<br/>EGSE · 챔버 PLC"]
  end
  subgraph JN["전남 · 운용(지상국)"]
    JNE{{jn-fw-edge}} --- JENT["L4 jn-ent (transit)"]
    JENT --- JNI{{jn-fw-idmz}}
    JNI --- JDMZ["L3.5 jn-dmz<br/>rel-gw"]
    JNI --- JOPS["L3 jn-ops<br/>ops-api · ops-objects · ops-db"]
    JOPS --- JNC{{jn-fw-ctl}}
    JNC --- JSUP["L2 jn-sup<br/>MCS · FDS"]
    JNC --- JCTL["L1 jn-ctl (RSTP 링)<br/>FEP · ACU"]
  end
  C1 --- DJFW
  C2 --- DJFW
  C1 --- GNE
  C2 --- GNE
  C1 --- JNE
  C2 --- JNE
```

육각형은 방화벽(관로 장비)이다. 각 상자는 구역 하나를 묶어 그린 것이고, 실제 스위치·단말·링크는 원본에 있다. 모든 링크는 양방향 이더넷이다.

**설계 규칙 다섯 가지**

1. **구역은 방화벽에서만 만난다(G8).** 방화벽은 어느 구역에도 속하지 않는다. 방화벽이 아닌 장비가 두 구역을 이으면 오류다.
2. **관로는 인접 수준끼리만 잇는다(G11).** 수준 순서 [0, 1, 2, 3, 3.5, 4, 5]에서 거리 1 이하만 허용한다. 3다리 방화벽(예: gn-fw-idmz)은 장비 하나에 관로 두 개(ent↔dmz, dmz↔ops)를 두며, ent↔ops 관로는 만들 수 없다.
3. **흐름은 DMZ에서 끝난다.** DMZ, L3, L2, L1 구역은 `transit: false`라서 흐름의 출발이나 도착 구역일 때만 지날 수 있다. WAN과 사이트 기업망 백본만 `transit: true`다. 근거는 SP 800-82r3 §5.4.1과 §5.4.3이다. "Any communications between the enterprise network and the control centers must go through services within the DMZ." 즉 DMZ는 단순히 지나가는 경로가 아니라 업무 서비스가 끝나는 곳이어야 하고, 그 역할을 test-gw와 rel-gw가 맡는다.
4. **OT 쪽이 바깥으로 연결을 연다.** L3는 DMZ로, L2는 L3로 나가는 연결만 허용한다. DMZ에서 L3로, L3에서 L2로 들어오는 규칙은 하나도 없다. 근거는 NCSC 등 8개 기관의 "Secure connectivity principles for OT"(2026)다. "All connections with the OT environment should be initiated as outbound connections from within the OT environment." 외부 접근은 DMZ의 중개 게이트웨이를 거치게 하라고도 권한다. SP 800-82r3 §6.2.10도 원격 접속을 "Initiating the connection from the OT environment"로 다룬다. 예외는 OT 내부의 L2→L1 제어 명령이다. 이것이 감시·제어의 본래 방향이기 때문이다.
5. **L4 이상에서 L2 이하로는 어떤 허용 규칙 조합으로도 닿지 않는다.** 검사기가 상위 단말 4대 × 하위 단말 8대를 양방향으로, 규칙에 나오는 서비스 7종에 대해 모두 탐색해 확인한다.

## 3. 구역과 관로

### 3.1 구역

| 구역 | 수준 | transit | SL-T(임시) | 구성 |
| --- | --- | --- | --- | --- |
| wan | 5 | 예 | – | wan-core1, wan-core2 (core 사이 링크 2개) |
| dj-ent | 4 | 아니오 | 2 | user/app/data 세그먼트 3개 |
| gn-ent, jn-ent | 4 | 예 | 2 | 기업망 백본 스위치 |
| gn-dmz, jn-dmz | 3.5 | 아니오 | 2 | test-gw, rel-gw |
| gn-ops, jn-ops | 3 | 아니오 | 2 | app/data 세그먼트 2개(02의 App/Data 분리 유지) |
| gn-sup, jn-sup | 2 | 아니오 | 3 | CCS·SCADA, MCS·FDS |
| gn-ctl, jn-ctl | 1 | 아니오 | 3 | 스위치 3대 RSTP 링, EGSE·PLC, FEP·ACU |

### 3.2 관로와 허용 규칙

기본은 전부 차단이다. 규칙은 연결을 시작하는 방향 기준이며, 응답은 상태 기반으로 허용된다고 본다. src와 dst는 단말 단위로 적었다. 즉 호스트 단위 ACL이다.

| 관로 | 장비 | 허용 규칙(시작 방향) |
| --- | --- | --- |
| dj-c-ent-wan | dj-fw | dev-api → test-gw·rel-gw 443 / test-gw·rel-gw → dev-api·dev-objects 443 |
| gn-c-wan-ent, gn-c-ent-dmz | gn-fw-edge, gn-fw-idmz | dev-api → test-gw 443 / test-gw → dev-api·dev-objects 443 |
| gn-c-dmz-ops | gn-fw-idmz | test-api → test-gw 443 (L3가 가져오고 게시함) |
| gn-c-ops-sup | gn-fw-ctl | CCS → test-api 443 |
| gn-c-sup-ctl | gn-fw-ctl | CCS → EGSE 5001(가정) / SCADA → 챔버 PLC 502(Modbus/TCP) |
| jn-c-wan-ent, jn-c-ent-dmz | jn-fw-edge, jn-fw-idmz | dev-api → rel-gw 443 / rel-gw → dev-api·dev-objects 443 |
| jn-c-dmz-ops | jn-fw-idmz | ops-api → rel-gw 443 |
| jn-c-ops-sup | jn-fw-ctl | MCS → ops-api 443 (확장 범위) |
| jn-c-sup-ctl | jn-fw-ctl | MCS → FEP 5100(가정) / FDS → ACU 5200(가정) |

포트 5001, 5100, 5200은 장비 프로토콜이 정해지지 않아 넣은 자리표시 값이다. 실제 EGSE·FEP·ACU 프로토콜이 정해지면 바꾼다.

### 3.3 주소 규칙

주소는 `10.<사이트>.<수준 코드>.0/24`로 정했다. 사이트 번호는 대전 10, 경남 20, 전남 30이다. 수준 코드는 L4가 40–42, L3.5가 35, L3가 30–31, L2가 20, L1이 10이다. WAN은 10.0.x.0/30을 쓴다. 이렇게 하면 주소만 보고 수준을 알 수 있어 방화벽 규칙과 검토가 단순해진다.

02의 제안 주소(10.10.10.0/24 등)는 아직 할당되지 않았으므로 이 규칙으로 바꾼다. `--check-host`로 이 WSL 호스트의 IPv4 대역 23개와 충돌하지 않는 것을 확인했다(2026-11-10).

Docker 컨테이너의 라우팅 표는 INET 구성기가 설정하지 않는다. 그래서 단말마다 게이트웨이와 추가 경로를 원본(`ipam.yaml` endpoints)에 적고, 검사기가 다음 홉이 같은 세그먼트의 라우터 주소인지 확인한다. L3 앱 세그먼트 단말은 L2로 가는 경로만 제어 방화벽(.2)으로 보낸다. L1로 가는 경로는 일부러 두지 않았다.

## 4. 규칙 세트와 검사 방법

규칙 값은 [sot/rules/ot.yaml](../../sot/rules/ot.yaml)에 있고, 값마다 근거나 "설계 선택" 표시를 달았다. 01 문서 §3.2의 G1–G12를 OT용으로 구체화한 것이다.

| ID | OT 프로파일에서 검사하는 것 | 근거 |
| --- | --- | --- |
| G1 | 허용 흐름은 정책을 지키는 경로가 있고, 차단 흐름은 어떤 경로도 없다. INET 구성기 가중치(링크 비트율 역수) 기준의 최단 경로가 모두 정책을 지키지 않으면 경고 | 02 업무 흐름 F0–F7, 구성기 동작(`Ipv4NetworkConfigurator.ned` 60–100행) |
| G2 | L1·WAN 구역 내부에 단절점·단절 링크가 없음. WAN에 붙는 장비는 이중 접속. 그 밖의 단일 장애점은 수용 사유를 적어야 함 | SP 800-82r3 §5.3.2.1(통신·시스템·구성요소 수준 중복, 중복 경로도 같은 보안 수준), 적용 범위는 설계 선택(§6.2) |
| G3 | 단말은 스위치에만 연결 | 01 §3.2 |
| G4 | 스위치 루프에는 STP/RSTP | IEEE 802.1D/Q, INET `EthernetSwitch.hasStp` |
| G5 | 세그먼트당 서브넷 하나, 주소 중복 없음, 장비당 세그먼트 인터페이스 하나, 게이트웨이·경로 다음 홉 유효 | RFC 1918, INET 구성기 전제 |
| G6 | **평가하지 않음**. 트래픽 행렬이 없다 | – |
| G7 | INET 채널 이름, 물리 길이, 길이 출처 | INET `EthernetLink`(delay = length / 2e8) |
| G8 | 구역 경계는 방화벽만, 방화벽의 물리 연결과 관로 정의가 일치 | IEC 62443-3-2 ZCR 3(구역·관로 분할), SP 800-82r3 §6.2.1.3 "deny-all, permit-by-exception" |
| G9 | ID 유일, 참조 유효, 방화벽은 구역 밖 | 생성기 결정성 |
| G10 | 역할과 NED 타입 대응 | 01 §3.4 |
| G11 | 관로는 인접 수준만. DMZ 종단(transit=false). L4 이상과 L2 이하 사이에 어떤 규칙 조합으로도 도달 불가 | NIST SP 800-82r3 "only permit connections between adjacent levels, tiers, or zones", Level 4→0–2 직접 통신 금지 예시, §5.4.1·§5.4.3 DMZ 서비스 종단, NIST IR 8401 위성 통신 장비 격리 |
| G12 | 10.0.0.0/8 안, Docker 기본 bridge(172.17.0.0/16)와 호스트 대역 회피 | RFC 1918, 02 §3 |

**검사기를 믿을 수 있는 근거**

- **02 수치를 독립적으로 재현했다.** current_02의 노드 24, 링크 23, 포트 46, L3 인터페이스 29, 서브넷 13은 02 문서 §3이 손으로 검산한 값과 같다.
- **02가 밝힌 미충족만 걸렸다.** current_02는 02 스스로 미충족이라고 적은 G2(단일 core 트리)와 G8(조직 경계에 방화벽 없음)만 실패하고, 나머지는 통과한다.
- **위반 시험 35개가 통과한다.** 시험마다 규칙 하나를 일부러 어긴 작은 원본을 만들어, 해당 규칙이 걸리는지 확인한다.
- **결함 주입으로 시험의 실효성을 확인했다.** 검사기 사본에 결함 5가지를 하나씩 넣었다.
  - transit 무시
  - 규칙의 src/dst 무시
  - G8 경계 검사 제거
  - 인접 수준 허용폭 확대
  - 단절 링크 검사 제거

  다섯 경우 모두 시험이 1–3개씩 실패했다. 즉 시험은 이 결함들을 잡아낸다.

## 5. 02 설계에 미치는 변경

OT 목표를 적용하면 02의 업무 흐름 중 사이트를 넘는 다섯 개가 바뀐다. 원래 호출 방향은 원본에 차단 흐름(N1–N4)으로 남겨, 막히는지를 계속 검사한다.

| 02 흐름 | 02 호출 방향 | OT 목표 | 바뀌는 이유 |
| --- | --- | --- | --- |
| F1 시험 요청 | dev-api → test-api | dev-api → **test-gw** | 외부 L4 → L3 직접 금지(N1) |
| F2 입력 GET | test-api → dev-objects | test-gw → dev-objects, 그다음 test-api → test-gw | L3 → 외부 직접 금지(N2) |
| F4 결과 통지 | test-api → dev-api | test-api → test-gw로 게시, 그다음 test-gw → dev-api | 〃 |
| F4 보고서 GET | dev-api → test-objects | dev-api → test-gw | 외부 → L3 직접 금지(N3) |
| F6 인계 | dev-api → ops-api, ops-api → dev-objects | dev-api → **rel-gw**, rel-gw → dev-objects, ops-api → rel-gw | 〃 |
| F7 receipt | ops-api → dev-api | ops-api → rel-gw, rel-gw → dev-api | L3 → 외부 직접 금지(N4) |

**데이터·업무 계약에 생기는 변화**

02 문서와 [데이터·업무 검토](reviews/data-workflow-review.md)를 고쳐야 하는 부분이다.

1. **수락 응답의 의미가 두 단계로 나뉜다.** 02의 F1은 "test-db에 시험 요청 행이 커밋된 뒤 202"였다. 이제 dev-api가 받는 202는 "DMZ가 중계를 위해 받아 둠"을 뜻한다. L3의 수락(INPUT_ACCEPTED)은 test-api가 DMZ에서 가져가 커밋한 뒤에야 생긴다. 상태 이름과 완료 근거를 이 두 단계에 맞춰 다시 정해야 한다.
2. **DMZ 중계 서비스에도 저장소와 멱등성이 필요하다.** test-gw와 rel-gw는 객체를 잠시 보관하는 staging 볼륨과 중계 상태(멱등 키, 전달 여부)를 가져야 한다. 업무 원장은 계속 L3 DB에 둔다. 중계 상태를 어떤 저장소에 둘지는 정해지지 않았다(§9).
3. **재시도 경계가 하나 늘어난다.** 외부↔DMZ와 DMZ↔L3가 각각 재시도·멱등 계약을 가진다. 02 §6의 공통 요청 필드(`requestId`, `attemptId`, `idempotencyKey`)를 두 구간 모두에 쓴다.
4. **차단 흐름도 실제 실패 시험이 된다.** INET 방화벽이 실제 Docker TCP를 거르게 되므로, N1–N4를 02 §11의 실패 주입처럼 실제 연결 시도로 확인할 수 있다. 예를 들어 dev-api가 test-api에 직접 연결하면 실패해야 한다.

**화면 영향**: 노드가 24개에서 48개로 늘어난다. 02 §8의 Qtenv 수용 기준(전체 파악 시 더블클릭 0회, 1920×1080에서 전체와 흐름을 함께 표시)을 이 규모에서 다시 검토해야 한다.

## 6. 검사 결과 (2026-11-10)

```bash
python3 tools/check/check_topology.py sot/ot_target --check-host
python3 tools/check/check_topology.py sot/current_02
python3 -m pytest -q tests/check
```

### 6.1 수치

| | current_02 | ot_target |
| --- | --- | --- |
| 노드(역할별) | 24 (router 7, switch 7, server 9, host 1) | 48 (router 2, firewall 7, switch 19, server 11, host 9) |
| 링크 / 포트 | 23 / 46 | 53 / 106 |
| L3 인터페이스 / 세그먼트 / 서브넷 | 29 / 13 / 13 | 55 / 23 / 23 |
| 흐름 | 허용 14 | 허용 21, 차단 10 |
| 결과 | 오류 17(G2 14, G8 3), 경고 14(통제되지 않은 경계 통과) | 오류 0, 경고 0 |

### 6.2 수용한 단일 장애점

v0에서 중복을 요구하는 곳은 WAN과 L1 구역 내부뿐이다. 나머지 단일 장애점 13개는 사유를 적고 수용했다. 검사기가 수용 목록과 실제 단절점이 일치하는지 확인한다.

| 장비 | 개수 | 사유 |
| --- | --- | --- |
| 사이트 경계·IDMZ·제어 방화벽 | 7 | v0는 방화벽 HA 쌍을 생략한다 |
| gn-ent-sw, jn-ent-sw | 2 | 기업망 백본 이중화는 범위 밖 |
| gn-ops-app-sw, jn-ops-app-sw | 2 | 제어 방화벽이 L3 앱 세그먼트에 단일 접속한다 |
| gn-ctl-sw1, jn-ctl-sw1 | 2 | L1 링의 북향 접속점이다. 방화벽은 한 세그먼트에 인터페이스 하나만 둘 수 있다(G5) |

검사기가 첫 실행에서 실제 결함 하나를 잡았다. WAN core 두 대 사이 링크가 하나뿐이어서 단절 링크(G2)였다. 그래서 core 사이 두 번째 링크(W0b)를 추가했다.

## 7. INET 구현 시 확인할 것

- **DtFirewall은 새로 만든다.** INET 4.5.4에는 방화벽 모듈이 없다. INET `Router`에 `INetfilter` 훅(`datagramForwardHook`)으로 ACL을 걸고, 규칙은 `policy.yaml`에서 생성한다.
  - INET에는 연결 추적(conntrack)도 없다. "응답은 상태 기반 허용"을 구현하려면, 허용된 연결의 5-tuple을 기억했다가 역방향 패킷을 통과시키는 표가 필요하다.
  - 이 모듈은 실제 Docker TCP가 지나는 경로에 있으므로, 버그가 나면 업무 시험 전체가 무효가 된다. 단독 단위 시험을 먼저 만든다.
  - **구현됨(2026-11-10)**: [model/src/DtFirewallAcl.cc](../../model/src/DtFirewallAcl.cc), `DtFirewall = DtRouter + acl`. 인터페이스→구역 표, 규칙(들어온 구역, 나갈 구역, 출발, 도착, 프로토콜, 포트), 연결 추적(TCP는 SYN만 새 연결, UDP, ICMP echo), 차단 CSV 로그와 `packetDropped` 신호, 같은 구역 안 통과. 단독 시험 [tests/firewall](../../tests/firewall/test_dtfirewall.py): 허용 포트 통과, 규칙 없는 포트 차단·기록, 응답 쪽에서 여는 새 연결 차단, ping, 같은 구역 통과.
  - **IP 조각(2026-11-11 추가)**: 둘째 조각부터는 전송 계층 헤더가 없다. 첫 조각으로 판정하고, 같은 데이터그램(출발·도착·프로토콜·식별 번호)의 나머지 조각은 그 판정을 따른다. 첫 조각을 허용한 기록이 없는 조각은 기록 없이 버리고 수만 센다. NOS3 텔레메트리(약 1,790 B)가 MTU 1,500에서 나뉘면서 드러났다. 허용된 UDP에 딸린 ICMP 오류(netfilter의 RELATED)는 아직 처리하지 않는다.
- **L1 링은 RSTP로 만든다.** INET `EthernetSwitch`의 `hasStp=true`, `spanningTreeProtocol="Rstp"`를 쓴다(`EthernetSwitch.ned` 47–51행). INET 4.5.4에는 산업용 링 프로토콜(MRP)과 무중단 이중화(PRP/HSR)가 없다. 그래서 장애 복구 시간이 실제 산업망과 다를 수 있고, 그 차이를 결과 해석에 적어야 한다. 비교 기준은 다음과 같다([조사 03 §5](../research/03_ot_ics_satellite_industry.md)).
  - MRP: PI 지침 8.132에 따르면 재구성은 200 ms를 넘지 않아야 하고, 이를 위해 링당 장치를 50개 이하로 둔다.
  - PRP/HSR: IEC 62439-3에 따르면 복구 시간이 0이다. NIST IR 8401 PR.DS-4가 이 표준을 인용한다.
  - IEEE 802.1CB FRER: "fault tolerance without failover"다. 부품은 INET에 있다(`protocolelement/redundancy`).
  - RSTP: "a few hundred milliseconds"라는 수치는 Cisco 문서에서만 확인했다[2차 확인].

  장애 시험의 수치는 INET RSTP로 직접 측정해야 하며, 위 값을 시뮬레이션 결과처럼 쓰면 안 된다.

  **INET 4.5.4 RSTP 결함(2026-11-10 발견, 수정)**: `Ieee8021dBpduSerializer.cc`가 설정 BPDU 본문을 직렬화하지 않는다(`case BPDU_CFG:` 바로 뒤 `break;`). live 실행처럼 `fcsMode = "computed"`이면 받는 스위치가 FCS 오류로 BPDU를 버리고, 링이 루프가 된다. INET 기본값(`declared`)에서는 드러나지 않는다. 격리 INET 빌드에 [패치](../../tools/inet-patches/0001-bpdu-cfg-serializer.patch)를 적용하고 회귀 시험 [tests/ring](../../tests/ring/test_rstp_ring.py)을 두었다. 또 INET RSTP는 제안·합의 절차가 없어 처음 수렴에 약 15 s(migrateTime 3 s + forwardDelay 6 s × 2)가 걸린다. 이 값도 실제 장비의 RSTP와 다르다.
- **실시간 스케줄러를 보강했다(2026-11-10).** INET `RealTimeScheduler`는 시뮬레이션이 벽시계보다 뒤처진 동안 외부 장치(TAP)를 읽지 않는다. 48노드 구조를 Qtenv 일반 Run 모드로 돌렸을 때 컨테이너 프레임이 거의 읽히지 않았다. 프로젝트 스케줄러 `dtwin::DtRealTimeScheduler`는 뒤처진 동안 1 ms마다 읽는다. 폭주 시험망에서 원본은 200개 중 0개, 보강본은 200개를 읽었다([tests/realtime](../../tests/realtime/test_realtime_scheduler.py)). 뒤처짐 자체를 없애지는 않으므로, 실시간성 결과를 해석할 때는 `sim.log`의 뒤처짐 기록을 함께 본다.
- **우주 구간(L0)을 넣었다(2026-11-10, NOS3 연계 1단계).** 전남 지상국 링에 지상국 안테나·RF(`DtGroundStation`: 방화벽 + S밴드 무선 + 조향 안테나)를 붙이고, 무선 맞은편에 위성 통신 탑재체(`DtSatelliteRf`, 궤도 이동)와 위성 본체(실제 컨테이너)를 두었다. 관로 규칙은 FEP→위성 UDP 8010(TC), 위성→FEP UDP 8011(TM·비컨)뿐이다. 관제(L2)는 위성에 직접 닿지 않는다(N11). 안테나 방향은 안테나 제어기(ACU) 컨테이너가 정하므로, 비행역학의 지향 오차가 링크 단절로 나타난다. 궤도·링크 예산·한계는 [live_ot/README.md](../../live_ot/README.md) "우주 구간"에 있다.
- **NOS3를 연계했다(2026-11-11, 2단계).** NOS3 1.7.4의 COSMOS(L2), CryptoLib(L1, CCSDS TC 프레임·SDLS), radio 모의기(L0)를 실제 컨테이너로 붙였다. 관로는 COSMOS↔CryptoLib UDP 6010/6011(제어 방화벽), CryptoLib↔radio-sim UDP 8010/8011(지상국 방화벽, S밴드 무선)이다. COSMOS 명령이 방화벽과 무선을 지나 cFS에 닿고, cFS 텔레메트리가 COSMOS로 돌아온다. 흐름 39/39, 차단 12/12를 화면 없이(Cmdenv)와 Qtenv 양쪽에서 확인했다. 연계하며 고친 INET 쪽 문제는 다음과 같다. 하향 텔레메트리(초당 약 100프레임, 1.4 Mbps)에 맞춘 하향 4 Mbps. 수신 대역폭마다 다른 열잡음(`DtThermalNoise`). 프레임 최대 전송 시간 100 ms. 도플러 시간 압축이 없어 다가오는 위성의 연속 프레임이 겹치는 문제를 막는 프레임 간격(`DtSpaceLinkMac`, 10 µs). 궤도 시계를 실행 시작(▶▶)에 맞춘 것. 또 Qtenv가 큐 넘침까지 차단 표시로 그리다 실시간을 놓쳐서(스택 표본 72%가 캔버스 그리기), 정책 차단만 그리게 했다. 자세한 내용은 [live_ot/README.md](../../live_ot/README.md) "NOS3 연계"에 있다.
- **NOS3 42 궤도·시각을 우주 구간에 맞췄다(2026-11-11, 3단계).** NOS3 시각(NOS Engine 틱)을 벽시계에 맞추고(차이 약 0.01 s), 우주 구간 궤도를 42와 같은 지구 회전식(GMST + 세차·장동)으로 관성 상태로 바꿔 42에 넣는다. 그래서 cFS GPS 텔레메트리, INET 위성 위치, FDS 지향이 같은 위성을 가리킨다(COSMOS가 받은 GPS와 INET 위성의 차 1.06 km, COSMOS 값이 1 km 단위). Qtenv ▶▶로 궤도 시각이 바뀌면 `nos3.sh follow`가 NOS3를 다시 맞춘다. 맞추며 NOS3 쪽 결함 두 가지를 찾아 원본을 고치지 않고 설정 사본에서 피했다: 42가 늦게 뜨면 장비 모의기가 접속을 포기해 42가 시작 단계에서 멈추던 것, 그리고 반작용 휠 명령에 끝 표시가 없어 42가 자기 송신 메시지를 다시 읽고 기준 궤도를 한 걸음 전으로 되돌리던 것(5분에 7 km). 자세는 맞추지 않았다(42 자세는 cFS ADCS가 정하고, 지상국 안테나 지향은 위치만 쓴다).
- **사이트 간 구간은 암호화를 유지한다.** SP 800-82r3 §5.3.3은 사이트 간 통신을 "encrypted and authenticated end to end"로 하라고 요구한다. CCSDS 351.0-M-1 §4.3.2는 지상 시설 사이에 전용 회선이나 VPN을 요구한다. 02 설계가 이미 HTTPS와 PostgreSQL/TLS를 쓰므로 이 구조에서도 그대로 유지한다. WAN 구역은 사업자 전용 회선이라는 가정으로 둔다.
- **WAN 이중화는 정적 경로만으로는 장애 시 쓰이지 않는다.** INET 구성기는 정적 경로를 한 번 계산할 뿐이다. WAN 장애를 시험하려면 OSPF(`Router.hasOspf`, Ospfv2)가 필요하다. 02는 동적 라우팅을 확장 과제로 두었다.
- **구성기 경로와 방화벽 정책을 맞춘다.** 검사기 G1이 구성기 방식의 최단 경로를 따라가며 정책 위반 여부를 경고한다. 생성기를 만들면 `Ipv4NetworkConfigurator`에 넘길 XML도 같은 원본에서 만든다.
- **L1·L2 단말 8대는 실제 컨테이너다(2026-11-10 변경).** 처음에는 INET 시뮬레이션 호스트로 두었으나, OT 흐름(O2–O6)을 실제 바이트로 확인하려고 컨테이너로 바꾸었다. 각 컨테이너는 [ot_sim.py](../../live_ot/services/ot_sim.py) 모의기를 돌린다. CCS↔EGSE와 MCS↔FEP는 CCSDS 우주 패킷(1차 헤더 + JSON 데이터), SCADA↔챔버 PLC는 Modbus/TCP 기능 3, FDS↔ACU는 줄 단위 지향 명령이다. 주기는 2–4 s다. 장비 값(전압, 궤도, 압력)은 모의값이고, 실제 지상 시스템의 PUS 서비스와 2차 헤더는 넣지 않았다.

## 8. 한계와 미확인

- 위성 지상국·AIT 기능을 Purdue 수준에 대응시킨 것은 이 프로젝트의 해석이다(§1).
- SL-T, 포트 5001/5100/5200, 모든 링크 길이는 가정값이다.
- G6(과가입)은 평가하지 않았다. 트래픽 행렬이 없기 때문이다.
- 단방향 게이트웨이(data diode), 원격 접속용 bastion/jump host는 모델에 없다. L0는 전남 우주 구간(지상국 RF ↔ 위성)만 있고, 경남 시험장(AIT)의 L0는 없다.
  - 국내 규정 중에는 산업통상부 사이버보안 세부지침(훈령 제41호, 2026-09-14 개정)이 확인된다. 제53조의2는 국가보안 관련 제어시스템을 다른 시스템과 분리하고, 공개등급 시스템과 연결해야 하면 CDS 기반 일방향 통신 통제를 쓰라고 요구한다. 대상 망을 이 등급으로 가정한다면 일방향 구간을 모델에 넣어야 한다.
  - 넣는다면 NCSC 등(2026)이 제시한 방식이 후보다. OT historian을 DMZ historian으로 일방향 복제하고, IT는 DMZ historian을 HTTPS API로 조회한다. 같은 문서는 양방향을 위해 다이오드를 두 개 두는 구성을 anti-pattern으로 본다.
  - 원격 접속에는 CISA AA25-212A(2025)가 IT와 격리된 전용 bastion host를 권고한다.
- 제92조의2는 지상국–위성망–위성체 연동 구간의 보안을 요구한다. 우주 구간은 2026-11-10부터 모델에 있지만, RF는 신호 세기·SNIR 수준이고(CCSDS 물리 계층·도플러·대기 감쇠 없음) 전송 프레임을 UDP에 싣는다. 우주 링크 보안은 NOS3 CryptoLib의 SDLS까지만 다룬다.
- 기업망 L4(gn-ent, jn-ent)에는 기업 사용자 단말을 넣지 않았다. 중계만 하는 백본이다.
- 방화벽 HA, L3 이중화, OSPF 장애 복구는 v1 과제다.

### 8.1 이행 계획: 파일럿 A·B 다음에 OT 구조로 옮긴다

**순서는 A → B → OT 이행 → C → D다.** OT 이행을 C 앞에 두는 이유는 두 가지다.

- C(Qtenv 개요)의 수용 기준은 24노드·23링크로 적혀 있다. 이행 전에 C를 만들면 48노드 구조에서 다시 만들어야 한다.
- D(장애·성능)의 실패 주입에는 방화벽 차단 시험(N1–N4)이 들어가야 한다.

이 배치는 사용자 결정("A·B 다음")에서 이 문서가 정한 세부다. C나 D를 먼저 하려면 이 절을 고친다.

**A·B를 하는 동안 지킬 것**: 나중에 이행 비용을 줄이기 위한 것이다. 02 계약을 바꾸는 것이 아니라 구현 방식만 제한한다.

1. 컨테이너의 IP, 게이트웨이, 경로, hosts/SAN 목록은 손으로 쓰지 않는다. `sot/current_02`에서 생성한다. 이행할 때 원본을 `sot/ot_target`으로 바꾸고 다시 생성하면 끝나게 하기 위해서다.
2. 사이트를 넘는 호출 대상(예: dev-api가 부르는 test-api 주소)은 설정값으로 둔다. 이행할 때 test-gw, rel-gw를 그 자리에 넣을 수 있게 하기 위해서다.
3. `requestId`, `idempotencyKey`는 호출 한 구간이 아니라 업무 단위로 이어지게 둔다. 이행 후 외부↔DMZ와 DMZ↔L3 두 구간이 같은 키를 쓴다(§5 데이터·업무 계약 3번).
4. 파일럿 기간에도 `python3 tools/check/check_topology.py sot/current_02`를 돌린다. 결과는 오류 17(G2 14, G8 3)이어야 한다. 이 수가 바뀌면 02 구조가 문서와 달라졌다는 뜻이다.

**이행 시작 조건**: 02 §11의 A·B 통과 증거가 남아 있어야 한다.

**이행 작업**

| 순서 | 작업 | 끝났다는 증거 |
| --- | --- | --- |
| 1 | `DtFirewall` 구현: INET Router와 `INetfilter` ACL, 연결 추적 표 | 단독 시험: 허용 규칙 통과, 그 외 차단, 응답 패킷 통과, 규칙 없는 역방향 연결 차단 |
| 2 | 02 계약 개정: F1/F2/F4/F6/F7, 2단계 수락 상태, DMZ 중계 저장소 | 02 문서와 데이터·업무 검토 갱신, §9의 2번 결정 |
| 3 | test-gw, rel-gw 구현과 원본 전환(`ot_target`) | 검사기 오류 0, 생성물이 원본 해시와 일치 |
| 4 | 업무 재실행 | B의 업무 한 건이 OT 구조에서 끝까지 수행됨 |
| 5 | 차단 흐름 실측 | N1–N4 직접 연결 시도가 실제로 실패하고, 방화벽 로그에 차단이 남음 |

**이행 완료 조건**: 위 5단계의 증거가 남고, C의 수용 기준을 48노드 기준으로 고친 상태여야 한다.

**진행 상황(2026-11-10)**: 사용자 요청으로 B보다 먼저 OT 구조를 실트래픽으로 올렸다([live_ot](../../live_ot/README.md)).

| 순서 | 상태 | 증거·남은 것 |
| --- | --- | --- |
| 1 DtFirewall | 끝 | 단독 시험 통과(§7) |
| 2 02 계약 개정 | 안 함 | F1/F2/F4/F6/F7의 2단계 수락과 DMZ 중계 저장소는 문서·구현 모두 남았다(§9의 2번) |
| 3 원본 전환 | 부분 | 원본 `ot_target`으로 생성, 검사기 오류 0. test-gw·rel-gw는 HTTP 자리표시 서버다 |
| 4 업무 재실행 | 안 함 | 실제 업무 서비스(B)가 아직 없다. 지금 F 흐름은 자리표시 서버로 경로·정책만 확인한다 |
| 5 차단 흐름 실측 | 끝 | N1–N10 모두 실패하고 방화벽 차단 로그와 일치. sudo 없는 리허설 31/31, 실제 컨테이너 31/31(`live_ot/results/20261110-183200-Run`) |

## 9. 결정이 필요한 것

1. ~~**적용 시점**~~ **결정됨(2026-11-10)**: 파일럿 A·B를 02 구조로 끝낸 뒤 옮긴다. 순서는 §8.1에 있다.
2. **DMZ 중계 서비스의 상태 저장소**: test-gw와 rel-gw의 중계 상태를 어디에 둘지 정해야 한다. 후보는 별도 PostgreSQL, 파일 기반 저장소, 로컬 SQLite다.
3. ~~**L1·L2 시뮬레이션 단말의 범위**~~ **결정됨(2026-11-10)**: 8대 모두 실제 컨테이너 + 프로토콜 모의기로 OT 흐름(O1–O6)까지 실제 바이트로 보낸다(§7).
4. **SL-T 결정 방식**: IEC 62443-3-2 위험 평가(ZCR 1–7)를 수행할지, 임시값으로 둘지 정해야 한다.
5. **보안 등급 가정**: 대상 제어시스템을 국가보안 등급으로 가정할지 정해야 한다. 그렇게 가정하면 산업통상부 세부지침 제53조의2에 따라 일방향 통제 구간이 필요하고, 모델과 DMZ 흐름이 바뀐다.
