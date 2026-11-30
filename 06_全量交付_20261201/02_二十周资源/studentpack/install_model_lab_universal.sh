#!/usr/bin/env bash
# =============================================================================
# 机器人系统设计（下节课）依赖安装脚本 —— 三版本通用
#   Ubuntu 22.04 -> ros-humble-*   Ubuntu 24.04 -> ros-jazzy-*   Ubuntu 26.04 -> ros-lyrical-*
# 前提：本机已装好 ROS 2（若没有，先跑 install_ros2_universal.sh）
# =============================================================================
set -eu
. /etc/os-release
case "$VERSION_ID" in
  22.04) D=humble  ;; 24.04) D=jazzy ;; 26.04) D=lyrical ;;
  *) echo "不支持的 Ubuntu：$PRETTY_NAME"; exit 1 ;;
esac
echo "系统 $PRETTY_NAME -> ROS 2 $D"

if [ ! -f "/opt/ros/$D/setup.bash" ]; then
  echo "未发现 /opt/ros/$D/setup.bash。"
  echo "请先安装 ROS 2：见《ROS2安装完整指南_22.04_24.04_26.04通用.docx》"
  echo "（24.04 / 26.04 上若要跑 Humble，请用 Docker 容器方案）"
  exit 1
fi

source "/opt/ros/$D/setup.bash"
sudo apt update
sudo apt install -y \
  ros-$D-xacro \
  ros-$D-robot-state-publisher \
  ros-$D-joint-state-publisher \
  ros-$D-joint-state-publisher-gui \
  ros-$D-rviz2 \
  ros-$D-tf2-tools \
  ros-$D-tf2-ros \
  liburdfdom-tools

echo
echo "依赖安装完成。复核："
for c in xacro check_urdf rviz2; do printf '  %-12s %s\n' "$c" "$(command -v $c || echo 缺失)"; done
echo "ROS_DISTRO=$ROS_DISTRO"
