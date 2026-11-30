#!/usr/bin/env bash
# =============================================================================
# 06_run_all.sh —— 一条命令把「建图 → 存图 → 导航 → 画图」整条链跑完
# =============================================================================
# 课堂演示用：老师敲这一条，屏幕上依次出现
#   ① 仿真起来、激光开始扫
#   ② 地图从空白一格一格长出来
#   ③ 地图存成 nav_map.pgm + nav_map.yaml
#   ④ Nav2 接管，车依次走向 3 个目标点
#   ⑤ 最后出一张「规划路径 vs 实际轨迹」的对比图
#
# 为什么要有这个脚本（讲课口径）：
#   学生的问题不是"某一步不会"，而是"不知道整体串起来是什么顺序"。
#   把 5 步串成一条命令，课堂节奏由老师控制，不受学生操作快慢影响。
#
# 用法：
#   bash 06_run_all.sh                    # 有桌面：开 RViz 窗口
#   bash 06_run_all.sh headless:=true     # 服务器/SSH：无界面
#   bash 06_run_all.sh speed:=0.35        # 慢速（建图质量更好）
#   bash 06_run_all.sh skip_nav:=true     # 只建图不导航（时间不够时）
#
# 全程大约 4~6 分钟（headless 模式 3~4 分钟）。
# =============================================================================
set -eo pipefail
# ★ 不要 set -u：ROS 的 setup.bash 会读未定义变量（AMENT_TRACE_SETUP_FILES），
#   加 -u 会让 source 直接失败，这是最常见的坑之一。

WS="$HOME/slam_nav_ws"
[ -f "$WS/install/setup.bash" ] || {
  echo "❌ 工作空间还没建好，先跑：bash 00_setup_workspace.sh"; exit 1; }
source "$WS/install/setup.bash"

HEADLESS=""
SPEED="0.45"
SKIP_NAV="false"
for a in "$@"; do
  case "$a" in
    headless:=*) HEADLESS="${a#headless:=}" ;;
    speed:=*)    SPEED="${a#speed:=}" ;;
    skip_nav:=*) SKIP_NAV="${a#skip_nav:=}" ;;
    *) echo "未知参数: $a"; exit 1 ;;
  esac
done

OUT="$HOME/slam_out_all"
rm -rf "$OUT"; mkdir -p "$OUT/bird" "$OUT/mapshots" "$OUT/final"

say() { printf "\n\033[1;36m========== %s ==========\033[0m\n" "$1"; }

# ---------------------------------------------------------------- ① 建图
say "①/④ 建图（slam_toolbox + 自动巡场）"
echo "预计 2~3 分钟。地图会从空白逐格长出来。"
echo "想看实时状态，另开终端跑：bash 02_watch_map.sh"

# 巡场司机（auto_explore.py）要等 slam 起来，所以先起 launch 再起司机
ros2 launch nav_car build_map.launch.py \
    headless:="${HEADLESS:-false}" \
    use_rviz:=true \
    autostart_drive:=false &
LAUNCH_PID=$!
trap 'kill $LAUNCH_PID 2>/dev/null || true' EXIT

# 等仿真 + slam_toolbox 起来
echo "→ 等待仿真与 slam_toolbox 就绪（约 20 秒）..."
sleep 20
ros2 lifecycle get /slam_toolbox 2>/dev/null || true

# 起巡场司机
# ★ 加 timeout 兜底：即使巡场司机因为任何原因不自己退出，
#   这里最多等 DRIVE_TIMEOUT 秒就强制收场，绝不把整个脚本卡死。
DRIVE_TIMEOUT=300
# ★ timeout 必须包在 bash -c 里面：
#   `timeout ... ros2 run ...` 是错的 —— ros2 run 是个 Python 入口脚本，
#   它把 "timeout" 当成要执行的可执行文件名，通过 shebang 传参后报
#   "/usr/bin/env: use -[v]S to pass options in shebang lines"，
#   退出码 127，看起来像"巡场秒退"。
#   正确姿势：bash -c "ros2 run ... " 让 timeout 管住整个 bash。
timeout --foreground "$DRIVE_TIMEOUT" bash -c "ros2 run nav_car auto_explore.py --ros-args \
    -p laps:=2 -p speed:=$SPEED \
    -p csv_out:=$OUT/track.csv \
    -p record_images:=true -p image_dir:=$OUT/bird -p image_stride:=3" &
DRIVE_PID=$!

echo ""
echo "→ 巡场中…… 等待完成（最多 ${DRIVE_TIMEOUT}s）"
if wait $DRIVE_PID; then
  echo "→ 巡场正常结束"
else
  rc=$?
  if [ "$rc" = "124" ]; then
    echo "→ ⚠️  巡场超时（${DRIVE_TIMEOUT}s），强制收场"
    pkill -f "[a]uto_explore.py" 2>/dev/null || true
  fi
fi

# ---------------------------------------------------------------- ② 存图
say "②/④ 保存地图"
cd "$OUT/final"
# map_saver_cli 加 30 秒超时：正常只需 0.3 秒，
# 万一 /map 没发布者它会一直等，加超时避免整条链卡住。
timeout 30 ros2 run nav2_map_server map_saver_cli -f nav_map 2>&1 | tail -2 || true
ls -lh "$OUT/final"/nav_map.* 2>/dev/null || echo "⚠️  没生成地图文件"
echo "--- yaml 内容 ---"
cat "$OUT/final/nav_map.yaml" 2>/dev/null || true

# 把地图拷回工作空间，后面的导航要用
cp "$OUT/final/nav_map.pgm" "$WS/src/nav_car/maps/nav_map.pgm" 2>/dev/null || true
cp "$OUT/final/nav_map.yaml" "$WS/src/nav_car/maps/nav_map.yaml" 2>/dev/null || true

# ---------------------------------------------------------------- ③ 导航
if [ "$SKIP_NAV" = "true" ]; then
  say "③/④ 跳过导航（skip_nav:=true）"
else
  say "③/④ 导航（Nav2 + 3 个目标点）"
  # ★ 必须关掉 slam_toolbox：它和 AMCL 都会发 map→odom，
  #   两个发布者抢同一个 TF → 地图闪烁 + Nav2 报 transform 超时。
  kill $LAUNCH_PID 2>/dev/null || true
  sleep 3

  ros2 launch nav_car nav_demo.launch.py \
      map_file:="$WS/src/nav_car/maps/nav_map.yaml" \
      headless:="${HEADLESS:-false}" &
  NAV_PID=$!
  trap 'kill $NAV_PID $LAUNCH_PID 2>/dev/null || true' EXIT

  echo "→ 等 Nav2 激活（约 20 秒）..."
  sleep 20
  ros2 lifecycle get /amcl 2>/dev/null || true

  # 导航目标点最多等 180 秒（3 个点，每个 60 秒上限）
  timeout 180 ros2 run nav_car goto_goals.py --ros-args -p csv_out:="$OUT/nav_track.csv" || \
    echo "  (导航超时或被中断，继续后面的画图步骤)"
fi

# ---------------------------------------------------------------- ④ 画图
say "④/④ 画图：规划路径 vs 实际轨迹"
MAP_PGM="$OUT/final/nav_map.pgm"
if [ -f "$OUT/nav_track.csv" ] && [ -f "$MAP_PGM" ]; then
  python3 "$WS/src/nav_car/scripts/06_plots.py" \
      --csv "$OUT/nav_track.csv" \
      --map "$MAP_PGM" \
      --out "$OUT/nav_result.png" || true
else
  echo "（缺少轨迹或地图文件，跳过绘图）"
  echo "  轨迹: $OUT/nav_track.csv"
  echo "  地图: $MAP_PGM"
fi

say "全部完成"
echo "产物目录: $OUT"
echo "  地图    : $OUT/final/nav_map.pgm + nav_map.yaml"
echo "  建图轨迹: $OUT/track.csv"
echo "  导航轨迹: $OUT/nav_track.csv"
echo "  对比图  : $OUT/nav_result.png"
echo "  俯视帧  : $OUT/bird/  （frame_*.ppm）"
echo ""
echo "★ 停下来：Ctrl+C"
