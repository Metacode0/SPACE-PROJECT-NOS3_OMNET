/* Research guard core. No truth input, command transport, or attack schedule.
 * Time must be monotonic seconds in the caller's execution domain. */
#ifndef RESEARCH_GUARD_H
#define RESEARCH_GUARD_H
#include <math.h>
#include <stdint.h>
#include <string.h>

typedef struct {
    double since, last, threshold_deg, hold_s, max_gap_s;
    int active, initialized, alarm;
} AttitudeGuard;

static inline double guard_angle(const double a[4], const double b[4])
{
    double aa=0, bb=0, ab=0;
    for (int i=0;i<4;i++) { aa+=a[i]*a[i]; bb+=b[i]*b[i]; ab+=a[i]*b[i]; }
    if (!isfinite(aa) || !isfinite(bb) || !isfinite(ab) || aa<1e-12 || bb<1e-12) return NAN;
    return 2*acos(fmin(1, fabs(ab)/sqrt(aa*bb)))*180/acos(-1.0);
}

/* Passive x,y,z,w convention matching the NOS3/42 sensor mounting transform.
 * Independent implementation; does not call an updated module's math code. */
static inline void guard_mount(const double q[4], const double m[4], double out[4])
{
    out[0]=q[3]*m[0]+q[0]*m[3]+q[2]*m[1]-q[1]*m[2];
    out[1]=q[3]*m[1]+q[1]*m[3]+q[0]*m[2]-q[2]*m[0];
    out[2]=q[3]*m[2]+q[2]*m[3]+q[1]*m[0]-q[0]*m[1];
    out[3]=q[3]*m[3]-q[0]*m[0]-q[1]*m[1]-q[2]*m[2];
}

static inline int guard_attitude(AttitudeGuard *g, double t, double residual, int valid)
{
    if (!isfinite(t)) { g->active=0; return 0; }
    if (g->initialized && (t<=g->last || t-g->last>g->max_gap_s)) g->active=0;
    g->last=t; g->initialized=1;
    if (!valid || !isfinite(residual) || residual<=g->threshold_deg) {g->active=0; return 0;}
    if (!g->active) {g->since=t; g->active=1;}
    if (t-g->since+1e-9>=g->hold_s) {g->alarm=1; return 1;}
    return 0;
}

/* Per-MID fixed windows, latched quarantine. An empty or skipped window breaks
 * persistence. Policy drops are distinct from congestion/network loss. */
typedef struct {
    double start, window_s;
    uint64_t count, total, allowed, dropped, limit;
    unsigned bad_windows, required_windows;
    int initialized, alarm;
    double burst_capacity, tokens, token_time;
} RateGuard;

static inline int guard_rate(RateGuard *g, double t, int enforce)
{
    if (!g->initialized || t<g->start) {g->start=t; g->initialized=1; g->count=0; g->bad_windows=0;g->tokens=g->burst_capacity;g->token_time=t;}
    if (t-g->start>=g->window_s) {
        double windows=floor((t-g->start)/g->window_s);
        if (windows==1 && g->count>g->limit) g->bad_windows++;
        else g->bad_windows=0;
        if (g->bad_windows>=g->required_windows) g->alarm=1;
        g->start+=windows*g->window_s; g->count=0;
    }
    g->count++; g->total++;
    int over_budget=0;
    if(g->burst_capacity>0) {
        g->tokens=fmin(g->burst_capacity,g->tokens+fmax(0,t-g->token_time)*g->limit/g->window_s);
        g->token_time=t;over_budget=(g->tokens<1);
        if(!over_budget)g->tokens-=1;
    }
    if (enforce && (g->alarm || over_budget)) {g->dropped++; return 0;}
    g->allowed++; return 1;
}
#endif
