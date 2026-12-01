#include "guard.h"
#include <assert.h>
#include <stdio.h>
int main(void) {
    double q[4]={0,0,0,1}, neg[4]={0,0,0,-1}, zero[4]={0}, out[4];
    assert(guard_angle(q,neg)==0); assert(isnan(guard_angle(zero,q)));
    double z[4]={0,0,sin(acos(-1.)/12),cos(acos(-1.)/12)};
    guard_mount(q,z,out); assert(fabs(guard_angle(q,out)-30)<1e-10);
    double x90[4]={sqrt(.5),0,0,sqrt(.5)},y90[4]={0,sqrt(.5),0,sqrt(.5)};
    double xy[4]={.5,.5,-.5,.5};guard_mount(x90,y90,out);assert(guard_angle(xy,out)<1e-5);
    AttitudeGuard a={.threshold_deg=1,.hold_s=1,.max_gap_s=.2};
    for(int i=0;i<10;i++) assert(!guard_attitude(&a,i*.1,30,1));
    assert(guard_attitude(&a,1,30,1));
    a=(AttitudeGuard){.threshold_deg=1,.hold_s=1,.max_gap_s=.2};
    guard_attitude(&a,0,30,1); assert(!guard_attitude(&a,2,30,1));
    assert(!guard_attitude(&a,2.1,NAN,1));
    assert(!guard_attitude(&a,2.2,30,0));
    for(int i=0;i<1000;i++) assert(!guard_attitude(&a,3+i*.1,.01,1));
    RateGuard r={.window_s=1,.limit=10,.required_windows=2};
    for(int i=0;i<40;i++) assert(guard_rate(&r,i*.05,1));
    assert(!guard_rate(&r,2.01,1)); assert(r.alarm && r.dropped==1);
    RateGuard gap={.window_s=1,.limit=10,.required_windows=2};
    for(int i=0;i<20;i++) guard_rate(&gap,i*.01,1);
    guard_rate(&gap,3,1); assert(!gap.alarm && gap.bad_windows==0);
    RateGuard baseline={.window_s=1,.limit=10,.required_windows=2};
    for(int i=0;i<100;i++)assert(guard_rate(&baseline,i*.2,1));
    assert(!baseline.alarm && baseline.dropped==0);
    RateGuard monitor={.window_s=1,.limit=10,.required_windows=2};
    for(int i=0;i<100;i++)assert(guard_rate(&monitor,i*.02,0));
    assert(guard_rate(&monitor,2.01,0));assert(monitor.alarm && monitor.dropped==0);
    RateGuard bucket={.window_s=1,.limit=50,.required_windows=2,.burst_capacity=8};
    for(int i=0;i<8;i++)assert(guard_rate(&bucket,0,1));
    assert(!guard_rate(&bucket,0,1));assert(!bucket.alarm);
    assert(guard_rate(&bucket,.021,1));
    assert(bucket.total==bucket.allowed+bucket.dropped);
    puts("PASS: sign invariance, invalid input, mount, persistence, gaps, normal, rate quarantine");
}
