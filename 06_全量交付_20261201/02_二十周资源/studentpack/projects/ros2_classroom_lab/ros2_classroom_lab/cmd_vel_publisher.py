#!/usr/bin/env python3
import rclpy
from geometry_msgs.msg import Twist
from rclpy.node import Node


class CmdVelPublisher(Node):
    def __init__(self):
        super().__init__('classroom_cmd_vel_publisher')
        self.publisher = self.create_publisher(Twist, 'classroom/cmd_vel', 10)
        self.timer = self.create_timer(1.0, self.publish_command)
        self.forward = True

    def publish_command(self):
        message = Twist()
        message.linear.x = 0.20 if self.forward else 0.0
        message.angular.z = 0.0 if self.forward else 0.40
        self.publisher.publish(message)
        self.get_logger().info(
            f'linear.x={message.linear.x:.2f}, angular.z={message.angular.z:.2f}'
        )
        self.forward = not self.forward


def main(args=None):
    rclpy.init(args=args)
    node = CmdVelPublisher()
    try:
        rclpy.spin(node)
    # 被 timeout / Ctrl+C 结束时的预期异常，捕获它日志里就不会留 traceback
    except (KeyboardInterrupt, ROSInterruptException):
        pass
    finally:
        node.destroy_node()
        try:
            rclpy.shutdown()
        except Exception:
            pass


if __name__ == '__main__':
    main()
