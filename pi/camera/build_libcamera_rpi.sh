#!/bin/bash
# Build Raspberry Pi's libcamera fork for the Pi 5 into ~/.local/libcamera-rpi (no sudo needed).
#
# Why: Ubuntu 24.04's raspi kernel names the Pi 5 camera-input (rp1-cfe) entities with
# underscores (rp1-cfe-csi2_ch0); the ROS Jazzy libcamera (upstream 0.7.2) expects hyphens
# (rp1-cfe-csi2-ch0), so it reports "no cameras available". The Raspberry Pi fork (+rpt tags)
# uses the underscore names. Same 0.7.2 base as the ROS package.
set -euo pipefail
TAG=v0.7.2+rpt20261009
PREFIX=$HOME/.local/libcamera-rpi
SRC=$HOME/src/libcamera-rpi
VENV=$HOME/.venvs/libcamera-build

# Ubuntu ships python3 without ensurepip (python3-venv needs sudo), so bootstrap pip ourselves.
if [ ! -x "$VENV/bin/pip" ]; then
  rm -rf "$VENV"
  python3 -m venv --without-pip "$VENV"
  curl -sSL https://bootstrap.pypa.io/get-pip.py -o /tmp/get-pip.py
  "$VENV/bin/python3" /tmp/get-pip.py -q
fi
"$VENV/bin/pip" install -q meson ninja ply pyyaml jinja2
export PATH="$VENV/bin:$PATH"

if [ ! -d "$SRC" ]; then
  git clone -q --depth 1 -b "$TAG" https://github.com/raspberrypi/libcamera.git "$SRC"
fi
cd "$SRC"
meson setup build --wipe --prefix="$PREFIX" --buildtype=release \
  -Dpipelines=rpi/pisp -Dipas=rpi/pisp \
  -Dv4l2=false -Dgstreamer=disabled -Dtest=false -Dlc-compliance=disabled \
  -Dcam=disabled -Dqcam=disabled -Ddocumentation=disabled -Dpycamera=disabled
ninja -C build -j3          # -j3: leave a core free, the 4GB Pi swaps with -j4
ninja -C build install
echo "LIBCAMERA_RPI_DONE $PREFIX"
