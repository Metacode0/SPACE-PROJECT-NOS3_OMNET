#include "messages.h"
#include <stdio.h>

/* Pure test-message codec used both by DT and the running cFS app. */
int SelftestMakeReply(const uint8 *request, size_t length, uint8 *response)
{
    if (length != SELFTEST_TOKEN_SIZE || memcmp(request, "STQ1", 4)) return 0;
    memcpy(response, request, SELFTEST_TOKEN_SIZE);
    memcpy(response, "STR1", 4);
    return 1;
}

void SelftestMain(void)
{
    CFE_SB_PipeId_t pipe;
    uint32 state = CFE_ES_RunStatus_APP_RUN;
    if (CFE_SB_CreatePipe(&pipe, 4, "SELFTEST_REQ") != CFE_SUCCESS ||
        CFE_SB_Subscribe(CFE_SB_ValueToMsgId(SELFTEST_REQUEST), pipe) != CFE_SUCCESS)
        state = CFE_ES_RunStatus_APP_ERROR;

    if (state == CFE_ES_RunStatus_APP_RUN) {
        FILE *ready = fopen("/evidence/app.ready", "w");
        if (!ready) state = CFE_ES_RunStatus_APP_ERROR;
        else { fputs("subscribed\n", ready); fclose(ready); }
    }
    while (CFE_ES_RunLoop(&state)) {
        CFE_SB_Buffer_t *buf;
        CFE_MSG_Size_t size;
        if (CFE_SB_ReceiveBuffer(&buf, pipe, CFE_SB_PEND_FOREVER) != CFE_SUCCESS ||
            CFE_MSG_GetSize(&buf->Msg, &size) != CFE_SUCCESS) {
            state = CFE_ES_RunStatus_APP_ERROR;
            break;
        }
        const SelftestRequest *req = (const SelftestRequest *)buf;
        if (size != sizeof(*req)) continue;

        SelftestReport report = {0};
        if (CFE_MSG_Init(CFE_MSG_PTR(report.header), CFE_SB_ValueToMsgId(SELFTEST_REPORT), sizeof(report)) != CFE_SUCCESS) {
            state = CFE_ES_RunStatus_APP_ERROR;
            break;
        }
        if (!SelftestMakeReply(req->token, sizeof(req->token), report.token)) continue;
        CFE_SB_TimeStampMsg(CFE_MSG_PTR(report.header));
        if (CFE_SB_TransmitMsg(CFE_MSG_PTR(report.header), true) != CFE_SUCCESS) {
            state = CFE_ES_RunStatus_APP_ERROR;
            break;
        }
        FILE *handled = fopen("/evidence/app-handled.bin", "ab");
        if (!handled) { state = CFE_ES_RunStatus_APP_ERROR; break; }
        if (fwrite(req->token, 1, sizeof(req->token), handled) != sizeof(req->token))
            state = CFE_ES_RunStatus_APP_ERROR;
        fclose(handled);
    }
    CFE_ES_ExitApp(state);
}
