"""Talk to pinprobe on the Nano. usage: probe.py monitor <seconds> | probe.py drive <ms> <p,p,...>"""
import sys, time, serial
s = serial.Serial("/dev/ttyUSB0", 115200, timeout=1)
t0 = time.time()
while time.time() - t0 < 6:                      # opening the port resets the Nano
    if b"READY" in s.readline(): break
else: sys.exit("no READY from Nano")
PINS = list(range(2, 14))
if sys.argv[1] == "monitor":
    s.write(b"M250\n"); end = time.time() + float(sys.argv[2])
    while time.time() < end:
        l = s.readline().decode(errors="replace").strip()
        if l.startswith("M"): print(l)
else:
    s.write(f"{"U" if sys.argv[1]=="drivelow" else "T"}{sys.argv[2]} {sys.argv[3]}\n".encode())
    while True:
        l = s.readline().decode(errors="replace").strip()
        if l: print(l)
        if l in ("TDONE", "ERR ms"): break
s.write(b"X\n"); time.sleep(0.2)
