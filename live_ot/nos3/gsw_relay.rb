# NOS3 지상 SW(COSMOS) 명령 중계. COSMOS 컨테이너(jn-gsw) 안에서 돈다.
#
# 운용자 명령이 OMNeT++ 망을 지나 COSMOS에 닿게 한다:
#   위성 임무관제(jn-mcs) 셸 ──TCP 7701(INET, 전남 관제망)──▶ 이 중계 ──COSMOS 명령 API(127.0.0.1:7777)──▶ COSMOS
#   ──UDP 6010(C1)──▶ CryptoLib ──우주 링크(S3)──▶ NOS3 radio-sim ──▶ cFS
# COSMOS 명령 API는 컨테이너 안에서만 열려 있어(127.0.0.1:7777), 망 쪽 입구를 이 중계 하나로 둔다.
#
# 한 연결에 한 줄: COSMOS 명령 문자열(예: "CFS_RADIO TO_NOOP"). 한 줄 JSON으로 답한다.
# 위성 상태를 바꾸지 않는 명령만 받는다: 무선 경로 대상(*_RADIO)의 NOOP, 텔레메트리 내려보내기 켜기·다시 시작·멈춤.
# 빈 연결(흐름 판정 탐침)은 답 없이 닫는다. 받은 명령은 모두 표준 출력(docker logs jn-gsw)에 남는다.
#
#   nos3.sh relay        # 띄우기(nos3.sh up이 함께 띄운다)
require 'socket'
require 'json'
require 'timeout'
require 'cosmos'
require 'cosmos/script'

PORT = Integer(ENV.fetch('DT_RELAY_PORT', '7701'))
ALLOWED = [
  /\A[A-Z0-9_]+_RADIO [A-Z0-9_]*NOOP(_CC)?\z/,                                   # 연결 확인(아무 동작 없음)
  /\ACFS_RADIO TO_ENABLE_OUTPUT with DEST_IP 'radio-sim', DEST_PORT 5011\z/,     # 텔레메트리 내려보내기 켜기
  /\ACFS_RADIO TO_(RESUME|PAUSE)_OUTPUT\z/                                       # 다시 시작·멈춤
].freeze
LOCK = Mutex.new   # COSMOS 스크립트 API 연결은 하나를 같이 쓴다

def stamp
  Time.now.strftime('%H:%M:%S')
end

def handle(client)
  peer = client.peeraddr[3]
  line = Timeout.timeout(5) { client.gets }
  return if line.nil? || line.strip.empty?   # 탐침(연결만 하고 닫음)

  command = line.strip
  reply =
    if ALLOWED.any? { |re| re.match?(command) }
      begin
        LOCK.synchronize { cmd(command) }
        { ok: true, sent: command, at: stamp }
      rescue StandardError => e
        { ok: false, error: e.message.lines.first.to_s.strip, at: stamp }
      end
    else
      { ok: false, error: '허용 목록에 없는 명령이다(NOOP, 텔레메트리 켜기·다시 시작·멈춤만 받는다)', at: stamp }
    end
  puts "#{stamp} relay #{peer} #{command} -> #{reply[:ok] ? 'ok' : reply[:error]}"
  $stdout.flush
  client.puts(JSON.generate(reply))
rescue Timeout::Error, IOError, SystemCallError
  nil
ensure
  client.close unless client.closed?
end

server = TCPServer.new('0.0.0.0', PORT)
puts "#{stamp} relay COSMOS 명령 중계 시작: TCP #{PORT}"
$stdout.flush
loop do
  client = server.accept
  Thread.new(client) { |c| handle(c) }
end
