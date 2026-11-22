# Autobot – Arduino Nano pin map

Measured 2026-11-17 with the `pinprobe` sketch (wheels lifted, motor driver powered).

## Motors (L298N-style driver, 2 channels, 2 motors in parallel per side)

| Side  | Enable / speed (PWM) | Forward          | Backward         |
|-------|----------------------|------------------|------------------|
| Left  | D10                  | D11 HIGH, D12 LOW | D11 LOW, D12 HIGH |
| Right | D5                   | D6 HIGH, D7 LOW   | D6 LOW, D7 HIGH   |

- Enable pin LOW = side off (coast). Both direction pins equal = brake.
- Forward and backward both confirmed by eye on both sides.
- Front + rear wheels on each side move together; they can't be driven separately.
- D8, D9: not connected to anything that moves.

## Encoders (optical, single channel – count only, no direction)

| Wheel       | Pin | Notes                                      |
|-------------|-----|--------------------------------------------|
| Front-left  | D13 | Works (D13's on-board LED doesn't stop it)  |
| Front-right | D3  |                                            |
| Rear-left   | D4  |                                            |
| Rear-right  | D2  | Wired, but encoder disc missing (replacement on order) |

- Encoders are powered from the motor driver: with the driver off, they read as floating (50 Hz hum).
- Direction must come from the commanded motor direction, since the encoders can't tell.
- 20-slot discs, both edges counted: **40 counts per wheel turn** (hand check 2026-11-20: 42-44/turn, i.e. a slight over-turn).
  Wheels 86.5 mm diameter (since 2026-11-22; was 80): **6.794 mm per count** (pi*86.5/40). diffdrive_arduino: `enc_counts_per_rev: 40`, wheel radius 0.04325.
- RR disc printed in white filament didn't count (white PLA lets the IR through); blackened 2026-11-21, now 208/5 turns like the others.

## Track width (skid steer)

- Measured wheel spacing 0.22 m; **effective track 0.253 m** (spin_cal.py with gyro, 2026-11-22, after the new FL motor).
  4 spins, alternating CCW/CW: 0.255 0.251 0.257 0.242 (median 0.253; computed with 86.5 mm wheels). CW spins: RR counts ~2x FR (RR slips in reverse).
  Old 0.30 (2026-11-21) was inflated by the weak FL motor scrubbing.
  For diffdrive_controller: `wheel_separation: 0.253`. Re-run if the floor or the tyres change (carpet ≠ tile).
- Front-left motor replaced 2026-11-22 (same model).

## Firmware (`firmware/ROSArduinoBridge`, on the Nano)

Modified ros_arduino_bridge, so it works with ROS 2 `diffdrive_arduino` (set its loop_rate to 10).
Serial 57600, commands end with CR:

| Cmd | Does |
|-----|------|
| `e` | left/right encoder counts (left = avg FL+RL, right = avg FR+RR) |
| `E` | all four wheels: FL FR RL RR |
| `r` | reset encoders |
| `o L R` | raw power -255..255 per side |
| `m L R` | target speed, encoder ticks per 0.1 s frame |
| `u Kp:Kd:Ki:Ko[:minPwm]` | PID gains (+ optional minimum PWM) |

- Motors auto-stop 2 s after the last `o`/`m` command.
- Motors don't turn below ~PWM 120–140, so the PID output is mapped to start at `minPwm` (default 140).
- Usable speed: ~40–90 encoder edges/s per side; slower is stop-start.
- Gains 100:0:0:50, minPwm 140 (tuned 2026-11-21, wheels lifted, all 4 encoders; `RR_ENCODER_FITTED 1`). Since 2026-11-22 `RR_ENCODER_FITTED 0`: RR slips on the floor and over-counted, so the right side uses FR only (robot curved right).
  Open loop at PWM 160, lifted (after re-tightening left motor + FL encoder wires): FL ~75, FR ~93, RL ~79, RR ~100 edges/s.
  If a wheel reads 0 or swings a lot, check its encoder jumper wires first (FL was intermittent).
- Re-checked 2026-11-22 after the new FL motor: L/R means 38/38, 59/63, 80/90 at targets 40/60/90 edges/s. Left tops out ~85 edges/s (~0.58 m/s); Ki=10 closes that gap but makes slow speeds noisier, so gains unchanged. 0.5 m/s cap in controllers.yaml stays.
- Tools open the Nano via `/dev/serial/by-id/usb-1a86_USB_Serial-if00-port0`: ttyUSB0/1 swap with the LiDAR between boots.
- Uploads from the Pi sometimes need several tries (flaky auto-reset); pressing reset as the upload starts helps.

## Test tools (on the Pi, `~/arduino/`)

- Nano runs `pinprobe` (serial 115200): set pins and count encoder edges, no re-upload needed.
- `step.py <d8|d9|left|right|"pin=val ...">` runs one 2-second step, then stops.
- `probe.py monitor <s>` reads all pins passively.
