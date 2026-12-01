/************************************************************************
** File:
**   $Id: attack_platform_cfg.h  $
**
** Purpose:
**  Define attack Platform Configuration Parameters
**
** Notes:
**
*************************************************************************/
#ifndef _ATTACK_PLATFORM_CFG_H_
#define _ATTACK_PLATFORM_CFG_H_

/*
** Default ATTACK Configuration
*/
#ifndef ATTACK_CFG
/* Notes:
**   NOS3 uart requires matching handle and bus number
*/
#define ATTACK_CFG_STRING      "usart_41"
#define ATTACK_CFG_HANDLE      41
#define ATTACK_CFG_BAUDRATE_HZ 115200
#define ATTACK_CFG_MS_TIMEOUT  50 /* Max 255 */
/* Note: Debug flag disabled (commented out) by default */
//#define ATTACK_CFG_DEBUG
#endif

#endif /* _ATTACK_PLATFORM_CFG_H_ */
