package dtwin.space;

import inet.linklayer.acking.AckingMac;

// 우주 링크 MAC: AckingMac + 연달아 보내는 프레임 사이 간격(interFrameGap).
// INET 전파 모델에는 도플러 시간 압축이 없어서, 다가오는 위성과 주고받는 연속 프레임이 수신기에서 수십 ns 겹쳐
// 둘 다 잃는다(실제 링크에서는 없는 일). 간격으로 이를 막는다. 자세한 설명은 model/src/DtSpaceLinkMac.h
module DtSpaceLinkMac extends AckingMac
{
    parameters:
        @class(dtwin::DtSpaceLinkMac);
        double interFrameGap @unit(s) = default(10us);   // 겹침(최대 약 2.5 µs)보다 넉넉히
}
