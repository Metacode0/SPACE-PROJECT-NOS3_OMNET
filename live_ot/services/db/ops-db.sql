-- 전남 운용 DB 예시 데이터. 설계: docs/design/reviews/data-workflow-review.md 7절(ops-db 테이블).
-- 대전 개발 DB와 같은 업무 번호로 이어 본다. 다시 넣어도 같은 결과다.
-- 지우려면: drop table workflow_events, configurations, handoffs cascade;
set client_min_messages = warning;
begin;

create or replace function dt_digest(t text) returns text language sql immutable
  as $$ select encode(sha256(convert_to(t, 'UTF8')), 'hex') $$;
comment on function dt_digest(text) is '예시 데이터의 지문(SHA-256)을 만든다. 같은 글자면 세 DB에서 같은 지문이 나온다';

create table if not exists handoffs (
  handoff_id text primary key, producer_id text not null, idempotency_key text not null, release_id text not null,
  manifest_digest text not null, target_config text, state text not null, receipt_id text, accepted_at timestamptz,
  unique (producer_id, idempotency_key));
comment on table handoffs is '대전에서 넘겨받은(인수한) 승인된 배포본';
comment on column handoffs.handoff_id is '인계 번호(대전과 같은 번호)';
comment on column handoffs.producer_id is '보낸 곳';
comment on column handoffs.idempotency_key is '중복 방지 열쇠';
comment on column handoffs.release_id is '대전의 릴리스 번호';
comment on column handoffs.manifest_digest is '받은 배포 목록 지문. 대전이 보낸 것과 같아야 인수한다';
comment on column handoffs.target_config is '적용 대상';
comment on column handoffs.state is '상태';
comment on column handoffs.receipt_id is '대전에 돌려준 인수 번호';
comment on column handoffs.accepted_at is '인수를 마친 때';

create table if not exists configurations (
  configuration_id text primary key, handoff_id text not null references handoffs, name text not null, version text not null,
  state text not null check (state in ('STAGED', 'ACTIVE', 'RETIRED')), previous_configuration_id text,
  registered_at timestamptz not null);
comment on table configurations is '운용 형상: 어떤 소프트웨어 버전을 위성·지상국에 쓰는지. 인수만 했으면 "운용 대기", 실제로 쓰면 "운용 중"';
comment on column configurations.configuration_id is '형상 번호';
comment on column configurations.handoff_id is '근거가 된 인수';
comment on column configurations.name is '이름';
comment on column configurations.version is '버전';
comment on column configurations.state is '상태';
comment on column configurations.previous_configuration_id is '이것으로 바꾸기 전에 쓰던 형상';
comment on column configurations.registered_at is '등록한 때';

create table if not exists workflow_events (
  workflow_id text not null, at timestamptz not null, site text not null, step text not null, detail text,
  primary key (workflow_id, step));
comment on table workflow_events is '업무가 지나간 단계를 시간순으로 남긴 기록(전남 쪽)';
comment on column workflow_events.workflow_id is '업무 번호';
comment on column workflow_events.at is '때';
comment on column workflow_events.site is '사이트';
comment on column workflow_events.step is '단계';
comment on column workflow_events.detail is '내용';

create table if not exists assurance_observations (
  workflow_id text not null references configurations(configuration_id),
  sample_id text not null, run_id text not null, data_id text not null,
  record_digest text not null, measurements jsonb not null, provenance text not null,
  primary key(workflow_id, sample_id));
comment on table assurance_observations is '인수한 지상 분석 설정으로 계산한 실행별 관측값. 원본과 보고서 지문은 운용 객체 저장소에 연결된다';

insert into handoffs values
  ('HO-0101', 'dev-api', 'WF-2026-0101/handoff', 'REL-0101', dt_digest('manifest|REL-0101'), 'KSAT-1 비행 형상 B', 'HANDOFF_ACCEPTED', 'JN-ACC-0101', '2026-11-06 16:15+09'),
  ('HO-0117', 'dev-api', 'WF-2026-0117/handoff', 'REL-0117', dt_digest('manifest|REL-0117'), 'KSAT-1 비행 형상 B', 'HANDOFF_ACCEPTED', 'JN-ACC-0117', '2026-11-14 17:40+09')
  on conflict do nothing;

insert into configurations values
  ('CFG-0101', 'HO-0101', 'KSAT-1 비행 소프트웨어', '1.3.2', 'ACTIVE', null, '2026-11-06 16:30+09'),
  ('CFG-0117', 'HO-0117', 'KSAT-1 비행 소프트웨어', '1.4.0', 'STAGED', 'CFG-0101', '2026-11-14 17:50+09')
  on conflict do nothing;

insert into workflow_events values
  ('WF-2026-0101', '2026-11-05 14:06+09', '전남', '배포본 받음', 'DMZ 창구가 받아 운용 서버로 넘김'),
  ('WF-2026-0101', '2026-11-06 16:10+09', '전남', '배포본 검증', '배포 목록 지문이 대전과 같음'),
  ('WF-2026-0101', '2026-11-06 16:15+09', '전남', '인수 완료', '대전에 인수 확인을 돌려줌'),
  ('WF-2026-0101', '2026-11-06 16:30+09', '전남', '운용 형상 등록', '1.3.2를 운용 중(ACTIVE)으로 등록'),
  ('WF-2026-0117', '2026-11-13 14:26+09', '전남', '배포본 받음', 'DMZ 창구가 받아 운용 서버로 넘김'),
  ('WF-2026-0117', '2026-11-14 17:35+09', '전남', '배포본 검증', '배포 목록 지문이 대전과 같음'),
  ('WF-2026-0117', '2026-11-14 17:40+09', '전남', '인수 완료', '대전에 인수 확인을 돌려줌'),
  ('WF-2026-0117', '2026-11-14 17:50+09', '전남', '운용 형상 등록', '1.4.0을 운용 대기(STAGED)로 등록. 1.3.2가 아직 운용 중')
  on conflict do nothing;

commit;
