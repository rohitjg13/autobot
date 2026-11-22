#!/usr/bin/env python3
"""Send commands to the ROSArduinoBridge firmware on the Nano (57600 baud, CR-terminated).
usage: bridge.py "<cmd>" ["<cmd>" | "sleep:<s>"] ...
   e.g. bridge.py b E "o 150 0" sleep:2 E "o 0 0"
cmds: b=baud  e=left/right enc  E=FL FR RL RR enc  r=reset enc  o L R=raw PWM (-255..255)
      m L R=target speed (encoder ticks per 1/10 s frame)  u Kp:Kd:Ki:Ko=PID gains
Motors auto-stop 2 s after the last o/m command."""
import sys, time, serial
s = serial.Serial("/dev/serial/by-id/usb-1a86_USB_Serial-if00-port0", 57600, timeout=1)
time.sleep(2.5)                        # opening the port resets the Nano; wait for bootloader
s.reset_input_buffer()
t0 = time.time()
for c in sys.argv[1:]:
    if c.startswith("sleep:"):
        time.sleep(float(c[6:])); continue
    s.write((c + "\r").encode())
    print(f"[{time.time()-t0:5.2f}s] {c:12s} -> {s.readline().decode(errors="replace").strip()}", flush=True)
