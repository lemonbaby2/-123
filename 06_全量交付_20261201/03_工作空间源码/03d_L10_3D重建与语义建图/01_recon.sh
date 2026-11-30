#!/usr/bin/env bash
# =============================================================================
# 01_recon.sh —— 启动 3D 重建与语义建图（对应 PPT 9.3 节）
# =============================================================================
# 一条命令拉起：Gazebo 世界 + recon_car(RGB-D) + ros_gz_bridge
#               + 静态 TF + rgbd_to_cloud + semantic_label + auto_drive + RViz2
#
# 用法：
#   bash 01_recon.sh                    # 有桌面：开窗口
#   bash 01_recon.sh headless:=true     # 服务器/无显示器：只跑仿真服务
#   bash 01_recon.sh drive:=false       # 不自动巡场，自己用 cmd_vel 控制
#   bash 01_recon.sh use_rviz:=false    # 省内存
# =============================================================================
set -eo pipefail
WS="$HOME/recon3d_ws"
source /opt/ros/"${ROS_DISTRO:-jazzy}"/setup.bash
[ -f "$WS/install/setup.bash" ] && source "$WS/install/setup.bash"

echo "--------------------------------------------------------------"
echo " 3D 重建开始。接下来 1-2 分钟会自动发生："
echo "   1) Gazebo 加载 10x8 m 场地（红箱 / 绿桶 / 蓝块 / 黄柱）"
echo "   2) recon_car 载入，RGB-D 相机开始出图（10 Hz）"
echo "   3) 点云逐帧累积，RViz 里从无到有长出一个三维房间"
echo "   4) semantic_label 按「颜色 + 高度」给点上色"
echo "   5) 小车绕两圈，把四面墙补全"
echo ""
echo " 怎么确认它在干活（另开终端）："
echo "   ros2 topic hz /camera/depth_image     # 应 ~10 Hz"
echo "   ros2 topic echo /recon_stats          # voxels 数应持续增长"
echo "   ros2 topic echo /semantic_summary     # 每类点数统计"
echo "--------------------------------------------------------------"
ros2 launch recon3d recon.launch.py "$@"
