# 네트워크 구조도

| 파일 | 내용 |
| --- | --- |
| [network.drawio](network.drawio) | draw.io 파일. 페이지 2개: ① 파일럿 A·B 구조(02 설계, 24노드) ② OT/ICS 목표 구조 v0(48노드) |
| [pilot_02.png](pilot_02.png) | ① 미리보기 |
| [ot_target.png](ot_target.png) | ② 미리보기 |

**생성물이다. 그림을 직접 고치지 않는다.** 장비, 링크, 주소, 구역, 흐름은 `sot/<이름>/`의 topology·ipam·policy에서 온다. 화면 배치만 `sot/<이름>/view.yaml`에 있다. 고칠 것이 있으면 원본을 고치고 다시 생성한다. 생성기는 장비 수와 링크 수가 원본과 같은지 확인하고, 구역 바닥판이 겹치면 경고한다.

```bash
python3 tools/gen/sot_to_drawio.py sot/current_02 sot/ot_target -o docs/diagrams/network.drawio
python3 tools/gen/render_drawio.py docs/diagrams/network.drawio --page 0 -o docs/diagrams/pilot_02.png --scale 2
python3 tools/gen/render_drawio.py docs/diagrams/network.drawio --page 1 -o docs/diagrams/ot_target.png --scale 2
python3 -m pytest -q tests/gen
```

## 읽는 법

- **아이콘**: draw.io의 Citrix(legacy) 라이브러리 아이콘을 쓴다. draw.io 기본 Network 라이브러리 아이콘은 평면이라 참고 이미지 같은 입체 느낌이 나지 않는다.
- **구역 바닥판**: Purdue 수준별 색이다. L5 회색, L4 파랑, DMZ 주황, L3 초록, L2 노랑, L1 빨강.
- **단말 라벨**: `● Docker`는 실제 컨테이너다. 업무 TCP가 실제로 나와 INET 망을 지난다. `○ INET 시뮬레이션`은 트래픽 모델이 정해지기 전까지 구조 검증용이다.
- **점선 화살표**: 허용 업무 흐름이다. 화살표는 연결을 시작하는 방향이고, 라벨은 원본의 흐름 ID다.
  - 파랑: 사이트 간
  - 청록: 사이트 내부 구역 간
  - 보라: OT 내부(확장 범위)
- **회색 점선과 L0 아이콘**: 위성 본체, 챔버, 안테나처럼 모델 밖의 맥락이다.

## 레이어

draw.io에서 `보기 → 레이어`(Ctrl+Shift+L)로 켜고 끈다.

| 레이어 | 기본 |
| --- | --- |
| 구역 바닥판(Purdue 수준) | 켜짐 |
| 링크 | 켜짐 |
| 장비 | 켜짐 |
| 허용 업무 흐름 | 켜짐 |
| 차단 확인(N 흐름) | **꺼짐**. 켜면 막혀야 하는 흐름(N1–N10)이 빨간 ✕로 보인다 |
| 제목·범례·모델 밖 맥락 | 켜짐 |

## 열기

draw.io 데스크톱이나 app.diagrams.net에서 `network.drawio`를 연다. 미리보기 PNG는 `render_drawio.py`가 헤드리스 Chromium과 draw.io 공식 뷰어(viewer.diagrams.net)로 만든다. 그래서 다시 렌더링하려면 인터넷 연결이 필요하다.

## 한계

이 그림은 **설계 구조**다. 실제 관측 트래픽이 아니다. 파일럿 A·B에서 실제 Docker 트래픽을 캡처하면 관측된 경로를 이 그림에 겹쳐 그릴 수 있다. 02 §8의 원칙대로, 그때는 예정 경로는 점선, 관측한 부분은 실선으로 구분한다.
