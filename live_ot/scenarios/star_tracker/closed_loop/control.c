/* Desktop-only caller of the unchanged installed ADCS module. */
#include "generic_adcs_msg.h"
#include "generic_adcs_adac.h"
#include <dlfcn.h>
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

void bench_control(double half_angle, const double q[4], const double mount[4], int valid,
                   const double rate[3], double torque[3], double estimate[4],
                   double error[4], int *estimate_valid)
{
    static Generic_ADCS_AD_Tlm_Payload_t ad;
    static Generic_ADCS_GNC_Tlm_Payload_t gnc;
    static Generic_ADCS_AC_Tlm_Payload_t ac;
    static __typeof__(&Generic_ADCS_execute_attitude_determination_and_attitude_control) execute;
    if (!execute) {
        void *mod = dlopen(getenv("BENCH_MODULE"), RTLD_LAZY | RTLD_LOCAL | RTLD_DEEPBIND);
        if (!mod) { fprintf(stderr, "%s\n", dlerror()); exit(1); }
        __typeof__(&Generic_ADCS_init_attitude_determination_and_attitude_control) init =
            dlsym(mod, "Generic_ADCS_init_attitude_determination_and_attitude_control");
        execute = dlsym(mod, "Generic_ADCS_execute_attitude_determination_and_attitude_control");
        FILE *cfg = fopen(getenv("BENCH_ADAC"), "r");
        if (!cfg || !init || !execute) { fprintf(stderr, "Missing ADCS configuration or entry point\n"); exit(1); }
        init(cfg, &ad, &gnc, &ac);
        fclose(cfg);
        gnc.Mode = INERTIAL_MODE;
    }
    /* Only the desktop simulation harness supplies this ordinary pointing reference. */
    /* generic_adcs uses x,y,z,w.  Apply the optional reference step about X;
     * half_angle=0 is the same 0,0,0,1 identity commanded in science mode. */
    ac.Inertial.qbn_cmd[0] = sin(half_angle);
    ac.Inertial.qbn_cmd[1] = ac.Inertial.qbn_cmd[2] = 0;
    ac.Inertial.qbn_cmd[3] = cos(half_angle);
    Generic_ADCS_DI_Tlm_Payload_t di = {0};
    di.St.valid = valid;
    memcpy(di.St.q, q, sizeof(di.St.q));
    memcpy(di.St.qbs, mount, sizeof(di.St.qbs));
    di.Imu.valid = 1;
    memcpy(di.Imu.wbn, rate, sizeof(di.Imu.wbn));
    execute(&di, &ad, &gnc, &ac);
    memcpy(torque, gnc.Tcmd, sizeof(gnc.Tcmd));
    memcpy(estimate, gnc.qbn, sizeof(gnc.qbn));
    memcpy(error, gnc.qErr, sizeof(gnc.qErr));
    *estimate_valid = gnc.qValid;
}
