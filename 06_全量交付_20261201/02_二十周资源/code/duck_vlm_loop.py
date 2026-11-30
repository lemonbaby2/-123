#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""duck_vlm_loop.py —— 视觉语言模型看画面 → 决策意图 → /duck/cmd_vel 完整闭环。

链路：相机(/image_raw) → 抽帧 → VLM 描述 → LLM 决策 → ROS 2 Twist → 桥接 → 鸭子
依赖：本地 Ollama（11434）已拉取视觉模型，例如  llava:7b  或 qwen2.5-vl
用法：source /opt/ros/<distro>/setup.bash && python3 duck_vlm_loop.py
"""
import base64
import io
import json
import threading
import time
import urllib.request

import rclpy
from geometry_msgs.msg import Twist
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from sensor_msgs.msg import CompressedImage, Image
from std_msgs.msg import String

OLLAMA = "http://localhost:11434/api/generate"
VLM_MODEL = "llava:7b"        # 换成你自己拉取的视觉模型
TASK = "沿着通道前进，遇到障碍就转向，直到到达装配台"
FRAME_INTERVAL = 3.0          # 抽帧间隔（秒）——工业上这就是“调用频率”


def ollama(prompt, images=None, model=VLM_MODEL, fmt="json"):
    body = {"model": model, "prompt": prompt, "stream": False}
    if images:
        body["images"] = images
    if fmt:
        body["format"] = fmt
    req = urllib.request.Request(OLLAMA, data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=120) as r:
        return json.loads(r.read())["response"]


class VLMLoop(Node):
    def __init__(self):
        super().__init__("duck_vlm_loop")
        self.declare_parameter("task", TASK)
        self.declare_parameter("vlm_model", VLM_MODEL)
        self.pub = self.create_publisher(Twist, "/duck/cmd_vel", 10)
        self.pub_log = self.create_publisher(String, "/duck/decision", 10)
        self.latest = None
        self.lock = threading.Lock()
        # 相机：优先压缩流，退化为原始图
        self.create_subscription(CompressedImage, "/image_raw/compressed", self.on_comp, 5)
        self.create_subscription(Image, "/image_raw", self.on_raw, 1)
        self.create_timer(FRAME_INTERVAL, self.tick)
        self.get_logger().info("VLM 闭环节点就绪：%.1fs 抽帧一次" % FRAME_INTERVAL)

    # ---- 抽帧：回调里只做入队，不做重活 ----
    def on_comp(self, msg):
        with self.lock:
            raw = bytes(msg.data)
        self.store_jpeg(raw)

    def on_raw(self, msg):
        if self.lock.locked():
            return
        try:
            import numpy as np
            from PIL import Image as PILImage
            arr = np.frombuffer(msg.data, dtype=np.uint8).reshape(msg.height, msg.width, -1)
            buf = io.BytesIO()
            PILImage.fromarray(arr[:, :, :3]).resize((512, int(512 * msg.height / msg.width))).save(
                buf, format="JPEG", quality=80)
            self.store_jpeg(buf.getvalue())
        except Exception as exc:
            self.get_logger().warn("解码图像失败：%s" % exc)

    def store_jpeg(self, raw):
        with self.lock:
            self.latest = raw

    # ---- 每 N 秒做一次「看 → 想 → 动」 ----
    def tick(self):
        with self.lock:
            frame = self.latest
        if not frame:
            return
        b64 = base64.b64encode(frame).decode()
        prompt = (
            "你是机器人的决策模块。看到画面后，只输出 JSON："
            '{"desc":"<不超过15字的画面描述>",'
            '"intent":"walk_forward|walk_backward|turn_left|turn_right|stand",'
            '"reason":"<不超过15字的理由>"}。'
            "看不清时 intent 填 stand。当前任务：" + self.get_parameter("task").value
        )
        try:
            raw = ollama(prompt, images=[b64], model=self.get_parameter("vlm_model").value)
            out = json.loads(raw)
        except Exception as exc:
            self.get_logger().warn("模型调用失败，安全起见回站立：%s" % exc)
            self.publish_intent("stand")
            return
        intent = out.get("intent", "stand")
        self.get_logger().info("画面=%s | 决定=%s | 理由=%s"
                               % (out.get("desc"), intent, out.get("reason")))
        self.pub_log.publish(String(data=json.dumps(out, ensure_ascii=False)))
        self.publish_intent(intent)

    def publish_intent(self, intent):
        t = Twist()
        if intent == "walk_forward":
            t.linear.x = 0.15
        elif intent == "walk_backward":
            t.linear.x = -0.12
        elif intent == "turn_left":
            t.angular.z = 0.6
        elif intent == "turn_right":
            t.angular.z = -0.6
        self.pub.publish(t)


def main():
    rclpy.init()
    node = VLMLoop()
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
