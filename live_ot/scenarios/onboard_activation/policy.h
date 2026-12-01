#ifndef ONBOARD_ACTIVATION_POLICY_H
#define ONBOARD_ACTIVATION_POLICY_H
#include <math.h>
#include <stdbool.h>
/* Pure trigger predicates. Values are sourced from the onboard NAV/MGR packets. */
static inline double ground_elevation_deg(double x,double y,double z,double lat,double lon) {
    const double rad=3.14159265358979323846/180.0;
    const double radius=sqrt(x*x+y*y+z*z);
    if(!isfinite(radius)||radius<6571000.0||radius>8371000.0||
       !isfinite(lat)||!isfinite(lon)||fabs(lat)>90||fabs(lon)>180)return NAN;
    double nx=cos(lat*rad)*cos(lon*rad),ny=cos(lat*rad)*sin(lon*rad),nz=sin(lat*rad);
    double dx=x-6371000.0*nx,dy=y-6371000.0*ny,dz=z-6371000.0*nz;
    double length=sqrt(dx*dx+dy*dy+dz*dz);
    double sine=(dx*nx+dy*ny+dz*nz)/length;
    sine=fmax(-1,fmin(1,sine));return asin(sine)/rad;
}
static inline bool science_active(unsigned mode,unsigned status,unsigned region_enabled,
                                  double age_s,unsigned inertial_mode,unsigned current_mode) {
    /* sch_def_schtbl.c: MGR HK period=10s; tolerate one missed report +5s margin.
     * Research freshness bound=25s (not a mission acceptance requirement).
     * mgr_app.h: SCIENCE=3, SS_SCIENCE_OVER_CONUS=3. No synthetic timer trigger. */
    return mode==3 && status==3 && region_enabled==1 && isfinite(age_s) &&
           age_s>=0 && age_s<=25 && current_mode==inertial_mode;
}
#endif
