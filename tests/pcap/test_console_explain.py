"""쉬운 설명 원천(sot/ot_target/explain.yaml): 모든 노드·구역 수준에 풀이가 있고, 화면이 쓰는 칸이 다 있다."""
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[2]
SOT = REPO / "sot" / "ot_target"
EX = yaml.safe_load((SOT / "explain.yaml").read_text(encoding="utf-8"))
TOPO = yaml.safe_load((SOT / "topology.yaml").read_text(encoding="utf-8"))
FIELDS = ("what", "does", "normal", "watch")


def test_every_node_has_a_plain_explanation():
    missing = [n["id"] for n in TOPO["nodes"] if n["id"] not in EX["systems"] and n["role"] not in EX["roles"]]
    assert missing == []


def test_every_explanation_has_all_four_fields():
    for key, e in {**EX["systems"], **EX["roles"]}.items():
        assert all(isinstance(e.get(f), str) and e[f].strip() for f in FIELDS), key


def test_systems_only_name_real_nodes():
    ids = {n["id"] for n in TOPO["nodes"]}
    assert set(EX["systems"]) <= ids


def test_every_zone_level_is_explained():
    levels = {f"{float(z['level']):g}" for z in TOPO["zones"]}
    assert levels <= set(EX["levels"])


def test_nos3_steps_match_console_spec():
    spec = yaml.safe_load((REPO / "live_ot" / "console.yaml").read_text(encoding="utf-8"))["nos3"]
    keys = {f"{h['flow']}@{h['site']}" for h in spec["up"] + spec["down"]}
    assert keys == set(EX["nos3_steps"])


def test_glossary_entries_are_complete():
    assert len(EX["glossary"]) >= 20
    assert all(g["term"] and g["plain"] for g in EX["glossary"])


def test_plain_name_adds_something_beyond_the_label():
    """툴팁·카드에 같은 말이 두 번 나오지 않게 한다."""
    labels = {n["id"]: n.get("label") for n in TOPO["nodes"]}
    assert [k for k, v in EX["systems"].items() if v["what"] == labels.get(k)] == []


def test_glossary_terms_are_text():
    assert all(isinstance(g["term"], str) for g in EX["glossary"])


POLICY = yaml.safe_load((SOT / "policy.yaml").read_text(encoding="utf-8"))


def test_every_policy_flow_has_a_supply_chain_reason():
    ids = [f["id"] for f in POLICY["flows"]]
    assert sorted(EX["flows"]) == sorted(ids)
    stages = {s["key"] for s in EX["stages"]}
    for f in POLICY["flows"]:
        e = EX["flows"][f["id"]]
        assert e["stage"] in stages and e["why"]
        if f["expect"] == "deny":
            assert e["stage"] == "block" and e["p"] in EX["principles"], f["id"]


def test_workflow_steps_and_db_links_name_real_flows():
    ids = {f["id"] for f in POLICY["flows"]}
    assert all(set(v) <= ids for v in EX["workflow_steps"].values())
    assert all(link["flow"] in ids for link in EX["db_links"])


def test_sparta_maps_every_deny_flow_to_known_techniques():
    sp = EX["sparta"]
    deny = {f["id"] for f in POLICY["flows"] if f["expect"] == "deny"}
    assert set(sp["flows"]) == deny
    for flow, techs in sp["flows"].items():
        assert techs and all(t in sp["techniques"] for t in techs), flow
    for tid, t in sp["techniques"].items():
        assert tid.split("-")[0] in sp["tactics"] and t["en"] and t["ko"], tid
    assert "{id}" in sp["url"]


def test_sparta_attack_steps_are_the_attackers_deny_flows():
    sp = EX["sparta"]
    by_id = {f["id"]: f for f in POLICY["flows"]}
    gated = [s for s in sp["attacks"] if s.get("flow")]
    assert gated and all(s["technique"] in sp["techniques"] for s in sp["attacks"])
    for s in gated:
        f = by_id[s["flow"]]
        assert f["src"] == sp["attacker"] and f["expect"] == "deny", s["flow"]
        assert s["technique"] in sp["flows"][s["flow"]]
    # 공격자가 시작하는 차단 흐름은 모두 단계로 보인다
    assert {f["id"] for f in POLICY["flows"] if f["src"] == sp["attacker"]} == {s["flow"] for s in gated}
