# 第 9 章 · 3D 重建与语义建图（RGB-D → 点云 → 语义地图）

> 上一章（第 8 章）用 2D 激光做出了**一张平面地图**。
> 这一章回答同一个问题的三维版本：**能不能把整个房间的立体形状建出来，并且知道每个东西是什么？**

对应课程位置：学完 SLAM / Nav2 之后的第一站。也是「VLM 辅助三维语义建图」这条研究线的最小可跑原型。

---

## 1. 一句话讲清这一章在干什么

```
Gazebo 里的 RGB-D 相机  →  每帧反投影成点云  →  按位姿叠加累积  →  按语义重新上色  →  RViz 里转着看
      （数据源）              （几何）            （重建）          （语义）          （验证）
```

四步，每步一个知识点。少任何一步都出不来东西，而且**失败现象各不相同**，这正是它适合当课的原因。

---

## 2. 为什么必须先讲「三路数据缺一不可」

RGB-D 相机一次给三样东西，很多同学只知道前两个：

| 话题 | 内容 | 缺了会怎样 |
|---|---|---|
| `/camera/image` | 彩色图 R8G8B8 | 点云是灰的（没颜色，看不出语义） |
| `/camera/depth_image` | 深度图 32FC1，单位米 | **完全出不来点云** |
| `/camera/camera_info` | 内参 K = (fx, fy, cx, cy) | **图像和深度都有，点云就是不出现** ← 最费时间的一种 |

第三种最难查：`ros2 topic list` 全都正常，`ros2 topic hz` 也有数据，就是没点云。
根因是反投影公式里 fx/fy 无从得知。**没有内参，一个像素算不出一条射线。**

---

## 3. 反投影公式（本章唯一的数学）

给定像素 (u, v) 和深度 d：

```
X = (u - cx) * d / fx
Y = (v - cy) * d / fy
Z = d
```

这个 (X,Y,Z) 落在**光学坐标系**：+Z 朝前（看向场景），+X 朝右，+Y 朝下。

而 ROS 机器人本体用的是 **REP-103**：+X 朝前，+Y 朝左，+Z 朝上。

两者换轴：

```
x_body =  z_opt
y_body = -x_opt
z_body = -y_opt
```

**90% 的「点云方向反了 / 躺在地上」都是漏了这一步。** 代码里在 `rgbd_to_cloud.py` 第 4 步。

---

## 4. 为什么「累积」才是重建

单帧点云只是一个面。相机站着不动，重建出来就是一张薄片 —— 这是学生第一次跑完最常见的困惑。

重建 = **多帧点云在同一个坐标系下叠加**：

1. 每帧点云先在自己的 `camera_link` 系里
2. 查 TF：`camera_link → base_link → odom`
3. 变换过去，再按体素格 (0.05 m) 去重
4. 所有格子拼起来，就是一个房间

体素去重是必须的：10 Hz × 307200 点/帧，不去重几秒钟就几十万重复点，内存直接爆。

---

## 5. 语义这一步，课堂上和真实系统的区别（重要）

**课堂上**：`semantic_label.py` 用「颜色 + 高度」的规则判断。

**真实系统**：换成 VLM / 分割大模型 —— CLIP 给开放词汇标签、GroundingDINO 出检测框、SAM/SAM2 出像素掩码。

两者**数据流完全一致**：

```
点云 → [标注器] → 带标签的点云 → 语义地图
```

所以本节点的接口故意写成「吃 PointCloud2、吐 PointCloud2」。
以后接 CLIP，只改 `classify()` 一个函数，前后都不用动。这就是工程上的**可替换边界**，也是本课想让学生记住的架构意识。

---

## 6. 文件清单

| 文件 | 作用 | 改动频率 |
|---|---|---|
| `worlds/recon_world.sdf` | 10×8 m 场地 + 红箱/绿桶/蓝块/黄柱 | 换场景时改 |
| `models/recon_car/model.sdf` | 差速小车 + `rgbd_camera`（640×480, 10 Hz） | 换机器人时改 |
| `config/bridge.yaml` | Gazebo ↔ ROS 2 话题翻译（11 条） | 加传感器时改 |
| `launch/recon.launch.py` | 一键启动，含时序控制 | 调顺序时改 |
| `scripts/rgbd_to_cloud.py` | **核心**：反投影 + 累积 + 发布 | 调精度时改 |
| `scripts/semantic_label.py` | 语义规则分类 + 着色 | 换 VLM 时改这里 |
| `scripts/auto_drive.py` | 自动巡场两圈 | 基本不改 |
| `rviz/recon3d.rviz` | Orbit 三维视图 + 语义点云 | 调显示时改 |

---

## 7. 跑起来

```bash
bash 00_setup_workspace.sh          # 建 ~/recon3d_ws 并编译（约 5 秒）
source ~/recon3d_ws/install/setup.bash
bash 01_recon.sh                    # 或 ros2 launch recon3d recon.launch.py
```

无桌面的服务器 / 容器里：

```bash
bash 01_recon.sh headless:=true use_rviz:=false
```

---

## 8. 验证（三条，缺一条都不算跑通）

```bash
# ① 深度图在出（应 ~10 Hz）
ros2 topic hz /camera/depth_image

# ② 点云在累积（voxels 数应持续增长）
ros2 topic echo /recon_stats

# ③ 语义在分类（应看到 box / barrel / block / wall / ground 各自点数）
ros2 topic echo /semantic_summary
```

RViz 里应该看到：
- 一个**粉/白/红/绿/蓝**混色的三维房间，能用鼠标拖着转
- 四面墙呈白色（`wall`）、地面深灰（`ground`）、三个物体分别红/绿/蓝
- 转一圈能看出中央柱子的高度

---

## 9. 踩坑清单（都是实测出来的）

| 现象 | 根因 | 修法 |
|---|---|---|
| 有图像有深度，就是没点云 | `camera_info` 没桥接 | `bridge.yaml` 加 CameraInfo 那一条 |
| 点云糊成一团、原点附近一大坨 | 深度图里的 0 / inf 没滤 | 代码里 `valid = isfinite(d) & (d>min) & (d<max)` |
| 点云躺在地上 / 方向反了 | 光学系 → 机器人系没换轴 | 换轴三步：`x=z, y=-x, z=-y` |
| 点云整体偏移 | 静态 TF 的数值和 `model.sdf` 里不一致 | 两边必须都是 `0.20 0 0.22, pitch 0.10` |
| 只有正前方一个薄片 | 车没动，只有单视角 | 开 `auto_drive`，或手动发 `/cmd_vel` |
| RViz 里点云一闪就没 | QoS 是 Volatile | PointCloud2 用 `Transient Local` |
| Gazebo GUI 起不来（ARM/无显示器） | `libgallium` / `dri2` 崩溃，硬件限制 | `headless:=true` |
| 帧率暴跌 | `stride:=1` 全画幅 + 体素太小 | `stride:=3 voxel:=0.05` 起步 |

---

## 10. 和后面课程的关系

- **往深走**：把 `semantic_label.py` 的规则换成 CLIP/SAM → 开放词汇语义地图（对应学位论文方向）
- **往应用走**：语义点云投影成 2D costmap → 接 Nav2 → 「语义目标导航」（"去那个红箱子旁边"）
- **往 3DGS 走**：这里用点云表达场景，3DGS 用高斯球表达，输入同为多视角 RGB-D —— 这是下一步

---

*本包所有代码在 DGX（Ubuntu 24.04 + ROS 2 Jazzy + Gazebo Harmonic 8.11，aarch64）实测通过。*
