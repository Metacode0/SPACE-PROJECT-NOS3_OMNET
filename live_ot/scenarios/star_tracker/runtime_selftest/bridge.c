/* Local test transport. Only a self-test marker crosses the simulator boundary. */
#include "messages.h"
#include <errno.h>
#include <stdio.h>

void SelftestLinkMain(void)
{
    uint32 state = CFE_ES_RunStatus_APP_RUN;
    CFE_SB_PipeId_t pipe;
    if (CFE_SB_CreatePipe(&pipe, 4, "SELFTEST_TM") != CFE_SUCCESS ||
        CFE_SB_Subscribe(CFE_SB_ValueToMsgId(SELFTEST_REPORT), pipe) != CFE_SUCCESS ||
        CFE_ES_WaitForSystemState(CFE_ES_SystemState_OPERATIONAL, 10000) != CFE_SUCCESS)
        state = CFE_ES_RunStatus_APP_ERROR;
    int handled = 0;
    while (CFE_ES_RunLoop(&state)) {
        OS_TaskDelay(25);
        if (handled) continue;
        FILE *input = fopen("/evidence/obc-request.bin", "rb");
        if (!input) {
            if (errno != ENOENT) state = CFE_ES_RunStatus_APP_ERROR;
            continue;
        }
        SelftestRequest req = {0};
        if (CFE_MSG_Init(CFE_MSG_PTR(req.header), CFE_SB_ValueToMsgId(SELFTEST_REQUEST), sizeof(req)) != CFE_SUCCESS) {
            fclose(input);
            state = CFE_ES_RunStatus_APP_ERROR;
            break;
        }
        size_t bytes = fread(req.token, 1, sizeof(req.token), input);
        int trailing = fgetc(input);
        fclose(input);
        if (bytes != sizeof(req.token) || trailing != EOF || memcmp(req.token, "STQ1", 4) ||
            CFE_SB_TransmitMsg(CFE_MSG_PTR(req.header), true) != CFE_SUCCESS) {
            state = CFE_ES_RunStatus_APP_ERROR;
            break;
        }
        CFE_SB_Buffer_t *buf;
        CFE_MSG_Size_t size;
        if (CFE_SB_ReceiveBuffer(&buf, pipe, 5000) != CFE_SUCCESS ||
            CFE_MSG_GetSize(&buf->Msg, &size) != CFE_SUCCESS || size != sizeof(SelftestReport)) {
            state = CFE_ES_RunStatus_APP_ERROR;
            break;
        }
        const SelftestReport *reply = (const SelftestReport *)buf;
        if (memcmp(reply->token, "STR1", 4) || memcmp(reply->token+4, req.token+4, sizeof(req.token)-4)) {
            state = CFE_ES_RunStatus_APP_ERROR;
            break;
        }
        FILE *out = fopen("/evidence/cfs-report.tmp", "wb");
        if (!out) { state = CFE_ES_RunStatus_APP_ERROR; break; }
        int ok = fwrite(buf, 1, size, out) == size;
        if (fclose(out) != 0 || !ok || rename("/evidence/cfs-report.tmp", "/evidence/cfs-report.ccsds"))
            state = CFE_ES_RunStatus_APP_ERROR;
        handled = 1;
    }
    CFE_ES_ExitApp(state);
}
