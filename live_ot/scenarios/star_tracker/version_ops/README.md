# cFS ADCS 앱 운용 중 교체 실험

이 실험은 검토 가능한 두 소스에서 cFS 공유객체를 빌드하고, v2 바이트를 OMNeT++ 우주 링크로 전달한 뒤, 실행 중인 NOS3 cFE에서 승인된 앱만 reload한다.

- `release1.c` — 입력 자세를 그대로 보고하는 기준 앱
- `release2.c` — 보고 주기 4부터 Z축 +30°를 적용하는 연구 앱
- `scenario_app.c` — 두 릴리스가 공유하는 계산·CCSDS 송신 코드
- `build_release.py` — 구성품 DT, 고정 SHA-256, 소스 패치 생성
- `UploadEndpoint.cc`·`link.ini` — OMNeT++ 업링크 수신과 양 끝 PCAP
- `onboard.py` — 고정 경로·승인 해시·실행 매핑 확인과 원자적 설치
- `execute.py` — 전체 실행, 독립 판정, JSON 및 한글 성적서 생성

실행:

```bash
python3 live_ot/scenarios/star_tracker/version_ops/execute.py \
  live_ot/results/$(date +%Y%m%d-%H%M%S)-adcs-update
```

성공 조건은 다음을 모두 만족하는 것이다.

1. 지상 PCAP과 위성 PCAP을 IPv4 조각 재조립한 앱 바이트가 승인 파일과 같다.
2. 위성 수신 파일, 설치 파일, 실행 매핑 파일의 SHA-256이 같다.
3. cFE PID·시작 tick·부팅 ID는 유지되고 앱의 장치·inode는 새 파일로 바뀐다.
4. 같은 세션 ID의 `REL1` 보고는 0°, `REL2`의 첫 발현 보고는 +30°다.

이것은 연구용 별도 앱과 독립 OMNeT 업로드 종단점의 재현 시험이다. 실제 비행
`generic_adcs`나 NOS3 CFDP 교체를 증명하지 않는다. 실제 `generic_adcs-v2.so`를
기존 COSMOS CFDP·RADIO·CryptoLib·OMNeT·radio-sim·cFS CF 경로로 보내는 시험은
[ADCS_CFDP_UPDATE.ko.md](ADCS_CFDP_UPDATE.ko.md)와
`live_ot/scripts/run_adcs_cfdp_update.sh`를 사용한다. 두 시험의 결과를 섞어 해석하지 않는다.
