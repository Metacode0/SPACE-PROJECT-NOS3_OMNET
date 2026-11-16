/* 42(NOS3의 궤도·자세 동역학)과 똑같은 식으로 지구 고정 좌표계(W) ↔ 관성 좌표계(N, J2000) 회전을 낸다.
 *   CWN = Rz(2π·GMST(UTC 율리우스일)) · C_TETE_J2000   (42 Source/42ephem.c, Kit/Source/envkit.c HiFiEarthPrecNute)
 * 우리 궤도 모델(OrbitMath.h, ot_sim.py)은 지구 고정 좌표로 정의돼 있어, 42에 넘길 관성 초기 상태를 만들 때 쓴다.
 * 세차·장동을 빼면(2000년 이후 약 0.36°) 42와 우리 위성 위치가 40 km쯤 어긋난다.
 *
 * 빌드: NOS3의 42 Kit 소스로 컴파일한다(live_ot/nos3/nos3.sh가 처음 쓸 때 runtime/nos3/cwn42로 만든다).
 * 사용: cwn42 <UTC 율리우스일> [...]  → 날짜마다 한 줄: GMST(회전수) CWN[0][0] … CWN[2][2]
 */
#include <stdio.h>
#include <stdlib.h>

#include "envkit.h"
#include "mathkit.h"
#include "timekit.h"

static const double TWO_PI = 6.28318530717958647692;

int main(int argc, char **argv)
{
    double ZAxis[3] = {0.0, 0.0, 1.0};
    for (int arg = 1; arg < argc; arg++) {
        double JD = atof(argv[arg]);
        double C_TEME_TETE[3][3], C_TETE_J2000[3][3], C_W_TETE[3][3], CWN[3][3];  /* C_TEME_TETE는 쓰지 않는다 */
        double GMST = JD2GMST(JD);
        HiFiEarthPrecNute(JD, C_TEME_TETE, C_TETE_J2000);
        SimpRot(ZAxis, TWO_PI * GMST, C_W_TETE);
        MxM(C_W_TETE, C_TETE_J2000, CWN);
        printf("%.17g", GMST);
        for (int i = 0; i < 3; i++)
            for (int j = 0; j < 3; j++)
                printf(" %.17g", CWN[i][j]);
        printf("\n");
    }
    return 0;
}
