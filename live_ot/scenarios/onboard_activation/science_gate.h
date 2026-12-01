#ifndef SCIENCE_GATE_H
#define SCIENCE_GATE_H
#include "policy.h"
#include "/home/nos3/nos3/components/mgr/fsw/cfs/src/mgr_msg.h"
#include "/home/nos3/nos3/components/mgr/fsw/cfs/platform_inc/mgr_msgids.h"
#include <time.h>
#include <stdio.h>
#include <string.h>
extern int ResearchScienceBiasActive;
static unsigned gate_mode,gate_status,gate_region;
static double gate_seen=-1;
static FILE *gate_log;
static double gate_now(void) {struct timespec t;clock_gettime(CLOCK_MONOTONIC,&t);return t.tv_sec+t.tv_nsec*1e-9;}
static void science_ingest(const CFE_SB_Buffer_t *buffer) {
    CFE_MSG_Size_t n=0;
    if(CFE_MSG_GetSize(&buffer->Msg,&n)!=CFE_SUCCESS||n!=sizeof(MGR_Hk_tlm_t))return;
    MGR_Hk_tlm_t p;memcpy(&p,buffer,sizeof(p));
    gate_mode=p.SpacecraftMode;gate_status=p.ScienceStatus;gate_region=p.ConusConfig;gate_seen=gate_now();
}
static void science_gate_step(unsigned current_mode) {
    double now=gate_now();
    int enabled=science_active(gate_mode,gate_status,gate_region,gate_seen<0?INFINITY:now-gate_seen,INERTIAL_MODE,current_mode);
    if(enabled!=ResearchScienceBiasActive) {
        if(!gate_log)gate_log=fopen("cf/science_gate.jsonl","a");
        if(gate_log){fprintf(gate_log,"{\"event\":\"science_bias_gate\",\"active\":%d,\"monotonic_s\":%.9f,\"mgr_mode\":%u,\"science_status\":%u,\"conus_enabled\":%u,\"adcs_mode\":%u}\n",enabled,now,gate_mode,gate_status,gate_region,current_mode);fflush(gate_log);}
    }
    ResearchScienceBiasActive=enabled;
}
#endif
