#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""作业总启动文件：一次拉起第2/3/4题涉及的全部节点。

ROS 1 是 XML 的 <launch><node pkg=... type=.../></launch>；
ROS 2 用 Python LaunchDescription，字段名 type -> executable，pkg -> package。
"""
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, ExecuteProcess, TimerAction
from launch.conditions import IfCondition
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description():
    use_gui = LaunchConfiguration('use_gui')
    with_action = LaunchConfiguration('with_action')

    return LaunchDescription([
        DeclareLaunchArgument('use_gui', default_value='true',
                              description='是否启动 turtlesim 图形窗口（无桌面时设 false）'),
        DeclareLaunchArgument('with_action', default_value='true',
                              description='是否同时启动第3题的动作服务端'),

        # ---------- 第2题：turtlesim + 新生 turtle2 + 打印位姿 + 旋转 ----------
        Node(package='turtlesim', executable='turtlesim_node', name='turtlesim',
             output='screen', condition=IfCondition(use_gui)),
        TimerAction(period=3.0, actions=[
            Node(package='hw_homework', executable='turtle_spawner',
                 name='turtle_spawner', output='screen'),
        ]),
        TimerAction(period=6.0, actions=[
            Node(package='hw_homework', executable='turtle_pose_printer',
                 name='turtle_pose_printer', output='screen'),
            Node(package='hw_homework', executable='turtle_rotator',
                 name='turtle_rotator', output='screen',
                 parameters=[{'angular_speed': 1.0, 'duration': 8.0}]),
        ]),

        # ---------- 第3题：动作服务端 ----------
        TimerAction(period=1.0, actions=[
            Node(package='hw_homework', executable='move_action_server',
                 name='move_action_server', output='screen',
                 condition=IfCondition(with_action)),
        ]),

        # ---------- 第4题：TF 广播 ----------
        Node(package='hw_homework', executable='tf_broadcaster',
             name='radar_tf_broadcaster', output='screen'),
    ])
