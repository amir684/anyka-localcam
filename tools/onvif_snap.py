#!/usr/bin/env python3
import sys, base64, hashlib, os, datetime, urllib.request, re

import sys as _sys
IP=(_sys.argv[1] if len(_sys.argv)>1 else "192.168.1.10"); PORT=8999; USER="admin"; PW="admin"
print("usage: onvif_snap.py <camera-ip> [PROFILE_000]", file=_sys.stderr) if len(_sys.argv)<2 else None

def wss():
    nonce=os.urandom(16)
    created=datetime.datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ")
    digest=base64.b64encode(hashlib.sha1(nonce+created.encode()+PW.encode()).digest()).decode()
    n64=base64.b64encode(nonce).decode()
    return ("""<wsse:Security xmlns:wsse="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-secext-1.0.xsd" xmlns:wsu="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-utility-1.0.xsd"><wsse:UsernameToken><wsse:Username>%s</wsse:Username><wsse:Password Type="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-username-token-profile-1.0#PasswordDigest">%s</wsse:Password><wsse:Nonce>%s</wsse:Nonce><wsu:Created>%s</wsu:Created></wsse:UsernameToken></wsse:Security>"""
            % (USER,digest,n64,created))

def call(path, body):
    env=('<?xml version="1.0" encoding="UTF-8"?>'
         '<s:Envelope xmlns:s="http://www.w3.org/2003/05/soap-envelope">'
         '<s:Header>%s</s:Header><s:Body>%s</s:Body></s:Envelope>'%(wss(),body))
    for ep in ("/onvif/media_service","/onvif/media","/onvif/device_service","/onvif/Media"):
        try:
            req=urllib.request.Request("http://%s:%d%s"%(IP,PORT,ep),
                data=env.encode(),
                headers={"Content-Type":'application/soap+xml; charset=utf-8'})
            r=urllib.request.urlopen(req,timeout=8).read().decode("utf-8","replace")
            return ep, r
        except Exception as e:
            last=str(e)
    return None, last

prof=sys.argv[2] if len(sys.argv)>2 else "PROFILE_000"
body=('<trt:GetSnapshotUri xmlns:trt="http://www.onvif.org/ver10/media/wsdl">'
      '<trt:ProfileToken>%s</trt:ProfileToken></trt:GetSnapshotUri>'%prof)
ep,resp=call("media",body)
print("endpoint:",ep)
m=re.search(r"<[^>]*Uri>([^<]+)<",resp or "")
print("SnapshotUri:", m.group(1) if m else "(none)")
if not m: print(resp[:600] if resp else "no response")
