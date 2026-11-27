#!/bin/bash
# Start the Pi camera (IMX219, Camera Module v2) as a ROS 2 node.
# Uses the Raspberry Pi libcamera fork (~/.local/libcamera-rpi) because Ubuntu's kernel
# camera driver names don't match the stock ROS libcamera. See build_libcamera_rpi.sh.
# usage: start_camera.sh [width] [height]   (default 640x360: imx708 is 16:9, 4:3 crops the sides)     topics: /camera/image_raw(+/compressed)
source /opt/ros/jazzy/setup.bash
source ~/ros2_ws/install/setup.bash
export LD_LIBRARY_PATH=$HOME/.local/libcamera-rpi/lib/aarch64-linux-gnu:$LD_LIBRARY_PATH
exec ros2 run camera_ros camera_node --ros-args \
  -p width:=${1:-640} -p height:=${2:-360} -p frame_id:=camera_link \
  -p orientation:=180 -p AfMode:=2   # mounted upside down; continuous autofocus
