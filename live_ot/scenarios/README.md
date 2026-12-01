# NOS3·OMNeT 시나리오

## 시나리오를 따로 실행하는 기준

| 시나리오 | OMNeT++ | NOS3/cFS | 실행기 | 무엇을 바꾸는가 |
|---|---|---|---|---|
| ADCS 센서 계산 업데이트 | 실제 live 우주 링크 | 실제 `GENERIC_ADCS`·CF·MGR·EPS·Star Tracker 앱 | `scripts/run_adcs_mission_demo.py` | 후보를 CFDP로 보내고 SCIENCE·INERTIAL 운용, 42 FAST 영향, 다음 AOS와 원상복구 확인 |
| 텔레메트리 burst 지연 | 실제 live 우주 링크 | 실제 ATTACK·TO·카메라 앱 | `scripts/run_nos3_tm_delay.sh` | ATTACK 후보를 CFDP로 보내고, 안테나 조건 없이 단계별 HK burst의 큐 지연 측정 |
| ADCS 폐루프 영향 | 네트워크 없음 | 빌드된 ADCS 모듈과 42 사용 | `star_tracker/closed_loop/run.py` | 정상과 +30° 등가 조건의 자세 동역학 비교 |
| 옛 `version_ops` 재현 | 독립 소형 OMNeT 링크 | 자체 cFE 앱 | `star_tracker/version_ops/execute.py` | 연구용 `version_report` 교체; 실제 generic_adcs·CFDP 증거로 사용하지 않음 |

앞의 두 live 시나리오는 한 번에 섞어 실행하지 않는다. 공통으로 `run.sh up`, 호스트
`net-up.sh`, `run.sh sim`까지 띄운 뒤 원하는 실행기 하나만 호출한다. ADCS 업데이트의 파일 위치와
결과 판정은 [전용 절차](star_tracker/version_ops/ADCS_CFDP_UPDATE.ko.md)에 있다.

## 텔레메트리 지연 시나리오

`live_ot/scripts/run_nos3_tm_delay.sh`는 `up`, 호스트 `net-up.sh`, OMNeT 시작 뒤 실행한다.
기준 `ATTACK` 앱은 cFE 시작 이미지의 `/cf/attack.so`이며, 실행기는 별도 빌드한
`attack-v2-실행ID.so`를 CFDP Class 2로 실제 업링크한 다음 `ATTACK`을 reload한다.

후보 앱은 정식 cFS 명령 `ATTACK_SET_LOAD_CC(INTERVAL_TICKS, BURST)`와
`ATTACK_STOP_LOAD_CC`로만 제어한다. 예전 `/tmp/spychain` FIFO 우회는 제거했다. 기본 설정은
안테나 지향 오차와 강제 LOS를 사용하지 않고 burst만 독립변수로 둔다. 4 Mbps 하향링크에서
정상, burst 10·50·100, 회복 조건마다 같은 `ARDUCAM CAM_EXP3_CC` 명령부터 응답 TM까지의
end-to-end 시간을 재며, ATTACK 생성·지상 수신 수와 timeout도 함께 보존한다.

경로는 `COSMOS → CryptoLib → OMNeT S-band → radio-sim → cFS`이고, 종료 시 항상
`/cf/attack.so`로 rollback한다. 결과 디렉터리의 `report.json`에는 해시, CFDP, 실제 실행
매핑, 조건별 중앙·최대 지연, 수신 수와 손실 징후가 들어간다. LOS 복구 시험은 이 burst
시험과 섞지 않고 별도 시나리오로 둔다.

이 과부하 시험은 구현되어 있으며 안테나 이득·지향 오차를 독립변수로 사용하지 않는다. 기본
`INTERVAL_TICKS=10`, burst 10·50·100은 각각 약 100·500·1000 HK packets/s를 생성한다.
