# ADCS 자세 입력 변조 절차

**전술:** Execution · ST0004 → Impact · ST0009. 변경 후보의 실제 적재와 과학모드 조건부 실행을 측정한다.

## A0. 전제

변경 가능한 비행 소프트웨어는 `generic_adcs`다. 공격자는 개발·릴리스 권한을 이미 가졌다고 둔다. 센서 하드웨어나 센서 통신선로를 침해한 실험은 아니다.

## A1. 변경 지점

외부 소스 `components/generic_adcs/fsw/shared/generic_adcs_adac.c`와 `fsw/cfs/CMakeLists.txt`가 편향 정의와 쿼터니언 변환을 제공한다. 저장소의 `live_ot/scenarios/onboard_activation/build.py`가 별도 소스 오버레이를 생성한다.

```c
const double half_angle =
    (GENERIC_ADCS_ST_Z_BIAS_DEG * M_PI / 180.0) * 0.5;
const double qBias[4] = {0.0, 0.0, sin(half_angle), cos(half_angle)};
QxQ(qST, qBias, qBiased);
```

회전 편향은 단순히 쿼터니언 원소에 각도를 더하는 것이 아니라 회전을 합성한다. 편향된 자세 추정값으로 제어 오차를 계산하므로 제어기가 실제 몸체를 잘못 움직일 수 있다. 실제 영향값은 42 몸체 자세에서 별도로 측정한다.

## A2. 빌드

`build.py`는 `generic_adcs_app.c`에 MGR HK 구독과 과학모드 게이트, 감시용 관측값 발행을 추가한다. 설치된 원본 대신 읽기 전용 소스 오버레이를 Docker 빌드에 마운트한다.

```bash
python3 live_ot/scenarios/onboard_activation/build.py live_ot/results/onboard-activation-build8
python3 live_ot/scenarios/defense/build_adcs_guard.py live_ot/results/defense-adcs-guard-build5
```

이 명령은 해당 출력 디렉터리가 없는 환경에서만 실행한다. 기존 측정 VM에는 이미 생성되어 있다. 산출물은 `adcs-science-{0,5,15,30}.so`, `adcs_guard.so`, 소스와 바이너리 해시 manifest다.

## A3. 배치·실행 경로

이번 부분시험은 후보 모듈을 격리된 `/tmp/cpu/cf`에 배치하고 cFE 시작 스크립트로 적재한다. 후보의 최초 적재는 CFDP 업링크가 아니다.

```text
소스 오버레이 → adcs-science-N.so → generic_adcs.so로 시험 디렉터리에 복사
→ cFE ES 적재 → 실제 ST/IMU 입력 → ADCS 계산 → 반작용휠 → 42 자세
```

과거 통합 전송 도구는 `live_ot/scripts/run_adcs_cfdp_update.sh` 및 `run_adcs_mission_demo.py`다. COSMOS CFDP → 수신 파일 → ES 적재 경로와 이번 14회 부분시험은 별개 실행이며 결과를 혼합하지 않는다.

## A4. 공격 활성화

`closed_loop/observe.c`는 시작 후 25초에 공통 관성지향 사전 조건을 설정하고 120초에 MGR 과학모드·CONUS 활성화와 SC RTS31 시작 명령을 보낸다. 실제 활성화 시각은 로그에서 읽는다.

`onboard_activation/policy.h`의 조건:

```text
MGR mode == 3
AND science status == 3 (OVER_CONUS)
AND region enabled == 1
AND 0 <= MGR HK age <= 25초
AND ADCS current mode == inertial mode
```

MGR HK는 10초 주기다. 기존 5초 유효기간 때문에 공격 게이트가 반복 해제되는 문제를 25초로 수정했다. 25초는 시험 설정이며 표준 임계치가 아니다. 이번 시험에서 실제 궤도 영역 자동 진입은 사용하지 않았다.

## A5. 300초 실행 명령

```bash
python3 live_ot/scenarios/closed_loop/run.py live_ot/results/adcs-research-30-no-response --bias 30 --defend 0 --duration 300
python3 live_ot/scenarios/closed_loop/run.py live_ot/results/adcs-research-30-response --bias 30 --defend 1 --duration 300
```

각 명령은 새 출력 디렉터리를 사용한다. 정상 조건은 `--bias 0 --defend 1`, 편향 조건은 5/15/30이다. 실제 완료된 14회 기록은 `closed-loop-final-matrix/r*/`에 있다.

## A6. 단계별 증거

| 단계 | 파일 | 확인값 |
|---|---|---|
| 후보 생성 | build manifest | 소스·모듈 SHA-256 |
| 적재 | loaded.json, maps-last.txt | 적재 모듈 및 파일 식별 |
| SC 실행 | mission_commands.jsonl | RTS31 실행 비트 |
| 공격 활성화 | science_gate.jsonl | active와 monotonic 시각 |
| 탐지·전환 | adcs_guard.jsonl | alarm, reload_requested, normal_mode_target_confirmed |
| 실제 자세 | Sc.csv | 몸체 쿼터니언과 모의시각 |
| 영향 지표 | summary.json | 최대·평균·초과 시간·복구 확인 시간 |
