"""Site-local workers. Only control commands and the initial input use docker exec."""
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

from measure import bind_flight_observation, check, component_checks, evaluate_limits, measurements
from store import NODE, MAX_BYTES, digest, encode, path_for, read, save, transfer

PLAN = "ground-analysis-reference-v1"


def sql(statement, **values):
    cmd = ["psql", "-XqAt", "-v", "ON_ERROR_STOP=1", "--single-transaction",
           "-h", NODE.replace("-api", "-db"), "-U", "postgres", "-f", "-"]
    for key, value in values.items():
        cmd.extend(["-v", f"{key}={value}"])
    return subprocess.run(cmd, input=statement, text=True, stdout=subprocess.PIPE,
                          check=True, timeout=25).stdout.strip()


def obj(node, work, key, expected):
    data = transfer(node, work, key)
    if digest(data) != expected:
        raise ValueError("digest mismatch: " + key)
    return data


def submit(work):
    data = sys.stdin.buffer.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise ValueError("package too large")
    profile = json.loads(data)
    check(profile)
    request = encode({"workflow": work, "package": digest(data), "version": profile["version"],
                      "plan": PLAN, "target": "ground-observation-analysis"})
    transfer("dev-objects", work, "package", data)
    save(work, "request", request)
    sql("""
        INSERT INTO artifacts VALUES (:'pkg','SPACE','ground-analysis',:'ver',:'pkg',
            :bytes,'profile-json',now()) ON CONFLICT (artifact_id) DO NOTHING;
        INSERT INTO workflows VALUES (:'w',:'pkg',:'w','ground-observation-analysis',
            :'plan','TEST_REQUESTED',now()) ON CONFLICT (workflow_id) DO NOTHING;
        INSERT INTO workflow_events VALUES (:'w',now(),'대전','시험 요청',:'pkg') ON CONFLICT DO NOTHING;
        """, w=work, ver=profile["version"], bytes=len(data), pkg=digest(data), plan=PLAN)
    transfer("test-gw", work, "request", request)


def import_input(work):
    req = json.loads(read(work, "request"))
    save(work, "input", obj("dev-objects", work, "package", req["package"]))


def test(work):
    plan_raw = sys.stdin.buffer.read(MAX_BYTES // 4 + 1)
    if len(plan_raw) > MAX_BYTES // 4:
        raise ValueError("plan too large")
    plan = json.loads(plan_raw) if plan_raw else {"limits": [], "samples": []}
    req = json.loads(transfer("test-gw", work, "request"))
    if req["workflow"] != work or req["plan"] != PLAN:
        raise ValueError("unexpected test request")
    data = obj("test-gw", work, "input", req["package"])
    transfer("test-objects", work, "package", data)
    runner = Path(__file__).with_name("measure.py")
    started = datetime.now(timezone.utc).isoformat()
    output = subprocess.run([sys.executable, str(runner)], input=encode({"profile": json.loads(data), "plan": plan}), stdout=subprocess.PIPE,
                            check=True, timeout=15).stdout
    ended = datetime.now(timezone.utc).isoformat()
    checks = json.loads(output)
    verdict = "PASS" if all(row["pass"] for row in checks) else "FAIL"
    report = encode(dict(req, checks=checks, criteria=plan, verdict=verdict, runner=digest(runner.read_bytes())))
    transfer("test-objects", work, "report", report)
    sql("""
        INSERT INTO test_requests VALUES (:'w','dev-api',:'w',:'w',:'pkg',:'plan',:'target',now())
            ON CONFLICT (test_request_id) DO NOTHING;
        INSERT INTO test_jobs VALUES (:'w',:'w',:'pkg',:'pkg','software reference vectors',
            'COMPLETE',1,:'started',:'ended') ON CONFLICT DO NOTHING;
        INSERT INTO test_results VALUES (:'w',:'w',:'verdict',:'report',:'runner',:'plan',now())
            ON CONFLICT DO NOTHING;
        INSERT INTO test_samples SELECT :'w',c->>'requirement',idx::int,now(),(c->>'observed')::float8,
            COALESCE(c->>'unit', CASE WHEN c->>'channel'='delay_ms' THEN 'ms' ELSE 'deg' END),
            CASE WHEN c ? 'data_id' THEN 'TEST_INPUT' ELSE 'REFERENCE' END
            FROM jsonb_array_elements(:'checks'::jsonb) WITH ORDINALITY AS t(c,idx) ON CONFLICT DO NOTHING;
        INSERT INTO workflow_events VALUES (:'w',now(),'경남','시험 결과',:'verdict') ON CONFLICT DO NOTHING;
        """, w=work, pkg=req["package"], plan=PLAN, target=req["target"], verdict=verdict,
        report=digest(report), runner=digest(runner.read_bytes()), started=started, ended=ended, checks=encode(checks).decode())
    transfer("test-gw", work, "report", report)


def notify(work):
    transfer("dev-api", work, "result", encode({"report": digest(read(work, "report"))}))


def result(work):
    req = json.loads(read(work, "request"))
    report = obj("test-gw", work, "report", json.loads(read(work, "result"))["report"])
    record = json.loads(report)
    if any(record[key] != value for key, value in req.items()):
        raise ValueError("report belongs to a different request")
    transfer("dev-objects", work, "report", report)
    sql("""
        INSERT INTO received_results VALUES (:'w',:'w',:'w',:'pkg',:'verdict',:'rep',true,now())
            ON CONFLICT DO NOTHING;
        UPDATE workflows SET state=:'verdict',updated_at=now()
            WHERE workflow_id=:'w' AND state='TEST_REQUESTED';
        INSERT INTO workflow_events VALUES (:'w',now(),'대전','시험 결과 수신',:'rep') ON CONFLICT DO NOTHING;
        """, w=work, pkg=req["package"], verdict=record["verdict"], rep=digest(report))
    return record


def approve(work, actor):
    if not actor.strip():
        raise ValueError("approval requires a named operator")
    rec = result(work)
    if rec["verdict"] != "PASS":
        raise ValueError("FAIL report: release withheld")
    manifest = encode({"workflow": work, "package": rec["package"], "version": rec["version"],
                       "report": json.loads(read(work, "result"))["report"],
                       "actor": actor, "target": rec["target"]})
    save(work, "approval", manifest)
    transfer("dev-objects", work, "manifest", manifest)
    sql("""
        INSERT INTO approvals VALUES (:'w',:'w',:'w',:'pkg',:'actor','release reviewer','APPROVED',
            'reference tests passed',now()) ON CONFLICT DO NOTHING;
        INSERT INTO releases VALUES (:'w',:'pkg',:'w',:'w',:'manifest',:'target','RELEASED',now())
            ON CONFLICT DO NOTHING;
        INSERT INTO handoffs VALUES (:'w',:'w','SENT',now()) ON CONFLICT DO NOTHING;
        UPDATE workflows SET state='RELEASED',updated_at=now() WHERE workflow_id=:'w' AND state='PASS';
        INSERT INTO workflow_events VALUES (:'w',now(),'대전','릴리스 승인',:'actor') ON CONFLICT DO NOTHING;
        """, w=work, pkg=rec["package"], actor=actor, manifest=digest(manifest), target=rec["target"])
    transfer("rel-gw", work, "offer", encode({"manifest": digest(manifest)}))


def pull_release(work, source, fetch_offer):
    offer = json.loads(fetch_offer)
    manifest = obj(source, work, "manifest", offer["manifest"])
    rec = json.loads(manifest)
    package = obj(source, work, "package", rec["package"])
    report = obj(source, work, "report", rec["report"])
    test_record = json.loads(report)
    if (rec["workflow"] != work or test_record["verdict"] != "PASS"
            or any(rec[k] != test_record[k] for k in ("workflow", "package", "target", "version"))
            or json.loads(package)["version"] != rec["version"]):
        raise ValueError("inconsistent release")
    return {"manifest": manifest, "package": package, "report": report}


def relay_release(work):
    for key, data in pull_release(work, "dev-objects", read(work, "offer")).items():
        save(work, key, data)


def accept(work):
    offer = transfer("rel-gw", work, "offer")
    files = pull_release(work, "rel-gw", offer)
    for key, data in files.items():
        transfer("ops-objects", work, key, data)
    rec = json.loads(files["manifest"])
    sql("""
        INSERT INTO handoffs VALUES (:'w','dev-api',:'w',:'w',:'manifest',:'target',
            'HANDOFF_ACCEPTED',:'w',now()) ON CONFLICT DO NOTHING;
        INSERT INTO configurations VALUES (:'w',:'w',:'target',:'ver','STAGED',NULL,now())
            ON CONFLICT DO NOTHING;
        INSERT INTO workflow_events VALUES (:'w',now(),'전남','인수 완료',:'manifest') ON CONFLICT DO NOTHING;
        """, w=work, manifest=digest(files["manifest"]), target=rec["target"], ver=rec["version"])
    transfer("rel-gw", work, "receipt", offer)


def receipt(work):
    transfer("dev-api", work, "receipt", read(work, "receipt"))


def finish(work):
    manifest = json.loads(read(work, "receipt"))["manifest"]
    if manifest != digest(read(work, "approval")):
        raise ValueError("receipt references a different release")
    sql("""
        INSERT INTO handoff_receipts VALUES (:'w',:'w',:'w',:'manifest',now()) ON CONFLICT DO NOTHING;
        UPDATE workflows SET state='HANDOFF_ACCEPTED',updated_at=now()
            WHERE workflow_id=:'w' AND state='RELEASED';
        UPDATE handoffs SET state='HANDOFF_ACCEPTED' WHERE handoff_id=:'w';
        INSERT INTO workflow_events VALUES (:'w',now(),'대전','인수 확인',:'manifest') ON CONFLICT DO NOTHING;
        """, w=work, manifest=manifest)
    return {"workflow": work, "state": "STAGED", "manifest_sha256": manifest}


def observe(work):
    """Evaluate a paired record with the staged ground profile; preserve source and clock."""
    manifest_sha = sql("SELECT manifest_digest FROM handoffs WHERE handoff_id=:'w' AND state='HANDOFF_ACCEPTED';", w=work)
    manifest = json.loads(obj("ops-objects", work, "manifest", manifest_sha))
    profile = json.loads(obj("ops-objects", work, "package", manifest["package"]))
    report = json.loads(obj("ops-objects", work, "report", manifest["report"]))
    if digest(Path(__file__).with_name("measure.py").read_bytes()) != report["runner"]:
        raise ValueError("analysis implementation differs from the tested version")
    raw = sys.stdin.buffer.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES // 2:
        raise ValueError("observation file too large")
    obs = json.loads(raw)
    bind_flight_observation(profile, obs)
    values = measurements(profile, obs)
    checks = evaluate_limits(report["criteria"]["limits"], values)
    checks.extend(component_checks(obs, report["criteria"].get("procedures", [])))
    verdict = "NOT_EVALUATED"
    if checks:
        verdict = "PASS" if all(check["pass"] for check in checks) else "FAIL"
    record = {"workflow": work, "input": obs, "input_sha256": digest(raw),
              "package_sha256": manifest["package"], "manifest_sha256": manifest_sha,
              "values": values, "evaluated_requirements": checks, "sample_verdict": verdict}
    identity = digest(encode([obs["run"], obs["data_id"], sorted(values),
                              obs.get("component_test", {}).get("procedure")]))
    transfer("ops-objects", work, "observation-" + identity, encode(record))
    sql("""INSERT INTO assurance_observations
           (workflow_id, sample_id, run_id, data_id, record_digest, measurements, provenance)
           VALUES (:'w',:'sample',:'run',:'data_id',:'record',:'values'::jsonb,:'source')
           ON CONFLICT (workflow_id,sample_id) DO NOTHING;
           INSERT INTO workflow_events VALUES (:'w',now(),'전남','운용 관측 분석',:'record')
           ON CONFLICT DO NOTHING;""", w=work, sample=identity, run=obs["run"], data_id=obs["data_id"],
        record=digest(encode(record)), values=encode(values).decode(), source=obs["source"])
    return record


if __name__ == "__main__":
    commands = {"submit": ("dev-api", submit), "import": ("test-gw", import_input),
                "test": ("test-api", test), "notify": ("test-gw", notify),
                "result": ("dev-api", result), "approve": ("dev-api", approve),
                "relay": ("rel-gw", relay_release), "accept": ("ops-api", accept),
                "receipt": ("rel-gw", receipt), "finish": ("dev-api", finish),
                "observe": ("ops-api", observe)}
    action, work, *args = sys.argv[1:]
    expected_node, command = commands[action]
    path_for(work, "request")
    if NODE != expected_node:
        sys.exit("incorrect site worker")
    try:
        value = command(work, *args)
        if value is not None:
            print(json.dumps(value, ensure_ascii=False, allow_nan=False))
    except (ValueError, OSError, KeyError, subprocess.SubprocessError) as err:
        sys.exit(str(err))
