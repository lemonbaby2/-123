#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
06_arm_reach.py —— 二连杆机械臂：手算逆解 + 仿真验证 + 圆轨迹跟踪
===========================================================================
这是从「移动机器人」跨到「操作机器人」的那一步。核心只有一件事：
    **正解（FK）**：给关节角 q1,q2 → 算末端在哪 (x,y)。唯一，好算。
    **逆解（IK）**：给末端目标 (x,y) → 求关节角 q1,q2。可能 0 / 1 / 2 组解。

二连杆解析逆解（务必让学生自己推一遍）：
    c2 = (x² + y² - L1² - L2²) / (2·L1·L2)
    s2 = ±√(1 - c2²)                 ← 正负号 = 肘上 / 肘下，两组解
    q2 = atan2(s2, c2)
    q1 = atan2(y, x) - atan2(L2·s2, L1 + L2·c2)

本脚本做三件事：
    1) 定一个目标点，用它反解出 q1,q2，打印出来（学生拿计算器对答案）
    2) 把 q1,q2 写进 position 执行器，跑 600 步，看末端是不是走到了目标
    3) 让目标沿半径 0.35 m 的圆走一圈，逐点跟踪，打印最大误差

运行：
    python3 06_arm_reach.py              # 单点 + 圆周跟踪
    python3 06_arm_reach.py --png        # 额外出「末端轨迹 vs 目标圆」图
"""
import os
import math
import argparse

os.environ.setdefault("MUJOCO_GL", "egl")

import numpy as np      # noqa: E402
import mujoco          # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
MODEL = os.path.join(HERE, "models", "arm2.xml")
SHOTS = os.path.join(os.path.dirname(HERE), "shots")

L1 = 0.30      # 大臂长（必须和 arm2.xml 里 fromto 的 0.30 一致）
L2 = 0.22      # 小臂长


def ik(x, y, elbow_up=True):
    """解析逆解。返回 (q1, q2)；够不到返回 None，这是必须处理的边界情况。"""
    r2 = x * x + y * y
    c2 = (r2 - L1 * L1 - L2 * L2) / (2 * L1 * L2)
    if c2 > 1.0 or c2 < -1.0:
        return None                      # 目标在可达圆之外（太远）
    c2 = max(-1.0, min(1.0, c2))         # 浮点误差保护
    s2 = math.sqrt(1 - c2 * c2)
    if not elbow_up:
        s2 = -s2
    q2 = math.atan2(s2, c2)
    q1 = math.atan2(y, x) - math.atan2(L2 * s2, L1 + L2 * c2)
    return q1, q2


def fk(q1, q2):
    """正解。用来验算，也用来在图上画臂的形状。"""
    x = L1 * math.cos(q1) + L2 * math.cos(q1 + q2)
    y = L1 * math.sin(q1) + L2 * math.sin(q1 + q2)
    return x, y


def ee_pos(model, data):
    """从仿真里读末端真实位置（site 'ee'）—— 这才是「物理说了算」。"""
    sid = mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_SITE, "ee")
    return data.site_xpos[sid][:2].copy()


def main(png=False):
    model = mujoco.MjModel.from_xml_path(MODEL)
    data = mujoco.MjData(model)

    # ---------- 第 1 部分：单点定位 ----------
    tx, ty = 0.30, 0.20
    sol = ik(tx, ty)
    if sol is None:
        print("[错误] 目标 (%.2f, %.2f) 超出可达范围（最大 %.2f m）" % (tx, ty, L1 + L2))
        return
    q1, q2 = sol
    print("[逆解] 目标 (%.3f, %.3f)" % (tx, ty))
    print("       q1 = %+.4f rad (%+6.1f°)   q2 = %+.4f rad (%+6.1f°)"
          % (q1, math.degrees(q1), q2, math.degrees(q2)))
    fx, fy = fk(q1, q2)
    print("[验算] 正解回代 → (%.4f, %.4f)   误差 %.2e m  （应该接近 0，说明公式推对了）"
          % (fx, fy, math.hypot(fx - tx, fy - ty)))

    # 肘下解（另一组）也打印出来，让学生看到「多解」
    alt = ik(tx, ty, elbow_up=False)
    print("[多解] 肘下解 q1=%+.4f q2=%+.4f  → 正解同样到 (%.3f, %.3f)"
          % (alt[0], alt[1], *fk(*alt)))

    # 把解写进 position 执行器，跑 1.2 秒让它到位
    data.ctrl[0], data.ctrl[1] = q1, q2
    for _ in range(600):
        mujoco.mj_step(model, data)
    ex, ey = ee_pos(model, data)
    print("[仿真] 末端实际到达 (%.4f, %.4f)  误差 %.4f m  → %s"
          % (ex, ey, math.hypot(ex - tx, ey - ty),
             "到位 ✅" if math.hypot(ex - tx, ey - ty) < 0.01 else "没到位 ❌"))

    # ---------- 第 2 部分：圆周跟踪 ----------
    R = 0.35
    errs, traj = [], []
    steps_per_pt = 300
    for k in range(36):
        ang = 2 * math.pi * k / 36
        tx, ty = R * math.cos(ang), R * math.sin(ang)
        s = ik(tx, ty)
        if s is None:
            continue
        data.ctrl[0], data.ctrl[1] = s
        for _ in range(steps_per_pt):
            mujoco.mj_step(model, data)
        ex, ey = ee_pos(model, data)
        e = math.hypot(ex - tx, ey - ty)
        errs.append(e)
        traj.append((tx, ty, ex, ey))

    print("[跟踪] 圆周 R=%.2f m，36 个点，最大误差 %.4f m，平均 %.4f m"
          % (R, max(errs), sum(errs) / len(errs)))
    print("       误差来源：position 执行器的 kp 有限（弹簧不是刚性的）+ 每点只给了 0.6 s 收敛")

    if png:
        plot(traj, R)
    return max(errs)


def plot(traj, R):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib import font_manager
    for f in ("Noto Sans CJK SC", "WenQuanYi Zen Hei", "DejaVu Sans"):
        try:
            font_manager.findfont(f, fallback_to_default=False)
            plt.rcParams["font.sans-serif"] = [f]; break
        except Exception:
            continue
    plt.rcParams["axes.unicode_minus"] = False

    fig, ax = plt.subplots(figsize=(6.4, 6.4))
    th = np.linspace(0, 2 * np.pi, 200)
    ax.plot(R * np.cos(th), R * np.sin(th), color="#9aa6b2", lw=1.4, ls="--", label="目标圆")
    ax.plot([p[0] for p in traj], [p[1] for p in traj], "o", ms=4, color="#2f74c0", label="目标点")
    ax.plot([p[2] for p in traj], [p[3] for p in traj], "-", lw=1.6, color="#e2603a", label="末端实际")
    ax.scatter([0], [0], c="#111", s=40, marker="s", label="基座")
    ax.set_aspect("equal"); ax.grid(alpha=.25)
    ax.set_xlabel("x (m)"); ax.set_ylabel("y (m)")
    ax.set_title("二连杆臂圆周跟踪：目标 vs 末端")
    ax.legend(loc="lower right", fontsize=8)
    out = os.path.join(SHOTS, "mj_arm_track.png")
    os.makedirs(SHOTS, exist_ok=True)
    fig.tight_layout(); fig.savefig(out, dpi=130); plt.close(fig)
    print("[出图] " + out)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--png", action="store_true")
    main(png=ap.parse_args().png)
