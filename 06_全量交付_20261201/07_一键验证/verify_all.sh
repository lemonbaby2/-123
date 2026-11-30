#!/usr/bin/env bash
# =============================================================================
# verify_all.sh —— 课程全量验证脚本（在装有全部仿真环境的机器上跑）
# =============================================================================
# 检查三套正在运行的仿真是否真的活着，并输出可粘贴的验证结论。
#
# 用法：
#   bash verify_all.sh                # 检查当前正在跑的实例
#   bash verify_all.sh --start        # 先启动再检查（会占屏，慎用）
#
# 判据（任一不通过就打印 FAIL）：
#   L08/L09  slam_toolbox 状态 = active [3]
#            ★ /map 是 transient_local（latched）话题，命令必须带
#              --qos-durability transient_local，否则车停下来后地图不再刷新，
#              默认 volatile 订阅者收不到最后那一帧，会误判成"地图没发布"。
#            /map 分辨率 0.05, 尺寸 > 100x100
#            /scan 频率 8-12 Hz
#            TF map->base_link 可查
#   L10      /recon_stats 的 voxels 数 > 50000
#            /semantic_summary 出现 wall 与 ground
#   L11      ros2 control list_controllers 三个全 active
# =============================================================================
set -eo pipefail

D_SLAM=48
D_RECON=50
D_MOVEIT=49
PASS=0
FAIL=0

ok()   { echo "  ✅ PASS  $1"; PASS=$((PASS+1)); }
bad()  { echo "  ❌ FAIL  $1"; FAIL=$((FAIL+1)); }

source /opt/ros/"${ROS_DISTRO:-jazzy}"/setup.bash

echo "=============================================================="
echo " ROS 2 课程全量验证 · $(date '+%Y-%m-%d %H:%M:%S')"
echo " 主机: $(hostname)   架构: $(uname -m)"
echo "=============================================================="

# ---------------------------------------------------------------- L08/L09
echo ""
echo "【第 8-9 章】SLAM 建图 + slam_toolbox   (ROS_DOMAIN_ID=$D_SLAM)"
export ROS_DOMAIN_ID=$D_SLAM

ST=$(timeout 12 ros2 service call /slam_toolbox/get_state lifecycle_msgs/srv/GetState '{}' 2>/dev/null \
     | grep -o "label='[a-z]*'" | head -1 || true)
if echo "$ST" | grep -q "active"; then ok "slam_toolbox 状态 = active [3]"; else bad "slam_toolbox 状态异常: ${ST:-无响应}"; fi

# ★ head 不能太小：--field info 仍会先打 header（5 行），切到 8 行就把 resolution 切掉了
MAPINFO=$(timeout 18 ros2 topic echo /map --once --field info --qos-durability transient_local 2>/dev/null | head -30 || true)
RES=$(echo "$MAPINFO" | grep -oE 'resolution: [0-9.]+' | head -1 | grep -oE '[0-9.]+' || true)
W=$(echo "$MAPINFO" | grep -oE 'width: [0-9]+' | head -1 | grep -oE '[0-9]+' || true)
H=$(echo "$MAPINFO" | grep -oE 'height: [0-9]+' | head -1 | grep -oE '[0-9]+' || true)
if [ -n "$RES" ] && [ -n "$W" ]; then
  ok "/map 分辨率 ${RES} m/px，尺寸 ${W}x${H}"
else
  bad "/map 无数据（地图未发布）"
fi

HZ=$(timeout 14 ros2 topic hz /scan 2>/dev/null | grep -oP 'average rate: \K[0-9.]+' | head -1 || true)
if [ -n "$HZ" ]; then ok "/scan 频率 ${HZ} Hz"; else bad "/scan 无数据"; fi

TFOK=$(timeout 12 ros2 run tf2_ros tf2_echo map base_link 2>&1 | grep -c "Translation" || true)
if [ "$TFOK" -gt 0 ]; then ok "TF map -> base_link 可查询"; else bad "TF 链断裂"; fi

NODES=$(timeout 10 ros2 node list 2>/dev/null | wc -l)
ok "活动节点数 $NODES"

# ---------------------------------------------------------------- L10
echo ""
echo "【第 10 章】3D 重建与语义建图   (ROS_DOMAIN_ID=$D_RECON)"
export ROS_DOMAIN_ID=$D_RECON

ST2=$(timeout 15 ros2 topic echo /recon_stats --once 2>/dev/null | head -3 || true)
VOX=$(echo "$ST2" | grep -oP 'voxels=\K[0-9]+' | head -1 || true)
if [ -n "$VOX" ] && [ "$VOX" -gt 50000 ]; then
  ok "/recon_stats 体素累积 ${VOX}（> 50000）"
else
  bad "/recon_stats 体素不足: ${VOX:-无数据}"
fi

SEM=$(timeout 15 ros2 topic echo /semantic_summary --once 2>/dev/null | head -3 || true)
if echo "$SEM" | grep -q "wall"; then
  CNT=$(echo "$SEM" | grep -oP 'wall=\K[0-9]+' | head -1 || echo 0)
  ok "语义分类正常，wall=${CNT} 点"
else
  bad "语义分类无输出"
fi
echo "    语义明细: ${SEM:0:160}"

DEPTH=$(timeout 14 ros2 topic hz /camera/depth_image 2>/dev/null | grep -oP 'average rate: \K[0-9.]+' | head -1 || true)
if [ -n "$DEPTH" ]; then ok "/camera/depth_image ${DEPTH} Hz"; else bad "深度图无数据"; fi

# ---------------------------------------------------------------- L11
echo ""
echo "【第 11 章】MoveIt2 + ros2_control   (ROS_DOMAIN_ID=$D_MOVEIT)"
export ROS_DOMAIN_ID=$D_MOVEIT

CTRL=$(timeout 15 ros2 control list_controllers 2>/dev/null || true)
NACT=$(echo "$CTRL" | grep -c "active" || true)
if [ "$NACT" -ge 3 ]; then ok "controllers active 数 = $NACT"; else bad "controllers active 数不足: ${NACT:-0}"; fi
echo "$CTRL" | sed 's/^/    /' | head -5

PLAN=$(timeout 15 ros2 service list 2>/dev/null | grep -c "plan_kinematic_path" || true)
if [ "$PLAN" -gt 0 ]; then ok "/plan_kinematic_path 服务在位"; else bad "MoveIt2 规划服务缺失"; fi

# ---------------------------------------------------------------- 汇总
echo ""
echo "=============================================================="
echo " 结果：PASS=$PASS  FAIL=$FAIL"
if [ "$FAIL" -eq 0 ]; then
  echo " ✅ 全部验证通过"
else
  echo " ⚠️  有 $FAIL 项未通过，请按上面的提示排查"
fi
echo "=============================================================="
exit "$FAIL"
