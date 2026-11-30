# 01 · MuJoCo 基础（纯 Python，不需要 colcon）

> 目标：从"加载一个 MJCF 文件"到"自己写一个控制器并出图"，6 个脚本按顺序跑完。
> 这一层**不碰 ROS**，是纯粹的物理引擎入门。Gazebo 那一层才接 ROS。

---

## 一、四个模型文件（MJCF = 整个场景一个 XML）

| 文件 | 场景 | 讲什么 |
|---|---|---|
| `models/pendulum.xml` | 单摆 | **最小 MJCF**：讲 `<mujoco>` / `<worldbody>` / `<body>` / `<joint>` / `<geom>` 五个标签的结构 |
| `models/cartpole.xml` | 倒立摆（车 + 杆） | 讲控制：PD 平衡、状态空间、为什么杆比车重就救不回来 |
| `models/diffcar.xml` | 双轮差速小车 | 讲运动学：`v/ω = R`，和 Gazebo 那一层是**同一台车**（轮半径 0.035、轮距 0.20） |
| `models/arm2.xml` | 两连杆机械臂 | 讲逆运动学：极坐标 → 关节角，末端画圆 |

---

## 二、6 个脚本的顺序（别跳）

```
01_hello_sim.py     加载模型 → 步进 → 打印状态
      ↓
02_viewer.py        有桌面时开交互窗口（拖鼠标旋转、滚轮缩放）
      ↓
03_render_png.py    没桌面时出图（EGL 离屏渲染，存 PNG）
      ↓
04_cartpole_balance.py   倒立摆 PD 平衡（第一个"自己写的控制器"）
      ↓
05_diffcar_drive.py      差速车画圆 / 8 字 + 里程计误差统计
      ↓
06_arm_reach.py          机械臂画圆 + 逆运动学 + 跟踪误差
```

**为什么 03 排在 02 后面**：03 是 02 的"无桌面替身"。
先在有桌面的机器上用 02 理解"我看到的东西就是渲染出来的"，再用 03 理解
"渲染其实是一张离屏缓冲区里的数组，和窗口没关系"。

---

## 三、怎么跑

```bash
# 一次性准备
python3 -m venv ~/mjvenv
~/mjvenv/bin/pip install -r requirements.txt

cd ~/mj_gz_ws/01_MuJoCo基础

# 01 最小示例
~/mjvenv/bin/python 01_hello_sim.py

# 02 交互窗口（要有桌面！服务器上会崩）
MUJOCO_GL=glfw ~/mjvenv/bin/python 02_viewer.py models/diffcar.xml

# 03 无桌面出图（服务器 / SSH 必用这个）
MUJOCO_GL=egl ~/mjvenv/bin/python 03_render_png.py

# 04 倒立摆（会弹 matplotlib 窗口看曲线）
~/mjvenv/bin/python 04_cartpole_balance.py

# 05 差速车画圆
~/mjvenv/bin/python 05_diffcar_drive.py

# 06 机械臂画圆
~/mjvenv/bin/python 06_arm_reach.py
```

---

## 四、MUJOCO_GL 是什么（学生最爱问）

MuJoCo 的 OpenGL 后端有三种，用环境变量切换：

| 值 | 后端 | 用在哪 |
|---|---|---|
| `glfw` | 创建真实窗口 | `02_viewer.py`（要有桌面） |
| `egl` | **离屏渲染**，不建窗口 | `03_render_png.py`（服务器没显示器时用这个） |
| `osmesa` | 软件 OpenGL | 兜底，比 EGL 慢很多，驱动不支持 EGL 时用 |

> **服务器上忘了设 `MUJOCO_GL=egl`** → 报
> `Failed to initialize EGL` 或 `glfw: Error initializing GLFW`。
> 这不是 MuJoCo 坏了，是它默认想开窗口。

---

## 五、实测数据（DGX spark-a8d2 / Ubuntu 24.04 / MuJoCo 3.x）

| 脚本 | 结果 |
|---|---|
| `01_hello_sim.py` | 单摆摆动正常，`qpos` 每步更新 |
| `03_render_png.py` | EGL 离屏渲染 960×720，4 个模型都出图成功 |
| `04_cartpole_balance.py` | 5 s 末态 \|θ\| = 0.032 rad，峰值推力 7.35 N |
| `05_diffcar_drive.py` | 圆半径实测 ≈ 0.498 m（理论 0.500），里程计相对误差 **1.97%**（8.7 m 路程） |
| `06_arm_reach.py` | 末端平均跟踪误差 **0.0102 m**（目标圆 R=0.35 m） |

---

## 六、坑（都踩过）

1. **`import mujoco.viewer` 写在函数里面会遮蔽模块名** —
   函数体内 `mujoco.MjModel` 就变成 `viewer.MjModel` → `AttributeError`。
   正解：`from mujoco import viewer as mjviewer`。

2. **速度执行器 `kv` 给太大直接 NaN** ——
   `diffcar.xml` 里 `kv="1"` 是定版值（配 `armature="0.005"`）。
   改成 `kv="8"` → 力矩冲到 100+ N·m，小惯量轮子数值发散，仿真冻住。

3. **杆比车重 = 物理上救不回来** ——
   `cartpole.xml` 里 cart 1.0 kg、rod 0.12 kg、tip 0.03 kg。
   调参时先确认质量比，再调增益，顺序反了会白折腾一下午。

4. **默认 headlight 太暗 / 太亮** ——
   深灰地面在投影仪上是一片黑；调过头就一片死白。
   定版：ambient=0.30 diffuse=0.42，地面改成浅灰棋盘格
   `rgb1="0.62 0.66 0.71"`。

5. **`mj_resetDataKeyframe` 之后要重新读 `qpos`** ——
   复位后旧的位姿缓存是脏的。

---

## 七、和 Gazebo 那层的关系

| | MuJoCo（本目录） | Gazebo（`../02_Gazebo基础`） |
|---|---|---|
| 场景描述 | 一个 `.xml` 到底 | `.sdf` 世界 + 每个模型一个 `.sdf` |
| 跑起来 | `python 01_hello_sim.py` | `ros2 launch gz_lab gz_lab.launch.py` |
| 传感器 | 写在 XML 里 | 写在模型里 + **世界要加 Sensors 插件** |
| 出图 | `mujoco.Renderer` | 相机传感器 → 话题 → ROS 订阅存 PNG |
| 接 ROS | 要自己写 node 桥 | 天生一体（`ros_gz_bridge`） |

**同一台差速车**（轮半径 0.035 m、轮距 0.20 m、车重 0.8 kg）、
**同一组指令**（v=0.45 m/s, ω=0.90 rad/s），
两边画出来的圆半径都应该是 0.50 m —— 这是双引擎对照那节课的核心锚点。

---

*本目录全部脚本与模型文件均在 DGX 实机跑通，数据是实测值。*
