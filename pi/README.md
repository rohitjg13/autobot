## Pi bringup

Packages in `ros2_ws/src`: `diffdrive_arduino` (vendored from joshnewans/diffdrive_arduino `humble`,
Apache-2.0, patched for this robot), `autobot_description` (URDF), `autobot_bringup` (configs + launch).
`ydlidar_ros2_driver` and `camera_ros` are built separately on the Pi and not in this repo.

Install (once):

    sudo apt install ros-jazzy-ros2-control ros-jazzy-ros2-controllers ros-jazzy-xacro \
      ros-jazzy-robot-state-publisher ros-jazzy-robot-localization libserial-dev \
      ros-jazzy-teleop-twist-keyboard

Copy and build (from the Mac; `scripts/` holds the IMU node the launch file runs):

    rsync -av pi/ros2_ws/src pi/ros2_ws/scripts rohitjg@<pi>:~/ros2_ws/
    # on the Pi:
    cd ~/ros2_ws && colcon build --symlink-install && source install/setup.bash

Run:

    ros2 launch autobot_bringup robot.launch.py              # camera:=true to add the Pi camera

Drive (wheels lifted first!):

    ros2 run teleop_twist_keyboard teleop_twist_keyboard     # publishes Twist on /cmd_vel

Topics: `/scan`, `/imu/data_raw`, `/odometry/filtered` (+ TF odom -> base_link from the EKF),
`/diff_drive_controller/odom` (raw wheel odom), `/joint_states`, `/camera/image_raw`.
`/cmd_vel` (Twist) is relayed to `/diff_drive_controller/cmd_vel` (TwistStamped, which is all Jazzy's controller takes).

Calibration knobs: wheel radius and separation in `autobot_bringup/config/controllers.yaml`;
encoder counts/rev and firmware loop rate in `autobot_description/urdf/autobot.urdf.xacro` (also the `MEASURE:` sensor mounts).
Wheel speeds below ~0.25 m/s stall the motors. Teleop's default turn (1.0 rad/s = 0.12 m/s per wheel)
won't spin in place: press `e` until turn is ~2.3 rad/s.
