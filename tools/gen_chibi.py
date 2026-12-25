#!/usr/bin/env python3
"""Bakes the chibi sprite atlas: one row per clip (ORDER), one column per frame."""
import math, os, sys
import numpy as np
from PIL import Image, ImageOps
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import chibi_render as C

FW, FH, GROUND, CX = 44, 44, 38, 20
COLS = 16
sn = math.sin

def book(J, root):
    c = np.array((0, C.HIP_Y + C.TORSO_H * 0.60, C.TORSO_D / 2 + 3.2))
    flat = {"all": (236, 226, 196), (2, 1): (150, 98, 54), (2, -1): (246, 236, 206)}
    return [C.Box("book", ("torso",), c, (4.6, 3.4, 0.7), None, 0.0, flat)]

def idle_pose(**kw):
    p = {"head": (0, 0, 0), "armR": (0, 4), "armL": (0, 4)}
    p.update(kw); return p

def clips():
    out = {}
    fr = []                                            # standing: 4 breathing phases x 3 eye states
    for ph in range(4):
        hy = [0, 0, -0.9, -0.9][ph]; arm = [0, 0, 0, 2][ph]
        for eyes in range(3):
            fr.append(idle_pose(head_off=(0, hy), armR=(arm, 5), armL=(arm, 5), eyes=eyes))
    out["idle"] = fr
    fr = [idle_pose(k=0.0, head=(y, 0, 0)) for y in (0, -26, 0, 26, 0, -26, 0, 26)]
    fr.append(idle_pose(k=0.0, head=(0, 24, 0), head_off=(0, -0.5)))
    out["shake"] = fr
    out["spin"] = [idle_pose(k=0.0 if i else 0.34, yaw=i * 45.0) for i in range(8)]

    def gait(n, leg, arm, lean, oy, bob, hp=0, roll=4):
        fr = []
        for i in range(n):
            ph = 2 * math.pi * i / n
            fr.append({"lean": lean, "oy": oy + bob * abs(sn(ph)), "head": (0, hp, 0),
                       "legR": (leg * sn(ph), 0), "legL": (-leg * sn(ph), 0),
                       "armR": (-arm * sn(ph), roll), "armL": (arm * sn(ph), roll)})
        return fr
    out["walk"] = gait(8, 32, 30, 4, 0, 0.8)
    out["sprint"] = gait(8, 50, 55, 14, 0, 1.2, hp=-8, roll=10)
    out["sneak"] = gait(8, 22, 14, 22, -2.0, 0.4, hp=-14)

    def sit_pose(t, **kw):                              # t: 0 standing .. 1 seated, legs stretched to the side
        p = {"oy": -2.4 * t, "leg_yaw": 70 * t, "legR": (90 * t, 0), "legL": (90 * t, 0),
             "leg_len": 1.0 + 0.55 * t, "armR": (18 * t, 8), "armL": (18 * t, 8), "lean": -4 * t}
        p.update(kw); return p
    out["sit_in"] = [sit_pose(t, **({"head": (0, 6, 0)} if t > 0 else {})) for t in (0.0, 0.35, 0.7, 1.0)]
    fr = []
    for br in range(2):
        for tap in range(2):
            for eyes in range(3):
                p = sit_pose(1.0, head_off=(0, -0.9 * br), eyes=eyes); p["legR"] = (90 - 7 * tap, 0); fr.append(p)
    out["sit"] = fr
    fr = []
    for br in range(2):
        for page in range(3):
            for eyes in (1, 2):
                fr.append(sit_pose(1.0, head=(0, 16, 0), head_off=(0, -0.9 * br), eyes=eyes, armR=(62, 12), armL=(62, 12), book=True))
    out["read"] = fr
    out["read_up"] = [sit_pose(1.0, head=(-19, 0, 0), eyes=0, armR=(62, 12), armL=(62, 12), book=True),
                      sit_pose(1.0, head=(-19, -6, 0), eyes=0, armR=(62, 12), armL=(62, 12), book=True)]
    out["doze"] = [sit_pose(1.0, head=(0, pt, 4 * (i % 2)), eyes=2) for i, pt in enumerate([8, 14, 22, 30, 12, 4])]
    fr = []
    for sw in range(4):
        for tap in range(2):
            y = [0, 12, 0, -12][sw]
            fr.append(idle_pose(head=(y, 0, [0, 3, 0, -3][sw]), eyes=2, legR=(12 * tap, 0), armR=(6 * (sw % 2), 6), armL=(6 * (sw % 2), 6)))
    out["hum"] = fr
    out["dance"] = [
        idle_pose(head=(14, 0, 6), armR=(150, 24), armL=(150, 24), legR=(20, 0), legL=(-8, 0)),
        idle_pose(oy=1.2, armR=(40, 10), armL=(40, 10)),
        idle_pose(head=(-14, 0, -6), armR=(150, 24), armL=(150, 24), legR=(-8, 0), legL=(20, 0)),
        idle_pose(oy=1.2, armR=(40, 10), armL=(40, 10))]
    fr = []
    for a, e, l in [(25, 0, 0), (80, 0, -2), (140, 1, -5), (170, 2, -8), (170, 2, -8), (150, 2, -6), (90, 0, -2), (30, 0, 0)]:
        fr.append(idle_pose(lean=l, armR=(a, 18), armL=(a, 18), eyes=e, oy=0.8 if a > 150 else 0, head=(0, -6 if a > 140 else 0, 0)))
    out["stretch"] = fr
    out["look"] = [idle_pose(head=(y, 0, 0)) for y in (22, 8, -8, -19, -38, -56, -70, -78)]
    def kf(t, keys):                                   # smooth keyframe interpolation
        for (t0, v0), (t1, v1) in zip(keys, keys[1:]):
            if t <= t1:
                u = 0.0 if t1 == t0 else (t - t0) / (t1 - t0); u = u * u * (3 - 2 * u)
                return v0 + (v1 - v0) * u
        return keys[-1][1]
    fr = []                                            # biome change: crouch, jump with both arms up, land, settle
    for i in range(16):
        t = i / 15.0
        oy = kf(t, [(0, 0), (0.12, -1.6), (0.24, 0.5), (0.45, 6.0), (0.55, 6.0), (0.72, 0.0), (0.78, -1.4), (0.9, 0.0), (1, 0)])
        arm = kf(t, [(0, 0), (0.12, -25), (0.4, 170), (0.7, 170), (0.85, 40), (1, 0)])
        roll = kf(t, [(0, 4), (0.12, 8), (0.4, 30), (0.7, 30), (1, 4)])
        lean = kf(t, [(0, 0), (0.12, 14), (0.4, -6), (0.78, 8), (1, 0)])
        hp = kf(t, [(0, 0), (0.12, 8), (0.4, -6), (0.78, 6), (1, 0)])
        air = kf(t, [(0, 0), (0.24, 0), (0.4, 1), (0.7, 1), (0.74, 0), (1, 0)])
        fr.append(idle_pose(oy=oy, lean=lean, head=(0, hp, 0), armR=(arm, roll), armL=(arm, roll),
                            legR=(18 * air, 0), legL=(18 * air, 0)))
    out["cheer"] = fr
    out["wave"] = [idle_pose(armR=(165, 26 + 10 * (i % 2)), armL=(165, 26 + 10 * (i % 2)), oy=0.8 * (i % 2), eyes=0) for i in range(4)]
    return out

ORDER = ["idle", "shake", "spin", "walk", "sprint", "sneak", "sit_in", "sit", "read", "read_up", "doze", "hum", "dance", "stretch", "look", "wave", "cheer"]

def build(skin_path, out_dir):
    R = C.Renderer(skin_path, FW, FH, GROUND, CX)
    cl = clips()
    atlas = Image.new("RGBA", (COLS * FW, len(ORDER) * FH), (0, 0, 0, 0))
    counts = []
    for r, name in enumerate(ORDER):
        counts.append(len(cl[name]))
        for i, p in enumerate(cl[name]):
            sk = C.eye_skin(R.skin, p["eyes"]) if p.get("eyes", 0) else None
            atlas.paste(R.render(p, skin_head=sk, extra_boxes=book if p.get("book") else None), (i * FW, r * FH))
    atlas.save(os.path.join(out_dir, "chibi.png"))
    flip = Image.new("RGBA", atlas.size, (0, 0, 0, 0))
    for r in range(len(ORDER)):
        for i in range(counts[r]):
            flip.paste(ImageOps.mirror(atlas.crop((i * FW, r * FH, (i + 1) * FW, (r + 1) * FH))), (i * FW, r * FH))
    flip.save(os.path.join(out_dir, "chibi_flip.png"))
    return counts

if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else "."
    print(dict(zip(ORDER, build(sys.argv[2] if len(sys.argv) > 2 else "skin.png", out))))
