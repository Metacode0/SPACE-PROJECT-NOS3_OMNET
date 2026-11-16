#ifndef DTWIN_ORBITMATH_H
#define DTWIN_ORBITMATH_H

// 원궤도 위성의 위치를 지상국 기준 동·북·위(ENU) 좌표로 계산한다.
// 같은 식을 live_ot/services/ot_sim.py(orbit_ecef·orbit_azel)가 쓴다. 두 구현은 tests/space에서 대조한다.
//
// 가정(시나리오용 단순화, 실측 궤도 아님):
// - 구형 지구(반지름 6,378,137 m), 원궤도, 섭동 없음(J2·대기 항력 없음)
// - 지구 자전은 t=0에서 관성계와 지구고정계가 일치한다고 둔다
// - 위성 위치는 시각 t(초)의 함수다. t의 기준(epoch)은 시나리오가 정한다

#include <cmath>

namespace dtwin {
namespace orbit {

constexpr double EARTH_RADIUS = 6378137.0;       // m
constexpr double EARTH_MU = 3.986004418e14;      // m^3/s^2
constexpr double EARTH_ROTATION = 7.2921159e-5;  // rad/s

struct Elements {
    double altitude = 550e3;   // m
    double inclination = 0;    // rad
    double raan = 0;           // rad, 승교점 적경
    double argLatitude0 = 0;   // rad, t=0의 위도 인수(원궤도이므로 근점 인수 + 진근점 이각)
};

struct Site {
    double latitude = 0;   // rad
    double longitude = 0;  // rad
};

struct Enu { double e = 0, n = 0, u = 0; };

inline double meanMotion(const Elements& el)
{
    double a = EARTH_RADIUS + el.altitude;
    return std::sqrt(EARTH_MU / (a * a * a));
}

// 시각 t의 위성 위치(지상국 기준 ENU, m)
inline Enu enuAt(const Elements& el, const Site& site, double t)
{
    double a = EARTH_RADIUS + el.altitude;
    double u = el.argLatitude0 + meanMotion(el) * t;
    double ci = std::cos(el.inclination), si = std::sin(el.inclination);
    double cO = std::cos(el.raan), sO = std::sin(el.raan);
    double x = a * (cO * std::cos(u) - sO * std::sin(u) * ci);
    double y = a * (sO * std::cos(u) + cO * std::sin(u) * ci);
    double z = a * std::sin(u) * si;
    double th = EARTH_ROTATION * t;   // 관성계 → 지구고정계
    double xe = x * std::cos(th) + y * std::sin(th);
    double ye = -x * std::sin(th) + y * std::cos(th);
    double cl = std::cos(site.latitude), sl = std::sin(site.latitude);
    double cL = std::cos(site.longitude), sL = std::sin(site.longitude);
    double dx = xe - EARTH_RADIUS * cl * cL;   // 지상국에서 위성으로 가는 벡터(지구고정계)
    double dy = ye - EARTH_RADIUS * cl * sL;
    double dz = z - EARTH_RADIUS * sl;
    Enu r;
    r.e = -sL * dx + cL * dy;
    r.n = -sl * cL * dx - sl * sL * dy + cl * dz;
    r.u = cl * cL * dx + cl * sL * dy + sl * dz;
    return r;
}

inline double azimuthDeg(const Enu& p)   // 북쪽에서 시계 방향, 0–360
{
    double a = std::atan2(p.e, p.n) * 180 / M_PI;
    return a < 0 ? a + 360 : a;
}

inline double elevationDeg(const Enu& p)
{
    return std::atan2(p.u, std::hypot(p.e, p.n)) * 180 / M_PI;
}

inline double range(const Enu& p) { return std::sqrt(p.e * p.e + p.n * p.n + p.u * p.u); }

} // namespace orbit
} // namespace dtwin

#endif
