# 코드 변경과 병합

기준: 테스트베드 저장소 `3040a04`. 브랜치: `research`.

```bash
git diff --stat 3040a04..research
git diff 3040a04..research -- live_ot/scenarios console tests/live
```

## 변경 단위

| 경로 | 역할 |
|---|---|
| live_ot/scenarios/onboard_activation/ | MGR 과학모드 게이트, NAV 탑재 트리거, 모듈 빌드 |
| live_ot/scenarios/defense/ | 자세 잔차 감시·정상본 전환, TO 제한, 파일 재조립 |
| live_ot/scenarios/closed_loop/ | 실제 cFS/NOS3/42 실행·동기 관측·지표·결과표 |
| live_ot/scenarios/star_tracker/ | 센서 관측·후보 생성·기존 검증 도구 |
| live_ot/scenarios/telemetry_delay/ | ATTACK 모듈 빌드 |
| live_ot/scripts/, live_ot/nos3/nos3.sh | 시험 실행·업링크·명령 어댑터 |
| console/ | 기존 웹 시나리오 표시와 운용 경로 수정 |
| tests/live/ | 지표 계산·명령·정책 회귀검증 |
| research/external/ | 저장소 외부 NOS3 변경 패치·소스 스냅샷 |

## 외부 NOS3

`research/external/manifest.json`에 외부 기준 커밋·파일 해시를 기록한다. generic_adcs 패치는 외부 저장소 HEAD 기준이며 테스트베드 3040a04와 다른 기준이다. 패치에는 기존 작업 트리 수정 전체가 포함되므로 연구 편향 함수뿐 아니라 앱의 기존 변경도 diff에서 식별된다.

```bash
git -C /home/nos3/nos3/components/generic_adcs apply --check /home/nos3/SPACE-PROJECT-NOS3_OMNET/research/external/generic_adcs.patch
```

현재 VM에는 이미 변경이 적용되어 있으므로 이 명령의 적용 대상은 깨끗한 해당 기준 버전이다. ATTACK은 로컬 submodule Git 메타데이터가 유효하지 않아 정확한 이전 커밋 diff를 만들 수 없었다. `attack/`에 현재 소스와 LICENSE를 보존하고 원본과 직접 비교하도록 기준 미확정을 manifest에 기록한다.

## 적용 관계

1. 외부 generic_adcs의 편향 정의·구현과 ATTACK 명령/텔레메트리 구조를 맞춘다.
2. onboard_activation·defense 빌더가 해당 소스에 오버레이를 적용한다. 생성 `.so`를 소스 패치로 대체하지 않는다.
3. 실행기와 tests/live를 함께 병합한다. NOS3 이미지·기존 build·42 객체·runtime 설정은 외부 전제다.
4. 웹 파일은 동일 기준에서 Git 병합한다. 시나리오 시험 코드와 UI 변경은 별도 커밋으로 구분한다.

원본 실행 결과 디렉터리를 덮어쓰지 않는다. `matrix.py`는 고정 출력 디렉터리가 존재하면 중단하므로 새 반복시험은 별도 경로를 지정하는 개별 run 명령이나 출력 경로 수정이 필요하다.

## 저장소 범위

관리자 권한 위임 설치 스크립트, sudoers 설정, 대화 기록, 이전 전달용 보고서 생성기는 배포 범위에서 제외한다. 네트워크 구성은 기존 프로젝트의 생성된 net-up.sh와 운영 환경의 일반 권한 정책을 사용한다.
