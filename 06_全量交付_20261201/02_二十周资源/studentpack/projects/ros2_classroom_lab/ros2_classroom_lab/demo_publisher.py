#!/usr/bin/env python3
import rclpy
from rclpy.node import Node
from rclpy.exceptions import ROSInterruptException
from std_msgs.msg import String


class DemoPublisher(Node):
    def __init__(self):
        super().__init__('classroom_demo_publisher')
        self.publisher = self.create_publisher(String, 'classroom/chatter', 10)
        self.count = 0
        self.timer = self.create_timer(0.5, self.publish_message)

    def publish_message(self):
        message = String()
        message.data = f'classroom message {self.count}'
        self.publisher.publish(message)
        self.get_logger().info(f'publishing: {message.data}')
        self.count += 1


def main(args=None):
    rclpy.init(args=args)
    node = DemoPublisher()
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
