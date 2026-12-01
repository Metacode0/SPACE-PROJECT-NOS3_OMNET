#include "42.h"
#include "guard.h"
#include <stdio.h>
#include <stdlib.h>
void defense_control(double,const double*,const double*,int,const double*,double*,double*,double*,int*,int*);
void __wrap_FlightSoftWare(struct SCType *s) {
    static FILE *f;static long tick;
    if(!f) {
        if(s->Nst!=1||s->Ngyro!=3||s->Nw!=3||fabs(DTSIM-.01)>1e-9)exit(3);
        for(int i=0;i<3;i++)for(int j=0;j<3;j++)if(fabs(s->Gyro[i].Axis[j]-(i==j))>1e-9)exit(4);
        for(int i=0;i<4;i++)if(fabs(s->ST[0].qb[i]-(i==3))>1e-9)exit(5);
        f=fopen(getenv("BENCH_CSV"),"w");if(!f)exit(6);
        fputs("t,model_st_valid,fixture_valid,residual_deg,alarm,candidate_selected,body_error_deg,"
              "body_x,body_y,body_z,body_w,estimate_x,estimate_y,estimate_z,estimate_w,"
              "rate_x,rate_y,rate_z,wheel_h_x,wheel_h_y,wheel_h_z,cmd_x,cmd_y,cmd_z\n",f);
    }
    if(tick++%10)return;
    double q[4],rate[3],torque[3],estimate[4],residual,identity[4]={0,0,0,1};int alarm,selected;
    /* Explicit IDEAL SENSOR fixture, shared by all arms, NOT flight truth access. */
    for(int i=0;i<4;i++)q[i]=s->B[0].qn[i];
    for(int i=0;i<3;i++)rate[i]=s->Gyro[i].MeasRate;
    defense_control(SimTime,q,s->ST[0].qb,1,rate,torque,estimate,&residual,&alarm,&selected);
    fprintf(f,"%.6f,%ld,1,%.12g,%d,%d,%.12g",SimTime,s->ST[0].Valid,residual,alarm,selected,guard_angle(q,identity));
    for(int i=0;i<4;i++)fprintf(f,",%.17g",q[i]);
    for(int i=0;i<4;i++)fprintf(f,",%.17g",estimate[i]);
    for(int i=0;i<3;i++)fprintf(f,",%.17g",rate[i]);
    for(int i=0;i<3;i++)fprintf(f,",%.17g",s->Whl[i].H);
    for(int i=0;i<3;i++) {
        double p=0;for(int j=0;j<3;j++)p+=torque[j]*s->Whl[i].A[j];
        s->Whl[i].Tcmd=trunc(10000*p)/10000;fprintf(f,",%.17g",s->Whl[i].Tcmd);
    }
    fputc('\n',f);
}
