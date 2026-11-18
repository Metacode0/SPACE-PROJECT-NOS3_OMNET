-- 경남 시험 DB 예시 데이터. 설계: docs/design/reviews/data-workflow-review.md 7절(test-db 테이블).
-- 대전 개발 DB와 같은 업무 번호(WF-2026-0101·0117·0123)로 이어 본다. 다시 넣어도 같은 결과다.
-- 지우려면: drop table workflow_events, test_samples, test_results, test_jobs, test_requests cascade;
set client_min_messages = warning;
begin;

create or replace function dt_digest(t text) returns text language sql immutable
  as $$ select encode(sha256(convert_to(t, 'UTF8')), 'hex') $$;
comment on function dt_digest(text) is '예시 데이터의 지문(SHA-256)을 만든다. 같은 글자면 세 DB에서 같은 지문이 나온다';

create table if not exists test_requests (
  test_request_id text primary key, producer_id text not null, idempotency_key text not null, workflow_id text not null,
  input_digest text not null, test_plan text not null, target_config text, requested_at timestamptz not null,
  unique (producer_id, idempotency_key));
comment on table test_requests is '대전에서 받은 시험 요청. 같은 요청이 두 번 와도 한 번만 받는다';
comment on column test_requests.test_request_id is '시험 요청 번호';
comment on column test_requests.producer_id is '요청한 곳';
comment on column test_requests.idempotency_key is '중복 방지 열쇠. 같은 열쇠의 요청은 한 번만 처리한다';
comment on column test_requests.workflow_id is '대전의 업무 번호';
comment on column test_requests.input_digest is '시험할 파일 지문';
comment on column test_requests.test_plan is '시험 계획';
comment on column test_requests.target_config is '시험 대상 형상';
comment on column test_requests.requested_at is '받은 때';

create table if not exists test_jobs (
  test_run_id text primary key, test_request_id text not null unique references test_requests, input_digest text not null,
  local_object_digest text not null, facility text not null, state text not null, execution_attempt int not null,
  started_at timestamptz, finished_at timestamptz);
comment on table test_jobs is '실제로 돌린 시험(실행). 받은 파일 지문이 요청과 같을 때만 시작한다';
comment on column test_jobs.test_run_id is '시험 실행 번호';
comment on column test_jobs.test_request_id is '시험 요청 번호';
comment on column test_jobs.input_digest is '요청에 적힌 파일 지문';
comment on column test_jobs.local_object_digest is '경남이 실제로 받아 저장한 파일 지문. 위 값과 같아야 시험한다';
comment on column test_jobs.facility is '시험 설비';
comment on column test_jobs.state is '상태';
comment on column test_jobs.execution_attempt is '몇 번째 실행인지(장애로 다시 돌리면 는다)';
comment on column test_jobs.started_at is '시작한 때';
comment on column test_jobs.finished_at is '끝난 때';

create table if not exists test_results (
  result_id text primary key, test_run_id text not null unique references test_jobs,
  verdict text not null check (verdict in ('PASS', 'FAIL')), report_digest text not null, runner_version text not null,
  summary text, completed_at timestamptz not null);
comment on table test_results is '시험 판정과 보고서';
comment on column test_results.result_id is '결과 번호';
comment on column test_results.test_run_id is '시험 실행 번호';
comment on column test_results.verdict is '판정';
comment on column test_results.report_digest is '보고서 지문';
comment on column test_results.runner_version is '시험 프로그램 버전';
comment on column test_results.summary is '요약';
comment on column test_results.completed_at is '판정한 때';

create table if not exists test_samples (
  test_run_id text not null references test_jobs, channel text not null, sequence int not null,
  sampled_at timestamptz not null, value double precision not null, unit text not null, quality text not null,
  primary key (test_run_id, channel, sequence));
comment on table test_samples is '시험 중에 잰 값(시계열). 예: 열진공 챔버의 압력·온도';
comment on column test_samples.test_run_id is '시험 실행 번호';
comment on column test_samples.channel is '잰 것';
comment on column test_samples.sequence is '순번';
comment on column test_samples.sampled_at is '잰 때';
comment on column test_samples.value is '값';
comment on column test_samples.unit is '단위';
comment on column test_samples.quality is '값의 품질';

create table if not exists workflow_events (
  workflow_id text not null, at timestamptz not null, site text not null, step text not null, detail text,
  primary key (workflow_id, step));
comment on table workflow_events is '업무가 지나간 단계를 시간순으로 남긴 기록(경남 쪽)';
comment on column workflow_events.workflow_id is '업무 번호';
comment on column workflow_events.at is '때';
comment on column workflow_events.site is '사이트';
comment on column workflow_events.step is '단계';
comment on column workflow_events.detail is '내용';

insert into test_requests values
  ('TR-0101', 'dev-api', 'WF-2026-0101/test', 'WF-2026-0101', dt_digest('KSAT-1|비행 소프트웨어|1.3.2'), '열진공 시험 TVAC-07', 'KSAT-1 비행 형상 B', '2026-11-02 09:21+09'),
  ('TR-0117', 'dev-api', 'WF-2026-0117/test', 'WF-2026-0117', dt_digest('KSAT-1|비행 소프트웨어|1.4.0'), '열진공 시험 TVAC-07', 'KSAT-1 비행 형상 B', '2026-11-10 10:16+09'),
  ('TR-0123', 'dev-api', 'WF-2026-0123/test', 'WF-2026-0123', dt_digest('KSAT-1|지상국 안테나 지향표|0.9.0'), '인터페이스 호환 시험 IF-03', '고흥 지상국 S밴드', '2026-11-12 15:51+09')
  on conflict do nothing;

insert into test_jobs values
  ('RUN-0101', 'TR-0101', dt_digest('KSAT-1|비행 소프트웨어|1.3.2'), dt_digest('KSAT-1|비행 소프트웨어|1.3.2'), '열진공 챔버 1호', 'COMPLETED', 1, '2026-11-03 10:00+09', '2026-11-04 17:30+09'),
  ('RUN-0117', 'TR-0117', dt_digest('KSAT-1|비행 소프트웨어|1.4.0'), dt_digest('KSAT-1|비행 소프트웨어|1.4.0'), '열진공 챔버 1호', 'COMPLETED', 1, '2026-11-11 10:00+09', '2026-11-12 15:40+09'),
  ('RUN-0123', 'TR-0123', dt_digest('KSAT-1|지상국 안테나 지향표|0.9.0'), dt_digest('KSAT-1|지상국 안테나 지향표|0.9.0'), '지상국 모의 시험대', 'COMPLETED', 2, '2026-11-13 09:00+09', '2026-11-13 10:40+09')
  on conflict do nothing;

insert into test_results values
  ('RES-0101', 'RUN-0101', 'PASS', dt_digest('report|RUN-0101'), 'tvac-runner 3.1', '저온·고온 유지 중 모든 기능 정상', '2026-11-04 17:55+09'),
  ('RES-0117', 'RUN-0117', 'PASS', dt_digest('report|RUN-0117'), 'tvac-runner 3.2', '저온 −40 °C·고온 60 °C 유지 중 모든 기능 정상', '2026-11-12 16:00+09'),
  ('RES-0123', 'RUN-0123', 'FAIL', dt_digest('report|RUN-0123'), 'if-runner 1.4', '명령 응답 시간 초과 2건(기준 500 ms)', '2026-11-13 10:50+09')
  on conflict do nothing;

-- 열진공 시험(RUN-0117): 챔버를 진공으로 만든 뒤 −40 °C(저온)와 60 °C(고온)를 오간다
insert into test_samples values
  ('RUN-0117', '챔버 압력', 1, '2026-11-11 10:00+09', 1013, 'mbar', 'GOOD'),
  ('RUN-0117', '챔버 압력', 2, '2026-11-11 10:30+09', 0.21, 'mbar', 'GOOD'),
  ('RUN-0117', '챔버 압력', 3, '2026-11-11 11:00+09', 0.00005, 'mbar', 'GOOD'),
  ('RUN-0117', '챔버 압력', 4, '2026-11-11 14:00+09', 0.0000039, 'mbar', 'GOOD'),
  ('RUN-0117', '챔버 압력', 5, '2026-11-12 09:00+09', 0.0000040, 'mbar', 'GOOD'),
  ('RUN-0117', '챔버 압력', 6, '2026-11-12 15:30+09', 1013, 'mbar', 'GOOD'),
  ('RUN-0117', '챔버 온도', 1, '2026-11-11 10:00+09', 23.0, '°C', 'GOOD'),
  ('RUN-0117', '챔버 온도', 2, '2026-11-11 12:00+09', -10.0, '°C', 'GOOD'),
  ('RUN-0117', '챔버 온도', 3, '2026-11-11 14:00+09', -40.0, '°C', 'GOOD'),
  ('RUN-0117', '챔버 온도', 4, '2026-11-11 22:00+09', -40.0, '°C', 'GOOD'),
  ('RUN-0117', '챔버 온도', 5, '2026-11-12 04:00+09', 60.0, '°C', 'GOOD'),
  ('RUN-0117', '챔버 온도', 6, '2026-11-12 12:00+09', 60.0, '°C', 'GOOD'),
  ('RUN-0117', '챔버 온도', 7, '2026-11-12 15:30+09', 24.0, '°C', 'GOOD'),
  ('RUN-0117', '위성 탑재체 온도', 1, '2026-11-11 10:00+09', 23.5, '°C', 'GOOD'),
  ('RUN-0117', '위성 탑재체 온도', 2, '2026-11-11 14:00+09', -31.0, '°C', 'GOOD'),
  ('RUN-0117', '위성 탑재체 온도', 3, '2026-11-11 22:00+09', -38.5, '°C', 'GOOD'),
  ('RUN-0117', '위성 탑재체 온도', 4, '2026-11-12 04:00+09', 41.0, '°C', 'SUSPECT'),
  ('RUN-0117', '위성 탑재체 온도', 5, '2026-11-12 12:00+09', 57.5, '°C', 'GOOD'),
  ('RUN-0123', '명령 응답 시간', 1, '2026-11-13 09:10+09', 180, 'ms', 'GOOD'),
  ('RUN-0123', '명령 응답 시간', 2, '2026-11-13 09:20+09', 210, 'ms', 'GOOD'),
  ('RUN-0123', '명령 응답 시간', 3, '2026-11-13 09:30+09', 640, 'ms', 'GOOD'),
  ('RUN-0123', '명령 응답 시간', 4, '2026-11-13 09:40+09', 195, 'ms', 'GOOD'),
  ('RUN-0123', '명령 응답 시간', 5, '2026-11-13 09:50+09', 720, 'ms', 'GOOD'),
  ('RUN-0123', '명령 응답 시간', 6, '2026-11-13 10:00+09', 205, 'ms', 'GOOD')
  on conflict do nothing;

insert into workflow_events values
  ('WF-2026-0101', '2026-11-02 09:21+09', '경남', '시험 요청 받음', 'DMZ 창구가 받아 안쪽 시험 서버로 넘김'),
  ('WF-2026-0101', '2026-11-03 09:40+09', '경남', '입력 파일 검증', '받은 파일 지문이 요청과 같음'),
  ('WF-2026-0101', '2026-11-03 10:00+09', '경남', '시험 시작', '열진공 챔버 1호'),
  ('WF-2026-0101', '2026-11-04 17:55+09', '경남', '시험 판정', '합격'),
  ('WF-2026-0101', '2026-11-04 18:00+09', '경남', '결과 통지', 'DMZ 창구를 거쳐 대전에 결과 전달'),
  ('WF-2026-0117', '2026-11-10 10:16+09', '경남', '시험 요청 받음', 'DMZ 창구가 받아 안쪽 시험 서버로 넘김'),
  ('WF-2026-0117', '2026-11-11 09:40+09', '경남', '입력 파일 검증', '받은 파일 지문이 요청과 같음'),
  ('WF-2026-0117', '2026-11-11 10:00+09', '경남', '시험 시작', '열진공 챔버 1호. 진공 뒤 −40 °C·60 °C 유지'),
  ('WF-2026-0117', '2026-11-12 16:00+09', '경남', '시험 판정', '합격'),
  ('WF-2026-0117', '2026-11-12 16:05+09', '경남', '결과 통지', 'DMZ 창구를 거쳐 대전에 결과 전달'),
  ('WF-2026-0123', '2026-11-12 15:51+09', '경남', '시험 요청 받음', 'DMZ 창구가 받아 안쪽 시험 서버로 넘김'),
  ('WF-2026-0123', '2026-11-13 08:50+09', '경남', '입력 파일 검증', '받은 파일 지문이 요청과 같음'),
  ('WF-2026-0123', '2026-11-13 09:00+09', '경남', '시험 시작', '지상국 모의 시험대(두 번째 시도)'),
  ('WF-2026-0123', '2026-11-13 10:50+09', '경남', '시험 판정', '불합격. 응답 시간 초과 2건'),
  ('WF-2026-0123', '2026-11-13 10:52+09', '경남', '결과 통지', 'DMZ 창구를 거쳐 대전에 결과 전달')
  on conflict do nothing;

commit;
