package dtwin.space;

import inet.physicallayer.wireless.common.contract.packetlevel.IObstacleLoss;

// 지구 가림: 지표 근처 점에서 본 상대의 앙각이 horizonMask보다 낮으면 신호를 막는다.
module DtEarthObstacleLoss like IObstacleLoss
{
    parameters:
        @class(dtwin::DtEarthObstacleLoss);
        @display("i=block/control");
        double earthRadius @unit(m) = default(6378137m);
        double groundBand @unit(m) = default(50km);
        double horizonMask @unit(deg) = default(5deg);   // 지형·건물 차폐 가정
}
