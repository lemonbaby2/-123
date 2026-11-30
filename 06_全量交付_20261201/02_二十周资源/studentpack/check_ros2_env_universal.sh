#!/usr/bin/env bash
# 三版本通用环境验收脚本：跑完就知道本机 ROS 环境到底行不行
set +u
echo "==================== 1. 系统与版本 ===================="
lsb_release -ds 2>/dev/null || grep PRETTY /etc/os-release
. /etc/os-release; echo "VERSION_ID=$VERSION_ID  CODENAME=$UBUNTU_CODENAME"
echo "arch=$(uname -m)  python=$(python3 -V 2>&1)  kernel=$(uname -r)"

echo
echo "==================== 2. ROS 2 环境 ===================="
if [ -z "$ROS_DISTRO" ]; then
  for d in /opt/ros/*/setup.bash; do [ -f "$d" ] && source "$d" && break; done
fi
echo "ROS_DISTRO=${ROS_DISTRO:-（未加载！请 source /opt/ros/<发行版>/setup.bash）}"
echo "ROS_DOMAIN_ID=${ROS_DOMAIN_ID:-（未设置，建议 export ROS_DOMAIN_ID=183）}"
which ros2 || echo "  ros2 不在 PATH 里"
echo "--- 已安装的 ROS 2 发行版 ---"; ls -d /opt/ros/* 2>/dev/null || echo "  （无）"
echo "--- 关键命令 ---"
for c in xacro check_urdf rviz2 colcon rosdep; do
  printf '  %-12s %s\n' "$c" "$(command -v $c || echo '缺失')"
done
# 注意：tf2_echo / view_frames 不是独立命令，它们是 ros2 run 的目标，
# 所以不能用 command -v 判断，要用 ros2 pkg prefix 判断包在不在。
for e in tf2_ros tf2_tools; do
  if command -v ros2 >/dev/null 2>&1 && ros2 pkg prefix "$e" >/dev/null 2>&1; then
    printf '  %-14s %s\n' "ros2 run $e" "OK"
  else
    printf '  %-14s %s\n' "ros2 run $e" "MISSING"
  fi
done
echo "--- 本节依赖包 ---"
for p in xacro robot-state-publisher joint-state-publisher joint-state-publisher-gui rviz2 tf2-tools tf2-ros; do
  n="ros-${ROS_DISTRO}-${p}"
  printf '  %-46s %s\n' "$n" "$(dpkg -s "$n" >/dev/null 2>&1 && echo OK || echo MISSING)"
done

echo
echo "==================== 3. 图形环境 ===================="
echo "DISPLAY=${DISPLAY:-（空 = 纯命令行，RViz2 起不来）}"
ls /tmp/.X11-unix/ 2>/dev/null || echo "  （无 X11 socket）"
command -v glxinfo >/dev/null && glxinfo -B 2>/dev/null | grep -E 'OpenGL version|Renderer' || echo "  （未装 mesa-utils，无法检查 3D）"

echo
echo "==================== 4. 工作空间 ===================="
echo "HOME=$HOME"
ls -d "$HOME"/*ws 2>/dev/null || echo "  （还没有工作空间，先 mkdir -p ~/robot_ws/src）"
[ -d "$HOME/robot_ws" ] && find "$HOME/robot_ws" -maxdepth 2 -type d | sort

echo
echo "==================== 5. 网络与源 ===================="
. /etc/os-release
echo "--- ROS 源可达性（200 才正常；000=没连上；404=codename 错）---"
for u in "https://mirrors.tuna.tsinghua.edu.cn/ros2/ubuntu/dists/$UBUNTU_CODENAME/Release" \
         "https://mirrors.tuna.tsinghua.edu.cn/rosdistro/ros.key"; do
  printf '  %-78s ' "$u"
  timeout 15 curl -s -o /dev/null -w '%{http_code}\n' "$u" || echo TIMEOUT
done
echo "--- 当前 ROS 源配置 ---"
cat /etc/apt/sources.list.d/ros2.list 2>/dev/null || echo "  （未配置 ros2.list）"

echo
echo "==================== 6. 快速功能测试（10 秒）===================="
if command -v ros2 >/dev/null; then
  ( timeout 8 ros2 run demo_nodes_cpp talker > /tmp/_t.txt 2>&1 & ) ; sleep 3
  ( timeout 5 ros2 run demo_nodes_py listener > /tmp/_l.txt 2>&1 & ) ; sleep 4
  echo "talker  : $(head -1 /tmp/_t.txt 2>/dev/null)"
  echo "listener: $(head -1 /tmp/_l.txt 2>/dev/null)"
  echo "node list: $(ros2 node list 2>/dev/null | tr '\n' ' ')"
  wait 2>/dev/null
else
  echo "ros2 不可用，跳过"
fi
echo
echo "==================== 验收结束 ===================="
