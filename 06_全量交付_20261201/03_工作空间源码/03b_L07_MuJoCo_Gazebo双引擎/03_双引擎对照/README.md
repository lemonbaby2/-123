# 第 7 课 · 双引擎对照

同一台差速小车（轮半径 0.035 m、轮距 0.20 m、车重 0.8 kg），
同一组指令（线速度 0.45 m/s、角速度 0.90 rad/s），
分别在 MuJoCo 与 Gazebo 里跑 30 秒，看**哪些结论能互相对上、哪些对不上**。

---

## 一、概念对照表（讲课时直接投这张表）

| 概念 | MuJoCo（MJCF） | Gazebo（SDF） | 备注 |
|---|---|---|---|
| 一个场景 | 一个 `.xml` 到底 | `.sdf` 世界 + 每个模型一个 `.sdf` | SDF 更像「网页 + CDN 资源」 |
| 刚体 | `<body>`（含 geom 的质量） | `<link>` + `<inertial>` | SDF 必须显式写惯量才精确 |
| 几何 | `<geom type="box">` | `<collision>` + `<visual>` | SDF 碰撞与渲染**分开**，可不一样 |
| 关节 | `<joint type="hinge">` | `<joint type="revolute">` + `<limit>` | **Gazebo 的 continuous 在 DART 上有坑** |
| 驱动器 | `<actuator><velocity kv=...>` | 插件 `DiffDrive` | MuJoCo 是「执行器」，Gazebo 是「系统插件」 |
| 传感器 | `<sensor>`（可选 camera/lidar） | `<sensor>` + 世界里的 `Sensors` 插件 | Gazebo 少插件 = 静默失败 |
| 视觉渲染 | EGL 离屏，`mujoco.Renderer` | Ogre2，sensor 出 topic | 两边都能无桌面出图 |
| 和 ROS 的关系 | 无（要自己写 node 桥） | 天生一体（`ros_gz_bridge`） | 这是两者最大的分工差异 |
| 接触模型 | 软接触（solref/solimp） | DART/ODE 接触约束 | 打滑量不同，别指望数字完全一样 |

---

## 二、哪些指标可以互相对上

| 指标 | 能不能对上 | 说明 |
|---|---|---|
| 差速运动学半径 `R = v/ω` | ✅ 能 | 纯几何，两个引擎都必须给出 0.50 m ±10% |
| 圆周周期 `T = 2π/ω` | ✅ 能 | 同理，纯几何 |
| 里程计累计误差 | ⚠️ 同量级 | 都依赖打滑，量级一致（都 <5%），数值不同 |
| 轮子转速 | ⚠️ 同量级 | 依赖摩擦与接触刚度 |
| 能耗 / 力矩峰值 | ❌ 别比 | 接触模型不同，差一倍都正常 |
| 碰撞后行为 | ❌ 别比 | 恢复系数、接触刚度完全不同 |

**讲课口径**：能对上的是**运动学**，对不上的是**接触动力学**。
所以做算法验证用 MuJoCo（快、可复现），做系统集成交付用 Gazebo（和 ROS 一体）。

---

## 三、怎么做这个实验

### 3.1 MuJoCo 侧

```bash
cd ~/mj_gz_ws/01_MuJoCo基础
MUJOCO_GL=egl ~/mjvenv/bin/python 05_diffcar_drive.py circle --png
```

输出（本机实测）：

```
[结果] 平均位置误差 0.172 m  相对 1.97%（路程 8.7 m）
       经验：轮式里程计 2% 以内算正常（打滑+轮距误差）；超过 10% 就是参数写错了
[出图] .../mj_diffcar_track.png
```

### 3.2 Gazebo 侧

```bash
# 终端 A
ros2 launch gz_lab gz_lab.launch.py gui:=false drive:=circle
# 终端 B（等 A 起来后）
python3 ~/mj_gz_ws/03_双引擎对照/trace_circle.py 30
```

输出：

```
Gazebo 侧实测（30.0 秒，882 帧，29.4 Hz）
  轨迹总长 L      : 13.50 m
  拟合圆半径 R    : 0.498 m
  理论半径 v/ω    : 0.500 m
  相对误差        : 0.4%
```

### 3.3 怎么读这两个结果

- 半径 0.498 vs 0.500 → **运动学一致**，说明两边差速公式、轮距、轮半径都写对了。
- MuJoCo 里程计误差 1.97%、Gazebo 侧 ~1% → **同量级**，差异来自接触模型，属正常。
- 如果 Gazebo 侧半径明显偏大（比如 0.6 m）→ 先查 `wheel_separation` 是不是写成了 0.24；
  偏小就查 `wheel_radius`。

---

## 四、把 MuJoCo 的 PD 参数搬到 Gazebo 上会怎样

MuJoCo 的 `<velocity kv=1>` 对应 Gazebo 的 `DiffDrive` 插件（内部也是速度伺服）。
**不能直接搬数值**，因为：

| | MuJoCo | Gazebo DiffDrive |
|---|---|---|
| 指令单位 | 轮子角速度 rad/s | 车身线速度 + 角速度 m/s, rad/s |
| 最大加速度 | 无（执行器力矩限幅） | `<max_linear_acceleration>` |
| 力矩上限 | 执行器 `ctrlrange` | 关节 `<limit><effort>` |

换算口径（Gazebo 侧要写的）：

```
wheel_linear_speed = v ± ω · L / 2
wheel_angular      = wheel_linear_speed / R
```

本包里 `DiffDrive` 插件替我们做了这一步，所以**指令直接给 v 和 ω**。
MuJoCo 那边得手动换算 —— `05_diffcar_drive.py` 里就是这么写的：

```python
d.ctrl[0] = (v - w * L / 2) / R     # 左轮角速度
d.ctrl[1] = (v + w * L / 2) / R     # 右轮角速度
```

这两种写法放在一起讲，学生一下就明白「谁替你做了换算」。
