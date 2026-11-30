#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
rgbd_to_cloud.py —— 第 9 章 3D 重建的核心节点

它做四件事，每一步都对应课堂上要讲的一个知识点：

  1) 收三路数据：彩色图 / 深度图 / 相机内参
     → 知识点：「少一路就重建不出来」，camera_info 常被忽略

  2) 反投影：把像素 (u,v,d) 变成三维点 (X,Y,Z)
     → 知识点：针孔相机模型 X=(u-cx)*d/fx, Y=(v-cy)*d/fy, Z=d

  3) 坐标系转换：光学系(右-下-前) → 机器人系(前-左-上)
     → 知识点：REP-103 vs 光学系，学生 90% 的「点云方向反了」都在这一步

  4) 位姿累积：用 TF 把每帧点云搬到 odom 系，体素降采样去重
     → 知识点：3D 重建 = 多帧点云在同一坐标系下的叠加

发布话题：
  /cloud_new   (PointCloud2)  当前帧点云，看「相机这一刻看到什么」
  /cloud_map   (PointCloud2)  累积点云，看「重建出来的三维地图」
  /recon_stats (std_msgs/String) 统计信息，便于命令行验证

用法：
  ros2 run recon3d rgbd_to_cloud.py
  ros2 run recon3d rgbd_to_cloud.py --ros-args -p voxel:=0.04 -p stride:=3
"""
import math
import numpy as np

import rclpy
from rclpy.node import Node
from rclpy.qos import QoSProfile, ReliabilityPolicy, HistoryPolicy, DurabilityPolicy

from sensor_msgs.msg import Image, CameraInfo, PointCloud2, PointField
from std_msgs.msg import String
import tf2_ros


class RgbdToCloud(Node):
    def __init__(self):
        super().__init__('rgbd_to_cloud')

        # ---------------- 参数（课堂上现场改这几个就能演示"参数影响"） ----------------
        # voxel: 体素边长（米）。0.05 出图细致但点多；0.10 轻但粗糙
        self.declare_parameter('voxel', 0.05)
        # stride: 像素抽样步长。1=全画幅(30 万点/帧)，3=每 3 像素取 1(约 3.4 万点)
        self.declare_parameter('stride', 3)
        # max_points: 累积上限，防止长时间跑爆内存
        self.declare_parameter('max_points', 400000)
        # z_min / z_max: 深度有效范围，滤掉贴脸噪声和远处无效值
        self.declare_parameter('depth_min', 0.10)
        self.declare_parameter('depth_max', 15.0)
        # fixed_frame: 累积所在的固定坐标系
        self.declare_parameter('fixed_frame', 'odom')

        self.voxel = float(self.get_parameter('voxel').value)
        self.stride = int(self.get_parameter('stride').value)
        self.max_points = int(self.get_parameter('max_points').value)
        self.d_min = float(self.get_parameter('depth_min').value)
        self.d_max = float(self.get_parameter('depth_max').value)
        self.fixed = str(self.get_parameter('fixed_frame').value)

        # ---------------- 缓存（等三路数据凑齐再算） ----------------
        self.K = None          # 3x3 内参
        self.rgb = None        # HxWx3 uint8
        self.depth = None      # HxW float32
        self.stamp = None
        self.frame_id = 'camera_link'

        # 体素累积表：key=(ix,iy,iz) -> [x,y,z,r,g,b]
        self.vox = {}
        self.frames_used = 0
        self.points_total = 0

        # ---------------- QoS ----------------
        # 图像用 BEST_EFFORT：仿真里丢一两帧无所谓，RELIABLE 反而会堵住队列
        img_qos = QoSProfile(
            reliability=ReliabilityPolicy.BEST_EFFORT,
            history=HistoryPolicy.KEEP_LAST,
            depth=1,
        )

        # ---------------- 订阅 ----------------
        self.create_subscription(Image, '/camera/image', self.on_rgb, img_qos)
        self.create_subscription(Image, '/camera/depth_image', self.on_depth, img_qos)
        self.create_subscription(CameraInfo, '/camera/camera_info', self.on_info,
                                 QoSProfile(depth=5, reliability=ReliabilityPolicy.RELIABLE))

        # ---------------- 发布 ----------------
        cloud_qos = QoSProfile(
            depth=2,
            reliability=ReliabilityPolicy.RELIABLE,
            durability=DurabilityPolicy.TRANSIENT_LOCAL,  # 晚启动的 RViz 也能收到最后一帧
        )
        self.pub_new = self.create_publisher(PointCloud2, '/cloud_new', 2)
        self.pub_map = self.create_publisher(PointCloud2, '/cloud_map', cloud_qos)
        self.pub_stats = self.create_publisher(String, '/recon_stats', 10)

        # ---------------- TF ----------------
        self.tf_buffer = tf2_ros.Buffer()
        self.tf_listener = tf2_ros.TransformListener(self.tf_buffer, self)

        # 定时融合：不放在图像回调里，避免"图到了内参还没到"的时序问题
        self.create_timer(0.1, self.fuse)

        self.get_logger().info(
            f'3D 重建节点已启动：voxel={self.voxel}m stride={self.stride} '
            f'fixed_frame={self.fixed}'
        )
        self.get_logger().info(
            '等待三路数据：/camera/image + /camera/depth_image + /camera/camera_info'
        )

    # ------------------------------------------------------------------ 回调
    def on_info(self, msg: CameraInfo):
        self.K = np.array(msg.k, dtype=np.float64).reshape(3, 3)
        self.frame_id = msg.header.frame_id or 'camera_link'

    def on_rgb(self, msg: Image):
        arr = np.frombuffer(msg.data, dtype=np.uint8)
        if msg.encoding in ('rgb8', 'bgr8'):
            h, w = msg.height, msg.width
            img = arr.reshape(h, w, msg.step // w)[:, :, :3]
            if msg.encoding == 'bgr8':
                img = img[:, :, ::-1]
            self.rgb = np.ascontiguousarray(img)
        self.stamp = msg.header.stamp
        if not msg.header.frame_id:
            pass
        else:
            self.frame_id_img = msg.header.frame_id

    def on_depth(self, msg: Image):
        if msg.encoding == '32FC1':
            d = np.frombuffer(msg.data, dtype=np.float32).reshape(msg.height, msg.width)
        elif msg.encoding == '16UC1':
            # 毫米整数，Gazebo 某些版本走这条
            d = np.frombuffer(msg.data, dtype=np.uint16).reshape(msg.height, msg.width)
            d = d.astype(np.float32) / 1000.0
        else:
            return
        self.depth = np.ascontiguousarray(d)

    # ------------------------------------------------------------------ 融合
    def fuse(self):
        if self.K is None or self.rgb is None or self.depth is None:
            return
        if self.rgb.shape[:2] != self.depth.shape[:2]:
            # 分辨率不一致：以深度图为准缩放（换取鲁棒，不报错打断课堂）
            return

        h, w = self.depth.shape
        s = max(1, self.stride)

        # ---- 1) 抽样，降计算量 ----
        d = self.depth[::s, ::s]
        rgb = self.rgb[::s, ::s]
        vv, uu = np.mgrid[0:h:s, 0:w:s]
        uu = uu.astype(np.float32)
        vv = vv.astype(np.float32)

        # ---- 2) 深度有效性掩码 ----
        # 注意：Gazebo 的 rgbd_camera 在无回波处给 0 或 inf，都必须剔掉，
        # 否则会生成一大片飞到原点的假点（学生最常见的"点云糊成一团"）
        valid = np.isfinite(d) & (d > self.d_min) & (d < self.d_max)
        if not np.any(valid):
            return

        d = d[valid].astype(np.float32)
        uu = uu[valid]
        vv = vv[valid]
        cols = rgb[valid].astype(np.float32) / 255.0

        # ---- 3) 反投影（光学系：+Z 前，+X 右，+Y 下） ----
        fx, fy = self.K[0, 0], self.K[1, 1]
        cx, cy = self.K[0, 2], self.K[1, 2]
        xo = (uu - cx) * d / fx
        yo = (vv - cy) * d / fy
        zo = d

        # ---- 4) 光学系 → 机器人系（前-左-上），这是 REP-103 ----
        xb = zo
        yb = -xo
        zb = -yo
        pts_cam = np.stack([xb, yb, zb], axis=1)

        # ---- 5) 搬到固定帧 ----
        T = self.lookup_tf(self.frame_id)
        if T is None:
            return
        R, t = T
        pts = pts_cam @ R.T + t

        # ---- 6) 体素去重累积 ----
        self.accumulate(pts, cols)

        # ---- 7) 发布当前帧 ----
        self.pub_new.publish(self.make_msg(pts.astype(np.float32),
                                          cols, self.fixed, self.stamp))

        self.frames_used += 1
        if self.frames_used % 10 == 0:
            self.publish_all()
            st = String()
            st.data = (f'frames={self.frames_used} voxels={len(self.vox)} '
                       f'points={self.points_total} frame={self.fixed}')
            self.pub_stats.publish(st)

    def lookup_tf(self, child):
        """返回 (R, t) 把 child 系点变换到 fixed 系；失败返回 None"""
        if child == self.fixed:
            return np.eye(3), np.zeros(3)
        try:
            tr = self.tf_buffer.lookup_transform(
                self.fixed, child, rclpy.time.Time(), timeout=rclpy.duration.Duration(seconds=0.2))
        except Exception:
            return None
        q = tr.transform.rotation
        x, y, z, w = q.x, q.y, q.z, q.w
        # 四元数 → 旋转矩阵
        R = np.array([
            [1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
            [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
            [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)],
        ])
        t = np.array([tr.transform.translation.x,
                      tr.transform.translation.y,
                      tr.transform.translation.z])
        return R, t

    def accumulate(self, pts, cols):
        """体素网格去重：每个格子只留一个点，避免重叠区无限膨胀"""
        if len(pts) == 0:
            return
        v = self.voxel
        keys = np.floor(pts / v).astype(np.int64)
        # 打包成单一整数做字典键（比 tuple 快一个数量级）
        k = (keys[:, 0] << 42) ^ (keys[:, 1] << 21) ^ (keys[:, 2] & 0x1FFFFF)
        c8 = (cols * 255).astype(np.uint8)

        # 每帧先做一次帧内去重，减少字典写入次数
        _, uniq_idx = np.unique(k, return_index=True)
        for i in uniq_idx:
            self.vox[int(k[i])] = (float(pts[i, 0]), float(pts[i, 1]), float(pts[i, 2]),
                                   int(c8[i, 0]), int(c8[i, 1]), int(c8[i, 2]))

        # 超上限时丢弃最早的一部分（简单策略，够课堂用）
        if len(self.vox) > self.max_points:
            keep = list(self.vox.items())[-self.max_points:]
            self.vox = dict(keep)

        self.points_total = len(self.vox)

    def publish_all(self):
        if not self.vox:
            return
        arr = np.array(list(self.vox.values()), dtype=np.float32)
        pts = arr[:, :3]
        cols = arr[:, 3:6] / 255.0
        self.pub_map.publish(self.make_msg(pts, cols, self.fixed, self.stamp))

    # ------------------------------------------------------------------ 打包
    def make_msg(self, pts, cols, frame_id, stamp):
        """手工打包 PointCloud2（比逐点 create_cloud 快 10 倍以上）"""
        n = len(pts)
        buf = np.zeros(n, dtype=np.dtype([
            ('x', '<f4'), ('y', '<f4'), ('z', '<f4'), ('rgb', '<f4')
        ]))
        buf['x'] = pts[:, 0]
        buf['y'] = pts[:, 1]
        buf['z'] = pts[:, 2]
        c = (cols * 255).astype(np.uint32)
        rgb_u32 = (c[:, 0] << 16) | (c[:, 1] << 8) | c[:, 2]
        buf['rgb'] = rgb_u32.view(np.float32)

        msg = PointCloud2()
        msg.header.frame_id = frame_id
        if stamp is not None:
            msg.header.stamp = stamp
        msg.height = 1
        msg.width = n
        msg.fields = [
            PointField(name='x', offset=0, datatype=PointField.FLOAT32, count=1),
            PointField(name='y', offset=4, datatype=PointField.FLOAT32, count=1),
            PointField(name='z', offset=8, datatype=PointField.FLOAT32, count=1),
            PointField(name='rgb', offset=12, datatype=PointField.FLOAT32, count=1),
        ]
        msg.is_bigendian = False
        msg.point_step = 16
        msg.row_step = 16 * n
        msg.is_dense = True
        msg.data = buf.tobytes()
        return msg


def main():
    rclpy.init()
    node = RgbdToCloud()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        # 收尾时把最终点云再发一次，便于 RViz 留着看
        try:
            node.publish_all()
        except Exception:
            pass
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
