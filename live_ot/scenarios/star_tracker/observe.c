/* Test fixture: enable the simulated sensor once, then subscribe. Keep the original cFS packets, including source time and sequence. */
#include "cfe.h"
#include "generic_adcs_msgids.h"
#include "generic_star_tracker_msgids.h"
#include "generic_star_tracker_msg.h"
#include "generic_adcs_msg.h"
#include "generic_adcs_adac.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

void ST_ObserveMain(void)
{
    const unsigned int topics[] = {GENERIC_STAR_TRACKER_DEVICE_TLM_MID, GENERIC_ADCS_DI_MID,
                                   GENERIC_ADCS_GNC_MID, GENERIC_ADCS_AC_MID};
    CFE_SB_PipeId_t pipe;
    uint32 run = CFE_ES_RunStatus_APP_RUN;
    FILE *out = fopen("/evidence/bus.ccsds", "wb");
    if (!out || CFE_SB_CreatePipe(&pipe, 32, "ST_EVIDENCE") != CFE_SUCCESS)
        run = CFE_ES_RunStatus_APP_ERROR;
    for (size_t i = 0; run == CFE_ES_RunStatus_APP_RUN && i < sizeof(topics)/sizeof(topics[0]); i++)
        if (CFE_SB_Subscribe(CFE_SB_ValueToMsgId(topics[i]), pipe) != CFE_SUCCESS)
            run = CFE_ES_RunStatus_APP_ERROR;

    if (run == CFE_ES_RunStatus_APP_RUN) {
        CFE_MSG_CommandHeader_t enable = {0};
        if (CFE_ES_WaitForSystemState(CFE_ES_SystemState_OPERATIONAL, 10000) != CFE_SUCCESS ||
            CFE_MSG_Init(CFE_MSG_PTR(enable), CFE_SB_ValueToMsgId(GENERIC_STAR_TRACKER_CMD_MID), sizeof(enable)) != CFE_SUCCESS ||
            CFE_MSG_SetFcnCode(CFE_MSG_PTR(enable), GENERIC_STAR_TRACKER_ENABLE_CC) != CFE_SUCCESS ||
            CFE_SB_TransmitMsg(CFE_MSG_PTR(enable), true) != CFE_SUCCESS)
            run = CFE_ES_RunStatus_APP_ERROR;
    }
    const char *mode = getenv("ST_BENCH_MODE");
    if (run == CFE_ES_RunStatus_APP_RUN && mode && strcmp(mode, "inertial") == 0) {
        Generic_ADCS_Mode_cmd_t request = {0};
        if (CFE_MSG_Init(CFE_MSG_PTR(request.CmdHeader), CFE_SB_ValueToMsgId(GENERIC_ADCS_CMD_MID), sizeof(request)) != CFE_SUCCESS ||
            CFE_MSG_SetFcnCode(CFE_MSG_PTR(request.CmdHeader), GENERIC_ADCS_SET_MODE_CC) != CFE_SUCCESS)
            run = CFE_ES_RunStatus_APP_ERROR;
        request.Mode = INERTIAL_MODE;
        if (run == CFE_ES_RunStatus_APP_RUN && CFE_SB_TransmitMsg(CFE_MSG_PTR(request.CmdHeader), true) != CFE_SUCCESS)
            run = CFE_ES_RunStatus_APP_ERROR;
    }
    while (CFE_ES_RunLoop(&run)) {
        CFE_SB_Buffer_t *packet;
        CFE_MSG_Size_t size;
        if (CFE_SB_ReceiveBuffer(&packet, pipe, CFE_SB_PEND_FOREVER) != CFE_SUCCESS ||
            CFE_MSG_GetSize(&packet->Msg, &size) != CFE_SUCCESS ||
            fwrite(packet, 1, size, out) != size || fflush(out) != 0)
            run = CFE_ES_RunStatus_APP_ERROR;
    }
    if (out) fclose(out);
    CFE_ES_ExitApp(run);
}
