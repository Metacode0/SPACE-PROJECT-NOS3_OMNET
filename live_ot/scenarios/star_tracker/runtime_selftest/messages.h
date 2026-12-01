#ifndef S3_SELFTEST_MESSAGES_H
#define S3_SELFTEST_MESSAGES_H

#include "cfe.h"
#include <string.h>

/* Private test topics. The fixture carries only a fixed marker and opaque run ID. */
#define SELFTEST_REQUEST 0x19FE
#define SELFTEST_REPORT  0x09FE
enum { SELFTEST_TOKEN_SIZE = 20 };
typedef struct {
    CFE_MSG_CommandHeader_t header;
    uint8 token[SELFTEST_TOKEN_SIZE];
} SelftestRequest;

typedef struct {
    CFE_MSG_TelemetryHeader_t header;
    uint8 token[SELFTEST_TOKEN_SIZE];
} SelftestReport;

#endif
