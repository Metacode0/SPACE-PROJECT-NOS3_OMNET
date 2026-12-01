/* Controlled input integration test only: not real orbit or uplink evidence. */
#include "cfe.h"
#include "novatel_oem615_msg.h"
#include "novatel_oem615_msgids.h"
#include "generic_adcs_msg.h"
#include "generic_adcs_msgids.h"
#include "generic_adcs_adac.h"
#include "generic_star_tracker_msg.h"
#include "generic_star_tracker_msgids.h"
#include "/home/nos3/nos3/components/mgr/fsw/cfs/src/mgr_msg.h"
#include "/home/nos3/nos3/components/mgr/fsw/cfs/platform_inc/mgr_msgids.h"
#include "/defense/guard_observation.h"
#include "/defense/guard.h"
#include <stdio.h>
#include <string.h>
#include <time.h>
#include <stdlib.h>
static double now(void){struct timespec t;clock_gettime(CLOCK_MONOTONIC,&t);return t.tv_sec+t.tv_nsec*1e-9;}
static void fixture_send(void *p){CFE_SB_TransmitMsg(p,true);}
void GateFixtureMain(void) {
 uint32 state=CFE_ES_RunStatus_APP_RUN;CFE_SB_PipeId_t pipe;CFE_SB_Buffer_t *buffer;
 FILE *log=fopen("/evidence/fixture.jsonl","w");
 CFE_SB_CreatePipe(&pipe,32,"GATE_TEST");CFE_SB_Subscribe(CFE_SB_ValueToMsgId(GUARD_OBSERVATION_MID),pipe);
 CFE_ES_WaitForSystemState(CFE_ES_SystemState_OPERATIONAL,10000);
 struct timespec startup={.tv_sec=3};nanosleep(&startup,NULL);
 Generic_ADCS_Mode_cmd_t mode;memset(&mode,0,sizeof(mode));
 CFE_MSG_Init(CFE_MSG_PTR(mode.CmdHeader),CFE_SB_ValueToMsgId(GENERIC_ADCS_CMD_MID),sizeof(mode));
 CFE_MSG_SetFcnCode(CFE_MSG_PTR(mode.CmdHeader),GENERIC_ADCS_SET_MODE_CC);mode.Mode=INERTIAL_MODE;fixture_send(&mode);
 int comparison=getenv("ADCS_COMPARISON")!=NULL;
 double start=now();fprintf(log,"{\"event\":\"start\",\"monotonic_s\":%.9f}\n",start);
 while(CFE_ES_RunLoop(&state)){
  double t=now()-start;if(t>=(comparison?45:48))break;
  if(comparison||t<12||t>=43){
   MGR_Hk_tlm_t mgr;memset(&mgr,0,sizeof(mgr));CFE_MSG_Init(CFE_MSG_PTR(mgr.TlmHeader),CFE_SB_ValueToMsgId(MGR_HK_TLM_MID),sizeof(mgr));
   mgr.SpacecraftMode=(t<3||(!comparison&&t>=43))?1:3;mgr.ScienceStatus=(t<6||(!comparison&&t>=43))?1:3;mgr.ConusConfig=1;fixture_send(&mgr);
  }
  GENERIC_STAR_TRACKER_Device_tlm_t st;memset(&st,0,sizeof(st));CFE_MSG_Init(CFE_MSG_PTR(st.TlmHeader),CFE_SB_ValueToMsgId(GENERIC_STAR_TRACKER_DEVICE_TLM_MID),sizeof(st));
  st.Generic_star_tracker.Q3=1;st.Generic_star_tracker.IsValid=1;fixture_send(&st);
  NOVATEL_OEM615_Device_tlm_t nav;memset(&nav,0,sizeof(nav));CFE_MSG_Init(CFE_MSG_PTR(nav.TlmHeader),CFE_SB_ValueToMsgId(NOVATEL_OEM615_DEVICE_TLM_MID),sizeof(nav));
  double rad=3.141592653589793/180,sign=(t>=9&&t<19)?1:-1;
  nav.Novatel_oem615.ECEFX=sign*6921000*cos(34.43*rad)*cos(127.53*rad);
  nav.Novatel_oem615.ECEFY=sign*6921000*cos(34.43*rad)*sin(127.53*rad);
  nav.Novatel_oem615.ECEFZ=sign*6921000*sin(34.43*rad);
  nav.Novatel_oem615.lat=34.43;nav.Novatel_oem615.lon=127.53;fixture_send(&nav);
  CFE_MSG_CommandHeader_t tick;CFE_MSG_Init(CFE_MSG_PTR(tick),CFE_SB_ValueToMsgId(GENERIC_ADCS_ADAC_UPDATE_MID),sizeof(tick));fixture_send(&tick);
  while(CFE_SB_ReceiveBuffer(&buffer,pipe,CFE_SB_POLL)==CFE_SUCCESS){
   GuardObservation o;memcpy(&o,buffer,sizeof(o));double expected[4];guard_mount(o.sensor,o.mount,expected);
   double residual=guard_angle(expected,o.estimate);
   fprintf(log,"{\"event\":\"observation\",\"elapsed_s\":%.6f,\"valid\":%u,\"residual_deg\":",t,o.valid);
   if(isfinite(residual))fprintf(log,"%.9f",residual);else fputs("null",log);
   fputs("}\n",log);
  }
  fflush(log);struct timespec pause={.tv_nsec=100000000};nanosleep(&pause,NULL);
 }
 fclose(log);FILE *done=fopen("/evidence/done","w");if(done){fputs("done",done);fclose(done);}CFE_ES_ExitApp(state);
}
