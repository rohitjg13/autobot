#!/usr/bin/env python3
"""Drive straight a set distance open-loop (raw PWM), stopping on encoder distance.
usage: drive_dist.py <cm> [pwm]   (negative cm = backward)
Distance = mean of the wheels that count (a dead encoder reading 0 is ignored).
6.794 mm per count (86.5 mm wheel, 40 counts/turn). Safety stop after 6 s."""
import sys, time, serial
MM_PER_COUNT = 3.14159 * 86.5 / 40
cm, pwm = float(sys.argv[1]), int(sys.argv[2]) if len(sys.argv) > 2 else 155
RAMP_S = 0.8   # soft start: motor inrush browned out the Pi (2026-11-20); drop when the 5V/5A supply is in
target = abs(cm) * 10 / MM_PER_COUNT
sgn = 1 if cm > 0 else -1
s = serial.Serial("/dev/serial/by-id/usb-1a86_USB_Serial-if00-port0", 57600, timeout=1)
time.sleep(2.5); s.reset_input_buffer()
def cmd(c): s.write((c + "\r").encode()); return s.readline().decode().strip()
cmd("r"); t0 = time.time()
try:
    while time.time() - t0 < 6:
        p = int(min(pwm, 120 + (pwm - 120) * (time.time() - t0) / RAMP_S))
        cmd(f"o {sgn*p} {sgn*p}")
        w = [abs(int(x)) for x in cmd("E").split()]
        live = [x for x in w if x] or [0]
        if sum(live) / len(live) >= target: break
        time.sleep(0.05)
finally:
    cmd("o 0 0")
time.sleep(0.3)
w = [abs(int(x)) for x in cmd("E").split()]
print(f"counts FL FR RL RR = {w}  ->  ~{sum(x for x in w if x)/max(1,len([x for x in w if x]))*MM_PER_COUNT/10:.1f} cm, {time.time()-t0:.1f} s")
