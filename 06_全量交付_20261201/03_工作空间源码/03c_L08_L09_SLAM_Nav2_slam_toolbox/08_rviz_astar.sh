#!/usr/bin/env bash
# =============================================================================
# 08_rviz_astar.sh —— 在 DGX 桌面上打开 RViz 大窗口，演示 A* 规划
# =============================================================================
# 这个脚本干的事：
#   1) 起仿真（无界面，服务器没有显示器也跑得动）
#   2) 起 Nav2 全家桶（AMCL 定位 + Smac A* 全局规划 + DWB 局部控制）
#   3) 起 RViz **真窗口**，显示：
#        · /map                     —— 静态地图
#        · /global_costmap/costmap —— **A* 的代价地图**（膨胀后的搜索空间）
#        · /plan                   —— **A* 算出来的全局路径**（青色粗线）
#        · /local_costmap/costmap  —— DWB 局部代价地图
#        · /scan                   —— 激光雷达实时扫描
#        · TF 树                   —— map→odom→base_link→laser_link
#   4) 自动发 3 个目标点，让车沿着 A* 路径动起来
#   5) 用 scrot 截屏、ffmpeg 录屏，产物落到 ~/rviz_out/
#
# ★ 关键：RViz 需要真实的 X display ★
#   DGX 的桌面是 GNOME on X11，socket 在 /tmp/.X11-unix/X0，
#   所以要设：
#       export DISPLAY=:0
#       export XAUTHORITY=/run/user/1000/gdm/Xauthority
#   （这两行不设，RViz 会报 "could not connect to display"）
#   ★ 而且 gz sim 必须用 -s（只跑服务端）！
#     带 GUI 的话 Gazebo 会去抢同一个 X display，和 RViz 打架，
#     表现是两个窗口互相遮挡/黑屏。仿真数据用离屏渲染（--headless-rendering），
#     显示器全留给 RViz。
#
# 用法：
#   bash 08_rviz_astar.sh              # 开窗口 + 自动演示 + 截图录屏
#   bash 08_rviz_astar.sh no_video     # 只截图不录屏
#   bash 08_rviz_astar.sh keep_open    # 演示完不关窗口（自己看）
# =============================================================================
set -eo pipefail

WS="$HOME/slam_nav_ws"
[ -f "$WS/install/setup.bash" ] || {
  echo "❌ 先跑 bash 00_setup_workspace.sh"; exit 1; }
source "$WS/install/setup.bash"

# ---------- X display ----------
export DISPLAY="${DISPLAY:-:0}"
export XAUTHORITY="${XAUTHORITY:-/run/user/1000/gdm/Xauthority}"
export GZ_PARTITION="${GZ_PARTITION:-w08rviz}"
export ROS_DOMAIN_ID="${ROS_DOMAIN_ID:-43}"

OUT="$HOME/rviz_out"
rm -rf "$OUT"; mkdir -p "$OUT"

MODE="${1:-full}"

say() { printf "\n\033[1;36m========== %s ==========\033[0m\n" "$1"; }

# ---------- 0. 检查显示环境 ----------
say "0/4 检查显示环境"
if [ ! -S "/tmp/.X11-unix/X0" ]; then
  echo "❌ 找不到 X0 socket，DGX 上没有可用的桌面显示。"
  echo "   可选方案："
  echo "   ① 起 Xvfb 虚拟显示（无 GPU 加速，RViz 会很慢但能出图）："
  echo "      Xvfb :99 -screen 0 1600x1000x24 &"
  echo "      export DISPLAY=:99"
  echo "   ② 或者只看无界面的 RViz 截图版（本脚本已内置 scrot 兜底）"
  exit 1
fi
echo "  DISPLAY=$DISPLAY  XAUTHORITY=$XAUTHORITY"

# ---------- 1. 起仿真 + Nav2 ----------
say "1/4 启动仿真与 Nav2"
cat > "$HOME/run_rviz_nav.sh" <<'EOS'
#!/bin/bash
source /opt/ros/jazzy/setup.bash
source $HOME/slam_nav_ws/install/setup.bash
export ROS_DOMAIN_ID=43 GZ_PARTITION=w08rviz
export DISPLAY=:0 XAUTHORITY=/run/user/1000/gdm/Xauthority
ros2 launch nav_car nav_demo.launch.py \
    map_file:=$HOME/slam_nav_ws/src/nav_car/maps/nav_map.yaml \
    headless:=true use_rviz:=false
EOS
chmod +x "$HOME/run_rviz_nav.sh"

systemctl --user stop rviznav 2>/dev/null || true
systemd-run --user --unit=rviznav --collect bash -lc \
    "bash $HOME/run_rviz_nav.sh > $OUT/nav.log 2>&1" >/dev/null 2>&1
echo "  Nav2 启动中，等待 AMCL 定位建立…"

for i in $(seq 1 24); do
  sleep 5
  st=$(ros2 lifecycle get /amcl 2>/dev/null | tr -d ' ' || true)
  ps=$(ros2 lifecycle get /planner_server 2>/dev/null | tr -d ' ' || true)
  if [ "$st" = "active[3]" ] && [ "$ps" = "active[3]" ]; then
    echo "  ✓ AMCL / planner_server 均已 active（第 $((i*5)) 秒）"
    break
  fi
  printf "."
done
echo ""
ros2 lifecycle get /amcl 2>/dev/null || true
ros2 lifecycle get /planner_server 2>/dev/null || true

# ---------- 2. 起 RViz 大窗口 ----------
say "2/4 打开 RViz 窗口（A* 可视化）"
RVIZ_CFG="$WS/src/nav_car/rviz/nav_astar.rviz"
[ -f "$RVIZ_CFG" ] || RVIZ_CFG="$WS/src/nav_car/rviz/nav.rviz"

# 窗口最大化，方便截图与录屏
wmctrl -r "RViz" -b add,fullscreen 2>/dev/null || true

nohup rviz2 -d "$RVIZ_CFG" > "$OUT/rviz.log" 2>&1 &
RVIZ_PID=$!
echo "  RViz PID=$RVIZ_PID  配置=$RVIZ_CFG"
sleep 12

# ---------- 3. 自动发目标点，让 A* 动起来 ----------
say "3/4 发目标点（观察 A* 路径与代价地图）"
( timeout 150 ros2 run nav_car goto_goals.py --ros-args \
    -p csv_out:=$OUT/nav_track.csv > "$OUT/goto.log" 2>&1 ) &
GOTO_PID=$!

# 边跑边录屏 + 定时截图
if [ "$MODE" != "no_video" ]; then
  say "4/4 录制屏幕"
  ffmpeg -y -f x11grab -framerate 20 -video_size $(xdotool getdisplaygeometry 2>/dev/null || echo 1920x1080) \
    -i "$DISPLAY" -t 150 -c:v libx264 -pix_fmt yuv420p -crf 23 \
    "$OUT/rviz_astar.mp4" >/dev/null 2>&1 &
  REC_PID=$!
fi

# 每 10 秒截一张
( for i in $(seq 1 14); do
    sleep 10
    scrot -o "$OUT/shot_$(printf %02d $i).png" 2>/dev/null || \
      import -window root "$OUT/shot_$(printf %02d $i).png" 2>/dev/null || true
  done ) &
SHOT_PID=$!

wait $GOTO_PID 2>/dev/null || true
sleep 3
[ -n "${SHOT_PID:-}" ] && kill $SHOT_PID 2>/dev/null || true
sleep 2
[ -n "${REC_PID:-}" ] && kill -INT $REC_PID 2>/dev/null || true
sleep 2

# ---------- 收尾 ----------
say "完成"
ls -lh "$OUT"/*.png "$OUT"/*.mp4 2>/dev/null | head -20
echo ""
echo "产物目录: $OUT"

if [ "$MODE" != "keep_open" ]; then
  echo "关闭 RViz…"
  kill $RVIZ_PID 2>/dev/null || true
  sleep 2
  pkill -f "[r]viz2" 2>/dev/null || true
  systemctl --user stop rviznav 2>/dev/null || true
else
  echo "窗口保留中（自己看）。关闭：pkill rviz2"
fi
