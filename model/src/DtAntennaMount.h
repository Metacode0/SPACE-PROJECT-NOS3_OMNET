#ifndef DTWIN_DTANTENNAMOUNT_H
#define DTWIN_DTANTENNAMOUNT_H

#include "inet/mobility/static/StationaryMobility.h"

#include "DtStatusSource.h"

namespace dtwin {

/**
 * 지상국 안테나 받침(마운트). 위치는 고정이고, 방향(방위·앙각)은 명령으로 바뀐다.
 * 이 모듈의 방향이 파라볼라 안테나의 보어사이트(+X축)가 된다(INET AntennaBase가 mobilityModule로 읽는다).
 *
 * 방향을 정하는 길
 * - point(az, el): 안테나 제어기(ACU) 컨테이너가 보낸 지향 명령(DtAntennaControlApp이 부른다)
 * - autoTrack = true: 목표 위성 위치를 보고 trackInterval마다 스스로 지향(시험용 이상 추적). trackingBias로 오차를 넣는다
 *
 * Qtenv: 노드 글자에 지향각과 위성 방향과의 오차를 보인다. 오차가 pointingTolerance보다 크면 빨간 글씨.
 */
class DtAntennaMount : public inet::StationaryMobility, public DtStatusSource
{
  protected:

    double azimuth = 0;              // deg, 북쪽에서 시계 방향
    double elevation = 90;           // deg
    bool autoTrack = false;
    double trackingBias = 0;         // deg, 방위에 더한다
    double pointingTolerance = 3;    // deg
    omnetpp::simtime_t trackInterval;
    omnetpp::cMessage *trackTimer = nullptr;
    inet::IMobility *target = nullptr;
    omnetpp::simsignal_t pointingErrorSignal;

    virtual int numInitStages() const override { return inet::NUM_INIT_STAGES; }
    virtual void initialize(int stage) override;
    virtual void handleSelfMessage(omnetpp::cMessage *msg) override;
    virtual void refreshDisplay() const override;
    void apply();

  public:
    virtual ~DtAntennaMount();
    void point(double azimuthDeg, double elevationDeg);
    /** 위성 방향과 보어사이트 사이 각(deg). 목표가 없으면 NaN */
    double pointingError() const;
    virtual std::string statusText() const override;
    virtual std::string statusColor() const override;
};

} // namespace dtwin

#endif
