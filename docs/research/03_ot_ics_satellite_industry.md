# 03. 위성산업 디지털 트윈의 OT/ICS 망 구조: 지상국·AIT·IEC 62443·이중화·국내 근거 조사

- 작성일: 2026-11-10
- 범위: 대전(개발)·경남(제조/AIT 시험)·전남(운영) 세 실험 사이트를 모사하는 OMNeT++/INET 트윈을 Purdue 레벨과 IEC 62443 zone/conduit 구조로 재편하기 위한 근거를 모은다. 02 문서(§4.5)에서 이미 다룬 내용은 반복하지 않는다. 반복하지 않는 항목은 IEC 62443-3-2 범위 기술, SP 800-82r3의 "인접 레벨 간 연결만 허용" 규칙, Purdue/ISA-95 원전, RFC 주소 체계, Y.3090이다.
- 출처 원칙: NIST CSRC, CCSDS, ECSS, IEC 웹스토어·ISA, CISA·NCSC, NASA NTRS, ESA, 한국 정부 사이트(정책브리핑, 부처 훈령, KISA, 우주항공청)를 우선했다.
- 검증 방법: NIST·CCSDS·ECSS·PI(PROFIBUS & PROFINET International)·NCSC 문서는 PDF 원문을 내려받아 텍스트를 추출해 대조했다. 텍스트로 추출되지 않는 그림(NIST IR 8401 Fig. 1·2, SP 800-82r3 Fig. 16, ISAGCA Figure 3)은 페이지를 이미지로 렌더링해 직접 확인했다. IEC 표준은 유료라서 웹스토어 초록, VDE-Verlag가 배포하는 IEC 미리보기 PDF(목차·서문·범위), ISA가 공개한 목차·미리보기 PDF로 확인했다.
- 표기: **[원문 확인]**은 1차 출처의 원문 텍스트나 그림을 직접 읽은 경우다. **[2차 확인]**은 1차 출처가 막혀 있어 신뢰할 만한 2차 출처나 검색 요약으로만 확인한 경우다. **(해석)**은 출처 내용을 이 프로젝트에 적용한 필자의 판단이다. 확인하지 못한 사항은 §8 "미확인"에 모았다.
- SP 800-82의 절 번호는 모두 **Rev. 3**(2023-09) 기준이다. Rev. 4 IPD(2026-09-21, 의견 마감 2026-11-30)는 02 문서 §4.5에서 다뤘다.

---

## 0. 핵심 요약

1. **지상국을 Purdue 레벨이나 IEC 62443 zone에 대응시킨 공개 1차 출처는 찾지 못했다.** NIST IR 8401은 CSF 1.1 프로파일이고, CCSDS·ECSS는 자체 뷰 모델(Connectivity View 등)을 쓴다. 따라서 트윈의 레벨 배치는 이 문서 §7의 **해석**이다. 근거로 쓸 수 있는 지상국 고유 규칙은 세 가지다. 위성과 직접 통신하는 구성요소는 외부망과 격리한다. MOC와 PCC 사이에 방화벽을 둔다. 지상 구간에는 사설 회선이나 VPN을 쓴다. (NIST IR 8401 ID.AM-3/4, PR.AC-3, Fig. 1; CCSDS 351.0-M-1 §4.3.2)
2. **ECSS-E-ST-70C**(2008-07-31, Active)는 지상국을 네 개의 최상위 시스템으로 나눈다. Mission operations system, Payload operations and data system, Ground station system, Ground communications system이다. 이 분해를 트윈의 zone 후보로 그대로 쓸 수 있다. (§4.3)
3. **EGSE는 ECSS에서 독립 표준으로 정의되지 않는다.** GSE는 ECSS-S-ST-00-01C Rev.1 §2.3.109에 정의돼 있고, EGSE·MGSE는 약어로만 나온다. SCOE는 ECSS-E-ST-70-32C의 약어("special check-out equipment")로 등장한다. "CCS = Central Checkout System"은 ECSS 원문에서 찾지 못했다. ESA SESP 논문에서만 확인했다.
4. **ECSS-E-ST-80C**(2024-07-01)는 보안 위험평가 대상에 "Manufacturing, Assembly, Integration and Test facilities"와 Ground Segment를 최소 범위로 명시한다(§5.4.1 j). 이 조항이 AIT 사이트를 보안 대상 zone으로 다룰 직접 근거다.
5. **IEC 62443-3-2의 ZCR 1–7**은 다음과 같다. 1 Identify the SUC, 2 Initial cyber security risk assessment, 3 Partition the SUC into zones and conduits, 4 Risk comparison, 5 Perform a detailed cyber security risk assessment, 6 Document cyber security requirements, assumptions and constraints, 7 Asset owner approval. ZCR 3은 하위 요구사항으로 **업무/IACS, 안전, 임시 연결 장치, 무선, 외부망 연결 장치를 분리**하라고 요구한다. 이 가운데 EGSE 노트북 같은 임시 연결 장치와 사이트 간 WAN은 트윈에 바로 적용된다. (ANSI/ISA-62443-3-2-2020 목차)
6. **SP 800-82r3의 DMZ 규칙**은 "Any communications between the enterprise network and the control centers must go through services within the DMZ"(§5.4.3)다. DMZ는 단순한 라우팅 홉이 아니라 **서비스 종단점**이어야 한다. "Level 3.5"라는 용어는 Rev. 3에 없고, Fig. 16(§5.2.3.1)은 DMZ를 L4와 L3 사이에 그린다.
7. **단방향 흐름**에는 세 근거가 있다. SP 800-82r3 App. E.1.2(운영망→기업망 data diode), NCSC 2026 지침(OT historian을 DMZ historian으로 단방향 복제하고 IT는 DMZ API만 조회), 국내 부처 사이버보안 세부지침 제53조의2 ③(제어시스템↔공개등급 시스템 연동 시 CDS를 이용한 일방향 통신 통제)이다.
8. **이중화 수치**는 다음과 같이 확인했다. PRP/HSR은 "seamless switchover with zero recovery time"이다(IEC 62439-3:2021 초록). MRP는 PI 지침상 재구성 시간 200 ms 이하이고 이를 위해 링을 50대 이하로 제한한다. IEC 62439-2:2021은 10 ms 최악 계산과 30 ms Interconnection 프로파일을 포함한다. FRER은 "fault tolerance without failover"다(IEEE 802.1). RSTP의 "수백 ms"는 벤더 문서로만 확인했다 [2차 확인].
9. **국내 우주산업 클러스터**는 2022-12-21 국가우주위원회에서 지정됐다. 전남은 **발사체** 특화지구, 경남은 **위성** 특화지구, 대전은 **연구·인재개발** 특화지구다. 트윈의 "전남 = 운영" 설정은 공식 역할(발사체)과 다르므로 가정임을 명시해야 한다.
10. **국내 규범의 직접 근거**도 있다. 산업통상부 사이버보안 세부지침(훈령 제41호, 2026-09-14 개정) 제92조의2는 「우주시스템 사이버보안 가이드라인」을 참조해 "지상국–위성망–위성체 간 연동 구간"의 보안대책을 세우라고 요구한다. 같은 지침 제53조의2는 「국가ㆍ공공기관 제어시스템 보안가이드라인」을 준수 근거로 지목한다.

---

## 1. 위성 지상국: 구성요소와 보안 지침

### 1.1 NIST IR 8401 — Satellite Ground Segment: Applying the Cybersecurity Framework to Satellite Command and Control [원문 확인]

- **상태**: Final, 2022-12-30 발행(초안 2022-04-18). 저자는 Lightman(NIST), Suloway·Brule(MITRE)이다. 철회나 대체 표시는 없다. [CSRC](https://csrc.nist.gov/pubs/ir/8401/final), [DOI 10.6028/NIST.IR.8401](https://doi.org/10.6028/NIST.IR.8401)
- **기반 프레임워크**: 참고문헌의 [NIST-CSF]는 "Framework for Improving Critical Infrastructure Cybersecurity, Version 1.1"(2018)이다. 서브카테고리 ID(PR.AC-5 등)도 CSF 1.1 체계를 따른다. CSF 2.0 기준으로 개정됐다는 공지는 CSRC에서 찾지 못했다.
- **범위**(§1.2): 상업 지상국의 운영 단계만 다룬다. 기준 프로파일은 두 구성요소에 초점을 둔다. 하나는 버스에 명령을 보내고 텔레메트리를 받는 **Mission Operations Center(MOC)**, 다른 하나는 다른 조직의 버스에 호스팅된 탑재체를 명령하는 **Payload Control Centers(PCC)**다.
- **Fig. 1**(그림 직접 확인): Ground Control Segment 안에서 MOC("Bus Telemetry and Telecommand")와 PCC("Payload Telemetry and Telecommand") 사이에 **방화벽 아이콘**이 있다. 위성 쪽에는 Satellite Bus Interface와 Payload Interface 사이에 "telemetry and telecommand filtering"이 표시돼 있다. 주석은 "Facilities may be co-located."다.
- **Fig. 2**(그림 직접 확인)의 범위 내 구성요소는 다음과 같다.
  - Ground Station — Terminals: "Data handling and routing / Space/ground communications"
  - Mobile Ground Element
  - Mission Operations Center:
    - Mission Management(Scheduling, Planning, Orbit Determination)
    - Bus Command and Control
    - Data Processing and Distribution
    - Payload Control Center("may be co-located with the Missions Operations Center")
    - Additional Functions(Training, Simulation, Testing, Archive and retrieval)
  - Infrastructure Layer
  - 범위 밖 구성요소는 Satellites, User Segment, Vendor Support, Launch, Decommission/End-of-Life다.
  - 참고: 요청서에 예시된 "front-end processing", "antenna control"은 IR 8401과 IR 8270에 **그 이름으로는 나오지 않는다**. 이에 대응하는 개념은 ECSS-E-ST-70C의 ground station system 기능(§1.4)과 ECSS 용어집 Annex B.2의 장비 목록이다.
- **망 분할·연결 관련 권고**(Table 1·2·4의 "Applicability to the Ground Segment" 열):
  - **ID.AM-3**: 시스템 안팎의 모든 연결을 문서화한다. 기록할 항목은 "physical and logical interface characteristics, data characteristics, ports, protocols, addresses, security requirements, and connection purpose"이고, RF·광 송수신기 같은 아날로그 연결도 포함한다. 위성과 직접 명령·데이터를 주고받는 구성요소는 "normally physically or logically isolated from other networks"다. 업데이트·진단용 **임시 연결도 매핑에 포함**한다.
  - **ID.AM-4**: 위성과 직접 연결되는 구성요소는 "securely isolated from external networks"로 두되, 위성 제조사의 이상 해결 지원 같은 필요한 외부 데이터에는 접근할 수 있어야 한다. 그 전송 방식은 카탈로그로 관리한다.
  - **PR.AC-3**: "Traditionally, ground segment isolation was accomplished through air gapping or limited connections. Increasingly, isolation is being accomplished via accounts, tenant isolation, and identities when using third-party services." 원격 접속은 조직이 직접 관리하는 장비를 쓰는 일부 인원에게만 허용한다.
  - **PR.AC-5**: "segmenting access by network, user, devices, and applications"로 피해 반경을 줄이고 lateral movement를 막는다. 매핑된 통제는 SP 800-53r5 AC-4, AC-10, SC-7, SC-10, SC-20이다.
  - **PR.DS-2**: 신뢰 경계를 넘는 통신은 종단 간 암호화한다. PCC–MOC 지상 구간에 공중망을 쓰면 "geographic diversity and redundancy"를 고려한다.
  - **PR.DS-4**: 명령·응답·텔레메트리는 저대역이지만 지연과 지터에 민감하다. 참고문헌에 **IEC 62439-3(PRP/HSR)**을 매핑한다.
  - **PR.IP-4**: 지상국 운영 조직은 송신기·수신기·서버를 갖춘 **이중화 시설(redundant facilities)**을 하나 이상 둔다.
  - **PR.PT-4**: "The MOC and PCC have high availability and integrity requirements."
  - **PR.PT-5**: MOC·PCC의 hot swap, 전원 백업, 이중 통신 인프라, 대체 서비스 사업자, 이동형 지상 사이트(지리적 다양성)를 고려한다.
  - **RS.MI-1**: 침해 봉쇄를 위해 대체 사이트로 전환하고 주 MOC를 격리할 수 있어야 한다.
- 이 문서는 Purdue, IEC 62443, OT라는 용어를 쓰지 않는다. 참고문헌에 CISA ICS 자료, IEC 61850-90-4, IEC 62439-3이 있을 뿐이다.

### 1.2 NIST IR 8270 — Introduction to Cybersecurity for Commercial Satellite Operations [원문 확인]

- **상태**: Final, 2023-07-25 발행(초안 2021-06-29, 2차 초안 2022-02-25). 저자는 Scholl(NIST), Suloway(MITRE)다. [CSRC](https://csrc.nist.gov/pubs/ir/8270/final), [DOI 10.6028/NIST.IR.8270](https://doi.org/10.6028/NIST.IR.8270)
- **초점**: 주로 위성체(space vehicle)를 다룬다. 지상국 쪽 세부 프로파일은 IR 8401을 참조하면 된다(IR 8401 §1이 IR 8270을 위성체 지침으로 지목한다).
- **구성**(§2.1): Space segment(bus와 payload), Link sub-segment, Internal satellite cybersecurity, Satellite-to-satellite communications, Ground segment, User segment다. Ground segment는 "terrestrial-based activities that can be automated or conducted by human operators"이고 발사 시설과 같은 곳에 있을 수도 있고 따로 있을 수도 있다(§2.1.3).
- **명령 경로**(§2.1.2): "The commands can be sent via a fiber link to a remote ground station, which then transmits the commands via a direct radio frequency (RF) or optical link". 중계 위성 경로도 있다.
- **AIT 관련 문장**(§2.2.2): Assembly 단계에는 부품·소프트웨어 기능 검증에 "including cybersecurity functionality"를 포함해야 한다. Pre-launch 단계에서는 RF 링크 시험과 발사체 umbilical을 이용한 진단·텔레메트리가 있으므로 "ensure the cybersecurity of the test environment"를 강조한다.
- 지상국 망 분할에 대한 구체 권고는 없다.

### 1.3 CCSDS 보안 문서의 현행 판 [원문 확인: ccsds.org PDF 표지]

CCSDS의 기존 출판물 목록 URL(`public.ccsds.org/Publications/...`)은 현재 `ccsds.org`로 리다이렉트되고, 문서 PDF는 `ccsds.org/Pubs/`에서 받을 수 있다. 아래 판 번호는 각 PDF 표지에서 확인했다. 바로 아래 판(예: 350x1g2, 355x0b1)은 이미 내려가 404이고, 바로 위 판(350x1g4, 355x0b3, 351x0m2)도 404다.

| 번호 | 제목 | 종류 | 발행 |
|---|---|---|---|
| **CCSDS 350.1-G-3** | Security Threats Against Space Missions | Green | 2022-02 |
| **CCSDS 351.0-M-1** | Security Architecture for Space Data Systems | Magenta | 2012-11 |
| **CCSDS 355.0-B-2** | Space Data Link Security Protocol | Blue | 2022-07 |
| CCSDS 355.1-B-1 | Space Data Link Security Protocol—Extended Procedures | Blue | 2020-02 |
| CCSDS 350.5-G-2 | SDLS Protocol—Summary of Concept and Rationale | Green | 2024-01 |
| CCSDS 350.0-G-3 | The Application of Security to CCSDS Protocols | Green | 2019-03 |
| CCSDS 350.7-G-2 | Security Guide for Mission Planners | Green | 2019-04 |
| CCSDS 350.6-G-1 | Space Missions Key Management Concept | Green | 2011-11 |
| CCSDS 352.0-B-2 / 350.9-G-2 | CCSDS Cryptographic Algorithms (Blue / Green) | Blue / Green | 2019-08 / 2023-07 |
| CCSDS 357.0-B-1 | CCSDS Authentication Credentials | Blue | 2019-07 |
| CCSDS 311.0-M-2 | Reference Architecture for Space Data Systems | Magenta | 2024-12 |
| CCSDS 913.1-B-2 | Space Link Extension—Internet Protocol for Transfer Services | Blue | 2015-09 |

- 2024-12에 나온 CCSDS 311.0-M-2도 참고문헌에서 351.0-M을 "Issue 1"로 인용한다. 따라서 351.0-M-1이 아직 현행이다.
- **350.1-G-3 내용**: 적용 범위는 "the entire space and ground segments"이고 공급망까지 포함한다(§1.2). 위협 목록 §3.4.3 **GROUND SYSTEM LOSS**(Applicable to: Ground Segment)는 물리·사이버 공격이나 재해로 지상 시설을 잃는 경우를 다룬다. 서비스 거부 대응책 표에는 "Firewalls / Routers / Switches / Intrusion Prevention Systems / **Private, segregated networks**"가 나오고(§5 표), 지상 시설 물리 공격에는 "backup site(s)"를 대응책으로 든다. Figure 3-3은 Spacecraft Control Center ↔ (SLE) ↔ Ground Tracking Network ↔ Ground Communications ↔ Instrument Control Center/Science Facility 구간별 위협을 표시한다.
- **351.0-M-1 내용**: §4.3.2 GROUND SYSTEMS는 이렇게 쓴다. "all ground systems must first ensure they have sufficiently robust controls to protect themselves from the network. They may require the use of private operational circuits or of Virtual Private Networks (VPNs) to ensure secure communications between ground-based facilities." Connectivity View에서 "gateways and border devices"의 위치를 식별하라고 하고(Figure 4-2 이후), §7.3은 "This security architecture considers the space and ground systems as two separate segments."라고 한다.
- **311.0-M-2 §7.8**: Connectivity Viewpoint의 보안 요소 예로 firewalls, routers, backbone and leaf networks, **primary and backup network services**, VPN servers, IDS 등을 든다. §6.8은 보안 서브넷과 일반 서브넷을 "red and black wires"로 구분하는 예를 든다.

### 1.4 ECSS-E-ST-70C — Ground systems and operations [원문 확인]

- **상태**: 2008-07-31, ecss.nl의 Active Standards 목록에 있다. ECSS-E-70 Part 1A/2A(2000)를 대체했다. 상위 개정판 공지는 없다. [ecss.nl 페이지](https://ecss.nl/standard/ecss-e-st-70c-ground-systems-and-operations/), [PDF](https://ecss.nl/wp-content/uploads/standards/ecss-e/ECSS-E-ST-70C31July2008.pdf)
- **범위 제외**(§1): "Ground systems (e.g. EGSE) and operations to support space segment verification which are covered within ECSS-E-ST-10-02". 즉 **EGSE는 이 표준 범위 밖**이다.
- **분해**(§4.1, §4.3): 도메인은 ground segment(시스템)와 operations organizations(사람)로 나뉜다. "An entity is the combination of an operations organization and associated ground systems." Ground segment는 아래 네 최상위 시스템으로 구성되며 "can be distributed across various centres depending on the chosen ground segment architecture"다(§4.3.1, Figure 4-2).

| 최상위 시스템 | ECSS-E-ST-70C가 열거하는 기능 |
|---|---|
| Mission operations system (§4.3.2) | Mission analysis, Operations preparation, Simulation, Mission planning and scheduling, Monitoring and control, Flight dynamics, On-board software maintenance, Data archiving, User services, Data product delivery, Performance analysis, Configuration management, System maintenance |
| Payload operations and data system (§4.3.3) | Payload operations analysis/preparation/planning/control, Simulation, Payload data processing·archiving, User services, Data product delivery, Algorithm tuning 등 |
| Ground station system (§4.3.4) | "provides the physical link with the space segment while in-orbit": TM reception·storage·distribution, TC transmission, Tracking·ranging·Doppler, **Station monitoring and control**, Time management, Network management and scheduling, Data distribution |
| Ground communications system (§4.3.5) | "provides the interconnections between systems, for example between ground stations and mission control facilities": Data distribution, Voice and video, System maintenance |

- **Annex K.3**(informative): "The EGSE used during ground tests and the ground stations both have interfaces to the space segment via the space link." 하향 신호 수신, 상향 신호 송출, 하향·상향 데이터 처리 기능을 EGSE와 지상국이 공유하도록 검토하라고 한다. K.2·K.4는 mission operations system과 EGSE 사이의 소프트웨어와 M&C 데이터베이스 재사용을 권고한다.
- **ECSS 용어집 Annex B.2**(ECSS-S-ST-00-01C Rev.1, 2023-10-11)는 위 분해를 장비 수준까지 내린다. Ground station system 아래에 Ground station network와 Ground station이 있고, 그 아래에 Ground station antenna, TM receiver, TC transmitter, Demodulator·Decoder/Modulator·Encoder가 있다. Mission operations system은 Spacecraft Control Centre와 그 안의 Mission planning·Monitoring and control·Flight Dynamics로 이어진다. [PDF](https://ecss.nl/wp-content/uploads/2023/10/ECSS-S-ST-00-01C_Rev.1%2811October2023%29.pdf)

### 1.5 지상국 → Purdue/IEC 62443 매핑 문헌

- **찾지 못했다.** NIST CSRC(IR 8401, IR 8270, SP 800-82r3), CCSDS 보안 문서 전체, ECSS-E-ST-70C·E-ST-80C 원문에서 Purdue나 IEC 62443 zone 용어로 지상국을 배치한 대목은 없다. SP 800-82r3에서 "satellite"는 SCADA 통신 매체 예로만 나온다. 웹 검색(일반, extended 모드 3회)에서도 지상국을 Purdue 레벨이나 62443 zone에 대응시킨 공개 표준, 정부 지침, 논문을 찾지 못했다.
- 따라서 §7의 레벨 배치는 다음 근거를 조합한 **해석**이다. ECSS-E-ST-70C의 시스템 분해, IR 8401의 격리 권고(Fig. 1 방화벽, ID.AM-3/4), SP 800-82r3 §5.4.3의 SCADA 아키텍처(제어센터–원격국)다.

---

## 2. 위성 AIT(조립·통합·시험) 시설의 OT

### 2.1 EGSE·SCOE·CCS·MGSE의 정의 위치 [원문 확인]

| 용어 | 정의 또는 등장 위치 | 내용 |
|---|---|---|
| **GSE** | ECSS-S-ST-00-01C Rev.1 §2.3.109 | "non flight product (hardware/software) used on ground to assemble, integrate, test, transport, access, handle, maintain, measure, calibrate, verify, protect or service a flight product" |
| **EGSE / MGSE** | ECSS-S-ST-00-01C Rev.1 §2.4(약어), ECSS-E-ST-10-03C Rev.1 §3.3(약어) | "electrical / mechanical ground support equipment". 별도 정의 조항은 없다 |
| **SCOE** | ECSS-E-ST-70-32C §3.3(약어), ECSS-E-ST-70-31C §4.2.2 | "special check-out equipment". 70-31C는 activity의 예로 "a command to a special check-out system (SCOE)"를 든다 |
| **EMCS** | ECSS-E-ST-70-32C §3.3, §4.2.1 | "EGSE and mission control system". "the elements of the ground segment responsible for the monitoring and control of the overall space system, namely the EGSE and the mission control system" |
| **CCS** | ECSS 원문에서 "Central Checkout System" 정의를 찾지 못했다 | ECSS-S-ST-00-01C Rev.1 Annex B.2의 "CCS"는 **"Command & Control Subsystem"**이라 다른 뜻이다. "Central Checkout System" 용법은 ESA SESP 2010 논문(아래)에서 확인했다 |

- **EGSE 요구사항의 소재**: ECSS-E-ST-70C는 EGSE를 ECSS-E-ST-10-02로 넘긴다(§1). ECSS-E-ST-10-02C Rev.1(2018-02-01) §5.2.6.2는 GSE 일반에 대해 환경·운용 조건에서의 검증, 비행품·시설과의 인터페이스 호환성, GSE 고장에 따른 비행품 손상 방지 검증을 요구한다. ECSS-E-ST-10-03C Rev.1(2022-05-31) §4.4.1 g는 "The EGSE or other support systems of the item under test shall: not jeopardize the results of tests; be immune to signals used for susceptibility tests; ..."라고 요구한다. ECSS-E-ST-50 계열은 이번 조사에서 확인하지 않았다(§8).
- **현행 판**: ECSS-E-ST-10-03C Rev.1(2022-05-31)이 ECSS-E-ST-10-03C(2012-06-01)를 대체했다. 대응 EN은 EN 16603-10-03:2022다 [2차 확인: 검색 요약]. [PDF](https://ecss.nl/wp-content/uploads/2022/05/ECSS-E-ST-10-03-Rev.1(31May2022).pdf)

### 2.2 EGSE가 위성·시험망에 연결되는 방식

- **ECSS-E-ST-70-32C Figure 4-1**(§4.1.1): EGSE는 **"AIV Subnet"**으로 우주 부분(spacecraft의 platform·payload·on-board subnet)에 연결된다. 운용 단계의 지상국은 "Space Subnet"으로 연결되고, 그 사이를 "GCS: Ground communications subnet"이 잇는다. 본문은 이렇게 쓴다. "the electrical ground support equipment (EGSE) during the development phase; ... the mission control and ground station systems during the mission operations phase." 또 "the re-use of these procedures in the mission operations domain implies the harmonisation of the requirements for EGSE and mission control systems"(§4.1.2)라고 한다.
- **실제 구조 사례**: ESA ESTEC "EMCS Reference Facility"를 기반으로 한 VEGA 발사체 EGSE다(Mazza et al., ESA SESP 2010, ESA indico 게재). [PDF](https://indico.esa.int/event/109/contributions/163/attachments/278/316/2009433_mazza.pdf)
  - Test Execution subsystem은 "the CCS (Central Checkout System), also known as HLCS (High Level Control System), and LLCS (Low Level Control System)"로 구성된다.
  - HLCS는 SCOS-2000 기반 TM/TC 코어, 시험 절차 실행(TPE, PLUTO = ECSS-E-ST-70-32), EGSE Router, Command Dispatcher로 이뤄진다. "a client–server architecture distributed among several independent computers that are known to each other only through a network"다.
  - LLCS는 "a set of Special Checkout Equipments (SCOE) in charge of monitoring and commanding the UUT, reacting in real-time ... ensuring safety conditions during the test execution, also in absence of connection with the HLCS"다. SCOE는 TES로부터 "up to 4Km" 떨어질 수 있다.
  - (해석) 이 구조는 Purdue로 보면 CCS/HLCS ≈ L2(감시·제어), SCOE/LLCS ≈ L1(실시간 제어·안전 반응), UUT 인터페이스 ≈ L0이다. "HLCS와 끊겨도 SCOE가 안전 상태를 유지"한다는 설계는 SP 800-82r3 Executive Summary의 graceful degradation 요구와 같은 방향이다.
- **umbilical**: NIST IR 8270 §2.2.2는 발사 전 단계에서 "utilize an umbilical cord to the launch vehicle for diagnostics and telemetry"를 언급한다.

### 2.3 시설 제어 시스템

**열진공 챔버(TVAC): PLC + SCADA** [원문 확인: NTRS 메타데이터·본문]

- NASA GSFC(1998): "Automation of the thermal/vacuum facilities includes the utilization of Programmable Logic Controllers (PLCs) and the use of Supervisory Control and Data Acquisition (SCADA) systems." 11개 시설 중 10개를 5년에 걸쳐 개조했다. [NTRS 19990009930](https://ntrs.nasa.gov/citations/19990009930)
- NASA GSFC Thermal Vacuum Data System(2000) [NTRS 20000121211](https://ntrs.nasa.gov/citations/20000121211)
  - 요구사항 3은 "System must communicate over a secure, private local area network (LAN)"이다.
  - 망은 "isolated from the GSFC network"다.
  - 망은 두 개다. 하나는 PLC용 **Modbus+**(Modicon PLC가 밸브·모터·펌프를 제어)이고, 다른 하나는 SCADA·DB용 **TCP/IP LAN**이다. SCADA는 두 망에 모두 붙는다. 이것이 사실상 L1/L2 경계에 해당한다.
  - 원격 열람은 웹 링크를 통해 애플리케이션 서버가 화면을 재전송하는 방식이다.
- NASA GRC Plum Brook B-2(2012): 아날로그 제어를 "Programmable Logic Controllers (PLC), fiber optic networks (FON) infrastructure and human machine interface (HMI)"로 교체했다. "New modern IT Security procedures and schemes have been employed to control data access and process control flows." [NTRS 20130000318](https://ntrs.nasa.gov/citations/20130000318)
- NASA JSC Chamber A/B(CEC/ICMC 2023): SCADA를 32비트에서 64비트 체계로 옮기고, "many sub-systems (PLCs and NI PXI interfaces to sensors) were upgraded from the prior OPC-DA to the more secure OPC-UA protocol". [CERN indico](https://indico.cern.ch/event/1168385/contributions/5355694)
- NASA(2008): "Thermal Vacuum Control Systems Options for Test Facilities"는 PLC 기반과 PC 기반 TVAC 제어를 비교한다. [NTRS 20090015875](https://ntrs.nasa.gov/citations/20090015875)

**진동시험기(shaker) 제어기** [원문 확인]

- ESA ESTEC: "All shakers are controlled by a high performance digital control console." 이 콘솔은 원격 제어 시스템과 인터록 회로로 "controls all functions" of 전력증폭기와 shaker를 제어한다. 최대 40채널을 실시간으로 기록·감시·제어하고, 이상 시 미리 정한 제어된 정지(controlled shutdown)를 수행한다. [ESA](https://www.esa.int/Enabling_Support/Space_Engineering_Technology/Test_centre/Electrodynamic_shakers)
- Data Physics(제조사 1차 자료): "All interlock signals controller to immediately trigger a soft shutdown"이라고 하고, 정지 조건에 "Control PC crash or power loss"를 포함한다. [Data Physics](https://dataphysics.com/?p=677)
- (해석) 제어 루프와 안전 정지는 제어기 하드웨어(L1)에 있고, PC는 감독(L2)만 맡는다. 망 단절이나 PC 장애가 시험체 위험으로 이어지지 않는 구조다.

**청정실 모니터링: ECSS-Q-ST-70-01C Rev.1 + ISO 14644** [원문 확인]

- ECSS-Q-ST-70-01C Rev.1 "Cleanliness and contamination control"(2025-10-15)은 2008판을 대체했다. 적용 범위에 "ground systems that have a hardware interface to space systems, such as MGSE integration stands"를 포함한다. [ecss.nl](https://ecss.nl/standard/ecss-q-st-70-01c-cleanliness-and-contamination-control-15-october-2025/), [PDF](https://ecss.nl/wp-content/uploads/2025/10/ECSS-Q-ST-70-01C-Rev.1(15October2025).pdf)
- ECSS-E-ST-10-03C Rev.1 §4.4.1 d는 "Cleanliness and contamination control for test programmes shall conform to ECSS-Q-ST-70-01."이라고 정한다.
- §5.3.1.1 g는 "Cleanrooms shall comply with ISO 14644-4:2022 requirements."라고 정한다.
- §5.3.1.5 "Monitoring of cleanroom air"는 트윈의 L0/L1 노드 수와 트래픽을 정하는 데 쓸 수 있다.
  - 공기는 dust counter로 감시하고 "Particle counts shall acquired continuously"한다(a, c).
  - 입자 계수기는 최소 2대를 둔다. 1대는 급기구 근처에 두고, 나머지는 면적에 따라 **N = log10(S)**로 정한다(N: 계수기 수, S: 청정실 면적 m²)(d).
  - 분류용 시료 공기량은 ISO 14644-1:2015 Annex B, 적합성 확인 주기는 ISO 14644-2:2015 Clause 4.2.1을 따른다(g, h).
  - ISO 8 이상 등급은 광산란 장비로 감시한다(j).
  - 오염 수준과 환경 변수(온도, 상대습도, 차압)의 **모니터링 기능**을 갖추고, 경고 수준을 넘으면 **경보 기능**이 동작해야 한다(l, m).

### 2.4 EGSE·AIT에 특화된 사이버보안 지침

- **ECSS-E-ST-80C "Security in space systems lifecycles"**(1st issue, 2024-07-01, Active) [원문 확인]. [ecss.nl](https://ecss.nl/standard/ecss-e-st-80c-space-engineering-security-in-space-systems-lifecycles/), [PDF](https://ecss.nl/wp-content/uploads/2024/07/ECSS-E-ST-80C(1July2024).pdf)
  - §5.4.1 j: "Security risk assessment of a mission shall include as a minimum the following: 1. Launch site and facilities; 2. **Manufacturing, Assembly, Integration and Test facilities**; 3. Ground Segment; 4. Space Segment; 5. User Segment."
  - §5.4.1 k: 시스템·서브시스템의 위험평가는 "all its perimeter, including its interfaces with external systems/subsystems"를 포함해야 한다.
  - §4.1 설계 원칙: Defence-in-Depth(§4.1.4), **Domain Separation**(§4.1.5: "Domains with distinctly different protection needs are physically or logically separated."), Fail Secure(§4.1.6), Least Privilege, Separation of Duties, **Redundancy**(§4.1.11).
  - 이 표준은 ECSS-Q-ST-80-10C로 준비되다가 Space Engineering 분과로 옮겨 재공개검토를 거쳤다 [2차 확인: ecss.nl 검토 공지 검색 요약].
- **NIST IR 8270 §2.2.2**: 조립 단계에서 사이버보안 기능을 시험하고, 발사 전에는 "ensure the cybersecurity of the test environment"를 하라고 한다(§1.2 참조).
- **SPARTA IA-0012 "Assembly, Test, and Launch Operation Compromise"** [2차 확인: MITRE D3FEND 경유. sparta.aerospace.org는 TLS 인증서 검증 오류로 접근하지 못했다]. 정의에 따르면 "Test controllers, EGSE, simulators, flatsats, loaders, and data recorders connect to the same buses ..."이고, "compromised laptops or transient cyber assets push images and tables", "'golden' artifacts created or modified in ATLO propagate into the as-flown baseline"이다. [D3FEND IA-0012](https://d3fend.mitre.org/offensive-technique/attack/IA-0012)
- **IEC 62443-3-2 ZCR 3.4 "Separate temporarily connected devices"**(§3.1): EGSE 노트북과 소프트웨어 로더처럼 임시로 연결되는 자산을 별도 zone으로 분리하라는 요구로 읽을 수 있다(해석).

---

## 3. IEC 62443 심화

### 3.1 IEC 62443-3-2 ZCR 1–7 [원문 확인: ANSI/ISA-62443-3-2-2020 목차, ISA 공개]

출처: [ISA TOC PDF](https://www.isa.org/getmedia/4cfc5f8a-1f19-4e97-9382-c7d46e3b04a5/isa-62443-3-2-toc.pdf). IEC 62443-3-2:2020 미리보기 목차(VDE-Verlag 배포)와도 같다.

| ZCR | 이름(원문) | 하위 요구사항 |
|---|---|---|
| ZCR 1 | Identify the SUC (§4.2) | 1.1 Identify the SUC perimeter and access points |
| ZCR 2 | Initial cyber security risk assessment (§4.3) | 2.1 Perform initial cyber security risk assessment |
| ZCR 3 | Partition the SUC into zones and conduits (§4.4) | 3.1 Establish zones and conduits; **3.2 Separate business and IACS assets; 3.3 Separate safety related assets; 3.4 Separate temporarily connected devices; 3.5 Separate wireless devices; 3.6 Separate devices connected via external networks** |
| ZCR 4 | Risk comparison (§4.5) | 4.1 Compare initial risk to tolerable risk |
| ZCR 5 | Perform a detailed cyber security risk assessment (§4.6) | 5.1 Identify threats … 5.6 **Determine SL-T** … 5.13 Document and communicate results(13개) |
| ZCR 6 | Document cyber security requirements, assumptions and constraints (§4.7) | 6.1 CRS; 6.2 SUC description; 6.3 Zone and conduit drawings; **6.4 Zone and conduit characteristics**; 6.5 Operating environment assumptions; 6.6 Threat environment; 6.7 Organizational security policies; 6.8 Tolerable risk; 6.9 Regulatory requirements |
| ZCR 7 | Asset owner approval (§4.8) | 7.1 Attain asset owner approval |

- 용어 정의(§3.1.3, ISA 미리보기): **conduit**은 "logical grouping of communication channels that share common security requirements connecting two or more zones"다. **channel**은 "specific logical or physical communication link between assets"다(§3.1.1). [ISA 미리보기](https://www.isa.org/getmedia/661c718f-8e64-446d-acf9-2c6286db1b33/isa-62443-3-2-preview.pdf)
- 주의: ISAGCA Quick Start Guide의 Figure 3(그림 직접 확인)은 문서화 단계를 "ZCR 4 – Document ..."로 잘못 표기했다. 표준 목차에 따르면 이 단계는 ZCR 6이다.

### 3.2 IEC 62443-3-3의 7개 Foundational Requirements [원문 확인: ISA 요약]

- IEC 62443-3-3:2013은 1.0판으로 2013-08-07에 발행됐고, stability date는 2027이다. 2014-04 corrigendum이 반영돼 있다. 웹스토어에 상위 판 표시는 없다. 초록은 "detailed technical control system requirements (SRs) associated with the seven foundational requirements"다. [IEC Webstore](https://webstore.iec.ch/en/publication/7033)
- FR 목록(ISAGCA Quick Start Guide, "Foundational Requirements" 절):
  - **FR 1** Identification and authentication control (IAC)
  - **FR 2** Use control (UC)
  - **FR 3** System integrity (SI)
  - **FR 4** Data confidentiality (DC)
  - **FR 5** Restricted data flow (RDF)
  - **FR 6** Timely response to events (TRE)
  - **FR 7** Resource availability (RA)
- 같은 문서에 따르면 FR 1과 FR 2를 합쳐 접근 제어라고 부르기도 한다. 둘로 나눈 이유는 요구사항 수를 관리 가능하게 유지하기 위해서다. [ISAGCA Quick Start Guide](https://isasecure.org/hubfs/2023%20ISA%20Website%20Redesigns/ISAGCA/PDFs/ISAGCA%20Quick%20Start%20Guide%20FINAL.pdf). Table 2 각주에 "as of June 2025"가 있어 2025-06 개정본으로 보인다.

### 3.3 Security Level 1–4 [원문 확인: ISA 요약 Table 3]

Security level은 "the measure of confidence that the SuC, zone or conduit is free from vulnerabilities and functions in the intended manner"로 정의된다. Part 3-3은 이를 위협 행위자의 means, resources, skills, motivation으로 구분한다.

| SL | 정의 | Means | Resources | Skills | Motivation |
|---|---|---|---|---|---|
| 1 | Protection against casual or coincidental violation | – | – | – | – |
| 2 | intentional violation using simple means with low resources, generic skills, and low motivation | simple | low | generic | low |
| 3 | intentional violation using sophisticated means with moderate resources, IACS-specific skills, and moderate motivation | sophisticated | moderate | IACS-specific | moderate |
| 4 | intentional violation using sophisticated means with extended resources, IACS-specific skills, and high motivation | sophisticated | extended | IACS-specific | high |

- SL 유형은 세 가지다. **SL-C**는 시스템(3-3)이나 구성요소(4-2)가 제대로 통합·설정됐을 때 낼 수 있는 수준이다. **SL-T**는 3-2 위험평가로 정하고 CRS에 기록한다. **SL-A**는 운영 중 실제로 달성한 수준이다. (같은 문서)

### 3.4 IEC 62443-3-2가 문서화를 요구하는 conduit 속성

- **원문 미확인.** ZCR 6.4 "Zone and conduit characteristics"(§4.7.5, ISA판 p.29)가 이 항목이다. 하지만 이 조항의 본문은 유료이고, 공개 미리보기(ISA 13쪽, IEC 12쪽)는 §3까지만 담고 있다. ENISA의 철도 zoning 보고서(2022-02-28)는 CRS가 "zone or conduit characteristics"를 포함해야 한다고만 쓰고 세부 목록은 주지 않는다(출처는 CLC/TS 50701:2021로 표기). [ENISA](https://www.enisa.europa.eu/publications/zoning-and-conduits-for-railways)
- **대체 근거(1차)**: 연결 문서화 항목의 1차 근거로는 NIST IR 8401 ID.AM-3을 쓴다. 대상은 "physical and logical interface characteristics, data characteristics, ports, protocols, addresses, security requirements, and connection purpose"와 RF·광 링크 같은 아날로그 연결, 임시 연결이다(§1.1). 여기에 NCSC 2026 지침의 directionality(inbound/outbound)를 더한다(§4.4).
- (해석) 트윈 스키마의 conduit 속성 후보는 다음과 같다.
  - `id`, `zones[2..n]`
  - `channels[]`(물리·논리 인터페이스)
  - `protocols/ports`
  - `data_class`
  - `direction`(bi / uni-up / uni-down)
  - `purpose`
  - `security_requirements`(FR별)
  - `SL-T`
  - `enforcement_point`(firewall / diode / CDS / broker)
  - `temporary: bool`
  - `rf_or_analog: bool`

  ZCR 6.4 원문을 확보하면 이 목록을 대조한다.

---

## 4. NIST SP 800-82r3 참조 아키텍처 세부 [원문 확인]

출처: [DOI 10.6028/NIST.SP.800-82r3](https://doi.org/10.6028/NIST.SP.800-82r3), [PDF](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-82r3.pdf)

| 주제 | 위치 | 핵심 문장(짧게 인용) |
|---|---|---|
| Purdue/ISA-95 그림 | **§5.2.3.1, Fig. 16**(p.72) "High-level example of the Purdue model and IIoT model for network segmentation with DMZ segments" | 그림을 직접 확인했다. 왼쪽 "Purdue with DMZ" 열은 위에서부터 DMZ / Level 5 Enterprise / Level 4 Business Planning·Logistics / **DMZ** / Level 3 Operations·Control / Level 2 Area Control (HMI) / Level 1 Controller Network / Level 0 Field I/O Devices다. 가운데 "ISA/IEC 62443" 열은 Enterprise–Conduit–DMZ–Conduit–Control Center, DMZ–Conduit–BCPS–Conduit–SIS다 |
| "Level 3.5" | Rev. 3 전체 | 이 용어는 쓰이지 않는다. DMZ는 L4와 L3 사이(그리고 L5 위)에 별도 세그먼트로 그려진다 |
| DMZ를 경계로 | §5.2.3.1 | "organizations may consider incorporating a DMZ as an enforcement boundary between network segments" |
| 기업↔OT 직접 트래픽 금지 | **Executive Summary** | "utilizing a demilitarized zone (DMZ) network architecture with firewalls to prevent network traffic from passing directly between the corporate and OT networks"; "Employing a DMZ network architecture (e.g., prevent direct traffic between the corporate and OT networks)" |
| DMZ는 서비스 종단점 | **§5.4.1**(DCS, Fig. 17–18) | "Any communications between the enterprise level and the operations management level are required to go through services within the DMZ." DMZ 서비스는 "must be monitored and protected to avoid compromises that allow attackers to pivot" |
| 같은 규칙(SCADA) | **§5.4.3**(Fig. 20–21) | "Any communications between the enterprise network and the control centers must go through services within the DMZ." |
| 원격국–제어센터 연결 | §5.4.3 | "Use secure connections (e.g., VPN tunnel, encrypted channel, point-to-point connection) between network segments, such as between a regional center and primary control centers and between remote stations and control centers." |
| 단방향 게이트웨이 | §5.2.3.1 | "An alternative to firewalls is a unidirectional gateway or data diode ... a unidirectional gateway deployed between Layers 2 and 3 may protect Layer 0, 1, and 2 devices from a cybersecurity event that occurs at Layers 3, 4, or 5." |
| | **App. E.1.2** | "A common use case is placing a data diode at the boundary between the operational network and the enterprise network. The data diode would allow network traffic to leave the operational network but not enter" |
| | §6.2.1.3(PR.AC-5) | "consider limiting the flow of insecure protocols, restricting information flow to be unidirectional"; "enforce a deny-all, permit-by-exception policy"; 고위험 장치(안전계 등)는 VLAN보다 "physically separate switches" |
| 원격 접속 | **§6.2.10** | "Remote access should be provided only if justified and limited to what is required for the business need. Remote access should not circumvent or negate safety or security controls." MFA 고려, "Initiating the connection from the OT environment", 접속 장치 라벨링 |
| jump host | Rev. 3 전체 | "jump host/jump box/bastion"이라는 용어는 없다. App. F 오버레이가 **AC-17(3) Managed Access Control Points**를 MOD/HIGH 기준선에 선택한다 |
| 이중화 | Executive Summary | "Ensuring that critical components are redundant and are on redundant networks"; graceful degradation(정상→비상→수동) |
| | **§5.3.2.1** | "Availability can be enhanced using redundancy at the communication, system, or component level ... Cybersecurity architecture should consider any redundant communication and protect it to the same security level as the primary." backup-in-depth(로컬·시설·재해 계층) |
| 지리적 분산 | **§5.3.3** | "The communication between sites should be encrypted and authenticated end to end, whether the connection is via point-to-point link, satellite, or internet." 원격지 보안 모니터링 데이터용 대역폭 확보, 중앙 SOC와 지역 SOC 선택 |
| L0 | §5.3.6 | Field I/O는 대부분 인증이 불가능하다. 완화책 예로 "digital twins, separate Field I/O monitoring network"를 든다 |

**jump host·DMZ 보강 출처(2025–2026)**

- **CISA AA25-212A**(2025-07-31) [원문 확인]: "Implement a demilitarized zone (DMZ) between IT and OT environments"를 권고한다. bastion host는 "dedicated secure access points exclusively used to access the OT network", "Isolate bastion hosts from the IT network"로 두고, "all remote access occurs through bastion hosts"를 강제한다. [CISA](https://www.cisa.gov/news-events/cybersecurity-advisories/aa25-212a)
- **NCSC 외 7개 기관 "Secure connectivity principles for Operational Technology (OT)"** [원문 확인: PDF]. 공동 작성 기관은 UK NCSC, ASD's ACSC, Canadian Cyber Centre, CISA, FBI, BSI, NCSC-NL, NCSC-NZ다. PDF는 © 2026이고 2026-01-07에 생성됐다. 공개일 2026-01-14/15는 [2차 확인]이다. [PDF](https://www.ncsc.gov.uk/sites/default/files/documents/ncsc-secure-connectivity-for-operational-technology.pdf)
  - "All connections with the OT environment should be initiated as outbound connections from within the OT environment."
  - 외부 접근은 "use brokered connections through a secure gateway located in a separate, security-controlled segment such as a demilitarised zone (DMZ)"로 처리한다.
  - "replicate the OT historian to a historian instance in the DMZ via a unidirectional, secure transfer mechanism, ensuring no inbound connectivity from IT to OT. IT systems should query the DMZ historian via a secure HTTP-based API"
  - 단종 장치 지원에는 "a hardened jump host"를 쓴다.
  - data diode에 대해서는 "a diode in each direction (to enable bi-directional communications such as APIs) ... is considered an anti-pattern."이라고 경고한다.
  - 원칙 5 "Harden your OT boundary", 원칙 8 "Establish an isolation plan"이 있고, IEC 62443-3-2와 zone/conduit 모델을 참조한다.

---

## 5. 산업용 이더넷 이중화

| 방식 | 복구 시간 | 출처와 확인 수준 |
|---|---|---|
| **IEC 62439-3 PRP / HSR** | "provide seamless switchover with **zero recovery time**" | IEC 62439-3:2021, 4.0판, 2021-12-15, stability 2028, 2023-04 corrigendum 반영. 웹스토어 초록과 미리보기 §1 [원문 확인]. PRP는 두 개의 독립 망에 이중 접속하고, HSR은 링이나 메시 위에서 이중 전송한다. PTP Industry profile도 포함한다. [IEC Webstore](https://webstore.iec.ch/en/publication/64423) |
| **IEC 62439-2 MRP** | 링 기반이며 "designed to react deterministically on a single failure"한다. 미리보기 목차에 §9.9.3 "Worst-case calculation for recovery time of **10 ms**", §9.9.4 "Worst-case calculation for **50 devices**"가 있다. 3판 변경사항에 "MRP Interconnection profile for a **30 ms** reconfiguration time"이 있다 | IEC 62439-2:2021, 3.0판, 2021-12-15, stability 2028. 웹스토어 초록과 VDE 미리보기 [원문 확인]. [IEC Webstore](https://webstore.iec.ch/en/publication/62849), [미리보기](https://www.vde-verlag.de/iec-normen/preview-pdf/info_iec62439-2{ed3.0}b.pdf) |
| MRP(PROFINET 적용) | "The interruption time for MRP, also called reconfiguration time, must not exceed **200 ms**." 링은 "limited to 50 devices in order to be able to comply with a reconfiguration time of 200 ms" | PI "PROFINET Planning guideline redundancy" V1.00(2023-05-07, Order No. 8.132) [원문 확인]. [PDF](https://www.profibus.com/fileadmin/media/downloadsection/installation_guide/PROFINET_Planning_Redundancy_8132_V100_May_23.pdf) |
| MRP 클래스 전체(500/200/30/10 ms) | 50대 링에서 500·200·30 ms, 14대 링에서 10 ms | [2차 확인: Wikipedia "Media Redundancy Protocol"]. IEC 원문에서 500 ms 클래스는 미확인 |
| **IEEE 802.1CB FRER** | 프레임 복제·식별·중복 제거. IEEE 802.1 TSN 페이지는 "There are no other 802-compatible solutions providing fault tolerance **without failover**."라고 쓴다 | IEEE Std 802.1CB-2017(2017-09-28) [원문 확인: 1.ieee802.org]. Cor1(P802.1CB-2017/Cor1)의 페이지 표시 상태는 "SA recirculation ballot"이고, 최신 게시 자료는 D2.1 의견 처리본(2025-12-05)이다. 관리 모듈 수정은 802.1CBcv-2021과 함께 적용된다. [802.1CB](https://1.ieee802.org/tsn/802-1cb/), [Cor1](https://1.ieee802.org/maintenance/p802-1cb-2017-cor1-frame-replication-and-elimination-for-reliability-corrigendum-1/) |
| **RSTP** | "a few hundred milliseconds" under a "properly configured network". 실패 감지는 hello 2 s 기준 BPDU 3회 연속 누락이고, 물리 링크 장애는 더 빨리 감지한다 | Cisco "Understand Rapid Spanning Tree Protocol (802.1w)"(2023-02-09) [2차 확인: 벤더 문서]. 표준 측 근거로는 IEC 62439-1 CSV 1.2(2016-02-25) §8 "RSTP for High Availability Networks: configuration rules, calculation and measurement method for deterministic predictible recovery time in a ring topology"가 있다. 계산식과 수치는 유료 본문이다. [IEC Webstore](https://webstore.iec.ch/en/publication/24248) |

- 지상국과의 연결: NIST IR 8401 PR.DS-4가 IEC 62439-3을 참고문헌으로 매핑한다(§1.1). PRP/HSR을 TT&C 지상 LAN의 이중화 근거로 인용할 수 있다.

---

## 6. 국내 맥락(확인된 항목만)

### 6.1 2022 우주산업 클러스터 지정 [원문 확인: 정책브리핑]

- **일자·회의**: 2022-12-21 제22회 국가우주위원회. [국무조정실 보도자료](https://www.korea.kr/briefing/pressReleaseView.do?newsId=156543933)는 제목과 일자만 확인했다(본문은 첨부).
- **내용**: 출처는 [정책브리핑 정책뉴스, 2022-12-21](https://www.korea.kr/news/policyNewsView.do?newsId=148909663)이다.
  - **전남 = '발사체 특화지구'**: "나로우주센터가 있고 민간 발사장 확충이 가능한 최선의 지역". 특화 산업단지, 민간 발사장, 발사체기술사업화센터를 추진한다.
  - **경남 = '위성 특화지구'**: 위성 체계종합기업과 관련 기업이 모여 있다. 우주환경시험시설을 확충하고 위성제조혁신센터를 건립한다.
  - **대전 = '연구·인재개발 특화지구'**: 선도형 R&D와 연구인력 양성을 맡는다.
- 후속 보도에서는 경남 시설을 '우주환경시험시설(진주)'과 '위성개발혁신센터(사천)'로 적는다 [2차 확인: 언론].
- (해석) 트윈의 "대전 = 개발", "경남 = 제조/AIT 시험"은 공식 역할과 맞는다. **"전남 = 운영"은 공식 역할(발사체)과 다르다.** 전남을 위성 관제(MOC/지상국) 사이트로 쓸 경우, 공식 지정과 다른 모델링 가정임을 SoT 메타데이터에 적어야 한다.

### 6.2 국내 ICS/OT 보안 지침

- **「국가ㆍ공공기관 제어시스템 보안가이드라인」(국가정보원)**: 이 이름의 문서가 존재하고 준수 대상이라는 점은 1차 출처로 확인했다. **최신 판과 발행일은 미확인**이다.
  - 근거: 산업통상부 사이버보안 세부지침(산업통상부훈령 제41호, 2026-09-14 개정) 제53조의2 ④ "기타 제어시스템 보안과 관련한 사항은 국가정보원장이 배포한 「국가ㆍ공공기관 제어시스템 보안가이드라인」 등을 준수하여야 한다." 농림축산식품부 사이버보안지침(훈령 제613호, 2026-10-02 개정)에도 같은 조문이 있다. [산업통상부 지침 PDF](https://www.motir.go.kr/attach/down/c7e533609d0cae9cb7a03ce626aa73ca/6b6440555eb49a49a42146a520391b80/778bdbf5db9ced7c8fd52756c00bf0cd), [농림축산식품부 지침 PDF](https://mafra.go.kr/bbs/home/791/600897/download.do) [원문 확인]
- **같은 세부지침 제53조의2 ①–③** [원문 확인]
  - ① 제어시스템에는 백신, 보안패치, 침해대응을 적용하되, 정상 운영에 차질이 생기면 국정원장과 협의해 보안SW를 설치하지 않을 수 있다.
  - ② "에너지ㆍ원전 등 국가안보상 중요한 제어시스템을 운용할 경우 공개등급 정보시스템 및 일반사무 목적의 기밀등급·민감등급 정보시스템으로부터 접속할 수 없도록 분리ㆍ구축"한다.
  - ③ 공개등급 시스템과 통신해야 하는 경우 "Cross Domain Solution(이하 "CDS"라 한다.)을 활용한 **일방향 통신 통제** 등 안전한 연동 수단"을 쓴다. 국민안전상 불가피한 경우에만 국정원장과 협의해 CDS 양방향 통신을 구현할 수 있다.
  - 이 세부지침은 제1조에서 「국가 사이버보안 기본지침」 제7조에 근거한다고 밝힌다. 따라서 기본지침에도 대응 조항이 있을 것으로 추정되지만, 기본지침 원문은 대조하지 못했다(§8).
- **KISA**
  - 「OT 환경의 제로트러스트 적용 안내서」: 등록일 2025-12-22 [원문 확인: KISA 게시 메타데이터]. [KISA](https://www.kisa.or.kr/2060204/form?postSeq=20&page=1) 첨부 PDF 본문은 받지 못했다. 퍼듀 모델을 포함한다는 보도가 있다 [2차 확인].
  - 「우주 보안모델 및 모델 요약본」과 「우주 보안모델 해설서 및 사례집」: 둘 다 등록일 2026-02-27 [원문 확인: KISA 게시 메타데이터]. [KISA 보안모델](https://www.kisa.or.kr/2060205/form?postSeq=37&page=1). 내용은 과기정통부·KISA 공개 자료 2종으로, GSaaS(클라우드 기반 위성 지상국 서비스)를 반영하고 체크리스트 53개 항목을 담았다 [2차 확인: [뉴스서울 2026-03-05](https://newsseoul.co.kr/news/view/1065591609842592)].

### 6.3 우주시스템·지상국 사이버보안 규범

- **산업통상부 사이버보안 세부지침 제92조의2(우주시스템의 보안관리)(신설)** [원문 확인]: "「우주시스템 사이버보안 가이드라인」을 참조하여" 다음을 관리·점검한다.
  1. 우주시스템 구성요소(위성체, 지상국, 위성망, 통신설비, 관련 소프트웨어 등)의 자산 식별과 보안관리
  2. "지상국–위성망–위성체 간 연동 구간에 대한 보안대책의 수립 및 정기 점검"
  3. 저궤도 위성통신 등 도입·운영에 따른 위협의 사전 검토
  4. 외부 용역으로 설계·개발·제작할 때 "참여 인원·장비·개발환경 및 결과물에 대한 보안통제"
  5. "해외 지상국 또는 외부 위성운영 인프라와 연계하는 경우, 위성체 제어 및 임무 데이터 등에 대한 접근통제와 종단간 암호화 등 필요한 보호조치"
  - 같은 지침 제2조 49호는 우주시스템을 "발사체, 지상국, 위성망, 위성본체, 탑재체, 통신장비 등 상호 작용하는 구성요소"로 정의한다. 제16조 ① 24호는 우주시스템의 단계별 구축·도입 사업을 국정원 보안성 검토 대상에 넣는다.
- **「우주시스템 사이버보안 가이드라인」(국가정보원)**: 존재는 위 훈령으로 확인했다. 아래 세부는 [2차 확인: 언론 검색 요약]이다.
  - 2025-09-09 배포
  - 지상국 6종·위성망 4종·위성체 5종, 합계 15종의 위협 시나리오
  - 체크리스트 지상국 22·위성망 17·위성체 20, 합계 59개 항목
  - 생애주기별 보안 내재화
  - 국정원은 2024-06에 우주항공청 등 20개 기관이 참여하는 위성 사이버보안 협의체를 출범했다 [2차 확인].
- **우주항공청(KASA)**: 누리집 훈령·고시 목록에 「우주항공청 사이버보안 기본지침」, 「우주항공 사이버안전센터 운영규정」, 「위성정보 보안관리 규정」, 「우주개발사업 보안관리 규정」이 있다 [원문 확인: 제목만]. [KASA 훈령·고시](https://www.kasa.go.kr/kor/sub03_02.do) 본문, 훈령 번호, 지상국 관련 조항은 확인하지 못했다(law.go.kr 본문이 동적으로 로드돼 추출되지 않음). KASA가 별도로 낸 지상국 사이버보안 "가이드"는 찾지 못했다.

---

## 7. 설계에 주는 시사점

아래 레벨 배치는 §1.5에서 밝혔듯 공개 선례가 없는 **해석**이다. 각 규칙에 근거 출처를 붙인다.

1. **사이트별 Purdue 배치를 ECSS 분해에 맞춘다.**
   - 전남(운영):
     - L0: 지상국 안테나·RF(TM receiver, TC transmitter)
     - L1: 변복조·코덱·안테나 구동 제어기
     - L2: Station monitoring and control, TM/TC 전처리
     - L3: MOC(mission planning, flight dynamics, bus C2, data processing and distribution)
     - PCC는 MOC와 다른 zone이고 둘 사이에 방화벽 conduit을 둔다.
   - 경남(AIT):
     - L0: UUT 인터페이스, TVAC 밸브·센서, 가속도계, 입자계수기
     - L1: SCOE, TVAC PLC, shaker 제어기
     - L2: CCS, TVAC SCADA/HMI, 진동시험 PC, 청정실 HMI
     - L3: 시험 데이터 아카이브, 시험 절차 서버
   - 대전(개발): L4/L5의 IT 영역이다. flatsat·EGSE 개발 벤치는 임시 연결 zone으로 둔다.
   - 근거: ECSS-E-ST-70C §4.3, ECSS-S-ST-00-01C Rev.1 Annex B.2, IR 8401 Fig. 1·2, ESA SESP VEGA EGSE(CCS = HLCS / SCOE = LLCS).
2. **Docker 실서비스(API, 객체 저장소, PostgreSQL)는 L1/L2 zone에 직접 붙이지 않는다.** PostgreSQL은 "DMZ historian 복제본"이나 L4 DB로, 객체 저장소는 DMZ의 시험 산출물 교환소로, API는 DMZ 브로커나 L4 서비스로 배치한다. OT 쪽 데이터는 L3에서 DMZ로 단방향 복제하고, IT는 DMZ의 HTTPS API만 조회한다. 근거: NCSC 2026(historian 복제·DMZ API), SP 800-82r3 §5.4.1.
3. **기업↔운영 흐름은 모두 DMZ에서 "종단"시킨다.** 린트 규칙은 이렇다. 출발지 레벨 ≥ 4이고 목적지 레벨 ≤ 3인 흐름은 DMZ 노드의 애플리케이션 계층 종단(두 개의 별도 세션)을 거쳐야 한다. 단순 IP 포워딩 홉은 위반으로 판정한다. 근거: SP 800-82r3 Executive Summary("prevent direct traffic"), §5.4.1·§5.4.3("must go through services within the DMZ").
4. **사이트 간 흐름에는 세 종류의 conduit을 둔다.**
   - ① 경남 AIT 시험 데이터 → 대전 개발: 경남 DMZ → WAN → 대전 L4.
   - ② 전남 운영 아카이브 → 대전 분석: 전남 DMZ 경유.
   - ③ 지상국 → MOC: 운영 내부 conduit. 사이트가 다르면 암호화·인증된 전용 conduit을 쓰고 DMZ를 우회한다.
   - L3끼리 사이트를 넘는 직접 연결은 ③만 허용한다.
   - 근거: SP 800-82r3 §5.3.3(사이트 간 종단 간 암호화·인증), §5.4.3(원격국–제어센터 secure connection), CCSDS 351.0-M-1 §4.3.2(사설 회선·VPN), IEC 62443-3-2 ZCR 3.6.
5. **단방향 conduit은 "OT → DMZ 감시·데이터 내보내기"에만 쓴다.** 대상은 경남 TVAC·청정실·시험 텔레메트리의 L3 → DMZ 복제와, 운영 사이트 로그·텔레메트리 아카이브의 DMZ 반출이다. 명령 경로(MOC ↔ 지상국 TC/TM, CCS ↔ SCOE)는 본질적으로 양방향이므로 diode를 쓰지 않는다. diode를 양방향으로 한 쌍 두는 구성도 금지한다. 국가안보급 제어시스템을 공개등급 망과 연동할 때는 CDS 일방향 통제를 기본값으로 둔다. 근거: SP 800-82r3 §5.2.3.1·App. E.1.2, NCSC 2026(anti-pattern), 산업통상부 세부지침 제53조의2 ③.
6. **임시 연결 장치·무선·외부망 연결 장치는 각각 별도 zone으로 둔다.** EGSE 노트북, 소프트웨어 로더, 벤더 유지보수 단말은 경남과 대전에 "transient zone"으로 두고, 기본 상태를 단절로 모델링한다. 근거: IEC 62443-3-2 ZCR 3.4–3.6, IR 8401 ID.AM-3(임시 연결 매핑), SPARTA IA-0012 [2차 확인].
7. **위성과 직접 통신하는 체인(MOC bus C2 → 지상국 baseband → RF)을 가장 높은 SL-T zone으로 둔다.** 외부망 경로가 0이어야 한다는 불변식을 검사기에 넣는다. SL-T 값은 3-2 위험평가로 정할 몫이다. 다만 국가 행위자를 위협원으로 가정하면 SL 3("sophisticated means ... IACS-specific skills")을 출발점으로 삼을 수 있다(해석). 근거: IR 8401 ID.AM-4·PR.AC-3, ISAGCA SL 표.
8. **원격 접속은 사이트 DMZ의 전용 bastion/broker 노드 하나로만 허용한다.** 연결 방향은 OT 쪽에서 바깥으로 시작하는 것으로 모델링하고, WAN에서 L2/L1로 가는 직접 경로는 금지한다. 근거: CISA AA25-212A(bastion 전용·IT와 격리), NCSC 2026(outbound-initiated, brokered), SP 800-82r3 §6.2.10·App. F AC-17(3).
9. **레벨별 이중화 기대치를 차등화한다.**
   - L1/L2 시설 링(TVAC, 청정실, 진동): MRP(≤ 200 ms, 링 ≤ 50대)
   - 지상국 TT&C LAN과 CCS ↔ SCOE처럼 프레임 손실이 곤란한 구간: PRP/HSR(zero recovery)이나 FRER
   - L3 이상과 WAN: 이중 사업자·지리적 다양성, 운영 사이트의 이중화 시설(백업 MOC). RSTP(수백 ms) [2차 확인]는 L3/L4 내부에서만 허용한다.
   - 이중 경로는 주 경로와 같은 보안 수준으로 보호한다.
   - 근거: IEC 62439-3 초록, PI 8.132, IEEE 802.1, IR 8401 PR.DS-2·PR.DS-4·PR.IP-4·PR.PT-5, SP 800-82r3 §5.3.2.1.
10. **보안 모니터링 트래픽을 별도 클래스로 모델링한다.** 사이트 간 WAN에 운영 데이터와 함께 로그·플로 수집 트래픽을 넣고 대역폭을 할당한다. 중앙 SOC를 둘지 사이트별 SOC를 둘지는 시나리오 파라미터로 둔다. 근거: SP 800-82r3 §5.3.3.
11. **경남 청정실과 시험 시설의 L0/L1 노드 수를 규격에서 도출한다.** 입자계수기 수는 max(2, ⌈log10(S)⌉ + 급기구 1대)처럼 면적 S의 함수로 정한다. 연속 계측, 환경 변수(온도·습도·차압), 경보 이벤트를 트래픽원으로 생성한다. 정확한 해석식은 규격 원문 d항을 기준으로 확정한다. TVAC은 PLC 망과 SCADA 망을 분리하는 2-망 구조(Modbus 계열 + TCP/IP)를 기본 템플릿으로 둔다. 근거: ECSS-Q-ST-70-01C Rev.1 §5.3.1.5, NTRS 20000121211.
12. **SoT 메타데이터에 두 가지 가정을 명시한다.** (a) "전남 = 위성 운영"은 공식 클러스터 역할(발사체)과 다른 가정이다. (b) 국내 규범상 지상국–위성망–위성체 연동 구간과 해외·외부 지상국 연계 구간에는 접근통제와 종단 간 암호화가 요구된다. (b)를 해당 conduit의 필수 속성(`e2e_encryption: true`)으로 강제한다. 근거: 정책브리핑 2022-12-21, 산업통상부 세부지침 제92조의2.

---

## 8. 미확인

| 항목 | 상태와 이유 |
|---|---|
| IEC 62443-3-2 ZCR 6.4 "Zone and conduit characteristics"의 속성 목록 원문 | 유료 본문이다. ISA·IEC 미리보기는 §3까지만 있다. 조항 제목(§4.7.5)만 확인했다. automation.com의 ISA 블로그는 403 |
| IEC 62439-2 MRP의 500 ms·200 ms 클래스 원문 | IEC 미리보기에서는 10 ms 최악 계산, 50대 계산, 30 ms Interconnection만 확인했다. 200 ms는 PI 지침으로 확인했다. 500 ms는 Wikipedia [2차 확인]뿐이다 |
| RSTP 수렴 시간의 표준 기구 수치 | IEC 62439-1 §8의 계산식·수치는 유료다. Cisco 문서 [2차 확인]만 있다 |
| ECSS 원문의 "CCS = Central Checkout System" 정의 | ECSS-E-ST-70C, -70-31C, -70-32C, -10-02C Rev.1, -10-03C Rev.1, -S-ST-00-01C Rev.1에서 찾지 못했다. ESA SESP 논문에만 나온다. ECSS-E-ST-50 계열은 조사하지 않았다 |
| 지상국을 Purdue·62443에 매핑한 공개 문헌 | 찾지 못했다(§1.5). 검색 범위 밖의 유료 논문이나 산업 보고서에 있을 가능성은 배제하지 못한다 |
| 「국가ㆍ공공기관 제어시스템 보안가이드라인」의 최신 판과 발행일 | 부처 훈령으로 문서명만 확인했다. 국정원·국가사이버안보센터 원문 페이지는 확인하지 못했다 |
| 「국가 사이버보안 기본지침」 원문과 전면개정일(2026-05-01 보도) | 부처 세부지침이 이 이름을 인용하는 것은 확인했다. 개정일은 뉴스레터 [2차 확인]뿐이다 |
| 「우주시스템 사이버보안 가이드라인」의 발행 주체·일자·구성(15개 시나리오, 59개 항목) | 존재는 훈령으로 확인했다. 세부는 언론 검색 요약 [2차 확인]뿐이다. byline.network는 403 |
| KISA 「우주 보안모델」·「OT 환경의 제로트러스트 적용 안내서」 본문 | 게시 메타데이터만 확인했다. 첨부 PDF는 스크립트로 다운로드돼 받지 못했다 |
| 우주항공청 「사이버보안 기본지침」 등의 본문·훈령 번호·지상국 조항 | KASA 목록에서 제목만 확인했다. law.go.kr 본문은 추출하지 못했다 |
| 우주산업 클러스터 경남 시설 위치(진주·사천)와 명칭(위성제조혁신센터 vs 위성개발혁신센터) | 2022-12-21 정책뉴스에는 위치가 없다. 후속 언론 [2차 확인] |
| SPARTA IA-0012 원문 | sparta.aerospace.org TLS 인증서 오류. MITRE D3FEND의 재게시 텍스트로만 확인했다 |
| ACSC "Remote access to operational technology environments"(2023) | cyber.gov.au 시간 초과. 재시도하지 않았다 |
| CISA "Configuring and Managing Remote Access for ICS" | cisa.gov PDF 403(Access Denied). 재시도하지 않았다 |
| NCSC 연결성 원칙의 정확한 공개일(2026-01-14 vs 01-15) | PDF는 © 2026, 2026-01-07 생성까지만 확인했다. 공개일은 2차 출처마다 다르다 |
| ECSS-E-ST-80C의 전신(ECSS-Q-ST-80-10C) 이관 경위 | ecss.nl 공개검토 공지의 검색 요약 [2차 확인] |
| EN 16603-10-03:2022와 ECSS-E-ST-10-03C Rev.1의 대응 | 검색 요약 [2차 확인] |
| NIST IR 8401의 CSF 2.0 개정 여부 | CSRC 페이지에 개정 공지가 없다는 것만 확인했다 |

---

## 9. 참고문헌(주제별)

**지상국·위성 보안**
- NIST IR 8401, Satellite Ground Segment: Applying the CSF to Satellite Command and Control, 2022-12. https://csrc.nist.gov/pubs/ir/8401/final ; https://doi.org/10.6028/NIST.IR.8401
- NIST IR 8270, Introduction to Cybersecurity for Commercial Satellite Operations, 2023-07. https://csrc.nist.gov/pubs/ir/8270/final ; https://doi.org/10.6028/NIST.IR.8270
- CCSDS 350.1-G-3 (2022-02) https://ccsds.org/Pubs/350x1g3.pdf ; 351.0-M-1 (2012-11) https://ccsds.org/Pubs/351x0m1.pdf ; 355.0-B-2 (2022-07) https://ccsds.org/Pubs/355x0b2.pdf ; 355.1-B-1 https://ccsds.org/Pubs/355x1b1.pdf ; 350.5-G-2 https://ccsds.org/Pubs/350x5g2.pdf ; 350.0-G-3 https://ccsds.org/Pubs/350x0g3.pdf ; 350.7-G-2 https://ccsds.org/Pubs/350x7g2.pdf ; 350.6-G-1 https://ccsds.org/Pubs/350x6g1.pdf ; 352.0-B-2 https://ccsds.org/Pubs/352x0b2.pdf ; 350.9-G-2 https://ccsds.org/Pubs/350x9g2.pdf ; 357.0-B-1 https://ccsds.org/Pubs/357x0b1.pdf ; 311.0-M-2 https://ccsds.org/Pubs/311x0m2.pdf ; 913.1-B-2 https://ccsds.org/Pubs/913x1b2.pdf
- ECSS-E-ST-70C (2008-07-31). https://ecss.nl/standard/ecss-e-st-70c-ground-systems-and-operations/
- ECSS-S-ST-00-01C Rev.1 Glossary (2023-10-11). https://ecss.nl/wp-content/uploads/2023/10/ECSS-S-ST-00-01C_Rev.1%2811October2023%29.pdf
- ECSS-E-ST-80C Security in space systems lifecycles (2024-07-01). https://ecss.nl/wp-content/uploads/2024/07/ECSS-E-ST-80C(1July2024).pdf

**AIT·EGSE·시설**
- ECSS-E-ST-10-03C Rev.1 Testing (2022-05-31). https://ecss.nl/wp-content/uploads/2022/05/ECSS-E-ST-10-03-Rev.1(31May2022).pdf
- ECSS-E-ST-10-02C Rev.1 Verification (2018-02-01). https://ecss.nl/wp-content/uploads/2018/02/ECSS-E-ST-10-02C-Rev.1(1February2018).pdf
- ECSS-E-ST-70-31C (2008-07-31). https://ecss.nl/wp-content/uploads/standards/ecss-e/ECSS-E-ST-70-31C31July2008.pdf
- ECSS-E-ST-70-32C (2008-07-31). https://ecss.nl/wp-content/uploads/standards/ecss-e/ECSS-E-ST-70-32C31July2008.pdf
- ECSS-Q-ST-70-01C Rev.1 (2025-10-15). https://ecss.nl/standard/ecss-q-st-70-01c-cleanliness-and-contamination-control-15-october-2025/
- Mazza et al., "The EGSE for ESA VEGA launcher", ESA SESP 2010. https://indico.esa.int/event/109/contributions/163/attachments/278/316/2009433_mazza.pdf
- ESA, Electrodynamic shakers. https://www.esa.int/Enabling_Support/Space_Engineering_Technology/Test_centre/Electrodynamic_shakers
- Data Physics, Satellite Vibration Qualification Safety System. https://dataphysics.com/?p=677
- NASA NTRS 19990009930, 20000121211, 20130000318, 20090015875. https://ntrs.nasa.gov/citations/19990009930 ; https://ntrs.nasa.gov/citations/20000121211 ; https://ntrs.nasa.gov/citations/20130000318 ; https://ntrs.nasa.gov/citations/20090015875
- Schaefer et al., Updating the Thermal Vacuum Chambers at NASA JSC, CEC/ICMC 2023. https://indico.cern.ch/event/1168385/contributions/5355694
- MITRE D3FEND, IA-0012 (SPARTA). https://d3fend.mitre.org/offensive-technique/attack/IA-0012

**IEC 62443**
- ANSI/ISA-62443-3-2-2020 목차·미리보기. https://www.isa.org/getmedia/4cfc5f8a-1f19-4e97-9382-c7d46e3b04a5/isa-62443-3-2-toc.pdf ; https://www.isa.org/getmedia/661c718f-8e64-446d-acf9-2c6286db1b33/isa-62443-3-2-preview.pdf
- IEC 62443-3-3:2013. https://webstore.iec.ch/en/publication/7033
- ISAGCA, Quick Start Guide: An Overview of ISA/IEC 62443 Standards. https://isasecure.org/hubfs/2023%20ISA%20Website%20Redesigns/ISAGCA/PDFs/ISAGCA%20Quick%20Start%20Guide%20FINAL.pdf
- ENISA, Zoning and Conduits for Railways, 2022-02-28 (doi 10.2824/761090, 보고서 표기). https://www.enisa.europa.eu/publications/zoning-and-conduits-for-railways

**OT 아키텍처·원격 접속**
- NIST SP 800-82 Rev. 3, 2023-09. https://doi.org/10.6028/NIST.SP.800-82r3
- CISA AA25-212A, 2025-07-31. https://www.cisa.gov/news-events/cybersecurity-advisories/aa25-212a
- NCSC et al., Secure connectivity principles for OT, 2026-01. https://www.ncsc.gov.uk/sites/default/files/documents/ncsc-secure-connectivity-for-operational-technology.pdf

**이중화**
- IEC 62439-3:2021. https://webstore.iec.ch/en/publication/64423
- IEC 62439-2:2021. https://webstore.iec.ch/en/publication/62849 ; 미리보기 https://www.vde-verlag.de/iec-normen/preview-pdf/info_iec62439-2{ed3.0}b.pdf
- IEC 62439-1 CSV 1.2 (2016). https://webstore.iec.ch/en/publication/24248
- PI, PROFINET Planning guideline redundancy V1.00, 2023-05-07. https://www.profibus.com/fileadmin/media/downloadsection/installation_guide/PROFINET_Planning_Redundancy_8132_V100_May_23.pdf
- IEEE 802.1CB. https://1.ieee802.org/tsn/802-1cb/
- Cisco, Understand RSTP (802.1w), 2023-02-09 [2차]. https://www.cisco.com/c/en/us/support/docs/lan-switching/spanning-tree-protocol/24062-146.html
- Wikipedia, Media Redundancy Protocol [2차]. https://en.wikipedia.org/wiki/Media_Redundancy_Protocol

**국내**
- 정책브리핑, '우주개발기본계획' 확정…(2022-12-21). https://www.korea.kr/news/policyNewsView.do?newsId=148909663
- 국무조정실, [보도자료] 제22회 국가우주위원회 (2022-12-21). https://www.korea.kr/briefing/pressReleaseView.do?newsId=156543933
- 산업통상부 사이버보안 세부지침(훈령 제41호, 2026-09-14). https://www.motir.go.kr/attach/down/c7e533609d0cae9cb7a03ce626aa73ca/6b6440555eb49a49a42146a520391b80/778bdbf5db9ced7c8fd52756c00bf0cd
- 농림축산식품부 사이버보안지침(훈령 제613호, 2026-10-02). https://mafra.go.kr/bbs/home/791/600897/download.do
- KISA, OT 환경의 제로트러스트 적용 안내서 (2025-12-22). https://www.kisa.or.kr/2060204/form?postSeq=20&page=1
- KISA, 우주 보안모델 및 모델 요약본 (2026-02-27). https://www.kisa.or.kr/2060205/form?postSeq=37&page=1
- 우주항공청 훈령·고시 목록. https://www.kasa.go.kr/kor/sub03_02.do
- 뉴스서울, 과기정통부 선박·우주·로봇 보안 매뉴얼 (2026-03-05) [2차]. https://newsseoul.co.kr/news/view/1065591609842592
