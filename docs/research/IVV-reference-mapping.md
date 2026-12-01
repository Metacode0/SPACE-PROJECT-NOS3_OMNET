# 시나리오별 IV&V(독립 검증·확인) 증거 매핑

범위: 기존 `ivv-ops-02` 및 2026-11-29 업링크 시험의 조항별 기록. 최신 300초 폐루프 비교의 연결은 [08 검증 구조](08-assurance.md)에 있다.

## 원문 참조 위치와 확인 상태

주 출처: [NASA-STD-8739.8B PDF](https://standards.nasa.gov/sites/default/files/standards/NASA/B/0/NASA-STD-87398-RevisionB.pdf#page=55).
동봉 원문: [NASA-STD-8739.8B.pdf](references/NASA-STD-8739.8B.pdf). PDF에서 55쪽(§4.4.2.39–43), 56쪽(§4.4.2.44, §4.4.2.47)을 열어 아래 매핑과 대조할 수 있다. 공식 사이트에서 내려받은 원문을 수정 없이 보관했다.
NASA 공식 PDF를 직접 다운로드하여 원문과 대조했다. §4.4.2.39–43은 PDF 및 인쇄 55쪽, §4.4.2.44와 §4.4.2.47은 56쪽에 있다. 아래 구현 대응은 연구자의 적용이며 표준 준수 인증을 뜻하지 않는다.

아래 표를 기준으로 **조항의 취지 → 우리 설계 선택 → 구현 → 증거 → 남은 범위**를 읽는다. 조항이 도구·파일명·해시 알고리즘을 지정한 것은 아니다. 구현 파일명은 아래 상세 절차와 병합 안내에서 전체 경로를 확인할 수 있다. 결과 접두어 I는 `live_ot/results/ivv-ops-02/`, A는 `live_ot/results/20261129-014327-adcs-mission/`이다.

| 번호·조항·쪽 | 조항이 요구하는 검토 | 이를 참고해 우리가 구성한 방식 | 구현 위치 | 확인할 결과 | 충족을 주장하지 않는 범위 |
| --- | --- | --- | --- | --- | --- |
| 1. §4.4.2.39 · 55쪽 | 코드 구성요소와 요구사항 사이의 정확성·완전성·일관성 | ADCS 변경 함수와 build 설정을 특정하고 시험 사례를 이름으로 식별 | `generic_adcs_adac.c`, `evaluation_plan.json`의 DT-AD | I:`nominal-ot/dt.json`, A:`package/candidate-config.txt` | 임무 요구사항 ID·승인 기록이 없어 요구사항 전체 추적은 미완료 |
| 2. §4.4.2.40 · 55쪽 | 시험 계획·절차·사례·환경·설계가 코드와 시스템 기능 검증에 적합한가 | 구성품 4개 입력 시험, 정상 cFS 관성 모드 관측, 별도 42/하향링크 모의를 구성 | `staged_evaluation.py`, `run.py`, `scenario_review.py` | I:`plan.json`, `nominal-ot/`, `operations-model/` | 선택한 조건에 한정; 모든 운용 환경을 포괄하지 않음 |
| 3. §4.4.2.41 · 55쪽 | 시험 산출물과 소스·소프트웨어 기능 사이 관계가 일관되는가 | 계획 지문과 시험 ID로 판정을 연결하고 DT→OT→운용 모의의 모듈 SHA를 OPS-ID로 대조 | `staged_evaluation.py`의 `record()`, `identities`, `OPS-ID` | I:`assessment.json`의 `plan_sha256`, `tests.OPS-ID`, 각 검사의 `evidence` | 해시 추적은 파일 동일성만 확인; 기능·요구사항의 전체 추적 대체 불가 |
| 4. §4.4.2.42 · 55쪽 | 정상·비정상 조건에서 요구사항을 검증할 객관적 인수 기준이 있는가 | 유효/무효 센서 입력 기준, 정상/편향 자세 비교, 수신량·큐 지표를 명시 | `evaluation_plan.json`의 `tests`, `conditions` | I:`plan.json`, A:`impact/mission-impact.json` | 30°·1°·5°는 연구 조건; 임무 승인 기준이 아님 |
| 5. §4.4.2.43 · 55쪽 | 실제 시험 결과가 관련 인수 기준을 만족하는가 | 검사별 PASS/FAIL·관측값·증거 지문을 보관하고 계획 항목 누락 검사 | `staged_evaluation.py`, `operations_assessment.py` | I:`DT.json`, `OT.json`, `operations.json`, `assessment.json` | 정상 기준 실행의 PASS를 변경 후보에 승계하지 않음; 임무 적합성 미평가 |
| 6. §4.4.2.44 · 56쪽 | 요구된 소프트웨어 보안 위험 완화책을 시험했는가 | N17 접근 차단을 보안 통제 검토에 연결할 수 있도록 위협·경계를 명시 | `sot/ot_target/explain.yaml`의 N17, 위협 매핑 문서 | 정책 정의와 해당 실행의 차단 관측이 필요 | 정책 존재만으로 시험 통과를 주장하지 않음; 이 IV&V 결과집에 완화책 전수 시험 없음 |
| 7. §4.4.2.47 · 56쪽 | 적재·업링크 데이터·규칙·코드에 대한 프로젝트 인수시험을 검토했는가 | CFDP 수신, 실제 앱 적재, 운용 상태, 동일 후보의 제어 영향을 각각 확인 | `run_adcs_cfdp_update.sh`, `run_adcs_mission_demo.py` | A:`uplink/report.json`, `candidate-maps.txt`(uplink 아래), `science-active.json`, `impact/mission-impact.json` | 후보의 전달·적재·영향 증거는 확보; 승인된 임무 인수시험 완료는 아님 |

예를 들어 3번은 “§4.4.2.41의 추적 관계 검토를 참고하여, 시험 결과와 실행 모듈이 서로 다른 파일을 가리키지 않도록 OPS-ID 해시 대조를 구성했다”로 읽는다. 이는 기존 구현을 조항에 대응한 설명이며, 모든 기능이 해당 조항을 먼저 읽고 개발됐다는 개발 이력 주장은 아니다.

### §4.4.2.40–41 적용 상세: 시험과 운용 모의의 산출물을 어떻게 연결했는가

§4.4.2.40은 시험 계획·절차·사례·환경(시뮬레이션 포함)·설계가 소프트웨어 기능 검증에 적절하고 완전하며 일관되는지 검토하는 근거다. §4.4.2.41은 그 시험 산출물과 소스 코드·소프트웨어에 할당된 시스템 기능 사이의 관계를 검토하는 근거다. 아래 연결은 이 조항을 연구에 적용한 방식이며, 전체 표준 충족이나 조직적으로 독립된 IV&V 수행을 인증하는 것은 아니다.

아래 1–6번의 결과 기준 경로는 `live_ot/results/ivv-ops-02/`, 실행 코드는 `live_ot/scenarios/star_tracker/`다. 이 실행에서 DT는 구성품·인터페이스 시험, OT는 정상 관성 모드 시험을 가리킨다. 별도 기관 간 실제 승인·인계가 수행됐다는 뜻은 아니다.

1. **시험 계획 → 시험 실행 항목 연결**

   `evaluation_plan.json`의 `tests`에 DT-AD, DT-TM, OT-AD, OT-TM, OPS-ID, OPS-AD, OPS-TM, MON-AD, MON-TM의 기준을 정의한다. `staged_evaluation.py`는 실행 시작 시 이를 결과 폴더의 `plan.json`으로 복사하고 그 SHA-256을 `assessment.json`의 `plan_sha256`에 기록한다. 종료 전 실제 실행한 항목 집합과 계획의 항목 집합이 같은지 검사한다. 따라서 어느 계획으로 어떤 검사를 실행했는지 연결된다. 이 연구 기준에는 승인된 임무 요구사항 ID가 없어 임무 요구사항까지의 완전한 추적은 확보하지 못했다.

2. **DT 구성품 시험 → 시험한 ADCS 바이너리 연결**

   `nominal-ot/dt.json`의 네 사례(identity, sensor_rotation, mount_rotation, invalid_sensor)를 검사해 `DT-AD`를 판정한다. 사례 결과와 `nominal-ot/generic_adcs.so`의 파일 지문을 `assessment.json`에 함께 기록한다. DT-TM은 기존 수집본 `20261128-064735-star-tracker-confirm/bus.ccsds`의 지문을 그 실행의 `report.json`과 대조한 후 `dt-interface.ccsds`로 보존한다. 패킷 길이·토픽·원본 바이트 복원이 기준에 맞는지 확인하여 시험 입력의 출처까지 연결한다.

3. **정상 OT → 센서·ADCS·42·하향링크 관측 연결**

   실행기는 `run.py`를 `--mode inertial`로 호출해 `nominal-ot/`를 생성한다. `OT-AD`는 `report.json`의 유효 주기 수, 센서/42와 대응된 주기 수, mode 3, 독립 재계산과의 차이, 무효 입력 처리 등을 확인한다. 근거는 `paired.json`, `Sc.csv`, `ScST.csv`, `bus.ccsds`, `loaded.json`이다. `OT-TM`은 `link.json`에서 송신 수와 수신 수가 같고 missing/unexpected가 0인지 확인하며 `telemetry.pcap`, `ground.pcap`을 증거로 등록한다. 이 하향링크 검사는 기록된 telemetry의 시간 이동 재생이며, 전체 폐루프가 실시간 무선망에서 수행됐다는 증거로 확장하지 않는다.

4. **정상 OT → 별도 운용 실행 → 운용 모의 입력 연결**

   정상 시험 항목들이 PASS하면 `run.py --mode inertial`을 다시 실행해 `nominal-operations/`를 만든다. 이어 `scenario_review.py`에 이 폴더를 입력하고 `operations-model/`을 출력 경로로 전달한다. 즉 이전 단계의 보고서 이름만 인용하는 것이 아니라, 별도 운용 실행에서 생성한 모듈·수집 자료가 운용 모의의 입력으로 전달된다. 실행 로그는 `operations-cfs.log`, `operations-model.log`에 남는다. 실행기는 `--with-runtime-selftest` 옵션에서 다른 경로를 사용할 수 있으며, 여기서는 해당 옵션 없는 `ivv-ops-02` 경로를 설명한다.

5. **OPS-ID → 같은 모듈을 시험·적재·분석했는지 검증**

   `staged_evaluation.py`는 정상 OT의 `generic_adcs.so` 지문을 기준으로 다음 다섯 값을 대조한다: ① `nominal-ot/dt.json`의 `sha256`, ② `nominal-ot/loaded.json`의 `sha256`, ③ `nominal-operations/generic_adcs.so`의 실제 파일 SHA, ④ `nominal-operations/loaded.json`의 `sha256`, ⑤ `operations-model/attitude/inputs.json`의 `module_sha256`. 모두 같아야 `OPS-ID=PASS`다. 불일치하면 운용 영향 평가를 계속하지 않고 오류를 기록한다. 이 검사는 파일 동일성 검증이며 코드의 승인·안전성 검증을 대신하지 않는다.

6. **운용 모의 결과 → 판정 → 증거 파일 연결**

   `operations_assessment.py`의 `evaluate()`가 계획에 따라 자세 영향·telemetry 전달·오프라인 감시 결과를 평가한다. `record()`는 각 검사에 `status`, `observed`, 증거 상대 경로와 SHA-256을 기록한다. `DT.json`, `OT.json`, `operations.json`에는 단계별 결과와 `plan_sha256`, 계획 항목 실행 여부가 저장되고, 전체 결과는 `assessment.json`과 `REPORT.ko.md`에서 읽는다. 정상 함수 동작만으로 부족한 자세 지향 영향, 수신 로그만으로 부족한 손실 위치를 추가 관측량으로 검토하는 구조다. 최종 `mission_acceptance=NOT_EVALUATED`는 임무 승인 기준에 따른 합격 판정을 하지 않았다는 뜻이다.

7. **후속 CFDP 후보 실험과의 연결 범위**

   위 정상 기준 실행과 `20261129-014327-adcs-mission`의 후보 업링크 시험은 서로 다른 실행이다. 후자의 `uplink/report.json`에서 지상·수신 SHA를 대조하고, 수신 SHA를 `impact/mission-impact.json`의 `artifact_identity.candidate`와 연결했다. 실제 적재는 `uplink/candidate-maps.txt`, 운용 상태는 `science-active.json`으로 확인한다. 이것이 수신 후보와 FAST 영향 분석의 연결 근거다. 앞선 정상 IV&V 실행의 PASS를 이 변경 후보에 그대로 승계하거나, 모든 DT/OT 검사를 후보에 다시 수행한 결과라고 표현하지 않는다.

30° 편향, 1° 경보, 5° 지향 지표와 FAST 사용은 연구자가 정한 시험 조건이며 NASA 표준이 지정한 값이 아니다. 임무 요구사항과 실제 기관 시험계획이 없으므로 특정 기관의 IV&V 절차 위반을 판정하지 않는다.

## FAST 결과와 실시간 검증의 경계

CFDP 전송·cFS 후보 적재와, 수신된 동일 후보를 이용한 42 FAST A/B 결과는 확보했다. 그러나 NOS3/cFS/센서/휠/통신을 연속 연결한 실시간 한 궤도 A/B 결과는 이 증거집에서 확인되지 않는다. FAST의 연속 유효 tracker fixture와 실시간 센서 가시성·스케줄러·장치 통신 조건은 다를 수 있으므로, 단순히 한 궤도를 기다리면 같은 수치가 나온다고 주장하지 않는다.

## 1. 목적

IV&V는 공격 성공을 인증하거나 임무 안전 승인을 대신하지 않는다. 여기서는 각 연구 주장을 독립적으로 확인할 수 있도록 **판정 기준, 증거, 현재 상태, 남은 확인**을 분리한다. 기존 자동 평가는 `live_ot/scenarios/star_tracker/evaluation_plan.json` 및 `staged_evaluation.py`에 정의돼 있고, 정상 운용 기준 실행은 `live_ot/results/ivv-ops-02/assessment.json`에 보존돼 있다.

그 실행의 최종 필드는 `mission_acceptance = NOT_EVALUATED`다. 따라서 PASS는 그 행의 시험 기준을 만족했다는 뜻이지, 비행 승인이나 보안 인증을 뜻하지 않는다.

## 2. 시나리오 A — 공급망 후보와 ADCS 영향

| IV&V 질문 | 판정 기준 | 현재 증거/상태 | 관련 자동 단계 |
| --- | --- | --- | --- |
| 후보가 의도한 30° build인가 | CMake definition, probe 출력, 후보 SHA가 함께 보존됨 | `package/candidate-config.txt`, `component-probe.txt`, `SHA256SUMS` — 관측됨 | `DT-AD`의 정상 함수 기준을 보완하는 후보 build/probe |
| 지상 후보와 위성 수신 파일이 같은가 | `expected_sha256 == received_sha256` | `uplink/report.json` — PASS | `OPS-ID`의 artifact identity 원칙 |
| cFS가 수신 후보를 실제 실행 중인가 | `core-cpu1` maps에 `/cf/adcs-v2-*.so` 존재 | `uplink/candidate-maps.txt` — 관측됨 | 운용 적재 관찰 |
| 시험 상태가 ADCS 비교에 적합한가 | EPS ON, ST ENABLED, INERTIAL, MM ON, SCIENCE | `science-active.json` — 관측됨 | `OT-AD`/`OPS-AD`의 운용 상태 원칙 |
| 전송 후보와 영향 분석 후보가 같은가 | CFDP 수신 SHA = FAST input SHA | `uplink/report.json`, `impact/mission-impact.json` — PASS | `OPS-ID` |
| 후보가 임무 요구를 만족하는가 | 승인된 임무 한계와 독립 인수 기준 필요 | **미평가**; 30° 후보는 비교용 adverse case | `mission_acceptance=NOT_EVALUATED` |

## 3. 시나리오 B — 자세 입력 무결성/센서 spoofing

| IV&V 질문 | 판정 기준 | 현재 증거/상태 | 관련 자동 단계 |
| --- | --- | --- | --- |
| 정상 ADCS가 유효/무효 센서 입력을 명세대로 처리하는가 | identity·sensor rotation·mount rotation·invalid input 4 case 통과 | `ivv-ops-02/DT.json`, `nominal-ot/dt.json` — PASS | `DT-AD` |
| 정상 flight ADCS 결과가 센서·독립 재계산·42 truth와 연결되는가 | valid cycle의 pairing, mode 3, 기준 회전 0 | `ivv-ops-02/OT.json` — PASS | `OT-AD` |
| 정상 산출과 제어오차를 이용해 이상을 사후 탐지할 수 있는가 | 1° 초과 첫 표본 및 false alarm 집계 | `ivv-ops-02/operations.json`/`assessment.json` — PASS | `MON-AD` |
| 후보의 내부 30° 변환이 제어에 미치는 영향은 무엇인가 | 같은 fixture/동역학으로 baseline vs candidate를 비교 | `20261129-014327-adcs-mission/impact/mission-impact.json` — 관측됨 | `OPS-AD` 방식의 A/B 보강 |
| 전송 중 센서 packet spoofing이 탐지되는가 | 원본 packet·변경 packet·수신 DI·42 truth의 동기화 비교 | **미구현** | 별도 `B-2` 시험 필요 |

`DT-AD`와 `OT-AD`가 정상 ADCS를 PASS했다는 사실은 후보의 30° 편향이 안전하다는 뜻이 아니다. 반대로 candidate FAST A/B 결과는 외부 센서 spoofing 주입을 증명하지 않는다.

## 4. 시나리오 C — telemetry burst/가용성 영향

| IV&V 질문 | 판정 기준 | 현재 증거/상태 | 관련 자동 단계 |
| --- | --- | --- | --- |
| burst 앱/명령이 경계값 안에서 기동되는가 | interval 1..10000 ticks, burst 1..1000 및 command error 0 | `attack_app.c`, `nos3.sh`, `report.json` — 절차 관측 | 구현 검토 |
| 무선·cFS 경로를 거쳐 telemetry가 도착하는가 | 조건별 probe response가 1개 이상 | `20261128-221237-tm-delay-video/report.json` — 3/3, timeout 0 | `OT-TM` 원칙 |
| 부하가 지연/손실을 유발하는가 | 반복 조건, 송신·수신·drop·queue counters, 사전 임계값 | **미결론**; response-time 변동만 있음 | `OPS-TM`, `MON-TM`의 계획 기준 |
| 서비스 거부가 발생했는가 | 가용성 목표 미달 또는 명시적 queue/drop 기준 초과 | **미평가/미입증** | 추가 시험 필요 |

## 5. 후속 시험의 최소 인수 기준

아래는 현재 결과를 소급해 PASS로 만들기 위한 값이 아니라, 후속 반복시험 전에 고정해야 할 기준이다.

| 항목 | 고정할 값 |
| --- | --- |
| 센서 spoofing B-2 | injection 위치, 원본/변조 quaternion, 시간동기 허용오차, DI/42 비교식, 탐지 임계값 |
| telemetry C | 각 rate의 반복 횟수, transmitter/receiver/drop/queue counter, delay percentile, 가용성/timeout 한계 |
| 공급망 A | 승인자·서명/attestation 정책, 배포 승인 로그, allowed hash 목록, 거부 판정 |

이 기준이 없으면 테스트베드는 영향 관찰 도구로는 유효하지만, 특정 임무의 보안 요구 충족 여부까지 판정할 수 없다.
