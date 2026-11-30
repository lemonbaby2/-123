#!/usr/bin/env bash
# ============================================================
#  第 11 章  ros2_control + MoveIt2  ·  一键启动
#  Panda 七轴机械臂  ·  demo.launch.py + RViz 运动规划
# ============================================================
set -eo pipefail

export ROS_DOMAIN_ID=49

source /opt/ros/jazzy/setup.bash

echo "──────────────────────────────────────────────"
echo " 第 11 章 ros2_control + MoveIt2"
echo "   ROS_DOMAIN_ID = $ROS_DOMAIN_ID"
echo "   模型          = Panda 七轴（moveit_resources）"
echo "──────────────────────────────────────────────"
echo "  启动后可用："
echo "    ros2 control list_controllers     # 3 个 controller 应全 active"
echo "    ros2 service list | grep plan_kinematic_path"
echo "──────────────────────────────────────────────"

pkill -f '[m]ove_group' 2>/dev/null || true

exec ros2 launch moveit_resources_panda_moveit_config demo.launch.py
