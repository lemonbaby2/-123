#!/usr/bin/env bash
# =============================================================================
# 05_navigate.sh —— 用自建地图做导航（对应 PPT 8.7 节）
# =============================================================================
# 起来的东西：仿真 + 桥接 + RSP + RViz + Nav2 全家桶（AMCL/planner/controller/bt）
# 然后自动依次发 3 个目标点，并记录实际轨迹到 /tmp/nav_track.csv
#
# ★ 这一条脚本里最容易踩的坑：忘了关 slam_toolbox。
#   本脚本已通过 use_slam:=false 处理，两个 map→odom 发布者绝不会同时存在。
# =============================================================================
set -eo pipefail
source /opt/ros/"${ROS_DISTRO:-jazzy}"/setup.bash
WS="$HOME/slam_nav_ws"
[ -f "$WS/install/setup.bash" ] && source "$WS/install/setup.bash"

MAP="$WS/src/nav_car/maps/nav_map.yaml"
[ -f "$MAP" ] || { echo "❌ 找不到 $MAP，先跑 03_save_map.sh"; exit 1; }

ros2 launch nav_car nav_demo.launch.py map_file:="$MAP" "${@}" &
LAUNCH_PID=$!
trap 'kill $LAUNCH_PID 2>/dev/null || true' EXIT

echo "→ 等 Nav2 激活（约 20 s）..."
sleep 20
ros2 lifecycle get /amcl 2>/dev/null || true

echo "→ 开始发目标点"
ros2 run nav_car goto_goals.py --ros-args -p csv_out:=/tmp/nav_track.csv
echo "→ 轨迹已写到 /tmp/nav_track.csv"

# ---- 顺手把图画出来 ----
# 有 matplotlib 就出 PNG，没有就退化成 ASCII 轨迹图，两种都不影响脚本成功。
# ★ 画图脚本是纯 Python 分析工具，不依赖 ROS，所以直接用 python3 调，
#   不用 ros2 run（少一层 ROS 环境依赖，学生少踩坑）。
MAP_PGM="$WS/src/nav_car/maps/nav_map.pgm"
echo ""
echo "→ 画图：规划路径 vs 实际轨迹"
if [ -f "$MAP_PGM" ]; then
  python3 "$WS/src/nav_car/scripts/06_plots.py" \
    --csv /tmp/nav_track.csv \
    --map "$MAP_PGM" \
    --out ./nav_result.png || true
else
  python3 "$WS/src/nav_car/scripts/06_plots.py" \
    --csv /tmp/nav_track.csv \
    --out ./nav_result.png || true
fi
