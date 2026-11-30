# ROS 2 三版本适配 学生代码包

适用：Ubuntu 22.04（ROS 2 Humble）/ 24.04（ROS 2 Jazzy）/ 26.04（ROS 2 Lyrical Luth）。
**同一份代码、同一套命令，三个版本都不用改** —— 命令里凡是出现发行版名的地方都用 `$ROS_DISTRO`。

## 文件清单

| 文件 / 目录 | 内容 | 对应课次 |
|---|---|---|
| `install_ros2_universal.sh` | ★ ROS 2 通用安装脚本（自动识别 22.04/24.04/26.04 并装对应发行版） | 第 2 周 |
| `check_ros2_env_universal.sh` | ★ 环境验收脚本（系统、ROS、依赖、图形、网络、源、快速功能测试） | 第 2-3 周 |
| `install_model_lab_universal.sh` | 机器人系统设计课依赖安装 | 下节课 |
| `projects/ros2_classroom_lab` | 课堂小项目：话题发布/订阅、cmd_vel、launch | 第 2-3 周 |
| `projects/ros2_robot_model_lab` | 机器人模型：Xacro / URDF / TF / RViz2 | 下节课 |
| `ros2_hw_lab` | ★ 第 2 讲作业四道题的 ROS 2 版答案（含自定义 Action 接口） | 作业 |

## 用法（三个版本完全一致）

```bash
# 1. 装 ROS 2（若机器上已有，跳过）
chmod +x install_ros2_universal.sh && ./install_ros2_universal.sh

# 2. 新开终端，验收
chmod +x check_ros2_env_universal.sh && ./check_ros2_env_universal.sh

# 3. 编译课堂小项目
mkdir -p ~/robot_ws/src
cp -r projects/ros2_classroom_lab projects/ros2_robot_model_lab ~/robot_ws/src/
cd ~/robot_ws
source /opt/ros/$ROS_DISTRO/setup.bash
colcon build --symlink-install
source install/setup.bash

# 4. 跑课堂小项目
ros2 launch ros2_classroom_lab classroom_demo.launch.py

# 5. 跑机器人模型
ros2 launch ros2_robot_model_lab display_robot.launch.py
```

作业包单独编译（注意它自带 src/ 结构）：见 `ros2_hw_lab/README_作业解答说明.md`。

## 三版本差异（唯一需要记住的一张表）

| 你的 Ubuntu | ROS 2 | /opt/ros 路径 | apt 包名前缀 | 代码是否需要改 |
|---|---|---|---|---|
| 22.04 jammy | Humble | /opt/ros/humble | ros-humble-* | 不需要 |
| 24.04 noble | Jazzy | /opt/ros/jazzy | ros-jazzy-* | 不需要 |
| 26.04 resolute | **Lyrical Luth** | /opt/ros/lyrical | ros-lyrical-* | 不需要 |

> **24.04 / 26.04 上没有官方的 Humble apt 包**。如果这节课必须用 Humble，
> 用 Docker 容器：`docker run -it --rm --net=host ros:humble-ros-base bash`，
> 容器内就是一个 Ubuntu 22.04.5 + ROS 2 Humble，命令与真机一致。详见安装指南文档第五节。

## 相对原始学生包改了什么

1. `install_ubuntu24_ros2_jazzy.sh` → 换成 `install_ros2_universal.sh`（原脚本硬编码只认 24.04，在 22.04/26.04 上会直接 exit 1）。
2. 两个包的 `package.xml` / `setup.py` 描述里去掉了写死的 "Jazzy" / "Humble"。
3. `ros2_classroom_lab` 三个节点的异常处理里加入 `ROSInterruptException`，
   被 `timeout` 或 Ctrl+C 结束时日志不再留 traceback（看着像 bug，其实不是）。
4. 所有 README 里的 `/opt/ros/jazzy/setup.bash`、`ros-humble-*` 全部参数化为 `$ROS_DISTRO`。
5. 新增 `ro2_hw_lab`（第 2 讲作业的 ROS 2 版答案）与两个通用脚本。

> 注：`ros2_classroom_lab` 原本就已经带 `setup.cfg`（ament_python 包的必需文件），
> 这是它能被 `ros2 run` 找到的关键；`ros2_robot_model_lab` 不需要 setup.cfg，
> 因为它没有可执行程序、只提供 launch/urdf/rviz 数据文件。
