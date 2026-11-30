#!/usr/bin/env python3
"""第09周 一键闭环：Gazebo 世界 + 双桥接 + 位姿中继 + RViz

对应手册 E1/E2/E5/F1/F2 的合并版，一条命令看到全部现象：

    ros2 launch week09_gazebo demo_w09.launch.py

链路：
    gz sim -s (course_world)
        ├─ /clock                         ──bridg──► /clock          （ROS 时间跟上仿真）
        └─ /world/.../dynamic_pose/info   ──bridg──► 同名 TFMessage  （只是话题）
                                                        │
                                            gz_pose_relay.py
                                                        ├─► /tf            world -> box_red/green/blue
                                                        └─► /gz_demo/markers（RViz 彩色立方体 + 标签）

参数：
    headless:=false   同时开 Gazebo GUI（本机 EGL 正常时才用）
    rviz:=false       不开 RViz，只在命令行验证
"""
import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import (DeclareLaunchArgument, ExecuteProcess,
                            IncludeLaunchDescription, OpaqueFunction)
from launch.conditions import IfCondition
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def _setup(context):
    pkg = get_package_share_directory('week09_gazebo')
    world_pkg = os.path.join(pkg, 'worlds', 'course_world.sdf')
    bridge_yaml = os.path.join(pkg, 'config', 'bridge.yaml')
    rviz_cfg = os.path.join(pkg, 'rviz', 'demo_w09.rviz')

    headless = LaunchConfiguration('headless').perform(context).lower() in ('true', '1', 'yes')
    gui = 'false' if headless else 'true'

    actions = [
        IncludeLaunchDescription(
            PythonLaunchDescriptionSource(
                os.path.join(pkg, 'launch', 'gz_world.launch.py')),
            launch_arguments={'gui': gui}.items(),
        ),
        # E1+E2+E4：一个 parameter_bridge 吃 yaml，同时桥 clock 与两个 pose 话题
        Node(
            package='ros_gz_bridge',
            executable='parameter_bridge',
            name='gz_bridge',
            output='screen',
            parameters=[{'config_file': bridge_yaml,
                         'use_sim_time': True}],
        ),
        # E2 的「位姿进 TF」这一步：补 frame_id 并发 MarkerArray
        Node(
            package='week09_gazebo',
            executable='gz_pose_relay.py',
            name='gz_pose_relay',
            output='screen',
            parameters=[{'use_sim_time': True,
                         'in_topic': '/world/course_world/dynamic_pose/info',
                         'world_frame': 'world',
                         # 顺序 = course_world.sdf 里 <model> 的声明顺序
                         'model_names': 'box_red,box_green,box_blue'}],
        ),
        # 让 TF 树里真的存在 world 这个根（F2 的 Fixed Frame 要靠它）
        Node(
            package='tf2_ros',
            executable='static_transform_publisher',
            name='world_root',
            output='screen',
            arguments=['--frame-id', 'world', '--child-frame-id', 'gz_world'],
            parameters=[{'use_sim_time': True}],
        ),
        Node(
            package='rviz2',
            executable='rviz2',
            name='rviz2',
            output='screen',
            arguments=['-d', rviz_cfg],
            parameters=[{'use_sim_time': True}],
            condition=IfCondition(LaunchConfiguration('rviz')),
        ),
    ]
    return actions


def generate_launch_description():
    return LaunchDescription([
        DeclareLaunchArgument('headless', default_value='true',
                              description='true=只跑 gz 服务端（推荐）'),
        DeclareLaunchArgument('rviz', default_value='true'),
        OpaqueFunction(function=_setup),
    ])
