#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""第4题（监听端）：监听坐标变换，把雷达坐标系下的点转换到底盘坐标系。

作业原话：已知激光雷达和机器人底盘的坐标关系，求解激光雷达数据在底盘坐标系下的坐标值。
做法：tf2_ros.Buffer.lookup_transform('base_link', 'laser_frame') 取变换，
     再用 tf2_geometry_msgs.do_transform_point 把雷达系点转到 base_link。
"""
import sys
import rclpy
from rclpy.node import Node
from rclpy.exceptions import ROSInterruptException
from rclpy.duration import Duration
from geometry_msgs.msg import PointStamped
from tf2_ros import Buffer, TransformListener
import tf2_geometry_msgs  # noqa: F401  注册 PointStamped 的变换支持


class RadarTfListener(Node):
    def __init__(self):
        super().__init__('radar_tf_listener')
        self.buf = Buffer()
        self.listener = TransformListener(self.buf, self)
        # 雷达坐标系下的一个障碍物点（例如正前方 2.0 m、高 0.1 m）
        self.declare_parameter('px', 2.0)
        self.declare_parameter('py', 0.0)
        self.declare_parameter('pz', 0.1)

    def run(self, px, py, pz):
        self.get_logger().info('等待 base_link <-> laser_frame 变换 ...')
        ok = False
        for _ in range(60):
            try:
                if self.buf.can_transform('base_link', 'laser_frame', rclpy.time.Time()):
                    ok = True
                    break
            except Exception:
                pass
            rclpy.spin_once(self, timeout_sec=0.1)
        if not ok:
            self.get_logger().error('等不到变换，请先启动 tf_broadcaster')
            return None

        tf = self.buf.lookup_transform('base_link', 'laser_frame',
                                       rclpy.time.Time(),
                                       timeout=Duration(seconds=2.0))
        t = tf.transform.translation
        print('[TF] base_link -> laser_frame')
        print(f'     平移 = ({t.x:.6f}, {t.y:.6f}, {t.z:.6f})')
        print(f'     旋转(四元数) = ({tf.transform.rotation.x:.6f}, '
              f'{tf.transform.rotation.y:.6f}, {tf.transform.rotation.z:.6f}, '
              f'{tf.transform.rotation.w:.6f})')

        p_laser = PointStamped()
        p_laser.header.frame_id = 'laser_frame'
        p_laser.header.stamp = rclpy.time.Time().to_msg()
        p_laser.point.x, p_laser.point.y, p_laser.point.z = float(px), float(py), float(pz)

        p_base = self.buf.transform(p_laser, 'base_link', timeout=Duration(seconds=2.0))
        print()
        print('[求解] 雷达坐标系下的点 -> 底盘坐标系')
        print(f'     雷达系 laser_frame : ({px:.3f}, {py:.3f}, {pz:.3f})')
        print(f'     底盘系 base_link   : ({p_base.point.x:.3f}, '
              f'{p_base.point.y:.3f}, {p_base.point.z:.3f})')
        expect = (px + t.x, py + t.y, pz + t.z)
        print(f'     手工验算 (点 + 平移) : ({expect[0]:.3f}, {expect[1]:.3f}, {expect[2]:.3f})')
        return p_base.point


def main(args=None):
    rclpy.init(args=args)
    node = RadarTfListener()
    try:
        px = node.get_parameter('px').value
        py = node.get_parameter('py').value
        pz = node.get_parameter('pz').value
        r = node.run(px, py, pz)
        if r is None:
            sys.exit(1)
        print(f'[RESULT] 变换成功 -> ({r.x:.3f}, {r.y:.3f}, {r.z:.3f})')
    except (KeyboardInterrupt, ROSInterruptException):
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
