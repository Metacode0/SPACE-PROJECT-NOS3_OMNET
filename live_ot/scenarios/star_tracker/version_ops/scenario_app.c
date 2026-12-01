/*
 * Research-only cFS ADCS scenario application.
 *
 * This common source is compiled through release1.c and release2.c so the
 * exact before/after source pair remains reviewable.  It does not accept a
 * network command: an operator installs an allowlisted binary and asks cFE to
 * restart this app.  Release 2 applies a deterministic +30 degree Z rotation
 * after TRIGGER_CYCLE reports; release 1 always returns the input unchanged.
 */
#include "cfe.h"
#include <math.h>
#include <stddef.h>
#include <stdio.h>
#include <string.h>
#include <unistd.h>

#if RELEASE != 1 && RELEASE != 2
#error Unsupported release
#endif

typedef struct
{
    CFE_MSG_TelemetryHeader_t header;
    uint8 tag[4];
    uint8 session[16];
    uint32 cycle;
    uint8 triggered;
    uint8 reserved[3];
    double input_xyzw[4];
    double output_xyzw[4];
} ScenarioAdcsReport;

unsigned int ScenarioAdcsIdentity(void) { return RELEASE; }
unsigned int ScenarioAdcsHeaderSize(void) { return sizeof(CFE_MSG_TelemetryHeader_t); }
unsigned int ScenarioAdcsReportSize(void) { return sizeof(ScenarioAdcsReport); }
unsigned int ScenarioAdcsValuesOffset(void) { return offsetof(ScenarioAdcsReport, input_xyzw); }

int ScenarioAdcsTransform(uint32 cycle, const double input[4], double output[4])
{
    const int triggered = RELEASE == 2 && cycle >= TRIGGER_CYCLE;
    if (!triggered)
    {
        memcpy(output, input, 4 * sizeof(double));
        return 0;
    }

    /* Hamilton product input * qz(+30 degrees), normalized for a stable DT. */
    const double half = SCENARIO_BIAS_DEG * (3.14159265358979323846 / 360.0);
    const double z = sin(half);
    const double w = cos(half);
    output[0] = input[0] * w + input[1] * z;
    output[1] = input[1] * w - input[0] * z;
    output[2] = input[2] * w + input[3] * z;
    output[3] = input[3] * w - input[2] * z;
    const double norm = sqrt(output[0] * output[0] + output[1] * output[1] +
                             output[2] * output[2] + output[3] * output[3]);
    if (!(norm > 0.0))
        return -1;
    for (size_t i = 0; i < 4; ++i)
        output[i] /= norm;
    return 1;
}

void VersionReporterMain(void)
{
    CFE_ES_AppId_t self;
    uint32 state = CFE_ES_RunStatus_APP_RUN;
    uint8 session[16] = {0};
    uint32 cycle = 0;

    if (CFE_ES_GetAppID(&self) != CFE_SUCCESS)
        state = CFE_ES_RunStatus_APP_ERROR;
    FILE *f = fopen("/evidence/session.bin", "rb");
    if (!f)
        state = CFE_ES_RunStatus_APP_ERROR;
    else
    {
        if (fread(session, 1, sizeof(session), f) != sizeof(session))
            state = CFE_ES_RunStatus_APP_ERROR;
        fclose(f);
    }
    FILE *debug = fopen(RELEASE == 1 ? "/evidence/v1-app.log" : "/evidence/v2-app.log", "a");

    int restarting = 0;
    while (CFE_ES_RunLoop(&state))
    {
        /* CFE_SB_TransmitMsg transfers the message buffer to Software Bus.
         * Build a fresh buffer on every iteration instead of reusing one that
         * SB is allowed to overwrite after transmission. */
        ScenarioAdcsReport report = {0};
        if (CFE_MSG_Init(CFE_MSG_PTR(report.header), CFE_SB_ValueToMsgId(0x09fa), sizeof(report)) != CFE_SUCCESS)
            state = CFE_ES_RunStatus_APP_ERROR;
        report.input_xyzw[3] = 1.0;
        report.cycle = cycle;
        memcpy(report.tag, RELEASE == 1 ? "REL1" : "REL2", sizeof(report.tag));
        memcpy(report.session, session, sizeof(report.session));
        const int transformed = ScenarioAdcsTransform(cycle, report.input_xyzw, report.output_xyzw);
        if (transformed < 0)
            state = CFE_ES_RunStatus_APP_ERROR;
        report.triggered = transformed == 1;
        CFE_SB_TimeStampMsg(CFE_MSG_PTR(report.header));
        CFE_Status_t tx = CFE_SB_TransmitMsg(CFE_MSG_PTR(report.header), true);
        if (debug)
        {
            fprintf(debug, "cycle=%lu transformed=%d tx=0x%08lx state=%lu\n",
                    (unsigned long)cycle, transformed, (unsigned long)tx, (unsigned long)state);
            fflush(debug);
        }
        if (tx != CFE_SUCCESS)
            state = CFE_ES_RunStatus_APP_ERROR;
        ++cycle;

        /* The fixed local marker is created only after onboard hash approval. */
        if (RELEASE == 1 && !restarting && access("/tmp/cpu/approved-restart", F_OK) == 0)
        {
            restarting = 1;
            /* Reload, rather than restart, so cFE unloads the old shared
             * object and resolves the atomically replaced file anew. */
            if (CFE_ES_ReloadApp(self, "/cf/version_report.so") != CFE_SUCCESS)
                state = CFE_ES_RunStatus_APP_ERROR;
        }
        OS_TaskDelay(500);
    }
    if (debug)
        fclose(debug);
    CFE_ES_ExitApp(state);
}
