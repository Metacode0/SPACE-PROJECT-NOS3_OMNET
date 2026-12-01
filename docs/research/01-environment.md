# 환경·권한·시험 경계

| 항목 | 실제 구성 |
|---|---|
| 대상 | NOS3의 cFS 기반 비행 소프트웨어 `generic_adcs`, ATTACK, CF, TO, MGR, SC |
| 개발 셸 | Ubuntu 호스트 `/home/nos3/SPACE-PROJECT-NOS3_OMNET` |
| 외부 소스 | `/home/nos3/nos3`; 42는 `/home/nos3/.nos3/42` |
| 도구 | Bash, Python 3, GCC/CMake, Docker, cFE ES/SB, SHA-256 |
| 실행 이미지 | `ivvitc/nos3-64:20251107` |
| 위협 전제 | 개발·릴리스 권한 또는 변경 모듈의 사전 탑재 권한을 이미 가짐 |
| 미실행 전제 | 계정 탈취, 인증 우회, CFDP 취약점 악용 |
| 웹 셸 | `jn-mcs`의 관제 명령 경로. 개발 호스트 셸과 동일한 파일 접근권한으로 취급하지 않음 |

## 명령 실행 위치

다음 문서의 build/run 명령은 호스트 프로젝트 루트에서 실행한다. 웹 셸에서 소스 변조와 빌드까지 수행했다는 기록은 없다.

```bash
cd /home/nos3/SPACE-PROJECT-NOS3_OMNET
```

웹 콘솔의 `jn-mcs`에서 기존 관제 경로의 NOOP 명령 형태:

```bash
python3 /sim/ot_sim.py nos3 10.30.20.12 7701 'CFS_RADIO TO_NOOP'
```

이 명령은 정상 명령 경로 확인이며, 수정 모듈 업링크나 권한 획득 명령이 아니다.

## 부분시험 경계

ADCS는 실제 센서·제어기·구동기·42 동역학의 폐루프이며, 시작 조건은 시험 드라이버가 실제 MGR/SC에 명령한다. 텔레메트리는 실제 탑재 TRIGGER/ATTACK/CF/TO를 실행하되 NAV 입력은 통제된 시험 패킷이다. 두 시험 모두 Docker `--network none` 내부의 격리 실행이며 OMNeT 무선 경로를 통과하지 않는다.
