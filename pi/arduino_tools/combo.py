"""combo.py "<pin>=<0|1> ..." [ms]  -> set pins, count encoder edges for ms, then everything LOW."""
import sys, time, serial, os
s = serial.Serial("/dev/ttyUSB0", 115200, timeout=5)
t0 = time.time()
while time.time() - t0 < 6:
    if b"READY" in s.readline(): break
else: sys.exit("no READY")
def run(spec, ms=1200):
    for kv in spec.split():
        p, v = kv.split("="); s.write(f"W{p} {v}\n".encode()); r = s.readline().strip(); assert r == b"OK", (kv, r, s.read(200))
    s.write(f"C{ms}\n".encode()); e = s.readline().decode().strip().split("=")[1].split(",")
    e = dict(zip(range(2, 14), map(int, e)))
    return {f"D{p}": e[p] for p in (2, 3, 4, 13)}
for spec in sys.argv[1:]:
    print(f"{spec:55s} -> {run(spec, int(os.environ.get("MS", 1200)))}", flush=True); time.sleep(float(os.environ.get("GAP", 0.6)))
s.write(b"X\n")
