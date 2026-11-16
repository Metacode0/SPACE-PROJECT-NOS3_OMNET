package dtwin.space;

import inet.applications.contract.IApp;

// 안테나 지향 명령 수신(UDP). "POINT 방위 앙각" / "STOW". 안테나 제어기(ACU) 컨테이너가 보낸다.
simple DtAntennaControlApp like IApp
{
    parameters:
        @class(dtwin::DtAntennaControlApp);
        @display("i=block/control");
        int localPort = default(5201);
        string mountModule = default("^.mount");
    gates:
        input socketIn;
        output socketOut;
}
