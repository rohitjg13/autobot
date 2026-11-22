#!/usr/bin/env python3
"""Log all 4 encoder counts (FL FR RL RR) once a second to stdout, from a single serial
session (re-opening the port resets the Nano and zeroes the counts).
Use for ticks-per-revolution: run it, turn each wheel exactly N turns by hand, read the counts.
Hand-turned wheels count up whatever the direction (firmware takes direction from the last motor command)."""
import time, serial
s = serial.Serial("/dev/serial/by-id/usb-1a86_USB_Serial-if00-port0", 57600, timeout=1)
time.sleep(2.5); s.reset_input_buffer()
s.write(b"r\r"); s.readline()
while True:
    s.write(b"E\r"); print(time.strftime("%H:%M:%S"), s.readline().decode().strip(), flush=True)
    time.sleep(1)
