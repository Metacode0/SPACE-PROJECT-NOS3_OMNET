/*******************************************************************************
** File:
**   attack_msg.h
**
** Purpose:
**  Define ATTACK application commands and telemetry messages
**
*******************************************************************************/
#ifndef _ATTACK_MSG_H_
#define _ATTACK_MSG_H_

#include "cfe.h"
#include "attack_device.h"

/*
** Ground Command Codes
** TODO: Add additional commands required by the specific component
*/
#define ATTACK_NOOP_CC           0
#define ATTACK_RESET_COUNTERS_CC 1
#define ATTACK_ENABLE_CC         2
#define ATTACK_DISABLE_CC        3
#define ATTACK_CONFIG_CC         4
#define ATTACK_SET_LOAD_CC       5
#define ATTACK_STOP_LOAD_CC      6

/*
** Telemetry Request Command Codes
** TODO: Add additional commands required by the specific component
*/
#define ATTACK_REQ_HK_TLM   0
#define ATTACK_REQ_DATA_TLM 1

/*
** Generic "no arguments" command type definition
*/
typedef struct
{
    /* Every command requires a header used to identify it */
    CFE_MSG_CommandHeader_t CmdHeader;

} ATTACK_NoArgs_cmd_t;

/*
** ATTACK write configuration command
*/
typedef struct
{
    CFE_MSG_CommandHeader_t CmdHeader;
    uint32                  DeviceCfg;

} ATTACK_Config_cmd_t;

/* Bounded telemetry-load command used by the live link-delay experiment. */
typedef struct
{
    CFE_MSG_CommandHeader_t CmdHeader;
    uint32                  IntervalTicks;
    uint32                  Burst;
} ATTACK_SetLoad_cmd_t;

/*
** ATTACK device telemetry definition
*/
typedef struct
{
    CFE_MSG_TelemetryHeader_t TlmHeader;
    ATTACK_Device_Data_tlm_t  Attack;

    /* TODO: This is specific to the attack application, remove if using template generator */
    uint16 PassNumber;
    uint8  RegionStatus;

} __attribute__((packed)) ATTACK_Device_tlm_t;
#define ATTACK_DEVICE_TLM_LNGTH sizeof(ATTACK_Device_tlm_t)

/*
** ATTACK housekeeping type definition
*/
typedef struct
{
    CFE_MSG_TelemetryHeader_t TlmHeader;
    uint8                     CommandErrorCount;
    uint8                     CommandCount;
    uint8                     DeviceErrorCount;
    uint8                     DeviceCount;

    /*
    ** TODO: Edit and add specific telemetry values to this struct
    */
    uint8                  DeviceEnabled;
    ATTACK_Device_HK_tlm_t DeviceHK;

    uint8  LoadEnabled;
    uint32 LoadIntervalTicks;
    uint32 LoadBurst;
    uint32 LoadSent;
    uint32 LoadTransmitOk;
    uint32 LoadTransmitError;

} __attribute__((packed)) ATTACK_Hk_tlm_t;
#define ATTACK_HK_TLM_LNGTH sizeof(ATTACK_Hk_tlm_t)

#endif /* _ATTACK_MSG_H_ */
