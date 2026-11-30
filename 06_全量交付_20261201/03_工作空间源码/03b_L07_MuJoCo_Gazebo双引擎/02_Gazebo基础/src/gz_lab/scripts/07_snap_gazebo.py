#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
07_snap_gazebo.py —— 把 Gazebo 相机画面存成 PNG（不用开图形界面也能出图）
=========================================================================
为什么需要这个脚本？
    在服务器 / SSH / 没有显示器的机器上，`gz sim` 的 GUI 窗口根本画不出来
    （报 libEGL: failed to create dri2 screen，窗口一片黑）。
    但**相机传感器是另一条路**：它在仿真服务端自己建 EGL 上下文渲染，
    渲染结果以 sensor_msgs/Image 的形式发到 ROS 话题上。
    于是我们「订阅 + 存盘」就能拿到干净的 3D 画面，完全不依赖 GUI。

依赖：
    sudo apt install ros-$ROS_DISTRO-ros-gz-bridge
    pip install pillow

用法：
    # 终端 A：起仿真（无界面 + 服务端渲染）
    ros2 launch gz_lab gz_lab.launch.py gui:=false drive:=circle

    # 终端 B：存两张图
    ros2 run gz_lab 07_snap_gazebo.py --out ./shots

    # 只要车上的相机
    ros2 run gz_lab 07_snap_gazebo.py --topic /camera/image --out ./shots
"""
import argparse
import os
import sys

import rclpy
from rclpy.node import Node
from rclpy.qos import QoSProfile, ReliabilityPolicy, HistoryPolicy
from sensor_msgs.msg import Image


class Snapper(Node):
    def __init__(self, topics, out_dir, count):
        super().__init__("gz_snapper")
        self.out_dir = out_dir
        self.need = count
        self.got = {t: 0 for t in topics}
        os.makedirs(out_dir, exist_ok=True)

        # ★ QoS 必须用 BEST_EFFORT。
        #   相机和激光这类高频传感器在 Gazebo 里是 best_effort 发的；
        #   订阅端如果默认 RELIABLE，两边 QoS 不兼容 → 一句错不报，就是「永远收不到」。
        #   这是学生查一整晚都查不出来的坑。
        qos = QoSProfile(
            reliability=ReliabilityPolicy.BEST_EFFORT,
            history=HistoryPolicy.KEEP_LAST,
            depth=1,
        )

        for t in topics:
            self.create_subscription(Image, t, lambda m, tt=t: self.cb(m, tt), qos)
            self.get_logger().info("订阅 %s" % t)

    def cb(self, msg, topic):
        if self.got[topic] >= self.need:
            return
        self.got[topic] += 1
        name = "%s_%02d.png" % (topic.strip("/").replace("/", "_"), self.got[topic])
        path = os.path.join(self.out_dir, name)

        # 手工把 Image 转成 PNG，不用 cv_bridge —— 少装一个包，学生少踩一个版本坑。
        # 要点：step 可能大于 width*3（每行末尾有对齐填充），必须按 step 切行再拼。
        w, h = msg.width, msg.height
        enc = msg.encoding.lower()
        if enc in ("rgb8", "bgr8"):
            channels = 3
        elif enc in ("rgba8", "bgra8"):
            channels = 4
        else:
            self.get_logger().warn("暂不支持的编码 %s（常见的是 rgb8/bgr8）" % msg.encoding)
            return

        from PIL import Image as PILImage
        raw = bytes(msg.data)
        rows = []
        for y in range(h):
            start = y * msg.step
            rows.append(raw[start:start + w * channels])
        img = PILImage.frombytes("RGB" if channels == 3 else "RGBA",
                                 (w, h), b"".join(rows))
        if enc.startswith("bgr"):
            # Gazebo 发的常常是 bgr8，红蓝通道是反的 —— 不换的话草地会变紫
            img = img.convert("RGB")
            r, g, b = img.split()
            img = PILImage.merge("RGB", (b, g, r))
        img.save(path)
        self.get_logger().info("已保存 %s  (%dx%d  %s)" % (path, w, h, msg.encoding))

    def done(self):
        return all(v >= self.need for v in self.got.values())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--topic", action="append", default=None,
                    help="可以给多次；默认两个都存")
    ap.add_argument("--out", default="./shots")
    ap.add_argument("--count", type=int, default=3, help="每个话题存几张")
    ap.add_argument("--timeout", type=float, default=60.0, help="等多久还没图就退出")
    a = ap.parse_args()

    topics = a.topic or ["/camera/image", "/birdview/image"]

    rclpy.init()
    node = Snapper(topics, a.out, a.count)
    t0 = node.get_clock().now()
    try:
        while rclpy.ok() and not node.done():
            rclpy.spin_once(node, timeout_sec=0.2)
            if (node.get_clock().now() - t0).nanoseconds / 1e9 > a.timeout:
                node.get_logger().error(
                    "等超时了。按这个顺序查：\n"
                    "  1) ros2 topic list | grep -E 'camera|birdview'   —— 话题根本没出现？\n"
                    "     → 世界文件里缺 gz-sim-sensors-system 插件，或模型里没写 <sensor>\n"
                    "  2) ros2 topic info /camera/image -v              —— 有话题但 Publisher count = 0？\n"
                    "     → 仿真没带 --headless-rendering，或 always_on 不是 1\n"
                    "  3) 有发布者却收不到？99% 是 QoS：把订阅改成 BEST_EFFORT")
                break
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == "__main__":
    main()
