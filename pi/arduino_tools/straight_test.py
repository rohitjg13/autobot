#!/usr/bin/env python3
"""Drive straight with the Nano PID (soft start), then back; per-wheel counts + gyro yaw for each leg.
usage: straight_test.py [metres=0.5] [ticks/frame=6]   (robot on the floor, ROS stopped)
Equal counts on all wheels but a gyro turn => mechanical (tyre size / slip), not the PID."""
import sys, time, math, threading, serial
sys.path.insert(0, "/home/rohitjg/ros2_ws/scripts")
from mpu6500_node import convert, open_imu
dist = float(sys.argv[1]) if len(sys.argv) > 1 else 0.5
tpf = int(sys.argv[2]) if len(sys.argv) > 2 else 6
M_PER_COUNT = math.pi * 0.0865 / 40
bus, ADDR = open_imu()
yaw, stop, ready = 0.0, False, threading.Event()
def imu():
    global yaw
    n = 100                                   # re-zero gyro z, robot still
    bz = sum(convert(bus.read_i2c_block_data(ADDR, 0x3B, 14))[1][2] for _ in range(n)) / n
    ready.set(); t = time.time()
    while not stop:
        gz = convert(bus.read_i2c_block_data(ADDR, 0x3B, 14))[1][2] - bz
        now = time.time(); yaw += gz * (now - t); t = now
        time.sleep(0.004)
s = serial.Serial("/dev/serial/by-id/usb-1a86_USB_Serial-if00-port0", 57600, timeout=1)
time.sleep(2.5); s.reset_input_buffer()
def cmd(c): s.write((c + "\r").encode()); return s.readline().decode().strip()
th = threading.Thread(target=imu); th.start(); ready.wait()
for sign, name in ((1, "forward"), (-1, "back")):
    cmd("r"); y0 = yaw; t0 = time.time()
    try:
        while (t := time.time() - t0) < 6:
            v = sign * max(1, round(tpf * min(1, t / 0.4)))   # soft start: inrush browns out the Pi
            cmd(f"m {v} {v}")
            w = list(map(int, cmd("E").split()))
            if sum(map(abs, w)) / 4 * M_PER_COUNT >= dist: break
            time.sleep(0.1)
    finally:
        cmd("m 0 0")
    time.sleep(1.5)                           # coast + settle (and a pause before reversing)
    w = list(map(int, cmd("E").split()))
    print(f"{name:7} FL FR RL RR {w}  = {[round(c * M_PER_COUNT, 3) for c in w]} m"
          f"  gyro yaw {math.degrees(yaw - y0):+.1f} deg (+ = left)")
stop = True; th.join()
