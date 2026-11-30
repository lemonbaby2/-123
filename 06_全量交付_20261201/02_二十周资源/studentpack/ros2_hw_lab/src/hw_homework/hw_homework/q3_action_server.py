#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""第3题（服务端）：接收运动目标，逐步移动到目标并持续反馈实时位置。

ROS 1 用 actionlib.SimpleActionServer；
ROS 2 用 rclpy.action.ActionServer（Goal / Feedback / Result 三段式）。
接口来自 hw_interfaces/action/MoveTo。
"""
import time
import math
import rclpy
from rclpy.node import Node
from rclpy.action import ActionServer, CancelResponse, GoalResponse
from rclpy.exceptions import ROSInterruptException
from hw_interfaces.action import MoveTo


class MoveToServer(Node):
    def __init__(self):
        super().__init__('move_action_server')
        self._server = ActionServer(
            self,
            MoveTo,
            'move_to',
            execute_callback=self.execute,
            goal_callback=self.on_goal,
            cancel_callback=self.on_cancel,
        )
        self.get_logger().info('动作服务端已就绪：/move_to  (action: hw_interfaces/action/MoveTo)')

    def on_goal(self, goal_request):
        self.get_logger().info(
            f'收到目标：({goal_request.target_x}, {goal_request.target_y}) '
            f'speed={goal_request.speed}')
        return GoalResponse.ACCEPT

    def on_cancel(self, goal_handle):
        self.get_logger().warn('收到取消请求，接受取消')
        return CancelResponse.ACCEPT

    def execute(self, goal_handle):
        g = goal_handle.request
        tx, ty = g.target_x, g.target_y
        step = g.speed if g.speed > 0 else 0.25

        # 机器人从 (0,0) 出发（课堂用模拟运动，不接真机）
        cx, cy = 0.0, 0.0
        total = math.hypot(tx - cx, ty - cy)
        moved = 0.0
        t0 = time.time()
        feedback = MoveTo.Feedback()

        while moved < total:
            if goal_handle.is_cancel_requested:
                goal_handle.canceled()
                res = MoveTo.Result()
                res.success = False
                res.elapsed = time.time() - t0
                res.final_x, res.final_y = cx, cy
                self.get_logger().warn(f'目标已取消，停在 ({cx:.2f}, {cy:.2f})')
                return res

            remain = total - moved
            d = min(step, remain)
            cx += (tx - cx) / remain * d if remain > 1e-9 else 0.0
            cy += (ty - cy) / remain * d if remain > 1e-9 else 0.0
            moved += d

            feedback.current_x = cx
            feedback.current_y = cy
            feedback.distance = max(0.0, total - moved)
            feedback.progress = moved / total if total > 0 else 1.0
            goal_handle.publish_feedback(feedback)
            self.get_logger().info(
                f'[反馈] 位置=({cx:6.3f}, {cy:6.3f})  剩余={feedback.distance:6.3f} m  '
                f'进度={feedback.progress*100:5.1f}%')
            time.sleep(0.2)      # 10 步 / 秒

        goal_handle.succeed()
        res = MoveTo.Result()
        res.success = True
        res.elapsed = time.time() - t0
        res.final_x, res.final_y = cx, cy
        self.get_logger().info(
            f'到达目标 ({cx:.3f}, {cy:.3f})，耗时 {res.elapsed:.2f}s')
        return res


def main(args=None):
    rclpy.init(args=args)
    node = MoveToServer()
    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, ROSInterruptException):
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
