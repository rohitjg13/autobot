#!/bin/bash
# Copy the Pi side of this repo to the Pi, optionally build it there.
#   scripts/sync_to_pi.sh            copy only
#   scripts/sync_to_pi.sh --build    copy, then colcon build on the Pi
set -euo pipefail
PI=${PI:-rohitjg@autobot.local}   # mDNS name: the hotspot hands the Pi a different IP at times
cd "$(dirname "$0")/.."   # repo root

run() { echo "+ $*"; "$@"; }
RSYNC=(rsync -ai --exclude __pycache__ --exclude '*.pyc')

# One rsync per package so --delete stays inside our packages; the Pi's other
# packages in ~/ros2_ws/src (ydlidar_ros2_driver, camera_ros, YDLidar-SDK) are untouched.
for pkg in pi/ros2_ws/src/*/; do
  run "${RSYNC[@]}" --delete "$pkg" "$PI:ros2_ws/src/$(basename "$pkg")/"
done
run "${RSYNC[@]}" pi/ros2_ws/scripts/ "$PI:ros2_ws/scripts/"
run "${RSYNC[@]}" pi/arduino_tools/ "$PI:arduino/"
run "${RSYNC[@]}" PINMAP.md "$PI:arduino/"
run "${RSYNC[@]}" pi/camera/ "$PI:camera/"

if [ "${1:-}" = "--build" ]; then
  # camera_ros is skipped: it needs special flags (pi/camera/build_camera_ros.sh).
  # 4 GB Pi swaps on parallel C++ builds: one package at a time, 2 compiler jobs.
  run ssh "$PI" 'source /opt/ros/jazzy/setup.bash && cd ~/ros2_ws &&
    MAKEFLAGS=-j2 colcon build --symlink-install --packages-skip camera_ros --parallel-workers 1'
fi
echo "done"
