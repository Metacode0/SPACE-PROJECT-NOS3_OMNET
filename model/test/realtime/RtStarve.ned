// 실시간 스케줄러 시험망: 실제 단말 접속점(ep, TAP) 하나와, 시뮬레이션을 벽시계보다 뒤처지게 만드는 UDP 폭주(h1→h2).
// tests/realtime/test_realtime_scheduler.py가 사용자·네트워크 네임스페이스 안에서 돌린다.
import dtwin.node.RealEndpoint;
import inet.node.inet.StandardHost;
import inet.node.ethernet.Eth1G;
import inet.networklayer.configurator.ipv4.Ipv4NetworkConfigurator;

network RtStarve
{
    submodules:
        configurator: Ipv4NetworkConfigurator;
        ep: RealEndpoint { gates: ethg[1]; }
        peer: StandardHost { gates: ethg[1]; }
        h1: StandardHost { gates: ethg[1]; }
        h2: StandardHost { gates: ethg[1]; }
    connections:
        ep.ethg[0] <--> Eth1G <--> peer.ethg[0];
        h1.ethg[0] <--> Eth1G <--> h2.ethg[0];
}
