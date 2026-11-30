#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
drive_node.py —— 给 Gazebo 里的差速车发速度指令（第 5 课 / 第 7 课对照用）
===========================================================================
它做两件事：
    1) 按轨迹发 /cmd_vel（geometry_msgs/Twist）—— 和 MuJoCo 那边算的 v、ω 完全相同
    2) 订阅 /odom 打印位姿，证明「指令 → 物理 → 里程计」整条链路通了

为什么这里发的是 Twist 而 MuJoCo 那边直接写轮速？
    因为 Gazebo 里「差速逆解」已经被 DiffDrive 插件代劳了 —— 你给线速度/角速度，
    插件帮你算左右轮。这就是「仿真器帮你做了多少」的差别，第 7 课专门对比这个。

用法：
    ros2 run gz_lab drive_node.py circle
    ros2 run gz_lab drive_node.py eight
    ros2 run gz_lab drive_node.py straight
    ros2 run gz_lab drive_node.py none      # 只订阅 odom，不发指令（用键盘遥控时用这个）
"""
import math
import sys

import rclpy
from geometry_msgs.msg import Twist
from nav_msgs.msg import Odometry
from rclpy.node import Node


class DriveNode(Node):
    def __init__(self, track):
        super().__init__("drive_node")
        self.track = track
        self.t0 = None

        # 发布 /cmd_vel：队列长度 10，够用；QoS 用默认可靠传输即可
        self.pub = self.create_publisher(Twist, "/cmd_vel", 10)
        self.sub = self.create_subscription(Odometry, "/odom", self.on_odom, 10)
        self.timer = self.create_timer(0.05, self.tick)   # 20 Hz 发指令

        self.last_log = 0.0
        self.get_logger().info("轨迹 = %s（circle/eight/straight/none）" % track)

    # ---------------- 三条轨迹，和 MuJoCo 的 05_diffcar_drive.py 一一对应 ----------------
    def twist(self, t):
        if self.track == "circle":
            return 0.45, 0.90                      # R = v/ω = 0.5 m
        if self.track == "eight":
            return 0.45, 1.4 * math.sin(2 * math.pi * t / 8.0)
        if self.track == "straight":
            return (0.45, 0.0) if t < 7.0 else (0.0, 0.0)
        return 0.0, 0.0

    def tick(self):
        now = self.get_clock().now().nanoseconds / 1e9
        if self.t0 is None:
            self.t0 = now
        t = now - self.t0

        v, w = self.twist(t)
        msg = Twist()
        msg.linear.x = v
        msg.angular.z = w
        self.pub.publish(msg)

    def on_odom(self, msg):
        # 里程计是「仿真器认为车在哪」。注意 frame_id 是 odom，child 是 base_link。
        p = msg.pose.pose.position
        q = msg.pose.pose.orientation
        # 四元数 → 偏航
        yaw = math.atan2(2 * (q.w * q.z + q.x * q.y), 1 - 2 * (q.y * q.y + q.z * q.z))
        now = self.get_clock().now().nanoseconds / 1e9
        if now - self.last_log > 1.0:            # 每秒打一次，别刷屏
            self.last_log = now
            self.get_logger().info(
                "odom  x=%+.3f y=%+.3f yaw=%+6.1f°  v=%+.3f m/s"
                % (p.x, p.y, math.degrees(yaw),
                   math.hypot(msg.twist.twist.linear.x, msg.twist.twist.linear.y)))


def main():
    track = sys.argv[1] if len(sys.argv) > 1 else "none"
    rclpy.init()
    node = DriveNode(track)
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        # 退出前必须发一次零速，否则车会一直保持上一个速度冲出去
        node.pub.publish(Twist())
        node.destroy_node()
        rclpy.shutdown()


if __name__ == "__main__":
    main()
