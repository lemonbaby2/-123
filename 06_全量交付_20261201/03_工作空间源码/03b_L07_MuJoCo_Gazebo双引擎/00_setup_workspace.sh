#!/usr/bin/env bash
# =============================================================================
# 00_setup_workspace.sh —— 一条命令建好工作空间（三个 Ubuntu 版本通用）
# =============================================================================
# 这个脚本解决的问题：
#   学生拿到压缩包后，最常卡在三件事上 ——
#     ① 不知道建在哪、叫什么名字
#     ② 中文/空格路径导致 colcon 或 rosidl 报奇怪的错
#     ③ 忘了 source /opt/ros/<distro>/setup.bash
#   所以脚本把这三件全包了：自动识别系统 → 自动建目录 → 自动 source → 自动编译。
#
# 三个版本的对应关系（记住这张表，考试要考）：
#   Ubuntu 22.04 → ROS 2 Humble   + Gazebo Fortress（命令是 ign gazebo）
#   Ubuntu 24.04 → ROS 2 Jazzy    + Gazebo Harmonic（命令是 gz sim）
#   Ubuntu 26.04 → ROS 2 Lyrical  + Gazebo Jetty   （命令是 gz sim）
#
# 用法（在压缩包解出来的目录里直接跑）：
#     bash 00_install_deps.sh                 # ★ 先装依赖（第一次必跑）
#     bash 00_setup_workspace.sh              # 默认建 ~/mj_gz_ws
#     bash 00_setup_workspace.sh ~/mylab      # 自定义位置
#     bash 00_setup_workspace.sh --build-only # 只编译，不重建目录
# =============================================================================
set -eo pipefail        # 注意：不要加 -u，ROS 的 setup.bash 里有未定义变量会炸

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
WS="${1:-$HOME/mj_gz_ws}"
BUILD_ONLY=0
[ "${1:-}" = "--build-only" ] && { WS="$HOME/mj_gz_ws"; BUILD_ONLY=1; }

say() { printf "\033[1;36m[%s]\033[0m %s\n" "$1" "$2"; }
ok()  { printf "\033[1;32m  ✔\033[0m %s\n" "$1"; }
bad() { printf "\033[1;31m  ✘\033[0m %s\n" "$1"; }
warn(){ printf "\033[1;33m  !\033[0m %s\n" "$1"; }

# ---------------------------------------------------------------- 1. 认系统
say 1 "识别 Ubuntu 版本"
if [ -r /etc/os-release ]; then
  . /etc/os-release
  UBUNTU_VER="${VERSION_ID:-unknown}"
else
  UBUNTU_VER="unknown"
fi

case "$UBUNTU_VER" in
  22.04) ROS_DISTRO_EXPECT=humble;  GZ_NAME="Fortress (ign gazebo)" ;;
  24.04) ROS_DISTRO_EXPECT=jazzy;   GZ_NAME="Harmonic (gz sim)" ;;
  26.04) ROS_DISTRO_EXPECT=lyrical; GZ_NAME="Jetty (gz sim)" ;;
  *)     ROS_DISTRO_EXPECT="";      GZ_NAME="未知（按已安装的 ROS 走）" ;;
esac
ok "Ubuntu $UBUNTU_VER → 预期 ROS 2: ${ROS_DISTRO_EXPECT:-未知}  Gazebo: $GZ_NAME"

# ---------------------------------------------------------------- 2. 找 ROS
say 2 "定位 ROS 2 环境"
if [ -n "${ROS_DISTRO:-}" ] && [ -f "/opt/ros/$ROS_DISTRO/setup.bash" ]; then
  DISTRO="$ROS_DISTRO"
  ok "已经 source 过：ROS_DISTRO=$DISTRO"
else
  DISTRO=""
  for d in "$ROS_DISTRO_EXPECT" humble jazzy iron lyrical rolling; do
    [ -z "$d" ] && continue
    if [ -f "/opt/ros/$d/setup.bash" ]; then DISTRO="$d"; break; fi
  done
  if [ -z "$DISTRO" ]; then
    bad "没找到 /opt/ros/*/setup.bash —— ROS 2 没装，或装在了非标准位置"
    echo "    安装参考（一条命令）："
    echo "      Ubuntu 22.04: sudo apt install ros-humble-desktop ros-humble-ros-gz"
    echo "      Ubuntu 24.04: sudo apt install ros-jazzy-desktop  ros-jazzy-ros-gz"
    echo "      Ubuntu 26.04: sudo apt install ros-lyrical-desktop ros-lyrical-ros-gz"
    exit 1
  fi
  ok "使用 /opt/ros/$DISTRO"
fi

# ---------------------------------------------------------------- 3. 自检 Gazebo
say 3 "检查 Gazebo 可执行文件"
if command -v gz >/dev/null 2>&1; then
  ok "gz 存在：$(gz sim --versions 2>/dev/null | head -1 || echo '版本读取失败')"
elif command -v ign >/dev/null 2>&1; then
  ok "ign 存在（Fortress 分支）：$(ign gazebo --versions 2>/dev/null | head -1 || echo '版本读取失败')"
else
  warn "没找到 gz / ign —— Gazebo 没装，第 5 课之后跑不了（MuJoCo 部分不受影响）"
fi

# ---------------------------------------------------------------- 4. 建工作空间
if [ "$BUILD_ONLY" = "0" ]; then
  say 4 "建工作空间：$WS"
  # 中文/空格路径是 rosidl 的硬限制，宁可迁走也不要硬编
  if printf '%s' "$WS" | LC_ALL=C grep -q '[^ -~]'; then
    warn "路径含非 ASCII 字符，rosidl 会报 'list index out of range'，自动迁到 ~/mj_gz_ws"
    WS="$HOME/mj_gz_ws"
  fi
  mkdir -p "$WS/src"

  # 1) MuJoCo 部分是纯 Python，直接放工作空间根下（不需要编译）
  if [ -d "$HERE/01_MuJoCo基础" ]; then
    cp -a "$HERE/01_MuJoCo基础" "$WS/"
    ok "01_MuJoCo基础 → $WS/01_MuJoCo基础（纯 Python，无需 colcon）"
  fi

  # 2) Gazebo 部分是 ROS 2 包，必须进 src/
  if [ -d "$HERE/02_Gazebo基础/src/gz_lab" ]; then
    cp -a "$HERE/02_Gazebo基础/src/." "$WS/src/"
    ok "gz_lab → $WS/src/gz_lab（colcon 编译）"
  fi

  # 3) 对照脚本
  [ -d "$HERE/03_双引擎对照" ] && cp -a "$HERE/03_双引擎对照" "$WS/" && ok "03_双引擎对照 → $WS/"
else
  say 4 "跳过重建（--build-only），直接编译 $WS"
fi

# ---------------------------------------------------------------- 5. 编译
say 5 "colcon 编译（第一次约 10~40 秒）"
cd "$WS"
set +e
source "/opt/ros/$DISTRO/setup.bash"
set -e
colcon build --symlink-install --event-handlers console_cohesion- 2>&1 | tail -20
if [ ! -f "$WS/install/setup.bash" ]; then
  bad "编译失败 —— 看上面 20 行日志。最常见原因：缺 ros-$DISTRO-ros-gz"
  exit 1
fi
ok "编译完成"

# ---------------------------------------------------------------- 6. 下一步提示
cat <<EOF

$(printf '\033[1;32m==== 环境就绪 ====\033[0m')

  每次开新终端都要 source 一次（两步，别省）：
      source /opt/ros/$DISTRO/setup.bash
      source $WS/install/setup.bash

  MuJoCo 部分（需要 python venv，先装一次）：
      python3 -m venv ~/mjvenv && ~/mjvenv/bin/pip install mujoco numpy matplotlib
      cd $WS/01_MuJoCo基础
      ~/mjvenv/bin/python 01_hello_sim.py
      ~/mjvenv/bin/python 03_render_png.py          # 无界面出图
      MUJOCO_GL=glfw ~/mjvenv/bin/python 02_viewer.py models/diffcar.xml   # 有桌面时看窗口

  Gazebo 部分：
      ros2 launch gz_lab gz_lab.launch.py drive:=circle

EOF
