#!/usr/bin/env python3
"""第08周 一键启动：robot_state_publisher + joint_state_publisher(_gui) + RViz2

对应手册 E6：
    ros2 launch my_robot_description display.launch.py

为什么要有这个文件：E1~E3 三条命令 + 三个参数，学生最容易漏掉
joint_state_publisher，结果 RViz 里只有一个方块。固化进 launch 后，
一条命令就是完整链路。

常用参数：
    ros2 launch my_robot_description display.launch.py gui:=false    # 不开滑块
    ros2 launch my_robot_description display.launch.py rviz:=false   # 只发 TF
    ros2 launch my_robot_description display.launch.py wheel_radius:=0.08
"""
import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, OpaqueFunction
from launch.conditions import IfCondition, UnlessCondition
from launch.substitutions import Command, LaunchConfiguration
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue


def _launch_setup(context):
    pkg = get_package_share_directory('my_robot_description')
    xacro_file = os.path.join(pkg, 'urdf', 'demo_bot.urdf.xacro')
    rviz_file = os.path.join(pkg, 'rviz', 'demo.rviz')

    # 把 launch 参数透传给 xacro：wheel_radius:=0.08 -> xacro ... wheel_radius:=0.08
    xacro_args = []
    for name in ('wheel_radius', 'wheel_gap', 'arm_len1', 'arm_len2'):
        val = LaunchConfiguration(name).perform(context)
        if val:
            xacro_args.append(f'{name}:={val}')

    robot_description = ParameterValue(
        Command(['xacro ', xacro_file, ' '] + [' '.join(xacro_args)]),
        value_type=str,
    )

    nodes = [
        Node(
            package='robot_state_publisher',
            executable='robot_state_publisher',
            name='robot_state_publisher',
            output='screen',
            parameters=[{
                'robot_description': robot_description,
                'use_sim_time': LaunchConfiguration('use_sim_time'),
            }],
        ),
        # GUI 版：带滑块，课堂上讲“零位”用这个
        Node(
            package='joint_state_publisher_gui',
            executable='joint_state_publisher_gui',
            name='joint_state_publisher_gui',
            output='screen',
            condition=IfCondition(LaunchConfiguration('gui')),
        ),
        # 无界面版：所有非 fixed 关节置 0，保证 TF 树完整
        Node(
            package='joint_state_publisher',
            executable='joint_state_publisher',
            name='joint_state_publisher',
            output='screen',
            condition=UnlessCondition(LaunchConfiguration('gui')),
        ),
        Node(
            package='rviz2',
            executable='rviz2',
            name='rviz2',
            output='screen',
            arguments=['-d', rviz_file],
            condition=IfCondition(LaunchConfiguration('rviz')),
        ),
    ]
    return nodes


def generate_launch_description():
    return LaunchDescription([
        # ★ 默认 false：joint_state_publisher_gui 需要 Qt/X11，
        #   在 SSH / 无 DISPLAY / 无桌面 的环境下会直接 abort（exit code -6），
        #   连带 /joint_states 没有发布者，RViz 里只剩一个方块。
        #   本机有桌面时显式加 gui:=true 即可。
        DeclareLaunchArgument('gui', default_value='false',
                              description='true=joint_state_publisher_gui（需桌面 DISPLAY）'),
        DeclareLaunchArgument('rviz', default_value='true',
                              description='是否启动 RViz2'),
        DeclareLaunchArgument('use_sim_time', default_value='false',
                              description='Gazebo 联动时设 true'),
        # 留空 = 用 xacro 里的 default；给了值才透传
        DeclareLaunchArgument('wheel_radius', default_value=''),
        DeclareLaunchArgument('wheel_gap', default_value=''),
        DeclareLaunchArgument('arm_len1', default_value=''),
        DeclareLaunchArgument('arm_len2', default_value=''),
        OpaqueFunction(function=_launch_setup),
    ])
