#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
01_hello_sim.py —— MuJoCo 的「Hello World」：加载模型 → 推进物理 → 读数
===========================================================================
本文件只有 20 行有效代码，但它把 MuJoCo 的全部骨架走了一遍：

    MjModel  模型（编译后只读：有几个关节、几块几何、质量多少）
    MjData   状态（每一步都会变：关节角 qpos、速度 qvel、控制量 ctrl）
    mj_step  推进一个物理步（时间前进 model.opt.timestep 秒）

记住一句话：**Model 是「说明书」，Data 是「此刻的快照」，step 是「翻页」。**

运行（两种都行）：
    python3 01_hello_sim.py                          # 用默认 pendulum.xml
    python3 01_hello_sim.py models/cartpole.xml 500  # 指定模型 + 步数

预期输出（关键行）：
    [模型] nq=1 nv=1 nu=1  timestep=0.0020 s
    [0.00s] 角度=+0.2094 rad  速度=+0.0000 rad/s  高度=...
    ...
    [1.00s] 角度=+... rad
    末态总能量 ... （若开启执行器会看到能量注入）
"""
import os
import sys

# ---- 必须先于 import mujoco：告诉 MuJoCo 用哪个 OpenGL 后端。
#      没有这一行，在没有图形界面的服务器上（SSH / 无 DISPLAY）会报
#      "an OpenGL platform library has not been loaded"。
#      egl = 用显卡的无头上下文（有 N 卡/核显就用它，最快）
#      osmesa = 纯软件渲染（没有显卡驱动时的兜底，慢但一定能出图）
#      本地有桌面、要弹窗时用 glfw。
os.environ.setdefault("MUJOCO_GL", "egl")

import mujoco  # noqa: E402  （放在 setdefault 之后是有意为之）

HERE = os.path.dirname(os.path.abspath(__file__))


def main():
    # 第 1 步：定模型路径。参数没给就用单摆；给了就用给的。
    xml = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "models", "pendulum.xml")
    nstep = int(sys.argv[2]) if len(sys.argv) > 2 else 500  # 500 步 × 2ms = 1 秒仿真

    # 第 2 步：编译模型。from_xml_path 会把 XML 编译成扁平的数值结构，
    # 同时做一次自检 —— 写错标签名、关节轴为零向量之类，这一行就报错。
    model = mujoco.MjModel.from_xml_path(xml)

    # 第 3 步：分配状态。MjData 的大小由 model 决定，二者必须成对使用。
    data = mujoco.MjData(model)

    # 如果模型里写了 <keyframe>，就按它给的初始状态起步。
    # 单摆垂直向下是平衡点，不从 keyframe 起步就永远是 0，看起来像仿真挂了。
    if model.nkey > 0:
        mujoco.mj_resetDataKeyframe(model, data, 0)
        print("[初值] 使用 keyframe[0]：qpos=%s" % data.qpos)

    print("[模型] %s" % os.path.basename(xml))
    print("[模型] nq=%d（广义坐标个数） nv=%d（速度自由度） nu=%d（执行器个数） timestep=%.4f s"
          % (model.nq, model.nv, model.nu, model.opt.timestep))

    # 第 4 步：循环推进。注意 mj_step 内部已经做了「积分 + 碰撞求解」，
    # 你不需要也不应该自己写欧拉积分。
    report_every = max(1, nstep // 10)   # 每 10% 打印一次，避免刷屏
    for i in range(nstep):
        mujoco.mj_step(model, data)

        if i % report_every == 0 or i == nstep - 1:
            # data.qpos 是「广义坐标」。对于 hinge 关节，它就是角度（弧度）。
            # 对于 freejoint，前 3 个是位置、后 4 个是四元数 —— 顺序永远是 qpos 在前、quat 在后。
            ang = data.qpos[0] if model.nq else float("nan")
            vel = data.qvel[0] if model.nv else float("nan")
            print("[%.2fs] 角度=%+8.4f rad  速度=%+8.4f rad/s  仿真时间=%.4f s"
                  % ((i + 1) * model.opt.timestep, ang, vel, data.time))

    # 第 5 步：退出前读一次「接触」。ncon 是当前接触点个数，efc_force 是约束力，
    # 这两个量是后面调摩擦、判断「有没有真的踩在地上」的关键。
    print("[接触] ncon=%d  （0 表示没有任何接触，单摆悬空就是 0）" % data.ncon)
    if data.ncon:
        for k in range(min(data.ncon, 4)):
            f = data.efc_force[k]
            print("        接触点%d 法向力=%.3f N" % (k, abs(f)))

    # 第 6 步：能量守恒自检。没有执行器、没有接触时，机械能应该基本不变。
    # 如果能量一路暴涨 → 步长太大或模型有问题；一路掉光 → 阻尼/摩擦吃掉了。
    m, g = model.body_subtreemass[1], 9.81
    h = data.xpos[1][2] if model.nbody > 1 else 0.0
    print("[能量] 势能≈%.3f J（仅粗算，用于观察趋势，不是严格守恒检验）" % (m * g * h))


if __name__ == "__main__":
    main()
