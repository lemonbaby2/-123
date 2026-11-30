#!/usr/bin/env bash
# ============================================================
#  第 8—9 章  SLAM 建图  ·  一键启动三件套
#  Gazebo 仿真 + slam_toolbox 建图 + RViz 可视化
#  DGX spark-a8d2   ·   纯 ASCII 脚本名，避免 Linux 乱码
# ============================================================
set -eo pipefail          # 注意：不要加 -u，ROS setup.bash 会炸

WS="$HOME/slam_nav_ws"
# ★ 生产机隔离：DDS 域 48 + Gazebo 分区，绝不与生产节点串线
export ROS_DOMAIN_ID=48
export GZ_PARTITION=w0809course
export TURTLEBOT3_MODEL=burger

if [ ! -f "$WS/install/setup.bash" ]; then
  echo "❌ 未找到 $WS/install/setup.bash"
  echo "   请先执行：cd $WS && colcon build --symlink-install"
  exit 1
fi

source /opt/ros/jazzy/setup.bash
source "$WS/install/setup.bash"

echo "──────────────────────────────────────────────"
echo " SLAM 建图课程启动中"
echo "   ROS_DOMAIN_ID = $ROS_DOMAIN_ID"
echo "   GZ_PARTITION  = $GZ_PARTITION"
echo "   工作空间      = $WS"
echo "──────────────────────────────────────────────"

# 清掉可能残留的同域进程（方括号规避匹配到自己）
pkill -f '[s]lam_toolbox'  2>/dev/null || true
pkill -f '[r]viz2.*slam_build' 2>/dev/null || true

exec ros2 launch nav_car build_map.launch.py
