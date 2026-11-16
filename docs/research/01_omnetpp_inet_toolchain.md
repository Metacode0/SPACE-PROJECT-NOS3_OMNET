# 01. OMNeT++ / INET 툴체인 1차 출처 조사

- 조사 기준일: 2026-11-04
- 범위: 네트워크 디지털 트윈 프로젝트에서 쓸 OMNeT++ / INET 툴체인의 사실관계(버전, 라이선스, 재현성, 검증, 구조, 에뮬레이션, 결과 처리, RNG, Python/IDE, 토폴로지 임포트, 생태계, 인용)
- 출처 표기: 본문 끝의 **출처 목록** ID를 대괄호로 표기합니다. `[L*]`은 로컬 설치본의 파일 또는 명령 출력(읽기 전용으로 확인), `[W*]`는 공식 웹/GitHub 1차 출처입니다. 논문은 DOI를 직접 적었습니다. 모든 DOI는 Crossref API(`api.crossref.org/works/<DOI>`)로 제목, 저자, 연도를 대조했습니다.
- 버전 날짜는 GitHub Releases API의 `published_at`(UTC) 값입니다 [W1][W8]. 로컬 WHATSNEW에 적힌 월과 다르면 그 차이를 함께 적었습니다.

## 0. 로컬 환경 스냅샷 (1차 출처: 로컬 파일)

| 항목 | 값 | 출처 |
|---|---|---|
| OMNeT++ | `omnetpp-6.0.3` | `~/omnetpp-6.0.3/Version` [L1] |
| OMNeT++ 빌드 설정(실효값) | `WITH_QTENV=no`, `WITH_OSG=no`, `WITH_PARSIM=no`, `PREFER_SQLITE_RESULT_FILES=no`, `WITH_NETBUILDER=yes`, `CC=clang`, `SHARED_LIBS=yes`. `configure.user`에는 `WITH_QTENV=yes`라고 적혀 있지만 마지막 configure가 `./configure WITH_QTENV=no WITH_OSG=no WITH_OSGEARTH=no`로 실행되었습니다. `lib/liboppqtenv*.so`는 2026-05-22의 이전 빌드에서 남은 파일이고, 나머지 lib는 2026-07-27에 빌드되었습니다. | `Makefile.inc`, `config.log`, `configure.user`, `ls -la lib/` [L4] |
| OMNeT++ 도구 버전 문자열 | `Version: 6.0.3, build: 240223-17fcae5ef3, edition: Academic Public License -- NOT FOR COMMERCIAL USE` | `opp_scavetool help` 출력 [L11] |
| INET | `v4.5.4` 태그(커밋 `0a1d409`, 2024-10-29), `out/clang-release`에 release 모드만 빌드됨(`src/libINET.so`만 있고 `_dbg`는 없음) | `git describe`, `git log` [L28], `ls` |
| INET 피처 상태 | 활성 94개, 비활성 10개. `.oppfeaturestate`가 `.oppfeaturestate.default`와 동일(5절 참조) | `opp_featuretool list` [L18] |
| 호스트 커널 | `6.6.87.2-microsoft-standard-WSL2`, `/dev/net/tun` 있음, `tun` 모듈 로드됨, `CONFIG_TUN=m`, `CONFIG_VETH=y`, `CONFIG_NET_NS=y`, `CONFIG_PACKET=y`, `CONFIG_NET_SCH_NETEM=m`, `CONFIG_NET_SCH_ETF=m`, `# CONFIG_NET_SCH_TAPRIO is not set`, `# CONFIG_NET_SCH_CBS is not set` | `/proc/config.gz`, `lsmod` [L26] |
| MPI | `mpirun`/`mpicc` 없음. `setcap`은 있음(`/usr/sbin/setcap`) | `which` [L26] |
| Python 3.12 호환성 | 6.0.3의 `opp_charttool`과 `opp_fingerprinttest`를 실행하면 `SyntaxWarning: invalid escape sequence`가 출력됨(동작은 함) | 명령 실행 출력 [L11] |

---

## 1. 최신 릴리스, INET↔OMNeT++ 호환성, 업그레이드 판단

### 1.1 OMNeT++ 릴리스 (GitHub Releases API, 2026-11-04 조회) [W1]

| 버전 | 공개일(UTC) | 상태 | 주요 내용(릴리스 노트 요약) |
|---|---|---|---|
| 6.0.3 (설치본) | 2024-02-23 | 정식 | 유지보수 릴리스, 커널 성능 개선, IDE를 Eclipse 4.30 / CDT 11.4 / PyDev 11.0으로 갱신 [L2][W1]. 로컬 WHATSNEW 제목은 "OMNeT++ 6.0.3 (January 2024)"입니다 [L2]. |
| 6.1.0 | 2024-10-08 | 정식 | ini 섹션 `abstract=true`, `@enum` 값 검증, 크래시 시 스택 트레이스, 실험적 `omnetpp.ned` 패키지(Python에서 NED 탐색), `python/requirements.txt`, `.venv` 자동 활성화, `install.sh` 신설. NaN 표현 차이로 생기던 핑거프린트 불일치 수정, 기록되지 않은 통계가 핑거프린트에 섞이던 문제 수정 [W6] |
| 6.2.0 | 2025-07-12 | 정식 | Qtenv를 Qt 6.x로 전환(`install.sh` 재실행 필요), IDE 디버거를 LLDB(LSP4E DAP)로 전환, `record-scalar-results`/`record-vector-results` 옵션, Cmdenv `-S` 옵션과 `cmdenv-log-*` 옵션, `opp_python_repl`과 `omnetpp.repl`, `omnetpp.test` 패키지, `opp_featuretool`이 불일치를 하드 에러로 보고. Install Guide에 WSL 지침과 "opp_env를 권장 설치 방법으로" 추가 [W5] |
| 6.3.0 | 2025-11-12 | 정식 | 핑거프린트 ingredient `g`(control info)와 `b`(message contents) 추가. `cCommBuffer`/`parsimPack()`을 `WITH_PARSIM=no` 빌드에서도 쓸 수 있게 됨. Cmdenv가 abstract config 실행 거부 시 0이 아닌 exit code를 반환하도록 수정 [W4] |
| 6.4.0 | 2026-05-07 | 정식 | Neumaier 보정 합산 도입(통계값이 미세하게 달라질 수 있음). 시간가중 필터가 마지막 구간을 빠뜨리던 버그 수정. 결과 파일 기본 정밀도를 14자리에서 17자리로 변경. 플러그형 RNG 매니저(`cIRngManager`/`cRngManager`). `pyeval()`/`pycode()` NED 함수. 단위 문법 변경(`1s200ms`는 `1s 200ms`로 써야 함). `DatarateChannel` 통계 이름 변경(`throughput`→`averageThroughput` 등). `opp_fingerprinttest` 대폭 개편(`-f/-F` ingredient 필터, 분할 실행 등). NixOS 지원(`.opp_shell/flake.nix`). Eclipse 2026-03, JDK 25 [W3] |
| 6.4.0aipre2 | 2026-05-27 | **pre-release** | LLM 통합 기술 프리뷰: Qtenv 채팅, MCP 서버, 선택적 JIT C++ 인터프리터(샌드박스 필요). Linux x86_64와 macOS aarch64만 지원 [W7] |
| **6.5.0 (최신 정식)** | **2026-10-29** | 정식(Latest) | 주로 버그 수정. `unused-entry-check` 옵션 추가(효과 없는 설정 항목을 기본값 `warning`으로 보고). count/totalCount 기록 모드에 단위가 붙던 버그(#1513) 수정. `addResultRecorders()`로 동적 추가한 통계가 `warmup-period`를 무시하던 버그(#1522) 수정. `@unit(x)` 파라미터에 dB 값을 대입하면 이제 에러. Pandas 3 지원. Install Guide가 `uv` 기반 venv로 변경. Eclipse 2026-09, SQLite 3.54.1 [W2] |

- OMNeT++ 7.x 정식 릴리스는 GitHub Releases 목록에 없습니다 [W1]. INET 4.5 WHATSNEW에는 "단일 프로세스 내 동시 시뮬레이션은 OMNeT++ 7.0 preview 2 이상이 필요한 실험 기능"이라고 적혀 있습니다 [L12].

### 1.2 INET 릴리스 (GitHub Releases API) [W8]

| 버전 | 공개일(UTC) | OMNeT++ 요구사항(릴리스 노트 원문) | 주요 내용 |
|---|---|---|---|
| 4.5.4 (설치본) | 2024-10-30 | 4.5 계열: "This version requires OMNeT++ 6.0 or later" [L12] | OMNeT++ 6.1 호환 수정(enum 관련), 메모리 누수 수정, `inet_run_*_tests` 명령 추가, `python/requirements.txt` 추가, Python 3.12 이스케이프 오류 수정 [L12][W11]. 4.5.3은 `@enum` 문제로 철회(yanked)되었습니다 [L12]. |
| 4.6.0 | 2026-02-20 | "Requires OMNeT++ 6.2 or later." [W10] | QUIC, Ethernet 10BASE-T1S(PLCA), IPsec(IPv4), MRP(링 이중화) 신규. gPTP 재구현과 clock 모델 정밀화(fs 해상도 권장). Ethernet 모듈을 `*MacPhy`로 개명, `crcMode`를 `fcsMode`/`checksumMode`로 개명(비호환). `ExternalEnvironment`/`ExternalProcess`/`ExternalApp`와 네임스페이스 격리 에뮬레이션, `RealTimeScheduler` 견고성/타이밍 개선. RIP, OSPF, BGP 튜토리얼. `ModuleDump`, `SimulationCpuUsageMeasurer`, 파일명 파라미터의 `${configname}` 등 치환 지원. Python 라이브러리에 "자동 시뮬레이션 비교(발산 지점 탐지)" 추가 [W10] |
| **4.7.0 (최신)** | **2026-07-07** | "Requires OMNeT++ 6.4 or later." [W9] | IPv6 성숙화: `Ipv6NetworkConfigurator`, MLDv2, PIM over IPv6, DAD, PMIPv6, MP-BGP. **STP/RSTP 대폭 수정**(파라미터 개명, 결과 변화 가능). **BGP lifecycle 지원**(shutdown/crash/restart 후 세션 재수립), Adj-RIB-In, 철회 시 재선택. OSPFv3 패킷 serializer(PCAP 기록, 에뮬레이션, 바이트 단위 핑거프린트 가능). `GroupedRngManager`(`rng-grouping`). **`L2NetworkConfigurator`가 첫 포트만 설정하던 버그 수정**. TCP PMTUD, 위성/GNSS 모빌리티 [W9] |

참고로 GitHub의 v4.5.2 공개일은 2023-08-29이지만 로컬 WHATSNEW에는 "INET-4.5.2 (August 2024)"라고 적혀 있습니다. 미확인 절에 기록했습니다 [W8][L12].

### 1.3 조합 검증 매트릭스 (opp_env 데이터베이스, 2026-11-04 `main`) [W13]

opp_env 패키지 DB의 `get_all_inet_released_versions()`에 적힌 조합입니다.

| INET | 허용 OMNeT++ (opp_env) |
|---|---|
| 4.7.0 | 6.5.\*, 6.4.\*, 6.4.0aipre2 |
| 4.6.0 | 6.5.\*, 6.4.\*, 6.3.\*, 6.2.\*, 6.4.0aipre2 |
| 4.5.4 | 6.3.\*, 6.2.\*, 6.1.\*, 6.0.\* |

opp_env CHANGES(0.36.2.260916)에는 "inet-4.5.4 turned out not to work with omnetpp-6.4 (nixos-26.05's ffmpeg-8 dropped avcodec_close(), still used by INET's VoipStream feature), so that combination was removed"라고 적혀 있습니다 [W12]. 즉 4.5.4는 **OMNeT++ 6.4 이상과 조합할 수 없는 상태로 관리됩니다**. 이 제약은 opp_env 환경에서 VoipStream 피처를 켰을 때의 빌드 문제입니다.

### 1.4 업그레이드가 타당한가 (근거 기반 판단)

사실(출처):
1. 설치본(6.0.3 / 4.5.4)은 최신(6.5.0 / 4.7.0)보다 OMNeT++는 4개 minor, INET은 2개 feature release 뒤처져 있습니다 [W1][W8].
2. 4.5.4는 6.4 이상과 함께 쓸 수 없고(opp_env 기준), 4.7.0은 6.4 이상을 요구합니다 [W9][W13]. 따라서 INET 4.7로 가려면 OMNeT++도 함께 올려야 합니다.
3. 디지털 트윈에 직결되는 수정이 6.4~6.5와 4.6~4.7에 몰려 있습니다. 결과 정확성 쪽은 시간가중 필터의 마지막 구간, warmup 처리, count 단위, 17자리 정밀도입니다 [W2][W3]. 장애 시나리오 쪽은 BGP lifecycle과 STP/RSTP 정확성입니다 [W9]. 구성 쪽은 `L2NetworkConfigurator`의 전 포트 설정 버그 수정과 IPv6 configurator입니다 [W9]. 에뮬레이션 쪽은 `RealTimeScheduler` 개선과 `ExternalApp`, 네임스페이스 격리입니다 [W10]. 재현성 쪽은 `unused-entry-check`, RNG 매니저/그룹핑, `opp_fingerprinttest` 개편입니다 [W2][W3][W9].
4. 대신 비호환 변경이 많습니다. `crcMode`→`fcsMode`, `EthernetMac`→`EthernetMacPhy` 계열, STP `maxAge`→`configuredMaxAge`와 RSTP `helloTime`→`helloInterval`, xMIPv6→Mipv6, BGP 타이머의 XML→NED 이동, `1s200ms` 단위 문법, `DatarateChannel` 통계명이 바뀌었습니다 [W3][W9][W10]. 여러 릴리스 노트가 결과 변화 가능성을 명시합니다(Neumaier 합산, gPTP/clock, CBS/TAS, STP/RSTP, MPLS 초기화 순서) [W3][W9][W10]. **핑거프린트와 통계 기준선은 다시 잡아야 합니다.**
5. 생태계도 최신 조합으로 이동했습니다. Simu5G v1.8.0은 "requires INET-4.7.0 and OMNeT++ 6.4.0"이라고 명시하고 [W29], Veins 5.4는 INET 4.6.0/4.7.0과 OMNeT++ 6.4.0 호환을 명시합니다 [W30].

판단(의견): **새로 시작하는 디지털 트윈 프로젝트라면 OMNeT++ 6.5.0 + INET 4.7.0을 opp_env로 고정하는 것이 타당합니다.** 단 6.5.0은 공개 6일차이고, opp_env가 inet-4.7.0에 6.5 지원을 추가한 것도 2026-10-30입니다 [W12]. 그래서 처음에는 6.4.0 + 4.7.0을 비교 기준으로 함께 돌려 결과 차이를 확인하는 것을 권장합니다. 로컬 6.0.3 / 4.5.4는 기존 자산이나 비교용 baseline으로만 유지하는 편이 낫습니다. 4.5.x 계열의 후속 패치(4.5.5 등)는 GitHub Releases에 없습니다 [W8].

---

## 2. 라이선스

### 2.1 OMNeT++: Academic Public License(APL) v1.1

- 배포본 `doc/License`는 "ACADEMIC PUBLIC LICENSE version 1.1, Copyright (C) 2003, 2010, 2015 Andras Varga"입니다 [L3]. 6.5.0 태그의 `doc/License`와 바이트 단위로 동일함을 `diff`로 확인했습니다 [W22].
- 핵심 조항 §1(인용, 발췌): "Permission is hereby granted to use the Program free of charge for noncommercial purposes, including teaching and academic research at universities, colleges and other educational institutions and personal non-profit purposes. For using the Program for commercial purposes, including but not restricted to consulting activities, design of commercial hardware or software networking products, and joint research with a commercial entity, government-funded, EU-funded, military or similar research projects, you have to contact the Author or visit www.omnest.com for an appropriate license." [L3]
- 전문(Preamble): 영리 환경("for-profit" environment where research is conducted to develop or enhance a product), 상용 서비스 제공, 정부/EU 재원·군사 연구 참여에는 상용 라이선스(OMNEST)가 필요하다고 설명합니다. 평가 목적의 "reasonably limited period" 사용은 허용됩니다 [L3].
- §3(b): 수정본이나 파생 저작물을 배포하면 "licensed as a whole at no charge to all third parties under the terms of this License"여야 합니다. 즉 GPL과 유사한 copyleft입니다 [L3].
- 로컬 도구 배너에도 "edition: Academic Public License -- NOT FOR COMMERCIAL USE"라고 표시됩니다 [L11].
- omnetpp.org 라이선스 페이지의 본문은 배포본 v1.1과 문구가 다릅니다. 예를 들어 "when a commercial company uses OMNeT++ to participate in a research project"이고 버전 번호가 없습니다 [W20]. 법적 기준은 배포본에 포함된 `doc/License` v1.1로 보는 것이 안전합니다(의견).

### 2.2 OMNEST (상용 대안)

- OMNEST 라이선싱 FAQ: "OMNEST and OMNeT++ are mostly identical except for licensing, branding, and the presence of extra components and features in OMNEST." [W21]
- 같은 FAQ의 내용입니다. 기업에서 시뮬레이션을 빌드, 디버그, 실행하는 개발자와 연구자는 상용 라이선스가 필요하고, 결과만 보는 팀원은 필요 없습니다. 대학의 산업체 연구와 정부·군사 연구에는 상용 라이선스가 필요합니다. 임베딩이나 자체 배포에는 맞춤 라이선스가 필요합니다 [W21].
- omnest.com 푸터의 저작권자 표기는 "Cogitative Software FZE"입니다 [W21 사이트]. 가격은 공개되어 있지 않습니다.

### 2.3 INET: LGPL-3.0

- `LICENSE.md` = "GNU Lesser General Public License, Version 3, 29 June 2007" [L13]. 소스 헤더는 `SPDX-License-Identifier: LGPL-3.0-or-later`입니다(예: `Ipv4NetworkConfigurator.cc`, `ExtLowerEthernetInterface.ned`) [L13].
- 주의(의견): INET 자체는 LGPL이지만 OMNeT++(APL) 위에서만 실행됩니다. 그래서 프로젝트의 성격(산업체 공동연구, 정부 과제 등)이 APL §1의 상업적 사용에 해당하면 **INET이 LGPL이어도 OMNEST 라이선스 검토가 필요합니다** [L3][W21].
- 관련 라이선스: opp_env는 LGPL-3.0 [W12], Veins는 GPL-2.0 [W30], CoRE4INET은 LGPL-3.0 [W31](GitHub 라이선스 메타데이터)입니다. Simu5G README는 OMNeT++가 APL이며 라이선스 취득은 사용자 책임이라고 명시합니다 [W29].

---

## 3. opp_env와 공식 Docker 이미지

### 3.1 opp_env란

- README: "`opp_env` is a powerful tool that allows for the easy and automated installation of OMNeT++ simulation frameworks and models, including dependencies like INET Framework and OMNeT++ itself. It can install any version of OMNeT++ and INET, as well as currently selected versions of Veins, SimuLTE, Simu5G and other models." [W12]
- **Nix 기반**입니다: "`opp_env` relies on Nix ... provides isolation between different versions of dependencies and allows for reproducible builds." 지원 플랫폼은 Linux, macOS, Windows 11의 WSL2입니다 [W12].
- 설치: `pip install opp-env`(Ubuntu에서는 venv 권장)를 실행하고, Nix는 nixos.org 설치기 사용을 권장합니다 [W12 INSTALL.md].
- 최신 릴리스는 `0.36.2.261030`(2026-10-30)입니다 [W12].

### 3.2 버전 고정 방식

- 프로젝트별 Python 디스크립터(`opp_env/database/{omnetpp,inet,simu5g,veins,...}.py`)가 버전마다 다음 항목을 선언합니다: 다운로드 URL과 git 태그, `required_projects`(의존 버전 범위), `nix_packages`, `patch_commands`, `build_commands`, 그리고 `nixos` 기반 버전 [W13][W14].
- OMNeT++ 버전별 NixOS 기준선은 `22.11`(6.0 미만), `23.05`(6.0.x), `24.11`(6.1.x), `25.05`(6.2~6.3), `26.05`(6.4 이상)입니다. 주석: "TO ENSURE REPRODUCIBILITY, IT MUST NOT BE CHANGED FOR EXISTING VERSIONS. IT MUST BE A TAG" [W14]. 워크스페이스 템플릿에 `flake.lock`(22.11 ~ 25.11)이 들어 있습니다 [W12 repo tree].
- opp_env가 OMNeT++를 빌드할 때 바꾸는 설정: `WITH_OSG=no`, `WITH_OSGEARTH=no`, `WITH_PARSIM=yes`(MPI 없이; 주석 "we need WITH_PARSIM (but not MPI) for the "d" fingerprint ingredient to work"), 6.1 이상에서는 `.venv` 생성 후 `pip install -r python/requirements.txt` [W14].
- opp_env가 INET을 빌드할 때 켜는 피처: `Z3GateSchedulingConfigurator`(4.4 이상), `VoipStream`(4.3 이상), `TcpLwip`(4.3.0 이상). 함께 들어가는 Nix 패키지는 `z3`, `ffmpeg-headless`, `python3`입니다 [W13]. **로컬 기본 피처 상태(이 세 피처 모두 비활성)와 다르므로**, opp_env 빌드와 로컬 빌드의 피처 집합은 같지 않습니다 [L18][W13].
- `install` 명령은 기본적으로 "isolated mode"로 실행됩니다(`--no-isolated`로 해제). `--nixless-workspace`를 쓰면 Nix 없이 호스트 패키지로 설치하며, 이 경우 버전 보장은 없습니다 [W15].

### 3.3 워크스페이스 사용법 [W12][W15]

```bash
mkdir workspace && cd workspace && opp_env init
opp_env install inet-4.7.0 omnetpp-6.5.0     # 의존 OMNeT++를 명시해 고정
opp_env shell inet-4.7.0                      # 격리된 셸
opp_env run inet-4.7.0 -c 'cd inet-4.7.0/showcases/... && inet'   # 비대화형 실행 (run은 현재 디렉터리를 바꾸지 않음)
opp_env run inet-4.7.0 --smoke-test           # 기존 설치에 스모크 테스트
```
- `run` 도움말 예시(원문): `opp_env run omnetpp-6.0.3 -c 'cd omnetpp-6.0.3/samples/aloha && ./aloha'`, `opp_env run inet-4.5.0 --smoke-test`. 'run'도 "runs the session in isolated mode"입니다 [W15].
- "You cannot use the packages you installed via `opp_env` outside of `opp_env shell` or `opp_env run`." [W12]
- `inet-git@branch` 형태로 git 브랜치 체크아웃 설치도 가능합니다(개발용) [W15].

### 3.4 설치본 버전 지원 여부

- `omnetpp-6.0.3`: DB에 `"6.0.3*"`(modernized)로 등록되어 있습니다 [W14].
- `inet-4.5.4`: OMNeT++ 6.0.\*~6.3.\*와 조합 가능합니다 [W13]. 따라서 `opp_env install inet-4.5.4 omnetpp-6.0.3`로 현재 조합을 Nix 기반으로 재현할 수 있습니다(DB 기준 판단이며 실제 설치는 수행하지 않았습니다).
- `inet-4.7.0` + `omnetpp-6.5.0`: CHANGES 0.36.2.261030에 "add omnetpp-6.5 support to ... inet-4.7.0, inet-4.6.0"이라고 적혀 있습니다 [W12].

### 3.5 공식 Docker 이미지

- **현재 공식**: `docker pull ghcr.io/omnetpp/opp_env`. INSTALL.md에 "This image is the same as the one we use for generating the WSL2 image"라고 적혀 있고 [W12], CHANGES 0.36.2.261030에 따르면 PyPI 릴리스 직후 자동으로 빌드, 게시됩니다 [W12].
- `github.com/omnetpp/dockerfiles`에는 `omnetpp-base`, `omnetpp`, `inet`, `omnetpp-gui`, `inet-gui`, `ci-base`, `ci-inet` 등의 Dockerfile이 있습니다 [W16]. 다만 Docker Hub `omnetpp/omnetpp`의 최신 태그는 `u22.04-6.0`(2022-07-29), `omnetpp/inet`의 최신 태그는 `o6.0-4.4.1`(2022-07-29)로 **갱신이 멈춰 있습니다** [W16 Docker Hub API].
- INET 4.5.4의 CI는 `ghcr.io/inet-framework/ci-inet:6.0.1-230320` 이미지를 사용했습니다 [L14]. 현재 master CI는 Docker 대신 `ubuntu-latest`에 apt로 의존성을 설치하고 OMNeT++ `omnetpp-6.x` 브랜치를 체크아웃해 빌드합니다 [W17].

---

## 4. 검증 및 회귀 시험 수단

### 4.1 핑거프린트 (OMNeT++ 커널)

- `fingerprint = <hash>/<ingredients>`를 지정하면 커널이 해시를 계산하고, 종료 시 기대값과 다르면 에러를 냅니다. 여러 개를 콤마로 나열하면 모두 일치해야 하고, 공백으로 구분한 대안값 중 하나만 맞으면 통과합니다(플랫폼 간 부동소수점 차이 대응). `fingerprint-events`, `fingerprint-modules`, `fingerprint-results`로 범위를 필터링할 수 있습니다. 프로그램에서는 `cFingerprintCalculator::addExtraData()`로 값을 추가할 수 있습니다(`x` ingredient) [L5 §15.4.1].
- 6.0.3 매뉴얼의 ingredient 목록: `e` 이벤트 번호, `t` 시뮬레이션 시간, `n` 메시지 이름, `c` 클래스명, `k` kind, `l` 패킷 비트 길이, `o` control info 클래스명, `d` 메시지 데이터, `i` 모듈 id, `m` 모듈 full name, `p` 모듈 full path, `a` 모듈 클래스명, `r` 추출한 난수, `s` 스칼라, `z` 통계, `v` 벡터, `x` extra data, `y` display string, `f` canvas figure, `0` clean hasher [L5 §15.4.1.1].
- 6.3.0에서 `g`(message control info)와 `b`(message contents: 시간과 송수신 모듈에 무관하며 `parsimPack()`으로 직렬화)가 추가되었습니다 [W4]. 6.5.0 매뉴얼 소스(`ch-testing.tex`)에도 반영되어 있습니다 [W24].
- 따라서 "tplx"는 **시간(t) + 모듈 경로(p) + 패킷 길이(l) + extra data(x)**입니다 [L5].
- `d` ingredient와 parsim: 6.0.x에서 `d`는 직렬화에 parsim 버퍼를 쓰므로 `WITH_PARSIM`이 필요합니다(opp_env 주석) [W14]. 6.3부터는 `cCommBuffer`가 parsim 빌드와 무관하게 포함됩니다 [W4]. **로컬 6.0.3은 `WITH_PARSIM=no`이므로 `d`/`b` ingredient는 사용하지 않는 것이 안전합니다**(추론, 실행 확인 안 함) [L4][W14].

### 4.2 `opp_fingerprinttest`

- 6.0.3 사용법: CSV 열은 working directory, 실행할 명령, 시뮬레이션 시간 제한, 기대 fingerprint, 기대 결과, tags입니다. `-m/-x`는 정규식 필터, `-t`는 병렬 스레드 수(기본값은 CPU 수), `-r`은 반복 횟수, `-e`는 실행 바이너리 지정입니다 [L11].
- 6.4.0에서 대폭 개편되었습니다. 추가된 옵션: `-f/-F`(ingredient 종류 필터/제외), `--show-passed`, `--show-runtime`, `-c/--calculator`, `-s/--release`, `-n/-i`(테스트 분할), `-l/--logfile`. fingerprint group도 지원합니다 [W3].

### 4.3 INET의 핑거프린트 체계

- `tests/fingerprint/*.csv`(examples, showcases, tutorials, ethernet 등)와 `fingerprinttest` 스크립트로 구성됩니다. 스크립트는 `inet_fingerprinttest --directory $INET_ROOT`를 감쌉니다 [L15].
- README 원문: "a passing fingerprint tests means that the simulation model logic works the same as before. However, a passing test does not guarantee that e.g. result recording has not changed. Fingerprints are fragile to NED changes and parameter value changes." [L15]
- INET 확장 ingredient(`FingerprintCalculator.h`의 `INET_FINGERPRINT_INGREDIENTS "~UNID"`) [L16]:
  - `~`: 네트워크 통신 필터. 패킷 이벤트 중 **송신 노드와 수신 노드가 다른 경우만** 해시에 넣습니다(노드 내부 이벤트 제외).
  - `U`: 패킷 update 이벤트 제외.
  - `N`: 송수신 네트워크 노드 경로.
  - `I`: 송수신 인터페이스 경로.
  - `D`: 패킷 바이트(`peekAllAsBytes()`/bits). 직렬화된 실제 페이로드를 해시합니다.
- INET CSV는 4종 ingredient를 함께 씁니다: `tplx;~tNl;~tND;tyf` (예: `87cf-952a/tplx;48c6-665e/~tNl;e8e2-932a/~tND;ef88-5542/tyf`) [L15]. 스크립트는 "use the '-F tyf' option to exclude graphical (tyf) fingerprints, as they are not regularly kept up to date"라고 안내합니다 [L15].
- Python 쪽 `inet.test.fingerprint`: `all_fingerprint_ingredients = ["tplx", "~tNl", "~tND", "tyf"]`, baseline 비교, `find_fingerprint_trajectory_divergence()`로 발산 지점을 탐색합니다 [L16].
- 의미(추론): `~tNl`과 `~tND`는 노드 내부 모듈 구조를 리팩터링해도 노드 간 트래픽이 같으면 변하지 않습니다. 디지털 트윈에서 "외부에서 관측 가능한 동작"을 회귀 기준으로 삼기에 적합한 이유입니다 [L16].

### 4.4 `opp_test` (OMNeT++)

- `.test` 파일 하나에 NED, C++, ini와 PASS 기준(`%contains`, `%contains-regex` 등)을 묶는 자기완결형 테스트입니다. crash, 런타임 에러, 0이 아닌 exit code, 출력 불일치를 FAIL로 판정합니다. 제어 스크립트(`runtest`)는 모델별로 작성해야 합니다 [L5 §15.2].
- 6.2.0에서 `%equals`, `%not-equals`, `%equals-regex`, `%no-default-inifile`, `%stacksize`가 추가되었고, 핵심 로직이 Python 라이브러리 `omnetpp.test`로 분리되었습니다 [W5]. 6.4.0에서 `%round-numbers`가 추가되었습니다 [W3].
- INET `tests/module`(261개 항목), `tests/unit`(58개), `tests/packet`, `tests/protocol`, `tests/queueing` 등이 `runtest`/`opp_test` 기반입니다 [L17 디렉터리 확인].

### 4.5 스모크, 통계, 검증 테스트

- 매뉴얼 정의 [L5]:
  - 스모크 테스트(§15.3): 일정 시간 실행하면서 crash나 에러가 없는지만 봅니다.
  - Validation(§15.7.1): 실측, 이론, 다른 시뮬레이터의 기준값과 비교합니다.
  - Statistical regression(§15.7.2): 시드를 바꿔 여러 번 실행하고 t-test(평균)와 F-test(분산)로 이전 분포와 같은지 확인합니다.
- INET 4.5.4 구현 [L17][L25]:
  - `inet_run_smoke_tests`: 기본적으로 run #0만 실행합니다 [L12].
  - `inet_run_statistical_tests`(`python/inet/test/statistical.py`): 현재 `.sca` 스칼라를 별도 저장소 `github.com/inet-framework/statistics`(CI에서 clone)의 저장값과 `DataFrame.equals`로 **정확히 일치하는지** 비교합니다. 불일치하면 최대 상대오차 항목을 보고하고 `.diff`를 생성합니다. 매뉴얼의 t/F-test 방식과는 다릅니다.
  - `inet_run_validation_tests`(`validation.py`): TSN frame replication 성공률(해석해 대비), asynchronous shaper/CBS 종단 지연(해석적 계산 및 CoRE4INET 결과 대비) 등을 `accuracy=0.01` 상대 허용오차로 판정합니다.
  - 그 외 `inet_run_{chart,feature,module,packet,protocol,queueing,sanitizer,speed,unit,release,all}_tests`가 있습니다 [L17 `bin/`].

### 4.6 INET CI (GitHub Actions)

- **v4.5.4 태그 기준** `.github/workflows/` [L14]:
  - `build-and-tests.yml`: PR(master)과 평일 21:00 cron에 실행. native(debug/release)와 cross(windows/macosx × debug/release) 빌드. `fingerprints` 잡은 debug/release × split 4. `other-tests`는 module, unit, packet, queueing, protocol. `more-tests`는 `inet_run_validation_tests`. 모든 잡이 `ghcr.io/inet-framework/ci-inet:6.0.1-230320` 컨테이너에서 돕니다.
  - `featuretests.yml`: 토요일 16:00, 16분할.
  - `statistical-tests.yml`, `chart-tests.yml`: 토요일 16:00.
- **현재 master** [W17]:
  - 테스트 종류별로 분리된 워크플로가 있습니다: `build-{linux,macos,windows}`, `fingerprint-tests`, `statistical-tests`, `validation-tests`, `feature-tests`, `module/packet/protocol/queueing/unit-tests`, `chart-tests`, `coverage-tests`, `enforcement-tests`, `check-pull-request`, `check-sealing`.
  - `fingerprint-tests.yml`은 push/PR에서 OMNeT++ `omnetpp-6.x` 브랜치를 체크아웃하고, `opp_repl`을 `pip install "opp_repl @ git+https://github.com/omnetpp/opp_repl.git@github_ci"`로 설치한 뒤 `opp_run_fingerprint_tests --load $INET_ROOT -p inet -m $MODE --no-build --split-count 4 --split-index N`을 실행합니다. 주석: "INET's inet.opp gives the store, the ingredients (tplx, ~tNl, ~tND) and the CPU time limit".
- 관련 신규 도구(2026) [W18][W19]:
  - `omnetpp/opp_repl`: "An interactive Python REPL for OMNeT++ — run simulations, compare results, optimize parameters, and run a wide range of regression tests. Provides an MCP server for AI assistants." smoke, fingerprint, statistical, comparison, speed, chart, sanitizer, feature 테스트를 지원합니다.
  - `omnetpp/opp_ci`: opp_env(환경), opp_repl(테스트), opp_ci(오케스트레이션)의 3계층 스택입니다.

---

## 5. INET 구조 및 구성 기능

### 5.1 노드 아키텍처 (계층적 상속) [L19]

- `NodeBase` → `LinkLayerNodeBase` → `NetworkLayerNodeBase` → `TransportLayerNodeBase` → `ApplicationLayerNodeBase` → `StandardHost` / `Router`.
- `NetworkLayerNodeBase` 파라미터: `hasIpv4 = default(true)`, `hasIpv6 = default(false)`, `hasGn = default(false)`. `ipv4: <default("Ipv4NetworkLayer")> like INetworkLayer if hasIpv4`처럼 조건부 서브모듈과 `typename`으로 교체할 수 있습니다.
- `Router`: `hasOspf`, `hasRip`, `hasBgp`, `hasEigrp`, `hasPim`, `hasDhcp` 스위치를 둡니다. `ospf: <default("Ospfv2")> like IOspf`이므로 typename으로 Ospfv3로 바꿀 수 있습니다. `hasTcp = default(hasBgp)`입니다.
- `EthernetSwitch`: `hasStp = default(false)`, `spanningTreeProtocol = default("Stp")`(Rstp 선택 가능), `macTable: MacForwardingTable`, `bridging: firstAvailable("Ieee8021dRelay","MacRelayUnit")`.
- TSN 노드: `TsnDevice extends StandardHost`, `TsnSwitch extends EthernetSwitch`, `TsnClock extends GptpMaster`.

### 5.2 `Ipv4NetworkConfigurator` [L20][W26]

- NED 문서: "assigns IPv4 addresses and sets up static routing for an IPv4 network ... It can also optimize the generated routing tables by merging routing entries." 실제 노드 설정은 각 노드의 `Ipv4NodeConfigurator`가 initialization stage 2 이후에 적용합니다.
- 파라미터(기본값): `config = xml("<config><interface hosts='**' address='10.x.x.x' netmask='255.x.x.x'/></config>")`, `assignAddresses=true`, `assignUniqueAddresses=true`, `assignDisjunctSubnetAddresses=true`, `addStaticRoutes=true`, `addDefaultRoutes=true`, `addSubnetRoutes=true`, `addDirectRoutes=true`, `optimizeRoutes=true`, `dumpTopology/dumpLinks/dumpAddresses/dumpRoutes=false`, `dumpConfig=""`(생성 결과를 XML로 덤프한 뒤 재입력해 재사용 가능).
- 알고리즘: `@networkNode` 속성을 가진 모듈로 그래프를 만들고, 링크 가중치를 bitrate에 반비례하게 매겨 Dijkstra로 정적 경로를 구합니다. 주소 템플릿(`10.0.x.x`)을 서브넷 단위로 채웁니다. 경고 원문: "Using manual routes and static route generation together may have unwanted side effects, because route generation ignores manual routes."
- XML 요소: `<interface>`(선택자 `@hosts`, `@names`, `@towards`, `@among`, 파라미터 `@address`, `@netmask`, `@mtu`, `@metric`, `@groups`, `@add-static-route`, `@add-default-route`, `@add-subnet-route`), `<wireless>`, `<route>`, `<multicast-group>`, `<autoroute>` 등.
- 4.7.0: 두 configurator 모두 CIDR 표기와 `addRemoteRoutes`/`addManualRoutes`를 지원하고, `Ipv6NetworkConfigurator`/`Ipv6NodeConfigurator`가 추가되었습니다 [W9].
- 기타 configurator(4.5.4): `Ipv4FlatNetworkConfigurator`, `Ipv6FlatNetworkConfigurator`, `NextHopNetworkConfigurator`, `HostAutoConfigurator`, L2 계열 `L2NetworkConfigurator`, `MacForwardingTableConfigurator`, `StreamRedundancyConfigurator`, `FailureProtectionConfigurator`, TSN 게이트 스케줄러(`EagerGateScheduleConfigurator`, `TSNschedGateScheduleConfigurator`, `Z3GateScheduleConfigurator`, `AlwaysOpenGateScheduleConfigurator`) [L27].

### 5.3 IPv6

- 4.5.4: `Ipv6` 피처 활성, `hasIpv6` 스위치, `Ipv6FlatNetworkConfigurator`, xMIPv6, RIPng(`Rip` `mode @enum("RIPv2","RIPng")`), OSPFv3, EIGRP IPv6 PDM(`EigrpIpv6Pdm`)이 있습니다 [L18][L27].
- 4.7.0: IPv6 lifecycle, 멀티캐스트 포워딩, MLDv2, PIM over IPv6, DAD, ICMPv6 Redirect, PMIPv6, MP-BGP, IPsec IPv6가 추가되어 "substantially closer to feature parity with IPv4"라고 설명됩니다 [W9].

### 5.4 라우팅 프로토콜 (4.5.4 소스 디렉터리 `src/inet/routing/`) [L27]

- `ospfv2`, `ospfv3`, `bgpv4`, `rip`(RIPv2/RIPng), `eigrp`, `pim`(DM/SM), `aodv`, `dsdv`, `dymo`, `gpsr`가 있습니다. MPLS(LDP, RSVP-TE)는 `networklayer/{mpls,ldp,rsvpte}`에 있습니다.
- 피처 의존성: `Bgpv4` requires `Ipv4 Ospfv2 TcpInet`, `Ospfv3` requires `Ipv4 Ipv6`, `Eigrp` requires `Ipv4 Ipv6`, `Rip` requires `Ipv4 Udp` [L18].
- IS-IS 디렉터리는 INET 4.5.4에 없습니다 [L27].
- 4.5.4 BGP는 IPv4 전용이고, IPv6(MP-BGP)와 lifecycle은 4.7.0에서 추가되었습니다 [W9].

### 5.5 STP/RSTP, 802.1Q VLAN, TSN

- `Ieee8021d` 피처("STP and RSTP"): `linklayer/ieee8021d/{stp,rstp,relay,...}`가 있습니다 [L18][L27]. 4.7.0에서 Proposal/Agreement 핸드셰이크, TCN BPDU storm 수정, 파라미터 개명이 이루어졌습니다 [W9]. MRP(링 이중화)는 4.6.0에서 추가되었습니다 [W10].
- `Ieee8021q` 피처: `linklayer/ieee8021q/`(태그 삽입/검사, `Ieee8021qFilter`, CBS, TAS, ATS shaper), `linklayer/vlan/{VlanReqMapper,VlanIndFilter}`, VLAN을 인식하는 `MacForwardingTable`("VLAN ID: numeric value, 0 means no vlan"), 예제 `examples/ethernet/vlan`이 있습니다 [L27].
- TSN 피처 설명: "time synchronization, per-stream filtering, traffic shaping, gate scheduling, stream redundancy, failure protection, etc." [L18]. User's Guide TSN 장: "The supported TSN features include ... time synchronization, per-stream filtering and policing, scheduling and traffic shaping, frame replication and elimination, frame preemption, cut-through switching, automatic network configuration for failure protection, stream redundancy, and gate scheduling. ... several TSN features are only partially supported." [L22]
- TSN 쇼케이스: `showcases/tsn/{timesynchronization, streamfiltering, trafficshaping, gatescheduling, framereplication, framepreemption, cutthroughswitching, combiningfeatures}` [L27].

### 5.6 ScenarioManager (장애 및 변경 스크립팅) [L21][W26]

- XML 스크립트로 정해진 시각에 명령을 실행합니다. 내장 명령: `<at>`, `<set-param>`, `<set-channel-param>`, `<create-module>`, `<delete-module>`, `<connect>`, `<disconnect>`, `<initiate>`, `<startup>`, `<shutdown>`, `<crash>`. 그 밖의 명령은 `IScriptable`을 구현한 모듈로 전달됩니다.
- 예(NED 문서 발췌): `<disconnect src-module="host[2]" src-gate="ppp[0]" />`(링크 절단), `<crash module="Router2"/>`(노드 장애), `<set-channel-param ... par="..."/>`(링크 BER, 지연 등 변경).
- 노드 lifecycle(shutdown/crash/startup)이 프로토콜별로 실제 반영되는지는 프로토콜 구현에 달려 있습니다. 예를 들어 BGP lifecycle은 4.7.0에서야 지원되었고 [W9], IPv6 lifecycle도 4.7.0에서 추가되었습니다 [W9].

### 5.7 시각화

- `visualizer/canvas/`: `IntegratedCanvasVisualizer`, `IntegratedMultiCanvasVisualizer` 아래에 `NetworkRoute`, `RoutingTable`, `PacketDrop`, `Queue`, `Statistic`, `InterfaceTable`, `DataLink`, `PhysicalLink`, `TransportConnection`, `LinkBreak`, `GateSchedule`, `StreamRedundancyConfiguration`, `FailureProtectionConfiguration`, `Mobility`, `Radio`, `Medium` 등의 CanvasVisualizer가 있습니다 [L27]. OSG(3D) 시각화는 `VisualizationOsg` 피처(로컬 비활성)입니다 [L18].
- 참고: 로컬 OMNeT++ 빌드는 Qtenv가 비활성이라 GUI 시각화를 확인할 수 없습니다(Cmdenv 전용) [L4].

### 5.8 `opp_featuretool` 로컬 상태 [L18]

- **비활성(10개)**: `NetworkEmulationSupport`, `NetworkEmulationExamples`, `NetworkEmulationShowcases`, `TcpLwip`, `VisualizationOsg`, `VisualizationOsgShowcases`, `VoipStream`, `VoipStreamExamples`, `SelfDoc`, `Z3GateSchedulingConfigurator`.
- **활성(94개, 주요 항목)**: `Ipv4`, `Ipv6`, `Ospfv2`, `Ospfv3`, `Bgpv4`, `Rip`, `Eigrp`, `Pim`, `Mpls`, `Aodv`, `Dsdv`, `Dymo`, `Gpsr`, `Ethernet`, `Ieee8021d`, `Ieee8021q`, `Ieee8021r`, `Ieee8021as`, `Ieee8021ae`, `TSN`, `TSNShowcases`, `GateScheduling`, `Clock`, `Queueing`, `ProtocolElement`, `DiffServ`, `InternetCloud`, `Tun`, `VirtualInterface`, `Ppp`, `Sctp`, `TcpInet`, `Udp`, `Rtp`, `Dhcp`, `Xmipv6`, `Ieee80211`, `Ieee802154`, `VisualizationCanvas`, `OpenMP`, 그리고 각종 Examples/Showcases/Tutorials.
- `NetworkEmulationSupport` 설명: "Support for connecting the simulation to a real network. This feature currently works on Linux systems only." 의존: `Ethernet Ipv4`. 기본값 false [L18].
- `Z3GateSchedulingConfigurator`는 외부 `libz3-dev`가 필요합니다(링커 플래그 `-lz3`) [L18].

---

## 6. 에뮬레이션 및 하드웨어 인 더 루프

### 6.1 OMNeT++ 커널 스케줄러

- `scheduler-class` 기본값은 `omnetpp::cSequentialScheduler`입니다. 설명: "This plugin interface allows for implementing real-time, hardware-in-the-loop, distributed and distributed parallel simulation." [L7]
- `cRealTimeScheduler`(커널 내장): `realtimescheduler-scaling`(전역)으로 sim time과 real time의 비율을 정합니다(예: 2는 두 배속). 구현은 monotonic clock과 `usleep`을 쓰며, 200 ms 이상 기다려야 하면 100 ms 단위로 쪼개 UI 응답성을 유지합니다. **뒤처졌을 때는 아무 조치도 하지 않습니다**(주석: "we're behind -- customized versions of this class may alert if we're too much behind, or modify basetime to accept the skew"). 따라서 따라잡을 때까지 이벤트를 몰아서 처리합니다 [L8].
- `cSocketRTScheduler`: **커널이 아니라 `samples/sockets` 예제**입니다. TCP 소켓 하나(`socketrtscheduler-port`, 기본 4242)로 외부 데이터를 주입합니다. 헤더 주석: "THIS CLASS IS JUST AN EXAMPLE -- IF YOU WANT TO DO HARDWARE-IN-THE-LOOP SIMULATION, YOU WILL NEED TO WRITE YOUR OWN SCHEDULER" [L9]. 매뉴얼 §17.6도 같은 위치를 안내합니다 [L5].

### 6.2 INET 에뮬레이션 기능

- 구성 요소(User's Guide "Network Emulation"): 동기화는 `inet::RealTimeScheduler`("socket-aware real-time scheduler")가 맡고, 통신은 `Ext~` 모듈이 맡습니다 [L22].
- `Ext` 모듈 목록(4.5.4 `src/inet/emulation/`) [L23]:
  - L2: `ExtLowerEthernetInterface`(아래쪽이 실제: 호스트 Ethernet raw socket `AF_PACKET, SOCK_RAW`), `ExtUpperEthernetInterface`(위쪽이 실제: 호스트 **TAP** 디바이스), `ExtEthernetSocket`, `ExtEthernetTapDevice`, `ExtUpperIeee80211Interface`.
  - L3: `ExtLowerIpv4`, `ExtUpperIpv4`, `ExtIpv4Socket`, `ExtIpv4TunDevice`(**TUN**), `Ext{Lower,Upper}Ipv4NetworkLayer`.
  - L4: `ExtLowerUdp`.
  - 노드에 넣는 방법: `**.host1.eth[0].typename = "ExtLowerEthernetInterface"`와 `scheduler-class = "inet::RealTimeScheduler"` [L22].
- `inet::RealTimeScheduler`: ns 단위로 동작하고, 등록된 fd에서 수신을 대기(`addCallback(fd, ...)`)합니다. 뒤처지면 `EV_TRACE << "We are behind: ..."`만 남기고 그대로 진행하며, **scaling 파라미터는 없습니다**(1:1) [L23]. 4.6.0에서 "Improved robustness and timing accuracy of the RealTimeScheduler. Reduced spurious overruns and improved behavior under host load."라는 개선이 있었습니다 [W10].
- 직렬화 요구: 실제 네트워크와 패킷을 주고받으려면 헤더 serializer가 있어야 합니다. 쇼케이스는 "the CRC and FCS need to be set to `computed` to be able to properly serialize/deserialize packets"라고 안내합니다 [L24]. 4.7.0의 OSPFv3 serializer 추가 노트도 "sent through emulation interfaces"를 명시합니다 [W9].
- `inet/showcases/emulation/` [L24]:
  - `babel`: netns와 TAP을 쓰고 실제 `babeld`와 연동.
  - `videostreaming`: TAP과 VLC.
  - `voip`: veth/loopback과 `tc netem`.
  - 4.6.0에서 `emulation/mininet`과 `emulation/webserver`(`ExternalApp`/`ExternalEnvironment`, 네임스페이스 격리)가 추가되었습니다 [W10].

### 6.3 권한 요구사항

- User's Guide: raw socket 사용에는 특별 권한이 필요합니다. 권장 방법은 `sudo setcap cap_net_raw,cap_net_admin=eip /path/to/opp_run`(그리고 `opp_run_dbg`, `opp_run_release`)이고, 대안은 root로 실행하는 것입니다. 경고: "it's generally a bad idea to start the IDE as superuser." [L22] 4.7 온라인 문서 소스도 같은 내용입니다 [W26].
- 쇼케이스 README: INET의 네트워크 네임스페이스 사용(`setns()` in `inet::NetworkNamespaceContext`)에는 `CAP_SYS_ADMIN`이 필요합니다(`sudo setcap cap_sys_admin+ep .../opp_run_release`). "This is dangerous ... it becomes a security hole" [L24]. TAP/netns 준비 스크립트는 모두 `sudo ip tuntap ...`, `sudo ip netns ...`를 사용합니다 [L24].
- 4.6.0에는 `UnsharedNamespaceInitializer`(별도 user/network namespace 생성)가 추가되었습니다 [W10]. 권한 요구가 완화되는지는 확인하지 못했습니다(미확인).

### 6.4 한계 (real-time factor 등)

- User's Guide: "the simulation must be fast enough to be able to keep up with real time. That is, its relative speed compared to real time (the simsec/sec value) must be >>1. (Under Qtenv, this can usually only be achieved in Express mode.)" [L22]
- 두 실시간 스케줄러(커널, INET) 모두 지연이 쌓였을 때의 경보나 보정 로직이 없으므로 [L8][L23], 모니터링(예: 스케줄러 lag 로깅)은 프로젝트에서 따로 구현해야 합니다(의견).
- WSL2 호스트: TUN/TAP, veth, netns, `AF_PACKET`, netem은 커널 설정상 지원되지만 `TAPRIO`/`CBS` qdisc는 미설정입니다 [L26]. WSL2 가상 NIC의 실시간 지터는 측정하지 않았습니다(미확인).

---

## 7. 결과 파이프라인, 파라미터 스터디, 배치, 병렬 실행

### 7.1 결과 파일 형식

- 기본 형식은 줄 단위 텍스트입니다. `.sca`(스칼라, 통계, 히스토그램)와 `.vec`(벡터)는 분리되고, 벡터 인덱스는 `.vci`입니다(`opp_scavetool index`). 헤더에는 run ID, 네트워크, experiment/measurement/replication 레이블, iteration 변수, 시드, 설정 등이 기록됩니다 [L5 §12.3.1][L11]. 기본 파일명은 `${resultdir}/${configname}-${iterationvarsf}#${repetition}.sca|.vec`입니다 [L7].
- 이벤트 로그 `.elog`: `record-eventlog=true`로 켭니다. 기본 경로는 `${resultdir}/${configname}-${iterationvarsf}#${repetition}.elog`이고, `eventlog-recording-intervals`, `eventlog-options`(text, message, module, methodcall, displaystring, custom), `eventlog-max-size` 기본값 10 GiB를 설정할 수 있습니다. 도구는 `opp_eventlogtool`입니다 [L7][L5 §13].
- **SQLite 출력**: "Starting from version 5.1, OMNeT++ contains experimental support for saving simulation results into SQLite database files." 켜는 방법은 `outputvectormanager-class="omnetpp::envir::SqliteOutputVectorManager"`와 `outputscalarmanager-class="omnetpp::envir::SqliteOutputScalarManager"`이고, 빌드 시 `PREFER_SQLITE_RESULT_FILES=yes`로 기본값을 바꿀 수 있습니다. 두 형식은 1:1로 대응하며 IDE와 scavetool이 둘 다 읽습니다 [L5 §12.3.2]. 관련 옵션은 `output-vector-db-indexing`(skip, ahead, after)과 `output-scalar-db-commit-freq`입니다 [L7].
- 정밀도: 6.0.3에서는 `output-scalar-precision`/`output-vector-precision` 옵션으로 정합니다(SQLite는 항상 8바이트 double) [L7]. 6.4.0부터 텍스트 결과의 기본 정밀도가 17자리입니다 [W3].
- 6.2.0: `record-scalar-results`/`record-vector-results`로 빈 파일 생성 자체를 막을 수 있습니다 [W5].

### 7.2 도구와 Python API

- `opp_scavetool`: `query`, `export`, `index` 명령. 내보내기 형식은 CSV, JSON(NumPy/Python 변형 옵션) 등 [L11].
- `omnetpp.scave` 패키지: `results`(Pandas DataFrame 반환), `chart`, `ideplot`(matplotlib 유사 API, IDE 밖에서는 matplotlib로 에뮬레이션), `utils`, `vectorops`, `analysis`(.anf 읽기/쓰기와 차트 실행) [L5 §12.4.1]. 로컬 경로는 `~/omnetpp-6.0.3/python/omnetpp/scave/` [L11].
- `opp_charttool`: .anf 파일의 `info`, `run`, `imageexport`, `dataexport`, `templates` [L11]. 6.2.0에서 raster 기본 해상도가 300 DPI로 바뀌었습니다 [W5].
- 6.5.0: Pandas 3 지원. `convert_to_base_unit`이 dBm 같은 로그 단위를 점별로 변환해 mean과 stddev를 틀리게 계산하던 버그가 수정되었습니다 [W2].

### 7.3 파라미터 스터디

- `${...}` iteration 예: `*.numHosts = ${1, 2, 5, 10..50 step 10}`. 중첩 루프로 전개되고(마지막 `${}`가 가장 안쪽), `-q numruns`, `-q runs`, `-q rundetails`로 전개 결과를 확인할 수 있습니다. 이름 있는 변수, 병렬 iteration(`!`), constraint 표현식, 사전 정의 변수(`${runnumber}`, `${repetition}` 등)를 쓸 수 있습니다 [L5 §10.4].
- `repeat = N`은 `${repetition=0..N-1}`과 같고 항상 가장 안쪽 루프입니다. `seed-set` 기본값은 `${runnumber}`이고, `${repetition}`으로 바꾸면 반복 번호가 같은 run끼리 시드를 공유합니다 [L5 §10.4.6][L7].
- run 선택: `-c <config> -r <runfilter>`, run filter 문법은 §11.8.1입니다 [L5].

### 7.4 배치 실행

- `opp_runall`: "Execute a number of OMNeT++ simulation runs, making use of multiple CPUs and multiple processes." run들을 배치로 나누고 같은 Cmdenv 프로세스 안에서 순차 실행합니다. `-j N`(CPU 수), `-b N`(배치 크기)을 지정합니다 [L11][L5 §11.19.2]. 클러스터는 HTCondor, Grid Engine 등을 안내합니다 [L5 §11.19.3].
- INET Python: `inet_run_simulations`가 있고, `inet.common.cluster`의 `dask.distributed.SSHCluster` 기반 클러스터 실행을 지원합니다(`requirements.txt`에 `dask>=2024.10.0`, `distributed`) [L17].

### 7.5 병렬 분산 시뮬레이션 (PDES)

- 지원 범위: "OMNeT++ supports the Null Message Algorithm with static topologies, using link delays as lookahead." Ideal Simulation Protocol(ISP)도 벤치마크용으로 지원하고, 동기화 없는 실행도 가능합니다. 통신은 주로 MPI를 쓰고, named pipe와 파일 기반도 있습니다 [L5 §16.3.1].
- **제약** (원문 요약) [L5 §16.3.1]:
  - 같은 프로세서에 매핑되지 않은 모듈끼리는 메시지로만 통신해야 합니다(직접 메서드 호출 금지).
  - 전역 변수를 쓰면 안 됩니다.
  - 직접 전송(direct sending)에 제한이 있습니다.
  - lookahead는 링크 지연으로 존재해야 합니다.
  - 정적 토폴로지만 지원합니다.
- 설정 옵션: `parallel-simulation`, `parsim-num-partitions`, `parsim-communications-class`(**소스 기본값 `omnetpp::cFileCommunications`**), `parsim-synchronization-class`(기본값 `omnetpp::cNullMessageProtocol`), `parsim-nullmessageprotocol-lookahead-class`(기본값 `cLinkDelayLookahead`), `parsim-nullmessageprotocol-laziness`(기본값 0.5), `fname-append-host` [L7][L5 §16.3.4].
- 구현 클래스: `cMPICommunications`, `cNamedPipeCommunications`, `cFileCommunications`, `cNullMessageProtocol`, `cIdealSimulationProtocol`, `cNoSynchronization`, `cLinkDelayLookahead`, `cAdvancedLinkDelayLookahead` [L4 `src/sim/parsim/`].
- **로컬 제약**: `WITH_PARSIM=no`이고 MPI가 설치되어 있지 않으므로 PDES를 쓰려면 재빌드해야 합니다 [L4][L26].
- INET 지원: INET WHATSNEW의 INET-4.3(January 2021) 절에 "Efficient parsim support has been added to all classes of the Packet API, including the Packet class itself, all chunk classes, and all tags."라고 적혀 있습니다 [L12]. INET 전 모델이 PDES 제약을 만족하는지는 확인하지 못했습니다(미확인). 무선 매체처럼 전역 상태를 공유하는 모델은 위 제약에 걸릴 수 있습니다(추론).
- 대안: 6.5.0에서 `unused-entry-check`는 "skipped in parallel simulation"입니다 [W25]. 처리량 확대는 PDES보다 `opp_runall`로 run을 병렬화하는 편이 단순합니다(의견).

---

## 8. RNG

- 기본 RNG 클래스는 `rng-class` 기본값 `"omnetpp::cMersenneTwister"`입니다. 소스 설명: "It can be `cMersenneTwister`, `cLCG32`, `cAkaroaRNG`, or you can use your own RNG class (it must be subclassed from `cRNG`)." [L7] 매뉴얼 §7.3.1: "By default, OMNeT++ uses the Mersenne Twister RNG (MT) ... period of 2^19937-1" [L5]. 6.5.0 매뉴얼 소스도 같습니다 [W24].
- `num-rngs`: 기본값 1. "Referencing an RNG number greater or equal to this number ... will cause a runtime error." [L7][L5 §10.5.1] 모듈 로컬 RNG를 전역 RNG에 매핑하려면 `**.gen.rng-1=3`처럼 `rng-%` 옵션을 씁니다 [W25][L5 §10.5.3].
- 자동 시드 공식: 매뉴얼 본문은 "seed = runNumber*numRngs + rngNumber"라고 쓰지만 [L5 §10.5.4], **실제 코드는 `seed = seedSet * numRngs + rngId`**입니다. `seedSet`은 `seed-set` 옵션이고 기본값은 `${runnumber}`입니다. parsim에서는 `(seedSet*numRngs + rngId)*MAX_PARSIM_PARTITIONS + parsimProcId`입니다 [L6][W25 6.5.0 동일]. 그 결과 "simulation runs participating in the study should have the same number of RNGs set"이 성립해야 합니다 [L5].
- 수동 시드는 `seed-<k>-mt = <정수>`, parsim이면 `seed-<k>-mt-p<p>`입니다 [L6][L5 §10.5.5].
- 6.x 변화:
  - 6.2.0: RNG 클래스에 `str()`이 추가되어 런타임에 시드와 상태를 볼 수 있습니다 [W5].
  - 6.4.0: `cIRngManager`/`cRngManager`(`cSimulation::getRngManager()`)가 추가되었습니다 [W3].
  - INET 4.7.0: `GroupedRngManager`로 모듈별, 노드별, 네트워크 전체 RNG 공유를 정합니다(`rng-grouping`) [W9].
  - INET 4.7.0의 MPLS 라우터 리팩터링 노트: "This changes the module initialization order and therefore the random number draw order, so MPLS simulation results may change" [W9]. 모듈 구조 변경이 난수 소비 순서를 바꿀 수 있다는 근거입니다.
- 매뉴얼 절: 6.0.3 기준 §7.3 "Random Number Generators", §10.4.6 "Repeating Runs with Different Seeds", §10.5 "Configuring the Random Number Generators"(10.5.1~10.5.5) [L5]. 온라인: `https://doc.omnetpp.org/omnetpp/manual/#sec:config-sim:rng-config` [W23].

---

## 9. Python 연동과 IDE

### 9.1 OMNeT++ 6.x Python

- 6.0.x: `omnetpp.scave.*`(분석, 차트) [L5 §12.4]. Python 기반 Analysis Tool이 6.0의 대표 기능입니다 [W6 WHATSNEW 6.0 섹션].
- 6.1.0: `requirements.txt`, 실험적 `omnetpp.ned`(NED 로드와 탐색), `opp_makemake`의 Perl→Python 이식, `setenv`의 `.venv` 자동 활성화 [W6].
- 6.2.0: `opp_python_repl`과 `omnetpp.repl`(IPython; `read_result_files()`, `run_simulations()` 등), `omnetpp.test`(opp_test 라이브러리화), IDE Terminal의 Python REPL [W5].
- 6.4.0: NED 함수 `pyeval()`/`pycode()`(NED에서 Python 평가) [W3]. 6.5.0: 설치 시 `uv`로 venv 구성 [W2].

### 9.2 INET Python (`python/inet`) [L17]

- 패키지 구성: `inet.simulation`(build, config, project, task, `cffi` in-process 실행 포함), `inet.test`(fingerprint, smoke, statistical, validation, chart, feature, sanitizer, speed, release), `inet.common`(cluster, ide, summary, task), `inet.documentation`, `inet.repl`.
- 실행 스크립트는 `bin/inet_run_{simulations,fingerprint_tests,smoke_tests,statistical_tests,validation_tests,...}`이고, 모두 `from inet.main import *` 후 `run_*_main()`을 호출합니다. 그 밖에 `inet_python_repl`, `inet_ssh_cluster_python`이 있습니다.
- 의존성(`python/requirements.txt`): `dask`, `distributed`, `ipython`, `optimparallel`, `sewar`, `py4j` [L17]. INET 루트에 `.venv`가 존재합니다 [L28 디렉터리].
- 동향: INET master CI는 INET 내장 스크립트 대신 별도 패키지 `opp_repl`의 `opp_run_*_tests`를 사용합니다 [W17][W18].

### 9.3 IDE vs VS Code

- 공식 IDE는 Eclipse 기반입니다. 6.0.3은 Eclipse 4.30, CDT 11.4, PyDev 11.0 [L2], 6.2.0은 Eclipse 2025-06과 LLDB 디버거 [W5], 6.4.0은 Eclipse 2026-03과 JDK 25 [W3], 6.5.0은 Eclipse 2026-09 [W2]입니다.
- 공식 VS Code 확장은 확인되지 않았습니다. `github.com/omnetpp` 조직의 저장소 목록에는 `omnetpp-textmate-ned`, `omnetpp-textmate-msg`(TextMate 문법), `tree-sitter-ned`, `tree-sitter-msg`, `omnetpp-zed`(Zed 에디터 확장), `cmake`("CMake module for OMNeT++ projects", 마지막 push 2021-08)가 있고 VS Code 전용 저장소는 없습니다 [W27]. 검색 결과에 나온 `omnetpp-vscode`는 GitHub API 기준 404여서 미확인 절에 넣었습니다.
- 로컬 IDE 실행 가능 여부: `ide/` 디렉터리는 있지만 Qtenv가 비활성입니다. IDE 실행은 이번 조사 범위 밖이라 확인하지 않았습니다 [L4].

---

## 10. 토폴로지 임포트 (GraphML 등에서 NED 생성)

- **OMNeT++ IDE 내장 "Topology Import" 위저드** (6.0.3 `org.omnetpp.ned.editor` 플러그인 템플릿) [L10]:
  - `import-graphml`: templateName "Import Topology from GraphML". 설명 "Create a network by importing its topology from GraphML, an XML-based file format. Node and link types can be chosen." GraphML `<data>` 요소를 모듈/채널 파라미터와 display string으로 옮깁니다(`importParams`, `importDisplayString`). 노드와 채널 타입을 지정할 수 있어 INET `Router`나 `Eth100M` 같은 기존 타입을 쓸 수 있습니다(템플릿 `network.ned.ftl`).
  - 그 밖의 위저드: `import-csv`, `import-json`, `import-leda`(LEDA native format), `import-txt`, `import-xml`, `randomtopo`, `regulartopo`, `export-nedxml`.
  - 샘플 입력은 `samples/wizards/sample-data/`(`graphml-example.xml` 등)이고, README에 "sample input for the Topology Import wizards in the IDE"라고 적혀 있습니다.
  - 위저드는 FreeMarker 템플릿 기반이라 사용자 정의 import 위저드를 만들 수 있습니다(IDE Customization Guide "Import Wizards", `FileUtils.readXMLFile/readCSVFile/readJSONFile`) [L10 `doc/guides/ide-customization-guide`].
- **FNSS(Fast Network Simulator Setup, Python)** [W28]:
  - `fnss.parse_topology_zoo(path)`가 `.gml`/`.graphml`을 읽고(`nx.read_graphml`), `parse_rocketfuel_isp_map`, `parse_brite`, `parse_inet`, `parse_abilene`, `parse_caida_as_relationships`, `parse_ashiip`도 제공합니다.
  - `fnss.adapters.omnetpp.to_omnetpp(topology, path)`는 NED를 생성합니다. 링크 `datarate`와 `delay`만 매핑하고 노드 모듈은 빈 placeholder입니다.
  - 논문: Saino, Cocora, Pavlou, "A Toolchain for Simplifying Network Simulation Setup", SIMUTools 2013, DOI `10.4108/icst.simutools.2013.251735`.
- Internet Topology Zoo: Knight et al., "The Internet Topology Zoo", IEEE JSAC 29(9):1765–1775, 2011, DOI `10.1109/JSAC.2011.111002`. 데이터셋 페이지(topology-zoo.org)는 조회 시 접속이 거부되어 배포 형식을 직접 확인하지 못했습니다. FNSS 파서 코드가 GML과 GraphML을 받는다는 점만 간접 근거입니다(미확인 절).
- 그 밖에: `cTopology::extractFromNetwork()`(6.2.0에서 `std::function` 오버로드 추가)로 런타임 토폴로지를 추출할 수 있고 [W5], `WITH_NETBUILDER=yes`이면 "simulation executables ... load NED files dynamically"가 가능합니다(로컬 활성) [L4 `configure.user.dist`].

---

## 11. 생태계와 선행 연구

### 11.1 주요 프레임워크

| 프레임워크 | 현황(1차 출처) | 기준 논문(DOI) |
|---|---|---|
| **Simu5G** | v1.8.0(2026-10-07), "requires INET-4.7.0 and OMNeT++ 6.4.0". v1.3.1 이후 Andras Varga와 OMNeT++ 코어팀이 개발. UE가 INET `StandardHost`를 상속 [W29] | Nardini et al., IEEE Access 8:181176–181191, 2020, `10.1109/ACCESS.2020.3028550` |
| **Veins** | veins-5.4(2026-10-29): "make compatible with INET 4.6.0, 4.7.0", "make Veins compatible with OMNeT++ 6.4.0", SUMO 1.23~1.28 [W30]. GPL-2.0 [W30] | Sommer, German, Dressler, IEEE TMC 10(1):3–15, 2011, `10.1109/TMC.2010.133`. 개요 장: Sommer et al., Recent Advances in Network Simulation, 2019, pp.215–252, `10.1007/978-3-030-12842-5_6` |
| **CoRE4INET** | README Quick Start가 **OMNeT++ 6.0.2 + INET 3.8.5**를 지정하고, AS6802(TTEthernet), AVB, 802.1Q, TSN을 지원 [W31]. GitHub 최종 push 2025-11-26 | Steinbach et al., SIMUTools 2011, `10.4108/icst.simutools.2011.245510`. 권장 인용: Meyer et al., "Simulation of Mixed Critical In-Vehicular Networks", 2019, pp.317–345, `10.1007/978-3-030-12842-5_10` |
| **NeSTiNg** | README: "tested with OMNeT++ version 5.5.1 and INET version 4.1.2" [W32] | Falk et al., NetSys 2019, `10.1109/NetSys.2019.8854500` |
| **INET 내장 TSN** | 4.5.4에 gPTP, per-stream filtering, CBS/TAS/ATS, FRER, preemption, cut-through, 게이트 스케줄러(Eager, TSNsched, Z3)가 있고 "several TSN features are only partially supported" [L22][L27]. 4.6.0에서 gPTP 재구현과 clock 정밀화 [W10]. INET validation 테스트가 CoRE4INET 결과와 교차검증 [L17] | (INET 장 인용, 12절) |

판단(의견): CoRE4INET(INET 3.8.5)과 NeSTiNg(INET 4.1.2)는 최신 INET 4.7과 같이 쓸 수 없는 구버전 조합에 묶여 있습니다 [W31][W32]. 최신 툴체인에서 TSN이 필요하면 INET 내장 TSN을 쓰는 것이 현실적입니다.

### 11.2 OMNeT++/INET 기반 (또는 지향) 네트워크 디지털 트윈 1차 문헌

메타데이터는 모두 Crossref로 확인했고, 초록은 OpenAlex로 확인했습니다.

1. **Morato, Vitturi, Fedullo, Peserico, Tramarin**, "A Profinet Simulator for the Digital Twin of Networked Electrical Drive Systems", IEEE ETFA 2020, pp.1099–1102. DOI `10.1109/ETFA46521.2020.9212017`. 초록: "simulation model of Profinet IO RT Class 1, implemented as an extension of the INET library of OMNeT++ ... compare them with those of the equivalent real one."
2. **Nardini, Stea**, "Using network simulators as digital twins of 5G/B5G mobile networks", IEEE WoWMoM 2022, pp.584–589. DOI `10.1109/WoWMoM54355.2022.00091`. lockstep/branching what-if 분석 개념을 제시하고 Simu5G(OMNeT++)를 사례로 사용합니다.
3. **Nardini, Stea**, "Enabling simulation services for digital twins of 5G/B5G mobile networks", Computer Communications 213:33–48, 2024(Crossref issued 2024-01). DOI `10.1016/j.comcom.2023.10.017`. DTMN에 시뮬레이션 서비스를 붙이는 프레임워크이며 Simu5G 사례입니다.
4. **Nardini, Stea, Virdis**, "Scalable Real-Time Emulation of 5G Networks With Simu5G", IEEE Access 9:148504–148520, 2021. DOI `10.1109/ACCESS.2021.3123873`. OMNeT++ 기반 실시간 에뮬레이션의 확장성(데스크톱 한 대에서 수백 UE와 수십 셀)을 다룹니다. 디지털 트윈의 실시간 연동 요건과 직결됩니다.
5. **Huang, Zhang, Shen, Diamantopoulos, Hua, Tziritas, Theodoropoulos**, "Distributed Simulation for Digital Twins of Large-Scale Real-World DiffServ-Based Networks", Euro-Par 2024, LNCS, pp.255–269. DOI `10.1007/978-3-031-69583-4_18`. ROSS 기반 도구 "Quaint"이고, 저자들의 GitHub(`network-digital-twin`)는 "analysis of accuracy and efficiency compared to INET" 브랜치와 OMNeT++/INET 벤치마크 저장소 `omnet-bench`를 공개합니다 [W33]. OMNeT++/INET은 기준(baseline)으로 쓰였습니다.
6. **Zalat, Barber, Esfandiari, Kunz**, "A Reusable Network Digital Twin Architecture for QoS-Centric Network Management", IEEE TNSM 23:8111–8124, 2026. DOI `10.1109/TNSM.2026.3737654`. 초록: IGP 가중치 최적화, BGP 경로 할당, gray fault 탐지에 적용했고 "We test our approach for each application on various OMNeT++ topologies"라고 적혀 있습니다.

참고(제외): Melis et al., "Time-Sensitive Networking Digital Twin for STRIDE-based security testing"(EURASIP JIS 2025, `10.1186/s13635-025-00213-7`)는 초록상 가상화와 Linux qdisc로 TSN을 에뮬레이션하며 OMNeT++ 사용이 확인되지 않아 목록에서 뺐습니다.

---

## 12. 정식 인용 (DOI는 Crossref로 확인)

- Varga, A., Hornig, R. (2008). "An Overview of the OMNeT++ Simulation Environment." *Proceedings of the First International ICST Conference on Simulation Tools and Techniques for Communications Networks and Systems (SIMUTools 2008)*. ICST. DOI: `10.4108/icst.simutools2008.3027`
- Varga, A. (2010). "OMNeT++." In K. Wehrle, M. Güneş, J. Gross (Eds.), *Modeling and Tools for Network Simulation*, pp.35–59. Springer Berlin Heidelberg. DOI: `10.1007/978-3-642-12331-3_3` (편집자는 책 DOI `10.1007/978-3-642-12331-3`의 Crossref editor 필드로 확인)
- Mészáros, L., Varga, A., Kirsche, M. (2019). "INET Framework." In A. Virdis, M. Kirsche (Eds.), *Recent Advances in Network Simulation*, EAI/Springer Innovations in Communication and Computing, pp.55–106. Springer. DOI: `10.1007/978-3-030-12842-5_2` (편집자는 책 DOI `10.1007/978-3-030-12842-5`의 Crossref editor 필드로 확인)
- (보조) Varga, A. (2019). "A Practical Introduction to the OMNeT++ Simulation Framework." 같은 책, pp.3–51. DOI: `10.1007/978-3-030-12842-5_1`
- OMNeT++ Simulation Manual:
  - 설치본(6.0.3): 로컬 `~/omnetpp-6.0.3/doc/manual/index.html`, `~/omnetpp-6.0.3/doc/SimulationManual.pdf` [L5]. 온라인 6.x 아카이브: `https://doc.omnetpp.org/omnetpp6/manual/`(HTTP 200; 내용상 "OMNeT++ version 6.2.0"까지 언급) [W23]
  - 최신: `https://doc.omnetpp.org/omnetpp/manual/`(HTTP 200), PDF `https://doc.omnetpp.org/omnetpp/SimulationManual.pdf` [W23]. 2026-11-04 조회 시 온라인 HTML은 `omnetpp6/manual`과 바이트 단위로 같았고, 6.3의 `g`/`b` ingredient가 빠져 있었습니다. **6.5.0에 정확히 맞는 매뉴얼은 6.5.0 배포본의 `doc/`나 태그의 `doc/src/manual/*.tex`가 기준입니다** [W24].
  - 6.x용 versioned URL `https://doc.omnetpp.org/omnetpp6.0/manual/`과 `.../omnetpp-6.0.3/manual/`은 404였습니다 [W23].
- INET 문서: 최신 `https://inet.omnetpp.org/docs/`는 `https://inet.omnetpp.org/docs/4.7/...`로 리다이렉트됩니다. `docs/4.5/`, `docs/4.6/`은 404였습니다 [W26]. 4.5.4 문서는 로컬 `~/inet-4.5.4/doc/src/`(Sphinx 소스)가 기준입니다 [L22].

---

## 미확인

| 항목 | 시도한 내용 | 상태 |
|---|---|---|
| Internet Topology Zoo 데이터셋의 배포 형식과 라이선스 | `https://topology-zoo.org/dataset.html` WebFetch와 curl | 접속 거부(ECONNREFUSED)와 타임아웃. FNSS `parse_topology_zoo`가 `.gml`/`.graphml`을 받는다는 간접 근거만 있음 [W28] |
| OMNeT++ 공식 VS Code 확장 | 웹 검색 결과에 `omnetpp/omnetpp-vscode`가 미러 도메인에서만 나옴. GitHub API `repos/omnetpp/omnetpp-vscode`는 404. `orgs/omnetpp/repos` 목록에도 없음 | 공식 확장 존재 미확인. TextMate, tree-sitter, Zed 확장만 확인 [W27] |
| OMNeT++ 6.0.3 공개일 표기 차이 | 로컬 WHATSNEW "January 2024" vs GitHub release 2024-02-23 vs 빌드 ID 240223 | 정식 공개일은 GitHub 기준 2024-02-23으로 기재 |
| INET 4.5.2 날짜 차이 | 로컬 WHATSNEW "INET-4.5.2 (August 2024)" vs GitHub release `published_at` 2023-08-29 | 어느 쪽이 맞는지 미확인 |
| APL의 "government-funded, EU-funded, military or similar research projects" 해석(예: 국가 R&D 과제의 학교 단독 수행) | 라이선스 원문 [L3]과 OMNEST FAQ [W21] 대조 | 법률 해석은 제공 불가. OpenSim/OMNEST에 문의 필요 |
| OMNEST 가격과 계약 조건 | omnest.com, `/licensingfaq`, `/do-i-need-a-license`(404) | 비공개 |
| INET 전 모델의 PDES(parsim) 적합성 | INET WHATSNEW와 소스 grep(`parallel-simulation` 사용 예는 `examples/inet/dctcp`의 `false`뿐) | 미확인 |
| `UnsharedNamespaceInitializer`(INET 4.6)가 setcap이나 root 요구를 없애는지 | 4.6.0 릴리스 노트만 확인 | 미확인(소스 미열람) |
| WSL2에서 raw socket, TAP 에뮬레이션의 실시간 지터 | 읽기 전용 제약 때문에 실행하지 않음. 커널 설정만 확인 [L26] | 미확인 |
| opp_env로 빌드한 inet-4.5.4가 로컬 빌드와 같은 핑거프린트를 내는지 | 피처 집합 차이만 확인(Z3, VoipStream, TcpLwip) [W13][L18] | 미확인(실행 안 함) |
| 로컬 6.0.3에서 `d` ingredient가 `WITH_PARSIM=no`로 실패하는지 | opp_env 주석과 6.3 릴리스 노트로 추론 [W14][W4] | 실행 확인 안 함 |
| OMNeT++ Summit 발표 중 디지털 트윈 논문 | Crossref와 OpenAlex에서 "digital twin OMNeT++ Summit" 검색 | 해당 문헌을 찾지 못함. 11.2는 IEEE, Elsevier, Springer 문헌으로 구성 |

---

## 출처 목록

### 로컬 (읽기 전용 확인, 2026-11-04)
- [L1] `~/omnetpp-6.0.3/Version`
- [L2] `~/omnetpp-6.0.3/WHATSNEW`
- [L3] `~/omnetpp-6.0.3/doc/License` (Academic Public License v1.1)
- [L4] `~/omnetpp-6.0.3/{configure.user, configure.user.dist, Makefile.inc, config.log}`, `lib/`, `src/sim/parsim/`
- [L5] `~/omnetpp-6.0.3/doc/manual/index.html` (Simulation Manual 6.0.3; 각 절 번호 표기)
- [L6] `~/omnetpp-6.0.3/src/sim/cmersennetwister.cc`
- [L7] `~/omnetpp-6.0.3/src/envir/{envirbase.cc, sectionbasedconfig.cc, eventlogfilemgr.cc, sqliteoutvectormgr.cc, sqliteoutscalarmgr.cc}`
- [L8] `~/omnetpp-6.0.3/src/sim/cscheduler.cc`
- [L9] `~/omnetpp-6.0.3/samples/sockets/{SocketRTScheduler.h, SocketRTScheduler.cc, README.txt}`
- [L10] `~/omnetpp-6.0.3/ide/plugins/org.omnetpp.ned.editor_6.0.3.240223-17fcae5ef3.jar` (`templates/import-*`), `samples/wizards/sample-data/README`, `doc/guides/ide-customization-guide/`
- [L11] 로컬 명령 출력: `opp_scavetool help`, `opp_scavetool help exporters`, `opp_charttool --help`, `opp_runall -h`, `opp_fingerprinttest -h`
- [L12] `~/inet-4.5.4/WHATSNEW`
- [L13] `~/inet-4.5.4/LICENSE.md`, `src/inet/**` SPDX 헤더
- [L14] `~/inet-4.5.4/.github/workflows/{build-and-tests,featuretests,statistical-tests,chart-tests}.yml`
- [L15] `~/inet-4.5.4/tests/fingerprint/{README, examples.csv, fingerprinttest}`
- [L16] `~/inet-4.5.4/src/inet/common/FingerprintCalculator.{h,cc}`, `python/inet/test/fingerprint/task.py`
- [L17] `~/inet-4.5.4/python/inet/**` (`main.py`, `test/statistical.py`, `test/validation.py`, `common/cluster.py`), `python/requirements.txt`, `bin/inet_*`, `tests/`
- [L18] `opp_featuretool list` 출력(INET 루트), `~/inet-4.5.4/.oppfeatures`, `.oppfeaturestate(.default)`
- [L19] `~/inet-4.5.4/src/inet/node/{base,inet,ethernet,tsn}/*.ned`
- [L20] `~/inet-4.5.4/src/inet/networklayer/configurator/ipv4/Ipv4NetworkConfigurator.ned`
- [L21] `~/inet-4.5.4/src/inet/common/scenario/ScenarioManager.{ned,cc}`
- [L22] `~/inet-4.5.4/doc/src/users-guide/{ch-emulation,ch-tsn}.rst`, `doc/src/developers-guide/ch-testing.rst`
- [L23] `~/inet-4.5.4/src/inet/emulation/**`, `src/inet/common/scheduler/RealTimeScheduler.{h,cc}`
- [L24] `~/inet-4.5.4/showcases/emulation/{README, babel/*, videostreaming/*, voip/*}`
- [L25] `~/inet-4.5.4/_scripts/github/github-job-inet_run_statistical-tests.sh`
- [L26] 호스트 확인: `/dev/net/tun`, `/proc/config.gz`, `lsmod`, `uname -r`, `which mpirun mpicc setcap`
- [L27] `~/inet-4.5.4/src/inet/{routing, networklayer, linklayer/ieee8021q, linklayer/ieee8021d, linklayer/vlan, linklayer/configurator, visualizer/canvas}`, `showcases/tsn/`, `examples/ethernet/vlan/`
- [L28] `~/inet-4.5.4` git(`git describe --tags` → `v4.5.4`, HEAD `0a1d409` 2024-10-29), 디렉터리 목록

### 웹 / GitHub (2026-11-04 조회)
- [W1] OMNeT++ Releases: https://github.com/omnetpp/omnetpp/releases (API: https://api.github.com/repos/omnetpp/omnetpp/releases)
- [W2] https://github.com/omnetpp/omnetpp/releases/tag/omnetpp-6.5.0
- [W3] https://github.com/omnetpp/omnetpp/releases/tag/omnetpp-6.4.0
- [W4] https://github.com/omnetpp/omnetpp/releases/tag/omnetpp-6.3.0
- [W5] https://github.com/omnetpp/omnetpp/releases/tag/omnetpp-6.2.0
- [W6] https://github.com/omnetpp/omnetpp/releases/tag/omnetpp-6.1.0 , https://github.com/omnetpp/omnetpp/blob/omnetpp-6.1.0/WHATSNEW.md
- [W7] https://github.com/omnetpp/omnetpp/releases/tag/omnetpp-6.4.0aipre2
- [W8] INET Releases: https://github.com/inet-framework/inet/releases (API: https://api.github.com/repos/inet-framework/inet/releases)
- [W9] https://github.com/inet-framework/inet/releases/tag/v4.7.0
- [W10] https://github.com/inet-framework/inet/releases/tag/v4.6.0
- [W11] https://github.com/inet-framework/inet/releases/tag/v4.5.4
- [W12] opp_env: https://github.com/omnetpp/opp_env (README.md, INSTALL.md, CHANGES.md, 릴리스 `0.36.2.261030`)
- [W13] https://github.com/omnetpp/opp_env/blob/main/opp_env/database/inet.py
- [W14] https://github.com/omnetpp/opp_env/blob/main/opp_env/database/omnetpp.py
- [W15] https://github.com/omnetpp/opp_env/blob/main/opp_env/opp_env.py
- [W16] https://github.com/omnetpp/dockerfiles (README), Docker Hub API https://hub.docker.com/v2/repositories/omnetpp/
- [W17] INET master workflows: https://github.com/inet-framework/inet/tree/master/.github/workflows (`fingerprint-tests.yml`, `build-linux.yml`, `statistical-tests.yml`, `validation-tests.yml`, `feature-tests.yml`, `check-pull-request.yml`)
- [W18] https://github.com/omnetpp/opp_repl (README)
- [W19] https://github.com/omnetpp/opp_ci (README)
- [W20] https://omnetpp.org/intro/license
- [W21] https://omnest.com/licensingfaq (및 https://omnest.com/)
- [W22] https://raw.githubusercontent.com/omnetpp/omnetpp/omnetpp-6.5.0/doc/License
- [W23] https://doc.omnetpp.org/omnetpp/manual/ , https://doc.omnetpp.org/omnetpp6/manual/ , https://doc.omnetpp.org/omnetpp/SimulationManual.pdf
- [W24] https://github.com/omnetpp/omnetpp/tree/omnetpp-6.5.0/doc/src/manual (`ch-testing.tex`, `ch-config-sim.tex`)
- [W25] https://github.com/omnetpp/omnetpp/blob/omnetpp-6.5.0/src/sim/cmersennetwister.cc , https://github.com/omnetpp/omnetpp/blob/omnetpp-6.5.0/src/envir/envirbase.cc
- [W26] https://inet.omnetpp.org/docs/4.7/users-guide/ (ch-network-autoconfig, ch-scenario-scripting, ch-emulation, ch-tsn, ch-visualization), https://github.com/inet-framework/inet/blob/master/doc/src/users-guide/ch-emulation.rst
- [W27] https://github.com/omnetpp (조직 저장소 목록, API `orgs/omnetpp/repos`)
- [W28] FNSS: https://github.com/fnss/fnss (`fnss/topologies/parsers.py`), https://fnss.readthedocs.io/en/latest/_modules/fnss/adapters/omnetpp.html
- [W29] https://github.com/Unipisa/Simu5G/releases/tag/v1.8.0 , https://github.com/Unipisa/Simu5G (README)
- [W30] https://github.com/sommer/veins/releases/tag/veins-5.4
- [W31] https://github.com/CoRE-RG/CoRE4INET (README)
- [W32] https://gitlab.com/ipvs/nesting (README)
- [W33] https://github.com/network-digital-twin (ROSS-Network-Model, omnet-bench README)

---

## 설계에 주는 시사점

- **버전은 opp_env로 고정하고, 목표 조합은 OMNeT++ 6.5.0 + INET 4.7.0으로 잡습니다.** opp_env DB가 4.5.4를 6.4 이상과 조합하지 않고 4.7.0은 6.4 이상을 요구하므로 [W9][W13], 업그레이드는 두 패키지를 한 단위로 진행해야 합니다. 초기에는 6.4.0 + 4.7.0을 비교 기준으로 함께 돌려 6.5.0의 결과 정정 효과(warmup, count 단위)를 분리해 확인합니다 [W2]. 로컬 6.0.3 / 4.5.4는 `opp_env install inet-4.5.4 omnetpp-6.0.3`으로 재현 가능한 baseline으로 남깁니다 [W13][W14].
- **라이선스를 먼저 정합니다.** 과제가 산업체 공동연구나 정부·EU 재원·군사 과제에 해당하면 APL §1에 따라 OMNEST가 필요합니다. INET의 LGPL은 이 요구를 없애지 못합니다 [L3][L13][W21]. 착수 전에 기관 법무나 OMNEST와 확인합니다.
- **핑거프린트 CI를 1급 시민으로 둡니다.** INET 관례대로 `tplx;~tNl;~tND`를 쓰고 `tyf`는 제외합니다 [L15][W17]. `~`는 노드 간 트래픽만 해시하므로 노드 내부 리팩터링에 강하고, `D`는 serializer를 통한 실제 바이트를 검증해 에뮬레이션 정합성과 맞물립니다 [L16]. 업그레이드, 피처 토글, 모듈 구조 변경 뒤에는 기준값을 다시 잡는 절차를 PR 체크리스트에 넣습니다 [W9][L15].
- **통계 회귀와 검증 테스트를 핑거프린트와 분리 운영합니다.** INET식 "저장된 `.sca`와 정확히 일치" 검사(별도 baseline 저장소) [L17][L25]와 매뉴얼식 다중 시드 t/F-test [L5 §15.7.2]를 함께 두고, 실측 대비 validation 테스트(상대오차 허용치)를 트윈 정확도 KPI로 정의합니다 [L17].
- **재현성 설정을 명시합니다.** `num-rngs`를 실험 전체에서 고정합니다(시드 공식 `seedSet*numRngs+rngId`) [L6]. `seed-set`, `repeat`, `rng-%` 매핑은 ini에 명시합니다 [L5][W25]. 6.5.0의 `unused-entry-check=error`로 오타나 개명된 파라미터를 CI에서 막습니다 [W2]. 결과는 17자리 정밀도 또는 SQLite로 기록합니다 [W3][L5 §12.3.2].
- **구성 자동화는 configurator XML과 IDE/FNSS 임포트를 조합합니다.** 실제 망 토폴로지(GraphML 등)는 IDE "Import Topology from GraphML" 위저드나 FNSS로 NED를 만들고 [L10][W28], 주소와 경로는 `Ipv4NetworkConfigurator`(4.7은 IPv6 configurator 포함) XML로 관리합니다 [L20][W9]. 수동 경로와 `addStaticRoutes`를 섞을 때의 부작용 경고를 따릅니다 [L20].
- **장애와 what-if 시나리오는 ScenarioManager XML로 버전 관리합니다**(`disconnect`, `crash`, `set-channel-param`) [L21]. 프로토콜의 lifecycle 지원 여부를 확인합니다. BGP와 IPv6 lifecycle은 4.7부터 지원되고 [W9], STP/RSTP 정확성도 4.7에서 수정되었습니다 [W9]. 이는 구버전을 쓰면 안 되는 직접적 이유입니다.
- **실시간 연동(HIL)은 별도 프로파일로 설계합니다.** `NetworkEmulationSupport` 피처 활성화(로컬 비활성) [L18], `inet::RealTimeScheduler`, `Ext*` 인터페이스, `fcsMode=computed`가 필요합니다 [L22][L24]. `setcap cap_net_raw,cap_net_admin`(netns를 쓰면 `cap_sys_admin`)은 전용 바이너리에만 부여합니다 [L22][L24]. 스케줄러가 지연 보정을 하지 않으므로 [L8][L23], lag 모니터링과 "simsec/sec ≫ 1" 성능 예산을 요구사항에 넣습니다 [L22].
- **확장은 run 단위 병렬화를 기본으로 합니다.** 32코어 호스트에서는 `opp_runall -j`나 INET/opp_repl의 dask 클러스터로 파라미터 스터디를 병렬화하는 것이 단순합니다 [L11][L17]. PDES(MPI, null message)는 정적 토폴로지, 링크 지연 lookahead, 전역 변수 금지 제약이 있고 [L5 §16.3.1], 로컬은 `WITH_PARSIM=no`에 MPI도 없어 재빌드가 필요합니다 [L4][L26]. 필요성이 입증될 때만 도입합니다.
- **TSN이나 5G가 필요하면 최신 INET에 맞춰진 생태계를 고릅니다.** INET 내장 TSN과 Simu5G 1.8.0(INET 4.7 + OMNeT++ 6.4 이상)이 해당하며 [W29], CoRE4INET(INET 3.8.5)과 NeSTiNg(INET 4.1.2)는 비교와 검증용으로만 참고합니다 [W31][W32]. CI는 `opp_env`, `opp_repl`, `opp_ci` 스택의 방향을 따라 설계해 두면 향후 공식 도구와 맞추기 쉽습니다 [W18][W19].
