# 개발·시험·운용 사이의 시험 증거와 인수 기록

이 구현은 개발기관이 제출한 **지상 관측 분석용 설정 패키지**를 별도 시험기관이 실행·판정하고, 운영자가 승인한 버전을 운용기관이 인수해 관측 기록에 적용하는 참조 사례다. 세 기관은 같은 업무 ID를 쓰지만 객체와 SQL 기록을 각자 보관한다. 기준 벡터와 임무 관측을 구별해 결과를 해석한다.

### JSON 형식의 근거와 적용 범위

개발기관이 제출하는 JSON과 기관 간 HTTPS는 이 연구용 지상 서비스에서 선택한 형식과 전송 방식이다. 실제 기관의 인도 규격을 확인하려면 해당 사업의 소프트웨어 인도 명세 또는 인터페이스 관리 문서가 필요하다.

이 VM의 NOS3 Linux 빌드에서 카메라와 자세제어 앱 산출물은 각각 `arducam.so`와 `generic_adcs.so`이며 둘 다 ELF 공유 객체다. 빌드의 `fsw/build/exe/cpu1/cf/cfe_es_startup.scr`에 두 앱의 진입점이 있다. 이 파일들은 시뮬레이터에서 구동할 산출물과 시작 구성을 보여 준다. 기관 간 릴리스 포장 형식과 궤도상 업데이트 절차는 별도의 근거가 필요하다. 공개 NOS3 정상 운용 시나리오가 예시한 CFDP 경로는 위성 파일의 지상 다운로드다. CFDP는 파일 데이터와 전송 제어 정보를 운반하며 응용 파일의 JSON 인코딩을 요구하지 않는다. [NASA NOS3 정상 운용 시나리오](https://github.com/nasa/nos3/blob/main/docs/wiki/Scenario_Nominal_Ops.md) · [CCSDS 727.0-B-5 §1.6](https://ccsds.org/Pubs/727x0b5e1.pdf)

## 문서 근거와 구현 대응

| 문헌 근거 | 프로젝트 적용과 확인 방법 |
| --- | --- |
| ECSS-E-ST-40C Rev.1 §5.2.4.11 및 소프트웨어 시스템 명세의 secure software delivery 항목 | 기관별 역할·망·중계 순서는 연구 설계다. 시험 요청, 시험 결과, 승인 목록, 인수 확인이 기존 정책 F1~F7 경로를 거친다. 기관 간 업무 레코드는 mTLS로 전송하고 패키지와 보고서의 SHA-256을 각각 대조한다. [ECSS 표준 원문](https://ecss.nl/wp-content/uploads/2025/05/ECSS-E-ST-40C-Rev.1%2830April2025%29.pdf) · [프로젝트 흐름 정의](../../sot/ot_target/explain.yaml) |
| NASA-STD-8739.8B §§4.4.2.42–43의 객관적 인수 기준과 시험 결과 검토 | 경남 worker가 요청받은 파일로 별도 시험 프로세스를 실행한다. 측정값, 기준, 판정, 시험기 해시를 보고서로 보관한다. 대전에서 해당 워크플로·파일·결과가 일치하고 PASS인 경우에만 별도 승인 명령으로 릴리스한다. §4.4.2.47은 **탑재·업링크 코드의 인수시험 검토** 근거다. 이번 시험 대상의 적용 위치는 지상이다. [NASA 표준 §4.4](https://standards.nasa.gov/sites/default/files/standards/NASA/B/0/NASA-STD-87398-Revision-B.pdf) |
| ECSS-E-ST-40C Rev.1 §5.2.3, 임무 대표 데이터와 시나리오에 의한 validation | 선택 시험계획은 요구사항마다 기관 문서명, 개정, 조항, 적용 이유, 측정 항목, 상한, DT 시료를 기록한다. 해당 계획으로 시험한 보고서를 릴리스에 묶고 전남이 같은 기준으로 OT 시료를 비교한다. 문헌의 실제 적합성은 연구자가 원문과 대조한다. 기준이 없는 시료는 수치와 NOT_EVALUATED를 남긴다. [ECSS 표준](https://ecss.nl/standard/ecss-e-st-40c-rev-1-software-30-april-2025/) |
| 국제단위계 시간 단위 및 단위 쿼터니언의 회전 표현 | UNIT-TIME은 1초를 1,000 ms로 환산한다. ROT-90과 ROT-SIGN은 90° 회전 및 같은 자세의 q와 −q를 시험한다. 계산 대상은 동일 기준계의 두 자세 사이 최소 회전각이다. 센서 시선의 지향 오차를 평가하려면 센서 정렬과 목표 시선 자료가 따로 필요하다. [BIPM SI 접두어](https://www.bipm.org/en/measurement-units/si-prefixes/) · [NASA/JPL NAIF 회전 표현](https://naif.jpl.nasa.gov/pub/naif/toolkit_docs/C/req/rotation.html) |
| NASA-STD-7009B의 모델 사용 목적과 결과 신뢰성 평가 | 관측을 분석 설정·시험 보고서·인수 버전에 결합한다. observe-run은 실행 manifest, 정규화한 측정 파일의 지문·행, 자료 ID, 시계 또는 좌표계를 기록한다. 동기화 오차·반복 측정·실장비 대조는 해당 실험별로 평가해야 한다. [NASA 모델·시뮬레이션 표준](https://standards.nasa.gov/sites/default/files/standards/NASA/B/1/NASA-STD-7009B-Final-3-5-2024.pdf) |

NASA IV&V에서 말하는 기술적·관리적·재정적 독립성은 연구 참조 구조에서 세 역할의 망을 분리한 것만으로 입증할 수 없다. 이번 구현에서 얻는 증거의 범위는 기관 간 파일 동일성, 소프트웨어 시험 결과 및 인수 결정, 입력 시료에 대한 분석 결과다.

## 실행

프로젝트 루트에서 기존 live_ot 환경을 시작하고 망 연결과 OMNeT++ 실행을 마친 뒤 아래 명령을 실행한다. 기존 자리표시 이미지로 이미 구동 중인 환경에는 다음 정상 기동 시 서비스 변경이 반영된다. `run.sh up`은 전용 서비스 이미지를 만들고 역할별 실험 인증서를 준비한다. 최초 이미지 빌드에는 Alpine 저장소 접속이 필요하다. 업무 데이터는 사이트별 Docker 볼륨에 남는다.

```bash
run=live_ot/scripts/run.sh
"$run" assurance init
w=$("$run" assurance id)
"$run" assurance test "$w" live_ot/assurance/nominal.json
"$run" assurance release "$w" reviewer-1
"$run" assurance observe "$w" live_ot/assurance/reference-observation.json
```

`init`은 기존 콘솔과 같은 SQL 스키마·예시 행을 멱등 적용한다. 새 실험 ID는 예시 ID와 구별된다. 첫 예시 관측의 250 ms와 90°는 입력이 알려진 계산 검산값이다. 임무 임계값이 없으므로 그 시료의 판정은 NOT_EVALUATED다.

```bash
w_bad=$("$run" assurance id)
"$run" assurance test "$w_bad" live_ot/assurance/unit-error.json
"$run" assurance release "$w_bad" reviewer-1
```

두 번째 패키지는 시간 단위 환산에 실패한다. `test`는 시험 수행이 끝나면 PASS 또는 FAIL 보고서를 출력한다. `release`는 FAIL 보고서에서 0이 아닌 종료 코드를 반환한다. 같은 입력과 ID로 끊긴 단계를 다시 수행할 수 있고, 다른 입력은 새 ID로 제출한다. `release`의 인자는 실험 승인자의 기록용 이름이다. 사람의 신원을 기관 인증으로 확인하려면 실제 IAM과 통합해야 한다.

## NOS3 구성품 시험에 실제로 있는 기준

[NOS3 구성품 시험계획](nos3-component-plan.json)을 `assurance test`의 네 번째 인자로 주면 경남이 다음 두 절차의 명시된 판정식을 실행한다. 파일에 든 DT 시료는 합격 경로를 검산하기 위한 합성값이다. 새 임무의 실제 인수 기준으로 인용할 때는 대상 버전·모드·시험 조건의 적용성을 따로 검토한다.

| 구성품 시험 | 차용한 판정과 한계 |
| --- | --- |
| ARDUCAM `get_arducam_hk` | 상태 요청 후 `wait_check_packet` 시작부터 5초 동안 새 `ARDUCAM_HK_TLM_T` 한 건을 기다리는 검사다. 시작·관찰 종료·첫 새 패킷 시각을 같은 시계로 기록한다. 5초가 되기 전에 끊긴 관찰은 실패 판정을 보류한다. 이 값은 **카메라 상태 패킷 대기 한도**이며 이미지 생성→지상 전달 기한은 별도 요구사항이다. [NOS3 구성품 소스, 커밋 d123f50](https://github.com/nasa-itc/arducam/blob/d123f505885e8796e645c21550422340804c911d/gsw/ARDUCAM/lib/arducam_lib.rb#L9-L19) |
| GENERIC_ADCS `confirm_adcs_data` 중 관성 지향 검사 | 관성 모드, 목표 `[0,0,0,1]`, 지정 대기 60초 후 GNC 텔레메트리의 원래 QBN 성분으로 판정한다. 앞 세 성분의 절댓값은 각각 0.1 미만, 마지막은 0.9 초과여야 한다. 원문은 이 시점에 읽은 값의 조건을 확인한다. 별도로 산출하는 전체 자세 회전각과 센서 시선 오차, 지속 유지 시간에는 이 수치를 전용할 수 없다. [NOS3 구성품 소스, 커밋 01a2088](https://github.com/nasa-itc/generic_adcs/blob/01a2088629a3b05332c2457e5df8ec3d0eaceb30/gsw/GENERIC_ADCS/lib/generic_adcs_lib.rb#L186-L199) |

예를 들어 다음 명령은 두 절차로 패키지를 시험한다. 실행 뒤에는 해당 버전에 연결된 근거 URL, 실제 입력, 측정값, 판정을 시험 보고서에서 확인할 수 있다.

```bash
w=$("$run" assurance id)
"$run" assurance test "$w" live_ot/assurance/nominal.json live_ot/assurance/nos3-component-plan.json
"$run" assurance release "$w" reviewer-1
```

운용시험에서는 같은 입력 규약의 관측 한 건을 `observe` 또는 `observe-run`으로 전달한다. 구성품 검사에는 시료의 `component_test` 필드가 필요하다. 카메라 패킷을 끝까지 관측하지 못한 경우 `first_new_packet_ns`는 JSON null이고 관찰이 실제로 지속된 마지막 시각을 기록한다. 자세 시험은 지상에서 수신한 GNC 추정값으로 원본 구성품 기준을 평가한다. 해당 추정값과 독립된 42 진실값을 비교하는 시험에는 별도의 자료가 필요하다.

## 대상 임무의 근거가 확보된 경우

`assurance test WORKFLOW profile.json acceptance-plan.json`의 마지막 파일은 시험기관이 선택한다. JSON의 `limits`는 요구사항 배열이고 `samples`는 개발시험 관측 배열이다. 각 요구사항은 `id`, `metric` (`delay_ms` 또는 `attitude_error_deg`), `maximum`, `source`, `revision`, `clause`, `applicability`를 갖는다. 각 상한은 metric 이름에 표시된 단위를 쓴다. 계획에는 모든 요구사항을 다루는 시료가 있어야 한다. 보고서에는 실행에 사용한 계획 자체가 남는다. 운영 시료는 실제 측정한 항목만 평가하며 적용한 요구사항을 결과에 표시한다. 통신 자료와 자세 자료를 따로 입력할 수 있다.

시료 형식은 [분석 기준 시료](reference-observation.json)를 따른다. `generated_ns`와 `received_ns`는 **같은 데이터**의 생성 시각과 수신 시각이며 동일 시계·epoch로 환산한 정수 ns다. `target_xyzw`와 `actual_xyzw`는 같은 시각·좌표계·회전 방향 관례의 목표/실제 자세다. 위성의 자세 추정 오차와 지상 안테나 지향 오차를 서로 대신 입력하지 않는다.

완료된 SPACE 실행 결과에서 정규화한 JSONL 레코드를 쓸 경우 아래 입력 규약을 사용한다. 레코드마다 `data_id`, 해당 측정값, 시간 쌍의 `clock` 또는 자세 쌍의 `frame`이 필요하다. 기준계와 시각 동기화의 정당성은 원 데이터 생산자가 확인한다.

```json
{
  "data_id": "camera-0001",
  "clock": "aligned simulation epoch, ns",
  "records": {
    "generated_ns": {"file": "onboard.jsonl", "line": 1},
    "received_ns": {"file": "ground.jsonl", "line": 1}
  }
}
```

`assurance observe-run WORKFLOW RUN_DIRECTORY spec.json`은 실행 폴더의 `manifest.json`과 위 파일을 읽고 폴더 경계, 데이터 ID, 시계·좌표계 일치를 검사한 뒤 전남 분석기에 전달한다. 자세 입력에는 spec에도 `frame`을 넣는다. 여러 실행·시료를 같은 릴리스에 연결할 수 있다. 시뮬레이터 원본에서 JSONL로 변환한 과정도 함께 보존한다. 현재 어댑터는 정규화한 로그가 입력이며 실시간 비행 앱 배포, 임무별 로그 수집기, 통신 장애·자세제어 이상에 대한 실측 결과는 구현·시험 범위 밖이다.

## 증거 위치와 통신

시험 패키지·보고서·승인 manifest는 역할별 객체 저장소에 불변 레코드로 보관한다. 시험기관의 `test_results`·`test_samples`, 개발기관의 `received_results`·`approvals`·`releases`, 운용기관의 `handoffs`·`configurations`·`assurance_observations`를 같은 업무 ID로 조회할 수 있다. [기존 콘솔의 데이터 탭](../../console/README.md)에서도 업무별 사건을 확인할 수 있다.

실험 지휘자가 docker exec로 각 역할의 작업 시점을 정한다. 기관 사이의 패키지·보고서·영수증은 해당 역할이 기존 OMNeT++ 경로를 통해 전달한다. 업무 자료에 접근할 때에는 역할별 클라이언트 인증서를 요구한다. 기존 HTTP 탐침은 노드 상태 확인용이며 DB의 실험실 접속 설정은 기존 구성을 따른다. 대전의 승인 결과와 전남의 STAGED는 각각 배포 승인과 **지상 형상 인수**를 의미한다.

### COSMOS 원본 로그로 측정하기

`assurance observe-cosmos WORKFLOW RUN_DIRECTORY relative/tlm.bin marker.json`은 완료된 실행 디렉터리 안의 COSMOS 4 TLM 바이너리를 직접 읽는다. Python 3.10 이상과 로컬 NOS3 구성품 사전을 사용한다. 저장 후 재생한 패킷은 제외하고 파일 지문, 실제 레코드 번호, 수신 시각, 실행 manifest 지문을 보존한다. ADCS는 유효한 관성 모드 GNC 패킷에서 QBN 추정값을 읽는다.

marker에는 `procedure`, `data_id`, `start_utc_ns`, `end_utc_ns`와 다음 절차별 필드가 필요하다.

- ARDUCAM은 `request="CAM_SEND_HK_CC"`와 실제 **대기 시작** 시각을 기록한다. 검사 종료까지의 첫 새 상태 패킷 시각을 판정에 쓴다.
- GENERIC_ADCS는 `target_xyzw=[0,0,0,1]`과 실제 **목표 자세 명령** 시각을 기록한다. 60초 대기 후 지정 구간의 첫 GNC 패킷에서 모드, 유효 플래그, QBN 성분을 확인한다.

marker는 같은 실행의 시험 지휘 기록에서 제공해야 한다. 관측 패킷이 없는 단일 로그만 주어지면 수집 중단과 실제 통신 실패를 구별할 수 없어 판정을 중단한다.
