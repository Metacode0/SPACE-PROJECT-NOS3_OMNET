# Initial Access · 권한·탑재 전제

SPARTA **ST0003** · 접근 경계를 설명하는 분류. 이번 반복시험에서 계정 탈취나 인증 우회를 실행하지 않았다.

## Description

변경 가능한 개발·릴리스 작업공간과 모듈 탑재 권한이 있다는 위협 전제에서 시작한다. 정상 CFDP 기능이나 cFE ES 적재 기능의 존재만으로 초기 접근 성공을 판단하지 않는다.

## Preconditions

ADCS는 개발/릴리스 권한을 이미 보유한 상태, 텔레메트리는 ATTACK/TRIGGER가 사전 탑재된 상태다. 연구자가 부여한 환경 조건이다.

## Boundary 1. 호스트와 웹 셸

호스트 프로젝트 셸은 소스를 읽고 빌드한다. 웹 `jn-mcs` 셸은 기존 정상 관제 경로에 명령을 보낸다. 두 셸의 접근권한을 동일하게 취급하지 않는다. `atk-it`에서 개발 파일을 수정했다는 증거는 없다.

## Boundary 2. 이번 반복시험의 적재

ADCS와 텔레메트리 시험기는 모듈을 격리 실행 디렉터리에 복사하고 cFE 시작 스크립트로 적재한다. 이번 14회씩 측정의 최초 적재는 무선 CFDP 업링크가 아니다.

## Boundary 3. 별도 통합 업링크 도구

`run_adcs_cfdp_update.sh`와 `run_adcs_mission_demo.py`에는 COSMOS CFDP Class 2 → 통신 경로 → 수신 파일 → ES reload 흐름이 있다. 과거 업링크 기록과 이번 정량 결과는 별도 실행이다. 현재 변경 후보의 전체 경로 재검증을 대신하지 않는다.

## Evidence and gaps

확인 대상은 송신/수신 파일 해시, CFDP 보고서와 프로세스 maps다. 계정 획득 로그·외부 침입 증거는 없다. [환경](01-environment.md) · [ADCS 실행 절차](02-adcs.md).
