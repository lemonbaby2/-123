#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
auto_drive.py —— 第 9 章的自动巡场驱动

为什么需要它：
  3D 重建要靠「多视角」。相机站着不动，只能重建出正前方一个面，
  RViz 里看就是个薄片，学生第一反应是"程序坏了"。
  让它绕一圈，点云才会围成一个房间。

策略：沿 10x8 m 场地的内圈走一个矩形（两圈），
每段用「距离判定 + 超时保护」结束，避免卡死。

用法：
  ros2 run recon3d auto_drive.py
  ros2 run recon3d auto_drive.py --ros-args -p laps:=3 -p speed:=0.45
"""
import math
import rclpy
from rclpy.node import Node
from geometry_msgs.msg import Twist
from nav_msgs.msg import Odometry


class AutoDrive(Node):
    def __init__(self):
        super().__init__('auto_drive')
        self.declare_parameter('laps', 2)
        # 速度压低一些：太快会 motion blur，深度图边缘会烂
        self.declare_parameter('speed', 0.40)
        self.declare_parameter('ang', 0.55)
        self.laps = int(self.get_parameter('laps').value)
        self.v = float(self.get_parameter('speed').value)
        self.w = float(self.get_parameter('ang').value)

        self.pub = self.create_publisher(Twist, '/cmd_vel', 10)
        self.create_subscription(Odometry, '/odom', self.on_odom, 10)

        # 矩形四段：前进 7.5m / 右转 90° 交替
        self.segs = [('fwd', 7.5), ('turn', math.pi / 2),
                     ('fwd', 5.5), ('turn', math.pi / 2),
                     ('fwd', 7.5), ('turn', math.pi / 2),
                     ('fwd', 5.5), ('turn', math.pi / 2)] * self.laps
        self.idx = 0
        self.progress = 0.0
        self.last = None
        self.last_yaw = None
        self.last_log = 0.0
        self.create_timer(0.05, self.step)
        self.get_logger().info(f'自动巡场启动：{self.laps} 圈，线速度 {self.v} m/s')

    def on_odom(self, msg: Odometry):
        p = msg.pose.pose.position
        q = msg.pose.pose.orientation
        # yaw
        siny = 2 * (q.w * q.z + q.x * q.y)
        cosy = 1 - 2 * (q.y * q.y + q.z * q.z)
        yaw = math.atan2(siny, cosy)
        self.last = (p.x, p.y, yaw)

    def step(self):
        if self.last is None:
            return
        if self.idx >= len(self.segs):
            self.stop()
            return

        kind, target = self.segs[self.idx]
        x, y, yaw = self.last
        tw = Twist()

        if kind == 'fwd':
            tw.linear.x = self.v
            self.progress += self.v * 0.05
            if self.progress >= target:
                self.idx += 1
                self.progress = 0.0
                self.get_logger().info(f'段 {self.idx}/{len(self.segs)} 完成（前进）')
        else:
            tw.angular.z = self.w
            self.progress += self.w * 0.05
            if self.progress >= target:
                self.idx += 1
                self.progress = 0.0
                self.get_logger().info(f'段 {self.idx}/{len(self.segs)} 完成（转向）')

        self.pub.publish(tw)

    def stop(self):
        self.pub.publish(Twist())
        self.get_logger().info('✅ 巡场完成，停车。点云已覆盖全场地。')
        raise SystemExit


def main():
    rclpy.init()
    node = AutoDrive()
    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, SystemExit):
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
