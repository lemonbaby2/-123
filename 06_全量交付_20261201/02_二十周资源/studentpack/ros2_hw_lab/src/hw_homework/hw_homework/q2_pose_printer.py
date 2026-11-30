#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""第2题②：订阅 turtle2 的实时位置并在终端打印。

ROS 1：rospy.Subscriber('/turtle2/pose', Pose, cb)
ROS 2：Node.create_subscription(Pose, '/turtle2/pose', cb, 10)
"""
import rclpy
from rclpy.node import Node
from rclpy.exceptions import ROSInterruptException
from turtlesim.msg import Pose


class PosePrinter(Node):
    def __init__(self):
        super().__init__('turtle_pose_printer')
        self.declare_parameter('turtle', 'turtle2')
        turtle = self.get_parameter('turtle').value
        self.topic = f'/{turtle}/pose'
        self.count = 0
        self.create_subscription(Pose, self.topic, self.on_pose, 10)
        self.get_logger().info(f'已订阅 {self.topic}，开始打印实时位置')

    def on_pose(self, msg: Pose):
        self.count += 1
        # 每 5 条打印一次，避免刷屏（课堂看得清）
        if self.count % 5 == 1:
            self.get_logger().info(
                f'#{self.count:<4d} x={msg.x:7.4f}  y={msg.y:7.4f}  '
                f'theta={msg.theta:7.4f}  v={msg.linear_velocity:.3f}'
            )


def main(args=None):
    rclpy.init(args=args)
    node = PosePrinter()
    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, ROSInterruptException):
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
