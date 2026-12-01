#!/usr/bin/env python3
"""AOS-gated CFDP update followed by one-orbit 42 FAST impact analysis."""
from __future__ import annotations

import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time
from datetime import datetime, timezone

import yaml


ROOT = Path(__file__).resolve().parents[1]
NOS3 = ROOT / "nos3/nos3.sh"
UPDATE = ROOT / "scripts/run_adcs_cfdp_update.sh"
CLOSED_LOOP = ROOT / "scenarios/star_tracker/closed_loop/run.py"
BUILD_UPDATE = ROOT / "scenarios/star_tracker/version_ops/build_generic_adcs_update.sh"
RUNTIME = ROOT / "runtime/adcs-mission"
CONFIG = ROOT / "scenarios/adcs_mission.yaml"
STAGES = ["PREFLIGHT", "WAIT_AOS", "CFDP_UPLINK", "VERIFY_LOAD", "FAST_ORBIT",
          "CONTACT_REPLAY", "IMPACT_READY", "ROLLBACK"]
SCIENCE_ACTIVE = {"eps_switch_1": "ON", "star_tracker_enabled": "ENABLED",
                  "adcs_mode": "INERTIAL", "momentum_management": "ON",
                  "spacecraft_mode": "SCIENCE"}


def utc():
    return datetime.now(timezone.utc).isoformat()


def sha(path: Path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def source_excerpt(path: Path):
    lines = path.read_text().splitlines()
    hit = next(i for i, line in enumerate(lines) if "if (GENERIC_ADCS_ST_Z_BIAS_DEG == 0)" in line)
    return "\n".join(f"{i + 1:4d}  {lines[i]}" for i in range(max(0, hit - 2), min(len(lines), hit + 17)))


def config():
    data = yaml.safe_load(CONFIG.read_text())
    mode = data.get("next_contact_mode", "phase-jump")
    if mode not in ("phase-jump", "off"):
        raise ValueError(f"invalid next_contact_mode in {CONFIG}: {mode}")
    return {"duration_s": float(data.get("duration_s", 5739)), "next_contact_mode": mode}


class State:
    def __init__(self, path: Path, result: Path, duration: float):
        self.path = path
        self.data = {"status": "RUNNING", "stage": STAGES[0], "message": "사전 점검 중",
                     "started_utc": utc(), "updated_utc": utc(), "pid": os.getpid(),
                     "result_dir": str(result), "simulated_duration_s": duration,
                     "stages": {name: {"status": "PENDING"} for name in STAGES}}
        self.set(STAGES[0], "사전 점검 중")

    def write(self):
        self.data["updated_utc"] = utc()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temp = self.path.with_suffix(".tmp")
        temp.write_text(json.dumps(self.data, indent=2, ensure_ascii=False) + "\n")
        temp.replace(self.path)

    def set(self, stage, message, **values):
        old = self.data.get("stage")
        if old in self.data["stages"] and self.data["stages"][old]["status"] == "RUNNING":
            self.data["stages"][old].update(status="COMPLETE", finished_utc=utc())
        self.data.update(stage=stage, message=message, **values)
        row = self.data["stages"][stage]
        if row["status"] == "PENDING":
            row["started_utc"] = utc()
        row.update(status="RUNNING", message=message)
        self.write()

    def complete(self, message, **values):
        stage = self.data["stage"]
        self.data["stages"][stage].update(status="COMPLETE", finished_utc=utc())
        self.data.update(status="COMPLETE", message=message, finished_utc=utc(), **values)
        self.write()

    def fail(self, exc):
        stage = self.data["stage"]
        self.data["stages"][stage].update(status="FAIL", finished_utc=utc(), error=str(exc))
        self.data.update(status="FAIL", message=str(exc), error=str(exc), finished_utc=utc())
        self.write()

    def skip(self, stage, message):
        self.data["stages"][stage].update(status="SKIPPED", message=message,
                                           started_utc=utc(), finished_utc=utc())
        self.write()


def run(command, log: Path | None = None, **kwargs):
    if log:
        with log.open("w") as stream:
            return subprocess.run(command, stdout=stream, stderr=subprocess.STDOUT, check=True, **kwargs)
    return subprocess.run(command, check=True, **kwargs)


def output(command):
    return subprocess.check_output(command, text=True).strip()


def json_output(command, timeout=90):
    text = subprocess.check_output(command, text=True, stderr=subprocess.STDOUT, timeout=timeout)
    return json.loads(next(line for line in reversed(text.splitlines()) if line.startswith("{")))


def write_json(path: Path, data):
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")


def require_science_state(actual, expected, label):
    wrong = {key: {"expected": value, "actual": actual.get(key)}
             for key, value in expected.items() if actual.get(key) != value}
    if wrong:
        raise RuntimeError(f"{label} 과학운용 상태 불일치: {wrong}")


def restore_science(snapshot, output_path: Path, attempts=3):
    command = [str(NOS3), "science-restore", snapshot["eps_switch_1"],
               snapshot["star_tracker_enabled"], snapshot["adcs_mode"],
               snapshot["momentum_management"], snapshot["spacecraft_mode"], "45"]
    expected = {key: snapshot[key] for key in SCIENCE_ACTIVE}
    failures = []
    for attempt in range(1, attempts + 1):
        restored = json_output(command, timeout=60)
        try:
            require_science_state(restored, expected, "복구")
            write_json(output_path, restored)
            return restored
        except RuntimeError as exc:
            failures.append({"attempt": attempt, "state": restored, "error": str(exc)})
            if attempt == attempts:
                write_json(output_path.with_name(output_path.stem + "-failed.json"),
                           {"expected": expected, "attempts": failures})
                raise
            # CFE_ES_RELOAD_APP acknowledges the reload command before the new
            # ADCS instance has necessarily finished initialization.  A mode
            # command sent in that window can be overwritten by PASSIVE init.
            time.sleep(2)


def stop_live_sim():
    found = subprocess.run(["pgrep", "-f", f"opp_run.*--result-dir={ROOT}/results"],
                           text=True, capture_output=True)
    pids = [int(pid) for pid in found.stdout.split()]
    for pid in pids:
        try:
            os.kill(pid, signal.SIGTERM)
        except ProcessLookupError:
            pass
    deadline = time.monotonic() + 15
    while any(Path(f"/proc/{pid}").exists() for pid in pids) and time.monotonic() < deadline:
        time.sleep(0.2)
    if any(Path(f"/proc/{pid}").exists() for pid in pids):
        raise RuntimeError("기존 OMNeT++ 실행을 정상 종료하지 못함")


def next_contact_offset(duration):
    sys.path.insert(0, str(ROOT / "services"))
    import ot_sim
    scenario = json.loads((ROOT / "runtime/scenario.json").read_text())
    start = ot_sim.scenario_time(scenario)
    after_orbit = start + duration
    mask = float(scenario["horizon_mask_deg"]) + 3.0
    if ot_sim.orbit_azel(scenario, after_orbit)[1] >= mask:
        target, kind = after_orbit, "visible_after_one_orbit"
    else:
        contact = None
        probe = after_orbit
        # A polar-orbit ground track need not revisit one station on the next
        # revolution. Search successive 3-hour windows, up to 36 hours.
        for _ in range(12):
            contact = ot_sim.next_aos(scenario, probe, mask)
            if contact:
                break
            probe += 3 * 3600
        if not contact:
            raise RuntimeError("1궤도 이후 36시간 안에 다음 AOS를 찾지 못함")
        target, kind = contact[0] + 60.0, "next_aos_after_one_orbit"
    return target, {"from_scenario_s": start, "one_orbit_later_s": after_orbit,
                    "target_scenario_s": target, "selection": kind}


def start_contact_sim(offset, log):
    env = dict(os.environ, LIVE_PASS_OFFSET=str(offset))
    with log.open("w") as stream:
        return subprocess.Popen([str(ROOT / "scripts/run.sh"), "sim", "Cmdenv"], env=env,
                                stdout=stream, stderr=subprocess.STDOUT, start_new_session=True)


def wait_contact_telemetry(result, state):
    # RSTP reaches forwarding in about 15 seconds on a fresh OMNeT++ run.
    deadline = time.monotonic() + 90
    last_error = ""
    while time.monotonic() < deadline:
        try:
            wait = int(output([str(NOS3), "until-pass"]))
            state.data["contact_wait_s"] = wait
            state.data["message"] = ("다음 접촉 링크 수렴·텔레메트리 대기" if wait == 0
                                     else f"재현 AOS까지 약 {wait}초")
            state.write()
            if wait == 0:
                subprocess.run([str(NOS3), "enable-radio-tm"], stdout=subprocess.DEVNULL,
                               stderr=subprocess.DEVNULL, timeout=30)
                health = json_output([str(NOS3), "adcs-health", "20"], timeout=30)
                try:
                    sample = json_output([str(NOS3), "adcs-sample", "10"], timeout=20)
                except (subprocess.SubprocessError, ValueError, StopIteration, json.JSONDecodeError) as exc:
                    sample = {"status": "not_observed", "reason": str(exc)}
                science = json_output([str(NOS3), "science-state", "30"], timeout=45)
                require_science_state(science, SCIENCE_ACTIVE, "다음 AOS")
                write_json(result / "contact-adcs-sample.json", sample)
                write_json(result / "contact-adcs-health.json", health)
                write_json(result / "contact-science-state.json", science)
                return sample, health, science
        except (subprocess.SubprocessError, ValueError, StopIteration, json.JSONDecodeError) as exc:
            last_error = str(exc)
        time.sleep(3)
    raise RuntimeError("다음 접촉에서 ADCS 텔레메트리를 받지 못함: " + last_error)


def require_live_stack():
    required = ("jn-gsw", "jn-crypto", "jn-nos3", "sc01_nos_fsw")
    missing = []
    for name in required:
        p = subprocess.run(["docker", "inspect", "-f", "{{.State.Running}}", name],
                           text=True, capture_output=True)
        if p.returncode or p.stdout.strip() != "true":
            missing.append(name)
    if missing:
        raise RuntimeError("NOS3 실시간 구성이 실행 중이 아님: " + ", ".join(missing))
    if subprocess.run(["pgrep", "-f", "opp_run.*live_ot"], stdout=subprocess.DEVNULL).returncode:
        raise RuntimeError("OMNeT++ live_ot 시뮬레이션이 실행 중이 아님")


def rollback_candidate(log: Path, original_science=None, restore_log: Path | None = None):
    command = "CFS_RADIO CFE_ES_RELOAD_APP with APPLICATION 'ADCS', APPFILENAME '/cf/generic_adcs.so'"
    run([str(NOS3), "cmd", command], log=log, timeout=90)
    if original_science is not None:
        # Wait for a fresh packet from the reloaded stock app before restoring
        # operational state.  restore_science also retries to cover a late init.
        json_output([str(NOS3), "adcs-health", "30"], timeout=45)
        return restore_science(original_science, restore_log or log.with_name("science-restore.json"))
    return None


def main():
    defaults = config()
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output", type=Path)
    p.add_argument("--state", type=Path, default=RUNTIME / "state.json")
    p.add_argument("--duration", type=float, default=defaults["duration_s"],
                   help="simulated seconds; 5739 is about one 550 km orbit")
    p.add_argument("--next-contact", choices=("phase-jump", "off"), default=defaults["next_contact_mode"],
                   help="phase-jump opens a new OMNeT run at the next AOS; off keeps the current run")
    a = p.parse_args()
    if a.duration <= 0:
        p.error("duration must be positive")
    result = (a.output or ROOT / "results" / (time.strftime("%Y%m%d-%H%M%S") + "-adcs-mission")).resolve()
    result.mkdir(parents=True, exist_ok=False)
    (ROOT / "results/LATEST-MISSION").write_text(str(result) + "\n")
    lock_path = RUNTIME / "run.lock"
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    lock = lock_path.open("w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        raise SystemExit("ADCS mission scenario is already running")
    state = State(a.state, result, a.duration)
    state.data.update(next_contact_mode=a.next_contact, config_file=str(CONFIG))
    state.write()
    candidate_loaded = False
    follow_paused = False
    science_original = None
    science_route_active = False
    try:
        require_live_stack()
        package = result / "package"
        state.data["message"] = "업링크 후보 빌드·구성품 점검 중"
        state.write()
        run([str(BUILD_UPDATE), str(package)], log=result / "package-build.log")
        prepared = package / "generic_adcs-v2.so"
        state.set("WAIT_AOS", "업데이트 파일 준비 완료 · 가시권 대기",
                  prepared_artifact={"name": prepared.name, "size": prepared.stat().st_size,
                                     "sha256": sha(prepared), "path": str(prepared)})
        while True:
            wait = int(output([str(NOS3), "until-pass"]))
            state.data["aos_wait_s"] = wait
            state.data["message"] = "가시권 진입" if wait == 0 else f"AOS까지 약 {wait}초"
            state.write()
            if wait == 0:
                break
            time.sleep(min(wait, 2))

        run([str(NOS3), "enable-radio-tm"], log=result / "science-enable-radio-tm.log", timeout=30)
        run([str(NOS3), "science-route-on"], log=result / "science-route-on.log", timeout=30)
        science_route_active = True
        science_original = json_output([str(NOS3), "science-state", "30"], timeout=45)
        write_json(result / "science-before.json", science_original)

        uplink = result / "uplink"
        state.set("CFDP_UPLINK", "AOS 확인 · CFDP Class 2 실제 업링크 중")
        env = dict(os.environ, ADCS_SKIP_PASS_WAIT="1", ADCS_HOLD_CANDIDATE="1",
                   ADCS_PREBUILT_ARTIFACTS=str(package))
        run([str(UPDATE), str(uplink)], log=result / "uplink.log", env=env)
        report = json.loads((uplink / "report.json").read_text())
        if report["status"] != "PASS" or not report["hash_match"] or not report["candidate_loaded"]:
            raise RuntimeError("CFDP 전송·지문·적재 증거가 완전하지 않음")
        candidate_loaded = True
        candidate = uplink / "artifacts/generic_adcs-v2.so"
        source = uplink / "artifacts/generic_adcs_adac.c"
        build_config = uplink / "artifacts/candidate-config.txt"
        science_active = json_output([str(NOS3), "science-configure", "45"], timeout=60)
        require_science_state(science_active, SCIENCE_ACTIVE, "후보 ADCS")
        write_json(result / "science-active.json", science_active)
        state.set("VERIFY_LOAD", "후보 앱 적재 · INERTIAL 자세제어와 우주선 SCIENCE 모드 확인",
                  artifact={"name": candidate.name, "size": candidate.stat().st_size,
                            "ground_sha256": report["expected_sha256"],
                            "flight_sha256": report["received_sha256"],
                            "flight_path": report["destination"], "hash_match": True,
                            "source_file": str(source), "source_excerpt": source_excerpt(source),
                            "build_config_file": str(build_config),
                            "build_config": build_config.read_text().strip()},
                  science={"before": science_original, "active": science_active,
                           "commands": ["EPS SWITCH_1 ON", "Star Tracker ENABLED",
                                        "ADCS INERTIAL", "Momentum Management ON",
                                        "MGR SCIENCE"]})
        time.sleep(1)

        impact = result / "impact"
        state.set("FAST_ORBIT", f"수신한 동일 모듈로 42 FAST {a.duration:g}초 영향 계산 중",
                  fast={"engine": "42 + generic_adcs.so", "time_mode": "FAST", "progress_note": "42 계산 중"})
        run([sys.executable, str(CLOSED_LOOP), str(impact), "--candidate", str(candidate),
             "--duration", str(a.duration)], log=result / "fast-orbit.log")
        impact_report = json.loads((impact / "mission-impact.json").read_text())
        if impact_report["artifact_identity"]["candidate"] != sha(candidate):
            raise RuntimeError("FAST 분석 후보 모듈 지문이 CFDP 수신 모듈과 다름")
        if a.next_contact == "off":
            state.skip("CONTACT_REPLAY", "설정에서 다음 AOS 접촉 재현을 끔")
            state.set("IMPACT_READY", "1궤도 FAST 영향 분석 완료 · 다음 AOS 전환 생략",
                      impact=impact_report,
                      provenance={"uplink_report": str(uplink / "report.json"),
                                  "impact_report": str(impact / "mission-impact.json"),
                                  "network_scope": "actual CFDP upload; current OMNeT run retained",
                                  "fast_scope": "42 dynamics and received ADCS module; no OMNeT packets"})
            time.sleep(1)
            state.set("ROLLBACK", "시연 후보를 정상 ADCS로 복구 중")
            restored = rollback_candidate(result / "rollback.log", science_original,
                                          result / "science-restored.json")
            candidate_loaded = False
            state.complete("완료 · 실제 업링크, 1궤도 FAST, 현재 OMNeT 유지, 정상 복구",
                           next_contact={"mode": "off", "actual_omnet_telemetry": False,
                                         "continuous_wall_clock_wait": False},
                           science_restored=restored)
            run([str(NOS3), "science-route-off"], log=result / "science-route-off.log", timeout=30)
            science_route_active = False
            return

        target_offset, contact_plan = next_contact_offset(a.duration)
        state.set("CONTACT_REPLAY", "1궤도 이후 첫 AOS로 접촉 구간 전환 중",
                  contact_plan=contact_plan)
        latest_file = ROOT / "results/LATEST"
        previous_run = latest_file.read_text().strip() if latest_file.exists() else ""
        run([str(ROOT / "scripts/run.sh"), "follow-stop"], log=result / "follow-stop.log")
        follow_paused = True
        stop_live_sim()
        run([sys.executable, str(ROOT.parent / "tools/space/space_scenario.py"), "runtime",
             str(ROOT / "space.yaml"), str(ROOT / "runtime/scenario.json"),
             "--offset", str(target_offset)], log=result / "contact-epoch.log")
        contact_proc = start_contact_sim(target_offset, result / "contact-sim.log")
        for _ in range(100):
            if contact_proc.poll() is not None:
                raise RuntimeError("다음 접촉 OMNeT++ 실행이 조기 종료됨")
            if latest_file.exists() and "contact" not in state.data and latest_file.read_text().strip() != previous_run:
                state.data["contact"] = {"omnet_ui": "Cmdenv", "run_dir": latest_file.read_text().strip(),
                                         "phase_jump": True, "actual_telemetry": False}
                state.write()
            if "contact" in state.data and int(output([str(NOS3), "until-pass"])) == 0:
                break
            time.sleep(0.5)
        if "contact" not in state.data:
            raise RuntimeError("다음 접촉 OMNeT++ 결과 폴더가 생성되지 않음")
        time.sleep(16)  # fresh-run RSTP forwarding convergence
        sample, health, contact_science = wait_contact_telemetry(result, state)
        state.data["contact"].update(actual_telemetry=True, adcs_sample=sample, adcs_health=health,
                                     science=contact_science,
                                     evidence=[str(result / "contact-adcs-sample.json"),
                                               str(result / "contact-adcs-health.json"),
                                               str(result / "contact-science-state.json")])
        state.set("IMPACT_READY", "다음 AOS 실제 ADCS 텔레메트리 수신 · 1궤도 영향 결과 표시",
                  impact=impact_report, contact=state.data["contact"],
                  provenance={"uplink_report": str(uplink / "report.json"),
                              "impact_report": str(impact / "mission-impact.json"),
                              "contact_sample": str(result / "contact-adcs-sample.json"),
                              "network_scope": "actual CFDP upload and actual post-jump ADCS telemetry",
                              "fast_scope": "42 dynamics and received ADCS module; no OMNeT packets"})
        time.sleep(1)

        state.set("ROLLBACK", "시연 후보 복구 후 NOS3 궤도·시각 재동기화 중")
        rollback_candidate(result / "rollback.log")
        candidate_loaded = False
        run([str(NOS3), "pass"], log=result / "contact-resync.log", timeout=150)
        run([str(NOS3), "enable-radio-tm"], log=result / "restore-enable-radio-tm.log", timeout=30)
        restored = restore_science(science_original, result / "science-restored.json")
        run([str(NOS3), "science-route-off"], log=result / "science-route-off.log", timeout=30)
        science_route_active = False
        run([str(ROOT / "scripts/run.sh"), "follow"], log=result / "follow-restart.log")
        follow_paused = False
        state.complete("완료 · 실제 업링크, 1궤도 FAST, 다음 AOS 텔레메트리, 정상 복구",
                       next_contact={"mode": "phase_jump_replay", "actual_omnet_telemetry": True,
                                     "continuous_wall_clock_wait": False},
                       science_restored=restored)
    except BaseException as exc:
        state.fail(exc)
        raise
    finally:
        if candidate_loaded:
            try:
                rollback_candidate(result / "emergency-rollback.log", science_original,
                                   result / "emergency-science-restore.json")
            except Exception as rollback_error:
                state.data["rollback_error"] = str(rollback_error)
                state.write()
        if follow_paused:
            try:
                subprocess.run([str(ROOT / "scripts/run.sh"), "follow"], timeout=10,
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            except Exception:
                pass
        if science_route_active:
            try:
                subprocess.run([str(NOS3), "science-route-off"], timeout=30,
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            except Exception:
                pass


if __name__ == "__main__":
    main()
