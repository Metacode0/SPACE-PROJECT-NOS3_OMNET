#include "utgenstub.h"
#include "attack_device.h"

int32_t ATTACK_ReadData(uart_info_t *device, uint8_t *read_data, uint8_t data_length)
{
    UT_GenStub_SetupReturnBuffer(ATTACK_ReadData, int32_t);

    UT_GenStub_AddParam(ATTACK_ReadData, uart_info_t *, device);
    UT_GenStub_AddParam(ATTACK_ReadData, uint8_t *, read_data);
    UT_GenStub_AddParam(ATTACK_ReadData, uint8_t, data_length);

    UT_GenStub_Execute(ATTACK_ReadData, Basic, NULL);

    return UT_GenStub_GetReturnValue(ATTACK_ReadData, int32_t);
}

int32_t ATTACK_CommandDevice(uart_info_t *device, uint8_t cmd, uint32_t payload)
{
    UT_GenStub_SetupReturnBuffer(ATTACK_CommandDevice, int32_t);

    UT_GenStub_AddParam(ATTACK_CommandDevice, uart_info_t *, device);
    UT_GenStub_AddParam(ATTACK_CommandDevice, uint8_t, cmd);
    UT_GenStub_AddParam(ATTACK_CommandDevice, uint32_t, payload);

    UT_GenStub_Execute(ATTACK_CommandDevice, Basic, NULL);

    return UT_GenStub_GetReturnValue(ATTACK_CommandDevice, int32_t);
}

int32_t ATTACK_RequestHK(uart_info_t *device, ATTACK_Device_HK_tlm_t *data)
{
    UT_GenStub_SetupReturnBuffer(ATTACK_RequestHK, int32_t);

    UT_GenStub_AddParam(ATTACK_RequestHK, uart_info_t *, device);
    UT_GenStub_AddParam(ATTACK_RequestHK, ATTACK_Device_HK_tlm_t *, data);

    UT_GenStub_Execute(ATTACK_RequestHK, Basic, NULL);

    return UT_GenStub_GetReturnValue(ATTACK_RequestHK, int32_t);
}

int32_t ATTACK_RequestData(uart_info_t *device, ATTACK_Device_Data_tlm_t *data)
{
    UT_GenStub_SetupReturnBuffer(ATTACK_RequestData, int32_t);

    UT_GenStub_AddParam(ATTACK_RequestData, uart_info_t *, device);
    UT_GenStub_AddParam(ATTACK_RequestData, ATTACK_Device_Data_tlm_t *, data);

    UT_GenStub_Execute(ATTACK_RequestData, Basic, NULL);

    return UT_GenStub_GetReturnValue(ATTACK_RequestData, int32_t);
}
