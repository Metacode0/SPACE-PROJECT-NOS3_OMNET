/* Trusted instrumentation boundary, not cryptographic source authentication.
 * Only adac.c algorithm mutation is covered; fabricated observation packets or
 * compromise of the producer wrapper / supervisor are outside this experiment. */
#ifndef GUARD_OBSERVATION_H
#define GUARD_OBSERVATION_H
#include "cfe.h"
#define GUARD_OBSERVATION_MID 0x09E0
typedef struct {
    CFE_MSG_TelemetryHeader_t header;
    uint32 cycle;
    uint32 valid;
    double sensor[4], mount[4], estimate[4], target[4];
    uint32 mode;
    uint32 momentum_management;
    int32 build_bias_deg;
} GuardObservation;
#endif
