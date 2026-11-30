#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
recon.launch.py —— 第 9 章 3D 重建与语义建图 一键启动

启动时序（这个顺序是有讲究的，顺序错就会白等）：
  t=0s    Gazebo 载入世界 + recon_car（含 rgbd_camera）
  t=0s    ros_gz_bridge 连接话题
  t=1s    static TF: base_link → camera_link（点云变换要用）
  t=2s    rgbd_to_cloud（反投影 + 累积）
  t=2s    semantic_label（语义着色）
  t=6s    auto_drive（等点云管线热起来再走，避免开头丢帧）
  t=6s    RViz2（三维点云视图）

用法：
  ros2 launch recon3d recon.launch.py
  ros2 launch recon3d recon.launch.py use_rviz:=false
  ros2 launch recon3d recon.launch.py drive:=false        # 自己手动控制
  ros2 launch recon3d recon.launch.py headless:=true      # 无桌面（服务器）
"""
import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import (DeclareLaunchArgument, ExecuteProcess,
                            IncludeLaunchDescription, TimerAction,
                            SetEnvironmentVariable, LogInfo)
from launch.conditions import IfCondition, UnlessCondition
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description():
    pkg = get_package_share_directory('recon3d')

    world = os.path.join(pkg, 'worlds', 'recon_world.sdf')
    bridge_cfg = os.path.join(pkg, 'config', 'bridge.yaml')
    rviz_cfg = os.path.join(pkg, 'rviz', 'recon3d.rviz')
    models_dir = os.path.join(pkg, 'models')

    # ---------------- 参数 ----------------
    use_rviz = LaunchConfiguration('use_rviz')
    drive = LaunchConfiguration('drive')
    headless = LaunchConfiguration('headless')
    voxel = LaunchConfiguration('voxel')
    stride = LaunchConfiguration('stride')

    args = [
        DeclareLaunchArgument('use_rviz', default_value='true',
                              description='是否打开 RViz2 三维视图'),
        DeclareLaunchArgument('drive', default_value='true',
                              description='是否自动巡场（false 则手动控制）'),
        DeclareLaunchArgument('headless', default_value='false',
                              description='无桌面环境设 true，否则 Gazebo GUI 会崩'),
        DeclareLaunchArgument('voxel', default_value='0.05',
                              description='体素边长（米），越小越细但越吃内存'),
        DeclareLaunchArgument('stride', default_value='3',
                              description='像素抽样步长，1=全画幅 3=每3像素取1'),
    ]

    # ---------------- Gazebo 资源路径 ----------------
    # 必须把包内 models 目录挂上去，world 里的 model://recon_car 才找得到。
    # 这是学生自己搬包时最容易漏的一行。
    set_res = SetEnvironmentVariable('GZ_SIM_RESOURCE_PATH', models_dir)

    # ---------------- Gazebo ----------------
    # headless 时用 -s（只跑服务端，不起 GUI）——GB10/ARM 上没有真实 DISPLAY 时
    # Gazebo GUI 会因 libgallium/dri2 崩溃，这是硬件限制，不是配置问题。
    #
    # ★ 这里用「两个 ExecuteProcess + 条件」而不是在一个 cmd 里塞 if：
    #   LaunchConfiguration 是 substitution，只能延迟到启动时求值；
    #   写成 f-string 会在 generate_launch_description 阶段就被转成对象字符串，
    #   结果是永远走 else 分支。这是 ROS 2 launch 的经典陷阱。
    gz_gui = ExecuteProcess(
        cmd=['gz', 'sim', '-r', '--render-engine', 'ogre2', world],
        output='screen',
        condition=UnlessCondition(headless),
    )
    gz_srv = ExecuteProcess(
        cmd=['gz', 'sim', '-r', '-s', '--render-engine', 'ogre2', world],
        output='screen',
        condition=IfCondition(headless),
    )

    # ---------------- 桥接 ----------------
    bridge = Node(
        package='ros_gz_bridge',
        executable='parameter_bridge',
        name='gz_bridge',
        arguments=['--ros-args', '-p', f'config_file:={bridge_cfg}'],
        output='screen',
    )

    # ---------------- 静态 TF：base_link → camera_link ----------------
    # 与 model.sdf 里 camera_link 的 pose 必须一致（0.20 0 0.22，pitch 0.10）
    # 不一致的后果：点云整体偏移，看起来"重建歪了"
    static_tf = Node(
        package='tf2_ros',
        executable='static_transform_publisher',
        name='base_to_camera',
        arguments=['--x', '0.20', '--y', '0.0', '--z', '0.22',
                   '--roll', '0.0', '--pitch', '0.10', '--yaw', '0.0',
                   '--frame-id', 'base_link', '--child-frame-id', 'camera_link'],
        output='screen',
    )

    # ---------------- 重建节点 ----------------
    recon = Node(
        package='recon3d',
        executable='rgbd_to_cloud.py',
        name='rgbd_to_cloud',
        parameters=[{'voxel': voxel, 'stride': stride}],
        output='screen',
    )

    semantic = Node(
        package='recon3d',
        executable='semantic_label.py',
        name='semantic_label',
        output='screen',
    )

    # ---------------- 自动巡场 ----------------
    driver = Node(
        package='recon3d',
        executable='auto_drive.py',
        name='auto_drive',
        output='screen',
        condition=IfCondition(drive),
    )

    # ---------------- RViz ----------------
    rviz = Node(
        package='rviz2',
        executable='rviz2',
        name='rviz',
        arguments=['-d', rviz_cfg],
        output='screen',
        condition=IfCondition(use_rviz),
    )

    return LaunchDescription(args + [
        set_res,
        LogInfo(msg='[L10] 启动 3D 重建：Gazebo + RGB-D + 点云累积 + 语义着色'),
        gz_gui,
        gz_srv,
        bridge,
        TimerAction(period=1.0, actions=[static_tf]),
        TimerAction(period=2.0, actions=[recon, semantic]),
        TimerAction(period=6.0, actions=[driver, rviz]),
    ])
