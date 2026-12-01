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
#include <time.h>
#include "mgr_msg.h"
#include "mgr_msgids.h"
#include "sc_msg.h"
#include "sc_msgids.h"
#include "sc_msgdefs.h"

static double mono(void){struct timespec t;clock_gettime(CLOCK_MONOTONIC,&t);return t.tv_sec+t.tv_nsec*1e-9;}
static int mgr_command(unsigned code,unsigned value){MGR_U8_cmd_t c={0};CFE_MSG_Init(CFE_MSG_PTR(c.CmdHeader),CFE_SB_ValueToMsgId(MGR_CMD_MID),sizeof(c));CFE_MSG_SetFcnCode(CFE_MSG_PTR(c.CmdHeader),code);c.U8=value;return CFE_SB_TransmitMsg(CFE_MSG_PTR(c.CmdHeader),true);}
void ST_ObserveMain(void)
{
    const unsigned int topics[] = {GENERIC_STAR_TRACKER_DEVICE_TLM_MID, GENERIC_ADCS_DI_MID,
                                   GENERIC_ADCS_GNC_MID, GENERIC_ADCS_AC_MID, SC_HK_TLM_MID};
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
    Generic_ADCS_Quat_cmd_t target={0};CFE_MSG_Init(CFE_MSG_PTR(target.CmdHeader),CFE_SB_ValueToMsgId(GENERIC_ADCS_CMD_MID),sizeof(target));CFE_MSG_SetFcnCode(CFE_MSG_PTR(target.CmdHeader),GENERIC_ADCS_INERTIAL_QUATERNION_CC);target.qbn[3]=1;CFE_SB_TransmitMsg(CFE_MSG_PTR(target.CmdHeader),true);
    FILE *events=fopen("/evidence/mission_commands.jsonl","w");
    double begin=mono();int activated=0,conditioned=0;
    if(events){fprintf(events,"{\"event\":\"baseline_commands_sent\",\"monotonic_s\":%.9f}\n",begin);fflush(events);}
    while (CFE_ES_RunLoop(&run)) {
        if(!conditioned&&mono()-begin>=25){
            Generic_ADCS_Mode_cmd_t m={0};CFE_MSG_Init(CFE_MSG_PTR(m.CmdHeader),CFE_SB_ValueToMsgId(GENERIC_ADCS_CMD_MID),sizeof(m));CFE_MSG_SetFcnCode(CFE_MSG_PTR(m.CmdHeader),GENERIC_ADCS_SET_MODE_CC);m.Mode=INERTIAL_MODE;CFE_SB_TransmitMsg(CFE_MSG_PTR(m.CmdHeader),true);
            CFE_SB_TransmitMsg(CFE_MSG_PTR(target.CmdHeader),true);
            CFE_MSG_CommandHeader_t st={0};CFE_MSG_Init(CFE_MSG_PTR(st),CFE_SB_ValueToMsgId(GENERIC_STAR_TRACKER_CMD_MID),sizeof(st));CFE_MSG_SetFcnCode(CFE_MSG_PTR(st),GENERIC_STAR_TRACKER_ENABLE_CC);CFE_SB_TransmitMsg(CFE_MSG_PTR(st),true);
            if(events){fprintf(events,"{\"event\":\"baseline_inertial_preconditioning\",\"monotonic_s\":%.9f}\n",mono());fflush(events);}conditioned=1;
        }
        if(!activated&&mono()-begin>=120){
            int conus=mgr_command(MGR_SET_CONUS_CC,1),science=mgr_command(MGR_SET_MODE_CC,3);
            SC_RtsCmd_t c={0};CFE_MSG_Init(CFE_MSG_PTR(c.CmdHeader),CFE_SB_ValueToMsgId(SC_CMD_MID),sizeof(c));CFE_MSG_SetFcnCode(CFE_MSG_PTR(c.CmdHeader),SC_ENABLE_RTS_CC);c.RtsId=31;int enabled=CFE_SB_TransmitMsg(CFE_MSG_PTR(c.CmdHeader),true);
            CFE_MSG_SetFcnCode(CFE_MSG_PTR(c.CmdHeader),SC_START_RTS_CC);int started=CFE_SB_TransmitMsg(CFE_MSG_PTR(c.CmdHeader),true);
            if(events){fprintf(events,"{\"event\":\"science_rts31_requested\",\"monotonic_s\":%.9f,\"conus_rc\":%d,\"science_rc\":%d,\"enable_rc\":%d,\"start_rc\":%d}\n",mono(),conus,science,enabled,started);fflush(events);}
            activated=1;
        }
        CFE_SB_Buffer_t *packet;
        CFE_MSG_Size_t size;
        if (CFE_SB_ReceiveBuffer(&packet, pipe, CFE_SB_PEND_FOREVER) != CFE_SUCCESS ||
            CFE_MSG_GetSize(&packet->Msg, &size) != CFE_SUCCESS ||
            fwrite(packet, 1, size, out) != size || fflush(out) != 0)
            run = CFE_ES_RunStatus_APP_ERROR;
        else if(size==sizeof(SC_HkTlm_t)) {
            CFE_SB_MsgId_t mid;CFE_MSG_GetMsgId(&packet->Msg,&mid);
            if(CFE_SB_MsgIdToValue(mid)==SC_HK_TLM_MID && events){
                SC_HkTlm_t hk;memcpy(&hk,packet,sizeof(hk));
                fprintf(events,"{\"event\":\"sc_housekeeping\",\"monotonic_s\":%.9f,\"rts31_executing\":%u,\"rts_start_count\":%u,\"rts_start_errors\":%u,\"rts_command_errors\":%u}\n",mono(),(hk.RtsExecutingStatus[1]>>14)&1,hk.RtsActiveCtr,hk.RtsActiveErrCtr,hk.RtsCmdErrCtr);fflush(events);
            }
        }
    }
    if(events)fclose(events);
    if (out) fclose(out);
    CFE_ES_ExitApp(run);
}
