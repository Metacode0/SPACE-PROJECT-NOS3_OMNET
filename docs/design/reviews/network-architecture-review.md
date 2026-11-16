# 위성산업 네트워크 모델과 전체 화면 설계 검토

작성: 2026-11-09. 상태: 설계 제안·동작 검증 전. 검토 환경: OMNeT++ 6.0.3 / INET 4.5.4 / WSL. 이 검토에서는 소스와 기존 결과만 읽었다. 새 Overview NED·INI·주소 파일은 작성하지 않았고 시뮬레이션을 실행하지 않았다. Docker 컨테이너·네트워크·권한·빌드 설정도 변경하지 않았다.

본 설계에서 **실제 Docker 업무 서비스·객체 저장소·PostgreSQL은 첫 구현부터 필수**다. 기존 34노드 UDP 시제품과 새 24노드 실서비스 에뮬레이션 후보는 서로 다른 모델이다. 아래에서 기존 검증 사실과 앞으로 만들 설계를 구분한다.

## 1. 권고

**실제 Docker 서비스의 유일한 데이터 경로를 OMNeT++ 모의 네트워크에 연결하고, 물리 연결·기업 소속·서비스·화면 배치를 별도 데이터로 관리한다. 전체 개요는 실제 INET 객체와 Docker 배치 정보를 함께 참조하는 Qtenv 화면으로 만든다.** 기업별 compound module은 재사용 단위로 유지할 수 있다. 첫 화면을 만들기 위해 모델 전체를 먼저 평탄화하지 않는다.

사용자의 문제는 클릭 전에는 전체 구성과 흐름을 판단할 수 없다는 점이다. 모듈 부모·자식 구조 자체를 바꾸는 것은 이 문제를 해결하는 여러 방법 중 하나일 뿐이다. 부모 경로를 업무 ID로 사용하면 기업 재배치, 복수 사이트, 서비스 이동 때 모델·주소·관측·화면을 함께 수정하게 된다.

권고하는 첫 화면은 **모든 실제 네트워크 노드와 링크를 펼친 투영 화면**이다. 기업 compound의 요약 아이콘을 다시 그리는 화면이 아니다. 각 그림은 이미 존재하는 실제 노드·인터페이스를 가리킨다. 패킷을 전송하는 INET 객체는 한 벌만 존재하고, 화면은 트래픽을 생성하거나 라우팅에 개입하지 않는다. 기본 모듈 탐색은 세부 검사 수단으로 남긴다.

이 권고에는 사용자 정의 cCanvas 표시 모듈과 관측 어댑터가 필요하다. 아래 검수 기준을 만족하는지 작은 화면 시안과 기술 검토로 확인한 뒤 구현 범위를 결정한다. 현재 연구 모델 규모와 향후 확장 필요를 확인하기 전에는 이 작업을 기정사실로 두지 않는다.

## 2. 현재 프로토타입에서 유지할 것과 고칠 것

유지할 것은 실제 Ethernet·IPv4·UDP 연결, 일정한 노드 경로, 재현 가능한 세 가지 시나리오와 실제 수신 검증이다. 기존 Baseline 결과는 700개 패킷 각각에 대해 송신 호스트, 경유 라우터 5개, 수신 호스트 및 UdpSink 수신을 같은 packet tree ID로 확인할 수 있다.

고칠 것은 다음과 같다.

1. 첫 화면에 기업 내부 27개 장비가 보이지 않는다. 지역 → 기업 → LAN 탐색을 요구하므로 전체 구조를 먼저 이해하기 어렵다.
2. 업무 이름이 계층 이름에만 있다. 서버가 어떤 정보를 보관하고 어느 서비스의 종점인지, 업무 흐름의 출발점과 도착점이 무엇인지 초기 화면에서 알 수 없다.
3. IPv4 관측만으로 Ethernet 스위치의 포트 통과를 증명할 수 없다. 현재 경로 CSV의 생략은 정상이나, 이를 전체 물리 경로처럼 표현하면 안 된다.
4. 회사 경계는 현재 소속 구분이다. 방화벽·ACL·인증·망 분리 정책이 구현되지 않았으므로 보안 통제가 존재하는 것처럼 표시하면 안 된다.
5. WAN 길이는 시나리오 가정이다. 실제 지역 간 거리, 통신사업자 경로, 위성 RF 링크를 표현하지 않는다.
6. UdpSink와 서버 아이콘은 데이터베이스 엔진을 실행하지 않는다. 결과 전송도 시험 완료에 의해 발생하는 응답이 아니라 독립적으로 예약한 트래픽이다.
7. 현재 NED·INI·XML은 직접 작성되어 있다. 기존 참조 설계의 단일 원천 생성 방식은 아직 적용되지 않았다. 현 상태를 생성 파이프라인 구현 완료로 기록하면 안 된다.

## 3. 선택지 비교

| 선택지 | 얻는 점 | 비용과 한계 | 판단 |
| --- | --- | --- | --- |
| 기존 계층 화면만 다듬기 | 가장 적은 변경, 회사 템플릿 유지 | 전체 네트워크가 클릭 전에 보이지 않음 | 사용자의 핵심 요구를 충족하지 못함 |
| 모든 장비를 최상위 NED에 배치 | 기본 Qtenv 연결선·패킷 애니메이션을 그대로 활용, 구현이 비교적 단순 | 회사 재사용과 표시 배치가 다시 결합됨. 모델 경로·관측 매핑 변경 필요. 회사 패널을 보안 장치로 오해할 위험 | 단기 시연 대안. 지금 바로 선택하지 않음 |
| 기존 실제 모델 + 독립 개요 캔버스 | 조직 계층을 유지하면서 전 장비·포트·흐름 표시, 여러 화면이 같은 객체를 참조 | 표시·관측 어댑터 개발 필요. 화면과 실제 객체의 일치 검증 필요 | 권고안 |

장기적으로 런타임 계층은 생성기의 선택 사항이어야 한다. 물리 그래프와 서비스 정의가 같으면 평탄한 NED와 계층형 NED 어느 쪽도 생성할 수 있어야 한다. 첫 구현에서 두 방식을 모두 만들 필요는 없다.

## 4. 기존 물리 토폴로지와 새 후보의 구분

기존 Baseline의 연결을 바꾸지 않는 경우 아래 수가 기준이다. 각 Ethernet 연결은 양방향 링크 한 개로 센다. loopback은 포트 수에서 제외한다.

| 구성 | Baseline: 기업 3개 | Scaled: 기업 6개 | 의미 |
| --- | ---: | ---: | --- |
| WAN core router | 1 | 1 | 공유 광역망 추상화 |
| 지역 router | 3 | 3 | 지역별 기업 접속 |
| 기업 edge router | 3 | 6 | 기업별 3개 LAN 라우팅 |
| LAN switch | 9 | 18 | office/work/test 각 1개 |
| workstation | 9 | 18 | LAN별 1개 |
| server host | 9 | 18 | LAN별 1개, 서비스 역할은 별도 |
| 전체 실제 노드 | 34 | 64 | 라우터·스위치·호스트 합계 |
| 양방향 Ethernet 링크 | 33 | 63 | WAN + 기업 접속 + LAN uplink + 호스트 접속 |
| 외부 연결 포트 | 66 | 126 | 링크 양 끝의 물리 인터페이스 |
| IPv4를 가진 외부 인터페이스 | 39 | 72 | 스위치 포트에 IP를 임의 부여하지 않음 |
| IPv4 서브넷 | 15 | 27 | WAN /30, 기업 접속 /30, LAN /24 |

이 토폴로지는 단일 core와 단일 uplink가 있는 시험용 트리이다. 중복 경로, 복원력, 실제 산업망 구조를 입증하지 않는다. 화면을 더 복잡하게 보이게 하려고 링크를 추가해서는 안 된다. 다중 회선이나 방화벽 도입은 요구와 정책이 확정된 별도 모델 변경으로 다룬다.

**새 실서비스 후보는 24개 노드와 23개 링크**다. core 1 + 지역 router 3 + 회사 edge router 3 + LAN switch 7 + 실컨테이너 endpoint 10으로 구성한다. 대전은 user/app/data LAN 3개, 경남·전남은 app/data LAN 2개씩이다. 상시 컨테이너는 지역별 API·objects·DB 각 1개인 총 9개이며, 대전 user LAN에 측정 요청을 발생시키는 임시 workload-driver 1개를 둔다. 빈 업무 구역에 사용하지 않는 가짜 호스트를 채워 넣지 않는다. 전체 펼침 화면에서는 endpoint proxy와 컨테이너를 서로 다른 두 장비로 중복 계산하지 않는다.

## 5. 단일 원천의 엔터티와 관계

| 엔터티 | 필수 내용 | 다른 엔터티와의 관계 |
| --- | --- | --- |
| organization | 불변 조직 ID, 표시명, 역할 | 하나의 조직이 여러 site를 가질 수 있음 |
| site | 불변 사이트 ID, 조직 ID, 지역 표기, 자료 출처 | 장소 소속이며 네트워크 계층이나 좌표와 같지 않음 |
| node | 불변 노드 ID, 장비 종류, 소유 조직·사이트, INET 타입 | 여러 interface와 service deployment를 가짐 |
| interface | 불변 interface ID, node ID, 포트 역할, L2/L3 속성 | link endpoint·subnet·runtime interface와 연결 |
| link | 불변 link ID, 정확히 두 interface ID, 매체·용량·지연 모델·출처 | 화면 좌표와 독립. 표시선 추가로 생성되지 않음 |
| subnet | 불변 subnet ID, prefix, 소유/관리 범위 | L3 인터페이스의 주소·게이트웨이 계약 |
| service | 불변 service ID, 업무 역할, 프로토콜·포트, 구현 수준 | host와 별개. 한 host에 복수 service 가능 |
| deployment | service ID, node ID, bind interface/주소, INET app 경로 | 서비스의 실제 실행 종점 |
| external binding | container ID/image digest, namespace, labNIC, veth, bridge, TAP, MAC·MTU·IP | 실컨테이너 하나와 simulation endpoint 하나를 일대일 연결 |
| flow | 불변 flow ID, source/destination service, 메시지 의미·크기·시각·응답 의미 | 토폴로지와 분리된 시나리오 입력 |
| policy | 경계와 허용/차단 흐름, 근거, 구현 상태 | 회사 소속만으로 보안 통제를 주장하지 않음 |
| view | 표시할 ID, 좌표, 그룹, 항상 보일 라벨·범례·필터 | 물리 연결이나 서비스 상태의 원천이 아님 |
| binding | canonical ID ↔ runtime module/interface/app 경로 | 생성 시 생성하고 초기화 후 실제 객체와 대조 |

SoT에서 토폴로지·주소·시나리오·화면용 inventory를 생성한다. 실행 후 관측값은 별도 결과로 남긴다. 실행 중 측정값으로 입력 원본을 덮어쓰지 않는다.

### ID 계약

- 예시 조직 ID `org-dj-001`, 사이트 ID `site-dj-001`, edge node ID `node-dj-001-edge`. 지역 약어는 현재 모델의 관리용 이름이며 실사업체 식별을 주장하지 않는다.
- 장비를 이동하거나 이름을 바꿔도 node ID는 유지한다. display name과 runtime module path는 변경 가능하다.
- interface ID 예시 `if-dj-001-edge-uplink`, `if-dj-001-edge-work`. `eth0`는 런타임 이름이며 영구 식별자로 쓰지 않는다.
- subnet ID 예시 `subnet-dj-001-work`, service ID 예시 `svc-dj-001-artifact-repository`, flow ID 예시 `flow-development-artifact`.
- 실제 관측 식별자는 `(run_id, flow_id, packet_correlation_id, event_index)`를 기본으로 한다. OMNeT packet tree ID는 실행 안의 보조 상관값이다. 다른 run끼리 같은 tree ID를 같은 패킷으로 합치지 않는다.
- 흐름 분류를 패킷 이름 접두어만으로 확장하지 않는다. 서비스·주소·포트·앱 바인딩과 일치하는지 확인한다. 이름은 화면 라벨로 유지할 수 있다.

### 주소 계약

현재 고정 주소는 중복이나 중첩 없이 동작한다. 모델 의미를 보존할 때 아래 배정을 유지할 수 있다.

| 구간 | 현행 배정 | 고정할 인터페이스 역할 |
| --- | --- | --- |
| core ↔ 대전/경남/전남 지역 | `10.0.1.0/30`, `10.0.2.0/30`, `10.0.3.0/30` | core `.1`, 지역 `.2` |
| 지역 ↔ 기업 1 | `10.R.0.0/30` | 지역 `.1`, 기업 edge `.2` |
| 지역 ↔ 기업 2 | `10.R.0.4/30` | 지역 `.5`, 기업 edge `.6` |
| 기업 1 office/work/test | `10.R.1.0/24`, `10.R.2.0/24`, `10.R.3.0/24` | edge `.1`, workstation `.10`, server `.20` |
| 기업 2 office/work/test | `10.R.11.0/24`, `10.R.12.0/24`, `10.R.13.0/24` | 동일 역할 배정 |

`R`은 대전 10, 경남 20, 전남 30이다. 이 표는 현행 시험망의 주소 계약이며 실망 주소가 아니다. 기업 수를 늘릴 때는 IPAM에서 다음 prefix를 명시적으로 할당하고, 중복·포트·prefix 정합 검사를 통과시킨다. 프로토타입의 `172.16.x.x` 자동 fallback은 임시 기능으로 기록한다. 장기 계약에서는 조용히 주소가 바뀌거나 생성 후에야 주소를 알게 되는 확장을 피한다.

## 6. 실제 서비스와 데이터베이스의 의미

새 설계는 지역별 API/worker·객체 저장소·PostgreSQL을 실제 Docker 프로세스로 실행한다. API와 worker는 첫 범위에서는 같은 서비스 컨테이너에 둔다. 객체 파일과 DB는 각각 독립적인 영속 볼륨을 갖는다. 지역 간 공유 볼륨으로 파일을 건네거나 API와 DB를 한 컨테이너 안의 loopback으로 연결하지 않는다. 구체적인 업무·스키마는 [데이터·업무 검토](data-workflow-review.md)를 따른다.

화면은 `real container`, `simulated router`, `simulated switch`를 구분한다. DB에는 실제 readiness, 연결 상태, commit 결과와 해당 transaction ID를 보여 줄 수 있어야 한다. 프로세스가 실행 중이라는 사실만으로 데이터 저장 성공을 표시하지 않는다. 객체 저장 성공은 실제 파일 존재·checksum, 시험 결과는 실제 worker 처리와 DB commit으로 확인한다. 시험의 의미는 합의한 파일/메타데이터 검증 범위이며 실제 위성 하드웨어 시험을 실행했다고 표현하지 않는다.

아래 표는 **기존 UDP 시제품의 기록**이다. 새 HTTP/TCP·실DB 흐름의 구현 증거가 아니다.

| 흐름 | 현재 검증한 동작 | 설계에서 결정할 내용 |
| --- | --- | --- |
| 개발 산출물 | 대전 work workstation → 경남 test server, UDP 4000 | 산출물 저장소를 중간 또는 최종 종점으로 둘지 |
| 시험 결과 | 경남 test server → 대전 work workstation, UDP 4001, 독립 예약 전송 | 원 workstation 응답인지 artifact repository 적재인지, 실제 요청과 연계할지 |
| 운영 텔레메트리 | 전남 work workstation → 대전 office server, UDP 4002 | 운영 DB·분석 서비스의 소유 회사와 종점 |
| 결과 보관/배포 | 현재 시나리오에 없음 | 경남 → 전남 저장 흐름이 실제 요구인지 확인 후 추가 |

사용자가 전체·개별 흐름 보기를 전환하는 것은 관측 화면 필터이다. 필터가 송수신 앱을 중단하거나 다른 실험 결과를 만들어서는 안 된다. 특정 흐름만 실제 실행하는 시나리오가 필요하면 별도 `scenario_id`로 구분한다.

## 7. 첫 화면의 정보 계약

1. 새 후보 기준으로 클릭 전에 24개 노드와 23개 링크, 3개 회사 소속 영역과 7개 LAN 영역이 보인다. 기존 Baseline 화면을 제공하면 별도 모델임을 표시한다. WAN은 실제 한국 지도 대신 중립적 연결도로 표시한다.
2. 노드에는 짧은 식별명과 역할을 함께 표시한다. 서버에는 배치된 서비스명과 구현 수준이 보인다.
3. 링크 끝에는 실제 포트 이름을 표시하고, L3 인터페이스는 주소 또는 subnet 표의 항목 번호와 바로 대응시킨다. switch 포트에는 IP가 없는 이유를 구분한다.
4. 전체 그림 옆에 항상 보이는 인터페이스·서브넷 표를 둔다. 필수 정보를 hover나 더블클릭 안으로 숨기지 않는다. 기본 크기에서 모두 읽을 수 없으면 canvas 축소만으로 해결하지 않고 그림과 표의 배치를 다시 설계한다.
5. 활성 흐름별 출발 서비스, 도착 서비스, 프로토콜/포트, 전송·수신·손실, 관측 지연을 항상 보이는 범례/표에 둔다. 미발생 시 0과 미측정을 구분한다.
6. 모든 흐름이 기본으로 표시된다. 개별 흐름을 강조할 수 있으며 선택하지 않은 물리 링크와 회사 경계는 남는다. 색만으로 흐름을 구분하지 않고 짧은 ID와 선 모양도 쓴다. 실제 실행 중인 DB 질의·객체 전송과 업무 요청의 단계도 함께 보인다.
7. 회사 영역에는 `organizational boundary`를 표시한다. ACL이 없는 현재 상태는 정책 표에서 `enforcement: none`으로 보인다. DMZ·방화벽·암호화 터널을 그림만으로 추가하지 않는다.
8. 예측/정적 경로와 실제 관측 경로를 구분한다. 패킷이 출발하기 전 그림에 흐름 의도를 표시할 수 있지만, 수신 증거가 생기기 전에는 완료로 표시하지 않는다.

## 8. 설치 버전에서 확인한 Qtenv/INET 제약

- [NetworkNodeCanvasVisualizer.cc](https://github.com/inet-framework/inet/blob/v4.5.4/src/inet/visualizer/canvas/scene/NetworkNodeCanvasVisualizer.cc#L35)는 `visualizationSubjectModule`의 직접 자식만 순회한다. 전역 시각화 모듈 하나를 추가하는 것만으로 기업 안의 장비를 재귀적으로 펼치지 않는다.
- [VisualizerBase.cc](https://github.com/inet-framework/inet/blob/v4.5.4/src/inet/visualizer/base/VisualizerBase.cc#L40)의 위치 계산은 대상 모듈의 submodule bounds 또는 mobility 좌표를 사용한다. [PathCanvasVisualizerBase.cc](https://github.com/inet-framework/inet/blob/v4.5.4/src/inet/visualizer/canvas/base/PathCanvasVisualizerBase.cc#L80)는 이 위치를 이어 경로를 그린다. 서로 다른 부모 안의 좌표를 하나의 개요 좌표계로 바꾸는 계약이 없다.
- 같은 [VisualizerBase.cc](https://github.com/inet-framework/inet/blob/v4.5.4/src/inet/visualizer/base/VisualizerBase.cc#L28)의 설치 소스에서는 target 경로를 subject 조회에도 사용한다. 해당 버전에서 target/subject를 독립적으로 바꾸는 설정만으로 해결한다고 약속하지 않는다.
- [InterfaceTableCanvasVisualizer.cc](https://github.com/inet-framework/inet/blob/v4.5.4/src/inet/visualizer/canvas/linklayer/InterfaceTableCanvasVisualizer.cc#L47)는 대상 노드의 NetworkNodeVisualization을 조회한다. 재귀 노드 그림이 없는 상태에서 전역 interface table만 켜면 올바른 결과를 보장하지 못한다.
- [cCanvas/cFigure API](https://github.com/omnetpp/omnetpp/blob/omnetpp-6.0.3/include/omnetpp/ccanvas.h#L512)는 tooltip, associatedObject, tags를 지원한다. [Qtenv object lookup](https://github.com/omnetpp/omnetpp/blob/omnetpp-6.0.3/src/qtenv/modulecanvasviewer.cc#L777)은 figure에 연결된 실제 객체를 찾는다. 독립 좌표로 그린 장비·포트 그림에서 원래 객체 검사기로 연결하는 설계가 가능하다. 객체 수명과 바인딩 갱신은 표시 모듈의 책임이다.
- 기본 Qtenv 패킷 애니메이션은 실제 gate 연결과 module canvas를 따른다. 별도 figure로 만든 개요에 자동으로 애니메이션이 투영된다고 가정하지 않는다. 관측 이벤트를 개요 링크에 대응시키는 표시 어댑터가 필요하다.

## 9. 관측 계약

현재 IPv4 ingress와 최종 UdpSink 수신은 L3 경로·애플리케이션 도달 증거로 유지한다. 물리 포트·스위치까지 표시하려면 Ethernet MAC 관측을 별도로 더해야 한다.

설치된 [EthernetMac.cc](https://github.com/inet-framework/inet/blob/v4.5.4/src/inet/linklayer/ethernet/basic/EthernetMac.cc#L120)는 transmissionStarted를 내보내고, `packetReceivedFromLower`는 204행, `packetSentToLower`는 269행에서 발생한다. 마지막 신호는 전송 종료 처리에 있으므로 송신 시작과 같은 시점으로 해석하면 안 된다. 반면 [Ipv4::sendPacketToNIC](https://github.com/inet-framework/inet/blob/v4.5.4/src/inet/networklayer/ipv4/Ipv4.cc#L1086)는 `packetSentToLower`를 방출하지 않는다. NED의 신호 선언만 보고 관측 가능성을 판단하지 않는다.

이벤트에는 시간, 흐름 ID, 노드·인터페이스·링크 ID, 계층, 이벤트 의미, 상관 ID, 바이트 단위를 기록한다. UDP payload, UDP datagram, IP packet, Ethernet frame 크기를 혼용하지 않는다. 현재 1200B 산출물은 L3 origin에서 1208B, IP ingress에서 1228B로 관측된다. 처리량 표의 단위와 집계 계층을 고정해야 한다.

개요 화면의 이동 표시가 가독성을 위해 실제 시간보다 길게 보이더라도 원래 simulation timestamp는 바꾸지 않는다. 애니메이션의 이동 속도를 네트워크 지연 수치로 사용하지 않는다. ARP·브로드캐스트는 업무 흐름과 분리하고, 사용자가 원하면 기반 프로토콜로 확인할 수 있게 한다.

## 10. 후속 구현 단계의 검수 기준

| 항목 | 통과 기준 |
| --- | --- |
| 첫 화면 완전성 | 새 후보 클릭 전 24노드·23링크, 조직·LAN 경계, 10컨테이너 배치, 포트와 subnet 대응 확인 |
| 화면 가독성 | 합의한 실제 모니터 해상도/배율에서 필수 라벨과 표가 읽히고 서로 겹치지 않음. 단순 축소로 통과시키지 않음 |
| 실제 객체 대응 | 표시된 모든 node/interface/link/service ID가 실제 모델 객체 또는 명시적 역할 메타데이터에 대응. 유령 노드·링크 0개 |
| 중복 실행 방지 | 개요를 켜거나 꺼도 INET 노드 수·앱 수·전송 횟수·seed가 같음 |
| 주소 정합 | 주소 중복·prefix 중첩 0개, 링크 양단과 LAN gateway 계약 충족, 추가 기업도 사전 할당 |
| 전체/개별 보기 | 필터 변경 전후 동일 run의 전송·수신·지연 기록이 같음 |
| 경로 증거 | L3 경로는 실제 ingress, L2 포트 통과는 MAC 관측, 전달 완료는 수신 앱 이벤트로 각각 검증 |
| 업무 의미 | 실제 요청 연계 처리, 객체 저장·checksum·PostgreSQL commit·worker 상태를 증거와 연결 |
| 경계 정직성 | 조직 경계·서브넷 분리·보안 통제를 구분. 미구현 정책은 상태로 노출 |
| 재현성 | SoT 해시, 생성물·바인딩 해시, 실제 실행 인수, 툴체인·seed·scenario ID 기록 |

## 11. 구현 전에 결정할 질문

1. 첫 화면을 주로 볼 실제 화면 크기와 배율은 무엇인가? 전체 구성, 포트/IP 표, 흐름 상태를 한 화면에 읽을 수 있게 배치해야 한다.
2. 개발 요청 → 시험 실행 → 승인 → 운영 배포에서 자동 단계와 사람의 확인 단계는 어디인가? 시험 worker가 실행할 최소 업무 검증은 무엇인가?
3. 실제 DB·객체 저장소는 필수이다. 첫 실험의 데이터 크기·동시 작업 수·보존 범위는 얼마인가?
4. 기업 간 경계는 소속 표시 단계인지, 허용/차단 정책까지 검증하는 단계인지? 후자라면 ACL/방화벽·실패 시나리오가 새 범위가 된다.

다음 검토 대상은 전체 개요의 정적 시안, inventory 표, 흐름·정책 계약이다. 그 설계가 요구에 맞는지 확인한 뒤 후속 구현 단계에서 관측 어댑터와 네이티브 화면을 만든다.

## 12. 실제 Docker 엔드포인트와 주소 계약

각 컨테이너는 loopback 외에 labNIC 하나만 가진다. labNIC의 IP는 아래 하나이며, 해당 주소의 실제 TCP/IP 응답자는 컨테이너의 Linux stack 하나다. host TAP·bridge·host-side veth에는 이 IP나 다른 데이터면 IP를 넣지 않는다. router 주소 `.1`은 실제 컨테이너가 아니라 모의 router 인터페이스의 주소이다.

| Endpoint ID / 실제 컨테이너 | LAN 및 IP | 모의 기본 gateway | 서비스 | host TAP ↔ 모의 endpoint 예시 |
| --- | --- | --- | --- | --- |
| `ep-dj-driver` / dj-workload-driver | user `10.10.10.10/24` | `10.10.10.1` | 측정 시작 client | `tap-dj-driver` ↔ `daejeon.driver` |
| `ep-dj-api` / dev-api | app `10.10.20.10/24` | `10.10.20.1` | HTTPS 443, API/worker | `tap-dj-api` ↔ `daejeon.devApi` |
| `ep-dj-objects` / dev-objects | data `10.10.30.10/24` | `10.10.30.1` | HTTPS 443, 객체 | `tap-dj-obj` ↔ `daejeon.devObjects` |
| `ep-dj-db` / dev-db | data `10.10.30.20/24` | `10.10.30.1` | PostgreSQL 5432 | `tap-dj-db` ↔ `daejeon.devDb` |
| `ep-gn-api` / test-api | app `10.20.20.10/24` | `10.20.20.1` | HTTPS 443, API/worker | `tap-gn-api` ↔ `gyeongnam.testApi` |
| `ep-gn-objects` / test-objects | data `10.20.30.10/24` | `10.20.30.1` | HTTPS 443, 객체 | `tap-gn-obj` ↔ `gyeongnam.testObjects` |
| `ep-gn-db` / test-db | data `10.20.30.20/24` | `10.20.30.1` | PostgreSQL 5432 | `tap-gn-db` ↔ `gyeongnam.testDb` |
| `ep-jn-api` / ops-api | app `10.30.20.10/24` | `10.30.20.1` | HTTPS 443, API/worker | `tap-jn-api` ↔ `jeonnam.opsApi` |
| `ep-jn-objects` / ops-objects | data `10.30.30.10/24` | `10.30.30.1` | HTTPS 443, 객체 | `tap-jn-obj` ↔ `jeonnam.opsObjects` |
| `ep-jn-db` / ops-db | data `10.30.30.20/24` | `10.30.30.1` | PostgreSQL 5432 | `tap-jn-db` ↔ `jeonnam.opsDb` |

이 표는 설계용 이름 대응이며, 해당 모듈과 장치는 아직 만들지 않았다.

WAN /30은 기존 `10.0.1.0/30`, `10.0.2.0/30`, `10.0.3.0/30`을, 지역↔기업 /30은 `10.10.0.0/30`, `10.20.0.0/30`, `10.30.0.0/30`을 유지한다. 새 LAN은 위 표의 7개다. 기존 office/work/test 주소에서 새 user/app/data 역할로 바꿀 때는 별도 모델·binding으로 기록한다. 새 router의 L3 인터페이스는 core 3 + 지역 6 + edge 10 = 19개다. 실제 endpoint 10개를 더해 IPv4 인터페이스 29개, switch 포트 17개를 더해 링크 양 끝 46개, 전체 서브넷은 13개다.

## 13. TAP 경계의 정확한 의미와 권고 연결

실제 데이터는 다음 순서로 이동한다.

`container labNIC → veth peer → endpoint 전용 host bridge → endpoint 전용 TAP → ExtUpperEthernetInterface queue/MAC → simulated Ethernet link → simulated switch/router → 도착 endpoint의 ExtUpperEthernetInterface → TAP → 전용 bridge → veth → 도착 container`

host bridge는 **컨테이너 측 veth 하나와 TAP 하나만** 갖는 2포트 연결부다. 서로 다른 endpoint의 bridge를 연결하지 않는다. 따라서 같은 data LAN의 objects와 DB도 Linux bridge로 직접 통신할 수 없고, 모델링 대상 통신은 INET switch를 지난다. app→data 통신은 회사 edge router도 지난다. 지역 간 통신은 송신 edge·송신 regional·core·수신 regional·수신 edge의 router 5개를 지난다.

정확한 기존 타입은 [ExtUpperEthernetInterface](https://github.com/inet-framework/inet/blob/v4.5.4/src/inet/emulation/linklayer/ethernet/ExtUpperEthernetInterface.ned)다. 로컬 4.5.4 소스에 `ExtUpperEthernetHost` 타입은 없다. 로컬 공식 [videostreaming 설정](https://github.com/inet-framework/inet/blob/v4.5.4/showcases/emulation/videostreaming/omnetpp.ini)은 StandardHost의 `eth[0]`을 ExtUpperEthernetInterface로 바꾼다.

제안 이름 `RealEndpoint`는 이 조합을 사용하는 얇은 StandardHost 확장이며 아직 구현하지 않았다. simulated application은 0개다. ExtUpper는 upperLayer gates를 실제 통신 경로에 쓰지 않고 TAP↔queue/MAC↔phys를 연결하므로 실제 IP/TCP/HTTP는 컨테이너가 처리한다. simulated host의 IPv4 정보를 configurator의 토폴로지 탐색·경로 생성에 이용한다면 동일 endpoint의 **주소 표시·경로 계산용 메타데이터**로 취급한다. 두 번째 능동 IP stack이나 같은 이름의 모의 서비스를 가동하지 않는다. 외부 패킷이 이 모의 stack에 소비되지 않고 TAP으로 돌아가는지 수신 시험으로 확인한다.

`copyConfiguration=""`로 외부 설정 자동 복사를 끄고 container labNIC와 ExtUpper의 MAC·MTU를 IPAM/binding에서 명시한다. 첫 MTU 후보는 1500B다. `copyFromExt`는 [ExtInterface.cc](https://github.com/inet-framework/inet/blob/v4.5.4/src/inet/emulation/common/ExtInterface.cc)에서 지정 device 자체의 IP/MAC를 읽으므로, IP가 없는 host TAP을 쓰는 본 구성에 적용하지 않는다. `copyToExt` 역시 TAP에 표시용 IP를 써 버리므로 적용하지 않는다. TAP의 Linux MAC와 container MAC를 같은 실물 NIC로 취급하지 않는다. 수신 목적지 MAC를 판별하는 simulation-side MAC는 container labNIC의 MAC와 대응시킨다.

[ExtLowerEthernetInterface](https://github.com/inet-framework/inet/blob/v4.5.4/src/inet/emulation/linklayer/ethernet/ExtLowerEthernetInterface.ned)는 반대 경계로, simulated upper stack을 실제 Ethernet socket에 연결한다. 내부는 [AF_PACKET raw socket](https://github.com/inet-framework/inet/blob/v4.5.4/src/inet/emulation/linklayer/ethernet/ExtEthernetSocket.cc#L100)이다. Docker 실제 TCP/IP를 위에, INET 링크·라우터를 아래에 놓는 이번 경계를 이름만 보고 Lower로 바꾸면 안 된다.

[ExtEthernetTapDevice.cc](https://github.com/inet-framework/inet/blob/v4.5.4/src/inet/emulation/linklayer/ethernet/ExtEthernetTapDevice.cc#L95)는 `/dev/net/tun`을 열고 `IFF_TAP`을 요청하며 4바이트 packet information header를 읽고 쓴다. TUN(L3)이나 임의의 no-PI TAP을 같은 것으로 취급하지 않는다. 후속 연결 시험에서 읽기·쓰기 방향, PI 형식, Ethernet FCS/CRC, 1500B MTU와 offload의 정합성을 확인해야 한다. 실통신 모델은 로컬 showcase처럼 CRC/FCS를 computed로 두고 검증한다.

## 14. namespace 배치와 우회 경로 방지

권고안은 TAP을 WSL host network namespace에 두고 INET의 `namespace=""`를 사용하는 것이다. container namespace를 여는 작업은 환경 준비 담당의 책임이며 simulation 본체는 setns를 하지 않는다. TAP을 container namespace에 두는 대안도 가능하지만 [NetworkNamespaceContext.cc](https://github.com/inet-framework/inet/blob/v4.5.4/src/inet/common/NetworkNamespaceContext.cc)는 `/var/run/netns/<name>`를 열어 `setns()`한다. Docker PID 참조와의 binding, namespace 수명, 추가 권한과 복귀 실패 처리가 늘어난다. 첫 설계에서는 2포트 host bridge안을 우선한다.

데이터면의 불변 조건은 다음과 같다.

- container는 `network_mode: none`에서 만들고 전용 labNIC만 연결한다. 기본 Docker bridge, 별도 Compose network, host networking, macvlan 우회 경로를 붙이지 않는다.
- 측정 대상 API/objects/DB에 host port publishing을 쓰지 않는다. `localhost`, `host.docker.internal`, host gateway를 서비스 URL로 사용하지 않는다.
- 첫 버전은 SoT에서 생성한 hosts 대응표로 이름을 해석한다. 이름 해석을 위해 관리망을 추가하지 않는다. TLS 이름/SAN도 이 표와 일치시킨다.
- host bridge/TAP/veth 측에 IP를 배정하지 않는다. 실험 인터페이스의 IPv6 자동 구성, proxy ARP, host routing/NAT 대체 경로도 검사한다. 기존 컴퓨터 전체의 망 설정을 무단 변경하지 않고 실험 인터페이스 범위에서 관리한다.
- bridge 포트는 항상 2개이며, 서로 다른 endpoint를 같은 host bridge에 넣지 않는다. 이 실험 경로에 NAT를 도입하지 않는다.
- 업무 파일을 지역 간 공유 볼륨으로 전달하지 않는다. DB는 별도 container·별도 NIC를 갖고 SQL은 5432/TCP로 INET 경로를 지난다.
- Docker API, 컨테이너 기동, 로그 수집, 화면 표시는 실험 관리면으로 별도 식별한다. 관리면으로 업무 API나 DB를 우회하는 fallback을 구현하지 않는다.
- 나중에 동일 container의 loopback/Unix socket을 사용하는 로컬 DB가 필요하면 해당 연결을 `unmodeled local`로 명시하고 OMNeT 통과 DB 통신 집계에서 제외한다. 이번 DB 후보에는 적용하지 않는다.

## 15. 실시간 실행과 관측 계약

[ExtEthernetTapDevice](https://github.com/inet-framework/inet/blob/v4.5.4/src/inet/emulation/linklayer/ethernet/ExtEthernetTapDevice.cc#L43)는 scheduler를 RealTimeScheduler로 cast하므로 `scheduler-class="inet::RealTimeScheduler"`가 필수다. 일반 이산 이벤트 고속 실행의 시간과 실제 container의 TCP timer를 혼용하지 않는다.

[RealTimeScheduler.cc](https://github.com/inet-framework/inet/blob/v4.5.4/src/inet/common/scheduler/RealTimeScheduler.cc)는 monotonic wall clock과 simulation time을 대응시키고 TAP fd를 select로 감시한다. 처리가 실시간보다 늦으면 자동 실패가 보장되지 않고 TRACE 출력으로 남는다. 따라서 scheduler lag를 측정하고 허용치를 실험 전에 정하며, 초과 run을 유효 측정으로 인정하지 않는다.

라이브 실험에서 Qtenv를 일시 정지하거나 애니메이션을 느리게 해도 container TCP timer·DB timeout은 멈추지 않는다. 패킷을 천천히 보여 주는 기능은 기록된 이벤트의 표시 재생으로 분리한다. 화면 필터와 실행 중지를 혼동하지 않게 한다. GUI 부하가 측정에 영향을 주면 같은 모델을 Cmdenv로 측정하고 Qtenv에서 run에 연결된 기록을 보는 설계를 검토한다.

새 TCP/HTTPS/SQL 통신에 현재 UDP 이름 접두어·UdpSink 전용 recorder를 그대로 사용할 수 없다. packet 5-tuple·TCP sequence/ack·endpoint binding으로 망 측을 추적하고, 업무 측은 job/artifact/trace ID로 대응시킨다. TLS를 켰을 때 암호화 payload에서 SQL/HTTP 의미를 읽을 수 있다고 가정하지 않는다. API/DB 로그의 시각·transaction ID를 망 이벤트 시간 범위·연결과 연관시키고 그 정확도를 명시한다. 계측 로그의 관리 경로를 업무 데이터 운반에 사용하지 않는다.

## 16. 현행 버전 기능 활성화와 업그레이드 비교

읽기로 확인한 현재 상태는 4.5.4의 [.oppfeaturestate](https://github.com/inet-framework/inet/blob/v4.5.4/.oppfeaturestate)에서 NetworkEmulationSupport=false, [.nedexclusions](https://github.com/inet-framework/inet/blob/v4.5.4/.nedexclusions)에서 inet.emulation 제외다. [.oppfeatures](https://github.com/inet-framework/inet/blob/v4.5.4/.oppfeatures#L685)에 Linux 전용 기존 기능과 Ethernet/Ipv4 의존성이 정의되어 있다. TAP·namespace·실시간 scheduler 소스는 로컬에 존재한다.

root 담당자의 읽기 결과에서는 Docker Client/Server 29.7.2, Ubuntu 24.04, `/dev/net/tun`이 있고 opp_run/opp_run_release에 이미 net_admin/net_raw capability가 있다. 이는 환경 전제 확인이며 에뮬레이션 성공 실측은 아니다. 이번 검토에서 권한을 추가하지 않았다.

| 선택 | 장점 | 확인할 내용 | 판단 |
| --- | --- | --- | --- |
| 별도 4.5.4 build에 NetworkEmulationSupport 활성화 | 현행 모델과 차이가 작고 필요한 소스가 존재 | feature 재생성·build·TAP/CRC/실시간 시험, 기존 baseline 보존 | 첫 기술 검증 후보 |
| 새 OMNeT++/INET로 이행 | 개선을 얻을 가능성 | 대상 버전 코드 차이·WSL 호환·NED/API 변경·재현 기준 별도 검토 | 구체적인 결함·필요 기능이 확인되면 선택 |

최신 버전이면 문제가 해결된다고 추측해 이행하지 않는다. 기존 설치를 덮어쓰지 않고 버전·feature·binary를 고정한 별도 build 후보를 설계한다. 기능 활성화·재build·network 생성은 후속 구현 단계의 작업이다.

## 17. 실서비스 완료를 판단할 추가 검수

1. 10개 endpoint의 IP·MAC·MTU·route·container/interface/TAP 대응이 단일 inventory와 일치하고 host 측에 endpoint IP의 중복 소유가 없다.
2. 대상 TCP connection을 송신 TAP, INET의 필요한 switch/router, 수신 TAP에서 확인할 수 있다. app→같은 회사 DB도 이 증명에 포함한다.
3. app→data의 모델링 링크를 끊으면 기존 연결을 포함한 새로운 SQL/HTTP 완료가 멈추고 복구 조건을 만족한 후 성공한다. Linux bridge/NAT/관리망으로 계속 성공하면 불합격이다.
4. OMNeT가 멈추면 모델 경로의 새로운 업무 transaction이 성립하지 않는다. 화면만 멈추고 실제 서비스 통신은 계속되는 구성을 통과시키지 않는다.
5. 실제 artifact upload·GET·checksum 일치, test worker 실행, PostgreSQL commit·재읽기, report callback, ops 측 수신·영속화를 같은 job ID로 추적한다.
6. packet loss/delay를 바꾼 실험에서 TCP 재전송, 업무 완료 시간, timeout/retry가 달라질 수 있다. 성공·실패를 미리 정한 애니메이션으로 판정하지 않는다.
7. startup/readiness 대기와 측정 구간을 분리한다. warm-up, DB connection pool, 캐시, 시험 데이터 초기 상태, wall-clock lag를 기록한다. 실DB 처리가 포함된 결과에 이산 이벤트 모델만의 결정성을 보장하지 않는다.
8. 화면을 여는 시점에 24개 노드·23개 링크·실제 서비스·DB/objects까지의 실제 경로·실행 중 job 단계를 볼 수 있다. 클릭은 상세 검사에 사용한다.
