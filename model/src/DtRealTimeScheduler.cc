#include "DtRealTimeScheduler.h"

#include <iostream>

namespace dtwin {

using namespace omnetpp;

Register_Class(DtRealTimeScheduler);

void DtRealTimeScheduler::startRun()
{
    inet::RealTimeScheduler::startRun();
    base = opp_get_monotonic_clock_nsecs();
    lastPollNs = 0;
    behindPolls = 0;
    behindReads = 0;
}

void DtRealTimeScheduler::executionResumed()
{
    inet::RealTimeScheduler::executionResumed();
    base = opp_get_monotonic_clock_nsecs() - sim->getSimTime().inUnit(SIMTIME_NS);
}

void DtRealTimeScheduler::drain()
{
    behindPolls++;
    for (int i = 0; i < MAX_ROUNDS; i++) {
        // 0초 select: 읽을 수 있는 장치만 notify한다(장치 fd는 블로킹이라 select 없이 읽으면 멈춘다)
        if (!receiveWithTimeout(0))
            break;
        behindReads++;
    }
}

cEvent *DtRealTimeScheduler::takeNextEvent()
{
    cEvent *first = sim->getFES()->peekFirst();
    if (first != nullptr) {
        int64_t now = opp_get_monotonic_clock_nsecs();
        int64_t target = base + first->getArrivalTime().inUnit(SIMTIME_NS);
        // 다음 이벤트 시각이 이미 지났다 = 뒤처졌다. 원본은 이때 외부 입력을 읽지 않는다
        bool behind = now >= target;
        if (behind && now - lastPollNs >= POLL_INTERVAL_NS) {
            lastPollNs = now;
            drain();
        }
    }
    return inet::RealTimeScheduler::takeNextEvent();
}

void DtRealTimeScheduler::endRun()
{
    if (behindPolls > 0)
        std::cout << "DtRealTimeScheduler: 뒤처진 동안 외부 입력 읽기 " << behindPolls << "회 시도, "
                  << behindReads << "회 프레임 읽음" << std::endl;
    inet::RealTimeScheduler::endRun();
}

} // namespace dtwin
