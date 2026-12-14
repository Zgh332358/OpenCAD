"""
OpenCAD Studio 国标工程绘图基元库 (cad_helpers.py)
借鉴 text-to-cad 模块化思想，封装 100% 符合 GB/T 4458.4 与激光切割规范的确定性 2D 绘图积木，
自动注入 cad_run_ezdxf_script 命名空间，大幅减少大模型手写底层 ezdxf 代码出错率。
"""

from __future__ import annotations

import math
from typing import Tuple

import ezdxf
from ezdxf.enums import TextEntityAlignment


def init_gb_doc(version: str = "R2010") -> ezdxf.document.Drawing:
    """初始化符合 GB/T 标准的公制毫米 DXF 文档（原生 UTF-8 + TrueType 中文字体 + 标准 6 图层）。"""
    doc = ezdxf.new(version, setup=True)
    doc.header["$INSUNITS"] = 4      # 毫米 mm
    doc.header["$MEASUREMENT"] = 1   # 公制
    doc.header["$LTSCALE"] = 1.0

    # TrueType 中文字体（禁用 .shx，按平台自动匹配，彻底解决 ShareCAD 漂移与中文方框）
    import sys as _sys
    _cn_font = "PingFang.ttc" if _sys.platform == "darwin" else ("msyh.ttc" if _sys.platform == "win32" else "NotoSansCJK-Regular.ttc")
    if "CN_STYLE" not in doc.styles:
        doc.styles.add("CN_STYLE", font=_cn_font)

    # 标准 6 图层
    layers = [
        ("CUT", 1, "CONTINUOUS", 35),      # 激光切割专用层（严禁混入文字）
        ("VISIBLE", 7, "CONTINUOUS", 50),  # 粗实线 0.50mm
        ("HIDDEN", 4, "DASHED", 25),       # 细虚线 0.25mm
        ("CENTER", 1, "CENTER", 18),       # 细点画线 0.18mm
        ("DIM", 3, "CONTINUOUS", 18),      # 尺寸标注 0.18mm
        ("TITLE", 7, "CONTINUOUS", 25),    # 图框与标题栏 0.25mm
        ("TEXT", 5, "CONTINUOUS", 25),     # 独立说明文字
    ]
    for name, color, ltype, lw in layers:
        if name not in doc.layers:
            doc.layers.add(name, color=color, linetype=ltype, lineweight=lw)
    return doc


def add_rounded_rect(msp, x0: float, y0: float, w: float, h: float, r: float = 0.0, layer: str = "CUT") -> None:
    """绘制严格闭合的带圆角 LWPOLYLINE（CAM 激光切割友好）。"""
    r = max(0.0, min(r, w / 2.0, h / 2.0))
    if r <= 1e-6:
        pts = [(x0, y0, 0.0), (x0 + w, y0, 0.0), (x0 + w, y0 + h, 0.0), (x0, y0 + h, 0.0)]
        msp.add_lwpolyline(pts, format="xyb", close=True, dxfattribs={"layer": layer})
        return
    bulge = math.tan(math.pi / 8.0)
    pts = [
        (x0 + r, y0, 0.0),
        (x0 + w - r, y0, bulge),
        (x0 + w, y0 + r, 0.0),
        (x0 + w, y0 + h - r, bulge),
        (x0 + w - r, y0 + h, 0.0),
        (x0 + r, y0 + h, bulge),
        (x0, y0 + h - r, 0.0),
        (x0, y0 + r, bulge),
    ]
    msp.add_lwpolyline(pts, format="xyb", close=True, dxfattribs={"layer": layer})


def add_slot(msp, cx: float, cy: float, width: float, center_dist: float, angle_deg: float = 0.0, layer: str = "CUT") -> None:
    """绘制严格闭合的腰型槽（长圆孔）LWPOLYLINE。"""
    r = width / 2.0
    half = center_dist / 2.0
    rad = math.radians(angle_deg)
    ca, sa = math.cos(rad), math.sin(rad)

    def rot(px: float, py: float) -> Tuple[float, float]:
        return (cx + px * ca - py * sa, cy + px * sa + py * ca)

    p1 = rot(-half, -r)
    p2 = rot(half, -r)
    p3 = rot(half, r)
    p4 = rot(-half, r)
    pts = [
        (p1[0], p1[1], 0.0),
        (p2[0], p2[1], 1.0),   # 180° 半圆弧 bulge = 1.0
        (p3[0], p3[1], 0.0),
        (p4[0], p4[1], 1.0),
    ]
    msp.add_lwpolyline(pts, format="xyb", close=True, dxfattribs={"layer": layer})


def add_center_cross(msp, cx: float, cy: float, radius: float, extend: float = 3.0, layer: str = "CENTER") -> None:
    """绘制标准圆孔十字中心线。"""
    span = radius + extend
    msp.add_line((cx - span, cy), (cx + span, cy), dxfattribs={"layer": layer})
    msp.add_line((cx, cy - span), (cx, cy + span), dxfattribs={"layer": layer})


def add_gb_dim_h(msp, p1: Tuple[float, float], p2: Tuple[float, float], dim_y: float, layer: str = "DIM", txt_h: float = 3.5) -> None:
    """添加标准水平原生 DIMENSION（dimlfac=1.0，自动 render）。"""
    mid_x = (p1[0] + p2[0]) / 2.0
    dim = msp.add_linear_dim(
        base=(mid_x, dim_y),
        p1=p1,
        p2=p2,
        dimstyle="EZDXF",
        override={"dimlfac": 1.0, "dimtxt": txt_h, "dimasz": 2.6, "dimclrd": 3, "dimclre": 3, "dimclrt": 3, "dimdec": 1},
        dxfattribs={"layer": layer},
    )
    dim.render()


def add_gb_dim_v(msp, p1: Tuple[float, float], p2: Tuple[float, float], dim_x: float, layer: str = "DIM", txt_h: float = 3.5) -> None:
    """添加标准竖直原生 DIMENSION（dimlfac=1.0，自动 render）。"""
    mid_y = (p1[1] + p2[1]) / 2.0
    dim = msp.add_linear_dim(
        base=(dim_x, mid_y),
        p1=p1,
        p2=p2,
        angle=90,
        dimstyle="EZDXF",
        override={"dimlfac": 1.0, "dimtxt": txt_h, "dimasz": 2.6, "dimclrd": 3, "dimclre": 3, "dimclrt": 3, "dimdec": 1},
        dxfattribs={"layer": layer},
    )
    dim.render()


def add_gb_leader(
    msp,
    center: Tuple[float, float],
    radius: float,
    angle_deg: float,
    text: str,
    radial_ext: float = 16.0,
    landing_len: float = 24.0,
    layer: str = "DIM",
    txt_h: float = 3.2,
) -> None:
    """
    严格符合 GB/T 4458.4 的圆/圆弧引线标注：
    - 斜段沿 angle_deg 径向指向圆心（必过圆心）
    - 引出轮廓外自动折成水平基准平台（Landing）
    - 文字端正写在水平平台正上方，TrueType 字体零漂移
    """
    rad = math.radians(angle_deg)
    ux, uy = math.cos(rad), math.sin(rad)
    # 箭头落点在圆周上
    x0 = center[0] + radius * ux
    y0 = center[1] + radius * uy
    # 折点在圆外 radial_ext 处
    x1 = center[0] + (radius + radial_ext) * ux
    y1 = center[1] + (radius + radial_ext) * uy
    # 水平平台方向：向右（若 ux>=0）或向左（若 ux<0）
    sign = 1.0 if ux >= 0 else -1.0
    x2 = x1 + sign * landing_len
    y2 = y1

    msp.add_line((x0, y0), (x1, y1), dxfattribs={"layer": layer})
    msp.add_line((x1, y1), (x2, y2), dxfattribs={"layer": layer})

    # 实心感双线箭头指向 (x0, y0)
    a_len, a_w = 2.8, 0.85
    px, py = -uy, ux
    msp.add_line((x0, y0), (x0 + ux * a_len + px * a_w, y0 + uy * a_len + py * a_w), dxfattribs={"layer": layer})
    msp.add_line((x0, y0), (x0 + ux * a_len - px * a_w, y0 + uy * a_len - py * a_w), dxfattribs={"layer": layer})

    # 文字写在水平平台正上方居中
    mid_x = (x1 + x2) / 2.0
    t = msp.add_text(text, height=txt_h, dxfattribs={"layer": layer, "style": "CN_STYLE"})
    t.set_placement((mid_x, y1 + 1.4), align=TextEntityAlignment.BOTTOM_CENTER)


def add_gb_a3_frame(
    doc: ezdxf.document.Drawing,
    title: str = "机械零件工程图",
    material: str = "45号钢",
    scale: str = "1:1",
    drawing_no: str = "OC-001",
    date_str: str = "2026-12",
) -> None:
    """绘制标准 GB/T A3 横幅图框（420x297）+ TrueType 绝对居中标题栏 + 第一角画法符号。"""
    msp = doc.modelspace()
    # 外框 420x297 与内图框 (装订边左留 25mm，其余 10mm)
    add_rounded_rect(msp, 0.0, 0.0, 420.0, 297.0, 0.0, layer="TITLE")
    add_rounded_rect(msp, 25.0, 10.0, 385.0, 277.0, 0.0, layer="VISIBLE")

    # 右下角国标简化标题栏 (140x36: x 270..410, y 10..46)
    x1, y1, x2, y2 = 270.0, 10.0, 410.0, 46.0
    add_rounded_rect(msp, x1, y1, x2 - x1, y2 - y1, 0.0, layer="VISIBLE")
    msp.add_line((x1, 22.0), (x2, 22.0), dxfattribs={"layer": "TITLE"})
    msp.add_line((x1, 34.0), (x2, 34.0), dxfattribs={"layer": "TITLE"})
    msp.add_line((345.0, 10.0), (345.0, 46.0), dxfattribs={"layer": "TITLE"})
    msp.add_line((378.0, 10.0), (378.0, 34.0), dxfattribs={"layer": "TITLE"})

    def _cell_text(txt: str, cx: float, cy: float, h: float = 3.2) -> None:
        t = msp.add_text(txt, height=h, dxfattribs={"layer": "TITLE", "style": "CN_STYLE"})
        t.set_placement((cx, cy), align=TextEntityAlignment.MIDDLE_CENTER)

    _cell_text(title, 307.5, 40.0, 4.0)
    _cell_text(f"材料: {material}", 307.5, 28.0, 3.0)
    _cell_text(f"图号: {drawing_no}  单位: mm", 307.5, 16.0, 2.8)
    _cell_text(f"比例 {scale}", 377.5, 40.0, 3.2)
    _cell_text("第一角画法", 361.5, 28.0, 2.8)
    _cell_text("图幅 A3", 394.0, 28.0, 2.8)
    _cell_text("OpenCAD", 361.5, 16.0, 2.8)
    _cell_text(date_str, 394.0, 16.0, 2.8)
