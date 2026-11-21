"""Mapping on the Mac: slam_toolbox (online async) + rviz.

    ros2 launch mac/launch/mapping.launch.py
Save the map with: ros2 run nav2_map_server map_saver_cli -f ~/maps/room
"""
import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch_ros.actions import Node

MAC = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def generate_launch_description():
    slam = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(os.path.join(
            get_package_share_directory('slam_toolbox'), 'launch', 'online_async_launch.py')),
        launch_arguments={
            'slam_params_file': os.path.join(MAC, 'config', 'slam_toolbox_mapping.yaml'),
            'use_sim_time': 'false',  # its default is true
        }.items(),
    )
    rviz = Node(package='rviz2', executable='rviz2', output='log',
                arguments=['-d', os.path.join(MAC, 'rviz', 'autobot.rviz')])
    return LaunchDescription([slam, rviz])
