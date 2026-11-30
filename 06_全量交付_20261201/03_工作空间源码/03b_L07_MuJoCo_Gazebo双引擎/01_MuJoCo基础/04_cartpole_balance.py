#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
04_cartpole_balance.py —— 写第一个控制器：把倒立摆扶住
===========================================================================
前面三个脚本都是「看物理自己演」，从这一个开始「你指挥物理」。

控制律（PD + 状态反馈，手调也能稳）：
    force = kθ*θ + kω*θ̇ + kx*x + kv*ẋ
符号直觉（这里最容易搞反，务必按模型实际验证一遍）：
    · 本模型摆杆沿 +z 伸出，绕 +y 转 → θ>0 时杆尖朝 +x。
      所以杆往 +x 倒，小车就要往 +x 追 → 力与 θ 同号。
    · 小车跑到 +x 边界 → 往回（-x）拉 → 位置项也是同号，靠微分项收敛。
    如果符号搞反，现象非常典型：杆子越推越快、0.5 秒内直接躺平。
四个系数先用下面这组，能站稳；再让学生自己改，看什么时候发散。

运行：
    python3 04_cartpole_balance.py            # 控制台打印 5 秒曲线
    python3 04_cartpole_balance.py --png      # 同时出一张「角度-时间」曲线图
    python3 04_cartpole_balance.py --viewer   # 桌面环境里开窗口看它站住

判据（怎么算成功）：
    最后 2 秒 |θ| < 0.05 rad（约 3°）且 |x| < 0.5 m  → 算稳住
"""
import os
import sys
import argparse

os.environ.setdefault("MUJOCO_GL", "egl")

import numpy as np       # noqa: E402
import mujoco           # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
MODEL = os.path.join(HERE, "models", "cartpole.xml")

# ---- 控制增益（可调参数，课堂上就是让学生改这四个数）----
K_THETA = 35.0     # 角度比例：杆歪得越多，推得越狠（这一项是「救命」的主项）
K_OMEGA = 3.0      # 角速度微分：抑制过冲（让系统「不抖」的关键）
K_X     = 1.2      # 位置比例：把小车拉回原点
K_XDOT  = 1.5      # 速度微分：别冲过头
F_MAX   = 30.0     # 必须和 cartpole.xml 的 ctrlrange 一致
# 这组是本机实测能站住 5 秒的（判据：最后 2 秒 |θ|<0.05 rad 且 |x|<0.5 m）。
# 学生可以自己扫：0.5 倍增益 → 追不上，2 倍增益 → 来回振荡，这就是「调参」的体感。


def control(theta, theta_dot, x, x_dot):
    """一步控制律。返回要施加在小车上的力（N）。"""
    u = K_THETA * theta + K_OMEGA * theta_dot + K_X * x + K_XDOT * x_dot
    # 限幅是必须的：不限幅时仿真里的力可以到几百 N，物理上不存在，还会让数值炸掉
    return float(np.clip(u, -F_MAX, F_MAX))


def run(png=False, viewer=False):
    model = mujoco.MjModel.from_xml_path(MODEL)
    data = mujoco.MjData(model)
    # 用 keyframe 起手：摆杆歪 0.21 rad（12°），比完全竖直更能看出控制效果
    mujoco.mj_resetDataKeyframe(model, data, 0)

    dt = model.opt.timestep
    total = 5.0
    n = int(total / dt)

    log_t, log_th, log_x, log_u = [], [], [], []

    if viewer:
        os.environ["MUJOCO_GL"] = "glfw"
        from mujoco import viewer as mjviewer   # 注意：不能写 import mujoco.viewer，
        ctx = mjviewer.launch_passive(model, data)   # 那会让 Python 把 mujoco 当成局部名字
        ctx.cam.distance, ctx.cam.elevation, ctx.cam.azimuth = 2.4, -12, 135
        ctx.cam.lookat[:] = [0, 0, 0.3]

    for i in range(n):
        # qpos 顺序 = 关节出现顺序：0 是 slider（小车位置 x），1 是 hinge（摆角 θ）
        x, theta = data.qpos[0], data.qpos[1]
        x_dot, theta_dot = data.qvel[0], data.qvel[1]

        data.ctrl[0] = control(theta, theta_dot, x, x_dot)
        mujoco.mj_step(model, data)

        log_t.append(data.time); log_th.append(data.qpos[1])
        log_x.append(data.qpos[0]); log_u.append(data.ctrl[0])

        if viewer and i % 5 == 0:
            ctx.sync()

    if viewer:
        ctx.close()

    log_th = np.array(log_th); log_x = np.array(log_x)
    tail = int(2.0 / dt)          # 最后 2 秒
    ok = abs(log_th[-tail:]).max() < 0.05 and abs(log_x[-tail:]).max() < 0.5

    print("[结果] 5 秒结束：末态 θ=%+.4f rad  x=%+.3f m  最大推力=%.2f N"
          % (log_th[-1], log_x[-1], np.abs(log_u).max()))
    print("[结果] 最后 2 秒 |θ|max=%.4f  |x|max=%.4f  →  %s"
          % (np.abs(log_th[-tail:]).max(), np.abs(log_x[-tail:]).max(),
             "稳住 ✅" if ok else "没稳住 ❌（回去调增益）"))

    if png:
        plot(log_t, log_th, log_x, log_u)
    return ok


def plot(t, th, x, u):
    """出曲线图。教学上比数字直观：学生能一眼看出「振荡」和「收敛」。"""
    import matplotlib
    matplotlib.use("Agg")           # 无桌面必须用 Agg 后端
    import matplotlib.pyplot as plt
    from matplotlib import font_manager
    # 中文字体：DGX/Ubuntu 装了 Noto CJK 就有，没有就退回英文标签
    for f in ("Noto Sans CJK SC", "WenQuanYi Zen Hei", "DejaVu Sans"):
        try:
            font_manager.findfont(f, fallback_to_default=False)
            plt.rcParams["font.sans-serif"] = [f]
            break
        except Exception:
            continue
    plt.rcParams["axes.unicode_minus"] = False

    fig, ax = plt.subplots(2, 1, figsize=(9, 6), sharex=True)
    ax[0].plot(t, np.degrees(th), color="#e2603a", lw=1.6, label="摆角 θ (°)")
    ax[0].axhline(0, color="#888", lw=0.8, ls="--")
    ax[0].set_ylabel("摆角 (°)")
    ax[0].legend(loc="upper right")
    ax[0].set_title("倒立摆 PD 控制：摆角与小车位置")

    ax[1].plot(t, x, color="#2f74c0", lw=1.6, label="小车位置 x (m)")
    ax[1].axhline(0, color="#888", lw=0.8, ls="--")
    ax[1].set_ylabel("位置 (m)"); ax[1].set_xlabel("时间 (s)")
    ax[1].legend(loc="upper right")

    out = os.path.join(os.path.dirname(HERE), "shots", "mj_cartpole_curve.png")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    fig.tight_layout(); fig.savefig(out, dpi=130); plt.close(fig)
    print("[出图] " + out)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--png", action="store_true")
    ap.add_argument("--viewer", action="store_true")
    a = ap.parse_args()
    sys.exit(0 if run(png=a.png, viewer=a.viewer) else 1)
