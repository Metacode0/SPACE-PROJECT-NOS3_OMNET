#include "inet/applications/udpapp/UdpSink.h"
#include "inet/common/packet/chunk/BytesChunk.h"
#include <algorithm>
#include <cstdio>
#include <fstream>

class UploadEndpoint : public inet::UdpSink
{
  protected:
    void socketDataArrived(inet::UdpSocket *, inet::Packet *packet) override
    {
        const auto bytes = packet->peekDataAsBytes()->getBytes();
        delete packet;
        if (bytes.size() < 4096 || bytes.size() > 60000 || bytes[0] != 0x7f ||
            bytes[1] != 'E' || bytes[2] != 'L' || bytes[3] != 'F')
            throw omnetpp::cRuntimeError("Unexpected update artifact");
        std::ifstream existing("flight/received-v2.bin", std::ios::binary);
        if (existing)
            throw omnetpp::cRuntimeError("Duplicate update artifact");
        std::ofstream out("flight/received-v2.tmp", std::ios::binary | std::ios::trunc);
        out.write(reinterpret_cast<const char *>(bytes.data()), bytes.size());
        out.close();
        if (!out || std::rename("flight/received-v2.tmp", "flight/received-v2.bin") != 0)
            throw omnetpp::cRuntimeError("Cannot publish received update");
    }
};
Define_Module(UploadEndpoint);
