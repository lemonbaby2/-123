#!/usr/bin/env bash
# =============================================================================
# 07_map_growth.sh —— 记录"地图是怎么一格一格长出来的"（建图过程可视化）
# =============================================================================
# 讲课价值：
#   学生对 SLAM 最常见的误解是"地图是仿真器自带的"。
#   这个脚本每隔一段时间存一张地图快照，攒成一组，
#   学生一眼就能看到：地图不是凭空出现的，而是激光一帧帧扫出来的。
#
# 它怎么工作：
#   1) 后台起一个循环，每 N 秒调一次 map_saver_cli 存一张图
#   2) 同时把俯视相机帧也存下来（如果车上有俯视相机）
#   3) 存完用 08_plot_growth.py 拼成一张对比图
#
# 用法（建图期间另开一个终端跑）：
#   bash 07_map_growth.sh            # 默认每 20 秒一张，共 8 张
#   bash 07_map_growth.sh 15 10      # 每 15 秒一张，共 10 张
#   bash 07_map_growth.sh 20 8 /tmp/growth   # 指定输出目录
# =============================================================================
set -eo pipefail

WS="$HOME/slam_nav_ws"
[ -f "$WS/install/setup.bash" ] || {
  echo "❌ 先跑 bash 00_setup_workspace.sh"; exit 1; }
source "$WS/install/setup.bash"

INTERVAL="${1:-20}"      # 每隔几秒存一张
COUNT="${2:-8}"          # 存几张
OUTDIR="${3:-$WS/src/nav_car/maps/growth}"

mkdir -p "$OUTDIR"
echo "→ 每 ${INTERVAL} 秒存一张，共 ${COUNT} 张 → $OUTDIR"

for i in $(seq 1 "$COUNT"); do
  # 存之前先确认 /map 有发布者，否则存出来是空图
  if ! ros2 topic list 2>/dev/null | grep -qx "/map"; then
    echo "  [$i] /map 还没发布，等一下…"
    sleep "$INTERVAL"; continue
  fi
  # 每个快照加 20 秒超时：
  # map_saver_cli 正常 0.3 秒就存完，但如果 /map 没有发布者，它会**一直等下去**，
  # 于是后面的快照一个都存不上，整个循环看起来"卡住了"。
  # 加了超时后：存不上就跳过这一张，继续下一张，最后统一提示哪几张缺了。
  if ( cd "$OUTDIR" && timeout 20 ros2 run nav2_map_server map_saver_cli \
         -f "growth_$(printf %02d $i)" ) >/dev/null 2>&1; then
    echo "  [$i/$COUNT] 已存 growth_$(printf %02d $i).pgm"
  else
    echo "  [$i/$COUNT] 存失败（跳过：slam 还没 activate，或 /map 无发布者）"
  fi
  sleep "$INTERVAL"
done

echo ""
echo "→ 全部存完，拼图："
python3 "$WS/src/nav_car/scripts/08_plot_growth.py" --dir "$OUTDIR" || \
  echo "  （没装 matplotlib？单独跑 08_plot_growth.py 会提示）"
echo ""
echo "→ 文件在 $OUTDIR"
ls -1 "$OUTDIR"/*.pgm 2>/dev/null | head -20
