#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""第3题（客户端）：发送运动目标，打印实时位置反馈，最后打印结果。

ROS 1 用 actionlib.SimpleActionClient；
ROS 2 用 rclpy.action.ActionClient，通过 future 与回调拿到 feedback / result。
"""
import sys
import rclpy
from rclpy.node import Node
from rclpy.action import ActionClient
from rclpy.exceptions import ROSInterruptException
from hw_interfaces.action import MoveTo


class MoveToClient(Node):
    def __init__(self):
        super().__init__('move_action_client')
        self.declare_parameter('target_x', 8.0)
        self.declare_parameter('target_y', 6.0)
        self.declare_parameter('speed', 0.5)
        self.client = ActionClient(self, MoveTo, 'move_to')
        self.fb_count = 0

    def send(self, tx, ty, speed):
        self.get_logger().info('等待动作服务端 ...')
        if not self.client.wait_for_server(timeout_sec=10.0):
            self.get_logger().error('未找到 /move_to 动作服务端')
            return None
        goal = MoveTo.Goal()
        goal.target_x = float(tx)
        goal.target_y = float(ty)
        goal.speed = float(speed)
        self.get_logger().info(f'发送目标：({tx}, {ty})，每步 {speed} m')
        send_future = self.client.send_goal_async(goal, feedback_callback=self.on_feedback)
        rclpy.spin_until_future_complete(self, send_future, timeout_sec=10.0)
        handle = send_future.result()
        if handle is None or not handle.accepted:
            self.get_logger().error('目标未被接受')
            return None
        self.get_logger().info('目标已接受，等待结果 ...')
        res_future = handle.get_result_async()
        rclpy.spin_until_future_complete(self, res_future, timeout_sec=120.0)
        wrapped = res_future.result()
        return wrapped.result if wrapped else None

    def on_feedback(self, msg):
        self.fb_count += 1
        fb = msg.feedback
        if self.fb_count % 5 == 1:
            self.get_logger().info(
                f'[客户端收到反馈 #{self.fb_count}] 位置=({fb.current_x:6.3f}, '
                f'{fb.current_y:6.3f})  剩余={fb.distance:6.3f}  进度={fb.progress*100:5.1f}%')


def main(args=None):
    rclpy.init(args=args)
    node = MoveToClient()
    try:
        tx = node.get_parameter('target_x').value
        ty = node.get_parameter('target_y').value
        sp = node.get_parameter('speed').value
        res = node.send(tx, ty, sp)
        if res is None:
            print('[RESULT] 动作调用失败')
            sys.exit(1)
        print(f'[RESULT] success={res.success}  elapsed={res.elapsed:.2f}s  '
              f'最终位置=({res.final_x:.3f}, {res.final_y:.3f})  '
              f'收到反馈 {node.fb_count} 次')
    except (KeyboardInterrupt, ROSInterruptException):
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
