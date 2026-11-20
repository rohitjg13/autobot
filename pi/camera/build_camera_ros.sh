#!/bin/bash
# Rebuild camera_ros (0.7.0, same as the apt package) against the Raspberry Pi libcamera fork
# in ~/.local/libcamera-rpi. The apt camera_ros is linked to upstream libcamera, whose ABI
# differs ("undefined symbol ... generateConfiguration"). The workspace copy overrides apt.
source /opt/ros/jazzy/setup.bash   # before set -u: ROS setup scripts use unset variables
set -euo pipefail
LC=$HOME/.local/libcamera-rpi
cd ~/ros2_ws/src
[ -d camera_ros ] || git clone -q --depth 1 -b 0.7.0 https://github.com/christianrauch/camera_ros.git
# rpi fork dropped libcamera::dynamic_extent (it's std::span's std::dynamic_extent now)
sed -i 's/libcamera::dynamic_extent/std::dynamic_extent/g' camera_ros/src/*.cpp
export PKG_CONFIG_PATH=$LC/lib/aarch64-linux-gnu/pkgconfig:${PKG_CONFIG_PATH:-}
cd ~/ros2_ws
# The rpi fork deprecates libcamera::Span (-> std::span); camera_ros builds with -Werror.
colcon build --packages-select camera_ros --cmake-args -DCMAKE_BUILD_TYPE=Release \
  -DCMAKE_CXX_FLAGS="-Wno-error=deprecated-declarations"
echo "CAMERA_ROS_DONE"
