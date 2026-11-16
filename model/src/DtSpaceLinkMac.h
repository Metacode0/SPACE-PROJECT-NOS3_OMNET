#ifndef DTWIN_DTSPACELINKMAC_H
#define DTWIN_DTSPACELINKMAC_H

#include "inet/linklayer/acking/AckingMac.h"

namespace dtwin {

/**
 * 우주 링크 MAC: AckingMac과 같고, 연달아 보내는 프레임 사이에 interFrameGap만큼 쉰다.
 *
 * 왜 필요한가(INET 모델의 한계를 메운다):
 * INET 전파 모델은 송신 시작 때 위치로 도착 시각을 정하고, 수신 길이 = 송신 길이로 둔다(도플러로 신호가
 * 시간축에서 줄어드는 효과가 없다). 위성이 다가오는 동안 앞 프레임이 끝나자마자 다음 프레임을 보내면, 그사이
 * 위성이 v·D만큼 가까워져 다음 프레임이 앞 프레임 끝보다 v·D/c 먼저 도착한다(7 km/s, 3 ms 프레임이면 약 70 ns).
 * 수신기는 두 신호가 겹친 것으로 보고 앞 프레임을 비트 오류로 버리고, 뒤 프레임은 바빠서 받지 못한다.
 * 실제 링크에서는 생기지 않는 일이다. IP 조각(NOS3 텔레메트리 약 1,800 B → 1,500 B + 338 B)처럼
 * 큐에서 바로 이어 나가는 프레임이 위성이 뜬 뒤 최고 고도까지 하나도 지나지 못했다(2026-11-11).
 *
 * 간격은 겹침보다 넉넉히 크고(최대 전송 시간 100 ms에서도 겹침 약 2.5 µs) 처리량에는 거의 영향이 없게
 * 10 µs를 기본으로 둔다(4 Mbps에서 40비트).
 */
class DtSpaceLinkMac : public inet::AckingMac
{
  protected:
    omnetpp::simtime_t interFrameGap;
    omnetpp::simtime_t lastTxEnd = -1;
    omnetpp::cMessage *gapTimer = nullptr;
    long gapsInserted = 0;

    virtual void initialize(int stage) override;
    virtual void receiveSignal(omnetpp::cComponent *source, omnetpp::simsignal_t signalID, omnetpp::intval_t value,
                               omnetpp::cObject *details) override;
    virtual void processUpperPacket() override;
    virtual void handleSelfMessage(omnetpp::cMessage *message) override;
    virtual void finish() override;
    virtual void handleStopOperation(inet::LifecycleOperation *operation) override;
    virtual void handleCrashOperation(inet::LifecycleOperation *operation) override;

  public:
    virtual ~DtSpaceLinkMac();
};

} // namespace dtwin

#endif
