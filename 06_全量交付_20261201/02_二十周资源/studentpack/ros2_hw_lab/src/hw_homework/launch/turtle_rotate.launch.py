#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""第2题③单独启动：只起 turtlesim + 新生 turtle2 + 旋转控制。"""
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, TimerAction
from launch.conditions import IfCondition
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description():
    speed = LaunchConfiguration('angular_speed')
    dur = LaunchConfiguration('duration')
    use_gui = LaunchConfiguration('use_gui')
    return LaunchDescription([
        DeclareLaunchArgument('angular_speed', default_value='1.0'),
        DeclareLaunchArgument('duration', default_value='8.0'),
        DeclareLaunchArgument('use_gui', default_value='true'),
        Node(package='turtlesim', executable='turtlesim_node', name='turtlesim',
             output='screen', condition=IfCondition(use_gui)),
        TimerAction(period=3.0, actions=[
            Node(package='hw_homework', executable='turtle_spawner', name='turtle_spawner',
                 output='screen'),
        ]),
        TimerAction(period=5.0, actions=[
            Node(package='hw_homework', executable='turtle_pose_printer',
                 name='turtle_pose_printer', output='screen'),
            Node(package='hw_homework', executable='turtle_rotator',
                 name='turtle_rotator', output='screen',
                 parameters=[{'angular_speed': speed, 'duration': dur}]),
        ]),
    ])
