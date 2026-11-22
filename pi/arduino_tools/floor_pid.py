#!/usr/bin/env python3
"""Floor PID test: per gain set, drive forward 1 s then back 1 s (~25 cm) at T counts/frame (ends near the start).
usage: floor_pid.py <T> "Kp:Kd:Ki:Ko:minPwm" [...]   Prints per-side counts per 0.1 s and steady mean/sd."""
import sys, time, statistics, serial
s = serial.Serial("/dev/serial/by-id/usb-1a86_USB_Serial-if00-port0", 57600, timeout=0.1)
time.sleep(2.5); s.reset_input_buffer()
def cmd(c):
    s.write((c + "\r").encode()); return s.readline().decode(errors="replace").strip()
T = int(sys.argv[1])
for gains in sys.argv[2:]:
    assert cmd(f"u {gains}") == "OK", gains
    for sign in (1, -1):
        cmd("r"); t0 = time.time(); nxt = 0.1; prev = [0, 0, 0, 0]; L, R = [], []
        while (t := time.time() - t0) < 1.0:
            v = sign * max(1, round(T * min(1, t / 0.4)))   # 0.4 s ramp: start current browns out the Pi
            cmd(f"m {v} {v}")
            if t >= nxt:
                w = list(map(int, cmd("E").split())); d = [a - b for a, b in zip(w, prev)]; prev = w
                L.append(abs(d[0] + d[2]) / 2); R.append(abs(d[1] + d[3]) / 2); nxt += 0.1
            time.sleep(1/30)
        cmd("m 0 0"); time.sleep(2.0)   # let it stop fully before reversing (reversal = biggest current spike)
        st = lambda x: f"mean {statistics.mean(x[3:]):4.1f} sd {statistics.pstdev(x[3:]):3.1f}"
        print(f"{gains:18} {'fwd' if sign > 0 else 'back'}  L {st(L)} | R {st(R)}  (target {T})  L {[int(v) for v in L]}")
