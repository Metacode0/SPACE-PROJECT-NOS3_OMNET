/*******************************************************************************
** File: attack_device.h
**
** Purpose:
**   This is the header file for the ATTACK device.
**
*******************************************************************************/
#ifndef _ATTACK_DEVICE_H_
#define _ATTACK_DEVICE_H_

/*
** Required header files.
*/
#include "device_cfg.h"
#include "hwlib.h"

#ifndef ATTACK_CFG
#include "attack_platform_cfg.h"
#endif

/*
** Type definitions
** TODO: Make specific to your application
*/
#define ATTACK_DEVICE_HDR   0xDEAD
#define ATTACK_DEVICE_HDR_0 0xDE
#define ATTACK_DEVICE_HDR_1 0xAD

#define ATTACK_DEVICE_NOOP_CMD     0x00
#define ATTACK_DEVICE_REQ_HK_CMD   0x01
#define ATTACK_DEVICE_REQ_DATA_CMD 0x02
#define ATTACK_DEVICE_CFG_CMD      0x03

#define ATTACK_DEVICE_TRAILER   0xBEEF
#define ATTACK_DEVICE_TRAILER_0 0xBE
#define ATTACK_DEVICE_TRAILER_1 0xEF

#define ATTACK_DEVICE_HDR_TRL_LEN 4
#define ATTACK_DEVICE_CMD_SIZE    9

/*
** ATTACK device housekeeping telemetry definition
*/
typedef struct
{
    uint32_t DeviceCounter;
    uint32_t DeviceConfig;
    uint32_t DeviceStatus;

} __attribute__((packed)) ATTACK_Device_HK_tlm_t;
#define ATTACK_DEVICE_HK_LNGTH sizeof(ATTACK_Device_HK_tlm_t)
#define ATTACK_DEVICE_HK_SIZE  ATTACK_DEVICE_HK_LNGTH + ATTACK_DEVICE_HDR_TRL_LEN

/*
** ATTACK device data telemetry definition
*/
typedef struct
{
    uint32_t DeviceCounter;
    uint16_t DeviceDataX;
    uint16_t DeviceDataY;
    uint16_t DeviceDataZ;

} __attribute__((packed)) ATTACK_Device_Data_tlm_t;
#define ATTACK_DEVICE_DATA_LNGTH sizeof(ATTACK_Device_Data_tlm_t)
#define ATTACK_DEVICE_DATA_SIZE  ATTACK_DEVICE_DATA_LNGTH + ATTACK_DEVICE_HDR_TRL_LEN

/*
** Prototypes
*/
int32_t ATTACK_ReadData(uart_info_t *device, uint8_t *read_data, uint8_t data_length);
int32_t ATTACK_CommandDevice(uart_info_t *device, uint8_t cmd, uint32_t payload);
int32_t ATTACK_RequestHK(uart_info_t *device, ATTACK_Device_HK_tlm_t *data);
int32_t ATTACK_RequestData(uart_info_t *device, ATTACK_Device_Data_tlm_t *data);

#endif /* _ATTACK_DEVICE_H_ */
