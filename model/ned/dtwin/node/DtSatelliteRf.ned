package dtwin.node;

import dtwin.space.DtOrbitMobility;

//
// 위성 통신 탑재체(트랜스폰더 + 탑재 라우터). 궤도를 따라 움직이는 무선 인터페이스(wlan0)와
// 위성 본체 컨테이너로 가는 유선 포트(eth)를 잇는다. 무지향 안테나, 하향 2.25 GHz 4 Mbps·10 W 송신, 상향 2.05 GHz 1 Mbps 수신.
// 하향을 4 Mbps로 둔 이유: NOS3 cFS 무선 텔레메트리가 약 1.5 Mbps라 1 Mbps면 큐가 넘쳐 ARP까지 막혔다(2026-11-10).
//
module DtSatelliteRf extends DtRouter
{
    parameters:
        @display("i=device/satellite");
        numWlanInterfaces = 1;
        mobility.typename = "";
        wlan[*].typename = "WirelessInterface";
        wlan[*].queue.typename = "DropTailQueue";
        wlan[*].queue.packetCapacity = default(200);
        wlan[*].mac.typename = default("dtwin.space.DtSpaceLinkMac");   // AckingMac + 연속 프레임 간격(도플러 겹침 방지)
        wlan[*].mac.useAck = false;
        wlan[*].mac.fullDuplex = true;
        wlan[*].mac.bitrate = default(4Mbps);          // 하향 TM 4 Mbps
        wlan[*].radio.typename = "ApskScalarRadio";
        wlan[*].radio.centerFrequency = default(2.15GHz);    // 라디오 공통값(송수신기가 아래 값으로 덮는다)
        wlan[*].radio.bandwidth = default(1MHz);
        wlan[*].radio.antenna.mobilityModule = "^.^.^.orbit";
        wlan[*].radio.transmitter.centerFrequency = default(2.25GHz);
        wlan[*].radio.receiver.centerFrequency = default(2.05GHz);
        wlan[*].radio.transmitter.power = default(10W);
        wlan[*].radio.transmitter.bitrate = default(4Mbps);
        wlan[*].radio.transmitter.bandwidth = default(4MHz);
        wlan[*].radio.receiver.bandwidth = default(1MHz);
        wlan[*].radio.transmitter.preambleDuration = default(0s);
        wlan[*].radio.transmitter.headerLength = default(64b);
        wlan[*].radio.receiver.sensitivity = default(-104dBm);       // 잡음(−106 dBm/4 MHz)보다 높아야 한다
        wlan[*].radio.receiver.energyDetection = default(-104dBm);
        wlan[*].radio.receiver.snirThreshold = default(4dB);
    submodules:
        orbit: DtOrbitMobility {
            @display("p=125,150");
        }
}
