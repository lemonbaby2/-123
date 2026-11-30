#!/usr/bin/env python3
"""第09周 A 段：只起 Gazebo 世界（对应手册 B1 / B2）

    # 无界面（服务器 / SSH / 本机 EGL 起不来 GUI 时用这个）
    ros2 launch week09_gazebo gz_world.launch.py

    # 带 GUI
    ros2 launch week09_gazebo gz_world.launch.py gui:=true

    # 跑满 5000 步就退出（B3，5 秒仿真时间，可复现）
    ros2 launch week09_gazebo gz_world.launch.py iterations:=5000
"""
import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, ExecuteProcess, OpaqueFunction, Shutdown
from launch.substitutions import LaunchConfiguration


def _setup(context):
    pkg = get_package_share_directory('week09_gazebo')
    world = os.path.join(pkg, 'worlds', 'course_world.sdf')

    gui = LaunchConfiguration('gui').perform(context).lower() in ('true', '1', 'yes')
    iters = LaunchConfiguration('iterations').perform(context).strip()

    cmd = ['gz', 'sim', '-r']
    if not gui:
        cmd.append('-s')                    # server only：只跑物理，不渲染
    if iters and iters != '0':
        cmd += ['--iterations', iters]      # 跑满 N 步自动退出
    cmd.append(world)

    return [
        ExecuteProcess(
            cmd=cmd,
            output='screen',
            # gz sim -s 关掉时前台的 launch 也随之结束
            on_exit=Shutdown(),
        )
    ]


def generate_launch_description():
    return LaunchDescription([
        DeclareLaunchArgument('gui', default_value='false',
                              description='true=启动 Gazebo GUI（需要可用 OpenGL/EGL）'),
        DeclareLaunchArgument('iterations', default_value='0',
                              description='>0 时跑满 N 个物理步后退出，0=一直跑'),
        OpaqueFunction(function=_setup),
    ])
