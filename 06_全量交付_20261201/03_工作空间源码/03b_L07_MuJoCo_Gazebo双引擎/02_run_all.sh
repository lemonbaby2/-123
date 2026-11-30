#!/usr/bin/env bash
# =============================================================================
# 02_run_all.sh —— 一条命令把两个引擎的成果图全部出齐
# =============================================================================
# 课堂演示用：老师敲这一条，屏幕上依次出现
#   ① MuJoCo 单摆 / 倒立摆 / 差速车 / 机械臂  四张渲染图
#   ② MuJoCo 差速车画圆的轨迹图 + 里程计误差数字
#   ③ MuJoCo 机械臂末端跟踪误差曲线
#   ④ Gazebo 车载相机图 + 俯视相机图
#
# 用法：
#   bash 02_run_all.sh              # 全跑
#   bash 02_run_all.sh mj           # 只跑 MuJoCo 部分
#   bash 02_run_all.sh gz           # 只跑 Gazebo 部分
#
# 产物统一放到 ./out/
# =============================================================================
set -eo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
OUT="$HERE/out"
mkdir -p "$OUT"

WHICH="${1:-all}"
VENV="${MJVENV:-$HOME/mjvenv}"
PY="$VENV/bin/python"

say() { printf "\n\033[1;36m========== %s ==========\033[0m\n" "$1"; }

# ---------------------------------------------------------------- MuJoCo
if [ "$WHICH" = "all" ] || [ "$WHICH" = "mj" ]; then
  say "MuJoCo 部分（4 个模型渲染 + 2 组控制实验）"

  if [ ! -x "$PY" ]; then
    echo "⚠️  没找到 venv：$VENV"
    echo "   先跑：bash 00_install_deps.sh"
    exit 1
  fi

  cd "$HERE/01_MuJoCo基础"

  echo "→ ① 渲染四张模型图（EGL 离屏）"
  MUJOCO_GL=egl "$PY" 03_render_png.py --out_dir "$OUT" || \
    echo "  （渲染失败，检查 MUJOCO_GL 与显卡驱动）"

  echo ""
  echo "→ ② 倒立摆 PD 平衡"
  "$PY" 04_cartpole_balance.py || echo "  （跳过）"

  echo ""
  echo "→ ③ 差速车画圆 + 里程计误差"
  "$PY" 05_diffcar_drive.py || echo "  （跳过）"

  echo ""
  echo "→ ④ 机械臂画圆 + 跟踪误差"
  "$PY" 06_arm_reach.py || echo "  （跳过）"

  ls -lh "$OUT" | head -20
fi

# ---------------------------------------------------------------- Gazebo
if [ "$WHICH" = "all" ] || [ "$WHICH" = "gz" ]; then
  say "Gazebo 部分（车载相机 + 俯视相机）"

  if [ -f "$HOME/mj_gz_ws/install/setup.bash" ]; then
    source "$HOME/mj_gz_ws/install/setup.bash"
  else
    echo "⚠️  工作空间没建好，先跑：bash 00_setup_workspace.sh"
    exit 1
  fi

  echo "→ 启动仿真（无界面模式，服务器上必须这样）"
  echo "   提示：gui:=false 会自动加 --headless-rendering"

  # 后台起仿真
  ros2 launch gz_lab gz_lab.launch.py gui:=false drive:=circle &
  LAUNCH_PID=$!
  trap 'kill $LAUNCH_PID 2>/dev/null || true' EXIT

  echo "→ 等仿真起来（约 12 秒）..."
  sleep 12

  # 07_snap_gazebo.py 用的是 argparse（不是 ROS 参数），
  # 所以参数要直接跟在脚本后面，不能用 --ros-args -p。
  # 它会把同一个话题的多帧存成 out/ 目录下的 000.png / 001.png ...
  echo "→ ① 存车载相机图 + 俯视相机图"
  mkdir -p "$OUT/gz"
  ros2 run gz_lab 07_snap_gazebo.py \
      --topic /camera/image --topic /birdview/image \
      --out "$OUT/gz" --count 2 --timeout 40 || echo "  （跳过）"

  echo ""
  echo "→ 停止仿真"
  kill $LAUNCH_PID 2>/dev/null || true
  sleep 2
  ls -lh "$OUT"/gz_*.png 2>/dev/null || true
fi

say "全部完成"
echo "产物目录: $OUT"
ls -1 "$OUT" 2>/dev/null
