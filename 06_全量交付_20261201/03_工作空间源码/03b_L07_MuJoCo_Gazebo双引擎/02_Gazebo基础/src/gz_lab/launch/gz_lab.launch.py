#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
gz_lab.launch.py —— 一条命令把「仿真 + 桥 + 驱动」全拉起来（第 5 课核心）
===========================================================================
这条 launch 做了 4 件事，顺序不能乱：
    1) 把 models 目录加进 GZ_SIM_RESOURCE_PATH  → 否则 model://diff_car 找不到
    2) 启动 gz sim 加载世界                      → 物理世界先起来
    3) 用 ros_gz_sim create 把车「放进」世界      → 世界在了才能塞东西
    4) 启动 ros_gz_bridge 读 bridge.yaml          → 车在了才有话题可桥

为什么要用 launch 而不是手打 4 条命令？
    因为手打的时候人一定会漏掉第 1 步（资源路径），然后对着
    "Unable to find model[model://diff_car]" 发呆半小时。

用法：
    ros2 launch gz_lab gz_lab.launch.py                 # 只起仿真 + 桥
    ros2 launch gz_lab gz_lab.launch.py drive:=circle   # 顺便让它画圆
    ros2 launch gz_lab gz_lab.launch.py gui:=false      # 服务器无界面
"""
import os
import shutil

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import (DeclareLaunchArgument, ExecuteProcess, OpaqueFunction,
                            SetEnvironmentVariable, TimerAction)
from launch_ros.actions import Node

PKG = get_package_share_directory("gz_lab")
WORLD = os.path.join(PKG, "worlds", "gz_lab.sdf")
MODELS = os.path.join(PKG, "models")
BRIDGE = os.path.join(PKG, "config", "bridge.yaml")
CAR_SDF = os.path.join(MODELS, "diff_car", "model.sdf")


def sim_cmd():
    """自动适配三个版本：
         Ubuntu 22.04 + Fortress  → 可执行文件叫 ign，子命令是 gazebo
         Ubuntu 24.04 + Harmonic  → 可执行文件叫 gz，子命令是 sim
         Ubuntu 26.04 + Jetty     → 同 24.04
    这样同一份 launch 三个版本都能跑，不用学生改代码。"""
    if shutil.which("gz"):
        return ["gz", "sim"]
    if shutil.which("ign"):
        return ["ign", "gazebo"]
    raise RuntimeError("找不到 gz 或 ign 可执行文件：Gazebo 没装好")


def bridge_args():
    """把 bridge.yaml 翻译成 parameter_bridge 认识的命令行参数。
    为什么不直接 `-c bridge.yaml`？
        因为 `-c/--config` 是 ros_gz 较新版本才有的，Ubuntu 22.04(Fortress) 和
        24.04(Jazzy) 自带的 ros_gz_bridge 都还没有这个参数 —— 传了会直接退出，
        报 "process has died exit code 255"，而且日志里只打一坨 usage，很难看懂。
        所以这里读 yaml、拼成 '话题@ROS类型[gz类型' 的形式，三个版本全都能跑。

    方向符号（这是 ros_gz 的约定）：
        GZ_TO_ROS   → [      （方括号朝右开 = 从 gazebo 流进 ROS）
        ROS_TO_GZ   → ]
        BIDIRECTIONAL → @
    """
    sym = {"GZ_TO_ROS": "[", "ROS_TO_GZ": "]", "BIDIRECTIONAL": "@"}
    try:
        import yaml
        with open(BRIDGE, encoding="utf-8") as f:
            rows = yaml.safe_load(f)
        args = []
        for r in rows:
            ros_t = r["ros_topic_name"]
            gz_t = r["gz_topic_name"]
            # 两边话题名不同的时候要用 'ros@ROS类型@gz类型' 的完整写法
            spec = "%s@%s%s%s" % (ros_t, r["ros_type_name"],
                                  sym.get(r["direction"], "@"), r["gz_type_name"])
            args.append(spec)
        return args
    except Exception as e:                      # yaml 读不到时的兜底，硬编码同一份
        print("[gz_lab] 读取 bridge.yaml 失败(%s)，改用内置桥接表" % e)
        return [
            "/clock@rosgraph_msgs/msg/Clock[gz.msgs.Clock",
            "/cmd_vel@geometry_msgs/msg/Twist]gz.msgs.Twist",
            "/odom@nav_msgs/msg/Odometry[gz.msgs.Odometry",
            "/joint_states@sensor_msgs/msg/JointState[gz.msgs.Model",
            "/camera/image@sensor_msgs/msg/Image[gz.msgs.Image",
            "/birdview/image@sensor_msgs/msg/Image[gz.msgs.Image",
        ]


def launch_setup(context, *args, **kwargs):
    """OpaqueFunction：只有在 launch 真正执行时才拿得到 gui / drive 的『值』。
       直接用 LaunchConfiguration 比字符串是不行的 —— 它是个替换表达式，不是 str。"""
    use_gui = context.launch_configurations.get("gui", "true").lower() != "false"
    drive = context.launch_configurations.get("drive", "none")
    world = context.launch_configurations.get("world", WORLD)

    base, sub = sim_cmd()
    # gui=true  → 正常起（带界面）
    # gui=false → 加 -s，只跑物理服务端（服务器/SSH 场景，省显存也不崩）
    #             再补 --headless-rendering：没有桌面时相机传感器要自己建 EGL 上下文，
    #             不加这个参数，摄像头话题有名字但永远不发布画面（也不报错）。
    extra = [] if use_gui else ["-s", "--headless-rendering"]
    sim_cmdline = [base, sub] + extra + ["-r", "-v", "2", world]

    acts = [
        # ---- 1) 资源路径：新旧两种环境变量都设，兼容 Fortress ----
        SetEnvironmentVariable("GZ_SIM_RESOURCE_PATH", MODELS),
        SetEnvironmentVariable("IGN_GAZEBO_RESOURCE_PATH", MODELS),

        # ---- 2) 启动仿真 ----
        ExecuteProcess(cmd=sim_cmdline, output="screen"),

        # ---- 3) 延迟 3 秒塞车：世界没建好时 create 会直接失败 ----
        TimerAction(period=3.0, actions=[
            Node(package="ros_gz_sim", executable="create", output="screen",
                 arguments=["-world", "gz_lab", "-file", CAR_SDF,
                            "-name", "diff_car", "-x", "0", "-y", "0", "-z", "0.06"]),
        ]),

        # ---- 4) 延迟 4 秒起桥：车在 world 里了，话题才存在 ----
        TimerAction(period=4.0, actions=[
            Node(package="ros_gz_bridge", executable="parameter_bridge", output="screen",
                 arguments=bridge_args()),
        ]),
    ]

    # ---- 5) 可选：让车自己跑起来（drive=none 时节点空转，不发指令）----
    acts.append(TimerAction(period=6.0, actions=[
        Node(package="gz_lab", executable="drive_node.py", output="screen",
             arguments=[drive]),
    ]))
    return acts


def generate_launch_description():
    return LaunchDescription([
        DeclareLaunchArgument("gui", default_value="true",
                              description="是否开 Gazebo 图形界面（服务器上给 false）"),
        DeclareLaunchArgument("drive", default_value="none",
                              description="circle / eight / straight / none"),
        DeclareLaunchArgument("world", default_value=WORLD),
        OpaqueFunction(function=launch_setup),
    ])
