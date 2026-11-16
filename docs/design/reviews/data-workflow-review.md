# 실제 Docker 서비스·DB와 업무 흐름 설계 검토

상태: 구현 전 상세 설계안. 사용자 요청에 따라 처음부터 실제 Docker 업무 서비스, PostgreSQL, 파일 저장소를 연결한다. 이 문서는 설계만 제안하며 컨테이너·DB·애플리케이션을 생성하지 않았다. 기존 UDP 실험은 네트워크 연결 확인 자료이며 아래 업무의 완료 증거로 사용하지 않는다.

## 1. 최소 구성: 상시 9개, 요청 도구 1개

각 지역에 API/worker, 객체 저장소, PostgreSQL을 하나씩 둔다. API와 worker는 첫 구현에서 같은 컨테이너에 포함하되 실제 HTTP 요청과 DB에 저장한 작업으로 연결한다. 지역·기관은 시나리오상의 역할이며 실제 기업의 조직 구조를 가정하지 않는다.

| 지역 | 컨테이너 | 실제 수행 기능 | 전용 영속 저장 |
|---|---|---|---|
| 대전 개발 | `dev-api` | 알려진 예제 패키지 생성 작업, 산출물 등록, 시험 요청, 결과 수신, 승인 기록, 릴리스 생성 | 업무 상태는 dev-db, 객체는 dev-objects; 작업 중 임시 파일만 로컬 |
| 대전 개발 | `dev-objects` | HTTPS로 산출물·검증된 결과 보고서·릴리스 manifest 저장/전송 | `dev_objects_data` |
| 대전 개발 | `dev-db` | PostgreSQL: 산출물, 요청, 반환 결과, 승인, 릴리스, 작업 이력 | `dev_pgdata` |
| 경남 제작·시험 | `test-api` | 요청 수락, 대전 객체 다운로드, 수신 검증, 알려진 시험 도구 실행, 결과 통지 | 업무 상태는 test-db, 객체는 test-objects |
| 경남 제작·시험 | `test-objects` | 수신 산출물, 실제 시험 보고서·로그의 HTTPS 저장/전송 | `test_objects_data` |
| 경남 제작·시험 | `test-db` | PostgreSQL: 시험 작업, 입력 객체 참조, 실행 상태·판정, 시험 측정, 결과 통지 | `test_pgdata` |
| 전남 운용 | `ops-api` | 승인된 릴리스 인수, 패키지 검증·저장, 운용 형상 등록, 대전 인수 완료 통지 | 업무 상태는 ops-db, 객체는 ops-objects |
| 전남 운용 | `ops-objects` | 인수한 산출물·보고서·manifest의 HTTPS 저장/전송 | `ops_objects_data` |
| 전남 운용 | `ops-db` | PostgreSQL: 인수·형상·운용 상태 | `ops_pgdata` |
| 대전 사용자 구역 | `workload-driver` | 요청 제출, 상태 조회, 별도 자격으로 승인/반려 | 실행별 출력만 저장; 일회성 선택 컨테이너 |

추가 메시지 브로커, 캐시, Grafana, MinIO, 별도 시계열 DB는 초기 필수 요소에 넣지 않는다. PostgreSQL의 작업/outbox 테이블과 파일 기반 HTTPS 객체 서비스로 먼저 업무를 완성한다. 용량·동시성 측정 결과가 필요성을 보일 때 역할을 분리한다.

LAN은 이 역할을 수용하는 사용자/App/Data 구역으로 정한다. 존재하지 않는 사무 PC나 같은 형태의 범용 서버를 지역마다 반복 배치하지 않는다. API와 worker가 한 컨테이너인 동안 둘 사이의 호출은 로컬 처리이며, 그 사이에 가상의 네트워크 패킷을 추가하지 않는다.

## 2. 실제로 무엇을 빌드하고 시험하는가

초기 실험에서는 저장소에 포함한 **고정된 예제와 시험 도구**를 사용한다. 대전 worker가 알려진 패키징 절차로 `manifest.json`, 위성 SW 인터페이스를 흉내 낸 설정 JSON, 시험 입력 벡터를 묶는다. 경남 worker는 이미지에 포함한 시험 프로그램을 실제 실행하여 schema, 허용 범위, 형상 호환성, 입력 벡터에 대한 예상 결과를 검사한다. 결과는 실제 검사 결과와 프로세스 종료 상태에서 만든다.

예를 들어 정상 fixture는 필수 필드와 허용 운용 모드를 만족하고, 실패 fixture는 허용 범위를 벗어난 값이나 잘못된 형상을 포함한다. 네트워크 전송을 성공했더라도 실패 fixture의 시험 판정은 FAIL이어야 한다. worker 오류·timeout은 ERROR이고 판정 FAIL과 구분한다.

시험 시작은 수신·검증·저장·DB 수락 커밋 이후다. 일정 시간이 지났다는 이유로 PASS를 발생시키지 않는다. 업로드된 임의 실행 파일을 실행하지 않고 이미지에 고정된 시험 도구가 데이터만 읽는다. 이 예제 시험은 실제 HIL, 위성 하드웨어 제작, 기관 인증 시험을 대신하지 않는다. 제조·시험 역할 중 첫 범위는 특정 제품/형상에 대한 입력 인수와 시험 기록이다.

## 3. 네 종류의 저장 데이터를 구분한다

| 데이터 종류 | 초기 저장 구현 | 소유 정보와 성공 조건 |
|---|---|---|
| 산출물/증거 객체 | 지역별 HTTPS 파일 저장소와 전용 volume | 산출물 바이트, 보고서, 로그, 릴리스 manifest. 전체 길이·SHA-256 확인 후 객체를 확정한 뒤 성공 응답 |
| 관계형 업무 메타데이터 | 지역별 실제 PostgreSQL | 산출물 버전, 요청, 시험, 승인, 릴리스, 인수. 실제 트랜잭션 커밋과 후속 조회로 확인 |
| 시험 측정 시계열 | 초기에는 test-db의 별도 테이블 | 원천·순번·시각·값·단위·품질. 관계형 업무 상태와 의미를 분리하되 같은 DB 제품 사용 |
| OMNeT++ 측정 결과 | 실행별 sca/vec, packet capture, JSON/CSV·보고서 | 경로·지연·큐·유실·재전송·실행 입력. 업무 서비스가 조회하는 원본 DB로 사용하지 않음 |

객체 바이트를 PostgreSQL 행에 무조건 넣거나, 시험 로그 전체를 상태 레코드의 JSON 필드에 넣지 않는다. 메타데이터는 객체 ID·길이·digest·소유 저장소를 참조한다. 모든 도메인 상태를 중앙 DB 하나로 합치지 않으며, 지역 간 DB 직접 접속도 기본 업무 경로에 넣지 않는다.

PostgreSQL은 영속 volume을 사용하고 `fsync`와 `synchronous_commit`을 활성화하는 설계를 기준으로 한다. COMMIT 성공은 이 설정과 하위 저장장치의 보장에 따른 실제 DB 결과이며, 다른 지역까지 복제되었다는 뜻은 아니다. 설정을 꺼서 빠르게 측정한 결과를 같은 내구성 조건으로 비교하지 않는다. [PostgreSQL WAL 설정](https://www.postgresql.org/docs/17/runtime-config-wal.html)

객체 서비스는 요청 본문을 전용 임시 파일에 스트리밍하고 길이·digest를 계산한다. 검증 성공 후 같은 파일시스템 안에서 확정 경로로 이동하며 파일·디렉터리 동기화까지 끝낸 뒤 성공 응답한다. 확정 객체는 불변이고 digest가 다른 내용으로 덮어쓰지 않는다. 최종 파일이 없는 임시 데이터는 성공 객체로 노출하지 않는다. 구체적인 재시작·동시 PUT 처리는 서비스 수용 시험에 포함한다.

## 4. 실제 네트워크를 통과할 호출

| 호출 | 프로토콜 | 반드시 측정할 경로 |
|---|---|---|
| workload-driver → dev-api | HTTPS/TCP 443 | 대전 사용자 구역 → App |
| dev-api → test-api, test-api → dev-api, dev-api → ops-api | HTTPS/TCP 443 | 송신 App → 기업/지역/WAN 경로 → 수신 App |
| ops-api → dev-api (F7 인수 완료 통지) | HTTPS POST/TCP 443 | 전남 App → 기업/지역/WAN 경로 → 대전 App. 대전 receipt·인계 완료 커밋 후 2xx |
| test-api → dev-objects | HTTPS GET/TCP 443 | 경남 App → WAN → 대전 Data |
| test-api → test-objects | HTTPS PUT/GET/TCP 443 | 경남 App → 모델의 App/Data 라우팅 → 경남 Data |
| dev-api → test-objects → dev-objects | HTTPS GET 후 PUT/TCP 443 | 경남 보고서를 대전에서 검증해 로컬 복제. 두 호출 각각 추적 |
| ops-api → 승인 manifest가 지정한 객체 저장소 | HTTPS GET/TCP 443 | 전남 App → WAN → 대전/경남 Data |
| 각 API → 같은 지역 PostgreSQL | PostgreSQL wire protocol/TCP 5432, TLS | 해당 App → 모델의 App/Data 라우팅 → 해당 Data |

첫 릴리스 manifest는 대전에 검증·복제한 산출물과 결과 보고서를 참조하도록 단순화할 수 있다. 그러면 전남이 가져오는 바이트는 대전 객체 서비스에서 제공하지만, 보고서의 원본 경남 resultId·digest·시험 provenance는 보존한다. manifest의 원격 주소는 사전에 등록한 서비스만 허용한다.

네트워크 설계안은 각 컨테이너를 기본 Docker 통신망에서 분리하고, endpoint마다 별도의 veth–TAP 연결로 실제 INET 스위치에 접속시킨다. API와 DB 사이도 Docker 공용 bridge나 관리용 NIC로 우회하지 않는다. 호스트에 DB/객체 포트를 공개해 우회 경로를 추가하지 않는다. 세부 연결과 라우팅 검증은 네트워크 검토 문서가 담당한다.

**데이터 볼륨은 컨테이너별 전용이다.** API가 객체 volume이나 PostgreSQL data 디렉터리를 직접 mount하지 않는다. 지역 간 공유 volume·공용 파일 경로로 복사하지 않는다. 파일 전달은 HTTPS, DB 상태 변경은 SQL로만 수행한다. 같은 API 안의 함수 호출과 로컬 임시 파일 쓰기는 네트워크 측정 대상과 구분한다.

## 5. 메시지와 객체 전송 계약

### 공통 업무 메시지

JSON 제어 메시지는 다음 필드를 갖는다. HTTP가 이미 메시지 경계를 제공하므로 별도의 자체 TCP 프레임 프로토콜을 만들지 않는다.

```text
schemaVersion, messageType, runId, workflowId, requestId, attemptId, causationId
producerServiceId, idempotencyKey, createdAtUtc, expiresAtUtc, payload
```

- `runId`는 실험 실행, `workflowId`는 대전 요청부터 전남 인수까지의 업무 전체를 식별한다. 상관관계 ID는 workflowId의 별칭이며 별도 필드를 중복 직렬화하지 않는다.
- `requestId`는 논리 명령 또는 통지 ID다. 같은 명령/통지의 재전송에는 유지하고, 새 명령/통지에는 새 값을 쓴다. HTTP 응답은 자신이 처리한 requestId를 반영한다. `attemptId`는 각 통신 시도마다 새로 발급한다.
- `causationId`는 직전 명령 또는 커밋된 업무 사건의 ID다. `idempotencyKey`는 송신자·명령 종류와 함께 유일하다.
- `artifactId/version`, `testRequestId`, `transferId`, `testRunId`, `resultId`, `approvalId`, `releaseId`, `handoffId`는 업무 객체 ID다. 시험 업무 레코드의 testRequestId와 통신 명령의 requestId를 구분한다. `contentDigest`는 바이트 식별자로 별도 유지한다.
- `schemaVersion`을 지원하지 않으면 명확히 거절한다. 같은 idempotency key로 다른 본문 digest가 오면 충돌을 반환한다.
- HTTP 오류에는 `errorCode`, `retryable`, 현재 업무 상태와 상태 조회 URI를 포함한다. TCP 연결 성공이나 HTTP 202를 업무 완료로 간주하지 않는다.

제안하는 최소 API는 다음과 같다. URI는 설계 계약이며 아직 구현하지 않았다.

| API | 요청 핵심 | 성공 의미 |
|---|---|---|
| `POST /v1/workflows` 대전 | fixtureId/version, 대상 제품/형상, testPlan/version | 202: 실제 DB에 작업 생성. 아직 빌드/시험 완료 아님 |
| `POST /v1/test-requests` 경남 | workflowId, testRequestId, artifact/version, 길이/digest, 허용된 객체 URI, 계획/형상 | 202: 경남 DB에 시험 요청과 다운로드 작업 등록 |
| `GET /v1/test-requests/{testRequestId}` | 시험 업무 레코드 ID | 현재 상태·실행/결과 참조 조회 |
| `POST /v1/results` 대전 | resultId, testRunId, inputDigest, verdict, 보고서 URI/digest, 시험 도구 버전 | 202: 결과 확인 작업 등록. 보고서 검증·등록 후 상태 전이 |
| `POST /v1/approvals` 대전 | artifact/version/digest, resultId, decision, reason, policyVersion | 승인: manifest PUT 성공 후 승인·릴리스·인계 outbox 커밋. 반려: 반려 기록만 커밋 |
| `POST /v1/handoffs` 전남 | releaseId, manifest URI/digest, 대상 형상, 승인·결과 참조 | 202: 인수 작업 등록. 완료 상태는 별도 조회/응답 |
| `POST /v1/handoffs/{handoffId}/receipts` 대전 | receiptId, releaseId, manifestDigest, 전남 인수 참조, 인수 결과 | 대전의 인계 완료와 receipt를 같은 트랜잭션으로 커밋한 뒤 2xx. 동일 통지 재시도는 기존 결과 반환 |
| `GET /v1/workflows/{id}` / `GET /v1/handoffs/{id}` | 업무 ID | 커밋된 상태와 완료 증거 조회 |
| `PUT/GET/HEAD /v1/objects/sha256/{digest}` | 실제 바이트 또는 객체 ID, transferId | PUT: 전체 검증·확정 저장 후 201. 같은 확정 객체 재요청은 200. GET/HEAD: 길이·digest 반환 |

### 객체 전송

초기에는 최대 크기를 제한한 **HTTPS 스트리밍 GET/PUT와 실패 시 전체 재시도**를 사용한다. 시작 제안값은 작은 fixture 수백 KiB–수 MiB이며 최종값은 시나리오 입력으로 정한다. 자체 청크 ACK·부분 재개 프로토콜을 처음부터 만들지 않는다.

각 시도는 transferId, requestId, attemptId, expectedBytes, receivedBytes, expectedDigest, computedDigest, 시작/종료/실패 원인을 기록한다. 라이브러리의 읽기 버퍼 조각이나 HTTP chunked 전송 단위는 업무 청크가 아니다. 하나의 객체가 여러 TCP 세그먼트로 나뉘어도 객체는 한 개다.

송신 manifest의 길이·SHA-256과 **실제로 수신한 바이트**의 길이·SHA-256을 비교한다. 완료된 객체만 최종 경로에서 GET할 수 있다. 연결 단절로 남은 임시 파일은 만료 정책으로 지운다. 이후 큰 객체 때문에 부분 재개가 필요해지면 offset/range, chunk digest, 저장 완료 범위 계약을 별도 추가하고 중복·범위 겹침·재시작 검증을 수행한다.

이번 최초 검수의 업무·객체·DB 통신은 모두 TCP를 사용한다. UDP 텔레메트리는 마지막 절의 선택 확장이다.

## 6. 실제 DB와 저장소를 잇는 상태 전이

### 경남 입력 수락과 시험

```text
REQUESTED → FETCHING → VALIDATING → OBJECT_STORED → INPUT_ACCEPTED
  → TEST_QUEUED → TEST_RUNNING → RESULT_STORED → RESULT_COMMITTED → NOTIFIED
```

1. 경남 API는 시험 요청과 다운로드 job을 하나의 DB 트랜잭션으로 등록한다.
2. worker가 대전 객체를 HTTPS로 읽고 수신 바이트를 검증한다. 검증된 입력을 경남 객체 서비스에 PUT하고 저장 완료 응답을 확인한다.
3. 경남 DB 트랜잭션에서 입력 객체 참조와 `INPUT_ACCEPTED`, 시험 job을 함께 커밋한다. **이 커밋 전에는 시험을 실행하지 않는다.**
4. worker가 DB의 실행 가능한 job을 점유한 뒤 시험 프로그램을 실행한다. 입력은 경남 객체 서비스에서 읽는다. 프로그램 종료와 실제 결과로 PASS/FAIL/ERROR를 결정한다.
5. 보고서와 로그를 경남 객체 서비스에 저장한다. 시험 측정과 결과·상태·대전 통지 outbox를 같은 DB 트랜잭션으로 커밋한다.
6. outbox 발송기가 대전 결과 API에 통지한다. 통지는 재전송될 수 있고 대전은 중복 적용을 막는다.

API와 worker를 한 프로세스에서 실행하더라도 작업 상태는 DB가 원본이다. 긴 다운로드나 시험 동안 DB 트랜잭션을 열어 놓지 않는다. job 점유·lease 갱신·완료만 짧은 트랜잭션으로 처리한다. 첫 worker 수는 1로 제한할 수 있다. 다중 worker 확장에서는 `FOR UPDATE SKIP LOCKED`와 lease/세대 번호를 사용하되, 해당 잠금 방식은 일반 조회의 일관성 대체가 아니라 queue 처리용으로 쓴다. [PostgreSQL SELECT 잠금 규칙](https://www.postgresql.org/docs/current/sql-select.html)

같은 명령의 재전송은 새 시험 job이나 testRunId를 만들지 않는다. 그러나 worker 장애 후에는 동일 testRunId에서 `executionAttempt`와 lease `generation`을 갱신해 시험 도구를 재실행할 수 있다. executionAttempt는 실제 시험 실행 시도이며 HTTP 통신 시도의 attemptId와 다르다. 이전 generation의 늦은 완료 쓰기는 거절하고 `UNIQUE(test_run_id)`와 트랜잭션으로 최종 결과를 하나만 확정한다. 네트워크·프로세스 전체에 exactly-once 실행을 보장한다고 표현하지 않는다.

### 대전 결과 확인·승인과 전남 인수

```text
RESULT_FETCHING → RESULT_REGISTERED → AWAITING_APPROVAL
  → APPROVED → RELEASE_COMMITTED → HANDOFF_REQUESTED
  → OPS_FETCHING → OPS_VALIDATING → OPS_COMMITTED → HANDOFF_ACCEPTED
```

대전은 경남 결과와 보고서를 검증하고 자신의 객체 저장소/DB에 등록한다. 승인자는 정확한 artifact/version/digest와 resultId를 지정한다. workload-driver를 승인 도구로 쓰더라도 요청 제출과 승인에 별도 역할 자격을 사용한다. 자동 승인 실험은 명시한 정책이 있을 때만 켠다.

릴리스는 유효한 PASS 결과와 해당 조합의 승인으로 생성한다. 먼저 명령에 연결한 고정 approvalId·releaseId로 불변 manifest를 만들고 입력·결과 digest, 제품 형상, 시험 도구/계획 버전, 승인 ID를 묶어 dev-objects에 PUT한다. PUT 성공 후 DB 트랜잭션에서 대상 상태·권한·PASS 조건을 다시 확인하고 승인·릴리스·인계 outbox를 함께 커밋한다. 객체 PUT 성공만으로 승인된 릴리스로 게시하지 않는다. 이후 DB 실패 시 해당 객체는 미등록 후보이며 같은 명령의 재시도로 등록하거나 보존 정책에 따라 정리한다. 승인 후 입력이 바뀌면 새 버전·시험·승인이 필요하다.

전남은 manifest와 객체들을 실제로 받아 검증·저장한 뒤 ops-db에서 인수 완료와 `HandoffAccepted` outbox를 같은 트랜잭션으로 커밋한다. 발송기는 `POST dev-api /v1/handoffs/{handoffId}/receipts`로 통지한다. 대전은 releaseId·manifestDigest·인수 참조를 대조하고 인계 완료와 receipt를 함께 커밋한 뒤 2xx를 반환한다. 대전 커밋 후 응답이 유실되면 같은 requestId/key의 통지 재시도에 기존 결과를 반환한다. 전남의 인수 완료와 통지 전달 상태는 별도로 유지하며, 대전 확인 전에는 전체 업무의 인계 완료를 표시하지 않는다.

`HANDOFF_ACCEPTED`는 운용기관의 패키지 인수 완료다. 실제 위성에 업로드하거나 운용 중인 소프트웨어가 바뀌었다는 뜻은 아니다. 초기 형상 상태는 STAGED이며, ACTIVE 전환과 롤백은 별도 승인된 명령으로 확장한다.

## 7. 최소 PostgreSQL 엔터티·키·소유권

처음부터 모든 산업 업무를 일반화하지 않는다. 아래 테이블이면 한 건의 실험과 실패 복구를 설명할 수 있다. 공통 ID는 UUID 등 안정적인 값으로 생성하고 네트워크 주소와 분리한다.

| DB | 테이블 | PK / 관계·유일성 / 핵심 필드 |
|---|---|---|
| dev-db | `artifacts` | PK artifact_id; UNIQUE(project_id, name, version); object_digest, bytes, fixture/build tool version |
| dev-db | `workflows` | PK workflow_id; FK artifact_id; run_id, test_request_id 외부 참조, target/config, test_plan_version, state, state_version |
| dev-db | `received_results` | PK result_id; FK workflow_id; remote_test_run_id, input_digest, verdict, report_digest, verified |
| dev-db | `approvals` | PK approval_id; FK workflow_id/result_id; artifact_digest, actor/role, decision, reason, policy_version |
| dev-db | `releases` | PK release_id; FK artifact_id/result_id/approval_id; manifest_digest, target_config, state |
| dev-db | `handoffs` / `handoff_receipts` | handoffs PK handoff_id, FK release_id. receipts PK receipt_id, FK/UNIQUE handoff_id; 상대 인수 참조와 manifest_digest. 인계 완료·receipt를 같은 트랜잭션으로 적용 |
| test-db | `test_requests` | PK test_request_id; UNIQUE(producer_id, idempotency_key); workflow_id 외부 참조, 최초 request_id, 입력·계획·형상 참조 |
| test-db | `test_jobs` | PK test_run_id; FK/UNIQUE test_request_id; input_digest, local_object_digest, state, lease_generation, execution_attempt |
| test-db | `test_results` | PK result_id; UNIQUE(test_run_id), FK test_run_id; verdict, report_digest, runner_version, complete |
| test-db | `test_samples` | PK(test_run_id, channel, sequence); FK test_run_id; sampled_at, value, unit, quality |
| ops-db | `handoffs` | PK handoff_id; UNIQUE(producer_id, idempotency_key); release_id 외부 참조, manifest_digest, target_config, state, receipt_id |
| ops-db | `configurations` | PK configuration_id; FK handoff_id; state STAGED/ACTIVE/RETIRED, previous_configuration_id |

시험 업무 요청은 testRequestId, 그 요청의 실행은 testRunId로 구분한다. 초기에는 시험 요청당 실행 레코드 하나를 둔다. 사용자가 의도한 재시험은 새 testRequestId와 testRunId를 생성하고, worker 장애 복구는 기존 testRunId의 executionAttempt/generation만 갱신한다. 하나의 시험 요청에 여러 독립 실행을 허용하려면 유일성 제약과 API 규칙을 함께 변경한다.

각 DB에 필요한 공통 테이블은 다음과 같다.

- `object_refs`: PK `(store_id, digest)`; bytes, 상태. 내용은 불변 객체이고 한 바이트 복제본의 저장 상태는 저장소별로 구분한다.
- `commands`: PK `(producer_id, command_type, idempotency_key)`; request_id, payload_digest, 처리 상태, 최초 응답. 중복 요청과 다른 본문의 키 충돌을 구분한다.
- `outbox`: PK request_id; payload, target_service, attempt_id, delivery_attempt_count, next_attempt_at, 상태. 논리 통지 ID는 유지하고 통신 시도별 attempt_id를 바꾼다. 업무 변경과 같은 트랜잭션으로 삽입한다.
- `jobs`: PK job_id; 종류, 대상 ID, 상태, lease_generation, execution_attempt. test-db의 test_jobs와 중복되는 실행 정보는 한쪽이 원본이 되도록 정하고 상세 구현 시 통합할 수 있다.
- `workflow_events`: PK event_id; UNIQUE(aggregate_id, aggregate_sequence); 이전/이후 상태, causation_id, DB 기록 시각. 명령 적용과 같은 트랜잭션에서 기록한다.
- `transfers`: PK transfer_id; 업무 ID, source/destination, request_id, 최근 attempt_id, 길이/digest, 상태·오류. 모든 통신 시도는 trace에 기록한다. 초기에는 청크 테이블이 필요 없다.

위의 외부 ID는 다른 기관 DB를 직접 가리키는 SQL FK가 아니다. 상대 서비스가 통지한 ID와 digest를 로컬 행에 기록하고 원본 소유자를 보존한다. 원격 DB 쓰기로 상태를 맞추지 않는다. DB의 run_id는 공통 봉투의 runId와 대응하며 업무 추적과 결과 manifest를 연결한다. 모든 관련 job·통지·trace에서 이 연결을 보존한다.

객체 저장과 DB 커밋은 서로 다른 자원이다. 객체 PUT 성공 후 DB에 실패하면 미등록 객체가 남는다. worker가 같은 digest를 등록 재시도하거나 유예시간 뒤 참조 없는 객체를 정리한다. DB를 먼저 ACCEPTED로 바꾼 뒤 파일을 저장하지 않는다. 삭제는 보존 정책과 참조 검사를 거치며 시험 중인 객체를 지우지 않는다.

## 8. 실제 시간과 시뮬레이션 시간을 섞지 않는다

실제 서비스는 UTC wall time과 monotonic 시간을 기록한다. OMNeT 내부 simTime을 컨테이너가 자체 생성해 업무 생성 시각으로 쓰지 않는다.

| 시간/순서 필드 | 의미 |
|---|---|
| `created_at_utc`, `sampled_at_utc` | 실제 서비스에서 생성/측정한 UTC 시각. 원천과 clock domain 기록 |
| `monotonic_ns`, `process_boot_id` | 같은 프로세스 실행 안의 경과 시간과 순서. 다른 boot 간 직접 빼지 않음 |
| `db_recorded_at` | SQL 행을 기록한 시각. 트랜잭션의 실제 commit 시각이라고 명명하지 않음 |
| `commit_ack_observed_at` | 드라이버 COMMIT 호출이 성공 반환한 뒤 앱이 기록한 관찰 시각. 실제 WAL commit 순간과는 구분 |
| `object_commit_ack_at` | 객체 서비스 저장 성공 응답을 받은 관찰 시각 |
| `simTime`, `eventNumber` | TAP/INET 경로에서 OMNeT가 사건을 관찰한 시각과 순서 |
| `state_version`, `aggregate_sequence`, `causation_id` | 시계 정밀도나 로그 도착 순서와 별개인 업무 인과관계 |

`RealTimeScheduler`가 외부 서비스와 실시간으로 진행하는 동안 실행 시작의 wall/monotonic/simTime 대응점을 기록한다. 지연·실시간 이탈도 측정한다. 실제 Docker 시험에서는 GUI 일시정지나 느린 재생으로 시간을 늘려 해석하지 않는다. TCP 타이머와 실제 DB/worker는 계속 움직이기 때문이다.

DB 행에 기록된 `now()`나 앱의 요청 시각만으로 내구성 완료를 주장하지 않는다. 완료 조건은 커밋 성공 응답, 별도 DB 연결의 SELECT로 확인한 상태, 외부 객체 검증을 함께 사용한다. 업무 SQL은 반드시 모델 경로를 통과한다. 독립 판정용 read-only SELECT는 Docker exec 또는 별도 관리 조회도 허용하되 측정 밖 검증으로 표시한다. 이 경로로 업무 입력·파일 전달·DB 쓰기를 대신 수행하지 않는다. 서로 다른 프로세스의 로그 시각이 조금 뒤집혔다고 상태 인과관계를 바꾸지 않는다. 상태 버전·causation·실제 DB 조회가 기준이다.

HTTPS·TLS SQL의 packet capture는 업무 본문을 평문으로 해석할 수 있다고 가정하지 않는다. 업무 ID는 서비스 로그/HTTP trace에 남기고 connection tuple, 연결 세대, request attempt, 시각 범위와 연결한다. 초기 HTTP/1.1 연결에서 동시에 한 요청만 보내도록 제한하면 대응을 단순화할 수 있다. NAT 없는 endpoint 주소를 유지하되 TLS 패킷 하나가 업무 하나라는 판정은 하지 않는다. OMNeT packet/treeId와 workflowId가 동일하다고 기록하지 않는다.

## 9. 기동·마이그레이션·재시작·자격 증명

1. 이미지 버전/digest와 fixture·시험 도구 버전을 고정한다. 실행 manifest에는 Compose 설정 해시, 입력, schema version, 시간 대응점을 남긴다.
2. 지역별 6개 영속 volume(DB 3, 객체 3)을 준비한다. 기존 데이터는 명시적인 초기화 요청 없이 삭제하지 않는다. 컨테이너 교체와 데이터 삭제를 구분한다.
3. TAP 경로와 주소를 구성하고 OMNeT 실시간 네트워크를 기동한 뒤 DB를 시작한다. 단순 포트 열림과 정상 SQL 응답을 구분한다. DB 연결 경로도 모델을 통과한다.
4. 지역별 migration 작업이 schema_version과 필요한 DDL을 적용한다. migration 전용 권한을 사용하고 API의 평상시 계정에는 DDL 권한을 주지 않는다. 한 DB의 migration은 한 실행자만 수행한다.
5. 객체 서비스가 자신의 volume을 검사하고 확정 객체만 제공한다. 임시 객체는 재시작 정리 대상으로 식별한다.
6. API/worker는 DB schema와 객체 서비스 준비를 확인한 뒤 readiness를 통과한다. DB 장애 중 작업을 성공 수락하지 않는다.
7. worker는 커밋된 job/outbox를 조회해 재개한다. lease가 만료된 실행은 같은 testRunId의 executionAttempt/generation과 원인을 남기고 재실행한다. 오래된 worker의 완료 쓰기는 generation 조건으로 거절한다. outbox의 통신 재시도는 requestId를 유지하고 attemptId만 바꾼다.
8. workload-driver로 정상/실패 fixture를 각각 제출한다. 최초 실험 전후의 DB·객체 상태와 packet 경로를 함께 확인한다.

비밀번호, 서비스 토큰, 승인 자격, TLS 키를 소스·이미지·명령행에 넣지 않는다. Docker Compose secrets의 파일 전달을 사용하고 필요한 서비스에만 접근을 부여한다. 자격 파일 자체의 호스트 권한과 보관은 별도로 관리하며 Compose 파일 mount가 자동적인 저장 암호화를 의미한다고 보지 않는다. [Docker Compose secrets](https://docs.docker.com/compose/how-tos/use-secrets/)

DB마다 애플리케이션 계정, migration 계정, 검증용 read-only 계정을 구분한다. 서비스 인증서는 고정 실험 CA와 이름을 기준으로 검증하며 `verify=false`를 기본값으로 쓰지 않는다. 승인 역할은 job 요청 권한과 구분한다. 최소 구성에는 고가용성 DB 복제나 자동 백업 서비스를 추가하지 않지만, 상태 재시작 검증과 데이터 보존 확인은 필수다.

## 10. 정상 업무와 실패 업무의 구체적인 진행

**정상:** driver가 정상 fixture로 W1을 만든다. dev-api가 실제 패키징 작업으로 A1을 생성해 dev-objects에 저장하고 dev-db에 등록한다. 경남은 시험 요청을 수락한 뒤 A1 바이트를 받아 test-objects에 저장하고 test-db에서 입력 수락을 커밋한다. worker가 실제 시험 도구를 실행해 PASS 보고서를 만든다. 보고서와 결과 DB가 확정된 뒤 대전에 통지한다. 대전은 보고서를 검증·등록하고 별도 승인 명령을 받는다. 불변 릴리스 manifest PUT 성공 후 승인·릴리스 L1·인계 outbox를 커밋한다. 전남은 manifest와 A1·보고서를 받아 ops-objects에 저장하고 인수 완료·통지 outbox를 함께 커밋한다. 대전 receipt API가 인계 완료·receipt를 커밋한 뒤 2xx를 반환하며, 독립 조회로 양쪽 기록을 대조해야 W1 완료다.

| 실패 주입 | 기대 상태와 복구 |
|---|---|
| WAN을 다운로드 중 끊음 | 부분 바이트는 임시 파일만 존재. test job은 실행되지 않음. 연결 복구 후 같은 업무의 다음 attempt로 전체 전송 재시도 |
| 다른 digest의 바이트 전달 | 수신 객체 거절·검증 실패. TCP 전송 성공이어도 INPUT_ACCEPTED 금지 |
| 객체 PUT 성공 직후 test-db 연결 차단 | 객체는 남을 수 있으나 입력 수락/시험 없음. DB 복구 후 등록 재시도. 객체 하나 때문에 시험이 자동 시작되지 않음 |
| test-db 커밋 후 HTTP 응답 유실 | 동일 요청 재전송은 이미 생성된 job을 반환. 두 번째 시험을 새로 생성하지 않음 |
| worker를 시험 중 재시작 | 만료 lease 회수, 같은 testRunId의 executionAttempt/generation 갱신, 알려진 시험 재실행. 이전 세대의 완료 쓰기 거부, 최종 결과 한 개만 확정 |
| 실제 검사가 실패하는 fixture | 시험 프로세스 결과에서 FAIL 저장. 정상 전송 여부와 독립. 승인·릴리스 금지 |
| 결과 통지 두 번 전송 | 같은 resultId/inputDigest가 한 번만 등록됨. 내용이 다르면 충돌 |
| 대전의 인수 receipt 커밋 후 응답 유실 | 전남 outbox가 같은 requestId/key와 새 attemptId로 재전송. 대전은 기존 receipt·인계 결과를 반환하며 중복 등록하지 않음 |
| 승인 대상을 다른 artifact version으로 바꿈 | 대상 불일치 거절. 이전 PASS와 승인으로 새 바이트 릴리스 금지 |
| ops-objects 공간 부족 | ops-db는 인수 미완료. 대전 송신 성공을 전남 인수 성공으로 바꾸지 않음 |

재시도 횟수, 지수/고정 대기, 요청 timeout, 작업 deadline, 임시 파일 보존시간은 입력 설정으로 정한다. 무한 재시도와 고정 시각 성공 응답을 사용하지 않는다. 마감·취소된 작업에 뒤늦은 응답이 오면 상태·세대 번호를 확인하고 성공으로 되살리지 않는다.

## 11. 완료 판정과 후속 확장

필수 검증은 다음과 같다.

1. 실제 컨테이너 9개와 선택 driver가 각각 지정 역할을 수행한다. DB는 SQL로, 객체는 HTTPS로 확인된다. 기본 Docker bridge·host published port·공유 volume 우회가 없다.
2. API→DB 요청이 모델의 App/Data 경로를 통과하며 WAN 전송도 실제 경로를 지난다. DB 서비스 경로를 끊으면 업무 커밋이 중단된다.
3. 산출물 일부/전체를 보내지 않은 경우, 잘못된 digest, 형상 불일치에서는 시험을 시작하지 않는다.
4. 시험 결과는 실제 시험 프로세스 결과와 일치한다. 시험 도구를 실행하지 않고 timer만으로 PASS를 만드는 코드 경로가 없다.
5. 입력 수락·시험·결과·승인·릴리스·인수의 각 단계가 실제 DB 행과 불변 digest로 연결된다. PCAP의 도착 수만으로 DB 성공을 판정하지 않는다.
6. 요청·응답 중복과 COMMIT 전후 장애에도 최종 업무 효과가 중복되지 않는다. 재시험/재전송 attempt는 숨기지 않고 남긴다.
7. API·worker·DB·객체 컨테이너를 재시작한 뒤 확정 객체와 커밋된 상태가 유지된다. job/outbox가 합의한 재시도 정책으로 복구된다.
8. 산출물·결과·승인 조합을 바꾸면 릴리스가 거절된다. 전남 객체 저장/DB 커밋이 끝나기 전에 인수 완료를 반환하지 않는다.
9. TLS 패킷과 애플리케이션 trace의 대응 한계를 표시하며 시각은 wall/monotonic/sim을 구분한다. RealTimeScheduler 지연이 허용 기준을 넘는 실행은 유효성 실패 또는 별도 결과로 분류한다.
10. 결과 파일/관찰기를 끄더라도 업무 DB 원본은 유지된다. OMNeT 측정 산출물을 업무 DB 대신 조회하지 않는다.

후속 확장은 대용량 부분 재개, 여러 worker와 자원별 queue, 별도 시계열 DB, 실제 Git/CI·제조 MES/PLM·HIL 연동, 운용 활성화/롤백, 고가용성/백업 자동화다. 이들을 초기 구현의 완료 조건에 섞지 않는다. 처음부터 필요한 것은 **실제 객체 바이트, 실제 SQL 커밋, 실제 시험 프로세스, 실제 승인·인수 상태, 이를 통과하는 실제 네트워크 경로**다.

## 12. 선택 확장: 텔레메트리

**이번 최초 검수에서 제외한다. UDP 수신 포트도 미확정이다.** 현재 9개 컨테이너의 필수 기능·배치·API·DB migration에 텔레메트리 송수신을 넣지 않는다. 먼저 JSON fixture 개발→시험→승인→인수 흐름을 검증한다.

추후 이 기능을 선택하면 ops-api에 수집 기능을 추가하고 원천은 실험용 송신기 또는 실제 센서 중 명시한 하나로 정한다. 전송 방식과 포트, 스트림 발생 조건, 보존·결측 정책을 별도 확정한다. 유실 관찰을 위해 UDP를 선택하는 경우의 제안 계약은 다음과 같다.

- 메시지: `schemaVersion, streamId, sourceId, sequence, sampledAtUtc, metric, value, unit, quality`. 원천 재시작으로 순번을 초기화할 때 새 streamId를 발급한다.
- 저장: ops-db의 선택 테이블 `telemetry_samples`, PK `(stream_id, sequence)`, 원천 시각과 수신 시각을 구분한다. 실제 센서의 측정인지 생성한 시험 데이터인지 출처를 기록한다.
- 검증: sequence gap·중복·재정렬·수신 지연을 구분하며 받지 않은 시료를 정상 측정값으로 생성하지 않는다. UDP 수신을 산출물 저장·승인·인수의 완료 증거로 쓰지 않는다.

텔레메트리를 추가하더라도 시험 측정, 관계형 업무 상태, OMNeT 네트워크 관측과 데이터 의미를 구분한다.
