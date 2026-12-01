/************************************************************************
** File:
**    attack_events.h
**
** Purpose:
**  Define ATTACK application event IDs
**
*************************************************************************/

#ifndef _ATTACK_EVENTS_H_
#define _ATTACK_EVENTS_H_

/* Standard app event IDs */
#define ATTACK_RESERVED_EID        0
#define ATTACK_STARTUP_INF_EID     1
#define ATTACK_LEN_ERR_EID         2
#define ATTACK_PIPE_ERR_EID        3
#define ATTACK_SUB_CMD_ERR_EID     4
#define ATTACK_SUB_REQ_HK_ERR_EID  5
#define ATTACK_PROCESS_CMD_ERR_EID 6

/* Standard command event IDs */
#define ATTACK_CMD_ERR_EID         10
#define ATTACK_CMD_NOOP_INF_EID    11
#define ATTACK_CMD_RESET_INF_EID   12
#define ATTACK_CMD_ENABLE_INF_EID  13
#define ATTACK_ENABLE_INF_EID      14
#define ATTACK_ENABLE_ERR_EID      15
#define ATTACK_CMD_DISABLE_INF_EID 16
#define ATTACK_DISABLE_INF_EID     17
#define ATTACK_DISABLE_ERR_EID     18

/* Device specific command event IDs */
#define ATTACK_CMD_CONFIG_EN_ERR_EID  20
#define ATTACK_CMD_CONFIG_VAL_ERR_EID 21
#define ATTACK_CMD_CONFIG_INF_EID     22
#define ATTACK_CMD_CONFIG_DEV_ERR_EID 23
#define ATTACK_LOAD_START_INF_EID     24
#define ATTACK_LOAD_STOP_INF_EID      25
#define ATTACK_LOAD_PARAM_ERR_EID     26

/* Standard telemetry event IDs */
#define ATTACK_DEVICE_TLM_ERR_EID 30
#define ATTACK_REQ_HK_ERR_EID     31

/* Device specific telemetry event IDs */
#define ATTACK_REQ_DATA_ERR_EID        32
#define ATTACK_REQ_DATA_STATUS_ERR_EID 33

/* Hardware protocol event IDs */
#define ATTACK_UART_INIT_ERR_EID  40
#define ATTACK_UART_CLOSE_ERR_EID 41

#endif /* _ATTACK_EVENTS_H_ */
