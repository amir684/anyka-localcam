#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
anyka_serial.py — UART control tool for Anyka AK3918 cameras.

Talks to the camera's serial (UART) console from a PC. Used to catch U-Boot,
drop to a root shell (init=/bin/sh), back up flash, and push files.

Prereq (Windows; the USB-TTL adapter shows up as a COM port):
    pip install pyserial
    Close any other serial monitor first — only one program can own the port.
    Defaults to COM31 @ 115200 (override with --port / env ANYKA_PORT).

Everything is appended to ./session.log.

Subcommands:
  monitor                      stream the console to screen+log (Ctrl-C to stop)
  interrupt [--secs 8]         flood newlines to catch the ~1s U-Boot autoboot
                               window; power-cycle the camera as you start it
  send "cmd" [--wait 2]        send one line, wait, print+log the response
  send "" --wait 1             send a bare Enter (re-show the prompt)
  raw "text" [--wait 2]        like send but append no line ending

Options: --port COM31  --baud 115200  --eol crlf|lf|cr|none

U-Boot on these units is unlocked; the autoboot prompt is `anyka$` (or `anyka#`).
NEVER run `saveenv` — keep every bootargs change to a single boot. See the
project README for the full de-clouding procedure and recovery notes.
"""

import argparse
import os
import sys
import time

try:
    import serial  # pyserial
except ImportError:
    sys.exit("pyserial is not installed.  Run:  pip install pyserial")

DEFAULT_PORT = os.environ.get("ANYKA_PORT", "COM31")
DEFAULT_BAUD = int(os.environ.get("ANYKA_BAUD", "115200"))
LOGFILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "session.log")

EOL_MAP = {"crlf": b"\r\n", "lf": b"\n", "cr": b"\r", "none": b""}


def log(data: bytes):
    """Append raw bytes to the transcript log."""
    try:
        with open(LOGFILE, "ab") as f:
            f.write(data)
    except Exception:
        pass


def open_port(port: str, baud: int) -> serial.Serial:
    ser = serial.Serial()
    ser.port = port
    ser.baudrate = baud
    ser.bytesize = serial.EIGHTBITS
    ser.parity = serial.PARITY_NONE
    ser.stopbits = serial.STOPBITS_ONE
    ser.timeout = 0.1
    # Hold control lines steady so opening the port does not pulse-reset the
    # target the way it would an ESP/Arduino.
    ser.rtscts = False
    ser.dsrdtr = False
    ser.open()
    try:
        ser.dtr = False
        ser.rts = False
    except Exception:
        pass
    return ser


def drain(ser: serial.Serial, idle: float = 0.5, maxwait: float = 3.0) -> bytes:
    """Read until the line goes quiet for `idle` seconds (or maxwait total)."""
    out = bytearray()
    start = time.time()
    last = time.time()
    while True:
        chunk = ser.read(4096)
        if chunk:
            out += chunk
            last = time.time()
        else:
            if time.time() - last >= idle:
                break
        if time.time() - start >= maxwait:
            break
    return bytes(out)


def show(data: bytes):
    sys.stdout.buffer.write(data)
    sys.stdout.flush()
    log(data)


def cmd_monitor(args):
    ser = open_port(args.port, args.baud)
    print(f"[monitor] {args.port} @ {args.baud} — Ctrl-C to stop\n", flush=True)
    try:
        while True:
            chunk = ser.read(4096)
            if chunk:
                show(chunk)
    except KeyboardInterrupt:
        print("\n[monitor] stopped", flush=True)
    finally:
        ser.close()


def cmd_interrupt(args):
    eol = EOL_MAP[args.eol] or b"\n"
    ser = open_port(args.port, args.baud)
    print(f"[interrupt] POWER-CYCLE THE CAMERA NOW. Flooding Enter for "
          f"{args.secs}s on {args.port}...", flush=True)
    end = time.time() + args.secs
    try:
        while time.time() < end:
            ser.write(eol)
            chunk = ser.read(256)
            if chunk:
                show(chunk)
            time.sleep(0.02)
        # settle, then poke the prompt once and read what comes back
        time.sleep(0.2)
        ser.reset_input_buffer()
        ser.write(eol)
        resp = drain(ser, idle=0.6, maxwait=3.0)
        print("\n----- response -----", flush=True)
        show(resp if resp else b"(nothing)\n")
        print("\n--------------------", flush=True)
        if b"anyka#" in resp or b"=>" in resp or b"#" in resp:
            print("[interrupt] looks like you are AT the U-Boot prompt. "
                  "Next:  python anyka_serial.py send \"printenv\"", flush=True)
        else:
            print("[interrupt] no clear prompt. Retry: start this command "
                  "FIRST, then power-cycle. The window is ~1s.", flush=True)
    finally:
        ser.close()


def cmd_send(args, append_eol=True):
    eol = EOL_MAP[args.eol] if append_eol else b""
    payload = args.text.encode("utf-8", "replace") + eol
    ser = open_port(args.port, args.baud)
    try:
        log(b"\n>>> " + payload)
        ser.reset_input_buffer()
        ser.write(payload)
        ser.flush()
        resp = drain(ser, idle=0.5, maxwait=max(args.wait, 0.6))
        # if the user asked for a long wait, keep reading up to it
        if args.wait > 3.0:
            resp += drain(ser, idle=0.8, maxwait=args.wait)
        show(resp if resp else b"(no response)\n")
    finally:
        ser.close()


def main():
    p = argparse.ArgumentParser(description="Anyka AK3918EV330 UART control tool")
    p.add_argument("--port", default=DEFAULT_PORT)
    p.add_argument("--baud", type=int, default=DEFAULT_BAUD)
    p.add_argument("--eol", choices=list(EOL_MAP), default="crlf")
    sub = p.add_subparsers(dest="cmd", required=True)

    sub.add_parser("monitor")

    pi = sub.add_parser("interrupt")
    pi.add_argument("--secs", type=float, default=8.0)

    ps = sub.add_parser("send")
    ps.add_argument("text")
    ps.add_argument("--wait", type=float, default=2.0)

    pr = sub.add_parser("raw")
    pr.add_argument("text")
    pr.add_argument("--wait", type=float, default=2.0)

    args = p.parse_args()
    if args.cmd == "monitor":
        cmd_monitor(args)
    elif args.cmd == "interrupt":
        cmd_interrupt(args)
    elif args.cmd == "send":
        cmd_send(args, append_eol=True)
    elif args.cmd == "raw":
        cmd_send(args, append_eol=False)


if __name__ == "__main__":
    main()
