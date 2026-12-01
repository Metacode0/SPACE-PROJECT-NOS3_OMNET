"""Render a Korean test report from the frozen plan and measured stage results."""
import json
import os
from pathlib import Path
from urllib.parse import quote

from run import HERE


def render(out):
    plan = json.loads((out/"plan.json").read_bytes())
    book = json.loads((out/"assessment.json").read_bytes())
    tests = book["tests"]
    with_runtime = "OPS-SELFTEST" in plan["tests"]
    ops = out/("runtime-exchange/flight" if with_runtime else "nominal-operations")
    def local(label,path):
        return f"[{label}]({quote(os.path.relpath(path,out))})"
    def source(key):
        name,url = plan["sources"][key]
        return f"[{name}]({url})"
    sections = [
        "# S3pace 위성 소프트웨어 보안 시나리오 시험성적서",
        f"실행 상태 **{book['status']}**. UTC 시작 {book['start_utc']}, 마지막 기록 {book['updated_utc']}. "
        +local("실행 전 명세",out/"plan.json")+" · "+local("성적서 원본 및 증거 해시",out/"assessment.json"),
        "## 시험 대상과 공식 근거",
        "공급자 업데이트가 운용 동작에 영향을 줄 수 있다는 위협 가정은 미국 GAO의 SolarWinds 조사에 근거한다. "
        "ESA OPS-SAT 보안 실증에서 의도한 방향과 다른 자세가 실제 관측된 사례를 참고해 자세 이탈을 영향 지표로 선택했다. "
        "해당 기관이 S3pace의 30° 값이나 두 시험 프로파일을 사용했다는 뜻은 아니다. "
        +source("GAO")+" · [ESA OPS-SAT 실증](https://www.esa.int/Enabling_Support/Operations/ESA_oversees_in-orbit_cybersecurity_demonstration) · "
        +source("ATTACK")+" · "+source("SPARTA"),
        "NASA의 시험 산출물 지침에 따라 시험 ID, 사전 기대값, 관측 결과, 증거 위치와 환경 한계를 기록했다. "
        "정상·비정상 조건의 시험 범위와 판정은 IV&V 조항에 대응한다. NASA MCO 사고 조사는 "
        "기능 간 연결을 확인할 필요성의 공학적 근거로 사용했다. 지상 수신과 네트워크 관측의 근거는 NIST의 지상 구간 프로파일이다. "
        +source("STR")+" · "+source("IVV")+" · "+source("MCO")+" · "+source("NIST"),
        "## 단계별 시험 결과",
        "| 시험 | 기대 동작과 측정 항목 | 결과 | 공식 근거 | 실행·판정 코드 |\n|---|---|---|---|---|",
    ]
    table = []
    for key,(stage,criterion,refs) in plan["tests"].items():
        r = tests.get(key)
        status = r["status"] if r else "미실행"
        path = HERE/("operations_assessment.py" if key.startswith(("OPS-","MON-")) and key!="OPS-ID" else "staged_evaluation.py")
        if key == "DT-SELFTEST":
            path = HERE/"runtime_selftest/dt.py"
        if key == "OPS-SELFTEST":
            path = HERE/"runtime_selftest/execute.py"
        links = " · ".join(f"[{ref}]({plan['sources'][ref][1]})" for ref in refs)
        table.append(f"| {key} · {stage} | {criterion} | {status} | {links} | {local('코드',path)} |")
    sections[-1] += "\n"+"\n".join(table)
    sections.append("단계별 성적서 · "+" · ".join(local(name,out/(name+".json")) for name in ("DT","OT","operations")
                                                  if (out/(name+".json")).exists()))
    if "error" in book:
        sections.append("실행 중단 사유 — "+book["error"])
    def actual(key):
        return tests[key]["observed"]
    if "OT-AD" in tests and "OT-TM" in tests:
        ad,tm=actual("OT-AD"),actual("OT-TM")
        sections.extend(["## 배포 전 DT와 OT",
            f"DT는 실제 NOS3 ADCS 구성품의 네 입력을 평가했다. 통신 DT는 미리 동결한 정상 NOS3 기록 "
            f"{actual('DT-TM')['reports']}개에서 CCSDS 6바이트 헤더와 데이터 길이, 원본 복원 여부를 검사했다. "
            "이 검사는 패킷 형식을 평가한다. "+local("ADCS 기대·실제 출력",out/"nominal-ot/dt.json")+" · "+source("CCSDS"),
            f"OT는 새 cFS 프로세스의 관성 모드에서 입력 {ad['input_cycles']}주기를 관측했다. 유효 주기 "
            f"{ad['paired']}개를 센서·기준 계산·42와 대조했고, 정상 간격으로 재생한 지상 수신은 "
            f"{tm['received']}/{tm['sent']}개였다. 이 프로파일에서는 두 운용 영향 조건을 가하지 않았다. "
            "따라서 PASS가 보증하는 범위는 명시된 정상 시험 항목이다. "
            +local("대응 표본",out/"nominal-ot/paired.json")+" · "+local("지상 PCAP",out/"nominal-ot/ground.pcap")])
    if "OPS-ID" in tests:
        sections.append("인계 후 별도 cFS 프로세스를 실제 기동했고, 정상 OT·운용 cFS 메모리 매핑·동역학 시험 모듈의 "
                        f"SHA-256을 대조했다. 식별값은 `{actual('OPS-ID')['build']}`이다. "
                        +local("운용 cFS 로드 기록",ops/"loaded.json")+" · "
                        +local("운용 입력과 부팅 로그",ops/"cfs.log")+" · "+source("ESF"))
    if "MON-AD" in tests:
        a,m=actual("OPS-AD"),actual("MON-AD")
        sections.extend(["## 최종 운용 모의 1 · 자세 계산 편향",
            f"데스크톱 42에서 {a['step_s']}초에 공개된 등가 기준 회전을 적용했다. 그 전 정상·비교 궤적의 "
            f"{a['identical_pre_step_rows']}/{a['pre_step_rows']}개 표본이 일치했다. 마지막 20초의 제어 오차 중앙값은 "
            f"{a['control_median_deg']:.3f}°, 목표와 모의 본체 자세의 차이는 {a['body_median_deg']:.3f}°였다. "
            f"전 구간 등가식 최대 잔차는 {a['equivalent_error_residual_max_deg']:.3g}°다. "
            +local("조건 전환 그래프",out/"reference-maneuver/maneuver.png")+" · "+local("시간별 측정",out/"reference-maneuver/observations.csv")+" · "+local("제어 연결",HERE/"closed_loop/plant.c"),
            f"연구용 독립 검사는 같은 시각 원시 Star Tracker 측정과 제어 오차에서 역산한 등가 자세를 비교한다. "
            f"경보선 {m['warning_threshold_deg']}°, 첫 경보 {m['first_alarm_s']}초, 정상 경보 표본 {m['normal_flagged_samples']}개, "
            f"조건 전환 이전 경보 {m['pre_step_flagged_samples']}개, 경보 당시 본체 오차 {m['body_error_at_alarm_deg']}°. "
            "식별자가 동일한 실제 NOS3 제어 루틴을 사용했다. 편향 및 감시 평가는 데스크톱 모형과 기록 기반이다. "
            "탑재 배포·스케줄링 지연, 실제 감시기 성능은 미평가다. 센서와 계산 경로가 함께 손상되는 경우도 별도 범위다. "
            +local("센서와 경보 입력 처리",HERE/"operations_assessment.py")+" · "+source("ADCS")])
    if "MON-TM" in tests:
        t,m=actual("OPS-TM"),actual("MON-TM")
        a,b=t["normal"],t["single_batch"]
        sections.extend(["## 최종 운용 모의 2 · 하향링크 보고 경합",
           "NASA NICER의 실제 관측에서는 패킷 생성 전 이벤트 손실과 생성 후 하향링크 버퍼 초과 손실을 구분한다. "
           "여기서는 후자의 메커니즘을 비교했다. NICER 사례의 부하 원인은 관측 이벤트율이며, 보안 공격이었다는 근거로 쓰지 않았다. "
           "[NASA NICER Data Loss Issues](https://heasarc.gsfc.nasa.gov/docs/nicer/analysis_threads/light-leak-overview/)",
           f"새 운용 cFS가 생성한 보고 {a['sent']}개를 같은 순서로 OMNeT++에 재생했다. 원래 간격에서는 "
           f"{a['ground_received']}개, 일괄 방출에서는 {b['ground_received']}개가 지상에 도착했다. 위성 RF 큐 초과 폐기는 "
           f"각각 {a['satellite_rf_queue_overflow']}, {b['satellite_rf_queue_overflow']}개다. 도착분의 방출→수신 지연 중앙값은 "
           f"{a['median_release_to_ground_ms']:.3f} ms와 {b['median_release_to_ground_ms']:.3f} ms였다. "
           +local("보고별 전달 이력",out/"operations-model/downlink/single_batch/deliveries.csv")+" · "
           +local("큐·무선 속도 모형",HERE.parents[2]/"model/ned/dtwin/node/DtSatelliteRf.ned"),
           f"정상/집중 방출 최대 큐 점유는 {m['normal']['peak_packets']}/{m['single_batch']['peak_packets']}개. "
           f"{m['threshold_packets']}개 경보의 (모의 초, 이벤트 번호)는 {m['single_batch']['warning_at_time_event']}, "
           f"첫 폐기는 {m['single_batch']['first_drop_time_event']}였다. 동시에 기록된 모의 시각은 이벤트 순서로만 구별한다. "
           "실제 탑재체의 경보 선행 시간으로 해석할 수 없다. "
           +local("망 계측 구성",HERE/"link.ini")+" · "+source("NIST")])
    if "OPS-SELFTEST" in tests:
        x = actual("OPS-SELFTEST")
        sections.extend(["## 운용 중 cFS 앱의 자기시험 응답",
            f"실행 식별값 `{x['run_id']}`. DT에서 실제 시험 앱의 메시지 처리 세 건을 확인하고, OT에서 같은 바이너리의 무요청 대기를 관측했다. 정상 텔레메트리 발생 후 지상국에서 한 건을 전송했다. "
            "OMNeT++ 위성 노드와 cFS 간 시험 어댑터가 요청을 전달하고, 운용 중인 앱이 cFE 소프트웨어 버스에 응답했다. "
            "그 응답 전체를 같은 OMNeT++ 실행에서 지상까지 전송했다. "
            "어댑터는 cFS 처리 중 모의 시계를 일시 정지하므로 이 실행의 모의 왕복 시간에는 앱 처리 벽시계 지연이 포함되지 않는다. "
            "시험 앱은 기동 시 로드했다. 바이너리 업링크와 운용 중 앱 교체는 미시험이다. "
            + local("양방향 PCAP·앱 증거 목록",out/"runtime-exchange/result.json")+" · "+source("CFE")])
    sections.extend(["## 적용 범위와 재실행",
        "운용 모의는 정상 cFS 실행, 동일 모듈을 이용한 별도 42 폐루프, 그리고 그 cFS 기록을 사용한 OMNeT++ 재생으로 구성했다. "
        "DT/OT에서 악성 후보가 인수된 사실, 실제 침해·잠복, NASA 인증, 실물 위성에서의 손실이나 임무 실패는 미평가다. "
        "30초·30°·경보선·큐 용량은 실험 명세와 모형 설정에서 가져왔다. 단일 초기 상태와 시드를 사용했다. "
        "해시 비교는 동일성을 확인하며 공급자 신원 인증은 별도 평가 대상이다. "
        +local("실험 설정",out/"plan.json")+" · "+source("IVV"),
        "저장소 최상위에서 기존 빌드된 NOS3, 42, OMNeT++/INET 환경을 사용해 다음 명령을 실행한다. 결과 경로는 매번 새로 지정한다.",
        "```bash\nlive_ot/scripts/run.sh ivv-evaluate live_ot/results/ivv-repeat"+(" --with-runtime-selftest" if with_runtime else "")+"\n```",
        "## 시험별 원본 증거",
    ])
    for key,r in tests.items():
        sections.append("**"+key+"** · "+" · ".join(local(Path(p).name,out/p) for p in r["evidence"]))
    (out/"REPORT.ko.md").write_text("\n\n".join(sections)+"\n")
