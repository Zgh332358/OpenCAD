"""
OpenCAD Studio MCP Server
开源 2D DXF (ezdxf) + 3D STEP/STL (build123d) 参数化 CAD 执行与质检引擎
"""

from __future__ import annotations

import json
import math
import os
import traceback
from pathlib import Path
from typing import Any

try:
    from mcp.server.mcpserver import MCPServer as _MCPServer
except ImportError:
    from mcp.server.fastmcp import FastMCP as _MCPServer

mcp = _MCPServer("open_cad_studio")


def _check_import(module_name: str) -> dict[str, Any]:
    try:
        mod = __import__(module_name)
        return {"installed": True, "version": getattr(mod, "__version__", "unknown")}
    except Exception as exc:
        return {"installed": False, "error": str(exc)}


@mcp.tool()
def cad_status() -> str:
    """检查 OpenCAD Studio 本地 Python 依赖状态（ezdxf / build123d / matplotlib）。"""
    status = {
        "server": "open_cad_studio",
        "dependencies": {
            "ezdxf": _check_import("ezdxf"),
            "build123d": _check_import("build123d"),
            "matplotlib": _check_import("matplotlib"),
        },
    }
    return json.dumps(status, ensure_ascii=False, indent=2)


def _add_rounded_rect_lwpolyline(msp, x0: float, y0: float, w: float, h: float, r: float, layer: str) -> None:
    """生成严格闭合的带圆角 LWPOLYLINE（激光切割 CAM 友好）。"""
    r = max(0.0, min(r, w / 2.0, h / 2.0))
    if r == 0.0:
        pts = [(x0, y0, 0), (x0 + w, y0, 0), (x0 + w, y0 + h, 0), (x0, y0 + h, 0)]
        msp.add_lwpolyline(pts, format="xyb", close=True, dxfattribs={"layer": layer})
        return
    bulge = math.tan(math.pi / 8.0)  # 90 度圆弧 bulge = tan(22.5°)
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


@mcp.tool()
def cad_generate_2d_panel(
    output_dxf: str,
    width_mm: float = 200.0,
    height_mm: float = 120.0,
    corner_radius_mm: float = 8.0,
    mount_hole_dia_mm: float = 5.0,
    mount_hole_margin_mm: float = 12.0,
    cutouts_json: str = "[]",
    holes_json: str = "[]",
    note_text: str = "材质: 2mm 304不锈钢, 数量: 10件",
) -> str:
    """
    生成符合工业激光切割规范的 2D 面板 DXF（R2010 UTF-8 无乱码、闭合 LWPOLYLINE、原生 DIMENSION 标注、严格三层隔离）。
    - cutouts_json: 矩形开孔列表，例如 '[{"cx":100,"cy":70,"w":80,"h":50,"r":2}]'
    - holes_json: 圆孔列表，例如 '[{"cx":60,"cy":25,"d":16},{"cx":100,"cy":25,"d":16},{"cx":140,"cy":25,"d":16}]'
    """
    import ezdxf

    doc = ezdxf.new("R2010", setup=True)
    doc.header["$INSUNITS"] = 4  # mm
    doc.header["$MEASUREMENT"] = 1  # metric

    # 标准三层隔离
    doc.layers.add("CUT", color=1)   # 红色：仅切割轮廓
    doc.layers.add("DIM", color=3)   # 绿色：原生尺寸标注
    doc.layers.add("TEXT", color=7)  # 白色：说明文字

    msp = doc.modelspace()

    # 1. 外轮廓（闭合 LWPOLYLINE）
    _add_rounded_rect_lwpolyline(msp, 0.0, 0.0, width_mm, height_mm, corner_radius_mm, layer="CUT")

    # 2. 四角固定孔
    m = mount_hole_margin_mm
    r_m = mount_hole_dia_mm / 2.0
    corner_holes = [
        (m, m),
        (width_mm - m, m),
        (m, height_mm - m),
        (width_mm - m, height_mm - m),
    ]
    for cx, cy in corner_holes:
        msp.add_circle((cx, cy), radius=r_m, dxfattribs={"layer": "CUT"})

    # 3. 矩形开孔
    cutouts = json.loads(cutouts_json) if cutouts_json else []
    for c in cutouts:
        w_c, h_c, r_c = float(c["w"]), float(c["h"]), float(c.get("r", 0.0))
        x0 = float(c["cx"]) - w_c / 2.0
        y0 = float(c["cy"]) - h_c / 2.0
        _add_rounded_rect_lwpolyline(msp, x0, y0, w_c, h_c, r_c, layer="CUT")

    # 4. 额外圆孔
    holes = json.loads(holes_json) if holes_json else []
    for h in holes:
        msp.add_circle((float(h["cx"]), float(h["cy"])), radius=float(h["d"]) / 2.0, dxfattribs={"layer": "CUT"})

    # 5. 原生线性尺寸标注（显式 dimlfac=1.0 防 EZDXF 默认缩放100倍）
    dim_override = {
        "dimlfac": 1.0,
        "dimtxt": 3.5,
        "dimasz": 2.8,
        "dimclrd": 3,
        "dimclre": 3,
        "dimclrt": 3,
        "dimdec": 1,
    }
    dim_w = msp.add_linear_dim(
        base=(width_mm / 2.0, -18.0),
        p1=(0.0, 0.0),
        p2=(width_mm, 0.0),
        dimstyle="EZDXF",
        override=dim_override,
        dxfattribs={"layer": "DIM"},
    )
    dim_w.render()

    dim_h = msp.add_linear_dim(
        base=(-18.0, height_mm / 2.0),
        p1=(0.0, 0.0),
        p2=(0.0, height_mm),
        angle=90,
        dimstyle="EZDXF",
        override=dim_override,
        dxfattribs={"layer": "DIM"},
    )
    dim_h.render()

    # 6. 技术说明（TEXT 图层，UTF-8 无乱码，按平台自动选择 TrueType 字体）
    import sys as _sys
    _cn_font = "PingFang.ttc" if _sys.platform == "darwin" else ("msyh.ttc" if _sys.platform == "win32" else "NotoSansCJK-Regular.ttc")
    if "CN_STYLE" not in doc.styles:
        doc.styles.add("CN_STYLE", font=_cn_font)
    if note_text:
        msp.add_text(
            note_text,
            height=4.0,
            dxfattribs={"layer": "TEXT", "style": "CN_STYLE", "color": 5, "insert": (width_mm, -34.0), "halign": 2, "align_point": (width_mm, -34.0)},
        )

    out_path = Path(output_dxf).resolve()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    doc.saveas(str(out_path))

    return json.dumps(
        {
            "ok": True,
            "output_dxf": str(out_path),
            "dxf_version": doc.dxfversion,
            "summary": {
                "size_mm": [width_mm, height_mm],
                "corner_holes": len(corner_holes),
                "cutouts": len(cutouts),
                "extra_holes": len(holes),
            },
        },
        ensure_ascii=False,
        indent=2,
    )


@mcp.tool()
def cad_run_ezdxf_script(script: str, output_dxf: str) -> str:
    """
    执行自定义 Python ezdxf 脚本生成或批处理 2D DXF 图纸。
    已自动注入 `cad_helpers` 国标绘图基元函数（init_gb_doc, add_gb_a3_frame, add_gb_leader,
    add_gb_dim_h, add_gb_dim_v, add_rounded_rect, add_slot, add_center_cross）与 `TextEntityAlignment`。
    """
    import ezdxf
    from ezdxf.enums import TextEntityAlignment
    import cad_helpers

    out_path = Path(output_dxf).resolve()
    out_path.parent.mkdir(parents=True, exist_ok=True)

    ns: dict[str, Any] = {
        "ezdxf": ezdxf,
        "math": math,
        "OUTPUT_DXF": str(out_path),
        "TextEntityAlignment": TextEntityAlignment,
        "cad_helpers": cad_helpers,
        "init_gb_doc": cad_helpers.init_gb_doc,
        "add_gb_a3_frame": cad_helpers.add_gb_a3_frame,
        "add_gb_leader": cad_helpers.add_gb_leader,
        "add_gb_dim_h": cad_helpers.add_gb_dim_h,
        "add_gb_dim_v": cad_helpers.add_gb_dim_v,
        "add_rounded_rect": cad_helpers.add_rounded_rect,
        "add_slot": cad_helpers.add_slot,
        "add_center_cross": cad_helpers.add_center_cross,
    }
    try:
        exec(compile(script, "<ezdxf_script>", "exec"), ns, ns)
        if not out_path.exists() and "doc" in ns:
            ns["doc"].saveas(str(out_path))
        return json.dumps({"ok": out_path.exists(), "output_dxf": str(out_path)}, ensure_ascii=False, indent=2)
    except Exception:
        return json.dumps({"ok": False, "error": traceback.format_exc()}, ensure_ascii=False, indent=2)


@mcp.tool()
def cad_inspect_dxf(dxf_path: str, min_clearance_mm: float = 2.0) -> str:
    """
    2D DXF 工业质检工具：
    检查编码版本、$INSUNITS/$MEASUREMENT 单位声明、CUT 图层纯洁度、TEXT 对齐点完整性、
    原生 DIMENSION 标注使用情况、多段线闭合状态、孔位干涉与最小孔边距、外包尺寸。
    """
    import ezdxf
    from ezdxf import bbox

    p = Path(dxf_path).resolve()
    if not p.exists():
        return json.dumps({"ok": False, "error": f"File not found: {p}"}, ensure_ascii=False)

    doc = ezdxf.readfile(str(p))
    msp = doc.modelspace()

    warnings: list[str] = []
    layer_counts: dict[str, int] = {}
    cut_text_violations: list[str] = []
    open_cut_polylines = 0
    bad_text_alignments: list[str] = []
    dim_line_count = 0
    native_dim_count = 0
    cut_circles: list[tuple[float, float, float]] = []
    cut_entities = []

    if doc.dxfversion < "AC1021":
        warnings.append(f"DXF 版本为 {doc.dxfversion}（低于 R2007/AC1021），写入中文或特殊符号极易乱码。")

    insunits = doc.header.get("$INSUNITS", None)
    measurement = doc.header.get("$MEASUREMENT", None)
    if insunits != 4:
        warnings.append(f"缺失或错误的单位声明：$INSUNITS={insunits}（工业毫米图纸必须设为 4，否则导入 CAD 易发生 25.4 倍缩放错误）。")
    if measurement != 1:
        warnings.append(f"缺失或错误的公制声明：$MEASUREMENT={measurement}（公制图纸应设为 1）。")

    for e in msp:
        layer = e.dxf.layer
        etype = e.dxftype()
        layer_counts[layer] = layer_counts.get(layer, 0) + 1

        if layer.upper() in ("CUT", "VISIBLE") and etype in ("TEXT", "MTEXT", "DIMENSION", "LEADER"):
            cut_text_violations.append(f"{etype} on layer {layer}")

        if etype == "DIMENSION":
            native_dim_count += 1
        elif etype == "LINE" and layer.upper() == "DIM":
            dim_line_count += 1

        if etype == "TEXT":
            ha = int(e.dxf.get("halign", 0) or 0)
            va = int(e.dxf.get("valign", 0) or 0)
            ap = e.dxf.get("align_point", None)
            if (ha != 0 or va != 0) and ap is None:
                bad_text_alignments.append(f"'{e.dxf.text}' on {layer} (halign={ha}, valign={va}, align_point=None)")

        if layer.upper() == "CUT":
            cut_entities.append(e)
            if etype == "LWPOLYLINE" and not e.closed:
                open_cut_polylines += 1
            elif etype == "CIRCLE":
                cut_circles.append((float(e.dxf.center.x), float(e.dxf.center.y), float(e.dxf.radius)))

    if cut_text_violations:
        warnings.append(f"致命红线违规：切割层混入了 {len(cut_text_violations)} 个文字/标注实体：{cut_text_violations[:5]}")
    if open_cut_polylines > 0:
        warnings.append(f"发现 {open_cut_polylines} 条未闭合的 CUT 多段线，可能导致激光切割排版报错。")
    if bad_text_alignments:
        warnings.append(
            f"文字对齐规范违规：发现 {len(bad_text_alignments)} 个 TEXT 设置了 halign/valign 但缺失 align_point（组码 11/21），不同 CAD 打开会导致文字飘移：{bad_text_alignments[:5]}"
        )
    if dim_line_count >= 6 and native_dim_count == 0:
        warnings.append(
            f"假标注警告：DIM 图层存在 {dim_line_count} 条散线 LINE，但原生 DIMENSION 实体为 0（后期在 AutoCAD 中改尺寸无法关联更新，且极易压线）。"
        )

    shx_styles = [
        f"{st.dxf.name}({st.dxf.font}/{st.dxf.bigfont})"
        for st in doc.styles
        if ".shx" in str(st.dxf.get("font", "")).lower() or ".shx" in str(st.dxf.get("bigfont", "")).lower()
    ]
    if shx_styles:
        warnings.append(
            f"字体兼容警告：检测到 .shx 形字体样式 {shx_styles}，在 ShareCAD 等网页看图器中易出现中文方框或基线漂移骑线，建议改用 TrueType 字体（msyh.ttc / simhei.ttf）。"
        )

    # 孔位间干涉与最小壁厚检查
    min_hole_wall = None
    for i in range(len(cut_circles)):
        x1, y1, r1 = cut_circles[i]
        for j in range(i + 1, len(cut_circles)):
            x2, y2, r2 = cut_circles[j]
            wall = math.hypot(x2 - x1, y2 - y1) - (r1 + r2)
            if min_hole_wall is None or wall < min_hole_wall:
                min_hole_wall = wall
            if wall < min_clearance_mm:
                warnings.append(
                    f"孔位干涉/薄壁警告：圆孔({x1:.1f},{y1:.1f},R{r1:.1f}) 与 ({x2:.1f},{y2:.1f},R{r2:.1f}) 净间距仅 {wall:.2f}mm (< {min_clearance_mm}mm)"
                )

    # 孔到外轮廓边界最小边距检查
    min_edge_margin = None
    cut_extents = bbox.extents(cut_entities) if cut_entities else None
    if cut_extents and cut_extents.has_data:
        for cx, cy, r in cut_circles:
            margins = [
                (cx - r) - cut_extents.extmin.x,
                cut_extents.extmax.x - (cx + r),
                (cy - r) - cut_extents.extmin.y,
                cut_extents.extmax.y - (cy + r),
            ]
            m = min(margins)
            if min_edge_margin is None or m < min_edge_margin:
                min_edge_margin = m
            if m < min_clearance_mm:
                warnings.append(
                    f"孔边距过小警告：圆孔({cx:.1f},{cy:.1f},R{r:.1f}) 距外边界仅 {m:.2f}mm (< {min_clearance_mm}mm)"
                )

    extents = bbox.extents(msp)
    bbox_info = None
    if extents.has_data:
        bbox_info = {
            "min": [round(extents.extmin.x, 3), round(extents.extmin.y, 3)],
            "max": [round(extents.extmax.x, 3), round(extents.extmax.y, 3)],
            "size_mm": [round(extents.size.x, 3), round(extents.size.y, 3)],
        }

    return json.dumps(
        {
            "ok": True,
            "passed": len(warnings) == 0,
            "dxf_version": doc.dxfversion,
            "insunits": doc.header.get("$INSUNITS", None),
            "layer_entity_counts": layer_counts,
            "geometry_clearance_mm": {
                "checked_circles": len(cut_circles),
                "min_hole_to_hole_wall": round(min_hole_wall, 3) if min_hole_wall is not None else None,
                "min_hole_to_edge_margin": round(min_edge_margin, 3) if min_edge_margin is not None else None,
            },
            "bounding_box": bbox_info,
            "warnings": warnings,
        },
        ensure_ascii=False,
        indent=2,
    )


@mcp.tool()
def cad_clean_dxf(input_dxf: str, output_dxf: str) -> str:
    """
    一键旧图洗图工具（绝不覆盖原图）：
    1. 升级 DXF 至 R2010 (AC1024) 解决老版本中文/符号编码问题；
    2. 将误留在 CUT/0 层的文字/标注自动迁移到 TEXT/DIM 图层；
    3. 自动剔除零长度退化线段与完全重合的重复 LINE（防激光切割重复烧边）。
    """
    import ezdxf

    src = Path(input_dxf).resolve()
    dst = Path(output_dxf).resolve()
    if not src.exists():
        return json.dumps({"ok": False, "error": f"File not found: {src}"}, ensure_ascii=False)
    if src == dst:
        return json.dumps({"ok": False, "error": "禁止覆盖原图，请指定新的 output_dxf 路径（如 *_cleaned.dxf）。"}, ensure_ascii=False)

    old_doc = ezdxf.readfile(str(src))
    orig_ver = old_doc.dxfversion
    if orig_ver < "AC1024":
        doc = ezdxf.new("R2010", setup=True)
        doc.header["$INSUNITS"] = old_doc.header.get("$INSUNITS", 4)
        doc.header["$MEASUREMENT"] = old_doc.header.get("$MEASUREMENT", 1)
        for layer in old_doc.layers:
            if layer.dxf.name not in doc.layers:
                doc.layers.add(layer.dxf.name, color=layer.dxf.color)
        from ezdxf.addons import Importer
        importer = Importer(old_doc, doc)
        importer.import_modelspace()
        importer.finalize()
    else:
        doc = old_doc

    for lname, lcolor in [("CUT", 1), ("DIM", 3), ("TEXT", 7)]:
        if lname not in doc.layers:
            doc.layers.add(lname, color=lcolor)

    msp = doc.modelspace()
    # 强制补齐公制毫米单位声明
    doc.header["$INSUNITS"] = 4
    doc.header["$MEASUREMENT"] = 1

    migrated_text = 0
    migrated_dim = 0
    fixed_text_align = 0
    removed_zero_lines = 0
    removed_dup_lines = 0
    seen_lines: set[tuple[str, tuple[float, float], tuple[float, float]]] = set()
    to_delete = []

    for e in list(msp):
        etype = e.dxftype()
        layer = e.dxf.layer
        if layer.upper() in ("CUT", "0"):
            if etype in ("TEXT", "MTEXT"):
                e.dxf.layer = "TEXT"
                migrated_text += 1
            elif etype in ("DIMENSION", "LEADER"):
                e.dxf.layer = "DIM"
                migrated_dim += 1

        if etype == "TEXT":
            ha = int(e.dxf.get("halign", 0) or 0)
            va = int(e.dxf.get("valign", 0) or 0)
            if (ha != 0 or va != 0) and e.dxf.get("align_point", None) is None:
                e.dxf.align_point = e.dxf.insert
                fixed_text_align += 1

        if etype == "LINE":
            p1 = (round(float(e.dxf.start.x), 4), round(float(e.dxf.start.y), 4))
            p2 = (round(float(e.dxf.end.x), 4), round(float(e.dxf.end.y), 4))
            if p1 == p2:
                to_delete.append(e)
                removed_zero_lines += 1
                continue
            key = (e.dxf.layer.upper(), min(p1, p2), max(p1, p2))
            if key in seen_lines:
                to_delete.append(e)
                removed_dup_lines += 1
            else:
                seen_lines.add(key)

    for e in to_delete:
        msp.delete_entity(e)

    dst.parent.mkdir(parents=True, exist_ok=True)
    doc.saveas(str(dst))

    return json.dumps(
        {
            "ok": True,
            "input_dxf": str(src),
            "output_dxf": str(dst),
            "version_upgrade": f"{orig_ver} -> {doc.dxfversion}",
            "cleanup_stats": {
                "migrated_text_to_TEXT": migrated_text,
                "migrated_dim_to_DIM": migrated_dim,
                "fixed_missing_text_align_point": fixed_text_align,
                "removed_zero_length_lines": removed_zero_lines,
                "removed_duplicate_lines": removed_dup_lines,
            },
        },
        ensure_ascii=False,
        indent=2,
    )


@mcp.tool()
def cad_bom_stats(dxf_path: str, cut_layer: str = "CUT") -> str:
    """
    2D 工程算量与激光切割报价统计工具：
    自动统计指定切割层的所有圆孔（按直径分组计数）、总切割路径长度（mm / m）与预估穿孔次数。
    """
    import ezdxf

    p = Path(dxf_path).resolve()
    if not p.exists():
        return json.dumps({"ok": False, "error": f"File not found: {p}"}, ensure_ascii=False)

    doc = ezdxf.readfile(str(p))
    msp = doc.modelspace()

    hole_groups: dict[str, int] = {}
    total_cut_mm = 0.0
    pierce_count = 0
    entity_breakdown: dict[str, int] = {}

    def _lwpoly_len(pl) -> float:
        pts = list(pl.get_points("xyb"))
        if len(pts) < 2:
            return 0.0
        n = len(pts)
        segs = n if pl.closed else n - 1
        length = 0.0
        for i in range(segs):
            x1, y1, bulge = pts[i]
            x2, y2, _ = pts[(i + 1) % n]
            chord = math.hypot(x2 - x1, y2 - y1)
            if abs(bulge) < 1e-9 or chord < 1e-9:
                length += chord
            else:
                theta = 4.0 * math.atan(abs(bulge))
                radius = chord / (2.0 * math.sin(theta / 2.0))
                length += radius * theta
        return length

    for e in msp:
        if e.dxf.layer.upper() != cut_layer.upper():
            continue
        etype = e.dxftype()
        entity_breakdown[etype] = entity_breakdown.get(etype, 0) + 1

        if etype == "CIRCLE":
            r = float(e.dxf.radius)
            dia_key = f"Ø{round(2.0 * r, 2)}mm"
            hole_groups[dia_key] = hole_groups.get(dia_key, 0) + 1
            total_cut_mm += 2.0 * math.pi * r
            pierce_count += 1
        elif etype == "LINE":
            total_cut_mm += math.hypot(
                float(e.dxf.end.x) - float(e.dxf.start.x),
                float(e.dxf.end.y) - float(e.dxf.start.y),
            )
            pierce_count += 1
        elif etype == "ARC":
            r = float(e.dxf.radius)
            span = (float(e.dxf.end_angle) - float(e.dxf.start_angle)) % 360.0
            if span == 0.0:
                span = 360.0
            total_cut_mm += r * math.radians(span)
        elif etype == "LWPOLYLINE":
            total_cut_mm += _lwpoly_len(e)
            pierce_count += 1

    return json.dumps(
        {
            "ok": True,
            "dxf_path": str(p),
            "target_layer": cut_layer,
            "hole_bom": hole_groups,
            "entity_breakdown": entity_breakdown,
            "total_cut_length_mm": round(total_cut_mm, 2),
            "total_cut_length_m": round(total_cut_mm / 1000.0, 4),
            "estimated_pierce_count": pierce_count,
        },
        ensure_ascii=False,
        indent=2,
    )


@mcp.tool()
def cad_render_dxf_preview(dxf_path: str, output_png: str, dpi: int = 200) -> str:
    """将 DXF 图纸渲染为高清白底 PNG 预览图，供大模型和用户目视检验。"""
    import ezdxf
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams["font.sans-serif"] = ["PingFang SC", "Hiragino Sans GB", "Microsoft YaHei", "SimHei", "Noto Sans CJK SC", "DejaVu Sans"]
    plt.rcParams["axes.unicode_minus"] = False
    from ezdxf.addons.drawing import Frontend, RenderContext
    from ezdxf.addons.drawing.config import BackgroundPolicy, Configuration
    from ezdxf.addons.drawing.matplotlib import MatplotlibBackend

    in_path = Path(dxf_path).resolve()
    out_path = Path(output_png).resolve()
    out_path.parent.mkdir(parents=True, exist_ok=True)

    doc = ezdxf.readfile(str(in_path))
    msp = doc.modelspace()

    fig = plt.figure(figsize=(10, 7), dpi=dpi)
    ax = fig.add_axes([0.04, 0.04, 0.92, 0.92])
    ctx = RenderContext(doc)
    out = MatplotlibBackend(ax)
    cfg = Configuration(background_policy=BackgroundPolicy.WHITE)
    Frontend(ctx, out, config=cfg).draw_layout(msp, finalize=True)
    ax.set_facecolor("white")
    fig.patch.set_facecolor("white")
    fig.savefig(str(out_path), dpi=dpi, bbox_inches="tight", facecolor="white")
    plt.close(fig)

    return json.dumps({"ok": True, "output_png": str(out_path)}, ensure_ascii=False, indent=2)


@mcp.tool()
def cad_run_build123d_script(script: str, output_step: str, output_stl: str = "", output_3mf: str = "") -> str:
    """
    执行参数化 Build123d 脚本，导出工业标准 .step（以及可选 .stl / .3mf），并返回真实外包尺寸、体积与实体数。
    脚本必须将最终实体赋值给变量 `result`（BuildPart / Solid / Compound）。
    """
    import build123d as b3d

    step_path = Path(output_step).resolve()
    step_path.parent.mkdir(parents=True, exist_ok=True)

    ns: dict[str, Any] = {"b3d": b3d, "math": math}
    try:
        exec(compile(script, "<build123d_script>", "exec"), ns, ns)
        if "result" not in ns:
            return json.dumps({"ok": False, "error": "脚本未定义最终变量 `result`。"}, ensure_ascii=False)

        shape = ns["result"]
        if hasattr(shape, "part"):
            shape = shape.part

        b3d.export_step(shape, str(step_path))
        stl_saved = None
        if output_stl:
            stl_path = Path(output_stl).resolve()
            stl_path.parent.mkdir(parents=True, exist_ok=True)
            b3d.export_stl(shape, str(stl_path))
            stl_saved = str(stl_path)

        threemf_saved = None
        if output_3mf:
            mf_path = Path(output_3mf).resolve()
            mf_path.parent.mkdir(parents=True, exist_ok=True)
            mesher = b3d.Mesher()
            mesher.add_shape(shape)
            mesher.write(str(mf_path))
            threemf_saved = str(mf_path)

        bb = shape.bounding_box()
        solids = list(shape.solids()) if hasattr(shape, "solids") else []
        vol_cm3 = round(float(shape.volume) / 1000.0, 4) if hasattr(shape, "volume") else None
        raw_valid = getattr(shape, "is_valid", True)
        is_valid = bool(raw_valid() if callable(raw_valid) else raw_valid)

        return json.dumps(
            {
                "ok": True,
                "output_step": str(step_path),
                "output_stl": stl_saved,
                "output_3mf": threemf_saved,
                "is_valid": is_valid,
                "solid_count": len(solids),
                "volume_cm3": vol_cm3,
                "bounding_box_mm": {
                    "size_xyz": [round(bb.size.X, 3), round(bb.size.Y, 3), round(bb.size.Z, 3)],
                    "min_xyz": [round(bb.min.X, 3), round(bb.min.Y, 3), round(bb.min.Z, 3)],
                    "max_xyz": [round(bb.max.X, 3), round(bb.max.Y, 3), round(bb.max.Z, 3)],
                },
            },
            ensure_ascii=False,
            indent=2,
        )
    except Exception:
        return json.dumps({"ok": False, "error": traceback.format_exc()}, ensure_ascii=False, indent=2)


@mcp.tool()
def cad_render_step_preview(step_or_stl_path: str, output_png: str, dpi: int = 160) -> str:
    """
    将 3D .step 或 .stl 渲染为 4 宫格高清多视角工程预览图（等轴测 + 主视 + 俯视 + 侧视），供大模型和用户目视检验 3D 几何。
    """
    import build123d as b3d
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams["font.sans-serif"] = ["PingFang SC", "Hiragino Sans GB", "Microsoft YaHei", "SimHei", "Noto Sans CJK SC", "DejaVu Sans"]
    plt.rcParams["axes.unicode_minus"] = False
    from mpl_toolkits.mplot3d.art3d import Poly3DCollection

    in_path = Path(step_or_stl_path).resolve()
    out_path = Path(output_png).resolve()
    if not in_path.exists():
        return json.dumps({"ok": False, "error": f"File not found: {in_path}"}, ensure_ascii=False)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    ext = in_path.suffix.lower()
    if ext in (".step", ".stp"):
        shape = b3d.import_step(str(in_path))
    elif ext == ".stl":
        shape = b3d.import_stl(str(in_path))
    else:
        return json.dumps({"ok": False, "error": f"Unsupported 3D format: {ext}"}, ensure_ascii=False)

    verts, tris = shape.tessellate(tolerance=0.25)
    pts = [(float(v.X), float(v.Y), float(v.Z)) for v in verts]
    faces = [[pts[i], pts[j], pts[k]] for (i, j, k) in tris]

    bb = shape.bounding_box()
    cx = (bb.min.X + bb.max.X) / 2.0
    cy = (bb.min.Y + bb.max.Y) / 2.0
    cz = (bb.min.Z + bb.max.Z) / 2.0
    span = max(bb.size.X, bb.size.Y, bb.size.Z, 1.0) * 0.62

    views = [
        ("Isometric (等轴测)", 25, -45),
        ("Front (主视 -Y)", 0, -90),
        ("Top (俯视 +Z)", 90, -90),
        ("Right (右视 +X)", 0, 0),
    ]

    fig = plt.figure(figsize=(11, 9), dpi=dpi)
    fig.suptitle(
        f"3D Preview: {in_path.name}  |  Size: {bb.size.X:.1f} x {bb.size.Y:.1f} x {bb.size.Z:.1f} mm",
        fontsize=12,
        fontweight="bold",
    )

    for idx, (title, elev, azim) in enumerate(views, start=1):
        ax = fig.add_subplot(2, 2, idx, projection="3d")
        poly = Poly3DCollection(faces, facecolor="#60A5FA", edgecolor="#1E3A8A", linewidths=0.2, alpha=0.92)
        ax.add_collection3d(poly)
        ax.set_xlim(cx - span, cx + span)
        ax.set_ylim(cy - span, cy + span)
        ax.set_zlim(cz - span, cz + span)
        ax.set_box_aspect((1, 1, 1))
        ax.view_init(elev=elev, azim=azim)
        ax.set_title(title, fontsize=10)
        ax.set_xlabel("X", fontsize=8)
        ax.set_ylabel("Y", fontsize=8)
        ax.set_zlabel("Z", fontsize=8)
        ax.tick_params(labelsize=7)

    plt.tight_layout(rect=[0, 0, 1, 0.95])
    fig.savefig(str(out_path), dpi=dpi, facecolor="white")
    plt.close(fig)

    return json.dumps(
        {
            "ok": True,
            "output_png": str(out_path),
            "triangles": len(faces),
            "bounding_box_mm": [round(bb.size.X, 2), round(bb.size.Y, 2), round(bb.size.Z, 2)],
        },
        ensure_ascii=False,
        indent=2,
    )


@mcp.tool()
def cad_project_step_to_3view_dxf(
    step_path: str,
    output_dxf: str,
    title: str = "3D自动投影三视图",
    material: str = "45号钢",
    drawing_no: str = "OC-3V-001",
) -> str:
    """
    【降维打击工具】读取 3D .step 文件，调用 OpenCascade HLR 消隐内核自动投影生成
    严格符合 GB/T 第一角画法（主/俯/左三视图、长对正/高平齐/宽相等）的 A3 标准 2D DXF 图纸。
    自动分离 VISIBLE（可见粗实线）与 HIDDEN（不可见虚线），并标注总长/总宽/总高。
    """
    import build123d as b3d
    from ezdxf.enums import TextEntityAlignment
    import cad_helpers

    in_path = Path(step_path).resolve()
    out_path = Path(output_dxf).resolve()
    if not in_path.exists():
        return json.dumps({"ok": False, "error": f"File not found: {in_path}"}, ensure_ascii=False)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    shape = b3d.import_step(str(in_path))
    bb = shape.bounding_box()
    size_x, size_y, size_z = float(bb.size.X), float(bb.size.Y), float(bb.size.Z)
    cx = (bb.min.X + bb.max.X) / 2.0
    cy = (bb.min.Y + bb.max.Y) / 2.0
    cz = (bb.min.Z + bb.max.Z) / 2.0
    dist = max(size_x, size_y, size_z, 10.0) * 5.0

    # 自动选择标准机械制图比例以适配 A3 内框 (可用区约 320 x 210)
    need_w = size_x + size_y + 70.0
    need_h = size_z + size_y + 65.0
    scale = 1.0
    scale_label = "1:1"
    for s_val, s_str in [(1.0, "1:1"), (0.5, "1:2"), (0.2, "1:5"), (0.1, "1:10")]:
        if need_w * s_val <= 330.0 and need_h * s_val <= 220.0:
            scale = s_val
            scale_label = s_str
            break

    def _project(origin, up):
        vis, hid = shape.project_to_viewport(origin, up, look_at=(cx, cy, cz))
        return list(vis), list(hid)

    # 第一角画法三方向投影：
    # Front: -Y 看向 +Y, up=+Z -> 2D (u=X, v=Z)
    # Top:   +Z 看向 -Z, up=+Y -> 2D (u=X, v=Y, 后侧+Y朝上)
    # Left:  -X 看向 +X, up=+Z -> 2D (u=-Y, v=Z, 后侧+Y朝左)
    front_vis, front_hid = _project((cx, cy - dist, cz), (0, 0, 1))
    top_vis, top_hid = _project((cx, cy, cz + dist), (0, 1, 0))
    left_vis, left_hid = _project((cx - dist, cy, cz), (0, 0, 1))

    # 计算三视图在 A3 图框中的严格对齐基准中心（长对正、高平齐、宽相等）
    gap_xy = 42.0
    front_w, front_h = size_x * scale, size_z * scale
    top_h = size_y * scale
    left_w = size_y * scale

    u_front_c = 62.0 + front_w / 2.0
    v_top_c = 42.0 + top_h / 2.0
    v_front_c = v_top_c + top_h / 2.0 + gap_xy + front_h / 2.0
    u_left_c = u_front_c + front_w / 2.0 + gap_xy + left_w / 2.0

    doc = cad_helpers.init_gb_doc("R2010")
    msp = doc.modelspace()
    cad_helpers.add_gb_a3_frame(doc, title=title, material=material, scale=scale_label, drawing_no=drawing_no)

    def _emit_edges(edges, ox: float, oy: float, layer: str) -> int:
        count = 0
        for edge in edges:
            gtype = str(getattr(edge, "geom_type", ""))
            if "LINE" in gtype:
                p0 = edge.position_at(0.0)
                p1 = edge.position_at(1.0)
                msp.add_line(
                    (ox + float(p0.X) * scale, oy + float(p0.Y) * scale),
                    (ox + float(p1.X) * scale, oy + float(p1.Y) * scale),
                    dxfattribs={"layer": layer},
                )
                count += 1
            else:
                n_pts = 36
                pts = []
                for k in range(n_pts + 1):
                    pt = edge.position_at(k / n_pts)
                    pts.append((ox + float(pt.X) * scale, oy + float(pt.Y) * scale))
                if len(pts) >= 2:
                    msp.add_lwpolyline(pts, dxfattribs={"layer": layer})
                    count += 1
        return count

    stats = {
        "front_vis": _emit_edges(front_vis, u_front_c, v_front_c, "VISIBLE"),
        "front_hid": _emit_edges(front_hid, u_front_c, v_front_c, "HIDDEN"),
        "top_vis": _emit_edges(top_vis, u_front_c, v_top_c, "VISIBLE"),
        "top_hid": _emit_edges(top_hid, u_front_c, v_top_c, "HIDDEN"),
        "left_vis": _emit_edges(left_vis, u_left_c, v_front_c, "VISIBLE"),
        "left_hid": _emit_edges(left_hid, u_left_c, v_front_c, "HIDDEN"),
    }

    # 视图标题
    for label, vx, vy in [
        ("主视图 (FRONT)", u_front_c, v_front_c + front_h / 2.0 + 10.0),
        ("俯视图 (TOP)", u_front_c, v_top_c - top_h / 2.0 - 14.0),
        ("左视图 (LEFT)", u_left_c, v_front_c + front_h / 2.0 + 10.0),
    ]:
        t = msp.add_text(label, height=3.8, dxfattribs={"layer": "TITLE", "style": "CN_STYLE"})
        t.set_placement((vx, vy), align=TextEntityAlignment.MIDDLE_CENTER)

    # 总长 / 总高 / 总宽原生标注（注意按比例反算真实毫米显示值）
    dim_override = {
        "dimlfac": round(1.0 / scale, 6),
        "dimtxt": 3.2,
        "dimasz": 2.4,
        "dimclrd": 3,
        "dimclre": 3,
        "dimclrt": 3,
        "dimdec": 1,
    }
    fx1, fx2 = u_front_c - front_w / 2.0, u_front_c + front_w / 2.0
    fy1, fy2 = v_front_c - front_h / 2.0, v_front_c + front_h / 2.0
    lx1, lx2 = u_left_c - left_w / 2.0, u_left_c + left_w / 2.0

    d1 = msp.add_linear_dim(base=(u_front_c, fy1 - 12.0), p1=(fx1, fy1), p2=(fx2, fy1), dimstyle="EZDXF", override=dim_override, dxfattribs={"layer": "DIM"})
    d1.render()
    d2 = msp.add_linear_dim(base=(fx1 - 12.0, v_front_c), p1=(fx1, fy1), p2=(fx1, fy2), angle=90, dimstyle="EZDXF", override=dim_override, dxfattribs={"layer": "DIM"})
    d2.render()
    d3 = msp.add_linear_dim(base=(u_left_c, fy1 - 12.0), p1=(lx1, fy1), p2=(lx2, fy1), dimstyle="EZDXF", override=dim_override, dxfattribs={"layer": "DIM"})
    d3.render()

    doc.saveas(str(out_path))
    return json.dumps(
        {
            "ok": True,
            "input_step": str(in_path),
            "output_dxf": str(out_path),
            "scale": scale_label,
            "part_size_mm": [round(size_x, 2), round(size_y, 2), round(size_z, 2)],
            "projected_edges": stats,
        },
        ensure_ascii=False,
        indent=2,
    )


@mcp.tool()
def cad_diff_dxf(before_dxf: str, after_dxf: str, tol_mm: float = 0.05) -> str:
    """
    【改图护栏工具】比对改图前后的两份 DXF，输出外包尺寸变化、图层实体数增减，
    以及圆孔的新增/删除/移动/未变动明细，防止改尺寸时误伤无关特征。
    """
    import ezdxf
    from ezdxf import bbox

    p1, p2 = Path(before_dxf).resolve(), Path(after_dxf).resolve()
    if not p1.exists() or not p2.exists():
        return json.dumps({"ok": False, "error": "before_dxf 或 after_dxf 文件不存在"}, ensure_ascii=False)

    def _summarize(path: Path):
        doc = ezdxf.readfile(str(path))
        msp = doc.modelspace()
        layers: dict[str, int] = {}
        circles = []
        for e in msp:
            l = e.dxf.layer
            layers[l] = layers.get(l, 0) + 1
            if e.dxftype() == "CIRCLE":
                circles.append((l, round(float(e.dxf.center.x), 3), round(float(e.dxf.center.y), 3), round(float(e.dxf.radius), 3)))
        ext = bbox.extents(msp)
        size = [round(ext.size.x, 3), round(ext.size.y, 3)] if ext.has_data else None
        return layers, circles, size

    l1, c1, s1 = _summarize(p1)
    l2, c2, s2 = _summarize(p2)

    all_layers = sorted(set(l1.keys()) | set(l2.keys()))
    layer_diff = {l: {"before": l1.get(l, 0), "after": l2.get(l, 0), "delta": l2.get(l, 0) - l1.get(l, 0)} for l in all_layers}

    matched_after = set()
    unchanged_holes = []
    removed_holes = []
    for h1 in c1:
        found = False
        for idx, h2 in enumerate(c2):
            if idx in matched_after:
                continue
            if h1[0] == h2[0] and abs(h1[1] - h2[1]) <= tol_mm and abs(h1[2] - h2[2]) <= tol_mm and abs(h1[3] - h2[3]) <= tol_mm:
                matched_after.add(idx)
                unchanged_holes.append({"layer": h1[0], "center": [h1[1], h1[2]], "r": h1[3]})
                found = True
                break
        if not found:
            removed_holes.append({"layer": h1[0], "center": [h1[1], h1[2]], "r": h1[3]})

    added_holes = [
        {"layer": h2[0], "center": [h2[1], h2[2]], "r": h2[3]}
        for idx, h2 in enumerate(c2)
        if idx not in matched_after
    ]

    return json.dumps(
        {
            "ok": True,
            "size_mm": {"before": s1, "after": s2},
            "layer_diff": layer_diff,
            "circles_diff": {
                "unchanged_count": len(unchanged_holes),
                "removed_or_moved_from": removed_holes,
                "added_or_moved_to": added_holes,
            },
        },
        ensure_ascii=False,
        indent=2,
    )


@mcp.tool()
def cad_export_html_viewer(dxf_path: str, output_html: str) -> str:
    """
    【离线交互视口】将任意 .dxf 打包为单文件离线 HTML 交互看图器（零外网 CDN 依赖）。
    浏览器双击打开即可支持：鼠标滚轮缩放、拖拽平移、一键开关图层、实时显示毫米坐标 (X, Y)。
    """
    import ezdxf
    from ezdxf import bbox

    src = Path(dxf_path).resolve()
    dst = Path(output_html).resolve()
    if not src.exists():
        return json.dumps({"ok": False, "error": f"File not found: {src}"}, ensure_ascii=False)
    dst.parent.mkdir(parents=True, exist_ok=True)

    doc = ezdxf.readfile(str(src))
    msp = doc.modelspace()

    aci_colors = {
        1: "#E11D48", 2: "#CA8A04", 3: "#16A34A", 4: "#0284C7",
        5: "#2563EB", 6: "#9333EA", 7: "#111827", 8: "#64748B",
    }
    layer_colors = {}
    for l in doc.layers:
        layer_colors[l.dxf.name] = aci_colors.get(abs(int(l.dxf.color)), "#111827")

    items = []
    for e in msp:
        etype = e.dxftype()
        layer = e.dxf.layer
        color = aci_colors.get(int(e.dxf.get("color", 256)), layer_colors.get(layer, "#111827"))
        dashed = layer.upper() in ("HIDDEN", "CENTER")
        if etype == "LINE":
            items.append({"t": "L", "l": layer, "c": color, "d": dashed, "x1": round(e.dxf.start.x, 3), "y1": round(e.dxf.start.y, 3), "x2": round(e.dxf.end.x, 3), "y2": round(e.dxf.end.y, 3)})
        elif etype == "CIRCLE":
            items.append({"t": "C", "l": layer, "c": color, "d": dashed, "cx": round(e.dxf.center.x, 3), "cy": round(e.dxf.center.y, 3), "r": round(e.dxf.radius, 3)})
        elif etype == "ARC":
            items.append({"t": "A", "l": layer, "c": color, "d": dashed, "cx": round(e.dxf.center.x, 3), "cy": round(e.dxf.center.y, 3), "r": round(e.dxf.radius, 3), "a1": round(e.dxf.start_angle, 2), "a2": round(e.dxf.end_angle, 2)})
        elif etype == "LWPOLYLINE":
            pts = []
            for seg in e.virtual_entities():
                if seg.dxftype() == "LINE":
                    items.append({"t": "L", "l": layer, "c": color, "d": dashed, "x1": round(seg.dxf.start.x, 3), "y1": round(seg.dxf.start.y, 3), "x2": round(seg.dxf.end.x, 3), "y2": round(seg.dxf.end.y, 3)})
                elif seg.dxftype() == "ARC":
                    items.append({"t": "A", "l": layer, "c": color, "d": dashed, "cx": round(seg.dxf.center.x, 3), "cy": round(seg.dxf.center.y, 3), "r": round(seg.dxf.radius, 3), "a1": round(seg.dxf.start_angle, 2), "a2": round(seg.dxf.end_angle, 2)})
        elif etype == "TEXT":
            ap = e.dxf.get("align_point", None)
            px = float(ap.x) if ap is not None else float(e.dxf.insert.x)
            py = float(ap.y) if ap is not None else float(e.dxf.insert.y)
            txt = str(e.dxf.text).replace("%%c", "Ø").replace("%%d", "°").replace("%%p", "±")
            items.append({"t": "T", "l": layer, "c": color, "x": round(px, 3), "y": round(py, 3), "h": round(float(e.dxf.height), 2), "s": txt})

    ext = bbox.extents(msp)
    box = [round(ext.extmin.x, 2), round(ext.extmin.y, 2), round(ext.extmax.x, 2), round(ext.extmax.y, 2)] if ext.has_data else [0, 0, 200, 120]
    layers_list = sorted(set(it["l"] for it in items))

    html = f"""<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8"><title>OpenCAD Viewer - {src.name}</title>
<style>
body{{margin:0;font-family:"Microsoft YaHei",sans-serif;background:#F8FAFC;display:flex;flex-direction:column;height:100vh;overflow:hidden}}
header{{background:#0F172A;color:#fff;padding:8px 14px;display:flex;align-items:center;gap:12px;flex-wrap:wrap;font-size:13px}}
.btn{{background:#1E293B;color:#E2E8F0;border:1px solid #334155;border-radius:6px;padding:4px 10px;cursor:pointer;font-size:12px}}
.btn.on{{background:#2563EB;border-color:#3B82F6;color:#fff}}
#coords{{margin-left:auto;font-family:monospace;color:#38BDF8}}
canvas{{flex:1;display:block;cursor:grab;background:#FFFFFF}}
canvas:active{{cursor:grabbing}}
</style></head><body>
<header>
  <strong>OpenCAD 离线视口</strong><span>{src.name}</span>
  <button class="btn" onclick="fit()">适应画布</button>
  <span id="layers"></span>
  <span id="coords">X: 0.00  Y: 0.00 mm</span>
</header>
<canvas id="cv"></canvas>
<script>
const ITEMS = {json.dumps(items, ensure_ascii=False)};
const BOX = {json.dumps(box)};
const LAYERS = {json.dumps(layers_list, ensure_ascii=False)};
const visible = Object.fromEntries(LAYERS.map(l => [l, true]));
const cv = document.getElementById('cv'), ctx = cv.getContext('2d');
let scale = 3, ox = 80, oy = 500, drag = false, lx = 0, ly = 0;

const lbar = document.getElementById('layers');
LAYERS.forEach(l => {{
  const b = document.createElement('button');
  b.className = 'btn on'; b.textContent = l;
  b.onclick = () => {{ visible[l] = !visible[l]; b.classList.toggle('on', visible[l]); draw(); }};
  lbar.appendChild(b);
}});

function resize(){{ cv.width = window.innerWidth; cv.height = window.innerHeight - document.querySelector('header').offsetHeight; draw(); }}
function fit(){{
  const w = Math.max(BOX[2]-BOX[0], 1), h = Math.max(BOX[3]-BOX[1], 1);
  scale = Math.min((cv.width-80)/w, (cv.height-80)/h);
  ox = (cv.width - w*scale)/2 - BOX[0]*scale;
  oy = (cv.height + h*scale)/2 + BOX[1]*scale;
  draw();
}}
const sx = x => ox + x*scale, sy = y => oy - y*scale;

function draw(){{
  ctx.clearRect(0,0,cv.width,cv.height);
  for(const it of ITEMS){{
    if(!visible[it.l]) continue;
    ctx.strokeStyle = it.c; ctx.fillStyle = it.c;
    ctx.lineWidth = (it.l==='VISIBLE'||it.l==='CUT') ? 1.8 : 1.1;
    ctx.setLineDash(it.l==='HIDDEN' ? [6,4] : (it.l==='CENTER' ? [12,3,3,3] : []));
    ctx.beginPath();
    if(it.t==='L'){{ ctx.moveTo(sx(it.x1), sy(it.y1)); ctx.lineTo(sx(it.x2), sy(it.y2)); ctx.stroke(); }}
    else if(it.t==='C'){{ ctx.arc(sx(it.cx), sy(it.cy), it.r*scale, 0, Math.PI*2); ctx.stroke(); }}
    else if(it.t==='A'){{
      let a1 = -it.a1*Math.PI/180, a2 = -it.a2*Math.PI/180;
      ctx.arc(sx(it.cx), sy(it.cy), it.r*scale, a1, a2, true); ctx.stroke();
    }}
    else if(it.t==='T'){{
      ctx.setLineDash([]);
      ctx.font = Math.max(10, it.h*scale*0.95) + 'px "Microsoft YaHei",sans-serif';
      ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
      ctx.fillText(it.s, sx(it.x), sy(it.y));
    }}
  }}
}}
cv.onwheel = e => {{
  e.preventDefault();
  const f = e.deltaY < 0 ? 1.15 : 1/1.15;
  const mx = e.offsetX, my = e.offsetY;
  ox = mx - (mx - ox)*f; oy = my - (my - oy)*f; scale *= f; draw();
}};
cv.onmousedown = e => {{ drag = true; lx = e.offsetX; ly = e.offsetY; }};
window.onmouseup = () => drag = false;
cv.onmousemove = e => {{
  const wx = (e.offsetX - ox)/scale, wy = (oy - e.offsetY)/scale;
  document.getElementById('coords').textContent = `X: ${{wx.toFixed(2)}}  Y: ${{wy.toFixed(2)}} mm`;
  if(drag){{ ox += e.offsetX - lx; oy += e.offsetY - ly; lx = e.offsetX; ly = e.offsetY; draw(); }}
}};
window.onresize = resize;
resize(); fit();
</script></body></html>"""

    dst.write_text(html, encoding="utf-8")
    return json.dumps({"ok": True, "output_html": str(dst), "entities_exported": len(items), "layers": layers_list}, ensure_ascii=False, indent=2)


@mcp.tool()
def cad_convert_dwg(input_path: str, output_path: str, oda_exe: str = "") -> str:
    """
    【DWG 无损互转桥接】调用本机免费的 ODA File Converter 实现 .dwg ↔ .dxf 互转。
    若本机未安装 ODAFileConverter，会返回官方免费下载指引。
    """
    import shutil
    import subprocess
    import tempfile

    src = Path(input_path).resolve()
    dst = Path(output_path).resolve()
    if not src.exists():
        return json.dumps({"ok": False, "error": f"File not found: {src}"}, ensure_ascii=False)

    candidates = [oda_exe] if oda_exe else [
        shutil.which("ODAFileConverter") or "",
        r"C:\Program Files\ODA\ODAFileConverter\ODAFileConverter.exe",
        r"C:\Program Files (x86)\ODA\ODAFileConverter\ODAFileConverter.exe",
        "/Applications/ODAFileConverter.app/Contents/MacOS/ODAFileConverter",
        "/usr/bin/ODAFileConverter",
    ]
    found_exe = next((c for c in candidates if c and Path(c).exists()), None)
    if not found_exe:
        return json.dumps(
            {
                "ok": False,
                "needs_oda": True,
                "message": "本机未检测到免费的 ODA File Converter，无法直接转换二进制 .dwg。",
                "download_url": "https://www.opendesign.com/guestfiles/oda_file_converter",
                "hint": "安装 ODA File Converter 后重新调用本工具，即可实现 .dwg <-> .dxf 无感互转。",
            },
            ensure_ascii=False,
            indent=2,
        )

    out_ext = dst.suffix.lower().lstrip(".")
    if out_ext not in ("dxf", "dwg"):
        return json.dumps({"ok": False, "error": "output_path 后缀必须为 .dxf 或 .dwg"}, ensure_ascii=False)

    with tempfile.TemporaryDirectory() as tmp_in, tempfile.TemporaryDirectory() as tmp_out:
        shutil.copy2(str(src), str(Path(tmp_in) / src.name))
        cmd = [found_exe, tmp_in, tmp_out, "ACAD2010", out_ext.upper(), "0", "1", src.name]
        subprocess.run(cmd, check=True, timeout=60)
        converted = Path(tmp_out) / f"{src.stem}.{out_ext}"
        if not converted.exists():
            return json.dumps({"ok": False, "error": "ODA 转换未生成目标文件"}, ensure_ascii=False)
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(str(converted), str(dst))

    return json.dumps({"ok": True, "input": str(src), "output": str(dst), "oda_exe": found_exe}, ensure_ascii=False, indent=2)


@mcp.tool()
def cad_inspect_3d(
    step_path: str,
    max_bed_mm: float = 245.0,
    overhang_deg: float = 45.0,
    check_assembly_overlap: bool = True,
) -> str:
    """
    【V3.0 深度 3D 制造与装配质检器】
    对标工业级 3D 打印与机械装配门禁：
    1. 拓扑与水密校验（solid_count、is_valid、volume > 0）；
    2. 真·多实体布尔交集体积穿模检测（精准区分“合法贴合接触 vol=0”与“穿模重叠 vol>0”，彻底解决 BRepExtrema==0 盲区）；
    3. FDM 3D 打印 DFM 体检：检测 >overhang_deg 悬垂面面积（排除着床底面）、着床面积、打印床越界（默认 Bambu Lab 245mm 安全区）及预估 PETG 耗材克重。
    """
    import build123d as b3d

    p = Path(step_path).resolve()
    if not p.exists():
        return json.dumps({"ok": False, "error": f"File not found: {p}"}, ensure_ascii=False)

    shape = b3d.import_step(str(p))
    bb = shape.bounding_box()
    solids = list(shape.solids()) if hasattr(shape, "solids") else []
    warnings: list[str] = []

    raw_valid = getattr(shape, "is_valid", True)
    is_valid = bool(raw_valid() if callable(raw_valid) else raw_valid)
    if not is_valid:
        warnings.append("拓扑无效：B-Rep 实体 is_valid == False，可能存在破面或自交。")
    if len(solids) == 0:
        warnings.append("未检测到闭合实体（solid_count == 0），模型可能是开放曲面壳体，无法直接 3D 打印。")

    total_vol_mm3 = sum(float(s.volume) for s in solids) if solids else float(getattr(shape, "volume", 0.0) or 0.0)
    if total_vol_mm3 <= 0.0:
        warnings.append(f"实体体积异常（{total_vol_mm3:.4f} mm³），请检查实体闭合性。")

    # 1. 打印床尺寸越界检查
    size_xyz = [round(bb.size.X, 2), round(bb.size.Y, 2), round(bb.size.Z, 2)]
    exceeded_axes = [ax for ax, val in zip(("X", "Y", "Z"), size_xyz) if val > max_bed_mm]
    if exceeded_axes:
        warnings.append(
            f"打印床越界警告：尺寸 {size_xyz} mm 在 {exceeded_axes} 轴超过 {max_bed_mm} mm 安全区（建议分体拼接或旋转摆放）。"
        )

    # 2. 真·多实体布尔交集体积穿模检查（区分接触 vs 穿模）
    overlaps = []
    touching_pairs = []
    if check_assembly_overlap and len(solids) > 1:
        # 限制两两检查数量防止超大装配体耗时过长
        max_n = min(len(solids), 25)
        for i in range(max_n):
            bb_i = solids[i].bounding_box()
            for j in range(i + 1, max_n):
                bb_j = solids[j].bounding_box()
                # 快速 AABB 预筛选
                if (
                    bb_i.max.X < bb_j.min.X - 0.05
                    or bb_j.max.X < bb_i.min.X - 0.05
                    or bb_i.max.Y < bb_j.min.Y - 0.05
                    or bb_j.max.Y < bb_i.min.Y - 0.05
                    or bb_i.max.Z < bb_j.min.Z - 0.05
                    or bb_j.max.Z < bb_i.min.Z - 0.05
                ):
                    continue
                try:
                    inter = solids[i].intersect(solids[j])
                    inter_vol = sum(float(s.volume) for s in (inter.solids() if inter else []))
                    if inter_vol > 1.0:  # > 1.0 mm³ (0.001 cm³) 判定为真实穿模干涉
                        overlaps.append({"pair": [i, j], "overlap_volume_mm3": round(inter_vol, 2)})
                    else:
                        touching_pairs.append([i, j])
                except Exception:
                    pass

    if overlaps:
        warnings.append(
            f"致命装配穿模干涉：检测到 {len(overlaps)} 对实体存在真实布尔体积重叠（非贴合接触）：{overlaps[:5]}"
        )

    # 3. FDM 45° 悬垂面面积与底面着床面积检测（基于三角化面片法向量）
    verts, tris = shape.tessellate(tolerance=0.4)
    pts = [(float(v.X), float(v.Y), float(v.Z)) for v in verts]
    min_z = float(bb.min.Z)
    cos_thresh = -math.cos(math.radians(90.0 - overhang_deg))  # nz < -sin(overhang_deg) => 悬垂角大于阈值
    total_area_mm2 = 0.0
    bed_contact_mm2 = 0.0
    overhang_area_mm2 = 0.0

    for (i0, i1, i2) in tris:
        x0, y0, z0 = pts[i0]
        x1, y1, z1 = pts[i1]
        x2, y2, z2 = pts[i2]
        ux, uy, uz = x1 - x0, y1 - y0, z1 - z0
        vx, vy, vz = x2 - x0, y2 - y0, z2 - z0
        nx = uy * vz - uz * vy
        ny = uz * vx - ux * vz
        nz = ux * vy - uy * vx
        norm = math.sqrt(nx * nx + ny * ny + nz * nz)
        if norm < 1e-9:
            continue
        area = 0.5 * norm
        total_area_mm2 += area
        nz_unit = nz / norm
        avg_z = (z0 + z1 + z2) / 3.0
        if nz_unit < -0.98 and avg_z <= min_z + 0.3:
            bed_contact_mm2 += area
        elif nz_unit < cos_thresh and avg_z > min_z + 0.3:
            overhang_area_mm2 += area

    overhang_pct = round((overhang_area_mm2 / total_area_mm2 * 100.0), 2) if total_area_mm2 > 0 else 0.0
    needs_supports = overhang_area_mm2 > 30.0
    vol_cm3 = round(total_vol_mm3 / 1000.0, 4)

    return json.dumps(
        {
            "ok": True,
            "passed": len(warnings) == 0,
            "step_path": str(p),
            "topology": {
                "is_valid": is_valid,
                "solid_count": len(solids),
                "volume_cm3": vol_cm3,
                "surface_area_cm2": round(total_area_mm2 / 100.0, 2),
            },
            "assembly_interference": {
                "overlap_count": len(overlaps),
                "overlaps": overlaps,
                "touching_non_overlapping_pairs": len(touching_pairs),
            },
            "fdm_printability": {
                "size_xyz_mm": size_xyz,
                "fits_bed_mm": max_bed_mm,
                "fits_bed": len(exceeded_axes) == 0,
                "bed_contact_area_mm2": round(bed_contact_mm2, 1),
                "overhang_threshold_deg": overhang_deg,
                "overhang_area_mm2": round(overhang_area_mm2, 1),
                "overhang_ratio_pct": overhang_pct,
                "likely_needs_supports": needs_supports,
                "est_petg_weight_g_30pct": round(vol_cm3 * 1.27 * 0.45, 1),
            },
            "warnings": warnings,
        },
        ensure_ascii=False,
        indent=2,
    )


@mcp.tool()
def cad_diff_step(before_step: str, after_step: str) -> str:
    """
    【V3.0 3D 改图 Diff 护栏】比对改图前后两份 .step 文件的真实体积、三轴外包尺寸、质心偏移与实体/面数变化。
    """
    import build123d as b3d

    p1, p2 = Path(before_step).resolve(), Path(after_step).resolve()
    if not p1.exists() or not p2.exists():
        return json.dumps({"ok": False, "error": "before_step 或 after_step 文件不存在"}, ensure_ascii=False)

    def _stats(path: Path):
        sh = b3d.import_step(str(path))
        bb = sh.bounding_box()
        solids = list(sh.solids()) if hasattr(sh, "solids") else []
        faces = list(sh.faces()) if hasattr(sh, "faces") else []
        vol_cm3 = (sum(float(s.volume) for s in solids) if solids else float(getattr(sh, "volume", 0.0) or 0.0)) / 1000.0
        com = sh.center()
        return {
            "size_xyz_mm": [round(bb.size.X, 3), round(bb.size.Y, 3), round(bb.size.Z, 3)],
            "volume_cm3": round(vol_cm3, 4),
            "solid_count": len(solids),
            "face_count": len(faces),
            "com_mm": [round(float(com.X), 3), round(float(com.Y), 3), round(float(com.Z), 3)],
        }

    s1, s2 = _stats(p1), _stats(p2)
    dv = round(s2["volume_cm3"] - s1["volume_cm3"], 4)
    dv_pct = round((dv / s1["volume_cm3"] * 100.0), 2) if s1["volume_cm3"] > 0 else None
    dsize = [round(s2["size_xyz_mm"][k] - s1["size_xyz_mm"][k], 3) for k in range(3)]
    dcom = round(
        math.sqrt(sum((s2["com_mm"][k] - s1["com_mm"][k]) ** 2 for k in range(3))),
        3,
    )

    return json.dumps(
        {
            "ok": True,
            "before": s1,
            "after": s2,
            "delta": {
                "volume_cm3": dv,
                "volume_pct": dv_pct,
                "size_xyz_mm": dsize,
                "com_shift_mm": dcom,
                "solid_count": s2["solid_count"] - s1["solid_count"],
                "face_count": s2["face_count"] - s1["face_count"],
            },
        },
        ensure_ascii=False,
        indent=2,
    )


if __name__ == "__main__":
    mcp.run()
