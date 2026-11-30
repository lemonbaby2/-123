#!/usr/bin/env bash
# ============================================================
#  第 10 章  3D 重建与语义建图  ·  一键启动
#  Gazebo RGB-D 仿真 + rgbd_to_cloud + semantic_label + RViz
# ============================================================
set -eo pipefail

WS="$HOME/recon3d_ws"
export ROS_DOMAIN_ID=50
export GZ_PARTITION=w1011course

if [ ! -f "$WS/install/setup.bash" ]; then
  echo "❌ 未找到 $WS/install/setup.bash，请先 colcon build"
  exit 1
fi

source /opt/ros/jazzy/setup.bash
source "$WS/install/setup.bash"

echo "──────────────────────────────────────────────"
echo " 第 10 章 3D 重建与语义建图"
echo "   ROS_DOMAIN_ID = $ROS_DOMAIN_ID"
echo "   GZ_PARTITION  = $GZ_PARTITION"
echo "   工作空间      = $WS"
echo "──────────────────────────────────────────────"

pkill -f '[r]gbd_to_cloud' 2>/dev/null || true
pkill -f '[s]emantic_label' 2>/dev/null || true

exec ros2 launch recon3d recon.launch.py
