#!/usr/bin/env bash
# run_duck_demo.sh —— 一键演示：ROS 2 桥接 + 键盘遥控 + 状态观察
# 用法：bash run_duck_demo.sh
set -e
DISTRO=$(ls /opt/ros 2>/dev/null | head -1)
if [ -z "$DISTRO" ]; then echo "[!] 未找到 /opt/ros，请先安装 ROS 2"; exit 1; fi
source "/opt/ros/$DISTRO/setup.bash"
export ROS_DOMAIN_ID=${ROS_DOMAIN_ID:-183}
echo "==> ROS 2 $DISTRO / DOMAIN_ID=$ROS_DOMAIN_ID"

pids=()
cleanup() { for p in "${pids[@]}"; do kill "$p" 2>/dev/null || true; done; }
trap cleanup EXIT

python3 "$(dirname "$0")/duck_bridge.py" &
pids+=($!)
sleep 1

ros2 run teleop_twist_keyboard teleop_twist_keyboard \
  --ros-args -r cmd_vel:=/duck/cmd_vel &
pids+=($!)
sleep 1

echo "==> 状态观察（Ctrl+C 退出）"
ros2 topic echo /duck/state
