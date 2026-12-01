/*******************************************************************************
** File: attack_app.h
**
** Purpose:
**   This is the main header file for the ATTACK application.
**
*******************************************************************************/
#ifndef _ATTACK_APP_H_
#define _ATTACK_APP_H_

/*
** Include Files
*/
#include "cfe.h"
#include "attack_device.h"
#include "attack_events.h"
#include "attack_platform_cfg.h"
#include "attack_perfids.h"
#include "attack_msg.h"
#include "attack_msgids.h"
#include "attack_version.h"
#include "hwlib.h"

/* TODO: This is specific to the attack application, remove if using template generator */
#include "mgr_msg.h"
#include "mgr_msgids.h"

/*
** Specified pipe depth - how many messages will be queued in the pipe
*/
#define ATTACK_PIPE_DEPTH 32

/*
** Enabled and Disabled Definitions
*/
#define ATTACK_DEVICE_DISABLED 0
#define ATTACK_DEVICE_ENABLED  1

 #define MAX_BUF 100

typedef struct
{
    CFE_MSG_CommandHeader_t CmdHeader;
    uint8                   wheel_number;
    int16                   data;
} __attribute__((packed)) HACKER_RW_Cmd_t;

/*
** ATTACK global data structure
** The cFE convention is to put all global app data in a single struct.
** This struct is defined in the `attack_app.h` file with one global instance
** in the `.c` file.
*/
typedef struct
{
    /*
    ** Housekeeping telemetry packet
    ** Each app defines its own packet which contains its OWN telemetry
    */
    ATTACK_Hk_tlm_t HkTelemetryPkt; /* ATTACK Housekeeping Telemetry Packet */

    /*
    ** Operational data  - not reported in housekeeping
    */
    CFE_MSG_Message_t *MsgPtr;    /* Pointer to msg received on software bus */
    CFE_SB_PipeId_t    CmdPipe;   /* Pipe Id for HK command pipe */
    uint32             RunStatus; /* App run status for controlling the application state */

    

    uint32 hk_pass[MAX_BUF];
    uint32 hk_status[MAX_BUF];
    int hk_idx;
    /*
     * Controlled telemetry-load experiment state.  The original actuator
     * injection demonstration used this application as an attack trigger.
     * The testbed uses it instead to create bounded bursts of ordinary HK
     * telemetry so that TO/radio queueing can be measured safely.
     */
    bool     hk_flood_on;
    uint32_t hk_flood_interval_ticks;
    uint32_t hk_flood_burst;
    uint32_t hk_flood_sent;
    uint32_t hk_flood_transmit_ok;
    uint32_t hk_flood_transmit_error;
    /*
     ** Device data
     ** TODO: Make specific to your application
     */
    ATTACK_Device_tlm_t DevicePkt; /* Device specific data packet */

    /*
    ** Device protocol
    ** TODO: Make specific to your application
    */
    uart_info_t AttackUart; /* Hardware protocol definition */

} ATTACK_AppData_t;

/*
** Exported Data
** Extern the global struct in the header for the Unit Test Framework (UTF).
*/
extern ATTACK_AppData_t ATTACK_AppData; /* ATTACK App Data */

/*
**
** Local function prototypes.
**
** Note: Except for the entry point (ATTACK_AppMain), these
**       functions are not called from any other source module.
*/
void  ATTACK_AppMain(void);
int32 ATTACK_AppInit(void);
void  ATTACK_ProcessCommandPacket(void);
void  ATTACK_ProcessGroundCommand(void);
void  ATTACK_ProcessTelemetryRequest(void);
void  ATTACK_ReportHousekeeping(void);
void  ATTACK_ReportDeviceTelemetry(void);
void  ATTACK_ResetCounters(void);
void  ATTACK_Enable(void);
void  ATTACK_Disable(void);
void  ATTACK_Configure(void);
int32 ATTACK_VerifyCmdLength(CFE_MSG_Message_t *msg, uint16 expected_length);

/* TODO: This is specific to the attack application, remove if using template generator */

void ATTACK_ProcessMgrHk(void);

#endif /* _ATTACK_APP_H_ */
