#include "policy.h"
#include <assert.h>
int main(void) {
 assert(fabs(ground_elevation_deg(6921000,0,0,0,0)-90)<1e-8);
 assert(ground_elevation_deg(0,6921000,0,0,0)<0);
 assert(isnan(ground_elevation_deg(0,0,0,0,0)));
 assert(isnan(ground_elevation_deg(NAN,0,0,0,0)));
 assert(science_active(3,3,1,1,3,3));
 assert(!science_active(1,3,1,1,3,3));
 assert(!science_active(3,1,1,1,3,3));
 assert(!science_active(3,3,0,1,3,3));
 assert(!science_active(3,3,1,26,3,3));
 assert(!science_active(3,3,1,1,3,0));
 /* Site at (0,0), construct an LOS at the configured 8 degree boundary. */
 const double rad=3.14159265358979323846/180;
 assert(ground_elevation_deg(6371000+2000000*sin(7.9*rad),2000000*cos(7.9*rad),0,0,0)<8);
 assert(ground_elevation_deg(6371000+2000000*sin(8.1*rad),2000000*cos(8.1*rad),0,0,0)>8);
 assert(science_active(3,3,1,25,3,3));
 assert(!science_active(3,3,1,25.001,3,3));
 return 0;
}
