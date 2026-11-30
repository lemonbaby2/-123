# 第 8 章 · 轮式机器人的建图与导航（slam_toolbox + Nav2）

> 对应《清华【书圈】702535 ROS2 机器人操作系统与 Gazebo 机器人仿真》**第 8 章 1–4 节**
> 目标：学生从零跑通 **建图 → 存图 → 发图 → 导航**，每一步都能看懂日志、都能自己排查。

---

## 一、这个包解决什么问题

学生学 SLAM+导航最常死在四处，本包逐一给了"体检脚本"：

| 卡点 | 现象 | 本包怎么治 |
|---|---|---|
| 装不上 | `nav2_bringup` / `slam_toolbox` 找不到 | `00_setup_workspace.sh` 逐个探测，缺什么打印**一整行可粘贴的 apt 命令** |
| 路径乱 | 每个人工作空间名不一样，课件里的 `get_package_share_directory` 全对不上 | 脚本固定建在 `~/slam_nav_ws` |
| 不出图 | 车在跑，地图纹丝不动，长成一朵放射状扇子 | `02_watch_map.sh` 按「话题→TF→生命周期→覆盖率」四步体检 |
| 不会看 | 跑完了不知道对不对 | `06_plots.py` 把规划路径与实际轨迹叠在底图上，三个数字说话 |

---

## 二、目录结构

```
pkg/
├── 00_setup_workspace.sh        ← 一条命令建工作空间 + 编译（三版本通用）
├── 01_build_map.sh              ← 建图：仿真+桥+RViz+slam_toolbox+自动巡场
├── 02_watch_map.sh              ← 体检：/scan 频率、TF 链、生命周期、覆盖率
├── 03_save_map.sh               ← 存图：map_saver_cli → .pgm + .yaml
├── 04_publish_map.sh            ← 发图：map_server 生命周期三法演示
├── 05_navigate.sh               ← 导航：Nav2 全家桶 + 自动发 3 个目标点
├── 06_run_all.sh                ← 一键跑完：建图→存图→导航→画图（课堂演示用）
├── 07_map_growth.sh             ← 记录"地图怎么长出来"（间隔存快照）
├── README.md                    ← 本文件
└── src/nav_car/                 ← 标准 ament_cmake 包
    ├── package.xml              依赖声明（第 8 章用到的每一个包都列了）
    ├── CMakeLists.txt           只做"装资源 + 装脚本"，无编译产物
    ├── worlds/nav_world.sdf     世界：12×10 m 场地 + **不对称**中央块 + 4 根柱子
    ├── models/nav_car/model.sdf 模型：车身+两轮+万向轮+激光+相机
    ├── models/nav_car/model.config  模型"名片"（供 <include> 用）
    ├── urdf/nav_car.urdf        ROS 侧 URDF（robot_state_publisher 用）
    ├── config/
    │   ├── slam_params.yaml     slam_toolbox 参数（含本课调过的 3 处）
    │   ├── nav2_params.yaml     Nav2 全家桶参数（robot_radius 改 0.32）
    │   └── nav_bridge.yaml      ros_gz_bridge 话题对照表
    ├── rviz/nav.rviz            RViz 配置（Map+LaserScan+Path+Marker）
    ├── maps/                    学生建出来的地图放这里
    └── scripts/
        ├── auto_explore.py      巡场司机（按航点走一圈两圈，完成后自动退出）
        ├── odom_tf.py           由 /odom 发 odom→base_link 的 TF（时间戳取自 /scan）
        ├── goto_goals.py        用 Action 接口发 3 个目标点并记录轨迹
        ├── set_initial_pose.py  给 AMCL 发初始位姿（不解决就整条链起不来）
        ├── 06_plots.py          画图：规划路径 vs 实际轨迹
        └── 08_plot_growth.py    拼图：多张地图快照 + 覆盖率增长曲线
```

---

## 三、五分钟跑起来

```bash
# 1) 解压后进目录
cd pkg

# 2) 一条命令建工作空间 + 编译（自动认 22.04 / 24.04 / 26.04）
bash 00_setup_workspace.sh
# 依赖不全时它会打印一整行 sudo apt install ...，照抄执行后重跑

# 3) 开新终端，source 一次（不 source 就找不到 nav_car 包）
source ~/slam_nav_ws/install/setup.bash

# 4) 建图（跑到自动巡场结束）
bash 01_build_map.sh

# 5) 另开一个终端，实时看地图长出来
bash 02_watch_map.sh

# 6) 存图
bash 03_save_map.sh

# 7) 发图（也可以直接进第 8 步，Nav2 会自己发）
bash 04_publish_map.sh

# 8) 导航（自动发 3 个目标点）
bash 05_navigate.sh

# 9) 画图看结果
python3 src/nav_car/scripts/06_plots.py \
    --csv /tmp/nav_track.csv \
    --map ~/slam_nav_ws/src/nav_car/maps/nav_map.pgm \
    --out ./nav_result.png
```

### 或者：一键跑完整条链（课堂演示用，约 4~6 分钟）

```bash
bash 06_run_all.sh                      # 有桌面
bash 06_run_all.sh headless:=true       # 服务器 / SSH 无界面
```

这条命令依次完成：建图 → 存图 → 关掉 slam_toolbox → Nav2 接管 →
自动走 3 个目标点 → 出「规划路径 vs 实际轨迹」对比图，
中间任何一步的日志都会打印出来。

### 想看"地图是一格一格长出来的"

建图期间另开一个终端：

```bash
bash 07_map_growth.sh 20 8     # 每 20 秒一张，共 8 张
```

结束后自动拼成一张对比图 + 一条覆盖率增长曲线
（`map_growth.png` 与 `map_growth_coverage.png`）。

### 服务器 / SSH 无桌面

```bash
bash 01_build_map.sh headless:=true use_rviz:=false
```

`headless:=true` 会给 `gz sim` 加 `-s --headless-rendering`（无桌面时相机要自建 EGL 上下文，
不加这个参数，传感器话题有名字但永远不发数据，**且不报错**）。

---

## 三之二、完整启动时序（为什么顺序不能错）

`nav_demo.launch.py` 起来后的时间轴（**每一行的延时刻意错开**）：

| 时刻 | 发生什么 | 为什么是这个点 |
|---|---|---|
| +0 s | 仿真、桥接、robot_state_publisher、odom_tf | 先把物理世界和基础 TF 建好 |
| +6 s | **set_initial_pose** 开始发 /initialpose | 必须早于 Nav2，见 7.3 |
| +10 s | Nav2 全家桶启动 | 给 AMCL 留 configure+activate 的时间 |
| +11 s | AMCL 收到初始位姿 → 发出 map→odom | TF 树这时才完整 |
| +11 s | planner_server 激活成功 | base_link→map 查得到了 |

**关键**：如果 `set_initial_pose` 排在 Nav2 之后，
`planner_server` 会先激活失败 → Nav2 内部 abort → **整条 launch 链崩溃** →
初始位姿脚本还没来得及发第一帧就被一起杀了。**这是一个死锁，只能靠时序错开破解。**

建图模式（`build_map.launch.py`）的时序则是：

| 时刻 | 发生什么 |
|---|---|
| +0 s | 仿真 + 桥接 + RSP + odom_tf |
| +3 s | `ros_gz_sim create` 把车放进世界 |
| +4 s | ros_gz_bridge 起（车在世界里了，话题才存在） |
| +6 s | slam_toolbox 起（等它 active） |
| +8 s | RViz 起（可选） |
| 之后 | auto_explore 巡场 |

---

## 四、四个必须记住的关键点（PPT 8.4 节对应）

1. **`slam_toolbox` 是 LifecycleNode** — 必须 `configure` + `activate`。
   判据：`ros2 lifecycle get /slam_toolbox` = `active [3]`，否则 `/map` 的发布者恒为 0。
   课件里 `publish_map.launch.py` 演示了三种激活方式。

2. **地图是两张文件** — `nav_map.pgm`（图像）+ `nav_map.yaml`（分辨率/原点）。
   `map_saver_cli` 一次生成两张，**少一张 map_server 读不出来**。

3. **保存位置 = 当前终端所在目录** — `map_saver_cli -f nav_map` 把文件写在你**敲命令时所在的目录**。
   `03_save_map.sh` 先 `cd` 到 `maps/` 就是为了避免存错地方。

4. **导航前必须关掉 slam_toolbox** — AMCL 和 slam_toolbox 都会发 `map→odom`，
   两个发布者抢同一个 TF，RViz 里地图疯狂闪、Nav2 直接
   `Timed out waiting for transform`。本包 `05_navigate.sh` 用 `use_slam:=false` 处理。

---

## 五、本课调过的三个参数（都是实测踩出来的）

| 参数 | 默认 | 本课改成 | 为什么 |
|---|---|---|---|
| `slam_toolbox transform_timeout` | 0.0 | **0.5** | 按扫描时间戳查 TF 时会抛 `ExtrapolationException`，那一帧被丢弃 → "车跑 60 m、地图不动"，地图长成放射状扇子 |
| `odom_publish_frequency` | 30 | **50** | 里程计频率低于激光时，TF 查询窗口更容易越界 |
| `nav2 robot_radius` | 0.22 | **0.32** | 本车 0.60×0.45 m，外接圆半径 √(0.3²+0.225²)=0.375，取 0.32 略保守 |
| `loop_match_minimum_response_fine` | 0.45 | **0.55** | 场地已做成不对称走廊（防误回环），此项再加一道保险 |

---

## 六、场地为什么做成"不对称"

原设计是 **6×4 m 中央块居中 + 12×10 m 外墙**，四条走廊等宽 3 m。
结果：slam_toolbox 的回环检测把「东走廊」错认成「南走廊」（四个拐角几何完全等价），
位姿图被拉歪，地图长出一圈拖影。

现设计：**中央块 5.6×3.6 偏心在 (0.8, 0.5)**，四条走廊宽度各不相同
（南 3.7 / 东 2.4 / 北 2.7 / 西 4.0 m），每段走廊都有独一无二的"指纹"，
回环不再误判。

> **这是一个真实工程教训**：不是所有场地都适合做 SLAM。
> 对称走廊是 SLAM 的经典病根，工业现场很少这么规矩。

---

## 七、踩过的坑（真踩的，不是抄文档）

> 这一节是本包最值钱的部分。**每一条都是在本机/DGX 上真实卡住、真实定位、真实修好的**，
> 而且都是"不报错但就是不行"或"报错信息完全指不到真凶"的类型。

### 7.1 Nav2 参数 `slam` 必须写大写 `'False'`

```
[ERROR] [launch]: Caught exception in launch: name 'false' is not defined
```

Nav2 Jazzy 的 `bringup_launch.py` 内部是
`PythonExpression(['not ', slam, ' and ', use_localization])`，
而 `PythonExpression` 内部是 **`eval(expr)`**，不是字符串比较：

| 传的值 | eval 出来的表达式 | 结果 |
|---|---|---|
| `'False'` | `not False and True` | ✅ 合法 |
| `'false'` | `not false and true` | ❌ **NameError** |

**现象极其误导**：整个 launch 链崩掉，但错误信息里完全看不出是哪个参数写错了。

### 7.2 `use_localization` 必须是 `'True'`

传 `'False'` 的后果不是报错，而是 **map_server 和 AMCL 都不启动**：

```
[planner_server]: Failed to activate global_costmap because transform
                  from base_link to map did not become available
                  tf error: Invalid frame ID "map" ... frame does not exist
```

TF 树里根本没有 `map` 这个坐标系 —— 因为**只有 AMCL 会发 map→odom**。
正确的组合：`slam='False'`（不用 SLAM）+ `use_localization='True'`（用 AMCL 定位）。

### 7.3 AMCL 必须先收到初始位姿

```
[amcl]: AMCL cannot publish a pose or update the transform.
        Please set the initial pose...
```

AMCL 是**基于定位**的，不知道车在地图里的位置就不发 map→odom，
于是 global_costmap 查不到 base_link→map → planner_server 激活失败 → **整个 launch 崩掉**。

本包用 `scripts/set_initial_pose.py` 解决：每 1 秒发一次 `/initialpose`，
直到检测到 map→odom 真的出现才退出。

★ **时序是死锁**：这个脚本必须**排在 Nav2 之前**启动。
如果排在后面（哪怕只晚 4 秒），planner_server 先 abort、launch 先崩，
脚本还没来得及发第一帧就没了。所以 `nav_demo.launch.py` 里
`set_initial_pose` 是 **6 秒**、Nav2 是 **10 秒**。

### 7.4 `use_transient_local` —— QoS 不兼容导致的"存不出图"

```
[map_saver]: Failed to spin map subscription
```

`ros2 topic info /map` 显示 `Publisher count: 1`，一切看着正常，但 `map_saver_cli` 就是存不出来。

原因：slam_toolbox 的 `use_transient_local` **默认 false** → `/map` 用 **volatile** 发布；
而 nav2 的 `map_saver_cli` 订阅时**写死**要求 `transient_local + reliable`。
DDS 规则是"发布端提供的 Durability 必须 ≥ 订阅端请求的"，volatile(0) < transient_local(1) → **不兼容**。

现象很有迷惑性：地图还在快速变化时反而能存成功（slam 恰好又发了一帧），
等地图稳定下来就死活存不出来；换台机器跑同样的命令又成功了（蹭到了别人 transient_local 的发布者）。

**正解**：`slam_params.yaml` 里打开 `use_transient_local: true`。

### 7.5 `base_footprint` 必须存在

```
[amcl]: Couldn't transform from laser_link to base_footprint,
        "base_footprint" passed to lookupTransform argument
        target_frame does not exist
```

REP-105 规定机器人要有两个基准坐标系：`base_link`（本体）和
`base_footprint`（本体在地面上的投影）。Nav2 的 AMCL 和 costmap 默认用 `base_footprint`。

URDF 里补一个零偏移固定关节即可（本车 base_link 原点本来就在地面高度）。

### 7.6 `declare_parameter` 的第三个参数

```
TypeError: Third element 初始位姿 x at index 0 in parameters list
           is not a ParameterDescriptor.
```

rclpy 的 `declare_parameter(name, value, descriptor)` 第三个参数必须是
**`ParameterDescriptor` 对象**，不能是字符串。

### 7.7 `ParameterValue` 的 `value_type` 要 Python 类型

```
ValueError: Unrecognized data type: 3
```

`launch_ros.parameter_descriptions.ParameterValue(value, value_type=...)` 的
`value_type` 接受的是 **Python 类型**（`float` / `int` / `bool` / `str`），
**不是** `rcl_interfaces.msg.ParameterType` 枚举。
（`3` 正好是 `PARAMETER_DOUBLE` 的数值，所以写错时看起来很"合理"。）

### 7.8 `PythonExpression` 的引号陷阱

```python
PythonExpression(['not ', headless])              # eval("not true") → NameError
PythonExpression(['"', headless, '" != "true"'])   # eval('"true" != "true"') → 合法
```

带引号的写法虽然能跑，但极其反直觉。
**本包统一用 `IfCondition(headless)` / `UnlessCondition(headless)`**：
`IfCondition` 只做字符串比较，没有 eval，从根上消除这类坑。

### 7.9 巡场进程不退出 → shell 脚本静默卡死

`auto_explore.py` 打完"建图巡场完成"后如果只置 `done=True` 而不退出，
`ros2 run` 会**永远阻塞**，后面写地图、画图、导航全都执行不到，
**日志里一句错都没有**。

修法：完成后挂一个 1.5 秒的定时器，`raise SystemExit` 主动退出。
（`goto_goals.py` 用的是同一套写法。）

### 7.10 `timeout` 不能直接套在 `ros2 run` 前面

```
/usr/bin/env: use -[v]S to pass options in shebang lines
[ros2run]: Process exited with failure 127
```

`ros2 run` 是 Python 入口脚本，它把 `timeout` 当成要执行的可执行名。
正确姿势：`timeout N bash -c "ros2 run ..."`。

### 7.11 Windows 换行符（CRLF）

```
/usr/bin/env: 'python3
': No such file or directory
```

Windows 上用 Python 文本模式改文件会自动写回 `\r\n`，
拷到 Linux 就报这个，而且 `ros2 run` 只显示 `exit code 127`，极难定位。
`build_zip.py` 打包时会把所有文本文件统一转成 LF。

### 7.12 XML 注释里的三个非法字符

XML 注释里**不允许**出现：

| 字符 | 后果 |
|---|---|
| `--`（连字符对） | `not well-formed (invalid token)`，xmllint / VSCode 都会报 |
| `<!--`（嵌套注释起始符） | 解析器提前结束注释，后面的正文被当 XML 解析 → 报错 |
| `&`（裸 ampersand） | 实体未定义 |

本包所有 XML 都已通过 `ElementTree` 校验。

### 7.13 多实例互相抢话题

DGX 上同时跑着别的课程实例（同 `ROS_DOMAIN_ID=42`）时，
它们也发 `/map`、`/clock`、`/scan`，互相干扰的表征是"地图只长到 69%"。

**正解**：用**独立的 `ROS_DOMAIN_ID`** 隔离（ DDS 层面），
本包的调试脚本用 `ROS_DOMAIN_ID=43` + 独立的 `GZ_PARTITION`（ gz-transport 层面）。
**双隔离缺一不可。**

### 7.14 /cmd_vel 有两个发布者

多轮测试残留的重复司机进程，两个节点互相抢方向盘，里程计轨迹直接乱掉。
判据：`ros2 topic info /cmd_vel` 的 **Publisher count 必须为 1**。

### 7.15 传感器 frame_id 对不上

gz 默认用「模型名/连杆名/传感器名」这种作用域名（`nav_car/base_link/lidar`），
URDF 里根本没有这个 frame，slam_toolbox 报 `Message Filter dropping message`。
正解：在 SDF 里写 `<gz_frame_id>laser_link</gz_frame_id>`。

### 7.16 地图坐标系和里程计坐标系差一个出生点偏移

航点写的是世界坐标，里程计原点却在车的出生点。
现象：车一头扎进墙角。`auto_explore.py` 启动时自校准（取第一帧 odom 位姿作为出生点）。

### 7.17 目标点必须用 map 坐标

`goto_goals.py` 里的 `GOALS` 是 **map 坐标系**，不是世界坐标。
用错的话目标点会落在中央块里，Nav2 报 `status=6`（ABORTED），车在原地打转。
换地图必须重算（README 里给了完整的推算过程）。

### 7.18 `map_saver_cli` 会无限等待

如果 `/map` 没有发布者（slam 还没 activate、或者被别的实例抢了），
`map_saver_cli` 会**一直等下去**，脚本看起来像卡死了。
本包所有调用都加了 `timeout`。

1. **`/cmd_vel` 有两个发布者** — 多轮测试残留的重复司机进程，两个节点互相抢方向盘。
   现象：里程计轨迹乱、地图长成扇子。判据：`ros2 topic info /cmd_vel` 的 Publisher count 必须为 1。

2. **桥接 gz 的 `/tf` 时间戳精度不够** — gz 侧的 TF 话题名是
   `/model/模型名/tf`（**不是** `/tf`），且走 Pose_V 桥接后时间戳精度损失。
   正解：`publish_odom_tf` 关成 false，改用 `scripts/odom_tf.py` 在 ROS 侧由 `/odom` 直接发 TF，
   时间戳与 `/scan` 同源同钟。

3. **传感器 `frame_id` 对不上** — gz 默认用「模型名/连杆名/传感器名」这种作用域名，
   URDF 里根本没有这个 frame，slam_toolbox 报 `Message Filter dropping message`。
   正解：在 SDF 里写 `<gz_frame_id>laser_link</gz_frame_id>`。

4. **地图坐标系和里程计坐标系差了一个出生点偏移** — 航点写的是世界坐标，
   里程计原点却在车的出生点。现象：车一头扎进西南墙角。
   正解：`auto_explore.py` 启动时自校准（取第一帧 odom 位姿作为出生点）。

5. **Windows 换行符** — 从 Windows 拷过去的 `.py/.sh` 带 CRLF，
   Linux 上报 `python3: \r: command not found`。本包已统一转成 LF。

---

## 八、三个 Ubuntu 版本

| | Ubuntu 22.04 | Ubuntu 24.04 | Ubuntu 26.04 |
|---|---|---|---|
| ROS 2 | Humble | Jazzy | Lyrical |
| Gazebo | Fortress | Harmonic | Jetty |
| 仿真命令 | `ign gazebo` | `gz sim` | `gz sim` |
| 本课实测 | 推导 | **✅ 实测主线** | 按 REP-2000 推导 |

> 22.04 上 Gazebo 集成包历史上叫 `ros-ign-*`，
> `00_setup_workspace.sh` 两个都探，谁在用谁。

---

## 九、实测记录（DGX spark-a8d2 / Ubuntu 24.04 / ROS 2 Jazzy / Gazebo 8.11）

| 项目 | 结果 |
|---|---|
| `colcon build` | 1 package finished（约 1 s，`--symlink-install`） |
| `/scan` 频率 | 10 Hz |
| `/odom` 频率 | 50 Hz（改高后） |
| TF 查询命中率 | 100%（改 `transform_timeout` 后，失败 0） |
| 地图结构 | 外墙闭合 + 中央偏心块 + 4 根柱子，墙体平直、无扇形拖影 |
| 回环 | 开回环 + 不对称场地 → 无误匹配 |

---

## 十、下一步

- 想改场地形状 → `worlds/nav_world.sdf`，改完 `colcon build` 即生效（symlink）。
- 想加机器人 → 复制 `models/nav_car/` 目录，改 `model.config` 里的 `<name>`。
- 想做动态障碍 → 在世界 `<model>` 里加 `<model name="dynamic_box">` 并给 `<plugin>` 加位姿动画。

---

*本包全部脚本、世界文件、参数文件均在 DGX 上实测通过；地图与轨迹图是实机结果，不是示意图。*
