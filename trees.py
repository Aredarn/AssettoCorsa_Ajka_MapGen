"""
trees.py - geometry helpers for the forest.

Trees are three-plane cross billboards that carry sprites baked from real Poly Haven (CC0) tree
models (see render_tree_sprites.py). Trees close to the road also get a collidable trunk (1WALL_).
"""
import os
import json
import math
import shutil
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
FIR_BARK = os.path.join(HERE, "assets", "polyhaven", "fir_tree_01", "textures", "fir_tree_01_bark_diff_1k.png")


def load_sprites(sprite_dir):
    p = os.path.join(sprite_dir, "sprites.json")
    if not os.path.exists(p):
        raise FileNotFoundError("run render_tree_sprites.py first (no %s)" % p)
    meta = json.load(open(p))
    return {k: v for k, v in meta.items() if os.path.exists(os.path.join(sprite_dir, k + ".png"))}


def ensure_bark(tex_dir):
    """photo bark for the collidable trunks (taken from the fir model's textures)"""
    dst = os.path.join(tex_dir, "bark_diff.png")
    if not os.path.exists(dst) or os.path.getmtime(dst) < os.path.getmtime(FIR_BARK):
        shutil.copyfile(FIR_BARK, dst)
    return dst


def ensure_invisible(tex_dir):
    """fully transparent texture: collision-only trunks use it, the sprite supplies the visible trunk"""
    from PIL import Image
    dst = os.path.join(tex_dir, "invisible.png")
    if not os.path.exists(dst):
        Image.new("RGBA", (8, 8), (0, 0, 0, 0)).save(dst)
    return dst


def sprite_cross(pos, height, width, rot, flip, zmin, views=3, sink=0.3):
    """three crossed vertical quads per tree, each carrying one of the baked views.
    pos (n,3) trunk base; height/width (n,) in metres; rot (n,) radians; flip (n,) bool; zmin (n,) sprite bottom.
    Returns verts (n*12,3), faces (n*6,3), uv (n*12,2) referring to the atlas (views side by side)."""
    n = len(pos)
    V = np.empty((n, views, 4, 3))
    UV = np.empty((n, views, 4, 2))
    for k in range(views):
        # the view rendered from azimuth VIEWS[k] shows the tree rotated by rot; its screen-right axis is
        # (-sin az, cos az), so the quad runs along azimuth az + 90 deg
        phi = rot + math.radians(90.0 + 60.0 * k)
        dx, dy = np.cos(phi) * width / 2, np.sin(phi) * width / 2
        z0 = pos[:, 2] + zmin - sink
        z1 = z0 + height + sink
        V[:, k, 0] = np.c_[pos[:, 0] - dx, pos[:, 1] - dy, z0]
        V[:, k, 1] = np.c_[pos[:, 0] + dx, pos[:, 1] + dy, z0]
        V[:, k, 2] = np.c_[pos[:, 0] + dx, pos[:, 1] + dy, z1]
        V[:, k, 3] = np.c_[pos[:, 0] - dx, pos[:, 1] - dy, z1]
        ul = np.where(flip, (k + 1.0) / views, k / views)
        ur = np.where(flip, k / views, (k + 1.0) / views)
        v0 = sink / (height + sink) * 0.0                      # the sprite starts at its own bottom edge
        UV[:, k, 0] = np.c_[ul, np.zeros(n) + v0]
        UV[:, k, 1] = np.c_[ur, np.zeros(n) + v0]
        UV[:, k, 2] = np.c_[ur, np.ones(n)]
        UV[:, k, 3] = np.c_[ul, np.ones(n)]
    V = V.reshape(-1, 3)
    UV = UV.reshape(-1, 2)
    q = np.arange(n * views) * 4
    F = np.concatenate([np.c_[q, q + 1, q + 2], np.c_[q, q + 2, q + 3]])
    # keep the two triangles of each quad next to each other
    F = F.reshape(2, -1, 3).transpose(1, 0, 2).reshape(-1, 3)
    return V, F, UV


def trunk_collider(pos, rot, radius=0.30, height=5.0, sides=4):
    """simple tapered prism per tree. returns verts, faces, uv"""
    n = len(pos)
    a = np.linspace(0, 2 * math.pi, sides, endpoint=False)
    ring0 = np.c_[radius * np.cos(a), radius * np.sin(a), np.full(sides, -0.3)]
    ring1 = np.c_[radius * 0.6 * np.cos(a), radius * 0.6 * np.sin(a), np.full(sides, height)]
    T = np.r_[ring0, ring1]
    F = []
    for i in range(sides):
        j = (i + 1) % sides
        F += [(i, j, sides + j), (i, sides + j, sides + i)]
    F = np.array(F)
    c, s = np.cos(rot)[:, None], np.sin(rot)[:, None]
    out = np.empty((n, len(T), 3))
    out[..., 0] = pos[:, 0, None] + c * T[None, :, 0] - s * T[None, :, 1]
    out[..., 1] = pos[:, 1, None] + s * T[None, :, 0] + c * T[None, :, 1]
    out[..., 2] = pos[:, 2, None] + T[None, :, 2]
    faces = (F[None] + (np.arange(n) * len(T))[:, None, None]).reshape(-1, 3)
    uv1 = np.c_[np.r_[np.arange(sides), np.arange(sides)] / sides * 2.0, np.r_[np.zeros(sides), np.full(sides, 2.0)]]
    return out.reshape(-1, 3), faces, np.tile(uv1, (n, 1))
