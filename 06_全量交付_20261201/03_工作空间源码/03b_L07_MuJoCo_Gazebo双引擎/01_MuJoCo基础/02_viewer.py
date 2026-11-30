#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
02_viewer.py —— 打开 MuJoCo 交互窗口，用键盘开车 / 拖模型
===========================================================================
和前一个脚本的区别：01 是「盲跑」，02 是「能看、能操作」。
这一步是学生第一次真正「看见」仿真，所以务必在本机桌面里跑（不能 SSH 无头跑）。

运行：
    python3 02_viewer.py models/diffcar.xml

窗口里能做什么（这些是 MuJoCo 自带的能力，不用写代码）：
    鼠标左键拖动        旋转视角
    鼠标右键拖动        平移视角
    滚轮                缩放
    双击某个 geom       选中它，然后 Ctrl+右键拖动可以施加外力（测摩擦特别好用）
    Backspace           重置仿真
    空格                暂停 / 继续
    Tab                 切换左侧面板（控制 / 关节 / 传感器 / 渲染选项）

本脚本额外加的：WASD 开小车（仅对 diffcar.xml 有效）。
"""
import os
import sys
import time

# 有桌面就用 glfw 弹窗；这个脚本必须弹窗，所以强制 glfw
os.environ["MUJOCO_GL"] = "glfw"

import mujoco  # noqa: E402
import mujoco.viewer  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))

# 差速参数：必须和 diffcar.xml 里的尺寸一致，否则「转的圈」和预期不符
WHEEL_R = 0.035   # 轮半径 m
WHEEL_L = 0.20    # 轮距 m（左右轮 y 方向距离）
V_DEF = 0.25      # 默认前进线速度 m/s
W_DEF = 1.2       # 默认转向角速度 rad/s


def keys_to_twist(keys):
    """把按键状态翻译成 (v, omega)。这就是「遥操作」的最朴素实现。"""
    v, w = 0.0, 0.0
    if "w" in keys or "up" in keys:
        v += V_DEF
    if "s" in keys or "down" in keys:
        v -= V_DEF
    if "a" in keys or "left" in keys:
        w += W_DEF
    if "d" in keys or "right" in keys:
        w -= W_DEF
    return v, w


def twist_to_wheels(v, w):
    """差速逆解：给定期望线速度/角速度，算出左右轮的『线速度』。
       这是全课最重要的一行公式，Gazebo 那边用的是一模一样的式子。"""
    vl = v - w * WHEEL_L / 2.0
    vr = v + w * WHEEL_L / 2.0
    return vl, vr


def main():
    xml = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "models", "diffcar.xml")
    model = mujoco.MjModel.from_xml_path(xml)
    data = mujoco.MjData(model)

    # launch_passive 是「非阻塞」的查看器：物理推进仍由我们的循环控制，
    # 所以可以边看边算（做闭环控制时就必须用它，不能用 launch 阻塞版）。
    keys = set()
    with mujoco.viewer.launch_passive(model, data) as viewer:
        # 相机先摆好：distance 距离、elevation 俯角（负=俯视）、azimuth 方位角
        viewer.cam.distance = 3.2
        viewer.cam.elevation = -28
        viewer.cam.azimuth = 150
        viewer.cam.lookat[:] = [0, 0, 0.1]

        # 键盘回调：注意 key 是小写字母，回调里拿到的是 int keycode
        viewer.key_callback = lambda keycode: keys.add(chr(keycode).lower()) if keycode < 128 else None

        print("[提示] W/S 前进后退，A/D 左右转，Backspace 重置，空格暂停，关窗口退出")

        # 记录一圈：用车身真实位移累加，用来验证「公式算的圈」和「实际跑的圈」一致
        dist = 0.0
        step = 0
        prev_p = None
        # 车身在模型里的编号（world 是 0，所以车一般是 1；用名字查最稳）
        car_id = mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_BODY, "car")
        while viewer.is_running():
            # 1) 读按键 → 期望速度（这一层是「人」）
            v, w = keys_to_twist(keys)

            # 2) 期望速度 → 左右轮角速度（这一层是「运动学」）
            vl, vr = twist_to_wheels(v, w)
            data.ctrl[0] = vl / WHEEL_R     # 线速度 / 半径 = 角速度
            data.ctrl[1] = vr / WHEEL_R

            # 3) 推进物理（这一层是「物理引擎」）
            mujoco.mj_step(model, data)

            # 4) 里程统计：用「世界系下的实际位移」积分，不用轮速（避免打滑把里程算多）
            if step % 5 == 0 and car_id >= 0:
                # data.xpos[car_id] 就是车身在世界系的位置；两次采样做差即位移
                p = data.xpos[car_id].copy()
                if prev_p is not None:
                    dist += float(((p - prev_p) ** 2).sum() ** 0.5)
                prev_p = p

            viewer.sync()          # 把最新状态刷到窗口（不调用就画面不动）
            step += 1

            # 别把 CPU 跑满：按真实时间节奏走，否则窗口里一切都在「快进」
            time.sleep(max(0.0, model.opt.timestep * 1.0))

    print("[退出] 仿真时间 %.2f s，步数 %d，里程粗估 %.2f m" % (data.time, step, dist))


if __name__ == "__main__":
    main()
