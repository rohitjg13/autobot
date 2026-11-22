#!/bin/bash
# Open a ROS 2 Jazzy shell on the Mac that can talk to the Pi.
#   scripts/ros_env.sh          (type `exit` to leave)
# Same as: cd /Users/rohitjg/Desktop/projects/ros2 && pixi shell
# but stays in the current directory and sets the DDS settings below.
export ROS_DOMAIN_ID=0                       # must match the Pi
export RMW_IMPLEMENTATION=rmw_fastrtps_cpp   # Jazzy's default, which the Pi uses too
# Discovery is unicast (the phone hotspot / macOS drop multicast): to the Pi and to every
# local ROS process. See mac/config/fastdds_peers.xml. (ROS_STATIC_PEERS alone only reached
# the first ~4 processes per host, so Nav2 goals from rviz failed.)
export FASTDDS_DEFAULT_PROFILES_FILE="$(cd "$(dirname "$0")/.." && pwd)/mac/config/fastdds_peers.xml"
unset ROS_STATIC_PEERS
exec pixi shell --manifest-path /Users/rohitjg/Desktop/projects/ros2/pixi.toml
