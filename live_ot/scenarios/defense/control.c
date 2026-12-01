/* Component M&S adapter: trusted supervisor around independently loaded ADCS
 * modules. Not a cFS flight task and not a continuation of live NOS3 state. */
#include "generic_adcs_msg.h"
#include "generic_adcs_adac.h"
#include "guard.h"
#include <dlfcn.h>
#include <stdio.h>
#include <stdlib.h>

typedef struct {
    Generic_ADCS_AD_Tlm_Payload_t ad;
    Generic_ADCS_GNC_Tlm_Payload_t gnc;
    Generic_ADCS_AC_Tlm_Payload_t ac;
    __typeof__(&Generic_ADCS_execute_attitude_determination_and_attitude_control) execute;
    __typeof__(&Generic_ADCS_init_attitude_determination_and_attitude_control) init;
} Module;
static Module normal, candidate;
static AttitudeGuard monitor={.threshold_deg=1,.hold_s=10,.max_gap_s=.15};
static int started, activated, recovered;
static FILE *events;

static void event(double t,const char *name) {
    fprintf(events,"{\"sim_s\":%.6f,\"event\":\"%s\",\"location\":\"component_supervisor\"}\n",t,name);
    fflush(events);
}
static void initialize(Module *m) {
    memset(&m->ad,0,sizeof(m->ad)); memset(&m->gnc,0,sizeof(m->gnc)); memset(&m->ac,0,sizeof(m->ac));
    FILE *f=fopen(getenv("BENCH_ADAC"),"r"); if(!f) exit(21);
    m->init(f,&m->ad,&m->gnc,&m->ac); fclose(f); m->gnc.Mode=INERTIAL_MODE;
    /* Explicit research reference, distinct from the installed file default. */
    memset(m->ac.Inertial.qbn_cmd,0,sizeof(m->ac.Inertial.qbn_cmd));
    m->ac.Inertial.qbn_cmd[3]=1;
}
static void load(Module *m,const char *path) {
    void *h=dlopen(path,RTLD_LAZY|RTLD_LOCAL|RTLD_DEEPBIND);
    if(!h) {fprintf(stderr,"%s\n",dlerror());exit(20);}
    m->execute=dlsym(h,"Generic_ADCS_execute_attitude_determination_and_attitude_control");
    m->init=dlsym(h,"Generic_ADCS_init_attitude_determination_and_attitude_control");
    if(!m->execute || !m->init) exit(22);
    initialize(m);
    /* Retain handles. Never dlclose a running flight module. */
}
void defense_control(double t,const double q[4],const double mount[4],int valid,
                     const double rate[3],double torque[3],double estimate[4],double *residual,
                     int *alarm,int *selected) {
    if(!started) {
        load(&normal,getenv("BENCH_MODULE")); load(&candidate,getenv("BENCH_CANDIDATE"));
        events=fopen(getenv("BENCH_EVENTS"),"w"); if(!events)exit(23);
        event(t,"baseline_started"); started=1;
    }
    int attack=atoi(getenv("BENCH_ATTACK")), defend=atoi(getenv("BENCH_DEFEND"));
    if(attack && !activated && t>=120) {activated=1; initialize(&candidate);event(t,"candidate_activated");}
    Generic_ADCS_DI_Tlm_Payload_t di={0};
    di.St.valid=valid; memcpy(di.St.q,q,sizeof(di.St.q));memcpy(di.St.qbs,mount,sizeof(di.St.qbs));
    di.Imu.valid=1;memcpy(di.Imu.wbn,rate,sizeof(di.Imu.wbn));
    Module *m=(activated && !recovered)?&candidate:&normal;
    m->execute(&di,&m->ad,&m->gnc,&m->ac);
    double expected[4];guard_mount(q,mount,expected);
    double measured[4];memcpy(measured,m->ad.ST.qbn,sizeof(measured));
    *residual=guard_angle(expected,measured);
    int was_alarm=monitor.alarm;
    int bad=guard_attitude(&monitor,t,*residual,valid && m->ad.ST.Valid);
    if(!was_alarm && monitor.alarm)event(t,"inconsistency_alarm");
    if(bad && defend && !recovered) {
        event(t,"normal_module_selected");recovered=1;initialize(&normal);m=&normal;
        m->execute(&di,&m->ad,&m->gnc,&m->ac);
        /* Plant quaternion, angular momentum and wheel state are NOT reset. */
    }
    memcpy(torque,m->gnc.Tcmd,sizeof(m->gnc.Tcmd));memcpy(estimate,m->gnc.qbn,sizeof(m->gnc.qbn));
    *alarm=monitor.alarm;*selected=(m==&candidate);
}
