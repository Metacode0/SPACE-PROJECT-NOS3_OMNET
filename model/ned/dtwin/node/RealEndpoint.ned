package dtwin.node;

import inet.node.inet.StandardHost;

//
// 실제 Docker 컨테이너의 INET 접속점(02 설계 §4).
//
// eth[0]은 ExtUpperEthernetInterface다. 호스트 TAP에서 읽은 프레임을 INET MAC으로 내보내고,
// 링크에서 받은 프레임은 TAP으로 돌려준다. 이 노드의 INET IP 스택은 그 인터페이스와 연결되지 않으므로
// 패킷을 만들지 않는다. 컨테이너의 실제 TCP/IP가 유일한 업무 스택이다.
// 인터페이스 IPv4 주소는 INET 구성기의 정적 경로 계산과 화면 표시용 그림자 주소다.
// MAC은 컨테이너 MAC과 같아야 INET MAC이 컨테이너로 가는 프레임을 받는다(생성기가 설정).
//
module RealEndpoint extends StandardHost
{
    parameters:
        numApps = 0;
        hasTcp = false;
        hasUdp = false;
        eth[*].typename = "ExtUpperEthernetInterface";
        eth[*].copyConfiguration = "";
        eth[*].mtu = default(1500B);
        eth[*].mac.duplexMode = true;  // ExtUpperEthernetInterface는 기본값이 없다. 링크는 전이중 점대점이다
        @display("i=device/server2");
}
