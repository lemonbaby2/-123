#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
trace_circle.py —— 在 Gazebo 侧量「同样的指令跑出多大的圆」
========================================================================
对照实验的做法：
    终端 A： ros2 launch gz_lab gz_lab.launch.py gui:=false drive:=circle
    终端 B： ros2 run gz_lab 07_snap_gazebo.py        # 顺手存图（可跳过）
    终端 C： python3 trace_circle.py                    # 本脚本
然后打开 01_MuJoCo基础 里同一个指令：
    python 05_diffcar_drive.py circle

两边都记 30 秒的 (x, y)，本脚本会算：
    · 轨迹总长 L
    · 拟合圆的半径 R（用「到质心的平均距离」粗略估计）
    · 理论半径 = v / ω = 0.45 / 0.90 = 0.50 m
    · 相对误差
这三个数就是「双引擎对照」唯一值得比较的东西 ——
如果 MuJoCo 那边也算出 0.50 m，说明两个引擎的差速运动学是一致的，
差的是「接触模型和摩擦」，不是「公式」。

为什么不用绝对值而用相对误差？
    因为打滑量取决于摩擦系数、轮子形状、地面接触刚度 ——
    两个引擎永远不可能一模一样。教学上要的是「同一个量级、同一套公式」。
"""
import math
import sys

import rclpy
from rclpy.node import Node
from nav_msgs.msg import Odometry


class Tracer(Node):
    def __init__(self, sec):
        super().__init__("trace_circle")
        self.pts = []
        self.sec = sec
        self.t0 = None
        self.create_subscription(Odometry, "/odom", self.cb, 20)

    def cb(self, msg):
        p = msg.pose.pose.position
        now = self.get_clock().now()
        if self.t0 is None:
            self.t0 = now
        self.pts.append((p.x, p.y, (now - self.t0).nanoseconds / 1e9))
        if self.pts[-1][2] >= self.sec:
            raise SystemExit(self.report())

    def report(self):
        pts = self.pts
        if len(pts) < 50:
            print("[!] 样本太少（%d 帧），仿真是不是没起来？" % len(pts))
            return 1
        L = sum(math.hypot(pts[i + 1][0] - pts[i][0], pts[i + 1][1] - pts[i][1])
                for i in range(len(pts) - 1))
        # 去掉前 2 秒（刚起步还在加速），用后半段估半径
        half = pts[len(pts) // 3:]
        cx = sum(p[0] for p in half) / len(half)
        cy = sum(p[1] for p in half) / len(half)
        rs = [math.hypot(p[0] - cx, p[1] - cy) for p in half]
        R = sum(rs) / len(rs)

        dur = pts[-1][2]
        v = 0.45          # drive_node 里 circle 模式的线速度
        w = 0.90          # 角速度
        R_theory = v / w

        print("=" * 60)
        print("Gazebo 侧实测（%.1f 秒，%d 帧，%.1f Hz）" % (dur, len(pts), len(pts) / dur))
        print("  轨迹总长 L      : %.3f m" % L)
        print("  拟合圆半径 R    : %.3f m" % R)
        print("  理论半径 v/ω    : %.3f m  (v=%.2f m/s, ω=%.2f rad/s)" % (R_theory, v, w))
        print("  相对误差        : %.1f%%" % (abs(R - R_theory) / R_theory * 100))
        print("-" * 60)
        print("把 MuJoCo 那边 05_diffcar_drive.py circle 的输出拿来对一下：")
        print("  两个半径都在 0.50 m ±10%% 内 → 差速公式两边一致，差异来自接触/摩擦")
        print("  差很多                       → 先查 wheel_separation / wheel_radius 有没有写错")
        print("=" * 60)
        return 0


def main():
    sec = 30.0
    if len(sys.argv) > 1:
        sec = float(sys.argv[1])
    rclpy.init()
    n = Tracer(sec)
    try:
        rclpy.spin(n)
    except SystemExit as e:
        n.destroy_node()
        rclpy.shutdown()
        raise SystemExit(e.code)
    finally:
        try:
            n.destroy_node()
        except Exception:
            pass


if __name__ == "__main__":
    main()
