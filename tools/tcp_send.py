#!/usr/bin/env python3
import socket, sys, hashlib, time
host, port, path = sys.argv[1], int(sys.argv[2]), sys.argv[3]
with open(path,"rb") as f: data=f.read()
s=socket.socket(); s.settimeout(60)
s.connect((host,port))
t=time.time(); s.sendall(data); s.shutdown(socket.SHUT_WR)
try:
    while s.recv(4096): pass
except Exception: pass
s.close()
print("sent %d bytes md5 %s in %.1fs" % (len(data), hashlib.md5(data).hexdigest(), time.time()-t))
