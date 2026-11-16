#ifndef DTWIN_DTTHERMALNOISE_H
#define DTWIN_DTTHERMALNOISE_H

#include "inet/common/INETDefs.h"
#include "inet/physicallayer/wireless/common/contract/packetlevel/IBackgroundNoise.h"

namespace dtwin {

/**
 * 열잡음: 잡음 전력 밀도(dBm/Hz)에 수신기 대역폭을 곱한다. 우주 링크처럼 상향(1 MHz)·하향(4 MHz) 대역폭이 다른 수신기가
 * 한 매체에 있을 때 쓴다. INET IsotropicScalarBackgroundNoise는 처음 들은 수신기의 대역폭을 기억해, 대역폭이 다른
 * 수신기가 오면 "Background noise bandwidth doesn't match listening bandwidth"로 멈춘다.
 *   잡음 = powerDensity + 10·log10(대역폭) + noiseFigure   (예: −174 dBm/Hz + 66 dB + 2 dB = −106 dBm @ 4 MHz)
 */
class DtThermalNoise : public omnetpp::cModule, public inet::physicallayer::IBackgroundNoise
{
  protected:
    double densityDbmPerHz = -174;
    double noiseFigure = 2;

    virtual void initialize() override;

  public:
    virtual std::ostream& printToStream(std::ostream& stream, int level, int evFlags = 0) const override;
    virtual const inet::physicallayer::INoise *computeNoise(const inet::physicallayer::IListening *listening) const override;
};

} // namespace dtwin

#endif
