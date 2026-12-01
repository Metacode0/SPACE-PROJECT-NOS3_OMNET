/* Hook in TO, independent of the ATTACK producer. Quarantines one configured
 * MID at the output boundary. Does not claim to stop upstream SB exhaustion. */
#include "guard.h"
#include <stdio.h>
#include <time.h>
#include <inttypes.h>
static RateGuard tg_states[32];
static FILE *tg_log;
static int tg_init, tg_enabled;
static unsigned tg_mid=0x09F0;
static unsigned long tg_limit=50;
static double tg_logged[32];
static double tg_now(void) {
    struct timespec t;clock_gettime(CLOCK_MONOTONIC,&t);return t.tv_sec+t.tv_nsec*1e-9;
}
static int tm_guard_allow(unsigned mid,unsigned route) {
    if(!tg_init) {
        /* Configuration is installed before startup; no runtime threshold tuning. */
        FILE *cfg=fopen("cf/tm_guard.cfg","r");
        if(cfg) {if(fscanf(cfg,"%d %x %lu",&tg_enabled,&tg_mid,&tg_limit)!=3)tg_enabled=0;fclose(cfg);}
        if(tg_limit<1 || tg_limit>100000) {tg_limit=50;tg_enabled=0;}
        tg_log=fopen("cf/tm_guard.jsonl","a");tg_init=1;
        if(tg_log) {fprintf(tg_log,"{\"event\":\"init\",\"enabled\":%d,\"mid\":%u,\"limit_per_s\":%lu,\"hold_windows\":2}\n",tg_enabled,tg_mid,tg_limit);fflush(tg_log);}
        for(unsigned i=0;i<32;i++)tg_states[i]=(RateGuard){.window_s=1,.limit=tg_limit,.required_windows=2,.burst_capacity=8};
    }
    if(mid!=tg_mid || route>=32)return 1;
    double now=tg_now();RateGuard *g=&tg_states[route];int old=g->alarm;
    uint64_t old_dropped=g->dropped;
    int allow=guard_rate(g,now,tg_enabled);
    if(tg_log && (now-tg_logged[route]>=1 || g->alarm!=old || (!old_dropped && g->dropped))) {
        fprintf(tg_log,"{\"event\":\"%s\",\"monotonic_s\":%.9f,\"mid\":%u,\"route\":%u,\"observed\":%" PRIu64 ",\"admitted\":%" PRIu64 ",\"policy_dropped\":%" PRIu64 ",\"alarm\":%d,\"enabled\":%d}\n",g->alarm!=old?"alarm":"sample",now,mid,route,g->total,g->allowed,g->dropped,g->alarm,tg_enabled);
        fflush(tg_log);tg_logged[route]=now;
    }
    return allow;
}
