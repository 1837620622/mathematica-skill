#!/usr/bin/env python3
"""生成项目图标：按 Mathematica 软件图标的视角与配色对齐的原创矢量 Spikey。

几何不依赖任何官方素材：用菱形六十面体（rhombic hexecontahedron，60 个黄金
菱形面）按几何公式算出顶点与面——
  - 正十二面体的 20 个顶点向外拉到 (φ+1)/2 倍半径；
  - 12 个面心向内收到 (3−φ)/2 倍半径；
  - 30 个棱中点不动；
每个菱形由一个面心、相邻两个棱中点和一个顶点组成。随后做正交投影、背面剔除、
用多边形差集消隐，再按面朝向与光照给每个可见面着色。

朝向与配色对齐公开的 Mathematica 产品标志（仅本地只读测量，没有下载进仓库，也
没有嵌入或描摹其任何像素）：
  - 朝向：沿二重对称轴观察，再 Rx(−28.25°) · Ry(11.0°) 前倾、Rz(157.25°) 自转；
    剪影与官方图缩到同尺寸后的 IoU ≈ 0.956，宽高比 0.9675（官方 0.9684）。
  - 配色：使用官方图按亮度分位测得的 16 个平均 sRGB 锚点与亮度分位分布（见
    ANCHORS / LUM_Q）；各可见面的明暗按光照得分排序后映射到该分布，并保留官方
    图中的紫色冷调点缀（约 9% 面积，3 块互不相邻的小面分散在三个不同尖角、
    用 VIO_ANCHORS）。
  - 小角标：默认在右下角画一枚深色圆角方标，内含白色 `»_` 命令行符号（宽 16.4%，
    不遮挡主体尖角），用来标明这是本 Skill 的工具图标；--no-badge 可输出不带角标版。

输出（默认带角标）：
  assets/icon.svg        1024×1024 矢量主文件（透明底）
  assets/icon.png        1024×1024
  assets/icon-512.png    512×512（README 顶部 140 px 显示用，≥2 倍像素）
  assets/icon-256.png    256×256

可选依赖（仅图标生成用，运行时不依赖）：numpy、shapely、resvg-py、Pillow
（PNG 由 resvg-py 把上面这份 SVG 栅格化得到，保证与 SVG 一致）。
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
MARGIN = 0.035
LIGHT = (0.02, 0.56, 0.83)
SPEC_POW = 6.0
GRAD_UP = 0.075
GRAD_DOWN = 0.095

# 二重对称轴视角：Rx(ax) · Ry(ay) · axis_align(2-fold) · Rz(roll)
AX_DEG = -28.25
AY_DEG = 11.0
ROLL_DEG = 157.25

# 官方产品标志实测：亮度分位（0..1，相对 255）→ 该亮度段的平均 sRGB。
ANCHORS = [
    (0.030, (0x2e, 0x00, 0x09)), (0.057, (0x3e, 0x00, 0x0c)), (0.081, (0x57, 0x01, 0x13)),
    (0.099, (0x68, 0x01, 0x16)), (0.115, (0x78, 0x02, 0x1a)), (0.130, (0x86, 0x03, 0x1e)),
    (0.145, (0x94, 0x04, 0x22)), (0.161, (0x9f, 0x06, 0x25)), (0.177, (0xad, 0x07, 0x2a)),
    (0.193, (0xb8, 0x09, 0x2f)), (0.212, (0xc8, 0x0a, 0x33)), (0.229, (0xd1, 0x0d, 0x3b)),
    (0.258, (0xc2, 0x1a, 0x4b)), (0.295, (0xcf, 0x22, 0x56)), (0.335, (0xe0, 0x2b, 0x5c)),
    (0.376, (0xe9, 0x36, 0x66)), (0.464, (0xe8, 0x52, 0x84)), (0.560, (0xf2, 0x5c, 0x8e)),
    (0.726, (0xf8, 0x9a, 0xc0)),
]
# 官方产品标志实测：亮度分位曲线（累计面积比例 → 归一化亮度）。
LUM_Q = [
    (0.00, 0.030), (0.05, 0.068), (0.10, 0.083), (0.15, 0.098), (0.20, 0.110), (0.25, 0.122),
    (0.30, 0.135), (0.35, 0.147), (0.40, 0.159), (0.45, 0.172), (0.50, 0.185), (0.55, 0.199),
    (0.60, 0.214), (0.65, 0.227), (0.70, 0.247), (0.75, 0.277), (0.80, 0.307), (0.85, 0.339),
    (0.90, 0.370), (0.95, 0.418), (0.98, 0.460), (1.00, 0.560),
]
# 官方产品标志里的紫色点缀（约 9% 像素）。
VIO_ANCHORS = [
    (0.030, (0x2a, 0x07, 0x36)), (0.080, (0x45, 0x12, 0x58)), (0.140, (0x63, 0x1f, 0x7e)),
    (0.220, (0x82, 0x32, 0xa0)), (0.320, (0xa2, 0x52, 0xc0)), (0.420, (0xbb, 0x7a, 0xd6)),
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


def rot_y(angle: float) -> np.ndarray:
    c, s = math.cos(angle), math.sin(angle)
    return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])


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


def view_rotation(rhombi: np.ndarray) -> np.ndarray:
    """对齐官方产品标志剪影的观察朝向（二重轴 + 前倾 + 自转）。"""
    mids = []
    for i in range(len(rhombi)):
        p = rhombi[i, 1]
        if not any(np.allclose(p, q, atol=1e-8) for q in mids):
            mids.append(p)
    return (
        rot_x(math.radians(AX_DEG))
        @ rot_y(math.radians(AY_DEG))
        @ axis_align(np.array(mids[0]))
        @ rot_z(math.radians(ROLL_DEG))
    )


def _interp(table: list[tuple[float, tuple[int, int, int]]], x: float) -> tuple[float, float, float]:
    if x <= table[0][0]:
        return tuple(float(v) for v in table[0][1])  # type: ignore[return-value]
    if x >= table[-1][0]:
        return tuple(float(v) for v in table[-1][1])  # type: ignore[return-value]
    for (x0, y0), (x1, y1) in zip(table, table[1:]):
        if x <= x1:
            f = (x - x0) / (x1 - x0)
            return tuple(y0[k] + (y1[k] - y0[k]) * f for k in range(3))  # type: ignore[return-value]
    return tuple(float(v) for v in table[-1][1])  # type: ignore[return-value]


def lum_to_rgb(level: float) -> tuple[float, float, float]:
    return _interp(ANCHORS, level)


def vio_to_rgb(level: float) -> tuple[float, float, float]:
    return _interp(VIO_ANCHORS, level)


def q_to_lum(q: float) -> float:
    if q <= LUM_Q[0][0]:
        return LUM_Q[0][1]
    if q >= LUM_Q[-1][0]:
        return LUM_Q[-1][1]
    for (q0, y0), (q1, y1) in zip(LUM_Q, LUM_Q[1:]):
        if q <= q1:
            return y0 + (y1 - y0) * (q - q0) / (q1 - q0)
    return LUM_Q[-1][1]


def hexc(color: tuple[float, float, float]) -> str:
    return "#%02x%02x%02x" % tuple(max(0, min(255, int(round(v)))) for v in color)


def _pieces(geom, size: int) -> list:
    if geom.is_empty:
        return []
    if geom.geom_type == "Polygon":
        parts = [geom]
    elif geom.geom_type == "MultiPolygon":
        parts = list(geom.geoms)
    elif geom.geom_type == "GeometryCollection":
        out = []
        for g in geom.geoms:
            out += _pieces(g, size)
        return out
    else:
        return []
    return [p for p in parts if p.area > size * size * 2e-7]


def scattered_violet_face_ids(visible: list[dict], total_area: float, size: int) -> set[int]:
    """紫色点缀面：约 9% 面积，分散在三个不同尖角、互不相邻的独立小面上。

    规则（确定性）：
      - 候选：可见面质心离画布中心 >= 27% 画布（外圈尖角上的面），面积占比
        1.5%–4.5%，最窄宽度 >= 2.8% 画布，排除细条；
      - 先取最紧凑（主惯性轴长宽比最小）的候选中面积 >= 2.5% 的面作种子；
      - 之后每次挑与已选面不共享顶点、屏幕距离 > 1.8% 画布、方位角间隔 >= 60°、
        且总面积不超过 9.4% 的候选；优先拉大最小角间隔，平手取更紧凑者。
    当前朝向下得到面 6 / 39 / 56：底左、上左、右上三个尖角各一块，合计约 9.1%。
    """
    def vkey(p):
        return tuple(np.round(p, 3))

    def elongation(geom):
        poly = max(geom.geoms, key=lambda g: g.area) if geom.geom_type == "MultiPolygon" else geom
        coords = np.array(list(poly.exterior.coords)[:-1])
        x = coords[:, 0] - coords[:, 0].mean()
        y = coords[:, 1] - coords[:, 1].mean()
        values = np.linalg.eigvalsh(np.cov(np.vstack([x, y])))
        return math.sqrt(values[1] / max(values[0], 1e-9))

    candidates = []
    for f in visible:
        area = f["visible"].area
        frac = area / total_area
        min_width = 2 * area / max(f["visible"].length, 1e-9)
        centroid = f["visible"].centroid
        radius = math.hypot(centroid.x - size / 2, centroid.y - size / 2)
        angle = (math.degrees(math.atan2(centroid.y - size / 2, centroid.x - size / 2)) + 360) % 360
        if (radius >= size * 0.27 and size * 0.028 <= min_width
                and 0.015 <= frac <= 0.045):
            candidates.append({
                "i": f["i"], "frac": frac, "angle": angle, "poly": f["visible"],
                "vset": {vkey(p) for p in f["verts3"]}, "elong": elongation(f["visible"]),
            })
    if not candidates:
        return set()
    seeds = [item for item in candidates if item["frac"] >= 0.025] or candidates
    picked = [min(seeds, key=lambda item: (item["elong"], -item["frac"]))]
    total = picked[0]["frac"]
    while True:
        options = []
        for item in candidates:
            if item in picked or total + item["frac"] > 0.094:
                continue
            if any(item["vset"] & p["vset"] or item["poly"].distance(p["poly"]) <= size * 0.018
                   for p in picked):
                continue
            gaps = [abs((item["angle"] - p["angle"] + 180) % 360 - 180) for p in picked]
            if min(gaps) < 60:
                continue
            options.append((min(gaps), -item["elong"], item))
        if not options:
            break
        best = max(options, key=lambda option: (option[0], option[1]))
        picked.append(best[2])
        total += best[2]["frac"]
    return {item["i"] for item in picked}


def render_svg(rhombi: np.ndarray, rotation: np.ndarray, size: int = SIZE, badge: bool = True,
               violet_ids: set[int] | None = None) -> str:
    verts = rhombi @ rotation.T
    pts = verts.reshape(-1, 3)
    center = (pts.min(axis=0)[:2] + pts.max(axis=0)[:2]) / 2
    half = (pts.max(axis=0) - pts.min(axis=0))[:2].max() / 2
    scale = size * (0.5 - MARGIN) / half

    def screen(p: np.ndarray) -> np.ndarray:
        return np.array([(p[0] - center[0]) * scale + size / 2, size / 2 - (p[1] - center[1]) * scale])

    light = np.array(LIGHT, float)
    light /= np.linalg.norm(light)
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
            continue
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
        faces.append({
            "i": i, "poly": poly, "plane": plane, "diffuse": diffuse, "specular": specular,
            "screen": np.array([screen(p) for p in fv]), "verts3": fv,
        })

    # 消隐：被更近的前向面盖住的部分用多边形差集扣掉。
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

    visible = [f for f in faces if f["visible"].area > size * size * 1e-6]
    total_area = sum(f["visible"].area for f in visible)
    # 按光照得分排序，再按面积分位映射到官方实测的亮度分位分布。
    visible.sort(key=lambda f: f["diffuse"] ** 1.4 + 0.12 * f["specular"])
    cumulative = 0.0
    for f in visible:
        area = f["visible"].area
        f["q"] = (cumulative + area / 2) / total_area
        cumulative += area
    # 紫色点缀（约 8–9% 面积）默认取几块互不相邻、位于不同尖角的独立小面；
    # 见 scattered_violet_face_ids()。
    if violet_ids is None:
        violet_ids = scattered_violet_face_ids(visible, total_area, size)

    light_screen = np.array([light[0], -light[1]])
    light_screen /= np.linalg.norm(light_screen)

    defs: list[str] = []
    body: list[str] = []
    for index, face in enumerate(sorted(visible, key=lambda f: f["i"]), 1):
        q = min(1.0, max(0.0, face["q"] + 0.10 * face["specular"]))
        lum_lit = q_to_lum(min(1.0, q + GRAD_UP))
        lum_shade = q_to_lum(max(0.0, q - GRAD_DOWN))
        if face["i"] in violet_ids:
            c_lit = vio_to_rgb(min(0.36, lum_lit * 1.1 + 0.04))
            c_shade = vio_to_rgb(max(0.02, lum_shade * 0.85))
        else:
            c_lit = lum_to_rgb(lum_lit)
            c_shade = lum_to_rgb(lum_shade)
        proj = face["screen"] @ light_screen
        centroid = face["screen"].mean(axis=0)
        p_shade = centroid + light_screen * (proj.min() - centroid @ light_screen)
        p_lit = centroid + light_screen * (proj.max() - centroid @ light_screen)
        gid = f"g{index}"
        defs.append(
            f'<linearGradient id="{gid}" gradientUnits="userSpaceOnUse" '
            f'x1="{p_lit[0]:.1f}" y1="{p_lit[1]:.1f}" x2="{p_shade[0]:.1f}" y2="{p_shade[1]:.1f}">'
            f'<stop offset="0" stop-color="{hexc(c_lit)}"/>'
            f'<stop offset="1" stop-color="{hexc(c_shade)}"/></linearGradient>'
        )
        for piece in _pieces(face["visible"], size):
            coords = list(piece.exterior.coords)[:-1]
            d = "M" + " L".join(f"{x:.2f},{y:.2f}" for x, y in coords) + " Z"
            body.append(f'  <path d="{d}" fill="url(#{gid})"/>')

    silhouette = unary_union([face["poly"] for face in faces])
    sil_path = " ".join(
        "M" + " L".join(f"{x:.2f},{y:.2f}" for x, y in list(p.exterior.coords)[:-1]) + " Z"
        for p in _pieces(silhouette, size)
    )
    lines = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {size} {size}" '
        f'width="{size}" height="{size}" role="img" aria-label="mathematica-skill">',
        "  <defs>",
        *("    " + item for item in defs),
        "  </defs>",
        f'  <path d="{sil_path}" fill="#200006"/>',
        *body,
    ]
    if badge:
        # 右下角小角标：深色圆角方标 + 白色 `»_` 命令行符号，宽 16.4%，不压主体尖角。
        unit = size / 1024.0
        box_size = 168 * unit
        bx = size - 26 * unit - box_size
        by = size - 26 * unit - box_size

        def B(x: float, y: float) -> tuple[float, float]:
            return bx + x * unit, by + y * unit

        lines.append(
            f'  <rect x="{bx:.1f}" y="{by:.1f}" width="{box_size:.1f}" height="{box_size:.1f}" '
            f'rx="{30 * unit:.1f}" fill="#16191f"/>'
        )
        lines.append(
            f'  <rect x="{bx + 1.5 * unit:.1f}" y="{by + 1.5 * unit:.1f}" '
            f'width="{box_size - 3 * unit:.1f}" height="{box_size - 3 * unit:.1f}" rx="{28.5 * unit:.1f}" '
            f'fill="none" stroke="#333c49" stroke-width="{2 * unit:.1f}"/>'
        )
        for stroke_pts in ([B(34, 48), B(64, 82), B(34, 116)], [B(72, 48), B(102, 82), B(72, 116)]):
            d = "M" + " L".join(f"{x:.2f},{y:.2f}" for x, y in stroke_pts)
            lines.append(
                f'  <path d="{d}" fill="none" stroke="#ffffff" stroke-width="{11.5 * unit:.2f}" '
                f'stroke-linecap="round" stroke-linejoin="round"/>'
            )
        d = "M" + " L".join(f"{x:.2f},{y:.2f}" for x, y in (B(113, 116), B(137, 116)))
        lines.append(
            f'  <path d="{d}" fill="none" stroke="#ffffff" stroke-width="{11.5 * unit:.2f}" '
            f'stroke-linecap="round"/>'
        )
    lines.append("</svg>")
    return "\n".join(lines) + "\n"


def rasterize(svg: str, size: int) -> bytes:
    try:
        import resvg_py
    except ImportError as exc:  # pragma: no cover - 仅生成图标时需要
        raise SystemExit("需要 resvg-py 来把 SVG 栅格化为 PNG：python3 -m pip install resvg-py") from exc
    return bytes(resvg_py.svg_to_bytes(svg_string=svg, width=size, height=size))


def main() -> None:
    import sys

    badge = "--no-badge" not in sys.argv[1:]
    rhombi = build_rhombi()
    svg = render_svg(rhombi, view_rotation(rhombi), badge=badge)
    assets = Path(__file__).resolve().parent.parent / "assets"
    assets.mkdir(exist_ok=True)
    name = "icon.svg" if badge else "icon-nobadge.svg"
    (assets / name).write_text(svg, encoding="utf-8")
    if not badge:
        print(assets / name)
        return
    from PIL import Image

    for size, filename in ((1024, "icon.png"), (512, "icon-512.png"), (256, "icon-256.png")):
        image = Image.open(io.BytesIO(rasterize(svg, size)))
        image.save(assets / filename, optimize=True)
    print(assets / "icon.svg")


if __name__ == "__main__":
    main()
