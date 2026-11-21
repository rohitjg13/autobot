#!/bin/bash
# Open a ROS 2 Jazzy shell on the Mac that can talk to the Pi.
#   scripts/ros_env.sh          (type `exit` to leave)
# Same as: cd /Users/rohitjg/Desktop/projects/ros2 && pixi shell
# but stays in the current directory and sets the DDS settings below.
export ROS_DOMAIN_ID=0                       # must match the Pi
export RMW_IMPLEMENTATION=rmw_fastrtps_cpp   # Jazzy's default, which the Pi uses too
# Also send discovery straight to the Pi (unicast), in case the phone hotspot
# drops multicast between clients. Harmless if multicast works.
export ROS_STATIC_PEERS=172.20.10.4
exec pixi shell --manifest-path /Users/rohitjg/Desktop/projects/ros2/pixi.toml
