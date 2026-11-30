#!/usr/bin/env bash
# 第08–09周 一键构建（Ubuntu 24.04 + ROS 2 Jazzy / 26.04 + Lyrical 通用）
#
#   用法：  bash 00_一键构建.sh
#
# 做四件事：
#   1. 检查 Conda 是否激活（一堆“找不到 rclpy”都是它）
#   2. source ROS 本体
#   3. colcon build 两个包（--symlink-install：改 urdf 不用重新 build）
#   4. 装好后立刻跑两个自检脚本
set +e
HERE="$(cd "$(dirname "$0")" && pwd)"
# 兼容两种解压位置：脚本在工作空间上一层（含 ros2_ws/），或直接放在工作空间里（含 src/）
if [ -d "$HERE/src" ]; then
  WS="$HERE"
elif [ -d "$HERE/ros2_ws/src" ]; then
  WS="$HERE/ros2_ws"
else
  echo "找不到工作空间：$HERE 下既没有 src/ 也没有 ros2_ws/src/"
  exit 2
fi
cd "$WS" || exit 1
echo "工作空间：$WS"

RED=$'\033[1;31m'; GRN=$'\033[1;32m'; YEL=$'\033[1;33m'; CYN=$'\033[1;36m'; RST=$'\033[0m'
say() { printf '%s▍%s%s\n' "$CYN" "$1" "$RST"; }
ok()  { printf '  %s✓%s %s\n' "$GRN" "$RST" "$1"; }
ng()  { printf '  %s✗%s %s\n' "$RED" "$RST" "$1"; }
wn()  { printf '  %s!%s %s\n' "$YEL" "$RST" "$1"; }

say "1/4  环境检查"
if [ -n "${CONDA_PREFIX:-}" ]; then
  ng "检测到 Conda 已激活（CONDA_PREFIX=$CONDA_PREFIX）"
  echo "      请先 conda deactivate，然后重新执行本脚本。"
  echo "      原因：Conda 的 python / libstdc++ 会盖掉 ROS 的，报 ModuleNotFoundError: rclpy。"
  exit 2
fi
ok "无 Conda 污染"

if [ -z "${ROS_DISTRO:-}" ]; then
  for d in jazzy lyrical humble iron; do
    if [ -f "/opt/ros/$d/setup.bash" ]; then
      # shellcheck disable=SC1090
      source "/opt/ros/$d/setup.bash"
      break
    fi
  done
fi
if [ -z "${ROS_DISTRO:-}" ]; then
  ng "找不到 /opt/ros/*/setup.bash —— ROS 2 没装或装歪了"
  exit 2
fi
ok "ROS_DISTRO=$ROS_DISTRO"

VER=$(lsb_release -ds 2>/dev/null || echo unknown)
ok "系统：$VER"
case "$ROS_DISTRO:$VER" in
  jazzy:*24.04*) ok "发行版与系统配套（Jazzy ↔ 24.04）" ;;
  lyrical:*26.04*) ok "发行版与系统配套（Lyrical ↔ 26.04）" ;;
  *) wn "$ROS_DISTRO 与 $VER 不是官方推荐配对，命令可能有差异（本手册的 distro 差异表就是为此准备）" ;;
esac

if command -v gz >/dev/null 2>&1; then
  ok "gz sim $(gz sim --versions 2>/dev/null | head -1)"
else
  wn "gz 不可用：source ROS 后 gz 在 \$ROS_DISTRO/opt/gz_tools_vendor/bin；也可 apt install gz-harmonic"
fi

say "2/4  colcon build"
if ! command -v colcon >/dev/null 2>&1; then
  ng "colcon 未安装 -> sudo apt install python3-colcon-common-extensions"
  exit 2
fi
rm -rf build install log
colcon build --symlink-install --packages-select my_robot_description week09_gazebo \
  --event-handlers console_cohesion+ 2>&1 | tail -18
if [ ! -f install/setup.bash ]; then
  ng "build 失败，看上面的报错"
  exit 1
fi
ok "build 完成"

say "3/4  source 并自检 W08"
# shellcheck disable=SC1091
source install/setup.bash
ok "已 source install/setup.bash"
cd src/my_robot_description && bash scripts/check_w08.sh
W8=$?
cd "$WS" || exit 1

say "4/4  source 并自检 W09"
cd src/week09_gazebo && bash scripts/check_w09.sh
W9=$?
cd "$WS" || exit 1

printf '\n'
if [ "$W8" -eq 0 ] && [ "$W9" -eq 0 ]; then
  printf '%s===== 两个包全部就绪 =====%s\n' "$GRN" "$RST"
  cat <<'EOF'

接下来在「同一终端」里：

  # W08 一键 RViz
  ros2 launch my_robot_description display.launch.py

  # W09 一键闭环（Gazebo + 桥接 + RViz）
  ros2 launch week09_gazebo demo_w09.launch.py

EOF
else
  printf '%s===== 还有 FAIL 项，先按提示修 =====%s\n' "$RED" "$RST"
fi
exit $((W8 + W9))
