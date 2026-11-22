#!/usr/bin/env python3
"""Effective track width for skid steer: spin on the spot, compare wheel travel to the IMU's turn.
usage: spin_cal.py [turns=1] [ticks/frame=6] [track_m=0.22]   (robot on the floor, ~1 m clear)
Spins CCW (left back, right fwd) with the Nano's PID until the encoders say `turns` turns at the
measured track, integrating gyro z (MPU on I2C) as ground truth.
effective track = (right travel - left travel) / angle turned. Ask a human to eyeball the angle too."""
import sys, time, math, threading, serial
sys.path.insert(0, "/home/rohitjg/ros2_ws/scripts")
from mpu6500_node import convert, open_imu
turns = float(sys.argv[1]) if len(sys.argv) > 1 else 1
tpf = int(sys.argv[2]) if len(sys.argv) > 2 else 6
track = float(sys.argv[3]) if len(sys.argv) > 3 else 0.22
M_PER_COUNT = math.pi * 0.0865 / 40
target = turns * math.pi * track / M_PER_COUNT          # counts per side for `turns` at the measured track

yaw, stop = 0.0, False
ready = threading.Event()
try:
    bus, ADDR = open_imu()
except OSError:
    bus = None; print("no IMU: tell me by eye how far it turned")
def imu():
    global yaw
    n = 100                                   # re-zero gyro z (bias drifts per power-up), robot still
    bz = sum(convert(bus.read_i2c_block_data(ADDR, 0x3B, 14))[1][2] for _ in range(n)) / n
    ready.set()
    t = time.time()
    while not stop:
        gz = convert(bus.read_i2c_block_data(ADDR, 0x3B, 14))[1][2] - bz
        now = time.time(); yaw += gz * (now - t); t = now
        time.sleep(0.004)

s = serial.Serial("/dev/serial/by-id/usb-1a86_USB_Serial-if00-port0", 57600, timeout=1)
time.sleep(2.5); s.reset_input_buffer()
def cmd(c): s.write((c + "\r").encode()); return s.readline().decode().strip()
cmd("r")
th = threading.Thread(target=imu if bus else ready.set); th.start(); ready.wait()
t0 = time.time()
try:
    while time.time() - t0 < 20:
        cmd(f"m {-tpf} {tpf}")
        l, r = map(int, cmd("e").split())
        if (abs(l) + abs(r)) / 2 >= target: break
        time.sleep(0.1)
finally:
    cmd("m 0 0")
time.sleep(1.0)                          # let it settle, keep integrating
stop = True; th.join()
w = list(map(int, cmd("E").split())); l, r = map(int, cmd("e").split())
dl, dr = l * M_PER_COUNT, r * M_PER_COUNT
print(f"wheels FL FR RL RR {w}  left {dl:+.3f} m  right {dr:+.3f} m  in {time.time()-t0-1:.1f} s")
if bus: print(f"gyro turned {math.degrees(yaw):.0f} deg  (encoders at 0.22 m track predict {math.degrees((dr-dl)/track):.0f} deg)")
if bus: print(f"effective track = {(dr - dl) / yaw:.3f} m" if abs(yaw) > 0.3 else "barely turned")
else: print(f"encoders at {track} m track predict {math.degrees((dr-dl)/track):.0f} deg; effective track = {(dr-dl):.3f} / (actual turn in rad)")
