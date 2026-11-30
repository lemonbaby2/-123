#!/usr/bin/env bash
# ============================================================
#  第 8—9 章 SLAM 建图  ·  一键验证（课堂上当场展示用）
#  逐条打印判据的实测值，最后给出 PASS / FAIL 汇总
#
#  ★ 两个踩过的坑，改脚本时务必保留：
#    1) 判 slam_toolbox 状态要用 service call get_state，
#       `ros2 lifecycle get` 在本机 Jazzy 上经常无响应（超时）。
#    2) /map 是 transient_local（latched）话题，必须带
#       --qos-durability transient_local，否则订阅者收不到缓存帧。
#       且 --field info 仍会先打印 header（5 行），head 不能太小，
#       切 8 行刚好把 resolution 切掉 —— 用 30。
# ============================================================
export ROS_DOMAIN_ID=48
source /opt/ros/"${ROS_DISTRO:-jazzy}"/setup.bash 2>/dev/null
source "$HOME/slam_nav_ws/install/setup.bash" 2>/dev/null

PASS=0; FAIL=0
ok(){ printf "  \033[32m✅ PASS\033[0m  %s\n" "$1"; PASS=$((PASS+1)); }
no(){ printf "  \033[31m❌ FAIL\033[0m  %s\n" "$1"; FAIL=$((FAIL+1)); }

echo "══════════════════════════════════════════════════════"
echo "  SLAM 建图实测验证    ROS_DOMAIN_ID=$ROS_DOMAIN_ID"
echo "  $(hostname)   $(date '+%Y-%m-%d %H:%M:%S')"
echo "══════════════════════════════════════════════════════"

# ① slam_toolbox 生命周期（用 service call，不用 lifecycle get）
ST=$(timeout 15 ros2 service call /slam_toolbox/get_state \
      lifecycle_msgs/srv/GetState '{}' 2>/dev/null \
      | grep -o "label='[a-z]*'" | head -1 || true)
if echo "$ST" | grep -q "active"; then
  ok "slam_toolbox 状态 = active [3]"
else
  no "slam_toolbox 状态异常：${ST:-无响应}"
fi

# ② /map 元数据（transient_local + head 30）
MAPINFO=$(timeout 20 ros2 topic echo /map --once --field info \
            --qos-durability transient_local 2>/dev/null | head -30 || true)
RES=$(echo "$MAPINFO" | grep -oE 'resolution: [0-9.]+' | head -1 | grep -oE '[0-9.]+' || true)
Wd=$(echo "$MAPINFO"  | grep -oE 'width: [0-9]+'  | head -1 | grep -oE '[0-9]+' || true)
Ht=$(echo "$MAPINFO"  | grep -oE 'height: [0-9]+' | head -1 | grep -oE '[0-9]+' || true)
if [ -n "$RES" ] && [ -n "$Wd" ]; then
  ok "/map 分辨率 ${RES} m/px，尺寸 ${Wd}x${Ht}"
else
  no "/map 无数据（地图未发布）"
fi

# ③ /scan 频率
FR=$(timeout 15 ros2 topic hz /scan 2>/dev/null \
      | grep -oE 'average rate: [0-9.]+' | head -1 | grep -oE '[0-9.]+' || true)
if [ -n "$FR" ]; then ok "/scan 频率 ${FR} Hz"; else no "/scan 无数据"; fi

# ④ TF map -> base_link
TFN=$(timeout 12 ros2 run tf2_ros tf2_echo map base_link 2>&1 | grep -c "Translation" || true)
if [ "${TFN:-0}" -gt 0 ]; then ok "TF map -> base_link 可查询"; else no "TF 链断裂"; fi

# ⑤ 活动节点数
NN=$(timeout 10 ros2 node list 2>/dev/null | wc -l || echo 0)
if [ "$NN" -ge 5 ]; then ok "活动节点数 $NN"; else no "活动节点数 $NN（偏少）"; fi

echo "══════════════════════════════════════════════════════"
echo " 结果：PASS=$PASS  FAIL=$FAIL"
if [ "$FAIL" -eq 0 ]; then
  printf " \033[32m✅ 全部验证通过\033[0m\n"
else
  printf " \033[31m❌ 存在未通过项\033[0m\n"
fi
echo "══════════════════════════════════════════════════════"
