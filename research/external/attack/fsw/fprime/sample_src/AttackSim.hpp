// ======================================================================
// \title  AttackSim.hpp
// \author jstar
// \brief  hpp file for AttackSim component implementation class
// ======================================================================

#ifndef Components_AttackSim_HPP
#define Components_AttackSim_HPP

#include "attack_src/AttackSimComponentAc.hpp"
#include "attack_src/AttackSim_ActiveStateEnumAc.hpp"

extern "C"{
#include "attack_device.h"
#include "libuart.h"
}
  

#define ATTACK_DEVICE_DISABLED 0
#define ATTACK_DEVICE_ENABLED  1

typedef struct
{
    uint8_t                     CommandErrorCount;
    uint8_t                     CommandCount;
    uint8_t                     DeviceErrorCount;
    uint8_t                     DeviceCount;
    uint8_t                     DeviceEnabled;
} __attribute__((packed)) ATTACK_Hk_tlm_t;
#define ATTACK_HK_TLM_LNGTH sizeof(ATTACK_Hk_tlm_t)


namespace Components {

  class AttackSim :
    public AttackSimComponentBase
  {

    public:

    uart_info_t AttackUart; 
    ATTACK_Device_HK_tlm_t AttackHK; 
    ATTACK_Device_Data_tlm_t AttackData;
    int32_t status = OS_SUCCESS;

    ATTACK_Hk_tlm_t HkTelemetryPkt;

      // ----------------------------------------------------------------------
      // Component construction and destruction
      // ----------------------------------------------------------------------

      //! Construct AttackSim object
      AttackSim(
          const char* const compName //!< The component name
      );

      //! Destroy AttackSim object
      ~AttackSim();

    private:

      // ----------------------------------------------------------------------
      // Handler implementations for commands
      // ----------------------------------------------------------------------


      void REQUEST_HOUSEKEEPING_cmdHandler(
        FwOpcodeType opCode, 
        U32 cmdSeq
      ) override;

      void NOOP_cmdHandler(
        FwOpcodeType opCode, 
        U32 cmdSeq
      )override;

       void ATTACK_SEQ_cmdHandler(
        FwOpcodeType opCode, 
        U32 cmdSeq
      )override;

      void ENABLE_cmdHandler(
        FwOpcodeType opCode,
        U32 cmdSeq
      )override;

      void DISABLE_cmdHandler(
        FwOpcodeType opCode,
        U32 cmdSeq
      )override;

      void RESET_COUNTERS_cmdHandler(
        FwOpcodeType opCode,
        U32 cmdSeq
      )override;

      void CONFIGURE_cmdHandler(
        FwOpcodeType opCode,
        U32 cmdSeq,
        const U32 config
      )override;

      inline AttackSim_ActiveState get_active_state(uint8_t DeviceEnabled);

  };

}

#endif
