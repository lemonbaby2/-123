# MuJoCo × Gazebo 双引擎机器人仿真入门

> 一个压缩包，两台引擎，同一台差速小车。
> 目标：一节课下来，学生能自己建工作空间、自己跑仿真、自己出图、自己看懂报错。

---

## 一、这个包解决什么问题

学生学仿真最常死在三处：

| 卡点 | 现象 | 本包怎么治 |
|---|---|---|
| 环境 | `gz sim` 找不到、`colcon build` 0 packages、中文路径炸 rosidl | `00_setup_workspace.sh` 自动识别 22.04/24.04/26.04 并建工作空间 |
| 看不见 | 服务器/SSH 上 Gazebo 窗口一片黑 | 用**相机传感器离屏渲染**出图，不依赖桌面 |
| 对不上 | MuJoCo 和 Gazebo 各跑一遍，结论互相矛盾 | `03_双引擎对照` 用同一个指令、同一组尺寸做量化对比 |

**两个引擎的分工（讲课口径）：**

- **MuJoCo**：物理精度和速度第一，MJCF 一个文件描述整个场景，适合做**控制算法**（RL、MPC、轨迹跟踪）。
- **Gazebo**：和 ROS 2 天生一体，SDF 世界 + 模型分离，适合做**系统集成**（传感器、导航、多机）。
- 两个都会 ≠ 浪费时间，而是**一个用来验证数学，一个用来验证工程**。

---

## 二、目录结构

```
pkg/
├── 00_install_deps.sh             ← ★ 第一步：装齐两个引擎的依赖（三版本通用）
├── 00_setup_workspace.sh          ← 第二步：建工作空间 + 编译（三版本通用）
├── 02_run_all.sh                  ← 第三步：一键出齐所有成果图（课堂演示用）
├── README.md                      ← 本文件
├── 01_MuJoCo基础/                 ← 纯 Python，不需要 colcon
│   ├── models/
│   │   ├── pendulum.xml           单摆（最小 MJCF，讲结构用）
│   │   ├── cartpole.xml           倒立摆（讲控制用）
│   │   ├── diffcar.xml            双轮差速小车（和 Gazebo 同一台车）
│   │   └── arm2.xml               两连杆机械臂（讲运动学用）
│   ├── requirements.txt           Python 依赖（mujoco/numpy/matplotlib/pillow）
│   ├── README.md                  本目录的详细说明
│   ├── 01_hello_sim.py            最小可跑：加载 → 步进 → 打印状态
│   ├── 02_viewer.py               有桌面时开交互窗口
│   ├── 03_render_png.py           无桌面出图（EGL 离屏渲染）
│   ├── 04_cartpole_balance.py     倒立摆 PD 平衡（含扫码调参）
│   ├── 05_diffcar_drive.py        差速车画圆/8 字 + 里程计误差
│   └── 06_arm_reach.py            机械臂画圆（逆运动学 + 跟踪误差）
├── 02_Gazebo基础/
│   ├── README.md                  本目录的详细说明（4 个静默失败对照表）
│   └── src/gz_lab/                ← 标准 ament_cmake 包
│       ├── worlds/gz_lab.sdf      世界：物理/光照/地面/障碍/俯视相机
│       ├── models/diff_car/       模型：车身 + 两轮 + 万向轮 + 车载相机
│       ├── config/bridge.yaml     ros_gz_bridge 话题对照表
│       ├── launch/gz_lab.launch.py 一条命令拉起仿真+桥+驱动
│       └── scripts/
│           ├── drive_node.py      发 cmd_vel（circle/eight/straight）
│           └── 07_snap_gazebo.py  订阅相机话题存 PNG
└── 03_双引擎对照/
    ├── README.md                  对照表：概念映射 + 实测数据
    └── trace_circle.py            量 Gazebo 侧圆的半径，跟 MuJoCo 比
```

---

## 三、三分钟跑起来

```bash
# 1) 解压后进目录
cd pkg

# 1.5) 装依赖（第一次必跑；会打印一整行可粘贴的 apt 命令）
bash 00_install_deps.sh
bash 00_install_deps.sh --apt      # 想让它直接执行 apt 也可以

# 2) 一条命令建工作空间 + 编译（自动认 Ubuntu 版本）
bash 00_setup_workspace.sh

# 3) 开新终端，source 两次（别省，省了就找不到包）
source /opt/ros/jazzy/setup.bash          # 22.04 写 humble，26.04 写 lyrical
source ~/mj_gz_ws/install/setup.bash

# 4) MuJoCo 侧（先装一次 venv）
python3 -m venv ~/mjvenv
~/mjvenv/bin/pip install mujoco numpy matplotlib pillow
cd ~/mj_gz_ws/01_MuJoCo基础
MUJOCO_GL=egl ~/mjvenv/bin/python 01_hello_sim.py

# 5) Gazebo 侧
ros2 launch gz_lab gz_lab.launch.py drive:=circle
# 服务器没有桌面时：
ros2 launch gz_lab gz_lab.launch.py gui:=false drive:=circle
```

### 或者：一条命令出齐所有成果图（课堂演示用）

```bash
bash 02_run_all.sh              # MuJoCo 四张渲染图 + 两组控制实验 + Gazebo 两张相机图
bash 02_run_all.sh mj           # 只跑 MuJoCo
bash 02_run_all.sh gz           # 只跑 Gazebo
```

产物统一在 `pkg/out/`。

---

## 四、三个 Ubuntu 版本的对照表

| | Ubuntu 22.04 | Ubuntu 24.04 | Ubuntu 26.04 |
|---|---|---|---|
| ROS 2 | Humble | Jazzy | Lyrical |
| Gazebo | Fortress | Harmonic | Jetty |
| 仿真命令 | `ign gazebo` | `gz sim` | `gz sim` |
| SDF 版本 | 1.8 | 1.9 | 1.9+ |
| `cmd_vel` 类型 | `Twist` | `Twist`（插件内部） | `Twist` |
| 桥接配置 | 只能命令行拼 | 支持 `-c yaml` | 支持 `-c yaml` |

**代码里怎么做到三版本通用**（`gz_lab.launch.py` 第 37 行）：

```python
def sim_cmd():
    if shutil.which("gz"):  return ["gz", "sim"]     # 24.04 / 26.04
    if shutil.which("ign"): return ["ign", "gazebo"] # 22.04
```

**桥接怎么做到三版本通用**：不传 `-c bridge.yaml`（22.04 不支持），而是读 yaml
再拼成 `话题@ROS类型[gz类型` 的命令行形式，三个版本都认。

---

## 五、本包实测记录（DGX spark-a8d2 / Ubuntu 24.04 / ROS 2 Jazzy / Gazebo 8.11）

| 项目 | 结果 |
|---|---|
| `colcon build` | 1 package finished（约 0.9 s） |
| `/odom` 频率 | 29.4 Hz |
| 差速车画圆（指令 0.45 m/s + 0.90 rad/s） | 半径实测 ≈ 0.50 m，与 v/ω 一致 |
| 车载相机 | 640×480 `rgb8`，15 Hz，`/camera/image` |
| 俯视相机 | 800×800 `rgb8`，15 Hz，`/birdview/image` |
| MuJoCo 倒立摆 | 5 s 末态 \|θ\|=0.012 rad，最大推力 7.35 N → 稳住 |
| MuJoCo 差速里程计 | 8.7 m 路程，相对误差 **1.97%** |
| MuJoCo 机械臂画圆 | 平均跟踪误差 **0.0102 m**（R=0.35 m） |
| MuJoCo 离屏渲染 | EGL 后端，960×720，无需显示器 |

---

## 六、踩过的坑（都是真踩的，不是抄文档）

1. **`type="continuous"` 关节在 Harmonic/DART 上等于固定件**
   现象：车完全不动，日志一句错都没有。改 `type="revolute"` + 写 `<limit>` 立刻好。

2. **`<sensor>` 不写 `<pose>`，相机埋在车壳里**
   拍出来是一块深蓝色 + 一片地面。看见这个现象先查 pose，别怀疑渲染。

3. **世界文件里少 `gz-sim-sensors-system` 插件**
   话题永远没有发布者，不报错。这是「静默失败」第一名。

4. **bridge 两边话题名不一致时，`@` 一行写法会把 gz 侧建成新话题**
   现象：`ros2 topic info` 显示 Publisher count 1，但收不到数据。
   正解：两边同名（本包把 sensor 的 `<topic>` 直接写成 `/camera/image`）。

5. **订阅相机必须 BEST_EFFORT**
   RELIABLE 订阅端配 BEST_EFFORT 发布端 = 静默不匹配，查一整晚。

6. **服务器上没 `--headless-rendering`，相机不渲染**
   话题有名字、无画面。本包 launch 在 `gui:=false` 时自动补这个参数。

7. **MuJoCo 默认 headlight 太暗**
   深灰地面在投影仪上就是一片黑。本包把 ambient 提到 0.30、地面改成浅灰棋盘格。

8. **`diffcar.xml` 速度执行器 `kv` 给到 8 会炸**
   力矩冲到 100+ N·m，小惯量轮子直接 NaN。定版 `kv=1` + `armature=0.005`。

---

## 七、下一步

- 想看**真 ROS 闭环**：把 `07_snap_gazebo.py` 的图喂给一个订阅 `/camera/image` 的巡线节点。
- 想做**双引擎同一控制律**：`03_双引擎对照/README.md` 里有把 PD 参数搬来搬去的完整做法。
- 想做**多机器人**：世界文件里复制 `<model name="diff_car">`，改 `namespace` 与话题前缀。

---

*包内所有脚本、模型、世界文件均在本机 + DGX 上实测通过；图片是实机渲染结果，不是示意图。*
