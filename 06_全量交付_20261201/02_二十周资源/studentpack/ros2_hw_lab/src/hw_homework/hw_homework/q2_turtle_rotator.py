#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""第2题③：控制 turtle2 做旋转运动。

ROS 1：rostopic pub /turtle2/cmd_vel geometry_msgs/Twist ...
ROS 2：Node.create_publisher(Twist, '/turtle2/cmd_vel', 10) + create_timer
注意角速度单位是 rad/s，正值为逆时针。
"""
import math
import rclpy
from rclpy.node import Node
from rclpy.exceptions import ROSInterruptException
from geometry_msgs.msg import Twist
from turtlesim.msg import Pose


class TurtleRotator(Node):
    def __init__(self):
        super().__init__('turtle_rotator')
        self.declare_parameter('turtle', 'turtle2')
        self.declare_parameter('angular_speed', 1.0)   # rad/s
        self.declare_parameter('duration', 6.0)        # 秒，<0 表示一直转

        t = self.get_parameter('turtle').value
        self.ang = self.get_parameter('angular_speed').value
        self.duration = self.get_parameter('duration').value

        self.pub = self.create_publisher(Twist, f'/{t}/cmd_vel', 10)
        self.sub = self.create_subscription(Pose, f'/{t}/pose', self.on_pose, 10)
        self.last = None
        self.steps = 0
        self.timer = self.create_timer(0.1, self.tick)   # 10 Hz
        self.get_logger().info(
            f'开始旋转 {t}：角速度 {self.ang} rad/s，时长 {self.duration}s')

    def on_pose(self, msg: Pose):
        self.last = msg

    def tick(self):
        msg = Twist()
        msg.linear.x = 0.0
        msg.linear.y = 0.0
        msg.angular.z = self.ang
        self.pub.publish(msg)
        self.steps += 1
        if self.steps % 10 == 0:      # 每秒打印一次
            if self.last is not None:
                deg = math.degrees(self.last.theta) % 360.0
                self.get_logger().info(
                    f't={self.steps*0.1:5.1f}s  theta={self.last.theta:8.4f} rad '
                    f'({deg:7.2f} 度)  角速度={self.ang} rad/s')
            else:
                self.get_logger().info(f't={self.steps*0.1:5.1f}s  尚未收到位姿')
        if self.duration >= 0 and self.steps * 0.1 >= self.duration:
            self.stop()
            raise SystemExit(0)

    def stop(self):
        self.pub.publish(Twist())
        self.get_logger().info('旋转结束，已发送零速命令停车')
        print('[RESULT] 旋转完成，累计时长 %.1fs，理论转过 %.2f 度'
              % (self.steps * 0.1, math.degrees(self.ang) * self.steps * 0.1))


def main(args=None):
    rclpy.init(args=args)
    node = TurtleRotator()
    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, ROSInterruptException, SystemExit):
        pass
    finally:
        try:
            node.stop()
        except Exception:
            pass
        node.destroy_node()
        try:
            rclpy.shutdown()
        except Exception:
            pass


if __name__ == '__main__':
    main()
