#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把桥过来的 Gazebo 位姿「变成 ROS 侧能用的两样东西」

输入：/world/course_world/dynamic_pose/info   (tf2_msgs/TFMessage)
      —— 这是 ros_gz_bridge 桥 gz.msgs.Pose_V 的产物。

★ 实测（ros_gz 1.0.22 / Jazzy，别照着网上教程写）：
  1. 桥出来的 TFMessage 里 header.frame_id 和 **child_frame_id 全是空串**，
     模型名（gz 侧的 pose.name）在桥接过程中被丢掉了；
  2. header.stamp 也是全 0，用的是 gz 消息里没填的默认值。
  也就是说：桥只保证「位置数据能过来」，不保证「谁是谁」。
  所以本节点用 model_names 参数按 Pose_V 里的出现顺序（= SDF 里的模型声明顺序）
  把名字贴回去，并用自己的时钟重新打时间戳。

本节点做两件事（对应手册 F1 / F2）：
  1. 补上 frame_id = world，重新发到 /tf
     -> ros2 run tf2_ros tf2_echo world box_red 才有东西可查
  2. 发 MarkerArray 到 /gz_demo/markers
     -> RViz 里能看到和 Gazebo 同色的立方体（本机 EGL 起不了 Gazebo GUI 时的等效方案）

用法：
    ros2 run week09_gazebo gz_pose_relay.py
    ros2 run week09_gazebo gz_pose_relay.py --ros-args -p in_topic:=/xxx -p world_frame:=map
"""
import math

import rclpy
from geometry_msgs.msg import Pose, TransformStamped
from rclpy.node import Node
from rclpy.qos import QoSProfile, ReliabilityPolicy, HistoryPolicy
from tf2_msgs.msg import TFMessage
from visualization_msgs.msg import Marker, MarkerArray

# 模型名 -> (r, g, b)，与 course_world.sdf 里的 <diffuse> 对应
COLORS = {
    'box_red': (0.85, 0.22, 0.22),
    'box_green': (0.22, 0.78, 0.36),
    'box_blue': (0.26, 0.48, 0.92),
    'shelf': (0.68, 0.52, 0.30),
    'ground': (0.42, 0.44, 0.48),
}
FALLBACK = [
    (0.90, 0.60, 0.15), (0.35, 0.75, 0.80), (0.75, 0.40, 0.80),
    (0.55, 0.80, 0.30), (0.85, 0.45, 0.55),
]
SIZE = {  # 与 sdf 里的 <box><size> 对齐
    'box_red': (0.35, 0.35, 0.35),
    'box_green': (0.35, 0.35, 0.35),
    'box_blue': (0.35, 0.35, 0.35),
    'shelf': (0.12, 1.6, 1.4),
}


def yaw_of(q):
    return math.atan2(2.0 * (q.w * q.z + q.x * q.y),
                      1.0 - 2.0 * (q.y * q.y + q.z * q.z))


class GzPoseRelay(Node):
    def __init__(self):
        super().__init__('gz_pose_relay')
        self.declare_parameter('in_topic', '/world/course_world/dynamic_pose/info')
        self.declare_parameter('world_frame', 'world')
        self.declare_parameter('marker_scale', 1.0)
        # 顺序必须和 world 里 <model> 的声明顺序一致：
        # course_world.sdf 中依次是 box_red / box_green / box_blue
        self.declare_parameter('model_names', 'box_red,box_green,box_blue')

        in_topic = self.get_parameter('in_topic').value
        self.world = self.get_parameter('world_frame').value
        self.scale = float(self.get_parameter('marker_scale').value)
        self._names = [n.strip() for n in
                       str(self.get_parameter('model_names').value).split(',')
                       if n.strip()]

        qos = QoSProfile(depth=10, history=HistoryPolicy.KEEP_LAST,
                         reliability=ReliabilityPolicy.RELIABLE)
        self.pub_tf = self.create_publisher(TFMessage, '/tf', qos)
        self.pub_mk = self.create_publisher(MarkerArray, '/gz_demo/markers', qos)
        self.create_subscription(TFMessage, in_topic, self.on_pose, qos)
        self.get_logger().info(
            f'relay up: {in_topic} -> /tf(frame={self.world}) + /gz_demo/markers')
        self.get_logger().info(f'按顺序贴名: {self._names}')
        self._warned = False

    def _color(self, name):
        if name in COLORS:
            return COLORS[name]
        idx = sum(ord(c) for c in name) % len(FALLBACK)
        return FALLBACK[idx]

    def on_pose(self, msg):
        stamp = self.get_clock().now().to_msg()
        tf_out = TFMessage()
        mk = MarkerArray()

        for i, tr in enumerate(msg.transforms):
            if i >= len(self._names) and not tr.child_frame_id:
                continue                            # 模型内部 link，跳过
            # 桥接把名字丢了 -> 先信桥的 child_frame_id，空则按顺序查表
            name = tr.child_frame_id or self._names[i]

            t = TransformStamped()
            t.header.stamp = stamp
            t.header.frame_id = self.world          # ★ 关键：补上父坐标系
            t.child_frame_id = name
            t.transform = tr.transform
            tf_out.transforms.append(t)

            sx, sy, sz = SIZE.get(name, (0.2, 0.2, 0.2))
            r, g, b = self._color(name)

            # 手工拷字段：Marker.pose 是 Pose，而桥过来的是 Transform，
            # 两者字段名不同（position vs translation），不能直接赋值
            ps = Pose()
            ps.position.x = tr.transform.translation.x
            ps.position.y = tr.transform.translation.y
            ps.position.z = tr.transform.translation.z
            ps.orientation = tr.transform.rotation

            cube = Marker()
            cube.header.frame_id = self.world
            cube.header.stamp = stamp
            cube.ns = 'models'
            cube.id = i * 2
            cube.type = Marker.CUBE
            cube.action = Marker.ADD
            cube.pose = ps
            cube.scale.x = sx * self.scale
            cube.scale.y = sy * self.scale
            cube.scale.z = sz * self.scale
            cube.color.r, cube.color.g, cube.color.b, cube.color.a = r, g, b, 0.85
            mk.markers.append(cube)

            lab = Marker()
            lab.header.frame_id = self.world
            lab.header.stamp = stamp
            lab.ns = 'labels'
            lab.id = i * 2 + 1
            lab.type = Marker.TEXT_VIEW_FACING
            lab.action = Marker.ADD
            lab.pose = ps
            lab.pose.position.z += sz * 0.5 + 0.12
            lab.scale.z = 0.11
            lab.color.r = lab.color.g = lab.color.b = 1.0
            lab.color.a = 1.0
            lab.text = f'{name}  z={tr.transform.translation.z:.2f}'
            mk.markers.append(lab)

        # ★ 实测：dynamic_pose/info 里的条数 = 模型数 × 2
        #   （每个 model 一条 + 它唯一那个 link 一条，且 model 全排在前面）。
        #   course_world 有 3 个动态箱子 -> 收到 6 条。
        #   只取前 len(model_names) 条，多出来的 link 位姿丢掉，TF 树才干净。
        if not self._warned:
            self._warned = True
            self.get_logger().info(
                f'本次收到 {len(msg.transforms)} 条位姿，按 model_names 取前 '
                f'{len(self._names)} 条（其余是模型内部 link，忽略）')
        self.pub_tf.publish(tf_out)
        self.pub_mk.publish(mk)


def main():
    rclpy.init()
    node = GzPoseRelay()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == '__main__':
    main()
