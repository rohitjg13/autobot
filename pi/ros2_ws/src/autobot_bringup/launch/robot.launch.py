"""Autobot on the Pi: description, ros2_control (Nano), EKF, LiDAR, IMU, optional camera.
ros2 launch autobot_bringup robot.launch.py [camera:=true]"""
import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, ExecuteProcess, SetEnvironmentVariable
from launch.conditions import IfCondition
from launch.substitutions import Command, LaunchConfiguration
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue


def generate_launch_description():
    cfg = os.path.join(get_package_share_directory('autobot_bringup'), 'config')
    xacro_file = os.path.join(
        get_package_share_directory('autobot_description'), 'urdf', 'autobot.urdf.xacro')
    robot_description = ParameterValue(Command(['xacro ', xacro_file]), value_type=str)
    controllers = os.path.join(cfg, 'controllers.yaml')
    camera = LaunchConfiguration('camera')

    return LaunchDescription([
        # before any node starts: fast re-send of lost reliable packets (/tf) over the hotspot
        SetEnvironmentVariable('FASTDDS_DEFAULT_PROFILES_FILE', os.path.join(cfg, 'fastdds_pi.xml')),
        DeclareLaunchArgument('camera', default_value='false',
                              description='start the Pi camera (costs CPU/power)'),
        # ponytail: the IMU script stays in ~/ros2_ws/scripts (spin_cal.py imports it from there)
        DeclareLaunchArgument('imu_script',
                              default_value=os.path.expanduser('~/ros2_ws/scripts/mpu6500_node.py')),

        Node(package='robot_state_publisher', executable='robot_state_publisher',
             parameters=[{'robot_description': robot_description}]),
        Node(package='controller_manager', executable='ros2_control_node',
             parameters=[controllers],
             remappings=[('~/robot_description', '/robot_description')],
             output='screen'),
        Node(package='controller_manager', executable='spawner',
             arguments=['joint_state_broadcaster', 'diff_drive_controller']),
        Node(package='autobot_bringup', executable='cmd_vel_relay.py'),
        Node(package='robot_localization', executable='ekf_node', name='ekf_filter_node',
             parameters=[os.path.join(cfg, 'ekf.yaml')]),

        Node(package='ydlidar_ros2_driver', executable='ydlidar_ros2_driver_node',
             name='ydlidar_ros2_driver_node',
             parameters=[os.path.join(cfg, 'ydlidar_x2.yaml')]),
        # respawn: the IMU wiring drops out under motor vibration; retry until it's back
        ExecuteProcess(cmd=['python3', LaunchConfiguration('imu_script')], output='screen',
                       respawn=True, respawn_delay=2.0),
        Node(package='camera_ros', executable='camera_node', condition=IfCondition(camera),
             # orientation 180: the camera is mounted upside down (libcamera rotates it, no CPU cost).
             # AfMode 2: continuous autofocus (Camera Module 3 / imx708; ignored by fixed-focus sensors)
             # 640x360: the imx708 sensor is 16:9, a 4:3 size crops the sides (looks zoomed in)
             parameters=[{'width': 640, 'height': 360, 'frame_id': 'camera_link',
                          'orientation': 180, 'AfMode': 2}],
             # Raspberry Pi libcamera fork, see pi/camera/start_camera.sh
             additional_env={'LD_LIBRARY_PATH': os.path.expanduser(
                 '~/.local/libcamera-rpi/lib/aarch64-linux-gnu') + ':' +
                 os.environ.get('LD_LIBRARY_PATH', '')}),
    ])
