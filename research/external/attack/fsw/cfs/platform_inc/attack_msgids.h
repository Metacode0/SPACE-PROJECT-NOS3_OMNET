/************************************************************************
** File:
**   $Id: attack_msgids.h  $
**
** Purpose:
**  Define ATTACK Message IDs
**
*************************************************************************/
#ifndef _ATTACK_MSGIDS_H_
#define _ATTACK_MSGIDS_H_

/*
** CCSDS V1 Command Message IDs (MID) must be 0x18xx
*/
#define ATTACK_CMD_MID 0x19F0

/*
** This MID is for commands telling the app to publish its telemetry message
*/
#define ATTACK_REQ_HK_MID 0x19F1

/*
** CCSDS V1 Telemetry Message IDs must be 0x08xx
*/
#define ATTACK_HK_TLM_MID     0x09F0
#define ATTACK_DEVICE_TLM_MID 0x09F1

#endif /* _ATTACK_MSGIDS_H_ */
