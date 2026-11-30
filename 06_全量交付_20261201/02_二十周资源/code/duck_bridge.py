#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# ROS 2 ↔ Microduck 桥接节点（含安全限幅与看门狗）
# 课程：智造实验室 · ROS 2 与机器人课程

# duck_bridge.py —— 订阅 /duck/cmd_vel，转成 Microduck 的高层指令
# 运行：source /opt/ros/<distro>/setup.bash && python3 duck_bridge.py
import json, threading, urllib.request

import rclpy
from geometry_msgs.msg import Twist
from rclpy.node import Node
from rclpy.executors import ExternalShutdownException
from std_msgs.msg import String

# 真机/本地仿真的 JSON-RPC 入口（示例端口，按实际运行时配置修改）
RPC = "http://127.0.0.1:8765/rpc"

def rpc(method, params=None):
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method,
                       "params": params or {}}).encode()
    req = urllib.request.Request(RPC, data=body,
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=2) as r:
        return json.loads(r.read())

class DuckBridge(Node):
    """把 ROS 2 的 Twist 映射成鸭子的高层意图；把状态回发成话题。"""
    def __init__(self):
        super().__init__("duck_bridge")
        self.declare_parameter("max_linear", 0.3)   # 安全限速（m/s）
        self.declare_parameter("max_angular", 1.0)  # 安全限角速（rad/s）
        self.create_subscription(Twist, "/duck/cmd_vel", self.on_cmd, 10)
        self.pub_state = self.create_publisher(String, "/duck/state", 10)
        self.create_timer(0.2, self.publish_state)  # 5Hz 回报状态
        self.last_cmd = None
        self.last_time = self.get_clock().now()
        self.get_logger().info("duck_bridge 就绪：订阅 /duck/cmd_vel")

    def on_cmd(self, msg: Twist):
        # --- 安全层：限幅（大模型的输出永远从这里过）---
        v = max(-self.get_parameter("max_linear").value,
                min(self.get_parameter("max_linear").value, msg.linear.x))
        w = max(-self.get_parameter("max_angular").value,
                min(self.get_parameter("max_angular").value, msg.angular.z))
        intent = self.to_intent(v, w)
        self.last_cmd, self.last_time = intent, self.get_clock().now()
        try:
            rpc("robot.set_intent", {"intent": intent, "linear": v, "angular": w})
            self.get_logger().info("intent=%s v=%.2f w=%.2f" % (intent, v, w))
        except Exception as exc:                       # 通信失败不崩溃，只降级
            self.get_logger().warn("下发失败，保持上一状态：%s" % exc)

    @staticmethod
    def to_intent(v, w):
        """离散化为高层意图——比直接给关节力矩安全得多。"""
        if abs(v) < 0.02 and abs(w) < 0.05:
            return "stand"
        if abs(w) > 0.35:
            return "turn_left" if w > 0 else "turn_right"
        if v > 0.05:
            return "walk_forward"
        if v < -0.05:
            return "walk_backward"
        return "stand"

    def publish_state(self):
        # --- 看门狗：1 秒没有新指令就回到站立 ---
        now = self.get_clock().now()
        if self.last_cmd is not None and (now - self.last_time).nanoseconds > 1e9:
            try:
                rpc("robot.set_intent", {"intent": "stand"})
            except Exception:
                pass
            self.last_cmd = None
        try:
            st = rpc("robot.get_state")
        except Exception:
            st = {"connected": False}
        self.pub_state.publish(String(data=json.dumps(st, ensure_ascii=False)))


def main():
    rclpy.init()
    node = DuckBridge()
    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
