package dtwin.node;

//
// 구역 간 접근 제어와 연결 추적. DtFirewall 안에서 IPv4 전달 훅으로 동작한다(설계 03 §7).
// 규칙·구역은 생성기(tools/gen/sot_to_omnet.py)가 sot/<이름>/policy.yaml에서 만든다.
//
simple DtFirewallAcl
{
    parameters:
        string networkProtocolModule = default("^.ipv4.ip");
        string interfaceTableModule = default("^.interfaceTable");
        string zones;                  // "eth0=gn-ent eth1=gn-dmz ..."
        string rules = default("");    // "<in> <out> <src> <dst> <proto> <dport>; ..."
        string dropLog = default("");  // 차단 기록 CSV 경로(비우면 기록 안 함)
        double idleTimeout @unit(s) = default(300s);
        @class(dtwin::DtFirewallAcl);
        @display("i=block/filter;is=s");
        @signal[packetDropped](type=inet::Packet);
}
