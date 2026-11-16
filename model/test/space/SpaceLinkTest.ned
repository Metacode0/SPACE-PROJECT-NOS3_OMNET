// 우주 링크 시험망: FEP 역할 호스트 — 지상국(안테나·RF, 방화벽) ~ S밴드 ~ 위성 통신 탑재체 — 위성 본체 역할 호스트.
// tests/space/test_space_link.py가 omnetpp.ini의 구성(정확한 추적, 방위 15° 오차, 천정 고정, 몰아 보내기, 큰 프레임,
// IP 조각, 벽시계 시작)을 돌려 비교한다.
import dtwin.node.DtGroundStation;
import dtwin.node.DtSatelliteRf;
import inet.node.inet.StandardHost;
import inet.node.ethernet.Eth1G;
import inet.networklayer.configurator.ipv4.Ipv4NetworkConfigurator;
import inet.physicallayer.wireless.apsk.packetlevel.ApskScalarRadioMedium;

network SpaceLinkTest
{
    submodules:
        configurator: Ipv4NetworkConfigurator;
        radioMedium: ApskScalarRadioMedium;
        gs: DtGroundStation { gates: ethg[1]; }
        sat: DtSatelliteRf { gates: ethg[1]; }
        fep: StandardHost { gates: ethg[1]; }
        obc: StandardHost { gates: ethg[1]; }
    connections:
        fep.ethg[0] <--> Eth1G <--> gs.ethg[0];
        sat.ethg[0] <--> Eth1G <--> obc.ethg[0];
}
