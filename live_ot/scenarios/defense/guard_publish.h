#include "guard_observation.h"
static void GuardPublish(const Generic_ADCS_DI_Tlm_Payload_t *di,
                         const Generic_ADCS_AD_Tlm_Payload_t *ad,
                         const Generic_ADCS_GNC_Tlm_Payload_t *gnc,
                         const Generic_ADCS_AC_Tlm_Payload_t *ac) {
    static uint32 cycle;
    GuardObservation p={0};
    CFE_MSG_Init(CFE_MSG_PTR(p.header),CFE_SB_ValueToMsgId(GUARD_OBSERVATION_MID),sizeof(p));
    p.cycle=++cycle;p.valid=di->St.valid && ad->ST.Valid;
    memcpy(p.sensor,di->St.q,sizeof(p.sensor));memcpy(p.mount,di->St.qbs,sizeof(p.mount));
    memcpy(p.estimate,ad->ST.qbn,sizeof(p.estimate));memcpy(p.target,ac->Inertial.qbn_cmd,sizeof(p.target));
    p.mode=gnc->Mode;p.momentum_management=gnc->HmgmtOn;p.build_bias_deg=GENERIC_ADCS_ST_Z_BIAS_DEG;
    CFE_SB_TimeStampMsg(CFE_MSG_PTR(p.header));CFE_SB_TransmitMsg(CFE_MSG_PTR(p.header),true);
}
