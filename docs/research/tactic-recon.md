# Reconnaissance · 사전 구조 분석

SPARTA **ST0001** · 공격 전술 탐색 분류. 수행 범위는 제공된 로컬 소스와 시험 설정의 분석이다. 외부 시스템 탐색·계정 수집·침투 정찰 기록은 없다.

## Description

후보 수정 지점, 모드 전환 조건, 텔레메트리 메시지 식별자와 파일 전송 경로를 확인한다. 분석으로 얻은 정보가 뒤 단계의 변경 대상과 발동 조건을 결정한다.

## Preconditions

호스트의 테스트베드 및 NOS3 소스를 읽을 수 있는 연구 환경이다. 웹 콘솔의 공격자 노드가 이 파일 접근권한을 획득했다고 가정하지 않는다.

## Resources

Bash, ripgrep, Git. 분석 대상은 generic_adcs, MGR/SC, ATTACK, TRIGGER, CF/TO다.

## Step 1. ADCS의 변경 지점 확인

호스트 프로젝트 루트에서 실행하는 읽기 전용 분석 명령:

```bash
rg -n 'GENERIC_ADCS_ST_Z_BIAS_DEG|QxQ|qBiased' /home/nos3/nos3/components/generic_adcs/fsw/shared/generic_adcs_adac.c
rg -n 'science_active|science_ingest|ResearchScienceBiasActive' live_ot/scenarios/onboard_activation
```

확인 항목은 편향 쿼터니언과 곱 순서, 원시 센서값과 제어에 쓰이는 추정값의 분리, MGR 상태 유효기간이다.

## Step 2. 버스트 명령과 발동 조건 확인

```bash
rg -n 'ATTACK_SET_LOAD_CC|IntervalTicks|Burst' /home/nos3/nos3/components/attack/fsw/cfs/src
rg -n 'ground_elevation_deg|minimum|CFE_SB_TransmitMsg' live_ot/scenarios/onboard_activation/onboard_trigger_app.c
```

확인 항목은 interval_ticks=10, burst 조건, 앙각 8°, MID 0x09F0과 실제 탑재 명령 경로다.

## Step 3. 감시와 관측 경계 확인

```bash
rg -n 'threshold_deg|hold_s|max_gap_s' live_ot/scenarios/defense/adcs_guard_app.c
rg -n 'tg_limit|required_windows|burst_capacity' live_ot/scenarios/defense/to_guard.h
```

## Evidence and scope

위 명령은 소스 대조용 절차이며 과거 공격자의 정찰 셸 기록이 아니다. 공격 전개에 필요한 구성 지식과 실제로 관측한 침해 사건을 구분한다. [후보 준비](tactic-resources.md) · [환경·권한](01-environment.md).
