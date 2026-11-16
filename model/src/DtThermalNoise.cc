#include "DtThermalNoise.h"

#include <cmath>

#include "inet/physicallayer/wireless/common/analogmodel/packetlevel/ScalarNoise.h"
#include "inet/physicallayer/wireless/common/radio/packetlevel/BandListening.h"

namespace dtwin {

using namespace omnetpp;
using namespace inet;
using namespace inet::physicallayer;

Define_Module(DtThermalNoise);

void DtThermalNoise::initialize()
{
    densityDbmPerHz = par("powerDensity");
    noiseFigure = par("noiseFigure");
}

std::ostream& DtThermalNoise::printToStream(std::ostream& stream, int level, int evFlags) const
{
    return stream << "DtThermalNoise, " << densityDbmPerHz << " dBm/Hz, NF " << noiseFigure << " dB";
}

const INoise *DtThermalNoise::computeNoise(const IListening *listening) const
{
    auto band = check_and_cast<const BandListening *>(listening);
    Hz bandwidth = band->getBandwidth();
    double dbm = densityDbmPerHz + 10 * std::log10(bandwidth.get()) + noiseFigure;
    W power = mW(math::dBmW2mW(dbm));
    auto powerFunction = makeShared<math::Boxcar1DFunction<W, simtime_t>>(listening->getStartTime(), listening->getEndTime(), power);
    return new ScalarNoise(listening->getStartTime(), listening->getEndTime(), band->getCenterFrequency(), bandwidth, powerFunction);
}

} // namespace dtwin
