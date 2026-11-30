# ROS 2 Robot Model Lab

This package is the classroom project for the robot system design lesson.
It demonstrates an xacro robot description, movable wheel joints, fixed
camera and laser frames, robot_state_publisher, joint_state_publisher_gui,
TF, and RViz2.

## Build

```bash
mkdir -p ~/robot_ws/src
cp -r ros2_robot_model_lab ~/robot_ws/src/
cd ~/robot_ws
source /opt/ros/$ROS_DISTRO/setup.bash
rosdep install --from-paths src --ignore-src -r -y
colcon build --symlink-install
source install/setup.bash
```

## Run

```bash
ros2 launch ros2_robot_model_lab display_robot.launch.py
```

On a machine without a desktop GUI, start the non-GUI publisher and skip RViz:

```bash
ros2 launch ros2_robot_model_lab display_robot.launch.py use_gui:=false use_rviz:=false
```

## Inspect

```bash
ros2 node list
ros2 topic list -t
ros2 topic echo /joint_states --once
ros2 topic echo /tf --once
ros2 run tf2_tools view_frames
```

Convert the xacro file to URDF and check its structure when the tools are installed:

```bash
ros2 run xacro xacro $(ros2 pkg prefix ros2_robot_model_lab)/share/ros2_robot_model_lab/urdf/teaching_robot.urdf.xacro > /tmp/teaching_robot.urdf
check_urdf /tmp/teaching_robot.urdf
```

## Student extensions

1. Change the body color and size, then describe the change in README.
2. Add a mast link and a fixed sensor joint.
3. Add a caster wheel with a fixed joint and compare it with a continuous wheel.
4. Change one wheel joint limit and explain why limits belong to joints.
5. Add an RViz TF display and submit a screenshot of the complete frame tree.

The package is newly authored classroom code and is released under MIT for educational reuse.
