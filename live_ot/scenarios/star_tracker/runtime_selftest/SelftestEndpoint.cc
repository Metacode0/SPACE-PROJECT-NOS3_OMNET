#include "inet/applications/udpapp/UdpEchoApp.h"
#include "inet/networklayer/common/L3AddressTag_m.h"
#include "inet/common/packet/chunk/BytesChunk.h"
#include <algorithm>
#include <chrono>
#include <cstdio>
#include <fstream>
#include <iterator>
#include <thread>

class SelftestEndpoint : public inet::UdpEchoApp {
    void socketDataArrived(inet::UdpSocket *udp, inet::Packet *packet) override {
        const auto remote = packet->getTag<inet::L3AddressInd>()->getSrcAddress();
        const auto bytes = packet->peekDataAsBytes()->getBytes();
        delete packet;
        if (bytes.size() != 20 || !std::equal(bytes.begin(), bytes.begin()+4, "STQ1"))
            throw omnetpp::cRuntimeError("Unexpected self-test request");
        {
            std::ofstream file("flight/obc-request.tmp", std::ios::binary);
            file.write(reinterpret_cast<const char *>(bytes.data()), bytes.size());
            file.close();
            if (!file || std::rename("flight/obc-request.tmp", "flight/obc-request.bin") != 0)
                throw omnetpp::cRuntimeError("Cannot publish test marker");
        }
        // The discrete-event clock pauses while the separate, running cFS process replies.
        for (int i=0; i<300; i++) {
            std::ifstream file("flight/cfs-report.ccsds", std::ios::binary);
            if (file) {
                std::vector<uint8_t> wire((std::istreambuf_iterator<char>(file)), {});
                if (wire.size() < bytes.size() || wire.size() > 128)
                    throw omnetpp::cRuntimeError("Invalid self-test telemetry length");
                auto reply = new inet::Packet("cFS-selftest-report");
                reply->insertAtBack(inet::makeShared<inet::BytesChunk>(wire));
                udp->sendTo(reply, remote, 8011);
                return;
            }
            std::this_thread::sleep_for(std::chrono::milliseconds(25));
        }
        throw omnetpp::cRuntimeError("Running cFS did not return self-test telemetry");
    }
};
Define_Module(SelftestEndpoint);
