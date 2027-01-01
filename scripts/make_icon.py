#!/usr/bin/env python3
"""生成项目图标：Mathematica 标志风格的红色立体系多面体（Spikey）。

几何是不依赖任何官方素材的原创矢量图：用菱形六十面体（rhombic
hexecontahedron，60 个黄金菱形面）按几何公式算出顶点与面——
  - 正十二面体的 20 个顶点向外拉到 (φ+1)/2 倍半径；
  - 12 个面心向内收到 (3−φ)/2 倍半径；
  - 30 个棱中点不动；
每个菱形由一个面心、相邻两个棱中点和一个顶点组成。随后做正交投影、
背面剔除、用多边形差集做消隐，再按面朝向与光照给每个可见面填线性渐变。

输出：
  assets/icon.svg        1024×1024 矢量主文件（透明底）
  assets/icon.png        1024×1024
  assets/icon-512.png    512×512（README 顶部 140 px 显示用，≥2 倍像素）
  assets/icon-256.png    256×256

可选依赖（仅图标生成用，运行时不依赖）：numpy、shapely、resvg-py
（后两者可用 `pip install numpy shapely resvg-py` 安装；PNG 由 resvg-py
把上面这份 SVG 栅格化得到，保证与 SVG 一致）。
"""

from __future__ import annotations

import io
import itertools
import math
from pathlib import Path

import numpy as np
from shapely.geometry import Polygon
from shapely.ops import unary_union

PHI = (1 + 5 ** 0.5) / 2
SIZE = 1024
MARGIN = 0.055

# 光照：左上前方的主光；配色为 Mathematica 标志式的饱和红到暗红。
LIGHT = np.array([-0.45, 0.62, 0.64])
AMBIENT = 0.17
DIFFUSE_GAIN = 0.70
SPEC_GAIN = 0.28
SPEC_POW = 10.0
GRAD_CONTRAST = 0.14

STOPS = [
    (0.00, (0x36, 0x02, 0x05)),
    (0.18, (0x66, 0x05, 0x09)),
    (0.36, (0x99, 0x0B, 0x0D)),
    (0.52, (0xC2, 0x15, 0x12)),
    (0.66, (0xDC, 0x23, 0x19)),
    (0.80, (0xEE, 0x40, 0x28)),
    (0.90, (0xF9, 0x68, 0x45)),
    (1.00, (0xFF, 0xA8, 0x85)),
]


def _dodecahedron() -> np.ndarray:
    """正十二面体的 20 个顶点（棱长 2/φ）。"""
    pts = [tuple(s) for s in itertools.product([-1, 1], repeat=3)]
    for s1 in (-1, 1):
        for s2 in (-1, 1):
            pts += [
                (0, s1 / PHI, s2 * PHI),
                (s1 / PHI, s2 * PHI, 0),
                (s2 * PHI, 0, s1 / PHI),
            ]
    return np.array(pts, dtype=float)


def _dodeca_faces(verts: np.ndarray) -> list[list[int]]:
    """找正十二面体的 12 个五边形面（按相邻关系枚举 5-圈）。"""
    dist = np.linalg.norm(verts[:, None] - verts[None, :], axis=2)
    edge = dist[np.triu_indices(len(verts), 1)].min()
    adj = {i: [j for j in range(len(verts)) if 0 < dist[i, j] < edge * 1.01] for i in range(len(verts))}
    cycles = set()
    for a in range(len(verts)):
        for b in adj[a]:
            for c in adj[b]:
                if c in (a, b):
                    continue
                for d in adj[c]:
                    if d in (a, b, c):
                        continue
                    for e in adj[d]:
                        if e in (a, b, c, d):
                            continue
                        if a in adj[e]:
                            cyc = (a, b, c, d, e)
                            rots = [cyc[i:] + cyc[:i] for i in range(5)]
                            rev = [tuple(reversed(r)) for r in rots]
                            cycles.add(min(rots + rev))
    return [list(c) for c in sorted(cycles)]


def build_rhombi() -> np.ndarray:
    """构造菱形六十面体的 60 个面，每个面按 [内顶点, 棱中点, 外顶点, 棱中点] 排列。"""
    dodeca = _dodecahedron()
    faces = _dodeca_faces(dodeca)
    outer = dodeca * ((PHI + 1) / 2)
    inner = [dodeca[f].mean(axis=0) * ((3 - PHI) / 2) for f in faces]
    rhombi = []
    for fi, face in enumerate(faces):
        for k in range(5):
            v, prev, nxt = face[k], face[(k - 1) % 5], face[(k + 1) % 5]
            e_next = (dodeca[v] + dodeca[nxt]) / 2
            e_prev = (dodeca[prev] + dodeca[v]) / 2
            rhombi.append([inner[fi], e_next, outer[v], e_prev])
    result = np.array(rhombi, dtype=float)
    # 统一朝外：每个面位于过原点的对称面内，不能用面心判方向，用外侧尖顶判。
    for i in range(len(result)):
        normal = np.cross(result[i, 1] - result[i, 0], result[i, 2] - result[i, 0])
        if normal @ result[i, 2] < 0:
            result[i] = result[i][[0, 3, 2, 1]]
    return result


def rot_x(angle: float) -> np.ndarray:
    c, s = math.cos(angle), math.sin(angle)
    return np.array([[1, 0, 0], [0, c, -s], [0, s, c]])


def rot_z(angle: float) -> np.ndarray:
    c, s = math.cos(angle), math.sin(angle)
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])


def axis_align(axis: np.ndarray) -> np.ndarray:
    """把给定方向转到 +z（观察方向）的旋转矩阵。"""
    a = np.asarray(axis, float)
    a = a / np.linalg.norm(a)
    z = np.array([0.0, 0.0, 1.0])
    v = np.cross(a, z)
    c = float(a @ z)
    if c > 1 - 1e-12:
        return np.eye(3)
    if c < -1 + 1e-12:
        return np.diag([1.0, -1.0, -1.0])
    k = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]])
    return np.eye(3) + k + k @ k * (1 / (1 + c))


def view_rotation(rhombi: np.ndarray, tilt_deg: float = 14.0, roll_deg: float = 18.0) -> np.ndarray:
    """沿五重对称轴（十二面体面心）观察，再前倾并自转一点，露出立体尖刺。"""
    inner_verts = []
    for i in range(len(rhombi)):
        p = rhombi[i, 0]
        if not any(np.allclose(p, q, atol=1e-8) for q in inner_verts):
            inner_verts.append(p)
    return rot_x(math.radians(tilt_deg)) @ axis_align(inner_verts[0]) @ rot_z(math.radians(roll_deg))


def ramp(t: float) -> tuple[int, int, int]:
    t = max(0.0, min(1.0, t))
    for (t0, c0), (t1, c1) in zip(STOPS, STOPS[1:]):
        if t <= t1:
            f = (t - t0) / (t1 - t0)
            return tuple(round(c0[k] + (c1[k] - c0[k]) * f) for k in range(3))
    return STOPS[-1][1]


def hexc(color: tuple[int, int, int]) -> str:
    return "#%02x%02x%02x" % color


def _polys(geom) -> list[list[tuple[float, float]]]:
    if geom.is_empty:
        return []
    if geom.geom_type == "Polygon":
        parts = [geom]
    elif geom.geom_type == "MultiPolygon":
        parts = list(geom.geoms)
    elif geom.geom_type == "GeometryCollection":
        out = []
        for g in geom.geoms:
            out += _polys(g)
        return out
    else:
        return []
    return [list(p.exterior.coords)[:-1] for p in parts if p.area > SIZE * SIZE * 2e-7]


def render_svg(rhombi: np.ndarray, rotation: np.ndarray, size: int = SIZE) -> str:
    verts = rhombi @ rotation.T
    pts = verts.reshape(-1, 3)
    center = (pts.min(axis=0)[:2] + pts.max(axis=0)[:2]) / 2
    half = (pts.max(axis=0) - pts.min(axis=0))[:2].max() / 2
    scale = size * (0.5 - MARGIN) / half

    def screen(p: np.ndarray) -> np.ndarray:
        return np.array([(p[0] - center[0]) * scale + size / 2, size / 2 - (p[1] - center[1]) * scale])

    light = LIGHT / np.linalg.norm(LIGHT)
    half_vec = light + np.array([0.0, 0.0, 1.0])
    half_vec /= np.linalg.norm(half_vec)

    faces = []
    for i in range(len(verts)):
        fv = verts[i]
        normal = np.cross(fv[1] - fv[0], fv[2] - fv[0])
        normal /= np.linalg.norm(normal)
        if normal @ fv[2] < 0:
            normal = -normal
        if normal[2] <= 1e-4:
            continue  # 背面剔除
        plane, *_ = np.linalg.lstsq(
            np.column_stack([fv[:, 0], fv[:, 1], np.ones(4)]), fv[:, 2], rcond=None
        )
        poly = Polygon([screen(p) for p in fv])
        if not poly.is_valid:
            poly = poly.buffer(0)
        if poly.area < 1e-9:
            continue
        diffuse = max(0.0, float(normal @ light))
        specular = max(0.0, float(normal @ half_vec)) ** SPEC_POW
        # 轻微环境遮蔽：越靠里的面越暗，凹谷更深。
        radius = float(np.linalg.norm(fv.mean(axis=0)))
        occlusion = 0.82 + 0.18 * min(1.0, max(0.0, (radius - 1.2) / 0.9))
        bright = (AMBIENT + DIFFUSE_GAIN * diffuse) * occlusion + SPEC_GAIN * specular
        faces.append({"poly": poly, "plane": plane, "bright": bright, "screen": np.array([screen(p) for p in fv])})

    # 消隐：被更近的前向面盖住的部分用多边形差集扣掉（面互不相交，深度序一致）。
    for a in faces:
        cutters = []
        for b in faces:
            if a is b or not a["poly"].intersects(b["poly"]):
                continue
            inter = a["poly"].intersection(b["poly"])
            if inter.area < 1e-6:
                continue
            probe = inter.representative_point()
            za = a["plane"][0] * probe.x + a["plane"][1] * probe.y + a["plane"][2]
            zb = b["plane"][0] * probe.x + b["plane"][1] * probe.y + b["plane"][2]
            if zb > za + 1e-7:
                cutters.append(b["poly"])
        a["visible"] = a["poly"].difference(unary_union(cutters)) if cutters else a["poly"]

    light_screen = np.array([light[0], -light[1]])
    light_screen /= np.linalg.norm(light_screen)

    defs: list[str] = []
    body: list[str] = []
    for index, face in enumerate(faces, 1):
        pieces = _polys(face["visible"])
        if not pieces:
            continue
        bright = face["bright"]
        proj = face["screen"] @ light_screen
        centroid = face["screen"].mean(axis=0)
        p0 = centroid + light_screen * (proj.min() - centroid @ light_screen)
        p1 = centroid + light_screen * (proj.max() - centroid @ light_screen)
        c_side = ramp(bright * (1 - GRAD_CONTRAST))
        c_lit = ramp(min(1.0, bright * (1 + GRAD_CONTRAST * 0.75)))
        gid = f"g{index}"
        defs.append(
            f'<linearGradient id="{gid}" gradientUnits="userSpaceOnUse" '
            f'x1="{p1[0]:.1f}" y1="{p1[1]:.1f}" x2="{p0[0]:.1f}" y2="{p0[1]:.1f}">'
            f'<stop offset="0" stop-color="{hexc(c_lit)}"/>'
            f'<stop offset="1" stop-color="{hexc(c_side)}"/></linearGradient>'
        )
        for piece in pieces:
            d = "M" + " L".join(f"{x:.2f},{y:.2f}" for x, y in piece) + " Z"
            body.append(f'  <path d="{d}" fill="url(#{gid})"/>')

    silhouette = unary_union([face["poly"] for face in faces])
    sil_path = " ".join(
        "M" + " L".join(f"{x:.2f},{y:.2f}" for x, y in piece) + " Z" for piece in _polys(silhouette)
    )
    lines = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {size} {size}" '
        f'width="{size}" height="{size}" role="img" aria-label="mathematica-skill">',
        "  <defs>",
        *("    " + item for item in defs),
        "  </defs>",
        f'  <path d="{sil_path}" fill="#3A0507"/>',
        *body,
        "</svg>",
    ]
    return "\n".join(lines) + "\n"


def rasterize(svg: str, size: int) -> bytes:
    try:
        import resvg_py
    except ImportError as exc:  # pragma: no cover - 仅生成图标时需要
        raise SystemExit("需要 resvg-py 来把 SVG 栅格化为 PNG：python3 -m pip install resvg-py") from exc
    return bytes(resvg_py.svg_to_bytes(svg_string=svg, width=size, height=size))


def main() -> None:
    rhombi = build_rhombi()
    svg = render_svg(rhombi, view_rotation(rhombi))
    assets = Path(__file__).resolve().parent.parent / "assets"
    assets.mkdir(exist_ok=True)
    (assets / "icon.svg").write_text(svg, encoding="utf-8")
    from PIL import Image

    for size, name in ((1024, "icon.png"), (512, "icon-512.png"), (256, "icon-256.png")):
        image = Image.open(io.BytesIO(rasterize(svg, size)))
        image.save(assets / name, optimize=True)
    print(assets / "icon.svg")


if __name__ == "__main__":
    main()
