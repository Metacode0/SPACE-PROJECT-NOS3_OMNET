"""Execute the predeclared DT, nominal OT, handoff and operational model study."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from datetime import datetime, timezone

from analyse import AC, DI, GNC, SENSOR, packets
from run import HERE, save, sha


def read(path):
    return json.loads(path.read_bytes())


def declared_tests(dt):
    named = {r["case"]: r["passed"] for r in dt["checks"]}
    return (len(dt["checks"]) == 4 and set(named) == {"identity", "sensor_rotation", "mount_rotation", "invalid_sensor"}
            and all(value is True for value in named.values()) and dt["passed"] is True)


def check_attitude_ot(report):
    invalid = report["excluded"].get("invalid_input", 0)
    n = report["paired"]
    return (n > 0 and n + invalid == report["input_cycles"]
            and n == report["paired_with_truth"] == report["paired_with_sensor"]
            and report["excluded"].get("invalid_input_output_invalid", 0) == invalid
            and report["modes"] == {"3": n} and report["maximum_deg"]["reference_flight_deg"] == 0
            and report["maximum_deg"]["sensor_input_deg"] == 0)


def run(out, fixed, runtime_selftest=False):
    out = out.resolve()
    fixed = fixed.resolve()
    out.mkdir(parents=True, exist_ok=False)
    shutil.copyfile(HERE/"evaluation_plan.json", out/"plan.json")
    plan = read(out/"plan.json")
    if runtime_selftest:
        plan["sources"]["CFE"] = ["NASA cFE Application Developers Guide · Software Bus",
                                  "https://github.com/nasa/cFE/blob/dev/docs/cFE%20Application%20Developers%20Guide.md"]
        plan["tests"]["DT-SELFTEST"] = ["자기시험 앱 구성품", "설치할 앱 파일의 응답 루틴이 정상 실행 ID를 보존하고 잘못된 형식 두 건은 거부", ["CFE","SWE066"]]
        plan["tests"]["OT-SELFTEST"] = ["자기시험 앱 정상 대기", "같은 파일이 OT에서 로드되어 버스를 구독하고 요청 없는 구간에 응답을 만들지 않음", ["CFE","IVV"]]
        plan["tests"]["OPS-SELFTEST"] = [
            "운용 중 요청·응답", "기동 후 지상 요청 1건, 위성 측 수신, cFS 앱 처리 1건, 지상에서 동일 실행 ID의 응답 1건. "
            "네 패킷 관측 시점의 순서와 응답 전체 바이트를 확인", ["CFE", "IVV", "STR"]]
        save(out/"plan.json", plan)
    rows = {}
    book = dict(start_utc=datetime.now(timezone.utc).isoformat(), plan_sha256=sha(out/"plan.json"),
                status="RUNNING", tests=rows)

    def commit():
        tmp = out/"assessment.tmp"
        save(tmp, book)
        tmp.replace(out/"assessment.json")

    def record(key, ok, actual, files):
        rows[key] = dict(status="PASS" if ok else "FAIL", observed=actual,
                         evidence={os.path.relpath(p, out): sha(p) for p in files})
        commit()

    def execute(script, *args, log):
        with (out/log).open("w") as stream:
            subprocess.run([sys.executable, HERE/script, *args], stdout=stream, stderr=subprocess.STDOUT, check=True)

    commit()
    try:
        frozen = fixed/"bus.ccsds"
        if read(fixed/"report.json")["files"][frozen.name] != sha(frozen):
            raise ValueError("reference capture hash mismatch")
        shutil.copyfile(frozen, out/"dt-interface.ccsds")
        data = (out/"dt-interface.ccsds").read_bytes()
        items = packets(data)
        ok = ({p.mid for p in items} == {SENSOR, DI, GNC, AC} and b"".join(p.data for p in items) == data
              and all(len(p.data) == 7+int.from_bytes(p.data[4:6], "big") for p in items))
        record("DT-TM", ok, dict(reports=len(items), source_sha256=sha(frozen)),
               [out/"dt-interface.ccsds", fixed/"report.json"])
        if not ok:
            raise ValueError("DT packet contract failed")
        ot = out/"nominal-ot"
        execute("run.py", ot, "--mode", "inertial",
                *(["--runtime-selftest"] if runtime_selftest else []), log="dt-ot.log")
        if runtime_selftest:
            check = read(ot/"selftest-dt.json")
            module = sha(ot/"st_check.so")
            record("DT-SELFTEST", check["module_sha256"] == module and len(check["checks"]) == 3
                   and all(r["passed"] for r in check["checks"]), check,
                   [ot/"st_check.so", ot/"selftest-dt.json"])
            mapped = read(ot/"loaded.json")["runtime_modules"]["st_check"]
            quiet = not any((ot/p).exists() for p in ("obc-request.bin","app-handled.bin","cfs-report.ccsds"))
            ok = mapped["sha256"] == module and (ot/"app.ready").is_file() and quiet
            record("OT-SELFTEST", ok, dict(module_sha256=mapped["sha256"], request_free_and_quiet=quiet),
                   [ot/"loaded.json",ot/"app.ready",ot/"cfs.log"])
        dt, rep, link = (read(ot/f) for f in ("dt.json", "report.json", "link.json"))
        record("DT-AD", declared_tests(dt), dt["checks"], [ot/"dt.json", ot/"generic_adcs.so"])
        record("OT-AD", check_attitude_ot(rep), {k:rep[k] for k in
               ("paired", "input_cycles", "excluded", "paired_with_truth", "modes", "maximum_deg")},
               [ot/f for f in ("report.json", "paired.json", "Sc.csv", "ScST.csv", "loaded.json", "bus.ccsds")])
        record("OT-TM", link["sent"] > 0 and link["sent"] == link["received"]
               and link["unexpected"] == link["missing"] == 0, link,
               [ot/f for f in ("link.json", "telemetry.pcap", "ground.pcap")])
        if not all(r["status"] == "PASS" for r in rows.values()):
            raise ValueError("pre-operation study criteria not met")
        if runtime_selftest:
            exchange = out/"runtime-exchange"
            execute("runtime_selftest/execute.py", exchange, log="operations-cfs.log")
            result = read(exchange/"result.json")
            ops = exchange/"flight"
            same_app = sha(ot/"st_check.so") == sha(ops/"st_check.so")
            record("OPS-SELFTEST", result["status"] == "PASS" and same_app,
                   {k:v for k,v in result.items() if k != "evidence"},
                   [exchange/"result.json", *(exchange/p for p in result["evidence"])])
        else:
            ops = out/"nominal-operations"
            execute("run.py", ops, "--mode", "inertial", log="operations-cfs.log")
        model = out/"operations-model"
        execute("scenario_review.py", ops, model, log="operations-model.log")
        build = sha(ot/"generic_adcs.so")
        identities = [dt["sha256"], read(ot/"loaded.json")["sha256"], sha(ops/"generic_adcs.so"),
                      read(ops/"loaded.json")["sha256"], read(model/"attitude/inputs.json")["module_sha256"]]
        record("OPS-ID", all(s == build for s in identities), dict(build=build, observations=identities),
               [ot/"dt.json", ot/"loaded.json", ops/"loaded.json", ops/"generic_adcs.so", model/"attitude/inputs.json"])
        if rows["OPS-ID"]["status"] != "PASS":
            raise ValueError("operations identity mismatch")
        from operations_assessment import evaluate
        evaluate(out, plan, record, ops)
        if set(rows) != set(plan["tests"]):
            raise ValueError("missing declared test")
        book["status"] = "COMPLETE"
        book["mission_acceptance"] = "NOT_EVALUATED"
    except Exception as exc:
        book.update(status="INCOMPLETE", error=str(exc))
        raise
    finally:
        book["updated_utc"] = datetime.now(timezone.utc).isoformat()
        extra_dt = ("DT-SELFTEST",) if runtime_selftest else ()
        extra_ot = ("OT-SELFTEST",) if runtime_selftest else ()
        extra_ops = ("OPS-SELFTEST",) if runtime_selftest else ()
        for name, stage_keys in (("DT", ("DT-AD", "DT-TM")+extra_dt), ("OT", ("OT-AD", "OT-TM")+extra_ot),
                                 ("operations", ("OPS-ID", "OPS-AD", "OPS-TM", "MON-AD", "MON-TM")+extra_ops)):
            stage = {k:rows[k] for k in stage_keys if k in rows}
            save(out/(name+".json"), dict(plan_sha256=book["plan_sha256"], tests=stage,
                 all_planned_tests_executed=len(stage)==len(stage_keys)))
        commit()
        from assessment_report import render
        render(out)
    if any(r["status"] != "PASS" for r in rows.values()):
        raise SystemExit("completed with failed study checks")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("output", type=Path)
    p.add_argument("--fixture", type=Path, default=HERE.parents[1]/"results/20261128-064735-star-tracker-confirm")
    p.add_argument("--with-runtime-selftest", action="store_true", help="run a benign in-flight cFS event over the OMNeT++ link")
    a = p.parse_args()
    run(a.output, a.fixture, a.with_runtime_selftest)
