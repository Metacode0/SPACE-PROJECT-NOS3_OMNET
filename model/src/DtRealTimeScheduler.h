#ifndef DTWIN_DTREALTIMESCHEDULER_H
#define DTWIN_DTREALTIMESCHEDULER_H

#include "inet/common/scheduler/RealTimeScheduler.h"

namespace dtwin {

/**
 * INET RealTimeScheduler에 "뒤처져도 외부 입력을 읽는다"를 더한 스케줄러.
 *
 * INET 4.5.4 원본은 다음 이벤트 시각이 아직 오지 않아 기다리는 동안에만 TAP·소켓을 select로 읽는다.
 * 시뮬레이션이 벽시계보다 뒤처지면(Qtenv 일반 Run 모드의 애니메이션, 부하 폭주) 기다리는 시간이 없으므로
 * 외부 프레임을 전혀 읽지 않는다. 프레임은 커널 TAP 큐에 쌓이고, 컨테이너에는 ARP 응답이 없는 것처럼
 * 보인다(2026-11-10 live_ot에서 확인: 컨테이너가 보낸 약 200개 중 10개만 읽힘).
 *
 * 이 스케줄러는 뒤처진 동안 POLL_INTERVAL_NS(1 ms)마다 0초 select로 읽을 수 있는 프레임을 가져온다.
 * 한 번에 장치마다 최대 MAX_ROUNDS개다. 읽은 프레임은 지금 처리할 이벤트와 같은 시각에 들어가므로
 * 시간 순서(인과)는 깨지지 않는다. 뒤처지지 않은 동안의 동작은 원본과 같다.
 *
 * 사용: scheduler-class = "dtwin::DtRealTimeScheduler"
 */
class DtRealTimeScheduler : public inet::RealTimeScheduler
{
  protected:
    static constexpr int64_t POLL_INTERVAL_NS = 1000000;   // 1 ms
    static constexpr int MAX_ROUNDS = 64;

    int64_t base = 0;           // 벽시계(ns) − 시뮬레이션 시간(ns). INET baseTime과 같은 방식으로 계산한다
    int64_t lastPollNs = 0;     // 마지막으로 뒤처진 상태에서 읽기를 시도한 벽시계 시각
    uint64_t behindPolls = 0;   // 뒤처진 상태에서 읽기를 시도한 횟수(drain 호출 수)
    uint64_t behindReads = 0;   // 프레임을 하나 이상 읽은 라운드 수(drain 한 번에 최대 MAX_ROUNDS)

    void drain();

  public:
    virtual void startRun() override;
    virtual void executionResumed() override;
    virtual omnetpp::cEvent *takeNextEvent() override;
    virtual void endRun() override;
};

} // namespace dtwin

#endif
