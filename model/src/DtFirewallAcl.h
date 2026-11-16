#ifndef DTWIN_DTFIREWALLACL_H
#define DTWIN_DTFIREWALLACL_H

#include <fstream>
#include <map>
#include <string>
#include <tuple>
#include <vector>

#include "inet/common/INETDefs.h"
#include "inet/common/ModuleRefByPar.h"
#include "inet/networklayer/contract/IInterfaceTable.h"
#include "inet/networklayer/contract/INetfilter.h"

namespace dtwin {

/**
 * 구역 간 접근 제어 + 연결 추적(설계 03 §7). INET Router의 IPv4 전달 훅에 건다.
 *
 * 규칙 형식(rules 파라미터, ';'로 구분):
 *   <들어오는 구역> <나가는 구역> <출발 CIDR 목록|*> <도착 CIDR 목록|*> <tcp|udp|icmp|*> <도착 포트 목록|*>
 *   예: "gn-ent gn-dmz 10.10.41.10/32 10.20.35.10/32 tcp 443; ..."
 *
 * - 같은 구역끼리는 통과한다(방화벽이 같은 구역의 세그먼트를 라우팅하는 경우).
 * - 새 연결은 TCP SYN, UDP, ICMP Echo 요청만 연다. 허용한 연결의 같은 방향·역방향 패킷은 연결 추적으로
 *   통과시킨다(상태 기반 방화벽).
 * - IP 조각: 첫 조각(포트가 있다)으로 판정하고, 같은 데이터그램(출발·도착·프로토콜·식별 번호)의 나머지 조각은
 *   그 판정을 따른다. 첫 조각을 허용한 기록이 없는 나머지 조각은 기록 없이 버리고 orphanFragmentsDropped로만 센다.
 */
class DtFirewallAcl : public omnetpp::cSimpleModule, public inet::NetfilterBase::HookBase
{
  protected:
    static constexpr int ANY_PROTOCOL = -1;

    struct Net {
        uint32_t addr = 0;
        uint32_t mask = 0;
    };
    struct Rule {
        std::string in, out;            // 구역(관로의 시작 방향)
        std::vector<Net> src, dst;      // 비어 있으면 모두
        int proto = ANY_PROTOCOL;       // IP 프로토콜 번호(1 ICMP, 6 TCP, 17 UDP)
        std::vector<int> ports;         // 비어 있으면 모두(도착 포트)
    };
    /** 연결 추적 키 */
    struct Key {
        uint32_t src, dst;
        int proto, sport, dport;
        Key reversed() const { return Key{dst, src, proto, dport, sport}; }
        bool operator<(const Key& o) const {
            return std::tie(src, dst, proto, sport, dport) < std::tie(o.src, o.dst, o.proto, o.sport, o.dport);
        }
    };
    /** IP 조각 키. 둘째 조각부터는 포트가 없으므로 데이터그램(출발·도착·프로토콜·식별 번호)으로 묶는다 */
    struct FragKey {
        uint32_t src, dst;
        int proto;
        uint16_t id;
        bool operator<(const FragKey& o) const {
            return std::tie(src, dst, proto, id) < std::tie(o.src, o.dst, o.proto, o.id);
        }
    };

    // 설정
    inet::ModuleRefByPar<inet::INetfilter> networkProtocol;
    inet::ModuleRefByPar<inet::IInterfaceTable> interfaceTable;
    std::vector<Rule> rules;
    std::map<std::string, std::string> zoneOfIf;   // 인터페이스 이름 → 구역
    omnetpp::simtime_t idleTimeout;
    std::ofstream dropLog;
    std::string baseText;                          // 노드 글자(display string t)의 원래 내용

    // 상태
    std::map<Key, omnetpp::simtime_t> conns;       // 허용한 연결과 마지막으로 본 시각
    std::map<FragKey, omnetpp::simtime_t> frags;   // 첫 조각을 허용한 데이터그램과 마지막으로 조각을 본 시각
    omnetpp::simtime_t lastExpire = -1;            // 마지막으로 만료 기록을 훑은 시각

    // 집계
    long numAccepted = 0, numDropped = 0, numIntraZone = 0, numNewConns = 0;
    long numFragmentsAccepted = 0, numOrphanFragments = 0;

    virtual int numInitStages() const override { return inet::NUM_INIT_STAGES; }
    virtual void initialize(int stage) override;
    virtual void handleMessage(omnetpp::cMessage *msg) override;
    virtual void refreshDisplay() const override;
    virtual void finish() override;

    virtual Result datagramPreRoutingHook(inet::Packet *) override { return ACCEPT; }
    virtual Result datagramForwardHook(inet::Packet *datagram) override;
    virtual Result datagramPostRoutingHook(inet::Packet *) override { return ACCEPT; }
    virtual Result datagramLocalInHook(inet::Packet *) override { return ACCEPT; }
    virtual Result datagramLocalOutHook(inet::Packet *) override { return ACCEPT; }

    void parseZones(const char *spec);
    void parseRules(const char *spec);
    static std::vector<Net> parseNets(const std::string& spec);
    static int parseProtocol(const std::string& name);
    static bool inNets(const std::vector<Net>& nets, uint32_t addr);
    /** 첫 조각(또는 조각나지 않은 패킷)의 전송 계층 헤더에서 포트를 key에 채우고, 새 연결을 여는 패킷인지 돌려준다 */
    static bool readTransportHeader(const inet::Packet *packet, inet::b offset, Key& key);
    const Rule *findRule(const std::string& zin, const std::string& zout, const Key& key) const;
    std::string zoneOf(const inet::NetworkInterface *ie) const;
    Result checkLaterFragment(const FragKey& fragKey);
    Result acceptPacket(const FragKey& fragKey, bool isFirstFragment);
    void expire();
    void drop(inet::Packet *packet, const std::string& zin, const std::string& zout, const Key& key, const char *reason);
};

} // namespace dtwin

#endif
