#ifndef DTWIN_PLAINWORDS_H
#define DTWIN_PLAINWORDS_H

// Qtenv 글자에 쓰는 쉬운 말. 웹 콘솔(console/space.py compass, console/static/sat.js)과 같은 말을 쓴다.

#include <cmath>

namespace dtwin {

// 방위각(북쪽에서 시계 방향, 도) → 여덟 방향 말
inline const char *compassKo(double azimuthDeg)
{
    static const char *names[] = {"북", "북동", "동", "남동", "남", "남서", "서", "북서"};
    double a = std::fmod(std::fmod(azimuthDeg, 360.0) + 360.0, 360.0);
    return names[static_cast<int>((a + 22.5) / 45.0) % 8];
}

} // namespace dtwin

#endif
