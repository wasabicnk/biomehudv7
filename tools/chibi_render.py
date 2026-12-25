#!/usr/bin/env python3
"""Tiny orthographic ray-caster that renders a Minecraft skin as a 'Minecraft Live' style chibi
(big head, squashed body, 1px per-part outlines). Used at build time to bake sprite frames."""
import math
import numpy as np
from PIL import Image

TH = 2.0                           # px per skin texel on the head (the reference GIFs use 3.0)
TB = 1.25                          # px per texel, body width/depth
TV = 5.0 / 12.0                    # px per texel, body height (squashed like the reference)
SLIM = True

def Rx(d):
    a = math.radians(d); c, s = math.cos(a), math.sin(a)
    return np.array([[1, 0, 0, 0], [0, c, -s, 0], [0, s, c, 0], [0, 0, 0, 1]], float)
def Ry(d):
    a = math.radians(d); c, s = math.cos(a), math.sin(a)
    return np.array([[c, 0, s, 0], [0, 1, 0, 0], [-s, 0, c, 0], [0, 0, 0, 1]], float)
def Rz(d):
    a = math.radians(d); c, s = math.cos(a), math.sin(a)
    return np.array([[c, -s, 0, 0], [s, c, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1]], float)
def Tr(x, y, z):
    m = np.eye(4); m[:3, 3] = (x, y, z); return m
def joint(pivot, R):
    return Tr(*pivot) @ R @ Tr(*(-np.array(pivot)))

class Box:
    """c/half in model space (px). uv=(u0,v0,w,h,d) in skin texels, or flat={(axis,sign)|'all': rgb}."""
    def __init__(s, group, chain, c, half, uv=None, grow=0.0, flat=None):
        s.group, s.chain, s.c, s.half, s.uv, s.flat = group, chain, np.array(c, float), np.array(half, float) + grow, uv, flat

LEG_H = 12 * TV; TORSO_H = 12 * TV; HEAD = 8 * TH
TORSO_W = 8 * TB; TORSO_D = 4 * TB
LEG_W = 4 * TB; ARM_W = (3 if SLIM else 4) * TB; LIMB_D = 4 * TB
HIP_Y = LEG_H; NECK_Y = LEG_H + TORSO_H
SHOULDER_Y = NECK_Y - 0.5

def build_boxes(arm_len_scale=1.0, leg_len_scale=1.0):
    B = []
    lh = LEG_H * leg_len_scale; ah = 12 * TV * arm_len_scale
    for side, sx, base, over in (("R", -1, (0, 16), (0, 32)), ("L", 1, (16, 48), (0, 48))):
        cx = sx * LEG_W / 2
        for uv0, grow in ((base, 0.0), (over, 0.35)):
            B.append(Box("leg" + side, ("leg" + side,), (cx, HIP_Y - lh / 2, 0), (LEG_W / 2, lh / 2, LIMB_D / 2), (uv0[0], uv0[1], 4, 12, 4), grow))
    for uv0, grow in (((16, 16), 0.0), ((16, 32), 0.35)):
        B.append(Box("torso", ("torso",), (0, HIP_Y + TORSO_H / 2, 0), (TORSO_W / 2, TORSO_H / 2, TORSO_D / 2), (uv0[0], uv0[1], 8, 12, 4), grow))
    for side, sx, base, over in (("R", -1, (40, 16), (40, 32)), ("L", 1, (32, 48), (48, 48))):
        cx = sx * (TORSO_W / 2 + ARM_W / 2)
        for uv0, grow in ((base, 0.0), (over, 0.35)):
            B.append(Box("arm" + side, ("torso", "arm" + side), (cx, SHOULDER_Y + 0.5 - ah / 2, 0), (ARM_W / 2, ah / 2, LIMB_D / 2), (uv0[0], uv0[1], 3 if SLIM else 4, 12, 4), grow))
    for uv0, grow in (((0, 0), 0.0), ((32, 0), 0.9)):
        B.append(Box("head", ("torso", "head"), (0, NECK_Y + HEAD / 2, 0), (HEAD / 2, HEAD / 2, HEAD / 2), (uv0[0], uv0[1], 8, 8, 8), grow))
    return B

def eye_skin(skin, eyes):
    a = skin.copy()
    if eyes >= 1:
        for fx in (1, 2, 5, 6): a[8 + 5, 8 + fx] = (255, 200, 147, 255)
    if eyes >= 2:
        for fx in (1, 2, 5, 6): a[8 + 6, 8 + fx] = (120, 64, 48, 255)
    return a

def hsv_dark(rgb):
    r, g, b = [v / 255.0 for v in rgb]
    mx, mn = max(r, g, b), min(r, g, b); d = mx - mn
    h = 0 if d == 0 else (((g - b) / d) % 6 if mx == r else ((b - r) / d + 2) if mx == g else ((r - g) / d + 4)) * 60
    s = 0 if mx == 0 else d / mx; v = mx
    v2 = v * 0.34; s2 = min(1.0, s * 1.2 + 0.08)
    c = v2 * s2; x = c * (1 - abs((h / 60) % 2 - 1)); m = v2 - c
    r1, g1, b1 = [(c, x, 0), (x, c, 0), (0, c, x), (0, x, c), (x, 0, c), (c, 0, x)][int(h // 60) % 6]
    return tuple(int(255 * (q + m)) for q in (r1, g1, b1))

class Renderer:
    def __init__(s, skin_path, W=44, H=44, ground=38, cx=20):
        s.W, s.H, s.ground, s.cx = W, H, ground, cx
        s.skin = np.array(Image.open(skin_path).convert("RGBA"))
        ys, xs = np.mgrid[0:H, 0:W]
        s.X = (xs + 0.5 - cx).astype(float); s.Y = (ground - (ys + 0.5)).astype(float)

    def render(s, pose, skin_head=None, extra_boxes=None):
        W, H = s.W, s.H
        yaw = pose.get("yaw", 0.0)
        K = pose.get("k", 0.34)                       # oblique camera: how much of the character's right side shows
        root = Tr(pose.get("ox", 0), pose.get("oy", 0), 0) @ Ry(yaw)
        hip = np.array((0, HIP_Y, 0)); neck = np.array((0, NECK_Y, 0))
        J = {"torso": joint(hip, Rx(pose.get("lean", 0.0)))}
        hy, hp, hr = pose.get("head", (0, 0, 0)); hox, hoy = pose.get("head_off", (0, 0))
        J["head"] = Tr(hox, hoy, 0) @ joint(neck, Ry(hy) @ Rx(hp) @ Rz(hr))
        for side, sgn in (("R", -1), ("L", 1)):
            pitch, roll = pose.get("arm" + side, (0, 0))
            sh = np.array((sgn * (TORSO_W / 2 + ARM_W / 2), SHOULDER_Y, 0))
            J["arm" + side] = joint(sh, Rz(-sgn * roll) @ Rx(-pitch))
            lp, lr = pose.get("leg" + side, (0, 0))
            J["leg" + side] = joint(hip, Ry(pose.get("leg_yaw", 0.0)) @ Rz(-sgn * lr) @ Rx(-lp))
        boxes = build_boxes(pose.get("arm_len", 1.0), pose.get("leg_len", 1.0))
        if extra_boxes: boxes += extra_boxes(J, root)
        groups = {}
        INF = 1e9
        for b in boxes:
            M = root.copy()
            for name in b.chain: M = M @ J[name]
            Mi = np.linalg.inv(M)
            o = np.stack([s.X - K * 100.0, s.Y, np.full_like(s.X, 100.0)], -1)
            o4 = np.concatenate([o, np.ones_like(o[..., :1])], -1)
            p0 = (o4 @ Mi.T)[..., :3] - b.c
            d = (Mi[:3, :3] @ np.array([K, 0, -1.0]))
            tmin = np.full(s.X.shape, -INF); tmax = np.full(s.X.shape, INF); axis = np.zeros(s.X.shape, int)
            ok = np.ones(s.X.shape, bool)
            for ax in range(3):
                if abs(d[ax]) < 1e-9:
                    ok &= (np.abs(p0[..., ax]) <= b.half[ax]); continue
                t1 = (-b.half[ax] - p0[..., ax]) / d[ax]; t2 = (b.half[ax] - p0[..., ax]) / d[ax]
                lo = np.minimum(t1, t2); hi = np.maximum(t1, t2)
                upd = lo > tmin; tmin = np.where(upd, lo, tmin); axis = np.where(upd, ax, axis)
                tmax = np.minimum(tmax, hi)
            hit = ok & (tmin <= tmax) & (tmax > 0)
            ph = p0 + tmin[..., None] * d
            fr = np.clip((ph + b.half) / (2 * b.half), 0, 0.9999)
            ax_sign = np.sign(d)[axis]
            fx, fy, fz = fr[..., 0], fr[..., 1], fr[..., 2]
            normal = np.zeros(s.X.shape + (3,))
            for ax in range(3): normal[..., ax] = np.where(axis == ax, -ax_sign, 0)
            if b.flat is not None:
                col = np.zeros(s.X.shape + (4,))
                for ax in range(3):
                    for sg in (-1, 1):
                        m = (axis == ax) & (normal[..., ax] == sg)
                        c = b.flat.get((ax, sg), b.flat.get("all", (200, 200, 200)))
                        col[m] = (*c, 255)
            else:
                u0, v0, w, h, dd = b.uv
                u = np.zeros(s.X.shape); v = np.zeros(s.X.shape)
                front = (axis == 2) & (normal[..., 2] > 0); back = (axis == 2) & (normal[..., 2] < 0)
                right = (axis == 0) & (normal[..., 0] < 0); left = (axis == 0) & (normal[..., 0] > 0)
                top = (axis == 1) & (normal[..., 1] > 0); bot = (axis == 1) & (normal[..., 1] < 0)
                u = np.where(front, u0 + dd + fx * w, u); v = np.where(front, v0 + dd + (1 - fy) * h, v)
                u = np.where(back, u0 + 2 * dd + w + (1 - fx) * w, u); v = np.where(back, v0 + dd + (1 - fy) * h, v)
                u = np.where(right, u0 + fz * dd, u); v = np.where(right, v0 + dd + (1 - fy) * h, v)
                u = np.where(left, u0 + dd + w + (1 - fz) * dd, u); v = np.where(left, v0 + dd + (1 - fy) * h, v)
                u = np.where(top, u0 + dd + fx * w, u); v = np.where(top, v0 + fz * dd, v)
                u = np.where(bot, u0 + dd + w + fx * w, u); v = np.where(bot, v0 + (1 - fz) * dd, v)
                tex = skin_head if (skin_head is not None and b.group == "head") else s.skin
                ui = np.clip(np.floor(u).astype(int), 0, 63); vi = np.clip(np.floor(v).astype(int), 0, 63)
                col = tex[vi, ui].astype(float)
            hit &= col[..., 3] > 0
            nw = (normal @ M[:3, :3].T)
            L = np.array([0.30, 0.55, 0.78]); L /= np.linalg.norm(L)
            f = 0.74 + 0.33 * np.clip(nw @ L, 0, 1)
            rgb = np.clip(col[..., :3] * np.minimum(f, 1.0)[..., None], 0, 255)
            pw = (np.concatenate([ph + b.c, np.ones_like(ph[..., :1])], -1) @ M.T)[..., :3]
            zdepth = np.where(hit, 100.0 - pw[..., 2], INF)
            g = groups.setdefault(b.group, {"mask": np.zeros((H, W), bool), "depth": np.full((H, W), INF), "rgb": np.zeros((H, W, 3))})
            better = hit & (zdepth < g["depth"])
            g["depth"] = np.where(better, zdepth, g["depth"]); g["rgb"][better] = rgb[better]; g["mask"] |= better
        return s.compose(groups)

    def compose(s, groups):
        H, W = s.H, s.W; INF = 1e9
        cand = []
        for name, g in groups.items():
            m = g["mask"]
            if not m.any(): continue
            avg = tuple(int(v) for v in g["rgb"][m].mean(0))
            oc = hsv_dark(avg)
            dil = m.copy()
            dil[1:, :] |= m[:-1, :]; dil[:-1, :] |= m[1:, :]; dil[:, 1:] |= m[:, :-1]; dil[:, :-1] |= m[:, 1:]
            ring = dil & ~m
            dd = np.where(m, g["depth"], INF); nd = dd.copy()
            nd[1:, :] = np.minimum(nd[1:, :], dd[:-1, :]); nd[:-1, :] = np.minimum(nd[:-1, :], dd[1:, :])
            nd[:, 1:] = np.minimum(nd[:, 1:], dd[:, :-1]); nd[:, :-1] = np.minimum(nd[:, :-1], dd[:, 1:])
            cand.append((np.where(m, g["depth"], INF), g["rgb"], m))
            cand.append((np.where(ring, nd + 0.6, INF), np.broadcast_to(np.array(oc, float), (H, W, 3)), ring))
        out = np.zeros((H, W, 4), np.uint8); best = np.full((H, W), INF)
        for dep, rgb, m in cand:
            upd = m & (dep < best)
            out[upd, :3] = rgb[upd].astype(np.uint8); out[upd, 3] = 255; best = np.where(upd, dep, best)
        return Image.fromarray(out, "RGBA")
