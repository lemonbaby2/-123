# 第2讲 ROS 基础作业 · ROS 2 三版本通用解答包

对应原始作业文件：`第2讲ROS基础_作业.pdf`（原作业按 ROS 1 / catkin 写）。
本包把四道题全部用 **ROS 2（Humble / Jazzy / Lyrical 通吃）** 实现，并在
Ubuntu 24.04 + ROS 2 Jazzy 真机跑通留证。

## 一、题目与实现对照

| 题号 | 作业原要求 | 本包实现 | 节点/文件 |
|---|---|---|---|
| 1 | 创建工作空间和功能包，用 launch 启动涉及的节点 | colcon 工作空间 + ament_python/ament_cmake 两个包 + Python launch | `launch/homework_all.launch.py` |
| 2 | 话题与服务：代码新生海龟放 (5,5) 命名 turtle2；订阅实时位置打印；控制 turtle2 旋转 | 服务客户端 `/spawn` + `/kill`；订阅 `/turtle2/pose`；发布 `/turtle2/cmd_vel` | `q2_turtle_spawner.py` / `q2_pose_printer.py` / `q2_turtle_rotator.py` |
| 3 | 动作编程：客户端发目标，服务端+客户端，带实时位置反馈 | 自定义 `hw_interfaces/action/MoveTo`（目标/反馈/结果三段） | `q3_action_server.py` / `q3_action_client.py` |
| 4 | TF 编程：广播并监听变换，求雷达数据在底盘坐标系下的坐标 | `tf2_ros.TransformBroadcaster` 播 base_link→laser_frame；`Buffer.lookup_transform` + `do_transform_point` 求解 | `q4_tf_broadcaster.py` / `q4_tf_listener.py` |

## 二、编译（22.04 / 24.04 / 26.04 完全相同的命令）

```bash
mkdir -p ~/hw_ws/src
cp -r ros2_hw_lab/src/hw_interfaces ros2_hw_lab/src/hw_homework ~/hw_ws/src/
cd ~/hw_ws
source /opt/ros/$ROS_DISTRO/setup.bash     # 22.04=humble 24.04=jazzy 26.04=lyrical
sudo apt install -y ros-$ROS_DISTRO-turtlesim ros-$ROS_DISTRO-tf2-ros                     ros-$ROS_DISTRO-tf2-geometry-msgs python3-colcon-common-extensions
colcon build --symlink-install
source install/setup.bash
```

> `$ROS_DISTRO` 为空时用自动探测：
> `for d in /opt/ros/*/setup.bash; do source "$d"; break; done`

## 三、逐题运行

### 第 2 题
```bash
ros2 run turtlesim turtlesim_node                      # 终端一
ros2 run hw_homework turtle_spawner                    # 终端二：新生 turtle2 在 (5,5)
ros2 run hw_homework turtle_pose_printer               # 终端三：打印实时位置
ros2 run hw_homework turtle_rotator --ros-args -p angular_speed:=1.5 -p duration:=8.0
```
命令行验证：
```bash
ros2 service list | grep -E 'spawn|kill'
ros2 topic list -t | grep turtle2
ros2 topic echo /turtle2/pose --once
ros2 topic hz /turtle2/pose
```
不用代码也可以服务调用（对照用）：
```bash
ros2 service call /spawn turtlesim/srv/Spawn "{x: 5.0, y: 5.0, theta: 0.0, name: 'turtle2'}"
ros2 topic pub -r 10 /turtle2/cmd_vel geometry_msgs/msg/Twist "{angular: {z: 1.0}}"
```

### 第 3 题
```bash
ros2 run hw_homework move_action_server                # 终端一
ros2 action list -t                                    # 应看到 /move_to [hw_interfaces/action/MoveTo]
ros2 action info /move_to
ros2 run hw_homework move_action_client --ros-args -p target_x:=8.0 -p target_y:=6.0 -p speed:=0.5
```
命令行直接发目标（等价于客户端）：
```bash
ros2 action send_goal /move_to hw_interfaces/action/MoveTo   "{target_x: 8.0, target_y: 6.0, speed: 0.5}" --feedback
```
`--feedback` 就是作业要求的"实时位置反馈"，会持续打印 progress / distance。

### 第 4 题
```bash
ros2 run hw_homework tf_broadcaster                    # 终端一：广播 base_link -> laser_frame
ros2 run hw_homework tf_listener                       # 终端二：求解并打印
ros2 run tf2_ros tf2_echo base_link laser_frame        # 命令行复核
ros2 run tf2_tools view_frames                         # 生成 TF 关系图（注意带时间戳的文件名）
```

## 四、一键总启动

```bash
ros2 launch hw_homework homework_all.launch.py
# 无桌面环境
ros2 launch hw_homework homework_all.launch.py use_gui:=false
```

## 五、三版本差异说明

| 项 | 22.04 (humble) | 24.04 (jazzy) | 26.04 (lyrical) |
|---|---|---|---|
| 代码改动 | **不需要** | **不需要** | **不需要** |
| 需要改的只有 | 用 `$ROS_DISTRO` 代替写死的发行版名 | 同左 | 同左 |
| 已知差异 | `tf2_echo` 首次运行会先报 Invalid frame ID 再出结果（属正常启动等待） | 同左 | 同左 |
| Python | 3.10 | 3.12 | 3.14 |

> 想在本机验证 **Humble** 而手上只有 24.04/26.04 时，用容器：
> ```bash
> docker run -it --rm --net=host -v ~/hw_ws:/root/hw_ws osrf/ros:humble-desktop bash
> ```
> 进去以后命令与 22.04 原生完全一致。

## 六、常见报错

见交付目录中 `Excel/ROS基础作业_三版本适配_报错与命令表.xlsx` 的「报错速查」页。
高频三条：
1. `No executable found` → ament_python 包缺 `setup.cfg`。
2. `Invalid frame ID ... frame does not exist` → tf2_echo 刚启动时的正常等待，或在 TF 还没播出来就跑。
3. `ModuleNotFoundError: No module named 'rospy'` → 用的还是 ROS 1 写法，改 rclpy。
