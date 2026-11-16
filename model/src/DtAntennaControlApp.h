#ifndef DTWIN_DTANTENNACONTROLAPP_H
#define DTWIN_DTANTENNACONTROLAPP_H

#include "inet/transportlayer/contract/udp/UdpSocket.h"

#include "DtAntennaMount.h"

namespace dtwin {

/**
 * 지상국 안테나 지향 명령 수신(UDP). 안테나 제어기(ACU) 컨테이너가 보내는 줄 명령을 받아 DtAntennaMount를 돌린다.
 *
 *   "POINT <방위 deg> <앙각 deg>"  → 마운트를 그 방향으로. 답: "ANT OK az=… el=… err=…"
 *   "STOW"                        → 천정(방위 0°, 앙각 90°)
 *
 * 실제 컨테이너가 보낸 바이트를 그대로 읽는다. 이 노드(지상국)의 자기 주소로 오는 관리 트래픽이므로 방화벽 전달 규칙과 무관하다.
 */
class DtAntennaControlApp : public omnetpp::cSimpleModule, public inet::UdpSocket::ICallback
{
  protected:
    inet::UdpSocket socket;
    DtAntennaMount *mount = nullptr;
    long numCommands = 0, numBad = 0;

    virtual int numInitStages() const override { return inet::NUM_INIT_STAGES; }
    virtual void initialize(int stage) override;
    virtual void handleMessage(omnetpp::cMessage *msg) override;
    virtual void finish() override;

    virtual void socketDataArrived(inet::UdpSocket *socket, inet::Packet *packet) override;
    virtual void socketErrorArrived(inet::UdpSocket *socket, inet::Indication *indication) override;
    virtual void socketClosed(inet::UdpSocket *socket) override {}
};

} // namespace dtwin

#endif
