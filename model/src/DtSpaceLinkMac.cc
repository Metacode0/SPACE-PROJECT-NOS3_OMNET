#include "DtSpaceLinkMac.h"

namespace dtwin {

using namespace omnetpp;
using inet::physicallayer::IRadio;

Define_Module(DtSpaceLinkMac);

DtSpaceLinkMac::~DtSpaceLinkMac()
{
    cancelAndDelete(gapTimer);
}

void DtSpaceLinkMac::initialize(int stage)
{
    inet::AckingMac::initialize(stage);
    if (stage == inet::INITSTAGE_LOCAL) {
        interFrameGap = par("interFrameGap");
        gapTimer = new cMessage("interFrameGap");
        WATCH(gapsInserted);
    }
}

void DtSpaceLinkMac::receiveSignal(cComponent *source, simsignal_t signalID, intval_t value, cObject *details)
{
    // 송신이 끝난 시각을 적어 둔다. 기반 클래스가 곧바로 processUpperPacket()을 부르면 아래에서 미룬다
    bool transmissionEnded = signalID == IRadio::transmissionStateChangedSignal
            && transmissionState == IRadio::TRANSMISSION_STATE_TRANSMITTING
            && value == IRadio::TRANSMISSION_STATE_IDLE;
    if (transmissionEnded)
        lastTxEnd = simTime();
    inet::AckingMac::receiveSignal(source, signalID, value, details);
}

void DtSpaceLinkMac::processUpperPacket()
{
    if (gapTimer->isScheduled())
        return;   // 간격이 끝나면 handleSelfMessage에서 보낸다
    if (lastTxEnd >= 0 && simTime() < lastTxEnd + interFrameGap) {
        gapsInserted++;
        scheduleAt(lastTxEnd + interFrameGap, gapTimer);
        return;
    }
    inet::AckingMac::processUpperPacket();
}

void DtSpaceLinkMac::handleSelfMessage(cMessage *message)
{
    if (message == gapTimer) {
        // 간격이 끝났다. 그사이 다른 프레임을 보내기 시작하지 않았고 보낼 패킷이 있으면 보낸다
        bool idle = currentTxFrame == nullptr && transmissionState != IRadio::TRANSMISSION_STATE_TRANSMITTING;
        if (idle && canDequeuePacket())
            inet::AckingMac::processUpperPacket();
    }
    else {
        inet::AckingMac::handleSelfMessage(message);
    }
}

void DtSpaceLinkMac::handleStopOperation(inet::LifecycleOperation *operation)
{
    cancelEvent(gapTimer);
    inet::AckingMac::handleStopOperation(operation);
}

void DtSpaceLinkMac::handleCrashOperation(inet::LifecycleOperation *operation)
{
    cancelEvent(gapTimer);
    inet::AckingMac::handleCrashOperation(operation);
}

void DtSpaceLinkMac::finish()
{
    cSimpleModule::finish();   // AckingMac::finish()라고 쓰면 cListener::finish와 이름이 겹쳐 모호하다
    recordScalar("interFrameGapsInserted", gapsInserted);
}

} // namespace dtwin
