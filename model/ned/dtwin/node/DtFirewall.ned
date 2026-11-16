package dtwin.node;

//
// 방화벽(관로 장비). INET 4.5.4에는 방화벽 모듈이 없어 Router에 DtFirewallAcl을 붙였다(설계 03 §7).
// 같은 구역의 세그먼트끼리는 라우팅만 하고, 구역을 넘는 전달은 허용 규칙과 연결 추적으로 거른다.
//
module DtFirewall extends DtRouter
{
    parameters:
        @display("i=device/firewall");
    submodules:
        acl: DtFirewallAcl {
            @display("p=125,75");
        }
}
