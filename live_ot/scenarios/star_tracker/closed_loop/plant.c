/* In-process adapter for the desktop 42 dynamics executable, sampled at 10 Hz.
 * 42 calls this between its sensor and actuator stages. */
#include "42.h"
#include <math.h>
#include <stdio.h>
#include <stdlib.h>

void bench_control(double, const double *, const double *, int, const double *,
                   double *, double *, double *, int *);

static void vector(FILE *f, const double *x, int n)
{
    for (int i = 0; i < n; i++) fprintf(f, ",%.17g", x[i]);
}

void __wrap_FlightSoftWare(struct SCType *s)
{
    static FILE *f;
    static long tick;
    static long maneuver_tick = -1;
    if (!f) {
        if (s->Nst != 1 || s->Ngyro != 3 || s->Nw != 3 || fabs(DTSIM - .01) > 1e-9) exit(3);
        for (int i = 0; i < 3; i++)
            for (int j = 0; j < 3; j++)
                if (fabs(s->Gyro[i].Axis[j] - (i == j)) > 1e-9) exit(4);
        /* The independent monitor compares raw tracker and body-frame attitudes. */
        for (int i = 0; i < 4; i++)
            if (fabs(s->ST[0].qb[i] - (i == 3)) > 1e-9) exit(5);
        if (getenv("BENCH_OFFSET_CASE")) maneuver_tick = 0;
        if (getenv("BENCH_REFERENCE_STEP_TICK"))
            maneuver_tick = strtol(getenv("BENCH_REFERENCE_STEP_TICK"), NULL, 10);
        f = fopen(getenv("BENCH_CSV"), "w");
        if (!f) { perror("trace"); exit(2); }
        fputs("t,st_valid,model_st_valid,est_valid,st_x,st_y,st_z,st_w,est_x,est_y,est_z,est_w,"
              "err_x,err_y,err_z,err_w,body_x,body_y,body_z,body_w,"
              "wheel_cmd_x,wheel_cmd_y,wheel_cmd_z,prev_trq_x,prev_trq_y,prev_trq_z,"
              "wheel_h_x,wheel_h_y,wheel_h_z\n", f);
    }
    if (tick++ % 10) return;
    double rate[3], torque[3], estimate[4], error[4], cmd[3], prev[3], h[3], tracker[4];
    int valid;
    for (int i = 0; i < 3; i++) rate[i] = s->Gyro[i].MeasRate;
    /* Isolate the candidate's attitude-calculation bias from tracker outages.
     * The 42 body quaternion is an ideal, continuously valid tracker fixture;
     * the physical 42 tracker validity remains in model_st_valid for audit. */
    for (int i = 0; i < 4; i++) tracker[i] = s->B[0].qn[i];
    double half_angle = maneuver_tick >= 0 && tick-1 >= maneuver_tick ? -acos(-1.0)/12.0 : 0.0;
    bench_control(half_angle, tracker, s->ST[0].qb, 1, rate,
                  torque, estimate, error, &valid);
    for (int i = 0; i < 3; i++) {
        double projected = 0;
        for (int j = 0; j < 3; j++) projected += torque[j] * s->Whl[i].A[j];
        s->Whl[i].Tcmd = cmd[i] = trunc(10000 * projected) / 10000;
        prev[i] = s->Whl[i].Trq;
        h[i] = s->Whl[i].H;
    }
    fprintf(f, "%.6f,1,%ld,%d", SimTime, s->ST[0].Valid, valid);
    vector(f, tracker, 4); vector(f, estimate, 4); vector(f, error, 4);
    vector(f, s->B[0].qn, 4); vector(f, cmd, 3); vector(f, prev, 3); vector(f, h, 3);
    fputc('\n', f);
}
