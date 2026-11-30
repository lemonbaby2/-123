# ROS 2 Classroom Lab

This package is distro-agnostic: it runs on ROS 2 Humble (22.04) / Jazzy (24.04) / Lyrical (26.04) unchanged.

## Build

```bash
mkdir -p ~/robot_ws/src
cp -r ros2_classroom_lab ~/robot_ws/src/
cd ~/robot_ws
source /opt/ros/$ROS_DISTRO/setup.bash
rosdep install --from-paths src --ignore-src -r -y
colcon build --symlink-install
source install/setup.bash
```

## Run

Terminal 1:

```bash
ros2 run ros2_classroom_lab demo_publisher
```

Terminal 2:

```bash
ros2 run ros2_classroom_lab topic_monitor
```

Terminal 3:

```bash
ros2 topic list
ros2 topic info /classroom/chatter
ros2 topic echo /classroom/chatter
ros2 topic hz /classroom/chatter
```

Or start the publisher and monitor together:

```bash
ros2 launch ros2_classroom_lab classroom_demo.launch.py
```

The `cmd_vel_publisher` example only publishes a geometry message. It does not drive a real robot:

```bash
ros2 run ros2_classroom_lab cmd_vel_publisher
ros2 topic echo /classroom/cmd_vel
```

## Student extension

1. Add a command-line parameter for the publish frequency.
2. Add a `std_msgs/msg/Bool` emergency-stop topic.
3. Record `/classroom/chatter` with `ros2 bag record` and replay it.
4. Draw the node and topic graph with `rqt_graph`.
