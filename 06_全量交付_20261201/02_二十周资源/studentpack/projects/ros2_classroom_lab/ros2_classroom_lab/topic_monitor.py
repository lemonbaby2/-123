#!/usr/bin/env python3
import rclpy
from rclpy.node import Node
from rclpy.exceptions import ROSInterruptException
from std_msgs.msg import String


class TopicMonitor(Node):
    def __init__(self):
        super().__init__('classroom_topic_monitor')
        self.subscription = self.create_subscription(
            String,
            'classroom/chatter',
            self.receive_message,
            10,
        )
        self.received = 0

    def receive_message(self, message):
        self.received += 1
        self.get_logger().info(f'received #{self.received}: {message.data}')


def main(args=None):
    rclpy.init(args=args)
    node = TopicMonitor()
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
