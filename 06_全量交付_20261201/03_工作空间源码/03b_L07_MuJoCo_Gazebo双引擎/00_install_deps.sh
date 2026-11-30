#!/usr/bin/env bash
# =============================================================================
# 00_install_deps.sh —— 一条命令装齐两个引擎的全部依赖（三版本通用）
# =============================================================================
# 学生最常卡在"装不上"这一步：
#   Ubuntu 22.04 上要装 ros-humble-ros-ign-gazebo（Ignition 时代）
#   Ubuntu 24.04 上是 ros-jazzy-ros-gz
#   Ubuntu 26.04 上是 ros-lyrical-ros-gz
#   而且包名在 ROS 1 和 ROS 2 之间换过一次名字，抄错就装不上。
#
# 这个脚本的逻辑：
#   1) 认系统 → 推出 ROS 发行版名
#   2) 探测 Gazebo 集成包到底叫什么（ign 还是 gz），两种都试
#   3) 打印**一整行可粘贴的 apt 命令**（不自己 sudo —— 脚本里 sudo 会要密码，
#      在 SSH / 自动化环境里必然卡住）
#   4) MuJoCo 侧用 venv，不污染系统 Python
#
# 用法：
#   bash 00_install_deps.sh              # 打印命令 + 建 venv
#   bash 00_install_deps.sh --apt        # 顺便直接执行 apt（需要 sudo 密码）
#   bash 00_install_deps.sh --venv-only  # 只装 MuJoCo 的 Python 依赖
# =============================================================================
set -eo pipefail

RUN_APT=0
VENV_ONLY=0
for a in "$@"; do
  case "$a" in
    --apt)       RUN_APT=1 ;;
    --venv-only) VENV_ONLY=1 ;;
    *) echo "未知参数: $a"; exit 1 ;;
  esac
done

say() { printf "\033[1;36m[%s]\033[0m %s\n" "$1" "$2"; }
ok()  { printf "\033[1;32m  ✔\033[0m %s\n" "$1"; }
bad() { printf "\033[1;31m  ✘\033[0m %s\n" "$1"; }
warn(){ printf "\033[1;33m  !\033[0m %s\n" "$1"; }

# ---------------------------------------------------------------- 1. 认系统
say 1 "识别系统"
if [ -r /etc/os-release ]; then
  . /etc/os-release
  UBUNTU_VER="${VERSION_ID:-unknown}"
else
  bad "读不到 /etc/os-release，这不是 Ubuntu？"; exit 1
fi

case "$UBUNTU_VER" in
  22.04) DISTRO=humble  ;;
  24.04) DISTRO=jazzy   ;;
  26.04) DISTRO=lyrical ;;
  *)     DISTRO="${ROS_DISTRO:-jazzy}"
         warn "未登记的 Ubuntu $UBUNTU_VER，默认按 $DISTRO 处理" ;;
esac
ok "Ubuntu $UBUNTU_VER → ROS 2 $DISTRO"

# ---------------------------------------------------------------- 2. 探测 Gazebo 包名
say 2 "探测 Gazebo 集成包的名字"
GZ_PKGS=""
if [ -f "/opt/ros/$DISTRO/setup.bash" ]; then
  source "/opt/ros/$DISTRO/setup.bash"
  # 两种命名都探一次：Ignition 时代是 ros-ign-gazebo / ros-ign-bridge，
  # 之后统一改成 ros-gz-sim / ros-gz-bridge
  if ros2 pkg prefix ros_gz_sim >/dev/null 2>&1; then
    GZ_PKGS="ros-$DISTRO-ros-gz-sim ros-$DISTRO-ros-gz-bridge ros-$DISTRO-ros-gz-image"
    ok "已装 ros_gz_sim（新版命名）"
  elif ros2 pkg prefix ros_ign_gazebo >/dev/null 2>&1; then
    GZ_PKGS="ros-$DISTRO-ros-ign-gazebo ros-$DISTRO-ros-ign-bridge"
    ok "已装 ros_ign_gazebo（旧版命名）"
  else
    GZ_PKGS="ros-$DISTRO-ros-gz-sim ros-$DISTRO-ros-gz-bridge ros-$DISTRO-ros-gz-image"
    warn "都没装，将按新版命名安装"
  fi
else
  bad "/opt/ros/$DISTRO 不存在 —— ROS 2 没装"
  echo "    先装 ROS 2："
  echo "      https://docs.ros.org/en/$DISTRO/Installation/Ubuntu-Install-Debs.html"
  echo "    （需要先加 ROS 2 apt 源，见官方文档）"
  exit 1
fi

APT_LINE="sudo apt update && sudo apt install -y \
ros-$DISTRO-desktop \
ros-$DISTRO-ros-gz-bridge \
ros-$DISTRO-ros-gz-image \
ros-$DISTRO-tf2-ros \
ros-$DISTRO-robot-state-publisher \
ros-$DISTRO-joint-state-publisher \
ros-$DISTRO-rviz2 \
python3-colcon-common-extensions \
python3-venv"

# ---------------------------------------------------------------- 3. 打印 apt 命令
say 3 "Gazebo / ROS 侧依赖"
if [ "$RUN_APT" = "1" ]; then
  warn "正在执行 apt，需要 sudo 密码……"
  # shellcheck disable=SC2086
  eval "$APT_LINE" || { bad "apt 失败"; exit 1; }
  ok "apt 完成"
else
  echo ""
  echo "  请复制下面这一整行执行（需要 sudo 密码）："
  echo ""
  echo "    $APT_LINE"
  echo ""
  echo "  ★ 不确定 Gazebo 包名？先只装桥接这几个："
  echo "    sudo apt install -y $GZ_PKGS"
  echo ""
fi

# ---------------------------------------------------------------- 4. MuJoCo venv
if [ "$VENV_ONLY" = "1" ]; then
  say 4 "只装 MuJoCo 侧"
else
  say 4 "MuJoCo 侧（用 venv，不污染系统 Python）"
fi

VENV="${MJVENV:-$HOME/mjvenv}"
if [ -x "$VENV/bin/python" ]; then
  ok "venv 已存在：$VENV"
  "$VENV/bin/python" -c "import mujoco; print('   mujoco', mujoco.__version__)" 2>/dev/null \
    || warn "mujoco 没装好，执行下面这行补装："
else
  echo "  → 创建 venv：$VENV"
  python3 -m venv "$VENV" || { bad "创建 venv 失败（sudo apt install python3-venv）"; exit 1; }
  ok "venv 创建完成"
fi

echo "  → 安装 Python 依赖（mujoco / numpy / matplotlib / pillow）"
"$VENV/bin/pip" install --quiet --upgrade pip || true
"$VENV/bin/pip" install --quiet mujoco numpy matplotlib pillow || {
  bad "pip 安装失败（检查网络 / 换国内镜像）"
  echo "    镜像加速：$VENV/bin/pip install -i https://pypi.tuna.tsinghua.edu.cn/simple mujoco numpy matplotlib pillow"
  exit 1
}

"$VENV/bin/python" - <<'PY'
import mujoco, numpy, matplotlib
print('   mujoco     ', mujoco.__version__)
print('   numpy      ', numpy.__version__)
print('   matplotlib ', matplotlib.__version__)
PY
ok "Python 依赖就绪"

# ---------------------------------------------------------------- 5. 下一步
cat <<EOF

$(printf '\033[1;32m==== 依赖安装完成 ====\033[0m')

  接下来：
      bash 00_setup_workspace.sh          # 建工作空间 + 编译
      source ~/mj_gz_ws/install/setup.bash
      cd ~/mj_gz_ws/01_MuJoCo基础
      MUJOCO_GL=egl $VENV/bin/python 03_render_png.py    # 无桌面出图
      MUJOCO_GL=glfw $VENV/bin/python 02_viewer.py models/diffcar.xml   # 有桌面看窗口

EOF
