#!/usr/bin/env python3
import sys, time, base64, hashlib, serial

PORT="COM31"; BAUD=115200

def main():
    remote, local = sys.argv[1], sys.argv[2]
    ser = serial.Serial(PORT, BAUD, timeout=1)
    ser.reset_input_buffer()
    time.sleep(0.3); ser.reset_input_buffer()
    # markers built from a var so the command text itself never contains them
    cmd = "M=QQ; echo ${M}HEAD; base64 %s; echo ${M}TAIL\n" % remote
    ser.write(cmd.encode()); ser.flush()
    START, END = "QQHEAD", "QQTAIL"
    buf = bytearray()
    deadline = time.time() + 420
    got_end = False
    last = time.time()
    while time.time() < deadline:
        chunk = ser.read(65536)
        if chunk:
            buf += chunk
            last = time.time()
            if b"QQTAIL" in buf:
                got_end = True
                break
        else:
            if time.time() - last > 20:
                break
    ser.close()
    text = buf.decode("ascii", "replace")
    if START not in text or END not in text:
        print("MARKERS MISSING. got_end=%s bytes=%d" % (got_end, len(buf)))
        print(text[:300]); print("..."); print(text[-300:]); return
    body = text.split(START,1)[1].split(END,1)[0]
    # keep only valid base64 chars/newlines
    b64 = "".join(c for c in body if c in
        "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/=\n")
    data = base64.b64decode("".join(b64.split()))
    with open(local,"wb") as f: f.write(data)
    print("wrote", local, "bytes:", len(data), "md5:", hashlib.md5(data).hexdigest())

main()
