#ifndef _ATTACK_CHECKOUT_DEVICE_CFG_H_
#define _ATTACK_CHECKOUT_DEVICE_CFG_H_

/*
** ATTACK Checkout Configuration
*/
#define ATTACK_CFG
/* Note: NOS3 uart requires matching handle and bus number */
#define ATTACK_CFG_STRING      "/dev/usart_16"
#define ATTACK_CFG_HANDLE      16
#define ATTACK_CFG_BAUDRATE_HZ 115200
#define ATTACK_CFG_MS_TIMEOUT  250
#define ATTACK_CFG_DEBUG

#endif /* _ATTACK_CHECKOUT_DEVICE_CFG_H_ */
