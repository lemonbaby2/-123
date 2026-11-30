#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
03_render_png.py —— 无窗口出图：把仿真画面存成 PNG / 连成 MP4
===========================================================================
服务器（SSH 上去、没有桌面）怎么「看见」仿真？靠离屏渲染（offscreen rendering）：
不开窗口，直接把画面渲染到内存里的一块图上，再存文件。

关键就三行：
    renderer = mujoco.Renderer(model, height, width)   # 建离屏画布
    renderer.update_scene(data, camera)                # 把当前状态画上去
    pixels = renderer.render()                         # 拿到 numpy 数组 (H,W,3) uint8

运行：
    python3 03_render_png.py                     # 出 4 张单帧图到 shots/
    python3 03_render_png.py --video             # 再额外录 1 段 8 秒 MP4（需要 ffmpeg）
    python3 03_render_png.py --model diffcar     # 只渲染指定模型

为什么服务器上必须 MUJOCO_GL=egl：
    glfw 需要 X11 的 DISPLAY，SSH 默认没有 → 报 "X11: The DISPLAY environment
    variable is missing"。egl 走显卡的无头上下文，不需要 X。
"""
import os
import sys
import argparse

os.environ.setdefault("MUJOCO_GL", "egl")

import numpy as np          # noqa: E402
import mujoco              # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(os.path.dirname(HERE), "shots")

# 每个模型：文件、要跑多少步、相机参数、输出名
JOBS = {
    "pendulum": dict(xml="pendulum.xml", steps=120, dist=2.6, elev=-18, azim=140, out="mj_pendulum.png"),
    "cartpole": dict(xml="cartpole.xml", steps=90,  dist=2.4, elev=-14, azim=135, out="mj_cartpole.png"),
    "diffcar":  dict(xml="diffcar.xml",  steps=260, dist=3.4, elev=-26, azim=150, out="mj_diffcar.png"),
    "arm2":     dict(xml="arm2.xml",     steps=300, dist=1.6, elev=-89, azim=90,  out="mj_arm2.png"),
}


def make_renderer(model, w=960, h=720):
    """建离屏画布。模型里的 <visual><global offwidth/offheight> 也会影响这里。"""
    model.vis.global_.offwidth = w
    model.vis.global_.offheight = h
    return mujoco.Renderer(model, height=h, width=w)


def get_camera(model, data, dist, elev, azim):
    """自由相机：MuJoCo 的相机不是「挂在车上」，而是你自己摆的一个观察点。"""
    cam = mujoco.MjvCamera()
    mujoco.mjv_defaultFreeCamera(model, cam)
    cam.distance = dist
    cam.elevation = elev       # 负值 = 从上往下看
    cam.azimuth = azim
    cam.lookat[:] = [0, 0, 0.25]
    return cam


def drive_diffcar(model, data, t):
    """给差速车一个「画圆」的控制量，用来录视频。
       v=0.5 m/s、omega=1.0 rad/s → 圆半径 R = v/omega = 0.5 m"""
    R_WHEEL, L_WHEEL = 0.035, 0.20
    v, w = 0.5, 1.0
    vl = v - w * L_WHEEL / 2.0
    vr = v + w * L_WHEEL / 2.0
    data.ctrl[0] = vl / R_WHEEL
    data.ctrl[1] = vr / R_WHEEL


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default=None, help="只渲染其中一个：pendulum/cartpole/diffcar/arm2")
    ap.add_argument("--video", action="store_true", help="额外录一段 MP4")
    ap.add_argument("--out_dir", default=None,
                    help="输出目录（默认脚本同级的 shots/）")
    args = ap.parse_args()

    # --out_dir 让上层脚本（02_run_all.sh）能把成果图统一收到一个地方
    out_dir = args.out_dir or OUT
    os.makedirs(out_dir, exist_ok=True)
    todo = {k: v for k, v in JOBS.items() if args.model in (None, k)}

    for name, job in todo.items():
        path = os.path.join(HERE, "models", job["xml"])
        model = mujoco.MjModel.from_xml_path(path)
        data = mujoco.MjData(model)

        # 先跑一段，让画面「有内容」（比如车开出去、摆锤落下）
        for i in range(job["steps"]):
            if name == "diffcar":
                drive_diffcar(model, data, data.time)
            elif name == "cartpole":
                # 给一点初始倾斜，让它自然倒下（不放控制器，纯物理）
                if i == 0:
                    mujoco.mj_resetDataKeyframe(model, data, 0)
            mujoco.mj_step(model, data)

        renderer = make_renderer(model)
        cam = get_camera(model, data, job["dist"], job["elev"], job["azim"])
        mujoco.mj_forward(model, data)
        renderer.update_scene(data, cam)
        img = renderer.render()

        out = os.path.join(out_dir, job["out"])
        save_png(img, out)
        print("[出图] %-28s %dx%d  qpos[0]=%+.3f  -> %s"
              % (name, img.shape[1], img.shape[0], data.qpos[0] if model.nq else 0.0, out))
        renderer.close()

    if args.video:
        record_video(out_dir=out_dir)


def save_png(img, path):
    """存 PNG。优先用 Pillow（能带 DPI），没有就退回最土的办法。"""
    try:
        from PIL import Image
        Image.fromarray(img).save(path)
    except ImportError:
        import struct, zlib
        h, w, _ = img.shape
        raw = b"".join(b"\x00" + img[y].tobytes() for y in range(h))
        def chunk(t, d):
            c = struct.pack(">I", len(d)) + t + d
            return c + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)
        png = (b"\x89PNG\r\n\x1a\n"
               + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
               + chunk(b"IDAT", zlib.compress(raw, 6))
               + chunk(b"IEND", b""))
        open(path, "wb").write(png)


def record_video(fps=30, seconds=8, out_dir=None):
    """录 MP4：渲染每一帧 → 交给 ffmpeg 编码。
       不引入 imageio/moviepy 这些重依赖，直接用管道喂 ffmpeg，最省事也最稳。"""
    import subprocess
    name = "diffcar"
    path = os.path.join(HERE, "models", "diffcar.xml")
    model = mujoco.MjModel.from_xml_path(path)
    data = mujoco.MjData(model)
    W, H = 960, 720
    renderer = make_renderer(model, W, H)
    cam = get_camera(model, data, 3.6, -30, 150)

    out = os.path.join(out_dir or OUT, "mj_diffcar_circle.mp4")
    cmd = ["ffmpeg", "-y", "-loglevel", "error",
           "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "%dx%d" % (W, H), "-r", str(fps), "-i", "-",
           "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "23", out]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)

    # 每帧 = 1/fps 秒仿真；model.opt.timestep 是 0.002 s，所以每帧要 step 15 次
    per_frame = max(1, int(round(1.0 / fps / model.opt.timestep)))
    for _ in range(fps * seconds):
        for _ in range(per_frame):
            drive_diffcar(model, data, data.time)
            mujoco.mj_step(model, data)
        mujoco.mj_forward(model, data)
        renderer.update_scene(data, cam)
        proc.stdin.write(renderer.render().tobytes())

    proc.stdin.close()
    proc.wait()
    renderer.close()
    print("[视频] %s  (%.1f s @ %d fps)" % (out, seconds, fps))


if __name__ == "__main__":
    main()
