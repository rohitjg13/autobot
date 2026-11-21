"""Navigation on a saved map, on the Mac: map_server + AMCL + Nav2 + rviz.

    ros2 launch mac/launch/navigation.launch.py map:=$HOME/maps/room.yaml

Localization is AMCL (nav2_bringup's stock localization_launch.py), not slam_toolbox
localization mode: AMCL loads the plain .pgm/.yaml that map_saver_cli writes, needs no
serialized pose graph, and a particle filter is forgiving of a sparse, noisy budget lidar
on a small known map. Set the start pose in rviz with "2D Pose Estimate".
"""
import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node

MAC = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def generate_launch_description():
    bringup = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(os.path.join(
            get_package_share_directory('nav2_bringup'), 'launch', 'bringup_launch.py')),
        launch_arguments={
            'map': LaunchConfiguration('map'),
            'params_file': os.path.join(MAC, 'config', 'nav2_params.yaml'),
            'use_sim_time': 'false',
            'slam': 'False',
        }.items(),
    )
    rviz = Node(package='rviz2', executable='rviz2', output='log',
                arguments=['-d', os.path.join(MAC, 'rviz', 'autobot.rviz')])
    return LaunchDescription([
        DeclareLaunchArgument('map', default_value=os.path.expanduser('~/maps/room.yaml'),
                              description='Map yaml saved by map_saver_cli'),
        bringup,
        rviz,
    ])
