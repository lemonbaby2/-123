#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""第4题（广播端）：广播激光雷达与机器人底盘之间的坐标变换。

已知：雷达装在底盘正前方 0.30 m、上方 0.25 m 处，无旋转。
即 base_link -> laser_frame 的变换为 (0.30, 0.0, 0.25)，rpy=(0,0,0)。

ROS 1 用 tf.broadcaster / tf2_ros.TransformBroadcaster（python 版）；
ROS 2 统一用 tf2_ros.TransformBroadcaster + TransformStamped。
"""
import math
import rclpy
from rclpy.node import Node
from rclpy.exceptions import ROSInterruptException
from geometry_msgs.msg import TransformStamped
from tf2_ros import TransformBroadcaster

# 已知的安装参数（作业给的"激光雷达和机器人底盘的坐标关系"）
RADAR_X = 0.30
RADAR_Y = 0.00
RADAR_Z = 0.25
RADAR_ROLL = 0.0
RADAR_PITCH = 0.0
RADAR_YAW = 0.0


def quat_from_rpy(roll, pitch, yaw):
    cr, sr = math.cos(roll / 2), math.sin(roll / 2)
    cp, sp = math.cos(pitch / 2), math.sin(pitch / 2)
    cy, sy = math.cos(yaw / 2), math.sin(yaw / 2)
    return (sr * cp * cy - cr * sp * sy,
            cr * sp * cy + sr * cp * sy,
            cr * cp * sy - sr * sp * cy,
            cr * cp * cy + sr * sp * sy)


class RadarTfBroadcaster(Node):
    def __init__(self):
        super().__init__('radar_tf_broadcaster')
        self.br = TransformBroadcaster(self)
        self.declare_parameter('with_motion', True)
        self.motion = self.get_parameter('with_motion').value
        self.t = 0.0
        self.create_timer(0.05, self.tick)     # 20 Hz
        self.get_logger().info(
            f'开始广播 base_link -> laser_frame：(x={RADAR_X}, y={RADAR_Y}, z={RADAR_Z})')

    def tick(self):
        self.t += 0.05
        # 底盘自身绕 z 缓慢转动，演示"动态变换"（可用 with_motion:=false 关闭）
        yaw = 0.0
        if self.motion:
            yaw = 0.3 * math.sin(self.t)

        # 1) base_link -> laser_frame（作业要求的雷达安装关系）
        ts = TransformStamped()
        ts.header.stamp = self.get_clock().now().to_msg()
        ts.header.frame_id = 'base_link'
        ts.child_frame_id = 'laser_frame'
        ts.transform.translation.x = RADAR_X
        ts.transform.translation.y = RADAR_Y
        ts.transform.translation.z = RADAR_Z
        qx, qy, qz, qw = quat_from_rpy(RADAR_ROLL, RADAR_PITCH, RADAR_YAW)
        ts.transform.rotation.x = qx
        ts.transform.rotation.y = qy
        ts.transform.rotation.z = qz
        ts.transform.rotation.w = qw
        self.br.sendTransform(ts)

        # 2) world -> base_link（让整条链完整，便于 view_frames 画图）
        ts2 = TransformStamped()
        ts2.header.stamp = ts.header.stamp
        ts2.header.frame_id = 'world'
        ts2.child_frame_id = 'base_link'
        ts2.transform.translation.x = 0.0
        ts2.transform.translation.y = 0.0
        ts2.transform.translation.z = 0.0
        qx, qy, qz, qw = quat_from_rpy(0.0, 0.0, yaw)
        ts2.transform.rotation.x = qx
        ts2.transform.rotation.y = qy
        ts2.transform.rotation.z = qz
        ts2.transform.rotation.w = qw
        self.br.sendTransform(ts2)


def main(args=None):
    rclpy.init(args=args)
    node = RadarTfBroadcaster()
    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, ROSInterruptException):
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
