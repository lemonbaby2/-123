#!/usr/bin/env bash
# =============================================================================
# ROS 2 三版本通用安装脚本
#   Ubuntu 22.04 -> ROS 2 Humble
#   Ubuntu 24.04 -> ROS 2 Jazzy
#   Ubuntu 26.04 -> ROS 2 Lyrical Luth
# 说明：使用清华镜像源（packages.ros.org 在国内常超时）。
#       22.04/24.04/26.04 三个系统的命令完全相同 —— 差别只在自动识别出的发行版名。
# =============================================================================
set -e

if [ "$(id -u)" = "0" ]; then
  echo "请不要用 root 运行本脚本；脚本内部会调用 sudo。"; exit 1
fi

. /etc/os-release
case "$VERSION_ID" in
  22.04) ROS_WANT="humble"  ;;
  24.04) ROS_WANT="jazzy"   ;;
  26.04) ROS_WANT="lyrical" ;;
  *) echo "暂不支持的 Ubuntu 版本：$PRETTY_NAME（本脚本支持 22.04 / 24.04 / 26.04）"; exit 1 ;;
esac
echo "=============================================="
echo "系统：$PRETTY_NAME  (codename: $UBUNTU_CODENAME)"
echo "将安装：ROS 2 $ROS_WANT"
echo "=============================================="

echo "[1/7] 基础工具与 universe 源 ..."
sudo apt update
sudo apt install -y software-properties-common curl gnupg lsb-release ca-certificates
sudo add-apt-repository universe -y

echo "[2/7] 导入 ROS 2 签名密钥（清华镜像，实测 200 / 1167 字节）..."
curl -sSL https://mirrors.tuna.tsinghua.edu.cn/rosdistro/ros.key -o /tmp/ros.key
sudo install -m 0644 /tmp/ros.key /usr/share/keyrings/ros-archive-keyring.gpg
ls -l /usr/share/keyrings/ros-archive-keyring.gpg

echo "[3/7] 添加清华 ROS 2 源（codename 自动填写，三版本通用）..."
echo "deb [arch=$(dpkg --print-architecture) signed-by=/usr/share/keyrings/ros-archive-keyring.gpg] https://mirrors.tuna.tsinghua.edu.cn/ros2/ubuntu $UBUNTU_CODENAME main" \
  | sudo tee /etc/apt/sources.list.d/ros2.list >/dev/null
cat /etc/apt/sources.list.d/ros2.list

echo "[4/7] 刷新索引 ..."
sudo apt update

echo "[5/7] 安装 ROS 2 $ROS_WANT 桌面版与开发工具 ..."
sudo apt install -y ros-${ROS_WANT}-desktop ros-dev-tools

echo "[6/7] 初始化 rosdep（失败不阻断）..."
sudo rosdep init 2>/dev/null || true
rosdep update || true

echo "[7/7] 配置环境变量（自动探测写法，三版本通用）..."
if ! grep -q '/opt/ros/\*/setup.bash' "$HOME/.bashrc" 2>/dev/null; then
  echo 'for d in /opt/ros/*/setup.bash; do [ -f "$d" ] && source "$d"; break; done' >> "$HOME/.bashrc"
fi
if ! grep -q 'ROS_DOMAIN_ID' "$HOME/.bashrc" 2>/dev/null; then
  echo 'export ROS_DOMAIN_ID=183' >> "$HOME/.bashrc"
fi
mkdir -p "$HOME/robot_ws/src"

echo
echo "==================== 安装完成 ===================="
echo "请新开一个终端，然后执行："
echo "  printenv ROS_DISTRO        # 应为 $ROS_WANT"
echo "  ros2 --help | head"
echo "  ros2 doctor --report"
echo
echo "验收发布订阅（开两个终端）："
echo "  ros2 run demo_nodes_cpp talker"
echo "  ros2 run demo_nodes_py listener"
echo "=================================================="
