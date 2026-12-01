/* Separate cFS task: autonomous observation and one-shot normal-image reload.
 * Narrow trust boundary is stated in guard_observation.h. The attitude monitor
 * never uses the candidate marker, attack time, or 42 truth to raise an alarm. */
#include "guard_observation.h"
#include "guard.h"
#include "generic_adcs_msg.h"
#include "generic_adcs_msgids.h"
#include <stdio.h>
#include <time.h>
static double ag_now(void) {struct timespec t;clock_gettime(CLOCK_MONOTONIC,&t);return t.tv_sec+t.tv_nsec*1e-9;}
static int send_mode(unsigned mode) {
    Generic_ADCS_Mode_cmd_t c={0};
    CFE_MSG_Init(CFE_MSG_PTR(c.CmdHeader),CFE_SB_ValueToMsgId(GENERIC_ADCS_CMD_MID),sizeof(c));
    c.Mode=mode;
    CFE_MSG_SetFcnCode(CFE_MSG_PTR(c.CmdHeader),GENERIC_ADCS_SET_MODE_CC);
    return CFE_SB_TransmitMsg(CFE_MSG_PTR(c.CmdHeader),true);
}
static int send_target(const double q[4]) {
    Generic_ADCS_Quat_cmd_t c={0};
    CFE_MSG_Init(CFE_MSG_PTR(c.CmdHeader),CFE_SB_ValueToMsgId(GENERIC_ADCS_CMD_MID),sizeof(c));
    memcpy(c.qbn,q,sizeof(c.qbn));
    CFE_MSG_SetFcnCode(CFE_MSG_PTR(c.CmdHeader),GENERIC_ADCS_INERTIAL_QUATERNION_CC);
    return CFE_SB_TransmitMsg(CFE_MSG_PTR(c.CmdHeader),true);
}
static int send_momentum(unsigned value) {
    Generic_ADCS_MomentumManagement_cmd_t c={0};
    CFE_MSG_Init(CFE_MSG_PTR(c.CmdHeader),CFE_SB_ValueToMsgId(GENERIC_ADCS_CMD_MID),sizeof(c));
    c.MomentumManagement=value;
    CFE_MSG_SetFcnCode(CFE_MSG_PTR(c.CmdHeader),GENERIC_ADCS_SET_MOMENTUM_MANAGEMENT_CC);
    return CFE_SB_TransmitMsg(CFE_MSG_PTR(c.CmdHeader),true);
}
void ADCS_GuardMain(void) {
    uint32 state=CFE_ES_RunStatus_APP_RUN;CFE_SB_PipeId_t pipe;
    AttitudeGuard g={.threshold_deg=1,.hold_s=10,.max_gap_s=1.5};
    int enabled=0,acted=0,restored=0;double acted_at=0,target[4]={0,0,0,1};unsigned mode=0,momentum=0;
    FILE *cfg=fopen("cf/adcs_guard.cfg","r");if(cfg){if(fscanf(cfg,"%d",&enabled)!=1)enabled=0;fclose(cfg);}
    FILE *log=fopen("cf/adcs_guard.jsonl","a");
    if(!log || CFE_SB_CreatePipe(&pipe,32,"ADCS_GUARD")!=CFE_SUCCESS || CFE_SB_Subscribe(CFE_SB_ValueToMsgId(GUARD_OBSERVATION_MID),pipe)!=CFE_SUCCESS)state=CFE_ES_RunStatus_APP_ERROR;
    while(CFE_ES_RunLoop(&state)) {
        CFE_SB_Buffer_t *buf;CFE_MSG_Size_t size;
        int32 rc=CFE_SB_ReceiveBuffer(&buf,pipe,1000);
        double now=ag_now();
        if(acted && restored>=0 && restored<2 && now-acted_at>30) {
            fprintf(log,"{\"event\":\"reload_confirmation_timeout\",\"monotonic_s\":%.9f}\n",now);fflush(log);
            /* No repeated reload loop. A mission safing controller is not supplied here. */
            restored=-1;
        }
        if(rc!=CFE_SUCCESS)continue;
        if(CFE_MSG_GetSize(&buf->Msg,&size)!=CFE_SUCCESS || size!=sizeof(GuardObservation))continue;
        GuardObservation p;memcpy(&p,buf,sizeof(p));double expected[4];guard_mount(p.sensor,p.mount,expected);
        double residual=guard_angle(expected,p.estimate);int old=g.alarm;
        int alarm=guard_attitude(&g,now,residual,p.valid);
        fprintf(log,"{\"event\":\"observation\",\"monotonic_s\":%.9f,\"cycle\":%u,\"valid\":%u,\"residual_deg\":",now,p.cycle,p.valid);
        if(isfinite(residual))fprintf(log,"%.12g",residual);else fputs("null",log);
        fprintf(log,",\"alarm\":%d,\"enabled\":%d,\"mode\":%u,\"build_bias_deg\":%d}\n",g.alarm,enabled,p.mode,p.build_bias_deg);
        if(!old && g.alarm)fprintf(log,"{\"event\":\"inconsistency_alarm\",\"monotonic_s\":%.9f}\n",now);
        if(alarm && enabled && !acted) {
            CFE_ES_AppId_t app;memcpy(target,p.target,sizeof(target));mode=p.mode;momentum=p.momentum_management;
            int32 status=CFE_ES_GetAppIDByName(&app,"ADCS");
            if(status==CFE_SUCCESS)status=CFE_ES_ReloadApp(app,"/cf/adcs-trusted.so");
            fprintf(log,"{\"event\":\"reload_requested\",\"monotonic_s\":%.9f,\"status\":%d}\n",now,(int)status);
            acted=1;acted_at=now;
        }
        /* Marker only confirms the expected module after the alarm. Mapping/hash
         * evidence must independently verify the normal module during the test. */
        if(acted && restored==1 && p.build_bias_deg==0 && p.mode==mode && p.momentum_management==momentum && guard_angle(p.target,target)<1e-5) {
            fprintf(log,"{\"event\":\"normal_mode_target_confirmed\",\"monotonic_s\":%.9f}\n",now);
            restored=2;
        }
        if(acted && !restored && p.build_bias_deg==0 && now>acted_at) {
            int qstatus=send_target(target),mstatus=send_mode(mode),hstatus=send_momentum(momentum);
            fprintf(log,"{\"event\":\"normal_observed_modes_commanded\",\"monotonic_s\":%.9f,\"target_status\":%d,\"mode_status\":%d,\"momentum_status\":%d}\n",now,qstatus,mstatus,hstatus);
            restored=1;
        }
        fflush(log);
    }
    if(log)fclose(log);
    CFE_ES_ExitApp(state);
}
