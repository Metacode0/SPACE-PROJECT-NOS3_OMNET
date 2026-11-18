#include "DtAntennaMount.h"

#include <cmath>
#include <cstdio>

#include "inet/common/ModuleAccess.h"

#include "DisplayColors.h"
#include "PlainWords.h"
#include "OrbitMath.h"

namespace dtwin {

using namespace omnetpp;
using inet::Coord;
using inet::math::deg2rad;
using inet::math::rad2deg;

Define_Module(DtAntennaMount);

// 받침이 돌 수 있는 앙각 범위(deg). 파일 범위에 둔다: 클래스 정적 멤버면 std::min/max가 참조로 받아
// C++14 디버그 빌드에서 정의 없는 심볼이 된다
static constexpr double MIN_ELEVATION = -5.0;
static constexpr double MAX_ELEVATION = 90.0;

static Coord direction(double azimuthDeg, double elevationDeg)   // ENU 단위 벡터
{
    double az = deg2rad(azimuthDeg);
    double el = deg2rad(elevationDeg);
    return Coord(std::sin(az) * std::cos(el), std::cos(az) * std::cos(el), std::sin(el));
}

static orbit::Enu toEnu(const Coord& v)   // INET 좌표(x = 동, y = 북, z = 위) → ENU
{
    return orbit::Enu{v.x, v.y, v.z};
}

DtAntennaMount::~DtAntennaMount()
{
    cancelAndDelete(trackTimer);
}

void DtAntennaMount::initialize(int stage)
{
    inet::StationaryMobility::initialize(stage);
    if (stage == inet::INITSTAGE_LOCAL) {
        azimuth = par("initialAzimuth");
        elevation = par("initialElevationAngle");
        autoTrack = par("autoTrack");
        trackingBias = par("trackingBias");
        pointingTolerance = par("pointingTolerance");
        trackInterval = par("trackInterval");
        pointingErrorSignal = registerSignal("pointingError");
    }
    else if (stage == inet::INITSTAGE_SINGLE_MOBILITY) {
        apply();   // 기반 클래스가 이 단계에서 initialHeading 등으로 방향을 정하므로, 그 뒤에 지향각으로 덮는다
    }
    else if (stage == inet::INITSTAGE_LAST) {
        if (!par("targetMobilityModule").stdstringValue().empty())
            target = inet::getModuleFromPar<inet::IMobility>(par("targetMobilityModule"), this);
        if (autoTrack) {
            trackTimer = new cMessage("track");
            scheduleAt(simTime(), trackTimer);
        }
    }
}

void DtAntennaMount::apply()
{
    lastOrientation = inet::Quaternion::rotationFromTo(Coord::X_AXIS, direction(azimuth, elevation));
    emitMobilityStateChangedSignal();
}

void DtAntennaMount::point(double azimuthDeg, double elevationDeg)
{
    Enter_Method("point");
    azimuth = std::fmod(std::fmod(azimuthDeg, 360) + 360, 360);   // 0–360으로
    elevation = std::max(MIN_ELEVATION, std::min(MAX_ELEVATION, elevationDeg));
    apply();
    if (target)
        emit(pointingErrorSignal, pointingError());
}

double DtAntennaMount::pointingError() const
{
    if (!target)
        return NAN;
    Coord to = target->getCurrentPosition() - lastPosition;
    if (to.length() == 0)
        return NAN;
    to.normalize();
    double cosAngle = std::max(-1.0, std::min(1.0, to * direction(azimuth, elevation)));
    return rad2deg(std::acos(cosAngle));
}

void DtAntennaMount::handleSelfMessage(cMessage *msg)
{
    if (msg != trackTimer)
        throw cRuntimeError("Unknown self message");
    if (target) {
        orbit::Enu to = toEnu(target->getCurrentPosition() - lastPosition);
        // 지평선 아래에 있는 위성은 지평선(0°)까지만 따라간다
        point(orbit::azimuthDeg(to) + trackingBias, std::max(0.0, orbit::elevationDeg(to)));
    }
    scheduleAfter(trackInterval, trackTimer);
}

std::string DtAntennaMount::statusText() const
{
    // 쉬운 말: 안테나가 어느 방향·높이를 보는지, 위성과 얼마나 어긋났는지(허용치를 넘으면 빔 밖 = 교신 끊김)
    double err = pointingError();
    char buf[200];
    if (std::isnan(err))
        std::snprintf(buf, sizeof(buf), "안테나: %s쪽 %.0f° · 높이 %.0f°", compassKo(azimuth), azimuth, elevation);
    else
        std::snprintf(buf, sizeof(buf), "안테나: %s쪽 %.0f° · 높이 %.0f° · 위성과 %.1f° 어긋남%s", compassKo(azimuth), azimuth,
                      elevation, err, err > pointingTolerance ? "(빔 밖)" : "");
    return buf;
}

std::string DtAntennaMount::statusColor() const
{
    double err = pointingError();
    if (!std::isnan(err) && err > pointingTolerance)
        return COLOR_WARNING;
    return "";
}

void DtAntennaMount::refreshDisplay() const
{
    inet::StationaryMobility::refreshDisplay();
    // 방화벽을 겸하는 지상국이면 DtFirewallAcl이 이 글자를 이어 붙인다. 아니면 직접 쓴다
    if (getParentModule()->getSubmodule("acl"))
        return;
    auto& ds = getParentModule()->getDisplayString();
    ds.setTagArg("t", 0, statusText().c_str());
    std::string color = statusColor();
    if (color.empty())
        color = COLOR_OK;
    ds.setTagArg("t", 2, color.c_str());
}

} // namespace dtwin
