// Qtenv 차단 표시 필터(packetDropVisualizer.detailsFilter)를 INET 클래스로 직접 맞춰 본다.
// 시각화기는 Qtenv에서만 돌아서 Cmdenv 시험으로는 잡을 수 없다. 틀린 패턴은 오류 없이 아무것도 안 그리거나(값이
// "-1 (OTHER_PACKET_DROP)" 꼴이라 "reason =~ OTHER_PACKET_DROP"는 맞지 않는다) 망 초기화에서 멈춘다.
// 사용: drop_filter_check '<패턴>' → "acl=<0|1> queue=<0|1>" 또는 "PARSE ERROR"
#include <omnetpp.h>
#include "inet/common/Simsignals_m.h"
#include "inet/common/MatchableObject.h"

using namespace omnetpp;

int main(int argc, char **argv)
{
    cStaticFlag dummy;
    CodeFragments::executeAll(CodeFragments::STARTUP);
    SimTime::setScaleExp(-12);
    inet::PacketDropDetails acl, queue;
    acl.setReason(inet::OTHER_PACKET_DROP);       // DtFirewallAcl::drop()
    queue.setReason(inet::QUEUE_OVERFLOW);        // 큐 넘침(그리지 않아야 한다)
    inet::MatchableObject ma(inet::MatchableObject::ATTRIBUTE_FULLNAME, &acl);
    inet::MatchableObject mq(inet::MatchableObject::ATTRIBUTE_FULLNAME, &queue);
    for (int i = 1; i < argc; i++) {
        try {
            cMatchExpression e;
            e.setPattern(argv[i], true, true, true);   // PacketDropVisualizerBase::DetailsFilter와 같은 설정
            printf("acl=%d queue=%d\n", e.matches(&ma), e.matches(&mq));
        }
        catch (std::exception&) {
            printf("PARSE ERROR\n");
        }
    }
    return 0;
}
