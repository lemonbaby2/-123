# 02 · Gazebo 基础（标准 ROS 2 ament_cmake 包）

> 目标：一条 launch 命令把「仿真 + 桥接 + 驱动」全拉起来，
> 并且**在没有任何桌面的服务器上也能出图**。

---

## 一、包结构

```
src/gz_lab/
├── package.xml        依赖声明
├── CMakeLists.txt     只做"装资源 + 装脚本"，没有编译产物
├── worlds/gz_lab.sdf 世界：地面 + 障碍 + 光照 + **俯视相机**
├── models/diff_car/
│   ├── model.sdf      车身 + 两轮 + 万向轮 + 车载相机 + 激光
│   └── model.config   模型"名片"（让 <include><uri>model://diff_car</uri></include> 能用）
├── config/bridge.yaml ros_gz_bridge 话题对照表
├── launch/gz_lab.launch.py  一条命令拉起全部
└── scripts/
    ├── drive_node.py     发 /cmd_vel（circle / eight / straight）
    └── 07_snap_gazebo.py 订阅相机话题存 PNG
```

---

## 二、怎么跑

```bash
source ~/mj_gz_ws/install/setup.bash

# 有桌面
ros2 launch gz_lab gz_lab.launch.py

# 让车自己画圆
ros2 launch gz_lab gz_lab.launch.py drive:=circle

# 服务器 / SSH 无界面（关键：gui:=false）
ros2 launch gz_lab gz_lab.launch.py gui:=false drive:=circle

# 存一张车载相机图
ros2 run gz_lab 07_snap_gazebo.py --ros-args -p out:=/tmp/cam.png
```

---

## 三、launch 里那 4 步的顺序（不能乱）

```
① 设 GZ_SIM_RESOURCE_PATH / IGN_GAZEBO_RESOURCE_PATH
      ↓  否则 model://diff_car 找不到，报 "Unable to find model"
② 启动 gz sim 加载世界
      ↓  物理世界先起来
③ 延时 3 秒 ros_gz_sim create 把车塞进世界
      ↓  世界没建好时 create 直接失败
④ 延时 4 秒起 ros_gz_bridge
      ↓  车在 world 里了，话题才存在
⑤ 延时 6 秒起 drive_node（发 cmd_vel）
```

**手打这 5 条命令时，人一定会漏第 ① 步。**
这就是为什么必须写成 launch。

---

## 四、三版本通用怎么做到的

```python
def sim_cmd():
    if shutil.which("gz"):  return ["gz", "sim"]     # 24.04 / 26.04
    if shutil.which("ign"): return ["ign", "gazebo"] # 22.04 Fortress
```

**桥接**为什么不直接用 `-c bridge.yaml`：
`-c/--config` 是较新版本 ros_gz_bridge 才有的参数，
Ubuntu 22.04 和 24.04 自带的版本都还没有 —— 传了会直接退出，
报 `process has died exit code 255`，日志里只打一坨 usage，很难看懂。

所以 launch 里读 yaml，再拼成 `话题@ROS类型[gz类型` 的命令行形式，三个版本都认。

| 方向 | 符号 | 含义 |
|---|---|---|
| GZ_TO_ROS | `[` | Gazebo → ROS |
| ROS_TO_GZ | `]` | ROS → Gazebo |
| BIDIRECTIONAL | `@` | 双向 |

---

## 五、五个"静默失败"（不报错，就是不工作）

| # | 现象 | 根因 | 正解 |
|---|---|---|---|
| 1 | 车完全不动，日志一句错都没有 | `type="continuous"` 关节在 Harmonic/DART 上等于固定件 | 改 `type="revolute"` + 写 `<limit>` |
| 2 | 相机拍出来是深蓝色车壳 + 一片地面 | `<sensor>` 不写 `<pose>`，相机埋在车壳里 | 加 `<pose>0.12 0 0.10 0 0.16 0</pose>` |
| 3 | 话题永远没有发布者，也不报错 | 世界里少了 `gz-sim-sensors-system` 插件 | 世界 `<world>` 里加这个 `<plugin>` |
| 4 | `ros2 topic info` 显示 Publisher count 1，但收不到数据 | bridge 两边话题名不一致，`@` 写法会在 gz 侧新建一个空话题 | **两边同名**（本包 sensor 的 `<topic>` 直接写 `/camera/image`） |
| 5 | 订阅端永远收不到帧 | 订阅端用 RELIABLE，配了 BEST_EFFORT 发布端 | 订阅必须 `BEST_EFFORT` |

还有两个服务器专属的：

6. **相机话题有名字但永远不发画面** → 加 `--headless-rendering`
   （本包 `gui:=false` 时自动加）。
7. **Gazebo 窗口一片黑** → 服务器上 display 是断开的，
   `X` 屏幕只有 640×480，Ogre 建 EGL 上下文失败（`libEGL: failed to create dri2 screen`）。
   `LIBGL_ALWAYS_SOFTWARE=1` 也没用 —— 只能走离屏渲染这条路。

---

## 六、桥接表怎么读

`config/bridge.yaml` 里每一行是一条桥接规则：

```yaml
- ros_topic_name: "/camera/image"     # ROS 侧话题
  gz_topic_name: "/camera/image"      # ★ Gazebo 侧话题（必须同名！）
  ros_type_name: "sensor_msgs/msg/Image"
  gz_type_name: "gz.msgs.Image"
  direction: GZ_TO_ROS
```

> **本包最重要的约定：两边话题名必须一样。**
> 不是"最好一样"，是"必须一样" ——
> 不一样时 bridge 不报错，它会在 gz 侧悄悄建一个新话题，
> 于是 ROS 侧订阅的那个话题永远没有数据。

---

## 七、实测数据（DGX / Ubuntu 24.04 / ROS 2 Jazzy / Gazebo 8.11）

| 项目 | 结果 |
|---|---|
| `colcon build` | 1 package finished（约 0.9 s） |
| `/odom` 频率 | 29.4 Hz |
| 车载相机 | 640×480 `rgb8`，15 Hz，`/camera/image` |
| 俯视相机 | 800×800 `rgb8`，15 Hz，`/birdview/image` |
| 差速车画圆（v=0.45, ω=0.90） | 半径实测 ≈ 0.50 m，与 v/ω 一致 |
| `ros2 pkg executables gz_lab` | 2（drive_node.py、07_snap_gazebo.py） |

---

*本包所有 SDF / launch / 脚本均在 DGX 实机跑通。*
