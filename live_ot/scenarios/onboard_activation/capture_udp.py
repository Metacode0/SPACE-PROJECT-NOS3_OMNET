"""Local output capture only: no inference of CCSDS packet loss from frame counts."""
import json
import socket
import sys
import time
with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as sock,open(sys.argv[1],'w',buffering=1) as f:
    sock.bind(('127.0.0.1',20500));sock.settimeout(80)
    while True:
        try:data,_=sock.recvfrom(65535)
        except socket.timeout:break
        f.write(json.dumps({'monotonic_s':time.monotonic(),'bytes':len(data),'hex':data.hex()})+'\n')
