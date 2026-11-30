#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""第2题①：通过代码新生一只海龟，放在 (5,5)，命名为 turtle2。

ROS 1 写法是 import rospy + rospy.ServiceProxy('/spawn', Spawn)。
ROS 2 改成 rclpy 的 Client（服务客户端），同步等待响应。
三个发行版（humble / jazzy / lyrical）代码完全一致。
"""
import sys
import rclpy
from rclpy.node import Node
from rclpy.exceptions import ROSInterruptException
from turtlesim.srv import Spawn, Kill

TARGET_NAME = 'turtle2'
TARGET_X = 5.0
TARGET_Y = 5.0
TARGET_THETA = 0.0


class TurtleSpawner(Node):
    def __init__(self):
        super().__init__('turtle_spawner')
        # 先删掉同名海龟，保证脚本可重复运行（不然 /spawn 会返回 false）
        self.declare_parameter('force', True)
        self.kill_client = self.create_client(Kill, '/kill')
        self.spawn_client = self.create_client(Spawn, '/spawn')

    def _wait(self, client, name):
        if not client.wait_for_service(timeout_sec=10.0):
            self.get_logger().error(f'服务 {name} 不可用，请先启动 turtlesim_node')
            return False
        return True

    def kill_if_exists(self):
        if not self._wait(self.kill_client, '/kill'):
            return
        req = Kill.Request()
        req.name = TARGET_NAME
        future = self.kill_client.call_async(req)
        rclpy.spin_until_future_complete(self, future, timeout_sec=5.0)
        # 海龟不存在时 /kill 会返回 false，属正常，忽略即可

    def spawn(self):
        if not self._wait(self.spawn_client, '/spawn'):
            return None
        req = Spawn.Request()
        req.x = TARGET_X
        req.y = TARGET_Y
        req.theta = TARGET_THETA
        req.name = TARGET_NAME
        future = self.spawn_client.call_async(req)
        rclpy.spin_until_future_complete(self, future, timeout_sec=10.0)
        res = future.result()
        if res is None:
            self.get_logger().error('调用 /spawn 超时')
            return None
        self.get_logger().info(f'新生海龟 name={res.name}  位置=({TARGET_X}, {TARGET_Y})')
        return res.name


def main(args=None):
    rclpy.init(args=args)
    node = TurtleSpawner()
    try:
        if node.get_parameter('force').value:
            node.get_logger().info('清理同名海龟 ...')
            node.kill_if_exists()
        name = node.spawn()
        if name:
            print(f'[RESULT] spawn ok -> {name} at ({TARGET_X}, {TARGET_Y})')
        else:
            print('[RESULT] spawn failed')
            sys.exit(1)
    except (KeyboardInterrupt, ROSInterruptException):
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
