#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
semantic_label.py —— 第 9 章「语义建图」节点

输入：/cloud_map（rgbd_to_cloud.py 累积出来的彩色点云）
输出：/cloud_semantic（按语义类别重新着色的点云）+ /semantic_summary（每类点数统计）

★ 这里要讲清楚一件事（也是本课最容易被误解的点）：

  课堂上用的分类规则是「颜色 + 高度」的规则式判断，**这不是真实语义分割**。
  真实系统里这一步应该换成 VLM / 分割大模型：
      CLIP        → 给每个 region 打开放词汇标签（"椅子""门""箱子"）
      GroundingDINO → 开放词汇检测框
      SAM / SAM2  → 像素级掩码，把标签贴到每个点上

  为什么课堂上先用规则做？因为它们是**同一条数据流的两个实现**：
      点云 → [标注器] → 带标签的点云 → 语义地图
  换成 VLM 只替换「标注器」这一个环节，前面的 RGB-D 反投影和后面的可视化完全不动。
  这就是工程上讲的可替换边界。

  所以本节点的接口故意写成「吃 PointCloud2、吐 PointCloud2」——
  学生以后接上 CLIP 时，只需要改 classify() 一个函数。

用法：
  ros2 run recon3d semantic_label.py
"""
import numpy as np

import rclpy
from rclpy.node import Node
from rclpy.qos import QoSProfile, ReliabilityPolicy, DurabilityPolicy

from sensor_msgs.msg import PointCloud2, PointField
from std_msgs.msg import String


# 语义类别 → 显示颜色（RGB 0~1）。颜色选高饱和，投影到屏幕上远看也能区分
PALETTE = {
    'ground':  (0.32, 0.32, 0.36),   # 地面：深灰
    'wall':    (0.92, 0.92, 0.95),   # 墙：近白
    'box':     (1.00, 0.15, 0.15),   # 红箱
    'barrel':  (0.15, 0.85, 0.25),   # 绿桶
    'block':   (0.20, 0.40, 1.00),   # 蓝块
    'pillar':  (1.00, 0.80, 0.20),   # 黄柱
    'other':   (0.60, 0.40, 0.80),   # 未分类：紫
}

# 语义类别 → 整数 id（写进 PointCloud2 的 label 字段，方便下游做统计/查询）
LABEL_ID = {k: i for i, k in enumerate(
    ['ground', 'wall', 'box', 'barrel', 'block', 'pillar', 'other'])}
ID_NAME = {v: k for k, v in LABEL_ID.items()}


class SemanticLabel(Node):
    def __init__(self):
        super().__init__('semantic_label')
        self.declare_parameter('ground_z', 0.12)   # 低于这个高度算地面
        self.declare_parameter('wall_z', 0.30)     # 高于地面的最低物体高度
        self.ground_z = float(self.get_parameter('ground_z').value)
        self.wall_z = float(self.get_parameter('wall_z').value)

        cloud_qos = QoSProfile(
            depth=2,
            reliability=ReliabilityPolicy.RELIABLE,
            durability=DurabilityPolicy.TRANSIENT_LOCAL,
        )
        self.create_subscription(PointCloud2, '/cloud_map', self.on_cloud, cloud_qos)
        self.pub = self.create_publisher(PointCloud2, '/cloud_semantic', cloud_qos)
        self.pub_sum = self.create_publisher(String, '/semantic_summary', 10)

        self.count = 0
        self.get_logger().info('语义标注节点已启动：订阅 /cloud_map → 发布 /cloud_semantic')

    # ------------------------------------------------------------------
    def on_cloud(self, msg: PointCloud2):
        pts, cols = self.unpack(msg)
        if len(pts) == 0:
            return

        labels = self.classify(pts, cols)

        # 按语义重新着色
        out_cols = np.zeros_like(cols)
        for name, color in PALETTE.items():
            m = labels == LABEL_ID[name]
            if np.any(m):
                out_cols[m] = color

        self.pub.publish(self.pack(pts, out_cols, labels, msg.header))

        # 统计：每类多少点（课堂上用来看"语义对不对"）
        self.count += 1
        if self.count % 10 == 0:
            parts = []
            for name in PALETTE:
                n = int(np.sum(labels == LABEL_ID[name]))
                if n > 0:
                    parts.append(f'{name}={n}')
            s = String()
            s.data = f'total={len(pts)} ' + ' '.join(parts)
            self.pub_sum.publish(s)
            self.get_logger().info(s.data)

    # ------------------------------------------------------------------
    def classify(self, pts, cols):
        """
        规则式语义分类。★ 这就是「换成 VLM 时唯一需要改的函数」。

        真实 VLM 版本长这样（伪代码）：
            masks = sam.predict(rgb_image)          # 像素级掩码
            tags  = clip.zero_shot(masks, ["chair","door","box"])
            labels = project_masks_to_points(pts, masks)
        接口和这里完全一致：吃点（+颜色/高度），吐 label 数组。

        ★ 阈值为什么用「归一化色占比」而不是绝对 RGB：
          仿真里光照会让同一块红墙渲染成 (0.85,0.12,0.12) 也可能渲染成 (0.55,0.08,0.08)，
          用绝对阈值换个光照就全崩。用 r/(r+g+b) 这种占比，亮度变化被约掉，
          换场景、换曝光都不用重调 —— 这是真实工程里的做法。
        """
        z = pts[:, 2]
        r, g, b = cols[:, 0], cols[:, 1], cols[:, 2]
        mx = cols.max(axis=1)
        mn = cols.min(axis=1)
        sat = mx - mn                          # 饱和度：区分彩色物体 vs 灰白墙地
        tot = r + g + b + 1e-6
        rn, gn, bn = r / tot, g / tot, b / tot  # 归一化色占比

        labels = np.full(len(pts), LABEL_ID['other'], dtype=np.uint8)

        # 1) 地面：贴地。地面是深灰，低饱和，靠高度就能分出来
        ground = (z < self.ground_z)
        labels[ground] = LABEL_ID['ground']

        # 2) 彩色物体优先于墙判断：只要有明显色彩倾向，就归到对应类别
        #    这几条的阈值放宽了，因为仿真渲染后饱和度会比材质定义低
        colored = (~ground) & (sat > 0.06)
        # ★ 红 vs 黄：不靠绝对阈值，靠 gn/rn 比值。
        #   仿真里红箱在环境光下会泛暖 (0.6,0.3,0.2)，绝对阈值一卡就成了"黄色"。
        #   但比值稳定：纯红箱 gn/rn≈0.2，黄柱 gn/rn≈0.8。
        ratio = gn / (rn + 1e-6)
        red    = colored & (rn > 0.38) & (ratio < 0.42) & (bn < 0.30)
        yellow = colored & (rn > 0.22) & (ratio >= 0.42) & (ratio < 1.15) & (bn < 0.24)
        green  = colored & (gn > 0.34) & (rn < 0.38) & (bn < 0.32)
        blue   = colored & (bn > 0.36) & (rn < 0.36) & (gn < 0.36)

        labels[red] = LABEL_ID['box']
        labels[green] = LABEL_ID['barrel']
        labels[blue] = LABEL_ID['block']
        labels[yellow] = LABEL_ID['pillar']

        # 3) 墙：剩下的低饱和点 + 有一定高度 → 墙
        #    （不卡亮度，避免暗处墙面漏判成 other）
        wall = (~ground) & (sat <= 0.06) & (z > 0.05)
        labels[wall] = LABEL_ID['wall']

        return labels

    # ------------------------------------------------------------------ 打包/解包
    def unpack(self, msg: PointCloud2):
        n = msg.width * msg.height
        if n == 0:
            return np.zeros((0, 3), np.float32), np.zeros((0, 3), np.float32)
        buf = np.frombuffer(msg.data, dtype=np.uint8)
        buf = buf.reshape(n, msg.point_step)
        xyz = buf[:, 0:12].copy().view(np.float32).reshape(n, 3)
        rgb = buf[:, 12:16].copy().view(np.float32).reshape(n)
        rgb_u32 = rgb.view(np.uint32)
        cols = np.stack([
            ((rgb_u32 >> 16) & 0xFF),
            ((rgb_u32 >> 8) & 0xFF),
            (rgb_u32 & 0xFF),
        ], axis=1).astype(np.float32) / 255.0
        return xyz.astype(np.float32), cols

    def pack(self, pts, cols, labels, header):
        n = len(pts)
        buf = np.zeros(n, dtype=np.dtype([
            ('x', '<f4'), ('y', '<f4'), ('z', '<f4'), ('rgb', '<f4'), ('label', '<u4')
        ]))
        buf['x'] = pts[:, 0]
        buf['y'] = pts[:, 1]
        buf['z'] = pts[:, 2]
        c = (np.clip(cols, 0, 1) * 255).astype(np.uint32)
        rgb_u32 = (c[:, 0] << 16) | (c[:, 1] << 8) | c[:, 2]
        buf['rgb'] = rgb_u32.view(np.float32)
        buf['label'] = labels.astype(np.uint32)

        msg = PointCloud2()
        msg.header = header
        msg.height = 1
        msg.width = n
        msg.fields = [
            PointField(name='x', offset=0, datatype=PointField.FLOAT32, count=1),
            PointField(name='y', offset=4, datatype=PointField.FLOAT32, count=1),
            PointField(name='z', offset=8, datatype=PointField.FLOAT32, count=1),
            PointField(name='rgb', offset=12, datatype=PointField.FLOAT32, count=1),
            PointField(name='label', offset=16, datatype=PointField.UINT32, count=1),
        ]
        msg.is_bigendian = False
        msg.point_step = 20
        msg.row_step = 20 * n
        msg.is_dense = True
        msg.data = buf.tobytes()
        return msg


def main():
    rclpy.init()
    node = SemanticLabel()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
