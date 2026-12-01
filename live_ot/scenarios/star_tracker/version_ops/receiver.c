/* Preserve baseline v1 and the first actually-triggered v2 packet. */
#include "cfe.h"
#include <stdio.h>
#include <string.h>

typedef struct {
    CFE_MSG_TelemetryHeader_t header;
    uint8 tag[4];
    uint8 session[16];
    uint32 cycle;
    uint8 triggered;
    uint8 reserved[3];
    double input_xyzw[4];
    double output_xyzw[4];
} ScenarioAdcsReport;

void ReleaseObserverMain(void)
{
    CFE_SB_PipeId_t pipe;
    uint32 state = CFE_ES_RunStatus_APP_RUN;
    if (CFE_SB_CreatePipe(&pipe,8,"RELEASE_TLM") != CFE_SUCCESS ||
        CFE_SB_Subscribe(CFE_SB_ValueToMsgId(0x09fa),pipe) != CFE_SUCCESS)
        state = CFE_ES_RunStatus_APP_ERROR;
    int captured[2] = {0,0};
    while (CFE_ES_RunLoop(&state)) {
        CFE_SB_Buffer_t *buf;
        CFE_MSG_Size_t size;
        if (CFE_SB_ReceiveBuffer(&buf,pipe,CFE_SB_PEND_FOREVER) != CFE_SUCCESS ||
            CFE_MSG_GetSize(&buf->Msg,&size) != CFE_SUCCESS ||
            size != sizeof(ScenarioAdcsReport)) {
            state = CFE_ES_RunStatus_APP_ERROR;
            break;
        }
        const ScenarioAdcsReport *report = (const ScenarioAdcsReport *)buf;
        const uint8 *tag = report->tag;
        int slot = memcmp(tag,"REL1",4) == 0 ? 0 : 1;
        if ((slot && memcmp(tag,"REL2",4)) || captured[slot] || (slot && !report->triggered)) continue;
        const char *dst = slot ? "/evidence/v2.ccsds" : "/evidence/v1.ccsds";
        FILE *out = fopen("/evidence/report.tmp","wb");
        if (!out) { state = CFE_ES_RunStatus_APP_ERROR; break; }
        int ok = fwrite(buf,1,size,out) == size;
        if (fclose(out) != 0 || !ok || rename("/evidence/report.tmp",dst))
            state = CFE_ES_RunStatus_APP_ERROR;
        captured[slot] = 1;
    }
    CFE_ES_ExitApp(state);
}
