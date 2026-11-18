-- 대전 개발 DB 예시 데이터. 설계: docs/design/reviews/data-workflow-review.md 7절(dev-db 테이블).
-- 업무 세 건: WF-2026-0101(비행 SW 1.3.2, 운용 중) · WF-2026-0117(비행 SW 1.4.0, 운용 대기) · WF-2026-0123(안테나 지향표 0.9.0, 시험 불합격·반려).
-- 다시 넣어도 같은 결과다(이미 있으면 건너뛴다). 지우려면: drop table workflow_events, handoff_receipts, handoffs, releases, approvals, received_results, workflows, artifacts cascade;
-- 웹 콘솔 [데이터] 탭이 테이블·열 설명(COMMENT)을 그대로 화면에 쓴다.
set client_min_messages = warning;
begin;

create or replace function dt_digest(t text) returns text language sql immutable
  as $$ select encode(sha256(convert_to(t, 'UTF8')), 'hex') $$;
comment on function dt_digest(text) is '예시 데이터의 지문(SHA-256)을 만든다. 같은 글자면 세 DB에서 같은 지문이 나온다';

create table if not exists artifacts (
  artifact_id text primary key, project text not null, name text not null, version text not null,
  object_digest text not null, bytes bigint not null, build_tool text, created_at timestamptz not null,
  unique (project, name, version));
comment on table artifacts is '개발한 소프트웨어 패키지(산출물). 한 번 등록하면 내용과 버전을 바꾸지 않는다';
comment on column artifacts.artifact_id is '패키지 번호';
comment on column artifacts.project is '사업(위성) 이름';
comment on column artifacts.name is '패키지 이름';
comment on column artifacts.version is '버전';
comment on column artifacts.object_digest is '파일 지문(SHA-256). 시험·운용 쪽이 같은 파일인지 이것으로 확인한다';
comment on column artifacts.bytes is '파일 크기(바이트)';
comment on column artifacts.build_tool is '만든 도구와 버전';
comment on column artifacts.created_at is '등록한 때';

create table if not exists workflows (
  workflow_id text primary key, artifact_id text not null references artifacts,
  test_request_id text, target_config text, test_plan text, state text not null, updated_at timestamptz not null);
comment on table workflows is '업무 한 건(패키지 하나가 시험·승인·인계를 거치는 과정)의 지금 상태';
comment on column workflows.workflow_id is '업무 번호. 세 사이트 DB에서 같은 번호로 이어 본다';
comment on column workflows.artifact_id is '대상 패키지 번호';
comment on column workflows.test_request_id is '경남에 보낸 시험 요청 번호';
comment on column workflows.target_config is '적용할 대상(위성·지상국 형상)';
comment on column workflows.test_plan is '시험 계획';
comment on column workflows.state is '지금 단계';
comment on column workflows.updated_at is '마지막으로 바뀐 때';

create table if not exists received_results (
  result_id text primary key, workflow_id text not null references workflows, remote_test_run_id text not null,
  input_digest text not null, verdict text not null check (verdict in ('PASS', 'FAIL')), report_digest text,
  verified boolean not null, received_at timestamptz not null);
comment on table received_results is '경남 시험 기관에서 돌려받은 시험 결과';
comment on column received_results.result_id is '결과 번호';
comment on column received_results.workflow_id is '업무 번호';
comment on column received_results.remote_test_run_id is '경남의 시험 실행 번호';
comment on column received_results.input_digest is '시험한 파일 지문. 대전이 보낸 패키지와 같아야 한다';
comment on column received_results.verdict is '판정';
comment on column received_results.report_digest is '시험 보고서 지문';
comment on column received_results.verified is '보고서를 받아 지문까지 확인했는지';
comment on column received_results.received_at is '받은 때';

create table if not exists approvals (
  approval_id text primary key, workflow_id text not null references workflows, result_id text not null references received_results,
  artifact_digest text not null, actor text not null, role text not null,
  decision text not null check (decision in ('APPROVED', 'REJECTED')), reason text, decided_at timestamptz not null);
comment on table approvals is '시험 결과를 보고 사람이 내린 승인·반려 기록';
comment on column approvals.approval_id is '승인 번호';
comment on column approvals.workflow_id is '업무 번호';
comment on column approvals.result_id is '근거가 된 시험 결과';
comment on column approvals.artifact_digest is '승인한 파일 지문';
comment on column approvals.actor is '결정한 사람';
comment on column approvals.role is '결정한 사람의 역할';
comment on column approvals.decision is '결정';
comment on column approvals.reason is '까닭';
comment on column approvals.decided_at is '결정한 때';

create table if not exists releases (
  release_id text primary key, artifact_id text not null references artifacts, result_id text not null references received_results,
  approval_id text not null references approvals, manifest_digest text not null, target_config text, state text not null,
  released_at timestamptz not null);
comment on table releases is '승인을 받아 운용 기관에 넘길 수 있게 된 배포본(릴리스)';
comment on column releases.release_id is '릴리스 번호';
comment on column releases.artifact_id is '패키지 번호';
comment on column releases.result_id is '근거 시험 결과';
comment on column releases.approval_id is '근거 승인';
comment on column releases.manifest_digest is '배포 목록(manifest) 지문. 전남이 받은 것과 같아야 한다';
comment on column releases.target_config is '적용 대상';
comment on column releases.state is '상태';
comment on column releases.released_at is '배포한 때';

create table if not exists handoffs (
  handoff_id text primary key, release_id text not null references releases, state text not null, sent_at timestamptz not null);
comment on table handoffs is '전남 운용 기관에 릴리스를 넘긴(인계) 기록';
comment on column handoffs.handoff_id is '인계 번호';
comment on column handoffs.release_id is '넘긴 릴리스';
comment on column handoffs.state is '상태';
comment on column handoffs.sent_at is '보낸 때';

create table if not exists handoff_receipts (
  receipt_id text primary key, handoff_id text not null unique references handoffs, remote_ref text not null,
  manifest_digest text not null, received_at timestamptz not null);
comment on table handoff_receipts is '전남이 "잘 받았다"고 돌려준 인수 확인';
comment on column handoff_receipts.receipt_id is '확인 번호';
comment on column handoff_receipts.handoff_id is '인계 번호';
comment on column handoff_receipts.remote_ref is '전남 쪽 인수 번호';
comment on column handoff_receipts.manifest_digest is '전남이 받은 배포 목록 지문';
comment on column handoff_receipts.received_at is '확인을 받은 때';

create table if not exists workflow_events (
  workflow_id text not null, at timestamptz not null, site text not null, step text not null, detail text,
  primary key (workflow_id, step));
comment on table workflow_events is '업무가 지나간 단계를 시간순으로 남긴 기록(대전 쪽)';
comment on column workflow_events.workflow_id is '업무 번호';
comment on column workflow_events.at is '때';
comment on column workflow_events.site is '사이트';
comment on column workflow_events.step is '단계';
comment on column workflow_events.detail is '내용';

insert into artifacts values
  ('ART-0101', 'KSAT-1', '비행 소프트웨어', '1.3.2', dt_digest('KSAT-1|비행 소프트웨어|1.3.2'), 17842176, 'build-kit 2.4', '2026-11-02 09:12+09'),
  ('ART-0117', 'KSAT-1', '비행 소프트웨어', '1.4.0', dt_digest('KSAT-1|비행 소프트웨어|1.4.0'), 18432000, 'build-kit 2.5', '2026-11-10 10:05+09'),
  ('ART-0123', 'KSAT-1', '지상국 안테나 지향표', '0.9.0', dt_digest('KSAT-1|지상국 안테나 지향표|0.9.0'), 524288, 'fds-export 1.1', '2026-11-12 15:40+09')
  on conflict do nothing;

insert into workflows values
  ('WF-2026-0101', 'ART-0101', 'TR-0101', 'KSAT-1 비행 형상 B', '열진공 시험 TVAC-07', 'HANDOFF_ACCEPTED', '2026-11-06 16:20+09'),
  ('WF-2026-0117', 'ART-0117', 'TR-0117', 'KSAT-1 비행 형상 B', '열진공 시험 TVAC-07', 'HANDOFF_ACCEPTED', '2026-11-14 17:45+09'),
  ('WF-2026-0123', 'ART-0123', 'TR-0123', '고흥 지상국 S밴드', '인터페이스 호환 시험 IF-03', 'REJECTED', '2026-11-13 11:30+09')
  on conflict do nothing;

insert into received_results values
  ('RES-0101', 'WF-2026-0101', 'RUN-0101', dt_digest('KSAT-1|비행 소프트웨어|1.3.2'), 'PASS', dt_digest('report|RUN-0101'), true, '2026-11-04 18:02+09'),
  ('RES-0117', 'WF-2026-0117', 'RUN-0117', dt_digest('KSAT-1|비행 소프트웨어|1.4.0'), 'PASS', dt_digest('report|RUN-0117'), true, '2026-11-12 16:10+09'),
  ('RES-0123', 'WF-2026-0123', 'RUN-0123', dt_digest('KSAT-1|지상국 안테나 지향표|0.9.0'), 'FAIL', dt_digest('report|RUN-0123'), true, '2026-11-13 10:55+09')
  on conflict do nothing;

insert into approvals values
  ('APR-0101', 'WF-2026-0101', 'RES-0101', dt_digest('KSAT-1|비행 소프트웨어|1.3.2'), '김연구', '품질보증 책임자', 'APPROVED', '열진공 시험 합격, 보고서 확인', '2026-11-05 09:30+09'),
  ('APR-0117', 'WF-2026-0117', 'RES-0117', dt_digest('KSAT-1|비행 소프트웨어|1.4.0'), '김연구', '품질보증 책임자', 'APPROVED', '열진공 시험 합격(저온 −40 °C·고온 60 °C 유지 통과)', '2026-11-13 09:15+09'),
  ('APR-0123', 'WF-2026-0123', 'RES-0123', dt_digest('KSAT-1|지상국 안테나 지향표|0.9.0'), '박관제', '지상국 운용 책임자', 'REJECTED', '명령 응답 시간 초과 2건(기준 500 ms). 지향표 다시 만들 것', '2026-11-13 11:30+09')
  on conflict do nothing;

insert into releases values
  ('REL-0101', 'ART-0101', 'RES-0101', 'APR-0101', dt_digest('manifest|REL-0101'), 'KSAT-1 비행 형상 B', 'RELEASED', '2026-11-05 14:00+09'),
  ('REL-0117', 'ART-0117', 'RES-0117', 'APR-0117', dt_digest('manifest|REL-0117'), 'KSAT-1 비행 형상 B', 'RELEASED', '2026-11-13 14:20+09')
  on conflict do nothing;

insert into handoffs values
  ('HO-0101', 'REL-0101', 'HANDOFF_ACCEPTED', '2026-11-05 14:05+09'),
  ('HO-0117', 'REL-0117', 'HANDOFF_ACCEPTED', '2026-11-13 14:25+09')
  on conflict do nothing;

insert into handoff_receipts values
  ('RCPT-0101', 'HO-0101', 'JN-ACC-0101', dt_digest('manifest|REL-0101'), '2026-11-06 16:20+09'),
  ('RCPT-0117', 'HO-0117', 'JN-ACC-0117', dt_digest('manifest|REL-0117'), '2026-11-14 17:45+09')
  on conflict do nothing;

insert into workflow_events values
  ('WF-2026-0101', '2026-11-02 09:12+09', '대전', '패키지 등록', '비행 소프트웨어 1.3.2를 개발 DB와 파일 보관소에 등록'),
  ('WF-2026-0101', '2026-11-02 09:20+09', '대전', '시험 요청 보냄', '경남 시험 접수 창구(DMZ)로 열진공 시험 요청'),
  ('WF-2026-0101', '2026-11-04 18:02+09', '대전', '시험 결과 받음', '합격. 보고서 지문 확인'),
  ('WF-2026-0101', '2026-11-05 09:30+09', '대전', '승인', '품질보증 책임자 승인'),
  ('WF-2026-0101', '2026-11-05 14:00+09', '대전', '릴리스', '운용에 넘길 배포본 확정'),
  ('WF-2026-0101', '2026-11-05 14:05+09', '대전', '전남에 인계', '전남 릴리스 접수 창구(DMZ)로 보냄'),
  ('WF-2026-0101', '2026-11-06 16:20+09', '대전', '인수 확인 받음', '전남이 같은 배포본을 받았다고 확인'),
  ('WF-2026-0117', '2026-11-10 10:05+09', '대전', '패키지 등록', '비행 소프트웨어 1.4.0을 개발 DB와 파일 보관소에 등록'),
  ('WF-2026-0117', '2026-11-10 10:15+09', '대전', '시험 요청 보냄', '경남 시험 접수 창구(DMZ)로 열진공 시험 요청'),
  ('WF-2026-0117', '2026-11-12 16:10+09', '대전', '시험 결과 받음', '합격. 보고서 지문 확인'),
  ('WF-2026-0117', '2026-11-13 09:15+09', '대전', '승인', '품질보증 책임자 승인'),
  ('WF-2026-0117', '2026-11-13 14:20+09', '대전', '릴리스', '운용에 넘길 배포본 확정'),
  ('WF-2026-0117', '2026-11-13 14:25+09', '대전', '전남에 인계', '전남 릴리스 접수 창구(DMZ)로 보냄'),
  ('WF-2026-0117', '2026-11-14 17:45+09', '대전', '인수 확인 받음', '전남이 같은 배포본을 받았다고 확인'),
  ('WF-2026-0123', '2026-11-12 15:40+09', '대전', '패키지 등록', '지상국 안테나 지향표 0.9.0 등록'),
  ('WF-2026-0123', '2026-11-12 15:50+09', '대전', '시험 요청 보냄', '경남으로 인터페이스 호환 시험 요청'),
  ('WF-2026-0123', '2026-11-13 10:55+09', '대전', '시험 결과 받음', '불합격. 명령 응답 시간 초과 2건'),
  ('WF-2026-0123', '2026-11-13 11:30+09', '대전', '반려', '지상국 운용 책임자 반려. 운용에 넘기지 않는다')
  on conflict do nothing;

commit;
