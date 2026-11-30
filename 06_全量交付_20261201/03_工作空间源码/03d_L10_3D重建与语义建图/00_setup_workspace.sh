#!/usr/bin/env bash
# =============================================================================
# 00_setup_workspace.sh —— 第 9 章 3D 重建 一键建工作空间 + 编译
# =============================================================================
# 用法：
#   bash 00_setup_workspace.sh              # 正常安装
#   bash 00_setup_workspace.sh --force      # 已存在也覆盖（重置成课件原样）
# =============================================================================
set -eo pipefail
# ★ 不要写 set -u：ROS 的 setup.bash 读未定义变量会让 source 直接失败

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
WS="$HOME/recon3d_ws"
FORCE=0
for a in "$@"; do
  case "$a" in
    --force) FORCE=1 ;;
    *) echo "未知参数: $a"; exit 1 ;;
  esac
done

echo "=============================================================="
echo " 第 9 章 3D 重建与语义建图 —— 工作空间自动搭建"
echo "=============================================================="

if [ -r /etc/os-release ]; then
  . /etc/os-release
  UBUNTU_VER="${VERSION_ID}"
else
  echo "❌ 读不到 /etc/os-release"; exit 1
fi

case "$UBUNTU_VER" in
  22.04) ROS_DISTRO_NAME="humble" ;;
  24.04) ROS_DISTRO_NAME="jazzy"  ;;
  *)     ROS_DISTRO_NAME="${ROS_DISTRO:-jazzy}" ;;
esac

echo "→ 系统     : Ubuntu $UBUNTU_VER"
echo "→ ROS 2    : $ROS_DISTRO_NAME"
echo "→ 工作空间 : $WS"

if [ ! -f "/opt/ros/$ROS_DISTRO_NAME/setup.bash" ]; then
  echo "❌ /opt/ros/$ROS_DISTRO_NAME 不存在，先装 ROS 2"; exit 1
fi
source "/opt/ros/$ROS_DISTRO_NAME/setup.bash"

echo "→ 检查依赖 ..."
MISSING=""
for p in ros_gz_sim ros_gz_bridge rviz2 tf2_ros robot_state_publisher; do
  if ! ros2 pkg prefix "$p" >/dev/null 2>&1; then MISSING="$MISSING $p"; fi
done
if [ -n "$MISSING" ]; then
  echo "⚠️  缺少:$MISSING"
  echo "   请执行："
  echo "   sudo apt install -y ros-$ROS_DISTRO_NAME-ros-gz ros-$ROS_DISTRO_NAME-ros-gz-sim \\"
  echo "        ros-$ROS_DISTRO_NAME-ros-gz-bridge ros-$ROS_DISTRO_NAME-tf2-ros \\"
  echo "        ros-$ROS_DISTRO_NAME-robot-state-publisher ros-$ROS_DISTRO_NAME-rviz2"
  exit 2
fi
echo "   ✅ 依赖齐全"

if [ -d "$WS/src/recon3d" ] && [ "$FORCE" = "0" ]; then
  echo "→ $WS 已存在，保留现有代码（要重置加 --force）"
else
  mkdir -p "$WS/src"
  rm -rf "$WS/src/recon3d"
  cp -r "$HERE/src/recon3d" "$WS/src/recon3d"
  echo "→ 已拷贝 recon3d 到 $WS/src/"
fi

# ★ 修可执行位：从 Windows / 压缩包拷来的 .py 常常丢掉 +x，
#   ROS 2 找不到"可执行文件"时报的是 "executable 'xxx.py' not found on the libexec directory"，
#   看起来像没编译，其实是权限问题。这一行不管从哪来都能救回来。
chmod +x "$WS/src/recon3d/scripts/"*.py 2>/dev/null || true
chmod +x "$WS/src/recon3d/launch/"*.py 2>/dev/null || true
echo "→ 已修正脚本可执行位"

cd "$WS"
echo ""
echo "→ colcon build ..."
colcon build --symlink-install --packages-select recon3d

echo ""
echo "=============================================================="
echo "✅ 编译完成"
echo ""
echo "  ★ 每个新终端必须先执行："
echo "      source $WS/install/setup.bash"
echo ""
echo "  然后启动："
echo "      ros2 launch recon3d recon.launch.py"
echo ""
echo "  验证（另开终端）："
echo "      ros2 topic hz /camera/depth_image      # 应有 ~10 Hz"
echo "      ros2 topic echo /recon_stats           # 看已累积多少体素"
echo "      ros2 topic echo /semantic_summary      # 看每类多少个点"
echo "=============================================================="
