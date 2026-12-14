#!/usr/bin/env python3
import sys, time, base64, hashlib, threading, serial

PORT="COM31"; BAUD=115200

def main():
    local, remote = sys.argv[1], sys.argv[2]
    with open(local,"rb") as f: data=f.read()
    b64 = base64.encodebytes(data).decode("ascii")  # 76-col wrapped
    lines = b64.splitlines()
    ser = serial.Serial(PORT, BAUD, timeout=1, write_timeout=30)

    # background drain so device console/echo never blocks device TX
    stop = threading.Event(); tail = bytearray()
    def drain():
        while not stop.is_set():
            d = ser.read(4096)
            if d:
                tail.extend(d)
                if len(tail) > 8192: del tail[:-8192]
    t = threading.Thread(target=drain, daemon=True); t.start()

    def w(s):
        ser.write(s.encode()); ser.flush()

    w("stty -echo\n"); time.sleep(0.4)
    w("base64 -d > %s <<'B64EOF'\n" % remote)
    n=len(lines)
    for i,ln in enumerate(lines):
        w(ln+"\n")
        if i % 400 == 0:
            time.sleep(0.05)  # periodic breather
        else:
            time.sleep(0.0015)
        if i % 4000 == 0:
            print("  %d/%d lines" % (i,n), flush=True)
    w("B64EOF\n")
    time.sleep(1.0)
    w("stty echo; echo PUSHDONE_$(wc -c < %s)\n" % remote)
    time.sleep(2.0)
    stop.set(); time.sleep(0.3); ser.close()
    out = tail.decode("ascii","replace")
    print("tail:", out[-200:])
    print("local bytes:", len(data), "md5:", hashlib.md5(data).hexdigest())

main()
