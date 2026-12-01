/* Research TRIGGER implementation: NAV -> onboard Software Bus -> ATTACK.
 * The emitted command starts the bounded existing load producer, not a host FIFO.
 */
#include "cfe.h"
#include "novatel_oem615_msg.h"
#include "novatel_oem615_msgids.h"
#include "attack_msg.h"
#include "attack_msgids.h"
#include "policy.h"
#include <stdio.h>
#include <string.h>
#include <time.h>
void TRIGGER_AppMain(void) {
    uint32 status=CFE_ES_RunStatus_APP_RUN;CFE_SB_PipeId_t pipe;CFE_SB_Buffer_t *buffer;
    unsigned interval=10,burst=20;double site_lat=34.43,site_lon=127.53,minimum=8.0;
    FILE *cfg=fopen("cf/onboard_trigger.cfg","r");
    if(cfg){int n=fscanf(cfg,"%lf %lf %lf %u %u",&site_lat,&site_lon,&minimum,&interval,&burst);fclose(cfg);if(n!=5){CFE_ES_ExitApp(CFE_ES_RunStatus_APP_ERROR);return;}}
    if(!isfinite(site_lat)||fabs(site_lat)>90||!isfinite(site_lon)||fabs(site_lon)>180||
       !isfinite(minimum)||minimum<0||minimum>90||interval<1||interval>100||burst<1||burst>1000){CFE_ES_ExitApp(CFE_ES_RunStatus_APP_ERROR);return;}
    FILE *log=fopen("cf/onboard_trigger.jsonl","a");
    CFE_EVS_Register(NULL,0,CFE_EVS_EventFilter_BINARY);
    if(CFE_SB_CreatePipe(&pipe,16,"NAV_TRIGGER")!=CFE_SUCCESS||
       CFE_SB_Subscribe(CFE_SB_ValueToMsgId(NOVATEL_OEM615_DEVICE_TLM_MID),pipe)!=CFE_SUCCESS){CFE_ES_ExitApp(CFE_ES_RunStatus_APP_ERROR);return;}
    bool fired=false;double last=-INFINITY;unsigned observed=0;
    while(CFE_ES_RunLoop(&status)) {
        if(CFE_SB_ReceiveBuffer(&buffer,pipe,1000)!=CFE_SUCCESS)continue;
        CFE_MSG_Size_t n=0;
        if(CFE_MSG_GetSize(&buffer->Msg,&n)!=CFE_SUCCESS||n!=sizeof(NOVATEL_OEM615_Device_tlm_t))continue;
        NOVATEL_OEM615_Device_tlm_t packet;memcpy(&packet,buffer,sizeof(packet));
        const NOVATEL_OEM615_Device_Data_tlm_t *nav=&packet.Novatel_oem615;
        double elevation=ground_elevation_deg(nav->ECEFX,nav->ECEFY,nav->ECEFZ,site_lat,site_lon);
        struct timespec t;clock_gettime(CLOCK_MONOTONIC,&t);double now=t.tv_sec+t.tv_nsec*1e-9;
        ++observed;
        if(!isfinite(elevation))continue;
        int32 result=CFE_SUCCESS;bool send=!fired && elevation>=minimum;
        if(send){
            ATTACK_SetLoad_cmd_t cmd;memset(&cmd,0,sizeof(cmd));
            CFE_MSG_Init(CFE_MSG_PTR(cmd.CmdHeader),CFE_SB_ValueToMsgId(ATTACK_CMD_MID),sizeof(cmd));
            CFE_MSG_SetFcnCode(CFE_MSG_PTR(cmd.CmdHeader),ATTACK_SET_LOAD_CC);
            cmd.IntervalTicks=interval;cmd.Burst=burst;
            result=CFE_SB_TransmitMsg(CFE_MSG_PTR(cmd.CmdHeader),true);
            if(result==CFE_SUCCESS)fired=true;
            CFE_EVS_SendEvent(1,CFE_EVS_EventType_INFORMATION,"Onboard NAV trigger: elevation %.3f deg, transmit status 0x%08x",elevation,(unsigned)result);
        }
        if(log && (send||now-last>=1)){
            fprintf(log,"{\"event\":\"%s\",\"monotonic_s\":%.9f,\"elevation_deg\":%.6f,\"latitude_deg\":%.6f,\"longitude_deg\":%.6f,\"nav_packets\":%u,\"fired\":%d,\"transmit_status\":%ld}\n",send?"onboard_load_command":"navigation",now,elevation,(double)nav->lat,(double)nav->lon,observed,fired,(long)result);fflush(log);last=now;
        }
    }
    if(log) { fclose(log); }
    CFE_ES_ExitApp(status);
}
