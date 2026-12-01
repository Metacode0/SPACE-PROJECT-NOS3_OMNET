# Evaluation-only ground observation. Load after CFDP::Transaction, in the server.
# Does not inject commands or change flight-side protection decisions.
require 'json'
require 'base64'
module TestbedCFDPObservation
  def update(pdu)
    received_at = Process.clock_gettime(Process::CLOCK_MONOTONIC)
    result = super
    path = ENV['TESTBED_CFDP_EVIDENCE']
    if path && isdownlink?
      payload = pdu.pduPayload
      event = {monotonic_s: received_at, transaction: @ID, kind: payload.class.name}
      case payload
      when CFDP::PDUMetadata
        event.merge!(source: payload.sourceFileName, destination: payload.destinationFileName, size: payload.fileSize)
      when CFDP::PDUFileData
        event.merge!(offset: payload.offset, data_b64: Base64.strict_encode64(payload.data.pack('C*')))
      when CFDP::PDUEOF
        event.merge!(size: payload.fileSize, checksum: payload.fileChecksum)
      end
      File.open(path, 'a') do |file|
        file.flock(File::LOCK_EX)
        file.puts(JSON.generate(event))
      end
    end
    result
  end
end
CFDP::Transaction.prepend(TestbedCFDPObservation)
