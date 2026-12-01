/* Local cFS integration fixture, NOT a ground link or CFDP sender. */
#include "cfe.h"
#include "attack_msg.h"
#include "attack_msgids.h"
#include "to_app.h"
#include "to_cmds.h"
#include "to_msgids.h"
#include "to_msgdefs.h"
#include <stdio.h>
#include <stdlib.h>
#include <time.h>
#include <string.h>
static double tm_now(void){struct timespec t;clock_gettime(CLOCK_MONOTONIC,&t);return t.tv_sec+t.tv_nsec*1e-9;}
static int command(void *p,size_t n,unsigned mid,unsigned cc) {
    CFE_MSG_Init(p,CFE_SB_ValueToMsgId(mid),n);return CFE_MSG_SetFcnCode(p,cc);
}
void TM_DriverMain(void) {
    uint32 state=CFE_ES_RunStatus_APP_RUN;
    FILE *log=fopen("/evidence/driver.jsonl","w");
    if(!log) {CFE_ES_ExitApp(CFE_ES_RunStatus_APP_ERROR);return;}
    CFE_ES_WaitForSystemState(CFE_ES_SystemState_OPERATIONAL,10000);
    struct timespec delay={.tv_sec=6};nanosleep(&delay,NULL);
    TO_AddTblEntryCmd_t route={0};command(&route,sizeof(route),TO_APP_CMD_MID,TO_ADD_TBL_ENTRY_CC);
    route.usMsgId=CFE_SB_ValueToMsgId(ATTACK_HK_TLM_MID);route.usMsgLimit=32;route.usRouteMask=1;route.uiGroupData=33554433;route.usState=1;
    CFE_SB_TransmitMsg((CFE_MSG_Message_t*)&route,true);
    TO_EnableOutputCmd_t enable={0};command(&enable,sizeof(enable),TO_APP_CMD_MID,TO_ENABLE_OUTPUT_CC);
    strcpy(enable.cDestIp,"127.0.0.1");enable.usDestPort=20500;CFE_SB_TransmitMsg((CFE_MSG_Message_t*)&enable,true);
    unsigned burst=getenv("TM_BURST")?atoi(getenv("TM_BURST")):0;
    double begin=tm_now(),next_hk=0;int started=0,stopped=0;
    while(CFE_ES_RunLoop(&state)) {
        double now=tm_now(),elapsed=now-begin;
        if(elapsed>=10 && !started) {
            if(burst) {ATTACK_SetLoad_cmd_t c={0};command(&c,sizeof(c),ATTACK_CMD_MID,ATTACK_SET_LOAD_CC);c.IntervalTicks=10;c.Burst=burst;CFE_SB_TransmitMsg((CFE_MSG_Message_t*)&c,true);}
            fprintf(log,"{\"event\":\"attack_command_or_normal_marker\",\"monotonic_s\":%.9f,\"burst\":%u}\n",now,burst);fflush(log);started=1;
        }
        if(elapsed>=30 && !stopped) {
            ATTACK_NoArgs_cmd_t c={0};command(&c,sizeof(c),ATTACK_CMD_MID,ATTACK_STOP_LOAD_CC);CFE_SB_TransmitMsg((CFE_MSG_Message_t*)&c,true);
            fprintf(log,"{\"event\":\"end_of_exposure_cleanup\",\"monotonic_s\":%.9f}\n",now);fflush(log);stopped=1;
        }
        if(elapsed>=next_hk) {
            ATTACK_NoArgs_cmd_t c={0};command(&c,sizeof(c),ATTACK_REQ_HK_MID,ATTACK_REQ_HK_TLM);CFE_SB_TransmitMsg((CFE_MSG_Message_t*)&c,true);next_hk=elapsed+1;
        }
        if(elapsed>=40)break;
        struct timespec pause={.tv_nsec=1000000};nanosleep(&pause,NULL);
    }
    fputs("{\"event\":\"done\"}\n",log);fclose(log);
    FILE *done=fopen("/evidence/driver.done","w");if(done){fputs("done\n",done);fclose(done);}
    CFE_ES_ExitApp(state);
}
