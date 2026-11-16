#include "DtFirewallAcl.h"

#include <algorithm>
#include <sstream>

#include "inet/common/Simsignals.h"
#include "inet/linklayer/common/InterfaceTag_m.h"
#include "inet/networklayer/ipv4/IcmpHeader_m.h"
#include "inet/networklayer/ipv4/Ipv4Header_m.h"
#include "inet/transportlayer/tcp_common/TcpHeader.h"
#include "inet/transportlayer/udp/UdpHeader_m.h"

#include "DisplayColors.h"
#include "DtStatusSource.h"

namespace dtwin {

using namespace inet;

Define_Module(DtFirewallAcl);

// 만료 훑기는 시뮬레이션 1초에 한 번까지(조각이 몰릴 때 패킷마다 훑지 않게)
static constexpr double EXPIRE_MIN_INTERVAL = 1;   // s
// 끝 조각을 못 본 데이터그램의 기록을 지우는 시한(리눅스 재조립 시한과 같은 30 s)
static constexpr double FRAGMENT_TIMEOUT = 30;     // s. 조각 기록은 마지막으로 본 조각에서 이만큼 지나면 지운다(리눅스 재조립 시한과 같다)
// 만료 훑기를 부르는 때: 새 연결을 이만큼 열 때마다, 조각 기록이 이만큼을 넘을 때
static constexpr long EXPIRE_EVERY_NEW_CONNS = 200;
static constexpr size_t EXPIRE_ABOVE_FRAGS = 1000;

/** sep으로 나누고 조각마다 앞뒤 공백을 걷어낸다. 빈 조각은 버린다 */
static std::vector<std::string> splitTrimmed(const std::string& s, char sep)
{
    std::vector<std::string> parts;
    std::istringstream in(s);
    std::string part;
    while (std::getline(in, part, sep)) {
        auto first = part.find_first_not_of(" \t\n");
        if (first == std::string::npos)
            continue;
        auto last = part.find_last_not_of(" \t\n");
        parts.push_back(part.substr(first, last - first + 1));
    }
    return parts;
}

static uint32_t prefixMask(int prefixLength)
{
    if (prefixLength == 0)
        return 0;   // 32비트 값을 32만큼 미는 것은 정의되지 않은 동작이라 따로 둔다
    return 0xFFFFFFFFu << (32 - prefixLength);
}

void DtFirewallAcl::initialize(int stage)
{
    cSimpleModule::initialize(stage);
    if (stage == INITSTAGE_LOCAL) {
        networkProtocol.reference(this, "networkProtocolModule", true);
        interfaceTable.reference(this, "interfaceTableModule", true);
        idleTimeout = par("idleTimeout");
        parseZones(par("zones"));
        parseRules(par("rules"));
        std::string logPath = par("dropLog").stdstringValue();
        if (!logPath.empty()) {
            dropLog.open(logPath, std::ios::out | std::ios::trunc);
            if (!dropLog)
                throw omnetpp::cRuntimeError("차단 로그를 열 수 없다: %s", logPath.c_str());
            dropLog << "simtime,firewall,in_zone,out_zone,src,dst,proto,sport,dport,reason\n";
            dropLog.flush();
        }
        baseText = getParentModule()->getDisplayString().getTagArg("t", 0);
        WATCH(numAccepted);
        WATCH(numDropped);
        WATCH(numIntraZone);
        WATCH(numNewConns);
        WATCH(numOrphanFragments);
    }
    else if (stage == INITSTAGE_NETWORK_LAYER) {
        networkProtocol->registerHook(0, this);
    }
}

void DtFirewallAcl::handleMessage(omnetpp::cMessage *msg)
{
    throw omnetpp::cRuntimeError("DtFirewallAcl은 메시지를 받지 않는다");
}

void DtFirewallAcl::parseZones(const char *spec)
{
    for (auto& item : splitTrimmed(spec, ' ')) {
        auto eq = item.find('=');
        if (eq == std::string::npos)
            throw omnetpp::cRuntimeError("zones 형식 오류: %s", item.c_str());
        zoneOfIf[item.substr(0, eq)] = item.substr(eq + 1);
    }
}

std::vector<DtFirewallAcl::Net> DtFirewallAcl::parseNets(const std::string& spec)
{
    std::vector<Net> nets;
    if (spec == "*")
        return nets;   // 비어 있으면 모두
    for (auto& cidr : splitTrimmed(spec, ',')) {
        auto slash = cidr.find('/');
        int prefixLength = 32;
        if (slash != std::string::npos)
            prefixLength = std::stoi(cidr.substr(slash + 1));
        Ipv4Address address(cidr.substr(0, slash).c_str());
        Net net;
        net.mask = prefixMask(prefixLength);
        net.addr = address.getInt() & net.mask;
        nets.push_back(net);
    }
    return nets;
}

int DtFirewallAcl::parseProtocol(const std::string& name)
{
    if (name == "tcp")
        return IP_PROT_TCP;
    if (name == "udp")
        return IP_PROT_UDP;
    if (name == "icmp")
        return IP_PROT_ICMP;
    return ANY_PROTOCOL;   // "*"
}

bool DtFirewallAcl::inNets(const std::vector<Net>& nets, uint32_t addr)
{
    if (nets.empty())
        return true;
    for (auto& net : nets) {
        if ((addr & net.mask) == net.addr)
            return true;
    }
    return false;
}

void DtFirewallAcl::parseRules(const char *spec)
{
    for (auto& line : splitTrimmed(spec, ';')) {
        auto fields = splitTrimmed(line, ' ');
        if (fields.size() != 6)
            throw omnetpp::cRuntimeError("규칙 형식 오류(필드 6개): %s", line.c_str());
        Rule rule;
        rule.in = fields[0];
        rule.out = fields[1];
        rule.src = parseNets(fields[2]);
        rule.dst = parseNets(fields[3]);
        rule.proto = parseProtocol(fields[4]);
        if (fields[5] != "*") {
            for (auto& port : splitTrimmed(fields[5], ','))
                rule.ports.push_back(std::stoi(port));
        }
        rules.push_back(rule);
    }
}

std::string DtFirewallAcl::zoneOf(const NetworkInterface *ie) const
{
    auto it = zoneOfIf.find(ie->getInterfaceName());
    if (it == zoneOfIf.end())
        return std::string("?") + ie->getInterfaceName();   // 구역을 정하지 않은 인터페이스
    return it->second;
}

const DtFirewallAcl::Rule *DtFirewallAcl::findRule(const std::string& zin, const std::string& zout, const Key& key) const
{
    for (auto& rule : rules) {
        if (rule.in != zin || rule.out != zout)
            continue;
        if (rule.proto != ANY_PROTOCOL && rule.proto != key.proto)
            continue;
        if (!rule.ports.empty() && std::find(rule.ports.begin(), rule.ports.end(), key.dport) == rule.ports.end())
            continue;
        if (inNets(rule.src, key.src) && inNets(rule.dst, key.dst))
            return &rule;
    }
    return nullptr;
}

void DtFirewallAcl::expire()
{
    auto now = omnetpp::simTime();
    if (lastExpire >= 0 && now - lastExpire < EXPIRE_MIN_INTERVAL)
        return;
    lastExpire = now;
    for (auto it = conns.begin(); it != conns.end();) {
        if (now - it->second > idleTimeout)
            it = conns.erase(it);
        else
            ++it;
    }
    for (auto it = frags.begin(); it != frags.end();) {
        if (now - it->second > FRAGMENT_TIMEOUT)
            it = frags.erase(it);
        else
            ++it;
    }
}

bool DtFirewallAcl::readTransportHeader(const Packet *packet, b offset, Key& key)
{
    if (key.proto == IP_PROT_TCP) {
        const auto& tcpHeader = packet->peekDataAt<tcp::TcpHeader>(offset);
        key.sport = tcpHeader->getSrcPort();
        key.dport = tcpHeader->getDestPort();
        return tcpHeader->getSynBit() && !tcpHeader->getAckBit();
    }
    if (key.proto == IP_PROT_UDP) {
        const auto& udpHeader = packet->peekDataAt<UdpHeader>(offset);
        key.sport = udpHeader->getSrcPort();
        key.dport = udpHeader->getDestPort();
        return true;
    }
    if (key.proto == IP_PROT_ICMP) {
        const auto& icmpHeader = packet->peekDataAt<IcmpHeader>(offset);
        return icmpHeader->getType() == ICMP_ECHO_REQUEST;
    }
    return false;
}

INetfilter::IHook::Result DtFirewallAcl::datagramForwardHook(Packet *packet)
{
    const auto& ip = packet->peekAtFront<Ipv4Header>();
    auto inIe = interfaceTable->getInterfaceById(packet->getTag<InterfaceInd>()->getInterfaceId());
    auto outIe = interfaceTable->getInterfaceById(packet->getTag<InterfaceReq>()->getInterfaceId());
    std::string zin = zoneOf(inIe);
    std::string zout = zoneOf(outIe);
    if (zin == zout) {
        numIntraZone++;
        return ACCEPT;
    }

    Key key{ip->getSrcAddress().getInt(), ip->getDestAddress().getInt(), ip->getProtocolId(), 0, 0};
    FragKey fragKey{key.src, key.dst, key.proto, ip->getIdentification()};
    if (ip->getFragmentOffset() != 0)
        return checkLaterFragment(fragKey);

    bool opensConnection = readTransportHeader(packet, ip->getChunkLength(), key);
    bool isFirstFragment = ip->getMoreFragments();
    auto now = omnetpp::simTime();
    auto conn = conns.find(key);
    if (conn == conns.end())
        conn = conns.find(key.reversed());
    if (conn != conns.end()) {
        // 기존 연결의 응답 쪽이 보낸 TCP SYN은 새 연결 시도다. 연결 추적으로 통과시키지 않고 아래에서 규칙으로 판정한다
        bool synFromReplySide = opensConnection && key.proto == IP_PROT_TCP && conn->first.src != key.src;
        if (!synFromReplySide) {
            conn->second = now;
            return acceptPacket(fragKey, isFirstFragment);
        }
    }
    if (opensConnection && findRule(zin, zout, key)) {
        conns[key] = now;
        numNewConns++;
        if (numNewConns % EXPIRE_EVERY_NEW_CONNS == 0)
            expire();
        return acceptPacket(fragKey, isFirstFragment);
    }
    drop(packet, zin, zout, key, opensConnection ? "허용 규칙 없음" : "연결 상태 없음");
    return DROP;
}

INetfilter::IHook::Result DtFirewallAcl::checkLaterFragment(const FragKey& fragKey)
{
    // 둘째 조각부터: 전송 계층 헤더가 없으므로 첫 조각의 판정을 따른다
    auto frag = frags.find(fragKey);
    if (frag == frags.end()) {
        // 첫 조각이 앞에서 사라졌거나(무선 비트 오류·큐 넘침) 정책으로 막힌 데이터그램의 나머지. 정책 판정은 첫 조각
        // 차단으로 이미 기록됐으니 조용히 버리고 수만 센다(리눅스 conntrack도 재조립 시한이 지나면 말없이 버린다).
        // 기록하면 저고도·몰림 때 차단 로그와 Qtenv 차단 표시가 수천 개로 불어나 화면이 실시간을 놓쳤다(2026-11-11)
        numOrphanFragments++;
        return DROP;
    }
    // 끝 조각에서도 기록을 지우지 않는다. 순서가 바뀌거나 겹친 조각도 통과시키고, 기록은 FRAGMENT_TIMEOUT으로 지운다
    frag->second = omnetpp::simTime();
    numAccepted++;
    numFragmentsAccepted++;
    return ACCEPT;
}

INetfilter::IHook::Result DtFirewallAcl::acceptPacket(const FragKey& fragKey, bool isFirstFragment)
{
    numAccepted++;
    if (isFirstFragment) {   // 나머지 조각을 통과시키도록 적어 둔다
        frags[fragKey] = omnetpp::simTime();
        if (frags.size() > EXPIRE_ABOVE_FRAGS)
            expire();
    }
    return ACCEPT;
}

void DtFirewallAcl::drop(Packet *packet, const std::string& zin, const std::string& zout, const Key& key, const char *reason)
{
    numDropped++;
    EV_WARN << "차단 " << zin << "→" << zout << " " << Ipv4Address(key.src) << ":" << key.sport << " → "
            << Ipv4Address(key.dst) << ":" << key.dport << " proto=" << key.proto << " (" << reason << ")\n";
    if (dropLog.is_open()) {
        dropLog << omnetpp::simTime() << "," << getParentModule()->getName() << "," << zin << "," << zout << ","
                << Ipv4Address(key.src) << "," << Ipv4Address(key.dst) << "," << key.proto << "," << key.sport << ","
                << key.dport << "," << reason << "\n";
        dropLog.flush();
    }
    PacketDropDetails details;
    details.setReason(OTHER_PACKET_DROP);
    emit(packetDroppedSignal, packet, &details);
}

void DtFirewallAcl::refreshDisplay() const
{
    std::ostringstream text;
    if (!baseText.empty())
        text << baseText << "\n";
    text << "허용 " << numAccepted << " · 차단 " << numDropped << " · 연결 " << conns.size();

    // 같은 노드의 다른 상태 글자(안테나 지향 등)를 이어 붙인다. 색은 마지막으로 색을 낸 상태를 따른다
    std::string statusColor;
    for (cModule::SubmoduleIterator it(getParentModule()); !it.end(); ++it) {
        auto source = dynamic_cast<const DtStatusSource *>(*it);
        if (source == nullptr)
            continue;
        text << "\n" << source->statusText();
        std::string color = source->statusColor();
        if (!color.empty())
            statusColor = color;
    }

    auto& ds = getParentModule()->getDisplayString();
    ds.setTagArg("t", 0, text.str().c_str());
    // 상태 색이 있으면 글자를 오른쪽에 그 색으로 둔다. 이미 색을 정한 글자(t 인자 3개)는 경고가 풀리면 기본색으로 되돌린다
    bool textColorSet = ds.getNumArgs("t") > 2;
    if (!statusColor.empty() || textColorSet) {
        ds.setTagArg("t", 1, "r");
        ds.setTagArg("t", 2, statusColor.empty() ? COLOR_FIREWALL : statusColor.c_str());
    }
}

void DtFirewallAcl::finish()
{
    recordScalar("accepted", numAccepted);
    recordScalar("dropped", numDropped);
    recordScalar("intraZone", numIntraZone);
    recordScalar("connections", numNewConns);
    recordScalar("fragmentsAccepted", numFragmentsAccepted);
    recordScalar("orphanFragmentsDropped", numOrphanFragments);
    if (dropLog.is_open())
        dropLog.close();
}

} // namespace dtwin
