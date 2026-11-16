package dtwin.space;

import inet.physicallayer.wireless.common.contract.packetlevel.IBackgroundNoise;

// 열잡음: 전력 밀도 × 수신기 대역폭 + 잡음지수. 대역폭이 다른 수신기(상향 1 MHz, 하향 4 MHz)를 한 매체에 둘 수 있다.
module DtThermalNoise like IBackgroundNoise
{
    parameters:
        @class(dtwin::DtThermalNoise);
        @display("i=block/mac");
        double powerDensity = default(-174);   // dBm/Hz (290 K)
        double noiseFigure = default(2);       // dB
}
