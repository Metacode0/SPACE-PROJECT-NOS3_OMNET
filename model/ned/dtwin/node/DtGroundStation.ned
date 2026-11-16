package dtwin.node;

import dtwin.space.DtAntennaMount;

//
// 지상국 안테나·RF 단말. 방화벽(DtFirewall)에 S밴드 무선 인터페이스와 조향 안테나를 더했다.
// - 유선 쪽(eth): L1 지상국 링. 무선 쪽(wlan0): 우주 구간(L0). 구역을 넘는 전달은 관로 규칙(우주 링크 포트만)으로 거른다.
// - 안테나 방향 = mount(DtAntennaMount). 안테나 제어기(ACU) 컨테이너가 UDP 5201로 "POINT 방위 앙각"을 보내면 돈다.
// - 주파수 분할(FDD): 상향(TC) 2.05 GHz 송신, 하향(TM) 2.25 GHz 수신. 위성 탑재체는 반대로 맞춘다.
// 링크 예산(지평선 근처 2,270 km, 자유공간 손실 166 dB, 열잡음 DtThermalNoise): 하향(4 Mbps, 위성 10 W, 잡음 −106 dBm)
// SNR 약 8.6 dB, 상향(1 Mbps, 10 W, 잡음 −112 dBm) 약 14.6 dB. 고도 10°면 +2 dB, 20°면 +5 dB.
// 수치는 가정값이다(지름 1.5 m급 접시 29 dBi, 위성 무지향).
//
module DtGroundStation extends DtFirewall
{
    parameters:
        @display("i=device/receiverdish");
        numWlanInterfaces = 1;
        mobility.typename = "";                       // 캔버스 배치를 지키려고 이름이 mobility인 모듈을 두지 않는다
        wlan[*].typename = "WirelessInterface";
        wlan[*].queue.typename = "DropTailQueue";
        wlan[*].queue.packetCapacity = default(200);
        wlan[*].mac.typename = default("dtwin.space.DtSpaceLinkMac");   // AckingMac + 연속 프레임 간격(도플러 겹침 방지)
        wlan[*].mac.useAck = false;
        wlan[*].mac.fullDuplex = true;
        wlan[*].mac.bitrate = default(1Mbps);
        wlan[*].radio.typename = "ApskScalarRadio";
        wlan[*].radio.centerFrequency = default(2.15GHz);    // 라디오 공통값(송수신기가 아래 값으로 덮는다)
        wlan[*].radio.bandwidth = default(1MHz);
        wlan[*].radio.antenna.mobilityModule = "^.^.^.mount";
        wlan[*].radio.antenna.typename = default("ParabolicAntenna");
        wlan[*].radio.antenna.maxGain = default(29dB);
        wlan[*].radio.antenna.minGain = default(-10dB);
        wlan[*].radio.antenna.beamWidth = default(6.4deg);
        wlan[*].radio.transmitter.centerFrequency = default(2.05GHz);
        wlan[*].radio.receiver.centerFrequency = default(2.25GHz);
        wlan[*].radio.transmitter.power = default(10W);
        wlan[*].radio.transmitter.bitrate = default(1Mbps);
        wlan[*].radio.transmitter.bandwidth = default(1MHz);
        wlan[*].radio.receiver.bandwidth = default(4MHz);    // 하향 TM 4 Mbps 수신
        wlan[*].radio.transmitter.preambleDuration = default(0s);
        wlan[*].radio.transmitter.headerLength = default(64b);
        wlan[*].radio.receiver.sensitivity = default(-104dBm);       // 잡음(−106 dBm/4 MHz)보다 높아야 한다
        wlan[*].radio.receiver.energyDetection = default(-104dBm);
        wlan[*].radio.receiver.snirThreshold = default(4dB);
        hasUdp = true;                                // 안테나 지향 명령(UDP 5201)을 받는다
        numApps = 1;
        app[0].typename = "DtAntennaControlApp";
        mount.targetMobilityModule = default("");
    submodules:
        mount: DtAntennaMount {
            @display("p=125,150");
        }
}
