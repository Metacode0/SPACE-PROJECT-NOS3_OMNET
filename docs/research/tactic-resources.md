# Resource Development · 후보·부하 모듈 준비

SPARTA **ST0002** · 공격에 사용할 소프트웨어 자원을 준비하는 단계에 대한 분석적 분류. 공격 도구 구매나 외부 인프라 확보는 수행하지 않았다.

## Description

ADCS 변경 후보와 탑재 버스트 모듈을 별도 빌드해 정상 조건과 구분한다. 실제 기능 변경의 직접 매핑과 빌드 행위는 [위협 매핑](07-threat-mapping.md)에서 구분한다.

## Preconditions / Resources

NOS3 소스와 기존 빌드, Docker 이미지, GCC/CMake, Python. 후보 파일의 존재는 비행 적재나 공격 성공을 의미하지 않는다.

<h2 id="adcs">ADCS 후보 생성</h2>

1. generic_adcs의 자세 변환 함수에 Z축 편향 정의를 적용한다.
2. build.py가 MGR 과학모드 게이트와 감시용 발행 경로를 소스 오버레이로 추가한다.
3. 0° 정상본과 5°/15°/30° 후보를 별도 .so로 생성한다.
4. 빌드 manifest와 실행 시 적재 파일 해시를 대조한다.

```bash
python3 live_ot/scenarios/onboard_activation/build.py live_ot/results/onboard-activation-build8
```

출력 디렉터리가 없는 환경에서 실행한다. 기존 측정 VM의 산출물을 덮어쓰는 명령이 아니다. 상세 코드와 후보 동작은 [ADCS 절차](02-adcs.md)에 있다.

<h2 id="telemetry">텔레메트리 모듈 준비</h2>

1. ATTACK 앱의 부하 시작/중지 명령과 HK 버스트 구현을 준비한다.
2. TRIGGER 앱이 NAV에서 앙각을 계산하고 SB 부하 명령을 전송한다.
3. TO에 MID별 출력 제한 오버레이를 적용하고 대응 여부를 시작 전 설정한다.
4. 실행 모듈 해시, 설정값과 실제 발생량을 함께 남긴다.

```bash
bash live_ot/scenarios/telemetry_delay/build_attack_update.sh live_ot/results/attack-research-build
python3 live_ot/scenarios/defense/build_to.py live_ot/results/to-research-build
```

이 명령은 새 빌드 절차이며 완료된 정량 결과의 바이너리와 동일하다고 자동 간주하지 않는다. 반복시험 실행기는 별도 고정 빌드 경로를 참조한다. [텔레메트리 절차](03-telemetry.md).

## Evidence

build.log, manifest.json 또는 SHA256SUMS, 후보 모듈, 실행 디렉터리의 loaded.json/maps 기록. 파일 해시는 동일성 증거이며 승인·서명·안전성 판정의 대체물이 아니다.
