#!/usr/bin/env python3
"""Run one named motor test step on the Nano (pinprobe sketch) for 2 s, then stop.
usage: step.py <name> [ms]    names: d8 d9 left right   (or a raw spec like "6=0 7=1")
All motor pins idle HIGH (= enabled + braked); a step pulls one direction pin LOW."""
import os, sys, subprocess
BASE = "5=1 6=1 7=1 8=1 9=1 10=1 11=1 12=1"
STEPS = {"d8": "8=0", "d9": "9=0", "left": "11=0", "right": "6=0"}
name = sys.argv[1]; ms = sys.argv[2] if len(sys.argv) > 2 else "2000"
spec = f"{BASE} {STEPS.get(name, name)}"
here = os.path.dirname(os.path.abspath(__file__))
sys.exit(subprocess.call([sys.executable, f"{here}/combo.py", spec], env={**os.environ, "MS": ms}))
