#!/usr/bin/env python3
"""Step-test the Nano's speed PID for several gain sets (wheels must be off the ground).
usage: pid_test.py <target ticks/frame> "Kp:Kd:Ki:Ko:minPwm" ["Kp:Kd:Ki:Ko:minPwm" ...]
Sends 'm' every 0.1 s like ROS would, samples encoders every 0.5 s, prints edges/s per side.
Target T ticks/frame at the firmware's 10 Hz loop = T*10 edges/s."""
import sys, time, statistics, serial

s = serial.Serial("/dev/serial/by-id/usb-1a86_USB_Serial-if00-port0", 57600, timeout=1)
time.sleep(2.5)                      # port open resets the Nano; gains reset to defaults too
s.reset_input_buffer()

def cmd(c):
    s.write((c + "\r").encode())
    return s.readline().decode(errors="replace").strip()

target = int(sys.argv[1])
for gains in sys.argv[2:]:
    assert cmd(f"u {gains}") == "OK", f"bad gains {gains}"
    cmd("r")
    rows, prev, t0, next_sample = [], (0, 0), time.time(), 0.5
    while (t := time.time() - t0) < 4.0:
        cmd(f"m {target} {target}")
        if t >= next_sample:
            l, r = map(int, cmd("e").split())
            rows.append(((l - prev[0]) * 2, (r - prev[1]) * 2))
            prev, next_sample = (l, r), next_sample + 0.5
        time.sleep(0.1)
    cmd("m 0 0")
    L = [a for a, _ in rows]; R = [b for _, b in rows]
    tail = lambda xs: xs[len(xs) // 2:]            # last ~2 s = "steady state"
    print(f"{gains:18s} L {L}  R {R}")
    print(f"{'':18s} steady: L mean {statistics.mean(tail(L)):5.1f} sd {statistics.pstdev(tail(L)):4.1f} | "
          f"R mean {statistics.mean(tail(R)):5.1f} sd {statistics.pstdev(tail(R)):4.1f}   (target {target*10}/s)", flush=True)
    time.sleep(1.5)
