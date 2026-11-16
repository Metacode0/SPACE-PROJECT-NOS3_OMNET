# 02. 네트워크 디지털 트윈(NDT) 개념·표준·방법론 문헌 조사

- 작성일: 2026-11-04
- 범위: OMNeT++/INET 기반 네트워크 디지털 트윈 설계를 "구조적으로 정당화"하기 위한 개념·표준·방법론 근거. OMNeT++/INET 도구 자체의 버전·기능 사실은 별도 문서 범위이므로 다루지 않는다.
- 출처 원칙: 1차 출처(IETF Datatracker/RFC Editor, ITU-T, 3GPP 포털·스펙 아카이브, ISO/IEC 웹스토어, NIST CSRC, 출판사 DOI, 공식 프레임워크 사이트)를 우선했다.
- 검증 방법: DOI는 Crossref API(`api.crossref.org/works/<DOI>`)로 서지 정보를 대조했다. RFC 번호·발행일·상태·갱신 관계는 RFC Editor 메타데이터(`rfc-editor.org/rfc/rfcNNNN.json`)로 대조했다. ITU-T Y.3090은 ITU가 배포하는 PDF 원문으로, 3GPP TS 28.561·TR 28.915는 3GPP 스펙 아카이브 원문으로 확인했다.
- 표기: **[원문 확인]**은 원문 텍스트를 직접 읽은 경우, **[2차 확인]**은 원문 접근이 막혀 신뢰할 만한 2차 출처나 메타데이터로만 확인한 경우다. 확인하지 못한 사항은 §8 "미확인"에 모았다.

---

## 0. 핵심 요약

1. IRTF NMRG의 NDT 아키텍처 문서(draft-irtf-nmrg-network-digital-twin-arch)는 **아직 RFC가 아니다**. 최신판은 -13(2026-07-01)이고, IRTF 상태는 "Waiting for IRTF Chair"(2026-09-24)다. RG Last Call은 2025-12-18에 시작해 2026-01-25에 끝났고, IRSG 리뷰를 앞두고 있다. ([Datatracker](https://datatracker.ietf.org/doc/draft-irtf-nmrg-network-digital-twin-arch/), [history](https://datatracker.ietf.org/doc/draft-irtf-nmrg-network-digital-twin-arch/history/))
2. ITU-T Y.3090(2022-02-13 승인)은 DTN의 4대 특성을 data, mapping, model, interface로 정의한다. 아키텍처는 "Three-layer, three-domain, double closed-loop"로 규정하고, 실시간 상호작용 매핑을 **DTN과 네트워크 시뮬레이션 시스템을 구분하는 가장 전형적인 특징**으로 명시한다. ([Y.3090](https://www.itu.int/rec/T-REC-Y.3090), 원문 §6, §8)
3. Kritzinger et al.(2018)의 분류를 적용하면 사람이 스냅샷을 옮겨 넣는 **오프라인 OMNeT++ 모델은 Digital Model**이다. 물리→디지털 방향만 자동화하면 Digital Shadow, 양방향을 모두 자동화해야 Digital Twin이다. ([DOI 10.1016/j.ifacol.2018.08.474](https://doi.org/10.1016/j.ifacol.2018.08.474); 정의 원문 인용은 [Fuller et al. 2020](https://doi.org/10.1109/ACCESS.2020.2998358) 경유)
4. 3GPP는 TR 28.915(Rel-19, v19.0.0)에서 NDT 연구를 마치고, 규범 TS 28.561 "Management aspects of Network Digital Twins"을 냈다. 최신판은 v20.2.0(2026-09-24 업로드)이다. TS 28.561은 NDT 모델링이 **simulation/emulation에 의존**한다고 명시하고, NDT function LCM과 NDT job LCM을 분리한다. ([3GPP 포털](https://portal.3gpp.org/desktopmodules/Specifications/SpecificationDetails.aspx?specificationId=4384), 원문 §4.1.2, §4.4)
5. 시뮬레이션 신뢰성 문헌에서 나오는 최소 보고 항목은 다음과 같다. Pawlikowski 2002와 Kurkowski 2005가 공통으로 요구하는 것은 시뮬레이터와 버전, PRNG, terminating과 steady-state 구분, 초기 편향(warm-up) 처리, 반복 횟수, 신뢰구간 또는 상대오차, 코드 공개다. Kurkowski의 MobiHoc 조사에서는 코드 공개를 밝힌 논문이 0/114, PRNG를 밝힌 논문이 0/114였다.
6. 차수(degree) 기반 랜덤 토폴로지 생성기는 "현실적 토폴로지"의 근거가 될 수 없다. Li et al. 2004에서 같은 차수 분포를 가진 망끼리도 성능이 약 100배 차이 났다(HOT 1130 Gbps vs PA 11.9 Gbps).

---

## 1. Network Digital Twin 정의와 참조 아키텍처

### 1.1 IRTF NMRG — "Network Digital Twin: Concepts and Reference Architecture"

**상태 [원문 확인]** ([Datatracker 문서 페이지](https://datatracker.ietf.org/doc/draft-irtf-nmrg-network-digital-twin-arch/), [history](https://datatracker.ietf.org/doc/draft-irtf-nmrg-network-digital-twin-arch/history/))

| 항목 | 내용 |
|---|---|
| 문서명 | draft-irtf-nmrg-network-digital-twin-arch-**13** |
| 개정일 | 2026-07-01 (만료 2027-01-02) |
| 스트림/의도 상태 | IRTF(NMRG), Informational. IETF 보증 없음 |
| IRTF 상태 | **Waiting for IRTF Chair** (2026-09-24 변경). 2026-08-15에 consensus "Yes" 기록 |
| RG Last Call | 2025-12-18 ~ 2026-01-25 종료(셰퍼드 노트) |
| RFC 발행 여부 | **미발행.** RFC 번호 없음, RFC Editor 큐 진입 기록 없음 |
| 저자 | C. Zhou(Ed.), H. Yang, X. Duan(China Mobile), D. Lopez, A. Pastor(Telefonica), Q. Wu(Ed., Huawei), M. Boucadair(Ed.), C. Jacquenet(Orange) |

**핵심 정의 (-13 §2.2) [원문 확인]** ([-13 HTML](https://datatracker.ietf.org/doc/html/draft-irtf-nmrg-network-digital-twin-arch-13))
- Digital Twin: "Digital counterpart of a physical system (twin) that captures its attributes, behavior, and interactions"
- Network Digital Twin (NDT): "A digital representation that is used in the context of Networking and whose physical counterpart is a data network"
- Physical Network: "Network entities composed of network infrastructure"
- §3.1에서는 'digital model'과 'digital shadow'에 견준 digital twin의 핵심 차이를 "the direction of data between the physical and virtual systems"라고 설명한다. 이 구분의 근거로 Fuller et al. 2020(IEEE Access)을 인용한다.

**핵심 요소 (-13 §4) [원문 확인]**: 본문은 "four core technology elements"라고 부르지만 실제로는 다섯 요소를 기술한다.
- **Data**: 구성, 상태, 토폴로지, 텔레메트리 등 이력 및 실시간 데이터. "single source of 'truth'" 역할을 한다.
- **Models**: "Models provide a basis for emulating changes in the configuration, state or use of network elements"
- **Mapping**: "Used to identify the Digital Twin and the underlying entities and establish a real-time interactive relation". 실망과 트윈의 1:1 수직 매핑, 트윈 간 1:N 수평 매핑을 포함한다.
- **Interfaces**: "Standardized interfaces ensure the interoperability of Network Digital Twin with real network operations systems."
- **Logic**(-13에서 추가): 분석, 진단, 최적화, 제어, 에뮬레이션.
- 단서 조항: "Real-time interaction is not always mandatory for all NDT use cases." NDT는 "behave as an isolated simulation platform without the need of real-time telemetry data"할 수 있고, 실시간 상호작용 여부는 "a configurable parameter"다.

**참조 아키텍처 (-13 §7, Figure 2) [원문 확인]**
- 세 기능 컴포넌트로 구성된다.
  - **Data Repository**: 데이터를 수집·저장해 모델에 제공한다.
  - **Service Mapping Models**: **Basic Models**(네트워크 요소 모델, 토폴로지 모델)와 **Functional Models**(분석, 에뮬레이션, 진단, 예측 등)로 이루어진다.
  - **NDT Management**: 세션, 수명주기, 성능, 보안을 관리한다.
- 이 세 컴포넌트를 input interfaces와 output interfaces가 감싼다.
- 인터페이스 후보(-13 §9.4)는 세 종류다. 이 문서는 후보만 제시하고 규범적으로 정하지는 않는다.
  - network-facing: SNMP, NETCONF
  - application-facing: RESTful API. 문서는 이를 "the candidate northbound interface"라고 부른다.
  - internal: XMPP, HTTP/3
- 데이터 수집 기술로 NETCONF(RFC 6241), IPFIX(RFC 7011), Network Telemetry(RFC 9232), YANG 구독(RFC 8639/8641)을 인용한다. 토폴로지 데이터로는 RFC 8345/8346/8944를 인용한다. gNMI는 언급하지 않는다.
- **명명된 계층의 변천**: -03판(2023-04-27)은 "Application Layer, Digital Twin Layer, and Real Network Layer"의 3계층과 "twin southbound interface", "northbound interface"를 명시했다([-03](https://datatracker.ietf.org/doc/html/draft-irtf-nmrg-network-digital-twin-arch-03)). **-13은 공식적인 명명 계층을 두지 않는다.** "Network Digital Twin layer"라는 표현만 비공식적으로 쓰고, network-facing, application-facing, internal 인터페이스로 분류한다. 따라서 설계 문서에서 "IRTF 3계층"을 인용하려면 -03판임을 명시해야 한다.

**시뮬레이터와의 관계 (-13 §1, §5, §9.2) [원문 확인]**
- 시뮬레이션 플랫폼은 "a predecessor of the Network Digital Twin"이다. 네트워크 시뮬레이터는 "a variant of Network Digital Twin but with low fidelity and lacking interactive interfaces to the real network"이다.
- NDT와 시뮬레이션 플랫폼의 주된 차이는 "interactive virtual-real mapping"에 있다.
- 소규모 망의 basic model 구축에는 NS-3, Mininet 같은 도구를 쓸 수 있다고 하지만, "poor performance analysis ability, and poor scalability"라는 한계를 지적한다. 대규모 망에는 network calculus, 형식 검증 같은 수학적 추상화를 제안한다. OMNeT++는 언급하지 않는다.

### 1.2 ITU-T Y.3090 (02/2022)과 후속 Y.309x

**Y.3090 "Digital twin network – Requirements and architecture" [원문 확인]**
- 서지: 2022-02-13 승인, SG13 Q22/13, 현행(In force). ([권고 페이지](https://www.itu.int/rec/T-REC-Y.3090), [작업항목](https://www.itu.int/ITU-T/workprog/wp_item.aspx?isn=16339)) 아래 내용은 ITU 배포 PDF 원문에서 확인했다.
- §3.2.1 정의: "digital twin network: A virtual representation of a physical network. It is useful for analysing, diagnosing, emulating and controlling the physical network based on data, model and interface, to achieve the real-time interactive mapping between the physical network and virtual twin network."
- §6 네 가지 핵심 특성은 data, mapping, model, interface다.
  - Data는 "single source of truth"다.
  - Mapping에 대해서는 "Real-time interactive mapping … is the most typical feature where the DTN is different from a network simulation system"이라고 쓴다.
  - Model은 "ability source"다.
  - Interface는 southbound(물리망↔트윈)와 northbound(트윈↔애플리케이션)로 나뉜다.
- §8 아키텍처는 "Three-layer, three-domain, and double closed-loop"이다. 같은 절에서 "Digital twin network is an expansion platform of network simulation"이라고도 쓴다.
  - 3계층: physical network layer, network digital twin layer, network application layer.
  - 3도메인(트윈 계층 내부): data domain, model domain, management domain. 각각 unified data repository, unified data models, digital twin entity management 서브시스템에 대응한다.
  - unified data models는 basic model(네트워크 요소 모델, 토폴로지 모델)과 functional model(분석, 에뮬레이션, 진단, 예측, 보증)로 나뉜다.
  - 이중 폐루프: inner closed loop는 트윈 계층 안에서 unified data model 기반으로 에뮬레이션과 최적화를 한다. outer closed loop는 3계층 전체를 거치는 제어, 피드백, 최적화다.
  - Y.3090은 이 구조를 ISO 23247의 제조 DT 4도메인(physical manufacturing, data collection and device control, digital twin representation, user)을 참고해 설계했다고 밝힌다.
- 설계에 직접 쓰이는 요건:
  - §7.1.1: SNMP, NetConf, telemetry, INT 등 다양한 수집 도구를 지원하고, 수집은 경량이어야 한다.
  - §7.1.2: 저장소는 historical data snapshot과 rollback을 지원해야 한다.
  - §7.1.4.1: southbound는 passive, active, subscription, on-demand 수집을 지원해야 한다. 속도 옵션으로 "minute-level, 10-second level, second level (near real-time), and real-time level"을 권고한다. 제어·구성 변경 전달 능력도 요구한다.
  - §7.1.4.2: northbound는 intent 기반 인터페이스를 권고하고, RESTful 인터페이스를 권고한다.
  - §7.2.8 Synchronization: "represent the real state of the physical entity in real-time within the acceptable time delay range"를 요구한다.

**후속 권고 [2차 확인: ITU 권고 페이지·요약·목차]**

| 권고 | 제목 | 판/상태 | 설계 관련성 |
|---|---|---|---|
| Y.3091 (12/2023) | Digital twin network – Capability levels and evaluation methods | In force ([페이지](https://www.itu.int/rec/T-REC-Y.3091-202312-I)) | 6개 평가 차원: A Data service, B Digital twin modelling, C Interactive mapping, D Intelligence, E User experience, F Trustworthiness ([목차](https://www.itu.int/dms_pubrec/itu-t/rec/y/T-REC-Y.3091-202312-I!!TOC-HTM-E.htm)). 성숙도 자가평가 틀로 쓸 수 있다 |
| Y.3092 (09/2024) | Digital twin for management and orchestration in IMT-2020 networks and beyond | In force ([페이지](https://www.itu.int/rec/T-REC-Y.3092)) | NDT의 요구사항, 프레임워크, 인터페이스와 데이터 수집 고려사항([요약](https://itu.int/dms_pubrec/itu-t/rec/y/T-REC-Y.3092-202409-I!!SUM-HTM-E.htm)) |
| Y.3093 (08/2025) | Digital twin networks – Framework and functional requirements of the data domain in the network digital twin layer | In force ([페이지](https://www.itu.int/rec/T-REC-Y.3093-202508-I)) | 데이터 수집, 저장, 서비스, 관리 요건과 외부/내부 인터페이스 요건([목차](https://www.itu.int/dms_pubrec/itu-t/rec/y/T-REC-Y.3093-202508-I!!TOC-HTM-E.htm)) |
| Y.3094 (04/2026) | Digital twin networks – General technical requirements of the model domain in the digital twin layer | 2026-04-13 승인, In force ([페이지](https://www.itu.int/rec/T-REC-Y.3094-202604-I)) | 모델 도메인 요건. OMNeT++ 모델은 이 도메인에 해당한다 |

### 1.3 Almasan et al., IEEE Communications Magazine 2022 [원문 확인: arXiv판]

- 서지: P. Almasan 외 15인, "Network Digital Twin: Context, Enabling Technologies, and Opportunities," *IEEE Commun. Mag.* 60(11):22–27, 2022-11. [DOI 10.1109/MCOM.001.2200012](https://doi.org/10.1109/MCOM.001.2200012) (Crossref 대조), 프리프린트 [arXiv:2205.14206](https://arxiv.org/abs/2205.14206).
- 정의: NDT는 "a renovated concept of classical network modeling tools"이며, 목표는 "accurate data-driven network models that can operate in real-time"이다.
- 입출력: 입력은 네트워크 상태 기술(트래픽, 토폴로지, 라우팅, 스케줄링 정책)이고, 출력은 지연, 이용률 등 KPI다.
- 시뮬레이터 관련 사실 (OMNeT++ 직접 관련):
  - DL 기반 모델은 "low execution cost compared to traditional network simulation tools (e.g., OMNet++, ns-3)"라고 쓴다.
  - 실험의 **ground truth**는 "Packet-level network simulator (OMNet++)"다. 입력은 토폴로지, traffic matrix, routing configuration이다.
  - 학습 데이터 100,000샘플(25–50노드)을 OMNeT++로 생성했다. 대형 토폴로지에서 패킷 수준 시뮬레이터는 약 3시간이 걸렸고, RouteNet-E는 약 6.5초가 걸렸다.
  - 토폴로지는 "power-law out-degree algorithm"으로 합성했다. 이 방식은 §4.3의 비판 대상이다.
- 활용 사례: troubleshooting, what-if, planning, anomaly detection, routing optimization.
- 과제: 데이터 수집 비용과 이질적 포맷, 일반화와 확장성, 불확실성.

### 1.4 3GPP: TR 28.915 → TS 28.561 [원문 확인: 3GPP 포털, 스펙 아카이브]

- **TR 28.915** "Study on management aspect of Network Digital Twin": SA5, Rel-19, v19.0.0(2025-01-02 업로드), 2024-12-19부터 변경관리 대상이다. ([포털](https://portal.3gpp.org/desktopmodules/Specifications/SpecificationDetails.aspx?specificationId=4263), [아카이브](https://www.3gpp.org/ftp/Specs/archive/28_series/28.915/))
- **TS 28.561** "Management and orchestration; Management aspects of Network Digital Twins": SA5 TS로, 2025-09-23부터 변경관리 대상이다. Rel-19 최신은 v19.3.0, **Rel-20 최신은 v20.2.0(2026-09-24, SA#113)**이다. ([포털](https://portal.3gpp.org/desktopmodules/Specifications/SpecificationDetails.aspx?specificationId=4384), [v20.2.0 원문](https://www.3gpp.org/ftp/Specs/archive/28_series/28.561/28561-k20.zip))
  - §3.1 정의: "Network Digital Twin (NDT): virtual replica of mobile network or part of one, that captures its attributes, behaviour and interactions". NOTE 2에 따르면 NDT는 simulation/emulation 중 다른 NDT와 협업할 수 있다.
  - §4.1.2: "The implementation of NDT modelling relies on simulation, emulation or other modelling technologies". Simulation은 "uses a mathematical model"이고, Emulation은 실제 SW 구현 등 "realizable component"를 쓰는 것이다. 둘을 결합할 수 있다.
  - §4.4 LCM은 두 수준으로 나뉜다. **NDT function LCM**은 시뮬레이션 능력 자체의 존재와 가용성을 다루고, **NDT job LCM**은 개별 시나리오 실행을 다룬다. 이 분리 덕분에 하나의 function 인스턴스 위에서 여러 job(예: signalling storm, 합성 트래픽)을 독립적으로 실행할 수 있다.
  - §5.1.2.3 동기화: 성능(TS 28.552/28.554), MDT/Trace, 장애(TS 28.111), 구성(TS 28.541/28.622) 데이터를 수집한다. 수집 자체가 혼잡을 일으킬 수 있다고 경고한다. NDT job은 소비자가 제공한 데이터로 만들 수도 있고 물리망에서 수집한 데이터로 만들 수도 있다.
- Rel-20 후속 작업항목(NDT_Ph2 등)의 승인 세부는 1차 출처로 확인하지 못했다(§8).

### 1.5 O-RAN Alliance nGRG [원문 확인: 보고서 표지]

- **RR-2024-07** "Research Report on Digital Twin RAN Use Cases" (Release date 2024.05) ([PDF](https://mediastorage.o-ran.org/ngrg-rr/nGRG%20RS01%20Digital%20Twin%20Use%20Case%20Research%20Report%20v1.0.pdf))
- **RR-2024-09** "Digital Twin RAN: Key Enablers" (Release date 2024.10) ([PDF](https://mediastorage.o-ran.org/ngrg-rr/nGRG-RS01-RS03-Digital%20Twin%20Key%20Enabling%20Technologies%20Research%20Report.pdf))
- 목록: [o-ran.org/research-reports](https://o-ran.org/research-reports). 둘 다 표준이 아닌 "Contributed Research Report"다. 유선/IP NDT 설계에는 참고 수준으로만 쓴다.

### 1.6 표준 간 요소 대응

| 개념 | IRTF -13 | ITU-T Y.3090 | 3GPP TS 28.561 | 본 프로젝트 대응(제안) |
|---|---|---|---|---|
| 데이터 | Data / Data Repository | data domain, unified data repository | 성능, 구성, 장애, Trace 수집 | 토폴로지·구성 SoT와 텔레메트리 저장소 |
| 모델 | Basic + Functional Models | unified data models(basic/functional) | simulation/emulation | INET 기반 OMNeT++ 모델(basic)과 시나리오/분석(functional) |
| 매핑 | Mapping(1:1 수직, 1:N 수평) | real-time interactive mapping | 동기화(§5.1.2.3) | 실 엔티티 ID ↔ 시뮬레이션 모듈 경로 매핑 테이블 |
| 인터페이스 | network-/application-facing, internal | southbound/northbound | NDT MnS producer/consumer | 수집 어댑터(남향), REST API(북향) |
| 관리 | NDT Management | digital twin entity management | NDT function/job LCM | 빌드/모델 버전 관리, run(job) 수명주기 |

---

## 2. 디지털 트윈 분류와 용어

### 2.1 Kritzinger et al. 2018 — Digital Model / Digital Shadow / Digital Twin

- 서지: W. Kritzinger, M. Karner, G. Traar, J. Henjes, W. Sihn, "Digital Twin in manufacturing: A categorical literature review and classification," *IFAC-PapersOnLine* 51(11):1016–1022, 2018. [DOI 10.1016/j.ifacol.2018.08.474](https://doi.org/10.1016/j.ifacol.2018.08.474) (Crossref 대조)
- 정의 원문 [2차 확인: Fuller et al. 2020 직접 인용, [DOI 10.1109/ACCESS.2020.2998358](https://doi.org/10.1109/ACCESS.2020.2998358) / [arXiv:1911.01276](https://arxiv.org/abs/1911.01276)]:
  - **Digital Model**: "a digital representation of an existing or a planned physical object that does not use any form of automated data exchange between the physical object and the digital object". 시뮬레이션 모델을 예로 들며, "all data exchange is done in a manual way"라고 쓴다.
  - **Digital Shadow**: "if there further exists an automated one-way data flow between the state of an existing physical object and a digital object". 물리 상태의 변화는 디지털에 반영되지만 그 역은 아니다.
  - **Digital Twin**: "the data flows between an existing physical object and a digital object are fully integrated into both directions". 디지털 객체가 물리 객체의 "controlling instance" 역할을 할 수 있다.
- 분류 기준은 **데이터 흐름의 자동화 여부와 방향**이다. 실시간성 자체는 기준이 아니다. 저자들은 문헌이 DM과 DS에 집중되어 있고 최고 단계인 DT 문헌은 드물다고 보고한다.

### 2.2 Grieves & Vickers 2017 [원문 확인]

- 서지: M. Grieves, J. Vickers, "Digital Twin: Mitigating Unpredictable, Undesirable Emergent Behavior in Complex Systems," in *Transdisciplinary Perspectives on Complex Systems*, Springer, pp. 85–113. [DOI 10.1007/978-3-319-38756-7_4](https://doi.org/10.1007/978-3-319-38756-7_4). Crossref는 온라인 발행일을 2016-08-17로 기록하고, 서지 관행상으로는 2017로 표기된다.
- 기원: 2002년 미시간대 PLM 발표 "Conceptual Ideal for PLM"이다. 구성 요소는 real space, virtual space, 실→가상 데이터 흐름, 가상→실 정보 흐름, virtual sub-spaces다. 수명주기 전체(creation, production, operation, disposal)에 걸쳐 연결된다.
- 정의:
  - **DT**: "a set of virtual information constructs that fully describes a potential or actual physical manufactured product"
  - **DTP(Prototype)**: 아직 존재하지 않는 원형을 기술한다.
  - **DTI(Instance)**: 특정 물리 개체에 수명 내내 연결되며, 센서 기반 운영 상태를 포함한다.
  - **DTE(Environment)**: DT를 운용하는 다중 도메인 응용 공간이다. 용도는 Predictive와 Interrogative다.
- 네트워크로 옮기면, 설계 중인 망의 모델은 DTP에, 운영 중인 특정 망의 as-built 모델은 DTI에 대응한다.

### 2.3 ISO/IEC 30173:2023 "Digital twin — Concepts and terminology" [2차 확인]

- ISO/IEC JTC 1/SC 41, 1판, 2023-11 발행, 28쪽([ISO 페이지](https://www.iso.org/standard/81442.html)). 다루는 범위는 용어, 시스템 맥락, 수명주기 프로세스, DT 유형, 기능 관점, 이해관계자다.
- 정의 문구로 "digital representation of a target entity with data connections that enable convergence between the physical and digital states at an appropriate rate of synchronization"가 2차 출처([Designing Buildings Wiki](https://www.designingbuildings.co.uk/wiki/Digital_twin))에 인용되어 있다. 원문과는 대조하지 못했다(§8). 이 문구가 맞다면, **데이터 연결과 "적절한 동기화 속도(rate of synchronization)"를 명시해야** DT로 볼 수 있다는 뜻이 된다.

### 2.4 ISO 23247 시리즈 "Automation systems and integration — Digital twin framework for manufacturing" [2차 확인]

- Part 1(Overview and general principles), Part 2(Reference architecture), Part 3(Digital representation of manufacturing elements), Part 4(Information exchange)가 모두 2021-10에 발행됐다([ISO 23247-1](https://www.iso.org/standard/75066.html)).
- Y.3090 §8은 ISO 23247의 4도메인(physical manufacturing, data collection and device control, digital twin representation, user)을 참조 모델로 삼았다고 밝힌다(원문 확인).
- Part 5(digital thread)와 Part 6(digital twin composition)의 발행 상태는 미확인이다(§8).

### 2.5 NIST IR 8356 [원문 확인]

- 최종본 제목은 **"Security and Trust Considerations for Digital Twin Technology"**, 2025-02 발행이다. 2021-04-16 초안 이후 최종본이 나왔다. 저자는 J. Voas, P. Mell, P. Laplante, V. Piroumian이다. [DOI 10.6028/NIST.IR.8356](https://doi.org/10.6028/NIST.IR.8356), [CSRC](https://csrc.nist.gov/pubs/ir/8356/final)
- 초안 시절 제목(Considerations for Digital Twin Technology and Emerging Standards)과 다르므로, 인용할 때 최종본 제목을 써야 한다.
- 정의:
  - 단순화 정의는 "A digital twin is the virtual (i.e., digital) representation of a physical or perceived real-world entity, concept, or notion."이다.
  - Digital Twin Consortium 정의 "synchronized at a specified frequency and fidelity"를 함께 소개한다.
  - "digital twin definition"(기계 판독 가능한 유형 명세)과 instance를 구분한다.
  - 기존 M&S 대비 진보는 "real-time monitoring of entities while dynamically updating their digital twins"라고 본다.
- 새로운 보안 과제 5가지(§7.1): 대규모 계측, 측정의 중앙집중, 시각화, **원격 제어**, 보편적 접근과 제어를 허용하는 정의 표준.
- 신뢰 고려사항 14가지(§8): 정확도(accuracy), 시험 가능성(testing), 기능적 동등성, 계측과 모니터링 등.

### 2.6 OMNeT++ 모델은 어디에 분류되는가

아래 표는 위 정의를 이 프로젝트에 적용한 **해석**이다. 각 판단의 근거는 열에 적었다.

| 운용 형태 | 물리→디지털 | 디지털→물리 | Kritzinger | Grieves | IRTF -13 / Y.3090 관점 |
|---|---|---|---|---|---|
| (A) 계획 단계 망(실망 없음)을 OMNeT++로 모델링 | 해당 없음 | 없음 | **Digital Model**("existing or a planned") | DTP에 해당 | Y.3090 기준으로는 DTN이 아니다(실시간 매핑 없음) |
| (B) **오프라인**: 실망의 구성, 토폴로지, 트래픽 스냅샷을 사람이 export해 NED/ini로 import | 수동 | 수동 | **Digital Model** | as-built DTI의 정적 부분 | IRTF는 "isolated simulation platform" 형태의 NDT를 허용한다(실시간 상호작용은 구성 파라미터). 하지만 시뮬레이터를 "low fidelity, lacking interactive interfaces"인 변형으로 본다. Y.3090은 이를 "network simulation system"으로 분류한다 |
| (C) **온라인 섀도**: 텔레메트리(gNMI/YANG-Push/IPFIX 등)와 구성을 자동 수집 → 모델 입력과 파라미터를 자동 갱신 → 결과는 사람이 판단해 수동 적용 | 자동 | 수동 | **Digital Shadow** | DTI + Interrogative | Y.3090 southbound 수집 요건(§7.1.4.1)을 충족할 수 있다. §7.2.8 동기화는 허용 지연을 정의해야 충족된다 |
| (D) **온라인 트윈**: (C)에 더해, 트윈에서 검증한 변경을 NETCONF edit-config나 gNMI Set으로 자동 반영(폐루프) | 자동 | 자동 | **Digital Twin** | DTE Predictive + 제어 | Y.3090 outer closed loop. NIST IR 8356의 "remote control" 보안 과제가 적용된다 |

보충 해석:
1. Kritzinger의 기준은 "자동화"이지 "실시간"이 아니다. 따라서 예약 배치 파이프라인으로 스냅샷을 자동 반입하는 것도 물리→디지털 자동화로 볼 수 있다.
2. Y.3090 §7.2.8과 ISO/IEC 30173(2차 확인 문구)은 **허용 지연이나 동기화 속도를 명시할 것**을 추가로 요구한다.
3. 3GPP TS 28.561은 job 단위로 "소비자 제공 데이터 또는 물리망 수집 데이터"로 시뮬레이션을 수행하는 방식을 정식 운용 형태로 인정한다. 따라서 "스냅샷 기반 job" 방식의 OMNeT++ 실행도 NDT 운용 형태로 정당화할 수 있다.

---

## 3. 시뮬레이션 신뢰성, V&V, 출력 분석

### 3.1 Pawlikowski, Jeong & Lee 2002 — "credibility crisis" [원문 확인]

- 서지: K. Pawlikowski, H.-D. J. Jeong, J.-S. R. Lee, "On credibility of simulation studies of telecommunication networks," *IEEE Commun. Mag.* 40(1):132–139, 2002. [DOI 10.1109/35.978060](https://doi.org/10.1109/35.978060) (Crossref 대조). 저자 공개본은 [PDF](https://akaroa.canterbury.ac.nz/pdf/PJL2002.pdf).
- 조사 대상: 총 2246편. INFOCOM 1992–98(1192편), IEEE Trans. Commun. 1996–98(657편), IEEE/ACM ToN 1996–98(223편), Performance Evaluation 1996–98(174편).
- 조사 결과:
  - 확률적 이산사건 시뮬레이션은 연구 결과의 51% 이상에 쓰였다.
  - 출력의 확률적 성격을 무시한 "don't care" 논문은 평균 약 76.45%였다.
  - 약 52%는 terminating인지 steady-state인지조차 밝히지 않았다.
- 두 가지 필요조건으로 (1) 적절한 PRNG와 (2) 적절한 출력 분석을 든다.
- 함의하는 체크리스트:
  - 사용한 **PRNG**를 명시한다. 검증된 장주기 생성기를 쓴다. 병렬·분산 실행 시 서브스트림 상관에 주의한다. 주기 L의 PRNG는 한 시뮬레이션에서 약 8·L^(1/3)개 이하만 쓴다(2차원 균일성 기준).
  - **시뮬레이션 유형**(terminating 또는 steady-state)을 명시한다. terminating이면 time horizon을 명시한다.
  - **출력 분석 방법**과 **최종 통계 오차**(신뢰구간, 상대오차)를 보고한다.
  - steady-state라면 **warm-up 구간을 제거**한다.
  - 가능하면 **sequential** 방식으로 실행해 목표 상대오차에 도달하면 멈춘다.
  - 예비 연구라도 서로 다른 난수원으로 최소 2회 실행한다(Knuth 인용).

### 3.2 Kurkowski, Camp & Colagrosso 2005 — MANET "incredibles" [원문 확인]

- 서지: S. Kurkowski, T. Camp, M. Colagrosso, "MANET simulation studies: the incredibles," *ACM SIGMOBILE MC2R* 9(4):50–61, 2005. [DOI 10.1145/1096166.1096174](https://doi.org/10.1145/1096166.1096174) (Crossref 대조). [PDF 사본](https://www.cs.auckland.ac.nz/courses/compsci742s2c/resources/p50-kurkowski.pdf)
- 신뢰성의 4요건: **Repeatable, Unbiased, Rigorous, Statistically sound**.
- MobiHoc 2000–2005 정규논문 151편 조사 결과:

| 항목 | 해당 논문 / 모수 | 비율 |
|---|---|---|
| 시뮬레이션 사용 | 114/151 | 75.5% |
| 코드 공개를 명시 | 0/114 | 0% |
| 시뮬레이터를 명시 | 80/114 | 70.2% |
| 공개 시뮬레이터의 버전을 명시 | 7/58 | 12.1% |
| OS를 명시 | 3/114 | 2.6% |
| 초기 편향을 다룸 | 8/114 | 7.0% |
| 시뮬레이션 유형을 다룸 | 48/114 | 42.1% |
| PRNG를 다룸 | 0/114 | 0% |
| 실행 횟수를 명시 | 39/109 | 35.8% |

- 함의하는 체크리스트:
  - 시뮬레이터와 **버전**, **OS**, 모든 변수 설정, 코드와 구성 파일을 공개한다(repeatable).
  - 초기화 편향과 난수 문제를 다루고 **다양한 시나리오**를 쓴다. 단일 시나리오는 한계를 증명할 때만 쓴다(unbiased).
  - 시나리오가 연구 대상을 실제로 자극하는지 확인한다(rigorous). 예를 들어 평균 홉 수가 2 미만이면 라우팅이 아니라 이웃 통신만 시험하는 셈이다.
  - 초기 편향 처리, 반복 실행, **신뢰수준** 제시, 통계 가정 명시(statistically sound).

### 3.3 Sargent 2013 — 시뮬레이션 모델의 V&V

- 서지: R. G. Sargent, "Verification and validation of simulation models," *Journal of Simulation* 7(1):12–24, 2013. [DOI 10.1057/jos.2012.20](https://doi.org/10.1057/jos.2012.20) (Crossref 대조). JOS 원문은 접근이 차단되어, 동일 저자의 동일 주제 튜토리얼인 [WSC 2011 판](https://www.informs-sim.org/wsc11papers/016.pdf)에서 내용을 확인했다 [원문 확인: WSC 2011].
- Verification은 "ensuring that the computer program of the computerized model and its implementation are correct"다.
- 타당성 결정 방식은 네 가지다: 개발팀 자체 결정, 사용자 참여, **IV&V**(독립 제3자), scoring model.
- 타당성 유형은 conceptual model validity, computerized model verification, operational validity, data validity다.
- 검증 기법: Animation, Comparison to Other Models, Degenerate Tests, Event Validity, Extreme Condition Tests, Face Validity, Historical Data Validation, Historical Methods, Internal Validity(반복 실행으로 확률적 변동 확인), Multistage Validation, Operational Graphics, Parameter Variability–Sensitivity Analysis, Predictive Validation, Traces, Turing Tests.
- 최소 8단계 권고 절차(이 자체가 체크리스트다):
  1. 개발 전에 검증 접근법과 최소 기법 집합을 합의한다.
  2. 출력 변수의 요구 정확도를 사전에 명시한다.
  3. 기저 가정과 이론을 검정한다.
  4. 각 반복마다 개념 모델에 face validity를 수행한다.
  5. 각 반복마다 전산 모델의 거동을 탐색한다.
  6. 최소한 마지막 반복에서는 실제 시스템 데이터와 비교한다.
  7. 검증 문서를 작성한다.
  8. 장기 사용 모델은 **주기적 재검증 일정**을 수립한다.

### 3.4 Law, Welch 방법, 독립 반복과 batch means 비교

- **Law, *Simulation Modeling and Analysis*, 6th ed., McGraw-Hill, 2024** (ISBN 978-1-264-26824-5). 6판이 최신판이라는 사실은 저자 본인의 [WSC 2023 튜토리얼](https://www.informs-sim.org/wsc23papers/124.pdf) 참고문헌("Law, A. M. 2024. Simulation Modeling and Analysis, 6th ed.")과 출판 유통 정보로 확인했다 [2차 확인].
- Law WSC 2023 튜토리얼 [원문 확인]:
  - 분석 설계는 terminating과 non-terminating(steady-state)에 따라 달라진다.
  - terminating은 n회 **독립 반복**과 t-분포 신뢰구간으로 분석한다.
  - steady-state는 **replication/deletion** 방식으로 분석한다. warm-up l을 정해 각 반복에서 앞부분 l개 관측을 버리고 반복 평균으로 신뢰구간을 낸다.
  - warm-up l을 정하는 "simplest and most general technique"는 **Welch(1983)의 그래프 기법**이다. 단일 실행으로는 l을 정하기 어려우므로 여러 반복을 파일럿으로 실행한다.
  - 반복 방식은 멀티코어나 클라우드에서 병렬 실행하기 쉽다.
- **Welch's method** 원전은 P. D. Welch, "The statistical analysis of simulation results," in S. S. Lavenberg (ed.), *Computer Performance Modeling Handbook*, Academic Press, 1983이다. DOI는 없다. 여러 반복의 평균 시계열에 이동평균(창 w ≤ m/4)을 적용해 평탄해지는 지점을 truncation point로 고른다. 근거는 Law 2023 튜토리얼과 [Rossetti et al. WSC 2005](https://informs-sim.org/wsc05papers/089.pdf) 참고문헌이며, 쪽수는 출처마다 다르다(§8).
- **Batch means와의 비교**: C. Alexopoulos, D. Goldsman, "To batch or not to batch?" *ACM TOMACS* 14(1):76–114, 2004. [DOI 10.1145/974734.974738](https://doi.org/10.1145/974734.974738) (Crossref 대조) [메타데이터 확인]. batch means는 긴 단일 실행을 배치로 나누어 분산을 추정하므로 warm-up은 한 번만 버리면 된다. 대신 배치 간 상관 문제를 감수해야 한다. 독립 반복은 독립성이 보장되지만 반복마다 warm-up을 버려야 한다. Law 2023은 오늘날 계산 자원에서는 이 비용이 대부분 문제가 되지 않는다고 본다.
- 함의하는 체크리스트:
  - 각 지표가 terminating 지표인지 steady-state 지표인지 분류한다.
  - steady-state 지표는 Welch 플롯으로 warm-up을 정하고 근거 그림을 보존한다.
  - 기본은 독립 반복(서로 다른 seed set)으로 하고, batch means를 쓸 경우 그 사유와 배치 크기 결정 근거를 기록한다.
  - 신뢰수준과 반폭(또는 상대오차)을 보고한다.

### 3.5 Handigol et al. CoNEXT 2012 — 재현 가능한 네트워크 실험 [원문 확인]

- 서지: N. Handigol, B. Heller, V. Jeyakumar, B. Lantz, N. McKeown, "Reproducible network experiments using container-based emulation," *CoNEXT 2012*, pp. 253–264. [DOI 10.1145/2413176.2413206](https://doi.org/10.1145/2413176.2413206) (Crossref 대조), [저자 PDF](http://tiny-tera.stanford.edu/~nickm/papers/p253.pdf)
- 이상: "all research papers would be runnable". Mininet-HiFi로 DCTCP, Hedera, 버퍼 사이징 결과를 재현했다. Stanford CS244 수업에서 학생 37명이 출판된 논문 13편을 재현했다.
- 플랫폼 요건: Functional realism, Timing realism("should detect when timing realism is violated"), Traffic realism, Topology flexibility, Easy replication, Low cost.
- 함의하는 체크리스트:
  - 입력 데이터부터 그림까지 **단일 스크립트**로 재현한다.
  - 공개 VM이나 컨테이너 이미지를 제공한다.
  - 각 그림에서 재현 지침으로 링크한다.
  - 실행 중 **충실도(fidelity) 위반을 모니터링**하고 기록한다. 이 원칙은 트윈의 동기화 지연 감시에 그대로 적용할 수 있다.

### 3.6 ACM Artifact Review and Badging [2차 확인]

- 현행판은 **Version 1.1(2020-08)**이다([ACM 현행 정책 URL](https://www.acm.org/publications/policies/artifact-review-and-badging-current); ACM 페이지는 이번 조사에서 직접 열지 못했다). ACM은 NISO 용어와 맞추기 위해 "reproduced"와 "replicated"의 정의를 맞바꿨다([ACM badging-terms](https://www.acm.org/publications/badging-terms)).
- 배지 정의는 [ACM SIGIR 배지 페이지](https://sigir.org/general-information/acm-sigir-artifact-badging/)와 [WNS3(ns-3) 2024](https://www.nsnam.org/research/wns3/wns3-2024/artifacts)의 인용으로 확인했다.
  - **Artifacts Available**: 영구 보존 저장소에 공개되어 있다. WNS3는 DOI가 있는 아카이브를 요구하고 개인 웹페이지는 인정하지 않는다.
  - **Artifacts Evaluated – Functional**: "documented, consistent, complete, exercisable"
  - **Artifacts Evaluated – Reusable**: 최소 기능 수준을 크게 넘는다.
  - **Results Reproduced**: 저자의 아티팩트로 타인이 결과를 얻었다.
  - **Results Replicated**: 독립적으로 결과를 얻었다.
- 2차 출처가 전하는 v1.1의 용어: Repeatability = 같은 팀, 같은 설정. Reproducibility = 다른 팀, 같은 설정. Replicability = 다른 팀, 다른 설정. 원문 문구는 미확인이다(§8).
- 함의하는 체크리스트: 아카이브 DOI(예: Zenodo)로 공개하고, 실행 가능한 아티팩트 문서를 갖춰 Functional과 Reusable 수준을 목표로 한다.

### 3.7 통합 신뢰성 체크리스트(설계 요구사항 후보)

| ID | 요구사항 | 근거 |
|---|---|---|
| C1 | 모든 결과에 시뮬레이터/프레임워크 버전, OS, 컴파일 설정, 커밋 해시 기록 | Kurkowski 2005; Handigol 2012 |
| C2 | PRNG 종류와 seed 할당 정책 기록, 반복 간 독립 seed | Pawlikowski 2002; Kurkowski 2005 |
| C3 | 지표별 terminating/steady-state 구분 명시, terminating이면 time horizon 명시 | Pawlikowski 2002; Law 2023 |
| C4 | steady-state 지표는 Welch 플롯으로 warm-up을 정하고 그림 보존 | Welch 1983; Law 2023 |
| C5 | 독립 반복 n과 신뢰구간 또는 상대오차 보고, 가능하면 목표 정밀도 기반 sequential 중단 | Pawlikowski 2002; Law 2023; Alexopoulos & Goldsman 2004 |
| C6 | 개발 전에 요구 정확도와 검증 기법 집합 합의, 검증 문서화 | Sargent 2013 |
| C7 | 실망 데이터와 비교(historical/predictive validation), 주기적 재검증 | Sargent 2013 |
| C8 | 다양한 시나리오, 시나리오가 연구 대상 기능을 실제로 자극하는지 검사 | Kurkowski 2005 |
| C9 | 입력부터 그림까지 단일 명령으로 재현, 컨테이너 제공, fidelity 위반 모니터링 | Handigol 2012 |
| C10 | 아카이브 DOI 공개, ACM Available·Functional·Reusable 수준 문서화 | ACM v1.1 |

---

## 4. 네트워크 토폴로지의 구조적 건전성

### 4.1 계층형 설계(core/distribution/access) — Oppenheimer [2차 확인]

- P. Oppenheimer, *Top-Down Network Design*, 3rd ed., Cisco Press. Cisco Press는 출간일을 2010-08-24, 저작권 연도를 2011로 표기한다([Cisco Press](https://www.ciscopress.com/title/0133434982), [Pearson](https://www.pearson.com/store/en-us/p/top-down-network-design/P200000000521/9781587202834)).
- 5장 "Designing a Network Topology"에 "Classic Three-Layer Hierarchical Model"과 Core, Distribution, Access Layer 절이 있다(목차 기준). 3판은 redundancy, modularity, Cisco SAFE를 다룬다.
- 방법론은 "top-down"이다. 애플리케이션과 사용자 요구에서 출발해 기술 선택으로 내려간다.
- 설계 함의: 캠퍼스나 엔터프라이즈를 참조 토폴로지로 쓸 때는 계층(역할)을 노드 속성으로 명시한다. 그러면 계층 위반(예: access-access 직결)을 정적 규칙으로 검사할 수 있다.

### 4.2 Clos/leaf-spine — Al-Fares et al. 2008, RFC 7938 [원문 확인]

- M. Al-Fares, A. Loukissas, A. Vahdat, "A scalable, commodity data center network architecture," *SIGCOMM 2008*, pp. 63–74. [DOI 10.1145/1402958.1402967](https://doi.org/10.1145/1402958.1402967)
  - k-ary fat-tree(Clos의 특수형)는 k개 pod로 구성되고 **k³/4 호스트**를 지원한다. 48포트 스위치로 27,648 호스트에 전대역을 제공한다.
  - 과가입(oversubscription)은 "the ratio of the worst-case achievable aggregate bandwidth among the end hosts to the total bisection bandwidth"로 정의된다. 1:1은 전대역이고, 통상 설계는 2.5:1에서 8:1이다.
- **RFC 7938** "Use of BGP for Routing in Large-Scale Data Centers"(2016-08, Informational; P. Lapukhov, A. Premji, J. Mitchell Ed.) ([RFC](https://www.rfc-editor.org/rfc/rfc7938))
  - 균일 스위치로 구성한 folded Clos이고, 3-stage와 5-stage를 예로 든다.
  - 계층 명칭은 Tier 1(spine), Tier 2(leaf), Tier 3(ToR)이다.
  - EBGP만 라우팅 프로토콜로 쓴다.
  - ASN 규칙: Private Use ASN 64512–65534를 쓴다. Tier 1은 단일 ASN, 클러스터별 Tier 2는 고유 ASN, Tier 3는 각자 ASN을 가진다.
  - 부하분산은 ECMP로 하고, Tier 3 간 경로 수는 Tier 1 장비 수와 같다.
  - 설계 요건 REQ1–REQ5: 수평 확장, 벤더 간 상호운용, 단순 프로토콜, 장애 영역 최소화, 트래픽 엔지니어링.
- 설계 함의: DC 참조 토폴로지는 (k, stage 수, 과가입비, ASN 계획)을 파라미터로 생성한다. RFC 7938 규칙에서 벗어나면 정적 검사로 거부한다.

### 4.3 차수 기반 랜덤 토폴로지 생성기 비판 [원문 확인]

- L. Li, D. Alderson, W. Willinger, J. Doyle, "A first-principles approach to understanding the internet's router-level topology," *SIGCOMM 2004*, pp. 3–14. [DOI 10.1145/1015467.1015470](https://doi.org/10.1145/1015467.1015470) ([PDF 사본](https://www.cs.princeton.edu/~jrex/teaching/spring2005/reading/li04.pdf))
  - 라우터의 기술적 제약(대역폭과 차수의 trade-off)과 경제적 제약을 반영한 "first-principles" 모델을 제안한다.
  - **같은 차수 분포**를 가진 망들을 비교했다. 설계형 HOT은 1130 Gbps, Abilene 유사 망은 395 Gbps였고, 선호적 연결(PA)은 11.9 Gbps, GRG는 16.4 Gbps였다. 랜덤 생성 망은 HOT보다 약 100배 나빴다.
  - 결론: 설계형 고성능 토폴로지는 확률적으로는 "extremely rare"하다. 차수 기반 확률 구성은 "more likely, but poor-performing topologies"를 낳는다.
- J. C. Doyle et al., "The 'robust yet fragile' nature of the Internet," *PNAS* 102(41):14497–14502, 2005. [DOI 10.1073/pnas.0501426102](https://doi.org/10.1073/pnas.0501426102) [초록 확인]
  - 같은 시스템(인터넷)을 두고 scale-free 모델링과 HOT(highly optimized tolerance) 모델링이 정반대 결론을 낸다.
  - 실제 기술에 대한 이해와 측정으로 이 차이를 "resolved unambiguously"할 수 있다고 주장한다.
- 설계 함의:
  - "현실적" 토폴로지라고 주장하려면 차수 분포 일치만으로는 근거가 되지 않는다.
  - 실측이나 운영자 공개 토폴로지(§4.4), 또는 공학적 설계 규칙(§4.1, §4.2, §4.5)을 근거로 써야 한다.
  - Almasan 2022가 데이터셋을 power-law out-degree로 합성한 점은 ML-NDT 문헌을 인용할 때 한계로 명시한다.

### 4.4 Internet Topology Zoo — Knight et al. 2011 [원문 확인]

- S. Knight, H. X. Nguyen, N. Falkner, R. Bowden, M. Roughan, "The Internet Topology Zoo," *IEEE JSAC* 29(9):1765–1775, 2011. [DOI 10.1109/JSAC.2011.111002](https://doi.org/10.1109/JSAC.2011.111002) ([저자 PDF](https://matthewroughan.netlify.app/papers/jsac_2011b.pdf), 사이트 www.topology-zoo.org)
  - 운영자가 공개한 지도를 수작업으로 전사했다(yEd 사용, **GML** 포맷). traceroute 추론의 오류를 피하려는 목적이다.
  - 논문 시점 기준 200개가 넘는 망을 수집했고, 140개 이상 망의 PoP 수준 분석에서 "a wide range of network designs not conforming as a whole to any obvious model"을 확인했다.
- 설계 함의:
  - WAN/ISP 시나리오의 입력 토폴로지로 쓸 수 있다. 다만 **PoP 수준**이고 링크 용량과 라우팅 정책이 없는 경우가 많으므로, 보완한 값은 출처와 가정으로 문서화한다.
  - 이번 조사 시점에 사이트 접속이 거부되어(ECONNREFUSED) 현재 배포 상태는 확인하지 못했다(§8).

### 4.5 OT/ICS 분할 — IEC 62443-3-2, ISA-95/Purdue, NIST SP 800-82

- **IEC 62443-3-2:2020** "Security for industrial automation and control systems – Part 3-2: Security risk assessment for system design": 1.0판, 2020-06-24, TC 65, stability date 2027([IEC Webstore](https://webstore.iec.ch/en/publication/30727)) [원문 확인: 웹스토어 범위 기술].
  - 범위: SUC(system under consideration)를 정의하고, SUC를 **zones and conduits**로 분할하고, zone과 conduit별로 위험을 평가하고, **목표 보안 수준 SL-T**를 설정하고, 요구사항을 문서화한다.
- **ISA-95 = IEC 62264**: IEC 62264-1:2013(2판) "Enterprise-control system integration – Part 1: Models and terminology"([IEC Webstore](https://webstore.iec.ch/en/publication/6675)). Level 3(제조운영)과 Level 4(기업) 사이의 인터페이스를 다룬다. NIST SP 800-82r3는 "ISA-95 levels [IEC62264]"로 둘을 동일시한다.
- **Purdue 모델**: NIST SP 800-82r3가 인용하는 원전은 T. J. Williams, *A Reference Model for Computer Integrated Manufacturing (CIM)*, ISA, 1989다.
- **NIST SP 800-82 Rev. 3** "Guide to Operational Technology (OT) Security": 2023-09(최종 2023-09-28)에 발행되어 Rev. 2를 대체했다. [DOI 10.6028/NIST.SP.800-82r3](https://doi.org/10.6028/NIST.SP.800-82r3) [원문 확인]
  - §5.2.3.1: 관리 권한, 신뢰 수준, 기능 중요도, 데이터 흐름, 위치 등을 기준으로 IT/OT 장치를 특성화, 분할, 격리한다. Purdue 모델, ISA-95, IIoT 3-tier를 분할 조직 모델로 쓸 수 있다. 분할 경계에 DMZ를 둔다.
  - 방화벽 규칙은 "only permit connections between adjacent levels, tiers, or zones"로 정한다. 예를 들어 Level 4가 Level 2/1/0과 직접 통신하지 못하게 막는다. outbound 규칙도 inbound만큼 엄격하게 한다. 단방향 게이트웨이(data diode)도 대안이다.
  - 후속: **SP 800-82 Rev. 4 Initial Public Draft**가 2026-09-21에 공개됐고 의견 마감은 2026-11-30이다. CSF 2.0 정렬, zero trust 등이 바뀌었다([CSRC](https://csrc.nist.gov/pubs/sp/800/82/r4/ipd)). 아직 초안이므로 규범 근거는 Rev. 3로 한다.
- 설계 함의:
  - OT 시나리오의 토폴로지 스키마에 `zone`, `conduit`, `purdue_level`, `SL-T` 속성을 둔다.
  - "인접 레벨 간 conduit만 허용"과 "Level 4→Level ≤2 직접 경로 금지"를 토폴로지 정적 검증 규칙으로 구현한다.

### 4.6 주소·번호 체계 [원문 확인: RFC Editor 메타데이터·본문]

| 용도 | 규격 | 상태/갱신 | 값 |
|---|---|---|---|
| 사설 IPv4 | [RFC 1918](https://www.rfc-editor.org/rfc/rfc1918) (1996-02, BCP) | RFC 6761이 갱신 | 10/8, 172.16/12, 192.168/16 |
| 문서용 IPv4 | [RFC 5737](https://www.rfc-editor.org/rfc/rfc5737) (2010-01, Informational) | — | 192.0.2.0/24, 198.51.100.0/24, 203.0.113.0/24 (TEST-NET-1/2/3) |
| 문서용 IPv6 | [RFC 3849](https://www.rfc-editor.org/rfc/rfc3849) (2004-07) | **[RFC 9637](https://www.rfc-editor.org/rfc/rfc9637)(2024-08)이 갱신** | 2001:db8::/32 + **3fff::/20**(RFC 9637) |
| 특수목적 주소 레지스트리 | [RFC 6890](https://www.rfc-editor.org/rfc/rfc6890) (2013-04, BCP 153) | [RFC 8190](https://www.rfc-editor.org/rfc/rfc8190)이 갱신 | IANA 특수목적 IPv4/IPv6 레지스트리 정의 |
| 공유 주소(CGN) | [RFC 6598](https://www.rfc-editor.org/rfc/rfc6598) (2012-04, BCP) | — | 100.64.0.0/10 |
| 문서용 ASN | [RFC 5398](https://www.rfc-editor.org/rfc/rfc5398) (2008-12) | — | 64496–64511, 65536–65551 |
| 사설 ASN | [RFC 6996](https://www.rfc-editor.org/rfc/rfc6996) (2013-07, BCP) | — | 64512–65534, 4200000000–4294967294 |

- 설계 함의:
  - 공개 산출물(논문, 문서, 예제)에는 RFC 5737, 3849/9637, 5398 범위만 쓴다. 실망을 미러링하는 내부 트윈은 실제 주소를 쓰되 외부로 공개하지 않는다.
  - 생성기는 RFC 6890 레지스트리와 충돌하는지 검사한다.

### 4.7 RFC 8345/8346 — 토폴로지 SoT 스키마 [원문 확인]

- [RFC 8345](https://www.rfc-editor.org/rfc/rfc8345) "A YANG Data Model for Network Topologies"(2018-03, Proposed Standard):
  - `ietf-network` 모듈이 network와 node를, `ietf-network-topology` 모듈이 link와 termination point를 정의한다.
  - `supporting-network/node/link/termination-point`로 계층(underlay/overlay) 관계를 표현한다.
  - `network-types`를 확장(augment)해 기술별 모델을 만든다.
  - 링크는 단방향 point-to-point다.
  - NMDA와 호환된다. 발견된 데이터는 origin "learned", 구성된 데이터는 "intended"로 구분한다.
- [RFC 8346](https://www.rfc-editor.org/rfc/rfc8346) "A YANG Data Model for Layer 3 Topologies"(2018-03)와 [RFC 8944](https://www.rfc-editor.org/rfc/rfc8944) "…Layer 2 Network Topologies"(2020-11)가 RFC 8345를 확장한다. IRTF NDT 초안도 토폴로지 데이터 근거로 이 RFC들을 인용한다.
- 설계 함의:
  - 토폴로지 원천(source of truth)을 RFC 8345/8346/8944 인스턴스 데이터로 정의하고, OMNeT++ NED/ini는 여기서 **단방향 생성**한다.
  - 같은 스키마를 실망 수집(learned)과 설계 의도(intended)에 함께 쓰면, 매핑과 drift 비교를 NMDA 방식으로 할 수 있다.
  - OT zone, Purdue level, Clos tier 같은 속성은 별도 YANG augment로 정의한다.

---

## 5. 연구용 시뮬레이션 툴체인의 소프트웨어 공급망

| 항목 | 현행 버전/상태 (2026-11-04 기준) | 핵심 내용 | 출처 |
|---|---|---|---|
| **SLSA** | **v1.2**. 2025-11-24 발표, v1.1과 하위호환 | Build Track L0–L3: L1 provenance 존재, L2 hosted 빌드 플랫폼의 서명된 provenance, L3 hardened builds(실행 간 격리, 서명 비밀 보호). v1.2에서 **Source Track**(L1 Version controlled, L2 History & Provenance, L3 Continuous technical controls, L4 Two-party review) 신설 | [spec](https://slsa.dev/spec/v1.2/), [발표](https://slsa.dev/blog/2025/11/announce-slsa-v1.2), [Build](https://slsa.dev/spec/v1.2/build-track-basics), [Source](https://slsa.dev/spec/v1.2/source-requirements) |
| **NIST SP 800-218 (SSDF)** | 최종본은 **SSDF v1.1**(2022-02-03). **SP 800-218 Rev. 1 = SSDF v1.2는 Initial Public Draft**(2025-12-17, 의견 마감 2026-01-30). 최종본 발행은 미확인 | 보안 SW 개발 실천 프레임워크 | [v1.1](https://doi.org/10.6028/NIST.SP.800-218), [r1 ipd](https://csrc.nist.gov/pubs/sp/800/218/r1/ipd) |
| **NIST SP 800-161 Rev. 1** | **Update 1** 최종(2024-11-01), 2022-05 Rev. 1을 대체 | 조직 수준 사이버 공급망 위험관리(C-SCRM) | [DOI 10.6028/NIST.SP.800-161r1-upd1](https://doi.org/10.6028/NIST.SP.800-161r1-upd1) |
| **SPDX** | ISO/IEC 5962:2021 = **SPDX 2.2.1**(2021-08). 최신 정식판 **3.0.1**(2024-12-17 패치), 3.0은 2024-04. v3.1-RC1 공개(연도 미표기) | 3.0에서 profile 체계 도입(Security, Build, Dataset, AI 등) | [spdx.dev 사양](https://spdx.dev/use/specifications/), [개요/연표](https://spdx.dev/about/overview/), [GitHub releases](https://github.com/spdx/spdx-spec/releases) |
| **CycloneDX / ECMA-424** | **ECMA-424 2판(2025-12) = CycloneDX v1.7**. 1판 2024-06은 보관본. ISO/IEC DIS 27055로도 진행 중 | 소프트웨어·하드웨어 BOM, 서비스, 의존성, 취약점, 암호 자산, ML 모델, attestation | [Ecma](https://ecma-international.org/publications-and-standards/standards/ecma-424/) |
| **NTIA SBOM Minimum Elements** | 2021-07-12 | 데이터 필드 7개: Supplier, Component Name, Version, Other Unique Identifiers, Dependency Relationship, Author of SBOM Data, Timestamp. 자동화 포맷: SPDX, CycloneDX, SWID. 실천: Frequency, Depth, Known Unknowns, Distribution and Delivery, Access Control, Accommodation of Mistakes | [NTIA](https://www.ntia.gov/report/2021/minimum-elements-software-bill-materials-sbom), [PDF](https://www.ntia.doc.gov/files/ntia/publications/sbom_minimum_elements_report.pdf) [원문 확인] |
| **CISA 2025 SBOM Minimum Elements** | **의견수렴 초안**(2025-08-22 공개, 의견 마감 2025-10-03). CISA 페이지 기준 최종본 미확인 | 2차 출처에 따르면 component hash, license, tool name, generation context 필드 추가 | [CISA](https://www.cisa.gov/resources-tools/resources/2025-minimum-elements-software-bill-materials-sbom) |
| **Reproducible Builds** | 정의 문서 | "A build is reproducible if given the same source code, build environment and build instructions, any party can recreate bit-by-bit identical copies of all specified artifacts." 빌드 환경(의존성 버전, 플래그, 로캘 등)은 최소화를 권고한다 | [정의](https://reproducible-builds.org/docs/definition/) [원문 확인] |
| **OpenSSF Scorecard** | 현행 사이트 기준 18개 검사 | 예: Binary-Artifacts, Branch-Protection, Pinned-Dependencies, Signed-Releases, Token-Permissions, Vulnerabilities, SAST, Fuzzing. 검사별 0–10점을 위험도로 가중해 종합 | [scorecard.dev](https://scorecard.dev/) |
| **Sigstore** | OpenSSF/Linux Foundation 프로젝트 | Cosign(서명), Fulcio(OIDC 기반 단기 인증서 CA), Rekor(append-only 투명성 로그). 키 없는(keyless) 서명 | [docs](https://docs.sigstore.dev/about/overview/) |

**EU Cyber Resilience Act — Regulation (EU) 2024/2847** [원문 확인: 집행위원회 페이지]
- 2024-12-10 발효. 보고 의무는 **2026-09-11**부터, 주요 의무는 **2027-12-11**부터 적용된다([EC CRA](https://digital-strategy.ec.europa.eu/en/policies/cyber-resilience-act); [EUR-Lex](https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX%3A32024R2847)).
- 집행위원회 FOSS 페이지([CRA open source](https://digital-strategy.ec.europa.eu/en/policies/cra-open-source)) 내용:
  - "only free and open-source software that is made available on the market"만 적용 대상이다.
  - 제조자가 수익화하지 않는 FOSS 제공은 "should not be considered to be a commercial activity"다.
  - 자기 책임이 아닌 FOSS에 코드를 기여하는 개발자에게는 적용되지 않는다.
  - open-source software steward에게는 경량 체계가 적용된다(제24조, 과징금 면제 제64조(10)).
- **연구용 소프트웨어에 대한 명시적 언급은 확인하지 못했다.** 비상업·비수익화 연구 툴체인을 공개하는 것은 위 FOSS 원칙상 적용 대상이 아닐 가능성이 높다. 다만 이는 해석이며 확정이 아니다(§8). 상용 서비스나 유상 지원으로 전환하면 재검토해야 한다.

---

## 6. 운영: 데이터 수집과 트윈 동기화

### 6.1 프로토콜과 NDT 인터페이스 대응

| 기술 | 규격·상태 [원문 확인] | 데이터/기능 | IRTF -13 대응 | Y.3090 대응 | 동기화 특성 |
|---|---|---|---|---|---|
| **Network Telemetry Framework** | [RFC 9232](https://www.rfc-editor.org/rfc/rfc9232) (2022-05, Informational) | 데이터 원천을 4모듈로 분류: management plane, control plane, forwarding plane, external data. 각 모듈은 data configuration & subscription, encoding & export, generation & processing, query·analysis·storage 컴포넌트로 구성. telemetry를 "an extension of OAM"으로 규정 | network-facing 입력을 설계할 때 분류 틀. 초안이 직접 인용 | southbound 수집 요건(§7.1.1, §7.1.4.1)을 구체화하는 틀 | push/streaming 중심 |
| **NETCONF** | [RFC 6241](https://www.rfc-editor.org/rfc/rfc6241) (2011-06, PS). [RFC 8526](https://www.rfc-editor.org/rfc/rfc8526)이 NMDA 확장으로 갱신 | 구성·상태 조회(get, get-config), 구성 변경(edit-config) | **network-facing 인터페이스 후보**(초안 명시). 조회는 Data Repository 입력, edit-config는 역방향 제어 | southbound 수집과 "delivering control signalling and configuration changes" | 폴링/온디맨드 |
| **RESTCONF** | [RFC 8040](https://www.rfc-editor.org/rfc/rfc8040) (2017-02, PS). [RFC 8527](https://www.rfc-editor.org/rfc/rfc8527)이 NMDA 확장 | HTTP로 YANG 데이터스토어 접근 | 장비 쪽은 network-facing. 트윈이 자기 YANG 데이터를 REST로 노출하면 application-facing(REST 후보)이 된다(해석) | northbound RESTful 권고(§7.1.4.2)와 부합 | 요청/응답 |
| **YANG 1.1** (+NMDA) | [RFC 7950](https://www.rfc-editor.org/rfc/rfc7950) (2016-08, PS); [RFC 8342](https://www.rfc-editor.org/rfc/rfc8342) NMDA(2018-03) | 데이터 모델링 언어. NMDA로 intended와 operational을 구분 | Data Repository와 Basic Model 스키마 | "Unified data models"(§7.1.3)의 표현 수단 | 해당 없음(스키마) |
| **YANG-Push** | [RFC 8639](https://www.rfc-editor.org/rfc/rfc8639), [RFC 8641](https://www.rfc-editor.org/rfc/rfc8641) (2019-09, PS). 전송: [RFC 8640](https://www.rfc-editor.org/rfc/rfc8640)(NETCONF), [RFC 8650](https://www.rfc-editor.org/rfc/rfc8650)(RESTCONF) | 데이터스토어 구독. periodic 또는 on-change(YANG Patch), dampening period, sync-on-start, dynamic과 configured 구독 | network-facing 스트리밍 입력. 초안이 직접 인용 | "subscription collection"(§7.1.4.1) | 주기형/변경형. dampening으로 갱신 폭주 억제 |
| **IPFIX** | [RFC 7011](https://www.rfc-editor.org/rfc/rfc7011) (2013-09, **Internet Standard**, RFC 5101 대체); 정보모델 [RFC 7012](https://www.rfc-editor.org/rfc/rfc7012) | 템플릿 기반 플로 레코드 내보내기 | Data Repository의 트래픽 입력(traffic matrix 추정). 초안이 직접 인용 | data-plane/user-plane 데이터 수집(§7.1.2, §7.1.4.1) | 내보내기 주기에 따른 준실시간 |
| **gNMI** | [OpenConfig gNMI Specification](https://github.com/openconfig/reference/blob/master/rpc/gnmi/gnmi-specification.md) **v0.10.0(2023-05-25)**. IETF 표준이 아닌 커뮤니티 사양 | Capabilities, Get, Set, Subscribe. Subscribe 모드는 ONCE, POLL, STREAM(SAMPLE, ON_CHANGE, TARGET_DEFINED). gRPC, TLS 필수, mTLS. 인코딩 JSON, JSON_IETF, PROTO 등 | network-facing(초안은 언급하지 않음). RFC 9232는 management/control plane 프로토콜로 열거 | southbound 스트리밍 수집. Set은 제어 전달 | 샘플 간격 또는 변경 기반 |
| **sFlow** | [sFlow Version 5](https://sflow.org/sflow_version_5.txt) (sflow.org, P. Phaal & M. Lavine, 2004-07). [RFC 3176](https://www.rfc-editor.org/rfc/rfc3176)은 v4(Informational)이고 sflow.org가 deprecated로 표기 | 패킷 샘플링과 카운터 | 트래픽 추정 입력. RFC 9232는 forwarding plane 수동 측정으로 분류 | 경량 수집(§7.1.1.3) | 샘플링 기반 통계 |
| **Batfish** | Fogel et al., "A General Approach to Network Configuration Analysis," NSDI '15, pp. 469–483 ([USENIX](https://www.usenix.org/conference/nsdi15/technical-sessions/presentation/fogel)). 후속 경험 보고: Brown et al., SIGCOMM 2023, [DOI 10.1145/3603269.3604866](https://doi.org/10.1145/3603269.3604866) | 구성 파일로부터 데이터플레인을 "faithfully deriving and then analyzing"하고, what-if 질의를 지원. 두 대학망에서 오구성을 발견 | **Functional Model**(구성 검증·진단)이자 매핑 검증 도구(해석) | inner closed loop의 "full emulation and verification … before they are distributed to the physical network"(§8) | 스냅샷 기반(구성 변경 시) |

### 6.2 이 프로젝트에 대입한 데이터 흐름(해석)

```
[Physical network]
   │  (network-facing / southbound)
   │  NETCONF·RESTCONF get-config ──► 구성 스냅샷 ──► Batfish(데이터플레인 도출, 검증)
   │  gNMI Subscribe / YANG-Push ───► 상태·카운터 시계열
   │  IPFIX / sFlow ─────────────────► traffic matrix 추정
   ▼
[Data Repository]  RFC 8345/8346 토폴로지 SoT(YANG, NMDA intended/learned) + 시계열 + 스냅샷/rollback(Y.3090 §7.1.2)
   ▼  (internal)
[Service Mapping Models]
   Basic: 토폴로지·장비 모델 → OMNeT++/INET NED/ini 생성
   Functional: what-if, 용량계획, 장애 시나리오 (= 3GPP NDT job)
   ▼  (internal)
[NDT Management]  모델 버전, job 수명주기, 동기화 지연 감시, 검증 기록
   ▼  (application-facing / northbound: REST, intent)
[Applications / 운영자]
   └─(선택) 검증된 변경 ─► NETCONF edit-config / gNMI Set ─► Physical network   ← 이 경로가 있어야 Kritzinger의 "Digital Twin"
```

---

## 7. 설계에 주는 시사점

1. **명명 규칙: "twin"이라는 이름과 성숙도 단계.**
   - Kritzinger 분류상 사람이 스냅샷을 옮겨 넣는 오프라인 OMNeT++ 모델은 **Digital Model**이다([DOI 10.1016/j.ifacol.2018.08.474](https://doi.org/10.1016/j.ifacol.2018.08.474)).
   - "Digital Shadow"라고 부르려면 물리→디지털 수집과 반입을 사람 개입 없이 자동화해야 한다. "Digital Twin"이라고 부르려면 디지털→물리 반영(NETCONF/gNMI Set)까지 자동화해야 한다.
   - 따라서 프로젝트 문서에는 현재 단계(DM/DS/DT)를 명시한다. 대외적으로 "NDT"라는 용어를 쓸 때는 IRTF -13 §4의 "real-time interaction is … a configurable parameter" 조항을 근거로 "실시간 상호작용 off 모드의 NDT"임을 밝힌다.
2. **Y.3090의 4특성을 모듈 경계로 채택한다.** Data(저장소), Model(basic/functional), Mapping(실 엔티티 ID ↔ 시뮬레이션 모듈 경로), Interface(남향 어댑터와 북향 API)를 독립 모듈로 두고, 각 모듈의 요구사항을 Y.3090 §7.1.x 조항에 추적(traceability)한다([Y.3090](https://www.itu.int/rec/T-REC-Y.3090)). 명명 계층이 필요하면 Y.3090의 3계층을 인용한다. IRTF의 3계층은 -03판에만 있다.
3. **단일 원천(SoT)은 RFC 8345/8346/8944 YANG 인스턴스로 둔다.** OMNeT++ NED/ini는 SoT에서 단방향 생성하고 직접 수정하지 않는다. NMDA의 intended/learned 구분을 써서 설계와 실측의 drift를 비교한다(RFC 8345, RFC 8342, Y.3090 "single source of truth").
4. **동기화 속도를 명시적 설계 파라미터로 둔다.** 데이터 종류별 목표 갱신 주기를 Y.3090 §7.1.4.1의 속도 등급(분/10초/초/실시간)에서 고르고, §7.2.8의 "acceptable time delay"를 수치로 정의한다. 모든 run에 입력 스냅샷의 타임스탬프와 출처(provenance)를 기록한다(ISO/IEC 30173의 "rate of synchronization" 문구는 2차 확인).
5. **실행 단위를 3GPP식 function과 job으로 나눈다.** 빌드된 모델과 토폴로지 버전은 "NDT function", 개별 시나리오 실행은 "NDT job"으로 보고 수명주기와 상태를 따로 관리한다. 이렇게 하면 스냅샷 기반 오프라인 실행도 표준 운용 형태로 정당화된다(TS 28.561 §4.4, §5.1.2.3).
6. **결과 보고 최소 메타데이터를 강제한다.** 매 결과에 시뮬레이터와 프레임워크 버전, OS, 커밋, PRNG와 seed 정책, terminating/steady-state 구분, warm-up 처리, 반복 수, 신뢰구간 또는 상대오차를 자동으로 남긴다. Kurkowski 조사에서 PRNG 명시 0%, 코드 공개 0%였던 실패를 구조적으로 막기 위한 장치다(Pawlikowski 2002; Kurkowski 2005).
7. **출력 분석 기본 정책을 정한다.** 기본은 독립 반복과 replication/deletion이다. steady-state 지표는 Welch 플롯으로 warm-up을 정하고 그림을 보존한다. 목표 상대오차에 도달하면 반복을 멈추는 sequential 규칙을 둔다. batch means는 단일 장기 실행이 불가피할 때만 근거를 남기고 쓴다(Law 2024/2023; Welch 1983; Alexopoulos & Goldsman 2004).
8. **V&V 계획을 개발 전에 고정하고, 트윈은 지속적으로 재검증한다.**
   - Sargent의 8단계에 따라 요구 정확도와 검증 기법(degenerate, extreme-condition, traces, historical/predictive validation)을 먼저 합의한다.
   - 트윈의 예측과 실측 텔레메트리의 오차를 지속적으로 감시한다. 임계를 넘으면 재검증 job을 트리거해 Sargent 8단계의 "periodic review"를 자동화한다([Sargent 2013](https://doi.org/10.1057/jos.2012.20)).
   - Handigol의 "fidelity 위반 감지" 원칙을 시뮬레이션 실행 감시에도 적용한다.
9. **참조 토폴로지는 공학 규칙이나 실측으로만 만든다.**
   - 차수 기반 랜덤 생성기(BA/PA 등)는 "현실적"이라는 근거로 쓰지 않는다(Li et al. 2004: 같은 차수 분포에서 약 100배 성능 차; Doyle et al. 2005).
   - 허용하는 원천은 세 가지다. (a) 계층형 3-tier(Oppenheimer), (b) k-ary fat-tree와 RFC 7938 규칙(Tier, private ASN 64512–65534, EBGP, ECMP), (c) Topology Zoo 실토폴로지(PoP 수준이라는 한계와 보완 가정을 문서화).
   - 각 원천마다 위반을 거부하는 정적 검증 규칙을 둔다.
10. **OT 시나리오는 IEC 62443-3-2의 zones/conduits와 Purdue 레벨을 스키마 속성으로 강제한다.** SP 800-82r3의 "인접 레벨/zone 간 연결만 허용"과 "Level 4 → Level 0–2 직접 경로 금지"를 토폴로지 린트 규칙으로 구현한다. Rev. 4는 아직 초안(의견 마감 2026-11-30)이므로 규범 근거는 Rev. 3로 한다.
11. **주소와 ASN 정책을 정한다.** 공개 산출물에는 RFC 5737, RFC 3849+9637(2001:db8::/32, 3fff::/20), RFC 5398 문서용 ASN만 쓴다. 내부 사설 시나리오는 RFC 1918과 RFC 6996을 쓴다. 생성기는 RFC 6890 특수목적 레지스트리와 충돌하는지 검사한다.
12. **툴체인 공급망 기준선을 정한다.**
    - 모든 릴리스에 NTIA 최소 요소를 충족하는 SBOM(SPDX 2.3/3.0.1 또는 CycloneDX 1.7/ECMA-424)을 첨부한다.
    - hosted CI에서 **SLSA Build L2 이상**의 서명된 provenance를 생성한다.
    - Sigstore keyless 서명과 Rekor 기록을 남긴다.
    - Reproducible Builds 정의에 따라 비트 단위 재현성을 목표로 하고, 빌드 환경을 고정한다.
    - OpenSSF Scorecard로 저장소 위생을 추적한다.
    - 개발 실천은 SSDF v1.1을 기준으로 하되, v1.2 초안의 변경을 모니터링한다.
    - 논문 아티팩트는 아카이브 DOI로 공개하고 ACM "Available, Functional, Reusable" 수준을 목표로 한다.
    - 남향 쓰기 경로(edit-config/Set)는 NIST IR 8356이 꼽은 "remote control" 위험에 해당하므로, 기본값을 비활성으로 두고 다단계 승인을 거치게 한다.

---

## 8. 미확인 사항

| 항목 | 상태와 이유 |
|---|---|
| ITU-T Y.3091의 구체적 capability level 정의(L0–L5 여부 등) | 목차만 확인. §7.2 본문 미열람 |
| ISO/IEC 30173:2023의 "digital twin" 정의 원문 | ISO와 SCC 페이지 접근 차단(403). Designing Buildings Wiki 등 2차 출처의 인용 문구만 확인 |
| ISO 23247-5(digital thread)와 -6(composition)의 정식 발행 여부와 연도 | 2차 출처 간 상충(DIS 2025 / 2026판 / FDIS). 1–4부(2021-10)만 확인 |
| ACM Artifact Review and Badging v1.1의 정확한 일자(2020-08-20 vs 08-24)와 repeatability/reproducibility/replicability 정의 원문 | ACM 페이지 접근 차단(403). 2차 출처로만 확인 |
| Welch(1983) 장의 쪽수 | 2차 출처 간 상충(267–329 vs 268–328) |
| Sargent 2013(JOS) 원문의 세부 문구 | 출판사 페이지 403. 동일 저자의 WSC 2011 판으로 내용 확인 |
| Oppenheimer 3판의 대표 ISBN | 판매처별로 9781587202834 / 9781587140013 / 978-0-13-343498-9(eBook)가 혼재 |
| SPDX v3.1-RC1의 공개 연도와 3.1 정식판 발행 여부 | GitHub releases에 연도 미표기(월/일만 표기) |
| ECMA-424 1판(2024-06)이 CycloneDX 1.6에 해당하는지 | Ecma 페이지는 현행 2판 = v1.7만 명시 |
| CISA 2025 SBOM Minimum Elements의 최종본 발행 여부와 확정 필드 | CISA 페이지는 초안으로 표기. 한 2차 기사는 최종화를 시사. 초안 PDF는 403 |
| NIST SSDF v1.2(SP 800-218 Rev. 1) 최종본 발행 여부 | CSRC 문서 이력에 IPD(2025-12-17)만 존재 |
| 3GPP Rel-20 NDT 2단계(NDT_Ph2, TR 28.883) 작업항목의 공식 승인 세부 | 서드파티 미러와 SA5 기고 초안만 확인. TS 28.561 v20.2.0 존재는 포털로 확인 |
| EU CRA의 비상업 연구용 소프트웨어 적용 여부 | 집행위원회 FOSS 페이지에 연구 소프트웨어 언급 없음. "수익화하지 않는 FOSS는 상업 활동이 아님" 원칙에 따른 **해석**일 뿐. EUR-Lex 본문(전문 18 등)은 추출 실패로 미대조 |
| Internet Topology Zoo의 현재 배포 상태(망 수, 포맷, 라이선스) | topology-zoo.org 접속 거부(ECONNREFUSED). 2011 논문 기준 정보만 확인 |
| Doyle et al. 2005(PNAS)의 본문 세부 | 출판사 403. Crossref 초록만 확인 |
| Kritzinger 2018 원문 직접 대조 | Elsevier와 Fraunhofer 페이지 접근 차단. Fuller et al. 2020(IEEE Access)의 직접 인용으로 확인 |
| IEC 62443-3-2의 상세 요구사항(ZCR 등) | 유료 문서. 웹스토어 범위 기술만 확인 |

---

## 9. 참고문헌(인용 순)

**NDT 정의·아키텍처**
- C. Zhou et al., "Network Digital Twin: Concepts and Reference Architecture," draft-irtf-nmrg-network-digital-twin-arch-13, IRTF, 2026-07-01 (work in progress). https://datatracker.ietf.org/doc/draft-irtf-nmrg-network-digital-twin-arch/
- ITU-T Y.3090 (02/2022), "Digital twin network – Requirements and architecture." https://www.itu.int/rec/T-REC-Y.3090
- ITU-T Y.3091 (12/2023); Y.3092 (09/2024); Y.3093 (08/2025); Y.3094 (04/2026). https://www.itu.int/rec/T-REC-Y.3091-202312-I · https://www.itu.int/rec/T-REC-Y.3092 · https://www.itu.int/rec/T-REC-Y.3093-202508-I · https://www.itu.int/rec/T-REC-Y.3094-202604-I
- P. Almasan et al., IEEE Commun. Mag. 60(11):22–27, 2022. https://doi.org/10.1109/MCOM.001.2200012
- 3GPP TR 28.915 v19.0.0; 3GPP TS 28.561 v20.2.0 (2026-09). https://portal.3gpp.org/desktopmodules/Specifications/SpecificationDetails.aspx?specificationId=4263 · https://portal.3gpp.org/desktopmodules/Specifications/SpecificationDetails.aspx?specificationId=4384
- O-RAN nGRG RR-2024-07, RR-2024-09. https://o-ran.org/research-reports

**분류·용어**
- W. Kritzinger et al., IFAC-PapersOnLine 51(11):1016–1022, 2018. https://doi.org/10.1016/j.ifacol.2018.08.474
- A. Fuller, Z. Fan, C. Day, C. Barlow, "Digital Twin: Enabling Technologies, Challenges and Open Research," IEEE Access 8:108952–108971, 2020. https://doi.org/10.1109/ACCESS.2020.2998358
- M. Grieves, J. Vickers, in *Transdisciplinary Perspectives on Complex Systems*, Springer, pp. 85–113. https://doi.org/10.1007/978-3-319-38756-7_4
- ISO/IEC 30173:2023. https://www.iso.org/standard/81442.html
- ISO 23247-1:2021. https://www.iso.org/standard/75066.html
- J. Voas et al., NIST IR 8356, 2025-02. https://doi.org/10.6028/NIST.IR.8356

**신뢰성·V&V·재현성**
- K. Pawlikowski, H.-D. J. Jeong, J.-S. R. Lee, IEEE Commun. Mag. 40(1):132–139, 2002. https://doi.org/10.1109/35.978060
- S. Kurkowski, T. Camp, M. Colagrosso, ACM SIGMOBILE MC2R 9(4):50–61, 2005. https://doi.org/10.1145/1096166.1096174
- R. G. Sargent, J. of Simulation 7(1):12–24, 2013. https://doi.org/10.1057/jos.2012.20 (내용 확인: WSC 2011 https://www.informs-sim.org/wsc11papers/016.pdf)
- A. M. Law, *Simulation Modeling and Analysis*, 6th ed., McGraw-Hill, 2024 (ISBN 978-1-264-26824-5); A. M. Law, WSC 2023 tutorial. https://www.informs-sim.org/wsc23papers/124.pdf
- P. D. Welch, "The statistical analysis of simulation results," in *Computer Performance Modeling Handbook*, Academic Press, 1983 (DOI 없음).
- C. Alexopoulos, D. Goldsman, ACM TOMACS 14(1):76–114, 2004. https://doi.org/10.1145/974734.974738
- N. Handigol et al., CoNEXT 2012, pp. 253–264. https://doi.org/10.1145/2413176.2413206
- ACM, Artifact Review and Badging v1.1. https://www.acm.org/publications/policies/artifact-review-and-badging-current

**토폴로지·주소**
- P. Oppenheimer, *Top-Down Network Design*, 3rd ed., Cisco Press. https://www.ciscopress.com/title/0133434982
- M. Al-Fares, A. Loukissas, A. Vahdat, SIGCOMM 2008, pp. 63–74. https://doi.org/10.1145/1402958.1402967
- RFC 7938. https://www.rfc-editor.org/rfc/rfc7938
- L. Li, D. Alderson, W. Willinger, J. Doyle, SIGCOMM 2004, pp. 3–14. https://doi.org/10.1145/1015467.1015470
- J. C. Doyle et al., PNAS 102(41):14497–14502, 2005. https://doi.org/10.1073/pnas.0501426102
- S. Knight et al., IEEE JSAC 29(9):1765–1775, 2011. https://doi.org/10.1109/JSAC.2011.111002
- IEC 62443-3-2:2020. https://webstore.iec.ch/en/publication/30727
- IEC 62264-1:2013. https://webstore.iec.ch/en/publication/6675
- NIST SP 800-82 Rev. 3, 2023-09. https://doi.org/10.6028/NIST.SP.800-82r3 ; Rev. 4 IPD (2026-09-21). https://csrc.nist.gov/pubs/sp/800/82/r4/ipd
- RFC 1918, 5737, 3849, 9637, 6890, 8190, 6598, 5398, 6996, 8345, 8346, 8944. https://www.rfc-editor.org/rfc/rfcNNNN

**공급망**
- SLSA v1.2. https://slsa.dev/spec/v1.2/
- NIST SP 800-218 (SSDF v1.1). https://doi.org/10.6028/NIST.SP.800-218 ; SP 800-218r1 ipd. https://csrc.nist.gov/pubs/sp/800/218/r1/ipd
- NIST SP 800-161r1-upd1. https://doi.org/10.6028/NIST.SP.800-161r1-upd1
- SPDX. https://spdx.dev/use/specifications/ ; CycloneDX ECMA-424. https://ecma-international.org/publications-and-standards/standards/ecma-424/
- NTIA SBOM Minimum Elements (2021). https://www.ntia.gov/report/2021/minimum-elements-software-bill-materials-sbom ; CISA 2025 draft. https://www.cisa.gov/resources-tools/resources/2025-minimum-elements-software-bill-materials-sbom
- Reproducible Builds definition. https://reproducible-builds.org/docs/definition/ ; OpenSSF Scorecard. https://scorecard.dev/ ; Sigstore. https://docs.sigstore.dev/about/overview/
- Regulation (EU) 2024/2847. https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX%3A32024R2847

**운영·수집**
- RFC 9232, 6241, 8040, 7950, 8342, 8526, 8527, 8639, 8640, 8641, 8650, 7011, 7012, 3176. https://www.rfc-editor.org/rfc/rfcNNNN
- OpenConfig gNMI Specification v0.10.0. https://github.com/openconfig/reference/blob/master/rpc/gnmi/gnmi-specification.md
- sFlow Version 5 (2004). https://sflow.org/sflow_version_5.txt
- A. Fogel et al., NSDI '15, pp. 469–483. https://www.usenix.org/conference/nsdi15/technical-sessions/presentation/fogel ; M. Brown et al., SIGCOMM 2023. https://doi.org/10.1145/3603269.3604866
