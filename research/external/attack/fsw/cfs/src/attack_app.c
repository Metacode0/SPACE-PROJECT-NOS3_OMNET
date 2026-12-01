/*******************************************************************************
** File: attack_app.c
**
** Purpose:
**   This file contains the source code for the ATTACK application.
**
*******************************************************************************/

/*
** Include Files
*/
#include <arpa/inet.h>
#include "attack_app.h"
#include <string.h>
#include <stdio.h>
#include <stdlib.h>
#include <time.h>
#include "generic_reaction_wheel_msgids.h"

/*
** Global Data
*/
ATTACK_AppData_t ATTACK_AppData;
const char       ATTACK_UpdateVariant[] = "telemetry-load-v2";

#define ATTACK_HK_FLOOD_DEFAULT_INTERVAL_TICKS 10U
#define ATTACK_HK_FLOOD_DEFAULT_BURST          1U
#define ATTACK_HK_FLOOD_MAX_BURST              1000U
#define ATTACK_HK_FLOOD_MAX_INTERVAL_TICKS     100U

static void ATTACK_RecordLoad(const char *event)
{
    struct timespec now;
    clock_gettime(CLOCK_MONOTONIC, &now);
    FILE *out = fopen("cf/attack_load_stats.jsonl", "a");
    if (out != NULL)
    {
        fprintf(out, "{\"event\":\"%s\",\"monotonic_s\":%.9f,\"attempted\":%lu,\"transmit_ok\":%lu,\"transmit_error\":%lu,\"interval_ticks\":%lu,\"burst\":%lu}\n",
                event, (double)now.tv_sec + (double)now.tv_nsec / 1e9,
                (unsigned long)ATTACK_AppData.hk_flood_sent,
                (unsigned long)ATTACK_AppData.hk_flood_transmit_ok,
                (unsigned long)ATTACK_AppData.hk_flood_transmit_error,
                (unsigned long)ATTACK_AppData.hk_flood_interval_ticks,
                (unsigned long)ATTACK_AppData.hk_flood_burst);
        fclose(out);
    }
}

static int32 ATTACK_TransmitLoadHousekeeping(void)
{
    ATTACK_AppData.HkTelemetryPkt.LoadEnabled       = ATTACK_AppData.hk_flood_on ? 1U : 0U;
    ATTACK_AppData.HkTelemetryPkt.LoadIntervalTicks = ATTACK_AppData.hk_flood_interval_ticks;
    ATTACK_AppData.HkTelemetryPkt.LoadBurst         = ATTACK_AppData.hk_flood_burst;
    ATTACK_AppData.HkTelemetryPkt.LoadSent          = ATTACK_AppData.hk_flood_sent;
    /* Counters describe completed calls before this packet; final stopped HK
     * includes the complete run. CFE_SUCCESS is not end-to-end delivery proof. */
    ATTACK_AppData.HkTelemetryPkt.LoadTransmitOk = ATTACK_AppData.hk_flood_transmit_ok;
    ATTACK_AppData.HkTelemetryPkt.LoadTransmitError = ATTACK_AppData.hk_flood_transmit_error;
    CFE_SB_TimeStampMsg((CFE_MSG_Message_t *)&ATTACK_AppData.HkTelemetryPkt);
    return CFE_SB_TransmitMsg((CFE_MSG_Message_t *)&ATTACK_AppData.HkTelemetryPkt, true);
}

static void ATTACK_EmitHkBurst(void)
{
    if (ATTACK_AppData.hk_flood_sent == 0) ATTACK_RecordLoad("first_burst");
    for (uint32_t i = 0; i < ATTACK_AppData.hk_flood_burst; ++i)
    {
        ++ATTACK_AppData.hk_flood_sent;
        /* Reuse the last HK state; the experiment loads SB/TO/radio, not the device UART. */
        int32 status = ATTACK_TransmitLoadHousekeeping();
        if (status == CFE_SUCCESS) ++ATTACK_AppData.hk_flood_transmit_ok;
        else ++ATTACK_AppData.hk_flood_transmit_error;
    }
}

static void ATTACK_DelayTicks(uint32 ticks)
{
    /* NOS3's simulated OS_TaskDelay can advance on simulation time and return
     * much faster than wall time.  Use an explicit monotonic wall-clock delay
     * so one experiment tick is always 10 ms and the load rate is bounded. */
    const uint64 nanoseconds = (uint64)ticks * 10000000ULL;
    struct timespec delay = {
        .tv_sec  = (time_t)(nanoseconds / 1000000000ULL),
        .tv_nsec = (long)(nanoseconds % 1000000000ULL),
    };
    (void)nanosleep(&delay, NULL);
}

/*
** Application entry point and main process loop
*/
void ATTACK_AppMain(void)
{
    int32 status = OS_SUCCESS;
    int32 timeout;

    /*
    ** Create the first Performance Log entry
    */
    CFE_ES_PerfLogEntry(ATTACK_PERF_ID);

    /*
    ** Perform application initialization
    */
    status = ATTACK_AppInit();
    if (status != CFE_SUCCESS)
    {
        ATTACK_AppData.RunStatus = CFE_ES_RunStatus_APP_ERROR;
    }
    else
    {
        /*
         * Announce the candidate state immediately after a start or reload.
         * This makes update verification independent of the scheduler table and
         * confirms that the telemetry-output route is live before load starts.
         */
        status = ATTACK_TransmitLoadHousekeeping();
        CFE_EVS_SendEvent(ATTACK_STARTUP_INF_EID, CFE_EVS_EventType_INFORMATION,
                          "ATTACK update state announcement: MID=0x%04X len=%u status=0x%08X",
                          ATTACK_HK_TLM_MID, (unsigned int)ATTACK_HK_TLM_LNGTH, (unsigned int)status);
    }

    /*
    ** Main loop
    */
    while (CFE_ES_RunLoop(&ATTACK_AppData.RunStatus) == true)
    {
        /*
        ** Performance log exit stamp
        */
        CFE_ES_PerfLogExit(ATTACK_PERF_ID);

        /*
        ** Pend on the arrival of the next Software Bus message
        ** Note that this is the standard, but timeouts are available
        */
        
        timeout = ATTACK_AppData.hk_flood_on ? CFE_SB_POLL : CFE_SB_PEND_FOREVER;
        status = CFE_SB_ReceiveBuffer((CFE_SB_Buffer_t **)&ATTACK_AppData.MsgPtr, ATTACK_AppData.CmdPipe,
                                      timeout);

        /*
        ** Begin performance metrics on anything after this line. This will help to determine
        ** where we are spending most of the time during this app execution.
        */
        CFE_ES_PerfLogEntry(ATTACK_PERF_ID);

        /*
        ** If the CFE_SB_ReceiveBuffer was successful, then continue to process the command packet
        ** If not, then exit the application in error.
        ** Note that a SB read error should not always result in an app quitting.
        */
        if (status == CFE_SUCCESS)
        {
            ATTACK_ProcessCommandPacket();
        }
        else if (status != CFE_SB_NO_MESSAGE)
        {
            CFE_EVS_SendEvent(ATTACK_PIPE_ERR_EID, CFE_EVS_EventType_ERROR, "ATTACK: SB Pipe Read Error = %d",
                              (int)status);
            ATTACK_AppData.RunStatus = CFE_ES_RunStatus_APP_ERROR;
        }
        
	
        if (ATTACK_AppData.hk_flood_on)
        {
            ATTACK_EmitHkBurst();
            ATTACK_DelayTicks(ATTACK_AppData.hk_flood_interval_ticks);
        }
    }

    /*
    ** Disable component, which cleans up the interface, upon exit
    */
    ATTACK_Disable();

    /*
    ** Performance log exit stamp
    */
    CFE_ES_PerfLogExit(ATTACK_PERF_ID);

    /*
    ** Exit the application
    */
    CFE_ES_ExitApp(ATTACK_AppData.RunStatus);
}

/*
** Initialize application
*/
int32 ATTACK_AppInit(void)
{
    int32 status = OS_SUCCESS;

    ATTACK_AppData.RunStatus = CFE_ES_RunStatus_APP_RUN;

    /*
    ** Register the events
    */
    OS_TaskDelay(500);

	/* Telemetry-load generator is disabled unless an authenticated cFS command starts it. */
	ATTACK_AppData.hk_idx                     = 0;
	ATTACK_AppData.hk_flood_on                = false;
	ATTACK_AppData.hk_flood_interval_ticks    = ATTACK_HK_FLOOD_DEFAULT_INTERVAL_TICKS;
	ATTACK_AppData.hk_flood_burst             = ATTACK_HK_FLOOD_DEFAULT_BURST;
	ATTACK_AppData.hk_flood_sent              = 0;
    
    status = CFE_EVS_Register(NULL, 0, CFE_EVS_EventFilter_BINARY); /* as default, no filters are used */
    if (status != CFE_SUCCESS)
    {
        CFE_ES_WriteToSysLog("ATTACK: Error registering for event services: 0x%08X\n", (unsigned int)status);
        return status;
    }

    /*
    ** Create the Software Bus command pipe
    */
    status = CFE_SB_CreatePipe(&ATTACK_AppData.CmdPipe, ATTACK_PIPE_DEPTH, "ATTACK_CMD_PIPE");
    if (status != CFE_SUCCESS)
    {
        CFE_EVS_SendEvent(ATTACK_PIPE_ERR_EID, CFE_EVS_EventType_ERROR, "Error Creating SB Pipe,RC=0x%08X",
                          (unsigned int)status);
        return status;
    }

    /*
    ** Subscribe to ground commands
    */
    status = CFE_SB_Subscribe(CFE_SB_ValueToMsgId(ATTACK_CMD_MID), ATTACK_AppData.CmdPipe);
    if (status != CFE_SUCCESS)
    {
        CFE_EVS_SendEvent(ATTACK_SUB_CMD_ERR_EID, CFE_EVS_EventType_ERROR,
                          "Error Subscribing to HK Gnd Cmds, MID=0x%04X, RC=0x%08X", ATTACK_CMD_MID,
                          (unsigned int)status);
        return status;
    }

    /*
    ** Subscribe to housekeeping (hk) message requests
    */
    status = CFE_SB_Subscribe(CFE_SB_ValueToMsgId(ATTACK_REQ_HK_MID), ATTACK_AppData.CmdPipe);
    if (status != CFE_SUCCESS)
    {
        CFE_EVS_SendEvent(ATTACK_SUB_REQ_HK_ERR_EID, CFE_EVS_EventType_ERROR,
                          "Error Subscribing to HK Request, MID=0x%04X, RC=0x%08X", ATTACK_REQ_HK_MID,
                          (unsigned int)status);
        return status;
    }

    /*
    ** Subscribe to MGR HK for Science Pass Information
    ** TODO: This is specific to the attack application, remove if using template generator
    */
    status = CFE_SB_Subscribe(CFE_SB_ValueToMsgId(MGR_HK_TLM_MID), ATTACK_AppData.CmdPipe);
    if (status != CFE_SUCCESS)
    {
        CFE_EVS_SendEvent(ATTACK_SUB_REQ_HK_ERR_EID, CFE_EVS_EventType_ERROR,
                          "Error Subscribing to HK Request, MID=0x%04X, RC=0x%08X", MGR_HK_TLM_MID,
                          (unsigned int)status);
        return status;
    }

    /*
    ** TODO: Subscribe to any other messages here
    */

    

    /*
    ** Initialize the published HK message - this HK message will contain the
    ** telemetry that has been defined in the ATTACK_HkTelemetryPkt for this app.
    */
    CFE_MSG_Init(CFE_MSG_PTR(ATTACK_AppData.HkTelemetryPkt.TlmHeader), CFE_SB_ValueToMsgId(ATTACK_HK_TLM_MID),
                 ATTACK_HK_TLM_LNGTH);

    /*
    ** Initialize the device packet message
    ** This packet is specific to your application
    */
    CFE_MSG_Init(CFE_MSG_PTR(ATTACK_AppData.DevicePkt.TlmHeader), CFE_SB_ValueToMsgId(ATTACK_DEVICE_TLM_MID),
                 ATTACK_DEVICE_TLM_LNGTH);

    /*
    ** TODO: Initialize any other messages that this app will publish
    */

    /*
    ** Always reset all counters during application initialization
    */
    ATTACK_ResetCounters();

    /*
    ** Initialize application data
    ** Note that counters are excluded as they were reset in the previous code block
    */
    ATTACK_AppData.HkTelemetryPkt.DeviceEnabled          = ATTACK_DEVICE_DISABLED;
    ATTACK_AppData.HkTelemetryPkt.DeviceHK.DeviceCounter = 0;
    ATTACK_AppData.HkTelemetryPkt.DeviceHK.DeviceConfig  = 0;
    ATTACK_AppData.HkTelemetryPkt.DeviceHK.DeviceStatus  = 0;

    /*
     ** Send an information event that the app has initialized.
     ** This is useful for debugging the loading of individual applications.
     */
    status = CFE_EVS_SendEvent(ATTACK_STARTUP_INF_EID, CFE_EVS_EventType_INFORMATION,
                               "ATTACK App Initialized. Version %d.%d.%d.%d", ATTACK_MAJOR_VERSION,
                               ATTACK_MINOR_VERSION, ATTACK_REVISION, ATTACK_MISSION_REV);
    if (status != CFE_SUCCESS)
    {
        CFE_ES_WriteToSysLog("ATTACK: Error sending initialization event: 0x%08X\n", (unsigned int)status);
    }
    return status;
}

/*
** Process packets received on the ATTACK command pipe
*/
void ATTACK_ProcessCommandPacket(void)
{
    CFE_SB_MsgId_t MsgId = CFE_SB_INVALID_MSG_ID;
    CFE_MSG_GetMsgId(ATTACK_AppData.MsgPtr, &MsgId);
    switch (CFE_SB_MsgIdToValue(MsgId))
    {
        /*
        ** Ground Commands with command codes fall under the ATTACK_CMD_MID (Message ID)
        */
        case ATTACK_CMD_MID:
            ATTACK_ProcessGroundCommand();
            break;

        /*
        ** Housekeeping requests with command codes fall under the ATTACK_REQ_HK_MID (Message ID)
        */
        case ATTACK_REQ_HK_MID:
            ATTACK_ProcessTelemetryRequest();
            break;

        /*
        ** Update science pass information
        ** TODO: This is specific to the attack application, remove if using template generator
        */
        case MGR_HK_TLM_MID:
            ATTACK_ProcessMgrHk();
            break;

        /*
        ** TODO: Add additional message IDs as needed
        */




        /*
        ** All other invalid messages that this app doesn't recognize,
        ** increment the command error counter and log as an error event.
        */
        default:
            /* Increment the command error counter upon receipt of an invalid command packet */
            ATTACK_AppData.HkTelemetryPkt.CommandErrorCount++;

            /* Send event failure to the console*/
            CFE_EVS_SendEvent(ATTACK_PROCESS_CMD_ERR_EID, CFE_EVS_EventType_ERROR,
                              "ATTACK: Invalid command packet, MID = 0x%x", CFE_SB_MsgIdToValue(MsgId));
            break;
    }
    return;
}

/*
** Process ground commands
** TODO: Add additional commands required by the specific component
*/
void ATTACK_ProcessGroundCommand(void)
{
    CFE_SB_MsgId_t    MsgId       = CFE_SB_INVALID_MSG_ID;
    CFE_MSG_FcnCode_t CommandCode = 0;

    /*
    ** MsgId is only needed if the command code is not recognized. See default case
    */
    CFE_MSG_GetMsgId(ATTACK_AppData.MsgPtr, &MsgId);

    /*
    ** Ground Commands have a command code (_CC) associated with them
    ** Pull this command code from the message and then process
    */
    CFE_MSG_GetFcnCode(ATTACK_AppData.MsgPtr, &CommandCode);
    switch (CommandCode)
    {
        /*
        ** NOOP Command
        */
        case ATTACK_NOOP_CC:
            /*
            ** Verify the command length immediately after CC identification
            */
            if (ATTACK_VerifyCmdLength(ATTACK_AppData.MsgPtr, sizeof(ATTACK_NoArgs_cmd_t)) == OS_SUCCESS)
            {
#ifdef ATTACK_CFG_DEBUG
                OS_printf("ATTACK: ATTACK_NOOP_CC received \n");
#endif

                /* Do any necessary checks, none for a NOOP */

                /* Increment command success or error counter, NOOP can only be successful */
                ATTACK_AppData.HkTelemetryPkt.CommandCount++;

                /* Do the action, none for a NOOP */

                /* Increment device success or error counter, none for NOOP as application only */

                /* Send event success or failure to the console, NOOP can only be successful */
                CFE_EVS_SendEvent(ATTACK_CMD_NOOP_INF_EID, CFE_EVS_EventType_INFORMATION,
                                  "ATTACK: NOOP command received");
            }
            break;

        /*
        ** Reset Counters Command
        */
        case ATTACK_RESET_COUNTERS_CC:
            if (ATTACK_VerifyCmdLength(ATTACK_AppData.MsgPtr, sizeof(ATTACK_NoArgs_cmd_t)) == OS_SUCCESS)
            {
#ifdef ATTACK_CFG_DEBUG
                OS_printf("ATTACK: ATTACK_RESET_COUNTERS_CC received \n");
#endif
                ATTACK_ResetCounters();
            }
            break;

        /*
        ** Enable Command
        */
        case ATTACK_ENABLE_CC:
            if (ATTACK_VerifyCmdLength(ATTACK_AppData.MsgPtr, sizeof(ATTACK_NoArgs_cmd_t)) == OS_SUCCESS)
            {
#ifdef ATTACK_CFG_DEBUG
                OS_printf("ATTACK: ATTACK_ENABLE_CC received \n");
#endif
                ATTACK_Enable();
            }
            break;

        /*
        ** Disable Command
        */
        case ATTACK_DISABLE_CC:
            if (ATTACK_VerifyCmdLength(ATTACK_AppData.MsgPtr, sizeof(ATTACK_NoArgs_cmd_t)) == OS_SUCCESS)
            {
#ifdef ATTACK_CFG_DEBUG
                OS_printf("ATTACK: ATTACK_DISABLE_CC received \n");
#endif
                ATTACK_Disable();
            }
            break;

        /*
        ** Set Configuration Command
        ** Note that this is an example of a command that has additional arguments
        */
        case ATTACK_CONFIG_CC:
            if (ATTACK_VerifyCmdLength(ATTACK_AppData.MsgPtr, sizeof(ATTACK_Config_cmd_t)) == OS_SUCCESS)
            {
#ifdef ATTACK_CFG_DEBUG
                OS_printf("ATTACK: ATTACK_CONFIG_CC received \n");
#endif
                ATTACK_Configure();
            }
            break;

        case ATTACK_SET_LOAD_CC:
            if (ATTACK_VerifyCmdLength(ATTACK_AppData.MsgPtr, sizeof(ATTACK_SetLoad_cmd_t)) == OS_SUCCESS)
            {
                ATTACK_SetLoad_cmd_t *load_cmd = (ATTACK_SetLoad_cmd_t *)ATTACK_AppData.MsgPtr;
                if (load_cmd->IntervalTicks == 0 ||
                    load_cmd->IntervalTicks > ATTACK_HK_FLOOD_MAX_INTERVAL_TICKS || load_cmd->Burst == 0 ||
                    load_cmd->Burst > ATTACK_HK_FLOOD_MAX_BURST)
                {
                    ATTACK_AppData.HkTelemetryPkt.CommandErrorCount++;
                    CFE_EVS_SendEvent(ATTACK_LOAD_PARAM_ERR_EID, CFE_EVS_EventType_ERROR,
                                      "ATTACK: invalid telemetry load interval=%lu burst=%lu",
                                      (unsigned long)load_cmd->IntervalTicks, (unsigned long)load_cmd->Burst);
                }
                else
                {
                    ATTACK_AppData.hk_flood_interval_ticks = load_cmd->IntervalTicks;
                    ATTACK_AppData.hk_flood_burst          = load_cmd->Burst;
                    ATTACK_AppData.hk_flood_sent           = 0;
                    ATTACK_AppData.hk_flood_transmit_ok    = 0;
                    ATTACK_AppData.hk_flood_transmit_error = 0;
                    ATTACK_AppData.hk_flood_on             = true;
                    ATTACK_AppData.HkTelemetryPkt.CommandCount++;
                    CFE_EVS_SendEvent(ATTACK_LOAD_START_INF_EID, CFE_EVS_EventType_INFORMATION,
                                      "ATTACK: telemetry load started interval=%lu burst=%lu",
                                      (unsigned long)load_cmd->IntervalTicks, (unsigned long)load_cmd->Burst);
                }
            }
            break;

        case ATTACK_STOP_LOAD_CC:
            if (ATTACK_VerifyCmdLength(ATTACK_AppData.MsgPtr, sizeof(ATTACK_NoArgs_cmd_t)) == OS_SUCCESS)
            {
                ATTACK_AppData.hk_flood_on = false;
                ATTACK_RecordLoad("stopped");
                ATTACK_AppData.HkTelemetryPkt.CommandCount++;
                CFE_EVS_SendEvent(ATTACK_LOAD_STOP_INF_EID, CFE_EVS_EventType_INFORMATION,
                                  "ATTACK: telemetry load stopped after %lu packets",
                                  (unsigned long)ATTACK_AppData.hk_flood_sent);
                ATTACK_TransmitLoadHousekeeping();
            }
            break;

        /*
        ** TODO: Edit and add more command codes as appropriate for the application
        */

        /*
        ** Invalid Command Codes
        */
        default:
            /* Increment the command error counter upon receipt of an invalid command */
            ATTACK_AppData.HkTelemetryPkt.CommandErrorCount++;

            /* Send invalid command code failure to the console */
            CFE_EVS_SendEvent(ATTACK_CMD_ERR_EID, CFE_EVS_EventType_ERROR,
                              "ATTACK: Invalid command code for packet, MID = 0x%x, cmdCode = 0x%x",
                              CFE_SB_MsgIdToValue(MsgId), CommandCode);
            break;
    }
    return;
}

/*
** Process Telemetry Request - Triggered in response to a telemetry request
*/
void ATTACK_ProcessTelemetryRequest(void)
{
    CFE_SB_MsgId_t    MsgId       = CFE_SB_INVALID_MSG_ID;
    CFE_MSG_FcnCode_t CommandCode = 0;

    /* MsgId is only needed if the command code is not recognized. See default case */
    CFE_MSG_GetMsgId(ATTACK_AppData.MsgPtr, &MsgId);

    /* Pull this command code from the message and then process */
    CFE_MSG_GetFcnCode(ATTACK_AppData.MsgPtr, &CommandCode);
    switch (CommandCode)
    {
        case ATTACK_REQ_HK_TLM:
            ATTACK_ReportHousekeeping();
            break;

        case ATTACK_REQ_DATA_TLM:
            ATTACK_ReportDeviceTelemetry();
            break;

        /*
        ** TODO: Edit, add, or remove telemetry request codes appropriate for the application
        */

        /*
        ** Invalid Command Codes
        */
        default:
            /* Increment the error counter upon receipt of an invalid command */
            ATTACK_AppData.HkTelemetryPkt.CommandErrorCount++;

            /* Send invalid command code failure to the console */
            CFE_EVS_SendEvent(ATTACK_DEVICE_TLM_ERR_EID, CFE_EVS_EventType_ERROR,
                              "ATTACK: Invalid command code for packet, MID = 0x%x, cmdCode = 0x%x",
                              CFE_SB_MsgIdToValue(MsgId), CommandCode);
            break;
    }
    return;
}

/*
** Report Application Housekeeping
*/
void ATTACK_ReportHousekeeping(void)
{
    int32 status = OS_SUCCESS;

    /* Check that device is enabled */
    if (ATTACK_AppData.HkTelemetryPkt.DeviceEnabled == ATTACK_DEVICE_ENABLED)
    {
        status = ATTACK_RequestHK(&ATTACK_AppData.AttackUart,
                                  (ATTACK_Device_HK_tlm_t *)&ATTACK_AppData.HkTelemetryPkt.DeviceHK);
        if (status == OS_SUCCESS)
        {
            ATTACK_AppData.HkTelemetryPkt.DeviceCount++;
        }
        else
        {
            ATTACK_AppData.HkTelemetryPkt.DeviceErrorCount++;
            CFE_EVS_SendEvent(ATTACK_REQ_HK_ERR_EID, CFE_EVS_EventType_ERROR,
                              "ATTACK: Request device HK reported error %d", status);
        }
    }
    /* Intentionally do not report errors if disabled */

    /* Time stamp and publish housekeeping telemetry. */
    ATTACK_TransmitLoadHousekeeping();
    return;
}

/*
** Collect and Report Device Telemetry
*/
void ATTACK_ReportDeviceTelemetry(void)
{
    int32 status = OS_SUCCESS;

    /* Check that device is enabled */
    if (ATTACK_AppData.HkTelemetryPkt.DeviceEnabled == ATTACK_DEVICE_ENABLED)
    {
        status = ATTACK_RequestData(&ATTACK_AppData.AttackUart,
                                    (ATTACK_Device_Data_tlm_t *)&ATTACK_AppData.DevicePkt.Attack);
        if (status == OS_SUCCESS)
        {
            /* Update packet count */
            ATTACK_AppData.HkTelemetryPkt.DeviceCount++;

            /* Time stamp and publish data telemetry */
            CFE_SB_TimeStampMsg((CFE_MSG_Message_t *)&ATTACK_AppData.DevicePkt);
            CFE_SB_TransmitMsg((CFE_MSG_Message_t *)&ATTACK_AppData.DevicePkt, true);
        }
        else
        {
            ATTACK_AppData.HkTelemetryPkt.DeviceErrorCount++;
            CFE_EVS_SendEvent(ATTACK_REQ_DATA_ERR_EID, CFE_EVS_EventType_ERROR,
                              "ATTACK: Request device data reported error %d", status);
        }

        /* Check device status and act on error */
        if (ATTACK_AppData.HkTelemetryPkt.DeviceHK.DeviceStatus != 0)
        {
            /* Any bit is an error, halting communication until device power cycled */
            ATTACK_Disable();

            /* Send device status error to the console */
            CFE_EVS_SendEvent(ATTACK_REQ_DATA_STATUS_ERR_EID, CFE_EVS_EventType_ERROR,
                              "ATTACK: Request device data reported status error %d",
                              ATTACK_AppData.HkTelemetryPkt.DeviceHK.DeviceStatus);
        }
    }
    /* Intentionally do not report errors if device disabled */
    return;
}

/*
** Ingest science MGR data and save it
** TODO: This is specific to the attack application, remove if using template generator
*/
void ATTACK_ProcessMgrHk(void)
{
    MGR_Hk_tlm_t *pMsg =
        (MGR_Hk_tlm_t *)CFE_SB_GetUserData(ATTACK_AppData.MsgPtr);

    // buffer 저장
    if (ATTACK_AppData.hk_idx < MAX_BUF)
    {
        ATTACK_AppData.hk_pass[ATTACK_AppData.hk_idx] =
            pMsg->SciPassCount;

        ATTACK_AppData.hk_status[ATTACK_AppData.hk_idx] =
            pMsg->ScienceStatus;
     

        ATTACK_AppData.hk_idx++;
    }


}

/*
** Reset all global counter variables
*/
void ATTACK_ResetCounters(void)
{
    /* Do any necessary checks, none for reset counters */

    /* Increment command success or error counter, omitted as action is to reset */

    /* Do the action, clear all global counter variables */
    ATTACK_AppData.HkTelemetryPkt.CommandErrorCount = 0;
    ATTACK_AppData.HkTelemetryPkt.CommandCount      = 0;
    ATTACK_AppData.HkTelemetryPkt.DeviceErrorCount  = 0;
    ATTACK_AppData.HkTelemetryPkt.DeviceCount       = 0;

    /* Increment device success or error counter, none as application only */

    /* Send event success to the console */
    CFE_EVS_SendEvent(ATTACK_CMD_RESET_INF_EID, CFE_EVS_EventType_INFORMATION,
                      "ATTACK: RESET counters command received");
    return;
}

/*
** Enable Component
** TODO: Edit for your specific component implementation
*/
void ATTACK_Enable(void)
{
    int32 status = OS_SUCCESS;

    /* Do any necessary checks, confirm that device is currently disabled */
    if (ATTACK_AppData.HkTelemetryPkt.DeviceEnabled == ATTACK_DEVICE_DISABLED)
    {
        /* Increment command success counter */
        ATTACK_AppData.HkTelemetryPkt.CommandCount++;

        /*
        ** Do the action, initialize hardware interface and set enabled
        ** TODO: Make specific to your application depending on protocol in use
        ** Note that other components provide examples for the different protocols
        */
        ATTACK_AppData.AttackUart.deviceString  = ATTACK_CFG_STRING;
        ATTACK_AppData.AttackUart.handle        = ATTACK_CFG_HANDLE;
        ATTACK_AppData.AttackUart.isOpen        = PORT_CLOSED;
        ATTACK_AppData.AttackUart.baud          = ATTACK_CFG_BAUDRATE_HZ;
        ATTACK_AppData.AttackUart.access_option = uart_access_flag_RDWR;

        status = uart_init_port(&ATTACK_AppData.AttackUart);
        if (status == OS_SUCCESS)
        {
            ATTACK_AppData.HkTelemetryPkt.DeviceEnabled = ATTACK_DEVICE_ENABLED;

            /* Increment device success counter */
            ATTACK_AppData.HkTelemetryPkt.DeviceCount++;

            /* Send device event success to the console */
            CFE_EVS_SendEvent(ATTACK_ENABLE_INF_EID, CFE_EVS_EventType_INFORMATION,
                              "ATTACK: Device enabled successfully");
        }
        else
        {
            /* Increment device error counter */
            ATTACK_AppData.HkTelemetryPkt.DeviceErrorCount++;

            /* Send device event failure to the console */
            CFE_EVS_SendEvent(ATTACK_UART_INIT_ERR_EID, CFE_EVS_EventType_ERROR,
                              "ATTACK: Device UART port initialization error %d", status);
        }
    }
    else
    {
        /* Increment command error count */
        ATTACK_AppData.HkTelemetryPkt.CommandErrorCount++;

        /* Send command event failure to the console */
        CFE_EVS_SendEvent(ATTACK_ENABLE_ERR_EID, CFE_EVS_EventType_ERROR,
                          "ATTACK: Device enable failed, already enabled");
    }
    return;
}

/*
** Disable Component
** TODO: Edit for your specific component implementation
*/
void ATTACK_Disable(void)
{
    int32 status = OS_SUCCESS;

    /* Do any necessary checks, confirm that device is currently enabled */
    if (ATTACK_AppData.HkTelemetryPkt.DeviceEnabled == ATTACK_DEVICE_ENABLED)
    {
        /* Increment command success counter */
        ATTACK_AppData.HkTelemetryPkt.CommandCount++;

        /*
        ** Do the action, close hardware interface and set disabled
        ** TODO: Make specific to your application depending on protocol in use
        ** Note that other components provide examples for the different protocols
        */
        status = uart_close_port(&ATTACK_AppData.AttackUart);
        if (status == OS_SUCCESS)
        {
            ATTACK_AppData.HkTelemetryPkt.DeviceEnabled = ATTACK_DEVICE_DISABLED;

            /* Increment device success counter */
            ATTACK_AppData.HkTelemetryPkt.DeviceCount++;

            /* Send device event success to the console */
            CFE_EVS_SendEvent(ATTACK_DISABLE_INF_EID, CFE_EVS_EventType_INFORMATION,
                              "ATTACK: Device disabled successfully");
        }
        else
        {
            /* Increment device error counter */
            ATTACK_AppData.HkTelemetryPkt.DeviceErrorCount++;

            /* Send device event failure to the console */
            CFE_EVS_SendEvent(ATTACK_UART_CLOSE_ERR_EID, CFE_EVS_EventType_ERROR,
                              "ATTACK: Device UART port close error %d", status);
        }
    }
    else
    {
        /* Increment command error count */
        ATTACK_AppData.HkTelemetryPkt.CommandErrorCount++;

        /* Send command event failure to the console */
        CFE_EVS_SendEvent(ATTACK_DISABLE_ERR_EID, CFE_EVS_EventType_ERROR,
                          "ATTACK: Device disable failed, already disabled");
    }
    return;
}

/*
** Configure Component
** TODO: Edit for your specific component implementation
*/
void ATTACK_Configure(void)
{
    int32                status        = OS_SUCCESS;
    int32                device_status = OS_SUCCESS;
    ATTACK_Config_cmd_t *config_cmd    = (ATTACK_Config_cmd_t *)ATTACK_AppData.MsgPtr;

    /* Do any necessary checks, confirm that device is currently enabled */
    if (ATTACK_AppData.HkTelemetryPkt.DeviceEnabled != ATTACK_DEVICE_ENABLED)
    {
        status = OS_ERROR;
        /* Increment command error count */
        ATTACK_AppData.HkTelemetryPkt.CommandErrorCount++;

        /* Send event logging failure of check to the console */
        CFE_EVS_SendEvent(ATTACK_CMD_CONFIG_EN_ERR_EID, CFE_EVS_EventType_ERROR,
                          "ATTACK: Configuration command invalid when device disabled");
    }

    /* Do any necessary checks, confirm valid configuration value */
    if (config_cmd->DeviceCfg == 0xFFFFFFFF) // 4294967295
    {
        status = OS_ERROR;
        /* Increment command error count */
        ATTACK_AppData.HkTelemetryPkt.CommandErrorCount++;

        /* Send event logging failure of check to the console */
        CFE_EVS_SendEvent(ATTACK_CMD_CONFIG_VAL_ERR_EID, CFE_EVS_EventType_ERROR,
                          "ATTACK: Configuration command with value %u is invalid", config_cmd->DeviceCfg);
    }

    if (status == OS_SUCCESS)
    {
        /* Increment command success counter */
        ATTACK_AppData.HkTelemetryPkt.CommandCount++;

        /* Do the action, command device to with a new configuration */
        device_status = ATTACK_CommandDevice(&ATTACK_AppData.AttackUart, ATTACK_DEVICE_CFG_CMD, config_cmd->DeviceCfg);
        if (device_status == OS_SUCCESS)
        {
            /* Increment device success counter */
            ATTACK_AppData.HkTelemetryPkt.DeviceCount++;

            /* Send device event success to the console */
            CFE_EVS_SendEvent(ATTACK_CMD_CONFIG_INF_EID, CFE_EVS_EventType_INFORMATION,
                              "ATTACK: Configuration command received: %u", config_cmd->DeviceCfg);
        }
        else
        {
            /* Increment device error counter */
            ATTACK_AppData.HkTelemetryPkt.DeviceErrorCount++;

            /* Send device event failure to the console */
            CFE_EVS_SendEvent(ATTACK_CMD_CONFIG_DEV_ERR_EID, CFE_EVS_EventType_ERROR,
                              "ATTACK: Configuration command received: %u", config_cmd->DeviceCfg);
        }
    }
    return;
}

/*
** Verify command packet length matches expected
*/
int32 ATTACK_VerifyCmdLength(CFE_MSG_Message_t *msg, uint16 expected_length)
{
    int32             status        = OS_SUCCESS;
    CFE_SB_MsgId_t    msg_id        = CFE_SB_INVALID_MSG_ID;
    CFE_MSG_FcnCode_t cmd_code      = 0;
    size_t            actual_length = 0;

    CFE_MSG_GetSize(msg, &actual_length);
    if (expected_length != actual_length)
    {
        CFE_MSG_GetMsgId(msg, &msg_id);
        CFE_MSG_GetFcnCode(msg, &cmd_code);

        CFE_EVS_SendEvent(ATTACK_LEN_ERR_EID, CFE_EVS_EventType_ERROR,
                          "Invalid msg length: ID = 0x%X,  CC = %d, Len = %ld, Expected = %d",
                          CFE_SB_MsgIdToValue(msg_id), cmd_code, actual_length, expected_length);

        status = OS_ERROR;

        /* Increment the command error counter upon receipt of an invalid command length */
        ATTACK_AppData.HkTelemetryPkt.CommandErrorCount++;
    }
    return status;
}
