#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
05_diffcar_drive.py —— 差速小车跑 8 字 / 圆 / 直线，并用里程计自检
===========================================================================
这是「移动机器人」最小闭环：
    期望轨迹 →（运动学反解）→ 左右轮速 → 物理 → 真实位姿 →（里程计）→ 和期望比

三个必须理解的量：
    1) 控制量是「轮子角速度」，不是「车的位置」。车会打滑、会撞，位置是结果不是输入。
    2) 里程计只能用轮速 + 时间积分算（真实机器人上就是这样，没有 GPS）。
       本模型为了教学，直接读 qpos 拿「真值」，再和里程计估算对比 —— 你会看到误差。
    3) 差速车不能直接横向移动，所以「直着走到目标点」必须先转再走。

运行：
    python3 05_diffcar_drive.py circle      # 画圆 20 秒
    python3 05_diffcar_drive.py eight       # 跑 8 字 30 秒
    python3 05_diffcar_drive.py straight    # 直线 3 米
    python3 05_diffcar_drive.py --png       # 额外输出轨迹对比图 + CSV

输出：
    shots/mj_diffcar_track.png   期望轨迹 vs 真实轨迹 vs 里程计
    shots/mj_diffcar_odom.csv    逐点数据（可以用 Excel 打开）
"""
import os
import sys
import math

os.environ.setdefault("MUJOCO_GL", "egl")

import numpy as np       # noqa: E402
import mujoco           # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
MODEL = os.path.join(HERE, "models", "diffcar.xml")
SHOTS = os.path.join(os.path.dirname(HERE), "shots")

R_WHEEL = 0.035
L_WHEEL = 0.20

# 三种轨迹：返回 (t) -> (v, omega)
def track_circle(t):
    return 0.45, 0.90            # R = v/ω = 0.5 m，周期 2π/ω ≈ 7 s


def track_eight(t):
    # 8 字：角速度按 sin 周期变号，周期 8 s
    w = 1.4 * math.sin(2 * math.pi * t / 8.0)
    return 0.45, w


def track_straight(t):
    return 0.45 if t < 7.0 else (0.0, 0.0)   # 走 0.45*7 ≈ 3.15 m 然后停


TRACKS = {"circle": (track_circle, 20.0), "eight": (track_eight, 30.0), "straight": (track_straight, 9.0)}


def twist_to_wheels(v, w):
    """差速逆解（和 02_viewer.py 完全相同 —— 这就是「同一份运动学」）。"""
    return v - w * L_WHEEL / 2.0, v + w * L_WHEEL / 2.0


def run(name="circle", png=False):
    fn, duration = TRACKS[name]
    model = mujoco.MjModel.from_xml_path(MODEL)
    data = mujoco.MjData(model)
    car = mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_BODY, "car")
    wl_id = mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_JOINT, "wheel_l_j")
    wr_id = mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_JOINT, "wheel_r_j")
    # qvel 的前 6 个是 freejoint（线速度 3 + 角速度 3），之后才是关节速度。
    # 用 joint 的 dofadr 拿到准确下标，比手数更稳。
    wl_id = model.jnt_dofadr[wl_id] if wl_id >= 0 else 0
    wr_id = model.jnt_dofadr[wr_id] if wr_id >= 0 else 1

    # 里程计状态：自己积分出来的 (x, y, yaw)，这是「机器人以为自己在哪」
    od_x, od_y, od_yaw = 0.0, 0.0, 0.0

    truth = []       # 真值轨迹（从 qpos 读，真实机器人上拿不到，这里只作对照）
    odom = []        # 里程计轨迹
    ts = []

    n = int(duration / model.opt.timestep)
    for i in range(n):
        t = data.time
        v, w = fn(t)

        # 1) 逆解 → 轮速 → 写执行器
        vl, vr = twist_to_wheels(v, w)
        data.ctrl[0] = vl / R_WHEEL
        data.ctrl[1] = vr / R_WHEEL

        # 2) 推进物理
        mujoco.mj_step(model, data)

        # 3) 真值：freejoint 的 qpos[0:3] 是位置，qpos[3:7] 是四元数(w,x,y,z)
        p = data.qpos[0:3].copy()
        qw, qx, qy, qz = data.qpos[3:7]
        # 四元数 → 偏航角（只关心平面朝向）
        yaw = math.atan2(2 * (qw * qz + qx * qy), 1 - 2 * (qy * qy + qz * qz))

        # 4) 里程计：用「轮子实际转速」反推，这才是真车上编码器做的事。
        #    不用指令速度 —— 因为打滑时轮子转得比车快，用指令会低估误差。
        wl = data.qvel[wl_id] * R_WHEEL     # 左轮线速度
        wr = data.qvel[wr_id] * R_WHEEL     # 右轮线速度
        v_od = (wl + wr) / 2.0
        w_od = (wr - wl) / L_WHEEL
        od_x += v_od * math.cos(od_yaw) * model.opt.timestep
        od_y += v_od * math.sin(od_yaw) * model.opt.timestep
        od_yaw += w_od * model.opt.timestep
        # 航向角必须归一化到 ±π，否则转两圈后变成 1000°，和真值（±180°）没法比
        od_yaw = (od_yaw + math.pi) % (2 * math.pi) - math.pi

        if i % 10 == 0:
            truth.append((p[0], p[1], yaw))
            odom.append((od_x, od_y, od_yaw))
            ts.append(t)

    truth = np.array(truth); odom = np.array(odom)
    err = float(np.mean(np.hypot(truth[:, 0] - odom[:, 0], truth[:, 1] - odom[:, 1])))

    print("[结果] 轨迹=%s  时长=%.1fs  采样点=%d" % (name, duration, len(truth)))
    print("[结果] 真值终点 (%.3f, %.3f) 偏航 %.1f°" % (truth[-1, 0], truth[-1, 1], math.degrees(truth[-1, 2])))
    print("[结果] 里程终点 (%.3f, %.3f) 偏航 %.1f°" % (odom[-1, 0], odom[-1, 1], math.degrees(odom[-1, 2])))
    # 相对误差更有说服力：绝对误差会随路程增长，比例才有可比性
    path_len = float(np.sum(np.hypot(np.diff(truth[:, 0]), np.diff(truth[:, 1]))))
    print("[结果] 平均位置误差 %.3f m  相对 %.2f%%（路程 %.1f m）"
          % (err, 100.0 * err / max(path_len, 1e-9), path_len))
    print("       经验：轮式里程计 2%% 以内算正常（打滑+轮距误差）；超过 10%% 就是参数写错了")

    if png:
        plot(truth, odom, name)
        csv(truth, odom, ts, name)
    return err


def plot(truth, odom, name):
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

    fig, ax = plt.subplots(figsize=(7.2, 6.4))
    ax.plot(truth[:, 0], truth[:, 1], color="#2f74c0", lw=2.2, label="真值（物理）")
    ax.plot(odom[:, 0], odom[:, 1], color="#e2603a", lw=1.4, ls="--", label="里程计（积分）")
    ax.scatter([truth[0, 0]], [truth[0, 1]], c="#22a06b", s=60, zorder=5, label="起点")
    ax.scatter([truth[-1, 0]], [truth[-1, 1]], c="#111", s=45, marker="x", zorder=5, label="终点")
    ax.set_aspect("equal"); ax.grid(alpha=.25)
    ax.set_xlabel("x (m)"); ax.set_ylabel("y (m)")
    ax.set_title("差速小车轨迹：%s" % name)
    ax.legend(loc="best", fontsize=9)
    out = os.path.join(SHOTS, "mj_diffcar_track.png")
    os.makedirs(SHOTS, exist_ok=True)
    fig.tight_layout(); fig.savefig(out, dpi=130); plt.close(fig)
    print("[出图] " + out)


def csv(truth, odom, ts, name):
    out = os.path.join(SHOTS, "mj_diffcar_odom.csv")
    os.makedirs(SHOTS, exist_ok=True)
    with open(out, "w", encoding="utf-8", newline="") as f:
        f.write("t,true_x,true_y,true_yaw_deg,odom_x,odom_y,odom_yaw_deg,err_m\n")
        for i, t in enumerate(ts):
            e = math.hypot(truth[i, 0] - odom[i, 0], truth[i, 1] - odom[i, 1])
            f.write("%.3f,%.4f,%.4f,%.2f,%.4f,%.4f,%.2f,%.4f\n"
                    % (t, truth[i, 0], truth[i, 1], math.degrees(truth[i, 2]),
                       odom[i, 0], odom[i, 1], math.degrees(odom[i, 2]), e))
    print("[数据] " + out)


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    name = args[0] if args else "circle"
    if name not in TRACKS:
        print("用法: python3 05_diffcar_drive.py [circle|eight|straight] [--png]")
        sys.exit(2)
    run(name, png=("--png" in sys.argv))
