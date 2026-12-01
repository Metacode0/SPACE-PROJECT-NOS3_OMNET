/* Exercise the installed NOS3 flight module's public AD/AC routine on a host.
 * Inputs: validity, four sensor components, four mounting components (xyzw).
 * Passive mode isolates attitude determination from the actuator command path. */
#include "generic_adcs_msg.h"
#include "generic_adcs_adac.h"
#include <dlfcn.h>
#include <stdio.h>
#include <string.h>

int main(int argc, char **argv)
{
    if (argc != 2) return 2;
    void *module = dlopen(argv[1], RTLD_LAZY | RTLD_LOCAL);
    if (!module) { fprintf(stderr, "%s\n", dlerror()); return 1; }
    __typeof__(&Generic_ADCS_execute_attitude_determination_and_attitude_control) execute =
        dlsym(module, "Generic_ADCS_execute_attitude_determination_and_attitude_control");
    if (!execute) { fprintf(stderr, "%s\n", dlerror()); return 1; }

    unsigned int valid;
    double q[4], mount[4];
    int n;
    while ((n = scanf("%u %lf %lf %lf %lf %lf %lf %lf %lf", &valid,
                      &q[0], &q[1], &q[2], &q[3], &mount[0], &mount[1], &mount[2], &mount[3])) == 9) {
        Generic_ADCS_DI_Tlm_Payload_t di = {0};
        Generic_ADCS_AD_Tlm_Payload_t ad = {0};
        Generic_ADCS_GNC_Tlm_Payload_t gnc = {0};
        Generic_ADCS_AC_Tlm_Payload_t ac = {0};
        di.St.valid = valid;
        memcpy(di.St.q, q, sizeof(q));
        memcpy(di.St.qbs, mount, sizeof(mount));
        execute(&di, &ad, &gnc, &ac);
        printf("%u %.17g %.17g %.17g %.17g\n", gnc.qValid, gnc.qbn[0], gnc.qbn[1], gnc.qbn[2], gnc.qbn[3]);
    }
    return n == EOF && !ferror(stdin) ? 0 : 1;
}
