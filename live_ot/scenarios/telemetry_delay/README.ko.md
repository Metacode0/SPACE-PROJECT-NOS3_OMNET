# NOS3·OMNeT 텔레메트리 burst 지연 시험

이 시험은 안테나 이득, 지향 오차, 강제 LOS를 사용하지 않는다. 변경하는 조건은 cFS `ATTACK`
앱이 생성하는 HK burst뿐이다.

```text
attack-v2.so 빌드
  → CFDP Class 2 업링크 및 SHA-256 대조
  → SAMPLE 슬롯에 기준 ATTACK 시작·중지 후 업링크 후보 ATTACK 시작
  → 정상 카메라 응답시간 3회
  → burst 10, 50, 100에서 각각 응답시간 3회
  → 부하 정지 후 회복 응답시간 3회
  → cFS 재시작으로 후보 언로드 우회 및 SAMPLE 원상복구 확인
```

`INTERVAL_TICKS=10`은 벽시계 100 ms마다 한 burst를 뜻한다. 현재 10/50/100 burst는
각각 초당 약 100/500/1000 HK 패킷이다. burst 패킷은 마지막 장치
상태를 재사용해 Software Bus로 내보내므로 UART나 장비 모의기를 부하시켜 결과를 섞지 않는다.

부하 시작과 정지는 실제 무선 명령이다.

```bash
live_ot/nos3/nos3.sh attack-load 10 50
live_ot/nos3/nos3.sh attack-stop
```

전체 실행:

```bash
live_ot/scripts/run_nos3_tm_delay.sh \
  live_ot/results/$(date +%Y%m%d-%H%M%S)-tm-delay
```

`report.json`의 `status`는 실행기에 구현된 절차 검사 결과다. `delay_observed`는 단순 중앙값
비교이며 과부하 원인을 입증하지 않는다. 새 `evidence-review.json`은 증거 부족을
`INCONCLUSIVE`로 기록한다. 기존 결과의 `load_sent`, `load_received_delta`는 null이므로
그 차이로 손실을 계산하면 안 된다. 복구 확인도 SAMPLE 슬롯에 한정되며 전체 런타임 상태는 미검증이다.

현재 cFE 실행 이미지는 32개 앱 슬롯을 시작 파일 앞쪽 앱들이 모두 사용해 뒤쪽 `ATTACK` 시작
행까지 도달하지 못한다. 실행기는 기존 상태를 보존하기 위해 `SAMPLE`을 잠시 중지하고 기준
`/cf/attack.so`를 시작·중지해 기준 경로를 검증한 다음 CFDP로 올린 별도 파일을 시작한다.
현 NOS3/cFE 이미지는 업링크한 동적 모듈을 `CFE_ES_STOP_APP`으로 언로드할 때 core-cpu1이
139로 종료되는 문제가 있다. 따라서 측정 후 cFS 컨테이너만 재시작하고, 초기 시작 테이블이
`/cf/sample.so`를 다시 로드했는지 프로세스 매핑으로 확인한다. 기준 `/cf/attack.so`는 교체하지 않는다.
