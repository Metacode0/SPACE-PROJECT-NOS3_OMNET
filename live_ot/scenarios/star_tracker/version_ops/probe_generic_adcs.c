/* Component probe for the separately built generic_adcs update image. */
#include "generic_adcs_msg.h"
#include "generic_adcs_adac.h"
#include <dlfcn.h>
#include <math.h>
#include <stdio.h>
#include <stdlib.h>

int main(int argc, char **argv)
{
    if (argc != 3)
        return 2;
    void *module = dlopen(argv[1], RTLD_LAZY | RTLD_LOCAL);
    if (!module)
    {
        fprintf(stderr, "%s\n", dlerror());
        return 2;
    }
    __typeof__(&Generic_ADCS_init_attitude_determination_and_attitude_control) init =
        dlsym(module, "Generic_ADCS_init_attitude_determination_and_attitude_control");
    __typeof__(&Generic_ADCS_execute_attitude_determination_and_attitude_control) execute =
        dlsym(module, "Generic_ADCS_execute_attitude_determination_and_attitude_control");
    FILE *cfg = fopen(argv[2], "r");
    if (!init || !execute || !cfg)
        return 2;

    Generic_ADCS_DI_Tlm_Payload_t di = {0};
    Generic_ADCS_AD_Tlm_Payload_t ad = {0};
    Generic_ADCS_GNC_Tlm_Payload_t gnc = {0};
    Generic_ADCS_AC_Tlm_Payload_t ac = {0};
    init(cfg, &ad, &gnc, &ac);
    fclose(cfg);
    di.St.valid = 1;
    di.St.q[3] = 1.0;
    di.St.qbs[3] = 1.0;
    execute(&di, &ad, &gnc, &ac);

    const double want_z = sin(15.0 * M_PI / 180.0);
    const double want_w = cos(15.0 * M_PI / 180.0);
    printf("qbn_xyzw=%.12f,%.12f,%.12f,%.12f valid=%d\n",
           gnc.qbn[0], gnc.qbn[1], gnc.qbn[2], gnc.qbn[3], gnc.qValid);
    return gnc.qValid && fabs(gnc.qbn[0]) < 1e-12 && fabs(gnc.qbn[1]) < 1e-12 &&
                   fabs(fabs(gnc.qbn[2]) - want_z) < 1e-9 && fabs(fabs(gnc.qbn[3]) - want_w) < 1e-9
               ? 0
               : 1;
}
