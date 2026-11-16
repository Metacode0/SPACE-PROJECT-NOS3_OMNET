#include "DtAntennaControlApp.h"

#include <cstdio>
#include <iostream>
#include <sstream>

#include "inet/common/ModuleAccess.h"
#include "inet/common/packet/chunk/BytesChunk.h"
#include "inet/networklayer/common/L3AddressTag_m.h"
#include "inet/transportlayer/common/L4PortTag_m.h"

namespace dtwin {

using namespace omnetpp;

Define_Module(DtAntennaControlApp);

static constexpr double STOW_AZIMUTH = 0;     // deg, STOW = 천정
static constexpr double STOW_ELEVATION = 90;  // deg
static constexpr long MAX_LOGGED_BAD_COMMANDS = 3;   // 진단용으로 바이트를 남기는 잘못된 명령 수
static constexpr size_t MAX_LOGGED_BYTES = 48;       // 그때 남기는 앞부분 바이트 수

void DtAntennaControlApp::initialize(int stage)
{
    if (stage == inet::INITSTAGE_LOCAL) {
        mount = check_and_cast<DtAntennaMount *>(inet::getModuleFromPar<cModule>(par("mountModule"), this));
        WATCH(numCommands);
        WATCH(numBad);
    }
    else if (stage == inet::INITSTAGE_APPLICATION_LAYER) {
        socket.setOutputGate(gate("socketOut"));
        socket.setCallback(this);
        socket.bind(par("localPort").intValue());
    }
}

void DtAntennaControlApp::handleMessage(cMessage *msg)
{
    if (socket.belongsToSocket(msg))
        socket.processMessage(msg);
    else
        throw cRuntimeError("Unexpected message %s", msg->getName());
}

void DtAntennaControlApp::socketDataArrived(inet::UdpSocket *s, inet::Packet *packet)
{
    auto bytes = packet->peekDataAsBytes()->getBytes();   // peekAll은 걷어낸 헤더까지 돌려준다
    std::string text(bytes.begin(), bytes.end());
    std::istringstream in(text);
    std::string cmd;
    in >> cmd;
    double az = STOW_AZIMUTH;
    double el = STOW_ELEVATION;
    bool ok;
    if (cmd == "POINT")
        ok = static_cast<bool>(in >> az >> el);
    else if (cmd == "STOW")
        ok = true;
    else
        ok = false;

    char reply[128];
    if (ok) {
        mount->point(az, el);
        numCommands++;
        std::snprintf(reply, sizeof(reply), "ANT OK az=%.2f el=%.2f err=%.2f\n", az, el, mount->pointingError());
    }
    else {
        numBad++;
        std::snprintf(reply, sizeof(reply), "ANT ERR unknown command\n");
        if (numBad <= MAX_LOGGED_BAD_COMMANDS) {   // 진단: 처음 몇 개는 받은 바이트를 그대로 남긴다
            std::ostringstream hex;
            for (size_t i = 0; i < bytes.size() && i < MAX_LOGGED_BYTES; i++)
                hex << std::hex << (int)bytes[i] << ' ';
            std::cout << "DtAntennaControlApp: 알 수 없는 명령 " << bytes.size() << " B [" << hex.str() << "]" << std::endl;
        }
    }
    EV_INFO << "안테나 명령: " << text << " → " << reply;

    auto srcAddress = packet->getTag<inet::L3AddressInd>()->getSrcAddress();
    int srcPort = packet->getTag<inet::L4PortInd>()->getSrcPort();
    std::string replyText(reply);
    auto replyBytes = inet::makeShared<inet::BytesChunk>(std::vector<uint8_t>(replyText.begin(), replyText.end()));
    socket.sendTo(new inet::Packet("antennaReply", replyBytes), srcAddress, srcPort);
    delete packet;
}

void DtAntennaControlApp::socketErrorArrived(inet::UdpSocket *s, inet::Indication *indication)
{
    delete indication;
}

void DtAntennaControlApp::finish()
{
    recordScalar("antennaCommands", numCommands);
    recordScalar("antennaBadCommands", numBad);
}

} // namespace dtwin
